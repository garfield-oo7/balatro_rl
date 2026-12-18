//! PIECE B: `hand_summary` (61 floats), the honest hand summary of run07 and run10.
//!
//! Replaces, exactly (spec `scratch/wrappers.md` 2.3 and 10; the Python source is the authority):
//! - `honest_view.compute_honest_features(live, phase, bounds)` (`scripts/honest_view.py:126-145`), with
//!   `hand_features.any_phase_hand` (`scripts/hand_features.py:90-98`): the hand area in every phase;
//! - `hand_features.features_from` (`scripts/hand_features.py:137-161`) and `deck_features` (`:125-134`);
//! - `hand_combos.draw_gaps` (`scripts/hand_combos.py:66-76`), read here straight from the hand cards
//!   (piece C's `card_key` is not used).
//!
//! Layout: `[0:46]` `features_from(game.deck, face-up hand, low bounds)`; `[46]` best high / need; `[47]` 1 if that
//! clears; `[48:60]` best high per hand type / need; `[60]` face-down hand cards / 8.
//!
//! Arithmetic:
//! - Every value is computed in f64 (Python float) and rounded once to f32 on assignment, except the deck's
//!   rank and suit tallies: `f[i] += 0.25` and `f[i] += 1/13` on a float32 array under numpy 2.x (NEP 50: the
//!   Python float is weak, so it is rounded to float32 and added in float32), one card at a time in list order.
//! - `score / need`, `gap / 5`, `len(deck) / 52`, `hidden / 8` are Python int/int true division
//!   (`PyInt::truediv`, correctly rounded for any size).
//! - `min(3.0, x)` returns `x` when `x < 3.0`, else `3.0` (Python's `min` keeps the first of equal items).
//! - First-maximum ties: `best_score`/`best_type` and `best_per_type` change only on a strictly greater score,
//!   in the combo order of `bounds` (sorted by `structural_combos`).
//!
//! `phase` is unused, as in Python: `compute_honest_features` takes it but reads only `bounds`, which
//! `score_bounds` sets to None outside `selecting_hand`. So `bounds.is_some()` is the only switch for `[0:28]`.
//!
//! Edge case (wrappers.md 2.3): every hand card face down in hand play gives `bounds = (need, [])`: `f[0] =
//! min(3, -1/need)` is negative, `f[2] = 1` (High Card), `f[26] = f[27] = 1` (`draw_gaps([])` = (5, 5)), and
//! `f[46:60] = 0`.
//!
//! Errors: a deck or face-up hand card with no `base` raises in Python (`RANK_ID[None]` / `None.id`); here it is
//! `ObsError::Value`. Playing cards always carry a base, so this is unreachable on real states.

use jackdaw_core::card::{Card, Facing, Suit};
use jackdaw_core::game::Game;
use jackdaw_core::state::Phase;

use crate::pyint::PyInt;
use crate::types::{Bounds, N_HONEST, ObsError};

/// `hand_features.N_FEATURES`.
pub const N_FEATURES: usize = 46;

/// `hand_features.HAND_TYPES` (`scripts/hand_features.py:61-62`), in order.
pub const HAND_TYPES: [&str; 12] = [
    "High Card",
    "Pair",
    "Two Pair",
    "Three of a Kind",
    "Straight",
    "Flush",
    "Full House",
    "Four of a Kind",
    "Straight Flush",
    "Five of a Kind",
    "Flush House",
    "Flush Five",
];

fn hand_type_index(t: &str) -> Option<usize> {
    HAND_TYPES.iter().position(|&h| h == t)
}

/// Python's `min(3.0, x)` for a float `x` (no NaN reaches here: int/int division).
fn min3(x: f64) -> f64 {
    if x < 3.0 { x } else { 3.0 }
}

/// `min(3.0, a / b)` with Python int/int true division.
fn ratio3(a: &PyInt, b: &PyInt) -> Result<f32, ObsError> {
    Ok(min3(a.truediv(b)?) as f32)
}

/// `a / b` for small ints (counts).
fn div(a: i128, b: i128) -> Result<f64, ObsError> {
    Ok(PyInt::from(a).truediv(&PyInt::from(b))?)
}

/// `(rank_id, SUITS index)` of a card: `RANK_ID[c.rank]` (2..14, ace 14) and `SUITS.index(c.suit)`.
#[inline]
fn rank_suit(c: &Card, area: &str) -> Result<(u8, usize), ObsError> {
    let b = c.base.as_ref().ok_or_else(|| ObsError::Value(format!("{area} card {} has no base (RANK_ID[None])", c.sort_id)))?;
    let s = match b.suit {
        Suit::Spades => 0,
        Suit::Hearts => 1,
        Suit::Clubs => 2,
        Suit::Diamonds => 3,
    };
    Ok((b.value.id(), s))
}

