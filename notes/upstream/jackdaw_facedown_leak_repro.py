"""Reproduce: jackdaw's observation changes when only the identity of a face-down hand card changes.

jackdaw @ ca0c061 (pip: jackdaw @ git+https://github.com/TylerFlar/jackdaw-balatro.git@ca0c061), also e66de78
(same output), Python 3.13, Red Deck, white stake. Imports only jackdaw and numpy.

Test: deal a hand, turn one card face down, encode the observation, then change only that card's
rank and suit (Card.set_base on the same object) and encode again. The deck, the other hand cards,
jokers, money and the blind stay the same, so a player sees exactly the same table in both states.
Any index that differs between the two encodings carries information about the hidden card.

The engine turns cards face down in Blind.stay_flipped (The Wheel, The House, The Mark, The Fish),
which depends on the RNG. This script sets card.facing = "back" by hand so the result does not
depend on a lucky seed; the encoder only reads card.facing, so the effect is the same.

Part 3 applies the suggested fix (hand analysis and draw analysis over the face-up cards only)
with jackdaw's own functions and shows that the observation no longer changes.

Run:  python jackdaw_facedown_leak_repro.py
"""
from collections import Counter

import numpy as np

from jackdaw.engine.actions import GamePhase, SelectBlind
from jackdaw.env import DirectAdapter
from jackdaw.env.observation import (_HAND_TYPES, _compute_hand_analysis, encode_global_context, encode_observation,
                                     encode_playing_cards_batch)

SUITS = ["Spades", "Hearts", "Clubs", "Diamonds"]
RANKS = ["2", "3", "4", "5", "6", "7", "8", "9", "10", "Jack", "Queen", "King", "Ace"]
KEY_RANK = {"10": "T", "Jack": "J", "Queen": "Q", "King": "K", "Ace": "A"}

# Names from the layout comment in jackdaw/env/observation.py (global_context [211:235]).
GLOBAL_NAMES = {
    **{211 + j: f"hand_type: {ht.value}" for j, ht in enumerate(_HAND_TYPES)},
    223: "base_score.log_chips", 224: "base_score.log_mult", 225: "base_score.log_score",
    226: "score_to_blind_ratio", 227: "flush_proximity", 228: "straight_proximity",
    229: "interest_earned", 230: "flush_draw_outs", 231: "straight_draw_outs",
    232: "debuff_hand_fraction", 233: "spendable_above_interest", 234: "urgency",
}


def card_key(suit: str, rank: str) -> str:
    return f"{suit[0]}_{KEY_RANK.get(rank, rank)}"


def label(card) -> str:
    return f"{KEY_RANK.get(card.base.rank.value, card.base.rank.value)}{card.base.suit.value[0]}"


def deal(seed: str) -> dict:
    adapter = DirectAdapter()
    adapter.reset("b_red", 1, seed)
    adapter.step(SelectBlind())           # Small Blind; the hand is dealt
    gs = adapter.raw_state
    assert gs["phase"] == GamePhase.SELECTING_HAND
    return gs


def encode_as_shipped(gs: dict) -> tuple[np.ndarray, np.ndarray]:
    obs = encode_observation(gs)
    return obs.global_context.copy(), obs.hand_cards.copy()


def encode_fixed(gs: dict) -> tuple[np.ndarray, np.ndarray]:
    """The suggested fix, built from jackdaw's own functions: hand-dependent features see only
    the face-up cards. Same idea as filtering inside encode_observation/encode_global_context."""
    hand = gs["hand"]
    view = dict(gs)
    view["hand"] = [c for c in hand if c.facing != "back"]
    analysis = _compute_hand_analysis(view["hand"], gs.get("jokers", []), gs.get("hand_levels"))
    g = encode_global_context(view, hand_analysis=analysis)
    rows = encode_playing_cards_batch(hand, gs, hand_analysis=analysis)
    return g, rows


