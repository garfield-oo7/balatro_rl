"""Round 32 rules (scripts/round32_rules.py; round32_plan.md v4 sections 3.3, 4, 6.5 and 7) on hand-made decision rows
and public states. No game; the world-conversion test reads the Round 29 archive when it is present."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import round32_capture as rc  # noqa: E402
import round32_rules as R  # noqa: E402

NAMES = {11: "Jack", 12: "Queen", 13: "King", 14: "Ace"}
_sid = iter(range(1000, 100000))


def card(rank: int, suit: str = "Spades", center: str = "c_base", seal=None, edition=None) -> dict:
    return {"base": {"id": rank, "suit": suit, "value": NAMES.get(rank, str(rank))}, "center": center,
            "seal": seal, "edition": edition, "sort_id": next(_sid)}


def brief(c: dict) -> dict:
    return {"sort_id": c["sort_id"], "key": c["center"], "set": "Default", "rank": c["base"]["value"],
            "suit": c["base"]["suit"], "seal": c.get("seal"), "edition": c.get("edition"), "cost": 1}


def hands(**played) -> dict:
    out = {h: {"level": 1, "played": 0} for h in R.HAND_ORDER}
    for k, v in played.items():
        name = k.replace("_", " ")
        out[name] = {"level": v[1], "played": v[0]} if isinstance(v, tuple) else {"level": 1, "played": v}
    return out


def state(deck=(), hand=(), hs=None) -> dict:
    return {"hands": hs or hands(Pair=5), "areas/deck": list(deck), "areas/hand": list(hand), "areas/discard": []}


def offer(area: str, slot: int, key: str, set_: str, cost: int) -> dict:
    return {"area": area, "slot": slot, "key": key, "set": set_, "cost": cost, "sort_id": next(_sid)}


def bits(n: int, on=None) -> str:
    return "".join("1" if (on is None or i in on) else "0" for i in range(n))


def row(**kw) -> dict:
    base = {"row": 0, "kind": "a", "phase": "shop", "visit": 1, "step": 10, "order": 0, "ante": 5, "blinds_beaten": 12,
            "dollars": 30, "interest_now": 0, "consumables_held": 0, "consumable_slots": 2, "jokers_held": 5, "joker_slots": 5,
            "reroll_cost": 5, "free_rerolls": 0, "shelf": [], "pack": None, "table": [], "wrapper_mask": None,
            "net_mask": None, "resolved": {"type": 6, "rule": "", "entity_sid": None, "card_sids": None},
            "targeting": {"type_mask": bits(23), "entity_masks": {str(t): bits(8) for t in (8, 9, 11, 12, 13, 14)},
                          "card_mask": "", "min_select": 1, "max_select": 5, "forced_card": None,
                          "consumables": [], "pack_cards": []}}
    base.update(kw)
    return base


# ------------------------------------------------------------------------------------------------ shared terms
def test_t_star_ties_by_level_then_engine_order():
    assert R.t_star({"hands": hands(Pair=5, Flush=3)}) == "Pair"
    assert R.t_star({"hands": hands(Pair=(4, 1), Flush=(4, 2))}) == "Flush"
    assert R.t_star({"hands": hands(Pair=4, Flush=4)}) == "Flush"          # Flush precedes Pair in the enum
    assert R.HAND_ORDER[0] == "Flush Five" and R.HAND_ORDER[-1] == "High Card"


def test_preferred_rank_and_suit_skip_stone_and_break_ties():
    deck = [card(13, "Hearts"), card(13, "Clubs"), card(12, "Hearts"), card(12, "Diamonds"), card(9, "Spades", "m_stone"),
            card(9, "Spades", "m_stone"), card(9, "Spades", "m_stone")]
    assert R.preferred(state(deck)) == (13, "Hearts")                     # K over Q (tie to the higher); 9s are Stone
    assert R.preferred(state([card(5, "Clubs"), card(6, "Spades")])) == (6, "Spades")
    assert R.preferred(state([card(5, "Clubs", "m_stone")])) == (None, None)


def test_straight_window_highest_coverage_then_higher_close():
    assert R.straight_window(state([card(r) for r in (14, 2, 3, 4, 5, 9)])) == (14, 2, 3, 4, 5)
    assert R.straight_window(state([card(r) for r in (2, 3, 9, 10)])) == (9, 10, 11, 12, 13)   # cov 2 ties: higher close


def test_fits_each_hand_family():
    deck = [card(13, "Hearts"), card(13, "Hearts"), card(5, "Clubs"), card(6, "Clubs"), card(7, "Clubs")]
    for t, c, want in (("Pair", card(13, "Spades"), True), ("Pair", card(5, "Hearts"), False),
                       ("Flush", card(2, "Clubs"), True), ("Flush", card(2, "Hearts"), False),
                       ("Straight", card(7, "Hearts"), True), ("Straight", card(13, "Hearts"), False),
                       ("Straight Flush", card(13, "Clubs"), True), ("Flush House", card(13, "Spades"), True),
                       ("High Card", card(13, "Spades"), True), ("High Card", card(7, "Spades"), False)):
        st = state(deck, hs=hands(**{t.replace(" ", "_"): 9}))
        assert R.fits(c, st) is want, (t, c["base"])
    assert not R.fits(card(13, "Hearts", "m_stone"), state(deck))


# ------------------------------------------------------------------------------------------------ U_T
def pack_row(hand_cards, key: str, lo: int, hi: int, mask=None, forced=None, needs=True) -> dict:
    tg = row()["targeting"]
    tg.update(card_mask=bits(len(hand_cards), mask), forced_card=forced,
              pack_cards=[{"i": 0, "sort_id": 1, "key": key, "min": lo, "max": hi, "needs": needs}])
    return row(phase="pack_opening", targeting=tg, pack={"kind": "Arcana", "contents": [
        {"sort_id": 1, "key": key, "set": "Tarot", "rank": None, "suit": None}],
        "dealt_hand": [brief(c) for c in hand_cards]})


def ctx_k(rank=13, suit="Hearts") -> dict:
    return {"t_star": "Pair", "rank": rank, "suit": suit, "window": None}


def test_resolver_enhancer_strength_hanged_death():
    h = [card(13), card(7), card(13), card(2), card(12)]
    assert R.resolve("c_magician", pack_row(h, "c_magician", 1, 2), "pack_cards", 0, ctx_k()) == R.Tuple_("tuple", (0, 2))
    assert R.resolve("c_lovers", pack_row(h, "c_lovers", 1, 1), "pack_cards", 0, ctx_k()) == R.Tuple_("tuple", (0,))
    assert R.resolve("c_magician", pack_row(h, "c_magician", 1, 2, mask={1, 3}), "pack_cards", 0, ctx_k()).status \
        == "unavailable"                                                   # no legal tuple holds a King
    assert R.resolve("c_strength", pack_row(h, "c_strength", 1, 2), "pack_cards", 0, ctx_k()) == \
        R.Tuple_("tuple", (0, 4))                                          # count ties go to the smaller position tuple
    assert R.resolve("c_hanged_man", pack_row(h, "c_hanged_man", 1, 2), "pack_cards", 0, ctx_k()) == \
        R.Tuple_("tuple", (1, 3))                                          # the two lowest non-Kings
    d = [card(3), card(13), card(5), card(13)]
    assert R.resolve("c_death", pack_row(d, "c_death", 2, 2), "pack_cards", 0, ctx_k()) == R.Tuple_("tuple", (0, 3))
    assert R.resolve("c_death", pack_row([card(13), card(3)], "c_death", 2, 2), "pack_cards", 0, ctx_k()).status \
        == "unavailable"                                                   # the King is not the rightmost card


def test_resolver_suits_spectrals_forced_and_unknowns():
    h = [card(2, "Hearts"), card(3, "Clubs"), card(4, "Spades"), card(5, "Diamonds")]
    assert R.resolve("c_sun", pack_row(h, "c_sun", 1, 3), "pack_cards", 0, ctx_k()) == R.Tuple_("tuple", (1, 2, 3))
    assert R.resolve("c_star", pack_row(h, "c_star", 1, 3), "pack_cards", 0, ctx_k()).status == "unavailable"
    a = [card(13, edition={"type": "foil"}), card(13), card(4)]
    assert R.resolve("c_aura", pack_row(a, "c_aura", 0, 0, needs=False), "pack_cards", 0, ctx_k()) == \
        R.Tuple_("tuple", (1,))                                            # the engine reports Aura untargeted
    assert R.resolve("c_talisman", pack_row(a, "c_talisman", 1, 1, mask={2}), "pack_cards", 0, ctx_k()) == \
        R.Tuple_("tuple", (2,))
    assert R.resolve("c_black_hole", pack_row(a, "c_black_hole", 0, 0, needs=False), "pack_cards", 0, ctx_k()) == \
        R.Tuple_("untargeted")
    assert R.resolve("c_magician", pack_row(a, "c_magician", 1, 2, forced=2), "pack_cards", 0, ctx_k()) == \
        R.Tuple_("tuple", (0, 2))                                          # every tuple holds the forced card
    broken = pack_row(a, "c_magician", 1, 2)
    broken["targeting"]["pack_cards"] = [{"i": 0, "error": "no info"}]
    assert R.resolve("c_magician", broken, "pack_cards", 0, ctx_k()).status == "unknown"
    assert R.resolve("c_magician", pack_row(a, "c_magician", 1, 2), "pack_cards", 0, ctx_k(rank=None)).status \
        == "unavailable"


# ------------------------------------------------------------------------------------------------ triggers
def shop_state():
    return state([card(13, "Hearts"), card(13, "Hearts"), card(4, "Clubs")], hs=hands(Pair=9))


def test_purchase_triggers():
    st = shop_state()
    pl = offer("shop_jokers", 0, "c_mercury", "Planet", 3)
    r = row(shelf=[offer("shop_jokers", 1, "j_joker", "Joker", 4), pl])
    pl["slot"] = 1
    r["shelf"][0]["slot"] = 0
    ev = R.evaluate("K1", r, st)
    assert ev.status == "select" and ev.offer == pl["sort_id"] and ev.action == (8, 1, None) and ev.legal
    assert R.evaluate("K1", row(**{**r, "consumables_held": 2}), st).status == "no"      # no free slot
    assert R.evaluate("K1", row(**{**r, "dollars": 2}), st).status == "no"                # unaffordable
    packs = [offer("shop_booster", 0, "p_arcana_normal_1", "Booster", 4),
             offer("shop_booster", 1, "p_celestial_mega_1", "Booster", 8)]
    rp = row(shelf=packs)
    assert R.evaluate("K2", rp, st).offer == packs[1]["sort_id"] and R.evaluate("K5", rp, st).offer == packs[0]["sort_id"]
    assert R.evaluate("K7", rp, st).status == "no"
    v = [offer("shop_vouchers", 0, "v_grabber", "Voucher", 10)]
    assert R.evaluate("K11", row(shelf=v, dollars=35), st).status == "select"
    assert R.evaluate("K11", row(shelf=v, dollars=34), st).status == "no"                 # cost <= cash - 25
    assert R.evaluate("K11", row(shelf=[offer("shop_vouchers", 0, "v_hieroglyph", "Voucher", 10)], dollars=99),
                      st).status == "no"
    t = [offer("shop_jokers", 0, "c_fool", "Tarot", 3), offer("shop_jokers", 1, "c_death", "Tarot", 3)]
    assert R.evaluate("K4", row(shelf=t), st).offer == t[1]["sort_id"]
    j = [offer("shop_jokers", 0, "c_mars", "Planet", 3), offer("shop_jokers", 1, "j_joker", "Joker", 9),
         offer("shop_jokers", 2, "j_egg", "Joker", 4)]
    assert R.evaluate("K13", row(shelf=j, jokers_held=4, dollars=5), st).offer == j[2]["sort_id"]
    assert R.evaluate("K13", row(shelf=j, jokers_held=5), st).status == "no"
    illegal = row(shelf=j, jokers_held=4, dollars=50)
    illegal["targeting"]["entity_masks"]["8"] = "10100000"
    assert R.evaluate("K13", illegal, st).offer == j[2]["sort_id"]                        # the first legal joker


def test_k12_threshold():
    sh = [offer("shop_jokers", 0, "j_joker", "Joker", 6)]
    buy = {"type": 8, "rule": "", "entity_sid": sh[0]["sort_id"], "card_sids": None}
    assert R.evaluate("K12", row(shelf=sh, dollars=28, resolved=buy), {}).status == "select"
    assert R.evaluate("K12", row(shelf=sh, dollars=31, resolved=buy), {}).status == "no"
    assert R.evaluate("K12", row(shelf=sh, dollars=24, resolved=buy), {}).status == "no"
    rr = {"type": 5, "rule": "", "entity_sid": None, "card_sids": None}
    assert R.evaluate("K12", row(dollars=27, resolved=rr), {}).status == "select"
    assert R.evaluate("K12", row(dollars=27, free_rerolls=1, resolved=rr), {}).status == "no"
    assert R.evaluate("K12", row(dollars=27, resolved={**rr, "rule": "RR"}), {}).status == "no"   # RR78's, not the network's


def test_opened_pack_triggers():
    st = shop_state()
    contents = [{"sort_id": 51, "key": "c_venus", "set": "Planet"}, {"sort_id": 52, "key": "c_mercury", "set": "Planet"}]
    r = row(phase="pack_opening", pack={"kind": "Celestial", "contents": contents, "dealt_hand": []})
    ev = R.evaluate("K3", r, st)
    assert ev.status == "select" and ev.offer == 52 and ev.action == (14, 1, None)
    assert R.evaluate("K6", r, st).status == "no"
    std = [{"sort_id": 61, "key": "c_base", "set": "Default", "rank": "King", "suit": "Hearts", "seal": None,
            "edition": None},
           {"sort_id": 62, "key": "m_bonus", "set": "Enhanced", "rank": "4", "suit": "Clubs", "seal": None,
            "edition": None},
           {"sort_id": 63, "key": "c_base", "set": "Default", "rank": "King", "suit": "Clubs", "seal": "Red",
            "edition": None}]
    rs = row(phase="pack_opening", pack={"kind": "Standard", "contents": std, "dealt_hand": []})
    assert R.evaluate("K8", rs, st).offer == 63                       # the first special card that fits T* (Kings)
    h = [card(13), card(3)]
    ra = pack_row(h, "c_magician", 1, 2)
    assert R.evaluate("K6", ra, st).action == (14, 0, [0])
    rsp = pack_row(h, "c_familiar", 0, 0, needs=False)
    rsp["pack"]["kind"] = "Spectral"
    rsp["pack"]["contents"][0]["set"] = "Spectral"
    assert R.evaluate("K10", rsp, st).status == "select"


# ------------------------------------------------------------------------------------------------ the walk
def game(rows, offers, end_cell="A6_Boss", won="0", copy_=1, deal=980001):
    st = shop_state()
    return {"copy": copy_, "deal": deal, "records": {"decisions": rows, "offers": offers},
            "states": {r["row"]: st for r in rows}, "label": {"end_cell": end_cell, "won": won}}


def k1_rows(n: int, pl: dict, start_blind: int = 12) -> list[dict]:
    return [row(row=i, step=10 + i, blinds_beaten=start_blind, ante=start_blind // 3 + 1, shelf=[pl]) for i in range(n)]


def test_walk_purchase_last_legal_selection_and_fate():
    pl = offer("shop_jokers", 0, "c_mercury", "Planet", 3)
    rows = k1_rows(3, pl)
    rows[2]["targeting"] = {**rows[2]["targeting"], "entity_masks": {**rows[2]["targeting"]["entity_masks"],
                                                                       "8": "00000000"}}
    w = R.walk("K1", "mid", game(rows, [{"sort_id": pl["sort_id"], "fate": "left_at_exit"}]))
    assert w.certain == [1] and w.possible == []                       # the last point where buying was legal
    w = R.walk("K1", "mid", game(rows, [{"sort_id": pl["sort_id"], "fate": "bought"}]))
    assert w.certain == [] and w.possible == []
    w = R.walk("K1", "mid", game(rows, [{"sort_id": pl["sort_id"], "fate": "unknown"}]))
    assert w.certain == [] and 1 in w.possible
    assert R.walk("K1", "late", game(rows, [{"sort_id": pl["sort_id"], "fate": "left_at_exit"}])).certain == []


def test_walk_unknown_state_supersedes():
    pl = offer("shop_jokers", 0, "c_mercury", "Planet", 3)
    rows = k1_rows(3, pl)
    g = game(rows, [{"sort_id": pl["sort_id"], "fate": "left_at_exit"}])
    del g["states"][2]                                                 # a blocked record after the last selection
    w = R.walk("K1", "mid", g)
    assert w.certain == [] and set(w.possible) >= {1, 2}
    rows[1]["blinds_beaten"] = 99                                      # the next blind cannot be established
    w = R.walk("K1", "mid", game(rows, [{"sort_id": pl["sort_id"], "fate": "left_at_exit"}]))
    assert w.certain == [2] and w.possible == []     # B6: a certain later legal selection settles the offer's point
    rows[2]["blinds_beaten"] = 99
    w = R.walk("K1", "mid", game(rows, [{"sort_id": pl["sort_id"], "fate": "left_at_exit"}]))
    assert w.certain == [2]                          # the archived A6 Boss loss bounds rows 1-2 inside the mid window
    w = R.walk("K1", "mid", game(rows, [{"sort_id": pl["sort_id"], "fate": "left_at_exit"}], end_cell="A8_Boss"))
    assert w.certain == [] and w.possible == [0, 1, 2] and w.exists   # it exists; every feasible last selection kept


def test_walk_pack_rule_compares_pick_or_skip_only():
    contents = [{"sort_id": 51, "key": "c_venus", "set": "Planet"}, {"sort_id": 52, "key": "c_mercury", "set": "Planet"}]
    mk = lambda i, res: row(row=i, phase="pack_opening", pack={"kind": "Celestial", "contents": contents,  # noqa: E731
                                                               "dealt_hand": []}, resolved=res)
    same = mk(0, {"type": 14, "rule": "", "entity_sid": 52, "card_sids": None})
    other = mk(1, {"type": 14, "rule": "", "entity_sid": 51, "card_sids": None})
    skip = mk(2, {"type": 7, "rule": "", "entity_sid": None, "card_sids": None})
    sell = mk(3, {"type": 9, "rule": "", "entity_sid": 7, "card_sids": None})
    w = R.walk("K3", "mid", game([same, other, skip, sell], []))
    assert w.certain == [1, 2]


def test_k13_needs_a_free_slot_exit_and_no_baseline_joker_buy():
    j = offer("shop_jokers", 0, "j_egg", "Joker", 4)
    a = row(row=0, jokers_held=4, shelf=[j], resolved={"type": 5, "rule": "", "entity_sid": None, "card_sids": None})
    c = row(row=1, kind="c", jokers_held=4, shelf=[j])
    w = R.walk("K13", "mid", game([a, c], [{"sort_id": j["sort_id"], "fate": "left_at_exit"}]))
    assert w.certain == [1]
    c_full = row(row=1, kind="c", jokers_held=5, shelf=[j])
    assert R.walk("K13", "mid", game([a, c_full], [{"sort_id": j["sort_id"], "fate": "left_at_exit"}])).certain == []
    buys = row(row=0, jokers_held=4, shelf=[j, offer("shop_jokers", 1, "j_joker", "Joker", 4)],
               resolved={"type": 8, "rule": "", "entity_sid": None, "card_sids": None})
    buys["resolved"]["entity_sid"] = buys["shelf"][1]["sort_id"]
    w = R.walk("K13", "mid", game([buys, c], [{"sort_id": j["sort_id"], "fate": "left_at_exit"}]))
    assert w.certain == [1]                                            # the buying point is not a qualifying point


# ------------------------------------------------------------------------------------------------ Phase 1 numbers
def test_conversion_table_on_synthetic_outcomes():
    outs = [(24, 1)] * 2 + [(23, 0)] * 2 + [(10, 0)] * 6
    t = R.conversion_table(outs)
    assert t["A8_Boss"]["conversion"] == 1.0 and t["A8_Boss"]["losses"] == 2
    assert t["A8_Boss"]["ceiling"] == pytest.approx(100 * 2 / 10)
    assert t["A4_Big"]["losses"] == 6 and t["A4_Big"]["conversion"] == pytest.approx(0.5 * 2 / 4)


def test_conversion_table_reproduces_phase0_d2_from_the_archive():
    import round30_check as r30
    if not (r30.ARCHIVE.exists() and r30.PAIRS_CSV.exists()):
        pytest.skip("needs the Round 29 archive")
    t = R.conversion_table(R.world_outcomes())
    assert sum(c["ceiling"] for c in t.values()) == pytest.approx(12.490, abs=5e-4)
    assert t["A8_Boss"]["ceiling"] == pytest.approx(7.867, abs=5e-4)
    assert t["A7_Boss"]["conversion"] == pytest.approx(0.137, abs=5e-4) and t["A7_Boss"]["losses"] == 323
    assert t["A5_Boss"]["ceiling"] == pytest.approx(0.442, abs=5e-4)


def test_exposure_bounds_appearance_status_and_w1():
    conv = R.conversion_table([(24, 1)] * 10 + [(23, 0)] * 10 + [(16, 0)] * 10)   # A6 Big losses, A8 Boss losses
    pl = offer("shop_jokers", 0, "c_mercury", "Planet", 3)
    games, weights = [], {}
    for k, deal in enumerate(range(980000, 980012)):
        for copy_ in (1, 2, 3):
            p = dict(pl, sort_id=pl["sort_id"] + 1000 * k + copy_)
            rows = k1_rows(2, p, start_blind=15)                        # Ante 6 Small decisions: mid window
            games.append(game(rows, [{"sort_id": p["sort_id"], "fate": "left_at_exit"}], end_cell="A6_Big",
                              copy_=copy_, deal=deal))
            weights[(copy_, deal)] = 2.0
    r = R.exposure("K1", "mid", games, weights, conv)
    n = 36 * 2.0
    want = 100 * n / 3000 * conv["A6_Big"]["conversion"]
    assert r["emax_horizon"]["lower"] == pytest.approx(want) == r["emax_horizon"]["upper"]
    assert r["copies"]["lower"] == [1, 2, 3] and r["deals"]["lower"] == 12
    st = R.status(r)
    assert st["status"] == ("phase1_pass" if want >= R.FLOOR else "unresolved")
    win = game(k1_rows(1, pl, start_blind=15), [{"sort_id": pl["sort_id"], "fate": "left_at_exit"}],
               end_cell="A8_Boss", won="1", deal=980099)
    r2 = R.exposure("K1", "mid", [win], {(1, 980099): 1.0}, conv)
    assert r2["winners"]["certain"] == [[1, 980099]] and r2["w1"]["lower"] == pytest.approx(100 / 3000)
    missing = R.exposure("K1", "mid", [], {(1, 5): 2.0}, conv, missing={(1, 5): {"end_cell": "A6_Big", "won": "0"}})
    assert missing["emax_all"]["lower"] == 0 and missing["emax_all"]["upper"] > 0


def test_status_rules():
    base = {"window": "mid", "copies": {"lower": [1, 2, 3], "upper": [1, 2, 3]}, "deals": {"lower": 12, "upper": 12},
            "emax_horizon": {"lower": 0.5, "upper": 0.6}, "emax_all": {"lower": 1.0, "upper": 1.0},
            "w1": {"lower": 0.0, "upper": 0.0}}
    assert R.status(base) == {"status": "phase1_pass", "gate": True, "roster": True, "reason": ""}
    excluded = R.status({**base, "w1": {"lower": 0.3, "upper": 0.3}})       # B6: unresolved with the 6.5 reason
    assert excluded == {"status": "unresolved", "gate": True, "roster": False,
                        "reason": "winner risk (outside the horizon)"}
    assert R.status({**base, "w1": {"lower": 0.0, "upper": 0.3}})["reason"] == "incomplete coverage (W_1)"
    assert R.status({**base, "emax_all": {"lower": 0.1, "upper": 0.2}})["status"] == "failed"
    assert R.status({**base, "emax_horizon": {"lower": 0.1, "upper": 0.6}})["reason"] == "incomplete coverage"
    assert R.status({**base, "emax_horizon": {"lower": 0.1, "upper": 0.2}})["reason"] == "unvalidated horizon"
    assert R.status({**base, "window": "early"}) == {"status": "unresolved", "gate": None, "roster": None,
                                                     "reason": "unvalidated horizon"}
    assert R.status({**base, "deals": {"lower": 9, "upper": 9}})["status"] == "unresolved"


def test_horizon_and_cells():
    assert R.horizon(12) == (12, 17) and R.horizon(20) == (20, 23) and R.horizon(23) == (23, 23)
    assert R.cell_index("A8_Boss") == 23 and R.cell_name(16) == "A6_Big"


# ------------------------------------------------------------------------------------------------ mask classes
def test_mask_classes_from_reads():
    r = row(table=[[5, None, None], [15, 0, None], [8, 0, None], [6, None, None]], base_mask="1111",
            wrapper_mask="1011", net_mask="1010")
    r["targeting"]["type_mask"] = "".join("0" if t == 12 else "1" for t in range(23))
    r["targeting"]["entity_masks"].update({"22": "11000000", "15": "10000000"})   # B7: no entity mask is unknown
    assert R.mask_class(r, 12, 0) == "engine_illegal"
    assert R.mask_class(r, 22, 1) == "legal_absent"
    assert R.mask_class(r, 15, 0) == "wrapper_masked"
    assert R.mask_class(r, 6) == "wrapper_masked"                      # B7: base on, network off (plan 3.3), not a rule
    assert R.mask_class(r, 5) == "available"
    r["targeting"]["entity_masks"]["8"] = "0" * 8
    assert R.mask_class(r, 8, 0) == "engine_illegal"
    assert R.mask_class(row(targeting={}), 5) == "unknown"


# ------------------------------------------------------------------------------------------------ engine fixture
@pytest.fixture(scope="module")
def engine_rows():
    """A real Ante 5 shop (tests/test_shop06_af.base_shop) with a held Magician, a Planet and an Arcana pack on the
    shelf: one
    row at the shop, then one at the opened pack, both built by the capture's own row code from engine reads."""
    import copy

    import rust_shop_state as rs3
    import test_rs_support as S
    import test_shop06_af as t6
    from balatro_wrappers import RunWrapper, make_base_env
    g = S.game_from_snap(copy.deepcopy(t6.base_shop(ante=5)))
    g.debug_add("c_magician")
    g.debug_add("p_arcana_normal_1")
    g.debug_add("c_mercury")
    snap = g.to_dict()
    snap["areas"]["shop_jokers"].append(snap["areas"]["consumables"].pop())     # a Planet on the shelf (BuyAndUse)
    rw = RunWrapper(make_base_env())
    env = t6.Install(rw, snap, S)
    env.reset(seed=797001)
    cap = rc.Capture(1, 797001)
    out = []
    for step in (0, 1):
        d = rs3.snapshot_of(rw.cache).d
        mask = env.action_masks()
        cap._row("a", rw, step, str(d["phase"]), 1, d, rw.action_table, mask, mask, None)  # noqa: SLF001
        out.append((cap.rows[-1], [(int(a.action_type), a.entity_target, a.card_target) for a in rw.action_table]))
        if step == 0:
            env.step(next(i for i, a in enumerate(rw.action_table) if int(a.action_type) == rc.OPEN
                          and a.entity_target == 1))
    doc = cap.finish()
    states = [rc.record_state(doc["public"], None, i)[0] for i in range(2)]
    return out, states


