"""shop09 frozen Stone candidate and keep-set outputs (plan `notes/decisions/shop09_plan.md` section 2, Sol r3 finding 3:
"Freeze exact expected original-index outputs for mixed, all-Stone and oversized hands, including legal discard
cardinality").

Every literal below was derived by hand from the plan's rules before it was run (the derivation is in the comments and in
notes/decisions/rust_port/shop09/build/test_gaps_report.md), then confirmed on the Mac:
- plays (`structural_combos_v2`): v1's structural combos over the non-Stone cards, each kept unfilled and also filled
  with Stones in visible order up to five cards; one all-Stone candidate (up to five, visible order); sorted and
  deduplicated in original hand indices;
- keep priority (`keep_priority`): non-Stones by public nominal descending, visible order on ties; then Stones in
  visible order;
- keep sets (`keep_sets_v2`): grouping and draws over non-Stones only; when a keep candidate would discard more than
  five, the highest-priority remaining cards join the KEEP set until the discard has five;
- the discard menu's candidates are the complements of the keep sets (`public_view.compute_discard_menu_v2`).
Each hand is checked twice, with two different hidden Stone bases: the outputs must not change. The end-to-end test
installs the mixed hand in a live game and checks that the discard menu's nonzero slots are exactly the frozen discards.
Deals 909740-909749 (prefix S9H, non-panel)."""
from __future__ import annotations

import json

import numpy as np
import pytest

pytest.importorskip("jackdaw._core")

import shop09_support as S  # noqa: E402
from shop09_support import DISCARD, PLAY, SELECT, Fixture, area  # noqa: E402

import public_view as pv  # noqa: E402
from rust_view import adapt  # noqa: E402

NOMINAL = {11: 10, 12: 10, 13: 10, 14: 11}
VALUE = {11: "Jack", 12: "Queen", 13: "King", 14: "Ace"}
ST = "ST"       # a Stone in a hand spec


def _card(i: int, spec, stone_base=(14, "Spades")) -> dict:
    """A snapshot card dict. A Stone carries the hidden base `stone_base` (rank id, suit)."""
    rid, suit = stone_base if spec == ST else spec
    return {"sort_id": 100 + i, "center": "m_stone" if spec == ST else "c_base", "facing": "front",
            "base": {"id": rid, "suit": suit, "nominal": NOMINAL.get(rid, rid), "value": VALUE.get(rid, str(rid))},
            "ability": {}, "edition": None, "seal": None, "debuff": False}


def hand_of(spec: list, stone_base=(14, "Spades")) -> list:
    return [adapt(_card(i, s, stone_base)) for i, s in enumerate(spec)]


# Hidden Stone bases used for the invariance re-run: a high card that would pair, straighten or flush with the
# non-Stones if it leaked.
BASES = [(14, "Spades"), (13, "Clubs")]

# ------------------------------------------------------------------------------------------------ the frozen hands
# MIXED, 8 cards: K S, Stone, K H, 7 C, Stone, 8 C, 9 C, 10 C. Non-Stones 0 2 3 5 6 7; Stones 1 4.
#   v1 combos on the non-Stones (positions p0..p5 = 0 2 3 5 6 7): the K pair (0,2); High Card (0,) (first of the tied
#   10-nominal K S, K H, 10 C); top five by nominal, ties in visible order: K S, K H, 10 C, 9 C, 8 C = (0,2,5,6,7).
#   No straight (7 8 9 10 K) and no flush (four Clubs).
#   Filled: (0,)+(1,4) = (0,1,4); (0,2)+(1,4) = (0,1,2,4); (0,2,5,6,7) has no room. All-Stone: (1,4).
#   Keep priority: 0 2 7 (nominal 10, visible order), 6 (9), 5 (8), 3 (7), then Stones 1 4.
#   Keep sets, best (0,2): best (0,2); paired (0,2); straight draw 7 8 9 10 = (3,5,6,7) (windows 6-10 and 7-11); flush
#   draw Clubs = (3,5,6,7); top max(3, 8-5) = 3 -> (0,2,7). (0,2) would discard 6 > 5: pad with the highest-priority
#   card outside it, 7 -> (0,2,7). Result (0,2,7) discard 5, (3,5,6,7) discard 4.
#   Keep sets, best (0,1,2,4) (the Stone-filled pair): adds (0,1,2,4), discard 4.
MIXED = [(13, "Spades"), ST, (13, "Hearts"), (7, "Clubs"), ST, (8, "Clubs"), (9, "Clubs"), (10, "Clubs")]
MIXED_COMBOS = [(0,), (0, 1, 2, 4), (0, 1, 4), (0, 2), (0, 2, 5, 6, 7), (1, 4)]
MIXED_PRIORITY = [0, 2, 7, 6, 5, 3, 1, 4]
MIXED_KEEPS = {(0, 2): [(0, 2, 7), (3, 5, 6, 7)],
               (0, 1, 2, 4): [(0, 1, 2, 4), (0, 2, 7), (3, 5, 6, 7)]}
