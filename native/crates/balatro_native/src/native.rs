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
use crate::nprng::NpRng;
use crate::obscompat::{self, hide_in_base_obs};
use crate::public::{self, ObsVersion};
use crate::shop::{self, OverCap};
use crate::state::WrapperState;
use crate::table;
use crate::types::{ACTIONS_V3, Bounds, D_GLOBAL, HAND_CAPS, HAND_ROWS_V31, Info, InfoValue, N_HONEST, ObsError, TableEntry, info_set};
use jackdaw_core::state::Phase;

/// SwapJokersLeft, the one action type `step_scripted` plays (shop26 Stage C, AO1's moves).
pub const SWAP_JOKERS_LEFT: u8 = 15;

/// v3 build plan 2.5: the reward mode. `Legacy` (the default) is today's reward; `V3` pays the blind ladder
/// (`obscompat::REWARD_V3`).
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Hash)]
pub enum RewardMode {
    #[default]
    Legacy,
    V3,
}

impl RewardMode {
    /// `balatro_wrappers.check_reward_mode`: "legacy" or "v3", else the Python ValueError's message.
    pub fn parse(s: &str) -> Result<RewardMode, String> {
        match s {
            "legacy" => Ok(RewardMode::Legacy),
            "v3" => Ok(RewardMode::V3),
            _ => Err(format!("reward_mode must be one of ('legacy', 'v3'), got {}", public::py_repr(s))),
        }
    }

