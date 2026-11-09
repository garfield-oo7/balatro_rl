//! `NativeEnv`: the run07/run10 wrapper stack in Python's call order (`evaluate.make_env(honest_menu=True)` and
//! `(honest_menu=True, discard_menu=True, actions=640)`), wiring the base layer (piece A) to the table (E),
//! ObsCompat/reward/info (O), the summary (B), the bounds and menus (C) and the discard menu (D). Thin by design:
//! every computation is in its piece; this file only reproduces the order of the Python layers
//! (`scripts/hand_features.py:260-342`, `scripts/balatro_wrappers.py:214-305`, `scripts/compat_env.py:216-260`).

use crate::bounds;
use crate::discard;
use crate::env::{BaseEnv, BaseObs, prefix_mask};
use crate::honest;
use crate::menus;
use crate::obscompat::{self, hide_in_base_obs};
use crate::state::WrapperState;
use crate::table;
use crate::types::{Bounds, D_GLOBAL, Info, InfoValue, N_HONEST, ObsError, TableEntry, info_set};

/// `make_env` flags for the two envs in scope.
#[derive(Clone, Debug, PartialEq)]
pub struct EnvConfig {
    pub seed_prefix: String,
    /// A: 500 (run07) or 640 (run10).
    pub actions: usize,
    pub max_steps: u64,
    /// run07 and run10 both: `honest_menu=True` (scored menu + honest summary).
    pub honest_menu: bool,
    /// run10: `discard_menu=True`, `discard_draws=6`.
    pub discard_menu: bool,
    pub discard_draws: usize,
}

impl EnvConfig {
    pub fn run07(seed_prefix: &str) -> EnvConfig {
        EnvConfig {
            seed_prefix: seed_prefix.into(),
            actions: 500,
            max_steps: 600,
            honest_menu: true,
            discard_menu: false,
            discard_draws: 6,
        }
    }

    pub fn run10(seed_prefix: &str) -> EnvConfig {
        EnvConfig { actions: 640, discard_menu: true, ..EnvConfig::run07(seed_prefix) }
    }
}

/// One full observation. `menu_discard*` are present only with `discard_menu`.
#[derive(Clone, Debug, PartialEq)]
pub struct Obs {
    /// Base keys; `global` after ObsCompat and the [232] fix.
    pub base: BaseObs,
    pub hand_summary: [f32; N_HONEST],
    pub menu: Vec<f32>,
    pub menu_high: Vec<f32>,
    pub menu_hidden: Vec<f32>,
    pub menu_discard: Option<Vec<f32>>,
    pub menu_discard_ratio: Option<Vec<f32>>,
}

/// One step's result: `(obs, reward, terminated, truncated, info)`.
pub struct StepOut {
    pub obs: Obs,
    pub reward: f64,
    pub terminated: bool,
    pub truncated: bool,
    pub info: Info,
}

pub struct NativeEnv {
    pub cfg: EnvConfig,
    pub base: BaseEnv,
    pub ws: WrapperState,
    /// `CompatGymEnv._action_table`.
    pub table: Vec<TableEntry>,
    /// RunWrapper `_last_obs`: the base observation after ObsCompat, before the [232] fix.
    last_base: BaseObs,
    /// The bounds behind the current observation (fixtures, the oracle).
    pub bounds: Option<Bounds>,
    /// The discard menu's crc32 seed when it drew for the current observation.
    pub dseed: Option<u32>,
}

impl NativeEnv {
    pub fn new(cfg: EnvConfig) -> NativeEnv {
        let base = BaseEnv::new(&cfg.seed_prefix, cfg.max_steps);
        NativeEnv::with_base(cfg, base)
    }

    pub fn with_base(cfg: EnvConfig, base: BaseEnv) -> NativeEnv {
        NativeEnv {
            cfg,
            base,
            ws: WrapperState::default(),
            table: Vec::new(),
            last_base: BaseObs::default(),
            bounds: None,
            dseed: None,
        }
    }

    fn enumerate(&mut self, done: bool) -> Result<(), ObsError> {
        self.table = if done {
            Vec::new()
        } else {
            let actions = self.cfg.actions;
            let (game, mask, rng) = self.base.table_inputs()?;
            table::enumerate(game, mask, game.gs.phase, rng, actions)?
        };
        Ok(())
    }

