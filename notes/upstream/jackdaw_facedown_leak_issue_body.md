## Summary

`encode_playing_card` and `encode_playing_cards_batch` blank the row of a face-down card (`facing == "back"`). They set only feature 7 (`face_down`) and feature 12 (`position_in_hand`). The hand-level features, however, come from the whole hand, face-down cards included:

- `encode_observation` calls `_compute_hand_analysis(hand, ...)` over every hand card (observation.py:1144). The result feeds feature 13 (`is_best_hand_card`) of the visible hand rows and `global_context[211:227]`: the hand-type indicators, the base score of the best hand, and the score-to-blind ratio. `urgency` `[234]` uses the same base score.
- `encode_global_context` calls `_analyze_draws(hand)` over every hand card (observation.py:883). It feeds `flush_proximity` `[227]`, `straight_proximity` `[228]`, `flush_draw_outs` `[230]` and `straight_draw_outs` `[231]`.
- `debuff_hand_fraction` `[232]` also counts face-down cards (observation.py:920). The bosses that flip cards do not debuff, so I have not seen this one change in practice.

As a result, two game states that look identical to a player give different observations when a face-down card has a different rank or suit. `BalatroEnvironment.reset` and `step` (balatro_env.py:115, 152) call `encode_observation`, and `BalatroGymnasiumEnv` passes `global_context` and the hand rows straight into its observation dict, so the information reaches any agent trained on the Gymnasium env. Under The Wheel, The House, The Mark and The Fish, a network can learn to read the hidden cards from these features. I have not measured how much a trained agent uses them.

A player in vanilla can open the deck view, and from the full deck and the remaining cards may be able to work out which cards are face down. jackdaw's observation gives an agent no such route. It carries the remaining deck's size (`[27]`) and the two draw-outs ratios, not the deck's contents. The encoder already treats a face-down card as hidden by blanking its row, and the fix makes the hand-level features agree with that choice.

## Environment

- jackdaw @ ca0c061 (`pip install git+https://github.com/TylerFlar/jackdaw-balatro.git@ca0c061`), Python 3.13.14, macOS. Also reproduces at e66de78, with the same output.
- Red Deck, white stake, `DirectAdapter`
- Found by a swap test in our own wrapper while building an observation that holds only what a player can see

## Reproduction

The engine turns cards face down in `Blind.stay_flipped` (blind.py:407), which depends on the boss and, for The Wheel, on the RNG. To keep the repro independent of the seed, the script deals a Small Blind hand and sets `card.facing = "back"` directly. The encoder reads only `card.facing`, so the effect is the same as a card the engine flipped.

The script then changes only the face-down card's rank and suit with `Card.set_base` on the same object. The deck, the other hand cards, the jokers, the money and the blind do not change, so a player sees the same table in both states. Any observation index that differs carries information about the hidden card.

1. Part 1 shows one example on seed `LEAK1`.
2. Part 2 sweeps 5 seeds, hides each of the 8 hand positions in turn, and tries the 51 other identities for the hidden card.
3. Part 3 runs the same sweep with the suggested fix, built from jackdaw's own functions.

<details><summary><code>jackdaw_facedown_leak_repro.py</code> (imports only jackdaw and numpy)</summary>

```python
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
```

</details>

Output of `python jackdaw_facedown_leak_repro.py`:

```
hand: 9D 8C 6S 5D 3S 2S 2H 2C | hiding position 7 (2C)
hidden card's own row (feature 7 face_down, feature 12 position, rest zero): [7, 12]

hidden card 2C -> 9H, nothing else changed
hand_card feature 13 (is_best_hand_card), visible rows:
  before: [0, 0, 0, 0, 0, 1, 1]
  after:  [1, 0, 0, 0, 0, 1, 1]
changed global_context indices:
  [219] hand_type: Three of a Kind   1.000 -> 0.000
  [220] hand_type: Two Pair          0.000 -> 1.000
  [223] base_score.log_chips         4.954 -> 4.392
  [224] base_score.log_mult          2.000 -> 1.585
  [225] base_score.log_score         6.508 -> 5.358
  [226] score_to_blind_ratio         0.395 -> 0.325
  [234] urgency                      0.167 -> 0.375
other hand_card features changed: False

Sweep: 5 seeds x every hand position hidden x the 51 other identities for the hidden card
  as shipped: 1922/2040 identities give a different observation; 1016 change feature 13 on a visible card
  global indices that changed (count of identities):
    [215] hand_type: Four of a Kind    20
    [216] hand_type: Full House        112
    [219] hand_type: Three of a Kind   216
    [220] hand_type: Two Pair          388
    [221] hand_type: Pair              496
    [223] base_score.log_chips         1044
    [224] base_score.log_mult          812
    [225] base_score.log_score         1044
    [226] score_to_blind_ratio         1044
    [227] flush_proximity              676
    [228] straight_proximity           836
    [230] flush_draw_outs              819
    [231] straight_draw_outs           904
    [234] urgency                      1044
  any hand_card feature other than 13 changed: False

  with the fix: 0/2040 identities give a different observation
```

In the example, the visible hand holds a pair of 2s. With 2C hidden, the observation reports Three of a Kind and marks no visible 9 as part of the best hand. With 9H hidden, it reports Two Pair and marks the visible 9D. A player sees neither difference. Across the sweep, 1922 of 2040 identity changes (94%) alter the observation.

## Expected

The encoder computes every hand-level feature from the face-up hand cards only. Two states that differ only in the identity of a face-down card give the same observation.

## Proposed fix

Filter the hand once in `encode_observation` and pass the filtered hand to every hand-level computation:

```python
hand: list[Card] = gs.get("hand", [])
visible = [c for c in hand if c.facing != "back"]
hand_analysis = _compute_hand_analysis(visible, jokers, gs.get("hand_levels"))
global_ctx = encode_global_context({**gs, "hand": visible}, hand_analysis=hand_analysis)
hand_arr = encode_playing_cards_batch(hand, gs, hand_analysis=hand_analysis)
```

Passing `hand_analysis` alone is not enough. `encode_global_context` reads `gs["hand"]` directly for `_analyze_draws` and the debuff fraction, so it needs the filtered hand too. Calling `encode_global_context` with its own default (no `hand_analysis`) also needs the filter. Filtering inside `encode_global_context` and `encode_playing_cards_batch` as well covers those callers.

The fix is a no-op when no card is face down. On the same five seeds with nothing hidden, a separate check (not in the script) found the fixed encoding identical to the shipped one. Part 3 of the script shows that the fixed encoding no longer depends on the hidden card. Our project applies the same patch in its own wrapper today.

The `debuff_hand_fraction` denominator changes from all hand cards to the face-up cards under the version above. Keep `len(hand)` as the denominator if you prefer the old scale.

## Related: face-down jokers

`encode_joker` and `encode_jokers_batch` (the path `encode_observation` uses) never read `card.facing`. The Amber Acorn sets `j.facing = "back"` on every joker (game.py:2431), but a face-down joker encodes the same as a face-up one, including its center id in feature 0. I ran `encode_joker` on `j_joker` and `j_merry_andy` face up and face down and got identical vectors. For `encode_jokers_batch` I only read the code, which has no `facing` check. In vanilla, the Amber Acorn flips the jokers face down and shuffles them, so the player does not know which joker is in which slot. This looks like the same kind of leak. I have not written a full repro for it.
