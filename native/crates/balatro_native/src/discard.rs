//! PIECE D: run10's discard menu (`menu_discard`, `menu_discard_ratio`) and the `discards_left` memo.
//!
//! Replaces, exactly:
//! - `discard_menu.compute_discard_menu` (`scripts/discard_menu.py:89-124`) with every gate, in Python's
//!   short-circuit order ([`Gate`]);
//! - `_state_seed` (`:58-61`): `zlib.crc32(repr((hand_keys, len(deck), need, hands_left, discards_left)))`;
//! - `best_low` (`:69-79`): one `bounds::Scorer` (`View::Discard`, a hand of sort ids: kept cards, then the
//!   drawn ones in `choice` order) per drawn hand, the max of `int(low.total)` over `structural_combos` of the
//!   board hand;
//! - `_memo_value` (`:82-86`) and `rust_view.DiscardsLeftMemo` (`scripts/rust_view.py:125-142`), updated as
//!   `HandSummaryWrapper.step` does (`scripts/hand_features.py:317-322`: before the env step, on a PlayHand
//!   entry; the menu of the same step reads the updated value);
//! - `hand_combos.keep_sets` (`scripts/hand_combos.py:79-119`).
//!
//! Spec: `scratch/wrappers.md` 2.6, 5.2-5.3, 7. RNG (Sol amendment 3b): a fresh `NpRng::default_rng(crc)` per
//! decision, shared by the keep sets in their sorted order, `choice(len(deck), k)` in numpy's (unsorted) order;
//! a keep set that is skipped draws nothing.

use std::collections::HashMap;
use std::fmt::Write as _;

use jackdaw_core::card::{Card, Facing};
use jackdaw_core::game::Game;
use jackdaw_core::state::Phase;

use crate::nprng::{NpRng, crc32};
use crate::pyint::PyInt;
use crate::types::{Bounds, CardKey, ObsError, SUITS, TableEntry, View};

/// jackdaw `ActionType.Discard`.
pub const DISCARD_TYPE: u8 = 1;
/// jackdaw `ActionType.PlayHand`.
pub const PLAY_HAND_TYPE: u8 = 0;
/// `discard_menu.DEFAULT_DRAWS`.
pub const DEFAULT_DRAWS: usize = 6;
/// `hand_combos.MAX_DISCARD` (`baselines.MAX_DISCARD`).
pub const MAX_DISCARD: usize = 5;

/// `DiscardsLeftMemo`: 42404f6's top-level `discards_left`; None until the episode's first PlayHand.
#[derive(Clone, Debug, Default, PartialEq, Eq, serde::Serialize, serde::Deserialize)]
pub struct DiscardsLeftMemo {
    /// `int(game.discards_left)`: a Python int (unbounded).
    pub value: Option<PyInt>,
}

impl DiscardsLeftMemo {
    pub fn reset(&mut self) {
        self.value = None;
    }

    /// `get(default)`.
    pub fn get(&self, default: i64) -> PyInt {
        self.value.clone().unwrap_or(PyInt::from(default))
    }

    /// `before_step(game, action)`: on a PlayHand (type 0) entry, `value = int(game.discards_left)` read before
    /// the step. The caller calls it only for `action < len(table)` (`hand_features.py:320`).
    pub fn before_step(&mut self, game: &Game, entry: &TableEntry) -> Result<(), ObsError> {
        if entry.action_type == PLAY_HAND_TYPE {
            self.value = Some(PyInt::from_f64(game.gs.current_round.discards_left)?);
        }
        Ok(())
    }
}

/// Where `compute_discard_menu` stopped, in Python's short-circuit order (`discard_menu.py:92-107`). Every gate
/// but `Drawn` leaves both arrays zero and draws nothing.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash, PartialOrd, Ord)]
pub enum Gate {
    /// `phase != "selecting_hand"`.
    Phase,
    /// `bounds is None`.
    NoBounds,
    /// `not bounds[1]`.
    NoEntries,
    /// `_memo_value(memo) <= 0`.
    Memo,
    /// A hand card is face down.
    FaceDown,
    /// `best_s >= need`: a play already clears.
    Clears,
    /// `deck` is empty.
    EmptyDeck,
    /// The seed was computed and the keep sets ran (some may still have been skipped: no slot).
    Drawn,
}

