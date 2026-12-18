//! PIECE C: the what-if boards (`rust_score.Scorer`) and `honest_view.score_bounds`.
//!
//! Replaces `scripts/honest_view.py:99-123` (`score_bounds`) and `scripts/rust_score.py` `Scorer` (`:501-882`) in
//! the two views the run07/run10 envs use (`honest`, `discard`; `View`, `:310-314`), copy RNG mode.
//!
//! Routes, as Python picks them (`Scorer.__init__` `:510-521`, `_init_api` `:583-617`):
//! - **API route** (the phase is `selecting_hand` and no live hand card is face down): the base board is
//!   `live.clone()`; with a hand of sort ids, `debug_set_hand(ids)` (a refused swap falls back to the dict route,
//!   as Python's `except Exception: return False`); then The Hook disabled (`debug_set_blind_disabled`) and, on the
//!   re-read blind, Cerulean Bell's forced selection cleared (`debug_clear_forced_selection`).
//! - **Dict route** (a face-down hand card, or another phase): the board snapshot of `_edited_dict` (`:524-555`):
//!   the face-down hand cards **deleted** (in neither hand nor deck), the swap on the snapshot when a hand is given,
//!   The Hook's `disabled = true`, Bell's `forced_selection = null` on the board hand; the board is
//!   `live.clone()` + `engine::replace_state` (the phase is unchanged), else `from_snapshot` (`_board`, `:629-643`).
//!   **Deviation by instruction (coordinator brief):** the dict route's high board (`_apply_high`) and its
//!   stream-searched low board (`_LowPlan`, `rust_rng.py`) are not ported; both routes use `roll_bound` boards
//!   (clones of the base board with `set_roll_bound(High | Low)`, patch 597d581), and the dict route's roll and
//!   kept-in-round checks (`_check_rolls`, `_kept_in_round`, which can raise `BoundsRouteError`) do not run. Any
//!   difference from a recorded dict-route bound is reported, never patched (pieces/C.md).
//!
//! Per play (`_play` `:685-728` with `full=False`, `_trial` `:679-683`): a clone of the board, under a live The
//! Tooth in the discard view `debug_set(money = live_dollars + len(combo))`, then a real `PlayHand` step (the
//! action built from its tape form `["PlayHand", combo]`, as `encode_action`) and `last_score`. Trial clones are
//! dropped, so they step in place; an Illegal or NotPorted refusal propagates (Python catches neither).
//! `deterministic` (`is_static_deterministic` `:450-454`): no board joker (debuffed ones included) in
//! `CHANCE_JOKERS` and no board hand card with center `m_lucky`/`m_glass`; then `bounds` plays once on the base
//! board and returns the score twice, and `low` plays on the base board.
//!
//! Piece D builds discard boards through [`Scorer::new`] with `View::Discard` and a hand of sort ids
//! (`debug_set_hand`, kept cards first then drawn ones).

#[cfg(not(feature = "jackdaw_turbo"))]
use jackdaw_core::action::Action;
use jackdaw_core::debug::SetField;
use jackdaw_core::game::{Game, StepError};
use jackdaw_core::rng::RollBound;
#[cfg(feature = "jackdaw_turbo")]
use jackdaw_core::scoring::ScorePlan as BoardPlan;
use jackdaw_core::state::{Areas, LastScore, Phase};
use std::sync::OnceLock;

fn empty_areas() -> &'static Areas {
    static EMPTY: OnceLock<Areas> = OnceLock::new();
    EMPTY.get_or_init(Areas::default)
}
use serde_json::Value;

#[cfg(not(feature = "jackdaw_turbo"))]
type BoardPlan = ();

use crate::combos::{SmallCombo, structural_combos, structural_combos_v2_into, try_card_key};
use crate::engine;
use crate::pyint::PyInt;
use crate::types::{BoundEntry, Bounds, CardKey, ObsError, Score, View};

/// `rust_score.CHANCE_JOKERS`.
const CHANCE_JOKERS: [&str; 6] = ["j_misprint", "j_bloodstone", "j_space", "j_business", "j_reserved_parking", "j_8_ball"];
/// `rust_score.CHANCE_CARDS`.
const CHANCE_CARDS: [&str; 2] = ["m_lucky", "m_glass"];

/// Which route a Scorer took (`Scorer.route`).
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Route {
    Api,
    Dict,
}

fn tooth_precharge(view: View) -> bool {
    matches!(view, View::Discard)
}

/// The blind key as the snapshot writes it (`""` for the empty blind), or None without a blind.
fn blind_key(game: &Game) -> Option<&'static str> {
    game.gs.blind.as_ref().map(|b| b.key.map_or("", jackdaw_data::BlindId::key))
}

fn step_err(e: StepError) -> ObsError {
    match e {
        StepError::Illegal(m) => ObsError::Illegal(m),
        StepError::Unported(m) => ObsError::NotPorted(m),
    }
}

/// True if any card in Deck/Hand/Play/Discard carries `forced_selection` (Cerulean Bell or injected state).
fn any_forced_playing(game: &Game) -> bool {
    let a = &game.gs.areas;
    a.deck()
        .iter()
        .chain(a.hand().iter())
        .chain(a.play().iter())
        .chain(a.discard().iter())
        .any(|c| c.ability.forced_selection)
}

#[cfg(not(feature = "jackdaw_turbo"))]
fn play_trial_stock(t: &mut Game, combo: &[usize]) -> Result<LastScore, ObsError> {
    t.step_in_place(&Action::PlayHand(combo.to_vec())).map_err(step_err)?;
    t.gs.sim
        .last_score
        .ok_or_else(|| ObsError::State("a play recorded no last_score".into()))
}

