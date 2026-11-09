//! PIECE C (stub from piece A; interface frozen): `menu`, `menu_high`, `menu_hidden`.
//!
//! Replaces `honest_view.compute_honest_menus(table, bounds, live_hand(cache), size)`
//! (`scripts/honest_view.py:148-164`). Spec: `scratch/wrappers.md` 2.5. `low[i] = min(3.0, lo / need)` with
//! Python int/int division (`pyint::py_truediv_i128`), then f32.

use jackdaw_core::game::Game;

use crate::types::{Bounds, ObsError, TableEntry};

/// Fills the three arrays (each `table`-slot indexed, length A; the caller zeroes them first). `game` gives
/// `live_hand(cache)`: the hand in hand play (face-down indices for `menu_hidden`), empty otherwise.
pub fn compute_honest_menus(
    table: &[TableEntry],
    bounds: Option<&Bounds>,
    game: &Game,
    low: &mut [f32],
    high: &mut [f32],
    hidden: &mut [f32],
) -> Result<(), ObsError> {
    let _ = (table, bounds, game, low, high, hidden);
    // STUB (piece C): all zeros.
    Ok(())
}
