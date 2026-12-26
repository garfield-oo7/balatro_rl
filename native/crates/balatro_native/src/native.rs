//! `NativeEnv`: the run07/run10 wrapper stack in Python's call order (`evaluate.make_env(honest_menu=True)` and
//! `(honest_menu=True, discard_menu=True, actions=640)`), wiring the base layer (piece A) to the table (E),
//! ObsCompat/reward/info (O), the summary (B), the bounds and menus (C) and the discard menu (D). Thin by design:
//! every computation is in its piece; this file only reproduces the order of the Python layers
//! (`scripts/hand_features.py:260-342`, `scripts/balatro_wrappers.py:214-305`, `scripts/compat_env.py:216-260`).

use crate::bounds;
use crate::discard;
use crate::env::{BaseEnv, BaseObs, prefix_mask};
use crate::hand_moves::{self, HandMoveState, PendingHandMove};
use crate::honest;
use crate::joker_moves::{self, JokerMoveState, PendingMove};
use crate::menus;
use crate::nprng::NpRng;
use crate::obscompat::{self, hide_in_base_obs};
use crate::public::{self, ObsVersion};
use crate::shop::{self, OverCap};
use crate::state::WrapperState;
use crate::table;
use crate::tarot_steps::{self, PendingTarget, TargetSource, TargetStepOutcome, TarotState};
use crate::types::{
    ACTIONS_V3, Bounds, HAND_CAPS, HAND_PENDING_DIM, HAND_ROWS_V31, HMOVE_REF_ROWS, HMOVE_REF_WIDTH, Info, InfoValue,
    MOVE_JOKER_ROWS, MOVE_REF_ROWS, MOVE_REF_WIDTH, N_HONEST, ObsError, PENDING_DIM, SUBSTEP_HAND_MOVE, SUBSTEP_MOVE,
    SUBSTEP_NONE, SUBSTEP_TAROT, TAROT_PENDING_DIM, TableEntry, info_set,
};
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
    /// arm J (`--joker-moves`): 3-step network-learned joker reordering (`Move -> From -> To`) with Rule (d) guard,
    /// `pending` (16), `move_jokers` (16x15), and `move_refs` (32x5). Off by default (obs v3 only).
    pub joker_moves: bool,
    /// arm T (`--tarot-steps`): two-step Tarot/Spectral targeting in packs and hand play, `shop_head` scoring for
    /// held consumables, ordered Death with hand-order restoration, and `tarot_pending` (8). Off by default (obs v3).
    pub tarot_steps: bool,
    /// `--hand-moves` (`MoveCard`): 3-step network-learned hand card reordering (`MoveCard -> From -> To`) with
    /// Rule (d) guard, `hand_pending` (16), and `hmove_refs` (32x5) reusing `shop_cards` (32x15). Off by default (obs v3).
    pub hand_moves: bool,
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
            joker_moves: false,
            tarot_steps: false,
            hand_moves: false,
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
        if self.joker_moves && self.obs_version != ObsVersion::V3 {
            return Err("joker_moves needs obs v3".into());
        }
        if self.tarot_steps && (self.obs_version != ObsVersion::V3 || !self.shop_actions) {
            return Err("tarot_steps needs obs v3 with shop_actions=True".into());
        }
        if self.hand_moves && (self.obs_version != ObsVersion::V3 || !self.shop_actions) {
            return Err("hand_moves needs obs v3 with shop_actions=True".into());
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
    /// `--joker-moves`: `pending` (16 floats), `move_jokers` (16 x 15), `move_refs` (32 x 5).
    pub pending: Option<[f32; PENDING_DIM]>,
    pub move_jokers: Option<Vec<f32>>,
    pub move_refs: Option<Vec<f32>>,
    /// `--tarot-steps`: `tarot_pending` (8 floats).
    pub tarot_pending: Option<[f32; TAROT_PENDING_DIM]>,
    /// `--hand-moves`: `hand_pending` (16 floats), `hmove_refs` (32 x 5).
    pub hand_pending: Option<[f32; HAND_PENDING_DIM]>,
    pub hmove_refs: Option<Vec<f32>>,
}

impl Obs {
    /// Pre-allocated zeroed observation sized for `cfg` (reused across steps in `NativeEnv::obs_buf`).
    pub fn blank(cfg: &EnvConfig) -> Obs {
        let a = cfg.actions;
        let shop_refs = (cfg.shop_actions && cfg.obs_version == ObsVersion::V3).then(|| shop::ShopRefs::blank(a));
        let v3 = (cfg.obs_version == ObsVersion::V3).then(|| vec![0.0f32; crate::types::D_V3]);
        Obs {
            base: BaseObs::with_caps(cfg.max_counts()),
            hand_summary: [0.0f32; N_HONEST],
            menu: vec![0.0f32; a],
            menu_high: vec![0.0f32; a],
            menu_hidden: vec![0.0f32; a],
            menu_discard: cfg.discard_menu.then(|| vec![0.0f32; a]),
            menu_discard_ratio: cfg.discard_menu.then(|| vec![0.0f32; a]),
            shop_actions: None,
            shop_refs,
            v3,
            hand_refs: None,
            pending: cfg.joker_moves.then_some([0.0f32; PENDING_DIM]),
            move_jokers: cfg.joker_moves.then(|| vec![0.0f32; MOVE_JOKER_ROWS * 15]),
            move_refs: cfg.joker_moves.then(|| vec![0.0f32; MOVE_REF_ROWS * MOVE_REF_WIDTH]),
            tarot_pending: cfg.tarot_steps.then_some([0.0f32; TAROT_PENDING_DIM]),
            hand_pending: cfg.hand_moves.then_some([0.0f32; HAND_PENDING_DIM]),
            hmove_refs: cfg.hand_moves.then(|| vec![0.0f32; HMOVE_REF_ROWS * HMOVE_REF_WIDTH]),
        }
    }
}

/// One step's result: `(obs, reward, terminated, truncated, info)`.
pub struct StepOut {
    pub obs: Obs,
    pub reward: f64,
    pub terminated: bool,
    pub truncated: bool,
    pub info: Info,
}

/// Non-observation metadata from [`NativeEnv::step_ref`] (the observation lives in `env.last_obs()`).
pub struct StepMeta {
    pub reward: f64,
    pub terminated: bool,
    pub truncated: bool,
    pub info: Info,
    /// `0 = committing step`, `1 = joker-move substep`, `2 = tarot-target substep`.
    pub substep_kind: u8,
}

