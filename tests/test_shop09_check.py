"""scripts/shop09_check.py and scripts/obs_version.py (shop09 plan sections 5 and 6): the pinned v1 reference manifest,
the frozen expected identities, the validity of the v2 cells, the 6b rule and the cross-version validator.

Synthetic data only, built in tmp_path in the shapes the real files have: per_seed.csv and runs.csv with CRLF line ends
(csv module default), identity.json as `rust_shop_panel.record` writes it, results.json jobs as `rust_shop_panel.run_job`
returns them, and an expected-identities file in `shop09_check.py expect`'s form. No game engine, no model file. Two
optional tests read the real data/jackdaw_0.2.3 references and the real shop04c finals; each is skipped when they are
absent.

Every verdict reads `--results` (the per-seed-only route is removed, Sol code r1 finding 2). Refusal tests build a
passing validity JSON first and then corrupt only what the verdict reads (the recorded per_seed rows and identity.json
of the `--per-seed` cross-check, or the results with validity's hash binding patched), so each named reason is reached
rather than shadowed by an earlier guard; every refusal is checked to print neither decision token and its reason.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import math
import statistics
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import raw_files as rf  # noqa: E402
import obs_version as ov  # noqa: E402
import shop09_check as sc  # noqa: E402

PANEL = list(range(100_000, 100_300))
MODEL = {k: hashlib.sha256(f"model {k}".encode()).hexdigest() for k in (1, 2, 3)}
MODEL_PATH = {k: f"runs/test/shop04c_s{k}/final.zip" for k in (1, 2, 3)}
ENGINE = {"version": "0.2.3", "wheel": "jackdaw-0.2.3-test.whl", "wheel_sha256": "e" * 64}
FLAGS = {"actions": 640, "discard_menu": True, "honest_menu": True, "shop_actions": True}
OBS_V2 = {"eval_obs_version": "v2", "trained_obs_version": "v1", "v2_digest": "d" * 64}
TOKENS = (sc.ESCALATE, sc.KEEP)


def v1_ao(k: int, s: int) -> int:
    return (s * 7 + k) % 20


def v1_a(k: int, s: int) -> int:
    return (s * 3 + k) % 18


def write_crlf(path: Path, lines: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(("\r\n".join(lines) + "\r\n").encode())


def v1_identity(k: int, ao: bool) -> dict:
    return {"model": MODEL_PATH[k], "model_sha256": MODEL[k], "engine": ENGINE, "flags": FLAGS, "bell_guard": 1,
            "recorder": {"version": 1}, **({"ao": {"version": 1}} if ao else {}),
            "thresholds": {"buy_bar": 0.01}}


# ------------------------------------------------------------------------------------------------ fixtures
@pytest.fixture
def env(tmp_path):
    """A v1 data folder with the six references, start_models.sha256 and a built manifest."""
    data = tmp_path / "data"
    lines = ["agent,mode,seed,blinds"] + [f"shop02_s1,greedy,{s},3" for s in PANEL[:5]]
    for k in (1, 2, 3):
        lines += [f"shop04c_s{k}+shopAO,greedy,{s},{v1_ao(k, s)}" for s in PANEL]
        lines += [f"shop04c_s{k},greedy,{s},{v1_a(k, s)}" for s in PANEL]
        lines += [f"shop04c_s{k},sampled,{s},1" for s in PANEL[:3]]
        for folder, f, ao in ((f"shop04c_s{k}+shopAO", v1_ao, True), (f"shop04c_s{k}+ownshopG0", v1_a, False)):
            d = data / "shop_baseline" / folder
            write_crlf(d / "runs.csv", ["seed,blinds,ante"] + [f"{s},{f(k, s)},3" for s in PANEL])
            (d / "identity.json").write_text(json.dumps(v1_identity(k, ao), indent=1) + "\n")
    write_crlf(data / "per_seed.csv", lines)
    sm = tmp_path / "start_models.sha256"
    sm.write_text("".join(f"{MODEL[k]}  {MODEL_PATH[k]}\n" for k in (1, 2, 3)) + f"{'f' * 64}  runs/other.npz\n")
    man = tmp_path / "manifest.json"
    pin = ["--data", str(data), "--start-models", str(sm)]
    assert sc.main(["manifest", *pin, "--baseline-commit", "4217981", "--out", str(man)]) == 0
    exp = write_expected(tmp_path / "expected.json")
    return SimpleNamespace(tmp=tmp_path, data=data, sm=sm, man=man, pin=pin, exp=exp)


def v2_identity(k: int, arm: str) -> dict:
    """A v2 panel identity as `rust_shop_panel.identity` builds it for shop04c_sK+ov2."""
    return {"model_sha256": MODEL[k], "engine": dict(ENGINE), "flags": {**FLAGS, "obs_version": "v2"}, "bell_guard": 1,
            "recorder": {"version": 1}, "obs": dict(OBS_V2), **({"ao": {"version": 1}} if arm == "AO" else {})}


def write_expected(path: Path, fn=None) -> Path:
    """An expected-identities file of the six default identities; `fn(name, identity)` may edit each in place."""
    cells = {}
    for k in (1, 2, 3):
        for arm in ("A", "AO"):
            name, ident = sc.cell_name(f"shop04c_s{k}+ov2", arm), v2_identity(k, arm)
            if fn:
                fn(name, ident)
            cells[name] = ident
    path.write_text(sc.expected_text({"tool": sc.EXPECT_TOOL, "cells": cells}))
    return path


def row(seed: int, blinds: int, ao: bool) -> dict:
    r = {"seed": seed, "blinds": blinds, "ante": 3, "won": int(blinds >= 24), "steps": 100, "dead_end": 0, "masked_taken": 0}
    if ao:
        r.update({"engine_steps": 100, "agent_steps": 100, "rule_swaps": 0, "ao_swaps": 0, "ao_firings": 0,
                  "ao_changing_firings": 0})
    return r


def make_job(k: int, arm: str, blinds, identity: dict | None = None) -> dict:
    ao = arm == "AO"
    ident = identity if identity is not None else v2_identity(k, arm)
    return {"agent": f"shop04c_s{k}+ov2", "arm": arm, "model": MODEL_PATH[k], "identity": ident,
            "rows": [row(s, blinds(k, s), ao) for s in PANEL],
            "game_end": [{"seed": s, "outcome": "lost", "steps": 100} for s in PANEL],
            "ao_log": [], "events": [], "hand_events": [], "blinds": [], "hands": [], "seconds": 1.0}


def results(env, d_ao=lambda k, s: 0, d_a=lambda k, s: 0, mutate=None, name="results.json") -> Path:
    jobs = [make_job(k, arm, (lambda k, s: v1_ao(k, s) + d_ao(k, s)) if arm == "AO" else (lambda k, s: v1_a(k, s) + d_a(k, s)))
            for k in (1, 2, 3) for arm in ("A", "AO")]
    res = {"thresholds": {"buy_bar": 0.01}, "seed_offset": 100_000, "n": 300, "results": jobs}
    if mutate:
        mutate(res)
    p = env.tmp / name
    p.write_text(json.dumps(res))
    return p


def validity(env, res: Path, name="V.json", expected: Path | None = None) -> tuple[int, Path]:
    v = env.tmp / name
    return sc.main(["validity", "--expected", str(expected or env.exp), "--results", str(res), "--json-out", str(v)]), v


def record_like(env, res: Path, folder="v2") -> tuple[Path, Path]:
    """per_seed.csv rows and shop_baseline identity.json of the v2 cells, as `rust_shop_panel.record` (with the
    build's opt-in arm-A export) writes them; returns (per_seed path, shop_baseline path)."""
    out = env.tmp / folder
    lines = ["agent,mode,seed,blinds"]
    for j in json.loads(res.read_text())["results"]:
        name = sc.cell_name(j["agent"], j["arm"])
        lines += [f"{name},greedy,{r['seed']},{r['blinds']}" for r in j["rows"]]
        d = out / "shop_baseline" / (f"{j['agent']}+ownshop" if j["arm"] == "A" else name)
        d.mkdir(parents=True, exist_ok=True)
        (d / "identity.json").write_text(json.dumps({"model": j["model"], **j["identity"], "thresholds": {}}, indent=1) + "\n")
    write_crlf(out / "per_seed.csv", lines)
    return out / "per_seed.csv", out / "shop_baseline"


def verdict(env, *args, out="readout", expected="default") -> tuple[int, str]:
    """`verdict` with --expected env.exp unless `expected` names another file or is None (omitted)."""
    o = env.tmp / out
    exp = ["--expected", str(env.exp if expected == "default" else expected)] if expected is not None else []
    code = sc.main(["verdict", "--manifest", str(env.man), *env.pin, *exp, *map(str, args), "--out", str(o)])
    return code, (o / "readout.txt").read_text()


def n_tokens(text: str) -> int:
    return sum(text.count(t) for t in TOKENS)


def good_per_seed(env, **kw) -> tuple[Path, Path, Path, Path]:
    """(validity JSON that passed, results path, per_seed path, baseline) for a run with the given deltas."""
    res = results(env, **kw)
    code, v = validity(env, res)
    assert code == 0, v.read_text()
    ps, base = record_like(env, res)
    return v, res, ps, base


def refused(code: int, text: str, reason: str) -> None:
    assert code == 1, text
    assert reason in text, text
    assert n_tokens(text) == 0 and "NO READOUT" in text, text


# ------------------------------------------------------------------------------------------------ the decision
def test_decide_boundaries():
    assert sc.decide(-0.31) == sc.ESCALATE
    assert sc.decide(-0.3) == sc.KEEP                       # equality keeps the base
    assert sc.decide(-0.30000000000000004) == sc.ESCALATE   # the next float below -0.3
    assert sc.decide(-0.29999999999999993) == sc.KEEP
    assert sc.decide(0.5) == sc.KEEP
    for bad in (math.nan, -math.inf, math.inf):
        with pytest.raises(sc.Refused):
            sc.decide(bad)


def test_keep_base_end_to_end(env):
    res = results(env)
    code, v = validity(env, res)
    assert code == 0
    code, text = verdict(env, "--validity", v, "--results", res)
    assert code == 0 and text.splitlines()[-1] == "DECISION: KEEP_BASE" and n_tokens(text) == 1, text
    assert "D (v2+AO minus v1 +shopAO" in text and "+0.000 +/- 0.000" in text
    assert "DESCRIPTIVE ONLY, not a rule: arm A" in text and "HELPS" not in text and "HURTS" not in text
    o = env.tmp / "readout"
    assert (o / "command.txt").read_text().startswith("scripts/shop09_check.py verdict ")
    inputs = json.loads((o / "inputs.json").read_text())
    assert inputs[sc.rel(env.man)] == sc.sha256_file(env.man) and inputs[sc.rel(res)] == sc.sha256_file(res)
    assert sc.rel(env.data / "per_seed.csv") in inputs and sc.rel(v) in inputs


def test_escalate_end_to_end(env):
    res = results(env, d_ao=lambda k, s: -1)            # D = -1 on every deal: lower end -1
    _, v = validity(env, res)
    code, text = verdict(env, "--validity", v, "--results", res)
    assert code == 2 and text.splitlines()[-1] == "DECISION: ESCALATE_TO_OWNER" and n_tokens(text) == 1, text


def test_interval_spanning_zero_with_lower_end_below_minus_03_escalates(env):
    d = lambda k, s: 6 if s % 2 == 0 else -6                # noqa: E731  D = +-6: mean 0, CI about +-0.68
    res = results(env, d_ao=d)
    _, v = validity(env, res)
    m, h = sc.copies_mean_ci([[d(k, s) for s in PANEL] for k in (1, 2, 3)])
    assert m - h < -0.3 < 0 < m + h
    code, text = verdict(env, "--validity", v, "--results", res)
    assert code == 2 and "DECISION: ESCALATE_TO_OWNER" in text and n_tokens(text) == 1, text


def test_copies_mean_ci_matches_hand_computation(env):
    d = lambda k, s: ((s * (k + 2)) % 5) - 2                # noqa: E731
    diffs = [[d(k, s) for s in PANEL] for k in (1, 2, 3)]
    per_deal = [(diffs[0][i] + diffs[1][i] + diffs[2][i]) / 3 for i in range(300)]
    mean = sum(per_deal) / 300
    sd = math.sqrt(sum((x - mean) ** 2 for x in per_deal) / 299)
    assert sd == pytest.approx(statistics.stdev(per_deal), rel=1e-12)
    half = 1.96 * sd / math.sqrt(300)
    m, h = sc.copies_mean_ci(diffs)
    assert m == pytest.approx(mean, rel=1e-12, abs=1e-15) and h == pytest.approx(half, rel=1e-12)
    # the same formula as logs/shop01c_primary.py
    spec = importlib.util.spec_from_file_location("shop01c_primary", ROOT / "logs" / "shop01c_primary.py")
    prim = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(prim)
    pm, ph = prim.ci(np.mean(np.array(diffs, dtype=float), 0))
    assert (pm, ph) == (m, h)
    res = results(env, d_ao=d)
    _, v = validity(env, res)
    code, text = verdict(env, "--validity", v, "--results", res)
    assert code in (0, 2) and sc.fmt(m, h) in text, text
    assert f"D lower CI end {m - h:+.6f}" in text


# ------------------------------------------------------------------------------------------------ coverage refusals
def test_missing_deal(env):
    v, res, ps, base = good_per_seed(env)
    lines = ps.read_text().splitlines()
    ps.write_text("\n".join(x for x in lines if x != f"shop04c_s1+ov2+shopAO,greedy,100150,{v1_ao(1, 100150)}") + "\n")
    refused(*verdict(env, "--validity", v, "--results", res, "--per-seed", ps), "shop04c_s1+ov2+shopAO: missing deals (1) [100150]")


def test_duplicate_deal(env):
    v, res, ps, base = good_per_seed(env)
    ps.write_text(ps.read_text() + f"shop04c_s2+ov2+shopAO,greedy,100007,{v1_ao(2, 100007)}\n")
    refused(*verdict(env, "--validity", v, "--results", res, "--per-seed", ps), "shop04c_s2+ov2+shopAO: duplicate deals [100007]")


def test_extra_deal(env):
    v, res, ps, base = good_per_seed(env)
    ps.write_text(ps.read_text() + "shop04c_s3+ov2,greedy,100300,4\n")
    refused(*verdict(env, "--validity", v, "--results", res, "--per-seed", ps), "shop04c_s3+ov2: extra deals outside 100000..100299 [100300]")


def test_validity_names_deal_failures(env):
    def drop(res):
        res["results"][1]["rows"].pop()
    code, v = validity(env, results(env, mutate=drop))
    assert code == 1
    V = json.loads(v.read_text())
    assert V["status"] == "INVALID RUN" and not V["cells"]["shop04c_s1+ov2+shopAO"]["valid"]
    assert "deals are not exactly 100000..100299 once each" in V["cells"]["shop04c_s1+ov2+shopAO"]["failures"][0]


def test_missing_copy(env):
    v, res, ps, base = good_per_seed(env)
    ps.write_text("\n".join(x for x in ps.read_text().splitlines() if not x.startswith("shop04c_s2+ov2")) + "\n")
    refused(*verdict(env, "--validity", v, "--results", res, "--per-seed", ps), "shop04c_s2+ov2+shopAO: no rows (missing)")
    # the results route: a results.json without copy 2 fails validity and the verdict
    res = results(env, mutate=lambda r: r.update(results=[j for j in r["results"] if j["agent"] != "shop04c_s2+ov2"]),
                  name="no_s2.json")
    code, v2 = validity(env, res, name="V_no_s2.json")
    assert code == 1 and "missing jobs" in json.loads(v2.read_text())["structure_failures"][0]
    refused(*verdict(env, "--validity", v2, "--results", res, out="r2"), "validity status is not PASS")
    refused(*verdict(env, "--validity", v, "--results", res, out="r3"), "missing jobs")


def test_invalid_cell(env):
    def masked(res):
        res["results"][3]["rows"][10]["masked_taken"] = 1           # copy 2, AO
    res = results(env, mutate=masked)
    code, v = validity(env, res)
    assert code == 1
    refused(*verdict(env, "--validity", v, "--results", res), "INVALID cell shop04c_s2+ov2+shopAO")
    # a truncated game is invalid too
    def trunc(res):
        res["results"][0]["game_end"][0]["outcome"] = "truncated"
    code, _ = validity(env, results(env, mutate=trunc, name="t.json"), name="Vt.json")
    assert code == 1


def test_no_source_and_nonempty_out_refused(env):
    res = results(env)
    _, v = validity(env, res)
    refused(*verdict(env, "--validity", v), "--results is required: the per-seed-only route is removed")
    v1, _, ps, _ = good_per_seed(env)                                # the literal per-seed-only call, untouched files
    refused(*verdict(env, "--validity", v1, "--per-seed", ps, out="r4"), "--results is required: the per-seed-only route")
    refused(*verdict(env, "--validity", v, "--results", env.tmp / "absent.json", out="r2"), "REFUSED unreadable input")
    refused(*verdict(env, "--validity", v, "--results", res, out="r3", expected=None), "--expected is required")
    o = env.tmp / "busy"
    o.mkdir()
    (o / "x").write_text("x")
    assert sc.main(["verdict", "--manifest", str(env.man), *env.pin, "--validity", str(v), "--expected", str(env.exp),
                    "--results", str(res), "--out", str(o)]) == 1


def test_validity_bound_to_its_results_files(env):
    _, v = validity(env, results(env))
    other = results(env, d_ao=lambda k, s: 1, name="other.json")
    refused(*verdict(env, "--validity", v, "--results", other), "validity was computed on other results files")


# ------------------------------------------------------------------------------------------------ provenance refusals
def edit_identity(base: Path, folder: str, fn) -> None:
    p = base / folder / "identity.json"
    d = json.loads(p.read_text())
    fn(d)
    p.write_text(json.dumps(d, indent=1) + "\n")


def test_wrong_version(env):
    v, res, ps, base = good_per_seed(env)
    edit_identity(base, "shop04c_s3+ov2+shopAO", lambda d: d["obs"].update(trained_obs_version="v2"))
    refused(*verdict(env, "--validity", v, "--results", res, "--per-seed", ps), "trained_obs_version 'v2', expected 'v1'")
    edit_identity(base, "shop04c_s3+ov2+shopAO", lambda d: d["obs"].update(trained_obs_version="v1", eval_obs_version="v1"))
    refused(*verdict(env, "--validity", v, "--results", res, "--per-seed", ps, out="r2"), "a +ov2 name whose provenance has eval_obs_version='v1'")
    edit_identity(base, "shop04c_s3+ov2+shopAO", lambda d: d.pop("obs"))
    refused(*verdict(env, "--validity", v, "--results", res, "--per-seed", ps, out="r3"), "provenance lacks the v2 fields")


def test_validity_refuses_wrong_provenance(env):
    def no_obs(res):
        res["results"][0]["identity"].pop("obs")
    code, v = validity(env, results(env, mutate=no_obs))
    assert code == 1
    assert any("lacks the v2 fields" in f for f in json.loads(v.read_text())["cells"]["shop04c_s1+ov2"]["failures"])


def test_model_hash_mismatch(env):
    v, res, ps, base = good_per_seed(env)
    edit_identity(base, "shop04c_s2+ov2+ownshop", lambda d: d.update(model_sha256="0" * 64))
    refused(*verdict(env, "--validity", v, "--results", res, "--per-seed", ps), "shop04c_s2+ov2: model sha256 0000000000000000 differs "
                                                              "from the manifest's copy 2 model")


def test_both_sources_must_agree(env):
    res = results(env)
    _, v = validity(env, res)
    ps, base = record_like(env, res)
    code, text = verdict(env, "--validity", v, "--results", res, "--per-seed", ps)
    assert code == 0 and n_tokens(text) == 1, text
    lines = ps.read_text().splitlines()
    ps.write_text("\n".join(x.rsplit(",", 1)[0] + ",99" if x.startswith("shop04c_s1+ov2,greedy,100020,")
                            else x for x in lines) + "\n")
    refused(*verdict(env, "--validity", v, "--results", res, "--per-seed", ps, out="r2"), "shop04c_s1+ov2: --results and --per-seed blinds differ")


def test_per_seed_blinds_bound_to_the_validated_cell(env):
    v, res, ps, base = good_per_seed(env)
    lines = ps.read_text().splitlines()
    ps.write_text("\n".join(x.rsplit(",", 1)[0] + ",99" if x.startswith("shop04c_s3+ov2+shopAO,greedy,100299,") else x
                            for x in lines) + "\n")
    refused(*verdict(env, "--validity", v, "--results", res, "--per-seed", ps), "per-deal blinds differ from the validated cell on 1 deals")


# ------------------------------------------------------------------------------------------------ the expected identities
# (Sol code r1 findings 1 and 2: validity and verdict bind every cell to the frozen expected identity)
def cell_failures(v: Path, name: str) -> list[str]:
    return json.loads(v.read_text())["cells"][name]["failures"]


def edit_job(arm_index: int, fn):
    """A results mutation editing one job's identity (index: copy 1 A, copy 1 AO, copy 2 A, ...)."""
    def mutate(res):
        fn(res["results"][arm_index]["identity"])
    return mutate


def edit_all(fn):
    def mutate(res):
        for j in res["results"]:
            fn(j["identity"])
    return mutate


def test_one_cell_with_another_v2_digest_is_invalid(env):
    res = results(env, mutate=edit_job(3, lambda i: i["obs"].update(v2_digest="c" * 64)))     # copy 2, AO
    code, v = validity(env, res)
    assert code == 1 and json.loads(v.read_text())["status"] == "INVALID RUN"
    assert cell_failures(v, "shop04c_s2+ov2+shopAO") == [
        "shop04c_s2+ov2+shopAO: identity differs from the expected identity in ['obs']"]
    assert all(not cell_failures(v, n) for n in sc.cell_names() if n != "shop04c_s2+ov2+shopAO")
    refused(*verdict(env, "--validity", v, "--results", res), "validity status is not PASS")


def test_six_cells_on_an_obsolete_digest_are_invalid(env):
    res = results(env, mutate=edit_all(lambda i: i["obs"].update(v2_digest="0" * 64)))       # consistent, but not the pin
    code, v = validity(env, res)
    assert code == 1
    for n in sc.cell_names():
        assert cell_failures(v, n) == [f"{n}: identity differs from the expected identity in ['obs']"]
    refused(*verdict(env, "--validity", v, "--results", res), "validity status is not PASS")


def test_flags_obs_version_must_match_the_label(env):
    def v1_flag(i):
        i["flags"]["obs_version"] = "v1"
    # direct, and through validity with an expected file carrying the same contradiction (only this check fires)
    assert sc.provenance_failures("shop04c_s1+ov2", "A", {**v2_identity(1, "A"), "flags": {**FLAGS, "obs_version": "v1"}}) == [
        "shop04c_s1+ov2: flags.obs_version 'v1' differs from eval_obs_version 'v2'"]
    assert sc.provenance_failures("shop04c_s1+ov2", "A", {**v2_identity(1, "A"), "flags": dict(FLAGS)}) == [
        "shop04c_s1+ov2: flags.obs_version None differs from eval_obs_version 'v2'"]
    # an expected file carrying the same contradiction is itself refused, so the pin cannot hide it
    exp = write_expected(env.tmp / "exp_v1flag.json", lambda n, i: v1_flag(i) if n == "shop04c_s1+ov2" else None)
    with pytest.raises(sc.Refused, match="flags.obs_version 'v1' differs from eval_obs_version 'v2'"):
        sc.load_expected(exp)
    code, v = validity(env, results(env, name="ok.json"), name="Vx.json", expected=exp)
    assert code == 1 and any("flags.obs_version 'v1'" in f for f in json.loads(v.read_text())["structure_failures"])
    res = results(env, mutate=edit_job(0, v1_flag))
    code, v = validity(env, res)
    assert code == 1
    assert "shop04c_s1+ov2: flags.obs_version 'v1' differs from eval_obs_version 'v2'" in cell_failures(v, "shop04c_s1+ov2")
    refused(*verdict(env, "--validity", v, "--results", res), "validity status is not PASS")


def test_changed_engine_is_invalid(env):
    res = results(env, mutate=edit_job(4, lambda i: i["engine"].update(wheel_sha256="9" * 64)))   # copy 3, A
    code, v = validity(env, res)
    assert code == 1
    assert cell_failures(v, "shop04c_s3+ov2") == ["shop04c_s3+ov2: identity differs from the expected identity in ['engine']"]
    refused(*verdict(env, "--validity", v, "--results", res), "validity status is not PASS")


def test_changed_ao_config_is_invalid(env):
    res = results(env, mutate=edit_job(1, lambda i: i["ao"].update(version=2)))                  # copy 1, AO
    code, v = validity(env, res)
    assert code == 1
    assert cell_failures(v, "shop04c_s1+ov2+shopAO") == [
        "shop04c_s1+ov2+shopAO: identity differs from the expected identity in ['ao']"]
    refused(*verdict(env, "--validity", v, "--results", res), "validity status is not PASS")
    # a key present on one side only is named too
    res2 = results(env, mutate=edit_job(1, lambda i: i.update(extra=1)), name="r2.json")
    _, v2 = validity(env, res2, name="V2.json")
    assert cell_failures(v2, "shop04c_s1+ov2+shopAO") == [
        "shop04c_s1+ov2+shopAO: identity differs from the expected identity in ['extra']"]


def test_expected_file_must_be_the_one_validity_used(env):
    res = results(env)
    _, v = validity(env, res)
    V = json.loads(v.read_text())
    assert V["expected"] == {"path": sc.rel(env.exp), "sha256": sc.sha256_file(env.exp)}
    assert all(V["cells"][n]["identity_sha256"] == ov.canonical_sha256(v2_identity(k, arm))
               for k in (1, 2, 3) for arm in ("A", "AO") for n in [sc.cell_name(f"shop04c_s{k}+ov2", arm)])
    # same identities, other bytes (another file): refused
    other = env.tmp / "expected_other.json"
    other.write_text(json.dumps(json.loads(env.exp.read_text())))
    refused(*verdict(env, "--validity", v, "--results", res, expected=other),
            "is not the expected-identities file validity used")
    # another pin (an obsolete digest): refused
    obsolete = write_expected(env.tmp / "expected_obsolete.json", lambda n, i: i["obs"].update(v2_digest="0" * 64))
    refused(*verdict(env, "--validity", v, "--results", res, expected=obsolete, out="r2"),
            "is not the expected-identities file validity used")
    # a malformed expected file
    bad = env.tmp / "expected_bad.json"
    d = json.loads(env.exp.read_text())
    del d["cells"]["shop04c_s2+ov2"]
    bad.write_text(sc.expected_text(d))
    refused(*verdict(env, "--validity", v, "--results", res, expected=bad, out="r3"), "no cell shop04c_s2+ov2")


def test_validity_without_a_usable_expected_file_fails_closed(env):
    res = results(env)
    code, v = validity(env, res)
    assert code == 0 and json.loads(v.read_text())["status"] == "PASS"
    code, v = validity(env, res, expected=env.tmp / "absent.json")                  # same --json-out: PASS replaced
    V = json.loads(v.read_text())
    assert code == 1 and V["status"] == "INVALID RUN" and not V["cells"]
    assert "not found" in V["structure_failures"][0]
    nottool = env.tmp / "nottool.json"
    nottool.write_text(json.dumps({"tool": "x", "cells": {}}))
    code, v = validity(env, res, expected=nottool)
    assert code == 1 and "not a shop09_check expect file" in json.loads(v.read_text())["structure_failures"][0]


def test_old_validity_json_without_identity_hashes_is_refused(env):
    res = results(env)
    _, v = validity(env, res)
    V = json.loads(v.read_text())
    del V["cells"]["shop04c_s1+ov2"]["identity_sha256"]
    v.write_text(json.dumps(V))
    refused(*verdict(env, "--validity", v, "--results", res), "cell shop04c_s1+ov2 has no identity_sha256")
    V.pop("expected")
    v.write_text(json.dumps(V))
    refused(*verdict(env, "--validity", v, "--results", res, out="r2"), "records no --expected sha256")


def test_verdict_checks_identities_itself(env):
    """With validity's results hash patched to a changed results file, the verdict's own identity checks refuse."""
    res = results(env)
    _, v = validity(env, res)
    changed = results(env, mutate=edit_job(5, lambda i: i["obs"].update(v2_digest="c" * 64)), name="changed.json")
    V = json.loads(v.read_text())
    V["results"] = [{"path": sc.rel(changed), "sha256": sc.sha256_file(changed)}]
    v.write_text(json.dumps(V))
    code, text = verdict(env, "--validity", v, "--results", changed)
    refused(code, text, "--results shop04c_s3+ov2+shopAO: identity differs from the expected identity in ['obs']")
    assert "--results shop04c_s3+ov2+shopAO: canonical identity sha256" in text


def test_recorded_identity_with_another_digest_and_identical_blinds_is_refused(env):
    v, res, ps, base = good_per_seed(env)
    edit_identity(base, "shop04c_s2+ov2+shopAO", lambda d: d["obs"].update(v2_digest="c" * 64))
    code, text = verdict(env, "--validity", v, "--results", res, "--per-seed", ps)
    refused(code, text, "--per-seed shop04c_s2+ov2+shopAO (recorded identity.json): identity differs from the expected "
                        "identity in ['obs']")
    assert "shop04c_s2+ov2+shopAO: --results identity differs from the recorded identity.json in ['obs']" in text
    assert "blinds differ" not in text                                          # every blind is identical


def test_recorded_identity_model_and_thresholds_keys_are_ignored(env):
    v, res, ps, base = good_per_seed(env)
    edit_identity(base, "shop04c_s1+ov2+ownshop", lambda d: d.update(model="elsewhere.zip", thresholds={"buy_bar": 9}))
    code, text = verdict(env, "--validity", v, "--results", res, "--per-seed", ps)
    assert code == 0 and text.splitlines()[-1] == "DECISION: KEEP_BASE", text


def test_consistent_set_gives_a_decision_on_both_routes(env):
    for d_ao, want, code_want, tag in ((lambda k, s: 0, sc.KEEP, 0, "keep"), (lambda k, s: -1, sc.ESCALATE, 2, "esc")):
        res = results(env, d_ao=d_ao, name=f"res_{tag}.json")
        code, v = validity(env, res, name=f"V_{tag}.json")
        assert code == 0
        ps, base = record_like(env, res, folder=f"v2_{tag}")
        code, text = verdict(env, "--validity", v, "--results", res, "--per-seed", ps, out=f"o_{tag}")
        assert code == code_want and text.splitlines()[-1] == f"DECISION: {want}" and n_tokens(text) == 1, text
        assert f"six identities equal {sc.rel(env.exp)}" in text
        inputs = json.loads((env.tmp / f"o_{tag}" / "inputs.json").read_text())
        assert inputs[sc.rel(env.exp)] == sc.sha256_file(env.exp)


# the real shop04c finals (the Mac, with runs/ linked); skipped when absent
FINAL = ROOT / "runs" / "jackdaw_0.2.3+scoreapi.597d581" / "shop04c_s1" / "final.zip"
need_models = pytest.mark.skipif(not FINAL.exists(), reason="shop04c finals not in this checkout")


@need_models
def test_expect_writes_the_panel_identities(tmp_path):
    import rust_shop_panel as rsp
    out = tmp_path / "expected_identities.json"
    assert sc.main(["expect", "--out", str(out)]) == 0
    doc = json.loads(out.read_text())
    assert doc["tool"] == sc.EXPECT_TOOL and sorted(doc["cells"]) == sorted(sc.cell_names())
    assert out.read_text() == sc.expected_text(doc)                             # canonical form
    want = rsp.identity(*rsp.agent_row("shop04c_s1+ov2"), "AO")
    assert doc["cells"]["shop04c_s1+ov2+shopAO"] == json.loads(json.dumps(want))
    assert ov.canonical_sha256(doc["cells"]["shop04c_s1+ov2+shopAO"]) == ov.canonical_sha256(want)
    cells, sha = sc.load_expected(out)                                          # the pin passes its own checks
    assert sha == sc.sha256_file(out)
    digests = {ov.obs_fields(c)["v2_digest"] for c in cells.values()}
    assert len(digests) == 1 and len({sc.canonical(c["engine"]) for c in cells.values()}) == 1
    again = tmp_path / "again.json"
    assert sc.main(["expect", "--out", str(again)]) == 0 and again.read_bytes() == out.read_bytes()


# ------------------------------------------------------------------------------------------------ the manifest
def test_manifest_contents(env):
    m = json.loads(env.man.read_text())
    assert m["baseline_commit"] == "4217981" and m["eval_obs_version"] == m["trained_obs_version"] == "v1"
    for k in (1, 2, 3):
        c = m["copies"][str(k)]
        assert c["model_sha256"] == MODEL[k] and c["model"] == MODEL_PATH[k]
        ao, a = c["refs"]["AO"], c["refs"]["A"]
        assert ao["name"] == f"shop04c_s{k}+shopAO" and a["name"] == f"shop04c_s{k}"          # plain row, not +ownshopG0
        assert Path(a["folder"]).name == f"shop04c_s{k}+ownshopG0"
        canon = "".join(f"{s},{v1_ao(k, s)}\n" for s in PANEL).encode()                    # LF, CR stripped
        assert ao["rows_sha256"] == hashlib.sha256(canon).hexdigest()
        assert ao["n_deals"] == 300 and ao["deals"] == [100_000, 100_299]
        assert ao["eval_obs_version"] == ao["trained_obs_version"] == "v1"
        ident = env.data / "shop_baseline" / f"shop04c_s{k}+shopAO" / "identity.json"
        assert ao["identity_sha256"] == hashlib.sha256(ident.read_bytes()).hexdigest()
    # rebuilt from the same inputs: byte-identical; an existing manifest is not overwritten
    again = env.tmp / "again.json"
    assert sc.main(["manifest", *env.pin, "--baseline-commit", "4217981", "--out", str(again)]) == 0
    assert again.read_bytes() == env.man.read_bytes()
    assert sc.main(["manifest", *env.pin, "--baseline-commit", "4217981", "--out", str(env.man)]) == 1
    assert sc.main(["verify-manifest", "--manifest", str(env.man), *env.pin]) == 0
    assert sc.main(["manifest", *env.pin, "--baseline-commit", "HEAD", "--out", str(env.tmp / "x.json")]) == 1


def test_manifest_refuses_runs_csv_disagreeing_with_rows_and_model_mismatch(env, capsys):
    p = env.data / "shop_baseline" / "shop04c_s2+ownshopG0" / "runs.csv"
    p.write_bytes(p.read_bytes().replace(b"\r\n100005,", b"\r\n100005,1"))
    assert sc.main(["manifest", *env.pin, "--baseline-commit", "4217981", "--out", str(env.tmp / "m2.json")]) == 1
    assert "shop04c_s2+ownshopG0/runs.csv: (seed, blinds) pairs differ from the per_seed rows shop04c_s2" in capsys.readouterr().out
    env.sm.write_text(env.sm.read_text().replace(MODEL[1], "1" * 64))
    assert sc.main(["manifest", *env.pin, "--baseline-commit", "4217981", "--out", str(env.tmp / "m3.json")]) == 1
    assert "differs from" in capsys.readouterr().out


def test_changed_reference_fails_verification(env, capsys):
    v, res, ps, base = good_per_seed(env)
    # a changed reference row (and the matching runs.csv, so only the row hash moves)
    per_seed = env.data / "per_seed.csv"
    old = f"shop04c_s1+shopAO,greedy,100003,{v1_ao(1, 100003)}\r\n".encode()
    per_seed.write_bytes(per_seed.read_bytes().replace(old, b"shop04c_s1+shopAO,greedy,100003,23\r\n"))
    runs = env.data / "shop_baseline" / "shop04c_s1+shopAO" / "runs.csv"
    runs.write_bytes(runs.read_bytes().replace(f"\r\n100003,{v1_ao(1, 100003)},".encode(), b"\r\n100003,23,"))
    assert sc.main(["verify-manifest", "--manifest", str(env.man), *env.pin]) == 1
    out = capsys.readouterr().out
    assert "MISMATCH copies.1.refs.AO.rows_sha256" in out and "MISMATCH copies.1.refs.AO.runs_sha256" in out
    refused(*verdict(env, "--validity", v, "--results", res, "--per-seed", ps), "manifest: copies.1.refs.AO.rows_sha256")


def test_changed_or_missing_reference_identity_and_missing_manifest(env, capsys):
    v, res, ps, base = good_per_seed(env)
    edit_identity(env.data / "shop_baseline", "shop04c_s3+ownshopG0", lambda d: d["flags"].update(actions=641))
    assert sc.main(["verify-manifest", "--manifest", str(env.man), *env.pin]) == 1
    assert "copies.3.refs.A.identity_sha256" in capsys.readouterr().out
    (env.data / "shop_baseline" / "shop04c_s3+ownshopG0" / "identity.json").unlink()
    refused(*verdict(env, "--validity", v, "--results", res, "--per-seed", ps), "recomputation refused")
    refused(*verdict(env, "--validity", v, "--results", res, "--per-seed", ps, "--manifest", env.tmp / "absent.json", out="r2"), "not found")


# ------------------------------------------------------------------------------------------------ obs_version
def test_name_provenance_mismatch_both_ways():
    v2, v1 = {"obs": dict(OBS_V2)}, {"obs": {"eval_obs_version": "v1", "trained_obs_version": "v1"}}
    assert ov.name_matches_provenance("shop04c_s1+ov2+shopAO", v2)
    assert ov.name_matches_provenance("shop04c_s1+shopAO", v1)
    assert ov.name_matches_provenance("shop04c_s1", {})                  # legacy, not v2: allowed by the name check
    with pytest.raises(ov.ObsVersionError, match="a \\+ov2 name whose provenance has eval_obs_version='v1'"):
        ov.name_matches_provenance("shop04c_s1+ov2", v1)
    with pytest.raises(ov.ObsVersionError, match="carries no \\+ov2"):
        ov.name_matches_provenance("shop04c_s1+shopAO", v2)
    with pytest.raises(ov.ObsVersionError, match="missing never normalises to v2"):
        ov.name_matches_provenance("shop04c_s1+ov2+shopAO", {"model_sha256": "x"})
    assert ov.has_ov2("a+ov2+shopAO") and not ov.has_ov2("a+ov20") and not ov.has_ov2("ov2")
    assert ov.versions({"eval_obs_version": "v2", "trained_obs_version": "v1"}) == ("v2", "v1")   # top-level form


def test_normalize_pinned_refuses_an_unpinned_legacy_cache(env):
    m = json.loads(env.man.read_text())
    entry = m["copies"]["1"]["refs"]["AO"]
    pinned = json.loads((env.data / "shop_baseline" / "shop04c_s1+shopAO" / "identity.json").read_text())
    legacy = {**pinned, "flags": {**FLAGS, "actions": 641}}             # an unpinned v1 cache: no versions
    with pytest.raises(ov.ObsVersionError, match="not a pinned reference"):
        ov.normalize_pinned(legacy, None)
    with pytest.raises(ov.ObsVersionError, match="does not match the pinned reference"):
        ov.normalize_pinned(legacy, entry)
    with pytest.raises(ov.ObsVersionError, match="does not match the pinned reference"):
        ov.normalize_pinned(pinned, m["copies"]["2"]["refs"]["AO"])     # another copy's pin
    with pytest.raises(ov.ObsVersionError, match="only one of"):
        ov.normalize_pinned({**pinned, "obs": {"eval_obs_version": "v1"}}, entry)
    got = ov.normalize_pinned(pinned, entry)
    assert ov.versions(got) == ("v1", "v1") and got["obs"]["pinned"] == "shop04c_s1+shopAO"
    v2 = {"obs": dict(OBS_V2)}
    assert ov.normalize_pinned(v2, None) is v2                           # versions present: unchanged


def test_check_pair():
    v2 = {"obs": dict(OBS_V2)}
    v1 = {"obs": {"eval_obs_version": "v1", "trained_obs_version": "v1"}}
    pinned = {"obs": {"eval_obs_version": "v1", "trained_obs_version": "v1", "pinned": "shop04c_s1+shopAO"}}
    assert ov.check_pair("a+ov2+shopAO", v2, "b+ov2+shopAO", v2) == "same"
    assert ov.check_pair("a+ov2+shopAO", v2, "shop04c_s1+shopAO", pinned, allow_pinned={"shop04c_s1+shopAO"}) == "pinned-exception"
    with pytest.raises(ov.ObsVersionError, match="not a pinned reference"):          # v1 side not pinned
        ov.check_pair("a+ov2+shopAO", v2, "shop04c_s1+shopAO", v1, allow_pinned={"shop04c_s1+shopAO"})
    with pytest.raises(ov.ObsVersionError, match="not a pinned reference"):          # no exception granted
        ov.check_pair("a+ov2+shopAO", v2, "shop04c_s1+shopAO", pinned)
    with pytest.raises(ov.ObsVersionError, match="not a pinned reference"):          # pinned marker of another name
        ov.check_pair("a+ov2+shopAO", v2, "shop04c_s2+shopAO", pinned, allow_pinned={"shop04c_s2+shopAO"})
    with pytest.raises(ov.ObsVersionError, match="lacks"):                           # legacy, not normalised
        ov.check_pair("a+ov2+shopAO", v2, "shop04c_s1+shopAO", {}, allow_pinned={"shop04c_s1+shopAO"})
    with pytest.raises(ov.ObsVersionError, match="different trained versions"):
        ov.check_pair("a+ov2", v2, "b+ov2", {"obs": {**OBS_V2, "trained_obs_version": "v2"}})


# ------------------------------------------------------------------------------------------------ real data (optional)
REAL = sc.DEFAULT_DATA
REAL_FILES = [REAL / "per_seed.csv", sc.DEFAULT_START_MODELS] + [
    REAL / "shop_baseline" / f / n for k in (1, 2, 3) for _, f in sc.ref_names(k).values() for n in ("identity.json", "runs.csv")]


@pytest.mark.skipif(not all(rf.exists(p) for p in REAL_FILES), reason="the real v1 references are not in this checkout")
def test_real_references_build_a_manifest():
    m = sc.build_manifest(REAL, sc.DEFAULT_START_MODELS, "4217981")
    prefixes = {"1": "4ef81db9", "2": "a7967a0a", "3": "1da68d9e"}             # rust_port/shop05/start_models.sha256
    for k, c in m["copies"].items():
        assert c["model_sha256"].startswith(prefixes[k])
        for r in c["refs"].values():
            assert r["n_deals"] == 300 and r["deals"] == [100_000, 100_299]
    assert m["per_seed"] == "data/jackdaw_0.2.3/per_seed.csv"


def test_record_from_keeps_the_validated_bytes_and_reaches_both_decisions(env):
    """Sol freeze r1.1: the pre-registered sequence is validity, then record with --record-from the same results.json
    (read only), then verdict on that file. Its sha256 is unchanged by the record step, so verdict's binding to the
    validated results holds, and both decisions are reachable (record_like stands in for record's file writes)."""
    import rust_shop_panel as rsp
    agents = [f"shop04c_s{k}+ov2" for k in (1, 2, 3)]
    for d_ao, code_want, tag in ((lambda k, s: 0, 0, "keep"), (lambda k, s: -1, 2, "esc")):
        res = results(env, d_ao=d_ao, name=f"rf_{tag}.json")
        code, v = validity(env, res, name=f"Vrf_{tag}.json")
        assert code == 0
        before = sc.sha256_file(res)
        th, jobs = rsp.load_results_for_record(str(res), agents, ["A", "AO"], 300, 100_000)
        assert len(jobs) == 6 and sc.sha256_file(res) == before
        assert json.loads(v.read_text())["results"][0]["sha256"] == before
        ps, _ = record_like(env, res, folder=f"rf_{tag}")
        code, text = verdict(env, "--validity", v, "--results", res, "--per-seed", ps, out=f"orf_{tag}")
        assert code == code_want, text
