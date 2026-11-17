"""shop17 check script (scripts/shop17_check.py): the new checks only, on synthetic inputs (plan
notes/decisions/rust_port/shop17_plan.md sections 4-6; Sol plan r1 should-fixes 1-4).

1. Equality: hand / event / AO-log rows through Ante 4 and every stream of an early-ending game (a planted mismatch
   fails, a difference from Ante 5 passes); the AO rerun's hand rows against the record.
2. LH scope (the automatic loophole checks) and the identity rule (minus lh = AO; minus model = shop11; lh = E11).
3. The primary: copies-mean arithmetic at z 1.96, the gate at 29 / 30, the verdicts.
4. The two decisions from unrounded endpoints, boundary cases; the forecast; the blocks, the record plan and the
   non-panel guard; the endings readout.
Synthetic deals only (no engine, no game played).
"""
from __future__ import annotations

import copy
import math
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import shop17_check as c  # noqa: E402

DEALS = range(800_000, 800_003)


def game(seed: int, last_ante: int, lh_rows: int = 0) -> dict:
    """One synthetic game's streams: two blinds per ante up to last_ante, one hand and one event per blind."""
    blinds, hands, events = [], [], []
    for a in range(1, last_ante + 1):
        for slot in ("Small", "Big"):
            no = len(blinds) + 1
            blinds.append({"seed": seed, "blind_no": no, "ante": a, "slot": slot, "outcome": "beaten", "blind_key": "bl_small",
                           "discards_left": 0, "entry_board": "[]", "end_board": "[]"})
            hands.append({"seed": seed, "blind_no": no, "ante": a, "step": 3 * no, "null": 0, "hand_type": "Pair",
                          "total": 100 * no})
            events.append({"seed": seed, "ante": a, "phase": "shop", "action": "BuyCard", "key": "j_joker", "dollars": no})
    blinds[-1]["outcome"] = "lost"
    blinds[-1]["blind_key"] = "bl_needle"
    blinds[-1]["discards_left"] = 2
    lh_log = [{"seed": seed, "step": 100 + i, "ante": 5, "net_type": 0, "lh_type": 1, "changed": 1, "n_face_down": 0,
               "seconds": 1.0} for i in range(lh_rows)]
    row = {"seed": seed, "ante": last_ante, "blinds": len(blinds) - 1, "won": 0, "steps": 10 * len(blinds),
           "masked_taken": 0, "dead_end": 0, "visits": [{"ante": a, "dollars_in": 10 * a} for a in range(1, last_ante + 1)]}
    return {"row": row, "blinds": blinds, "hands": hands, "events": events, "hand_events": [], "ao_log": [],
            "game_end": [{"seed": seed, "outcome": "lost", "ante": last_ante}], "lh_log": lh_log}


def job(arm: str, games: list[dict], lh: bool = False) -> dict:
    j = {"agent": c.agent(1), "arm": arm, "rows": [], "lh_log": [], "seconds": 1.0}
    for k in ("blinds", "hands", "events", "hand_events", "ao_log", "game_end"):
        j[k] = []
    for g in games:
        r = dict(g["row"])
        if lh:
            n = len(g["lh_log"])
            r.update(lh_decisions=n, lh_replaced=n, lh_changed=sum(e["changed"] for e in g["lh_log"]), lh_face_down=0,
                     lh_stepped_aside=0)
            j["lh_log"] += g["lh_log"]
        j["rows"].append(r)
        for k in ("blinds", "hands", "events", "hand_events", "ao_log", "game_end"):
            j[k] += g[k]
    return j


def pair(last=(6, 3, 7)):
    ao = job("AO", [game(s, a) for s, a in zip(DEALS, last)])
    lh = job("LH2AO", [game(s, a, lh_rows=2 if a >= 5 else 0) for s, a in zip(DEALS, last)], lh=True)
    return lh, ao


