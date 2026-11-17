"""shop12 (notes/decisions/rust_port/shop12_plan.md section 4): scripts/shop12_check.py's manipulation gate, verdict
boundaries, readout arithmetic, Antes 1-4 count, and validity. Synthetic data only, no games."""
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
import shop12_check as s12  # noqa: E402

PANEL = list(range(100_000, 100_300))


# ------------------------------------------------------------------------------------------------ synthetic jobs
def job(agent: str, arm: str, k: int, blinds: dict[int, int] | None = None, model: str | None = None) -> dict:
    """A results.json job over the panel; deal s beats blinds.get(s, 10) blinds, then loses the next one."""
    rows, br, ends, log = [], [], [], []
    for s in PANEL:
        b = (blinds or {}).get(s, 10)
        r = {"seed": s, "blinds": b, "ante": b // 3 + 1, "won": int(b >= 24), "steps": 200, "masked_taken": 0,
             "dead_end": 0, "visits": []}
        if arm == "AO":
            r.update(engine_steps=200, agent_steps=198, rule_swaps=2, ao_swaps=2, ao_firings=1, ao_changing_firings=1)
            log.append({"seed": s, "ante": 3, "reason": "", "swaps": 2})
        rows.append(r)
        br += [{"seed": s, "blind_no": i + 1, "ante": i // 3 + 1, "outcome": "beaten"} for i in range(b)]
        if b < 24:
            br.append({"seed": s, "blind_no": b + 1, "ante": b // 3 + 1, "outcome": "lost"})
        ends.append({"seed": s, "outcome": "won" if b >= 24 else "lost"})
    ident = {"model_sha256": model or f"{agent.split('+')[0]}", "obs": {"v2_digest": "d"},
             **({"ao": {"v": 1}} if arm == "AO" else {})}
    return {"agent": agent, "arm": arm, "rows": rows, "blinds": br, "game_end": ends, "ao_log": log,
            "events": [{"action": "Buy"}, {"action": "NextRound"}], "hand_events": [], "identity": ident, "seconds": 1.0}


def all_jobs(**over) -> list[dict]:
    return [over.get(s12.cell(run, k, arm)) or job(s12.agent(run, k), arm, k)
            for run in s12.RUNS_NEW for k in s12.COPIES for arm in s12.EVAL_ARMS]


def agree_line(run: str, k: int, target: float, **extra) -> str:
    d = {"model": f"/x/runs/jackdaw_0.2.3+scoreapi.597d581/{run}_s{k}/final.zip", "n": 100, "n_all": 100,
         "target_all": target, "kind_all": 0.9, "play_exact_all": 0.5, "n_forced": 40, "target_forced": 0.8,
         "kind_forced": 0.95, "play_exact_forced": 0.8, "n_searched": 60, "target_searched": 0.4,
         "kind_searched": 0.85, "play_exact_searched": 0.3, **extra}
    return json.dumps(d)


# ------------------------------------------------------------------------------------------------ gate and verdict
def agree_of(t: dict[int, float], c: dict[int, float]) -> dict:
    return {**{("shop12t", k): {"target_all": v} for k, v in t.items()},
            **{("shop12c", k): {"target_all": v} for k, v in c.items()}}


def test_gate_threshold():
    assert s12.gate(agree_of({1: 0.65, 2: 0.65, 3: 0.65}, {1: 0.60, 2: 0.60, 3: 0.60}))["met"]
    assert s12.gate(agree_of({1: 0.35, 2: 0.35, 3: 0.35}, {1: 0.30, 2: 0.30, 3: 0.30}))["met"]   # 0.35-0.30 < 0.05 in floats
    assert not s12.gate(agree_of({1: 0.65, 2: 0.649, 3: 0.65}, {1: 0.60, 2: 0.60, 3: 0.60}))["met"]   # 0.049 fails
    assert not s12.gate(agree_of({1: 0.349, 2: 0.9, 3: 0.9}, {1: 0.30, 2: 0.30, 3: 0.30}))["met"]
    g = s12.gate(agree_of({1: 0.7, 2: 0.7, 3: 0.7}, {1: 0.6, 2: 0.6, 3: 0.6}))
    assert g["diff"] == {"1": 0.1, "2": 0.1, "3": 0.1}
    with pytest.raises(s12.Refused):                          # a missing copy refuses; it is not TEACHER NOT LEARNED
        s12.gate(agree_of({1: 0.7, 2: 0.7}, {1: 0.6, 2: 0.6, 3: 0.6}))
    with pytest.raises(s12.Refused):
        s12.gate(agree_of({1: 0.7, 2: 0.7, 3: None}, {1: 0.6, 2: 0.6, 3: 0.6}))


def test_verdict_boundaries():
    assert s12.verdict(0.0, 1.0, True) == s12.NMR             # lower end exactly 0 is not HELPS
    assert s12.verdict(1e-12, 1.0, True) == s12.HELPS
    assert s12.verdict(-1.0, -1e-12, True) == s12.HURTS
    assert s12.verdict(-1.0, 0.0, True) == s12.NMR
    assert s12.verdict(0.5, 1.0, False) == s12.NOT_LEARNED
    assert s12.verdict(-1.0, -0.5, False) == s12.NOT_LEARNED


def test_load_agree_suffix_duplicates_and_conflicts(tmp_path):
    f = tmp_path / "agree.jsonl"
    lines = [agree_line("shop12t", 1, 0.7), agree_line("shop12t", 1, 0.7), agree_line("shop10v", 2, 0.5),
             json.dumps({"model": "runs/other/final.zip", "target_all": 0.1})]
    f.write_text("\n".join(lines) + "\n")
    a = s12.load_agree(f)
    assert set(a) == {("shop12t", 1), ("shop10v", 2)} and a[("shop12t", 1)]["target_all"] == 0.7
    f.write_text("\n".join(lines + [agree_line("shop12t", 1, 0.6)]) + "\n")
    with pytest.raises(s12.Refused):
        s12.load_agree(f)


# ------------------------------------------------------------------------------------------------ arithmetic
def test_readout_arithmetic():
    rng = np.random.default_rng(0)
    n = 50
    deals = list(range(n))
    v = {(run, arm): [rng.integers(0, 25, n).astype(float) for _ in range(3)]
         for run in s12.RUNS_NEW for arm in s12.EVAL_ARMS}
    ref = [rng.integers(0, 25, n).astype(float) for _ in range(3)]
    g = {"min": 0.05, "diff": {}, "met": True}
    R = s12.compute(v, deals, g, {"shop10v+AO": ref})
    p = np.mean([v[("shop12t", "AO")][i] - v[("shop12c", "AO")][i] for i in range(3)], 0)
    assert R["P"]["D"] == pytest.approx(float(p.mean()))
    assert R["P"]["h"] == pytest.approx(1.96 * float(np.std(p, ddof=1)) / math.sqrt(n))
    a = np.mean([v[("shop12t", "A")][i] - v[("shop12c", "A")][i] for i in range(3)], 0)
    assert R["arm_A"]["D"] == pytest.approx(float(a.mean()))
    r = np.mean([v[("shop12t", "AO")][i] - ref[i] for i in range(3)], 0)
    assert R["vs_shop10v+AO"]["D"] == pytest.approx(float(r.mean()))
    c1 = R["P"]["copies"][0]
    d1 = v[("shop12t", "AO")][0] - v[("shop12c", "AO")][0]
    assert c1["d"] == pytest.approx(float(d1.mean()))
    assert (c1["better"], c1["worse"], c1["same"]) == (int((d1 > 0).sum()), int((d1 < 0).sum()), int((d1 == 0).sum()))


def test_ci_hand_computation_and_gate_blocks_verdict():
    deals = list(range(5))
    z = np.zeros(5)
    v = {(run, arm): [z] * 3 for run in s12.RUNS_NEW for arm in s12.EVAL_ARMS}
    v[("shop12t", "AO")] = [np.array([1., 2., 3., 4., 5.])] * 3
    R = s12.compute(v, deals, {"met": True})
    assert R["P"]["D"] == pytest.approx(3.0)
    assert R["P"]["h"] == pytest.approx(1.38590, abs=1e-4)    # 1.96 x sqrt(2.5) / sqrt(5)
    assert R["verdict"] == s12.HELPS
    R = s12.compute(v, deals, {"met": False})
    assert R["verdict"] == s12.NOT_LEARNED and R["P"]["D"] == pytest.approx(3.0)   # numbers still computed


def test_early_vec_counts_beaten_rows_in_antes_1_to_4():
    j = job("x", "A", 1, blinds={100_000: 2, 100_001: 12, 100_002: 20, 100_003: 0})
    e = s12.early_vec(j, PANEL[:4])
    assert e.tolist() == [2.0, 12.0, 12.0, 0.0]               # 20 blinds beaten -> 12 in Antes 1-4; the lost row not counted


# ------------------------------------------------------------------------------------------------ validity and readout
@pytest.fixture
def world(tmp_path):
    jobs = all_jobs()
    r = tmp_path / "panel" / "results.json"
    r.parent.mkdir()
    r.write_text(json.dumps({"thresholds": {}, "seed_offset": 100_000, "n": 300, "results": jobs}))
    e = tmp_path / "E12.json"
    e.write_text(json.dumps({"tool": s12.EXPECTED_TOOL,
                             "cells": {s12.sc.cell_name(j["agent"], j["arm"]): j["identity"] for j in jobs}}))
    ag = tmp_path / "agree.jsonl"
    ag.write_text("\n".join([agree_line("shop12t", k, 0.70) for k in (1, 2, 3)]
                            + [agree_line("shop12c", k, 0.60) for k in (1, 2, 3)]) + "\n")
    return SimpleNamespace(tmp=tmp_path, r=r, e=e, agree=ag, jobs=jobs)


def rewrite(w, jobs):
    w.r.write_text(json.dumps({"thresholds": {}, "seed_offset": 100_000, "n": 300, "results": jobs}))


def validity(w):
    return s12.main(["validity", "--results", str(w.r), "--expected", str(w.e)])


def test_validity_passes_then_readout(world):
    assert validity(world) == 0
    V = json.loads((world.r.parent / "validity.json").read_text())
    assert V["status"] == "PASS" and len(V["cells"]) == 12
    assert "PASS" in (world.r.parent / "validity.txt").read_text()
    out = world.tmp / "ro"
    assert s12.main(["readout", "--results", str(world.r), "--agree", str(world.agree), "--validity",
                     str(world.r.parent / "validity.json"), "--out-dir", str(out)]) == 0
    R = json.loads((out / "readout.json").read_text())
    assert R["gate"]["met"] and R["verdict"] == s12.NMR and R["P"]["D"] == 0
    assert R["early"]["AO"]["mean"]["shop12t"] == [10.0, 10.0, 10.0]
    assert R["diagnostics"]["shop12t_s1+ov2+shopAO"]["games"] == 300
    assert "VERDICT" in (out / "readout.txt").read_text()
    assert s12.main(["readout", "--results", str(world.r), "--agree", str(world.agree), "--out-dir", str(out)]) == 1


def test_validity_fails_on_missing_deal(world):
    j = world.jobs[0]
    j["rows"] = [r for r in j["rows"] if r["seed"] != 100_123]
    rewrite(world, world.jobs)
    assert validity(world) == 1
    assert json.loads((world.r.parent / "validity.json").read_text())["status"] == "FAIL"
    assert "100123" in (world.r.parent / "validity.txt").read_text()


def test_validity_fails_on_wrong_identity(world):
    for j in world.jobs[2:4]:                                 # both arms of one agent: only E12 differs
        j["identity"]["engine"] = "other"
    rewrite(world, world.jobs)
    assert validity(world) == 1
    t = (world.r.parent / "validity.txt").read_text()
    assert "expected identity" in t and "one model hash" not in t


def test_validity_fails_on_masked_taken(world):
    world.jobs[5]["rows"][7]["masked_taken"] = 1
    rewrite(world, world.jobs)
    assert validity(world) == 1
    assert "masked_taken 1" in (world.r.parent / "validity.txt").read_text()


def test_validity_fails_on_model_hash_split_and_shared(world, tmp_path):
    jobs = all_jobs()                                          # A and AO of one agent on different models
    jobs[1]["identity"]["model_sha256"] = "zzz"
    assert any("one model hash" in b for b in s12.pair_failures(
        {s12.sc.cell_name(j["agent"], j["arm"]): j["identity"] for j in jobs}))
    jobs = all_jobs()                                          # shop12t and shop12c on the same model
    for j in jobs:
        if j["agent"] == s12.agent("shop12c", 2):
            j["identity"]["model_sha256"] = s12.agent("shop12t", 2).split("+")[0]
    assert any("same model hash" in b for b in s12.pair_failures(
        {s12.sc.cell_name(j["agent"], j["arm"]): j["identity"] for j in jobs}))


def test_validity_fails_on_missing_cell(world):
    rewrite(world, world.jobs[1:])
    assert validity(world) == 1


def test_readout_gate_not_met_and_refusals(world):
    assert validity(world) == 0
    ag = world.tmp / "agree_low.jsonl"
    ag.write_text("\n".join([agree_line("shop12t", k, 0.649) for k in (1, 2, 3)]
                            + [agree_line("shop12c", k, 0.60) for k in (1, 2, 3)]) + "\n")
    out = world.tmp / "ro"
    assert s12.main(["readout", "--results", str(world.r), "--agree", str(ag), "--out-dir", str(out)]) == 0
    R = json.loads((out / "readout.json").read_text())
    assert R["verdict"] == s12.NOT_LEARNED and not R["gate"]["met"] and "P" in R
    ag.write_text(agree_line("shop12t", 1, 0.9) + "\n")          # copies missing: refused, nothing written
    out2 = world.tmp / "ro2"
    assert s12.main(["readout", "--results", str(world.r), "--agree", str(ag), "--out-dir", str(out2)]) == 1
    assert not (out2 / "readout.json").exists()
    world.r.write_text(world.r.read_text() + " ")               # not the validated bytes
    assert s12.main(["readout", "--results", str(world.r), "--agree", str(world.agree), "--validity",
                     str(world.r.parent / "validity.json"), "--out-dir", str(world.tmp / "ro3")]) == 1


def test_readout_with_shop10_reference(world, monkeypatch):
    s10jobs = [{**job(f"shop10v_s{k}+ov2", arm, k, blinds={s: 9 for s in PANEL})}
               for k in (1, 2, 3) for arm in ("A", "AO")]
    p = world.tmp / "shop10.json"
    p.write_text(json.dumps({"results": s10jobs}))
    pin = world.tmp / "s10.sha256"
    pin.write_text(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  /elsewhere/results.json\n")
    monkeypatch.setattr(s12, "SHOP10_PIN", pin)
    out = world.tmp / "ro"
    assert s12.main(["readout", "--results", str(world.r), "--agree", str(world.agree), "--shop10-results", str(p),
                     "--out-dir", str(out)]) == 0
    R = json.loads((out / "readout.json").read_text())
    assert R["vs_shop10v+AO"]["D"] == pytest.approx(1.0)
    pin.write_text("0" * 64 + "  x\n")
    assert s12.main(["readout", "--results", str(world.r), "--agree", str(world.agree), "--shop10-results", str(p),
                     "--out-dir", str(world.tmp / "ro2")]) == 1


def test_finals_pins(tmp_path, monkeypatch):
    monkeypatch.setattr(s12, "resolve", lambda x: tmp_path / x if not Path(x).is_absolute() else Path(x))
    lines = []
    for run in s12.RUNS_NEW:
        for k in s12.COPIES:
            f = tmp_path / s12.model_path(run, k)
            f.parent.mkdir(parents=True)
            f.write_bytes(f"{run}{k}".encode())
            lines.append(f"{hashlib.sha256(f.read_bytes()).hexdigest()}  /abs/{s12.model_path(run, k)}")
    pins = tmp_path / "finals.sha256"
    pins.write_text("\n".join(lines) + "\n")
    assert s12.finals_failures(pins, []) == []
    pins.write_text("\n".join(lines[:-1]) + "\n")
    assert any("0 lines" in b for b in s12.finals_failures(pins, []))
    pins.write_text("\n".join(["0" * 64 + lines[0][64:]] + lines[1:]) + "\n")
    assert any("not the pinned" in b for b in s12.finals_failures(pins, []))
    bare = [ln.replace(f"/abs/{s12.RUNS}/", "") for ln in lines]   # shasum run inside the runs folder
    pins.write_text("\n".join(bare) + "\n")
    assert s12.finals_failures(pins, []) == []
