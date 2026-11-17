"""shop14 rule OH (scripts/owner_habits_rule.py), its arms and its check script (scripts/shop14_check.py);
notes/decisions/rust_port/shop14_plan.md sections 2, 5 and 8.

Layers:
1. Pure: the frozen lists against the engine data, guards J and M, the sale filter and ranking, config.
2. Engine executor on the stored Ante 5 shop (tests/data/shop05_ante5_shop.json.gz) with boards, shop rows and
   consumables made by `debug_add`: buy, sell-then-buy, the money check before a sale, guard skip, skip M, Planet buy
   and use, consumable slots full; play_seed accounting and the event stream.
3. Arms A / AO unchanged: identities, streams, summaries; arm A rows carry no OH field.
4. Check script on synthetic jobs: gate 29 / 30, readout arithmetic, a planted prefix mismatch and a planted control
   row mismatch are caught, OH accounting.
Game seeds 797xxx only (never the panel, never the smoke deals 900000-900009).
"""
from __future__ import annotations

import copy
import json
import sys
from fractions import Fraction as F
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import joker_order_rule as jor  # noqa: E402
import owner_habits_rule as ohr  # noqa: E402


# ------------------------------------------------------------------------------------------------ 1. pure
def centers():
    import glob
    jackdaw = pytest.importorskip("jackdaw")
    p = glob.glob(str(Path(jackdaw.__file__).parent / "**" / "centers.json"), recursive=True)[0]
    return json.loads(Path(p).read_text())


def test_lists_are_real_jokers_and_frozen():
    c = centers()
    assert len(ohr.XMULT) == 23 == len(set(ohr.XMULT))
    for k in (*ohr.XMULT, *ohr.DECAYING, ohr.BOOTSTRAPS, ohr.CREDIT_CARD):
        assert c[k]["set"] == "Joker", k
    assert all(c[k]["rarity"] != 4 for k in ohr.XMULT)                       # no Legendary
    out = ("j_steel_joker", "j_glass", "j_lucky_cat", "j_vampire", "j_drivers_license", "j_hologram", "j_madness",
           "j_stencil", "j_throwback", "j_caino", "j_yorick", "j_triboulet")
    assert not set(out) & set(ohr.XMULT)
    assert "j_ramen" in ohr.XMULT and "j_selzer" in ohr.DECAYING
    starts = {"j_popcorn": c["j_popcorn"]["config"]["mult"], "j_ice_cream": c["j_ice_cream"]["config"]["extra"]["chips"],
              "j_turtle_bean": c["j_turtle_bean"]["config"]["extra"]["h_size"], "j_selzer": c["j_selzer"]["config"]["extra"]}
    assert {k: s for k, (_, s) in ohr.DECAYING.items()} == starts
    assert jor.VALUES[ohr.BOOTSTRAPS][0] == "plus"                           # Bootstraps is +Mult in AO's table
    assert not ohr.mult_source(jor.BLUEPRINT) and not ohr.mult_source(jor.BRAINSTORM)


def test_config_carries_the_list_hash():
    c = ohr.config()
    assert c["lists_sha256"] == ohr.list_digest() and c["xmult"] == list(ohr.XMULT) and c["buy_and_use"] == "never"
    assert c["ao_values_sha256"] == jor.table_digest()
    json.dumps(c)


def J(key, eternal=False, edition=None, ability=None, sell=3, sid=None):
    return {"center": key, "sort_id": sid or abs(hash((key, eternal, str(edition), str(ability)))) % 10**6,
            "stickers": {"eternal": eternal}, "edition": edition, "ability": ability or {},
            "costs": {"cost": 2 * sell, "sell_cost": sell}}


def test_guard_j_only_mult_source():
    b = [J("j_joker"), J("j_blue_joker"), J("j_blueprint")]
    assert ohr.guarded(b) == {0}                                              # copiers are not sources
    assert ohr.guarded([J("j_joker"), J("j_cavendish")]) == set()
    assert ohr.guarded([J("j_blue_joker", edition={"type": "holo", "holo": True})]) == set()   # editions not counted
    assert ohr.guarded([J("j_bootstraps"), J("j_banner")]) == {0}