MIXED_DISCARDS = {(0, 2): [(1, 3, 4, 5, 6), (0, 1, 2, 4)],
                  (0, 1, 2, 4): [(3, 5, 6, 7), (1, 3, 4, 5, 6), (0, 1, 2, 4)]}

# ALL-STONE, 8 cards. No non-Stone: no v1 combos; the one all-Stone candidate (0..4). Priority: visible order.
#   Keep sets, best (0,1,2,3,4): best (discard 3); top 3 (0,1,2) (discard 5). With no best (): top 3 only.
ALL_STONE = [ST] * 8
ALL_STONE_COMBOS = [(0, 1, 2, 3, 4)]
ALL_STONE_PRIORITY = list(range(8))
ALL_STONE_KEEPS = {(0, 1, 2, 3, 4): [(0, 1, 2), (0, 1, 2, 3, 4)], (): [(0, 1, 2)]}
ALL_STONE_DISCARDS = {(0, 1, 2, 3, 4): [(3, 4, 5, 6, 7), (5, 6, 7)], (): [(3, 4, 5, 6, 7)]}

# OVERSIZED, 11 cards (hand size 8): Stone, A S, Stone, 5 H, Stone, A D, Stone, 3 C, Stone, Stone, Stone.
#   Non-Stones 1 3 5 7 (p0..p3 = A S, 5 H, A D, 3 C); Stones 0 2 4 6 8 9 10.
#   v1 combos on the non-Stones: the A pair (1,5); High Card (1,); top five = all four = (1,3,5,7). No straight
#   (A 3 5: the 1-5 window lacks 2 and 4), no flush.
#   Filled (Stones in visible order): (1,)+(0,2,4,6) = (0,1,2,4,6); (1,5)+(0,2,4) = (0,1,2,4,5); (1,3,5,7)+(0,) =
#   (0,1,3,5,7). All-Stone: the first five Stones (0,2,4,6,8).
#   Keep priority: 1 5 (nominal 11, visible order), 3 (5), 7 (3), then Stones 0 2 4 6 8 9 10.
#   Keep sets, best (1,5): best and paired (1,5); no 4-card straight or flush draw; top max(3, 11-5) = 6 ->
#   (1,5,3,7,0,2) = (0,1,2,3,5,7). (1,5) would discard 9: pad with 11-2-5 = 4 cards, highest priority first: the
#   non-Stones 3 7, then the Stones 0 2 in visible order -> (0,1,2,3,5,7). One keep set, discard 5.
#   Keep sets, best (0,1,2,4,5) (the Stone-filled pair): it would discard 6: pad with 1 card, the highest-priority
#   card outside it, 3 -> (0,1,2,3,4,5). With (0,1,2,3,5,7) from paired and top: two keep sets, each discard 5.
#   (Padding with the lowest-priority cards instead would give (0,1,2,4,5,10) and (1,5,6,8,9,10): the literals separate
#   the two readings Sol r3 finding 3 named.)
OVERSIZED = [ST, (14, "Spades"), ST, (5, "Hearts"), ST, (14, "Diamonds"), ST, (3, "Clubs"), ST, ST, ST]
OVERSIZED_COMBOS = [(0, 1, 2, 4, 5), (0, 1, 2, 4, 6), (0, 1, 3, 5, 7), (0, 2, 4, 6, 8), (1,), (1, 3, 5, 7), (1, 5)]
OVERSIZED_PRIORITY = [1, 5, 3, 7, 0, 2, 4, 6, 8, 9, 10]
OVERSIZED_KEEPS = {(1, 5): [(0, 1, 2, 3, 5, 7)],
                   (0, 1, 2, 4, 5): [(0, 1, 2, 3, 4, 5), (0, 1, 2, 3, 5, 7)]}
