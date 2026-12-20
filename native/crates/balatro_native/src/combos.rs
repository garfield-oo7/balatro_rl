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

use jackdaw_core::card::{Card, Facing, Suit};

use crate::types::CardKey;

/// 8-byte packed sorted combo of 1..=5 hand indices (values `0..=254`).
/// Natural `u64` integer ordering equals exact Python lexicographic tuple order (`cmp x0, x1`, zero `memcmp`!):
/// bytes 7..3 hold `(idx[0]+1)..(idx[4]+1)` (0 = absent), byte 0 holds `len`.
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord)]
pub struct SmallCombo(pub u64);

impl SmallCombo {
    #[inline]
    pub fn len(self) -> usize {
        (self.0 & 0xFF) as usize
    }

    #[inline]
    pub fn is_empty(self) -> bool {
        self.len() == 0
    }

    #[inline]
    pub fn unpack(self) -> ([usize; 5], usize) {
        let len = self.len();
        let mut out = [0usize; 5];
        for (i, dst) in out[..len].iter_mut().enumerate() {
            *dst = (((self.0 >> (56 - 8 * i)) & 0xFF) as usize) - 1;
        }
        (out, len)
    }

    #[inline]
    pub(crate) fn pack_sorted_u8(s: &[u8]) -> Self {
        let mut v = s.len() as u64;
        for (i, &x) in s.iter().enumerate() {
            v |= u64::from(x + 1) << (56 - 8 * i);
        }
        Self(v)
    }

    #[inline]
    pub(crate) fn pack_unsorted_u8(s: &[u8]) -> Self {
        let mut buf = [0u8; 5];
        let n = s.len();
        buf[..n].copy_from_slice(s);
        for i in 1..n {
            let cur = buf[i];
            let mut j = i;
            while j > 0 && cur < buf[j - 1] {
                buf[j] = buf[j - 1];
                j -= 1;
            }
            buf[j] = cur;
        }
        Self::pack_sorted_u8(&buf[..n])
    }

    #[inline]
    pub(crate) fn from_sorted_usize(s: &[usize]) -> Self {
        let mut v = s.len() as u64;
        for (i, &x) in s.iter().enumerate() {
            v |= ((x as u64) + 1) << (56 - 8 * i);
        }
        Self(v)
    }
}

