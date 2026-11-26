"""shop11 (notes/decisions/rust_port/shop11_plan.md section 4): the LH2AO arm and the flag keying in rust_shop_panel
(arms A, AO, LH, LH2 unchanged), scripts/shop11_check.py's accounting, Ante 1-4 check, validity / readout binding, the
readout arithmetic, the exposure gate and the verdict boundaries. Synthetic data only; the identity test hashes a temp
file as the model (engine provenance only, no game)."""
from __future__ import annotations

import hashlib
import json
import math
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import raw_files as rf  # noqa: E402
import rust_scripted_shop as rss  # noqa: E402
import rust_shop_panel as rsp  # noqa: E402
import shop09_check as sc  # noqa: E402
import shop11_check as s11  # noqa: E402

PANEL = list(range(100_000, 100_300))

# ------------------------------------------------------------------------------------------------ arm and keying
BASE_KEYS = ["agent", "arm", "n", "mean_blinds", "blinds_ci95", "wins", "mean_steps", "visits", "joker_buys_per_visit",
             "rerolls_per_visit", "dollars_at_entry", "interest_per_round", "ante_hist", "masked_taken", "dead_ends",
             "hand_phase_events", "blind_rows", "hand_rows"]
AO_KEYS = ["ao_firings", "ao_changing_firings", "ao_swaps", "ao_unreadable", "ao_noop_lt2", "ao_noop_gt6",
           "ao_noop_pinned", "ao_noop_dagger", "ao_noop_baseball"]
SHARED = ["ao_games_changed", "truncated"]
LH_KEYS = ["lh_decisions", "lh_replaced", "lh_changed", "lh_face_down"]
SCORE = [f"score_{k}" for k in rss.SCORE_CHECK]
WANT_KEYS = {"A": BASE_KEYS + SCORE, "AO": BASE_KEYS + AO_KEYS + SHARED + SCORE,
             "LH": BASE_KEYS + SHARED + LH_KEYS + SCORE, "LH2": BASE_KEYS + SHARED + LH_KEYS + ["lh_stepped_aside"] + SCORE,
             "LH2AO": BASE_KEYS + AO_KEYS + SHARED + LH_KEYS + ["lh_stepped_aside"] + SCORE}


def test_lh2ao_arm_flags():
    assert rss.ARMS["LH2AO"] == dict(scripted=False, money=False, lh=2, ao=True)
    assert rss.ARMS["LH2"] == dict(scripted=False, money=False, lh=2)
    assert rss.ARMS["AO"] == dict(scripted=False, money=False, ao=True)


def _res(arm: str) -> dict:
    row = {"seed": 1, "blinds": 5, "won": 0, "steps": 100, "ante": 2, "masked_taken": 0, "dead_end": 0, "interest": "1 2",
           "visits": [{"joker_buys": 1, "rerolls": 0, "dollars_in": 4}]}
    return {"agent": "x", "arm": arm, "rows": [row, {**row, "seed": 2}], "hand_events": [], "game_end": []}


@pytest.mark.parametrize("arm", ["A", "AO", "LH", "LH2", "LH2AO"])
def test_summary_keys_by_flag(arm):
    assert list(rsp.summarize(_res(arm))) == WANT_KEYS[arm]


def test_arm_streams_by_flag():
    assert rsp.arm_streams("A") == (*rsp.RECORDER_STREAMS, *rsp.AF_STREAMS)
    assert rsp.arm_streams("AO") == (*rsp.RECORDER_STREAMS, *rsp.AF_STREAMS, "ao_log")
    assert rsp.arm_streams("LH2") == (*rsp.RECORDER_STREAMS, *rsp.AF_STREAMS, "lh_log")
    assert rsp.arm_streams("LH2AO") == (*rsp.RECORDER_STREAMS, *rsp.AF_STREAMS, "ao_log", "lh_log")


def test_identities_by_arm(tmp_path):
    pytest.importorskip("jackdaw")
    import lookahead_hand_rule as lhr
    m = tmp_path / "model.zip"
    m.write_bytes(b"not a model")
    flags = {"actions": 640, "honest_menu": True}
    ids = {arm: rsp.identity(str(m), flags, arm) for arm in ("A", "AO", "LH2", "LH2AO")}
    assert "ao" not in ids["A"] and "lh" not in ids["A"]
    assert "ao" in ids["AO"] and "lh" not in ids["AO"]
    assert ids["LH2"]["lh"] == lhr.config_v2() and "ao" not in ids["LH2"]
    assert s11.strip_lh(ids["LH2"]) == ids["A"]
    assert s11.strip_lh(ids["LH2AO"]) == ids["AO"]
    assert {k: v for k, v in ids["LH2AO"].items() if k != "ao"} == ids["LH2"]


