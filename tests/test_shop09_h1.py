"""shop09 H1 per-leak invariance on the evaluation route (plan `notes/decisions/shop09_plan.md` section 4).

Each fixture is a pair of states A and B that differ only in information a player cannot see (shop09_support). On obs
v1 the pair must differ on the named keys (the red evidence: the fixture exercises the leak); on obs v2 every
observation key, the full action table and the mask must be bit-identical. With SHOP09_ARTIFACTS set, each result is
written there as JSON (the differing keys and indices) for the pre-registration.
"""
from __future__ import annotations

import copy
import functools
import json
import os
from pathlib import Path

import pytest

pytest.importorskip("jackdaw._core")

import shop09_support as S  # noqa: E402
from shop09_support import (DISCARD, OPEN, PLAY, SELECT, SELLJ, Fixture, area, donor_of, edition_present, is_face,  # noqa: E402
                            rebase, stone, swap_cards)

DEALS = range(909400, 909700)


@functools.lru_cache(maxsize=None)
def _route(version: str):
    return S.PyRoute(version)


def _find(prefix, pred, start=0) -> int:
    return S.find_deal(_route("v1"), DEALS[start:], prefix, pred)


def _hand_down(d):
    return [i for i, c in enumerate(area(d, "hand")) if c.get("facing") == "back"]


def _exchange_down_undrawn(d, need_face: bool = False, make_steel: bool = False):
    """Exchange the first face-down hand card with an undrawn card of another rank and suit and equal edition
    presence (The Mark: a face card); hand position facts (facing) stay. `make_steel`: the undrawn card is Steel."""
    h = area(d, "hand")[_hand_down(d)[0]]
    for c in area(d, "deck"):
        if (c["base"]["id"] != h["base"]["id"] and c["base"]["suit"] != h["base"]["suit"]
                and edition_present(c) == edition_present(h) and (not need_face or is_face(c)) and c["center"] == "c_base"):
            if make_steel:
                c["center"] = "m_steel"
            return h, c
    raise LookupError("no undrawn partner")


def _steel_a(d):
    _exchange_down_undrawn(d, make_steel=True)
    return d


def _steel_b(d):
    h, c = _exchange_down_undrawn(d, make_steel=True)
    swap_cards(h, c)
    return d


def _exch_b(need_face=False):
    def f(d):
        h, c = _exchange_down_undrawn(d, need_face=need_face)
        swap_cards(h, c)
        return d
    return f


def _discard_exch_b(d):
    x = area(d, "discard")[0]
    y = next(c for c in area(d, "deck") if c["base"]["id"] != x["base"]["id"] and c["base"]["suit"] != x["base"]["suit"]
             and edition_present(c) == edition_present(x))
    swap_cards(x, y)
    return d


def _discard_stone_partner(d):
    """Blast decision 1: the card dealt face down under The House and discarded (discard[0]) and an undrawn partner of
    another rank and suit, equal edition presence, plain center."""
    x = area(d, "discard")[0]
    y = next(c for c in area(d, "deck") if c["base"]["id"] != x["base"]["id"] and c["base"]["suit"] != x["base"]["suit"]
             and edition_present(c) == edition_present(x) and c["center"] == "c_base")
    return x, y


def _discarded_stone_a(d):
    """The face-down-dealt card that was discarded is a Stone; no Stone in hand or deck."""
    x, _y = _discard_stone_partner(d)
    stone(x)
    return d


def _discarded_stone_b(d):
    """The same Stone still undrawn: it changes places with the undrawn partner (each place keeps its facing)."""
    x, y = _discard_stone_partner(d)
    stone(x)
    swap_cards(x, y)
    return d


def _stones(where, idx):
    def a(d):
        cards = area(d, where)
        for i in (range(len(cards)) if idx == "all" else idx):
            stone(cards[i])
        return d

    def b(d):
        d = a(d)
        cards = area(d, where)
        for i in (range(len(cards)) if idx == "all" else idx):
            rebase(cards[i], donor_of(d, cards[i]))
        return d
    return a, b


def _deck_half_stone_a(d):
    for i, c in enumerate(area(d, "deck")):
        if i % 2 == 0:
            stone(c)
    return d


def _deck_half_stone_b(d):
    d = _deck_half_stone_a(d)
    deck = area(d, "deck")
    plain = [c for c in deck if c["center"] != "m_stone"]
    for i, c in enumerate(deck):
        if i % 2 == 0:
            rebase(c, next(p for p in plain if p["base"]["id"] != c["base"]["id"]))
    return d


