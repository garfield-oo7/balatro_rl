"""shop19 AM1 checks (scripts/shop19_aov_check.py) on synthetic results: validity PASS and its failures, the verdict and
route rules, the exposure gate, the readout end to end on a test block, and record's refusals."""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import shop19_aov_check as ac  # noqa: E402
import voucher_rule as vr  # noqa: E402

START, N = 975000, 40


def _row(seed, blinds, redeems=0, keys=("v_grabber",)):
    r = {"seed": seed, "blinds": blinds, "won": int(blinds >= 24), "ante": 1 + blinds // 3, "masked_taken": 0,
         "dead_end": 0, "steps": 100 + redeems, "engine_steps": 100 + redeems, "agent_steps": 98, "rule_swaps": 2,
         "visits": [{"ante": 3, "dollars_in": 20}, {"ante": 5, "dollars_in": 60}]}
    return r


def _job(k, arm, blinds, redeem_every=1):
    ident = {"model_sha256": ac.PINS[k] + "0" * 56, "ao": {"v": 1}, "flags": {"actions": 640}}
    if arm == "AOV":
        ident = {**ident, "aov": vr.CONFIG}
    rows, events, ends = [], [], []
    for i, b in enumerate(blinds):
        s = START + i
        r = _row(s, int(b))
        if arm == "AOV":
            n = 1 if i % redeem_every == 0 else 0
            log = [{"seed": s, "step": 50, "visit": 2, "ante": 5, "key": "v_grabber", "sort_id": 9, "cost": 10,
                    "dollars_before": 60, "dollars_after": 50}] * n
            r.update({"steps": 100 + n, "engine_steps": 100 + n, "aov_redeems": n, "aov_keys": "v_grabber" * n,
                      "aov_missed": 0, "aov_log": log,
                      "aov_seen": [{"seed": s, "visit": 2, "ante": 5, "key": "v_grabber", "sort_id": 9, "cost": 10,
                                    "whitelisted": 1, "affordable": 1, "rule_redeemed": n, "agent_redeemed": 0}]})
            events += [{"seed": s, "ante": 5, "phase": "shop", "action": "RedeemVoucher", "key": "v_grabber",
                        "set": "Voucher", "cost": 10, "dollars": 60, "rule": "AOV"}] * n
        rows.append(r)
        ends.append({"seed": s, "outcome": "lost"})
    return {"agent": ac.agent(k), "arm": arm, "model": f"runs/x/shop13c_s{k}/final.zip", "identity": ident,
            "rows": rows, "events": events, "hand_events": [], "blinds": [], "hands": [], "game_end": ends,
            "ao_log": [], "af_changes": [], "af_sales": [], "offers": [], "offer_log": False, "seconds": 1.0}


def _jobs(delta=1.0, redeem_every=1, seed=0):
    rng = np.random.default_rng(seed)
    out = []
    for k in ac.COPIES:
        ao = rng.integers(5, 20, N)
        aov = np.clip(ao + np.round(delta + rng.normal(0, 1.0, N)), 0, 24)
        out += [_job(k, "AO", ao), _job(k, "AOV", aov, redeem_every)]
    return out


def _write(tmp_path, jobs, name="results.json"):
    p = tmp_path / name
    p.write_text(json.dumps({"thresholds": {"t": 1}, "seed_offset": START, "n": N, "results": jobs}))
    return p


def test_validity_pass_and_failures(tmp_path, capsys):
    p = _write(tmp_path, _jobs())
    v = tmp_path / "v.json"
    assert ac.main(["aov-validity", "--results", str(p), "--json-out", str(v), "--test-block", str(START), str(N)]) == 0
    assert json.loads(v.read_text())["status"] == "PASS"
    bad = _jobs()
    bad[1]["rows"][0]["aov_log"][0] = {**bad[1]["rows"][0]["aov_log"][0], "key": "v_hieroglyph"}
    bad[1]["events"][0]["key"] = "v_hieroglyph"
    bad[3]["rows"][1]["steps"] += 1                                     # accounting
    bad[4]["rows"][2]["masked_taken"] = 1
    bad[5]["identity"] = {**bad[5]["identity"], "aov": {"version": 0}}
    p2 = _write(tmp_path, bad, "bad.json")
    assert ac.main(["aov-validity", "--results", str(p2), "--json-out", str(v), "--test-block", str(START), str(N)]) == 1
    out = capsys.readouterr().out
    assert "excluded key redeemed" in out and "steps 102" in out and "masked_taken 1" in out and "aov block" in out
    missing = _jobs()[:5]
    p3 = _write(tmp_path, missing, "missing.json")
    assert ac.main(["aov-validity", "--results", str(p3), "--json-out", str(v), "--test-block", str(START), str(N)]) == 1


