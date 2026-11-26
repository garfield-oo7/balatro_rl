"""shop26 Stage C1 cohort close (prereg shop26/stageC_prereg.md 5.1 route 1 and 5.3; plan shop26_plan.md section 7,
notes/minimum_tests.md item 4): the counted validity of every game before a counted verdict (Sol code review r2 new
finding 1), and the one export of each cell from the validated union of its shards (new finding 2).

Shards are built from two real AO1C fixture games (deals 989000 and 989001 of shop13c_s1, played once per module) with
their deal numbers rewritten in every row and stream; the fixed C1 blocks are shortened to five deals each. The re-admission
of each shard (rust_shop_panel.stage_c_reverify: lane copies, identities) is stubbed; tests/test_shop26c_admission.py and
tests/test_shop26c_eval.py cover it."""
from __future__ import annotations

import copy
import csv
import hashlib
import json
import sys
from dataclasses import asdict
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import raw_files as rf  # noqa: E402
import rust_scripted_shop as rss  # noqa: E402
import rust_shop_panel as rsp  # noqa: E402
import shop26_stage_c as sc  # noqa: E402

AGENT = "shop13c_s1+ov2"
SRC = (989000, 989001)
SHORT = ((971000, 971004), (973000, 973004))
B1, B2 = list(range(971000, 971005)), list(range(973000, 973005))
COPIES = list(sc.C1_COPIES)


@pytest.fixture(scope="module")
def real():
    """The two fixture games on AO1C, as run_job returns them (one job)."""
    if not (ROOT / rsp.agent_row(AGENT)[0]).exists():
        pytest.skip("model absent")
    return rsp.run_job((AGENT, "AO1C", len(SRC), SRC, asdict(rss.THRESHOLDS)))


@pytest.fixture(autouse=True)
def short_blocks(monkeypatch):
    monkeypatch.setattr(sc, "C1_BLOCKS", SHORT)


STREAM_KEYS = ("events", "hand_events", "blinds", "hands", "game_end", "af_changes", "af_sales", "ao_log", *sc.COLUMNS)


def job(real: dict, agent: str, deals: list[int], src: tuple[int, ...] = SRC) -> dict:
    """An AO1C job of `agent` over `deals`: the fixture games `src` in turn, each with its deal number rewritten."""
    out = {**{k: v for k, v in real.items() if k not in ("rows", *STREAM_KEYS)}, "agent": agent,
           "rows": [], **{k: [] for k in STREAM_KEYS}}
    for i, d in enumerate(deals):
        src_d = src[i % len(src)]
        out["rows"].append(dict(copy.deepcopy(next(x for x in real["rows"] if x["seed"] == src_d)), seed=d))
        for k in STREAM_KEYS:
            out[k] += [dict(copy.deepcopy(e), seed=d) for e in real.get(k, []) if e["seed"] == src_d]
    return out


def doc(real: dict, cells: dict[str, list[int]], tag: str = "m") -> dict:
    """A C1 results document with the fields the close and the record route read."""
    return {"thresholds": asdict(rss.THRESHOLDS), "seed_offset": None, "n": sum(map(len, cells.values())),
            "stage_c": {"stage": "C1", "manifest_sha256": tag * 64, "code": {"x": "c"},
                        "cells": sorted(f"{a}|AO1C" for a in cells), "identities": {f"{a}|AO1C": "i" for a in cells}},
            "results": [job(real, a, ds) for a, ds in cells.items()]}


def close_of(docs: list[dict]) -> dict:
    return sc.cohort([(f"s{i}", f"{i}" * 64, d) for i, d in enumerate(docs)])


# ------------------------------------------------------------------------------------------------ validity
def test_the_real_fixture_games_are_valid(real):
    assert sc.validity(real) == []
    r = job(real, COPIES[0], B1 + B2)
    assert sc.validity(r) == [] and len(r["rows"]) == 10


def _first(r: dict, k: str) -> dict:
    return next(e for e in r[k] if e["seed"] == r["rows"][0]["seed"])


