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

use jackdaw_core::action::Action;
use jackdaw_core::debug::SetField;
use jackdaw_core::game::{Game, StepError};
use jackdaw_core::rng::RollBound;
use jackdaw_core::state::Phase;
use serde_json::Value;

use crate::combos::{structural_combos, try_card_key};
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

/// A Scorer over the live game: `Scorer(cache, hand=None|cards, view=...)`.
pub struct Scorer {
    view: View,
    route: Route,
    base: Game,
    low_board: Option<Game>,
    high_board: Option<Game>,
    hand: Vec<CardKey>,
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
        let tooth = base.gs.blind.as_ref().is_some_and(|b| !b.disabled) && blind_key(&base) == Some("bl_tooth");
        let mut hand = Vec::with_capacity(base.gs.areas.hand().len());
        for c in base.gs.areas.hand().iter() {
            hand.push(try_card_key(c).ok_or_else(|| {
                ObsError::Unsupported(format!("board hand card {} has no base (Python: AttributeError)", c.sort_id))
            })?);
        }
        let deterministic = !base.gs.areas.jokers().iter().any(|j| CHANCE_JOKERS.contains(&j.center.key()))
            && !base.gs.areas.hand().iter().any(|c| CHANCE_CARDS.contains(&c.center.key()));
        Ok(Scorer { view, route, base, low_board: None, high_board: None, hand, deterministic, tooth, live_dollars })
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

    /// `_api_board(which)`: a clone of the base board with the roll bound set, built once.
    fn bound_board(&mut self, which: RollBound) -> &Game {
        let slot = match which {
            RollBound::Low => &mut self.low_board,
            RollBound::High => &mut self.high_board,
        };
        if slot.is_none() {
            let mut b = self.base.clone();
            b.set_roll_bound(Some(which));
            *slot = Some(b);
        }
        slot.as_ref().unwrap()
    }

    /// `_play(board, d, combo, full=False)` → `_trial` + `PlayHand` + `last_score`.
    fn play(view: View, tooth: bool, live_dollars: &PyInt, board: &Game, combo: &[usize]) -> Result<Score, ObsError> {
        let mut t = board.clone();
        if tooth_precharge(view) && tooth {
            // debug_set(money=live_dollars + len(combo)): Python's float(int), round to nearest even (OverflowError
            // past f64).
            t.debug_set(SetField::Money(live_dollars.add(&PyInt::from(combo.len())).to_f64()?));
        }
        let action = Action::from_json(&serde_json::json!(["PlayHand", combo])).map_err(ObsError::Value)?;
        t.step_in_place(&action).map_err(step_err)?;
        let s = t.gs.sim.last_score.ok_or_else(|| ObsError::State("a play recorded no last_score".into()))?;
        Ok(Score { total: s.total, chips: s.chips, mult: s.mult, hand_type: s.hand_type.name().to_owned() })
    }

    fn play_base(&self, combo: &[usize]) -> Result<Score, ObsError> {
        Self::play(self.view, self.tooth, &self.live_dollars, &self.base, combo)
    }

    fn play_bound(&mut self, which: RollBound, combo: &[usize]) -> Result<Score, ObsError> {
        let (view, tooth, dollars) = (self.view, self.tooth, self.live_dollars.clone());
        let board = self.bound_board(which);
        Self::play(view, tooth, &dollars, board, combo)
    }

    /// `scorer.score(combo)`: the base board's play.
    pub fn score(&self, combo: &[usize]) -> Result<Score, ObsError> {
        self.play_base(combo)
    }

    /// `scorer.low(combo)` (`rust_score.py:820-826`): the base board if deterministic, else the low board.
    pub fn low(&mut self, combo: &[usize]) -> Result<Score, ObsError> {
        if self.deterministic {
            return self.play_base(combo);
        }
        self.play_bound(RollBound::Low, combo)
    }

    /// `scorer.bounds(combo)` (`rust_score.py:803-818`): `(low, high)`; low before high, as Python plays them.
    pub fn bounds(&mut self, combo: &[usize]) -> Result<(Score, Score), ObsError> {
        if self.deterministic {
            let s = self.play_base(combo)?;
            return Ok((s.clone(), s));
        }
        let low = self.play_bound(RollBound::Low, combo)?;
        let high = self.play_bound(RollBound::High, combo)?;
        Ok((low, high))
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
        let (low, high) = scorer.bounds(&combo)?;
        entries.push(BoundEntry {
            combo: combo.iter().map(|&i| visible[i]).collect(),
            low: PyInt::from_f64(low.total)?,
            high: PyInt::from_f64(high.total)?,
            low_type: low.hand_type,
        });
    }
    Ok(Some(Bounds { need, entries }))
}

/// obs v2 (`honest_view.score_bounds_v2`): [`score_bounds`] over `combos::structural_combos_v2` of the board hand (the
/// frozen Stone candidate policy); the same result as [`score_bounds`] when the face-up hand holds no Stone.
pub fn score_bounds_v2(game: &Game, phase: Phase) -> Result<Option<Bounds>, ObsError> {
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
    let need = PyInt::from(1i64).py_max(PyInt::from_f64(blind.chips)?.sub(&PyInt::from_f64(game.gs.chips)?));
    if visible.is_empty() {
        return Ok(Some(Bounds { need, entries: Vec::new() }));
    }
    let mut scorer = Scorer::new(game, View::Honest, None)?;
    let tooth = blind.key.map_or("", jackdaw_data::BlindId::key) == "bl_tooth" && !blind.disabled;
    let money = PyInt::from_f64(game.gs.dollars)?;
    let combos = crate::combos::structural_combos_v2(scorer.hand(), &scorer.hand_stones());
    let mut entries = Vec::with_capacity(combos.len());
    for combo in combos {
        if tooth {
            let n = PyInt::from(combo.len());
            let want = scorer.live_dollars().sub(&n);
            let patch = money.sub(&n);
            if !scorer.tooth() || patch != want {
                return Err(ObsError::Unsupported(format!(
                    "BoundsRouteError: state_patch {patch} is not the honest Tooth charge ({want})"
                )));
            }
        }
        let (low, high) = scorer.bounds(&combo)?;
        entries.push(BoundEntry {
            combo: combo.iter().map(|&i| visible[i]).collect(),
            low: PyInt::from_f64(low.total)?,
            high: PyInt::from_f64(high.total)?,
            low_type: low.hand_type,
        });
    }
    Ok(Some(Bounds { need, entries }))
}
