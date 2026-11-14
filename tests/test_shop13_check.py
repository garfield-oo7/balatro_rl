"""shop13 (notes/decisions/rust_port/shop13_plan.md section 5): scripts/shop13_check.py's exposure gate, verdict
boundaries, cell names, readout arithmetic, the Ante 1-4 and Ante 5+ counts, the shop12 comparator, and validity.
Synthetic data only, no games."""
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
import shop13_check as s13  # noqa: E402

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
    return [over.get(s13.cell(run, k, arm)) or job(s13.agent(run, k), arm, k)
            for run in s13.RUNS_NEW for k in s13.COPIES for arm in s13.EVAL_ARMS]


def log_rows(totals: list[tuple[int, int]], starts: list[tuple[int, int]] = (), ends: list[bool] = ()) -> str:
    """A LateStartLayer log: late_start rows (bank_index, ante), episode_end rows (late), then totals rows."""
    rows = [{"event": "late_start", "env": 0, "episode": i, "bank_index": b, "j": b, "deal": 13_100_000 + b, "ante": a,
             "replay_steps": 40} for i, (b, a) in enumerate(starts)]
    rows += [{"event": "episode_end", "env": 0, "episode": i, "late": late, "policy_steps": 100, "blinds": 5}
             for i, late in enumerate(ends)]
    rows += [{"event": "totals", "total_steps": t, "late_steps": l, "cursor": 0} for t, l in totals]
    return "\n".join(json.dumps(r) for r in rows) + "\n"


def write_logs(tmp: Path, totals: dict[int, list[tuple[int, int]]], copies=(1, 2, 3)) -> list[str]:
    out = []
    for k in copies:
        p = tmp / "runs" / f"shop13l_s{k}" / "late_starts.jsonl"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(log_rows(totals.get(k, [(1000, 400)]), starts=[(0, 4), (1, 5), (2, 4)], ends=[True, False]))
        out.append(str(p))
    return out


# ------------------------------------------------------------------------------------------------ names
def test_cell_names():
    assert s13.RUNS_NEW == ("shop13l", "shop13c")
    assert s13.all_cells()[:4] == ["shop13l_s1+ov2", "shop13l_s1+ov2+shopAO", "shop13c_s1+ov2", "shop13c_s1+ov2+shopAO"]
    assert len(s13.all_cells()) == 12 == len(set(s13.all_cells()))
    assert s13.model_path("shop13c", 2).endswith("/shop13c_s2/final.zip")
    assert s13.DEFAULT_ENTRY == "shop13 late starts" and s13.EXPECTED_TOOL == "shop13_check expected"


def test_registry_rows():
    import reevaluate
    rows = {r[0]: r for r in reevaluate.ROWS}
    for run in s13.RUNS_NEW:
        for k in s13.COPIES:
            r = rows[s13.agent(run, k)]
            assert r[1] == s13.model_path(run, k) and r[2] == "greedy"
            assert r[3] == {"honest_menu": True, "discard_menu": True, "actions": 640, "shop_actions": True,
                            "obs_version": "v2"}
            assert reevaluate.TRAINED_OBS_VERSION[r[1]] == "v2"
        assert run in reevaluate.MANIFEST_BOUND_RUNS


# ------------------------------------------------------------------------------------------------ exposure gate
def test_log_stats_segments():
    s = s13.log_stats(log_rows([(1000, 200), (2000, 500)]).encode())             # one process: the last row counts
    assert (s["total_steps"], s["late_steps"]) == (2000, 500) and s["share"] == 0.25
    s = s13.log_stats(log_rows([(1000, 200), (2000, 500), (300, 100), (900, 400)]).encode())   # a recovery: two segments
    assert (s["total_steps"], s["late_steps"]) == (2900, 900)
    s = s13.log_stats(log_rows([(1000, 200), (1000, 300)]).encode())              # equal total: not a new segment
    assert (s["total_steps"], s["late_steps"]) == (1000, 300)
    with pytest.raises(s13.Refused):                                              # no totals row: refused
        s13.log_stats(log_rows([]).encode())


def test_log_stats_counts():
    s = s13.log_stats(log_rows([(10, 5)], starts=[(7, 4), (8, 6), (9, 4)], ends=[True, False, False]).encode())
    assert s["late_starts"] == 3 and (s["bank_index_min"], s["bank_index_max"]) == (7, 9)
    assert s["ante_hist"] == {"4": 2, "6": 1}
    assert (s["episodes_ended_late"], s["episodes_ended"]) == (1, 3)