def test_skip_m_bootstraps_only_source():
    assert ohr.skip_m([J("j_bootstraps"), J("j_blue_joker")])
    assert not ohr.skip_m([J("j_bootstraps"), J("j_joker")])
    assert not ohr.skip_m([J("j_blue_joker")])


def test_sale_filter_keeps_xmult_eternal_negative_credit_card_and_guard():
    b = [J("j_ramen"), J("j_banner", eternal=True), J("j_banner", edition={"type": "negative", "negative": True}),
         J("j_credit_card"), J("j_joker"), J("j_blue_joker")]
    assert ohr.candidates(b, set(range(6))) == [4, 5]                         # Ramen kept; Ramen is a source, so no J
    b[0] = J("j_banner")
    assert ohr.candidates(b, set(range(6))) == [0, 5]                         # j_joker now the only source: J
    assert ohr.candidates([J("j_joker"), J("j_mad"), J("j_blue_joker")], {0, 2}) == [0, 2]   # sale legality


def test_sale_rank_decaying_first_by_remaining_fraction_then_remove():
    pop = J("j_popcorn", ability={"mult": 16})                               # 0.8
    ice = J("j_ice_cream", ability={"extra": {"chips": 50}})                  # 0.5
    sel = J("j_selzer", ability={"extra": 5})                                # 0.5, right of Ice Cream
    tb = J("j_turtle_bean", ability={"extra": {"h_size": 4}})                # 0.8
    b = [J("j_joker"), pop, ice, sel, tb, J("j_blue_joker")]
    called = []
    assert ohr.choose_sale(b, [1, 2, 3, 4, 5], lambda i: called.append(i) or 0.0) == (2, "decaying")
    assert not called                                                         # no valuation when a decaying joker sells
    assert ohr.remaining_fraction(pop) == F(4, 5) and ohr.remaining_fraction(sel) == F(1, 2)
    vals = {0: 0.3, 1: 0.1, 2: 0.1}
    plain = [J("j_joker"), J("j_banner"), J("j_blue_joker")]
    assert ohr.choose_sale(plain, [0, 1, 2], vals.get) == (1, "remove")      # tie leftmost


def test_tracker_fields():
    t = ohr.Tracker()
    r = ohr.Firing(steps=2, xmult_buys=1, sells=1, log=[{"seed": 1, "kind": "sell"}, {"seed": 1, "kind": "buy_xmult"}])
    r.skips["money"] = 1
    t.add(r)
    t.add(ohr.Firing())
    f = t.row_fields()
    assert set(f) == {f"oh_{k}" for k in ("firings", "changed_firings", "xmult_buys", "sells", "planet_buys",
                                          "planet_uses", "skip_bootstraps", "skip_slots", "skip_money", "skip_guard",
                                          "steps")}
    assert f["oh_firings"] == 2 and f["oh_changed_firings"] == 1 and f["oh_steps"] == 2 and f["oh_skip_money"] == 1
    assert len(t.log) == 2 and list(t.log[0]) == list(ohr.LOG_COLUMNS)


# ------------------------------------------------------------------------------------------------ 2. engine
@pytest.fixture(scope="module")
def eng():
    pytest.importorskip("jackdaw.env.action_space", reason="needs jackdaw 0.2.3")
    import test_rs_support as S
    return S


def _added(g, key, **kw):
    """debug_add `key` into game `g`; the new card's dict (from the jokers or consumables view)."""
    def ids():
        return {c["sort_id"] for a in ("jokers", "consumables") for c in json.loads(g._g.view(a))}  # noqa: SLF001
    before = ids()
    g.debug_add(key, **kw)
    new = [c for a in ("jokers", "consumables") for c in json.loads(g._g.view(a)) if c["sort_id"] not in before]  # noqa: SLF001
    assert len(new) == 1, key
    return copy.deepcopy(new[0])


