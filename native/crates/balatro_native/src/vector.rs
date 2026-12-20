//! Piece F: N independent [`NativeEnv`]s stepped in parallel on a thread pool ([`crate::pool`], a copy of
//! jackdaw's), with the autoreset of SB3's `DummyVecEnv.step_wait`
//! (`stable_baselines3/common/vec_env/dummy_vec_env.py`, SB3 2.9.0): step env i; if it terminated or truncated,
//! keep that step's observation (the terminal observation) and reset env i with no seed and no options.
//!
//! Each env is exactly the single `NativeEnv` (its own game, table RNG, wrapper state); envs share nothing, so the
//! order in which the pool's threads take them changes nothing. The Python side (`scripts/native_vec_env.py`) adds
//! the SB3 protocol (`TimeLimit.truncated`, `terminal_observation`, `reset_infos`, seeds, attributes).
//!
//! Errors: every env is stepped; the result is per env, and the caller raises the lowest index's error. Unlike
//! DummyVecEnv (which stops at the failing env, leaving later envs unstepped) the other envs have advanced.

use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::{Arc, Mutex, MutexGuard, PoisonError};

use crate::native::{NativeEnv, Obs, StepOut};
use crate::pool::Pool;
use crate::types::{Info, ObsError};

/// Metadata from [`NativeVecEnv::step_in_place`]: current observations stay in each env's `last_obs()`,
/// avoiding per-step `Obs` heap allocation on the ~98% non-terminal steps.
pub struct VecStepMeta {
    pub reward: f64,
    pub terminated: bool,
    pub truncated: bool,
    pub info: Info,
    pub terminal_obs: Option<Box<Obs>>,
    pub reset_info: Option<Info>,
}

/// One env's part of a vector step: the step itself and, when it ended the episode, the autoreset's result.
pub struct VecStep {
    /// `(obs, reward, terminated, truncated, info)` of the step; `obs` is the terminal observation when the
    /// episode ended.
    pub step: StepOut,
    /// `env.reset()` (unseeded) after a step with `terminated or truncated`.
    pub reset: Option<(Obs, Info)>,
}

impl VecStep {
    pub fn done(&self) -> bool {
        self.step.terminated || self.step.truncated
    }

    /// The observation the vector returns for this env: the reset's after a done step, else the step's.
    pub fn obs(&self) -> &Obs {
        match &self.reset {
            Some((o, _)) => o,
            None => &self.step.obs,
        }
    }
}

pub struct NativeVecEnv {
    envs: Arc<Vec<Mutex<NativeEnv>>>,
    pool: Pool,
}

fn lock(m: &Mutex<NativeEnv>) -> MutexGuard<'_, NativeEnv> {
    m.lock().unwrap_or_else(PoisonError::into_inner)
}

impl NativeVecEnv {
    /// `envs` stepped on `threads` threads (the caller's included; at least 1).
    pub fn new(envs: Vec<NativeEnv>, threads: usize) -> std::io::Result<NativeVecEnv> {
        Ok(NativeVecEnv { envs: Arc::new(envs.into_iter().map(Mutex::new).collect()), pool: Pool::new(threads.max(1))? })
    }

    pub fn envs_arc(&self) -> Arc<Vec<Mutex<NativeEnv>>> {
        Arc::clone(&self.envs)
    }

    pub fn has_bg(&self) -> bool {
        self.pool.has_bg()
    }

    pub fn start_bg(&mut self, f: Box<dyn Fn(usize) + Send + Sync>) {
        self.pool.start_bg(f);
    }

    pub fn finish_bg(&mut self) {
        self.pool.finish_bg();
    }

    pub fn len(&self) -> usize {
        self.envs.len()
    }

    pub fn is_empty(&self) -> bool {
        self.envs.is_empty()
    }

    pub fn threads(&self) -> usize {
        self.pool.threads()
    }

    /// Env `i` (panics when out of range).
    pub fn env(&self, i: usize) -> MutexGuard<'_, NativeEnv> {
        lock(&self.envs[i])
    }

    /// `f(i, env_i)` for every env, in parallel; results in env order. Threads claim envs one at a time from a
    /// shared counter, so the calling thread alone finishes the job if no worker joins (the pool's contract).
    pub fn map<T: Send>(&mut self, f: &(dyn Fn(usize, &mut NativeEnv) -> T + Sync)) -> Vec<T> {
        let n = self.envs.len();
        let next = AtomicUsize::new(0);
        let out: Vec<Mutex<Option<T>>> = (0..n).map(|_| Mutex::new(None)).collect();
        let envs = &*self.envs;
        self.pool.run(&|_k| {
            loop {
                let i = next.fetch_add(1, Ordering::Relaxed);
                if i >= n {
                    break;
                }
                let r = f(i, &mut lock(&envs[i]));
                *out[i].lock().unwrap_or_else(PoisonError::into_inner) = Some(r);
            }
        });
        out.into_iter()
            .map(|m| m.into_inner().unwrap_or_else(PoisonError::into_inner).expect("every env was visited"))
            .collect()
    }

    /// `DummyVecEnv.step_wait` for `actions[i]` on env i (autoreset included).
    pub fn step(&mut self, actions: &[usize]) -> Vec<Result<VecStep, ObsError>> {
        assert_eq!(actions.len(), self.envs.len(), "one action per env");
        self.map(&|i, env| {
            let step = env.step(actions[i])?;
            let reset = if step.terminated || step.truncated { Some(env.reset(None)?) } else { None };
            Ok(VecStep { step, reset })
        })
    }

    /// `DummyVecEnv.reset`: env i reset with `seeds[i]` (None: unseeded).
    pub fn reset(&mut self, seeds: &[Option<u128>]) -> Vec<Result<(Obs, Info), ObsError>> {
        assert_eq!(seeds.len(), self.envs.len(), "one seed per env");
        self.map(&|i, env| env.reset(seeds[i]))
    }

    /// Zero-Obs-alloc [`NativeVecEnv::step`]: updates each env's internal `obs_buf` in place and clones
    /// `terminal_obs` only on episode boundaries (~2% of steps). Read current observations via `env(i).last_obs()`.
    pub fn step_in_place(&mut self, actions: &[usize]) -> Vec<Result<VecStepMeta, ObsError>> {
        assert_eq!(actions.len(), self.envs.len(), "one action per env");
        self.map(&|i, env| {
            let (obs_ref, meta) = env.step_ref(actions[i])?;
            let (terminal_obs, reset_info) = if meta.terminated || meta.truncated {
                let term_obs = Box::new(obs_ref.clone());
                let (_, ri) = env.reset_ref(None)?;
                (Some(term_obs), Some(ri))
            } else {
                (None, None)
            };
            Ok(VecStepMeta {
                reward: meta.reward,
                terminated: meta.terminated,
                truncated: meta.truncated,
                info: meta.info,
                terminal_obs,
                reset_info,
            })
        })
    }

    /// Zero-Obs-alloc [`NativeVecEnv::reset`]: updates each env's internal `obs_buf` in place.
    pub fn reset_in_place(&mut self, seeds: &[Option<u128>]) -> Vec<Result<Info, ObsError>> {
        assert_eq!(seeds.len(), self.envs.len(), "one seed per env");
        self.map(&|i, env| Ok(env.reset_ref(seeds[i])?.1))
    }

    /// Every env's `action_masks()` in env order (`indices` select and order them).
    pub fn action_masks(&self, indices: &[usize]) -> Result<Vec<Vec<bool>>, ObsError> {
        indices.iter().map(|&i| self.env(i).action_masks()).collect()
    }
}
