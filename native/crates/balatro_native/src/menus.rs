//! PIECE C: `menu`, `menu_high`, `menu_hidden`.
//!
//! Replaces `honest_view.compute_honest_menus(table, bounds, live_hand(cache), size)`
//! (`scripts/honest_view.py:148-164`). Spec: `scratch/wrappers.md` 2.5. `low[i] = min(3.0, lo / need)` with
//! Python int/int division (`PyInt::truediv`, unbounded), then f32 (numpy's assignment: round to nearest even).

use jackdaw_core::card::Facing;
use jackdaw_core::game::Game;

use crate::types::{Bounds, ObsError, TableEntry};

/// `PLAY_HAND_TYPE`.
const PLAY_HAND: u8 = 0;

/// Python's `min(3.0, x)`: the first argument unless `x` is smaller.
fn cap3(x: f64) -> f64 {
    if x < 3.0 { x } else { 3.0 }
}

/// Pack up to 5 card indices (< 256) into a single u64 key for zero-alloc exact matching.
#[inline]
fn pack_cards(cards: &[u32]) -> Option<u64> {
    if cards.len() > 5 {
        return None;
    }
    let mut k = cards.len() as u64;
    for (i, &c) in cards.iter().enumerate() {
        if c >= 256 {
            return None;
        }
        k |= u64::from(c) << (8 * (i + 1));
    }
    Some(k)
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
    let hand = game.gs.areas.hand();
    let mut hidden_mask = 0u64;
    let mut hidden_spill: Vec<u32> = Vec::new();
    for (i, c) in hand.iter().enumerate() {
        if c.facing == Facing::Back {
            if i < 64 {
                hidden_mask |= 1u64 << i;
            } else {
                hidden_spill.push(i as u32);
            }
        }
    }
    let any_hidden = hidden_mask != 0 || !hidden_spill.is_empty();
    let size = low.len();

    // Fast zero-alloc path: typically 2..=12 bound entries, all <= 5 cards and < 256.
    let m = bounds.entries.len();
    if m <= 32 {
        let mut target_keys = [0u64; 32];
        let mut all_packed = true;
        for (j, e) in bounds.entries.iter().enumerate() {
            if let Some(k) = pack_cards(&e.combo) {
                target_keys[j] = k;
            } else {
                all_packed = false;
                break;
            }
        }
        if all_packed {
            let mut found = [usize::MAX; 32];
            for (i, fa) in table.iter().take(size).enumerate() {
                if fa.action_type != PLAY_HAND {
                    continue;
                }
                let cards: &[u32] = fa
                    .cards
                    .as_deref()
                    .ok_or_else(|| ObsError::Value("TypeError: PlayHand entry without card_target".into()))?;
                if any_hidden
                    && cards.iter().any(|&c| {
                        if (c as usize) < 64 {
                            (hidden_mask & (1u64 << c)) != 0
                        } else {
                            hidden_spill.contains(&c)
                        }
                    })
                {
                    hidden[i] = 1.0;
                }
                if let Some(k) = pack_cards(cards) {
                    for j in 0..m {
                        if target_keys[j] == k {
                            found[j] = i;
                        }
                    }
                }
            }
            for (j, e) in bounds.entries.iter().enumerate() {
                let i = found[j];
                if i != usize::MAX {
                    low[i] = cap3(e.low.truediv(&bounds.need)?) as f32;
                    high[i] = cap3(e.high.truediv(&bounds.need)?) as f32;
                }
            }
            return Ok(());
        }
    }

    // Fallback for >32 entries or huge hand indices.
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
        if any_hidden
            && cards.iter().any(|&c| {
                if (c as usize) < 64 {
                    (hidden_mask & (1u64 << c)) != 0
                } else {
                    hidden_spill.contains(&c)
                }
            })
        {
            hidden[i] = 1.0;
        }
    }
    for e in &bounds.entries {
        if let Some(&i) = slot.get(e.combo.as_slice()) {
            low[i] = cap3(e.low.truediv(&bounds.need)?) as f32;
            high[i] = cap3(e.high.truediv(&bounds.need)?) as f32;
        }
    }
    Ok(())
}
