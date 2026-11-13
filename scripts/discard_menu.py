"""The discard menu (run10, campaign log run09_campaign.tsv): a per-slot feature for Discard actions,
the way the scored menu is one for PlayHand actions (entry 20).

At a hand-play decision where no structural play clears the blind and a discard is left, each keep-set
the lookahead player considers (keep_sets: the best play's cards, all paired cards, 4-card
straight and flush draws, the three highest cards) is valued by a depth-one Monte Carlo estimate: draw
the discarded count of cards `draws` times from the unseen deck's COMPOSITION (the deck view a player
has; never its order), score each drawn hand's best structural play with the honest scorer (jokers,
lower bound of random effects, the player view), and record

    menu_discard[i]        share of draws after which a play clears the blind        (0..1)
    menu_discard_ratio[i]  mean best score / chips needed over the draws, clipped    (0..3)

on the Discard slot i whose card set is the complement of the keep-set. Every other slot is 0, and
both arrays are all zero when a play already clears (the play menu says so), when no discard is left,
outside hand play, or when a card in hand is face down (its identity is unknown to the player).

The draws come from a generator seeded by the visible state (hand, deck size, chips needed, hands
and discards left), so the observation is a pure function of what the player sees, the same for the
same state, and never reads the game's own random generator (the no-peek rule of entry 20). The
scorer works on copies (entry 19); tests check the live game is untouched. Each drawn hand's best
play needs only the LOW bound (`best_low`). In "independent" rng mode a NOPEEK seed is consumed per
drawn hand, as 42404f6's best_low did.

jackdaw 0.2.3 (Stage 2 step 8 of the Rust port; the 42404f6 version stays the record in the frozen checkout):
- Input: `live`, the wrapper stack's `StateCache` or a `Game` (hand_features docstring).
- "No discard is left" reads 42404f6's top-level `discards_left`, which is stale (absent before an episode's first
  play, then the counter as of the last play; stage2.md "Finding for the owner"). The port reproduces it from the
  per-episode memo, `memo=` (HandSummaryWrapper.memo, or the value itself; None: absent, read as 0).
- `best_low(live, hand)` builds one `rust_score.Scorer(live, hand=..., view="discard")` per drawn hand: the swap
  board (the drawn cards leave the live deck, the discarded ones take their places, so deck length and the deck +
  hand multiset stay the live ones), the honest counters (the preview lowers hands_left itself), the pre-charge money
  under The Tooth (42404f6 passed no Tooth patch here), The Hook disabled, Cerulean Bell's flag cleared; each combo's
  low total by `Scorer.low`. One Scorer build is the NOPEEK consumption point (one seed per call in independent mode).
- The deck is `Game.deck` in its list order (the snapshot's `areas.deck`, stage2.md decision 3); draws index it.
- `_state_seed` keeps 42404f6's body over adapted cards (`rust_view.adapt`: rank id, suit string, center name);
  `gs` carries the honest view's `hands_left` (live - 1, at least 0) and the live `discards_left`.
- The copyreg pickling of 42404f6's enums is gone (nothing on Rust pickles cards).
A gate against 42404f6: tests/test_rs_discard_gate.py.
"""
from __future__ import annotations

import zlib
from typing import Any

import numpy as np

from hand_combos import keep_sets, rank_id, structural_combos  # noqa: F401 (rank_id: 42404f6's name)
from hand_features import PLAYING_PHASE, _game, live_hand
from honest_view import is_hidden
from rust_score import Scorer
from rust_view import adapt

DISCARD_TYPE = 1          # jackdaw ActionType.Discard
DEFAULT_DRAWS = 6


def _state_seed(hand: list, deck: list, need: int, gs: dict[str, Any]) -> int:
    key = repr(([(rank_id(c), str(c.base.suit), str(getattr(c, "ability", {}).get("name", "")) if isinstance(getattr(c, "ability", None), dict) else "") for c in hand],
                len(deck), need, int(gs.get("hands_left", 0)), int(gs.get("discards_left", 0))))
    return zlib.crc32(key.encode())


def _low_total(scorer: Scorer, combo) -> int:
    """One combo's low total on a drawn hand's board."""
    return int(scorer.low(tuple(combo)).total)


def best_low(live, hand: list) -> int:
    """max over structural combos of the low bound of playing them from `hand` (cards from the live hand and deck),
    on the discard view's swap board."""
    scorer = Scorer(live, hand=list(hand), view="discard")      # the one NOPEEK consumption point per call
    best = None
    for c in structural_combos(scorer.hand):
        total = _low_total(scorer, c)
        best = total if best is None else max(best, total)
    if best is None:
        raise ValueError("max() arg is an empty sequence")
    return best


def best_low_v2(live, hand: list) -> int:
    """obs v2 (scripts/public_view.py): best_low over the v2 candidate policy (Stones never join a rank or suit group;
    equal to best_low on a hand without Stones)."""
    from public_view import structural_combos_v2
    scorer = Scorer(live, hand=list(hand), view="discard")
    best = None
    for c in structural_combos_v2(scorer.hand):
        total = _low_total(scorer, c)
        best = total if best is None else max(best, total)
    if best is None:
        raise ValueError("max() arg is an empty sequence")
    return best


def _memo_value(memo) -> int:
    """42404f6's `raw.get("discards_left", 0)` from the memo object or value."""
    if hasattr(memo, "get"):
        return int(memo.get(0))
    return 0 if memo is None else int(memo)


def compute_discard_menu(live, phase: str, bounds, table: list, size: int,
                         draws: int = DEFAULT_DRAWS, *, memo=None) -> tuple[np.ndarray, np.ndarray]:
    p, ratio = np.zeros(size, dtype=np.float32), np.zeros(size, dtype=np.float32)
    if phase != PLAYING_PHASE or bounds is None or not bounds[1] or _memo_value(memo) <= 0:
        return p, ratio
    views = live_hand(live)
    hand = [adapt(c) for c in views]
    visible = [i for i, c in enumerate(views) if not is_hidden(c)]
    if len(visible) != len(hand):                     # a face-down card: its identity is not the player's to use
        return p, ratio
    need, combos = bounds
    best, best_s = max(((c, lo) for c, lo, _, _ in combos), key=lambda x: x[1])
    if best_s >= need:                                # a play clears: the play menu carries that
        return p, ratio
    game = _game(live)
    gs = {"hands_left": max(0, int(game.hands_left) - 1), "discards_left": int(game.discards_left)}
    deck = list(game.deck)
    if not deck:
        return p, ratio
    slots = {tuple(fa.card_target): i for i, fa in enumerate(table[:size]) if int(fa.action_type) == DISCARD_TYPE}
    rng = np.random.default_rng(_state_seed(hand, deck, need, gs))
    n = len(hand)
    for keep in keep_sets(hand, best):
        disc = tuple(i for i in range(n) if i not in keep)
        i = slots.get(disc)
        if i is None or not disc:
            continue
        kept = [hand[j] for j in keep]
        hits, total = 0, 0.0
        for _ in range(draws):
            idx = rng.choice(len(deck), size=min(len(disc), len(deck)), replace=False)
            s = best_low(live, kept + [deck[j] for j in idx])
            hits += int(s >= need)
            total += min(3.0, s / need)
        p[i], ratio[i] = hits / draws, total / draws
    return p, ratio
