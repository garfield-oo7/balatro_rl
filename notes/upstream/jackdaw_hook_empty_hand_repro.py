"""Reproduce: under Boss Blind The Hook, hand and deck both empty, hands left, no legal action.

jackdaw @ e66de78 (pip: jackdaw @ git+https://github.com/TylerFlar/jackdaw-balatro.git),
Python 3.13, Red Deck, white stake.

Route (the one a trained MaskablePPO agent found twice in 5M steps):
  1. Seed whose Ante 1 boss is The Hook (TRAIN0_2320, TRAIN2_2672, TRAIN0_4, ...).
  2. Hold Merry Andy (+3 discards, -1 hand size). The agent bought it in the Big-blind shop;
     here it is added through the engine's own create_joker/add_to_deck.
  3. Skip Small and Big, select the Boss.
  4. Discard 5 cards seven times (35 cards), then play 5 cards per hand.  Each play also
     loses 2 cards to The Hook.  Deck after the discards: 10.  Play 1 takes 7 (deck 3).
     Play 2 takes 7 and draws the last 3 (deck 0, hand 3, hands_left 2).  Play 3 plays those
     3: hand 0, deck 0, hands_left 1.
  5. The phase is still SELECTING_HAND, adapter.done is False, and the only legal move is
     SellJoker.  Sell Merry Andy: zero legal actions.

  Why the base deck cannot get here: with 4 discards and 4 hands, at most 4*5 + 3*7 = 41
  cards can leave hand+deck before the last hand is played, and 52 - 41 = 11 cards are
  still in hand and deck together.  The state needs 11 more cards of capacity: Merry Andy
  alone (+15), a +1 discard plus a +1 hand (+12), or a deck of <= 41 cards.  Drunkard alone
  (+5) ends in GAME_OVER as it should.  The Hook is not required: Merry Andy plus Drunkard
  (8 discards) reaches the same state under The Pillar and The Club (8*5 + 3*5 = 55 >= 52).

Run:  python jackdaw_hook_empty_hand_repro.py [SEED] [--thin]
      --thin uses no joker: it pops 11 cards off the deck instead (any route that leaves
      <= 41 cards, e.g. The Hanged Man / Immolate, gives the same end state with 4 discards).
"""
import sys

from jackdaw.engine.actions import Discard, GamePhase, PlayHand, SelectBlind, SellCard, SkipBlind, SkipPack
from jackdaw.engine.actions import get_legal_actions
from jackdaw.engine.card_factory import create_joker
from jackdaw.env import DirectAdapter
from jackdaw.env.action_space import get_action_mask

args = [a for a in sys.argv[1:] if not a.startswith("--")]
seed = args[0] if args else "TRAIN0_2320"
thin = "--thin" in sys.argv

adapter = DirectAdapter()
adapter.reset("b_red", 1, seed)
gs = adapter.raw_state
assert gs["round_resets"]["blind_choices"]["Boss"] == "bl_hook", gs["round_resets"]["blind_choices"]

for _ in range(2):
    adapter.step(SkipBlind())
    if gs["phase"] == GamePhase.PACK_OPENING:  # a skip tag may open a booster pack
        adapter.step(SkipPack())
assert gs["blind_on_deck"] == "Boss" and gs["round_resets"]["blind_choices"]["Boss"] == "bl_hook"

if thin:
    for _ in range(11):
        gs["deck"].pop()
else:
    andy = create_joker("j_merry_andy")
    gs["jokers"].append(andy)
    andy.add_to_deck(gs)

adapter.step(SelectBlind())


def show(label: str) -> None:
    cr = gs["current_round"]
    print(
        f"{label:<12} phase={gs['phase'].value:<14} blind={gs['blind'].name:<9} hand={len(gs['hand'])} "
        f"deck={len(gs['deck']):>2} hands_left={cr['hands_left']} discards_left={cr['discards_left']} "
        f"chips={gs['chips']}/{gs['blind'].chips} jokers={len(gs['jokers'])}"
    )


show("start")
while gs["phase"] == GamePhase.SELECTING_HAND and gs["hand"]:
    cr = gs["current_round"]
    k = min(5, len(gs["hand"]))
    if cr["discards_left"] > 0:
        adapter.step(Discard(card_indices=tuple(range(k))))
        show(f"discard {k}")
    else:
        adapter.step(PlayHand(card_indices=tuple(range(k))))
        show(f"play {k}")

if gs["jokers"]:
    print("legal now:", get_legal_actions(gs))
    adapter.step(SellCard(area="jokers", card_index=0))
    show("sell joker")

print()
print("engine get_legal_actions():", get_legal_actions(gs))
mask = get_action_mask(gs)
print("env get_action_mask(): any type legal =", bool(mask.type_mask.any()), "| card_mask size =", len(mask.card_mask))
print("adapter.done =", adapter.done, "| phase =", gs["phase"].value, "| hands_left =", gs["current_round"]["hands_left"])