DEFECTS = {
    "masked": (lambda r: r["rows"][0].update(masked_taken=1), "masked action"),
    "dead_end": (lambda r: r["rows"][0].update(dead_end=1), "dead end"),
    "dead_end_row": (lambda r: _first(r, "game_end").update(outcome="dead_end"), "dead end"),
    "truncated": (lambda r: _first(r, "game_end").update(outcome="truncated"), "truncation"),
    "two_ends": (lambda r: r["game_end"].append(dict(r["game_end"][0])), "one valid end"),
    "no_end": (lambda r: r["game_end"].pop(0), "one valid end"),
    "won_disagrees": (lambda r: r["rows"][0].update(won=1), "one valid end"),
    "blinds": (lambda r: r["rows"][0].update(blinds=r["rows"][0]["blinds"] + 1), "blinds reconciled"),
    "recorder_clock": (lambda r: r["rows"][0].update(c_blinds_end=0), "blinds reconciled"),
    "agent_steps": (lambda r: r["rows"][0].update(agent_steps=r["rows"][0]["agent_steps"] + 1), "steps reconciled"),
    "end_steps": (lambda r: _first(r, "game_end").update(steps=0), "steps reconciled"),
    "twice": (lambda r: r["rows"].append(dict(r["rows"][0])), "twice"),
    "stray_stream": (lambda r: r["blinds"].append(dict(r["blinds"][0], seed=1)), "outside the cell"),
}


@pytest.mark.parametrize("defect", DEFECTS)
def test_validity_names_each_defect(real, defect):
    r = copy.deepcopy(real)
    fn, why = DEFECTS[defect]
    fn(r)
    bad = sc.validity(r)
    assert bad and any(why in p for p in bad), bad


def test_no_collapse_is_exact_at_the_margin():
    assert sc.no_collapse((1330, 100), (1297, 100))["pass"]                  # 0.33 below: passes
    assert not sc.no_collapse((1330, 100), (1296, 100))["pass"]              # 0.34 below: fails
    assert sc.no_collapse((0, 6000), (0, 6000)) == {"p_blinds": 0, "p_games": 6000, "arm_blinds": 0, "arm_games": 6000,
                                                    "diff": 0.0, "pass": True}


# ------------------------------------------------------------------------------------------------ the close
@pytest.mark.parametrize("bad,held", [(None, ()), ("shop26co_s2+ov2", ("O",)), ("shop26cot_s3+ov2", ("OT",)),
                                      ("shop26cp_s1+ov2", ("O", "OT"))])
@pytest.mark.parametrize("defect", ["masked", "dead_end", "truncated", "blinds", "agent_steps"])
def test_an_invalid_copy_holds_its_contrast_and_an_invalid_p_both(real, bad, held, defect):
    """Sol code review r2 new finding 1: a nine-copy, two-block cohort with one game marked masked, dead end, truncated,
    or with unreconciled blinds or steps is not counted for the contrasts that copy enters."""
    d = doc(real, {a: B1 + B2 for a in COPIES})
    if bad is not None:
        DEFECTS[defect][0](next(r for r in d["results"] if r["agent"] == bad))
    rec = close_of([d])
    for arm in ("O", "OT"):
        v = rec["arms"][arm]
        if arm in held:
            assert v["verdict"].startswith("HOLD") and v["invalid"] == [f"{bad}|AO1C"] and v["no_collapse"] is None
        else:
            assert v["verdict"] == "counted" and v["no_collapse"]["pass"] and v["no_collapse"]["p_games"] == 30
    assert rec["complete"] == (bad is None)
    assert json.loads(json.dumps(rec)) == rec                     # the receipt survives its own read-back