/// A Scorer over the live game: `Scorer(cache, hand=None|cards, view=...)`.
pub struct Scorer {
    view: View,
    route: Route,
    base: Game,
    #[allow(dead_code)]
    plan: BoardPlan,
    low_board: Option<Game>,
    low_valid: bool,
    high_board: Option<Game>,
    high_valid: bool,
    /// Reusable scratchpad `Game` for `clone_from` + trial play (zero allocs per combo).
    scratch: Option<Game>,
    hand: Vec<CardKey>,
    hand_stones: Vec<bool>,
    deterministic: bool,
    tooth: bool,
    /// `int(g._g.dollars)` of the live game (a Python int).
    live_dollars: PyInt,
}

impl Scorer {
    /// `Scorer(live, hand, view)`: `hand` = sort ids for `debug_set_hand` (discard view), None for the live hand.
    pub fn new(game: &Game, view: View, hand: Option<&[u32]>) -> Result<Scorer, ObsError> {
        // drop_face_down is true in both views: a face-down live hand card sends the Scorer to the dict route.
        let any_face_down = game.gs.areas.hand().iter().any(|c| c.facing == jackdaw_core::card::Facing::Back);
        if game.gs.phase == Phase::SelectingHand
            && !any_face_down
            && let Some(s) = Self::new_api(game, view, hand)?
        {
            return Ok(s);
        }
        Self::new_dict(game, view, hand)
    }

    /// `_init_api`; Ok(None) where Python returns False (a refused `debug_set_hand`).
    fn new_api(game: &Game, view: View, hand: Option<&[u32]>) -> Result<Option<Scorer>, ObsError> {
        let mut board = game.clone();
        if let Some(ids) = hand
            && board.debug_set_hand(ids).is_err()
        {
            return Ok(None);
        }
        // hands_left_extra is 0 in both views: no debug_set(hands=...).
        if blind_key(&board) == Some("bl_hook") {
            board.debug_set_blind_disabled(true).map_err(step_err)?;
        }
        if blind_key(&board) == Some("bl_final_bell") {
            board.debug_clear_forced_selection();
        }
        let live_dollars = PyInt::from_f64(game.gs.dollars)?;
        Self::finish(view, Route::Api, board, live_dollars).map(Some)
    }

    /// `_init_dict` (`_edited_dict` then the base board of `_board("base")`).
    fn new_dict(game: &Game, view: View, hand: Option<&[u32]>) -> Result<Scorer, ObsError> {
        #[cfg(feature = "jackdaw_turbo")]
        if game.gs.phase == Phase::SelectingHand && hand.is_none() {
            let mut board = game.clone();
            board.debug_drop_face_down_hand();
            if blind_key(&board) == Some("bl_hook") {
                board.debug_set_blind_disabled(true).map_err(step_err)?;
            }
            if blind_key(&board) == Some("bl_final_bell") {
                board.debug_clear_forced_selection();
            }
            let live_dollars = PyInt::from_f64(game.gs.dollars)?;
            return Self::finish(view, Route::Dict, board, live_dollars);
        }
        let mut d = game.snapshot();
        edit_dict(&mut d, hand)?;
        // `live_dollars = int(d["game"]["dollars"])` (the same value as the live gs.dollars).
        let live_dollars = PyInt::from_f64(game.gs.dollars)?;
        let same_phase = d.get("phase").and_then(Value::as_str) == Some(game.gs.phase.name());
        let board = if same_phase {
            let mut b = game.clone();
            engine::replace_state(&mut b, &d)?;
            b
        } else {
            Game::from_snapshot(&d).map_err(|e| ObsError::Value(e.to_string()))?
        };
        Self::finish(view, Route::Dict, board, live_dollars)
    }

    fn finish(view: View, route: Route, base: Game, live_dollars: PyInt) -> Result<Scorer, ObsError> {
        #[cfg(feature = "jackdaw_turbo")]
        let mut base = base;
        let tooth = base.gs.blind.as_ref().is_some_and(|b| !b.disabled) && blind_key(&base) == Some("bl_tooth");
        let hand_len = base.gs.areas.hand().len();
        let mut hand = Vec::with_capacity(hand_len);
        let mut hand_stones = Vec::with_capacity(hand_len);
        for c in base.gs.areas.hand().iter() {
            hand.push(try_card_key(c).ok_or_else(|| {
                ObsError::Unsupported(format!("board hand card {} has no base (Python: AttributeError)", c.sort_id))
            })?);
            hand_stones.push(crate::public::is_stone(c));
        }
        let deterministic = !base.gs.areas.jokers().iter().any(|j| CHANCE_JOKERS.contains(&j.center.key()))
            && !base.gs.areas.hand().iter().any(|c| CHANCE_CARDS.contains(&c.center.key()));
        #[cfg(feature = "jackdaw_turbo")]
        let plan = {
            // Tags never affect PlayHand LastScore (only round start/end/shop); clearing them on
            // the scoring-only board keeps jackdaw's zero-clone score_play_with_plan active after SkipBlind.
            base.gs.tags.clear();
            base.score_plan_prepared()
        };
        #[cfg(not(feature = "jackdaw_turbo"))]
        let plan = ();
        Ok(Scorer {
            view,
            route,
            base,
            plan,
            low_board: None,
            low_valid: false,
            high_board: None,
            high_valid: false,
            scratch: None,
            hand,
            hand_stones,
            deterministic,
            tooth,
            live_dollars,
        })
    }

