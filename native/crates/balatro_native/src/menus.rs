//! PIECE C: `menu`, `menu_high`, `menu_hidden`.
//!
//! Replaces `honest_view.compute_honest_menus(table, bounds, live_hand(cache), size)`
//! (`scripts/honest_view.py:148-164`). Spec: `scratch/wrappers.md` 2.5. `low[i] = min(3.0, lo / need)` with
//! Python int/int division (`pyint::py_truediv_i128`), then f32 (numpy's assignment: round to nearest even).

use jackdaw_core::card::Facing;
use jackdaw_core::game::Game;

use crate::pyint::py_truediv_i128;
use crate::types::{Bounds, ObsError, TableEntry};

/// `PLAY_HAND_TYPE`.
const PLAY_HAND: u8 = 0;

/// Python's `min(3.0, x)`: the first argument unless `x` is smaller.
fn cap3(x: f64) -> f64 {
    if x < 3.0 { x } else { 3.0 }
}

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
    let Some(bounds) = bounds else {
        return Ok(());
    };
    // bounds is Some only in hand play, where live_hand is the live hand.
    let hidden_idx: Vec<u32> = game
        .gs
        .areas
        .hand()
        .iter()
        .enumerate()
        .filter(|(_, c)| c.facing == Facing::Back)
        .map(|(i, _)| i as u32)
        .collect();
    let size = low.len();
    // slot[tuple(fa.card_target)] = i: a later entry with the same cards wins.
    let mut slot: std::collections::HashMap<&[u32], usize> = std::collections::HashMap::new();
    for (i, fa) in table.iter().take(size).enumerate() {
        if fa.action_type != PLAY_HAND {
            continue;
        }
        let cards: &[u32] = fa
            .cards
            .as_deref()
            .ok_or_else(|| ObsError::Value("TypeError: PlayHand entry without card_target".into()))?;
        slot.insert(cards, i);
        if !hidden_idx.is_empty() && cards.iter().any(|c| hidden_idx.contains(c)) {
            hidden[i] = 1.0;
        }
    }
    for e in &bounds.entries {
        if let Some(&i) = slot.get(e.combo.as_slice()) {
            low[i] = cap3(py_truediv_i128(e.low, bounds.need)?) as f32;
            high[i] = cap3(py_truediv_i128(e.high, bounds.need)?) as f32;
        }
    }
    Ok(())
}