def test_mask_classes_on_a_fixture_shop(engine_rows):
    (r, table), _ = engine_rows[0]
    assert r["phase"] == "shop" and r["targeting"]["consumables"][0]["needs"]
    assert not any(t == rc.USE for t, _, _ in table)                   # the held Magician: no shop-phase table entry
    assert R.mask_class(r, rc.USE, 0, cards=(0,)) == "engine_illegal"  # type 11 is off in the shop's type mask
    assert R.mask_class(r, rc.REDEEM, 0) == "available"
    assert R.mask_class(r, rc.SWAP_R, 0) == "wrapper_masked"
    assert R.mask_class(r, rc.SWAP_L, 0) == "engine_illegal"           # the leftmost joker cannot move left
    assert R.mask_class(r, rc.BUY_AND_USE, 0) == "engine_illegal"     # a joker cannot be bought and used
    assert r["shelf"][2]["key"] == "c_mercury" and not any(t == rc.BUY_AND_USE for t, _, _ in table)
    assert R.mask_class(r, rc.BUY_AND_USE, 2) == "legal_absent"       # legal by the engine mask, not in the table
    assert R.mask_class(r, rc.BUY, 2) == "available"
    assert R.mask_class(r, rc.NEXT_ROUND) == "available"
    broke = {**r, "dollars": 0, "targeting": {**r["targeting"], "entity_masks": {
        **r["targeting"]["entity_masks"], str(rc.REDEEM): "0"}}}
    assert R.mask_class(broke, rc.REDEEM, 0) == "engine_illegal"


