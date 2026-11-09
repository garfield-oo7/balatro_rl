//! PIECE C (stub from piece A; interface frozen): hand adaptation and structural combos.
//!
//! Replaces `rust_view.adapt` (`scripts/rust_view.py:103-117`, the fields `structural_combos` reads) and
//! `hand_combos.structural_combos` (`scripts/hand_combos.py:24-63`). Spec: `scratch/wrappers.md` 2.4. Piece D
//! consumes both (the discard boards run `structural_combos` on the board hand: kept cards, then drawn ones).

use jackdaw_core::card::Card;

use crate::types::CardKey;

/// `adapt(card)` as `structural_combos`, `keep_sets` and `draw_gaps` read it: `base.id`, `base.suit`
/// (index into `types::SUITS`), `base.nominal`; `face_down` from `facing`.
pub fn card_key(card: &Card) -> CardKey {
    let _ = card;
    todo!("piece C: combos::card_key")
}

/// `structural_combos(hand)`: sorted unique index tuples (lexicographic), ties by stable sort on -nominal.
pub fn structural_combos(hand: &[CardKey]) -> Vec<Vec<usize>> {
    let _ = hand;
    todo!("piece C: combos::structural_combos")
}