def test_sol_r3_f3_missing_ao_log_and_unreconciled_blueprint_rows_are_not_counted(real):
    """Sol code review r3 finding 3, its fixture: a complete two-block P/O cohort with no `ao_log`, positive
    `c_bp_acquired` and empty `c_acq` streams was counted and gave an eligible C2-O receipt. Each defect alone now
    makes the copy invalid, so O and OT are HOLD and C2-O is not eligible."""
    for defect in ("sol", "no_ao_log", "bp_acquired", "bp_sold", "bp_entries", "bp_live", "opportunity", "ao_firings",
                   "ao_changed", "no_stream"):
        d = doc(real, {a: B1 + B2 for a in COPIES})
        for r in d["results"]:
            if defect in ("sol", "no_ao_log"):
                del r["ao_log"]
            if defect in ("sol", "bp_acquired"):
                for x in r["rows"]:
                    x["c_bp_acquired"] = 1
                r["c_acq"] = []
            if defect == "bp_sold":
                r["rows"][0]["c_bp_sold"] = 1
            if defect == "bp_entries":
                r["rows"][0]["c_bp_entries"] = 2
            if defect == "bp_live":
                r["rows"][0]["c_bp_live_entries"] = 1
            if defect == "opportunity":
                r["rows"][0].update(c_opportunity=1, c_opportunity_fate="bought")
            if defect == "ao_firings":
                r["rows"][0]["ao_firings"] += 1
            if defect == "ao_changed":
                r["rows"][0]["ao_changing_firings"] += 1
            if defect == "no_stream":
                del r["c_entries"]
        rec = close_of([d])
        assert rec["arms"]["O"]["verdict"].startswith("HOLD"), defect
        assert rec["arms"]["OT"]["verdict"].startswith("HOLD") and not rec["complete"], defect
        with pytest.raises(SystemExit, match="not eligible"):
            sc.c2o_eligibility(rec, "c" * 64)


def test_sol_r3_f3_the_ao_check_reads_each_comparisons_union(real):
    """Sol code review r3 finding 3: the shared AO check runs over the complete cohort data of each counted comparison.
    A shard whose games never changed the order still counts when AO moved jokers in the union; a comparison whose
    union holds no reorder event is HOLD with the check's failure."""
    quiet = {a: job(real, a, B2, src=(989001,)) for a in COPIES}          # deal 989001: AO fires, never changes
    assert all(not any(int(e["changed"]) for e in j["ao_log"]) and j["ao_log"] for j in quiet.values())
    first = doc(real, {a: B1 for a in COPIES})
    second = dict(doc(real, {a: B2 for a in COPIES}, tag="n"), results=list(quiet.values()))
    rec = close_of([first, second])
    assert rec["arms"]["O"]["verdict"] == rec["arms"]["OT"]["verdict"] == "counted" and rec["complete"]
    flat = dict(doc(real, {a: B1 for a in COPIES}), results=[job(real, a, B1, src=(989001,)) for a in COPIES])
    rec = close_of([flat, second])
    for arm in ("O", "OT"):
        assert rec["arms"][arm]["verdict"].startswith("HOLD") and "none changed" in " ".join(rec["arms"][arm]["ao"])
    with pytest.raises(SystemExit, match="not eligible"):
        sc.c2o_eligibility(rec, "c" * 64)


# ------------------------------------------------------------------------------------------------ the two machines
import balatro_wrappers as bw  # noqa: E402
import shop26_stage_b as s26  # noqa: E402

MAC_WHEEL = "jackdaw-0.2.3-cp312-abi3-macosx_11_0_arm64.whl"
LINUX_WHEEL = "jackdaw-0.2.3-cp312-abi3-manylinux_2_28_x86_64.whl"
SCOREAPI = ("jackdaw-0.2.3+scoreapi.597d581-cp312-abi3-macosx_11_0_arm64.whl",
            "3d259c23e2b47e9dd0010699b4dc83e3ea296696d75cbddb90639035f15d4fb0")


def _machine(monkeypatch, wheel: str, sha: str | None = None, torch: str = "2.14.1") -> None:
    """The process plays as a machine with `wheel` (an official wheel's pinned sha256 unless `sha`) and the pinned
    dependency versions, `torch` as that machine's build reports it (the Linux CPU build: 2.14.1+cpu)."""
    sha = sha or bw.OFFICIAL_WHEELS[wheel]
    deps = dict(s26.dep_versions(), torch=torch)
    monkeypatch.setattr(bw, "engine_provenance", lambda: {"version": "0.2.3", "label": "x", "wheel": wheel,
                                                          "wheel_sha256": sha, "hash_source": "file",
                                                          "official": wheel in bw.OFFICIAL_WHEELS})
    monkeypatch.setattr(s26, "dep_versions", lambda: deps)