def diff(a, b) -> tuple[list[int], list[int], bool]:
    """(changed global indices, hand rows whose feature 13 changed, any other hand change)."""
    g = [int(i) for i in np.flatnonzero(~np.isclose(a[0], b[0]))]
    d = ~np.isclose(a[1], b[1])
    rows13 = [int(r) for r in np.flatnonzero(d[:, 13])]
    other = bool(d[:, [k for k in range(d.shape[1]) if k != 13]].any())
    return g, rows13, other


def sweep(gs: dict, hidden: int, encode) -> tuple[int, Counter, int, bool]:
    """Try the 51 other identities for the hidden card against its true identity."""
    card = gs["hand"][hidden]
    true_base, true_key = card.base, card.card_key
    base_obs = encode(gs)
    n_changed, g_counts, n13, other_any = 0, Counter(), 0, False
    for s in SUITS:
        for r in RANKS:
            if card_key(s, r) == true_key:
                continue
            card.set_base(card_key(s, r), s, r)
            g, rows13, other = diff(base_obs, encode(gs))
            if g or rows13 or other:
                n_changed += 1
            g_counts.update(g)
            n13 += bool(rows13)
            other_any |= other
    card.base, card.card_key = true_base, true_key
    return n_changed, g_counts, n13, other_any


# ---- Part 1: one example -------------------------------------------------------------------
gs = deal("LEAK1")
hand = gs["hand"]
hidden = len(hand) - 1
print("hand:", " ".join(label(c) for c in hand), f"| hiding position {hidden} ({label(hand[hidden])})")
hand[hidden].facing = "back"
before = encode_as_shipped(gs)
print("hidden card's own row (feature 7 face_down, feature 12 position, rest zero):",
      np.flatnonzero(before[1][hidden]).tolist())

# Replace the hidden 2 of Clubs with the 9 of Hearts. With 2C hidden the full hand holds three 2s;
# with 9H hidden it holds two pair (9s and 2s). The table a player sees is the same in both states.
true_base, true_key = hand[hidden].base, hand[hidden].card_key
hand[hidden].set_base("H_9", "Hearts", "9")
after = encode_as_shipped(gs)
g, rows13, other = diff(before, after)
print("\nhidden card 2C -> 9H, nothing else changed")
print("hand_card feature 13 (is_best_hand_card), visible rows:")
print("  before:", before[1][:hidden, 13].astype(int).tolist())
print("  after: ", after[1][:hidden, 13].astype(int).tolist())
print("changed global_context indices:")
for i in g:
    print(f"  [{i}] {GLOBAL_NAMES.get(i, '?'):<28} {before[0][i]:.3f} -> {after[0][i]:.3f}")
print("other hand_card features changed:", other)
hand[hidden].base, hand[hidden].card_key = true_base, true_key

# ---- Part 2: sweep -------------------------------------------------------------------------
print("\nSweep: 5 seeds x every hand position hidden x the 51 other identities for the hidden card")
seeds = ["LEAK1", "LEAK2", "LEAK3", "LEAK4", "LEAK5"]
total = changed = with13 = 0
g_all: Counter = Counter()
other_all = False
for seed in seeds:
    gs = deal(seed)
    for pos in range(len(gs["hand"])):
        gs["hand"][pos].facing = "back"
        n, gc, n13, oth = sweep(gs, pos, encode_as_shipped)
        gs["hand"][pos].facing = "front"
        total += 51
        changed += n
        with13 += n13
        g_all.update(gc)
        other_all |= oth
print(f"  as shipped: {changed}/{total} identities give a different observation; "
      f"{with13} change feature 13 on a visible card")
print("  global indices that changed (count of identities):")
for i in sorted(g_all):
    print(f"    [{i}] {GLOBAL_NAMES.get(i, '?'):<28} {g_all[i]}")
print("  any hand_card feature other than 13 changed:", other_all)

# ---- Part 3: the suggested fix -------------------------------------------------------------
total = changed = 0
for seed in seeds:
    gs = deal(seed)
    for pos in range(len(gs["hand"])):
        gs["hand"][pos].facing = "back"
        n, _, _, _ = sweep(gs, pos, encode_fixed)
        gs["hand"][pos].facing = "front"
        total += 51
        changed += n
print(f"\n  with the fix: {changed}/{total} identities give a different observation")