/// `adapt(card)` as `_state_seed` and `keep_sets` read it (`rust_view.py:103-122`): `base.id`, `base.suit`,
/// `base.nominal`, `facing`: piece C's `combos::try_card_key`. A card without a base has no `base.id`: Python
/// raises AttributeError in `rank_id`, here an error.
fn hand_key(card: &Card) -> Result<CardKey, ObsError> {
    crate::combos::try_card_key(card)
        .ok_or_else(|| ObsError::Unsupported(format!("hand card {} has no base (rank_id raises AttributeError)", card.sort_id)))
}

/// Python's `repr(str)` for the names in the seed key (printable ASCII; quotes as Python picks them).
fn py_repr_str(out: &mut String, s: &str) -> Result<(), ObsError> {
    if !s.bytes().all(|b| (0x20..0x7f).contains(&b)) {
        return Err(ObsError::Unsupported(format!("non-ASCII name in the discard seed key: {s:?}")));
    }
    let q = if s.contains('\'') && !s.contains('"') { '"' } else { '\'' };
    out.push(q);
    for ch in s.chars() {
        if ch == '\\' || ch == q {
            out.push('\\');
        }
        out.push(ch);
    }
    out.push(q);
    Ok(())
}

/// The `repr` key of `_state_seed` (`discard_menu.py:59-60`):
/// `([(rank_id, str(base.suit), ability["name"]), ...], len(deck), need, hands_left, discards_left)`.
pub fn state_seed_key(
    hand: &[&Card],
    deck_len: usize,
    need: &PyInt,
    hands_left: &PyInt,
    discards_left: &PyInt,
) -> Result<String, ObsError> {
    let mut k = String::with_capacity(32 * hand.len() + 32);
    k.push_str("([");
    for (i, c) in hand.iter().enumerate() {
        let key = hand_key(c)?;
        if i > 0 {
            k.push_str(", ");
        }
        let _ = write!(k, "({}, ", key.rank_id);
        py_repr_str(&mut k, SUITS[usize::from(key.suit)])?;
        k.push_str(", ");
        py_repr_str(&mut k, c.name())?;
        k.push(')');
    }
    let _ = write!(k, "], {deck_len}, {need}, {hands_left}, {discards_left})");
    Ok(k)
}

/// `_state_seed(hand, deck, need, gs)`: `zlib.crc32(key.encode())`.
pub fn state_seed(
    hand: &[&Card],
    deck_len: usize,
    need: &PyInt,
    hands_left: &PyInt,
    discards_left: &PyInt,
) -> Result<u32, ObsError> {
    Ok(crc32(state_seed_key(hand, deck_len, need, hands_left, discards_left)?.as_bytes()))
}

/// Indices `0..n` sorted by `-nominal`, stable (Python's `sorted(..., key=lambda i: -nominal(i))`).
fn by_nominal_desc(hand: &[CardKey], idx: &[usize]) -> Vec<usize> {
    let mut v = idx.to_vec();
    v.sort_by_key(|&i| std::cmp::Reverse(hand[i].nominal));
    v
}

fn sorted_unique(mut v: Vec<usize>) -> Vec<usize> {
    v.sort_unstable();
    v.dedup();
    v
}

/// `hand_combos.keep_sets(hand, best)` (`scripts/hand_combos.py:79-119`): the candidate keep sets, sorted unique
/// index tuples (lexicographic, as Python sorts tuples).
pub fn keep_sets(hand: &[CardKey], best: &[usize]) -> Vec<Vec<usize>> {
    let n = hand.len();
    // dicts in insertion order (first appearance in hand order)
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
    let mut cands: Vec<Vec<usize>> = Vec::new();
    if best.len() >= 2 {
        cands.push(sorted_unique(best.to_vec()));
    }
    let paired: Vec<usize> = by_rank.iter().filter(|(_, idx)| idx.len() >= 2).flat_map(|(_, idx)| idx.iter().copied()).collect();
    if !paired.is_empty() {
        let mut p = paired;
        p.sort_unstable();
        cands.push(p);
    }
    // ranks[r] = the first card of rank r by -nominal (stable): its first index in hand order
    let mut ranks: HashMap<u8, usize> = by_rank.iter().map(|(r, idx)| (*r, by_nominal_desc(hand, idx)[0])).collect();
    if let Some(&a) = ranks.get(&14) {
        ranks.insert(1, a);
    }
    for low in 1u8..11 {
        let have: Vec<usize> = (low..low + 5).filter_map(|r| ranks.get(&r).copied()).collect();
        if have.len() >= 4 {
            cands.push(sorted_unique(have));
        }
    }
    for (_, idx) in &by_suit {
        if idx.len() >= 4 {
            let mut top5 = by_nominal_desc(hand, idx);
            top5.truncate(5);
            cands.push(sorted_unique(top5));
        }
    }
    let all: Vec<usize> = (0..n).collect();
    let top = by_nominal_desc(hand, &all);
    let m = 3.max(n.saturating_sub(MAX_DISCARD)).min(n);
    cands.push(sorted_unique(top[..m].to_vec()));
    let mut out: Vec<Vec<usize>> = Vec::new();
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
        out.push(k);
    }
    out.sort();
    out.dedup();
    out
}