def _fixture_result(real: dict, msha: str = "m" * 64) -> dict:
    """A bound fixture-stage result of the two AO1C games, launched on this process's machine: the binding and each
    cell's identity as rust_shop_panel.stage_c_main writes them."""
    from types import SimpleNamespace
    lists = {AGENT: list(SRC)}
    doc = sc.build_manifest("fixture", [AGENT], ["AO1C"], lists)
    ns = SimpleNamespace(agents=[AGENT], arms=["AO1C"], stage_c_manifest_sha256=msha)
    bind = rsp.stage_c_binding(ns, doc, lists)
    r = dict(copy.deepcopy(real), identity=rsp.identity(*rsp.agent_row(AGENT), "AO1C"))
    return json.loads(json.dumps({"thresholds": asdict(rss.THRESHOLDS), "seed_offset": None, "n": len(SRC),
                                  "deal_list_sha256": bind["list_sha256"], "stage_c": bind, "results": [r]}))


@pytest.mark.parametrize("launch,close", [(MAC_WHEEL, LINUX_WHEEL), (LINUX_WHEEL, MAC_WHEEL)])
def test_sol_r3_f4_a_shard_is_reverified_under_its_own_launch_environment(real, monkeypatch, launch, close):
    """Sol code review r3 finding 4, its probe: a bound shard played under the other authorized machine's wheel failed
    stage_c_reverify as soon as the closing machine's wheel differed. Each shard is now checked against the environment
    it records, when that environment is one of the two approved ones."""
    with monkeypatch.context() as m:
        _machine(m, launch, torch="2.14.1" if launch == MAC_WHEEL else "2.14.1+cpu")
        data = _fixture_result(real)
        rsp.stage_c_reverify(data, "on the launch machine")
    _machine(monkeypatch, close, torch="2.14.1" if close == MAC_WHEEL else "2.14.1+cpu")
    rsp.stage_c_reverify(data, "on the other machine")
    assert data["results"][0]["identity"]["engine"]["wheel"] == launch          # the shard keeps its own identity


@pytest.mark.parametrize("wheel,sha,torch,why", [
    (*SCOREAPI, "2.14.1", "approved"),                                            # the score-API training wheel
    (LINUX_WHEEL, "0" * 64, "2.14.1+cpu", "approved"),                            # an official name, other bytes
    (LINUX_WHEEL, None, "2.15.0", "approved"),                                    # torch off requirements-rust.txt
])
def test_sol_r3_f4_a_shard_from_an_unapproved_environment_is_refused(real, monkeypatch, wheel, sha, torch, why):
    with monkeypatch.context() as m:
        _machine(m, wheel, sha, torch)
        data = _fixture_result(real)
    with pytest.raises(SystemExit, match=why):
        rsp.stage_c_reverify(data, "shard")
    d = doc(real, {a: B1 + B2 for a in COPIES})
    for r in d["results"]:
        r["identity"] = copy.deepcopy(data["results"][0]["identity"])
    with pytest.raises(SystemExit, match=why):
        close_of([d])


def test_r3_f4_a_shard_from_the_other_machine_records_through_the_non_c1_route(tmp_path, monkeypatch, real):
    """The non-C1 `--record-from` checks the result against the environment each cell recorded, as the close does: a
    Mac-launched result records on the Linux box, its identity kept as launched."""
    import reevaluate
    for k in rsp.SCORER_OVERRIDES:
        monkeypatch.delenv(k, raising=False)
    f = tmp_path / "m.json"
    msha = sc.write_manifest(f, sc.build_manifest("fixture", [AGENT], ["AO1C"], {AGENT: list(SRC)}))
    with monkeypatch.context() as m:
        _machine(m, MAC_WHEEL)
        (tmp_path / "r.json").write_text(json.dumps(_fixture_result(real, msha)))
    monkeypatch.setattr(reevaluate, "data_dir", lambda: tmp_path / "data")
    _main(monkeypatch, ["--agents", AGENT, "--arms", "AO1C", "--stage-c-manifest", str(f), "--stage-c-manifest-sha256",
                        msha, "--record", "--record-from", str(tmp_path / "r.json"), "--entry", "test"])
    ident = json.loads((tmp_path / f"data/shop26c/fixture/shop_baseline/{AGENT}+shopAO1C/identity.json").read_text())
    assert ident["engine"]["wheel"] == MAC_WHEEL