    pub fn name(self) -> &'static str {
        match self {
            RewardMode::Legacy => "legacy",
            RewardMode::V3 => "v3",
        }
    }

    /// The mode's reward terms (`balatro_wrappers.REWARD_TABLES[mode]`).
    pub fn table(self) -> &'static obscompat::RewardTable {
        match self {
            RewardMode::Legacy => &obscompat::REWARD_LEGACY,
            RewardMode::V3 => &obscompat::REWARD_V3,
        }
    }
}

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
    /// shop02/shop03 (piece S): `shop_actions=True` adds `obs["shop_actions"]` (`rust_shop_view.ShopActionsWrapper`).
    pub shop_actions: bool,
    /// `shop_cap` (None: `N_ROWS` = 32, `evaluate.make_env`'s `shop_cap or N_ROWS`).
    pub shop_cap: Option<usize>,
    /// shop08 (`shop_swaps=True`): SwapJokersLeft legal in the shop (`table::swap_mask`) and a 63rd `SWAP` column in
    /// the shop rows (`shop::describe`). Off: every mask and row as before.
    pub shop_swaps: bool,
    /// shop09: `obs_version` ("v1" default; "v2" = `public.rs`, the mirror of `scripts/public_view.py`). V1 runs the
    /// pre-shop09 code path unchanged; V2 adds the gates, scatters and S9 (the table RNG reseeded at every reset).
    /// V3 (v3 build plan 2.1) runs V2's public path plus the v3 shapes: 8 jokers, 4 consumables, the `v3` key and
    /// the reference-stored shop keys (`shop_base`, `shop_cards`, `shop_refs`, build plan 2.2) instead of `shop_actions`.
    pub obs_version: ObsVersion,
    /// v3 build plan 2.5: the reward mode (Legacy default).
    pub reward_mode: RewardMode,
    /// v3 build plan 2.4: agent actions per shop visit before only the exit is legal (None: no cap).
    pub shop_visit_cap: Option<u32>,
    /// v3.1 (`notes/decisions/v3/v31/build_plan.md` section 2): hand rows kept, 8 (v3.0, the default) or 32 (obs v3
    /// only), which also adds the `hand_refs` key.
    pub hand_cap: usize,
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
            shop_actions: false,
            shop_cap: None,
            shop_swaps: false,
            obs_version: ObsVersion::V1,
            reward_mode: RewardMode::Legacy,
            shop_visit_cap: None,
            hand_cap: 8,
        }
    }

    pub fn run10(seed_prefix: &str) -> EnvConfig {
        EnvConfig { actions: 640, discard_menu: true, ..EnvConfig::run07(seed_prefix) }
    }

    /// shop02/shop03: run10 plus `shop_actions=True`.
    pub fn shop03(seed_prefix: &str) -> EnvConfig {
        EnvConfig { shop_actions: true, ..EnvConfig::run10(seed_prefix) }
    }

    /// The shop rows' cap: `shop_cap or N_ROWS` (Python's `or`: 0 also means the default). Not used under v3.
    pub fn shop_rows(&self) -> usize {
        match self.shop_cap {
            Some(c) if c > 0 => c,
            _ => shop::N_ROWS,
        }
    }

    /// Entity rows kept per array: the obs version's, with the hand at `hand_cap`.
    pub fn max_counts(&self) -> [usize; 5] {
        let mut caps = self.obs_version.max_counts();
        caps[0] = self.hand_cap;
        caps
    }

    /// v3.1: `hand_cap=32` (32 hand rows and the `hand_refs` key).
    pub fn hand_refs(&self) -> bool {
        self.hand_cap == HAND_ROWS_V31
    }

    /// RunWrapper's episode rules (reward mode and visit cap).
    pub fn rules(&self) -> obscompat::Rules {
        obscompat::Rules { reward: self.reward_mode, visit_cap: self.shop_visit_cap }
    }

    /// Constructor checks shared by `NativeEnv` and `NativeVecEnv` (the Python route raises the same messages).
    pub fn check(&self) -> Result<(), String> {
        if self.obs_version == ObsVersion::V3 && self.shop_swaps {
            return Err("obs v3 refuses shop_swaps (column 62 is BUYUSE under v3; swaps stay masked)".into());
        }
        if self.obs_version == ObsVersion::V3 && self.shop_cap.is_some_and(|c| c > 0) {
            return Err("obs v3 has no shop row cap (shop_base/shop_cards/shop_refs, build plan 2.2); leave shop_cap unset".into());
        }
        if self.obs_version == ObsVersion::V3 && self.actions != ACTIONS_V3 {
            return Err(format!("obs v3 needs actions={ACTIONS_V3} (v3_shapes.ACTIONS_V3), got {}", self.actions));
        }
        if !HAND_CAPS.contains(&self.hand_cap) {
            return Err(format!("hand_cap must be one of {HAND_CAPS:?}, got {}", self.hand_cap));
        }
        if self.hand_cap != 8 && self.obs_version != ObsVersion::V3 {
            return Err(format!("hand_cap={} needs obs v3 (v3.1 build plan 2)", self.hand_cap));
        }
        if self.shop_visit_cap == Some(0) {
            return Err("shop_visit_cap must be None or at least 1".into());
        }
        Ok(())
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
    /// `shop_actions` (`shop_rows() * 62`, row-major), present only with `shop_actions` under v1/v2.
    pub shop_actions: Option<Vec<f32>>,
    /// obs v3 with `shop_actions`: `shop_base`, `shop_cards`, `shop_refs` (build plan 2.2).
    pub shop_refs: Option<shop::ShopRefs>,
    /// obs v3: the `v3` key (`D_V3` = 185 floats, build plan 2.1, `public::v3_key`), present only under v3.
    pub v3: Option<Vec<f32>>,
    /// v3.1 `hand_cap=32`: `hand_refs` (436 x 6, `table::hand_refs_v31`).
    pub hand_refs: Option<Vec<f32>>,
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
    /// `ShopActionsWrapper.over_cap` (piece S; per episode).
    pub over_cap: OverCap,
    /// obs v3 (build plan 2.2): states whose table was subsampled this episode (`CompatGymEnv.table_subsampled`).
    pub subsampled: i64,
    /// obs v3: shop-phase observations with a shop entry left without a ref (`ShopActionsWrapper.ref_overflow`).
    pub ref_overflow: i64,
    /// v3.1 `hand_cap=32`: observations with a play/discard card past the 32 hand rows (the sentinel 33) this episode
    /// (`HandSummaryWrapper.hand_ref_overflow`).
    pub hand_ref_overflow: i64,
    /// The step cap the env was built with; `step_scripted` raises `base.max_steps` and `reset` restores this.
    cap: u64,
}

impl NativeEnv {
    pub fn new(cfg: EnvConfig) -> NativeEnv {
        let base = BaseEnv::new(&cfg.seed_prefix, cfg.max_steps);
        NativeEnv::with_base(cfg, base)
    }

    pub fn with_base(cfg: EnvConfig, base: BaseEnv) -> NativeEnv {
        let cap = base.max_steps;
        let last_base = BaseObs::with_caps(cfg.max_counts());
        NativeEnv {
            cfg,
            base,
            cap,
            ws: WrapperState::default(),
            table: Vec::new(),
            last_base,
            bounds: None,
            dseed: None,
            over_cap: OverCap::default(),
            subsampled: 0,
            ref_overflow: 0,
            hand_ref_overflow: 0,
        }
    }