def test_legal_tuples_match_the_engine_table_at_an_arcana_pack(engine_rows):
    _, (r, table) = engine_rows[0]
    st = engine_rows[1][1]
    assert r["phase"] == "pack_opening" and r["pack"]["kind"] == "Arcana"
    for area, t in (("pack_cards", rc.PICK), ("consumables", rc.USE)):
        for info in r["targeting"][area]:
            want = R.legal_tuples(r, area, info["i"])
            got = sorted({tuple(c) for tt, e, c in table if tt == t and e == info["i"] and c is not None})
            if info["needs"]:
                assert got and set(got) == set(want), (area, info["key"])
            else:
                assert want == [()]
    ctx = R.context(st)
    assert [c["rank"] + c["suit"][0] for c in r["pack"]["dealt_hand"]] == \
        ["AceD", "QueenH", "JackH", "JackD", "10D", "7S", "5S", "2C"]
    assert ctx == {"t_star": "Two Pair", "rank": 14, "suit": "Spades", "window": (10, 11, 12, 13, 14)}
    strength = next(x for x in r["targeting"]["pack_cards"] if x["key"] == "c_strength")
    assert R.resolve("c_strength", r, "pack_cards", strength["i"], ctx) == R.Tuple_("unavailable")   # no King to raise
    held = R.resolve("c_magician", r, "consumables", 0, ctx)
    assert held == R.Tuple_("tuple", (0,)) and (rc.USE, 0, held.cards) in table          # the Ace, the only one
    assert [c["key"] for c in r["pack"]["contents"]] == ["c_strength", "c_temperance", "c_fool"]
    assert R.evaluate("K6", r, st).status == "no"        # Strength unavailable; Temperance and Fool are not in L_T


@pytest.mark.parametrize("key", [*R.L_T, *R.L_S])
def test_legal_tuples_match_the_engine_table_for_every_listed_consumable(key):
    """Each L_T and L_S card held at an opened Arcana pack: the resolver's legal tuples are exactly the table's card
    tuples for that consumable (Aura included: the engine reports it untargeted and the table expands it)."""
    import copy

    import rust_shop_state as rs3
    import test_rs_support as S
    import test_shop06_af as t6
    from balatro_wrappers import RunWrapper, make_base_env
    g = S.game_from_snap(copy.deepcopy(t6.base_shop(ante=5)))
    g.debug_add("p_arcana_normal_1")
    g.debug_add(key)
    rw = RunWrapper(make_base_env())
    env = t6.Install(rw, g.to_dict(), S)
    env.reset(seed=797001)
    env.step(next(i for i, a in enumerate(rw.action_table) if int(a.action_type) == rc.OPEN and a.entity_target == 1))
    cap = rc.Capture(1, 797001)
    d = rs3.snapshot_of(rw.cache).d
    mask = env.action_masks()
    cap._row("a", rw, 1, str(d["phase"]), 1, d, rw.action_table, mask, mask, None)  # noqa: SLF001
    r = cap.rows[-1]
    assert r["phase"] == "pack_opening" and r["targeting"]["consumables"][0]["key"] == key
    got = {tuple(a.card_target) if a.card_target is not None else () for a in rw.action_table
           if int(a.action_type) == rc.USE and a.entity_target == 0}
    assert got and got == set(R.legal_tuples(r, "consumables", 0))


# ------------------------------------------------------------------------------------------------ fix B: A1 v2, Death
def test_a1_suit_tarot_ranked_base_suit_cards_only():
    """Amendment A1 v2 item 1: only ranked (non-Stone) cards whose base suit is not the preferred suit; the most
    cards; ties by the smallest position tuple. A Wild Card counts as its base suit only."""
    h = [card(9, "Clubs", "m_stone"), card(5, "Spades"), card(9, "Hearts"), card(13, "Diamonds")]
    assert R.resolve("c_sun", pack_row(h, "c_sun", 1, 3), "pack_cards", 0, ctx_k()) == R.Tuple_("tuple", (1, 3))
    w = [card(4, "Hearts", "m_wild"), card(6, "Spades", "m_wild"), card(8, "Hearts")]
    assert R.resolve("c_sun", pack_row(w, "c_sun", 1, 3), "pack_cards", 0, ctx_k()) == R.Tuple_("tuple", (1,))
    only_stone = [card(9, "Clubs", "m_stone"), card(2, "Hearts")]
    assert R.resolve("c_sun", pack_row(only_stone, "c_sun", 1, 3), "pack_cards", 0, ctx_k()).status == "unavailable"


def test_a1_hanged_man_ranked_cards_most_then_lowest_base_ranks():
    """Amendment A1 v2 item 2: ranked (non-Stone) cards outside the preferred rank; the most cards; then the sorted
    base ranks (Ace high) smallest element by element; then the smallest position tuple."""
    h = [card(9, "Clubs", "m_stone"), card(7, "Hearts"), card(3, "Clubs"), card(7, "Spades")]
    assert R.resolve("c_hanged_man", pack_row(h, "c_hanged_man", 1, 2), "pack_cards", 0, ctx_k(rank=7)) == \
        R.Tuple_("tuple", (2,))                                           # never the Stone Card
    a = [card(14, "Clubs"), card(3, "Spades"), card(2, "Hearts"), card(13, "Hearts"), card(3, "Clubs")]
    assert R.resolve("c_hanged_man", pack_row(a, "c_hanged_man", 1, 2), "pack_cards", 0, ctx_k(rank=9)) == \
        R.Tuple_("tuple", (1, 2))                                         # [2, 3] beats [2, 14]; (1, 2) before (2, 4)


def test_death_allows_a_receiver_of_the_preferred_rank():
    """Review point 5: the rightmost selected card is the engine donor; the lowest-rank eligible receiver, with no ban
    on a receiver of the same rank (jackdaw v0.2.3 consumables/hand.rs:24-35)."""
    assert R.resolve("c_death", pack_row([card(13), card(13)], "c_death", 2, 2), "pack_cards", 0, ctx_k()) == \
        R.Tuple_("tuple", (0, 1))
    assert R.resolve("c_death", pack_row([card(13), card(13), card(4)], "c_death", 2, 2, mask={0, 1}), "pack_cards",
                     0, ctx_k()) == R.Tuple_("tuple", (0, 1))
    d = [card(3), card(13), card(5), card(13)]
    assert R.resolve("c_death", pack_row(d, "c_death", 2, 2), "pack_cards", 0, ctx_k()) == R.Tuple_("tuple", (0, 3))


# ------------------------------------------------------------------------------------------------ fix B: B7 mask facts
def test_mask_facts_are_separate_and_the_network_is_not_a_rule():
    """Review r1 B7: legality, table presence, the base, wrapper and network layers and the scripted decision are
    separate facts; a network-masked action is wrapper-masked (plan 3.3), not rule-excluded; at an RR78 or
    post-scripted point (fix A's `masks`, network "not_applicable", and `scripted_exclusions`) the alternatives are
    rule-excluded with RR78's next step and R's ineligible classes in the facts. A kind b row as eabbfa947 captured
    it (no wrapper layer) stays unknown."""
    r = row(table=[[5, None, None], [15, 0, None], [8, 0, None], [6, None, None]], base_mask="1111",
            wrapper_mask="1011", net_mask="1010")
    f = R.action_facts(r, 6)
    assert (f["engine_legal"], f["table_index"], f["base"], f["wrapper"], f["network"], f["scripted"]) == \
        (True, 3, True, True, False, None)
    assert R.mask_class(r, 6) == "wrapper_masked"
    se = {"rule": "RR78", "firing": "1:1:9:40", "k": 1, "outcome": "no_offer", "next": "stop:floor",
          "inel": {"inel_class": 2, "inel_reserve": 1}}
    b = row(kind="b", table=[[5, None, None], [8, 0, None], [6, None, None]],
            masks={"base": "111", "wrapper": "101", "network": "not_applicable"}, scripted_exclusions=se,
            resolved={"index": 2, "type": 6, "rule": "RR", "entity_sid": None, "card_sids": None})
    fb = R.action_facts(b, rc.REROLL)
    assert fb["network"] == "n/a" and fb["scripted"]["next"] == "stop:floor" and fb["scripted"]["stop"] == "floor"
    assert fb["scripted"]["inel"] == {"inel_class": 2, "inel_reserve": 1}
    assert R.mask_class(b, rc.REROLL) == "rule_excluded" and R.mask_class(b, rc.NEXT_ROUND) == "scripted"
    c = row(kind="c", table=[[5, None, None], [6, None, None]],
            masks={"base": "11", "wrapper": "11", "network": "not_applicable"},
            resolved={"index": 1, "type": 6, "rule": "", "entity_sid": None, "card_sids": None})
    assert R.mask_class(c, rc.REROLL) == "rule_excluded" and R.mask_class(c, rc.NEXT_ROUND) == "scripted"
    assert R.action_facts(c, rc.REROLL)["scripted"] == {"point": "post_scripted_exit", "next": "NextRound"}
    firing = {"key": "1:1:9:40", "stop": "floor", "evals": [
        {"k": 0, "next": "reroll", "outcome": "no_pass", "eval": {"inel_class": 2}},
        {"k": 1, "next": "stop:floor", "outcome": "no_offer", "eval": {"inel_class": 0}}]}
    old_b = row(kind="b", table=[[5, None, None], [6, None, None]], base_mask="11", wrapper_mask=None, net_mask=None,
                rr_firing="1:1:9:40", rr_k=1, rr_next="stop:floor")
    fo = R.action_facts(old_b, rc.REROLL, firings={"1:1:9:40": firing})
    assert fo["scripted"]["next"] == "stop:floor" and fo["network"] == "n/a" and fo["wrapper"] == "n/a"  # A2 item 2
    assert R.mask_class(old_b, rc.REROLL, firings={"1:1:9:40": firing}) == "rule_excluded"
    no_base = row(table=[[5, None, None]], wrapper_mask="1", net_mask="1")
    assert R.mask_class(no_base, rc.REROLL) == "unknown"


@pytest.fixture(scope="module")
def magician_pick():
    """A real opened Arcana pack (the base_shop fixture) whose first card is The Magician: the capture's row, the
    environment and the table, at the pack decision."""
    import copy

    import rust_shop_state as rs3
    import test_rs_support as S
    import test_shop06_af as t6
    from balatro_wrappers import RunWrapper, make_base_env
    g = S.game_from_snap(copy.deepcopy(t6.base_shop(ante=5)))
    g.debug_add("p_arcana_normal_1")
    rw = RunWrapper(make_base_env())
    env = t6.Install(rw, g.to_dict(), S)
    env.reset(seed=797001)
    env.step(next(i for i, a in enumerate(rw.action_table) if int(a.action_type) == rc.OPEN and a.entity_target == 1))
    rw.cache.game.debug_add("c_magician")
    snap = rw.cache.game.to_dict()
    snap["areas"]["pack_cards"][0] = snap["areas"]["consumables"].pop()       # The Magician as pack card 0
    rw = RunWrapper(make_base_env())
    env = t6.Install(rw, snap, S)
    env.reset(seed=797001)
    cap = rc.Capture(1, 797001)
    d = rs3.snapshot_of(rw.cache).d
    mask = env.action_masks()
    cap._row("a", rw, 1, str(d["phase"]), 1, d, rw.action_table, mask, mask, None)  # noqa: SLF001
    doc = cap.finish()
    return cap.rows[-1], rc.record_state(doc["public"], None, 0)[0], env, rw