def test_sol_r3_f4_a_mac_block_and_a_linux_block_close_as_one_cohort(real, monkeypatch):
    """Sol code review r3 finding 4: a Mac block followed by an authorized Linux fallback block closes, each shard's
    environment kept in the receipt for audit; the same shards give the same receipt on either closing machine. Two
    identities that differ outside the environment are still refused."""
    idents = {}
    for wheel, torch in ((MAC_WHEEL, "2.14.1"), (LINUX_WHEEL, "2.14.1+cpu")):
        with monkeypatch.context() as m:
            _machine(m, wheel, torch=torch)
            idents[wheel] = rsp.identity(*rsp.agent_row(AGENT), "AO1C")
    first, second = doc(real, {a: B1 for a in COPIES}), doc(real, {a: B2 for a in COPIES}, tag="n")
    for d, wheel in ((first, MAC_WHEEL), (second, LINUX_WHEEL)):
        for r in d["results"]:
            r["identity"] = copy.deepcopy(idents[wheel])
            d["stage_c"]["identities"][f"{r['agent']}|AO1C"] = rsp.identity_digest(r["identity"])   # as launched
    rec = close_of([first, second])
    assert rec["complete"] and rec["arms"]["O"]["verdict"] == rec["arms"]["OT"]["verdict"] == "counted"
    assert [s["environment"]["engine"]["wheel"] for s in rec["shards"]] == [MAC_WHEEL, LINUX_WHEEL]
    with monkeypatch.context() as m:
        _machine(m, MAC_WHEEL)
        assert close_of([first, second]) == rec
    second["results"][0]["identity"]["flags"] = dict(second["results"][0]["identity"]["flags"], obs_version="v1")
    with pytest.raises(SystemExit, match="two identities"):
        close_of([first, second])


def test_the_approved_dependencies_are_requirements_rust_pins():
    import re
    pins = dict(re.findall(r"^([A-Za-z0-9_.-]+)==([^\s;]+)", (ROOT / "requirements-rust.txt").read_text(), re.M))
    assert {k: v for k, v in sc.APPROVED_DEPS.items() if k != "jackdaw"} == {k: pins[k] for k in sc.APPROVED_DEPS
                                                                             if k != "jackdaw"}
    assert sc.APPROVED_DEPS["jackdaw"] == "0.2.3" and set(sc.APPROVED_DEPS) == set(s26.DEPS)


def test_the_close_counts_blinds_over_both_blocks_and_shards(real):
    docs = [doc(real, {a: B1 for a in COPIES}), doc(real, {a: B2 for a in COPIES}, tag="n")]
    rec = close_of(docs)
    one = sum(x["blinds"] for b in (B1, B2) for x in job(real, COPIES[0], b)["rows"])
    assert all(c["games"] == 10 and c["blinds"] == one and c["valid"] for c in rec["cells"].values())
    assert rec["arms"]["O"]["no_collapse"]["p_blinds"] == 3 * one


# ------------------------------------------------------------------------------------------------ the export
def _main(monkeypatch, argv):
    monkeypatch.setattr(sys, "argv", ["rust_shop_panel.py", *argv])
    rsp.main()


def _closed(tmp_path, monkeypatch, docs: list[dict]) -> tuple[Path, str]:
    """The shards on disk, closed into a receipt by the real `close` (re-admission stubbed); (receipt, sha256)."""
    monkeypatch.setattr(rsp, "stage_c_reverify", lambda data, where: None)
    paths = []
    for i, d in enumerate(docs):
        p = tmp_path / f"out{i}/results.json"
        p.parent.mkdir()
        p.write_text(json.dumps(d))
        paths.append(str(p))
    rec = sc.close(paths, rsp.stage_c_reverify)
    out = tmp_path / "cohort.json"
    return out, sc.write_receipt(out, rec)


