"""shop20 primary (shop20_plan.md sections 3-5 and 9): the production guard on 951000-951799 and shop20_check's pure
parts on synthetic rows (P and its half-width, verdict and route boundaries, exposure, prefix identity, loophole)."""
from __future__ import annotations

import copy
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import rust_scripted_shop as rss  # noqa: E402
import shop20_check as s20  # noqa: E402


# --- the guard -------------------------------------------------------------------------------------------------------
def test_reserved_block_refused_without_the_flag(monkeypatch):
    monkeypatch.delenv(rss.SHOP20_PRODUCTION_ENV, raising=False)
    for s in (951000, 951400, 951799):
        with pytest.raises(SystemExit, match="reserved"):
            rss.check_shop20_deal(s)
        for arm in ("AO", "LH2AO", "LH2AOa4"):
            with pytest.raises(SystemExit, match="reserved"):
                rss.ShopController(arm).start(s)
    for s in (950999, 951800, 976000):
        rss.check_shop20_deal(s)
    monkeypatch.setenv(rss.SHOP20_PRODUCTION_ENV, "1")
    rss.check_shop20_deal(951000)
    rss.ShopController("AO").start(951000)


def test_panel_refuses_the_block(monkeypatch):
    import rust_shop_panel as rsp
    monkeypatch.delenv(rss.SHOP20_PRODUCTION_ENV, raising=False)
    monkeypatch.setattr(sys, "argv", ["x", "--agents", "a", "--arms", "LH2AO", "--seed-offset", "950995", "--seeds", "10"])
    with pytest.raises(SystemExit, match="reserved"):
        rsp.main()
    for extra in (["--arms", "AO", "--seed-offset", "951000", "--seeds", "10"],
                  ["--arms", "LH2AO", "--seed-offset", "951795", "--seeds", "10"],
                  ["--arms", "LH2AO", "--seed-offset", "976000", "--seeds", "10"]):
        monkeypatch.setattr(sys, "argv", ["x", "--agents", "a", "--shop20-production", *extra])
        with pytest.raises(SystemExit, match="shop20-production"):
            rsp.main()
    assert rss.SHOP20_PRODUCTION_ENV not in __import__("os").environ


# --- the readout arithmetic ------------------------------------------------------------------------------------------
def test_primary_by_hand():
    xs, ys = [[1, 2, 3, 4], [2, 2, 2, 2]], [[0, 2, 2, 4], [1, 2, 3, 2]]
    P = s20.primary(xs, ys)
    # per deal copies-mean of (x - y): [1, 0, 0, 0]; mean 0.25; sd (ddof 1) 0.5; half-width 1.96 x 0.5 / 2 = 0.49
    assert P["n"] == 4 and P["P"] == pytest.approx(0.25) and P["sd"] == pytest.approx(0.5)
    assert P["h"] == pytest.approx(0.49) and P["lower"] == pytest.approx(-0.24) and P["upper"] == pytest.approx(0.74)
    assert [c["d"] for c in P["copies"]] == pytest.approx([0.5, 0.0])
    assert (P["copies"][0]["better"], P["copies"][0]["worse"], P["copies"][0]["same"]) == (2, 0, 2)
    assert (P["copies"][1]["better"], P["copies"][1]["worse"], P["copies"][1]["same"]) == (1, 1, 2)


def test_verdict_boundaries():
    assert s20.verdict(0.0, 0.5, True) == s20.NMR                  # 0 is not above 0
    assert s20.verdict(1e-12, 0.5, True) == s20.HELPS
    assert s20.verdict(-0.5, -1e-12, True) == s20.HURTS
    assert s20.verdict(-0.5, 0.0, True) == s20.NMR
    assert s20.verdict(0.2, 0.4, False) == s20.NEX and s20.verdict(-0.4, -0.2, False) == s20.NEX


def test_routes():
    assert s20.route(s20.HELPS, 0.30) == [s20.ROUTE_HELPS, s20.ROUTE_ALWAYS]
    assert s20.route(s20.HELPS, 0.14) == [s20.ROUTE_HELPS, s20.ROUTE_BOUND, s20.ROUTE_ALWAYS]   # both apply
    assert s20.route(s20.NMR, 0.15) == [s20.ROUTE_OTHER, s20.ROUTE_ALWAYS]                       # 0.15 is not below
    assert s20.route(s20.NMR, 0.1499) == [s20.ROUTE_BOUND, s20.ROUTE_ALWAYS]
    assert s20.route(s20.HURTS, -0.1) == [s20.ROUTE_BOUND, s20.ROUTE_ALWAYS]
    assert s20.route(s20.NEX, 0.0) == [s20.ROUTE_NEX]


def test_gate_min_and_blocks():
    assert s20.gate_min(800) == 100 and s20.gate_min(10) == 2
    assert s20.block_of(None, (1, 2, 3)) == range(951000, 951800)
    assert s20.block_of([976000, 10], (1,)) == range(976000, 976010)
    for tb, cp in ((None, (1,)), ([951790, 20], (1,)), ([100290, 20], (1,)), ([976000, 1], (1,))):
        with pytest.raises(s20.Refused):
            s20.block_of(tb, cp)


