"""The discard menu (run10, campaign log run09_campaign.tsv): a per-slot feature for Discard actions,
the way the scored menu is one for PlayHand actions (entry 20).

At a hand-play decision where no structural play clears the blind and a discard is left, each keep-set
the lookahead player considers (baselines.keep_sets: the best play's cards, all paired cards, 4-card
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
same state, and never reads the game's own random generator (the no-peek rule of entry 20). The honest
scorer copies everything it writes (entry 19); tests check the live game is untouched.

Speed (notes/decisions/advisor/run10_speedup_plan.md, bit-identical by tests/fixtures/discard_menu.pkl): each
drawn hand's best play needs only the LOW bound, so `best_low` scores each combo once with the low stand-in
rng instead of `Scorer.bounds`, which ran a second, high pass whenever a random effect rolled; the frozen
blob leaves out the game rng, which the stand-in replaces on every thaw; and Suit, Rank and HandType pickle
by name (same singleton members back, without the by-value constructor call). In "independent" rng mode a
NOPEEK seed is still consumed per drawn hand, as `Scorer`'s freeze did.
"""
from __future__ import annotations

import copyreg
import pickle
import zlib
from typing import Any

import numpy as np
from jackdaw.engine.data.enums import Rank, Suit
from jackdaw.engine.data.hands import HandType

from baselines import keep_sets
from hand_features import PLAYING_PHASE, rank_id, structural_combos
from honest_view import honest_scoring_view, player_view
import pure_score


def _by_name(member):
    return getattr, (type(member), member.name)


for _enum in (Suit, Rank, HandType):
    copyreg.pickle(_enum, _by_name)

DISCARD_TYPE = 1          # jackdaw ActionType.Discard
DEFAULT_DRAWS = 6


def _state_seed(hand: list, deck: list, need: int, gs: dict[str, Any]) -> int:
    key = repr(([(rank_id(c), str(c.base.suit), str(getattr(c, "ability", {}).get("name", "")) if isinstance(getattr(c, "ability", None), dict) else "") for c in hand],
                len(deck), need, int(gs.get("hands_left", 0)), int(gs.get("discards_left", 0))))
    return zlib.crc32(key.encode())


def best_low(gs: dict[str, Any], hand: list) -> int:
    """max over structural combos of Scorer(gs, hand).bounds(c)[0].total, computed with the low pass only."""
    if pure_score._rng_mode != "copy":                       # noqa: SLF001  Scorer's freeze took a NOPEEK seed
        next(pure_score._nopeek_seeds)                       # noqa: SLF001
    blob = pickle.dumps((list(hand), gs.get("hand_levels"), gs["blind"], gs.get("jokers", []), None, gs.get("consumables", [])),
                        protocol=pickle.HIGHEST_PROTOCOL)
    best = None
    for c in structural_combos(hand):
        with pure_score.score_guard(gs) if pure_score._guard else pure_score._nullcontext():  # noqa: SLF001
            total = int(pure_score._score_frozen(gs, blob, tuple(c), pure_score._BoundRandom("low")).total)  # noqa: SLF001
        best = total if best is None else max(best, total)
    if best is None:
        raise ValueError("max() arg is an empty sequence")
    return best


def compute_discard_menu(raw: dict[str, Any], phase: str, bounds, table: list, size: int,
                         draws: int = DEFAULT_DRAWS) -> tuple[np.ndarray, np.ndarray]:
    p, ratio = np.zeros(size, dtype=np.float32), np.zeros(size, dtype=np.float32)
    if phase != PLAYING_PHASE or bounds is None or not bounds[1] or int(raw.get("discards_left", 0)) <= 0:
        return p, ratio
    hand = raw.get("hand") or []
    view, visible = player_view(raw)
    if len(visible) != len(hand):                     # a face-down card: its identity is not the player's to use
        return p, ratio
    need, combos = bounds
    best, best_s = max(((c, lo) for c, lo, _, _ in combos), key=lambda x: x[1])
    if best_s >= need:                                # a play clears: the play menu carries that
        return p, ratio
    gs = honest_scoring_view(view)
    deck = list(gs.get("deck") or [])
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
            s = best_low(gs, kept + [deck[j] for j in idx])
            hits += int(s >= need)
            total += min(3.0, s / need)
        p[i], ratio[i] = hits / draws, total / draws
    return p, ratio
