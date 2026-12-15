//! Piece F's PyO3 class `balatro_native._native.NativeVecEnv`: [`crate::vector::NativeVecEnv`] for
//! `scripts/native_vec_env.py`. The vector step and reset run with the GIL released.
//!
//! Observations cross as one **fresh** `bytearray` per key holding all envs' rows (`n x len` float32,
//! native-endian, env-major), the terminal observations and per-index results as `py.rs`'s fresh per-env
//! bytearrays: nothing returned is ever written again (plan amendment 1).

use pyo3::exceptions::{PyIndexError, PyRuntimeError, PyValueError};
use pyo3::prelude::*;
use pyo3::types::{PyByteArray, PyDict, PyList};

use crate::native::{EnvConfig, NativeEnv, Obs, RewardMode};
use crate::py::{RngTuple, bool_bytes, err, info_dict, make_base, obs_dict, rng_from_tuple, rng_tuple, table_list};
use crate::public::ObsVersion;
use crate::types::{ENTITY_KEYS, ObsError};
use crate::vector::NativeVecEnv;

/// All envs' rows of one key as one fresh bytearray.
fn stacked<'py>(py: Python<'py>, rows: &[&Obs], key: impl Fn(&Obs) -> &[f32]) -> Bound<'py, PyByteArray> {
    let len = rows.first().map_or(0, |o| key(o).len());
    PyByteArray::new_with(py, rows.len() * len * 4, |buf| {
        for (chunk, o) in buf.chunks_exact_mut(len * 4).zip(rows) {
            for (dst, x) in chunk.chunks_exact_mut(4).zip(key(o)) {
                dst.copy_from_slice(&x.to_ne_bytes());
            }
        }
        Ok(())
    })
    .expect("bytearray")
}

/// The stacked observation dict (keys as `obs_dict`).
fn stacked_obs<'py>(py: Python<'py>, rows: &[&Obs]) -> PyResult<Bound<'py, PyDict>> {
    let d = PyDict::new(py);
    d.set_item("global", stacked(py, rows, |o| &o.base.global))?;
    for (k, name) in ENTITY_KEYS.iter().enumerate() {
        d.set_item(*name, stacked(py, rows, |o| o.base.entity(k)))?;
    }
    d.set_item("entity_counts", stacked(py, rows, |o| &o.base.entity_counts))?;
    d.set_item("hand_summary", stacked(py, rows, |o| &o.hand_summary))?;
    d.set_item("menu", stacked(py, rows, |o| &o.menu))?;
    d.set_item("menu_high", stacked(py, rows, |o| &o.menu_high))?;
    d.set_item("menu_hidden", stacked(py, rows, |o| &o.menu_hidden))?;
    if rows.first().is_some_and(|o| o.menu_discard.is_some()) {
        d.set_item("menu_discard", stacked(py, rows, |o| o.menu_discard.as_deref().expect("discard menu")))?;
        d.set_item("menu_discard_ratio", stacked(py, rows, |o| o.menu_discard_ratio.as_deref().expect("discard menu")))?;
    }
    if rows.first().is_some_and(|o| o.shop_actions.is_some()) {
        d.set_item("shop_actions", stacked(py, rows, |o| o.shop_actions.as_deref().expect("shop rows")))?;
    }
    if rows.first().is_some_and(|o| o.shop_refs.is_some()) {
        d.set_item("shop_base", stacked(py, rows, |o| &o.shop_refs.as_ref().expect("v3 shop keys").base))?;
        d.set_item("shop_cards", stacked(py, rows, |o| &o.shop_refs.as_ref().expect("v3 shop keys").cards))?;
        d.set_item("shop_refs", stacked(py, rows, |o| &o.shop_refs.as_ref().expect("v3 shop keys").refs))?;
    }
    if rows.first().is_some_and(|o| o.v3.is_some()) {
        d.set_item("v3", stacked(py, rows, |o| o.v3.as_deref().expect("v3 key")))?;
    }
    if rows.first().is_some_and(|o| o.hand_refs.is_some()) {
        d.set_item("hand_refs", stacked(py, rows, |o| o.hand_refs.as_deref().expect("hand_refs key")))?;
    }
    Ok(d)
}

