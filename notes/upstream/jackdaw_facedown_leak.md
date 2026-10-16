# jackdaw bug report: the observation reveals face-down hand cards

Target: https://github.com/TylerFlar/jackdaw-balatro. Posted 2026-10-16 as https://github.com/TylerFlar/jackdaw-balatro/issues/25 (body: `jackdaw_facedown_leak_issue_body.md`).
Repro script: `jackdaw_facedown_leak_repro.py` in this folder. Its output is pasted below.
Status 2026-10-16: targets ca0c061, upstream main as of today (merge of ddc3d68, "Fix issues #19-#24"). The
script gives identical output at ca0c061 and at e66de78, the version this project pins and where we found the
bug. Between the two, `jackdaw/env/observation.py` changed only in the consumable usability flag, the shop
affordability flag, and the overflow clamps. Line numbers below are for ca0c061. None of the 8 upstream issues,
open or closed, mentions face-down cards. Merged PR #11, which made the global context and the hand rows share
one hand analysis, does not mention them either.

---

## Title

Observation encodes face-down hand cards through best-hand detection and draw analysis

## Summary

`encode_playing_card` and `encode_playing_cards_batch` blank the row of a face-down card (`facing == "back"`).
They set only feature 7 (`face_down`) and feature 12 (`position_in_hand`). The hand-level features, however, come
from the whole hand, face-down cards included:

- `encode_observation` calls `_compute_hand_analysis(hand, ...)` over every hand card (observation.py:1144). The
  result feeds feature 13 (`is_best_hand_card`) of the visible hand rows and `global_context[211:227]`: the
  hand-type indicators, the base score of the best hand, and the score-to-blind ratio. `urgency` `[234]` uses
  the same base score.
- `encode_global_context` calls `_analyze_draws(hand)` over every hand card (observation.py:883). It feeds
  `flush_proximity` `[227]`, `straight_proximity` `[228]`, `flush_draw_outs` `[230]` and
  `straight_draw_outs` `[231]`.
- `debuff_hand_fraction` `[232]` also counts face-down cards (observation.py:920). The bosses that flip cards
  do not debuff, so I have not seen this one change in practice.

As a result, two game states that look identical to a player give different observations when a face-down card
has a different rank or suit. `BalatroEnvironment.reset` and `step` (balatro_env.py:115, 152) call
`encode_observation`, and `BalatroGymnasiumEnv` passes `global_context` and the hand rows straight into its
observation dict, so the information reaches any agent trained on the Gymnasium env. Under The Wheel, The House,
The Mark and The Fish, a network can learn to read the hidden cards from these features. I have not measured how
much a trained agent uses them.

A player in vanilla can open the deck view, and from the full deck and the remaining cards may be able to work out
which cards are face down. jackdaw's observation gives an agent no such route. It carries the remaining deck's
size (`[27]`) and the two draw-outs ratios, not the deck's contents. The encoder already treats a face-down card as
hidden by blanking its row, and the fix makes the hand-level features agree with that choice.

## Environment

- jackdaw @ ca0c061 (`pip install git+https://github.com/TylerFlar/jackdaw-balatro.git@ca0c061`), Python 3.13.14,
  macOS. Also reproduces at e66de78, with the same output.
- Red Deck, white stake, `DirectAdapter`
- Found by a swap test in our own wrapper while building an observation that holds only what a player can see

## Reproduction

The engine turns cards face down in `Blind.stay_flipped` (blind.py:407), which depends on the boss and, for The
Wheel, on the RNG. To keep the repro independent of the seed, the script deals a Small Blind hand and sets
`card.facing = "back"` directly. The encoder reads only `card.facing`, so the effect is the same as a card the
engine flipped.

The script then changes only the face-down card's rank and suit with `Card.set_base` on the same object. The
deck, the other hand cards, the jokers, the money and the blind do not change, so a player sees the same table in
both states. Any observation index that differs carries information about the hidden card.

1. Part 1 shows one example on seed `LEAK1`.
2. Part 2 sweeps 5 seeds, hides each of the 8 hand positions in turn, and tries the 51 other identities for the
   hidden card.
3. Part 3 runs the same sweep with the suggested fix, built from jackdaw's own functions.

`python jackdaw_facedown_leak_repro.py` (imports only jackdaw and numpy):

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

In the example, the visible hand holds a pair of 2s. With 2C hidden, the observation reports Three of a Kind and
marks no visible 9 as part of the best hand. With 9H hidden, it reports Two Pair and marks the visible 9D. A player
sees neither difference. Across the sweep, 1922 of 2040 identity changes (94%) alter the observation.

## Expected

The encoder computes every hand-level feature from the face-up hand cards only. Two states that differ only in
the identity of a face-down card give the same observation.

## Proposed fix

Filter the hand once in `encode_observation` and pass the filtered hand to every hand-level computation:

```python
hand: list[Card] = gs.get("hand", [])
visible = [c for c in hand if c.facing != "back"]
hand_analysis = _compute_hand_analysis(visible, jokers, gs.get("hand_levels"))
global_ctx = encode_global_context({**gs, "hand": visible}, hand_analysis=hand_analysis)
hand_arr = encode_playing_cards_batch(hand, gs, hand_analysis=hand_analysis)
```

Passing `hand_analysis` alone is not enough. `encode_global_context` reads `gs["hand"]` directly for
`_analyze_draws` and the debuff fraction, so it needs the filtered hand too. Calling `encode_global_context` with
its own default (no `hand_analysis`) also needs the filter. Filtering inside `encode_global_context` and
`encode_playing_cards_batch` as well covers those callers.

The fix is a no-op when no card is face down. On the same five seeds with nothing hidden, a separate check (not
in the script) found the fixed encoding identical to the shipped one. Part 3 of the script shows that the fixed
encoding no longer depends on the hidden card. Our project applies the same patch in its own wrapper today.

The `debuff_hand_fraction` denominator changes from all hand cards to the face-up cards under the version above.
Keep `len(hand)` as the denominator if you prefer the old scale.

## Related: face-down jokers

`encode_joker` and `encode_jokers_batch` (the path `encode_observation` uses) never read `card.facing`. The Amber
Acorn sets `j.facing = "back"` on every joker (game.py:2431), but a face-down joker encodes the same as a face-up
one, including its center id in feature 0. I ran `encode_joker` on `j_joker` and `j_merry_andy` face up and face
down and got identical vectors. For `encode_jokers_batch` I only read the code, which has no `facing` check. In
vanilla, the Amber Acorn flips the jokers face down and shuffles them, so the player does not know which joker is
in which slot. This looks like the same kind of leak. I have not written a full repro for it.