def test_record_exports_both_logs_for_lh2ao(tmp_path):
    pytest.importorskip("jackdaw")
    rows = [{"seed": s, "blinds": 3, "ante": 1, "won": 0, "steps": 10, "visits": [], "masked_taken": 0, "dead_end": 0,
             "interest": ""} for s in (1, 2)]
    res = {"agent": "x", "arm": "LH2AO", "model": "m.zip", "identity": {"model_sha256": "0" * 64, "flags": {}},
           "rows": rows, "events": [], "hand_events": [], "offers": [], **{k: [] for k in rsp.STREAMS},
           "ao_log": [{"seed": 1, "step": 3}], "lh_log": [{"seed": 2, "step": 5}]}
    rsp.record([res], {}, "t", out=tmp_path)
    d = tmp_path / "shop_baseline" / "x+shopLH2AO"
    assert rf.read_bytes(d / "ao_firings.csv").count(b"\n") == 2
    assert rf.read_bytes(d / "lh_decisions.csv").count(b"\n") == 2


# ------------------------------------------------------------------------------------------------ synthetic jobs
def blind_rows(seed: int, antes: int) -> list[dict]:
    return [{"seed": seed, "blind_no": 3 * (a - 1) + i, "ante": a, "slot": "SBB"[i - 1], "outcome": "beaten",
             "entry_step": 10 * a + i, "chips": 100 * a} for a in range(1, antes + 1) for i in (1, 2, 3)]


def job(arm: str, k: int, final_ante: dict[int, int] | None = None, blinds: dict[int, int] | None = None,
        lh_changed: int = 1) -> dict:
    """A results.json job of shop10v_sK+ov2 on `arm` over the panel; each deal ends in final_ante (default 6)."""
    final_ante = final_ante or {}
    rows, br, ends, log = [], [], [], []
    for s in PANEL:
        fa = final_ante.get(s, 6)
        b = (blinds or {}).get(s, 3 * (fa - 1))
        r = {"seed": s, "blinds": b, "ante": fa, "won": int(b >= 24), "steps": 200, "masked_taken": 0, "dead_end": 0,
             "visits": [], "exposure_decisions": 7}
        if rss.ARMS[arm].get("ao"):
            r.update(engine_steps=200, agent_steps=198, rule_swaps=2, ao_swaps=2, ao_firings=1, ao_changing_firings=1)
            log.append({"seed": s, "ante": 3, "reason": "", "swaps": 2})
        if rss.ARMS[arm].get("lh"):
            r.update(lh_decisions=4 if fa > 4 else 0, lh_replaced=0, lh_changed=lh_changed if fa > 4 else 0,
                     lh_face_down=0, lh_stepped_aside=0)
            r.setdefault("agent_steps", 200)
        rows.append(r)
        br += blind_rows(s, fa)
        ends.append({"seed": s, "outcome": "lost"})
    ident = {"model_sha256": f"m{k}", "obs": {"v2_digest": "d"}, **({"ao": {"v": 1}} if rss.ARMS[arm].get("ao") else {}),
             **({"lh": {"v": 2}} if rss.ARMS[arm].get("lh") else {})}
    return {"agent": s11.agent(k), "arm": arm, "rows": rows, "blinds": br, "game_end": ends, "ao_log": log,
            "events": [{"action": "Buy"}], "hand_events": [], "identity": ident, "seconds": 1.0}


def test_accounting_by_flag():
    assert s11.accounting_failures("x", job("LH2AO", 1), range(100_000, 100_300)) == []
    assert s11.accounting_failures("x", job("LH2", 1), range(100_000, 100_300)) == []
    j = job("LH2AO", 1)
    j["rows"][0]["agent_steps"] = 200                      # steps != agent_steps + rule_swaps
    assert any("steps 200" in f for f in s11.accounting_failures("x", j, range(100_000, 100_300)))
    j = job("LH2", 1)
    j["rows"][5]["agent_steps"] = 199
    assert any("LH agent steps" in f for f in s11.accounting_failures("x", j, range(100_000, 100_300)))
    j = job("LH2", 1)
    j["rows"].pop()
    assert any("missing deals" in f for f in s11.accounting_failures("x", j, range(100_000, 100_300)))


