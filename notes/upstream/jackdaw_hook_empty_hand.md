# jackdaw bug report: empty hand and empty deck under The Hook is not a terminal state

Target: https://github.com/TylerFlar/jackdaw-balatro (issue not yet posted).
Repro script: `jackdaw_hook_empty_hand_repro.py` in this folder (also inlined below).
Status 2026-10-16: pip-installed commit e66de78 is still the upstream HEAD. No existing issue covers this
(checked issues and PRs 6 to 24, the listing was cut off below #6; #8 touches The Hook and mask audits but not this state).

---

## Title

Hand and deck both empty mid-round (The Hook) leaves the game in SELECTING_HAND with no legal action; vanilla ends the run

## Summary

When the deck runs dry during a Boss Blind round and the hand then empties while `hands_left > 0`, the engine
stays in `GamePhase.SELECTING_HAND`. `get_legal_actions()` returns `[]`, `get_action_mask()` has every type
false, and `DirectAdapter.done` is `False`. There is no action that advances the game, so any agent on the
Gymnasium wrapper is stuck. With a joker in play the only legal move is to sell it. Once the jokers are gone,
`BalatroGymnasiumEnv.action_masks()` is all false and `step()` raises `IndexError` on `self._action_table[action]`
for whatever index the policy produces.

In vanilla Balatro, running out of cards ends the run on the spot. The discard pile is never reshuffled; a player
who exhausts the deck without reaching the chip target loses immediately (player reports: Steam threads
[1](https://steamcommunity.com/app/2379780/discussions/0/4346606879508199022),
[2](https://steamcommunity.com/app/2379780/discussions/0/4293690852332496321)). The closest code I could quote is
the `card_limit <= 0 and #G.hand.cards == 0` game-over branch at the top of `G.FUNCS.draw_from_deck_to_hand`
(state_events.lua). I could not check the exact place where vanilla handles the empty-deck case, so please confirm
against your copy of the source.

## Environment

- jackdaw @ e66de78 (`pip install git+https://github.com/TylerFlar/jackdaw-balatro.git`), Python 3.13.14, macOS
- Red Deck, white stake, `DirectAdapter`
- Found while training sb3-contrib MaskablePPO on `BalatroGymnasiumEnv(adapter_factory=DirectAdapter, back_keys=["b_red"], stakes=[1])`

## How the hand empties

The Hook removes two extra cards from the hand on every play, so each play costs up to 7 cards and each discard
up to 5. The draw after a play or discard only fills from what is left in the deck (`_draw_hand`:
`to_draw = min(len(deck), hand_size - len(hand))`), and nothing stops the hand reaching zero cards.

With the base Red Deck (52 cards, 4 hands, 4 discards, hand size 8) this cannot happen: before the last hand is
played at most 4 * 5 + 3 * 7 = 41 cards can have left hand plus deck, so 11 cards are still in hand and deck
together (8 in hand, 3 in the deck), and the last play ends the round either way. The state needs 11 more cards of
capacity than the base deck allows: Merry Andy alone (+3 discards = +15), a +1 discard plus a +1 hand (Drunkard or
Wasteful with Grabber, +12), or a deck of 41 or fewer cards (The Hanged Man, Immolate). A single +1 discard or +1
hand is not enough; I checked Drunkard alone, which ends in GAME_OVER as it should.

The Hook is not required. With enough extra discards the hand can also empty under any boss, through a play or a
discard (8 discards and no Hook: 8 * 5 + 3 * 5 = 55 >= 52). I confirmed it with Merry Andy plus Drunkard under The
Pillar and The Club: same end state, `hands_left` 1, no legal action. So `_handle_discard` needs the fix as well as
`_handle_play_hand`. The Hook makes the state reachable with one common joker, which is why every case I have seen
was under it.

The route a trained agent found twice (seeds `TRAIN0_2320` and `TRAIN2_2672`, Ante 1): buy Merry Andy in the
Big Blind shop, select the Boss (The Hook), spend all 7 discards on 5 cards each (deck 45 to 10), play 5 (deck 3),
play 5 and draw the last 3 (deck 0, hand 3, hands_left 2), play 3 (hand 0, deck 0, hands_left 1). Sell the
joker(s). Zero legal actions.

## Reproduction

`python jackdaw_hook_empty_hand_repro.py` (adds Merry Andy through `create_joker` + `add_to_deck`) or
`python jackdaw_hook_empty_hand_repro.py TRAIN2_2672 --thin` (no joker; pops 11 cards off the deck, which stands
in for destroyed cards). Both end in the same state.

```python
"""Reproduce: under Boss Blind The Hook, hand and deck both empty, hands left, no legal action."""
import sys

from jackdaw.engine.actions import Discard, GamePhase, PlayHand, SelectBlind, SellCard, SkipBlind, SkipPack
from jackdaw.engine.actions import get_legal_actions
from jackdaw.engine.card_factory import create_joker
from jackdaw.env import DirectAdapter
from jackdaw.env.action_space import get_action_mask

args = [a for a in sys.argv[1:] if not a.startswith("--")]
seed = args[0] if args else "TRAIN0_2320"   # Ante 1 boss is The Hook for this seed
thin = "--thin" in sys.argv

adapter = DirectAdapter()
adapter.reset("b_red", 1, seed)
gs = adapter.raw_state
assert gs["round_resets"]["blind_choices"]["Boss"] == "bl_hook", gs["round_resets"]["blind_choices"]

for _ in range(2):
    adapter.step(SkipBlind())
    if gs["phase"] == GamePhase.PACK_OPENING:  # a skip tag may open a booster pack
        adapter.step(SkipPack())

if thin:
    for _ in range(11):
        gs["deck"].pop()
else:
    andy = create_joker("j_merry_andy")      # +3 discards, -1 hand size
    gs["jokers"].append(andy)
    andy.add_to_deck(gs)

adapter.step(SelectBlind())

def show(label):
    cr = gs["current_round"]
    print(f"{label:<12} phase={gs['phase'].value:<14} hand={len(gs['hand'])} deck={len(gs['deck']):>2} "
          f"hands_left={cr['hands_left']} discards_left={cr['discards_left']} chips={gs['chips']}/{gs['blind'].chips}")

show("start")
while gs["phase"] == GamePhase.SELECTING_HAND and gs["hand"]:
    k = min(5, len(gs["hand"]))
    if gs["current_round"]["discards_left"] > 0:
        adapter.step(Discard(card_indices=tuple(range(k)))); show(f"discard {k}")
    else:
        adapter.step(PlayHand(card_indices=tuple(range(k)))); show(f"play {k}")

if gs["jokers"]:
    adapter.step(SellCard(area="jokers", card_index=0)); show("sell joker")

print("engine get_legal_actions():", get_legal_actions(gs))
mask = get_action_mask(gs)
print("env get_action_mask(): any type legal =", bool(mask.type_mask.any()), "| card_mask size =", len(mask.card_mask))
print("adapter.done =", adapter.done, "| phase =", gs["phase"].value, "| hands_left =", gs["current_round"]["hands_left"])
```

Output (Merry Andy route, seed TRAIN0_2320):

```
start        phase=selecting_hand blind=The Hook  hand=7 deck=45 hands_left=4 discards_left=7 chips=0/600 jokers=1
discard 5    phase=selecting_hand blind=The Hook  hand=7 deck=40 hands_left=4 discards_left=6 chips=0/600 jokers=1
discard 5    phase=selecting_hand blind=The Hook  hand=7 deck=35 hands_left=4 discards_left=5 chips=0/600 jokers=1
discard 5    phase=selecting_hand blind=The Hook  hand=7 deck=30 hands_left=4 discards_left=4 chips=0/600 jokers=1
discard 5    phase=selecting_hand blind=The Hook  hand=7 deck=25 hands_left=4 discards_left=3 chips=0/600 jokers=1
discard 5    phase=selecting_hand blind=The Hook  hand=7 deck=20 hands_left=4 discards_left=2 chips=0/600 jokers=1
discard 5    phase=selecting_hand blind=The Hook  hand=7 deck=15 hands_left=4 discards_left=1 chips=0/600 jokers=1
discard 5    phase=selecting_hand blind=The Hook  hand=7 deck=10 hands_left=4 discards_left=0 chips=0/600 jokers=1
play 5       phase=selecting_hand blind=The Hook  hand=7 deck= 3 hands_left=3 discards_left=0 chips=60/600 jokers=1
play 5       phase=selecting_hand blind=The Hook  hand=3 deck= 0 hands_left=2 discards_left=0 chips=75/600 jokers=1
play 3       phase=selecting_hand blind=The Hook  hand=0 deck= 0 hands_left=1 discards_left=0 chips=91/600 jokers=1
sell joker   phase=selecting_hand blind=The Hook  hand=0 deck= 0 hands_left=1 discards_left=0 chips=91/600 jokers=0

engine get_legal_actions(): []
env get_action_mask(): any type legal = False | card_mask size = 0
adapter.done = False | phase = selecting_hand | hands_left = 1
```

The `--thin` route on seed TRAIN2_2672 ends in the same three lines.

Side observation: before the joker is sold, `jackdaw.engine.actions.get_legal_actions()` already returns `[]`
because `_legal_selecting_hand` never lists `SellCard`, while `jackdaw.env.action_space.get_action_mask()` still
allows `SellJoker` (and `SellConsumable`). The two legal-action views disagree in SELECTING_HAND whenever jokers or
consumables are present.

## Expected

Match vanilla: when the hand and the deck are both empty after a play or a discard and the blind is not beaten,
end the round as a loss (`GamePhase.GAME_OVER`, `won = False`), so `DirectAdapter.done` is `True` and the
Gymnasium episode terminates.

## Proposed fix

1. Engine. After the redraw in `_handle_play_hand` (step 11, both the `_draw_hand` and The Serpent paths) and in
   `_handle_discard` (step 9), add one check: if `not gs["hand"] and not gs["deck"]` and `gs["chips"] < blind.chips`,
   take the existing loss branch (`_joker_end_of_round_effects(gs)`, `phase = GAME_OVER`, `won = False`). Discard
   needs it too: discarding the last cards with an empty deck gives the same state.
2. Wrapper. `BalatroGymnasiumEnv.step()` should not index `self._action_table` when the table is empty. Either raise
   a clear error ("no legal action in non-terminal state") or return `terminated=True`. Today the failure is an
   `IndexError` whose index depends on the policy, which made this hard to diagnose.

## Records from the training run

Two records written by our wrapper's guard when the state recurred (5M-step run, `seed_prefix` TRAIN0/TRAIN2,
`episode_count` is read after the increment, so the game seeds are `TRAIN0_2320` and `TRAIN2_2672`):

```json
{"num_timesteps": 3840456, "action": 248, "table_len": 0, "phase": "selecting_hand", "ante": 1, "blind_on_deck": "Boss", "blind": "The Hook", "dollars": 7, "hand": 0, "hand_size": 8, "jokers": [], "consumables": [], "shop": 1, "seed_prefix": "TRAIN0", "episode_count": 2321, "step_count": 31}
{"num_timesteps": 3948512, "action": 443, "table_len": 0, "phase": "selecting_hand", "ante": 1, "blind_on_deck": "Boss", "blind": "The Hook", "dollars": 6, "hand": 0, "hand_size": 8, "jokers": [], "consumables": [], "shop": 1, "seed_prefix": "TRAIN2", "episode_count": 2673, "step_count": 35}
```

Replaying the run's policy (checkpoints at 3.8M and 3.9M steps, sampled actions) on those two seeds reproduced the dead end
with the Merry Andy route described above. 800 episodes of uniformly random legal play on the same seeds never
reached it, which is consistent with the arithmetic: a random policy rarely buys the joker and spends every discard.

## Why the IndexError and not a silent stall

sb3-contrib's `MaskableCategorical.apply_masking` sets masked logits to -1e8, not -inf. An all-false mask therefore
becomes a uniform distribution over all 500 slots, and the sampled index is past the empty table. Reported
separately to sb3-contrib; the jackdaw side is that the state exists at all.