def test_verdict_and_route():
    assert ac.verdict(0.01, 0.2, True) == ac.HELPS and ac.verdict(-0.2, -0.01, True) == ac.HURTS
    assert ac.verdict(-0.05, 0.05, True) == ac.NMR and ac.verdict(0.5, 0.9, False) == ac.NEX
    assert ac.route(ac.HELPS, 0.3, True) == ac.ROUTE_HELPS and ac.route(ac.HELPS, 0.3, None) == ac.ROUTE_PENDING
    assert ac.route(ac.HURTS, -0.1) == ac.ROUTE_HURTS
    assert ac.route(ac.NMR, 0.0999) == ac.ROUTE_LOW and ac.route(ac.NMR, 0.10) == ac.ROUTE_OTHER
    assert ac.route(ac.NEX, 0.5) == ac.ROUTE_OTHER


def _readout(tmp_path, jobs, tag):
    p = _write(tmp_path, jobs, f"r_{tag}.json")
    v = tmp_path / f"v_{tag}.json"
    tb = ["--test-block", str(START), str(N)]
    assert ac.main(["aov-validity", "--results", str(p), "--json-out", str(v), *tb]) == 0
    o = tmp_path / f"o_{tag}.json"
    assert ac.main(["aov-readout", "--validity", str(v), "--results", str(p), "--out", str(o), *tb]) == 0
    return json.loads(o.read_text()), p, v, o


def test_readout_helps_hurts_and_gate(tmp_path, capsys):
    R, p, v, o = _readout(tmp_path, _jobs(delta=1.0), "h")
    V = R["primary"]
    assert R["test_block"] and V["gate"]["met"] and V["verdict"] == ac.HELPS and V["lower"] > 0
    assert R["descriptive"]["1"]["redemptions"] == N and R["descriptive"]["1"]["by_key"] == {"v_grabber": N}
    assert ac.main(["aov-readout", "--validity", str(v), "--results", str(p), "--out", str(o), "--test-block",
                    str(START), str(N)]) == 1                           # never overwritten
    R, *_ = _readout(tmp_path, _jobs(delta=-1.0), "x")
    assert R["primary"]["verdict"] == ac.HURTS
    R, *_ = _readout(tmp_path, _jobs(delta=1.0, redeem_every=3), "g")     # 34% of games with a redemption
    assert not R["primary"]["gate"]["met"] and R["primary"]["verdict"] == ac.NEX
    assert "TEST BLOCK" in capsys.readouterr().out


def test_readout_refuses_changed_results_or_wrong_block(tmp_path, capsys):
    R, p, v, o = _readout(tmp_path, _jobs(), "c")
    p.write_text(p.read_text().replace('"won": 0', '"won": 0 ', 1))
    assert ac.main(["aov-readout", "--validity", str(v), "--results", str(p), "--out", str(tmp_path / "o2.json"),
                    "--test-block", str(START), str(N)]) == 1
    assert ac.main(["aov-readout", "--validity", str(v), "--results", str(p), "--out", str(tmp_path / "o3.json")]) == 1
    assert "NO READOUT" in capsys.readouterr().out


def test_record_refusals(tmp_path, capsys):
    _, p, v, _ = _readout(tmp_path, _jobs(), "r")
    assert ac.main(["record", "--validity", str(v), "--results", str(p), "--test-block", str(START), str(N)]) == 1
    assert ac.main(["record", "--validity", str(v), "--results", str(p), "--data-out", str(ac.PANEL_DATA)]) == 1
    assert ac.main(["record", "--validity", str(v), "--results", str(p), "--data-out", str(tmp_path / "d")]) == 1
    out = capsys.readouterr().out
    assert "never runs on a test block" in out and "panel's data folder" in out and "nothing recorded" in out
    assert not (tmp_path / "d").exists()