/// `deck_features(f, game.deck)` (`scripts/hand_features.py:125-134`): `f[28:41]` rank counts / 4, `f[41:45]`
/// suit counts / 13 (both accumulated in float32), `f[45] = len(deck) / 52`. `Game.deck` is the snapshot's
/// `"deck"` area (`jackdaw/core/game.py:291`, the draw pile) in list order.
fn deck_features(f: &mut [f32; N_HONEST], game: &Game) -> Result<(), ObsError> {
    let quarter = 0.25f64 as f32;
    let thirteenth = (1.0f64 / 13.0) as f32;
    let deck = game.gs.areas.deck();
    for c in deck.iter() {
        let (rid, s) = rank_suit(c, "deck")?;
        let r = i32::from(rid) - 2;
        if (0..13).contains(&r) {
            let i = 28 + r as usize;
            f[i] += quarter;
        }
        f[41 + s] += thirteenth;
    }
    f[45] = div(deck.len() as i128, 52)? as f32;
    Ok(())
}

/// `draw_gaps(hand)` (`scripts/hand_combos.py:66-76`) over the face-up hand cards: (cards short of a straight,
/// cards short of a flush). `([] → (5, 5))`.
pub fn draw_gaps<'a>(cards: impl IntoIterator<Item = &'a Card>) -> Result<(i128, i128), ObsError> {
    let mut ranks = [false; 15];
    let mut suits = [0i128; 4];
    for c in cards {
        let (rid, s) = rank_suit(c, "hand")?;
        ranks[usize::from(rid)] = true;
        suits[s] += 1;
    }
    if ranks[14] {
        ranks[1] = true;
    }
    let best_window = (1..=10usize).map(|low| (low..low + 5).filter(|&r| ranks[r]).count() as i128).max().unwrap_or(0);
    let best_suit = suits.iter().copied().max().unwrap_or(0);
    Ok(((5 - best_window).max(0), (5 - best_suit).max(0)))
}

/// Writes `hand_summary` into `out` (the caller zeroes it first): `compute_honest_features(cache, phase, bounds)`.
pub fn hand_summary(game: &Game, phase: Phase, bounds: Option<&Bounds>, out: &mut [f32; N_HONEST]) -> Result<(), ObsError> {
    let _ = phase; // unused in Python too (module doc)
    let f = out;
    let hand = game.gs.areas.hand();

    // ---- features_from(game.deck, view, low)  [0:46]
    deck_features(f, game)?;
    if let Some(b) = bounds {
        let need = &b.need;
        let minus1 = PyInt::from(-1i64);
        // best over the low bounds: first maximum, keyed by the low hand type
        let mut best_per_type: Vec<(&str, &PyInt)> = Vec::new();
        let (mut best_score, mut best_type): (&PyInt, &str) = (&minus1, "High Card");
        for e in &b.entries {
            let t = e.low_type.as_str();
            let score = &e.low;
            match best_per_type.iter_mut().find(|(k, _)| *k == t) {
                Some(slot) => {
                    if score > slot.1 {
                        slot.1 = score;
                    }
                }
                None => {
                    if *score > minus1 {
                        best_per_type.push((t, score));
                    }
                }
            }
            if score > best_score {
                best_score = score;
                best_type = t;
            }
        }
        f[0] = ratio3(best_score, need)?;
        f[1] = if best_score >= need { 1.0 } else { 0.0 };
        if let Some(i) = hand_type_index(best_type) {
            f[2 + i] = 1.0;
        }
        for &(t, score) in &best_per_type {
            if let Some(i) = hand_type_index(t) {
                f[14 + i] = ratio3(score, need)?;
            }
        }
        let (gs_short, fl_short) = draw_gaps(hand.iter().filter(|c| c.facing != Facing::Back))?;
        f[26] = div(gs_short, 5)? as f32;
        f[27] = div(fl_short, 5)? as f32;
    }

    // ---- [60]: face-down cards in hand, every phase (any_phase_hand)
    let hidden = hand.iter().filter(|c| c.facing == Facing::Back).count() as i128;
    f[60] = div(hidden, 8)? as f32;

    // ---- [46:60]: the high bounds, when there is at least one combo
    let Some(b) = bounds else { return Ok(()) };
    if b.entries.is_empty() {
        return Ok(());
    }
    let need = &b.need;
    let minus1 = PyInt::from(-1i64);
    // best_per_type[htype] = max(high, best_per_type.get(htype, -1)): equal ints are interchangeable
    let mut best_per_type: Vec<(&str, &PyInt)> = Vec::new();
    for e in &b.entries {
        let t = e.low_type.as_str();
        match best_per_type.iter_mut().find(|(k, _)| *k == t) {
            Some(slot) => slot.1 = slot.1.max(&e.high),
            None => best_per_type.push((t, (&e.high).max(&minus1))),
        }
    }
    let best = best_per_type.iter().map(|&(_, h)| h).max().expect("non-empty");
    f[46] = ratio3(best, need)?;
    f[47] = if best >= need { 1.0 } else { 0.0 };
    for &(t, high) in &best_per_type {
        if let Some(i) = hand_type_index(t) {
            f[48 + i] = ratio3(high, need)?;
        }
    }
    Ok(())
}