def test_ante_check_passes_on_equal_streams_and_catches_a_planted_mismatch():
    deals = range(100_000, 100_300)
    base, new = job("A", 1), job("LH2", 1)
    assert s11.early_failures("x", new, base, deals) == []
    new["blinds"][40]["chips"] = 1                         # one field of one Ante 1-4 row
    bad = s11.early_failures("x", new, base, deals)
    assert len(bad) == 1 and "chips" in bad[0]
    new = job("LH2", 1)
    new["blinds"] = [r for r in new["blinds"] if r["seed"] != 100_007]   # a deal missing from the stream
    assert any("100007" in f and "no Ante" in f for f in s11.early_failures("x", new, base, deals))
    new = job("LH2", 1)                                    # Ante 5+ rows may differ
    for r in new["blinds"]:
        if r["ante"] == 5:
            r["chips"] = 1
    assert s11.early_failures("x", new, base, deals) == []


def test_ante_check_game_rows_of_early_games():
    deals = range(100_000, 100_300)
    fa = {100_003: 3}
    base, new = job("A", 1, fa), job("LH2", 1, fa)
    assert s11.early_failures("x", new, base, deals) == []
    new["rows"][3]["steps"] = 201                          # a base field differs in an early-ending game
    assert any("game row differs" in f and "steps" in f for f in s11.early_failures("x", new, base, deals))
    new = job("LH2", 1, fa)
    new["rows"][3]["lh_decisions"] = 1                     # LH acted in a game that ended by Ante 4
    assert any("LH counters" in f for f in s11.early_failures("x", new, base, deals))
    new = job("LH2", 1, fa)
    new["rows"][4]["steps"] = 999                          # a late game's row may differ
    assert s11.early_failures("x", new, base, deals) == []


# ------------------------------------------------------------------------------------------------ readout arithmetic
def test_gate_threshold():
    assert s11.gate({1: 30, 2: 30, 3: 30})
    assert not s11.gate({1: 30, 2: 29, 3: 30})
    assert not s11.gate({1: 30, 2: 30})


def test_verdict_boundaries():
    assert s11.verdict(0.0, 1.0, True, 3) == s11.NMR       # lower end exactly 0 is not HELPS
    assert s11.verdict(1e-12, 1.0, True, 3) == s11.HELPS
    assert s11.verdict(0.5, 1.0, True, 2) == s11.NMR
    assert s11.verdict(0.5, 1.0, False, 3) == s11.INADEQUATE
    assert s11.verdict(-1.0, -1e-12, True, 3) == s11.HURTS
    assert s11.verdict(-1.0, 0.0, True, 3) == s11.NMR
    assert s11.verdict(-1.0, -0.5, False, 3) == s11.INADEQUATE


def test_readout_arithmetic():
    rng = np.random.default_rng(0)
    n = 50
    deals = list(range(n))
    v = {arm: [rng.integers(0, 25, n).astype(float) for _ in range(3)] for arm in ("A", "AO", "LH2", "LH2AO")}
    R = s11.compute(v, {1: 30, 2: 31, 3: 40}, deals)
    p = np.mean([v["LH2AO"][i] - v["AO"][i] for i in range(3)], 0)
    la = np.mean([v["LH2"][i] - v["A"][i] for i in range(3)], 0)
    i_vec = p - la                                          # I == P - L_A per deal
    h = 1.96 * float(np.std(i_vec, ddof=1)) / math.sqrt(n)
    assert R["I"]["D"] == pytest.approx(float(i_vec.mean()))
    assert R["I"]["h"] == pytest.approx(h)
    assert R["P"]["D"] == pytest.approx(float(p.mean()))
    assert R["P"]["h"] == pytest.approx(1.96 * float(np.std(p, ddof=1)) / math.sqrt(n))
    assert R["gate"]["met"]


