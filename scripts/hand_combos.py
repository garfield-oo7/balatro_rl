"""The shared hand helpers on jackdaw 0.2.3 (Stage 2 step 5; plan_draft R2): `structural_combos`, `draw_gaps` and
`keep_sets`, importable without 42404f6, `pure_score` or the Stage 3 scripts.

The three function bodies are byte-identical to 42404f6's (`structural_combos`, `draw_gaps` in scripts/hand_features.py;
`keep_sets` in scripts/baselines.py; tests/test_rs_score_cards.py compares the source text). They read cards through
42404f6's attribute names (`rank_id(c)` = `c.base.id`, `c.base.suit`, `c.base.nominal`), so pass them adapted cards:
`[rust_view.adapt(c) for c in game.hand]` (a CardView or a snapshot dict each). Same lists, same order as 42404f6 on
every 2.1 and 2.2 state (tested). The ported hand_features (step 6) and discard_menu (step 8) import them from here;
Stage 3's baselines can do the same.
"""
from __future__ import annotations

from collections import defaultdict
from itertools import combinations
from typing import Any

from rust_view import rank_id  # noqa: F401 (re-exported: hand_features.rank_id)

__all__ = ["MAX_DISCARD", "draw_gaps", "keep_sets", "rank_id", "structural_combos"]

MAX_DISCARD = 5          # baselines.MAX_DISCARD


def structural_combos(hand: list) -> list[tuple[int, ...]]:
    """A small set of combos containing the best play for ordinary jokers: best of each hand
    type (pairs, trips, quads, two pair, full house, straights, flushes, high card) plus the five
    highest cards."""
    by_rank: dict[int, list[int]] = defaultdict(list)
    by_suit: dict[Any, list[int]] = defaultdict(list)
    for i, c in enumerate(hand):
        by_rank[rank_id(c)].append(i)
        by_suit[c.base.suit].append(i)
    nominal = lambda i: hand[i].base.nominal  # noqa: E731
    out: set[tuple[int, ...]] = set()
    groups = sorted(by_rank.items(), key=lambda kv: (-len(kv[1]), -kv[0]))
    for r, idx in groups:
        idx = sorted(idx, key=lambda i: -nominal(i))
        for k in (2, 3, 4):
            if len(idx) >= k:
                out.add(tuple(sorted(idx[:k])))
    pairs = [sorted(idx, key=lambda i: -nominal(i))[:2] for r, idx in groups if len(idx) >= 2]
    trips = [sorted(idx, key=lambda i: -nominal(i))[:3] for r, idx in groups if len(idx) >= 3]
    for a, b in combinations(pairs, 2):
        out.add(tuple(sorted(a + b)))
    for t in trips:
        for p in pairs:
            if rank_id(hand[p[0]]) != rank_id(hand[t[0]]):
                out.add(tuple(sorted(t + p)))
    ranks_present = {r: sorted(idx, key=lambda i: -nominal(i))[0] for r, idx in by_rank.items()}
    if 14 in ranks_present:
        ranks_present[1] = ranks_present[14]
    for low in range(1, 11):
        window = [low + k for k in range(5)]
        if all(r in ranks_present for r in window):
            out.add(tuple(sorted(ranks_present[r] for r in window)))
    for s, idx in by_suit.items():
        if len(idx) >= 5:
            out.add(tuple(sorted(sorted(idx, key=lambda i: -nominal(i))[:5])))
    top = sorted(range(len(hand)), key=lambda i: -nominal(i))
    if top:
        out.add((top[0],))
        out.add(tuple(sorted(top[:5])))
    return sorted(out)


def draw_gaps(hand: list) -> tuple[int, int]:
    """(cards short of a straight, cards short of a flush) for the hand held."""
    ranks = {rank_id(c) for c in hand}
    if 14 in ranks:
        ranks.add(1)
    best_window = max((sum(1 for r in range(low, low + 5) if r in ranks) for low in range(1, 11)), default=0)
    suits: dict[Any, int] = defaultdict(int)
    for c in hand:
        suits[c.base.suit] += 1
    best_suit = max(suits.values(), default=0)
    return max(0, 5 - best_window), max(0, 5 - best_suit)


def keep_sets(hand: list, best: tuple[int, ...]) -> list[tuple[int, ...]]:
    """Candidate sets of cards to keep when discarding (discard the rest, at most 5)."""
    n = len(hand)
    by_rank: dict[int, list[int]] = defaultdict(list)
    by_suit: dict[Any, list[int]] = defaultdict(list)
    for i, c in enumerate(hand):
        by_rank[rank_id(c)].append(i)
        by_suit[c.base.suit].append(i)
    nominal = lambda i: hand[i].base.nominal  # noqa: E731
    cands: set[tuple[int, ...]] = set()
    # keep the best play's cards (if more than a lone high card)
    if len(best) >= 2:
        cands.add(tuple(sorted(best)))
    # keep all paired cards
    paired = [i for idx in by_rank.values() if len(idx) >= 2 for i in idx]
    if paired:
        cands.add(tuple(sorted(paired)))
    # straight draws: 4 of a 5-window (open-ended or gutshot)
    ranks = {r: sorted(idx, key=lambda i: -nominal(i))[0] for r, idx in by_rank.items()}
    if 14 in ranks:
        ranks[1] = ranks[14]
    for low in range(1, 11):
        have = [ranks[r] for r in range(low, low + 5) if r in ranks]
        if len(have) >= 4:
            cands.add(tuple(sorted(set(have))))
    # flush draws: 4+ of a suit
    for idx in by_suit.values():
        if len(idx) >= 4:
            cands.add(tuple(sorted(sorted(idx, key=lambda i: -nominal(i))[:5])))
    # keep the three highest cards (dump the rest)
    top = sorted(range(n), key=lambda i: -nominal(i))
    cands.add(tuple(sorted(top[: max(3, n - MAX_DISCARD)])))
    out = []
    for k in cands:
        if n - len(k) < 1:
            continue
        if n - len(k) > MAX_DISCARD:  # pad the keep-set with the highest other cards
            extra = [i for i in top if i not in k][: n - len(k) - MAX_DISCARD]
            k = tuple(sorted(set(k) | set(extra)))
        out.append(k)
    return sorted(set(out))