def test_pack_pick_facts_on_the_engine(magician_pick):
    """Review r1 B7 and open point 14: an actual PickPackCard with targets. The resolver's tuple is legal, in the
    table and available, the engine accepts it and applies it to the cards it names; a tuple over the card's maximum
    is engine-illegal and the engine refuses it; with the target facts unresolved, a tuple the table holds is unknown,
    not available."""
    import jackdaw.engine.actions as A
    r, st, env, rw = magician_pick
    assert r["phase"] == "pack_opening" and r["pack"]["contents"][0]["key"] == "c_magician"
    ctx = R.context(st)
    assert ctx["rank"] == 14 and r["pack"]["dealt_hand"][0]["rank"] == "Ace"
    u = R.resolve("c_magician", r, "pack_cards", 0, ctx)
    assert u == R.Tuple_("tuple", (0,))
    ev = R.evaluate("K6", r, st, ctx)
    assert ev.status == "select" and ev.action == (rc.PICK, 0, [0]) and ev.legal is True
    f = R.action_facts(r, rc.PICK, 0, (0,))
    assert (f["tuple"], f["engine_legal"], f["base"], f["network"]) == ("legal", True, True, True)
    assert R.mask_class(r, rc.PICK, 0, (0,)) == "available"
    game = rw.cache.game
    assert game.check(A.PickPackCard(0, (0,))) is None
    assert R.action_facts(r, rc.PICK, 0, (0, 1, 2))["tuple"] == "illegal"
    assert R.mask_class(r, rc.PICK, 0, (0, 1, 2)) == "engine_illegal"
    assert game.check(A.PickPackCard(0, (0, 1, 2))) is not None
    ace = r["pack"]["dealt_hand"][0]["sort_id"]
    i = next(i for i, a in enumerate(rw.action_table) if int(a.action_type) == rc.PICK and a.entity_target == 0
             and a.card_target is not None and tuple(a.card_target) == (0,))
    env.step(i)
    after = {int(c["sort_id"]): c for c in game.to_dict()["areas"]["deck"] + game.to_dict()["areas"]["hand"]}
    assert after[ace]["center"] == "m_lucky"                            # The Magician applied to the Ace it named
    broken = {**r, "targeting": {**r["targeting"], "pack_cards": [{"i": 0, "error": "no info"},
                                                                  *r["targeting"]["pack_cards"][1:]]}}
    fb = R.action_facts(broken, rc.PICK, 0, (0,))
    assert fb["table_index"] is not None and fb["tuple"] == "unknown"
    assert R.mask_class(broken, rc.PICK, 0, (0,)) == "unknown"         # in the table, still unresolved


# ------------------------------------------------------------------------------------------------ fix B: B6 anchors
def conv_all() -> dict:
    return R.conversion_table([(24, 1)] * 10 + [(c, 0) for c in range(24) for _ in range(5)])


def test_unknown_next_blind_is_bounded_by_the_terminal_cell_not_dropped():
    """Review r1 B6 (the probe): a lost late-window game whose decision has no established next blind is a possible
    first anchor anywhere from the window's start to its archived terminal cell, so its A8 Boss loss counts in the
    upper bound."""
    r = row(row=0, blinds_beaten=None, ante=7, shelf=[offer("shop_booster", 0, "p_celestial_normal_1", "Booster", 4)])
    g = {"copy": 1, "deal": 1, "label": {"won": "0", "end_cell": "A8_Boss"},
         "records": {"decisions": [r], "offers": []}, "states": {}}
    st = R.exposure("K2", "late", [g], {(1, 1): 1}, conv_all())
    assert st["emax_horizon"]["lower"] == 0 and st["emax_horizon"]["upper"] > 0
    assert st["emax_all"]["upper"] > 0 and st["unknown_weight"]["horizon"]["bounds_differ"] == 1
    early = {"copy": 1, "deal": 2, "label": {"won": "0", "end_cell": "A2_Big"},
             "records": {"decisions": [dict(r, row=0)], "offers": []}, "states": {}}
    assert R.walk("K2", "late", early).anchors == set()               # it never reached the late window


def test_empty_or_withheld_input_never_fails():
    """Review r1 B6: an empty combined input, an incomplete census or a zero-length prefix withholds the gate."""
    for c in R.phase1_table([], {}, conv_all()):                       # the probe's empty input
        assert {w["status"] for w in c["windows"]} == {"unresolved"}
    for acc in (R.Acceptance({}, {}, True, 0), R.Acceptance({}, {(1, 5): (1.0, {"won": "0", "end_cell": "A2_Big"})},
                                                            False, None)):
        for c in R.phase1_table([], acc, conv_all()):
            for w in c["windows"]:
                assert w["status"] == "unresolved" and w["reason"].startswith("incomplete coverage"), (acc, w)


def test_first_anchors_are_a_set_not_an_interval():
    """Review r1 B6: a possible anchor at A4 Small and a certain one at A6 Boss reach A4 Small-A5 Boss and A6 Boss-A7
    Boss; an A6 Big loss lies in neither horizon, so no admissible first anchor reaches it."""
    a = offer("shop_jokers", 0, "c_mercury", "Planet", 3)
    b = offer("shop_jokers", 1, "c_mercury", "Planet", 3)
    r0 = row(row=0, step=10, blinds_beaten=9, ante=4, shelf=[a])
    r1 = row(row=1, step=20, blinds_beaten=17, ante=6, shelf=[b])
    g = game([r0, r1], [{"sort_id": a["sort_id"], "fate": "unknown"}, {"sort_id": b["sort_id"], "fate": "left_at_exit"}],
             end_cell="A6_Big")
    st = R.exposure("K1", "mid", [g], {(1, 980001): 1}, conv_all())
    assert st["emax_horizon"]["upper"] == 0 and st["emax_all"]["upper"] > 0 and st["emax_all"]["lower"] == 0
    w = R.walk("K1", "mid", g)
    assert w.exists and w.anchors == {9, 17} and w.first is None


def test_alternatives_for_one_offer_are_not_recurrence_and_duplicates_coalesce():
    """Review r1 B6: rows that could each be one offer's last selection are one point; a kind c exit repeating its kind
    a proposal (same state, same resolved action) is one logical decision."""
    pl = offer("shop_jokers", 0, "c_mercury", "Planet", 3)
    rows = k1_rows(3, pl)
    for r in rows[1:]:
        r["targeting"] = {**r["targeting"], "entity_masks": {k: v for k, v in r["targeting"]["entity_masks"].items()
                                                             if k != "8"}}            # legality unknown
    g = game(rows, [{"sort_id": pl["sort_id"], "fate": "left_at_exit"}])
    st = R.exposure("K1", "mid", [g], {(1, 980001): 1}, conv_all())
    assert st["recurrence"] == {"certain": 0, "possible_upper_bound": 0}
    w = R.walk("K1", "mid", g)
    assert [c.rows for c in w.candidates] == [(0, 1, 2)] and w.exists
    res = {"type": 6, "rule": "", "entity_sid": None, "card_sids": None}
    a = row(row=0, kind="a", step=30, public_sha256="s", resolved=res, shelf=[pl])
    c = row(row=1, kind="c", step=30, public_sha256="s", resolved=res, shelf=[pl])
    assert [r["row"] for r in R.coalesce([c, a])] == [0]
    w = R.walk("K1", "mid", game([a, c], [{"sort_id": pl["sort_id"], "fate": "left_at_exit"}]))
    assert w.certain == [0] and w.keys[0] == [30, 0, "a"]


def test_an_unresolved_row_can_select_any_untaken_offer_on_its_shelf():
    """Review r1 B6: offers tracked by fate. A row without its public state may select any offer of the rule's area
    not taken later; an offer later bought cannot be its point."""
    x, y = offer("shop_jokers", 0, "c_mercury", "Planet", 3), offer("shop_jokers", 1, "c_venus", "Planet", 3)
    rows = [row(row=0, shelf=[x, y])]
    g = game(rows, [{"sort_id": x["sort_id"], "fate": "bought"}, {"sort_id": y["sort_id"], "fate": "left_at_exit"}])
    del g["states"][0]
    w = R.walk("K1", "mid", g)
    assert [(c.offer, c.certain) for c in w.candidates] == [(y["sort_id"], False)]


def test_blocked_games_keep_their_weight_and_publish_the_anchor_keys():
    """Review r1 B6 and 3.1/5(c): a blocked census game keeps its design weight in the upper bounds (never zero
    exposure) and the row reports the blocked and unknown weight, per-copy and per-cell counts and each game's
    first-anchor key."""
    pl = offer("shop_jokers", 0, "c_mercury", "Planet", 3)
    g = game(k1_rows(2, pl, start_blind=15), [{"sort_id": pl["sort_id"], "fate": "left_at_exit"}], end_cell="A6_Big")
    blocked = {(2, 7): (1.0, {"won": "0", "end_cell": "A6_Big", "a8_boss_arrival": "1"})}
    acc = R.Acceptance({(1, 980001): 2.0}, blocked, True, 1)
    t = {c["rule"]: c for c in R.phase1_table([g], acc, conv_all())}["K1"]
    mid = t["windows"][0]
    assert mid["blocked_weight"] == 1.0 and mid["copies"] == {"lower": [1], "upper": [1, 2]}
    assert mid["per_copy"] == {1: {"games": 1, "lower": 1, "upper": 1}, 2: {"games": 1, "lower": 0, "upper": 1}}
    assert mid["cells"] == {"A6_Big": {"lower": 2.0, "upper": 3.0}}
    f = 100 / 3000 * conv_all()["A6_Big"]["conversion"]
    assert mid["emax_horizon"] == {"lower": pytest.approx(2 * f), "upper": pytest.approx(3 * f)}
    first = next(x for x in mid["games"] if not x["blocked"])
    assert first["first"] == [11, 0, "a"] and first["exists"] and first["anchors"] == [15]


def test_rule_acceptance_takes_the_shortest_prefix_of_the_rule_fields():
    """Review r1 B6, migrated to per-game coverage (fix D): the checked census and prefix wired into each rule's own
    coverage fields; a field the rule does not read never shortens its prefix."""
    lab = lambda arr, rank: {"a8_boss_arrival": arr, "in_500": "1", "hash_rank": str(rank)}  # noqa: E731
    labels = {(1, 1): lab("1", 1), (2, 2): lab("0", 2), (3, 3): lab("0", 3)}
    cov = {k: dict(ALL_PASS) for k in labels}
    cov[(3, 3)]["packs"] = False
    assert R.rule_acceptance("K1", cov, labels).weights == {(1, 1): 1.0, (2, 2): 1000 / 3, (3, 3): 1000 / 3}
    k3 = R.rule_acceptance("K3", cov, labels)
    assert k3.weights == {(1, 1): 1.0, (2, 2): 500.0} and k3.k == 2 and not k3.withheld()
    cov[(1, 1)]["offer_ids"] = False
    k12 = R.rule_acceptance("K12", cov, labels)
    assert k12.withheld() == "census incomplete" and k12.blocked == {(1, 1): (1.0, labels[(1, 1)])}


# ------------------------------------------------------------------------------------------------ fix B: B8 readouts
def rgame(copy_, deal, label, rows, executed=(), cashouts=(), firings=(), pairs=(), offers=()):
    return {"copy": copy_, "deal": deal, "label": label, "states": {r["row"]: shop_state() for r in rows},
            "records": {"decisions": rows, "offers": list(offers), "shelves": [], "executed": list(executed),
                        "cashouts": list(cashouts), "rr_firings": list(firings), "r_pairs": list(pairs)}}


def test_readouts_scopes_groups_and_executed_reroll_spending():
    """Review r1 B8: the 1,500-game sample as rates per sample game and the census as exact counts, by copy, ante
    and named-cell comparison group; reroll spending once per executed reroll step (an exit proposal and the kind b
    row before RR78's next step are two rows, one reroll); accrued interest counted, "unavailable" never summed; RR78
    stops, R's ineligible classes and the per-exit best pair."""
    rr = {"index": 0, "type": 5, "rule": "RR", "entity_sid": None, "card_sids": None}
    a = row(row=0, step=10, ante=6, blinds_beaten=15, dollars=40, reroll_cost=5, interest_next_cashout=5,
            resolved=rr, proposal={"type": 6}, rr_firing="1:1:6:10")
    b = row(row=1, kind="b", step=10, order=1, ante=6, blinds_beaten=15, dollars=40, reroll_cost=5,
            interest_next_cashout="unavailable", resolved=rr, rr_firing="1:1:6:10", rr_k=1)
    firing = {"key": "1:1:6:10", "stop": "floor", "spend": 5, "evals": [
        {"k": 0, "next": "reroll", "outcome": "no_pass", "decision_row": 0,
         "eval": {"pairs_legal": 3, "passing": 0, "best_passes": 0, "inel_class": 2, "inel_stone": 0}}]}
    pairs = [{"firing": "1:1:6:10", "k": 0, "sell_key": "j_a", "buy_key": "j_b", "cost": 4, "r": 0.1, "lb": -1,
              "mean_new": 1.0, "passes": False, "status": "fail"},
             {"firing": "1:1:6:10", "k": 0, "sell_key": "j_c", "buy_key": "j_d", "cost": 5, "r": 0.3, "lb": -2,
              "mean_new": 2.0, "passes": False, "status": "fail"}]       # fix D: R ranks by mean score (B8)
    lost = {"won": "0", "end_cell": "A6_Big", "in_500": "1", "a8_boss_arrival": "0"}
    g1 = rgame(1, 1, lost, [a, b], executed=[{"step": 10, "type": 5, "rule": "RR"}],
               cashouts=[{"step": 4, "interest": 3}], firings=[firing], pairs=pairs)
    win = {"won": "1", "end_cell": "A8_Boss", "in_500": "0", "a8_boss_arrival": "1"}
    g2 = rgame(2, 2, win, [row(row=0, step=3, ante=8, blinds_beaten=21, dollars=30, interest_next_cashout=4)])
    out = R.readouts([g1, g2])
    assert (out["all"]["games"], out["sample"]["games"], out["census"]["games"]) == (2, 1, 1)
    s6 = out["sample"]["groups"]["all"]["by_ante"]["6"]
    assert s6["reroll:rr78:n"]["total"] == 1 and s6["reroll:rr78:spend"]["total"] == 5      # one executed reroll
    assert s6["rr78:stop:floor"]["total"] == 1 and s6["r:inel_class"]["total"] == 2
    assert s6["cash:a:interest_next_cashout"]["total"] == 5 and s6["cash:b:interest_next_cashout_unavailable"]["total"] == 1
    assert out["sample"]["groups"]["all"]["by_ante"]["6"]["interest_accrued:dollars"]["total"] == 3
    assert set(out["sample"]["groups"]) == {"all", "copy:1", "lost:A6_Big", "cleared:A5_Big", "cleared:A5_Boss"}
    cen = out["census"]["groups"]
    assert cen["won"]["games"] == cen["cleared:A8_Boss"]["games"] == cen["cleared:A7_Boss"]["games"] == 1
    assert cen["all"]["by_ante"]["8"]["cash:a:dollars"] == {"total": 30.0, "per_game": 30.0}
    ex = out["sample"]["r_exits"]
    assert len(ex) == 1 and ex[0]["best_pair"]["buy_key"] == "j_d" and ex[0]["pairs_legal"] == 3 and ex[0]["reconciled"]


