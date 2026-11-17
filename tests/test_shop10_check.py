"""scripts/shop10_check.py and the shop10 capability of scripts/obs_version.py (notes/decisions/rust_port/shop09_next_plan.md
sections 3, 4.1 and 4.3b): the opt-in cross-trained `check_pair`, the stage-one pins, the stage-two finals check with
its frozen final-counter rule, validity with the deal range as a parameter, recording from the validated bytes, and the
descriptive readouts R1-R4.

Synthetic data only, in tmp_path, in the shapes the real files have (identities as `rust_shop_panel.identity` builds
them, results.json jobs as `run_job` returns them, SB3 zips with a plain JSON `data` member, the lane's gate records).
No engine and no model file, except the record test (skipped without the engine) and the optional real-pin test
(skipped until the pins are committed)."""
from __future__ import annotations

import hashlib
import json
import math
import re
import sys
import zipfile
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import obs_version as ov  # noqa: E402
import shop09_check as sc  # noqa: E402
import shop10_check as s10  # noqa: E402

RUNS = s10.RUNS
V2 = s10.V2_DIGEST
PANEL = list(range(100_000, 100_300))
ENGINE = {"version": "0.2.3", "wheel": "jackdaw-0.2.3-test.whl", "wheel_sha256": "e" * 64}
FLAGS = {"actions": 640, "discard_menu": True, "honest_menu": True, "obs_version": "v2", "shop_actions": True}
MODEL = {(run, k): hashlib.sha256(f"{run} {k}".encode()).hexdigest() for run in ("shop04c", "shop08c", "shop10v")
         for k in (1, 2, 3)}
START = {1: 3_003_392, 2: 3_002_992, 3: 3_003_392}
TOKENS = ("VERDICT", "KEEP_BASE", "ESCALATE", "HELPS", "HURTS", "DECISION")
FINAL_STOP = {"check": "stop", "fired": [], "s1": {"entropy": 1.2}, "s2_noswap": "control"}   # shop02_checks stop output


def ident(run: str, k: int, arm: str, model: str | None = None) -> dict:
    """A v2 panel identity as `rust_shop_panel.identity` builds it for <run>_sK+ov2."""
    return {"model_sha256": model or MODEL[(run, k)], "engine": dict(ENGINE), "flags": dict(FLAGS), "bell_guard": 1,
            "recorder": {"version": 1, "streams": ["blinds", "hands", "game_end"]},
            "obs": {"eval_obs_version": "v2", "trained_obs_version": s10.TRAINED[run], "v2_digest": V2, "exposure": True},
            **({"ao": {"version": 1, "values_sha256": "a" * 64}} if arm == "AO" else {})}


def fake_identity_fn(agent: str, arm: str) -> dict:
    m = re.fullmatch(r"(shop0[48]c|shop10v)_s([123])\+ov2", agent)
    return ident(m[1], int(m[2]), arm)