def _record(monkeypatch, agents, receipt, sha, *extra):
    _main(monkeypatch, ["--agents", *agents, "--arms", "AO1C", "--record", "--stage-c-cohort", str(receipt),
                        "--stage-c-cohort-sha256", sha, "--entry", "test", *extra])


def _rows(path: Path) -> list[dict]:
    with rf.open_text(path, newline="") as f:
        return list(csv.DictReader(f))


def test_a_split_cell_is_exported_once_with_both_blocks(tmp_path, monkeypatch, real):
    """Sol code review r2 new finding 2: two shards, one per block, closed into one receipt; the record route exports
    each cell once from their union: runs, streams and the summary rows hold both blocks; a second export with
    --overwrite writes the same union."""
    import reevaluate
    data = tmp_path / "data"
    monkeypatch.setattr(reevaluate, "data_dir", lambda: data)
    receipt, sha = _closed(tmp_path, monkeypatch, [doc(real, {a: B1 for a in COPIES}),
                                                   doc(real, {a: B2 for a in COPIES}, tag="n")])
    agents = COPIES[:3]
    for extra in ((), ("--overwrite",)):
        _record(monkeypatch, agents, receipt, sha, *extra)
        for a in agents:
            folder = data / "shop26c/C1/shop_baseline" / f"{a}+shopAO1C"
            assert sorted(int(x["seed"]) for x in _rows(folder / "runs.csv")) == B1 + B2
            assert {int(x["seed"]) for x in _rows(folder / "game_end.csv")} == set(B1 + B2)
            assert {int(x["seed"]) for x in _rows(folder / "blinds.csv")} == set(B1 + B2)
            assert {int(x["seed"]) for x in _rows(folder / "ao_firings.csv")} == set(B1 + B2)
            assert rf.exists(folder / "c_opp.csv")
            assert sorted(int(x["seed"]) for x in _rows(data / "shop26c/C1/per_seed.csv") if x["agent"] == f"{a}+shopAO1C") \
                == B1 + B2
            (s,) = [x for x in _rows(data / "shop26c/C1/eval_summary.csv") if x["agent"] == f"{a}+shopAO1C"]
            assert int(s["n_seeds"]) == 10
    with pytest.raises(SystemExit, match="refusing to overwrite"):           # without --overwrite: never replaced
        _record(monkeypatch, agents, receipt, sha)


@pytest.mark.parametrize("why", ["one block", "invalid"])
def test_a_cell_off_its_validated_union_is_not_exported(tmp_path, monkeypatch, real, why):
    """A cell holding one block only, or with an invalid game, is not exported (so no export can write one block, and
    no --overwrite can replace a two-block cell with one); nothing is written."""
    import reevaluate
    data = tmp_path / "data"
    monkeypatch.setattr(reevaluate, "data_dir", lambda: data)
    second = doc(real, {a: B2 for a in COPIES if a != COPIES[0] or why == "invalid"}, tag="n")
    if why == "invalid":
        DEFECTS["masked"][0](second["results"][0])
    receipt, sha = _closed(tmp_path, monkeypatch, [doc(real, {a: B1 for a in COPIES}), second])
    with pytest.raises(SystemExit, match="complete and valid"):
        _record(monkeypatch, COPIES[:2], receipt, sha)
    assert not data.exists()
    _record(monkeypatch, COPIES[1:3], receipt, sha)                          # the complete, valid cells still export
    assert rf.exists(data / "shop26c/C1/shop_baseline" / f"{COPIES[1]}+shopAO1C" / "runs.csv")