# ------------------------------------------------------------------------------------------------ 1. equality
def test_early_streams_equal_pass():
    lh, ao = pair()
    assert c.stream_early_failures("x", lh, ao, DEALS) == []
    assert c.early_all_failures("x", lh, ao, DEALS) == []


@pytest.mark.parametrize("key", ["hands", "events", "ao_log"])
def test_early_stream_mismatch_at_ante_3_fails(key):
    lh, ao = pair()
    if key == "ao_log":
        lh["ao_log"].append({"seed": DEALS[0], "ante": 3, "step": 5})
    else:
        next(r for r in lh[key] if r["seed"] == DEALS[0] and r["ante"] == 3)["dollars" if key == "events" else "total"] += 1
    bad = c.stream_early_failures("x", lh, ao, DEALS)
    assert len(bad) == 1 and key in bad[0] and str(DEALS[0]) in bad[0]


def test_difference_from_ante_5_passes():
    lh, ao = pair()
    next(r for r in lh["hands"] if r["seed"] == DEALS[0] and r["ante"] == 5)["total"] += 1
    next(r for r in lh["events"] if r["seed"] == DEALS[0] and r["ante"] == 6)["dollars"] += 1
    assert c.stream_early_failures("x", lh, ao, DEALS) == []


def test_early_ending_game_equal_throughout():
    lh, ao = pair()
    lh["game_end"][1] = {**lh["game_end"][1], "outcome": "won"}           # deal DEALS[1] ends at Ante 3
    bad = c.stream_early_failures("x", lh, ao, DEALS)
    assert any("ended by Ante 4" in b and "game_end" in b for b in bad)
    lh, ao = pair()
    lh["lh_log"].append({"seed": DEALS[1], "step": 1, "ante": 5, "net_type": 0, "lh_type": 0, "changed": 0,
                         "n_face_down": 0})
    assert any("LH log rows" in b for b in c.stream_early_failures("x", lh, ao, DEALS))


def test_hands_against_record():
    _, ao = pair()
    rec = copy.deepcopy(ao)
    assert c.hands_failures("AO", ao, rec, DEALS) == []
    rec["hands"][0]["total"] += 1
    assert len(c.hands_failures("AO", ao, rec, DEALS)) == 1
    rec = copy.deepcopy(ao)
    rec["hands"] = [h for h in rec["hands"] if h["seed"] != DEALS[2]]
    assert any("no hand rows" in b for b in c.hands_failures("AO", ao, rec, DEALS))


# ------------------------------------------------------------------------------------------------ 2. scope, identity
def test_lh_scope():
    lh, _ = pair()
    assert c.lh_scope_failures("x", lh) == []
    for field, value, word in (("ante", 4, "Ante 4"), ("lh_type", 2, "action types"), ("n_face_down", 1, "face-down")):
        bad_job = copy.deepcopy(lh)
        bad_job["lh_log"][0][field] = value
        assert any(word in b for b in c.lh_scope_failures("x", bad_job)), field
    bad_job = copy.deepcopy(lh)
    bad_job["rows"][0]["lh_decisions"] += 1
    assert any("lh_decisions" in b for b in c.lh_scope_failures("x", bad_job))
    bad_job = copy.deepcopy(lh)
    bad_job["rows"][0]["lh_changed"] -= 1
    assert any("lh_changed" in b for b in c.lh_scope_failures("x", bad_job))


def test_identity_rule():
    lhb = {"version": 2, "depth": 2}
    ao = {"model_sha256": "m13", "engine": {"v": 1}, "ao": {"version": 1}}
    ident = {**ao, "lh": lhb}
    ref = {"engine": {"v": 1}, "ao": {"version": 1}, "lh": lhb}           # shop11's, minus model_sha256
    assert c.lh_identity_failures("x", ident, ao, ref, lhb) == []
    assert c.lh_identity_failures("x", {**ident, "extra": 1}, ao, ref, lhb) != []
    assert any("E11" in b for b in c.lh_identity_failures("x", {**ident, "lh": {"version": 3}}, ao, ref, lhb))
    assert any("shop11" in b for b in c.lh_identity_failures("x", ident, ao, {**ref, "engine": {"v": 2}}, lhb))
    assert c.lh_identity_failures("x", ao, ao, ref, lhb) == ["x: identity has no lh block"]


