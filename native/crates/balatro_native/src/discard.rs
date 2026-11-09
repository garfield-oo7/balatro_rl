//! PIECE D (stub from piece A; interface frozen): run10's discard menu (`menu_discard`, `menu_discard_ratio`)
//! and the `discards_left` memo.
//!
//! Replaces `discard_menu.compute_discard_menu` (`scripts/discard_menu.py:89-`), `_state_seed`
//! (`:58`, `repr(...)` then `zlib.crc32` → `nprng::crc32`), `best_low` (`:69`, a `bounds::Scorer` with
//! `View::Discard` and a hand of sort ids), `hand_combos.keep_sets` (`scripts/hand_combos.py:79-`) and
//! `rust_view.DiscardsLeftMemo` (`scripts/rust_view.py:125-142`). Spec: `scratch/wrappers.md` 2.6, 5.2-5.3, 7.
//! RNG (Sol amendment 3b): a fresh `NpRng::default_rng(u128::from(crc))` per decision, `choice(len(deck), k)`
//! in numpy's (unsorted) order.

use jackdaw_core::game::Game;
use jackdaw_core::state::Phase;

use crate::types::{Bounds, ObsError, TableEntry};

/// `DiscardsLeftMemo`: 42404f6's top-level `discards_left`; None until the episode's first PlayHand.
#[derive(Clone, Debug, Default, PartialEq, Eq, serde::Serialize, serde::Deserialize)]
pub struct DiscardsLeftMemo {
    pub value: Option<i64>,
}

impl DiscardsLeftMemo {
    pub fn reset(&mut self) {
        self.value = None;
    }

    /// `get(default)`.
    pub fn get(&self, default: i64) -> i64 {
        self.value.unwrap_or(default)
    }

    /// `before_step(game, action)`: on a PlayHand (type 0) entry, `value = int(game.discards_left)` read before
    /// the step.
    pub fn before_step(&mut self, game: &Game, entry: &TableEntry) -> Result<(), ObsError> {
        if entry.action_type == 0 {
            let v = crate::pyint::py_int_from_f64(game.gs.current_round.discards_left)?;
            self.value = Some(i64::try_from(v).map_err(|_| ObsError::Unsupported("discards_left beyond i64".into()))?);
        }
        Ok(())
    }
}

/// `compute_discard_menu(cache, phase, bounds, table, size, draws, memo)`: fills `p` (`menu_discard`) and
/// `ratio` (`menu_discard_ratio`), both length A and zeroed by the caller. Returns the crc32 seed when the menu
/// drew (the recorder's `fx.dseed`), None when a gate kept it off.
#[allow(clippy::too_many_arguments)]
pub fn compute_discard_menu(
    game: &Game,
    phase: Phase,
    bounds: Option<&Bounds>,
    table: &[TableEntry],
    draws: usize,
    memo: &DiscardsLeftMemo,
    p: &mut [f32],
    ratio: &mut [f32],
) -> Result<Option<u32>, ObsError> {
    let _ = (game, phase, bounds, table, draws, memo, p, ratio);
    // STUB (piece D): all zeros, no draw.
    Ok(None)
}