def write_crlf(path: Path, lines: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(("\r\n".join(lines) + "\r\n").encode())


def ref_blinds(k: int, s: int, arm: str) -> int:
    return (s * (7 if arm == "AO" else 3) + k) % 20


def sha(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


# ------------------------------------------------------------------------------------------------ the world
@pytest.fixture
def world(tmp_path, monkeypatch):
    """The recorded shop09 cells (data/), the shop09 expected file, the shop08c finals list and the stage-one pins."""
    data = tmp_path / "data"
    lines = ["agent,mode,seed,blinds"] + [f"shop02_s1,greedy,{s},3" for s in PANEL[:5]]
    exp = {}
    for k in (1, 2, 3):
        for arm in ("A", "AO"):
            name = s10.cell("shop04c", k, arm)
            lines += [f"{name},greedy,{s},{ref_blinds(k, s, arm)}" for s in PANEL]
            d = data / "shop_baseline" / s10.ref_folder(k, arm)
            write_crlf(d / "runs.csv", ["seed,blinds,ante"] + [f"{s},{ref_blinds(k, s, arm)},3" for s in PANEL])
            i = ident("shop04c", k, arm)
            (d / "identity.json").write_text(json.dumps({"model": f"{RUNS}/shop04c_s{k}/final.zip", **i,
                                                         "thresholds": {"buy_bar": 0.01}}, indent=1) + "\n")
            exp[name] = i
    write_crlf(data / "per_seed.csv", lines)
    e9 = tmp_path / "shop09_expected.json"
    e9.write_text(sc.expected_text({"tool": sc.EXPECT_TOOL, "cells": exp}))
    monkeypatch.setattr(s10, "SHOP09_EXPECTED", e9)
    monkeypatch.setattr(s10, "SHOP09_EXPECTED_SHA256", sha(e9))
    f8 = tmp_path / "finals_shop08c.sha256"
    f8.write_text("".join(f"{MODEL[('shop08c', k)]}  {RUNS}/shop08c_s{k}/final.zip\n" for k in (1, 2, 3)))
    monkeypatch.setattr(s10, "FINALS_SHOP08C", f8)
    pins = tmp_path / "pins"
    s10.write_stage_one(s10.build_stage_one(fake_identity_fn, V2, data), pins, False)
    runs = tmp_path / "runsroot"
    sm = tmp_path / "start_models.sha256"
    lines = []
    for k in (1, 2, 3):
        z = runs / f"shop04c_s{k}" / "final.zip"
        write_zip(z, START[k], tag=f"shop04c {k}")
        lines.append(f"{sha(z)}  {RUNS}/shop04c_s{k}/final.zip")
        make_run(runs, k)
    sm.write_text("\n".join(lines) + "\n")
    monkeypatch.setattr(s10, "START_MODELS", sm)
    return SimpleNamespace(tmp=tmp_path, data=data, pins=pins, runs=runs, e9=e9)


def write_zip(path: Path, counter: int, n_steps: int = 512, n_envs: int = 5, tag: str = "") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("data", json.dumps({"num_timesteps": counter, "n_steps": n_steps, "n_envs": n_envs, "ent_coef": 0.01,
                                       "learning_rate": 0.0001}))
        z.writestr("policy.pth", f"weights {tag} {counter}")
    return path


ENGINE_NATIVE = {"route": "native", "module_version": "0.1.0", "module_sha256": s10.MODULE_SHA256, "repo_commit": "f" * 40,
                 "native_tree": "t" * 40, "native_dirty": False, "jackdaw_source_commit": "c" * 40, "threads": 4,
                 "obs_version": "v2", "obs_v2_version": 1, "s9_seed": 909309, "v2_digest": V2}
RUNTIME = {"git_commit": "f" * 40, "scripts_dirty": False, "jackdaw_commit": "0.2.3+scoreapi.597d581", "device": "cpu",
           "torch_threads": 2, "vec_env": "NativeVecEnv", "fast_enum": True, "torch": "2.14.1", "python": "3.13.14",
           "platform": "macOS-27.0.1-arm64", "bell_guard": 1}
EFFECTIVE = {"learning_rate": 0.0001, "ent_coef": 0.01, "freeze_trunk": False, "trainable": ["x"]}


def launch_manifest(k: int) -> dict:
    base = f"{RUNS}/shop04c_s{k}/final.zip"
    return {"args": s10.recipe_args(k, base, START[k] + 1_000_000), **json.loads(json.dumps(RUNTIME)),
            "engine": dict(ENGINE_NATIVE), "init_from": {"path": base, "sha256": None}, "effective": dict(EFFECTIVE),
            "milestone_anchor": START[k]}


def make_run(runs: Path, k: int, recover_at: int | None = None, final: int | None = None) -> None:
    """A finished shop10v_sK run folder as the lane leaves it; with `recover_at` C, one recovery from the milestone at
    or below C (C counter, its checkpoint, sidecar, the attempt file and the manifest entry)."""
    name, s = f"shop10v_s{k}", START[k]
    d = runs / name
    m = launch_manifest(k)
    m["init_from"]["sha256"] = sha(runs / f"shop04c_s{k}" / "final.zip")
    mils = [s + j * 50_000 for j in range(1, 21)]
    for mil in mils:
        write_zip(d / "ckpt" / f"ppo_{mil}_steps.zip", mil, tag=name)
        (d / "ckpt" / f"ppo_{mil}_steps.json").write_text(json.dumps({"milestone": mil, "num_timesteps": mil,
                                                                       "anchor": s, "updates": []}))
    c = None
    if recover_at is not None:
        c = recover_at
        mil = max(x for x in mils if x <= c)
        ck = d / "ckpt" / f"ppo_{mil}_steps.zip"
        write_zip(ck, c, tag=name)
        (d / "ckpt" / f"ppo_{mil}_steps.json").write_text(json.dumps({"milestone": mil, "num_timesteps": c, "anchor": s,
                                                                       "updates": []}))
        path = f"{RUNS}/{name}/ckpt/ppo_{mil}_steps.zip"
        r = json.loads(json.dumps(m))
        r.pop("milestone_anchor")
        r.pop("init_from")
        r["args"].update(resume=path, init_from=None)
        r["checkpoint"] = {"path": path, "sha256": sha(ck), "num_timesteps": c}
        m["recoveries"] = [r]
        # the lane's records (scripts/shop10_mac_lanes.sh): the attempt line before the spawn, the reconciliation after
        (runs / f"{name}.recovery_attempt").write_text(
            f"attempt 2026-11-14T00:00:00Z lane_pid 4242 checkpoint {path} milestone {mil} num_timesteps {c} sha256 "
            f"{sha(ck)} target {s + 1_000_000} start {s} recoveries_before 0 complete_milestones "
            + ",".join(str(x) for x in range(s + 50_000, mil + 1, 50_000)) + "\n")
        (runs / f"{name}.recovery_reconciled").write_text(json.dumps(
            {"attempt": "...", "manifest_recovery_index": 0, "checkpoint": {"path": path, "num_timesteps": c,
                                                                           "sha256": sha(ck)}}))
    (d / "manifest.json").write_text(json.dumps(m, indent=2))
    write_zip(d / "final.zip", final if final is not None else s10.expected_final(s, c), tag=f"{name} final")
    g = runs / f"{name}.gates"
    g.mkdir(parents=True, exist_ok=True)
    for o in (250_000, 500_000, 750_000):
        for chk in ("untrunk", "health", "stop"):
            (g / f"{chk}_s{k}_{s + o}.pass").touch()
    (g / f"untrunk_s{k}_final.pass").touch()
    (g / f"stop_s{k}_final.readout").write_text(json.dumps(FINAL_STOP) + "\nexit 0\n")   # the lane's final S1-S3 record
    (g / "lane_done").touch()


def edit_manifest(w, k: int, fn) -> None:
    p = w.runs / f"shop10v_s{k}" / "manifest.json"
    m = json.loads(p.read_text())
    fn(m)
    p.write_text(json.dumps(m, indent=2))


def finals(w, out="expected.json") -> tuple[int, Path, str]:
    o, rep = w.tmp / out, w.tmp / (out + ".report.txt")
    code = s10.main(["finals", "--runs", str(w.runs), "--pins-dir", str(w.pins), "--data", str(w.data), "--out", str(o),
                     "--report", str(rep)])
    return code, o, (rep.read_text() if rep.exists() else "")


def finals_refused(w, capsys, reason: str) -> None:
    code, o, _ = finals(w)
    out = capsys.readouterr().out
    assert code == 1 and not o.exists(), out
    assert reason in out, out


# ------------------------------------------------------------------------------------------------ the capability
def cap(**kw) -> ov.CrossTrained:
    expected = {s10.cell(run, k, arm): ident(run, k, arm) for run in ("shop10v", "shop08c", "shop04c") for k in (1, 2, 3)
                for arm in ("A", "AO")}
    return ov.CrossTrained(**{"allow": s10.allow_list(), "v2_digest": V2, "expected": expected, **kw})


def test_allow_list_is_the_frozen_twelve_pairs():
    want = set()
    for k in (1, 2, 3):
        for suf in ("+shopAO", ""):
            for base in ("shop04c", "shop08c"):
                want.add((f"shop10v_s{k}+ov2{suf}", f"{base}_s{k}+ov2{suf}"))
    assert s10.allow_list() == frozenset(want) and len(want) == 12


def test_default_check_pair_is_unchanged():
    """Every existing caller (no capability) still refuses different trained versions, with or without allow_pinned."""
    a, b = ident("shop10v", 1, "AO"), ident("shop04c", 1, "AO")
    for kw in ({}, {"allow_pinned": {"shop04c_s1+ov2+shopAO"}}):
        with pytest.raises(ov.ObsVersionError, match="different trained versions"):
            ov.check_pair("shop10v_s1+ov2+shopAO", a, "shop04c_s1+ov2+shopAO", b, **kw)
    assert ov.check_pair("shop08c_s1+ov2+shopAO", ident("shop08c", 1, "AO"), "shop04c_s1+ov2+shopAO", b) == "same"


def test_capability_admits_each_allowed_pair():
    c = cap()
    for v2n, v1n in sorted(s10.allow_list()):
        r2, r1 = s10.parse_cell(v2n), s10.parse_cell(v1n)
        p2, p1 = ident(*r2), ident(*r1)
        assert ov.check_pair(v2n, p2, v1n, p1, cross_trained=c) == "cross-trained-exception"
        assert ov.check_pair(v1n, p1, v2n, p2, cross_trained=c) == "cross-trained-exception"    # either order


def refuse(match: str, n2: str, p2: dict, n1: str, p1: dict, c=None, **kw) -> None:
    with pytest.raises(ov.ObsVersionError, match=match):
        ov.check_pair(n2, p2, n1, p1, cross_trained=c or cap(), **kw)


def test_capability_refusals():
    A10, A04 = "shop10v_s1+ov2+shopAO", "shop04c_s1+ov2+shopAO"
    p10, p04 = ident("shop10v", 1, "AO"), ident("shop04c", 1, "AO")
    # cross-copy, cross-arm
    refuse("different copies", A10, p10, "shop04c_s2+ov2+shopAO", ident("shop04c", 2, "AO"))
    refuse("different arms", A10, p10, "shop04c_s1+ov2", ident("shop04c", 1, "A"))
    # reversed version labels: the v1-trained run labelled v2 and the shop10v run labelled v1
    rev10 = {**p10, "obs": {**p10["obs"], "trained_obs_version": "v1"}}
    rev04 = {**p04, "obs": {**p04["obs"], "trained_obs_version": "v2"}}
    refuse("reversed or wrong version labels", A10, rev10, A04, rev04)
    # unexpected versions: trained v3, eval v1, both v1-trained
    refuse("not trained v2 against trained v1", A10, {**p10, "obs": {**p10["obs"], "trained_obs_version": "v3"}}, A04, p04)
    refuse("eval_obs_version='v1'", A10, {**p10, "obs": {**p10["obs"], "eval_obs_version": "v1"}}, A04, p04)
    refuse("not trained v2 against trained v1", "shop08c_s1+ov2+shopAO", ident("shop08c", 1, "AO"), A04, p04)
    # a changed v2 digest (consistent on both sides and in the pins: still not the frozen one)
    d = "c" * 64
    q10, q04 = ({**p, "obs": {**p["obs"], "v2_digest": d}} for p in (p10, p04))
    refuse("is not the frozen", A10, q10, A04, q04, c=cap(expected={A10: q10, A04: q04}))
    refuse("is not the frozen", A10, q10, A04, p04)
    # a changed model hash
    refuse("differs from its pinned expected identity", A10, {**p10, "model_sha256": "0" * 64}, A04, p04)
    # a missing version
    refuse("lacks", A10, {**p10, "obs": {k: v for k, v in p10["obs"].items() if k != "trained_obs_version"}}, A04, p04)
    refuse("lacks", A10, p10, A04, {k: v for k, v in p04.items() if k != "obs"})
    # a name/provenance mismatch: a name without +ov2 on a v2 identity
    refuse("carries no \\+ov2", "shop10v_s1+shopAO", p10, A04, p04)
    # an unlisted pair
    refuse("not in the frozen allow-list", A10, p10, A04, p04, c=cap(allow=s10.allow_list() - {(A10, A04)}))
    refuse("not a v2-trained run", "shop99_s1+ov2+shopAO", {**p10}, A04, p04)
    # no pinned identity, and the two exceptions together
    refuse("no pinned expected identity", A10, p10, A04, p04, c=cap(expected={A10: p10}))
    refuse("never combined", A10, p10, A04, p04, allow_pinned={A04})
    # the default path is never widened: allow_pinned alone refuses the same pair (test_default_check_pair_is_unchanged)


def test_only_shop10_check_passes_the_capability():
    users = sorted(str(p.relative_to(ROOT)) for d in ("scripts", "logs") for p in (ROOT / d).rglob("*.py")
                   if "cross_trained=" in p.read_text(errors="ignore") and p.name != "obs_version.py")
    assert users == ["scripts/shop10_check.py"]


# ------------------------------------------------------------------------------------------------ stage one
def test_stage_one_pins(world, capsys):
    p = world.pins
    listed = sc.read_start_models(p / s10.PINS_LIST)
    assert sorted(listed) == sorted([s10.SHOP08C_FILE, s10.TEMPLATES_FILE, s10.DIGEST_FILE, s10.REFERENCE_FILE])
    assert all(listed[n] == sha(p / n) for n in listed)
    assert (p / s10.DIGEST_FILE).read_text() == V2 + "\n"
    s8 = json.loads((p / s10.SHOP08C_FILE).read_text())["cells"]
    tm = json.loads((p / s10.TEMPLATES_FILE).read_text())["cells"]
    for k in (1, 2, 3):
        for arm in ("A", "AO"):
            n8, n10 = s10.cell("shop08c", k, arm), s10.cell("shop10v", k, arm)
            assert s8[n8] == ident("shop08c", k, arm)
            assert tm[n10] == {**ident("shop10v", k, arm), "model_sha256": None}
    ref = json.loads((p / s10.REFERENCE_FILE).read_text())
    c = ref["cells"]["shop04c_s2+ov2+shopAO"]
    canon = "".join(f"{s},{ref_blinds(2, s, 'AO')}\n" for s in PANEL).encode()
    assert c["rows_sha256"] == hashlib.sha256(canon).hexdigest() and c["n_deals"] == 300 and c["deals"] == [100000, 100299]
    assert c["identity_sha256"] == sha(world.data / "shop_baseline" / "shop04c_s2+ov2+shopAO" / "identity.json")
    assert ref["cells"]["shop04c_s3+ov2"]["folder"].endswith("shop_baseline/shop04c_s3+ov2+ownshop")
    assert ref["shop09_expected"]["sha256"] == sha(world.e9)
    assert s10.verify_pins(p, world.data) == []
    # rebuilt from the same inputs: byte-identical; never overwritten
    again = world.tmp / "again"
    s10.write_stage_one(s10.build_stage_one(fake_identity_fn, V2, world.data), again, False)
    assert all((again / n).read_bytes() == (p / n).read_bytes() for n in listed)
    with pytest.raises(sc.Refused, match="not overwritten"):
        s10.write_stage_one(s10.build_stage_one(fake_identity_fn, V2, world.data), p, False)


def test_stage_one_refusals(world):
    with pytest.raises(sc.Refused, match="not the frozen v2 digest"):
        s10.build_stage_one(fake_identity_fn, "0" * 64, world.data)
    bad = lambda a, arm: {**fake_identity_fn(a, arm), "model_sha256": "1" * 64} if a == "shop08c_s2+ov2" else fake_identity_fn(a, arm)  # noqa: E731
    with pytest.raises(sc.Refused, match="shop08c_s2\\+ov2: model sha256 1111111111111111 is not"):
        s10.build_stage_one(bad, V2, world.data)
    # a recorded shop09 identity that no longer equals the shop09 pin
    p = world.data / "shop_baseline" / "shop04c_s1+ov2+shopAO" / "identity.json"
    d = json.loads(p.read_text())
    d["ao"]["version"] = 2
    p.write_text(json.dumps(d, indent=1) + "\n")
    with pytest.raises(sc.Refused, match="identity differs from the expected identity in \\['ao'\\]"):
        s10.build_reference(world.data)
    assert any("recomputation refused" in b for b in s10.verify_pins(world.pins, world.data))


def test_reference_manifest_binds_rows_not_the_csv_file(world):
    """New rows appended to per_seed.csv (the shop10 record) leave the reference manifest valid; a changed shop09 row
    does not."""
    ps = world.data / "per_seed.csv"
    ps.write_bytes(ps.read_bytes() + "".join(f"shop10v_s1+ov2,greedy,{s},5\r\n" for s in PANEL).encode())
    assert s10.verify_pins(world.pins, world.data) == []
    raw = ps.read_bytes().replace(f"shop04c_s3+ov2,greedy,100004,{ref_blinds(3, 100004, 'A')}\r\n".encode(),
                                  b"shop04c_s3+ov2,greedy,100004,23\r\n")
    ps.write_bytes(raw)
    bad = s10.verify_pins(world.pins, world.data)
    assert any("runs.csv: (seed, blinds) pairs differ" in b or "rows_sha256" in b for b in bad), bad


# ------------------------------------------------------------------------------------------------ stage two
def test_expected_final_rule():
    s = 3_003_392
    t = s + 1_000_000
    assert s10.expected_final(s, None) == s + 1_000_960
    assert s10.expected_final(s, t) == t                                   # a crash after the last milestone save
    assert s10.expected_final(s, s + 500_000) == s + 500_000 + 2560 * math.ceil(500_000 / 2560) == s + 1_001_760
    assert s10.expected_final(s, s + 51_200) == s + 51_200 + 2560 * 371


def test_finals_without_recovery_writes_the_expected_identities(world):
    code, o, rep = finals(world)
    assert code == 0, rep
    doc = json.loads(o.read_text())
    assert doc["tool"] == s10.FINALS_TOOL and sorted(doc["cells"]) == sorted(s10.new_cells())
    for k in (1, 2, 3):
        fz = sha(world.runs / f"shop10v_s{k}" / "final.zip")
        assert doc["finals"][f"{RUNS}/shop10v_s{k}/final.zip"] == fz
        for arm in ("A", "AO"):
            assert doc["cells"][s10.cell("shop10v", k, arm)] == ident("shop10v", k, arm, model=fz)
            assert doc["cells"][s10.cell("shop08c", k, arm)] == ident("shop08c", k, arm)
        assert f'"final_counter": {START[k] + 1_000_960}' in rep
    assert doc["pins"][s10.TEMPLATES_FILE] == sha(world.pins / s10.TEMPLATES_FILE)
    assert finals(world)[0] == 1                                          # never overwritten


ONE_WRONG_FIELD = {
    "seed": (lambda m: m["args"].update(seed=1), "manifest args.seed"),
    "obs version": (lambda m: m["args"].update(obs_version="v1"), "manifest args.obs_version"),
    "engine obs version": (lambda m: m["engine"].update(obs_version="v1"), "engine.obs_version"),
    "digest": (lambda m: m["engine"].update(v2_digest="0" * 64), "engine.v2_digest"),
    "module": (lambda m: m["engine"].update(module_sha256="a29e497e" + "0" * 56), "engine.module_sha256"),
    "dirty native tree": (lambda m: m["engine"].update(native_dirty=True), "engine.native_dirty"),
    "lr": (lambda m: m["effective"].update(learning_rate=0.0003), "effective.learning_rate"),
    "entropy": (lambda m: m["effective"].update(ent_coef=0.02), "effective.ent_coef"),
    "resume lr flag": (lambda m: m["args"].update(resume_lr=0.0003), "manifest args.resume_lr"),
    "init_from hash": (lambda m: m["init_from"].update(sha256="0" * 64), "manifest init_from"),
    "init_from path": (lambda m: m["init_from"].update(path=f"{RUNS}/shop08c_s1/final.zip"), "manifest init_from"),
    "target": (lambda m: m["args"].update(timesteps=m["args"]["timesteps"] + 2560), "manifest args.timesteps"),
    "rollout flag": (lambda m: m["args"].update(n_envs=4), "manifest args.n_envs"),
    "shop swaps": (lambda m: m["args"].update(shop_swaps=True), "manifest args.shop_swaps"),
    "anchor": (lambda m: m.update(milestone_anchor=0), "milestone_anchor"),
    "phantom recovery": (lambda m: m.update(recoveries=[{}, {}]), "2 recoveries"),
}


@pytest.mark.parametrize("field", sorted(ONE_WRONG_FIELD))
def test_finals_one_wrong_manifest_field_refuses(world, capsys, field):
    fn, reason = ONE_WRONG_FIELD[field]
    edit_manifest(world, 2, fn)
    finals_refused(world, capsys, reason)


def test_finals_counter_rollout_gates_and_files_refuse(world, capsys):
    s = START[1]
    fz = world.runs / "shop10v_s1" / "final.zip"
    write_zip(fz, s + 1_000_960 + 2560)                                    # one extra learning step
    finals_refused(world, capsys, "final counter 4006912 is not the frozen rule's 4004352")
    write_zip(fz, s + 1_000_000)                                           # an early final
    finals_refused(world, capsys, "is not the frozen rule's 4004352")
    write_zip(fz, s + 1_000_960, n_steps=640, n_envs=4)                    # 640 x 4 = 2560, but not the frozen loaded size
    finals_refused(world, capsys, "loaded rollout n_steps 640 x n_envs 4 is not the frozen 512 x 5")
    write_zip(fz, s + 1_000_960, n_steps=512, n_envs=4)                    # a changed rollout size: 2048, not 2560
    finals_refused(world, capsys, "loaded rollout n_steps 512 x n_envs 4 is not the frozen 512 x 5 = 2560")
    write_zip(fz, s + 1_000_960)
    assert finals(world, out="ok.json")[0] == 0
    g = world.runs / "shop10v_s3.gates"
    (g / f"health_s3_{START[3] + 500_000}.pass").unlink()
    finals_refused(world, capsys, f"health_s3_{START[3] + 500_000}.pass missing")
    (g / f"health_s3_{START[3] + 500_000}.pass").touch()
    for f in ("shop10v_gate_stop_s3_3253392.fired", "shop10v_gate_untrunk_s2_final.waived", "shop10v_s2_stopped_3503392"):
        (world.runs / f).touch()
        finals_refused(world, capsys, f"{f} present")
        (world.runs / f).unlink()
    (world.runs / "shop10v_s2.recovery_attempt").write_text("{}")         # an attempt that failed before the append
    finals_refused(world, capsys, "an attempt that failed before the manifest append uses the allowance")


@pytest.mark.parametrize("offset", [500_000, 1_000_000, 51_200])
def test_finals_with_one_recovery_passes(world, offset):
    make_run(world.runs, 2, recover_at=START[2] + offset)
    code, o, rep = finals(world)
    assert code == 0, rep
    assert f'"recovery_c": {START[2] + offset}' in rep
    assert f'"final_counter": {s10.expected_final(START[2], START[2] + offset)}' in rep


RECOVERY_REFUSALS = {
    "wrong recovered final counter": None,
    "non-latest checkpoint": None,
    "listed milestones": None,
    "duplicate attempt key": None,
    "missing milestone list": None,
    "not reconciled": None,
    "substituted checkpoint": None,
    "changed recovery recipe": None,
    "changed recovery runtime": None,
    "changed recovery module": None,
    "changed checkpoint rollout": None,
    "sidecar counter": None,
    "C beyond T": None,
    "no attempt file": None,
    "second attempt file": None,
}


@pytest.mark.parametrize("case", sorted(RECOVERY_REFUSALS))
def test_finals_recovery_refusals(world, capsys, case):
    k, s = 2, START[2]
    c = s + 500_000
    mil = c
    ck = world.runs / "shop10v_s2" / "ckpt" / f"ppo_{mil}_steps.zip"
    if case == "wrong recovered final counter":                            # the no-recovery count after a recovery
        make_run(world.runs, k, recover_at=c, final=s + 1_000_960)
        reason = "is not the frozen rule's"
    elif case == "non-latest checkpoint":                                  # the lane chose the latest, the trainer
        make_run(world.runs, k, recover_at=c)                              # resumed an older one
        ap = world.runs / "shop10v_s2.recovery_attempt"
        newer = mil + 50_000
        ap.write_text(ap.read_text().replace(f"ppo_{mil}_steps.zip milestone {mil}", f"ppo_{newer}_steps.zip milestone {newer}"))
        reason = "a non-latest or substituted checkpoint"
    elif case == "listed milestones":
        make_run(world.runs, k, recover_at=c)
        ap = world.runs / "shop10v_s2.recovery_attempt"
        head, listed = ap.read_text().split(" complete_milestones ")       # replace the list (one key, never two)
        ap.write_text(f"{head} complete_milestones {listed.split()[0]},{mil + 50_000}\n")
        reason = "not the latest complete milestone"
    elif case == "duplicate attempt key":                                  # a second, valid list after the lane's:
        make_run(world.runs, k, recover_at=c)                              # a lenient parser would keep the last one
        ap = world.runs / "shop10v_s2.recovery_attempt"
        ap.write_text(ap.read_text().strip() + f" complete_milestones {s + 50_000},{mil}\n")
        reason = "a non-latest or substituted checkpoint, or a recovery the lane did not record"
    elif case == "missing milestone list":                               # an attempt line without the lane's list
        make_run(world.runs, k, recover_at=c)
        ap = world.runs / "shop10v_s2.recovery_attempt"
        ap.write_text(ap.read_text().split(" complete_milestones ")[0] + "\n")
        reason = "or the list is missing"
    elif case == "not reconciled":
        make_run(world.runs, k, recover_at=c)
        (world.runs / "shop10v_s2.recovery_reconciled").unlink()
        reason = "recovery_reconciled missing or not reconciled"
    elif case == "substituted checkpoint":
        make_run(world.runs, k, recover_at=c)
        write_zip(ck, c, tag="another model")
        reason = "differs from the manifest's (substituted)"
    elif case == "changed recovery recipe":
        make_run(world.runs, k, recover_at=c)
        edit_manifest(world, k, lambda m: m["recoveries"][0]["args"].update(resume_ent_coef=0.02))
        reason = "recovery args.resume_ent_coef"
    elif case == "changed recovery runtime":
        make_run(world.runs, k, recover_at=c)
        edit_manifest(world, k, lambda m: m["recoveries"][0].update(torch="2.15.0"))
        reason = "recovery torch"
    elif case == "changed recovery module":
        make_run(world.runs, k, recover_at=c)
        edit_manifest(world, k, lambda m: m["recoveries"][0]["engine"].update(module_sha256="9" * 64))
        reason = "recovery.engine.module_sha256"
    elif case == "changed checkpoint rollout":
        make_run(world.runs, k, recover_at=c)
        write_zip(ck, c, n_steps=256, n_envs=10, tag="shop10v_s2")
        edit_manifest(world, k, lambda m: m["recoveries"][0]["checkpoint"].update(sha256=sha(ck)))
        reason = "recovery checkpoint: loaded rollout n_steps 256 x n_envs 10"
    elif case == "sidecar counter":
        make_run(world.runs, k, recover_at=c)
        sp = ck.with_suffix(".json")
        sd = json.loads(sp.read_text())
        sd["num_timesteps"] = c + 5
        sp.write_text(json.dumps(sd))
        reason = "(milestone, counter, anchor)"
    elif case == "C beyond T":
        make_run(world.runs, k, recover_at=s + 1_002_560)
        reason = "is not within"
    elif case == "no attempt file":
        make_run(world.runs, k, recover_at=c)
        (world.runs / "shop10v_s2.recovery_attempt").unlink()
        reason = "a manifest recovery entry without the lane's attempt file"
    else:
        make_run(world.runs, k, recover_at=c)
        (world.runs / "shop10v_s2.recovery_attempt.2").write_text("{}")
        reason = "recovery attempt files"
    finals_refused(world, capsys, reason)


# ------------------------------------------------------------------------------------------------ panel results
def row(seed: int, blinds: int, ao: bool) -> dict:
    r = {"seed": seed, "blinds": blinds, "ante": 3, "won": int(blinds >= 24), "steps": 100, "dead_end": 0,
         "masked_taken": 0, "visits": [], "interest": "", "exposure_decisions": 10, "exposure_conditions": 1,
         "exposure_diff_any": 1, "exposure_diff_core": 0}
    if ao:
        r.update({"engine_steps": 100, "agent_steps": 100, "rule_swaps": 0, "ao_swaps": 0, "ao_firings": 0,
                  "ao_changing_firings": 0})
    return r


def make_job(run: str, k: int, arm: str, blinds, identity: dict, deals) -> dict:
    return {"agent": s10.agent(run, k), "arm": arm, "model": f"{RUNS}/{run}_s{k}/final.zip", "identity": identity,
            "rows": [row(s, blinds(run, k, arm, s), arm == "AO") for s in deals],
            "game_end": [{"seed": s, "outcome": "lost", "end_phase": "selecting_hand", "steps": 100} for s in deals],
            "ao_log": [], "events": [{"seed": deals[0], "action": "Buy"}], "hand_events": [], "blinds": [], "hands": [],
            "af_changes": [], "af_sales": [], "offers": [], "seconds": 1.0}


def zero(run, k, arm, s):
    return ref_blinds(k, s, arm)


def results(w, expected: Path, blinds=zero, mutate=None, name="results.json", deals=PANEL) -> Path:
    cells = json.loads(expected.read_text())["cells"]
    jobs = [make_job(run, k, arm, blinds, json.loads(json.dumps(cells[s10.cell(run, k, arm)])), list(deals))
            for run in ("shop10v", "shop08c") for k in (1, 2, 3) for arm in ("A", "AO")]
    res = {"thresholds": {"buy_bar": 0.01}, "seed_offset": deals[0], "n": len(deals), "results": jobs}
    if mutate:
        mutate(res)
    p = w.tmp / name
    p.write_text(json.dumps(res))
    return p


def validity(w, expected: Path, res: Path, name="V.json", *extra) -> tuple[int, Path]:
    v = w.tmp / name
    return s10.main(["validity", "--expected", str(expected), "--results", str(res), "--json-out", str(v),
                     "--pins-dir", str(w.pins), "--data", str(w.data), *map(str, extra)]), v


def readout(w, v: Path, expected: Path, res, out="readout") -> tuple[int, str]:
    o = w.tmp / out
    res = res if isinstance(res, list) else [res]
    code = s10.main(["readout", "--validity", str(v), "--expected", str(expected), "--results", *map(str, res),
                     "--pins-dir", str(w.pins), "--data", str(w.data), "--out", str(o)])
    return code, (o / "readout.txt").read_text()


def refused(code: int, text: str, reason: str) -> None:
    assert code == 1, text
    assert reason in text, text
    assert "NO READOUT" in text and "D (copies-mean" not in text, text


@pytest.fixture
def chain(world):
    code, exp, rep = finals(world)
    assert code == 0, rep
    return SimpleNamespace(w=world, exp=exp, pd=["--pins-dir", str(world.pins), "--data", str(world.data)])


def test_equal_rows_give_zero_and_the_full_format(chain):
    w = chain.w
    res = results(w, chain.exp)
    code, v = validity(w, chain.exp, res)
    assert code == 0, v.read_text()
    code, text = readout(w, v, chain.exp, res)
    assert code == 0, text
    for label in ("R1:", "R2:", "R3 (R1 on arm A):", "R3 (R2 on arm A):"):
        assert label in text
    assert text.count("D (copies-mean per deal, 300 deals): +0.000 +/- 0.000 (CI +0.000 to +0.000); h 0.000") == 4
    assert text.count("descriptive; no decision rule; no base gate") == 4
    assert text.count("INAPPLICABLE to this pass (round 11 Q4)") == 4 and "D < h - 0.3 = -0.300" in text
    assert "copy 2: shop10v_s2+ov2+shopAO" in text and "wins 0 vs 0" in text
    assert "R4 diagnostics" in text and "exposure {'exposure_decisions': 3000" in text
    assert not any(t in text for t in TOKENS), text
    inputs = json.loads((w.tmp / "readout" / "inputs.json").read_text())
    assert inputs[sc.rel(res)] == sha(res) and inputs[sc.rel(chain.exp)] == sha(chain.exp)


def test_readout_numbers_match_the_ci_formula(chain):
    w = chain.w
    d10 = lambda k, s: ((s * (k + 2)) % 5) - 2           # noqa: E731
    d08 = lambda k, s: (s + k) % 3 - 1                    # noqa: E731

    def blinds(run, k, arm, s):
        return ref_blinds(k, s, arm) + (d10(k, s) if run == "shop10v" else d08(k, s)) + 30

    res = results(w, chain.exp, blinds=blinds)
    code, v = validity(w, chain.exp, res)
    assert code == 0
    code, text = readout(w, v, chain.exp, res)
    assert code == 0, text
    r1 = sc.copies_mean_ci([[d10(k, s) + 30 for s in PANEL] for k in (1, 2, 3)])
    r2 = sc.copies_mean_ci([[d10(k, s) - d08(k, s) for s in PANEL] for k in (1, 2, 3)])
    assert f"{sc.fmt(*r1)}; h {r1[1]:.3f}" in text and f"{sc.fmt(*r2)}; h {r2[1]:.3f}" in text
    assert f"D < h - 0.3 = {r2[1] - 0.3:+.3f}; here D {r2[0]:+.3f}" in text
    assert "wins 300 vs 0" in text                                       # every shop10v game at 24+ blinds


def test_validity_deal_range_is_a_parameter_and_the_readout_refuses_non_panel_or_smoke(chain):
    w = chain.w
    smoke = w.tmp / "smoke_expected.json"
    smoke.write_text(s10.text_json({"tool": s10.SMOKE_TOOL, "cells": json.loads(chain.exp.read_text())["cells"]}))
    deals = range(909_000, 909_010)
    res = results(w, smoke, deals=deals, name="smoke.json")
    code, v = validity(w, smoke, res, "Vs.json", "--seeds", 10, "--seed-offset", 909_000)
    assert code == 0, v.read_text()
    assert json.loads(v.read_text())["seeds"] == [909_000, 909_010]
    code, _ = validity(w, smoke, res, "Vs_panel.json")                  # the production default range: refused
    assert code == 1
    refused(*readout(w, v, smoke, res), "validity was not run on the panel")
    panel_res = results(w, smoke, name="panel_smoke.json")             # panel deals but a smoke pin: refused too
    code, vp = validity(w, smoke, panel_res, "Vp.json")
    assert code == 0
    refused(*readout(w, vp, smoke, panel_res, out="r2"), "is a shop10_check expect-smoke file")


VALIDITY_FAILURES = {
    "masked action": (lambda r: r["results"][1]["rows"][7].update(masked_taken=1), "shop10v_s1+ov2+shopAO", "masked_taken 1"),
    "truncated": (lambda r: r["results"][6]["game_end"][0].update(outcome="truncated"), "shop08c_s1+ov2", "truncated"),
    "dead end": (lambda r: r["results"][2]["rows"][0].update(dead_end=1), "shop10v_s2+ov2", "dead end"),
    "AO accounting": (lambda r: r["results"][3]["rows"][5].update(rule_swaps=1), "shop10v_s2+ov2+shopAO", "steps 100"),
    "missing deal": (lambda r: r["results"][4]["rows"].pop(), "shop10v_s3+ov2", "deals are not exactly"),
    "identity": (lambda r: r["results"][9]["identity"].update(bell_guard=2), "shop08c_s2+ov2+shopAO",
                 "identity differs from the expected identity in ['bell_guard']"),
    "trained version": (lambda r: r["results"][8]["identity"]["obs"].update(trained_obs_version="v2"), "shop08c_s2+ov2",
                        "trained_obs_version 'v2', expected 'v1'"),
}


@pytest.mark.parametrize("case", sorted(VALIDITY_FAILURES))
def test_validity_failures_and_the_readout_refuses(chain, case):
    w = chain.w
    fn, cell_name, reason = VALIDITY_FAILURES[case]
    res = results(w, chain.exp, mutate=fn)
    code, v = validity(w, chain.exp, res)
    V = json.loads(v.read_text())
    assert code == 1 and V["status"] == "INVALID RUN"
    assert any(reason in f for f in V["cells"][cell_name]["failures"]), V["cells"][cell_name]["failures"]
    refused(*readout(w, v, chain.exp, res), "validity status is not PASS")


def test_validity_template_check_and_missing_copy(chain):
    w = chain.w
    # an expected file whose shop10v cell left the template (but for the model hash): the template check fires
    doc = json.loads(chain.exp.read_text())
    doc["cells"]["shop10v_s1+ov2"]["recorder"]["version"] = 9
    e2 = w.tmp / "exp_drift.json"
    e2.write_text(s10.text_json(doc))
    res = results(w, e2, name="drift.json")
    code, v = validity(w, e2, res, "Vd.json")
    assert code == 1
    assert json.loads(v.read_text())["cells"]["shop10v_s1+ov2"]["failures"] == [
        "shop10v_s1+ov2: identity differs from its stage-one template (but for the model hash) in ['recorder']"]
    # a missing copy
    res = results(w, chain.exp, mutate=lambda r: r.update(results=[j for j in r["results"] if j["agent"] != "shop10v_s2+ov2"]),
                  name="no_s2.json")
    code, v = validity(w, chain.exp, res, "Vm.json")
    assert code == 1 and "missing jobs" in json.loads(v.read_text())["structure_failures"][0]
    refused(*readout(w, v, chain.exp, res), "validity status is not PASS")


def test_readout_refusals(chain):
    w = chain.w
    res = results(w, chain.exp)
    _, v = validity(w, chain.exp, res)
    other = results(w, chain.exp, blinds=lambda run, k, arm, s: 1, name="other.json")
    refused(*readout(w, v, chain.exp, other, out="r1"), "validity was computed on other results files")
    refused(*readout(w, v, chain.exp, [], out="r2"), "--results is required")
    e2 = w.tmp / "exp_copy.json"
    e2.write_text(json.dumps(json.loads(chain.exp.read_text())))
    refused(*readout(w, v, e2, res, out="r3"), "is not the file validity used")
    # a validity JSON whose results hash is patched to a changed file: the readout's own identity check refuses
    changed = results(w, chain.exp, mutate=lambda r: r["results"][0]["identity"].update(bell_guard=7), name="changed.json")
    V = json.loads(v.read_text())
    V["results"] = [{"path": sc.rel(changed), "sha256": sha(changed)}]
    v2 = w.tmp / "V_patched.json"
    v2.write_text(json.dumps(V))
    refused(*readout(w, v2, chain.exp, changed, out="r4"), "shop10v_s1+ov2: identity differs from the expected identity")
    # comparator (i): a changed recorded shop09 row, then a changed recorded identity
    ps = w.data / "per_seed.csv"
    good = ps.read_bytes()
    ps.write_bytes(good.replace(f"shop04c_s1+ov2+shopAO,greedy,100010,{ref_blinds(1, 100010, 'AO')}\r\n".encode(),
                                b"shop04c_s1+ov2+shopAO,greedy,100010,23\r\n"))
    refused(*readout(w, v, chain.exp, res, out="r5"), "stage-one pins: shop09_reference_manifest.json")
    ps.write_bytes(good)
    ip = w.data / "shop_baseline" / "shop04c_s3+ov2+ownshop" / "identity.json"
    d = json.loads(ip.read_text())
    d["model_sha256"] = "0" * 64
    ip.write_text(json.dumps(d, indent=1) + "\n")
    refused(*readout(w, v, chain.exp, res, out="r6"), "stage-one pins: shop09_reference_manifest.json")
    o = w.tmp / "busy"
    o.mkdir()
    (o / "x").write_text("x")
    assert s10.main(["readout", "--validity", str(v), "--expected", str(chain.exp), "--results",
                    str(res), "--pins-dir", str(w.pins), "--data", str(w.data), "--out", str(o)]) == 1


def patched_validity(w, v: Path, res: Path, name: str) -> Path:
    """A copy of a PASS validity JSON bound to another results file (its sha256), so the readout's own checks are
    reached instead of validity's binding."""
    V = json.loads(v.read_text())
    V["results"] = [{"path": sc.rel(res), "sha256": sha(res)}]
    p = w.tmp / name
    p.write_text(json.dumps(V))
    return p


def test_readout_own_coverage_and_blinds_binding(chain):
    """With validity's results hash patched, the readout itself refuses a missing deal, a duplicate deal, a missing copy
    and blinds that differ from the validated cell."""
    w = chain.w
    res = results(w, chain.exp)
    _, v = validity(w, chain.exp, res)
    cases = {
        "missing deal": (lambda r: r["results"][1]["rows"].pop(), "shop10v_s1+ov2+shopAO: missing deals (1) [100299]"),
        "duplicate deal": (lambda r: r["results"][7]["rows"].append(dict(r["results"][7]["rows"][0])),
                           "shop08c_s1+ov2+shopAO: duplicate deals [100000]"),
        "missing copy": (lambda r: r.update(results=[j for j in r["results"] if j["agent"] != "shop08c_s3+ov2"]),
                         "missing jobs"),
        "changed blinds": (lambda r: r["results"][3]["rows"][4].update(blinds=23),
                           "shop10v_s2+ov2+shopAO: per-deal blinds differ from the validated cell"),
    }
    for i, (case, (fn, reason)) in enumerate(sorted(cases.items())):
        bad = results(w, chain.exp, mutate=fn, name=f"own_{i}.json")
        refused(*readout(w, patched_validity(w, v, bad, f"Vown_{i}.json"), chain.exp, bad, out=f"own_{i}"), reason)


def test_capability_refusal_reaches_the_readout(chain, monkeypatch):
    """With every input valid, a pair the capability refuses (here: an allow-list without copy 3's R2 pair) refuses the
    readout before any contrast."""
    w = chain.w
    res = results(w, chain.exp)
    _, v = validity(w, chain.exp, res)
    full = s10.allow_list()
    monkeypatch.setattr(s10, "allow_list", lambda: full - {("shop10v_s3+ov2+shopAO", "shop08c_s3+ov2+shopAO")})
    refused(*readout(w, v, chain.exp, res), "not in the frozen allow-list")


def test_record_from_the_validated_bytes(chain):
    pytest.importorskip("jackdaw._core")
    w = chain.w
    res = results(w, chain.exp)
    code, v = validity(w, chain.exp, res)
    assert code == 0
    before = sha(res)
    out = w.tmp / "recorded"
    assert s10.main(["record", "--validity", str(v), "--results", str(res), "--data-out", str(out), "--entry", "test",
                     *chain.pd]) == 0
    assert sha(res) == before
    rows = sc.read_greedy(out / "per_seed.csv")
    assert sorted(rows) == sorted(s10.new_cells()) and all(len(rows[n]) == 300 for n in rows)
    assert (out / "shop_baseline" / "shop10v_s1+ov2+ownshop" / "identity.json").exists()
    assert (out / "shop_baseline" / "shop08c_s3+ov2+shopAO" / "identity.json").exists()
    rec = sc.strip_record_keys(json.loads((out / "shop_baseline" / "shop10v_s2+ov2+shopAO" / "identity.json").read_text()))
    assert rec == json.loads(chain.exp.read_text())["cells"]["shop10v_s2+ov2+shopAO"]
    other = results(w, chain.exp, blinds=lambda run, k, arm, s: 2, name="other.json")
    assert s10.main(["record", "--validity", str(v), "--results", str(other), "--data-out", str(w.tmp / "r2"), *chain.pd,
                     "--entry", "test"]) == 1
    assert not (w.tmp / "r2").exists()
    # a smoke validity records only with --smoke, and then into a non-production folder
    smoke, sres, sv = smoke_validity(chain)
    assert s10.main(["record", "--validity", str(sv), "--results", str(sres), "--data-out", str(w.tmp / "r3"),
                     "--entry", "test", *chain.pd]) == 1 and not (w.tmp / "r3").exists()
    assert s10.main(["record", "--smoke", "--validity", str(sv), "--results", str(sres), "--data-out",
                     str(w.tmp / "r3"), "--entry", "smoke", *chain.pd]) == 0
    assert sorted(sc.read_greedy(w.tmp / "r3" / "per_seed.csv")) == sorted(s10.new_cells())


def test_record_uses_the_bytes_it_hashed_when_the_file_is_replaced_mid_record(chain, monkeypatch):
    """Sol code r1 finding 2 (test sharpened per Sol code r2 finding 4): the results file is replaced on disk right after
    record's first read of it; any later reopen (the r1 hash-then-reopen defect) would see the replacement. Only the
    validated rows may be recorded."""
    pytest.importorskip("jackdaw._core")
    w = chain.w
    res = results(w, chain.exp)
    code, v = validity(w, chain.exp, res)
    assert code == 0
    clean = w.tmp / "rec_clean"
    assert record(chain, v, res, clean) == 0
    other = results(w, chain.exp, blinds=lambda run, k, arm, s: 2, name="other_mid.json")
    real_read = Path.read_bytes
    swapped = []

    def read_then_swap(self):                           # the first read of res returns the original bytes, then the
        data = real_read(self)                          # file on disk is replaced once
        if not swapped and self.resolve() == res.resolve():
            res.write_bytes(real_read(other))
            swapped.append(True)
        return data

    monkeypatch.setattr(Path, "read_bytes", read_then_swap)
    tampered = w.tmp / "rec_tampered"
    assert record(chain, v, res, tampered) == 1         # the change is still reported
    assert swapped
    assert sc.read_greedy(tampered / "per_seed.csv") == sc.read_greedy(clean / "per_seed.csv")   # validated rows only


def test_record_refuses_a_results_file_named_twice_or_a_byte_identical_copy(chain):
    """Sol code r2 finding 1: the same validated jobs may not reach the writer twice; distinct files that partition the
    twelve cells still record."""
    pytest.importorskip("jackdaw._core")
    w = chain.w
    res = results(w, chain.exp)
    code, v = validity(w, chain.exp, res)
    assert code == 0
    copy_ = w.tmp / "results_copy.json"
    copy_.write_bytes(res.read_bytes())
    alias = w.tmp / "results_alias.json"                 # a symlink: another name for the same file
    alias.symlink_to(res)
    for i, files in enumerate(([res, res], [res, alias], [res, copy_])):
        out = w.tmp / f"dup{i}"
        assert s10.main(["record", "--validity", str(v), "--results", *map(str, files), "--data-out", str(out),
                         "--entry", "t", *chain.pd]) == 1
        assert not out.exists()
    keep = lambda arm: lambda d: d.update(results=[j for j in d["results"] if j["arm"] == arm])
    ra = results(w, chain.exp, mutate=keep("A"), name="part_A.json")
    rb = results(w, chain.exp, mutate=keep("AO"), name="part_AO.json")
    vp = w.tmp / "Vparts.json"
    assert s10.main(["validity", "--expected", str(chain.exp), "--results", str(ra), str(rb), "--json-out", str(vp),
                     "--pins-dir", str(w.pins), "--data", str(w.data)]) == 0
    out = w.tmp / "parts"
    assert s10.main(["record", "--validity", str(vp), "--results", str(ra), str(rb), "--data-out", str(out),
                     "--entry", "t", *chain.pd]) == 0
    rows = sc.read_greedy(out / "per_seed.csv")
    assert sorted(rows) == sorted(s10.new_cells()) and all(len(rows[n]) == 300 for n in rows)


# ------------------------------------------------------------------------------------------------ review-diff r1
def smoke_validity(chain) -> tuple[Path, Path, Path]:
    """(a smoke expected file, smoke results on 10 non-panel deals, their PASS validity JSON)."""
    w = chain.w
    smoke = w.tmp / "smoke_expected_r.json"
    smoke.write_text(s10.text_json({"tool": s10.SMOKE_TOOL, "cells": json.loads(chain.exp.read_text())["cells"]}))
    sres = results(w, smoke, deals=range(909_600, 909_610), name="smoke_r.json")
    code, sv = validity(w, smoke, sres, "Vsmoke_r.json", "--seeds", 10, "--seed-offset", 909_600)
    assert code == 0, sv.read_text()
    return smoke, sres, sv


def record(chain, v: Path, res: Path, out: Path, *extra) -> int:
    return s10.main(["record", "--validity", str(v), "--results", str(res), "--data-out", str(out), "--entry", "t",
                     *chain.pd, *map(str, extra)])


def test_record_guard_production_needs_the_panel_and_the_finals_file(chain, capsys):
    """Spec 2 / Standards: a production record refuses a non-panel validity and a smoke expected file; --smoke refuses
    the production data folder. Every refusal comes before the engine is imported and before anything is written."""
    w = chain.w
    smoke, sres, sv = smoke_validity(chain)
    out = w.tmp / "rec"
    assert record(chain, sv, sres, out) == 1
    assert "REFUSED validity was not run on the panel" in capsys.readouterr().out and not out.exists()
    pres = results(w, smoke, name="panel_smoke_r.json")                  # panel deals, but a smoke expected file
    code, pv = validity(w, smoke, pres, "Vpanel_smoke_r.json")
    assert code == 0
    assert record(chain, pv, pres, out) == 1
    assert "a production record needs the stage-two shop10_check finals file" in capsys.readouterr().out
    assert not out.exists()
    for prod in ("data/jackdaw_0.2.3", str(s10.DEFAULT_DATA)):            # relative and absolute
        before = sorted(p.name for p in s10.DEFAULT_DATA.iterdir()) if s10.DEFAULT_DATA.exists() else None
        assert record(chain, sv, sres, Path(prod), "--smoke") == 1
        assert "never go into the production data folder" in capsys.readouterr().out
        assert (sorted(p.name for p in s10.DEFAULT_DATA.iterdir()) if s10.DEFAULT_DATA.exists() else None) == before


def tamper(path: Path) -> None:
    doc = json.loads(path.read_text())
    cell_ = sorted(doc["cells"])[0]
    doc["cells"][cell_]["bell_guard"] = 9
    path.write_text(s10.text_json(doc))


@pytest.mark.parametrize("pin", [s10.TEMPLATES_FILE, s10.SHOP08C_FILE])
def test_a_tampered_stage_one_pin_refuses_every_later_step(chain, capsys, pin):
    """Spec 1: finals, validity, record and the readout each run the stage-one verification first; a pin file changed
    after pins.sha256 refuses them all."""
    w = chain.w
    res = results(w, chain.exp)
    code, v = validity(w, chain.exp, res)
    assert code == 0
    tamper(w.pins / pin)
    capsys.readouterr()
    code, o, _ = finals(w, out="tampered.json")
    out = capsys.readouterr().out
    assert code == 1 and not o.exists() and "REFUSED stage-one pins: " in out, out
    assert f"{pin}: sha256 differs from pins.sha256" in out, out
    code, v2 = validity(w, chain.exp, res, "Vt.json")
    V = json.loads(v2.read_text())
    assert code == 1 and V["status"] == "INVALID RUN"
    sf = V["structure_failures"]
    assert any(f.startswith("REFUSED stage-one pins: ") and f"{pin}: sha256 differs" in f for f in sf), sf
    capsys.readouterr()
    assert record(chain, v, res, w.tmp / "rec_t") == 1 and not (w.tmp / "rec_t").exists()
    assert f"{pin}: sha256 differs from pins.sha256" in capsys.readouterr().out
    refused(*readout(w, v, chain.exp, res, out="rt"), f"{pin}: sha256 differs from pins.sha256")


def test_an_expected_file_not_derived_from_the_pins_refuses(chain, capsys):
    """Spec 1: the readout (and a production record) accept only a finals file derived from the verified pins: its
    recorded pin hashes must equal pins.sha256's and its cells the derivation. Validity alone does not see either."""
    w = chain.w
    # (a) a shop08c cell changed in the expected file (not in the pins): validity passes, the chain refuses
    doc = json.loads(chain.exp.read_text())
    doc["cells"]["shop08c_s1+ov2"]["bell_guard"] = 9
    ea = w.tmp / "exp_cell.json"
    ea.write_text(s10.text_json(doc))
    res = results(w, ea, name="res_cell.json")
    code, v = validity(w, ea, res, "Va.json")
    assert code == 0, v.read_text()
    refused(*readout(w, v, ea, res, out="ra"), "the expected cell shop08c_s1+ov2 is not the derivation")
    assert record(chain, v, res, w.tmp / "rec_a") == 1 and not (w.tmp / "rec_a").exists()
    assert "the expected cell shop08c_s1+ov2 is not the derivation" in capsys.readouterr().out
    # (b) the recorded stage-one hashes are not pins.sha256's
    for key in (s10.TEMPLATES_FILE, s10.SHOP08C_FILE, s10.PINS_LIST):
        doc = json.loads(chain.exp.read_text())
        doc["pins"][key] = "0" * 64
        eb = w.tmp / f"exp_pins_{key}.json"
        eb.write_text(s10.text_json(doc))
        res = results(w, eb, name=f"res_pins_{key}.json")
        code, v = validity(w, eb, res, f"Vb_{key}.json")
        assert code == 0
        refused(*readout(w, v, eb, res, out=f"rb_{key}"), f"records {key} sha256 0000000000000000, not the verified")
        assert record(chain, v, res, w.tmp / "rec_b") == 1
        assert "not derived from these stage-one pins" in capsys.readouterr().out
    # (c) a shop10v cell whose model hash is not the recorded final.zip hash
    doc = json.loads(chain.exp.read_text())
    doc["finals"][f"{RUNS}/shop10v_s3/final.zip"] = "1" * 64
    ec = w.tmp / "exp_final.json"
    ec.write_text(s10.text_json(doc))
    res = results(w, ec, name="res_final.json")
    code, v = validity(w, ec, res, "Vc.json")
    assert code == 0
    refused(*readout(w, v, ec, res, out="rc"), "the expected cell shop10v_s3+ov2 is not the derivation")


@pytest.mark.parametrize("content, reason", [
    (None, "final S1-S3 readout shop10v_s2.gates/stop_s2_final.readout missing"),
    ("Traceback (most recent call last):\nexit 1\n", "is not a readout"),
    (json.dumps(FINAL_STOP) + "\n", "is not a readout"),
    ("exit 0\n", "is not a readout"),
])
def test_finals_requires_the_final_stop_readout(world, capsys, content, reason):
    """Spec 4: stage two requires each copy's final S1-S3 readout record (a JSON line, then exit 0 or 3)."""
    p = world.runs / "shop10v_s2.gates" / "stop_s2_final.readout"
    if content is None:
        p.unlink()
    else:
        p.write_text(content)
    finals_refused(world, capsys, reason)


def test_finals_reports_a_fired_final_readout_without_judging_it(world):
    fired = {**FINAL_STOP, "fired": ["S1"]}
    (world.runs / "shop10v_s3.gates" / "stop_s3_final.readout").write_text(json.dumps(fired) + "\nexit 3\n")
    code, _, rep = finals(world)
    assert code == 0, rep
    assert f"shop10v_s3 final S1-S3 readout (a readout, not a gate): exit 3, {json.dumps(fired, sort_keys=True)}" in rep
    assert "shop10v_s1 final S1-S3 readout (a readout, not a gate): exit 0" in rep


def test_parse_attempt_refuses_duplicate_keys():
    line = ("attempt 2026-11-14T00:00:00Z lane_pid 1 checkpoint X milestone 5 num_timesteps 5 sha256 S target 9 start 0 "
            "recoveries_before 0 complete_milestones 5")
    assert s10.parse_attempt(line)["complete_milestones"] == [5]
    assert s10.parse_attempt(line + " complete_milestones 5") == {}
    assert s10.parse_attempt(line + " milestone 5") == {}
    assert s10.parse_attempt(line + " attempt 2026") == {}
    assert s10.parse_attempt('{"checkpoint": "X", "milestone": 5}') == {}         # no JSON form
    assert s10.parse_attempt(line + "\n" + line) == {}


def test_diagnostics_print_missing_never_zero():
    rows = [row(s, 3, True) for s in PANEL[:3]]
    del rows[1]["exposure_diff_core"]
    del rows[2]["masked_taken"]
    job = make_job("shop10v", 1, "AO", zero, ident("shop10v", 1, "AO"), PANEL[:3])
    job["rows"] = rows
    text = "\n".join(s10.diagnostics("shop10v_s1+ov2+shopAO", job))
    assert "'exposure_diff_core': 'missing (1 of 3 rows)'" in text and "'exposure_decisions': 30" in text
    assert "masked_taken missing (1 of 3 rows)" in text and "AO rule swaps 0" in text
    assert "mean blinds (descriptive, no CI)" in text
    a = make_job("shop10v", 1, "A", zero, ident("shop10v", 1, "A"), PANEL[:3])
    assert "AO rule swaps n/a (arm A)" in "\n".join(s10.diagnostics("shop10v_s1+ov2", a))


# ------------------------------------------------------------------------------------------------ the committed pins
PINS = s10.DEFAULT_PINS


@pytest.mark.skipif(not (PINS / s10.PINS_LIST).exists() or not (s10.DEFAULT_DATA / "per_seed.csv").exists(),
                    reason="stage-one pins not committed yet")
def test_committed_stage_one_pins_verify():
    assert s10.verify_pins(PINS, s10.DEFAULT_DATA) == []
    tm = json.loads((PINS / s10.TEMPLATES_FILE).read_text())["cells"]
    s8 = json.loads((PINS / s10.SHOP08C_FILE).read_text())["cells"]
    assert {c["obs"]["v2_digest"] for c in [*tm.values(), *s8.values()]} == {V2}
    finals = sc.read_start_models(s10.FINALS_SHOP08C)
    for k in (1, 2, 3):
        assert s8[f"shop08c_s{k}+ov2"]["model_sha256"] == finals[f"{RUNS}/shop08c_s{k}/final.zip"]
    _ = np  # numpy imported for parity with the shop09 tests' environment