def test_log_stats_matches_late_starts_exposure(tmp_path):
    pytest.importorskip("stable_baselines3")
    import late_starts
    text = log_rows([(1000, 200), (2000, 700), (300, 100), (900, 400)])
    p = tmp_path / "late_starts.jsonl"
    p.write_text(text)
    want = late_starts.exposure([str(p)])
    got = s13.log_stats(text.encode())
    assert (got["total_steps"], got["late_steps"], got["share"]) == (want["total_steps"], want["late_steps"],
                                                                     want["share"])


def test_gate_threshold():
    st = {k: {"share": 0.15} for k in s13.COPIES}
    assert s13.gate(st)["met"]                                                    # exactly 0.15 meets it (AM1)
    st[2] = {"share": 0.1499}
    g = s13.gate(st)
    assert not g["met"] and g["share"]["2"] == 0.1499
    st[2] = {"share": None}                                                       # no steps: not met
    assert not s13.gate(st)["met"]
    with pytest.raises(s13.Refused):
        s13.gate({1: {"share": 0.5}, 2: {"share": 0.5}})


def test_load_late_logs_copies(tmp_path):
    paths = write_logs(tmp_path, {})
    st, shas = s13.load_late_logs(paths)
    assert sorted(st) == [1, 2, 3] and len(shas) == 3 and st[1]["share"] == 0.4
    with pytest.raises(s13.Refused):                                              # a copy missing
        s13.load_late_logs(paths[:2])
    with pytest.raises(s13.Refused):                                              # a copy named twice
        s13.load_late_logs(paths[:2] + [paths[0]])
    other = tmp_path / "x" / "late_starts.jsonl"                                  # no shop13l_sK/ component
    other.parent.mkdir()
    other.write_text(log_rows([(10, 5)]))
    with pytest.raises(s13.Refused):
        s13.load_late_logs(paths[:2] + [str(other)])
    assert s13.log_copy("/a/runs/jackdaw/shop13l_s3/late_starts.jsonl") == 3
    with pytest.raises(s13.Refused):
        s13.log_copy("/a/runs/shop13c_s3/late_starts.jsonl")


def test_verdict_boundaries():
    assert s13.verdict(0.0, 1.0, True) == s13.NMR                                # lower end exactly 0 is not HELPS
    assert s13.verdict(1e-12, 1.0, True) == s13.HELPS
    assert s13.verdict(-1.0, -1e-12, True) == s13.HURTS
    assert s13.verdict(-1.0, 0.0, True) == s13.NMR
    assert s13.verdict(0.5, 1.0, False) == s13.INADEQUATE == "INADEQUATE EXPOSURE"
    assert s13.verdict(-1.0, -0.5, False) == s13.INADEQUATE


# ------------------------------------------------------------------------------------------------ arithmetic
def test_readout_arithmetic():
    rng = np.random.default_rng(0)
    n = 50
    deals = list(range(n))
    v = {(run, arm): [rng.integers(0, 25, n).astype(float) for _ in range(3)]
         for run in s13.RUNS_NEW for arm in s13.EVAL_ARMS}
    ref = [rng.integers(0, 25, n).astype(float) for _ in range(3)]
    R = s13.compute(v, deals, {"met": True}, {"shop12c+AO": ref})
    p = np.mean([v[("shop13l", "AO")][i] - v[("shop13c", "AO")][i] for i in range(3)], 0)
    assert R["P"]["D"] == pytest.approx(float(p.mean()))
    assert R["P"]["h"] == pytest.approx(1.96 * float(np.std(p, ddof=1)) / math.sqrt(n))
    a = np.mean([v[("shop13l", "A")][i] - v[("shop13c", "A")][i] for i in range(3)], 0)
    assert R["arm_A"]["D"] == pytest.approx(float(a.mean()))
    r = np.mean([v[("shop13l", "AO")][i] - ref[i] for i in range(3)], 0)
    assert R["vs_shop12c+AO"]["D"] == pytest.approx(float(r.mean()))


def test_ci_hand_computation_and_gate_blocks_verdict():
    deals = list(range(5))
    z = np.zeros(5)
    v = {(run, arm): [z] * 3 for run in s13.RUNS_NEW for arm in s13.EVAL_ARMS}
    v[("shop13l", "AO")] = [np.array([1., 2., 3., 4., 5.])] * 3
    R = s13.compute(v, deals, {"met": True})
    assert R["P"]["D"] == pytest.approx(3.0)
    assert R["P"]["h"] == pytest.approx(1.38590, abs=1e-4)                       # 1.96 x sqrt(2.5) / sqrt(5)
    assert R["verdict"] == s13.HELPS
    R = s13.compute(v, deals, {"met": False})
    assert R["verdict"] == s13.INADEQUATE and R["P"]["D"] == pytest.approx(3.0)   # numbers still computed