    /// Reinitialize an existing `View::Honest` `Scorer` from a live `SelectingHand` game,
    /// reusing `base`, `low_board`, `high_board`, `scratch`, `hand`, and `hand_stones` buffers.
    pub(crate) fn reinit_honest(&mut self, game: &Game) -> Result<(), ObsError> {
        let any_face_down = game.gs.areas.hand().iter().any(|c| c.facing == jackdaw_core::card::Facing::Back);
        self.view = View::Honest;
        if any_face_down {
            #[cfg(feature = "jackdaw_turbo")]
            {
                self.route = Route::Dict;
                self.base.clone_from(game);
                self.base.debug_drop_face_down_hand();
                if blind_key(&self.base) == Some("bl_hook") {
                    self.base.debug_set_blind_disabled(true).map_err(step_err)?;
                }
                if blind_key(&self.base) == Some("bl_final_bell") {
                    self.base.debug_clear_forced_selection();
                }
            }
            #[cfg(not(feature = "jackdaw_turbo"))]
            {
                let mut d = game.snapshot();
                edit_dict(&mut d, None)?;
                self.route = Route::Dict;
                self.base.clone_from(game);
                engine::replace_state(&mut self.base, &d)?;
            }
        } else {
            self.route = Route::Api;
            self.base.clone_from(game);
            if blind_key(&self.base) == Some("bl_hook") {
                self.base.debug_set_blind_disabled(true).map_err(step_err)?;
            }
            if blind_key(&self.base) == Some("bl_final_bell") {
                self.base.debug_clear_forced_selection();
            }
        }
        self.low_valid = false;
        self.high_valid = false;
        self.tooth = self.base.gs.blind.as_ref().is_some_and(|b| !b.disabled) && blind_key(&self.base) == Some("bl_tooth");
        self.live_dollars = PyInt::from_f64(game.gs.dollars)?;
        self.hand.clear();
        self.hand_stones.clear();
        let mut hand_chance = false;
        for c in self.base.gs.areas.hand().iter() {
            self.hand.push(try_card_key(c).ok_or_else(|| {
                ObsError::Unsupported(format!("board hand card {} has no base (Python: AttributeError)", c.sort_id))
            })?);
            self.hand_stones.push(crate::public::is_stone(c));
            if !hand_chance && CHANCE_CARDS.contains(&c.center.key()) {
                hand_chance = true;
            }
        }
        self.deterministic =
            !hand_chance && !self.base.gs.areas.jokers().iter().any(|j| CHANCE_JOKERS.contains(&j.center.key()));
        #[cfg(feature = "jackdaw_turbo")]
        {
            self.base.gs.tags.clear();
            self.plan = self.base.score_plan_prepared();
        }
        Ok(())
    }

    /// Release shared `Arc<Vec<Card>>` references held by cached boards so the live `Game` has
    /// `Arc::strong_count == 1` and takes the zero-overlay fast path on the next live step.
    pub(crate) fn release_cards_arc(&mut self) {
        let empty = empty_areas();
        self.base.gs.areas.clone_from(empty);
        if let Some(b) = &mut self.low_board {
            b.gs.areas.clone_from(empty);
        }
        if let Some(b) = &mut self.high_board {
            b.gs.areas.clone_from(empty);
        }
        if let Some(b) = &mut self.scratch {
            b.gs.areas.clone_from(empty);
        }
        self.low_valid = false;
        self.high_valid = false;
    }

    /// `scorer.hand`: the board hand, adapted (face-down cards dropped in both views).
    pub fn hand(&self) -> &[CardKey] {
        &self.hand
    }

    /// obs v2: which board hand cards are Stones (`public_view.is_stone` on `scorer.hand`), in `hand()` order.
    pub fn hand_stones(&self) -> Vec<bool> {
        self.base.gs.areas.hand().iter().map(crate::public::is_stone).collect()
    }

    /// `scorer.deterministic` (`is_static_deterministic`).
    pub fn deterministic(&self) -> bool {
        self.deterministic
    }

    /// `scorer.route`.
    pub fn route(&self) -> Route {
        self.route
    }

    /// `scorer.tooth`: the board blind is a live The Tooth.
    pub fn tooth(&self) -> bool {
        self.tooth
    }

    /// `scorer.live_dollars`.
    pub fn live_dollars(&self) -> &PyInt {
        &self.live_dollars
    }

    /// `_play(board, d, combo, full=False)` → zero-clone in-place-with-undo fast path (when
    /// `jackdaw_turbo` is enabled), else reusable `scratch.clone_from(board)` + play.
    fn play_last_score_mut(
        view: View,
        tooth: bool,
        live_dollars: &PyInt,
        board: &mut Game,
        scratch: &mut Option<Game>,
        combo: &[usize],
    ) -> Result<LastScore, ObsError> {
        let precharge = tooth_precharge(view) && tooth;
        #[cfg(feature = "jackdaw_turbo")]
        if !precharge
            && let Some(res) = board.score_play_with_undo(combo)
        {
            return res.map_err(step_err);
        }
        let t = match scratch {
            Some(g) => {
                g.clone_from(board);
                g
            }
            None => scratch.insert(board.clone()),
        };
        if precharge {
            t.debug_set(SetField::Money(live_dollars.add(&PyInt::from(combo.len())).to_f64()?));
        }
        #[cfg(feature = "jackdaw_turbo")]
        {
            t.score_play_only(combo).map_err(step_err)
        }
        #[cfg(not(feature = "jackdaw_turbo"))]
        {
            play_trial_stock(t, combo)
        }
    }