def _twin_a(d):
    h = area(d, "hand")
    for k in ("base", "front", "center", "edition", "seal", "ability", "debuff"):
        h[1][k] = copy.deepcopy(h[0][k])
    h[0]["base"]["times_played"], h[1]["base"]["times_played"] = 3, 0
    return d


def _twin_b(d):
    d = _twin_a(d)
    h = area(d, "hand")
    h[0], h[1] = h[1], h[0]
    return d


def _pillar_a(d):
    deck = area(d, "deck")
    for k in ("base", "front", "center", "edition", "seal"):
        deck[1][k] = copy.deepcopy(deck[0][k])
    deck[0]["ability"]["played_this_ante"] = True
    deck[0]["debuff"] = True
    return d


def _pillar_b(d):
    d = _pillar_a(d)
    area(d, "deck").reverse()
    return d


def _enhanced_a(d):
    for i, c in enumerate(area(d, "deck")[:12]):
        c["center"] = ("m_bonus", "m_mult", "c_base")[i % 3]
        if i % 4 == 0:
            c["seal"] = "Red"
    return d


def _enhanced_b(d):
    d = _enhanced_a(d)
    area(d, "deck").reverse()
    return d


def _reverse_deck(d):
    area(d, "deck").reverse()
    return d


def _perm_jokers(d):
    j = area(d, "jokers")
    j[0], j[1] = j[1], j[0]
    return d


def _single(e):
    return e[2] is not None and len(e[2]) == 1


def _discard_on(_r, obs):
    return obs is not None and bool(obs["menu_discard"].any())


def _down_between(lo, hi):
    def p(r, _obs):
        n = sum(c.face_down for c in r.game.hand)
        return lo <= n <= hi
    return p


def _sell_first_joker(r):
    return r.step_type(SELLJ, lambda e: e[1] == 0)[0]


@functools.lru_cache(maxsize=None)
def fixtures() -> dict[str, Fixture]:
    play1 = [("step", SELECT), ("step", PLAY)]
    fx: list[Fixture] = []
    d_l1 = _find(play1, _discard_on)
    fx.append(Fixture("L1_pile_order", d_l1, play1, edit_b=_reverse_deck, expect_v1=("menu_discard",)))
    fx.append(Fixture("L1_pile_order_enhanced", d_l1, play1, _enhanced_a, _enhanced_b, expect_v1=("menu_discard",)))
    acorn = [("boss", "bl_final_acorn"), ("add", "j_blueprint"), ("add", "j_joker"), ("add", "j_cavendish"), ("step", SELECT)]
    fx.append(Fixture("L2_acorn_order", DEALS[0], acorn, edit_b=_perm_jokers, expect_v1=("menu",)))
    wheel = [("boss", "bl_wheel"), ("step", SELECT)]
    d_w = _find(wheel, _down_between(1, 7))
    fx.append(Fixture("L3_wheel_exchange", d_w, wheel, edit_b=_exch_b(), expect_v1=("hand_summary",)))
    mark = [("boss", "bl_mark"), ("step", SELECT)]
    d_m = _find(mark, _down_between(1, 7))
    fx.append(Fixture("L3_mark_exchange", d_m, mark, edit_b=_exch_b(need_face=True), expect_v1=("hand_summary",)))
    wheel_steel = [("boss", "bl_wheel"), ("add", "j_steel_joker"), ("step", SELECT)]
    fx.append(Fixture("L7_wheel_steel_tally", d_w, wheel_steel, _steel_a, _steel_b, expect_v1=("menu",),
                      note="L7: the honest board drops face-down hand cards; Steel Joker's full-deck tally reads them"))
    house_disc = [("boss", "bl_house"), ("step", SELECT), ("step", DISCARD, _single)]
    fx.append(Fixture("L4_house_discard_exchange", DEALS[1], house_disc, edit_b=_discard_exch_b, expect_v1=("global",)))
    house_luch = [("boss", "bl_house"), ("add", "j_luchador"), ("step", SELECT), ("step", DISCARD, _single),
                  ("call", _sell_first_joker)]
    fx.append(Fixture("L4_house_discard_after_luchador", DEALS[2], house_luch, edit_b=_discard_exch_b,
                      expect_v1=("global",)))
    sel = [("step", SELECT)]
    for name, (a, b), exp in (("L5_stone_hand_single", _stones("hand", [0]), ("hand_card",)),
                              ("L5_stone_hand_several", _stones("hand", [0, 2, 5]), ("hand_card",)),
                              ("L5_stone_hand_all", _stones("hand", "all"), ("hand_card",)),
                              ("L5_stone_deck", _stones("deck", [0, 3, 7]), ("hand_summary",))):
        fx.append(Fixture(name, DEALS[3], sel, a, b, expect_v1=exp))
    a, b = _stones("discard", [0])
    fx.append(Fixture("L5_stone_discard", DEALS[3], play1, a, b, expect_v1=("global",)))
    a, b = _stones("hand", [0])
    fx.append(Fixture("L5_stone_vampire", DEALS[4], [("add", "j_vampire"), ("step", SELECT)], a, b,
                      expect_v1=("hand_card",)))
    fx.append(Fixture("L5_stone_midas_pareidolia_hand", DEALS[5], [("add", "j_midas_mask"), ("add", "j_pareidolia"),
                                                                   ("step", SELECT)], a, b, expect_v1=("hand_card",)))
    midas_play = [("add", "j_midas_mask"), ("add", "j_pareidolia")] + play1
    d_mp = _find(midas_play, _discard_on, start=6)
    fx.append(Fixture("L5_stone_midas_pareidolia_discard_trial", d_mp, midas_play, _deck_half_stone_a,
                      _deck_half_stone_b, expect_v1=("hand_summary",)))
    fx.append(Fixture("L6_twin_play_counters", DEALS[7], sel, _twin_a, _twin_b, expect_v1=("hand_card",)))
    pillar = [("boss", "bl_pillar")] + play1
    d_p = _find(pillar, _discard_on, start=8)
    fx.append(Fixture("Pillar_debuff_key_pile_order", d_p, pillar, _pillar_a, _pillar_b, expect_v1=("menu_discard",)))
    house_vamp = [("boss", "bl_house"), ("add", "j_vampire"), ("step", SELECT), ("step", DISCARD, _single)]
    fx.append(Fixture("L5_stone_discarded_face_down_vampire", 909700, house_vamp, _discarded_stone_a, _discarded_stone_b,
                      expect_v1=("global", "hand_summary"),
                      note="blast decision 1: Stone suppression reads every owned card (deck, hand, discard, play)"))
    return {f.name: f for f in fx}