def test_phase1_estimates_ratio_sensitivity_bootstrap_and_k11_share():
    """Review r1 B8: E_max at the design weights, the 2.0236 ratio sensitivity (2,659 / 1,314 at the full prefix),
    the deal-cluster bootstrap (2,000 draws, seed 32, reproducible), K11's voucher-list share as a readout (never a
    rule), and a withheld gate reported, not estimated."""
    labels = {(1, d): {"a8_boss_arrival": "1" if d < 341 else "0"} for d in range(341 + 1314)}
    acc = R.Acceptance({k: 1.0 if d < 341 else 2.0 for k in labels for d in [k[1]]}, {}, True, 500, labels)
    w = R.ratio_weights(acc)
    assert w[(1, 0)] == 1.0 and w[(1, 400)] == pytest.approx(2659 / 1314) == pytest.approx(2.0236, abs=1e-4)
    conv = conv_all()
    v = offer("shop_vouchers", 0, "v_grabber", "Voucher", 5)
    games = []
    for d in range(12):
        for c in (1, 2, 3):
            vv = dict(v, sort_id=v["sort_id"] + 10 * d + c)
            rows = [row(row=0, step=10, blinds_beaten=15, ante=6, dollars=40, shelf=[vv])]
            games.append(game(rows, [{"sort_id": vv["sort_id"], "fate": "left_at_exit"}], end_cell="A6_Big",
                              copy_=c, deal=d))
    labs = {(g["copy"], g["deal"]): {"a8_boss_arrival": "0", "in_500": "1"} for g in games}
    acc = R.Acceptance({k: 2.0 for k in labs}, {}, True, 12)
    e1 = R.phase1_estimates(games, acc, conv, labs)
    e2 = R.phase1_estimates(games, acc, conv, labs)
    k11 = e1["K11"]["mid"]["emax_horizon"]["lower"]
    assert k11["estimate"] == pytest.approx(36 * 2 * 100 / 3000 * conv["A6_Big"]["conversion"])
    assert k11["interval"] == [pytest.approx(k11["estimate"])] * 2 and e1 == e2       # identical deals: no spread
    assert e1["draws"] == 2000 and e1["seed"] == 32
    sh = e1["k11_list_share"]["mid"]["emax_horizon"]                  # fix D: A2 item 6 share, not K11 / K11_any
    assert sh["lower"] == sh["upper"] == pytest.approx(1.0)
    assert R.K11_ANY not in R.RULES and len(R.RULES) == 13
    held = R.phase1_estimates([], R.Acceptance({}, {}, False, None), conv, {})
    assert held["K1"] == {"withheld": "census incomplete"} and held["k11_list_share"] == {}


def test_scopes_follow_the_accepted_prefix_and_census():
    """Advisor check on B8: under a capped prefix the sample is the accepted prefix deals' games only (every copy),
    the census the accepted arrivals; what each scope left out is reported. Without an acceptance the scopes say they
    follow the labels unchecked."""
    lab = lambda arr, rank: {"won": "0", "end_cell": "A6_Big", "in_500": "1", "a8_boss_arrival": arr,  # noqa: E731
                             "hash_rank": str(rank)}
    labels = {(1, 1): lab("0", 1), (2, 1): lab("1", 1), (1, 2): lab("0", 2), (2, 2): lab("1", 2)}
    games = [rgame(c, d, labels[(c, d)], [row(row=0, ante=6, blinds_beaten=15)]) for c, d in labels]
    cov = {k: dict(ALL_PASS) for k in labels}
    cov[(1, 2)]["shelves"] = False                         # fix D: per-game coverage (deal 2 ends the prefix)
    acc = R.rule_acceptance("readouts", cov, labels)
    assert acc.prefix_deals == (1,) and acc.weights == {(1, 1): 1000.0, (2, 1): 1.0, (2, 2): 1.0}
    out = R.readouts(games, acc)
    assert (out["sample"]["games"], out["sample"]["excluded"], out["sample"]["deals"]) == (2, 0, 1)
    assert (out["census"]["games"], out["census"]["excluded"]) == (2, 0) and out["all"]["games"] == 4
    assert R.readouts(games)["sample"] == {**R.readouts(games)["sample"], "checked": False, "games": 4}


def test_plain_weights_are_unchecked_and_census_deals_stay_fixed():
    """Advisor check on B6/B8: weights no coverage check produced withhold every gate (never `failed` from one
    unchecked game); the bootstrap resamples only the prefix deals, so a census-only design has no spread."""
    pl = offer("shop_jokers", 0, "c_mercury", "Planet", 3)
    g = game(k1_rows(1, pl, start_blind=15), [{"sort_id": pl["sort_id"], "fate": "left_at_exit"}], end_cell="A2_Big")
    for c in R.phase1_table([g], {(1, 980001): 1.0}, conv_all()):
        assert {w["status"] for w in c["windows"]} == {"unresolved"}
        assert {w["reason"] for w in c["windows"]} == {"incomplete coverage (unchecked input)"}
    win = game(k1_rows(1, pl, start_blind=15), [{"sort_id": pl["sort_id"], "fate": "left_at_exit"}],
               end_cell="A6_Big", deal=7)
    acc = R.Acceptance({(1, 7): 1.0}, {}, True, 1, {(1, 7): {"a8_boss_arrival": "1"}}, prefix_deals=())
    e = R.phase1_estimates([win], acc, conv_all(), acc.labels)["K1"]["mid"]["emax_horizon"]["lower"]
    assert e["estimate"] > 0 and e["interval"] == [pytest.approx(e["estimate"])] * 2


def test_next_blind_prefers_the_checked_next_cell():
    """Fix A's `next_cell` (checked by the `values` coverage field) keys a row's next blind when present."""
    assert R.next_blind(row(blinds_beaten=12, ante=5, next_cell="A5_Big")) == 13
    assert R.next_blind(row(blinds_beaten=12, ante=5)) == 12


# ------------------------------------------------------------------------------------------------ fix D: B6 feasibility
def test_r2_probe_one_unresolved_row_cannot_supersede_two_certain_selections():
    """Code review r2 B6 (facts/cr_sol2_probe.py, verbatim): offers A and B are certainly selected at rows 1 and 2, C
    at row 3, and row 4 could select A or B but not both. Row 3 can never be the first point."""
    w = R.Walk((9, 17), [R.Candidate((1, 4), True, 10), R.Candidate((2, 4), True, 20),
                         R.Candidate((3,), True, 30)], {i: (i + 9, i + 9) for i in range(1, 5)})
    assert w.first_rows == [1, 2]
    assert w.anchors == {10, 11}


def _brute_first(cands) -> set[int]:
    """The definition, by enumeration: every row serves at most one candidate it lists (beyond a certain candidate's
    head, which is its own); a certain candidate exists, any other may not; a candidate's point is the last row it
    is served; the first point is the earliest existing point."""
    import itertools as it
    rows = sorted({r for c in cands for r in c.rows})
    owners = {r: [i for i, c in enumerate(cands) if r in c.rows] for r in rows}
    out = set()
    for assign in it.product(*[[None, *owners[r]] for r in rows]):
        served = {i: [r for r, o in zip(rows, assign) if o == i] for i in range(len(cands))}
        for exist in it.product(*[[True] if c.certain else [False, True] for c in cands]):
            pts = []
            ok = True
            for i, c in enumerate(cands):
                if not exist[i]:
                    continue
                s = served[i]
                if c.certain and c.rows[0] not in s:
                    ok = False                       # a certain head is always its own candidate's selection
                    break
                if not s:
                    ok = False if c.certain else ok
                    continue
                pts.append(max(s))
            if ok and pts:
                out.add(min(pts))
    return out


def test_first_rows_equal_the_enumerated_definition_on_random_walks():
    """Property (r2 B6): the feasible first rows equal the brute-force enumeration of every exclusive assignment."""
    import random
    rng = random.Random(32)
    for _ in range(600):
        n_rows = rng.randint(1, 7)
        n = rng.randint(1, 4)
        specs = [(rng.random() < 0.6, rng.randrange(n_rows)) for _ in range(n)]
        heads = {h for certain, h in specs if certain}
        if len(heads) < sum(c for c, _ in specs):
            continue                                     # two certain selections never share a row
        cands = []
        for o, (certain, h) in enumerate(specs):
            # a certain head selects exactly its own offer, so it is never another candidate's row
            tail = [r for r in range(h + 1, n_rows) if r not in heads and rng.random() < 0.5]
            rows = (h, *tail) if certain else tuple(sorted({r for r in (h, *tail) if r not in heads}))
            if rows:
                cands.append(R.Candidate(rows, certain, o))
        if not cands:
            continue
        w = R.Walk((0, 23), cands, {r: (r, r) for r in range(n_rows)})
        assert set(w.first_rows) == _brute_first(cands), cands


def test_recurrence_counts_distinct_certain_candidates_and_labels_the_upper_bound():
    """r2 B6: two certain offers are two points even while their rows are unresolved; the possible count is an
    upper bound and says so."""
    a, b = offer("shop_jokers", 0, "c_mercury", "Planet", 3), offer("shop_jokers", 1, "c_mercury", "Planet", 3)
    rows = [row(row=0, step=10, blinds_beaten=12, ante=5, shelf=[a]), row(row=1, step=11, blinds_beaten=12, ante=5, shelf=[b]),
            row(row=2, step=12, blinds_beaten=12, ante=5, shelf=[a, b])]
    g = game(rows, [{"sort_id": a["sort_id"], "fate": "left_at_exit"}, {"sort_id": b["sort_id"], "fate": "left_at_exit"}])
    del g["states"][2]                                   # row 2 could select a or b (one of them)
    st = R.exposure("K1", "mid", [g], {(1, 980001): 1}, conv_all())
    assert st["recurrence"] == {"certain": 1, "possible_upper_bound": 1}
    w = R.walk("K1", "mid", g)
    assert [c.rows for c in w.candidates] == [(0, 2), (1, 2)] and w.first_rows == [0, 1]


def test_unknown_weight_per_quantity_includes_unresolved_points_whose_bounds_agree():
    """r2 B6: unknown weight is published for each quantity. An uncertain winner is unknown for the winner ledger; a
    loss reached from every possible anchor is unknown for the horizon bound when the first point is unresolved, even
    though the bound itself agrees."""
    pl = offer("shop_jokers", 0, "c_mercury", "Planet", 3)
    win = game(k1_rows(1, pl, start_blind=15), [{"sort_id": pl["sort_id"], "fate": "unknown"}],
               end_cell="A8_Boss", won="1", deal=2)
    st = R.exposure("K1", "mid", [win], {(1, 2): 1.0}, conv_all())
    assert st["winners"] == {"certain": [], "possible": [[1, 2]]}
    assert st["unknown_weight"]["winner"] == {"bounds_differ": 1.0, "unresolved_agree": 0.0}
    rows = k1_rows(2, pl, start_blind=15)                                  # A6 Small; the loss is A6 Big
    rows[1]["targeting"] = {**rows[1]["targeting"], "entity_masks": {k: v for k, v in
                                                                     rows[1]["targeting"]["entity_masks"].items() if k != "8"}}
    g = game(rows, [{"sort_id": pl["sort_id"], "fate": "left_at_exit"}], end_cell="A6_Big", deal=3)
    w = R.walk("K1", "mid", g)
    assert w.first_rows == [0, 1] and w.first is None and w.exists
    st = R.exposure("K1", "mid", [g], {(1, 3): 2.0}, conv_all())
    assert st["emax_horizon"]["lower"] == st["emax_horizon"]["upper"] > 0
    assert st["unknown_weight"]["horizon"] == {"bounds_differ": 0.0, "unresolved_agree": 2.0}
    assert st["unknown_weight"]["winner"] == {"bounds_differ": 0.0, "unresolved_agree": 0.0}  # not a winner


# ------------------------------------------------------------------------------------------------ fix D: B7 rules side
ALL_PASS = {f: True for f in getattr(R, "COVERAGE_FIELDS", ())}