OVERSIZED_DISCARDS = {(1, 5): [(4, 6, 8, 9, 10)],
                      (0, 1, 2, 4, 5): [(6, 7, 8, 9, 10), (4, 6, 8, 9, 10)]}

CASES = {"mixed": (MIXED, MIXED_COMBOS, MIXED_PRIORITY, MIXED_KEEPS, MIXED_DISCARDS),
         "all_stone": (ALL_STONE, ALL_STONE_COMBOS, ALL_STONE_PRIORITY, ALL_STONE_KEEPS, ALL_STONE_DISCARDS),
         "oversized": (OVERSIZED, OVERSIZED_COMBOS, OVERSIZED_PRIORITY, OVERSIZED_KEEPS, OVERSIZED_DISCARDS)}


@pytest.mark.parametrize("base", BASES, ids=["stone_base_AS", "stone_base_KC"])
@pytest.mark.parametrize("case", list(CASES))
def test_frozen_candidates_keep_sets_and_discards(case, base):
    spec, combos, priority, keeps, discards = CASES[case]
    hand = hand_of(spec, base)
    n = len(hand)
    assert pv.structural_combos_v2(hand) == combos
    assert pv.keep_priority(hand) == priority
    for best, want in keeps.items():
        got = pv.keep_sets_v2(hand, best)
        assert got == want, (case, best, got)
        disc = [tuple(i for i in range(n) if i not in k) for k in got]
        assert disc == discards[best], (case, best, disc)
        assert all(1 <= len(x) <= 5 for x in disc)                 # legal discard cardinality


def test_stone_policy_is_v1_without_stones():
    """The same helpers on the mixed hand with its Stones replaced by plain cards equal v1's (the declared v1 path)."""
    from hand_combos import keep_sets, structural_combos
    spec = [(2, "Diamonds") if s == ST else s for s in MIXED]
    spec[4] = (4, "Hearts")
    hand = hand_of(spec)
    assert pv.structural_combos_v2(hand) == structural_combos(hand)
    for best in ((0, 2), (0, 2, 5, 6, 7)):
        assert pv.keep_sets_v2(hand, best) == keep_sets(hand, best)


# ------------------------------------------------------------------------------------------------ end to end
NEED_RANK = [s for s in MIXED if s != ST]


def _compose_mixed(d: dict) -> dict:
    """Rebuild the hand as MIXED from the live hand and deck (real cards, moved; Stones made from spare cards), the deck
    keeps the rest in its order; chips scored so far set to 0 so no play clears."""
    hand, deck = area(d, "hand"), area(d, "deck")
    pool = hand + deck
    used: set[int] = set()
    new_hand = []
    for s in MIXED:
        if s == ST:
            c = next(c for c in pool if id(c) not in used and (c["base"]["id"], c["base"]["suit"]) not in NEED_RANK)
        else:
            c = next(c for c in pool if id(c) not in used and (c["base"]["id"], c["base"]["suit"]) == s)
        used.add(id(c))
        new_hand.append(c)
    for c in new_hand:
        c["facing"] = "front"
    new_hand[1]["center"] = new_hand[4]["center"] = "m_stone"
    d["areas"]["hand"] = new_hand
    d["areas"]["deck"] = [c for c in pool if id(c) not in used]
    d["game"]["chips"] = 0
    return d


def _mixed_ok(r, _obs) -> bool:
    d = r.snap()
    pool = {(c["base"]["id"], c["base"]["suit"]) for c in area(d, "hand") + area(d, "deck")}
    return all(s in pool for s in NEED_RANK) and not r.game.jokers