def state(S, jokers=(), shop=(), consumables=(), dollars=47):
    """The stored Ante 5 shop with its board, consumables and the first shop-row slots replaced: jokers / consumables
    [(key, kw)], shop [(key, cost)]."""
    import test_shop06_af as t6
    base = t6.base_shop(dollars=dollars)
    g = S.game_from_snap(copy.deepcopy(base))
    snap = copy.deepcopy(base)
    snap["areas"]["jokers"] = [_added(g, k, **kw) for k, kw in jokers]
    snap["areas"]["consumables"] = [_added(g, k, **kw) for k, kw in consumables]
    row = snap["areas"]["shop_jokers"]
    assert len(shop) <= len(row)
    for i, (k, cost) in enumerate(shop):
        c = _added(g, k)
        c["costs"] = {"base_cost": cost, "cost": cost, "extra_cost": 0, "sell_cost": max(1, cost // 2)}
        c["added_to_deck"] = False
        row[i] = c
    snap["sim"]["next_sort_id"] = g.to_dict()["sim"]["next_sort_id"]
    return snap


def fire(S, snap):
    from test_shop07_ao import installed
    import rust_shop_state as rs3
    env, rw = installed(S, snap)
    cap0, agent0 = rw.env._inner._max_steps, rw._agent_steps  # noqa: SLF001
    rec = ohr.fire(env, rw, 797001, 0, 1)
    assert rw._agent_steps == agent0 and not rw.scripted                    # noqa: SLF001
    assert rw.env._inner._max_steps == cap0 + rec.steps                     # noqa: SLF001
    assert rw._phase() == "shop" and len(rec.log) == rec.steps == len(rec.trace)   # noqa: SLF001
    d = rs3.snapshot_of(rw.cache).d
    return rec, d, [c["center"] for c in d["areas"]["jokers"]]


NO = {}


def test_engine_buys_the_leftmost_affordable_xmult_once(eng):
    snap = state(eng, jokers=[("j_joker", NO), ("j_blue_joker", NO)], shop=[("j_duo", 5), ("j_trio", 5)])
    rec, d, keys = fire(eng, snap)
    assert keys == ["j_joker", "j_blue_joker", "j_duo"] and rec.xmult_buys == 1 and rec.steps == 1
    assert [c["center"] for c in d["areas"]["shop_jokers"]] == ["j_trio"]
    e = rec.log[0]
    assert e["kind"] == "buy_xmult" and e["dollars_before"] - e["dollars_after"] == 5 and e["blinds_done"] == -1


def test_engine_sell_then_buy_sells_the_decaying_joker(eng):
    board = [("j_joker", NO), ("j_popcorn", NO), ("j_cavendish", NO), ("j_mad", NO), ("j_blue_joker", NO)]
    snap = state(eng, jokers=board, shop=[("j_duo", 8)], dollars=7)
    rec, d, keys = fire(eng, snap)
    assert [e["kind"] for e in rec.log] == ["sell", "buy_xmult"] and rec.sells == 1 and rec.xmult_buys == 1
    assert rec.log[0]["key"] == "j_popcorn" and rec.log[0]["how"] == "decaying"
    assert sorted(keys) == sorted(["j_joker", "j_cavendish", "j_mad", "j_blue_joker", "j_duo"])


def test_engine_sell_then_buy_by_valuation(eng):
    board = [("j_joker", NO), ("j_banner", NO), ("j_cavendish", NO), ("j_mad", NO), ("j_blue_joker", NO)]
    snap = state(eng, jokers=board, shop=[("j_duo", 6)], dollars=30)
    rec, d, keys = fire(eng, snap)
    assert [e["kind"] for e in rec.log] == ["sell", "buy_xmult"] and rec.log[0]["how"] == "remove"
    assert rec.log[0]["key"] != "j_cavendish" and "j_duo" in keys and len(keys) == 5


def test_engine_money_checked_before_the_sale(eng):
    board = [("j_joker", NO), ("j_popcorn", NO), ("j_cavendish", NO), ("j_mad", NO), ("j_blue_joker", NO)]
    snap = state(eng, jokers=board, shop=[("j_duo", 8)], dollars=5)          # 5 + Popcorn's 2 < 8
    rec, d, keys = fire(eng, snap)
    assert rec.steps == 0 and rec.skips["money"] == 1 and len(keys) == 5 and "j_popcorn" in keys


def test_engine_guard_skip_when_no_candidate(eng):
    board = [("j_joker", NO), ("j_blue_joker", {"eternal": True}), ("j_banner", {"eternal": True}),
             ("j_credit_card", NO), ("j_egg", {"eternal": True})]
    snap = state(eng, jokers=board, shop=[("j_duo", 6)], dollars=40)
    rec, d, keys = fire(eng, snap)
    assert rec.steps == 0 and rec.skips["guard"] == 1


def test_engine_skip_m_bootstraps(eng):
    snap = state(eng, jokers=[("j_bootstraps", NO), ("j_blue_joker", NO)], shop=[("j_duo", 5)])
    rec, d, keys = fire(eng, snap)
    assert rec.steps == 0 and rec.skip == "bootstraps" and rec.skips["bootstraps"] == 1


def test_engine_planet_of_the_most_played_hand_bought_and_used(eng):
    snap = state(eng, jokers=[("j_joker", NO)], shop=[("c_mercury", 3), ("c_uranus", 3)])   # Two Pair most played
    lv0 = snap["hands"]["Two Pair"]["level"]
    rec, d, keys = fire(eng, snap)
    assert [e["kind"] for e in rec.log] == ["buy_planet", "use_planet"] and rec.log[0]["key"] == "c_uranus"
    assert d["hands"]["Two Pair"]["level"] == lv0 + 1 and d["areas"]["consumables"] == []
    assert [c["center"] for c in d["areas"]["shop_jokers"]] == ["c_mercury"]
    assert rec.log[0]["bau_legal"] in ("", "0", "1")


def test_engine_planet_skipped_when_consumable_slots_full(eng):
    snap = state(eng, jokers=[("j_joker", NO)], shop=[("c_uranus", 3)], consumables=[("c_mercury", NO), ("c_venus", NO)])
    rec, d, keys = fire(eng, snap)
    assert rec.steps == 0 and rec.skips["slots"] == 1


def test_engine_play_seed_accounting_and_events(eng):
    import rust_scripted_shop as rss
    import test_shop06_af as t6
    from balatro_wrappers import RunWrapper, make_base_env
    snap = state(eng, jokers=[("j_joker", NO), ("j_blue_joker", NO)], shop=[("j_cavendish", 4)])
    rows = {}
    for arm in ("OH", "OHAO", "A", "AO"):
        rw = RunWrapper(make_base_env())
        ev = []
        rows[arm] = (rss.play_seed(t6.Install(rw, snap, eng), t6.PrefModel(rw), rss.ShopController(arm), 797001, ev), ev)
    for arm in ("OH", "OHAO"):
        row, ev = rows[arm]
        assert row["oh_xmult_buys"] >= 1 and row["oh_steps"] == len(row["oh_log"]) >= 1
        assert row["engine_steps"] == row["steps"] == row["agent_steps"] + row["rule_swaps"] + row["oh_steps"]
        assert ev[0]["action"] == "BuyCard" and ev[0]["rule"] == "OH" and ev[1]["action"] == "NextRound"
        assert row["visits"][0]["joker_buys"] >= 1 and row["masked_taken"] == 0
    assert rows["OH"][0]["rule_swaps"] == 0
    a = rows["A"][0]
    assert not [k for k in a if k.startswith("oh_") or k in ("engine_steps", "rule_swaps", "agent_steps")]
    assert not [k for k in rows["AO"][0] if k.startswith("oh_")]


# ------------------------------------------------------------------------------------------------ 3. arms A / AO
def test_arms_and_streams():
    import rust_scripted_shop as rss
    import rust_shop_panel as rsp
    assert rss.ARMS["A"] == dict(scripted=False, money=False) and rss.ARMS["AO"] == dict(scripted=False, money=False, ao=True)
    assert rss.ARMS["OHAO"] == dict(scripted=False, money=False, oh=True, ao=True)
    assert rsp.arm_streams("A") == (*rsp.RECORDER_STREAMS, *rsp.AF_STREAMS)
    assert rsp.arm_streams("AO") == (*rsp.RECORDER_STREAMS, *rsp.AF_STREAMS, "ao_log")
    assert rsp.arm_streams("OHAO") == (*rsp.RECORDER_STREAMS, *rsp.AF_STREAMS, "ao_log", "oh_log")
    res = {"agent": "x", "arm": "A", "rows": [{"seed": 1}], "seconds": 1.0, "events": [], "hand_events": [], "offers": [],
           "ao_log": [], "lh_log": [], "blinds": [], "hands": [], "game_end": [], "af_changes": [], "af_sales": []}
    m = rsp.merge_chunks([res])[0]
    assert "oh_log" not in m and "swap_log" not in m


def test_identities_a_ao_unchanged_and_oh_block(tmp_path):
    pytest.importorskip("jackdaw.env.action_space", reason="needs jackdaw 0.2.3")
    import rust_shop_panel as rsp
    model = tmp_path / "m.zip"
    model.write_bytes(b"model")
    ids = {arm: rsp.identity(str(model), {}, arm) for arm in ("A", "AO", "OH", "OHAO")}
    assert "oh" not in ids["A"] and "oh" not in ids["AO"]
    assert ids["OH"]["oh"] == ohr.config() and {k: v for k, v in ids["OH"].items() if k != "oh"} == ids["A"]
    assert {k: v for k, v in ids["OHAO"].items() if k != "oh"} == ids["AO"]


def _row(seed, blinds, **kw):
    return {"seed": seed, "blinds": blinds, "ante": 3, "won": 0, "steps": 100, "dead_end": 0, "masked_taken": 0,
            "visits": [{"joker_buys": 0, "rerolls": 0, "dollars_in": 10}], "interest": "1", **kw}


def test_summaries_by_flag():
    import rust_shop_panel as rsp
    base = {"agent": "x", "events": [], "hand_events": [], "blinds": [], "hands": [], "game_end": []}
    sa = rsp.summarize({**base, "arm": "A", "rows": [_row(1, 3), _row(2, 4)]})
    assert not [k for k in sa if k.startswith(("oh_", "ao_")) or k == "truncated"]
    so = rsp.summarize({**base, "arm": "AO", "rows": [_row(1, 3, ao_firings=1), _row(2, 4)]})
    assert not [k for k in so if k.startswith("oh_")]
    oh = rsp.summarize({**base, "arm": "OH", "rows": [_row(1, 3, oh_changed_firings=1, oh_steps=2), _row(2, 4)]})
    assert oh["oh_games_changed"] == 1 and oh["oh_steps"] == 2


# ------------------------------------------------------------------------------------------------ 4. check script
def test_gate_29_30_and_verdicts():
    import shop14_check as chk
    assert chk.gate({1: 30, 2: 30, 3: 30}) and not chk.gate({1: 30, 2: 29, 3: 40}) and not chk.gate({1: 30, 2: 30})
    assert chk.verdict(0.01, 0.2, True, 3) == chk.HELPS and chk.verdict(0.01, 0.2, False, 3) == chk.INADEQUATE
    assert chk.verdict(-0.3, -0.01, True, 3) == chk.HURTS and chk.verdict(-0.1, 0.1, True, 3) == chk.NMR


def test_readout_arithmetic_on_synthetic_data():
    import shop14_check as chk
    deals = list(range(300))
    rng = np.random.default_rng(0)
    base = [rng.integers(0, 20, 300).astype(float) for _ in range(3)]
    v = {"AO": base, "A": [b - 1 for b in base], "OHAO": [b + 1 for b in base], "OH": [b.copy() for b in base]}
    R = chk.compute(v, {1: 30, 2: 31, 3: 50}, deals)
    assert R["P"]["D"] == pytest.approx(1.0) and R["P"]["h"] == pytest.approx(0.0) and R["verdict"] == chk.HELPS
    assert R["OH_A"]["D"] == pytest.approx(1.0) and R["AO_OH"]["D"] == pytest.approx(1.0)
    v["OHAO"] = [b + (np.arange(300) % 2) * 2 - 1 for b in base]          # +1 / -1 alternating: mean 0
    R = chk.compute(v, {1: 30, 2: 30, 3: 30}, deals)
    assert R["P"]["D"] == pytest.approx(0.0) and R["verdict"] == chk.NMR
    assert chk.compute(v, {1: 29, 2: 30, 3: 30}, deals)["verdict"] == chk.INADEQUATE


def _blinds(seed, n):
    return [{"seed": seed, "blind_no": i + 1, "ante": i // 3 + 1, "outcome": "beaten", "entry_step": 10 * i} for i in range(n)]


def test_prefix_check_catches_a_planted_mismatch():
    import shop14_check as chk
    ctrl = {"rows": [_row(1, 6), _row(2, 6)], "blinds": _blinds(1, 6) + _blinds(2, 6)}
    new = copy.deepcopy(ctrl)
    new["rows"][1]["oh_steps"] = 1
    new["oh_log"] = [{"seed": 2, "step": 50, "blinds_done": 4, "kind": "buy_xmult"}]
    new["blinds"][-1]["outcome"] = "lost"                                  # after the boundary: allowed
    assert chk.prefix_failures("n", new, ctrl, [1, 2]) == []
    bad = copy.deepcopy(new)
    bad["blinds"][6 + 2]["entry_step"] = 999                                # deal 2, blind 3 < 4: caught
    assert any("deal 2" in b for b in chk.prefix_failures("n", bad, ctrl, [1, 2]))
    bad = copy.deepcopy(new)
    bad["blinds"][5]["outcome"] = "lost"                                    # deal 1 had no OH step: every row
    assert any("deal 1" in b for b in chk.prefix_failures("n", bad, ctrl, [1, 2]))
    bad = copy.deepcopy(new)
    bad["rows"][0]["steps"] = 101                                           # deal 1 game row
    assert any("deal 1" in b and "game row" in b for b in chk.prefix_failures("n", bad, ctrl, [1, 2]))


def test_control_check_catches_a_row_mismatch(monkeypatch):
    import shop14_check as chk
    monkeypatch.setattr(chk, "PANEL", range(1, 3))
    rec = {"rows": [_row(1, 6), _row(2, 6)], "blinds": _blinds(1, 6) + _blinds(2, 6)}
    assert chk.control_failures("c", copy.deepcopy(rec), rec) == []
    bad = copy.deepcopy(rec)
    bad["rows"][1]["blinds"] = 7
    assert [b for b in chk.control_failures("c", bad, rec) if "deal 2" in b and "game row" in b]
    bad = copy.deepcopy(rec)
    bad["blinds"][0]["entry_step"] = 3
    assert [b for b in chk.control_failures("c", bad, rec) if "deal 1" in b and "blind-stream" in b]


def test_oh_accounting_check():
    import shop14_check as chk
    r = _row(1, 6, engine_steps=103, agent_steps=100, rule_swaps=1, ao_swaps=1, ao_firings=1, oh_steps=2, oh_firings=3,
             oh_changed_firings=1, oh_xmult_buys=1, oh_sells=1, oh_planet_buys=0, oh_planet_uses=0)
    r["steps"] = 103
    job = {"arm": "OHAO", "rows": [r], "ao_log": [{"seed": 1}],
           "oh_log": [{"seed": 1, "step": 40, "kind": "sell"}, {"seed": 1, "step": 41, "kind": "buy_xmult"}]}
    assert chk.oh_accounting_failures("n", job) == []
    bad = copy.deepcopy(job)
    bad["oh_log"].pop()
    assert chk.oh_accounting_failures("n", bad)
    bad = copy.deepcopy(job)
    bad["rows"][0]["engine_steps"] = 102
    assert chk.oh_accounting_failures("n", bad)