def test_a_targeted_type_without_its_selected_tuple_stays_unknown():
    """r2 B7: a PickPackCard of a card that needs targets is unknown when the query names no cards, even though the
    entity is legal; an untargeted pick (needs no targets) is decided by the entity masks alone."""
    h = [card(13), card(7)]
    r = pack_row(h, "c_magician", 1, 2)
    r["targeting"]["entity_masks"]["14"] = "1"
    f = R.action_facts(r, rc.PICK, 0)
    assert f["entity_legal"] is True and f["tuple"] == "unknown" and f["engine_legal"] is None
    assert R.mask_class(r, rc.PICK, 0) == "unknown"
    assert R.action_facts(r, rc.PICK, 0, (0,))["tuple"] == "legal"
    planet = pack_row(h, "c_venus", 0, 0, needs=False)
    planet["targeting"]["entity_masks"]["14"] = "1"
    assert R.action_facts(planet, rc.PICK, 0)["tuple"] is None
    assert R.action_facts(planet, rc.PICK, 0)["engine_legal"] is True
    gone = pack_row(h, "c_magician", 1, 2)
    gone["targeting"]["pack_cards"] = []                      # no target facts for the entity: unknown, never legal
    gone["targeting"]["entity_masks"]["14"] = "1"
    assert R.action_facts(gone, rc.PICK, 0)["tuple"] == "unknown"


def test_the_wrapper_layer_not_applicable_never_makes_an_action_unknown():
    """r2 B7 and A2 item 2: the wrapper mask is "not applicable" at kind b and usually at kind c, and may be absent at
    kind a; plan 3.3's wrapper_masked is defined by the network mask, so neither turns a class into unknown."""
    tab = [[5, None, None], [6, None, None]]
    for wrapper in (None, "not_applicable"):
        a = row(table=tab, masks={"base": "11", "wrapper": wrapper, "network": "10"})
        assert (R.mask_class(a, rc.REROLL), R.mask_class(a, rc.NEXT_ROUND)) == ("available", "wrapper_masked")
        assert R.action_facts(a, rc.REROLL)["wrapper"] == ("n/a" if wrapper else None)
        for kind in ("b", "c"):
            s = row(kind=kind, table=tab, masks={"base": "11", "wrapper": wrapper, "network": "not_applicable"},
                    resolved={"index": 1, "type": 6, "rule": "", "entity_sid": None, "card_sids": None})
            assert (R.mask_class(s, rc.REROLL), R.mask_class(s, rc.NEXT_ROUND)) == ("rule_excluded", "scripted")


def test_scripted_exclusion_comes_from_the_recorded_decision_apart_from_the_policy_mask():
    """r2 B7: at a kind a exit proposal where RR78 fired, the network's mask and RR78's recorded decision are separate
    facts: the class follows the network; the scripted fact says which action the script took and which it excluded."""
    se = {"rule": "RR78", "firing": "1:1:9:40", "k": 0, "outcome": "no_pass", "next": "reroll", "inel": {}}
    a = row(table=[[5, None, None], [6, None, None], [8, 0, None]], masks={"base": "111", "wrapper": "111",
            "network": "011"}, scripted_exclusions=se, proposal={"type": 6},
            resolved={"index": 0, "type": 5, "rule": "RR", "entity_sid": None, "card_sids": None})
    f = R.action_facts(a, rc.REROLL)
    assert f["network"] is False and f["scripted_decision"] == "taken"
    assert R.action_facts(a, rc.BUY, 0)["scripted_decision"] == "excluded"
    assert R.mask_class(a, rc.REROLL) == "wrapper_masked" and R.mask_class(a, rc.BUY, 0) == "available"
    plain = row(table=[[5, None, None]], masks={"base": "1", "wrapper": "1", "network": "1"})
    assert R.action_facts(plain, rc.REROLL)["scripted_decision"] == "n/a"
    blank = row(kind="b", table=[[5, None, None]], masks={"base": "1", "wrapper": None, "network": "not_applicable"},
                resolved=None)
    assert R.action_facts(blank, rc.REROLL)["scripted_decision"] is None and R.mask_class(blank, rc.REROLL) == "unknown"


def _mrow(**kw):
    tm = "".join("1" if t in (5, 6, 8, 21, 22) else "0" for t in range(23))
    return row(table=[[5, None, None], [6, None, None], [8, 0, None]], masks={"base": "111", "wrapper": "111",
               "network": "111"}, ante=6, blinds_beaten=15,
               targeting={"type_mask": tm, "entity_masks": {"8": "10", "22": "11"}, "card_mask": "", "min_select": 1,
                          "max_select": 5, "forced_card": None, "consumables": [], "pack_cards": []}, **kw)


def test_readouts_query_the_legal_but_absent_actions_and_need_the_mask_coverage():
    """r2 B7: the readout asks about the independently established absent cases (RerollBoss and every legal
    BuyAndUse entity, absent from the table), not only table entries; it classifies only a game whose mask coverage
    fields pass, and reports an unchecked game's rows as unchecked."""
    lab = {"won": "0", "end_cell": "A6_Big", "in_500": "1", "a8_boss_arrival": "0", "hash_rank": "1"}
    g = rgame(1, 1, lab, [_mrow(row=0)])
    g["coverage"] = dict(ALL_PASS)
    obs = {m: v for _, m, v in R.game_readout(g)[0]}
    assert obs["mask:a:available"] == 3 and obs["mask:a:legal_absent"] == 3      # RerollBoss, BuyAndUse 0 and 1
    assert obs["absent:a:21"] == 1 and obs["absent:a:22"] == 2
    g["coverage"]["masks"] = False
    obs = {m: v for _, m, v in R.game_readout(g)[0]}
    assert obs["mask:a:unchecked"] == 1 and not any(m.startswith("mask:a:available") for m in obs)
    del g["coverage"]
    obs = {m: v for _, m, v in R.game_readout(g)[0]}
    assert obs["mask:a:unchecked"] == 1


def test_the_rules_coverage_fields_are_the_checkers():
    import round32_check as C
    assert R.COVERAGE_FIELDS == C.COVERAGE_FIELDS
    assert set(R.MASK_FIELDS) <= set(C.COVERAGE_FIELDS) and all(set(v) <= set(C.COVERAGE_FIELDS)
                                                                  for v in R.RULE_FIELDS.values())


# ------------------------------------------------------------------------------------------------ fix D: B8 readouts
def test_readout_metrics_by_point_kind_come_from_the_original_rows():
    """r2 B8: a kind c exit with no scripted step repeats its kind a proposal (same step, state and action). The walk
    coalesces them; the readout keeps both point kinds."""
    res = {"index": 0, "type": 6, "rule": "", "entity_sid": None, "card_sids": None}
    a = row(row=0, kind="a", step=30, public_sha256="s", resolved=res, ante=6, blinds_beaten=15, dollars=20)
    c = row(row=1, kind="c", step=30, public_sha256="s", resolved=res, ante=6, blinds_beaten=15, dollars=20)
    lab = {"won": "0", "end_cell": "A6_Big", "in_500": "1", "a8_boss_arrival": "0"}
    obs = {m: v for _, m, v in R.game_readout(rgame(1, 1, lab, [a, c]))[0]}
    assert obs["cash:a:points"] == 1 and obs["cash:c:points"] == 1 and obs["cash:c:dollars"] == 20


def _pair(firing, i, r, lb, mean_new, passes):
    return {"firing": firing, "k": 0, "i": i, "slot": 0, "sell_key": f"j_s{i}", "buy_key": f"j_b{i}", "cost": 4,
            "r": r, "lb": lb, "mean_new": mean_new, "passes": passes, "status": "pass" if passes else "fail"}


def test_per_exit_trade_readouts_are_checked_against_the_r_pairs():
    """r2 B8: an exit's readout (pairs, passing pairs, best pair) is reconciled with its pair rows: the best pair is
    R's own ranking (passing pairs first, then the highest mean score), and an exit whose summary disagrees with its
    pairs is reported unreconciled and kept out of the R metrics."""
    key = "1:1:6:10"
    firing = lambda ev: {"key": key, "stop": "floor", "evals": [  # noqa: E731
        {"k": 0, "next": "stop:floor", "outcome": ev.pop("outcome"), "decision_row": 0, "pairs": 2, "eval": ev}]}
    pairs = [_pair(key, 0, 0.9, -1.0, 1.0, False), _pair(key, 1, 0.2, 0.1, 2.0, True)]
    ok = {"outcome": "swap", "pairs_legal": 2, "passing": 1, "best_passes": 1, "sell_key": "j_s1", "buy_key": "j_b1"}
    lab = {"won": "0", "end_cell": "A6_Big", "in_500": "1", "a8_boss_arrival": "0"}
    r0 = row(row=0, step=10, ante=6, blinds_beaten=15, rr_firing=key)
    g = rgame(1, 1, lab, [r0], firings=[firing(dict(ok))], pairs=pairs)
    obs, exits = R.game_readout(g)
    assert len(exits) == 1 and exits[0]["reconciled"] and exits[0]["best_pair"]["buy_key"] == "j_b1"
    assert {m: v for _, m, v in obs}["r:passing"] == 1
    bad = rgame(1, 1, lab, [r0], firings=[firing(dict(ok, passing=2))], pairs=pairs)
    obs, exits = R.game_readout(bad)
    assert not exits[0]["reconciled"] and "passing" in exits[0]["mismatch"]
    o = {m: v for _, m, v in obs}
    assert o["r:exits_unreconciled"] == 1 and "r:passing" not in o


def test_each_scope_is_its_checked_population_and_a_blocked_game_cannot_crash_it():
    """r2 B8: the sample and census hold only their accepted games, each with its own exit records; a blocked game
    (here with unreadable records) neither enters them nor crashes them; a census with a blocked arrival is partial;
    the `all` scope is never labelled checked."""
    lab = lambda arr, rank: {"won": "0", "end_cell": "A6_Big", "in_500": "1", "a8_boss_arrival": arr,  # noqa: E731
                             "hash_rank": str(rank)}
    labels = {(1, 1): lab("0", 1), (2, 1): lab("1", 1), (1, 2): lab("0", 2), (3, 3): lab("1", 3)}
    key = "1:1:6:10"
    fir = {"key": key, "stop": "floor", "evals": [{"k": 0, "next": "stop:floor", "outcome": "no_pass",
                                                     "decision_row": 0, "pairs": 0,
                                                     "eval": {"pairs_legal": 0, "passing": 0, "best_passes": 0}}]}
    games = [rgame(c, d, labels[(c, d)], [row(row=0, ante=6, blinds_beaten=15, rr_firing=key if c == 1 else None)],
                   firings=[fir] if c == 1 else []) for c, d in [(1, 1), (2, 1)]]
    for g in games:
        g["coverage"] = dict(ALL_PASS)
    broken = {"copy": 1, "deal": 2, "label": labels[(1, 2)], "records": {}, "states": {}}
    acc = R.Acceptance({(1, 1): 1000.0, (2, 1): 1.0}, {(3, 3): (1.0, labels[(3, 3)])}, False, None, labels,
                       prefix_deals=(1,))
    out = R.readouts(games + [broken], acc)
    assert out["all"]["checked"] is False and out["all"]["unreadable"] == 1
    assert out["sample"]["checked"] and out["sample"]["games"] == 2 and len(out["sample"]["r_exits"]) == 1
    assert out["census"]["games"] == 1 and out["census"]["partial"] and out["census"]["r_exits"] == []
    assert "r_exits" not in out                          # no unscoped exit list


# ------------------------------------------------------------------------------------------------ fix D: A2 items 4-6
def _k1_game(copy_, deal, end_cell="A6_Big"):
    pl = offer("shop_jokers", 0, "c_mercury", "Planet", 3)
    return game(k1_rows(1, pl, start_blind=15), [{"sort_id": pl["sort_id"], "fate": "left_at_exit"}],
                end_cell=end_cell, copy_=copy_, deal=deal)


def test_bootstrap_holds_the_census_fixed_and_resamples_the_prefix_deals():
    """A2 item 4: the census arrivals are fixed at their observed contributions; the k prefix deals are resampled
    with replacement, a deal with zero non-arrivals included; one set of draws per k, the same for every rule."""
    import numpy as np
    labels = {(1, 1): {"a8_boss_arrival": "0", "in_500": "1", "hash_rank": "1"},
              (2, 1): {"a8_boss_arrival": "1", "in_500": "1", "hash_rank": "1"},
              (1, 2): {"a8_boss_arrival": "1", "in_500": "1", "hash_rank": "2"}}
    games = [_k1_game(1, 1), _k1_game(2, 1)]                          # deal 2 holds an arrival only (not exposed)
    games.append(game([], [], end_cell="A6_Big", copy_=1, deal=2))
    for g in games:
        g["label"] = {**labels[(g["copy"], g["deal"])], **g["label"]}
    acc = R.Acceptance({(1, 1): 500.0, (2, 1): 1.0, (1, 2): 1.0}, {}, True, 2, labels, prefix_deals=(1, 2))
    est = R.phase1_estimates(games, acc, conv_all(), labels)["K1"]["mid"]["emax_horizon"]["lower"]
    f = 100 / 3000 * conv_all()["A6_Big"]["conversion"]
    assert est["estimate"] == pytest.approx(501 * f)
    counts = R.bootstrap_counts(2)
    assert counts.shape == (2000, 2) and (counts.sum(axis=1) == 2).all()
    assert np.array_equal(counts, R.bootstrap_counts(2))                # one set of draws per k
    boot = 1 * f + counts[:, 0] * 500 * f                               # the arrival fixed, deal 1 resampled
    assert est["interval"] == pytest.approx(list(np.percentile(boot, [2.5, 97.5])))
    assert est["interval"][0] == pytest.approx(f)                       # deal 1 left out of a draw: the census stays