def test_ci_hand_computation():
    deals = list(range(5))
    z = np.zeros(5)
    v = {"A": [z] * 3, "AO": [z] * 3, "LH2": [z] * 3, "LH2AO": [np.array([1., 2., 3., 4., 5.])] * 3}
    R = s11.compute(v, {1: 30, 2: 30, 3: 30}, deals)
    assert R["P"]["D"] == pytest.approx(3.0)
    assert R["P"]["h"] == pytest.approx(1.96 * math.sqrt(2.5) / math.sqrt(5))   # 1.3859...
    assert R["P"]["h"] == pytest.approx(1.38590, abs=1e-4)
    assert R["verdict"] == s11.HELPS
    c1 = R["P"]["copies"][0]
    assert (c1["better"], c1["worse"], c1["same"]) == (5, 0, 0)
    i1 = R["I"]["copies"][0]                                # I per copy = LH2AO - AO - LH2 + A = P here
    assert (i1["better"], i1["worse"], i1["same"]) == (5, 0, 0) and i1["d"] == pytest.approx(3.0)


# ------------------------------------------------------------------------------------------------ validity and binding
@pytest.fixture
def world(tmp_path, monkeypatch):
    shop10 = {"results": [job(arm, k) for k in (1, 2, 3) for arm in ("A", "AO")]}
    s10p = tmp_path / "shop10.json"
    s10p.write_text(json.dumps(shop10))
    pin = tmp_path / "results.sha256"
    pin.write_text(f"{hashlib.sha256(s10p.read_bytes()).hexdigest()}  /elsewhere/results.json\n")
    monkeypatch.setattr(s11, "RESULTS_PIN", pin)
    files = []
    for arm in s11.NEW_ARMS:
        f = tmp_path / f"r_{arm}.json"
        f.write_text(json.dumps({"thresholds": {}, "seed_offset": 100_000, "n": 300,
                                 "results": [job(arm, k) for k in (1, 2, 3)]}))
        files.append(str(f))
    e = tmp_path / "E11.json"
    e.write_text(json.dumps({"tool": s11.EXPECTED_TOOL, "cells": {
        s11.cell(k, arm): job(arm, k)["identity"] for k in (1, 2, 3) for arm in s11.NEW_ARMS}}))
    return SimpleNamespace(tmp=tmp_path, s10=str(s10p), files=files, e=str(e))


def run(w, cmd, *extra):
    return s11.main([cmd, *extra, "--shop10-results", w.s10])


def test_validity_pass_and_readout(world, capsys):
    v = str(world.tmp / "V.json")
    assert run(world, "validity", "--expected", world.e, "--results", *world.files, "--json-out", v) == 0
    assert json.loads(Path(v).read_text())["status"] == "PASS"
    out = world.tmp / "R.json"
    assert run(world, "readout", "--validity", v, "--results", *world.files, "--out", str(out)) == 0
    R = json.loads(out.read_text())
    assert R["verdict"] == s11.NMR and R["P"]["D"] == 0     # identical blinds: D 0, h 0 -> lower 0 is not HELPS
    assert R["gate"]["changed_games"] == {"1": 300, "2": 300, "3": 300}


def test_validity_fails_on_identity_drift_and_wrong_pin(world, tmp_path):
    f = Path(world.files[1])                               # LH2: its identity without lh must equal shop10's A
    d = json.loads(f.read_text())
    d["results"][0]["identity"]["model_sha256"] = "other"
    f.write_text(json.dumps(d))
    assert run(world, "validity", "--expected", world.e, "--results", *world.files, "--json-out", str(tmp_path / "V.json")) == 1
    s11.RESULTS_PIN.write_text("0" * 64 + "  x\n")
    assert run(world, "validity", "--expected", world.e, "--results", *world.files, "--json-out", str(tmp_path / "V.json")) == 1


def test_readout_refuses_other_results_and_low_exposure(world):
    v = str(world.tmp / "V.json")
    f = Path(world.files[0])                               # LH2AO with lh_changed > 0 in only 29 games of copy 2
    d = json.loads(f.read_text())
    for i, r in enumerate(d["results"][1]["rows"]):
        r["lh_changed"] = int(i < 29)
    f.write_text(json.dumps(d))
    assert run(world, "validity", "--expected", world.e, "--results", *world.files, "--json-out", v) == 0
    out = world.tmp / "R.json"
    assert run(world, "readout", "--validity", v, "--results", *world.files, "--out", str(out)) == 0
    assert json.loads(out.read_text())["verdict"] == s11.INADEQUATE
    f.write_text(f.read_text() + " ")                      # not the validated bytes
    assert run(world, "readout", "--validity", v, "--results", *world.files, "--out", str(world.tmp / "R2.json")) == 1
    assert run(world, "record", "--validity", v, "--results", *world.files, "--data-out", str(world.tmp / "d")) == 1
    assert not (world.tmp / "d").exists()