/// The lowest index's error, if any env failed.
fn first_err<T>(results: Vec<Result<T, ObsError>>) -> PyResult<Vec<T>> {
    results.into_iter().collect::<Result<Vec<T>, ObsError>>().map_err(err)
}

/// N native envs stepped in parallel (`scripts/native_vec_env.py` is the SB3 `VecEnv`).
#[pyclass(name = "NativeVecEnv", module = "balatro_native._native")]
pub struct PyNativeVecEnv {
    inner: Option<NativeVecEnv>,
}

impl PyNativeVecEnv {
    fn vec(&self) -> PyResult<&NativeVecEnv> {
        self.inner.as_ref().ok_or_else(|| PyRuntimeError::new_err("NativeVecEnv is closed"))
    }

    fn vec_mut(&mut self) -> PyResult<&mut NativeVecEnv> {
        self.inner.as_mut().ok_or_else(|| PyRuntimeError::new_err("NativeVecEnv is closed"))
    }

    fn index(&self, i: usize) -> PyResult<usize> {
        let n = self.vec()?.len();
        if i < n { Ok(i) } else { Err(PyIndexError::new_err(format!("env index {i} out of range (num_envs {n})"))) }
    }
}

#[pymethods]
impl PyNativeVecEnv {
    /// Env i is `NativeEnv(seed_prefixes[i], actions, max_steps, honest_menu, discard_menu, discard_draws,
    /// rng_seeds[i])`; `threads` threads step them (1: all on the calling thread).
    #[new]
    #[pyo3(signature = (seed_prefixes, actions=500, max_steps=600, honest_menu=true, discard_menu=false, discard_draws=6, threads=1, rng_seeds=None, shop_actions=false, shop_cap=None, shop_swaps=false, obs_version="v1", reward_mode="legacy", shop_visit_cap=None, hand_cap=8))]
    #[allow(clippy::too_many_arguments)]
    fn new(
        seed_prefixes: Vec<String>,
        actions: usize,
        max_steps: u64,
        honest_menu: bool,
        discard_menu: bool,
        discard_draws: usize,
        threads: usize,
        rng_seeds: Option<Vec<Option<u128>>>,
        shop_actions: bool,
        shop_cap: Option<usize>,
        shop_swaps: bool,
        obs_version: &str,
        reward_mode: &str,
        shop_visit_cap: Option<u32>,
        hand_cap: usize,
    ) -> PyResult<Self> {
        if !honest_menu {
            return Err(PyValueError::new_err("only honest_menu=True (run07/run10) is ported"));
        }
        let obs_version = ObsVersion::parse(obs_version).map_err(PyValueError::new_err)?;
        let reward_mode = RewardMode::parse(reward_mode).map_err(PyValueError::new_err)?;
        if seed_prefixes.is_empty() {
            return Err(PyValueError::new_err("at least one env"));
        }
        let rng_seeds = rng_seeds.unwrap_or_else(|| vec![None; seed_prefixes.len()]);
        if rng_seeds.len() != seed_prefixes.len() {
            return Err(PyValueError::new_err("one rng seed (or None) per env"));
        }
        let envs = seed_prefixes
            .iter()
            .zip(&rng_seeds)
            .map(|(p, &s)| {
                let cfg = EnvConfig {
                    seed_prefix: p.clone(),
                    actions,
                    max_steps,
                    honest_menu,
                    discard_menu,
                    discard_draws,
                    shop_actions,
                    shop_cap,
                    shop_swaps,
                    obs_version,
                    reward_mode,
                    shop_visit_cap,
                    hand_cap,
                };
                cfg.check().map_err(PyValueError::new_err)?;
                Ok(NativeEnv::with_base(cfg, make_base(p, max_steps, s)))
            })
            .collect::<PyResult<Vec<_>>>()?;
        let inner = NativeVecEnv::new(envs, threads).map_err(|e| PyRuntimeError::new_err(e.to_string()))?;
        Ok(PyNativeVecEnv { inner: Some(inner) })
    }