/// `best_low(live, hand)` on piece C's Scorer: `Scorer(live, hand=ids, view="discard")`, the max of
/// `int(scorer.low(c).total)` over `structural_combos(scorer.hand)`; Python's `max()` of an empty sequence
/// raises ValueError.
pub fn best_low(game: &Game, ids: &[u32]) -> Result<PyInt, ObsError> {
    let mut scorer = crate::bounds::Scorer::new(game, View::Discard, Some(ids))?;
    let combos = crate::combos::structural_combos(scorer.hand());
    let mut best: Option<PyInt> = None;
    for c in &combos {
        let t = PyInt::from_f64(scorer.low_total(c)?)?;
        best = Some(match best {
            None => t,
            Some(b) => b.py_max(t),
        });
    }
    best.ok_or_else(|| ObsError::Value("max() arg is an empty sequence".into()))
}

/// `compute_discard_menu(cache, phase, bounds, table, size, draws, memo=memo)`: fills `p` (`menu_discard`) and
/// `ratio` (`menu_discard_ratio`), both of length A (`size`) and zeroed by the caller. Returns the crc32 seed when
/// the menu got past every gate (the recorder's `fx.dseed`), None when a gate kept it off.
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
    let (_, seed) = compute_discard_menu_with(game, phase, bounds, table, draws, memo, p, ratio, &mut best_low)?;
    Ok(seed)
}

/// [`compute_discard_menu`] with the drawn-hand scorer passed in (`best_low(game, sort_ids) -> int`), and the gate
/// it stopped at. The fixture tests inject a scorer here until piece C's Scorer lands; production passes
/// [`best_low`].
#[allow(clippy::too_many_arguments, clippy::type_complexity)]
pub fn compute_discard_menu_with(
    game: &Game,
    phase: Phase,
    bounds: Option<&Bounds>,
    table: &[TableEntry],
    draws: usize,
    memo: &DiscardsLeftMemo,
    p: &mut [f32],
    ratio: &mut [f32],
    best_low: &mut dyn FnMut(&Game, &[u32]) -> Result<PyInt, ObsError>,
) -> Result<(Gate, Option<u32>), ObsError> {
    let size = p.len();
    debug_assert_eq!(ratio.len(), size);
    if phase != Phase::SelectingHand {
        return Ok((Gate::Phase, None));
    }
    let Some(bounds) = bounds else {
        return Ok((Gate::NoBounds, None));
    };
    if bounds.entries.is_empty() {
        return Ok((Gate::NoEntries, None));
    }
    if !memo.get(0).is_positive() {
        return Ok((Gate::Memo, None));
    }
    let hand_cards: Vec<&Card> = game.gs.areas.hand().iter().collect();
    if hand_cards.iter().any(|c| c.facing == Facing::Back) {
        return Ok((Gate::FaceDown, None));
    }
    let need = &bounds.need;
    // max(..., key=lo): the first maximal entry in bounds order
    let mut best_e = &bounds.entries[0];
    for e in &bounds.entries[1..] {
        if e.low > best_e.low {
            best_e = e;
        }
    }
    if best_e.low >= *need {
        return Ok((Gate::Clears, None));
    }
    // max(0, int(game.hands_left) - 1), int(game.discards_left): unbounded ints
    let hands_left = PyInt::ZERO.py_max(PyInt::from_f64(game.gs.current_round.hands_left)?.sub(&PyInt::from(1i64)));
    let discards_left = PyInt::from_f64(game.gs.current_round.discards_left)?;
    let deck: Vec<u32> = game.gs.areas.deck().iter().map(|c| c.sort_id).collect();
    if deck.is_empty() {
        return Ok((Gate::EmptyDeck, None));
    }
    // {tuple(card_target): i} over Discard entries of table[:size]; a later duplicate wins
    let mut slots: HashMap<&[u32], usize> = HashMap::new();
    for (i, e) in table.iter().take(size).enumerate() {
        if e.action_type == DISCARD_TYPE {
            let cards = e
                .cards
                .as_deref()
                .ok_or_else(|| ObsError::Value("Discard table entry with card_target None (tuple(None))".into()))?;
            slots.insert(cards, i);
        }
    }
    let seed = state_seed(&hand_cards, deck.len(), need, &hands_left, &discards_left)?;
    let mut rng = NpRng::default_rng(u128::from(seed));
    let keys: Vec<CardKey> = hand_cards.iter().map(|c| hand_key(c)).collect::<Result<_, _>>()?;
    let best: Vec<usize> = best_e.combo.iter().map(|&i| i as usize).collect();
    let n = keys.len();
    if draws == 0 {
        // hits / draws with draws == 0 raises ZeroDivisionError once a keep set is scored; draws is 6 in run10
        return Err(ObsError::Value("discard draws must be positive".into()));
    }
    let draws_i = PyInt::from(draws);
    let mut ids: Vec<u32> = Vec::with_capacity(n + MAX_DISCARD);
    for keep in keep_sets(&keys, &best) {
        let disc: Vec<u32> = (0..n).filter(|i| !keep.contains(i)).map(|i| i as u32).collect();
        let Some(&slot) = slots.get(disc.as_slice()) else {
            continue;
        };
        if disc.is_empty() {
            continue;
        }
        let k = disc.len().min(deck.len());
        let (mut hits, mut total) = (0usize, 0.0f64);
        for _ in 0..draws {
            let idx = rng.choice(deck.len(), k);
            ids.clear();
            ids.extend(keep.iter().map(|&j| keys[j].sort_id));
            ids.extend(idx.iter().map(|&j| deck[j]));
            let s = best_low(game, &ids)?;
            hits += usize::from(s >= *need);
            let r = s.truediv(need)?;
            total += if r < 3.0 { r } else { 3.0 }; // min(3.0, r): 3.0 unless r < 3.0
        }
        p[slot] = PyInt::from(hits).truediv(&draws_i)? as f32;
        ratio[slot] = (total / draws as f64) as f32;
    }
    Ok((Gate::Drawn, Some(seed)))
}