    fn play_last_score_ref(
        view: View,
        tooth: bool,
        live_dollars: &PyInt,
        board: &Game,
        scratch: &mut Option<Game>,
        combo: &[usize],
    ) -> Result<LastScore, ObsError> {
        let precharge = tooth_precharge(view) && tooth;
        #[cfg(feature = "jackdaw_turbo")]
        if !precharge
            && let Some(res) = board.score_play_readonly_direct(combo)
        {
            return res.map_err(step_err);
        }
        let t = match scratch {
            Some(g) => {
                g.clone_from(board);
                g
            }
            None => scratch.insert(board.clone()),
        };
        if precharge {
            t.debug_set(SetField::Money(live_dollars.add(&PyInt::from(combo.len())).to_f64()?));
        }
        #[cfg(feature = "jackdaw_turbo")]
        {
            t.score_play_only(combo).map_err(step_err)
        }
        #[cfg(not(feature = "jackdaw_turbo"))]
        {
            play_trial_stock(t, combo)
        }
    }

    fn last_to_score(s: LastScore) -> Score {
        Score { total: s.total, chips: s.chips, mult: s.mult, hand_type: s.hand_type.name().to_owned() }
    }

    fn play_base_mut(&mut self, combo: &[usize]) -> Result<LastScore, ObsError> {
        Self::play_last_score_mut(self.view, self.tooth, &self.live_dollars, &mut self.base, &mut self.scratch, combo)
    }

    fn play_bound_raw(&mut self, which: RollBound, combo: &[usize]) -> Result<LastScore, ObsError> {
        let (slot, valid) = match which {
            RollBound::Low => (&mut self.low_board, &mut self.low_valid),
            RollBound::High => (&mut self.high_board, &mut self.high_valid),
        };
        if !*valid {
            match slot {
                Some(b) => {
                    b.clone_from(&self.base);
                    b.set_roll_bound(Some(which));
                }
                None => {
                    let mut b = self.base.clone();
                    b.set_roll_bound(Some(which));
                    *slot = Some(b);
                }
            }
            *valid = true;
        }
        let board = slot.as_mut().unwrap();
        Self::play_last_score_mut(self.view, self.tooth, &self.live_dollars, board, &mut self.scratch, combo)
    }

    /// `scorer.score(combo)`: the base board's play.
    pub fn score(&self, combo: &[usize]) -> Result<Score, ObsError> {
        let mut scratch = None;
        let s = Self::play_last_score_ref(self.view, self.tooth, &self.live_dollars, &self.base, &mut scratch, combo)?;
        Ok(Self::last_to_score(s))
    }

    /// `scorer.low(combo)` (`rust_score.py:820-826`): the base board if deterministic, else the low board.
    pub fn low(&mut self, combo: &[usize]) -> Result<Score, ObsError> {
        let s = if self.deterministic {
            self.play_base_mut(combo)?
        } else {
            self.play_bound_raw(RollBound::Low, combo)?
        };
        Ok(Self::last_to_score(s))
    }

    /// `scorer.low(combo).total` without allocating `hand_type: String`.
    pub fn low_total(&mut self, combo: &[usize]) -> Result<f64, ObsError> {
        let s = if self.deterministic {
            self.play_base_mut(combo)?
        } else {
            self.play_bound_raw(RollBound::Low, combo)?
        };
        Ok(s.total)
    }

    /// `scorer.bounds(combo)` (`rust_score.py:803-818`): `(low, high)`; low before high, as Python plays them.
    pub fn bounds(&mut self, combo: &[usize]) -> Result<(Score, Score), ObsError> {
        if self.deterministic {
            let s = Self::last_to_score(self.play_base_mut(combo)?);
            return Ok((s.clone(), s));
        }
        let low = Self::last_to_score(self.play_bound_raw(RollBound::Low, combo)?);
        let high = Self::last_to_score(self.play_bound_raw(RollBound::High, combo)?);
        Ok((low, high))
    }

    /// Fast path for validated sorted combos (from `structural_combos_v2_into`) using `BoardPlan`.
    #[allow(unused_variables)]
    fn play_sorted_plan(
        view: View,
        tooth: bool,
        live_dollars: &PyInt,
        plan: &BoardPlan,
        board: &mut Game,
        scratch: &mut Option<Game>,
        sorted_combo: &[usize],
    ) -> Result<LastScore, ObsError> {
        let precharge = tooth_precharge(view) && tooth;
        #[cfg(feature = "jackdaw_turbo")]
        if !precharge
            && let Some(res) = board.score_play_with_plan(plan, sorted_combo)
        {
            return res.map_err(step_err);
        }
        let t = match scratch {
            Some(g) => {
                g.clone_from(board);
                g
            }
            None => scratch.insert(board.clone()),
        };
        if precharge {
            t.debug_set(SetField::Money(live_dollars.add(&PyInt::from(sorted_combo.len())).to_f64()?));
        }
        #[cfg(feature = "jackdaw_turbo")]
        {
            t.score_play_only_with_plan(plan, sorted_combo).map_err(step_err)
        }
        #[cfg(not(feature = "jackdaw_turbo"))]
        {
            play_trial_stock(t, sorted_combo)
        }
    }

    fn bounds_raw_sorted(&mut self, sorted_combo: &[usize]) -> Result<(LastScore, LastScore), ObsError> {
        if self.deterministic {
            let s = Self::play_sorted_plan(
                self.view,
                self.tooth,
                &self.live_dollars,
                &self.plan,
                &mut self.base,
                &mut self.scratch,
                sorted_combo,
            )?;
            return Ok((s, s));
        }
        if !self.low_valid {
            match &mut self.low_board {
                Some(b) => {
                    b.clone_from(&self.base);
                    b.set_roll_bound(Some(RollBound::Low));
                }
                None => {
                    let mut b = self.base.clone();
                    b.set_roll_bound(Some(RollBound::Low));
                    self.low_board = Some(b);
                }
            }
            self.low_valid = true;
        }
        let low = Self::play_sorted_plan(
            self.view,
            self.tooth,
            &self.live_dollars,
            &self.plan,
            self.low_board.as_mut().unwrap(),
            &mut self.scratch,
            sorted_combo,
        )?;
        if !self.high_valid {
            match &mut self.high_board {
                Some(b) => {
                    b.clone_from(&self.base);
                    b.set_roll_bound(Some(RollBound::High));
                }
                None => {
                    let mut b = self.base.clone();
                    b.set_roll_bound(Some(RollBound::High));
                    self.high_board = Some(b);
                }
            }
            self.high_valid = true;
        }
        let high = Self::play_sorted_plan(
            self.view,
            self.tooth,
            &self.live_dollars,
            &self.plan,
            self.high_board.as_mut().unwrap(),
            &mut self.scratch,
            sorted_combo,
        )?;
        Ok((low, high))
    }