def test_shop11_reference_and_e11():
    base = {"engine": 1, "lh": {"version": 2}}
    jobs = [{"agent": f"shop10v_s{k}+ov2", "arm": "LH2AO", "identity": {**base, "model_sha256": str(k)}} for k in (1, 2, 3)]
    assert c.shop11_reference(jobs) == base
    jobs[2]["identity"]["engine"] = 2
    with pytest.raises(c.Refused):
        c.shop11_reference(jobs)
    assert c.e11_lh_block()["version"] == 2                                # the committed shop11 E11.json


# ------------------------------------------------------------------------------------------------ 3. primary
def test_primary_arithmetic_and_gate():
    rng = np.random.default_rng(797_017)
    deals = list(range(300))
    x = [rng.integers(8, 20, 300).astype(float) for _ in range(3)]
    y = [a - rng.integers(-1, 3, 300) for a in x]
    P = c.primary(x, y, {1: 30, 2: 30, 3: 30}, deals)
    d = np.mean([a - b for a, b in zip(x, y)], 0)
    assert P["D"] == pytest.approx(d.mean())
    assert P["h"] == pytest.approx(1.96 * d.std(ddof=1) / math.sqrt(300))
    assert P["gate"]["met"] and P["verdict"] == c.HELPS
    assert c.primary(x, y, {1: 30, 2: 29, 3: 30}, deals)["verdict"] == c.INADEQUATE
    assert c.primary(y, x, {1: 30, 2: 30, 3: 30}, deals)["verdict"] == c.HURTS
    assert c.primary(x, x, {1: 30, 2: 30, 3: 30}, deals)["verdict"] == c.NMR


# ------------------------------------------------------------------------------------------------ 4. decisions etc.
def R(block, lower, verdict=c.HELPS, met=True, valid=True):
    return {"valid": valid, "block": block, "primary": {"lower": lower, "verdict": verdict, "gate": {"met": met}}}


@pytest.mark.parametrize("panel, clean, conf, cclean, trig, teach", [
    (R("panel", 0.17), True, R("confirmation", 1e-12), True, True, True),
    (R("panel", 0.17 - 1e-12), True, R("confirmation", 0.5), True, True, False),    # below 0.17 unrounded
    (R("panel", 0.05), True, None, False, True, False),                               # trigger on any valid HELPS
    (R("panel", 0.30), False, R("confirmation", 0.5), True, False, False),            # loophole review pending
    (R("panel", 0.30, met=False, verdict=c.INADEQUATE), True, None, False, False, False),
    (R("panel", 0.30, valid=False), True, None, False, False, False),
    (R("panel", -0.1, verdict=c.NMR), True, None, False, False, False),
    (R("panel", 0.30), True, R("confirmation", 0.0, verdict=c.NMR), True, True, False),
    (R("panel", 0.30), True, R("confirmation", 0.2), False, True, False),             # confirmation review pending
    (R("panel", 0.30), True, R("confirmation", 0.2, met=False), True, True, False),
    (R("panel", 0.30), True, R("panel", 0.2), True, True, False),                     # a panel readout is no confirmation
])
def test_decisions(panel, clean, conf, cclean, trig, teach):
    d = c.decisions(panel, clean, conf, cclean)
    assert d["confirmation_trigger"] is trig and d["teacher_eligible"] is teach


def test_forecast():
    D = np.array([0.0, 1.0, 2.0, 3.0])
    f = c.forecast(D)
    assert f["sd"] == pytest.approx(np.std(D, ddof=1))
    assert f["forecast_half_width_95"] == pytest.approx(1.96 * np.std(D, ddof=1) / math.sqrt(300))