    /// A zeroed base observation with this env's entity caps.
    fn blank_base(&self) -> BaseObs {
        BaseObs::with_caps(self.cfg.max_counts())
    }

    fn enumerate(&mut self, done: bool) -> Result<(), ObsError> {
        self.table = if done {
            Vec::new()
        } else {
            let actions = self.cfg.actions;
            let v3 = self.cfg.obs_version == ObsVersion::V3;
            let (game, mask, rng) = self.base.table_inputs()?;
            if v3 {
                // build plan 2.2, 2.4: RerollBoss and BuyAndUse; PlayHand/Discard never subsampled
                let (table, subsampled) = table::enumerate_v3(game, mask, game.gs.phase, rng, actions)?;
                self.subsampled += i64::from(subsampled);
                table
            } else {
                table::enumerate(game, mask, game.gs.phase, rng, actions)?
            }
        };
        Ok(())
    }

    /// `env.reset(seed=...)` through the whole stack.
    pub fn reset(&mut self, seed: Option<u128>) -> Result<(Obs, Info), ObsError> {
        // CompatGymEnv.reset: RNG (inside BaseEnv::reset), obs_compat.new_episode, base reset, table, obs, apply.
        self.ws.obs_compat.new_episode();
        self.subsampled = 0;
        self.base.max_steps = self.cap; // shop26 Stage C: undo the scripted steps' cap raises (unchanged without them)
        self.base.reset(seed)?;
        if self.cfg.obs_version.is_public() {
            // shop09 S9 (`compat_env.CompatGymEnv.reset`): one constant at every reset, seeded or not (the vector's
            // autoreset included), never the deal; the game seed logic is unchanged.
            self.base.np_rng = NpRng::default_rng(public::S9_SEED);
        }
        self.enumerate(false)?;
        let mut obs = self.blank_base();
        self.base.encode(&mut obs)?;
        self.ws.obs_compat.apply(&mut obs.global, self.base.game()?, None, None)?;
        let info: Info = vec![("action_mask".into(), InfoValue::BoolArray(prefix_mask(self.table.len(), self.cfg.actions)))];
        // RunWrapper.reset
        self.ws.run.reset(self.base.game()?)?;
        self.last_base = obs;
        // HandSummaryWrapper.reset
        self.ws.score_check = obscompat::ScoreCheck::default();
        self.ws.memo.reset();
        self.hand_ref_overflow = 0;
        let mut out = self.augment()?;
        // ShopActionsWrapper.reset: the counter cleared after the inner reset, then _augment.
        self.over_cap = OverCap::default();
        self.ref_overflow = 0;
        self.augment_shop(&mut out)?;
        Ok((out, info))
    }

    /// `env.step(a)` through the whole stack.
    pub fn step(&mut self, a: usize) -> Result<StepOut, ObsError> {
        self.step_with(a, false)
    }

    /// shop26 Stage C (`stageC_prereg.md` section 3): one scripted SwapJokersLeft at table index `a`, moving the joker
    /// whose `sort_id` is `sort_id` one place left, as the evaluation route's AO executor plays it
    /// (`joker_order_rule.play_moves`: the inner cap raised by one, then `env.step(a)` with `RunWrapper.scripted` set).
    /// The whole `step` stack runs (memo, ObsCompat with the swap's action type, table enumeration and its RNG,
    /// observation, shop rows, over-cap counter) except RunWrapper's agent-step and action counts, and the reward
    /// starts at 0 instead of `R_STEP`. `base.max_steps` is raised by one first, so the step does not use the cap.
    /// Fails closed (an error; the caller stops): not a live shop, `a` outside the table or the base (prefix) mask,
    /// not SwapJokersLeft, a different joker at the entry's index, or, after the step, the joker not one place left,
    /// a nonzero reward, or an episode end.
    pub fn step_scripted(&mut self, a: usize, sort_id: u32) -> Result<StepOut, ObsError> {
        let fail = |what: String| ObsError::State(format!("step_scripted({a}, sort_id {sort_id}): {what}"));
        let game = self.base.game()?;
        if game.gs.phase != Phase::Shop {
            return Err(fail(format!("phase {} is not shop", game.gs.phase.name())));
        }
        let n = self.table.len();
        if a >= n.min(self.cfg.actions) {
            return Err(fail(format!("index outside the base mask (table {n}, actions {})", self.cfg.actions)));
        }
        let entry = &self.table[a];
        if entry.action_type != SWAP_JOKERS_LEFT {
            return Err(fail(format!("action type {} is not SwapJokersLeft", entry.action_type)));
        }
        let i = entry.entity.ok_or_else(|| fail("SwapJokersLeft without an entity".into()))? as usize;
        let held = game.gs.areas.jokers().get(i).map(|c| c.sort_id);
        if i == 0 || held != Some(sort_id) {
            return Err(fail(format!("joker {i} has sort_id {held:?}")));
        }
        self.base.max_steps += 1;
        let out = match self.step_with(a, true) {
            Ok(out) => out,
            Err(e) => {
                self.base.max_steps -= 1;
                return Err(e);
            }
        };
        let moved = self.base.game()?.gs.areas.jokers().get(i - 1).map(|c| c.sort_id);
        if moved != Some(sort_id) {
            return Err(fail(format!("after the step joker {} has sort_id {moved:?}", i - 1)));
        }
        if out.reward != 0.0 || out.terminated || out.truncated {
            return Err(fail(format!("reward {}, terminated {}, truncated {}", out.reward, out.terminated, out.truncated)));
        }
        Ok(out)
    }