def test_ratio_sensitivity_only_at_the_full_prefix():
    """A2 item 5: 2,659 / 1,314 per non-arrival at k = 500 only; below it the sensitivity is unavailable."""
    labels = {(1, 1): {"a8_boss_arrival": "0", "in_500": "1", "hash_rank": "1"}}
    g = _k1_game(1, 1)
    g["label"].update(labels[(1, 1)])
    short = R.phase1_estimates([g], R.Acceptance({(1, 1): 1000.0}, {}, True, 1, labels, prefix_deals=(1,)),
                               conv_all(), labels)["K1"]["mid"]["emax_horizon"]["lower"]
    assert short["ratio_2_0236"] == "unavailable"
    full = R.phase1_estimates([g], R.Acceptance({(1, 1): 2.0}, {}, True, 500, labels, prefix_deals=(1,)),
                              conv_all(), labels)["K1"]["mid"]["emax_horizon"]["lower"]
    assert full["ratio_2_0236"] == pytest.approx(full["estimate"] / 2 * 2659 / 1314)


def _voucher_game(deal, keys, state=True):
    shelf = [offer("shop_vouchers", i, k, "Voucher", 10) for i, k in enumerate(keys)]
    r = row(row=0, step=10, blinds_beaten=15, ante=6, dollars=40, shelf=shelf)
    g = game([r], [{"sort_id": o["sort_id"], "fate": "left_at_exit", "key": o["key"]} for o in shelf],
             end_cell="A6_Big", deal=deal)
    if not state:
        del g["states"][0]
    return g


def test_k11_list_share_is_a_subset_of_one_unrestricted_voucher_walk():
    """A2 item 6: one unrestricted voucher walk with K11's tests; its first-anchor exposure is attributed to the
    voucher it selects there (ties by displayed area order), so the L_V share has a common anchor, weights and horizon
    and never exceeds 1. An unresolved voucher identity gives bounds. The frozen K11 ceiling is reported apart."""
    off_first = _voucher_game(1, ["v_hieroglyph", "v_grabber"])       # the walk selects the off-list voucher (slot 0)
    on_list = _voucher_game(2, ["v_grabber"])
    labels = {(1, d): {"a8_boss_arrival": "0", "in_500": "1", "hash_rank": str(d)} for d in (1, 2, 3)}
    acc = R.Acceptance({(1, 1): 500.0, (1, 2): 500.0}, {}, True, 2, labels, prefix_deals=(1, 2))
    est = R.phase1_estimates([off_first, on_list], acc, conv_all(), labels)
    sh = est["k11_list_share"]["mid"]["emax_horizon"]
    assert sh["lower"] == sh["upper"] == pytest.approx(0.5)
    assert est["K11"]["mid"]["emax_horizon"]["lower"]["estimate"] == \
        pytest.approx(2 * est["K11_any"]["mid"]["emax_horizon"]["lower"]["estimate"] * sh["lower"])
    unknown = _voucher_game(3, ["v_hieroglyph", "v_grabber"], state=False)   # either voucher could be selected
    acc3 = R.Acceptance({(1, 1): 1000 / 3, (1, 2): 1000 / 3, (1, 3): 1000 / 3}, {}, True, 3, labels,
                        prefix_deals=(1, 2, 3))
    sh3 = R.phase1_estimates([off_first, on_list, unknown], acc3, conv_all(), labels)["k11_list_share"]["mid"]
    assert sh3["emax_all"]["lower"] == pytest.approx(1 / 3) and sh3["emax_all"]["upper"] == pytest.approx(2 / 3)


# ------------------------------------------------------------------------------------------------ fix D: A2 item 3
def _labels3():
    """Two arrivals on deal 9 (outside the 500) and deal 1, and three 500-deals in hash order 1, 2, 3."""
    lab = lambda arr, d, rank, end="A6_Big": {"won": "0", "end_cell": end, "in_500": "1" if rank else "0",  # noqa
                                              "a8_boss_arrival": arr, "hash_rank": str(rank) if rank else "",
                                              "design_weight": "1" if arr == "1" else "2"}
    return {(1, 9): lab("1", 9, None, "A8_Boss"), (1, 1): lab("1", 1, 1, "A8_Boss"), (2, 1): lab("0", 1, 1),
            (1, 2): lab("0", 2, 2), (2, 2): lab("0", 2, 2), (1, 3): lab("0", 3, 3)}


def test_rule_acceptance_from_per_game_coverage_with_the_archive_prefix_and_ledger():
    """A2 item 3, first paragraph: a rule's prefix is the longest complete-deal prefix whose games pass every one of
    its fields; the archive-checked prefix k' needs only acceptance; a non-arrival blocked on a rule field is reported
    in the coverage ledger with its design weight and failed fields, not added to the prefix weights."""
    labels = _labels3()
    cov = {k: dict(ALL_PASS) for k in labels}
    cov[(2, 2)]["packs"] = False                           # a pack-field failure on deal 2
    k1 = R.rule_acceptance("K1", cov, labels)               # K1 does not read packs
    assert (k1.k, k1.prefix_deals, k1.archive.k) == (3, (1, 2, 3), 3) and k1.ledger == {}
    k3 = R.rule_acceptance("K3", cov, labels)
    assert (k3.k, k3.prefix_deals) == (1, (1,)) and not k3.withheld()
    assert k3.weights == {(1, 9): 1.0, (1, 1): 1.0, (2, 1): 1000.0}
    assert (k3.archive.k, k3.archive.deals) == (3, (1, 2, 3))
    assert k3.archive.weights == {(1, 9): 1.0, (1, 1): 1.0, **{k: 1000 / 3 for k in [(2, 1), (1, 2), (1, 3)]}}
    assert k3.archive.blocked == {(2, 2): labels[(2, 2)]}
    assert k3.ledger == {(2, 2): {"design_weight": 2.0, "fields": ["packs"], "label": labels[(2, 2)]}}
    del cov[(1, 3)]                                         # deal 3 not accepted: the archive prefix stops at 2
    assert R.rule_acceptance("K3", cov, labels).archive.k == 2
    cov[(1, 9)]["masks"] = False                            # a census arrival blocked: census incomplete, gate withheld
    k12 = R.rule_acceptance("K12", cov, labels)
    assert k12.withheld() == "census incomplete" and k12.blocked == {(1, 9): (1.0, labels[(1, 9)])}


def test_decisions_are_three_valued():
    base = {"window": "mid", "copies": {"lower": [1, 2, 3], "upper": [1, 2, 3]}, "deals": {"lower": 12, "upper": 12},
            "emax_horizon": {"lower": 0.5, "upper": 0.6}, "emax_all": {"lower": 1.0, "upper": 1.0},
            "w1": {"lower": 0.0, "upper": 0.0}}
    assert R.decisions(base) == {"failed": False, "gate": True, "roster": True}
    assert R.decisions({**base, "w1": {"lower": 0.0, "upper": 0.3}})["roster"] is None
    assert R.decisions({**base, "w1": {"lower": 0.3, "upper": 0.3}})["roster"] is False
    assert R.decisions({**base, "emax_horizon": {"lower": 0.1, "upper": 0.6}}) == \
        {"failed": False, "gate": None, "roster": None}
    assert R.decisions({**base, "emax_horizon": {"lower": 0.1, "upper": 0.2}})["gate"] is False
    assert R.decisions({**base, "emax_all": {"lower": 0.1, "upper": 0.2}})["failed"] is True
    assert R.decisions({**base, "window": "early", "emax_all": {"lower": 0, "upper": 0.1}}) == \
        {"failed": True, "gate": None, "roster": None}


def test_a_decision_coverage_could_change_is_withheld_as_incomplete_coverage():
    """A2 item 3, second paragraph: each decision (gate, failed, roster) is recomputed in the lower and upper
    scenarios; a determinate base decision that changes or becomes indeterminate is withheld with reason "incomplete
    coverage" (never "unvalidated horizon"), the early row included."""
    base = {"window": "mid", "copies": {"lower": [1, 2, 3], "upper": [1, 2, 3]}, "deals": {"lower": 12, "upper": 12},
            "emax_horizon": {"lower": 0.5, "upper": 0.6}, "emax_all": {"lower": 1.0, "upper": 1.0},
            "w1": {"lower": 0.0, "upper": 0.0}}
    same = {"lower": base, "upper": base}
    assert R.status(base, "", same)["status"] == "phase1_pass"
    low = {**base, "emax_horizon": {"lower": 0.3, "upper": 0.6}}
    st = R.status(base, "", {"lower": low, "upper": base})
    assert (st["status"], st["gate"], st["reason"]) == ("unresolved", None, "incomplete coverage")
    assert st["coverage_test"]["gate"] == {"base": True, "lower": None, "upper": True, "withheld": True}
    dead = {**base, "emax_horizon": {"lower": 0.0, "upper": 0.0}, "emax_all": {"lower": 0.0, "upper": 0.0}}
    up = {**dead, "emax_all": {"lower": 0.0, "upper": 0.5}}
    assert R.status(dead, "", {"lower": dead, "upper": dead})["status"] == "failed"
    st = R.status(dead, "", {"lower": dead, "upper": up})
    assert (st["status"], st["reason"]) == ("unresolved", "incomplete coverage")
    early = {**dead, "window": "early"}
    assert R.status(early, "", {"lower": early, "upper": {**up, "window": "early"}})["reason"] == "incomplete coverage"
    assert R.status({**early, "emax_all": {"lower": 0, "upper": 0.5}})["reason"] == "unvalidated horizon"


def test_phase1_table_runs_the_coverage_test_on_the_archive_prefix():
    """A2 item 3 end to end on the rules side: no exposure on the field-checked prefix (k = 1) would fail K3, but a
    non-arrival blocked on `packs` in deal 2 could appear with a reachable loss: in the upper scenario (k' = 3) the
    all-later ceiling clears the floor, so `failed` is withheld; the lower scenario alone would keep it."""
    labels = _labels3()
    cov = {k: dict(ALL_PASS) for k in labels}
    cov[(2, 2)]["packs"] = False
    games = [game([], [], end_cell=labels[k]["end_cell"], copy_=k[0], deal=k[1]) for k in labels]   # K1 reads (2, 2)
    for g in games:
        g["label"] = labels[(g["copy"], g["deal"])]
    acc = R.rule_acceptance("K3", cov, labels)
    t = {c["rule"]: c for c in R.phase1_table(games, lambda r: R.rule_acceptance(r, cov, labels), conv_all())}
    mid = t["K3"]["windows"][0]
    assert mid["emax_all"]["upper"] == 0 and (mid["status"], mid["reason"]) == ("unresolved", "incomplete coverage")
    assert mid["coverage_test"]["failed"] == {"base": True, "lower": True, "upper": False, "withheld": True}
    assert mid["scenarios"]["upper"]["emax_all"]["upper"] > R.FLOOR and mid["prefix"] == {"k": 1, "archive_k": 3}
    assert t["K1"]["windows"][0]["status"] == "failed"     # K1 reads no pack field: nothing blocked
    assert acc.ledger and t["K3"]["coverage_ledger"] == [{"copy": 2, "deal": 2, "design_weight": 2.0,
                                                          "fields": ["packs"], "end_cell": "A6_Big", "won": "0"}]


# ------------------------------------------------------------------------------------------------ code review r3
# Acceptance tests written before the r3 fixes (round32/test_brief_r3.md): each fails at add9def31 for the defect the
# review names. The fix may not edit these assertions.
def _share_mid(games, keys):
    """K11's list share in the mid window over these games, each weighed equally (the 500-deal prefix in deal order)."""
    labels = {k: {"a8_boss_arrival": "0", "in_500": "1", "hash_rank": str(k[1])} for k in keys}
    acc = R.Acceptance({k: 1000.0 / len(keys) for k in keys}, {}, True, len(keys), labels,
                       prefix_deals=tuple(sorted({d for _, d in keys})))
    return R.phase1_estimates(games, acc, conv_all(), labels)["k11_list_share"]["mid"]["emax_horizon"]


def _zero(bucket: dict) -> bool:
    return bucket["lower"] == 0 and bucket["upper"] == 0


@pytest.mark.parametrize("case", ["shared_anchor_owner", "unknown_key_is_unresolved"])
def test_k11_share_attributes_only_feasible_voucher_at_shared_anchor(monkeypatch, case):
    """Code review r3 item 9 (B6, A2 item 6), the attribution half. Row 4 is a feasible first row in the walk, but
    only the candidate that can own it in the row matching may be first there; a candidate that merely mentions a
    feasible row is not attributed. A first voucher whose key is unknown is unresolved, never `other`."""
    on_list = _voucher_game(2, ["v_grabber"])                          # control: a known L_V voucher, share 1
    sh = _share_mid([on_list], [(1, 2)])
    assert sh["lower"] == sh["upper"] == pytest.approx(1.0)
    if case == "shared_anchor_owner":
        w = R.Walk((9, 17), [R.Candidate((1, 5), True, 10), R.Candidate((2, 4), True, 20),
                             R.Candidate((4,), False, 30)], {i: (9 + i, 9 + i) for i in [1, 2, 4, 5]})
        assert w.first_rows == [1, 2, 4]
        assert R._feasible_first(w.candidates, w.candidates[1], 4)                   # noqa: SLF001
        assert not R._feasible_first(w.candidates, w.candidates[2], 4)               # noqa: SLF001
        g = {"records": {"decisions": [{"shelf": [{"sort_id": 10, "key": "v_grabber"},
                                                  {"sort_id": 20, "key": "v_seed_money"},
                                                  {"sort_id": 30, "key": "v_blank"}]}]}}
        monkeypatch.setattr(R, "walk", lambda *a, **k: w)
        keys = R._first_voucher_keys(g, "mid")                                       # noqa: SLF001
        assert keys == {"v_grabber", "v_seed_money"}, \
            "item 9: a candidate that cannot be first at the shared row (v_blank) is attributed exposure"
    else:
        nokey = _voucher_game(3, ["v_grabber"])
        for o in nokey["records"]["decisions"][0]["shelf"] + nokey["records"]["offers"]:
            o["key"] = None                                            # the voucher at the first anchor is unknown
        ex = _share_mid([nokey], [(1, 3)])["exposure"]
        assert _zero(ex["other"]) and ex["unresolved"]["upper"] > 0, \
            "item 9: exposure of a first voucher with an unknown key falls into `other`, not the unresolved bound"