def test_blocks_record_plan_and_nonpanel():
    assert c.block_of(100_000) == c.PANEL and c.block_of(910_000) == c.CONFIRM
    with pytest.raises(c.Refused):
        c.block_of(900_000)
    assert c.record_plan(c.PANEL, c.PANEL_DATA) == ("LH2AO",)
    with pytest.raises(c.Refused):
        c.record_plan(c.CONFIRM, c.PANEL_DATA)
    assert c.record_plan(c.CONFIRM, ROOT / "data" / "elsewhere") == ("LH2AO", "AO")
    assert c.nonpanel({"seed_offset": 900_500, "n": 4}) == range(900_500, 900_504)
    for off, n in ((100_000, 10), (910_000, 4), (909_990, 20)):
        with pytest.raises(c.Refused):
            c.nonpanel({"seed_offset": off, "n": n})


def test_endings():
    _, ao = pair()
    e = c.endings(ao, DEALS)
    assert e["losses"] == 3 and e["losses_needle_wall"] == 3 and e["losses_discard_unused"] == 3
    assert e["final_blind"] == {"A3 Big": 1, "A6 Big": 1, "A7 Big": 1}
    assert e["ante6_shop_visits"] == 3 and e["ante6_dollars_mean"] == pytest.approx((60 + 60 + 70) / 3)
    assert c.final_blind([{"blind_no": 1, "outcome": "beaten", "ante": 8, "slot": "Boss"}], 1) == "WIN"


# ------------------------------------------------------------------------------------------------ 5. whole pipelines
def six_jobs(deals, last=(6, 3, 7)):
    jobs = []
    for k in c.COPIES:
        lh, ao = pair(last)
        for j in (lh, ao):
            j["agent"] = c.agent(k)
            j["identity"] = {"model_sha256": f"m{k}", **({"lh": {"version": 2}} if j is lh else {})}
            for r in j["rows"]:
                r.update(engine_steps=r["steps"], agent_steps=r["steps"], rule_swaps=0, ao_swaps=0, ao_firings=0)
            for key in ("rows", "blinds", "hands", "events", "game_end", "lh_log"):
                for r in j[key]:
                    r["seed"] = deals[DEALS.index(r["seed"])]
        jobs += [lh, ao]
    return jobs


def test_validity_readout_calibration_pipelines():
    deals = range(900_500, 900_503)
    jobs = six_jobs(deals)
    expected = {c.sc.cell_name(j["agent"], j["arm"]): j["identity"] for j in jobs}
    out = {"cells": {}}
    V, lines = c.validity_doc(jobs, deals, None, expected, out, {"version": 2})
    assert V["status"] == "PASS", lines
    cells = {c.sc.cell_name(j["agent"], j["arm"]): j for j in jobs}
    xj = {k: cells[c.cell(k, "LH2AO")] for k in c.COPIES}
    yj = {k: cells[c.cell(k, "AO")] for k in c.COPIES}
    R = c.assemble(xj, yj, list(deals), "AO (rerun)")
    R.update(block="confirmation", deals=[deals.start, deals.stop - 1], caveat="x", valid=True,
             diagnostics={c.cell(k, "LH2AO"): c.s11.diagnostics(xj[k]) for k in c.COPIES})
    assert R["primary"]["D"] == 0 and R["primary"]["gate"]["met"] is False   # 2 changed games per copy (< 30)
    assert R["antes_1_4"]["deals_differing"] == 0
    assert any("VERDICT C" in ln for ln in c.text(R))
    bad = copy.deepcopy(jobs)
    bad[0]["hands"][0]["total"] += 1                                         # copy 1 LH2AO, Ante 1 hand
    V2, _ = c.validity_doc(bad, deals, None, expected, {"cells": {}}, {"version": 2})
    assert V2["status"] == "INVALID RUN"
    C, lines, fails = c.calibration({"seed_offset": deals.start, "n": len(deals), "results": jobs})
    assert not fails, lines
    assert C["copies"]["1"]["changed_games"] == 2 and C["forecast"]["sd"] == 0