    /// Raw `bounds` returning `LastScore` directly (zero `String` allocation for `high`).
    fn bounds_raw(&mut self, combo: &[usize]) -> Result<(LastScore, LastScore), ObsError> {
        if self.deterministic {
            let s = self.play_base_mut(combo)?;
            return Ok((s, s));
        }
        let low = self.play_bound_raw(RollBound::Low, combo)?;
        let high = self.play_bound_raw(RollBound::High, combo)?;
        Ok((low, high))
    }
}

/// Reusable discard-menu evaluator: prepares `base_board` ONCE for a live `SelectingHand` state
/// (no face-down hand cards) and reuses `draw_board` + `trial_board` + `combos_buf` across all
/// keep sets and draws with zero 19 KB card-arena copies, zero per-combo `Game::clone_from` when
/// non-mutating, and zero per-draw combo heap allocations.
pub(crate) struct DiscardBatchScorer {
    base_board: Game,
    draw_board: Game,
    trial_board: Option<Game>,
    #[allow(dead_code)]
    plan: BoardPlan,
    has_forced_playing: bool,
    joker_chance: bool,
    tooth: bool,
    live_dollars: PyInt,
    hand_keys: Vec<CardKey>,
    hand_stones: Vec<bool>,
    combos_buf: Vec<SmallCombo>,
}

impl DiscardBatchScorer {
    pub(crate) fn new(game: &Game) -> Result<Self, ObsError> {
        let mut base_board = game.clone();
        if blind_key(&base_board) == Some("bl_hook") {
            base_board.debug_set_blind_disabled(true).map_err(step_err)?;
        }
        if blind_key(&base_board) == Some("bl_final_bell") {
            base_board.debug_clear_forced_selection();
        }
        let has_forced_playing = any_forced_playing(&base_board);
        let tooth = base_board.gs.blind.as_ref().is_some_and(|b| !b.disabled)
            && blind_key(&base_board) == Some("bl_tooth");
        let joker_chance = base_board
            .gs
            .areas
            .jokers()
            .iter()
            .any(|j| CHANCE_JOKERS.contains(&j.center.key()));
        let live_dollars = PyInt::from_f64(game.gs.dollars)?;
        #[cfg(feature = "jackdaw_turbo")]
        let plan = {
            base_board.gs.tags.clear();
            base_board.score_plan_prepared()
        };
        #[cfg(not(feature = "jackdaw_turbo"))]
        let plan = ();
        let draw_board = base_board.clone();
        Ok(Self {
            base_board,
            draw_board,
            trial_board: None,
            plan,
            has_forced_playing,
            joker_chance,
            tooth,
            live_dollars,
            hand_keys: Vec::with_capacity(16),
            hand_stones: Vec::with_capacity(16),
            combos_buf: Vec::with_capacity(16),
        })
    }

    pub(crate) fn reinit(&mut self, game: &Game) -> Result<(), ObsError> {
        self.base_board.clone_from(game);
        if blind_key(&self.base_board) == Some("bl_hook") {
            self.base_board.debug_set_blind_disabled(true).map_err(step_err)?;
        }
        if blind_key(&self.base_board) == Some("bl_final_bell") {
            self.base_board.debug_clear_forced_selection();
        }
        self.has_forced_playing = any_forced_playing(&self.base_board);
        self.tooth = self.base_board.gs.blind.as_ref().is_some_and(|b| !b.disabled)
            && blind_key(&self.base_board) == Some("bl_tooth");
        self.joker_chance = self
            .base_board
            .gs
            .areas
            .jokers()
            .iter()
            .any(|j| CHANCE_JOKERS.contains(&j.center.key()));
        self.live_dollars = PyInt::from_f64(game.gs.dollars)?;
        #[cfg(feature = "jackdaw_turbo")]
        {
            self.base_board.gs.tags.clear();
            self.plan = self.base_board.score_plan_prepared();
        }
        self.draw_board.clone_from(&self.base_board);
        Ok(())
    }

    pub(crate) fn release_cards_arc(&mut self) {
        let empty = empty_areas();
        self.base_board.gs.areas.clone_from(empty);
        self.draw_board.gs.areas.clone_from(empty);
        if let Some(b) = &mut self.trial_board {
            b.gs.areas.clone_from(empty);
        }
    }