@pytest.mark.parametrize("case", ["illegal_first_slot_select", "illegal_first_slot_share", "unknown_legality_bound"])
def test_k11_unrestricted_skips_illegal_first_slot_and_bounds_unknown(monkeypatch, case):
    """Code review r3 item 9 (B6, A2 item 6), the selection half. The unrestricted voucher walk applies legality before
    it picks the first eligible displayed slot: an illegal earlier voucher never hides a later legal one. A
    higher-priority voucher whose legality is unknown leaves the selected voucher unresolved, so its exposure is
    bounded, not attributed to the list."""
    if case == "illegal_first_slot_select":
        rule_row = {"shelf": [{"area": "shop_vouchers", "slot": 0, "key": "v_seed_money", "sort_id": 1, "cost": 10},
                              {"area": "shop_vouchers", "slot": 1, "key": "v_grabber", "sort_id": 2, "cost": 10}],
                    "phase": "shop", "dollars": 40, "consumables_held": 0, "consumable_slots": 2,
                    "targeting": {"type_mask": "1" * 24, "entity_masks": {str(rc.REDEEM): "01"}}}
        assert R.entity_legal(rule_row, rc.REDEEM, 0) is False and R.entity_legal(rule_row, rc.REDEEM, 1) is True
        ev = R._purchase(R.K11_ANY, rule_row, {}, {})                                # noqa: SLF001
        assert (ev.offer, ev.legal) == (2, True), \
            "item 9: the unrestricted voucher walk selects an illegal first slot instead of the first legal one"
    elif case == "illegal_first_slot_share":
        g = _voucher_game(4, ["v_grabber", "v_hieroglyph"])           # L_V at slot 0 (illegal), off-list at slot 1
        r0 = g["records"]["decisions"][0]
        r0["targeting"] = {**r0["targeting"],
                           "entity_masks": {**r0["targeting"]["entity_masks"], str(rc.REDEEM): "01"}}
        ex = _share_mid([g], [(1, 4)])["exposure"]
        assert _zero(ex["list"]) and ex["other"]["lower"] > 0, \
            "item 9: an illegal L_V voucher in slot 0 takes or suppresses the exposure of the legal off-list voucher"
    else:
        g = _voucher_game(5, ["v_grabber", "v_hieroglyph"])
        first_sid = g["records"]["decisions"][0]["shelf"][0]["sort_id"]
        real = R.entity_legal
        monkeypatch.setattr(R, "entity_legal", lambda row_, t, e: None if (t, e) == (rc.REDEEM, 0) and any(
            o["sort_id"] == first_sid for o in row_.get("shelf") or []) else real(row_, t, e))
        ex = _share_mid([g], [(1, 5)])["exposure"]
        assert _zero(ex["list"]) and ex["unresolved"]["upper"] > 0, \
            "item 9: a slot-0 L_V voucher of unknown legality is attributed to the list instead of bounding the share"


@pytest.mark.parametrize("form", ["recorded_decision", "firing_records"])
def test_rr78_stop_does_not_claim_following_ao_swap(form):
    """Code review r3 item 10 (B7). At a kind b row where RR78 stopped (`stop:floor`), the next resolved action is AO's
    joker swap. RR78's decision there is the stop: the swap is AO's and is never reported as taken by the script keyed
    to RR78. The control row (RR78 rerolls) keeps its `taken`."""
    key = "1:1:9:40"
    table = [[5, None, None], [rc.SWAP_L, 1, None], [6, None, None]]
    firing = {"key": key, "stop": "floor", "evals": [
        {"k": 0, "next": "reroll", "outcome": "no_pass", "eval": {}},
        {"k": 1, "next": "stop:floor", "outcome": "no_offer", "eval": {}}]}

    def b_row(nxt, resolved, k=1):
        if form == "recorded_decision":
            se = {"rule": "RR78", "firing": key, "k": k, "outcome": "no_offer", "next": nxt, "inel": {}}
            return row(kind="b", table=table, masks={"base": "111", "wrapper": "111", "network": "not_applicable"},
                       scripted_exclusions=se, resolved=resolved)
        return row(kind="b", table=table, base_mask="111", wrapper_mask=None, net_mask=None, rr_firing=key, rr_k=k,
                   rr_next=nxt, resolved=resolved)
    fir = {key: firing} if form == "firing_records" else None
    rr = {"index": 0, "type": rc.REROLL, "rule": "RR", "entity_sid": None, "card_sids": None}
    ctl = b_row("reroll", rr, k=0)
    assert R.action_facts(ctl, rc.REROLL, firings=fir)["scripted_decision"] == "taken"         # control
    ao = {"index": 1, "type": rc.SWAP_L, "rule": "AO", "entity_sid": None, "card_sids": None}
    b = b_row("stop:floor", ao)
    assert R.action_facts(b, rc.REROLL, firings=fir)["scripted_decision"] == "excluded"        # RR78 stopped
    got = R.action_facts(b, rc.SWAP_L, 1, firings=fir)["scripted_decision"]
    assert got != "taken", "item 10: RR78's stop row reports the following AO swap as taken by RR78"
    probe = {"kind": "b", "scripted_exclusions": {"next": "stop:floor"},
             "resolved": {"type": rc.SWAP_L, "index": 0, "rule": "AO"}}
    assert R.scripted_decision(probe, R.scripted_context(probe, None), rc.SWAP_L, 1, None, 0) != "taken", \
        "item 10 (Sol's probe): RR78's stop row reports the following AO swap as taken"


def _rr_exit(best_mean=1.23456789):
    """One RR78 firing whose first evaluation the archive summarizes (replacement_rule.py `evaluate`: the best pair's
    indices, sort IDs, keys, cost, sale value, a, means rounded to 6 places, r, lb and wins), with its two scored pair
    rows as the capture records them (R_PAIR_FIELDS). Returns (decision row, firing, pairs)."""
    key = "1:1:6:10"
    best = {"firing": key, "k": 0, "i": 1, "slot": 0, "sell_key": "j_joker", "sell_sid": 501, "buy_key": "j_blueprint",
            "buy_sid": 601, "cost": 10, "sell_value": 3, "a": 33, "status": "pass", "mean_old": 1.0000004,
            "mean_new": best_mean, "wins": 70, "r": 0.2345678, "lb": 0.01, "passes": True}
    other = {"firing": key, "k": 0, "i": 0, "slot": 1, "sell_key": "j_greedy_joker", "sell_sid": 500,
             "buy_key": "j_egg", "buy_sid": 602, "cost": 4, "sell_value": 2, "a": 39, "status": "fail",
             "mean_old": 1.0000004, "mean_new": 0.9, "wins": 30, "r": -0.1, "lb": -0.2, "passes": False}
    ev = {"pairs_legal": 2, "passing": 1, "best_passes": 1, "sell_key": "j_joker", "sell_index": 1, "sell_sid": 501,
          "buy_key": "j_blueprint", "buy_slot": 0, "buy_sid": 601, "cost": 10, "sell_value": 3, "a": 33,
          "mean_old": round(1.0000004, 6), "mean_new": round(best_mean, 6), "r": 0.2345678, "lb": 0.01, "wins": 70}
    firing = {"key": key, "stop": "swap", "evals": [
        {"k": 0, "next": "trade", "outcome": "swap", "decision_row": 0, "pairs": 2, "eval": ev}]}
    return row(row=0, step=10, ante=6, blinds_beaten=15, rr_firing=key), firing, [other, best]


def _set(p: dict, **kw) -> None:
    p.update(kw)


R_EXIT_EDITS = {                                                   # each edits the captured pairs only
    "r": lambda ps: _set(ps[1], r=9e9),
    "lb": lambda ps: _set(ps[1], lb=0.5),
    "mean_new": lambda ps: _set(ps[1], mean_new=1.2355),          # beyond the archive's 6-place rounding
    "mean_old": lambda ps: _set(ps[1], mean_old=1.01),
    "wins": lambda ps: _set(ps[1], wins=71),
    "cost": lambda ps: _set(ps[1], cost=11),
    "a": lambda ps: _set(ps[1], a=32),
    "sell_value": lambda ps: _set(ps[1], sell_value=4),
    "same_key_other_slot": lambda ps: _set(ps[1], i=2, slot=1, sell_sid=502, buy_sid=603),
    "nonfinite_other_pair": lambda ps: _set(ps[0], mean_new=float("nan")),
    "status_without_passes": lambda ps: _set(ps[0], status="pass"),
}


@pytest.mark.parametrize("edit", list(R_EXIT_EDITS))
def test_r_exit_reconciles_best_pair_identity_and_archived_statistics(edit):
    """Code review r3 item 11 (B8). R's published best pair is reconciled to the archived evaluation: the sell and buy
    indices and sort IDs, and every best-pair scalar the rr_log reports (means at its 6-place rounding). Every pair that
    takes part in choosing the best has finite statistics and a status consistent with `passes`. An exit whose
    best-pair evidence disagrees is unreconciled and its R readout withheld. Two copies of the same joker keys at
    another slot are not the archived pair."""
    r0, firing, pairs = _rr_exit()
    lab = {"won": "0", "end_cell": "A6_Big", "in_500": "1", "a8_boss_arrival": "0"}
    _, exits = R.game_readout(rgame(1, 1, lab, [r0], firings=[firing], pairs=pairs))
    assert exits[0]["reconciled"], exits[0]["mismatch"]               # control (the means differ past 6 places)
    R_EXIT_EDITS[edit](pairs)
    obs, exits = R.game_readout(rgame(1, 1, lab, [r0], firings=[firing], pairs=pairs))
    o = {m for _, m, _ in obs}
    assert not exits[0]["reconciled"], f"item 11: a captured best pair with a changed {edit} reconciles"
    assert "r:exits_unreconciled" in o and not any(m.startswith("r:outcome:") for m in o)


def test_readout_scope_carries_sample_partial_and_omitted_counts():
    """Code review r3 should-fix (Fix D interpretations 9-13): the sample scope says when it is a shorter prefix than
    the 500 deals (`partial`) and how many of the sampled games it leaves out (`omitted`: games of the 500 deals not
    in the scope), so a shorter prefix is visible from the readout alone. At the full prefix it is not partial."""
    lab = lambda d: {"won": "0", "end_cell": "A6_Big", "in_500": "1", "a8_boss_arrival": "0",  # noqa: E731
                     "hash_rank": str(d)}
    keys = [(1, 1), (2, 1), (1, 2), (1, 3)]
    labels = {k: lab(k[1]) for k in keys}
    games = [rgame(c, d, labels[(c, d)], [row(row=0, ante=6, blinds_beaten=15)]) for c, d in keys]
    for g in games:
        g["coverage"] = dict(ALL_PASS)
    short = R.Acceptance({k: 1.0 for k in keys[:3]}, {}, True, 2, labels, prefix_deals=(1, 2))
    s = R.readouts(games, short)["sample"]
    assert s["games"] == 3 and s["deals"] == 2
    assert s.get("partial") is True and s.get("omitted") == 1, \
        "should-fix: the sample readout scope does not carry its partial flag and omitted-game count"
    full = R.Acceptance({k: 1.0 for k in keys}, {}, True, 500, labels, prefix_deals=tuple(range(1, 501)))
    s = R.readouts(games, full)["sample"]
    assert s.get("partial") is False and s.get("omitted") == 0


def test_card_set_comes_from_the_pinned_center_table():
    assert R.card_set("j_vampire") == "Joker" and R.card_set("c_venus") == "Planet"
    assert R.card_set("p_buffoon_normal_1") == "Booster" and R.card_set("c_base") == "Default"
    for key in ("", None, "soul", "j_not_a_center"):                  # no set in the table: unknown, never blank
        assert R.card_set(key) == R.UNKNOWN_SET


def test_with_sets_fills_every_brief_and_refuses_a_disagreeing_set():
    o = {"area": "shop_jokers", "slot": 0, "sort_id": 7, "key": "j_vampire", "set": "", "cost": 7}
    rec = {"decisions": [{"board": [{"key": "j_egg", "set": ""}], "consumables": [], "shelf": [o],
                          "pack": {"contents": [{"key": "c_mars", "set": ""}], "dealt_hand": [{"key": "", "set": ""}]}}],
           "shelves": [{"offers": [dict(o)]}], "offers": [{"sort_id": 7, "key": "j_vampire", "set": ""}]}
    R.with_sets(rec)
    d = rec["decisions"][0]
    assert [d["board"][0]["set"], d["shelf"][0]["set"], d["pack"]["contents"][0]["set"],
            d["pack"]["dealt_hand"][0]["set"], rec["shelves"][0]["offers"][0]["set"], rec["offers"][0]["set"]] == \
        ["Joker", "Joker", "Planet", R.UNKNOWN_SET, "Joker", "Joker"]
    assert R.with_sets({"decisions": [], "offers": [{"key": "j_vampire", "set": "Joker"}]})["offers"][0]["set"] == "Joker"
    with pytest.raises(ValueError, match="center table"):
        R.with_sets({"decisions": [], "offers": [{"key": "j_vampire", "set": "Tarot"}]})
    with pytest.raises(ValueError, match="center table"):
        R.with_sets({"decisions": [], "offers": [{"key": "j_not_a_center", "set": "Joker"}]})