def test_early_and_late_counts():
    j = job("x", "A", 1, blinds={100_000: 2, 100_001: 12, 100_002: 20, 100_003: 0, 100_004: 11})
    deals = PANEL[:5]
    assert s13.early_vec(j, deals).tolist() == [2.0, 12.0, 12.0, 0.0, 11.0]
    lt = s13.late_of(j, deals)                    # 12 beaten: reached Ante 5 (lost there), 0 late; 20 beaten: 8 late
    assert lt == {"games": 2, "mean": 4.0}
    assert s13.late_of(j, deals[3:]) == {"games": 0, "mean": None}
    ends = {100_001: 12, 100_002: 20}             # early + late = blinds beaten on the reaching deals
    late_beaten = {s: sum(1 for r in j["blinds"] if r["seed"] == s and r["ante"] >= 5 and r["outcome"] == "beaten")
                   for s in ends}
    assert all(s13.early_vec(j, [s])[0] + late_beaten[s] == b for s, b in ends.items())


def test_late_compare():
    L = {("shop13l", arm): [{"games": 10, "mean": 3.0}, {"games": 5, "mean": 2.0}, {"games": 0, "mean": None}]
         for arm in s13.EVAL_ARMS}
    L.update({("shop13c", arm): [{"games": 8, "mean": 2.0}, {"games": 4, "mean": 2.5}, {"games": 3, "mean": 1.0}]
              for arm in s13.EVAL_ARMS})
    c = s13.late_compare(L)
    assert c["AO"]["d"] == [1.0, -0.5, None] and c["AO"]["D"] == pytest.approx(0.25)


# ------------------------------------------------------------------------------------------------ validity and readout
@pytest.fixture
def world(tmp_path):
    over = {s13.cell("shop13l", k, "AO"): job(s13.agent("shop13l", k), "AO", k,
                                               blinds={s: 15 for s in PANEL[:30]}) for k in s13.COPIES}
    jobs = all_jobs(**over)
    r = tmp_path / "panel" / "results.json"
    r.parent.mkdir()
    r.write_text(json.dumps({"thresholds": {}, "seed_offset": 100_000, "n": 300, "results": jobs}))
    e = tmp_path / "E13.json"
    e.write_text(json.dumps({"tool": s13.EXPECTED_TOOL,
                             "cells": {s13.sc.cell_name(j["agent"], j["arm"]): j["identity"] for j in jobs}}))
    logs = write_logs(tmp_path, {})
    return SimpleNamespace(tmp=tmp_path, r=r, e=e, logs=logs, jobs=jobs)


def rewrite(w, jobs):
    w.r.write_text(json.dumps({"thresholds": {}, "seed_offset": 100_000, "n": 300, "results": jobs}))


def validity(w):
    return s13.main(["validity", "--results", str(w.r), "--expected", str(w.e)])


def test_validity_passes_then_readout(world):
    assert validity(world) == 0
    V = json.loads((world.r.parent / "validity.json").read_text())
    assert V["status"] == "PASS" and len(V["cells"]) == 12
    out = world.tmp / "ro"
    assert s13.main(["readout", "--results", str(world.r), "--late-logs", *world.logs, "--validity",
                     str(world.r.parent / "validity.json"), "--out-dir", str(out)]) == 0
    R = json.loads((out / "readout.json").read_text())
    assert R["gate"]["met"] and R["verdict"] == s13.HELPS                         # D 0.5, half-width about 0.17
    assert R["P"]["D"] == pytest.approx(0.5)                                      # 30 deals x 5 more blinds / 300
    assert R["early"]["AO"]["mean"]["shop13l"] == [pytest.approx(10.2)] * 3       # 30 deals at 12 early blinds
    assert R["early"]["A"]["mean"]["shop13l"] == [10.0, 10.0, 10.0]
    assert R["late"]["AO"]["shop13l"][0] == {"games": 30, "mean": 3.0}
    assert R["late"]["AO"]["shop13c"][0] == {"games": 0, "mean": None} and R["late"]["AO"]["D"] is None
    assert R["exposure"]["shop13l_s1"]["late_starts"] == 3
    assert R["diagnostics"]["shop13l_s1+ov2+shopAO"]["games"] == 300
    t = (out / "readout.txt").read_text()
    assert "VERDICT" in t and "Exposure gate" in t and "Ante 5 on" in t
    assert s13.main(["readout", "--results", str(world.r), "--late-logs", *world.logs, "--out-dir", str(out)]) == 1


