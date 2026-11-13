"""scripts/shop09_check.py and scripts/obs_version.py (shop09 plan sections 5 and 6): the pinned v1 reference manifest,
the validity of the v2 cells, the 6b rule and the cross-version validator.

Synthetic data only, built in tmp_path in the shapes the real files have: per_seed.csv and runs.csv with CRLF line ends
(csv module default), identity.json as `rust_shop_panel.record` writes it, results.json jobs as `rust_shop_panel.run_job`
returns them. No game engine, no model file. One optional test reads the real data/jackdaw_0.2.3 references and is
skipped when they are absent.

Refusal tests build a passing validity JSON first and then corrupt only what the verdict reads (the recorded per_seed
rows and identity.json of the per_seed route), so each named reason is reached rather than shadowed by an earlier
guard; every refusal is checked to print neither decision token.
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
    return SimpleNamespace(tmp=tmp_path, data=data, sm=sm, man=man, pin=pin)


def row(seed: int, blinds: int, ao: bool) -> dict:
    r = {"seed": seed, "blinds": blinds, "ante": 3, "won": int(blinds >= 24), "steps": 100, "dead_end": 0, "masked_taken": 0}
    if ao:
        r.update({"engine_steps": 100, "agent_steps": 100, "rule_swaps": 0, "ao_swaps": 0, "ao_firings": 0,
                  "ao_changing_firings": 0})
    return r


def make_job(k: int, arm: str, blinds, identity: dict | None = None) -> dict:
    ao = arm == "AO"
    ident = identity if identity is not None else {
        "model_sha256": MODEL[k], "engine": ENGINE, "flags": {**FLAGS, "obs_version": "v2"}, "bell_guard": 1,
        "recorder": {"version": 1}, "obs": dict(OBS_V2), **({"ao": {"version": 1}} if ao else {})}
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


def validity(env, res: Path, name="V.json") -> tuple[int, Path]:
    v = env.tmp / name
    return sc.main(["validity", "--results", str(res), "--json-out", str(v)]), v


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


def verdict(env, *args, out="readout") -> tuple[int, str]:
    o = env.tmp / out
    code = sc.main(["verdict", "--manifest", str(env.man), *env.pin, *map(str, args), "--out", str(o)])
    return code, (o / "readout.txt").read_text()


def n_tokens(text: str) -> int:
    return sum(text.count(t) for t in TOKENS)


def good_per_seed(env, **kw) -> tuple[Path, Path, Path]:
    """(validity JSON that passed, per_seed path, baseline) for a run with the given deltas."""
    res = results(env, **kw)
    code, v = validity(env, res)
    assert code == 0, v.read_text()
    ps, base = record_like(env, res)
    return v, ps, base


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
    v, ps, base = good_per_seed(env)
    lines = ps.read_text().splitlines()
    ps.write_text("\n".join(x for x in lines if x != f"shop04c_s1+ov2+shopAO,greedy,100150,{v1_ao(1, 100150)}") + "\n")
    refused(*verdict(env, "--validity", v, "--per-seed", ps), "shop04c_s1+ov2+shopAO: missing deals (1) [100150]")


def test_duplicate_deal(env):
    v, ps, base = good_per_seed(env)
    ps.write_text(ps.read_text() + f"shop04c_s2+ov2+shopAO,greedy,100007,{v1_ao(2, 100007)}\n")
    refused(*verdict(env, "--validity", v, "--per-seed", ps), "shop04c_s2+ov2+shopAO: duplicate deals [100007]")


def test_extra_deal(env):
    v, ps, base = good_per_seed(env)
    ps.write_text(ps.read_text() + "shop04c_s3+ov2,greedy,100300,4\n")
    refused(*verdict(env, "--validity", v, "--per-seed", ps), "shop04c_s3+ov2: extra deals outside 100000..100299 [100300]")


def test_validity_names_deal_failures(env):
    def drop(res):
        res["results"][1]["rows"].pop()
    code, v = validity(env, results(env, mutate=drop))
    assert code == 1
    V = json.loads(v.read_text())
    assert V["status"] == "INVALID RUN" and not V["cells"]["shop04c_s1+ov2+shopAO"]["valid"]
    assert "deals are not exactly 100000..100299 once each" in V["cells"]["shop04c_s1+ov2+shopAO"]["failures"][0]


def test_missing_copy(env):
    v, ps, base = good_per_seed(env)
    ps.write_text("\n".join(x for x in ps.read_text().splitlines() if not x.startswith("shop04c_s2+ov2")) + "\n")
    refused(*verdict(env, "--validity", v, "--per-seed", ps), "shop04c_s2+ov2+shopAO: no rows (missing)")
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
    _, v = validity(env, results(env))
    refused(*verdict(env, "--validity", v), "no v2 cell source")
    refused(*verdict(env, "--validity", v, "--results", env.tmp / "absent.json", out="r2"), "REFUSED unreadable input")
    o = env.tmp / "busy"
    o.mkdir()
    (o / "x").write_text("x")
    assert sc.main(["verdict", "--manifest", str(env.man), *env.pin, "--validity", str(v), "--out", str(o)]) == 1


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
    v, ps, base = good_per_seed(env)
    edit_identity(base, "shop04c_s3+ov2+shopAO", lambda d: d["obs"].update(trained_obs_version="v2"))
    refused(*verdict(env, "--validity", v, "--per-seed", ps), "trained_obs_version 'v2', expected 'v1'")
    edit_identity(base, "shop04c_s3+ov2+shopAO", lambda d: d["obs"].update(trained_obs_version="v1", eval_obs_version="v1"))
    refused(*verdict(env, "--validity", v, "--per-seed", ps, out="r2"), "a +ov2 name whose provenance has eval_obs_version='v1'")
    edit_identity(base, "shop04c_s3+ov2+shopAO", lambda d: d.pop("obs"))
    refused(*verdict(env, "--validity", v, "--per-seed", ps, out="r3"), "provenance lacks the v2 fields")


def test_validity_refuses_wrong_provenance(env):
    def no_obs(res):
        res["results"][0]["identity"].pop("obs")
    code, v = validity(env, results(env, mutate=no_obs))
    assert code == 1
    assert any("lacks the v2 fields" in f for f in json.loads(v.read_text())["cells"]["shop04c_s1+ov2"]["failures"])


def test_model_hash_mismatch(env):
    v, ps, base = good_per_seed(env)
    edit_identity(base, "shop04c_s2+ov2+ownshop", lambda d: d.update(model_sha256="0" * 64))
    refused(*verdict(env, "--validity", v, "--per-seed", ps), "shop04c_s2+ov2: model sha256 0000000000000000 differs "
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
    v, ps, base = good_per_seed(env)
    lines = ps.read_text().splitlines()
    ps.write_text("\n".join(x.rsplit(",", 1)[0] + ",99" if x.startswith("shop04c_s3+ov2+shopAO,greedy,100299,") else x
                            for x in lines) + "\n")
    refused(*verdict(env, "--validity", v, "--per-seed", ps), "per-deal blinds differ from the validated cell on 1 deals")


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
    v, ps, base = good_per_seed(env)
    # a changed reference row (and the matching runs.csv, so only the row hash moves)
    per_seed = env.data / "per_seed.csv"
    old = f"shop04c_s1+shopAO,greedy,100003,{v1_ao(1, 100003)}\r\n".encode()
    per_seed.write_bytes(per_seed.read_bytes().replace(old, b"shop04c_s1+shopAO,greedy,100003,23\r\n"))
    runs = env.data / "shop_baseline" / "shop04c_s1+shopAO" / "runs.csv"
    runs.write_bytes(runs.read_bytes().replace(f"\r\n100003,{v1_ao(1, 100003)},".encode(), b"\r\n100003,23,"))
    assert sc.main(["verify-manifest", "--manifest", str(env.man), *env.pin]) == 1
    out = capsys.readouterr().out
    assert "MISMATCH copies.1.refs.AO.rows_sha256" in out and "MISMATCH copies.1.refs.AO.runs_sha256" in out
    refused(*verdict(env, "--validity", v, "--per-seed", ps), "manifest: copies.1.refs.AO.rows_sha256")


def test_changed_or_missing_reference_identity_and_missing_manifest(env, capsys):
    v, ps, base = good_per_seed(env)
    edit_identity(env.data / "shop_baseline", "shop04c_s3+ownshopG0", lambda d: d["flags"].update(actions=641))
    assert sc.main(["verify-manifest", "--manifest", str(env.man), *env.pin]) == 1
    assert "copies.3.refs.A.identity_sha256" in capsys.readouterr().out
    (env.data / "shop_baseline" / "shop04c_s3+ownshopG0" / "identity.json").unlink()
    refused(*verdict(env, "--validity", v, "--per-seed", ps), "recomputation refused")
    refused(*verdict(env, "--validity", v, "--per-seed", ps, "--manifest", env.tmp / "absent.json", out="r2"), "not found")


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


@pytest.mark.skipif(not all(p.exists() for p in REAL_FILES), reason="the real v1 references are not in this checkout")
def test_real_references_build_a_manifest():
    m = sc.build_manifest(REAL, sc.DEFAULT_START_MODELS, "4217981")
    prefixes = {"1": "4ef81db9", "2": "a7967a0a", "3": "1da68d9e"}             # rust_port/shop05/start_models.sha256
    for k, c in m["copies"].items():
        assert c["model_sha256"].startswith(prefixes[k])
        for r in c["refs"].values():
            assert r["n_deals"] == 300 and r["deals"] == [100_000, 100_299]
    assert m["per_seed"] == "data/jackdaw_0.2.3/per_seed.csv"