// ------------------------------------------------------------------------------------------------- obs v2 (shop09)
/// obs v2 (`discard_menu.best_low_v2`): [`best_low`] over `combos::structural_combos_v2` of the board hand.
pub fn best_low_v2(game: &Game, ids: &[u32]) -> Result<PyInt, ObsError> {
    let mut scorer = crate::bounds::Scorer::new(game, View::Discard, Some(ids))?;
    let combos = crate::combos::structural_combos_v2(scorer.hand(), &scorer.hand_stones());
    let mut best: Option<PyInt> = None;
    for c in &combos {
        let t = PyInt::from_f64(scorer.low_total(c)?)?;
        best = Some(match best {
            None => t,
            Some(b) => b.py_max(t),
        });
    }
    best.ok_or_else(|| ObsError::Value("max() arg is an empty sequence".into()))
}

#[inline]
fn pack_disc_cards(cards: &[u32]) -> Option<u64> {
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

/// Reusable buffers, shared `StepCompiledCache`, and `DiscardBatchScorer` cached inside `NativeEnv`.
#[derive(Default)]
pub struct DiscardScratch {
    pub(crate) step_cache: crate::bounds::StepCompiledCache,
    scorer: Option<crate::bounds::DiscardBatchScorer>,
    keyed_buf: Vec<(u64, f64, u32)>,
    deck_buf: Vec<u32>,
    seed_buf: String,
    keep_buf: Vec<([u8; crate::fast_scorer::MAX_INLINE_HAND], u8)>,
    hand_keys: Vec<CardKey>,
    hand_stones: Vec<bool>,
    best_buf: Vec<usize>,
    ids: Vec<u32>,
    idx_buf: Vec<usize>,
}

impl DiscardScratch {
    pub(crate) fn release_cards_arc(&mut self) {
        if let Some(s) = &mut self.scorer {
            s.release_cards_arc();
        }
    }
}

/// obs v2 (`public_view.compute_discard_menu_v2`), called only when scores are allowed and gate F is off: v1's gates
/// in v1's order; the draw pile sorted by the public key (`public::public_pool`, L1); the seed from the public keys of
/// the hand (`public::state_seed_v2`); `combos::keep_sets_v2`; `best_low_v2` on the trial boards. Returns the seed
/// when the menu drew.
#[allow(clippy::too_many_arguments)]
pub fn compute_discard_menu_v2(
    game: &Game,
    phase: Phase,
    bounds: Option<&Bounds>,
    table: &[TableEntry],
    draws: usize,
    memo: &DiscardsLeftMemo,
    p: &mut [f32],
    ratio: &mut [f32],
) -> Result<Option<u32>, ObsError> {
    let mut scratch = DiscardScratch::default();
    let (seed, _) = compute_discard_menu_v2_cached(game, phase, bounds, table, draws, memo, p, ratio, &mut scratch)?;
    Ok(seed)
}

/// [`compute_discard_menu_v2`] reusing `scratch` buffers across calls.
/// Always invalidates any prior `step_cache` and recompiles against `game`, so external callers
/// can never accidentally reuse a cached board or hand across different/mutated states.
/// Returns `(seed, max_written_slot_plus_1)`.
#[allow(clippy::too_many_arguments)]
pub fn compute_discard_menu_v2_cached(
    game: &Game,
    phase: Phase,
    bounds: Option<&Bounds>,
    table: &[TableEntry],
    draws: usize,
    memo: &DiscardsLeftMemo,
    p: &mut [f32],
    ratio: &mut [f32],
    scratch: &mut DiscardScratch,
) -> Result<(Option<u32>, usize), ObsError> {
    compute_discard_menu_v2_inner(game, phase, bounds, table, draws, memo, p, ratio, scratch, false)
}

/// Atomic paired `score_bounds_v2_direct_mut` + `compute_discard_menu_v2_paired` on a single
/// unmodified `game`, exposing the Honest-seeded memo and shared `CompiledBoard` pipeline
/// safely to callers and parity tests without exposing `StepCompiledCache`.
#[allow(clippy::too_many_arguments)]
pub fn score_bounds_and_discard_menu_v2_paired(
    game: &mut Game,
    phase: Phase,
    table: &[TableEntry],
    draws: usize,
    memo: &DiscardsLeftMemo,
    p: &mut [f32],
    ratio: &mut [f32],
    scratch: &mut DiscardScratch,
) -> Result<(Option<Bounds>, Option<u32>, usize), ObsError> {
    let mut cached_scorer = None;
    let mut combos_buf = Vec::new();
    let bounds = crate::bounds::score_bounds_v2_direct_mut(
        game,
        phase,
        &mut cached_scorer,
        &mut combos_buf,
        Some(&mut scratch.step_cache),
    )?;
    let (seed, dirty) =
        compute_discard_menu_v2_paired(game, phase, bounds.as_ref(), table, draws, memo, p, ratio, scratch)?;
    Ok((bounds, seed, dirty))
}

/// Crate-internal paired path called ONLY immediately after `score_bounds_v2_direct_mut` on
/// the exact same unmodified `game` (`NativeEnv::augment_v2_in_place` and
/// `score_bounds_and_discard_menu_v2_paired`).
#[allow(clippy::too_many_arguments)]
pub(crate) fn compute_discard_menu_v2_paired(
    game: &Game,
    phase: Phase,
    bounds: Option<&Bounds>,
    table: &[TableEntry],
    draws: usize,
    memo: &DiscardsLeftMemo,
    p: &mut [f32],
    ratio: &mut [f32],
    scratch: &mut DiscardScratch,
) -> Result<(Option<u32>, usize), ObsError> {
    compute_discard_menu_v2_inner(game, phase, bounds, table, draws, memo, p, ratio, scratch, true)
}

#[allow(clippy::too_many_arguments)]
fn compute_discard_menu_v2_inner(
    game: &Game,
    phase: Phase,
    bounds: Option<&Bounds>,
    table: &[TableEntry],
    draws: usize,
    memo: &DiscardsLeftMemo,
    p: &mut [f32],
    ratio: &mut [f32],
    scratch: &mut DiscardScratch,
    use_step_cache: bool,
) -> Result<(Option<u32>, usize), ObsError> {
    let size = p.len();
    debug_assert_eq!(ratio.len(), size);
    // Unconditionally consume `step_cache` at entry (before any early exit).
    // Only the crate-internal paired call (`use_step_cache == true`) may reuse it.
    let was_valid = std::mem::replace(&mut scratch.step_cache.valid, false);
    let mut cached_board = if use_step_cache && was_valid {
        scratch.step_cache.board.take()
    } else {
        scratch.step_cache.board = None;
        scratch.step_cache.memo.reset_step();
        None
    };
    let cache_valid = cached_board.is_some();
    if phase != Phase::SelectingHand {
        return Ok((None, 0));
    }
    let Some(bounds) = bounds else {
        return Ok((None, 0));
    };
    if bounds.entries.is_empty() {
        return Ok((None, 0));
    }
    if !memo.get(0).is_positive() {
        return Ok((None, 0));
    }
    let hand = game.gs.areas.hand();
    if hand.iter().any(|c| c.facing == Facing::Back) {
        return Ok((None, 0));
    }
    let need = &bounds.need;
    let mut best_e = &bounds.entries[0];
    for e in &bounds.entries[1..] {
        if e.low > best_e.low {
            best_e = e;
        }
    }
    if best_e.low >= *need {
        return Ok((None, 0));
    }
    let hands_left = PyInt::ZERO.py_max(PyInt::from_f64(game.gs.current_round.hands_left)?.sub(&PyInt::from(1i64)));
    let discards_left = PyInt::from_f64(game.gs.current_round.discards_left)?;
    crate::public::public_pool_sort_ids_into(
        game.gs.areas.deck(),
        &mut scratch.keyed_buf,
        &mut scratch.deck_buf,
    )?;
    if scratch.deck_buf.is_empty() {
        return Ok((None, 0));
    }
    let seed = crate::public::state_seed_v2_area(
        hand,
        scratch.deck_buf.len(),
        need,
        &hands_left,
        &discards_left,
        &mut scratch.seed_buf,
    )?;
    let mut rng = NpRng::default_rng(u128::from(seed));
    scratch.best_buf.clear();
    scratch.best_buf.extend(best_e.combo.iter().map(|&i| i as usize));
    if draws == 0 {
        return Err(ObsError::Value("discard draws must be positive".into()));
    }
    let n = hand.len();

    // Pillar 3 fast path (n <= 16): zero-heap keep sets, shared CompiledBoard, KeepPrefixBuckets,
    // and step-wide DiscardMemoTable seeded from score_bounds_v2 (P3-A + P3-D + P3-E).
    if n <= crate::fast_scorer::MAX_INLINE_HAND {
        let mut hand_ok = true;
        if !(cache_valid && scratch.step_cache.live_hand_len == n) {
            for (i, c) in hand.iter().enumerate() {
                let Some(mc) = crate::fast_scorer::MiniCard::from_card(c) else {
                    return Err(ObsError::Unsupported(format!(
                        "hand card {} has no base (rank_id raises AttributeError)",
                        c.sort_id
                    )));
                };
                scratch.step_cache.live_hand[i] = mc;
            }
            scratch.step_cache.live_hand_len = n;
        }
        let live_hand_slice = &scratch.step_cache.live_hand[..n];
        if !crate::fast_scorer::keep_sets_v2_mini_into(
            live_hand_slice,
            &scratch.best_buf,
            &mut scratch.keep_buf,
        ) {
            hand_ok = false;
        }
        if hand_ok && scratch.keep_buf.len() <= 32 {
            let m = scratch.keep_buf.len();
            let mut disc_keys = [0u64; 32];
            let mut disc_lens = [0usize; 32];
            let mut all_packed = true;
            for j in 0..m {
                let (karr, klen) = scratch.keep_buf[j];
                let mut kmask = 0u16;
                for &idx in &karr[..usize::from(klen)] {
                    kmask |= 1u16 << idx;
                }
                let mut darr = [0u32; 5];
                let mut dl = 0usize;
                for i in 0..n {
                    if (kmask & (1u16 << i)) == 0 {
                        if dl >= 5 {
                            all_packed = false;
                            break;
                        }
                        darr[dl] = i as u32;
                        dl += 1;
                    }
                }
                if !all_packed {
                    break;
                }
                disc_lens[j] = dl;
                if let Some(k) = pack_disc_cards(&darr[..dl]) {
                    disc_keys[j] = k;
                } else {
                    all_packed = false;
                    break;
                }
            }
            if all_packed {
                let mut matched_slots = [None; 32];
                for (i, e) in table.iter().take(size).enumerate() {
                    if e.action_type == DISCARD_TYPE {
                        let cards = e.cards.as_deref().ok_or_else(|| {
                            ObsError::Value("Discard table entry with card_target None (tuple(None))".into())
                        })?;
                        if let Some(k) = pack_disc_cards(cards) {
                            for j in 0..m {
                                if disc_keys[j] == k {
                                    matched_slots[j] = Some(i);
                                }
                            }
                        }
                    }
                }
                let draws_i = PyInt::from(draws);
                let mut scorer_inited = false;
                let mut max_written = 0usize;
                let deck_len = scratch.deck_buf.len();
                for j in 0..m {
                    let Some(slot) = matched_slots[j] else {
                        continue;
                    };
                    let dlen = disc_lens[j];
                    if dlen == 0 {
                        continue;
                    }
                    if !scorer_inited {
                        let batch = scratch
                            .scorer
                            .get_or_insert_with(crate::bounds::DiscardBatchScorer::new_empty);
                        batch.reinit_shared(game, cached_board.take(), &mut scratch.step_cache)?;
                        scorer_inited = true;
                    }
                    let batch = scratch.scorer.as_mut().unwrap();
                    let (karr, klen_u8) = scratch.keep_buf[j];
                    let keep_slice = &karr[..usize::from(klen_u8)];
                    let live_hand = &scratch.step_cache.live_hand[..n];
                    let use_keep_prefix = batch.is_compiled() && dlen <= MAX_DISCARD;
                    if use_keep_prefix {
                        batch.prepare_keep_prefix(keep_slice, live_hand);
                    }
                    let k = dlen.min(deck_len);
                    let (mut hits, mut total) = (0usize, 0.0f64);
                    for _ in 0..draws {
                        rng.choice_into(deck_len, k, &mut scratch.idx_buf);
                        let s = if use_keep_prefix {
                            let mut drawn_sids = [0u32; MAX_DISCARD];
                            for (di, &deck_i) in scratch.idx_buf.iter().enumerate() {
                                drawn_sids[di] = scratch.deck_buf[deck_i];
                            }
                            batch.best_low_v2_from_keep(
                                game,
                                keep_slice,
                                live_hand,
                                &drawn_sids[..k],
                                &mut scratch.step_cache.memo,
                                &mut scratch.ids,
                            )?
                        } else {
                            scratch.ids.clear();
                            scratch.ids.extend(keep_slice.iter().map(|&ki| live_hand[usize::from(ki)].sort_id));
                            scratch.ids.extend(scratch.idx_buf.iter().map(|&di| scratch.deck_buf[di]));
                            batch.best_low_v2(game, &scratch.ids)?
                        };
                        hits += usize::from(s >= *need);
                        let r = s.truediv(need)?;
                        total += if r < 3.0 { r } else { 3.0 };
                    }
                    p[slot] = PyInt::from(hits).truediv(&draws_i)? as f32;
                    ratio[slot] = (total / draws as f64) as f32;
                    if slot + 1 > max_written {
                        max_written = slot + 1;
                    }
                }
                return Ok((Some(seed), max_written));
            }
        }
    }

    // Fallback for >16-card hands or >32 keep sets.
    scratch.hand_keys.clear();
    scratch.hand_stones.clear();
    for c in hand.iter() {
        scratch.hand_keys.push(hand_key(c)?);
        scratch.hand_stones.push(crate::public::is_stone(c));
    }
    let keep_list = crate::combos::keep_sets_v2(&scratch.hand_keys, &scratch.hand_stones, &scratch.best_buf);
    let m = keep_list.len();
    // Build discard index slices and match against Discard entries in `table[:size]` without SipHash HashMap.
    let mut disc_list: Vec<Vec<u32>> = Vec::with_capacity(m);
    let mut disc_keys = [0u64; 32];
    let mut all_packed = m <= 32;
    for (j, keep) in keep_list.iter().enumerate() {
        let disc: Vec<u32> = (0..n).filter(|i| !keep.contains(i)).map(|i| i as u32).collect();
        if all_packed {
            if let Some(k) = pack_disc_cards(&disc) {
                disc_keys[j] = k;
            } else {
                all_packed = false;
            }
        }
        disc_list.push(disc);
    }
    let mut matched_slots_inline = [None; 32];
    let mut matched_slots_spill: Vec<Option<usize>> = Vec::new();
    let matched_slots: &mut [Option<usize>] = if m <= 32 {
        &mut matched_slots_inline[..m]
    } else {
        matched_slots_spill.resize(m, None);
        &mut matched_slots_spill
    };
    if all_packed {
        for (i, e) in table.iter().take(size).enumerate() {
            if e.action_type == DISCARD_TYPE {
                let cards = e
                    .cards
                    .as_deref()
                    .ok_or_else(|| ObsError::Value("Discard table entry with card_target None (tuple(None))".into()))?;
                if let Some(k) = pack_disc_cards(cards) {
                    for j in 0..m {
                        if disc_keys[j] == k {
                            matched_slots[j] = Some(i);
                        }
                    }
                }
            }
        }
    } else {
        let mut slots: HashMap<&[u32], usize> = HashMap::new();
        for (i, e) in table.iter().take(size).enumerate() {
            if e.action_type == DISCARD_TYPE {
                let cards = e
                    .cards
                    .as_deref()
                    .ok_or_else(|| ObsError::Value("Discard table entry with card_target None (tuple(None))".into()))?;
                slots.insert(cards, i);
            }
        }
        for (j, disc) in disc_list.iter().enumerate() {
            matched_slots[j] = slots.get(disc.as_slice()).copied();
        }
    }

    let draws_i = PyInt::from(draws);
    let mut scorer_inited = false;
    let mut max_written = 0usize;
    let deck_len = scratch.deck_buf.len();
    for ((keep, disc), slot_opt) in keep_list.iter().zip(&disc_list).zip(matched_slots.iter()) {
        let Some(&slot) = slot_opt.as_ref() else {
            continue;
        };
        if disc.is_empty() {
            continue;
        }
        if !scorer_inited {
            match &mut scratch.scorer {
                Some(b) => b.reinit(game)?,
                None => scratch.scorer = Some(crate::bounds::DiscardBatchScorer::new(game)?),
            }
            scorer_inited = true;
        }
        let batch = scratch.scorer.as_mut().unwrap();
        let k = disc.len().min(deck_len);
        let (mut hits, mut total) = (0usize, 0.0f64);
        for _ in 0..draws {
            rng.choice_into(deck_len, k, &mut scratch.idx_buf);
            scratch.ids.clear();
            scratch.ids.extend(keep.iter().map(|&j| scratch.hand_keys[j].sort_id));
            scratch.ids.extend(scratch.idx_buf.iter().map(|&j| scratch.deck_buf[j]));
            let s = batch.best_low_v2(game, &scratch.ids)?;
            hits += usize::from(s >= *need);
            let r = s.truediv(need)?;
            total += if r < 3.0 { r } else { 3.0 };
        }
        p[slot] = PyInt::from(hits).truediv(&draws_i)? as f32;
        ratio[slot] = (total / draws as f64) as f32;
        if slot + 1 > max_written {
            max_written = slot + 1;
        }
    }
    Ok((Some(seed), max_written))
}

#[cfg(test)]
mod tests {
    use super::*;

    fn ck(rank: u8, suit: u8) -> CardKey {
        let nominal = match rank {
            11..=13 => 10,
            14 => 11,
            r => r,
        };
        CardKey { sort_id: 0, rank_id: rank, suit, nominal, face_down: false }
    }

    #[test]
    fn seed_vector_from_the_spec() {
        // wrappers.md 2.6: the key below gives crc32 2714800363, default_rng(it).choice(41, 2) = [7, 28]
        let key = "([(14, 'Spades', 'Default Base'), (13, 'Hearts', 'Glass Card'), (10, 'Clubs', 'Default Base')], 41, 285, 2, 3)";
        assert_eq!(crc32(key.as_bytes()), 2_714_800_363);
        let mut rng = NpRng::default_rng(2_714_800_363);
        assert_eq!(rng.choice(41, 2), vec![7, 28]);
    }

    #[test]
    fn repr_quotes_as_python() {
        let mut s = String::new();
        py_repr_str(&mut s, "Default Base").unwrap();
        py_repr_str(&mut s, "it's").unwrap();
        py_repr_str(&mut s, "a'b\"c").unwrap();
        assert_eq!(s, r#"'Default Base'"it's"'a\'b"c'"#);
    }

    #[test]
    fn keep_sets_small_cases() {
        // hand: A♠ A♥ K♣ 9♦ 2♠ 3♠ 4♠ 5♥ ; best = the pair of aces
        let hand = [ck(14, 0), ck(14, 1), ck(13, 2), ck(9, 3), ck(2, 0), ck(3, 0), ck(4, 0), ck(5, 1)];
        let ks = keep_sets(&hand, &[0, 1]);
        // best and paired (0,1) padded to 3 cards with K; straights A-5 and 2-5 (ace as index 0); spade flush
        // draw (0,4,5,6); top 3 (0,1,2)
        assert_eq!(ks, vec![vec![0, 1, 2], vec![0, 4, 5, 6], vec![0, 4, 5, 6, 7], vec![4, 5, 6, 7]]);
        // memo semantics
        let mut m = DiscardsLeftMemo::default();
        assert_eq!(m.get(0), PyInt::from(0i64));
        m.value = Some(PyInt::from(3i64));
        assert_eq!(m.get(0), PyInt::from(3i64));
        m.reset();
        assert_eq!(m.value, None);
    }
}