    pub(crate) fn best_low_v2(&mut self, game: &Game, ids: &[u32]) -> Result<PyInt, ObsError> {
        if self.has_forced_playing {
            // Any forced selection anywhere in Deck/Hand/Play/Discard uses the validated per-draw
            // Scorer path so Bell forced-card rules run verbatim after the hand changes.
            return crate::discard::best_low_v2(game, ids);
        }
        #[cfg(feature = "jackdaw_turbo")]
        {
            self.draw_board.restore_hand_deck_from(&self.base_board);
            if self.draw_board.debug_set_hand_for_scoring(ids).is_err() {
                return crate::discard::best_low_v2(game, ids);
            }
        }
        #[cfg(not(feature = "jackdaw_turbo"))]
        {
            self.draw_board.clone_from(&self.base_board);
            if self.draw_board.debug_set_hand(ids).is_err() {
                return crate::discard::best_low_v2(game, ids);
            }
        }
        self.hand_keys.clear();
        self.hand_stones.clear();
        let mut hand_chance = false;
        for c in self.draw_board.gs.areas.hand().iter() {
            self.hand_keys.push(try_card_key(c).ok_or_else(|| {
                ObsError::Unsupported(format!(
                    "board hand card {} has no base (Python: AttributeError)",
                    c.sort_id
                ))
            })?);
            self.hand_stones.push(crate::public::is_stone(c));
            if !hand_chance && CHANCE_CARDS.contains(&c.center.key()) {
                hand_chance = true;
            }
        }
        let deterministic = !self.joker_chance && !hand_chance;
        self.draw_board.set_roll_bound(if deterministic { None } else { Some(RollBound::Low) });

        if !structural_combos_v2_into(&self.hand_keys, &self.hand_stones, &mut self.combos_buf) {
            return crate::discard::best_low_v2(game, ids);
        }
        let mut best_f64: Option<f64> = None;
        let precharge = self.tooth;
        for i in 0..self.combos_buf.len() {
            let (raw, len) = self.combos_buf[i].unpack();
            let c = &raw[..len];
            #[cfg(feature = "jackdaw_turbo")]
            let total = if !precharge
                && let Some(res) = self.draw_board.score_play_with_plan(&self.plan, c)
            {
                res.map_err(step_err)?.total
            } else {
                let t = match &mut self.trial_board {
                    Some(g) => {
                        g.clone_from(&self.draw_board);
                        g
                    }
                    None => self.trial_board.insert(self.draw_board.clone()),
                };
                if precharge {
                    t.debug_set(SetField::Money(
                        self.live_dollars.add(&PyInt::from(len)).to_f64()?,
                    ));
                }
                t.score_play_only_with_plan(&self.plan, c).map_err(step_err)?.total
            };
            #[cfg(not(feature = "jackdaw_turbo"))]
            let total = {
                let t = match &mut self.trial_board {
                    Some(g) => {
                        g.clone_from(&self.draw_board);
                        g
                    }
                    None => self.trial_board.insert(self.draw_board.clone()),
                };
                if precharge {
                    t.debug_set(SetField::Money(
                        self.live_dollars.add(&PyInt::from(len)).to_f64()?,
                    ));
                }
                play_trial_stock(t, c)?.total
            };
            if !total.is_finite() {
                // Propagate Python's exact ValueError/OverflowError on NaN/Inf immediately.
                let _ = PyInt::from_f64(total)?;
            }
            best_f64 = Some(match best_f64 {
                None => total,
                Some(b) => if total > b { total } else { b },
            });
        }
        match best_f64 {
            Some(v) => Ok(PyInt::from_f64(v)?),
            None => Err(ObsError::Value("max() arg is an empty sequence".into())),
        }
    }
}

/// `_edited_dict(g, hand)` on the snapshot value (views honest and discard: `drop_face_down`, no counter edit, no
/// NOPEEK seed in copy mode).
fn edit_dict(d: &mut Value, hand: Option<&[u32]>) -> Result<(), ObsError> {
    let bad = |what: &str| ObsError::Value(format!("snapshot without {what}"));
    let areas = d.get_mut("areas").and_then(Value::as_object_mut).ok_or_else(|| bad("areas"))?;
    let live_hand: Vec<Value> = areas.get("hand").and_then(Value::as_array).cloned().ok_or_else(|| bad("areas.hand"))?;
    let kept: Vec<Value> =
        live_hand.iter().filter(|c| c.get("facing").and_then(Value::as_str) != Some("back")).cloned().collect();
    let board_hand = match hand {
        None => kept,
        Some(ids) => {
            let deck: Vec<Value> = areas.get("deck").and_then(Value::as_array).cloned().ok_or_else(|| bad("areas.deck"))?;
            let sid = |c: &Value| c.get("sort_id").and_then(Value::as_u64);
            // pool = {sort_id: card for card in live_hand + deck}: a later duplicate would win.
            let pool: Vec<&Value> = live_hand.iter().chain(deck.iter()).collect();
            let mut bh = Vec::with_capacity(ids.len());
            for &i in ids {
                let c = pool
                    .iter()
                    .rev()
                    .find(|c| sid(c) == Some(u64::from(i)))
                    .ok_or_else(|| ObsError::Value(format!("KeyError: {i}")))?;
                bh.push((*c).clone());
            }
            let new_deck: Vec<Value> = deck
                .iter()
                .chain(kept.iter())
                .filter(|c| !sid(c).is_some_and(|s| ids.iter().any(|&i| u64::from(i) == s)))
                .cloned()
                .collect();
            areas.insert("deck".into(), Value::Array(new_deck));
            bh
        }
    };
    areas.insert("hand".into(), Value::Array(board_hand));
    // current_round.hands_left += 0: no change.
    let key = d.get("blind").and_then(|b| b.get("key")).and_then(Value::as_str).map(str::to_owned);
    if key.as_deref() == Some("bl_hook")
        && let Some(b) = d.get_mut("blind").and_then(Value::as_object_mut)
    {
        b.insert("disabled".into(), Value::Bool(true));
    }
    if key.as_deref() == Some("bl_final_bell")
        && let Some(h) = d.pointer_mut("/areas/hand").and_then(Value::as_array_mut)
    {
        for c in h {
            if let Some(a) = c.get_mut("ability").and_then(Value::as_object_mut) {
                a.insert("forced_selection".into(), Value::Null);
            } else {
                return Err(ObsError::Value("KeyError: 'ability'".into()));
            }
        }
    }
    Ok(())
}