    /// `env.reset(seed=...)` through the whole stack.
    pub fn reset(&mut self, seed: Option<u128>) -> Result<(Obs, Info), ObsError> {
        // CompatGymEnv.reset: RNG (inside BaseEnv::reset), obs_compat.new_episode, base reset, table, obs, apply.
        self.ws.obs_compat.new_episode();
        self.base.reset(seed)?;
        self.enumerate(false)?;
        let mut obs = BaseObs::default();
        self.base.encode(&mut obs)?;
        self.ws.obs_compat.apply(&mut obs.global, self.base.game()?, None, None)?;
        let info: Info = vec![("action_mask".into(), InfoValue::BoolArray(prefix_mask(self.table.len(), self.cfg.actions)))];
        // RunWrapper.reset
        self.ws.run.reset(self.base.game()?);
        self.last_base = obs;
        // HandSummaryWrapper.reset
        self.ws.score_check = obscompat::ScoreCheck::default();
        self.ws.memo.reset();
        let out = self.augment()?;
        Ok((out, info))
    }

    /// `env.step(a)` through the whole stack.
    pub fn step(&mut self, a: usize) -> Result<StepOut, ObsError> {
        // HandSummaryWrapper.step: the pending check and the memo, before the step.
        let pending = obscompat::pending_check(&self.ws.scored, &self.table, a, self.base.game()?);
        if a < self.table.len() {
            self.ws.memo.before_step(self.base.game()?, &self.table[a])?;
        }
        // RunWrapper.step
        let (reward, terminated, truncated, mut info) = if a >= self.table.len() {
            let table_len = self.table.len();
            let (r, info) = self.ws.run.dead_end(self.base.game()?, a, table_len, &self.base);
            (r, false, true, info)
        } else {
            let entry = self.table[a].clone();
            self.ws.run.before_step(&entry);
            // CompatGymEnv.step
            let st = self.base.step(&entry)?;
            self.enumerate(st.terminated || st.truncated)?;
            let mut obs = BaseObs::default();
            self.base.encode(&mut obs)?;
            let prev = self.base.prev_state;
            self.ws.obs_compat.apply(&mut obs.global, self.base.game()?, prev.as_ref(), Some(entry.action_type))?;
            let mut info = self.base.step_info(&st, prefix_mask(self.table.len(), self.cfg.actions));
            self.last_base = obs;
            let (r, term, trunc) = self.ws.run.after_step(self.base.game()?, st.terminated, st.truncated, &mut info);
            (r, term, trunc, info)
        };
        // HandSummaryWrapper: the score check, or the counters at the episode end.
        if let Some(p) = &pending {
            obscompat::record_check(p, self.base.game()?, &mut self.ws.score_check, &mut info)?;
        } else if terminated || truncated {
            obscompat::score_counters_info(&self.ws.score_check, &mut info);
        }
        let obs = self.augment()?;
        Ok(StepOut { obs, reward, terminated, truncated, info })
    }

    /// `_augment_honest(obs, cache, phase)` on the last base observation.
    fn augment(&mut self) -> Result<Obs, ObsError> {
        let a = self.cfg.actions;
        let game = self.base.game()?;
        let phase = game.gs.phase;
        let mut base = self.last_base.clone();
        let mut glob: [f32; D_GLOBAL] = base.global;
        hide_in_base_obs(&mut glob, game);
        base.global = glob;
        let bounds = bounds::score_bounds(game, phase)?;
        self.ws.scored = bounds
            .as_ref()
            .map(|b| b.entries.iter().map(|e| (e.combo.clone(), (e.low, e.high))).collect())
            .unwrap_or_default();
        let mut hand_summary = [0.0f32; N_HONEST];
        honest::hand_summary(game, phase, bounds.as_ref(), &mut hand_summary)?;
        let (mut menu, mut menu_high, mut menu_hidden) = (vec![0.0f32; a], vec![0.0f32; a], vec![0.0f32; a]);
        menus::compute_honest_menus(&self.table, bounds.as_ref(), game, &mut menu, &mut menu_high, &mut menu_hidden)?;
        let (mut md, mut mr) = (None, None);
        self.dseed = None;
        if self.cfg.discard_menu {
            let (mut p, mut r) = (vec![0.0f32; a], vec![0.0f32; a]);
            self.dseed = discard::compute_discard_menu(
                game,
                phase,
                bounds.as_ref(),
                &self.table,
                self.cfg.discard_draws,
                &self.ws.memo,
                &mut p,
                &mut r,
            )?;
            md = Some(p);
            mr = Some(r);
        }
        self.bounds = bounds;
        Ok(Obs { base, hand_summary, menu, menu_high, menu_hidden, menu_discard: md, menu_discard_ratio: mr })
    }

    /// `env.action_masks()` (RunWrapper's).
    pub fn action_masks(&self) -> Vec<bool> {
        table::wrapper_mask(&self.table, self.base.mask().forced_card, self.cfg.actions)
    }

    /// `(t, e, cards)` per table entry.
    pub fn table_tuples(&self) -> &[TableEntry] {
        &self.table
    }
}

/// Insert or replace one info key (re-exported for the pieces).
pub fn set_info(info: &mut Info, key: &str, v: InfoValue) {
    info_set(info, key, v);
}