    fn step_with(&mut self, a: usize, scripted: bool) -> Result<StepOut, ObsError> {
        // HandSummaryWrapper.step: the pending check and the memo, before the step.
        let pending = obscompat::pending_check(&self.ws.scored, &self.table, a, self.base.game()?);
        if a < self.table.len() {
            self.ws.memo.before_step(self.base.game()?, &self.table[a])?;
        }
        // RunWrapper.step
        let rules = self.cfg.rules();
        let (reward, terminated, truncated, mut info) = if a >= self.table.len() {
            let table_len = self.table.len();
            self.ws.run.dead_end(rules, self.base.game()?, a, table_len, &self.base)?
        } else {
            let entry = self.table[a].clone();
            if !scripted {
                self.ws.run.before_step(&entry, self.base.game()?.gs.phase, rules);
            }
            // CompatGymEnv.step
            let st = self.base.step(&entry)?;
            self.enumerate(st.terminated || st.truncated)?;
            let mut obs = self.blank_base();
            self.base.encode(&mut obs)?;
            let prev = self.base.prev_state;
            self.ws.obs_compat.apply(&mut obs.global, self.base.game()?, prev.as_ref(), Some(entry.action_type))?;
            let mut info = self.base.step_info(&st, prefix_mask(self.table.len(), self.cfg.actions));
            self.last_base = obs;
            let game = self.base.game()?;
            let (r, term, trunc) = if scripted {
                self.ws.run.after_scripted_step(rules, game, prev.as_ref(), st.terminated, st.truncated, &mut info)?
            } else {
                self.ws.run.after_step(rules, game, prev.as_ref(), st.terminated, st.truncated, &mut info)?
            };
            (r, term, trunc, info)
        };
        // HandSummaryWrapper: the score check, or the counters at the episode end.
        if let Some(p) = &pending {
            obscompat::record_check(p, self.base.game()?, &mut self.ws.score_check, &mut info)?;
        } else if terminated || truncated {
            obscompat::score_counters_info(&self.ws.score_check, &mut info);
        }
        let mut obs = self.augment()?;
        if self.cfg.hand_refs() && (terminated || truncated) {
            info_set(&mut info, "hand/ref_overflow", InfoValue::int(self.hand_ref_overflow));
        }
        // ShopActionsWrapper.step: _augment, then the over-cap counts at the episode end.
        if self.augment_shop(&mut obs)? && (terminated || truncated) {
            if self.cfg.obs_version == ObsVersion::V3 {
                info_set(&mut info, "shop/ref_overflow", InfoValue::int(self.ref_overflow));
                info_set(&mut info, "table/subsampled", InfoValue::int(self.subsampled));
            } else {
                info_set(&mut info, "shop/table_over_cap/shop", InfoValue::int(self.over_cap.shop));
                info_set(&mut info, "shop/table_over_cap/pack_opening", InfoValue::int(self.over_cap.pack_opening));
            }
        }
        Ok(StepOut { obs, reward, terminated, truncated, info })
    }