/// Stable insertion sort of `u8` hand indices by descending `hand[i].nominal` (ties keep lower index).
#[inline]
fn sort_u8_by_nominal_desc(hand: &[CardKey], idx: &mut [u8]) {
    for i in 1..idx.len() {
        let cur = idx[i];
        let cur_nom = hand[usize::from(cur)].nominal;
        let mut j = i;
        while j > 0 && cur_nom > hand[usize::from(idx[j - 1])].nominal {
            idx[j] = idx[j - 1];
            j -= 1;
        }
        idx[j] = cur;
    }
}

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
#[inline]
pub fn try_card_key(card: &Card) -> Option<CardKey> {
    let b = card.base.as_ref()?;
    let suit = match b.suit {
        Suit::Spades => 0,
        Suit::Hearts => 1,
        Suit::Clubs => 2,
        Suit::Diamonds => 3,
    };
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

// ------------------------------------------------------------------------------------------------- obs v2 (shop09)
/// Zero-allocation `structural_combos(hand)` into a reusable `Vec<SmallCombo>` (sorted, deduplicated).
/// Uses compact `u8` stack arrays (~300 B total) and 8-byte `SmallCombo(u64)` integer sorting.
/// Exact match with [`structural_combos`] for every hand (`<= 254` cards; returns `false` if fallback needed).
pub fn structural_combos_into(hand: &[CardKey], out: &mut Vec<SmallCombo>) -> bool {
    out.clear();
    let n = hand.len();
    if n == 0 {
        return true;
    }
    if n > 16 || hand.iter().any(|c| c.rank_id >= 15 || c.suit >= 4) {
        if n > 254 {
            return false;
        }
        for v in structural_combos(hand) {
            out.push(SmallCombo::from_sorted_usize(&v));
        }
        return true;
    }
    let mut by_rank = [[0u8; 16]; 15];
    let mut rlen = [0u8; 15];
    let mut by_suit = [[0u8; 16]; 4];
    let mut slen = [0u8; 4];
    let mut rank_present_mask = 0u16;
    for (i, c) in hand.iter().enumerate() {
        let iu = i as u8;
        let r = usize::from(c.rank_id);
        let rl = usize::from(rlen[r]);
        by_rank[r][rl] = iu;
        rlen[r] = (rl + 1) as u8;
        rank_present_mask |= 1u16 << r;
        let s = usize::from(c.suit);
        let sl = usize::from(slen[s]);
        by_suit[s][sl] = iu;
        slen[s] = (sl + 1) as u8;
    }

    let mut pairs = [[0u8; 2]; 15];
    let mut pair_ranks = [0u8; 15];
    let mut n_pairs = 0usize;
    let mut trips = [[0u8; 3]; 15];
    let mut trip_ranks = [0u8; 15];
    let mut n_trips = 0usize;
    let mut rep = [u8::MAX; 15];

    let mut m = rank_present_mask;
    while m != 0 {
        let r = m.trailing_zeros() as usize;
        m &= m - 1;
        let len = usize::from(rlen[r]);
        let bucket = &mut by_rank[r][..len];
        if len > 1 {
            sort_u8_by_nominal_desc(hand, bucket);
        }
        rep[r] = bucket[0];
        if len >= 2 {
            out.push(SmallCombo::pack_unsorted_u8(&bucket[..2]));
            pairs[n_pairs] = [bucket[0], bucket[1]];
            pair_ranks[n_pairs] = r as u8;
            n_pairs += 1;
        }
        if len >= 3 {
            out.push(SmallCombo::pack_unsorted_u8(&bucket[..3]));
            trips[n_trips] = [bucket[0], bucket[1], bucket[2]];
            trip_ranks[n_trips] = r as u8;
            n_trips += 1;
        }
        if len >= 4 {
            out.push(SmallCombo::pack_unsorted_u8(&bucket[..4]));
        }
    }

    for a in 0..n_pairs {
        for b in a + 1..n_pairs {
            out.push(SmallCombo::pack_unsorted_u8(&[pairs[a][0], pairs[a][1], pairs[b][0], pairs[b][1]]));
        }
    }
    for ti in 0..n_trips {
        let tr = trip_ranks[ti];
        for pi in 0..n_pairs {
            if pair_ranks[pi] != tr {
                out.push(SmallCombo::pack_unsorted_u8(&[
                    trips[ti][0],
                    trips[ti][1],
                    trips[ti][2],
                    pairs[pi][0],
                    pairs[pi][1],
                ]));
            }
        }
    }

    if rep[14] != u8::MAX {
        rep[1] = rep[14];
    }
    for low in 1usize..11 {
        let (a, b, c, d, e) = (rep[low], rep[low + 1], rep[low + 2], rep[low + 3], rep[low + 4]);
        if (a | b | c | d | e) != u8::MAX {
            out.push(SmallCombo::pack_unsorted_u8(&[a, b, c, d, e]));
        }
    }

    for s in 0..4 {
        let len = usize::from(slen[s]);
        if len >= 5 {
            let bucket = &mut by_suit[s][..len];
            sort_u8_by_nominal_desc(hand, bucket);
            out.push(SmallCombo::pack_unsorted_u8(&bucket[..5]));
        }
    }

    let mut top = [0u8; 16];
    for (i, slot) in top[..n].iter_mut().enumerate() {
        *slot = i as u8;
    }
    sort_u8_by_nominal_desc(hand, &mut top[..n]);
    out.push(SmallCombo::pack_sorted_u8(&[top[0]]));
    out.push(SmallCombo::pack_unsorted_u8(&top[..n.min(5)]));

    out.sort_unstable();
    out.dedup();
    true
}

/// Zero-allocation `structural_combos_v2(hand, stone)` into a reusable `Vec<SmallCombo>`.
pub fn structural_combos_v2_into(hand: &[CardKey], stone: &[bool], out: &mut Vec<SmallCombo>) -> bool {
    assert_eq!(hand.len(), stone.len(), "one Stone flag per card");
    if !stone.iter().any(|&s| s) {
        return structural_combos_into(hand, out);
    }
    out.clear();
    let n = hand.len();
    if n > 16 {
        if n > 254 {
            return false;
        }
        for v in structural_combos_v2(hand, stone) {
            out.push(SmallCombo::from_sorted_usize(&v));
        }
        return true;
    }
    let mut ns = [0u8; 16];
    let mut n_ns = 0usize;
    let mut st = [0u8; 16];
    let mut n_st = 0usize;
    let mut sub = [hand[0]; 16];
    for i in 0..n {
        if stone[i] {
            st[n_st] = i as u8;
            n_st += 1;
        } else {
            ns[n_ns] = i as u8;
            sub[n_ns] = hand[i];
            n_ns += 1;
        }
    }
    if n_ns > 0 {
        let mut sub_combos = Vec::with_capacity(16);
        structural_combos_into(&sub[..n_ns], &mut sub_combos);
        for &combo in &sub_combos {
            let (raw, mlen) = combo.unpack();
            let mut mapped = [0u8; 5];
            for j in 0..mlen {
                mapped[j] = ns[raw[j]];
            }
            out.push(SmallCombo::pack_unsorted_u8(&mapped[..mlen]));
            if mlen < 5 {
                let room = (5 - mlen).min(n_st);
                let mut filled = [0u8; 5];
                filled[..mlen].copy_from_slice(&mapped[..mlen]);
                filled[mlen..mlen + room].copy_from_slice(&st[..room]);
                out.push(SmallCombo::pack_unsorted_u8(&filled[..mlen + room]));
            }
        }
    }
    out.push(SmallCombo::pack_sorted_u8(&st[..n_st.min(5)]));
    out.sort_unstable();
    out.dedup();
    true
}

/// `public_view.structural_combos_v2(hand)` (`stone[i]`: hand card i is a Stone): v1's combos over the non-Stone
/// cards (mapped back to hand indices), each kept unfilled and also filled with Stones in visible order up to five
/// cards; one all-Stone candidate (up to five) when Stones exist; sorted, deduplicated. Equal to
/// [`structural_combos`] when no card is a Stone. A Stone's `CardKey` (its hidden base) is never read.
pub fn structural_combos_v2(hand: &[CardKey], stone: &[bool]) -> Vec<Vec<usize>> {
    assert_eq!(hand.len(), stone.len(), "one Stone flag per card");
    let ns: Vec<usize> = (0..hand.len()).filter(|&i| !stone[i]).collect();
    let st: Vec<usize> = (0..hand.len()).filter(|&i| stone[i]).collect();
    if st.is_empty() {
        return structural_combos(hand);
    }
    let mut out: BTreeSet<Vec<usize>> = BTreeSet::new();
    if !ns.is_empty() {
        let sub: Vec<CardKey> = ns.iter().map(|&i| hand[i]).collect();
        for combo in structural_combos(&sub) {
            let mapped: Vec<usize> = combo.iter().map(|&i| ns[i]).collect();
            out.insert(sorted_tuple(&mapped));
            if mapped.len() < 5 {
                let room = 5 - mapped.len();
                let mut v = mapped.clone();
                v.extend(st.iter().take(room));
                out.insert(sorted_tuple(&v));
            }
        }
    }
    out.insert(st[..st.len().min(5)].to_vec());
    out.into_iter().collect()
}

/// `public_view.keep_priority(hand)`: non-Stones by nominal (descending, visible order on ties), then Stones in visible
/// order.
pub fn keep_priority(hand: &[CardKey], stone: &[bool]) -> Vec<usize> {
    let mut v: Vec<usize> = (0..hand.len()).filter(|&i| !stone[i]).collect();
    v.sort_by_key(|&i| std::cmp::Reverse(hand[i].nominal));
    v.extend((0..hand.len()).filter(|&i| stone[i]));
    v
}

/// `public_view.keep_sets_v2(hand, best)`: v1's keep sets with the Stone rules (grouping maps and draws skip Stones;
/// Stones last in the keep priority; an oversized discard pads the KEEP set from the priority). Equal to
/// `discard::keep_sets` when no card is a Stone.
pub fn keep_sets_v2(hand: &[CardKey], stone: &[bool], best: &[usize]) -> Vec<Vec<usize>> {
    assert_eq!(hand.len(), stone.len(), "one Stone flag per card");
    if !stone.iter().any(|&s| s) {
        return crate::discard::keep_sets(hand, best);
    }
    const MAX_DISCARD: usize = crate::discard::MAX_DISCARD;
    let n = hand.len();
    let mut by_rank: Vec<(u8, Vec<usize>)> = Vec::new();
    let mut by_suit: Vec<(u8, Vec<usize>)> = Vec::new();
    for (i, c) in hand.iter().enumerate() {
        if stone[i] {
            continue;
        }
        match by_rank.iter_mut().find(|(r, _)| *r == c.rank_id) {
            Some((_, v)) => v.push(i),
            None => by_rank.push((c.rank_id, vec![i])),
        }
        match by_suit.iter_mut().find(|(s, _)| *s == c.suit) {
            Some((_, v)) => v.push(i),
            None => by_suit.push((c.suit, vec![i])),
        }
    }
    let sorted_unique = |mut v: Vec<usize>| {
        v.sort_unstable();
        v.dedup();
        v
    };
    let mut cands: BTreeSet<Vec<usize>> = BTreeSet::new();
    if best.len() >= 2 {
        cands.insert(sorted_unique(best.to_vec()));
    }
    let paired: Vec<usize> = by_rank.iter().filter(|(_, idx)| idx.len() >= 2).flat_map(|(_, idx)| idx.iter().copied()).collect();
    if !paired.is_empty() {
        cands.insert(sorted_unique(paired));
    }
    let mut ranks: [Option<usize>; 15] = [None; 15];
    for (r, idx) in &by_rank {
        ranks[usize::from(*r)] = Some(by_nominal_desc(hand, idx)[0]);
    }
    if ranks[14].is_some() {
        ranks[1] = ranks[14];
    }
    for low in 1usize..11 {
        let have: Vec<usize> = (low..low + 5).filter_map(|r| ranks.get(r).copied().flatten()).collect();
        if have.len() >= 4 {
            cands.insert(sorted_unique(have));
        }
    }
    for (_, idx) in &by_suit {
        if idx.len() >= 4 {
            let mut top5 = by_nominal_desc(hand, idx);
            top5.truncate(5);
            cands.insert(sorted_unique(top5));
        }
    }
    let top = keep_priority(hand, stone);
    let m = 3.max(n.saturating_sub(MAX_DISCARD)).min(n);
    cands.insert(sorted_unique(top[..m].to_vec()));
    let mut out: BTreeSet<Vec<usize>> = BTreeSet::new();
    for k in cands {
        if n < k.len() + 1 {
            continue;
        }
        let k = if n - k.len() > MAX_DISCARD {
            let need = n - k.len() - MAX_DISCARD;
            let extra: Vec<usize> = top.iter().copied().filter(|i| !k.contains(i)).take(need).collect();
            sorted_unique(k.into_iter().chain(extra).collect())
        } else {
            k
        };
        out.insert(k);
    }
    out.into_iter().collect()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn v2_equals_v1_without_stones_and_fills_with_stones() {
        let h = [k(10, 0), k(13, 1), k(11, 2), k(12, 3), k(2, 0), k(3, 0)];
        assert_eq!(structural_combos_v2(&h, &[false; 6]), structural_combos(&h));
        // 10, K, Stone, Stone: v1 combos over [10, K] are (0,) and (0, 1); filled: (0, 2, 3), (0, 1, 2, 3); all-Stone (2, 3)
        let h = [k(10, 0), k(13, 1), k(5, 2), k(5, 3)];
        let s = [false, false, true, true];
        assert_eq!(
            structural_combos_v2(&h, &s),
            vec![vec![0], vec![0, 1], vec![0, 1, 2, 3], vec![0, 2, 3], vec![2, 3]]
        );
        // all Stones: one candidate of up to five
        let h = [k(5, 0); 7];
        assert_eq!(structural_combos_v2(&h, &[true; 7]), vec![vec![0, 1, 2, 3, 4]]);
        // keep priority: non-Stones by nominal, Stones last
        assert_eq!(keep_priority(&[k(2, 0), k(14, 1), k(9, 2), k(3, 3)], &[false, true, false, false]), vec![2, 3, 0, 1]);
    }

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