def test_the_record_route_refuses_a_changed_shard_or_a_wrong_receipt(tmp_path, monkeypatch, real):
    import reevaluate
    monkeypatch.setattr(reevaluate, "data_dir", lambda: tmp_path / "data")
    receipt, sha = _closed(tmp_path, monkeypatch, [doc(real, {a: B1 + B2 for a in COPIES})])
    with pytest.raises(SystemExit, match="logged sha256"):
        _record(monkeypatch, COPIES[:1], receipt, "0" * 64)
    with pytest.raises(SystemExit, match="not a cell of the cohort"):
        _record(monkeypatch, [AGENT], receipt, sha)
    p = tmp_path / "out0/results.json"
    d = json.loads(p.read_text())
    d["results"][0]["rows"].pop()
    p.write_text(json.dumps(d))
    with pytest.raises(SystemExit, match="no longer holds"):
        _record(monkeypatch, COPIES[:1], receipt, sha)
    assert not (tmp_path / "data").exists()
    assert hashlib.sha256(receipt.read_bytes()).hexdigest() == sha


# ------------------------------------------------------------------------------------------------ one destination per sample
@pytest.fixture(scope="module")
def real_scan():
    """The two fixture games on AO1SC (the AO1 parent scan), as run_job returns them."""
    if not (ROOT / rsp.agent_row(AGENT)[0]).exists():
        pytest.skip("model absent")
    return rsp.run_job((AGENT, "AO1SC", len(SRC), SRC, asdict(rss.THRESHOLDS)))


SCAN_KEYS = ("events", "hand_events", "blinds", "hands", "game_end", "af_changes", "af_sales", "ao_log", "s26_exits")


def scan_job(real_scan: dict, agent: str, deals: list[int]) -> dict:
    out = {**{k: v for k, v in real_scan.items() if k not in ("rows", *SCAN_KEYS)}, "agent": agent, "rows": [],
           **{k: [] for k in SCAN_KEYS}}
    for i, d in enumerate(deals):
        src = SRC[i % len(SRC)]
        out["rows"].append(dict(copy.deepcopy(next(x for x in real_scan["rows"] if x["seed"] == src)), seed=d))
        for k in SCAN_KEYS:
            out[k] += [dict(copy.deepcopy(e), seed=d) for e in real_scan.get(k, []) if e["seed"] == src]
    return out


def _record_from(tmp_path, monkeypatch, stage: str, results: list[dict], *extra, tag: str = "") -> None:
    """The non-C1 record route (`--record --record-from`) on a `stage` result holding `results`, the admission and
    the binding check stubbed as tests/test_shop26c_eval.py's record tests stub them (the copies here are stand-ins)."""
    f = tmp_path / f"{stage}{tag}.json"
    f.write_text(json.dumps({"thresholds": asdict(rss.THRESHOLDS), "results": results}))
    agents = list(dict.fromkeys(r["agent"] for r in results))
    arms = list(dict.fromkeys(r["arm"] for r in results))
    monkeypatch.setattr(rsp, "stage_c_admission", lambda args: ({"stage": stage}, {a: [] for a in agents}))
    monkeypatch.setattr(rsp, "stage_c_binding", lambda args, doc, lists, envs=None: {})
    monkeypatch.setattr(rsp, "stage_c_verify", lambda data, bind, th, where: None)
    _main(monkeypatch, ["--agents", *agents, "--arms", *arms, "--stage-c-manifest", "m", "--stage-c-manifest-sha256",
                        "s", "--record", "--record-from", str(f), "--entry", "test", *extra])


SCREEN = [925500, 925501]


def _exports(data: Path, agent: str, arm: str) -> dict[str, list[int]]:
    """Every exported copy of (agent, arm) under the data folder: {its folder: its deals}."""
    return {str(p.relative_to(data)): sorted(int(x["seed"]) for x in _rows(p / "runs.csv"))
            for p in sorted(data.rglob(f"{agent}+shop{arm}"))}