def test_mixed_hand_discard_menu_slots_are_the_frozen_discards():
    """The mixed hand installed after a first play (the discard memo is set): the best play is the Stone-filled pair
    (0,1,2,4); the discard menu values exactly the frozen discards for that best play, on their Discard slots."""
    r = S.PyRoute("v2")
    prefix = [("step", SELECT), ("step", PLAY)]
    deal = S.find_deal(r, range(909740, 909750), prefix, _mixed_ok)
    S.run_prefix(r, Fixture("p", deal, prefix))
    obs = r.inject(json.dumps(_compose_mixed(r.snap())))
    assert [pv.is_stone(c) for c in r.game.hand] == [s == ST for s in MIXED]
    assert int(r.game.chips) == 0
    scored = r.hs._scored  # noqa: SLF001
    assert sorted(scored) == MIXED_COMBOS                    # the menu scores exactly the frozen candidates
    best = max(scored, key=lambda k: scored[k][0])
    assert best == (0, 1, 2, 4), scored
    need = int(r.game.blind.chips)
    assert scored[best][0] < need                            # no play clears: the discard menu runs
    table = r.table()
    on = sorted(tuple(table[i][2]) for i in np.flatnonzero(obs["menu_discard_ratio"]))
    assert all(table[i][0] == DISCARD for i in np.flatnonzero(obs["menu_discard_ratio"]))
    assert on == sorted(MIXED_DISCARDS[(0, 1, 2, 4)]), on
    assert set(np.flatnonzero(obs["menu_discard"])) <= set(np.flatnonzero(obs["menu_discard_ratio"]))


# ------------------------------------------------------------------------------------------------ the same literals, native
def _compose(d: dict, spec: list, reverse_spares: bool) -> dict:
    """The hand as `spec` from real cards of the live hand and deck; Stones made from spare cards (taken from the front or
    the back of the spares, so the two variants carry different hidden bases); the deck keeps the rest."""
    pool = area(d, "hand") + area(d, "deck")
    need = [s for s in spec if s != ST]
    spares = [c for c in pool if (c["base"]["id"], c["base"]["suit"]) not in need]
    if reverse_spares:
        spares = spares[::-1]
    used: set[int] = set()
    new_hand = []
    for s in spec:
        if s == ST:
            c = next(c for c in spares if id(c) not in used)
            c["center"] = "m_stone"
        else:
            c = next(c for c in pool if id(c) not in used and (c["base"]["id"], c["base"]["suit"]) == s)
        used.add(id(c))
        c["facing"] = "front"
        new_hand.append(c)
    d["areas"]["hand"] = new_hand
    d["areas"]["deck"] = [c for c in pool if id(c) not in used]
    return d


@pytest.mark.parametrize("reverse_spares", [False, True], ids=["spares_front", "spares_back"])
@pytest.mark.parametrize("case", list(CASES))
def test_frozen_literals_on_native(case, reverse_spares):
    """The native helpers (`_native._v2_pieces`: combos.rs structural_combos_v2, keep_sets_v2, keep_priority) give the
    same frozen literals on a real snapshot holding each hand, and so does the Python route on the same cards."""
    pytest.importorskip("balatro_native")
    from balatro_native import _native
    spec, combos, priority, keeps, _discards = CASES[case]
    r = S.PyRoute("v2")
    S.run_prefix(r, Fixture("p", 909741, [("step", SELECT)]))
    d = _compose(r.snap(), spec, reverse_spares)
    text = json.dumps(d)
    hand = [adapt(c) for c in area(d, "hand")]
    assert [pv.is_stone(c) for c in hand] == [s == ST for s in spec]
    assert pv.structural_combos_v2(hand) == combos and pv.keep_priority(hand) == priority
    for best, want in keeps.items():
        assert pv.keep_sets_v2(hand, best) == want
        out = _native._v2_pieces(text, list(best), 300, 2, 3)  # noqa: SLF001
        assert [tuple(c) for c in out[4]] == combos, (case, out[4])
        assert [tuple(k) for k in out[5]] == want, (case, best, out[5])
        assert [int(i) for i in out[6]] == priority, (case, out[6])