/// `score_bounds(live, phase)`: None unless `phase == selecting_hand`, the hand is non-empty and there is a blind.
pub fn score_bounds(game: &Game, phase: Phase) -> Result<Option<Bounds>, ObsError> {
    if phase != Phase::SelectingHand {
        return Ok(None);
    }
    let hand = game.gs.areas.hand();
    let Some(blind) = game.gs.blind.as_ref() else {
        return Ok(None);
    };
    if hand.is_empty() {
        return Ok(None);
    }
    let visible: Vec<u32> = hand
        .iter()
        .enumerate()
        .filter(|(_, c)| c.facing != jackdaw_core::card::Facing::Back)
        .map(|(i, _)| i as u32)
        .collect();
    // need = max(1, int(blind.chips) - int(game.chips))
    let need = PyInt::from(1i64).py_max(PyInt::from_f64(blind.chips)?.sub(&PyInt::from_f64(game.gs.chips)?));
    if visible.is_empty() {
        return Ok(Some(Bounds { need, entries: Vec::new() }));
    }
    let mut scorer = Scorer::new(game, View::Honest, None)?;
    let tooth = blind.key.map_or("", jackdaw_data::BlindId::key) == "bl_tooth" && !blind.disabled;
    let money = PyInt::from_f64(game.gs.dollars)?; // int(game.dollars)
    let combos = structural_combos(scorer.hand());
    let mut entries = Vec::with_capacity(combos.len());
    for combo in combos {
        if tooth {
            // The patch {"dollars"/"money": money - len(combo)} is only validated (`bounds` :807-811).
            let n = PyInt::from(combo.len());
            let want = scorer.live_dollars().sub(&n);
            let patch = money.sub(&n);
            if !scorer.tooth() || patch != want {
                return Err(ObsError::Unsupported(format!(
                    "BoundsRouteError: state_patch {patch} is not the honest Tooth charge ({want})"
                )));
            }
        }
        let (low, high) = scorer.bounds_raw(&combo)?;
        entries.push(BoundEntry {
            combo: combo.iter().map(|&i| visible[i]).collect(),
            low: PyInt::from_f64(low.total)?,
            high: PyInt::from_f64(high.total)?,
            low_type: low.hand_type.name().to_owned(),
        });
    }
    Ok(Some(Bounds { need, entries }))
}

/// obs v2 (`honest_view.score_bounds_v2`): [`score_bounds`] over `combos::structural_combos_v2` of the board hand (the
/// frozen Stone candidate policy); the same result as [`score_bounds`] when the face-up hand holds no Stone.
pub fn score_bounds_v2(game: &Game, phase: Phase) -> Result<Option<Bounds>, ObsError> {
    let mut cached = None;
    let mut combos = Vec::with_capacity(16);
    score_bounds_v2_cached(game, phase, &mut cached, &mut combos)
}

/// [`score_bounds_v2`] reusing a cached `Scorer` and `combos` scratchpad across steps.
pub(crate) fn score_bounds_v2_cached(
    game: &Game,
    phase: Phase,
    cached: &mut Option<Scorer>,
    combos: &mut Vec<SmallCombo>,
) -> Result<Option<Bounds>, ObsError> {
    if phase != Phase::SelectingHand {
        return Ok(None);
    }
    let hand = game.gs.areas.hand();
    let Some(blind) = game.gs.blind.as_ref() else {
        return Ok(None);
    };
    if hand.is_empty() {
        return Ok(None);
    }
    let mut visible_inline = [0u32; 16];
    let mut visible_spill: Vec<u32> = Vec::new();
    let mut n_vis = 0usize;
    for (i, c) in hand.iter().enumerate() {
        if c.facing != jackdaw_core::card::Facing::Back {
            if n_vis < visible_inline.len() {
                visible_inline[n_vis] = i as u32;
            } else {
                if n_vis == visible_inline.len() {
                    visible_spill.extend_from_slice(&visible_inline);
                }
                visible_spill.push(i as u32);
            }
            n_vis += 1;
        }
    }
    let visible: &[u32] = if n_vis <= visible_inline.len() {
        &visible_inline[..n_vis]
    } else {
        &visible_spill
    };
    let need = PyInt::from(1i64).py_max(PyInt::from_f64(blind.chips)?.sub(&PyInt::from_f64(game.gs.chips)?));
    if visible.is_empty() {
        return Ok(Some(Bounds { need, entries: Vec::new() }));
    }
    let scorer = match cached {
        Some(s) => {
            s.reinit_honest(game)?;
            s
        }
        None => cached.insert(Scorer::new(game, View::Honest, None)?),
    };
    let tooth = blind.key.map_or("", jackdaw_data::BlindId::key) == "bl_tooth" && !blind.disabled;
    let money = if tooth { Some(PyInt::from_f64(game.gs.dollars)?) } else { None };
    if structural_combos_v2_into(&scorer.hand, &scorer.hand_stones, combos) {
        let mut entries = Vec::with_capacity(combos.len());
        for &combo in combos.iter() {
            let (raw, len) = combo.unpack();
            let cs = &raw[..len];
            if let Some(money) = &money {
                let n = PyInt::from(len);
                let want = scorer.live_dollars().sub(&n);
                let patch = money.sub(&n);
                if !scorer.tooth() || patch != want {
                    return Err(ObsError::Unsupported(format!(
                        "BoundsRouteError: state_patch {patch} is not the honest Tooth charge ({want})"
                    )));
                }
            }
            let (low, high) = scorer.bounds_raw_sorted(cs)?;
            entries.push(BoundEntry {
                combo: cs.iter().map(|&i| visible[i]).collect(),
                low: PyInt::from_f64(low.total)?,
                high: PyInt::from_f64(high.total)?,
                low_type: low.hand_type.name().to_owned(),
            });
        }
        return Ok(Some(Bounds { need, entries }));
    }
    let fallback_combos = crate::combos::structural_combos_v2(&scorer.hand, &scorer.hand_stones);
    let mut entries = Vec::with_capacity(fallback_combos.len());
    for combo in fallback_combos {
        if let Some(money) = &money {
            let n = PyInt::from(combo.len());
            let want = scorer.live_dollars().sub(&n);
            let patch = money.sub(&n);
            if !scorer.tooth() || patch != want {
                return Err(ObsError::Unsupported(format!(
                    "BoundsRouteError: state_patch {patch} is not the honest Tooth charge ({want})"
                )));
            }
        }
        let (low, high) = scorer.bounds_raw(&combo)?;
        entries.push(BoundEntry {
            combo: combo.iter().map(|&i| visible[i]).collect(),
            low: PyInt::from_f64(low.total)?,
            high: PyInt::from_f64(high.total)?,
            low_type: low.hand_type.name().to_owned(),
        });
    }
    Ok(Some(Bounds { need, entries }))
}