    /// G9 injection (W3, `build/inject_steps.py`, additive): replace the live game's state with `snapshot_text` the
    /// way `_core.Game.replace_state(text)` does (same phase required; the runtime kept), then refresh the stack with
    /// the calls the Python side's `py_refresh` makes after its own `replace_state`:
    /// BalatroEnvironment `_state = env_view(...)` (here `BaseEnv::set_game`: mask and `StateSummary`), CompatGymEnv
    /// `_enumerate_actions` (table RNG draws), `_build_obs`, `obs_compat.apply(glob, game)` with the reset defaults
    /// (`prev_state=None, action_type=None`), RunWrapper `_last_obs = obs`, HandSummaryWrapper `_augment`,
    /// ShopActionsWrapper `_augment`. Counters, the episode stats, RunWrapper's fields, the memo, the score check and
    /// `over_cap`'s earlier counts are left as they are (the over-cap counter may count this observation, as `_augment`
    /// does). Not a training path.
    pub fn inject_snapshot(&mut self, snapshot_text: &str) -> Result<Obs, ObsError> {
        let v: serde_json::Value =
            serde_json::from_str(snapshot_text).map_err(|e| ObsError::Value(format!("snapshot: bad JSON: {e}")))?;
        let mut g = self.base.game()?.clone();
        crate::engine::replace_state(&mut g, &v)?;
        self.base.set_game(g);
        self.enumerate(false)?;
        let mut obs = self.blank_base();
        self.base.encode(&mut obs)?;
        self.ws.obs_compat.apply(&mut obs.global, self.base.game()?, None, None)?;
        self.last_base = obs;
        let mut out = self.augment()?;
        self.augment_shop(&mut out)?;
        Ok(out)
    }

    /// `_augment_honest(obs, cache, phase)` on the last base observation.
    fn augment(&mut self) -> Result<Obs, ObsError> {
        if self.cfg.obs_version.is_public() {
            return self.augment_v2();
        }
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
            .map(|b| b.entries.iter().map(|e| (e.combo.clone(), (e.low.clone(), e.high.clone()))).collect())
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
        Ok(Obs { base, hand_summary, menu, menu_high, menu_hidden, menu_discard: md, menu_discard_ratio: mr, shop_actions: None, shop_refs: None, v3: None, hand_refs: None })
    }

    /// obs v2 (and v3, which adds the `v3` key): `HandSummaryWrapper._augment_v2(obs, cache, phase)` (`scripts/hand_features.py`) on the last base
    /// observation, in its order: `hide_in_base_obs`; the gates F and J, the fail-closed check (an error whose message
    /// starts with `FaceDownOutsideGate`) and the score suppression; the base scatter (global, hand_card, pack_card);
    /// `score_bounds_v2` (computed even when scores are off, as Python does, so its errors surface alike); `_scored`
    /// only when scores are allowed (H7: the one state update); the summary, the menus (score menus zeroed when not
    /// allowed, `menu_hidden` kept) and the discard menu (only when allowed and F is off).
    fn augment_v2(&mut self) -> Result<Obs, ObsError> {
        let a = self.cfg.actions;
        let game = self.base.game()?;
        let phase = game.gs.phase;
        let mut base = self.last_base.clone();
        let mut glob: [f32; D_GLOBAL] = base.global;
        hide_in_base_obs(&mut glob, game);
        base.global = glob;
        let g = public::gates(game)?;
        // v3 (build plan 2.3): the gates key on hidden cards actually present (`public::hidden_mode`)
        let mode = (self.cfg.obs_version == ObsVersion::V3).then(|| public::hidden_mode(game));
        match mode {
            Some(m) => public::scatter_base_v3(&mut base, game, m)?,
            None => public::scatter_base(&mut base, game, g.f_on)?,
        }
        let bounds = bounds::score_bounds_v2(game, phase)?;
        self.ws.scored = match (&bounds, g.allowed) {
            (Some(b), true) => b.entries.iter().map(|e| (e.combo.clone(), (e.low.clone(), e.high.clone()))).collect(),
            _ => Default::default(),
        };
        let mut hand_summary = [0.0f32; N_HONEST];
        honest::hand_summary_v2(game, bounds.as_ref(), g.f_on, g.allowed, &mut hand_summary)?;
        if let Some(m) = mode {
            public::tallies_v3(&mut hand_summary, game, m)?;
        }
        let (mut menu, mut menu_high, mut menu_hidden) = (vec![0.0f32; a], vec![0.0f32; a], vec![0.0f32; a]);
        menus::compute_honest_menus(&self.table, bounds.as_ref(), game, &mut menu, &mut menu_high, &mut menu_hidden)?;
        if !g.allowed {
            menu.fill(0.0);
            menu_high.fill(0.0);
        }
        let (mut md, mut mr) = (None, None);
        self.dseed = None;
        if self.cfg.discard_menu {
            let (mut p, mut r) = (vec![0.0f32; a], vec![0.0f32; a]);
            // v3: the menu runs when no card is hidden, gated on the live discards_left (the memo is kept, not read)
            let live;
            let (open, memo) = match mode {
                Some(m) => {
                    live = discard::DiscardsLeftMemo {
                        value: Some(crate::pyint::PyInt::from_f64(game.gs.current_round.discards_left)?),
                    };
                    (m == public::HiddenMode::Open, &live)
                }
                None => (!g.f_on, &self.ws.memo),
            };
            if g.allowed && open {
                self.dseed = discard::compute_discard_menu_v2(
                    game,
                    phase,
                    bounds.as_ref(),
                    &self.table,
                    self.cfg.discard_draws,
                    memo,
                    &mut p,
                    &mut r,
                )?;
            }
            md = Some(p);
            mr = Some(r);
        }
        self.bounds = bounds;
        let v3 = match mode {
            Some(m) => Some(public::v3_key(game, m)?),
            None => None,
        };
        let hand_refs = if self.cfg.hand_refs() {
            let (refs, overflow) = table::hand_refs_v31(&self.table, phase)?;
            self.hand_ref_overflow += i64::from(overflow);
            Some(refs)
        } else {
            None
        };
        Ok(Obs { base, hand_summary, menu, menu_high, menu_hidden, menu_discard: md, menu_discard_ratio: mr, shop_actions: None, shop_refs: None, v3, hand_refs })
    }