pub struct NativeEnv {
    pub cfg: EnvConfig,
    pub base: BaseEnv,
    pub ws: WrapperState,
    /// `CompatGymEnv._action_table`.
    pub table: Vec<TableEntry>,
    /// Recycled `Vec<u32>` card buffers for `self.table` (eliminates ~220 allocs/step in `enumerate`).
    table_pool: Vec<Vec<u32>>,
    /// RunWrapper `_last_obs`: the base observation after ObsCompat, before the [232] fix.
    last_base: BaseObs,
    /// Reusable observation buffer updated in place by `reset_ref` / `step_ref` (eliminates ~105 KB/step alloc+madvise).
    obs_buf: Obs,
    menu_dirty: usize,
    discard_dirty: usize,
    shop_dirty_base: usize,
    shop_dirty_cards: usize,
    shop_dirty_refs: usize,
    /// Cached `Scorer` and combo buffer for `score_bounds_v2`.
    honest_scorer: Option<bounds::Scorer>,
    honest_combos: Vec<crate::combos::SmallCombo>,
    /// Cached `DiscardBatchScorer` and scratch buffers for `compute_discard_menu_v2`.
    discard_scratch: discard::DiscardScratch,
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
    /// `--joker-moves`: observations with a joker past the 16 `move_jokers` rows (or 32 `move_refs`) this episode.
    pub move_ref_overflow: i64,
    /// `--hand-moves`: observations with a hand card past the 32 `shop_cards` / `hmove_refs` slots this episode.
    pub hand_move_ref_overflow: i64,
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
        let obs_buf = Obs::blank(&cfg);
        NativeEnv {
            cfg,
            base,
            cap,
            ws: WrapperState::default(),
            table: Vec::with_capacity(512),
            table_pool: Vec::with_capacity(512),
            last_base,
            obs_buf,
            menu_dirty: 0,
            discard_dirty: 0,
            shop_dirty_base: 0,
            shop_dirty_cards: 0,
            shop_dirty_refs: 0,
            honest_scorer: None,
            honest_combos: Vec::with_capacity(16),
            discard_scratch: discard::DiscardScratch::default(),
            bounds: None,
            dseed: None,
            over_cap: OverCap::default(),
            subsampled: 0,
            ref_overflow: 0,
            hand_ref_overflow: 0,
            move_ref_overflow: 0,
            hand_move_ref_overflow: 0,
        }
    }

    /// Borrow the observation written by the latest `reset_ref` / `step_ref` / `reset` / `step`.
    pub fn last_obs(&self) -> &Obs {
        &self.obs_buf
    }

    /// Number of `shop_refs` rows (0..=actions) written in `self.obs_buf` on the latest step (0 on non-shop steps).
    #[inline]
    pub fn shop_dirty_refs(&self) -> usize {
        self.shop_dirty_refs
    }

    /// `(shop_dirty_base, shop_dirty_cards, shop_dirty_refs)` written in `self.obs_buf` on the latest step.
    #[inline]
    pub fn shop_dirty_counts(&self) -> (usize, usize, usize) {
        (self.shop_dirty_base, self.shop_dirty_cards, self.shop_dirty_refs)
    }

    /// `(menu_dirty, discard_dirty)` active prefix lengths written in `self.obs_buf` on the latest step.
    #[inline]
    pub fn menu_dirty_counts(&self) -> (usize, usize) {
        (self.menu_dirty, self.discard_dirty)
    }

    /// True iff all 5 `menu*` arrays in `self.obs_buf` are identically zero at indices `>= prefix`.
    /// O(1) on normal steps where `menu_dirty <= prefix && discard_dirty <= prefix`.
    #[inline]
    pub fn menu_tail_all_zero(&self, prefix: usize) -> bool {
        if self.menu_dirty <= prefix && self.discard_dirty <= prefix {
            return true;
        }
        let check = |v: &[f32], dirty: usize| -> bool {
            let end = dirty.min(v.len());
            if end <= prefix {
                return true;
            }
            v[prefix..end].iter().all(|&x| x == 0.0)
        };
        if !check(&self.obs_buf.menu, self.menu_dirty)
            || !check(&self.obs_buf.menu_high, self.menu_dirty)
            || !check(&self.obs_buf.menu_hidden, self.menu_dirty)
        {
            return false;
        }
        if let Some(v) = &self.obs_buf.menu_discard
            && !check(v, self.discard_dirty)
        {
            return false;
        }
        if let Some(v) = &self.obs_buf.menu_discard_ratio
            && !check(v, self.discard_dirty)
        {
            return false;
        }
        true
    }

    #[inline]
    fn is_visit_capped(&self, phase: Phase) -> bool {
        obscompat::in_visit(phase) && self.cfg.rules().capped(self.ws.run.visit_actions)
    }

    #[inline]
    fn pending_target(&self) -> Option<&PendingTarget> {
        if self.cfg.tarot_steps {
            self.ws.tarot_steps.as_ref().and_then(|ts| ts.pending.as_ref())
        } else {
            None
        }
    }

    #[inline]
    fn is_tarot_pending(&self) -> bool {
        self.pending_target().is_some()
    }

    #[inline]
    fn is_joker_move_pending(&self) -> bool {
        self.cfg.joker_moves && self.ws.joker_moves.as_ref().is_some_and(|jm| jm.pending != PendingMove::None)
    }

    #[inline]
    fn is_hand_move_pending(&self) -> bool {
        self.cfg.hand_moves && self.ws.hand_moves.as_ref().is_some_and(|hm| hm.pending != PendingHandMove::None)
    }

    fn enumerate(&mut self, done: bool) -> Result<(), ObsError> {
        if done {
            table::recycle_table(&mut self.table, &mut self.table_pool);
        } else if let Some(pt) = self.pending_target().cloned() {
            let game = self.base.game()?;
            pt.fill_substep_table(game, &mut self.table);
        } else if self.is_joker_move_pending() {
            let game = self.base.game()?;
            let jm = self.ws.joker_moves.as_ref().expect("joker_moves state");
            jm.fill_substep_table(game, &mut self.table);
        } else if self.is_hand_move_pending() {
            let game = self.base.game()?;
            let hm = self.ws.hand_moves.as_ref().expect("hand_moves state");
            hm.fill_substep_table(game, &mut self.table);
        } else if self.cfg.joker_moves || self.cfg.hand_moves {
            let phase = self.base.game()?.gs.phase;
            let visit_capped = self.is_visit_capped(phase);
            let can_begin_joker = if self.cfg.joker_moves {
                let game = self.base.game()?;
                let jm = self.ws.joker_moves.get_or_insert_with(JokerMoveState::default);
                jm.sync_with_game(game);
                jm.can_begin(game, visit_capped)
            } else {
                false
            };
            let can_begin_hand = if self.cfg.hand_moves {
                let game = self.base.game()?;
                let hm = self.ws.hand_moves.get_or_insert_with(HandMoveState::default);
                hm.sync_with_game(game);
                hm.can_begin(game, visit_capped)
            } else {
                false
            };
            let reserve = usize::from(can_begin_joker) + usize::from(can_begin_hand);
            let actions = self.cfg.actions - reserve;
            let v3 = self.cfg.obs_version == ObsVersion::V3;
            let tarot = self.cfg.tarot_steps;
            let (game, mask, rng) = self.base.table_inputs()?;
            let subsampled = table::enumerate_into_with_tarot(
                game,
                mask,
                game.gs.phase,
                rng,
                actions,
                v3,
                tarot,
                &mut self.table,
                &mut self.table_pool,
            )?;
            if v3 {
                self.subsampled += i64::from(subsampled);
            }
            if can_begin_joker {
                self.table.push(joker_moves::move_begin_entry());
            }
            if can_begin_hand {
                self.table.push(hand_moves::hmove_begin_entry());
            }
        } else {
            let actions = self.cfg.actions;
            let v3 = self.cfg.obs_version == ObsVersion::V3;
            let tarot = self.cfg.tarot_steps;
            let (game, mask, rng) = self.base.table_inputs()?;
            let subsampled = table::enumerate_into_with_tarot(
                game,
                mask,
                game.gs.phase,
                rng,
                actions,
                v3,
                tarot,
                &mut self.table,
                &mut self.table_pool,
            )?;
            if v3 {
                self.subsampled += i64::from(subsampled);
            }
        }
        Ok(())
    }

    /// Best scored-menu ratio in `SelectingHand` (`min(3.0, best_low / need)` when allowed, else `0.0`).
    #[inline]
    fn cur_menu_best(&self) -> f32 {
        let phase = self.base.phase().ok();
        if phase == Some(Phase::SelectingHand) {
            let v = self.obs_buf.hand_summary[0];
            if v.is_finite() && v > 0.0 { v } else { 0.0 }
        } else {
            0.0
        }
    }

    /// Update `pending` and `move_refs` in `self.obs_buf` when `self.cfg.joker_moves` is on.
    fn fill_joker_move_obs(&mut self, observe_best: bool) -> Result<(), ObsError> {
        if !self.cfg.joker_moves {
            return Ok(());
        }
        let other_sub = self.is_tarot_pending() || self.is_hand_move_pending();
        let cur_best = self.cur_menu_best();
        let phase = self.base.game()?.gs.phase;
        let visit_capped = self.is_visit_capped(phase);
        let game = self.base.game()?;
        let jm = self.ws.joker_moves.get_or_insert_with(JokerMoveState::default);
        if observe_best {
            jm.observe_menu_best(cur_best);
        }
        let pending_out = self.obs_buf.pending.as_mut().expect("pending allocated");
        let refs_out = self.obs_buf.move_refs.as_mut().expect("move_refs allocated");
        let overflow = jm.fill_obs(game, &self.table, visit_capped, cur_best, pending_out, refs_out);
        if other_sub {
            // While PendingTarget or PendingHandMove is active, we are not at top-level and MoveJoker is inactive.
            pending_out[0] = 0.0;
            pending_out[1] = 0.0;
            pending_out[2] = 0.0;
            refs_out.fill(0.0);
        }
        if overflow {
            self.move_ref_overflow += 1;
        }
        Ok(())
    }

    /// Update `hand_pending` and `hmove_refs` in `self.obs_buf` when `self.cfg.hand_moves` is on.
    fn fill_hand_move_obs(&mut self, observe_best: bool) -> Result<(), ObsError> {
        if !self.cfg.hand_moves {
            return Ok(());
        }
        let other_sub = self.is_tarot_pending() || self.is_joker_move_pending();
        let cur_best = self.cur_menu_best();
        let phase = self.base.game()?.gs.phase;
        let visit_capped = self.is_visit_capped(phase);
        let game = self.base.game()?;
        let hm = self.ws.hand_moves.get_or_insert_with(HandMoveState::default);
        if observe_best {
            hm.observe_menu_best(cur_best);
        }
        let pending_out = self.obs_buf.hand_pending.as_mut().expect("hand_pending allocated");
        let refs_out = self.obs_buf.hmove_refs.as_mut().expect("hmove_refs allocated");
        let overflow = hm.fill_obs(game, &self.table, visit_capped, cur_best, pending_out, refs_out);
        if other_sub {
            // While PendingTarget or PendingMove is active, we are not at top-level and MoveCard is inactive.
            pending_out[0] = 0.0;
            pending_out[1] = 0.0;
            pending_out[2] = 0.0;
            refs_out.fill(0.0);
        }
        if overflow {
            self.hand_move_ref_overflow += 1;
        }
        Ok(())
    }

    /// Update `tarot_pending` in `self.obs_buf` when `self.cfg.tarot_steps` is on.
    fn fill_tarot_obs(&mut self) {
        if !self.cfg.tarot_steps {
            return;
        }
        let ts = self.ws.tarot_steps.get_or_insert_with(TarotState::default);
        let out = self.obs_buf.tarot_pending.as_mut().expect("tarot_pending allocated");
        ts.fill_obs(out);
    }

    /// Zero out `menu*` dirty spans when entering a pending sub-step.
    fn clear_substep_menus(&mut self) {
        let a = self.cfg.actions;
        if self.menu_dirty > 0 {
            let n = self.menu_dirty.min(a);
            self.obs_buf.menu[..n].fill(0.0);
            self.obs_buf.menu_high[..n].fill(0.0);
            self.obs_buf.menu_hidden[..n].fill(0.0);
            self.menu_dirty = 0;
        }
        if self.discard_dirty > 0 {
            let n = self.discard_dirty.min(a);
            if let Some(p) = self.obs_buf.menu_discard.as_mut() {
                p[..n].fill(0.0);
            }
            if let Some(r) = self.obs_buf.menu_discard_ratio.as_mut() {
                r[..n].fill(0.0);
            }
            self.discard_dirty = 0;
        }
    }

    /// Zero out `menu*` and `shop_refs` dirty spans when entering a pending move sub-step.
    fn clear_substep_menus_and_shop(&mut self) {
        self.clear_substep_menus();
        if let Some(sr) = self.obs_buf.shop_refs.as_mut() {
            if self.shop_dirty_base > 0 {
                sr.base[..self.shop_dirty_base * crate::types::SHOP_BASE_WIDTH_V3].fill(0.0);
                self.shop_dirty_base = 0;
            }
            if self.shop_dirty_cards > 0 {
                sr.cards[..self.shop_dirty_cards * 15].fill(0.0);
                self.shop_dirty_cards = 0;
            }
            if self.shop_dirty_refs > 0 {
                sr.refs[..self.shop_dirty_refs * crate::types::SHOP_REF_WIDTH_V3].fill(0.0);
                self.shop_dirty_refs = 0;
            }
            sr.overflow = false;
        }
    }

    /// Zero out `menu*`, `shop_base`, and `shop_refs` while keeping `shop_cards` populated with live
    /// scrubbed hand cards (used on `--hand-moves` `PickFrom` / `PickTo` sub-steps).
    fn clear_substep_menus_and_shop_keep_cards(&mut self) -> Result<(), ObsError> {
        self.clear_substep_menus();
        if let Some(sr) = self.obs_buf.shop_refs.as_mut() {
            if self.shop_dirty_base > 0 {
                sr.base[..self.shop_dirty_base * crate::types::SHOP_BASE_WIDTH_V3].fill(0.0);
                self.shop_dirty_base = 0;
            }
            if self.shop_dirty_refs > 0 {
                sr.refs[..self.shop_dirty_refs * crate::types::SHOP_REF_WIDTH_V3].fill(0.0);
                self.shop_dirty_refs = 0;
            }
            sr.overflow = false;
            let game = self.base.game()?;
            shop::fill_hand_cards_v3(game, sr, &mut self.shop_dirty_cards)?;
        }
        Ok(())
    }

    /// Execute one `--joker-moves` sub-step (`Move`, `From`, or `To`). Shared by `step_ref_with` and `step_ref_fast`.
    fn step_joker_move_in_place(&mut self, a: usize, fast: bool) -> Result<StepMeta, ObsError> {
        let rules = self.cfg.rules();
        let pending = self.ws.joker_moves.as_ref().map_or(PendingMove::None, |jm| jm.pending);
        match pending {
            PendingMove::None => {
                let phase = self.base.game()?.gs.phase;
                let visit_capped = self.is_visit_capped(phase);
                let game = self.base.game()?;
                let jm = self.ws.joker_moves.get_or_insert_with(JokerMoveState::default);
                if !jm.can_begin(game, visit_capped) {
                    return Err(ObsError::Illegal("joker_moves: Move Joker is not legal in this state".into()));
                }
                jm.pending = PendingMove::PickFrom;
                jm.fill_substep_table(game, &mut self.table);
                self.clear_substep_menus_and_shop();
                self.fill_joker_move_obs(false)?;
                self.fill_hand_move_obs(false)?;
                self.fill_tarot_obs();
                let mut info = Info::new();
                if !fast {
                    info.push(("action_mask".into(), InfoValue::BoolArray(prefix_mask(self.table.len(), self.cfg.actions))));
                    info.push(("substep".into(), InfoValue::Bool(true)));
                    info.push(("substep_kind".into(), InfoValue::int(u32::from(SUBSTEP_MOVE))));
                }
                Ok(StepMeta { reward: 0.0, terminated: false, truncated: false, info, substep_kind: SUBSTEP_MOVE })
            }
            PendingMove::PickFrom => {
                if a >= self.table.len() {
                    let table_len = self.table.len();
                    let (reward, terminated, truncated, mut info) =
                        self.ws.run.dead_end(rules, self.base.game()?, a, table_len, &self.base)?;
                    self.append_move_episode_info(&mut info);
                    self.append_hand_move_episode_info(&mut info);
                    self.append_tarot_episode_info(&mut info);
                    return Ok(StepMeta { reward, terminated, truncated, info, substep_kind: SUBSTEP_NONE });
                }
                let game = self.base.game()?;
                let jm = self.ws.joker_moves.as_mut().expect("joker_moves state");
                if !jm.has_legal_to(game, a) {
                    return Err(ObsError::Illegal(format!("joker_moves: PickFrom slot {a} has no legal target")));
                }
                jm.pending = PendingMove::PickTo { from: a };
                jm.fill_substep_table(game, &mut self.table);
                self.clear_substep_menus_and_shop();
                self.fill_joker_move_obs(false)?;
                self.fill_hand_move_obs(false)?;
                self.fill_tarot_obs();
                let mut info = Info::new();
                if !fast {
                    info.push(("action_mask".into(), InfoValue::BoolArray(prefix_mask(self.table.len(), self.cfg.actions))));
                    info.push(("substep".into(), InfoValue::Bool(true)));
                    info.push(("substep_kind".into(), InfoValue::int(u32::from(SUBSTEP_MOVE))));
                }
                Ok(StepMeta { reward: 0.0, terminated: false, truncated: false, info, substep_kind: SUBSTEP_MOVE })
            }
            PendingMove::PickTo { from } => {
                if a >= self.table.len() {
                    let table_len = self.table.len();
                    let (reward, terminated, truncated, mut info) =
                        self.ws.run.dead_end(rules, self.base.game()?, a, table_len, &self.base)?;
                    self.append_move_episode_info(&mut info);
                    self.append_hand_move_episode_info(&mut info);
                    self.append_tarot_episode_info(&mut info);
                    return Ok(StepMeta { reward, terminated, truncated, info, substep_kind: SUBSTEP_NONE });
                }
                let to = a;
                let cur_best_before = self.cur_menu_best();
                {
                    let game = self.base.game()?;
                    let jm = self.ws.joker_moves.as_ref().expect("joker_moves state");
                    if jm.check_move(game, from, to).is_none() {
                        return Err(ObsError::Illegal(format!("joker_moves: move ({from} -> {to}) is illegal")));
                    }
                }
                self.base.swap_jokers(from, to, fast)?;
                {
                    let game = self.base.game()?;
                    let jm = self.ws.joker_moves.as_mut().expect("joker_moves state");
                    jm.record_commit(game, from, to, cur_best_before);
                }
                self.ws.run.record_joker_move();
                self.enumerate(false)?;
                self.base.encode_with_move_jokers(&mut self.last_base, self.obs_buf.move_jokers.as_deref_mut())?;
                self.ws.obs_compat.reapply_readonly(&mut self.last_base.global, self.base.game()?)?;
                self.augment_in_place()?;
                self.fill_joker_move_obs(true)?;
                self.fill_hand_move_obs(true)?;
                self.fill_tarot_obs();
                self.augment_shop_in_place()?;
                let mut info = Info::new();
                if !fast {
                    info.push(("action_mask".into(), InfoValue::BoolArray(prefix_mask(self.table.len(), self.cfg.actions))));
                    info.push(("substep".into(), InfoValue::Bool(true)));
                    info.push(("substep_kind".into(), InfoValue::int(u32::from(SUBSTEP_MOVE))));
                }
                Ok(StepMeta { reward: 0.0, terminated: false, truncated: false, info, substep_kind: SUBSTEP_MOVE })
            }
        }
    }

    /// Execute one `--hand-moves` sub-step (`MoveCard`, `From`, or `To`). Shared by `step_ref_with` and `step_ref_fast`.
    fn step_hand_move_in_place(&mut self, a: usize, fast: bool) -> Result<StepMeta, ObsError> {
        let rules = self.cfg.rules();
        let pending = self.ws.hand_moves.as_ref().map_or(PendingHandMove::None, |hm| hm.pending);
        match pending {
            PendingHandMove::None => {
                let phase = self.base.game()?.gs.phase;
                let visit_capped = self.is_visit_capped(phase);
                let game = self.base.game()?;
                let hm = self.ws.hand_moves.get_or_insert_with(HandMoveState::default);
                if !hm.can_begin(game, visit_capped) {
                    return Err(ObsError::Illegal("hand_moves: Move Card is not legal in this state".into()));
                }
                hm.pending = PendingHandMove::PickFrom;
                hm.fill_substep_table(game, &mut self.table);
                self.clear_substep_menus_and_shop_keep_cards()?;
                self.fill_joker_move_obs(false)?;
                self.fill_hand_move_obs(false)?;
                self.fill_tarot_obs();
                let mut info = Info::new();
                if !fast {
                    info.push(("action_mask".into(), InfoValue::BoolArray(prefix_mask(self.table.len(), self.cfg.actions))));
                    info.push(("substep".into(), InfoValue::Bool(true)));
                    info.push(("substep_kind".into(), InfoValue::int(u32::from(SUBSTEP_HAND_MOVE))));
                }
                Ok(StepMeta { reward: 0.0, terminated: false, truncated: false, info, substep_kind: SUBSTEP_HAND_MOVE })
            }
            PendingHandMove::PickFrom => {
                if a >= self.table.len() {
                    let table_len = self.table.len();
                    let (reward, terminated, truncated, mut info) =
                        self.ws.run.dead_end(rules, self.base.game()?, a, table_len, &self.base)?;
                    self.append_move_episode_info(&mut info);
                    self.append_hand_move_episode_info(&mut info);
                    self.append_tarot_episode_info(&mut info);
                    return Ok(StepMeta { reward, terminated, truncated, info, substep_kind: SUBSTEP_NONE });
                }
                let game = self.base.game()?;
                let hm = self.ws.hand_moves.as_mut().expect("hand_moves state");
                if !hm.has_legal_to(game, a) {
                    return Err(ObsError::Illegal(format!("hand_moves: PickFrom slot {a} has no legal target")));
                }
                hm.pending = PendingHandMove::PickTo { from: a };
                hm.fill_substep_table(game, &mut self.table);
                self.clear_substep_menus_and_shop_keep_cards()?;
                self.fill_joker_move_obs(false)?;
                self.fill_hand_move_obs(false)?;
                self.fill_tarot_obs();
                let mut info = Info::new();
                if !fast {
                    info.push(("action_mask".into(), InfoValue::BoolArray(prefix_mask(self.table.len(), self.cfg.actions))));
                    info.push(("substep".into(), InfoValue::Bool(true)));
                    info.push(("substep_kind".into(), InfoValue::int(u32::from(SUBSTEP_HAND_MOVE))));
                }
                Ok(StepMeta { reward: 0.0, terminated: false, truncated: false, info, substep_kind: SUBSTEP_HAND_MOVE })
            }
            PendingHandMove::PickTo { from } => {
                if a >= self.table.len() {
                    let table_len = self.table.len();
                    let (reward, terminated, truncated, mut info) =
                        self.ws.run.dead_end(rules, self.base.game()?, a, table_len, &self.base)?;
                    self.append_move_episode_info(&mut info);
                    self.append_hand_move_episode_info(&mut info);
                    self.append_tarot_episode_info(&mut info);
                    return Ok(StepMeta { reward, terminated, truncated, info, substep_kind: SUBSTEP_NONE });
                }
                let to = a;
                let cur_best_before = self.cur_menu_best();
                {
                    let game = self.base.game()?;
                    let hm = self.ws.hand_moves.as_ref().expect("hand_moves state");
                    if hm.check_move(game, from, to).is_none() {
                        return Err(ObsError::Illegal(format!("hand_moves: move ({from} -> {to}) is illegal")));
                    }
                }
                self.base.swap_hand(from, to, fast)?;
                {
                    let game = self.base.game()?;
                    let hm = self.ws.hand_moves.as_mut().expect("hand_moves state");
                    hm.record_commit(game, from, to, cur_best_before);
                }
                self.ws.run.record_hand_move();
                self.enumerate(false)?;
                self.base.encode_with_move_jokers(&mut self.last_base, self.obs_buf.move_jokers.as_deref_mut())?;
                self.ws.obs_compat.reapply_readonly(&mut self.last_base.global, self.base.game()?)?;
                self.augment_in_place()?;
                self.fill_joker_move_obs(true)?;
                self.fill_hand_move_obs(true)?;
                self.fill_tarot_obs();
                self.augment_shop_in_place()?;
                let mut info = Info::new();
                if !fast {
                    info.push(("action_mask".into(), InfoValue::BoolArray(prefix_mask(self.table.len(), self.cfg.actions))));
                    info.push(("substep".into(), InfoValue::Bool(true)));
                    info.push(("substep_kind".into(), InfoValue::int(u32::from(SUBSTEP_HAND_MOVE))));
                }
                Ok(StepMeta { reward: 0.0, terminated: false, truncated: false, info, substep_kind: SUBSTEP_HAND_MOVE })
            }
        }
    }

    /// Execute one `--tarot-steps` step: begin, intermediate target selection, or committing final target / Done.
    fn step_tarot_in_place(&mut self, a: usize, fast: bool) -> Result<StepMeta, ObsError> {
        let rules = self.cfg.rules();
        if let Some(pt) = self.pending_target().cloned() {
            if a >= self.table.len() {
                let table_len = self.table.len();
                let (reward, terminated, truncated, mut info) =
                    self.ws.run.dead_end(rules, self.base.game()?, a, table_len, &self.base)?;
                self.append_move_episode_info(&mut info);
                self.append_hand_move_episode_info(&mut info);
                self.append_tarot_episode_info(&mut info);
                return Ok(StepMeta { reward, terminated, truncated, info, substep_kind: SUBSTEP_NONE });
            }
            let outcome = pt.preview_action(self.base.game()?, a)?;
            match outcome {
                TargetStepOutcome::Continue(new_picked) => {
                    {
                        let ts = self.ws.tarot_steps.as_mut().expect("tarot_steps state");
                        ts.ep_target_steps += 1;
                        if let Some(p) = ts.pending.as_mut() {
                            p.picked = new_picked;
                        }
                    }
                    let pt_now = self.pending_target().expect("pending target").clone();
                    let game = self.base.game()?;
                    pt_now.fill_substep_table(game, &mut self.table);
                    self.clear_substep_menus();
                    self.fill_joker_move_obs(false)?;
                    self.fill_hand_move_obs(false)?;
                    self.fill_tarot_obs();
                    self.augment_shop_in_place()?;
                    let mut info = Info::new();
                    if !fast {
                        info.push(("action_mask".into(), InfoValue::BoolArray(prefix_mask(self.table.len(), self.cfg.actions))));
                        info.push(("substep".into(), InfoValue::Bool(true)));
                        info.push(("substep_kind".into(), InfoValue::int(u32::from(SUBSTEP_TAROT))));
                    }
                    Ok(StepMeta { reward: 0.0, terminated: false, truncated: false, info, substep_kind: SUBSTEP_TAROT })
                }
                TargetStepOutcome::Commit { entry, is_death, death_pair } => {
                    let phase_before = self.base.game()?.gs.phase;
                    let action_type = entry.action_type;
                    let (st, did_reorder) = if let Some((dst_pos, src_pos)) = death_pair {
                        self.base.step_death_ordered(&entry, dst_pos, src_pos, fast)?
                    } else if fast {
                        (self.base.step_in_place(&entry)?, false)
                    } else {
                        (self.base.step(&entry)?, false)
                    };
                    self.ws.run.before_step(&entry, phase_before, rules);
                    {
                        let ts = self.ws.tarot_steps.as_mut().expect("tarot_steps state");
                        ts.pending = None;
                        ts.ep_uses += 1;
                        match pt.source {
                            TargetSource::Pack(_) => ts.ep_pack_uses += 1,
                            TargetSource::Held(_) => ts.ep_held_uses += 1,
                        }
                        if is_death {
                            ts.ep_death_uses += 1;
                            if did_reorder {
                                ts.ep_death_reorders += 1;
                            }
                        }
                    }
                    if self.cfg.joker_moves {
                        let game = self.base.game()?;
                        let jm = self.ws.joker_moves.get_or_insert_with(JokerMoveState::default);
                        jm.reset_decision(game);
                    }
                    if self.cfg.hand_moves {
                        let game = self.base.game()?;
                        let hm = self.ws.hand_moves.get_or_insert_with(HandMoveState::default);
                        hm.reset_decision(game);
                    }
                    self.enumerate(st.terminated || st.truncated)?;
                    self.base.encode_with_move_jokers(&mut self.last_base, self.obs_buf.move_jokers.as_deref_mut())?;
                    let prev = self.base.prev_state;
                    self.ws.obs_compat.apply(&mut self.last_base.global, self.base.game()?, prev.as_ref(), Some(action_type))?;
                    let mut info = if fast {
                        self.base.step_info_fast(&st)
                    } else {
                        self.base.step_info(&st, prefix_mask(self.table.len(), self.cfg.actions))
                    };
                    let game = self.base.game()?;
                    let (reward, terminated, truncated) =
                        self.ws.run.after_step(rules, game, prev.as_ref(), st.terminated, st.truncated, &mut info)?;
                    if terminated || truncated {
                        obscompat::score_counters_info(&self.ws.score_check, &mut info);
                    }
                    self.augment_in_place()?;
                    self.fill_joker_move_obs(true)?;
                    self.fill_hand_move_obs(true)?;
                    self.fill_tarot_obs();
                    if self.cfg.hand_refs() && (terminated || truncated) {
                        info_set(&mut info, "hand/ref_overflow", InfoValue::int(self.hand_ref_overflow));
                    }
                    if terminated || truncated {
                        self.append_move_episode_info(&mut info);
                        self.append_hand_move_episode_info(&mut info);
                        self.append_tarot_episode_info(&mut info);
                    }
                    if self.augment_shop_in_place()? && (terminated || truncated) {
                        if self.cfg.obs_version == ObsVersion::V3 {
                            info_set(&mut info, "shop/ref_overflow", InfoValue::int(self.ref_overflow));
                            info_set(&mut info, "table/subsampled", InfoValue::int(self.subsampled));
                        } else {
                            info_set(&mut info, "shop/table_over_cap/shop", InfoValue::int(self.over_cap.shop));
                            info_set(&mut info, "shop/table_over_cap/pack_opening", InfoValue::int(self.over_cap.pack_opening));
                        }
                    }
                    Ok(StepMeta { reward, terminated, truncated, info, substep_kind: SUBSTEP_NONE })
                }
            }
        } else {
            // Top-level Tarot/Spectral begin entry
            let game = self.base.game()?;
            let entry = self
                .table
                .get(a)
                .ok_or_else(|| ObsError::Illegal(format!("tarot_steps: begin action {a} out of table")))?;
            let pt = tarot_steps::begin_pending_for_entry(game, entry)
                .ok_or_else(|| ObsError::Illegal("tarot_steps: action is not a legal targeting consumable".into()))?;
            {
                let ts = self.ws.tarot_steps.get_or_insert_with(TarotState::default);
                ts.pending = Some(pt.clone());
                ts.ep_target_steps += 1;
            }
            pt.fill_substep_table(game, &mut self.table);
            self.clear_substep_menus();
            self.fill_joker_move_obs(false)?;
            self.fill_hand_move_obs(false)?;
            self.fill_tarot_obs();
            self.augment_shop_in_place()?;
            let mut info = Info::new();
            if !fast {
                info.push(("action_mask".into(), InfoValue::BoolArray(prefix_mask(self.table.len(), self.cfg.actions))));
                info.push(("substep".into(), InfoValue::Bool(true)));
                info.push(("substep_kind".into(), InfoValue::int(u32::from(SUBSTEP_TAROT))));
            }
            Ok(StepMeta { reward: 0.0, terminated: false, truncated: false, info, substep_kind: SUBSTEP_TAROT })
        }
    }

    fn append_tarot_episode_info(&self, info: &mut Info) {
        if !self.cfg.tarot_steps {
            return;
        }
        if let Some(ts) = &self.ws.tarot_steps {
            info_set(info, "tarot/uses", InfoValue::int(ts.ep_uses));
            info_set(info, "tarot/pack_uses", InfoValue::int(ts.ep_pack_uses));
            info_set(info, "tarot/held_uses", InfoValue::int(ts.ep_held_uses));
            info_set(info, "tarot/death_uses", InfoValue::int(ts.ep_death_uses));
            info_set(info, "tarot/death_reorders", InfoValue::int(ts.ep_death_reorders));
            info_set(info, "tarot/target_steps", InfoValue::int(ts.ep_target_steps));
        }
    }

    /// Resolve a chosen action index `a` BEFORE stepping into the committed engine action (for evaluation recorders).
    /// Returns `Ok(None)` for non-committing sub-steps (Move begin, PickFrom, Tarot begin, non-final Target) or
    /// out-of-table actions, and `Ok(Some(TableEntry))` for every committing action (including final Target / Done
    /// reconstructed as `UseConsumable` / `PickPackCard` with its explicit target cards).
    pub fn resolve_action(&self, a: usize) -> Result<Option<TableEntry>, ObsError> {
        if self.cfg.tarot_steps {
            if let Some(pt) = self.pending_target() {
                if a >= self.table.len() {
                    return Ok(None);
                }
                return match pt.preview_action(self.base.game()?, a)? {
                    TargetStepOutcome::Continue(_) => Ok(None),
                    TargetStepOutcome::Commit { entry, .. } => Ok(Some(entry)),
                };
            }
            if let Some(entry) = self.table.get(a)
                && tarot_steps::begin_pending_for_entry(self.base.game()?, entry).is_some()
            {
                return Ok(None);
            }
        }
        if self.cfg.joker_moves {
            let pending = self.ws.joker_moves.as_ref().map_or(PendingMove::None, |jm| jm.pending);
            match pending {
                PendingMove::PickFrom => return Ok(None),
                PendingMove::PickTo { .. } => return Ok(self.table.get(a).cloned()),
                PendingMove::None => {
                    if self.table.get(a).is_some_and(joker_moves::is_move_begin_entry) {
                        return Ok(None);
                    }
                }
            }
        }
        if self.cfg.hand_moves {
            let pending = self.ws.hand_moves.as_ref().map_or(PendingHandMove::None, |hm| hm.pending);
            match pending {
                PendingHandMove::PickFrom => return Ok(None),
                PendingHandMove::PickTo { .. } => return Ok(self.table.get(a).cloned()),
                PendingHandMove::None => {
                    if self.table.get(a).is_some_and(hand_moves::is_hmove_begin_entry) {
                        return Ok(None);
                    }
                }
            }
        }
        Ok(self.table.get(a).cloned())
    }

    fn append_move_episode_info(&self, info: &mut Info) {
        if !self.cfg.joker_moves {
            return;
        }
        info_set(info, "move/ref_overflow", InfoValue::int(self.move_ref_overflow));
        if let Some(jm) = &self.ws.joker_moves {
            info_set(info, "move/moves", InfoValue::int(jm.ep_moves));
            info_set(info, "move/undos", InfoValue::int(jm.ep_undos));
            info_set(info, "move/cap_hits", InfoValue::int(jm.ep_cap_hits));
        }
    }

    fn append_hand_move_episode_info(&self, info: &mut Info) {
        if !self.cfg.hand_moves {
            return;
        }
        info_set(info, "hand_move/ref_overflow", InfoValue::int(self.hand_move_ref_overflow));
        if let Some(hm) = &self.ws.hand_moves {
            info_set(info, "hand_move/moves", InfoValue::int(hm.ep_moves));
            info_set(info, "hand_move/undos", InfoValue::int(hm.ep_undos));
            info_set(info, "hand_move/cap_hits", InfoValue::int(hm.ep_cap_hits));
            info_set(info, "hand_move/plays_after_move", InfoValue::int(hm.ep_plays_after_move));
            info_set(info, "hand_move/play_order_changed", InfoValue::int(hm.ep_play_order_changed));
            info_set(info, "hand_move/held_order_changed", InfoValue::int(hm.ep_held_order_changed));
            info_set(info, "hand_move/score_improved_plays", InfoValue::int(hm.ep_score_improved_plays));
        }
    }

    /// `env.reset(seed=...)` updating `self.obs_buf` in place (zero per-step `Obs` heap allocations).
    pub fn reset_ref(&mut self, seed: Option<u128>) -> Result<(&Obs, Info), ObsError> {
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
        // RunWrapper.reset
        self.ws.run.reset(self.base.game()?)?;
        self.move_ref_overflow = 0;
        self.hand_move_ref_overflow = 0;
        if self.cfg.joker_moves {
            let jm = self.ws.joker_moves.get_or_insert_with(JokerMoveState::default);
            jm.new_episode(self.base.game()?);
        } else {
            self.ws.joker_moves = None;
        }
        if self.cfg.hand_moves {
            let hm = self.ws.hand_moves.get_or_insert_with(HandMoveState::default);
            hm.new_episode(self.base.game()?);
        } else {
            self.ws.hand_moves = None;
        }
        if self.cfg.tarot_steps {
            let ts = self.ws.tarot_steps.get_or_insert_with(TarotState::default);
            ts.new_episode();
        } else {
            self.ws.tarot_steps = None;
        }
        self.enumerate(false)?;
        self.base.encode_with_move_jokers(&mut self.last_base, self.obs_buf.move_jokers.as_deref_mut())?;
        self.ws.obs_compat.apply(&mut self.last_base.global, self.base.game()?, None, None)?;
        let info: Info = vec![("action_mask".into(), InfoValue::BoolArray(prefix_mask(self.table.len(), self.cfg.actions)))];
        // HandSummaryWrapper.reset
        self.ws.score_check = obscompat::ScoreCheck::default();
        self.ws.memo.reset();
        self.hand_ref_overflow = 0;
        self.augment_in_place()?;
        self.fill_joker_move_obs(true)?;
        self.fill_hand_move_obs(true)?;
        self.fill_tarot_obs();
        // ShopActionsWrapper.reset: the counter cleared after the inner reset, then _augment.
        self.over_cap = OverCap::default();
        self.ref_overflow = 0;
        self.augment_shop_in_place()?;
        Ok((&self.obs_buf, info))
    }

    /// Training fast path: `reset_ref` without allocating the unused `info["action_mask"]` bool vec.
    pub fn reset_ref_fast(&mut self, seed: Option<u128>) -> Result<&Obs, ObsError> {
        self.ws.obs_compat.new_episode();
        self.subsampled = 0;
        self.base.max_steps = self.cap;
        self.base.reset(seed)?;
        if self.cfg.obs_version.is_public() {
            self.base.np_rng = NpRng::default_rng(public::S9_SEED);
        }
        self.ws.run.reset(self.base.game()?)?;
        self.move_ref_overflow = 0;
        self.hand_move_ref_overflow = 0;
        if self.cfg.joker_moves {
            let jm = self.ws.joker_moves.get_or_insert_with(JokerMoveState::default);
            jm.new_episode(self.base.game()?);
        } else {
            self.ws.joker_moves = None;
        }
        if self.cfg.hand_moves {
            let hm = self.ws.hand_moves.get_or_insert_with(HandMoveState::default);
            hm.new_episode(self.base.game()?);
        } else {
            self.ws.hand_moves = None;
        }
        if self.cfg.tarot_steps {
            let ts = self.ws.tarot_steps.get_or_insert_with(TarotState::default);
            ts.new_episode();
        } else {
            self.ws.tarot_steps = None;
        }
        self.enumerate(false)?;
        self.base.encode_with_move_jokers(&mut self.last_base, self.obs_buf.move_jokers.as_deref_mut())?;
        self.ws.obs_compat.apply(&mut self.last_base.global, self.base.game()?, None, None)?;
        self.ws.score_check = obscompat::ScoreCheck::default();
        self.ws.memo.reset();
        self.hand_ref_overflow = 0;
        self.augment_in_place()?;
        self.fill_joker_move_obs(true)?;
        self.fill_hand_move_obs(true)?;
        self.fill_tarot_obs();
        self.over_cap = OverCap::default();
        self.ref_overflow = 0;
        self.augment_shop_in_place()?;
        Ok(&self.obs_buf)
    }

    /// `env.reset(seed=...)` through the whole stack.
    pub fn reset(&mut self, seed: Option<u128>) -> Result<(Obs, Info), ObsError> {
        let (_, info) = self.reset_ref(seed)?;
        Ok((self.obs_buf.clone(), info))
    }

    /// `env.step(a)` updating `self.obs_buf` in place (zero per-step `Obs` heap allocations).
    pub fn step_ref(&mut self, a: usize) -> Result<(&Obs, StepMeta), ObsError> {
        let meta = self.step_ref_with(a, false)?;
        Ok((&self.obs_buf, meta))
    }

    /// Training fast path: `step_ref` that skips allocating `info` / `action_mask` on non-terminal steps
    /// while updating all internal wrapper state (`score_check`, `run`, `memo`, `obs_compat`) identically
    /// and emitting every episode-end info key on terminal/truncated/not_ported steps.
    pub fn step_ref_fast(&mut self, a: usize) -> Result<(&Obs, StepMeta), ObsError> {
        if self.cfg.tarot_steps {
            let in_tarot = self.is_tarot_pending();
            let is_tarot_begin = !in_tarot
                && a < self.table.len()
                && tarot_steps::begin_pending_for_entry(self.base.game()?, &self.table[a]).is_some();
            if in_tarot || is_tarot_begin {
                let meta = self.step_tarot_in_place(a, true)?;
                return Ok((&self.obs_buf, meta));
            }
        }
        if self.cfg.joker_moves {
            let in_pending = self.is_joker_move_pending();
            let is_begin = !in_pending && !self.is_hand_move_pending() && a < self.table.len() && joker_moves::is_move_begin_entry(&self.table[a]);
            if in_pending || is_begin {
                let meta = self.step_joker_move_in_place(a, true)?;
                return Ok((&self.obs_buf, meta));
            }
        }
        if self.cfg.hand_moves {
            let in_pending = self.is_hand_move_pending();
            let is_begin = !in_pending && a < self.table.len() && hand_moves::is_hmove_begin_entry(&self.table[a]);
            if in_pending || is_begin {
                let meta = self.step_hand_move_in_place(a, true)?;
                return Ok((&self.obs_buf, meta));
            }
        }
        let pending = obscompat::pending_check(&self.ws.scored, &self.table, a, self.base.game()?);
        if a < self.table.len() {
            self.ws.memo.before_step(self.base.game()?, &self.table[a])?;
        }
        let rules = self.cfg.rules();
        let (reward, terminated, truncated, mut info) = if a >= self.table.len() {
            let table_len = self.table.len();
            self.ws.run.dead_end(rules, self.base.game()?, a, table_len, &self.base)?
        } else {
            let action_type = self.table[a].action_type;
            if self.cfg.hand_moves && action_type == obscompat::PLAY_HAND {
                let cur_best = self.cur_menu_best();
                let cards = self.table[a].cards.as_deref().unwrap_or(&[]);
                let game = self.base.game()?;
                if let Some(hm) = self.ws.hand_moves.as_mut() {
                    hm.record_play_hand_telemetry(game, cards, cur_best);
                }
            }
            self.ws.run.before_step(&self.table[a], self.base.game()?.gs.phase, rules);
            let st = self.base.step_in_place(&self.table[a])?;
            if self.cfg.joker_moves {
                let game = self.base.game()?;
                let jm = self.ws.joker_moves.get_or_insert_with(JokerMoveState::default);
                jm.reset_decision(game);
            }
            if self.cfg.hand_moves {
                let game = self.base.game()?;
                let hm = self.ws.hand_moves.get_or_insert_with(HandMoveState::default);
                hm.reset_decision(game);
            }
            self.enumerate(st.terminated || st.truncated)?;
            self.base.encode_with_move_jokers(&mut self.last_base, self.obs_buf.move_jokers.as_deref_mut())?;
            let prev = self.base.prev_state;
            self.ws.obs_compat.apply(&mut self.last_base.global, self.base.game()?, prev.as_ref(), Some(action_type))?;
            let mut info = self.base.step_info_fast(&st);
            let game = self.base.game()?;
            let (r, term, trunc) = self.ws.run.after_step(rules, game, prev.as_ref(), st.terminated, st.truncated, &mut info)?;
            (r, term, trunc, info)
        };
        if let Some(p) = &pending {
            if terminated || truncated {
                obscompat::record_check(p, self.base.game()?, &mut self.ws.score_check, &mut info)?;
            } else {
                obscompat::record_check_counters_only(p, self.base.game()?, &mut self.ws.score_check)?;
            }
        } else if terminated || truncated {
            obscompat::score_counters_info(&self.ws.score_check, &mut info);
        }
        self.augment_in_place()?;
        self.fill_joker_move_obs(true)?;
        self.fill_hand_move_obs(true)?;
        self.fill_tarot_obs();
        if self.cfg.hand_refs() && (terminated || truncated) {
            info_set(&mut info, "hand/ref_overflow", InfoValue::int(self.hand_ref_overflow));
        }
        if terminated || truncated {
            self.append_move_episode_info(&mut info);
            self.append_hand_move_episode_info(&mut info);
            self.append_tarot_episode_info(&mut info);
        }
        if self.augment_shop_in_place()? && (terminated || truncated) {
            if self.cfg.obs_version == ObsVersion::V3 {
                info_set(&mut info, "shop/ref_overflow", InfoValue::int(self.ref_overflow));
                info_set(&mut info, "table/subsampled", InfoValue::int(self.subsampled));
            } else {
                info_set(&mut info, "shop/table_over_cap/shop", InfoValue::int(self.over_cap.shop));
                info_set(&mut info, "shop/table_over_cap/pack_opening", InfoValue::int(self.over_cap.pack_opening));
            }
        }
        Ok((&self.obs_buf, StepMeta { reward, terminated, truncated, info, substep_kind: SUBSTEP_NONE }))
    }

    /// `env.step(a)` through the whole stack.
    pub fn step(&mut self, a: usize) -> Result<StepOut, ObsError> {
        let meta = self.step_ref_with(a, false)?;
        Ok(StepOut {
            obs: self.obs_buf.clone(),
            reward: meta.reward,
            terminated: meta.terminated,
            truncated: meta.truncated,
            info: meta.info,
        })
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
        let meta = self.step_ref_with(a, scripted)?;
        Ok(StepOut {
            obs: self.obs_buf.clone(),
            reward: meta.reward,
            terminated: meta.terminated,
            truncated: meta.truncated,
            info: meta.info,
        })
    }

    fn step_ref_with(&mut self, a: usize, scripted: bool) -> Result<StepMeta, ObsError> {
        if self.cfg.tarot_steps && !scripted {
            let in_tarot = self.is_tarot_pending();
            let is_tarot_begin = !in_tarot
                && a < self.table.len()
                && tarot_steps::begin_pending_for_entry(self.base.game()?, &self.table[a]).is_some();
            if in_tarot || is_tarot_begin {
                return self.step_tarot_in_place(a, false);
            }
        }
        if self.cfg.joker_moves && !scripted {
            let in_pending = self.is_joker_move_pending();
            let is_begin = !in_pending && !self.is_hand_move_pending() && a < self.table.len() && joker_moves::is_move_begin_entry(&self.table[a]);
            if in_pending || is_begin {
                return self.step_joker_move_in_place(a, false);
            }
        }
        if self.cfg.hand_moves && !scripted {
            let in_pending = self.is_hand_move_pending();
            let is_begin = !in_pending && a < self.table.len() && hand_moves::is_hmove_begin_entry(&self.table[a]);
            if in_pending || is_begin {
                return self.step_hand_move_in_place(a, false);
            }
        }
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
            let action_type = self.table[a].action_type;
            if self.cfg.hand_moves && !scripted && action_type == obscompat::PLAY_HAND {
                let cur_best = self.cur_menu_best();
                let cards = self.table[a].cards.as_deref().unwrap_or(&[]);
                let game = self.base.game()?;
                if let Some(hm) = self.ws.hand_moves.as_mut() {
                    hm.record_play_hand_telemetry(game, cards, cur_best);
                }
            }
            if !scripted {
                self.ws.run.before_step(&self.table[a], self.base.game()?.gs.phase, rules);
            }
            // CompatGymEnv.step
            let st = self.base.step(&self.table[a])?;
            if self.cfg.joker_moves {
                let game = self.base.game()?;
                let jm = self.ws.joker_moves.get_or_insert_with(JokerMoveState::default);
                jm.reset_decision(game);
            }
            if self.cfg.hand_moves {
                let game = self.base.game()?;
                let hm = self.ws.hand_moves.get_or_insert_with(HandMoveState::default);
                hm.reset_decision(game);
            }
            self.enumerate(st.terminated || st.truncated)?;
            self.base.encode_with_move_jokers(&mut self.last_base, self.obs_buf.move_jokers.as_deref_mut())?;
            let prev = self.base.prev_state;
            self.ws.obs_compat.apply(&mut self.last_base.global, self.base.game()?, prev.as_ref(), Some(action_type))?;
            let mut info = self.base.step_info(&st, prefix_mask(self.table.len(), self.cfg.actions));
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
        self.augment_in_place()?;
        self.fill_joker_move_obs(true)?;
        self.fill_hand_move_obs(true)?;
        self.fill_tarot_obs();
        if self.cfg.hand_refs() && (terminated || truncated) {
            info_set(&mut info, "hand/ref_overflow", InfoValue::int(self.hand_ref_overflow));
        }
        if terminated || truncated {
            self.append_move_episode_info(&mut info);
            self.append_hand_move_episode_info(&mut info);
            self.append_tarot_episode_info(&mut info);
        }
        // ShopActionsWrapper.step: _augment, then the over-cap counts at the episode end.
        if self.augment_shop_in_place()? && (terminated || truncated) {
            if self.cfg.obs_version == ObsVersion::V3 {
                info_set(&mut info, "shop/ref_overflow", InfoValue::int(self.ref_overflow));
                info_set(&mut info, "table/subsampled", InfoValue::int(self.subsampled));
            } else {
                info_set(&mut info, "shop/table_over_cap/shop", InfoValue::int(self.over_cap.shop));
                info_set(&mut info, "shop/table_over_cap/pack_opening", InfoValue::int(self.over_cap.pack_opening));
            }
        }
        Ok(StepMeta { reward, terminated, truncated, info, substep_kind: SUBSTEP_NONE })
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
        if self.cfg.joker_moves {
            let game = self.base.game()?;
            let jm = self.ws.joker_moves.get_or_insert_with(JokerMoveState::default);
            jm.reset_decision(game);
        }
        if self.cfg.hand_moves {
            let game = self.base.game()?;
            let hm = self.ws.hand_moves.get_or_insert_with(HandMoveState::default);
            hm.reset_decision(game);
        }
        if self.cfg.tarot_steps {
            let ts = self.ws.tarot_steps.get_or_insert_with(TarotState::default);
            ts.pending = None;
        }
        self.enumerate(false)?;
        self.base.encode_with_move_jokers(&mut self.last_base, self.obs_buf.move_jokers.as_deref_mut())?;
        self.ws.obs_compat.apply(&mut self.last_base.global, self.base.game()?, None, None)?;
        self.augment_in_place()?;
        self.fill_joker_move_obs(true)?;
        self.fill_hand_move_obs(true)?;
        self.fill_tarot_obs();
        self.augment_shop_in_place()?;
        Ok(self.obs_buf.clone())
    }

    /// `_augment_honest(obs, cache, phase)` updating `self.obs_buf` in place.
    fn augment_in_place(&mut self) -> Result<(), ObsError> {
        if self.cfg.obs_version.is_public() {
            return self.augment_v2_in_place();
        }
        let a = self.cfg.actions;
        let game = self.base.game()?;
        let phase = game.gs.phase;
        self.obs_buf.base.clone_from(&self.last_base);
        hide_in_base_obs(&mut self.obs_buf.base.global, game);
        let bounds = bounds::score_bounds(game, phase)?;
        self.ws.scored.clear();
        if let Some(b) = &bounds {
            for e in &b.entries {
                self.ws.scored.push((e.combo.clone(), (e.low.clone(), e.high.clone())));
            }
        }
        self.obs_buf.hand_summary.fill(0.0);
        honest::hand_summary(game, phase, bounds.as_ref(), &mut self.obs_buf.hand_summary)?;
        if self.menu_dirty > 0 {
            let n = self.menu_dirty.min(a);
            self.obs_buf.menu[..n].fill(0.0);
            self.obs_buf.menu_high[..n].fill(0.0);
            self.obs_buf.menu_hidden[..n].fill(0.0);
            self.menu_dirty = 0;
        }
        let menu_span = self.table.len().min(a);
        self.menu_dirty = menu_span;
        self.menu_dirty = menus::compute_honest_menus_dirty(
            &self.table,
            bounds.as_ref(),
            game,
            &mut self.obs_buf.menu,
            &mut self.obs_buf.menu_high,
            &mut self.obs_buf.menu_hidden,
        )?;
        self.dseed = None;
        if self.cfg.discard_menu {
            let p = self.obs_buf.menu_discard.as_mut().expect("discard_menu allocated");
            let r = self.obs_buf.menu_discard_ratio.as_mut().expect("discard_menu allocated");
            if self.discard_dirty > 0 {
                let n = self.discard_dirty.min(a);
                p[..n].fill(0.0);
                r[..n].fill(0.0);
                self.discard_dirty = 0;
            }
            self.discard_dirty = menu_span;
            self.dseed = discard::compute_discard_menu(
                game,
                phase,
                bounds.as_ref(),
                &self.table,
                self.cfg.discard_draws,
                &self.ws.memo,
                p,
                r,
            )?;
            if self.dseed.is_none() {
                self.discard_dirty = 0;
            }
        }
        self.bounds = bounds;
        Ok(())
    }

    /// obs v2 (and v3, which adds the `v3` key) updating `self.obs_buf` in place.
    fn augment_v2_in_place(&mut self) -> Result<(), ObsError> {
        let a = self.cfg.actions;
        let game = self.base.game()?;
        let phase = game.gs.phase;
        self.obs_buf.base.clone_from(&self.last_base);
        hide_in_base_obs(&mut self.obs_buf.base.global, game);
        let g = public::gates(game)?;
        // v3 (build plan 2.3): the gates key on hidden cards actually present (`public::hidden_mode`)
        let mode = (self.cfg.obs_version == ObsVersion::V3).then(|| public::hidden_mode(game));
        match mode {
            Some(m) => public::scatter_base_v3(&mut self.obs_buf.base, game, m)?,
            None => public::scatter_base(&mut self.obs_buf.base, game, g.f_on)?,
        }
        let bounds = bounds::score_bounds_v2_direct_mut(
            self.base.game_mut()?,
            phase,
            &mut self.honest_scorer,
            &mut self.honest_combos,
            Some(&mut self.discard_scratch.step_cache),
        )?;
        let game = self.base.game()?;
        self.ws.scored.clear();
        if g.allowed
            && let Some(b) = &bounds
        {
            for e in &b.entries {
                self.ws.scored.push((e.combo.clone(), (e.low.clone(), e.high.clone())));
            }
        }
        self.obs_buf.hand_summary.fill(0.0);
        honest::hand_summary_v2(game, bounds.as_ref(), g.f_on, g.allowed, &mut self.obs_buf.hand_summary)?;
        if let Some(m) = mode {
            public::tallies_v3(&mut self.obs_buf.hand_summary, game, m)?;
        }
        if self.menu_dirty > 0 {
            let n = self.menu_dirty.min(a);
            self.obs_buf.menu[..n].fill(0.0);
            self.obs_buf.menu_high[..n].fill(0.0);
            self.obs_buf.menu_hidden[..n].fill(0.0);
            self.menu_dirty = 0;
        }
        let menu_span = self.table.len().min(a);
        self.menu_dirty = menu_span;
        let written = menus::compute_honest_menus_dirty(
            &self.table,
            bounds.as_ref(),
            game,
            &mut self.obs_buf.menu,
            &mut self.obs_buf.menu_high,
            &mut self.obs_buf.menu_hidden,
        )?;
        self.menu_dirty = written;
        if !g.allowed && written > 0 {
            self.obs_buf.menu[..written].fill(0.0);
            self.obs_buf.menu_high[..written].fill(0.0);
        }
        self.dseed = None;
        if self.cfg.discard_menu {
            let p = self.obs_buf.menu_discard.as_mut().expect("discard_menu allocated");
            let r = self.obs_buf.menu_discard_ratio.as_mut().expect("discard_menu allocated");
            if self.discard_dirty > 0 {
                let n = self.discard_dirty.min(a);
                p[..n].fill(0.0);
                r[..n].fill(0.0);
                self.discard_dirty = 0;
            }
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
                self.discard_dirty = menu_span;
                let (dseed, dirty) = discard::compute_discard_menu_v2_paired(
                    game,
                    phase,
                    bounds.as_ref(),
                    &self.table,
                    self.cfg.discard_draws,
                    memo,
                    p,
                    r,
                    &mut self.discard_scratch,
                )?;
                self.dseed = dseed;
                self.discard_dirty = dirty;
            }
        }
        self.discard_scratch.step_cache.invalidate();
        self.bounds = bounds;
        if let Some(s) = &mut self.honest_scorer {
            s.release_cards_arc();
        }
        self.discard_scratch.release_cards_arc();
        if let Some(m) = mode {
            let v3 = self.obs_buf.v3.as_mut().expect("v3 allocated");
            public::v3_key_into(game, m, v3)?;
        }
        if self.cfg.hand_refs() {
            let (refs, overflow) = table::hand_refs_v31(&self.table, phase)?;
            self.hand_ref_overflow += i64::from(overflow);
            self.obs_buf.hand_refs = Some(refs);
        }
        Ok(())
    }

    /// `ShopActionsWrapper._augment` updating `self.obs_buf` in place. Returns whether the wrapper is on.
    fn augment_shop_in_place(&mut self) -> Result<bool, ObsError> {
        if !self.cfg.shop_actions {
            return Ok(false);
        }
        let game = self.base.game()?;
        if self.cfg.obs_version == ObsVersion::V3 {
            let pending_t = self.pending_target().cloned();
            let r = self.obs_buf.shop_refs.as_mut().expect("v3 shop_refs allocated");
            shop::shop_refs_v3_into_with_flags(
                game,
                &self.table,
                self.cfg.actions,
                self.cfg.tarot_steps,
                pending_t.as_ref(),
                self.cfg.hand_moves,
                r,
                &mut self.shop_dirty_base,
                &mut self.shop_dirty_cards,
                &mut self.shop_dirty_refs,
            )?;
            self.ref_overflow += i64::from(r.overflow);
            return Ok(true);
        }
        let cap = self.cfg.shop_rows();
        if shop::SHOP_PHASES.contains(&game.gs.phase) {
            self.over_cap.observe(game.gs.phase, self.table.len(), cap);
        }
        self.obs_buf.shop_actions = Some(match self.cfg.obs_version {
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
        if self.cfg.joker_moves || self.cfg.tarot_steps || self.cfg.hand_moves {
            let mut u8_mask = vec![0u8; self.cfg.actions];
            self.action_masks_u8_into(&mut u8_mask)?;
            return Ok(u8_mask.into_iter().map(|b| b != 0).collect());
        }
        let mut mask = self.agent_mask()?;
        if self.cfg.rules().capped(self.ws.run.visit_actions) {
            table::visit_cap_mask(&mut mask, &self.table, self.base.game()?.gs.phase);
        }
        Ok(mask)
    }

    /// Zero-allocation `u8` (0/1) version of [`NativeEnv::action_masks`] writing directly into `dst`
    /// (length must equal `self.cfg.actions`).
    pub fn action_masks_u8_into(&self, dst: &mut [u8]) -> Result<(), ObsError> {
        if dst.len() != self.cfg.actions {
            return Err(ObsError::Value(format!(
                "action_masks_u8_into: expected dst len {}, got {}",
                self.cfg.actions,
                dst.len()
            )));
        }
        if let Some(pt) = self.pending_target() {
            let game = self.base.game()?;
            if !pt.fill_substep_mask_u8(game, dst) {
                return Err(ObsError::State("tarot_steps substep produced an all-false action mask".into()));
            }
            return Ok(());
        }
        if self.cfg.joker_moves
            && let Some(jm) = &self.ws.joker_moves
            && jm.pending != PendingMove::None
        {
            let game = self.base.game()?;
            if !jm.fill_substep_mask_u8(game, dst) {
                return Err(ObsError::State("joker_moves substep produced an all-false action mask".into()));
            }
            return Ok(());
        }
        if self.cfg.hand_moves
            && let Some(hm) = &self.ws.hand_moves
            && hm.pending != PendingHandMove::None
        {
            let game = self.base.game()?;
            if !hm.fill_substep_mask_u8(game, dst) {
                return Err(ObsError::State("hand_moves substep produced an all-false action mask".into()));
            }
            return Ok(());
        }
        if self.cfg.shop_swaps {
            let mask = self.action_masks()?;
            for (d, &b) in dst.iter_mut().zip(&mask) {
                *d = u8::from(b);
            }
            return Ok(());
        }
        let forced = self.base.mask().forced_card;
        let cons_max = match forced {
            Some(_) => table::consumable_maxes(self.base.game().expect("a forced card implies a live game")),
            None => Vec::new(),
        };
        table::wrapper_mask_u8_into(&self.table, forced, self.cfg.actions, &cons_max, dst);
        let visit_capped = self.cfg.rules().capped(self.ws.run.visit_actions);
        if visit_capped {
            table::visit_cap_mask_u8(dst, &self.table, self.base.game()?.gs.phase);
        }
        if self.cfg.joker_moves
            && !visit_capped
            && let Some(idx) = self.table.iter().position(joker_moves::is_move_begin_entry)
            && idx < dst.len()
        {
            dst[idx] = 1;
        }
        if self.cfg.hand_moves
            && !visit_capped
            && let Some(idx) = self.table.iter().position(hand_moves::is_hmove_begin_entry)
            && idx < dst.len()
        {
            dst[idx] = 1;
        }
        Ok(())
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