/// Zero-clone fast path for [`score_bounds_v2_cached`]: when `SelectingHand` has no face-down cards,
/// no Hook/Bell/Tooth blind, deterministic hand+jokers, and `plan.readonly_base || plan.can_undo_base`,
/// scores all structural combos directly on `&mut Game` via `score_play_with_plan` (guaranteed bit-exact
/// no-op on `game`) without cloning `Game` into `cached`. Falls back to `score_bounds_v2_cached` otherwise.
#[cfg(feature = "jackdaw_turbo")]
pub(crate) fn score_bounds_v2_direct_mut(
    game: &mut Game,
    phase: Phase,
    cached: &mut Option<Scorer>,
    combos: &mut Vec<SmallCombo>,
) -> Result<Option<Bounds>, ObsError> {
    if phase != Phase::SelectingHand {
        return Ok(None);
    }
    let (hand_len, blind_chips, blind_k, blind_dis) = {
        let Some(blind) = game.gs.blind.as_ref() else {
            return Ok(None);
        };
        let hl = game.gs.areas.hand().len();
        if hl == 0 {
            return Ok(None);
        }
        (hl, blind.chips, blind.key.map_or("", jackdaw_data::BlindId::key), blind.disabled)
    };
    let can_direct = hand_len <= 16
        && blind_k != "bl_hook"
        && blind_k != "bl_final_bell"
        && !(blind_k == "bl_tooth" && !blind_dis)
        && !game.gs.areas.jokers().iter().any(|j| CHANCE_JOKERS.contains(&j.center.key()));
    if can_direct {
        let mut hand_keys = [CardKey { sort_id: 0, rank_id: 0, suit: 0, nominal: 0, face_down: false }; 16];
        let mut hand_stones = [false; 16];
        let mut ok_hand = true;
        for (i, c) in game.gs.areas.hand().iter().enumerate() {
            if c.facing == jackdaw_core::card::Facing::Back || CHANCE_CARDS.contains(&c.center.key()) {
                ok_hand = false;
                break;
            }
            let Some(ck) = try_card_key(c) else {
                ok_hand = false;
                break;
            };
            hand_keys[i] = ck;
            hand_stones[i] = crate::public::is_stone(c);
        }
        if ok_hand {
            // Tags never affect PlayHand LastScore; swap them out temporarily so score_plan()
            // takes the zero-clone path after SkipBlind, and always restore before returning.
            let saved_tags = std::mem::take(&mut game.gs.tags);
            let plan = game.score_plan();
            let direct_res: Result<Option<Bounds>, ObsError> = (|| {
                if structural_combos_v2_into(&hand_keys[..hand_len], &hand_stones[..hand_len], combos) {
                    let need = PyInt::from(1i64).py_max(PyInt::from_f64(blind_chips)?.sub(&PyInt::from_f64(game.gs.chips)?));
                    let mut entries = Vec::with_capacity(combos.len());
                    let mut all_hit = true;
                    for &combo in combos.iter() {
                        let (raw, len) = combo.unpack();
                        let cs = &raw[..len];
                        match game.score_play_with_plan(&plan, cs) {
                            Some(res) => {
                                let s = res.map_err(step_err)?;
                                let score_int = PyInt::from_f64(s.total)?;
                                entries.push(BoundEntry {
                                    combo: cs.iter().map(|&i| i as u32).collect(),
                                    low: score_int.clone(),
                                    high: score_int,
                                    low_type: s.hand_type.name().to_owned(),
                                });
                            }
                            None => {
                                all_hit = false;
                                break;
                            }
                        }
                    }
                    if all_hit {
                        return Ok(Some(Bounds { need, entries }));
                    }
                }
                Ok(None)
            })();
            game.gs.tags = saved_tags;
            if let Some(b) = direct_res? {
                return Ok(Some(b));
            }
        }
    }
    score_bounds_v2_cached(game, phase, cached, combos)
}

#[cfg(not(feature = "jackdaw_turbo"))]
pub(crate) fn score_bounds_v2_direct_mut(
    game: &mut Game,
    phase: Phase,
    cached: &mut Option<Scorer>,
    combos: &mut Vec<SmallCombo>,
) -> Result<Option<Bounds>, ObsError> {
    score_bounds_v2_cached(game, phase, cached, combos)
}