NAMES = ["L1_pile_order", "L1_pile_order_enhanced", "L2_acorn_order", "L3_wheel_exchange", "L3_mark_exchange",
         "L7_wheel_steel_tally", "L4_house_discard_exchange", "L4_house_discard_after_luchador",
         "L5_stone_hand_single", "L5_stone_hand_several", "L5_stone_hand_all", "L5_stone_deck", "L5_stone_discard",
         "L5_stone_vampire", "L5_stone_midas_pareidolia_hand", "L5_stone_midas_pareidolia_discard_trial",
         "L6_twin_play_counters", "Pillar_debuff_key_pile_order", "L5_stone_discarded_face_down_vampire"]


def _artifact(name: str, version: str, fx: Fixture, d: dict) -> None:
    out = os.environ.get("SHOP09_ARTIFACTS")
    if out:
        p = Path(out) / "h1"
        p.mkdir(parents=True, exist_ok=True)
        (p / f"{name}.{version}.json").write_text(json.dumps({"fixture": name, "deal": fx.deal, "version": version,
                                                              "diff": d, "note": fx.note}, indent=1))


@pytest.mark.parametrize("name", NAMES)
def test_v1_pair_differs(name):
    """Red evidence: on obs v1 the pair differs on every key the fixture names (the leak is exercised)."""
    from test_shop09_native import FIXED_IN_130, JACKDAW_130
    fx = fixtures()[name]
    expect = [k for k in fx.expect_v1 if not (JACKDAW_130 and (name, k) in FIXED_IN_130)]
    if not expect:
        pytest.skip("jackdaw >= 1.3.0: v1 leak fixed upstream")
    d = S.diff(*S.pair(_route("v1"), fx))
    _artifact(name, "v1", fx, d)
    missing = [k for k in expect if k not in d]
    assert not missing, f"{name}: v1 pair does not differ on {missing}; diff {d}"


@pytest.mark.parametrize("name", NAMES)
def test_v2_pair_identical(name):
    """H1: on obs v2 every key, the table and the mask are bit-identical."""
    fx = fixtures()[name]
    d = S.diff(*S.pair(_route("v2"), fx))
    _artifact(name, "v2", fx, d)
    assert d == {}, f"{name}: v2 pair differs: {d}"


_ = OPEN