# --- synthetic games -------------------------------------------------------------------------------------------------
def blind(seed, no, ante, slot, outcome="beaten", chips=500, target=300, end_board="[]"):
    return {"seed": seed, "blind_no": no, "ante": ante, "slot": slot, "blind_index": no,
            "blind_key": "bl_small" if slot == "Small" else "bl_big" if slot == "Big" else "bl_hook", "boss": slot == "Boss",
            "target": target, "entry_step": 10 * no, "entry_dollars": 4, "entry_hands_left": 4, "entry_discards_left": 3,
            "n_jokers_entry": 1, "entry_board": "[]", "end_step": 10 * no + 5, "outcome": outcome, "end_phase": "x",
            "chips": chips, "hands_played": 2, "hands_left": 2, "discards_used": 1, "discards_left": 2,
            "dollars_end": 9, "n_jokers_end": 1, "end_board": end_board}


def game(seed, n_antes_beaten, lost_ante=None):
    """Blind rows: every blind of Antes 1..n beaten, then (lost_ante) a lost Small at that ante."""
    rows, no = [], 0
    for a in range(1, n_antes_beaten + 1):
        for slot in ("Small", "Big", "Boss"):
            no += 1
            rows.append(blind(seed, no, a, slot))
    if lost_ante:
        rows.append(blind(seed, no + 1, lost_ante, "Small", outcome="lost", chips=10))
    return rows


def job(blinds, lh_log=(), rows=None):
    seeds = sorted({b["seed"] for b in blinds})
    rows = rows or [{"seed": s, "blinds": sum(b["outcome"] == "beaten" for b in blinds if b["seed"] == s), "won": 0,
                     "ante": max(b["ante"] for b in blinds if b["seed"] == s)} for s in seeds]
    return {"blinds": list(blinds), "lh_log": list(lh_log), "rows": rows}


def lh(seed, ante, changed=1):
    return {"seed": seed, "ante": ante, "changed": changed}


def test_prefix_identity():
    ref = job(game(1, 4, 5) + game(2, 2, 3), [lh(1, 5)])
    new = job(game(1, 4, 5) + game(2, 2, 3), [lh(1, 4), lh(1, 5)])
    bad, summ = s20.prefix_failures("c", ref, new, [1, 2])
    assert bad == [] and summ["reached_ante4"] == 1 and summ["ended_before_ante4"] == 1
    n2 = copy.deepcopy(new)                       # the first Ante 4 blind's END fields may differ (LH played it)
    b4 = next(b for b in n2["blinds"] if b["seed"] == 1 and b["ante"] == 4)
    b4.update(chips=1, end_board="[x]", outcome="lost")
    assert s20.prefix_failures("c", ref, n2, [1, 2])[0] == []
    n3 = copy.deepcopy(new)                       # ... its ENTRY fields may not
    next(b for b in n3["blinds"] if b["seed"] == 1 and b["ante"] == 4)["entry_dollars"] = 5
    assert any("entry fields" in x for x in s20.prefix_failures("c", ref, n3, [1, 2])[0])
    n4 = copy.deepcopy(new)                       # any field of an Ante 1-3 row, the end board included
    next(b for b in n4["blinds"] if b["seed"] == 1 and b["ante"] == 3)["end_board"] = "[y]"
    assert any("Ante 1-3" in x for x in s20.prefix_failures("c", ref, n4, [1, 2])[0])
    n5 = copy.deepcopy(new)                       # a missing row
    n5["blinds"] = [b for b in n5["blinds"] if not (b["seed"] == 2 and b["blind_no"] == 7)]
    assert s20.prefix_failures("c", ref, n5, [1, 2])[0]
    n6 = copy.deepcopy(new)                       # an LH row in a game that ended before Ante 4
    n6["lh_log"].append(lh(2, 3))
    assert len(s20.prefix_failures("c", ref, n6, [1, 2])[0]) == 2   # ended-early with LH rows; LH before Ante 4


def test_exposure_counts_distinct_games():
    j = job(game(1, 4) + game(2, 4) + game(3, 4), [lh(1, 4), lh(1, 4), lh(2, 4, 0), lh(2, 5), lh(3, 4, 0), lh(3, 4)])
    assert s20.exposure(j) == 2


def test_loophole():
    j = job(game(1, 4, 5))
    assert s20.loophole_failures("c", j) == []
    j["rows"][0]["blinds"] = 13
    assert s20.loophole_failures("c", j)
    w = job(game(2, 8))
    assert w["rows"][0]["blinds"] == 24 and s20.loophole_failures("c", w)     # 24 without a win
    w["rows"][0]["won"] = 1
    assert s20.loophole_failures("c", w) == []
    x = job(game(3, 4, 5))
    x["rows"][0]["won"] = 1
    assert s20.loophole_failures("c", x)                                         # a win below 24
    saved = job(game(4, 1) + [blind(4, 4, 2, "Small", chips=10, target=300)])
    assert s20.mr_bones(saved) == 1