@pytest.mark.parametrize("extra", [("--overwrite",), ()])
def test_sol_r3_f6_a_screen_export_never_replaces_the_c1_export(tmp_path, monkeypatch, real, extra):
    """Sol code review r3 finding 6, its collision: the C1 copy's validated two-block export, then its sparse
    probe-block screen through the non-C1 `--record-from`, with and without --overwrite. The screen went to the same
    folder and summary key (replacing the C1 export, or refused). Each sample now has its own destination; the C1
    export keeps both blocks and its summary row."""
    import reevaluate
    data = tmp_path / "data"
    monkeypatch.setattr(reevaluate, "data_dir", lambda: data)
    a = COPIES[0]
    receipt, sha = _closed(tmp_path, monkeypatch, [doc(real, {c: B1 + B2 for c in COPIES})])
    _record(monkeypatch, [a], receipt, sha)
    _record_from(tmp_path, monkeypatch, "probe", [job(real, a, SCREEN)], *extra)
    ex = _exports(data, a, "AO1C")
    assert sorted(ex.values()) == [SCREEN, B1 + B2], ex                        # two samples, two folders
    c1 = next(k for k, v in ex.items() if v == B1 + B2)
    summary = [x for x in _rows(data / Path(c1).parent.parent / "eval_summary.csv") if x["agent"] == f"{a}+shopAO1C"]
    assert [int(x["n_seeds"]) for x in summary] == [10]                       # the C1 summary key keeps its row


@pytest.mark.parametrize("first,second,arm", [("probe", "C2scan", "AO1SC"), ("C2O", "C2", "AO1C")])
def test_sol_r3_f6_parent_scans_and_shared_c2_slots_keep_one_export_each(tmp_path, monkeypatch, real, real_scan,
                                                                         first, second, arm):
    """Sol code review r3 finding 6: the two AO1 parent scans of one parent, and a seed-slot copy shared by C2-O and the
    conditional C2, export to separate destinations; neither replaces the other, with or without --overwrite."""
    import reevaluate
    data = tmp_path / "data"
    monkeypatch.setattr(reevaluate, "data_dir", lambda: data)
    agent = AGENT if arm == "AO1SC" else "shop26c2p1_s1+ov2"
    deals = {"probe": [925500, 925501], "C2scan": [934000, 934001], "C2O": [939000, 974000],
             "C2": [934005, 939000, 939001]}
    make = (lambda ds: scan_job(real_scan, agent, ds)) if arm == "AO1SC" else (lambda ds: job(real, agent, ds))
    _record_from(tmp_path, monkeypatch, first, [make(deals[first])])
    for extra in ((), ("--overwrite",)):
        _record_from(tmp_path, monkeypatch, second, [make(deals[second])], *extra, tag="2")
        assert sorted(_exports(data, agent, arm).values()) == sorted([deals[first], deals[second]])


@pytest.mark.parametrize("stage,arm", [("probe", "AO1C"), ("probe", "AO1SC"), ("C2scan", "AO1SC"), ("C2O", "AO1C"),
                                       ("C2", "AO1C")])
def test_sol_r3_f6_a_counted_sample_is_validated_before_any_export(tmp_path, monkeypatch, real, real_scan, stage, arm):
    """Sol code review r3 finding 6: the non-C1 route skipped the per-game validity of a counted sample. A masked
    action in one game now refuses the export, and nothing is written."""
    import reevaluate
    data = tmp_path / "data"
    monkeypatch.setattr(reevaluate, "data_dir", lambda: data)
    r = scan_job(real_scan, AGENT, [925500, 925501]) if arm == "AO1SC" else job(real, COPIES[0], [925500, 925501])
    r["rows"][0]["masked_taken"] = 1
    with pytest.raises(SystemExit, match="masked action"):
        _record_from(tmp_path, monkeypatch, stage, [r])
    assert not data.exists()


def test_a_second_sample_into_one_destination_is_refused_even_with_overwrite(tmp_path, monkeypatch, real):
    """Within one sample's destination, --overwrite rewrites the same deals only; a cell with other deals is refused."""
    import reevaluate
    data = tmp_path / "data"
    monkeypatch.setattr(reevaluate, "data_dir", lambda: data)
    _record_from(tmp_path, monkeypatch, "probe", [job(real, COPIES[0], SCREEN)])
    _record_from(tmp_path, monkeypatch, "probe", [job(real, COPIES[0], SCREEN)], "--overwrite", tag="2")
    with pytest.raises(SystemExit, match="other deals"):
        _record_from(tmp_path, monkeypatch, "probe", [job(real, COPIES[0], [925502])], "--overwrite", tag="3")
    assert list(_exports(data, COPIES[0], "AO1C").values()) == [SCREEN]
