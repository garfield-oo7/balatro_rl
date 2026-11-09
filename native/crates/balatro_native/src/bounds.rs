//! PIECE C (stub from piece A; interface frozen): the what-if boards (`rust_score.Scorer`) and
//! `honest_view.score_bounds`.
//!
//! Replaces `scripts/honest_view.py:99-123` (`score_bounds`) and `scripts/rust_score.py` `Scorer` (`:501-882`):
//! API-route semantics (clone, Hook disabled, Bell cleared, `roll_bound` low/high boards when not deterministic,
//! a real trial step per combo reading `last_score`), and the face-down route (the dict route's board: the
//! face-down cards **deleted** from the hand; build it with `engine::replace_state` on a clone when the phase is
//! unchanged, Sol amendment 4). Spec: `scratch/wrappers.md` 2.4, F2. Trial boards may use `step_in_place` on
//! discarded clones; a NotPorted or Illegal error inside a trial propagates as `ObsError` (Python does not catch
//! it). Use `pyint` for `int(total)` and `/ need`.
//!
//! Piece D builds discard boards through [`Scorer::new`] with `View::Discard` and a hand of sort ids
//! (`debug_set_hand`, kept cards first then drawn ones).

use jackdaw_core::game::Game;
use jackdaw_core::state::Phase;

use crate::types::{Bounds, CardKey, ObsError, Score, View};

/// A Scorer over the live game: `Scorer(cache, hand=None|cards, view=...)`.
pub struct Scorer {
    // piece C: base board, lazily built low/high boards, adapted hand, deterministic flag, Tooth, live dollars...
    _todo: (),
}

impl Scorer {
    /// `Scorer(live, hand, view)`: `hand` = sort ids for `debug_set_hand` (discard view), None for the live hand.
    pub fn new(game: &Game, view: View, hand: Option<&[u32]>) -> Result<Scorer, ObsError> {
        let _ = (game, view, hand);
        todo!("piece C: Scorer::new")
    }

    /// `scorer.hand`: the board hand, adapted (face-down cards dropped in both views).
    pub fn hand(&self) -> &[CardKey] {
        todo!("piece C: Scorer::hand")
    }

    /// `scorer.deterministic` (`is_static_deterministic`).
    pub fn deterministic(&self) -> bool {
        todo!("piece C: Scorer::deterministic")
    }

    /// `scorer.low(combo)` (`rust_score.py:820-826`): the base board if deterministic, else the low board.
    pub fn low(&mut self, combo: &[usize]) -> Result<Score, ObsError> {
        let _ = combo;
        todo!("piece C: Scorer::low")
    }

    /// `scorer.bounds(combo)` (`rust_score.py:803-818`): `(low, high)`.
    pub fn bounds(&mut self, combo: &[usize]) -> Result<(Score, Score), ObsError> {
        let _ = combo;
        todo!("piece C: Scorer::bounds")
    }
}

/// `score_bounds(live, phase)`: None unless `phase == selecting_hand`, the hand is non-empty and there is a blind.
pub fn score_bounds(game: &Game, phase: Phase) -> Result<Option<Bounds>, ObsError> {
    let _ = (game, phase);
    // STUB (piece C): no bounds.
    Ok(None)
}