/// obs v2 (`honest_view.compute_honest_features_v2(live, phase, bounds, f_on=, allowed=)`), into `out` (zeroed by the
/// caller): tallies by `public::deck_tallies` (Stones out; zero under gate F; the pile size always); in hand play
/// (`bounds` is Some) the gaps over the face-up non-Stone cards even when scores are off, and the low-bound score
/// fields only when `allowed` and there are combos; `[60]` face-down cards / 8; the high-bound fields when `allowed` and there are combos.
pub fn hand_summary_v2(
    game: &Game,
    bounds: Option<&Bounds>,
    f_on: bool,
    allowed: bool,
    out: &mut [f32; N_HONEST],
) -> Result<(), ObsError> {
    let f = out;
    let hand = game.gs.areas.hand();
    crate::public::deck_tallies(&mut f[..], game, f_on)?;
    if let Some(b) = bounds {
        if allowed && !b.entries.is_empty() {
            // no candidate (every hand card face down, gate F): score fields stay 0 (Sol code r1.4; v1 wrote -1 there)
            let need = &b.need;
            let minus1 = PyInt::from(-1i64);
            let mut best_per_type: Vec<(&str, &PyInt)> = Vec::new();
            let (mut best_score, mut best_type): (&PyInt, &str) = (&minus1, "High Card");
            for e in &b.entries {
                let t = e.low_type.as_str();
                let score = &e.low;
                match best_per_type.iter_mut().find(|(k, _)| *k == t) {
                    Some(slot) => {
                        if score > slot.1 {
                            slot.1 = score;
                        }
                    }
                    None => {
                        if *score > minus1 {
                            best_per_type.push((t, score));
                        }
                    }
                }
                if score > best_score {
                    best_score = score;
                    best_type = t;
                }
            }
            f[0] = ratio3(best_score, need)?;
            f[1] = if best_score >= need { 1.0 } else { 0.0 };
            if let Some(i) = hand_type_index(best_type) {
                f[2 + i] = 1.0;
            }
            for &(t, score) in &best_per_type {
                if let Some(i) = hand_type_index(t) {
                    f[14 + i] = ratio3(score, need)?;
                }
            }
        }
        let (gs_short, fl_short) =
            draw_gaps(hand.iter().filter(|c| c.facing != Facing::Back && !crate::public::is_stone(c)))?;
        f[26] = div(gs_short, 5)? as f32;
        f[27] = div(fl_short, 5)? as f32;
    }
    let hidden = hand.iter().filter(|c| c.facing == Facing::Back).count() as i128;
    f[60] = div(hidden, 8)? as f32;
    if !allowed {
        return Ok(());
    }
    let Some(b) = bounds else { return Ok(()) };
    if b.entries.is_empty() {
        return Ok(());
    }
    let need = &b.need;
    let minus1 = PyInt::from(-1i64);
    let mut best_per_type: Vec<(&str, &PyInt)> = Vec::new();
    for e in &b.entries {
        let t = e.low_type.as_str();
        match best_per_type.iter_mut().find(|(k, _)| *k == t) {
            Some(slot) => slot.1 = slot.1.max(&e.high),
            None => best_per_type.push((t, (&e.high).max(&minus1))),
        }
    }
    let best = best_per_type.iter().map(|&(_, h)| h).max().expect("non-empty");
    f[46] = ratio3(best, need)?;
    f[47] = if best >= need { 1.0 } else { 0.0 };
    for &(t, high) in &best_per_type {
        if let Some(i) = hand_type_index(t) {
            f[48 + i] = ratio3(high, need)?;
        }
    }
    Ok(())
}