    /// `ShopActionsWrapper._augment` (piece S): count an over-cap shop table, then `obs["shop_actions"]` from the live
    /// game and table. Returns whether the wrapper is on.
    fn augment_shop(&mut self, obs: &mut Obs) -> Result<bool, ObsError> {
        if !self.cfg.shop_actions {
            return Ok(false);
        }
        let game = self.base.game()?;
        if self.cfg.obs_version == ObsVersion::V3 {
            // build plan 2.2: the reference-stored shop keys; an entry left without a ref is counted
            let r = shop::shop_refs_v3(game, &self.table, self.cfg.actions)?;
            self.ref_overflow += i64::from(r.overflow);
            obs.shop_refs = Some(r);
            return Ok(true);
        }
        let cap = self.cfg.shop_rows();
        if shop::SHOP_PHASES.contains(&game.gs.phase) {
            self.over_cap.observe(game.gs.phase, self.table.len(), cap);
        }
        obs.shop_actions = Some(match self.cfg.obs_version {
            ObsVersion::V3 => unreachable!("obs v3 returned above"),
            ObsVersion::V2 => shop::shop_actions_public(game, &self.table, cap, self.cfg.shop_swaps)?,
            ObsVersion::V1 => shop::shop_actions(game, &self.table, cap, self.cfg.shop_swaps)?,
        });
        Ok(true)
    }

    /// `env.action_masks()` (RunWrapper's). With `shop_swaps` the shop08 rule (`table::swap_mask`, before the Python
    /// layer's per-visit cap); it fails closed with an error, never with a restored idle action. Then the v3 visit cap
    /// (`table::visit_cap_mask`): a visit that has used its cap keeps only its exit, if it is legal. The base (prefix) mask that
    /// `step_scripted` checks is not touched.
    pub fn action_masks(&self) -> Result<Vec<bool>, ObsError> {
        let mut mask = self.agent_mask()?;
        if self.cfg.rules().capped(self.ws.run.visit_actions) {
            table::visit_cap_mask(&mut mask, &self.table, self.base.game()?.gs.phase);
        }
        Ok(mask)
    }

    /// The agent mask before the visit cap.
    fn agent_mask(&self) -> Result<Vec<bool>, ObsError> {
        let forced = self.base.mask().forced_card;
        // shop05 crash guard: the consumables' maxima, read only when a card is forced (Cerulean Bell)
        let cons_max = match forced {
            Some(_) => table::consumable_maxes(self.base.game().expect("a forced card implies a live game")),
            None => Vec::new(),
        };
        if !self.cfg.shop_swaps {
            return Ok(table::wrapper_mask(&self.table, forced, self.cfg.actions, &cons_max));
        }
        let phase = self.base.game()?.gs.phase;
        table::swap_mask(&self.table, forced, self.cfg.actions, &cons_max, phase).map_err(ObsError::State)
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
