//! PIECE C: hand adaptation and structural combos.
//!
//! Replaces `rust_view.adapt` (`scripts/rust_view.py:103-117`, the fields `structural_combos` reads) and
//! `hand_combos.structural_combos` (`scripts/hand_combos.py:24-63`). Spec: `scratch/wrappers.md` 2.4. Piece D
//! consumes both (the discard boards run `structural_combos` on the board hand: kept cards, then drawn ones).
//!
//! Exactness: every Python `sorted(..., key=-nominal)` is a **stable** sort, reproduced with `sort_by_key`
//! (stable); ties between equal nominals (10, J, Q, K all have nominal 10) keep the lower hand index. The
//! output is `sorted(set(...))`: a `BTreeSet<Vec<usize>>`, whose order (lexicographic, a prefix first) is
//! Python's tuple order.

use std::collections::BTreeSet;

use jackdaw_core::card::{Card, Facing};

use crate::types::{CardKey, SUITS};

/// `adapt(card)` as `structural_combos`, `keep_sets` and `draw_gaps` read it: `base.id`, `base.suit`
/// (index into `types::SUITS`, mapped by name: jackdaw's `Suit` discriminants are in a different order),
/// `base.nominal`; `face_down` from `facing`.
///
/// Panics on a card without a base (not a playing card): Python's `rank_id(c)` raises `AttributeError` there.
/// [`try_card_key`] is the fallible form; the Scorer uses it.
pub fn card_key(card: &Card) -> CardKey {
    try_card_key(card).expect("card_key: a hand card without a base (Python: AttributeError on base.id)")
}

/// [`card_key`], or None for a card without a base.
pub fn try_card_key(card: &Card) -> Option<CardKey> {
    let b = card.base.as_ref()?;
    let name = b.suit.name();
    let suit = SUITS.iter().position(|s| *s == name).expect("suit name in SUITS") as u8;
    let nominal = b.nominal();
    debug_assert!(nominal.fract() == 0.0 && (2.0..=11.0).contains(&nominal));
    Some(CardKey {
        sort_id: card.sort_id,
        rank_id: b.id(),
        suit,
        nominal: nominal as u8,
        face_down: card.facing == Facing::Back,
    })
}

/// `sorted(idx, key=lambda i: -nominal(i))`: stable, descending nominal.
fn by_nominal_desc(hand: &[CardKey], idx: &[usize]) -> Vec<usize> {
    let mut v = idx.to_vec();
    v.sort_by_key(|&i| std::cmp::Reverse(hand[i].nominal));
    v
}

fn sorted_tuple(v: &[usize]) -> Vec<usize> {
    let mut t = v.to_vec();
    t.sort_unstable(); // distinct indices: stability is irrelevant
    t
}

/// `structural_combos(hand)`: sorted unique index tuples (lexicographic), ties by stable sort on -nominal.
pub fn structural_combos(hand: &[CardKey]) -> Vec<Vec<usize>> {
    // by_rank / by_suit: indices in hand order per key. The dict iteration order of by_rank only matters through
    // `groups` (sorted below); by_suit's order only feeds the set.
    let mut by_rank: Vec<(u8, Vec<usize>)> = Vec::new();
    let mut by_suit: Vec<(u8, Vec<usize>)> = Vec::new();
    for (i, c) in hand.iter().enumerate() {
        match by_rank.iter_mut().find(|(r, _)| *r == c.rank_id) {
            Some((_, v)) => v.push(i),
            None => by_rank.push((c.rank_id, vec![i])),
        }
        match by_suit.iter_mut().find(|(s, _)| *s == c.suit) {
            Some((_, v)) => v.push(i),
            None => by_suit.push((c.suit, vec![i])),
        }
    }
    let mut out: BTreeSet<Vec<usize>> = BTreeSet::new();
    // groups = sorted(by_rank.items(), key=lambda kv: (-len(kv[1]), -kv[0])): keys are distinct, so the order
    // is total and stability does not matter.
    let mut groups = by_rank.clone();
    groups.sort_by(|a, b| b.1.len().cmp(&a.1.len()).then(b.0.cmp(&a.0)));
    for (_, idx) in &groups {
        let idx = by_nominal_desc(hand, idx);
        for k in [2usize, 3, 4] {
            if idx.len() >= k {
                out.insert(sorted_tuple(&idx[..k]));
            }
        }
    }
    let pairs: Vec<Vec<usize>> = groups
        .iter()
        .filter(|(_, idx)| idx.len() >= 2)
        .map(|(_, idx)| by_nominal_desc(hand, idx)[..2].to_vec())
        .collect();
    let trips: Vec<Vec<usize>> = groups
        .iter()
        .filter(|(_, idx)| idx.len() >= 3)
        .map(|(_, idx)| by_nominal_desc(hand, idx)[..3].to_vec())
        .collect();
    // combinations(pairs, 2)
    for a in 0..pairs.len() {
        for b in a + 1..pairs.len() {
            let mut v = pairs[a].clone();
            v.extend_from_slice(&pairs[b]);
            out.insert(sorted_tuple(&v));
        }
    }
    for t in &trips {
        for p in &pairs {
            if hand[p[0]].rank_id != hand[t[0]].rank_id {
                let mut v = t.clone();
                v.extend_from_slice(p);
                out.insert(sorted_tuple(&v));
            }
        }
    }
    // ranks_present: rank -> its first card by -nominal; the ace also counts as 1.
    let mut rep: [Option<usize>; 15] = [None; 15];
    for (r, idx) in &by_rank {
        rep[usize::from(*r)] = Some(by_nominal_desc(hand, idx)[0]);
    }
    if rep[14].is_some() {
        rep[1] = rep[14];
    }
    for low in 1usize..11 {
        let window: Option<Vec<usize>> = (low..low + 5).map(|r| rep.get(r).copied().flatten()).collect();
        if let Some(w) = window {
            out.insert(sorted_tuple(&w));
        }
    }
    for (_, idx) in &by_suit {
        if idx.len() >= 5 {
            out.insert(sorted_tuple(&by_nominal_desc(hand, idx)[..5]));
        }
    }
    let all: Vec<usize> = (0..hand.len()).collect();
    let top = by_nominal_desc(hand, &all);
    if !top.is_empty() {
        out.insert(vec![top[0]]);
        out.insert(sorted_tuple(&top[..top.len().min(5)]));
    }
    out.into_iter().collect()
}

#[cfg(test)]
mod tests {
    use super::*;

    fn k(rank: u8, suit: u8) -> CardKey {
        let nominal = match rank {
            11..=13 => 10,
            14 => 11,
            r => r,
        };
        CardKey { sort_id: 0, rank_id: rank, suit, nominal, face_down: false }
    }

    #[test]
    fn empty_and_single() {
        assert!(structural_combos(&[]).is_empty());
        assert_eq!(structural_combos(&[k(5, 0)]), vec![vec![0]]);
    }

    #[test]
    fn ties_keep_lower_index() {
        // 10, K, J, Q all nominal 10; the top card is index 0 (stable); the fifth is the 3 (index 5), not the 2.
        let h = [k(10, 0), k(13, 1), k(11, 2), k(12, 3), k(2, 0), k(3, 0)];
        // no pair, no flush, no straight (10-J-Q-K needs an ace or a 9)
        assert_eq!(structural_combos(&h), vec![vec![0], vec![0, 1, 2, 3, 5]]);
    }
}