    #[getter]
    fn num_envs(&self) -> PyResult<usize> {
        Ok(self.vec()?.len())
    }

    #[getter]
    fn threads(&self) -> PyResult<usize> {
        Ok(self.vec()?.threads())
    }

    #[getter]
    fn closed(&self) -> bool {
        self.inner.is_none()
    }

    /// `(obs, infos)`: obs a dict of stacked bytearrays, infos a list of dicts. `seeds[i]` None: unseeded.
    fn reset<'py>(&mut self, py: Python<'py>, seeds: Vec<Option<u128>>) -> PyResult<(Bound<'py, PyDict>, Bound<'py, PyList>)> {
        let v = self.vec_mut()?;
        if seeds.len() != v.len() {
            return Err(PyValueError::new_err("one seed (or None) per env"));
        }
        let out = first_err(py.detach(|| v.reset(&seeds)))?;
        let rows: Vec<&Obs> = out.iter().map(|(o, _)| o).collect();
        let infos: Vec<_> = out.iter().map(|(_, i)| info_dict(py, i)).collect::<PyResult<_>>()?;
        Ok((stacked_obs(py, &rows)?, PyList::new(py, infos)?))
    }

    /// One vector step with autoreset: `(obs, rewards, terminated, truncated, infos, terminal_obs, reset_infos)`.
    /// `obs` is stacked (the reset observation for envs that ended); `terminal_obs[i]` / `reset_infos[i]` are the
    /// step's own observation dict and the reset's info for an env that ended, else None.
    #[allow(clippy::type_complexity)]
    fn step<'py>(
        &mut self,
        py: Python<'py>,
        actions: Vec<usize>,
    ) -> PyResult<(
        Bound<'py, PyDict>,
        Vec<f64>,
        Vec<bool>,
        Vec<bool>,
        Bound<'py, PyList>,
        Bound<'py, PyList>,
        Bound<'py, PyList>,
    )> {
        let v = self.vec_mut()?;
        if actions.len() != v.len() {
            return Err(PyValueError::new_err("one action per env"));
        }
        let out = first_err(py.detach(|| v.step(&actions)))?;
        let rows: Vec<&Obs> = out.iter().map(|s| s.obs()).collect();
        let obs = stacked_obs(py, &rows)?;
        let rewards = out.iter().map(|s| s.step.reward).collect();
        let term = out.iter().map(|s| s.step.terminated).collect();
        let trunc = out.iter().map(|s| s.step.truncated).collect();
        let infos: Vec<_> = out.iter().map(|s| info_dict(py, &s.step.info)).collect::<PyResult<_>>()?;
        let mut terminal = Vec::with_capacity(out.len());
        let mut reset_infos = Vec::with_capacity(out.len());
        for s in &out {
            match &s.reset {
                Some((_, ri)) => {
                    terminal.push(obs_dict(py, &s.step.obs)?.into_any());
                    reset_infos.push(info_dict(py, ri)?.into_any());
                }
                None => {
                    terminal.push(py.None().into_bound(py));
                    reset_infos.push(py.None().into_bound(py));
                }
            }
        }
        Ok((obs, rewards, term, trunc, PyList::new(py, infos)?, PyList::new(py, terminal)?, PyList::new(py, reset_infos)?))
    }

    /// The masks of the envs in `indices`, one fresh bytearray of `len(indices) x actions` 0/1 bytes.
    fn action_masks_all<'py>(&self, py: Python<'py>, indices: Vec<usize>) -> PyResult<Bound<'py, PyByteArray>> {
        for &i in &indices {
            self.index(i)?;
        }
        let masks = self.vec()?.action_masks(&indices).map_err(err)?;
        let flat: Vec<bool> = masks.into_iter().flatten().collect();
        Ok(bool_bytes(py, &flat))
    }

    /// Drop the envs and stop the pool's threads. Arrays returned earlier stay valid (they are Python-owned).
    fn close(&mut self) {
        self.inner = None;
    }

    // ---- env i alone, as `balatro_native.NativeEnv`'s methods (for `env_method`, `get_attr` and tests)

    #[pyo3(signature = (i, seed=None))]
    fn reset_one<'py>(&mut self, py: Python<'py>, i: usize, seed: Option<u128>) -> PyResult<(Bound<'py, PyDict>, Bound<'py, PyDict>)> {
        let i = self.index(i)?;
        let (o, info) = self.vec()?.env(i).reset(seed).map_err(err)?;
        Ok((obs_dict(py, &o)?, info_dict(py, &info)?))
    }

    #[allow(clippy::type_complexity)]
    fn step_one<'py>(
        &mut self,
        py: Python<'py>,
        i: usize,
        a: usize,
    ) -> PyResult<(Bound<'py, PyDict>, f64, bool, bool, Bound<'py, PyDict>)> {
        let i = self.index(i)?;
        let s = self.vec()?.env(i).step(a).map_err(err)?;
        Ok((obs_dict(py, &s.obs)?, s.reward, s.terminated, s.truncated, info_dict(py, &s.info)?))
    }

    /// shop26 Stage C: env i alone, one scripted SwapJokersLeft at index `a` moving the joker `sort_id`
    /// (`NativeEnv::step_scripted`: no step cost, no agent step, the cap raised by one; fails closed). No autoreset.
    #[allow(clippy::type_complexity)]
    fn step_one_scripted<'py>(
        &mut self,
        py: Python<'py>,
        i: usize,
        a: usize,
        sort_id: u32,
    ) -> PyResult<(Bound<'py, PyDict>, f64, bool, bool, Bound<'py, PyDict>)> {
        let i = self.index(i)?;
        let s = self.vec()?.env(i).step_scripted(a, sort_id).map_err(err)?;
        Ok((obs_dict(py, &s.obs)?, s.reward, s.terminated, s.truncated, info_dict(py, &s.info)?))
    }

    /// shop26 Stage C: env i's current step cap (`BalatroEnvironment._max_steps`; scripted steps raise it).
    fn max_steps(&self, i: usize) -> PyResult<u64> {
        let i = self.index(i)?;
        Ok(self.vec()?.env(i).base.max_steps)
    }

    /// Tests only, not a training path: `NativeEnv::inject_snapshot` on env i (G9 injection; same phase required).
    fn inject_snapshot_one<'py>(&mut self, py: Python<'py>, i: usize, snapshot_text: &str) -> PyResult<Bound<'py, PyDict>> {
        let i = self.index(i)?;
        let o = self.vec()?.env(i).inject_snapshot(snapshot_text).map_err(err)?;
        obs_dict(py, &o)
    }

    /// shop08: the action type of every table entry of env i, one byte each (a fresh bytearray; the shop swap layer's
    /// invariant check reads it every decision, `table_tuples_one` only when it needs entities).
    fn table_types_one<'py>(&self, py: Python<'py>, i: usize) -> PyResult<Bound<'py, PyByteArray>> {
        let i = self.index(i)?;
        let types: Vec<u8> = self.vec()?.env(i).table_tuples().iter().map(|e| e.action_type).collect();
        Ok(PyByteArray::new(py, &types))
    }

    fn action_masks_one<'py>(&self, py: Python<'py>, i: usize) -> PyResult<Bound<'py, PyByteArray>> {
        let i = self.index(i)?;
        Ok(bool_bytes(py, &self.vec()?.env(i).action_masks().map_err(err)?))
    }

    fn table_tuples_one<'py>(&self, py: Python<'py>, i: usize) -> PyResult<Bound<'py, PyList>> {
        let i = self.index(i)?;
        table_list(py, self.vec()?.env(i).table_tuples())
    }

    fn wrapper_state_json(&self, i: usize) -> PyResult<String> {
        let i = self.index(i)?;
        let e = self.vec()?.env(i);
        Ok(crate::state::state_json(&e.base, &e.ws))
    }

    fn snapshot(&self, i: usize) -> PyResult<String> {
        let i = self.index(i)?;
        Ok(crate::engine::snapshot_text(self.vec()?.env(i).base.game().map_err(err)?))
    }

    fn state_hash(&self, i: usize) -> PyResult<String> {
        let i = self.index(i)?;
        Ok(crate::engine::state_hash(self.vec()?.env(i).base.game().map_err(err)?))
    }

    fn phase(&self, i: usize) -> PyResult<&'static str> {
        let i = self.index(i)?;
        Ok(self.vec()?.env(i).base.phase().map_err(err)?.name())
    }

    fn game_seed(&self, i: usize) -> PyResult<String> {
        let i = self.index(i)?;
        Ok(self.vec()?.env(i).base.game_seed.clone())
    }

    fn episode_count(&self, i: usize) -> PyResult<u64> {
        let i = self.index(i)?;
        Ok(self.vec()?.env(i).base.episode_count)
    }

    /// v3 build plan 2.7 (exact resume): env i's next unseeded reset (its own or the autoreset) plays
    /// `f"{seed_prefix}_{n}"`.
    fn set_episode_count(&mut self, i: usize, n: u64) -> PyResult<()> {
        let i = self.index(i)?;
        self.vec()?.env(i).base.episode_count = n;
        Ok(())
    }

    fn step_count(&self, i: usize) -> PyResult<u64> {
        let i = self.index(i)?;
        Ok(self.vec()?.env(i).base.step_count)
    }

    fn actions(&self, i: usize) -> PyResult<usize> {
        let i = self.index(i)?;
        Ok(self.vec()?.env(i).cfg.actions)
    }

    /// shop09: env i's `obs_version` ("v1", "v2" or "v3").
    fn obs_version(&self, i: usize) -> PyResult<&'static str> {
        let i = self.index(i)?;
        Ok(self.vec()?.env(i).cfg.obs_version.name())
    }

    /// v3 build plan 2.5: env i's reward mode ("legacy" or "v3").
    fn reward_mode(&self, i: usize) -> PyResult<&'static str> {
        let i = self.index(i)?;
        Ok(self.vec()?.env(i).cfg.reward_mode.name())
    }

    /// v3 build plan 2.4: env i's per-visit action cap (None: no cap).
    fn shop_visit_cap(&self, i: usize) -> PyResult<Option<u32>> {
        let i = self.index(i)?;
        Ok(self.vec()?.env(i).cfg.shop_visit_cap)
    }

    /// v3.1: env i's hand rows kept (8 or 16).
    fn hand_cap(&self, i: usize) -> PyResult<usize> {
        let i = self.index(i)?;
        Ok(self.vec()?.env(i).cfg.hand_cap)
    }

    /// v3.1 `hand_cap=16`: env i's `hand/ref_overflow` count this episode.
    fn hand_ref_overflow(&self, i: usize) -> PyResult<i64> {
        let i = self.index(i)?;
        Ok(self.vec()?.env(i).hand_ref_overflow)
    }

    /// v3 build plan 2.7: env i's configured step cap (`max_steps` as built; `max_steps(i)` is the live cap, which
    /// scripted steps raise until the next reset).
    fn configured_max_steps(&self, i: usize) -> PyResult<u64> {
        let i = self.index(i)?;
        Ok(self.vec()?.env(i).cfg.max_steps)
    }

    fn np_rng_state(&self, i: usize) -> PyResult<RngTuple> {
        let i = self.index(i)?;
        Ok(rng_tuple(self.vec()?.env(i).base.np_rng.state()))
    }

    fn set_np_rng_state(&mut self, i: usize, t: RngTuple) -> PyResult<()> {
        let i = self.index(i)?;
        self.vec()?.env(i).base.np_rng.set_state(rng_from_tuple(t));
        Ok(())
    }
}