def test_readout_exposure_not_met_and_refusals(world):
    logs = write_logs(world.tmp / "low", {2: [(1000, 149)]})              # below AM1's 0.15
    out = world.tmp / "ro"
    assert s13.main(["readout", "--results", str(world.r), "--late-logs", *logs, "--out-dir", str(out)]) == 0
    R = json.loads((out / "readout.json").read_text())
    assert R["verdict"] == s13.INADEQUATE and not R["gate"]["met"] and "P" in R
    out2 = world.tmp / "ro2"                                                      # a copy missing: refused, nothing written
    assert s13.main(["readout", "--results", str(world.r), "--late-logs", *logs[:2], "--out-dir", str(out2)]) == 1
    assert not (out2 / "readout.json").exists()
    assert validity(world) == 0
    world.r.write_text(world.r.read_text() + " ")                                 # not the validated bytes
    assert s13.main(["readout", "--results", str(world.r), "--late-logs", *world.logs, "--validity",
                     str(world.r.parent / "validity.json"), "--out-dir", str(world.tmp / "ro3")]) == 1


def test_validity_fails_on_missing_deal(world):
    j = world.jobs[0]
    j["rows"] = [r for r in j["rows"] if r["seed"] != 100_123]
    rewrite(world, world.jobs)
    assert validity(world) == 1
    assert "100123" in (world.r.parent / "validity.txt").read_text()


def test_validity_fails_on_missing_cell(world):
    rewrite(world, world.jobs[1:])
    assert validity(world) == 1


def test_pair_failures_model_hash_split_and_shared():
    jobs = all_jobs()
    jobs[1]["identity"]["model_sha256"] = "zzz"
    assert any("one model hash" in b for b in s13.pair_failures(
        {s13.sc.cell_name(j["agent"], j["arm"]): j["identity"] for j in jobs}))
    jobs = all_jobs()
    for j in jobs:
        if j["agent"] == s13.agent("shop13c", 2):
            j["identity"]["model_sha256"] = s13.agent("shop13l", 2).split("+")[0]
    assert any("same model hash" in b for b in s13.pair_failures(
        {s13.sc.cell_name(j["agent"], j["arm"]): j["identity"] for j in jobs}))


def test_readout_with_shop12_reference(world, monkeypatch):
    s12jobs = [job(f"shop12c_s{k}+ov2", "AO", k, blinds={s: 9 for s in PANEL}) for k in (1, 2, 3)]
    p = world.tmp / "shop12.json"
    p.write_text(json.dumps({"results": s12jobs}))
    pin = world.tmp / "s12.sha256"
    pin.write_text(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  out/panel/results.json\n")
    monkeypatch.setattr(s13, "SHOP12_PIN", pin)
    out = world.tmp / "ro"
    assert s13.main(["readout", "--results", str(world.r), "--late-logs", *world.logs, "--shop12-results", str(p),
                     "--out-dir", str(out)]) == 0
    R = json.loads((out / "readout.json").read_text())
    assert R["vs_shop12c+AO"]["D"] == pytest.approx(1.5)                          # 10 + 0.5 against 9
    pin.write_text("0" * 64 + "  out/panel/results.json\n")
    assert s13.main(["readout", "--results", str(world.r), "--late-logs", *world.logs, "--shop12-results", str(p),
                     "--out-dir", str(world.tmp / "ro2")]) == 1


def test_shop12_pin_file_is_the_recorded_one():
    assert s13.pin_for(s13.SHOP12_PIN, s13.SHOP12_PIN_SUFFIX).startswith("9d4a7dd4839f2c49")


def test_finals_pins(tmp_path, monkeypatch):
    monkeypatch.setattr(s13, "resolve", lambda x: tmp_path / x if not Path(x).is_absolute() else Path(x))
    lines = []
    for run in s13.RUNS_NEW:
        for k in s13.COPIES:
            f = tmp_path / s13.model_path(run, k)
            f.parent.mkdir(parents=True)
            f.write_bytes(f"{run}{k}".encode())
            lines.append(f"{hashlib.sha256(f.read_bytes()).hexdigest()}  /abs/{s13.model_path(run, k)}")
    pins = tmp_path / "finals.sha256"
    pins.write_text("\n".join(lines) + "\n")
    assert s13.finals_failures(pins, []) == []
    pins.write_text("\n".join(lines[:-1]) + "\n")
    assert any("0 lines" in b for b in s13.finals_failures(pins, []))
    pins.write_text("\n".join(["0" * 64 + lines[0][64:]] + lines[1:]) + "\n")
    assert any("not the pinned" in b for b in s13.finals_failures(pins, []))
