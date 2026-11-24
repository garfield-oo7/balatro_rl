"""shop26 C2-O and conditional C2 launch path (Sol code review r2 finding 4; prereg shop26/stageC_prereg.md sections 2 and
5.4, freeze receipt section 3, plan shop26_plan.md section 6): the seed-slot lanes and registry rows, C2-O's eligibility
receipt from a complete, valid C1 close whose (no collapse) line passed, and the admission of C2O and C2 evaluation
cells only for the slots their receipt schedules.

Lane copies are fabricated under `tmp_path` (tests/test_shop26c_admission.fake_copy, its seed read from the frozen
seed_slots.tsv) and the lane runs from a copy with stub children (tests/test_shop26c_lanes.Lane); no trainer, no game."""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
import reevaluate  # noqa: E402
import rust_shop_panel as rsp  # noqa: E402
import shop26_stage_c as sc  # noqa: E402
from test_shop26c_admission import (B1, B2, copies, fake_copy, model_shas, seed_of, shard,  # noqa: E402
                                    write_record)
from test_shop26c_lanes import STARTS, Lane, _sha  # noqa: E402

C2O = sc.C2O_LIST
ARMS = {"p": "P", "o": "O", "ot": "OT"}


# ------------------------------------------------------------------------------------------------ seeds and rows
def test_the_seed_table_is_the_frozen_one(tmp_path):
    t = sc.seed_slots()
    order = [(a, k, s) for a in ("P", "O", "OT") for k in (1, 2, 3) for s in range(1, 11)]
    assert list(t) == order and [t[x] for x in order] == [100 + 5 * i for i in range(90)]
    bad = tmp_path / "seed_slots.tsv"
    bad.write_bytes(sc.SEED_SLOTS.read_bytes().replace(b"\t100\t", b"\t101\t"))
    with pytest.raises(SystemExit, match="frozen seed-slot table"):
        sc.seed_slots(bad)


@pytest.mark.parametrize("run", reevaluate.SHOP26C2_RUNS)
def test_each_seed_slot_copy_has_a_v2_row_bound_to_its_manifest(run):
    for k in (1, 2, 3):
        path, flags = rsp.agent_row(f"{run}_s{k}+ov2")
        assert path == f"runs/jackdaw_0.2.3+scoreapi.597d581/{run}_s{k}/final.zip"
        assert flags == rsp.agent_row(f"shop26cp_s{k}+ov2")[1]                # C1's evaluation flags
        assert reevaluate.TRAINED_OBS_VERSION[path] == "v2" and rsp.manifest_bound(path)
        role = sc.lane_role(f"{run}_s{k}+ov2")
        arm, slot = ARMS[run[8:].rstrip("0123456789")], int(run[8:].lstrip("pot"))
        assert (role["arm"], role["k"], role["slot"], role["seed"]) == (arm, k, slot, seed_of(run, k))
    assert len(reevaluate.SHOP26C2_RUNS) == 30 and sc.lane_role(f"{run}_s4+ov2") is None


# ------------------------------------------------------------------------------------------------ the lanes
@pytest.fixture
def lane(tmp_path):
    return Lane(tmp_path)


def _expected(lane: Lane, run: str, k: int) -> str:
    s, seed = STARTS[k], seed_of(run, k)
    arm = {"p": "--joker-layer record", "o": "--joker-layer ao1",
           "ot": f"--joker-layer ao1 --shop-teacher {lane.kk} --shop-teacher-lineage s{k}"}[run[8:].rstrip("0123456789")]
    return (f"next train {run}_s{k}: BALATRO_DEAL_LOG=2 {lane.py} scripts/train_ppo_baseline.py --init-from "
            f"runs/jackdaw_0.2.3+scoreapi.597d581/shop13c_s{k}/final.zip "
            "--shop-actions --discard-menu --actions 640 --seed-in-prefix --native --native-threads 4 --obs-version v2 "
            "--resume-lr 1e-4 --resume-ent-coef 0.01 --n-envs 5 --torch-threads 2 --reseed "
            f"--keep-ckpt 2 --keep-ckpt-at {s + 250_000} {s + 499_200} {s + 500_000} {s + 750_000} "
            f"{arm} --timesteps {s + 1_000_000} --seed {seed} --run-name {run}_s{k}")


def test_the_c2o_lanes_train_c1s_recipe_with_their_slot_seeds(lane):
    """The 30 C2-O lanes (P and O, slots 1-5, K 1-3) and the table's corners: C1's command line with the slot's seed."""
    runs = [(f"shop26c2{a}{s}", k) for a in ("p", "o") for s in range(1, 6) for k in (1, 2, 3)]
    for run, k in [*runs, ("shop26c2ot10", 3), ("shop26c2ot1", 1), ("shop26c2p10", 2)]:
        env = {"KK_OUT": str(lane.kk)} if "c2ot" in run else {}
        assert lane.dry(run, k, **env) == _expected(lane, run, k), run
    assert not lane.trainer_calls()


@pytest.mark.parametrize("run", ["shop26c2p0", "shop26c2p11", "shop26c2x1", "shop26c2o", "shop26c2ot01"])
def test_an_unscheduled_lane_name_is_refused(lane, run):
    r = lane.run(run, 1, DRY=1)
    assert r.returncode == 2 and "RUN must be" in r.stdout and not lane.trainer_calls()


def test_a_c2_lane_records_its_slot_and_is_admitted(lane, monkeypatch):
    r = lane.run("shop26c2ot4", 2, KK_OUT=str(lane.kk))
    assert r.returncode == 0, r.stderr + lane.lane_log("shop26c2ot4")
    rec = json.loads((lane.runs / "shop26c2ot4_s2.gates/lane_done").read_text())
    assert (rec["run"], rec["lineage"], rec["seed"]) == ("shop26c2ot4", 2, seed_of("shop26c2ot4", 2)) == \
        ("shop26c2ot4", 2, 465)
    deals = json.loads((lane.runs / "shop26c2ot4_s2.gates/deals_s2.readout").read_text())
    assert deals["match"] and deals["want_prefix"] == "TRAIN465x"
    monkeypatch.setattr(sc, "PARENT_SHA256", {k: _sha(lane.runs / f"shop13c_s{k}/final.zip") for k in (1, 2, 3)})
    facts = sc.lane_copy("shop26c2ot4_s2+ov2", lane.root, _sha(lane.runs / "shop26c2ot4_s2/final.zip"))
    assert (facts["arm"], facts["slot"], facts["seed"]) == ("OT", 4, 465)


# ------------------------------------------------------------------------------------------------ C2-O eligibility
def _blinds(doc: dict, run: str, n: int) -> dict:
    """`doc` with every game of `run`'s copies beating `n` blinds (rows, recorder clock and blind rows agree)."""
    for r in doc["results"]:
        if r["agent"].startswith(run + "_s"):
            for x in r["rows"]:
                x.update(blinds=n, c_blinds_end=n)
            r["blinds"] = [{"seed": x["seed"], "outcome": "beaten"} for x in r["rows"] for _ in range(n)]
    return doc


def c1_receipt(runs=("shop26cp", "shop26co", "shop26cot"), p=1, o=1) -> dict:
    return sc.cohort([("a", "1" * 64, _blinds(_blinds(shard(copies(*runs)), "shop26cp", p), "shop26co", o))])


def test_c2o_is_eligible_on_a_complete_valid_o_and_p_cohort_whose_no_collapse_passed():
    rec = c1_receipt()
    e = sc.c2o_eligibility(rec, "c" * 64)
    assert e["eligible"] and e["cohort"] == {"P": [1, 2, 3, 4, 5], "O": [1, 2, 3, 4, 5]}
    assert sc.c2_receipt("C2O", json.dumps(e).encode()) == {"cohort": e["cohort"], "lists": None}
    six = c1_receipt(runs=("shop26cp", "shop26co"))                   # OT held before launch: six copies (prereg 5.4)
    assert six["arms"]["OT"]["verdict"].startswith("HOLD") and sc.c2o_eligibility(six, "c" * 64)["eligible"]


@pytest.mark.parametrize("case", ["o_missing", "p_invalid", "collapse"])
def test_c2o_is_not_eligible_otherwise(case):
    if case == "o_missing":
        cells = copies("shop26cp", "shop26co")
        del cells["shop26co_s2+ov2"]
        rec = sc.cohort([("a", "1" * 64, shard(cells))])
    elif case == "p_invalid":
        d = shard(copies("shop26cp", "shop26co"))
        d["results"][0]["rows"][0]["masked_taken"] = 1
        rec = sc.cohort([("a", "1" * 64, d)])
    else:                                                    # O's mean 1 blind below P's (more than 0.33)
        rec = c1_receipt(p=2, o=1)
    with pytest.raises(SystemExit, match="not eligible"):
        sc.c2o_eligibility(rec, "c" * 64)


def test_the_eligibility_command_rechecks_the_cohort_receipt(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(rsp, "stage_c_reverify", lambda data, where: None)   # re-admission: test_shop26c_admission
    f = tmp_path / "out/results.json"
    f.parent.mkdir()
    f.write_text(json.dumps(_blinds(_blinds(shard(copies("shop26cp", "shop26co", "shop26cot")), "shop26cp", 1),
                                    "shop26co", 1)))
    sc.main(["close", "--results", str(f), "--out", str(tmp_path / "cohort.json")])
    sha = capsys.readouterr().out.split()[0]
    with pytest.raises(SystemExit, match="logged sha256"):
        sc.main(["c2o-eligibility", "--cohort", str(tmp_path / "cohort.json"), "--cohort-sha256", "0" * 64,
                 "--out", str(tmp_path / "e.json")])
    sc.main(["c2o-eligibility", "--cohort", str(tmp_path / "cohort.json"), "--cohort-sha256", sha,
             "--out", str(tmp_path / "e.json")])
    esha, printed = capsys.readouterr().out.split()
    assert printed == str(tmp_path / "e.json") and esha == hashlib.sha256((tmp_path / "e.json").read_bytes()).hexdigest()
    e = json.loads((tmp_path / "e.json").read_text())
    assert e["cohort_receipt_sha256"] == sha and e["eligible"] and e["no_collapse"]["pass"]
    assert e["no_collapse"]["p_games"] == e["no_collapse"]["arm_games"] == 6000
    d = json.loads(f.read_text())                            # a shard changed after the close: no eligibility
    d["results"][0]["rows"].pop()
    f.write_text(json.dumps(d))
    with pytest.raises(SystemExit, match="no longer holds"):
        sc.main(["c2o-eligibility", "--cohort", str(tmp_path / "cohort.json"), "--cohort-sha256", sha,
                 "--out", str(tmp_path / "e2.json")])


# ------------------------------------------------------------------------------------------------ C2O admission
def eligibility(tmp_path: Path, **edit) -> bytes:
    e = {**sc.c2o_eligibility(c1_receipt(), "c" * 64), **edit}
    return json.dumps(e, indent=2).encode()


def admit(root: Path, stage: str, agents: list[str], deals: dict[str, list[int]], receipt: bytes | None,
          bind: bytes | None = None) -> dict:
    """build_manifest (models hashed under `root`, the manifest binding the sha256 of `bind`, default `receipt`) then
    check_manifest with `receipt`, as the panel's admission does."""
    models = model_shas(root, agents)
    doc = {"tool": sc.MANIFEST_TOOL, "stage": stage, "cells": [[a, "AO1C"] for a in agents], "deals": deals,
           "models": models, "code": sc.code_pins(),
           "receipt": hashlib.sha256(bind if bind is not None else receipt or b"").hexdigest()}
    return sc.check_manifest(doc, agents, ["AO1C"], models, root, receipt)


C2O_ROUTES = [("p", 1, 1), ("p", 5, 3), ("o", 1, 2), ("o", 5, 1), ("o", 3, 3), ("p", 2, 2)]


@pytest.mark.parametrize("arm,slot,k", C2O_ROUTES)
def test_c2o_admits_each_scheduled_slot_copy_on_both_blocks(tmp_path, arm, slot, k):
    a = fake_copy(tmp_path, f"shop26c2{arm}{slot}", k)
    assert admit(tmp_path, "C2O", [a], {a: C2O}, eligibility(tmp_path)) == {a: C2O}


def test_c2o_admits_the_cohort_in_one_launch_through_build_manifest(tmp_path):
    agents = [fake_copy(tmp_path, f"shop26c2{a}{s}", k) for a in ("p", "o") for s in (1, 5) for k in (1, 3)]
    rb = eligibility(tmp_path)
    doc = sc.build_manifest("C2O", agents, ["AO1C"], {a: C2O for a in agents}, root=tmp_path, receipt=rb)
    assert doc["receipt"] == hashlib.sha256(rb).hexdigest() and sorted(doc) == sorted((*sc.MANIFEST_KEYS, "receipt"))


C2O_REFUSALS = [
    ("shop26c2o6", 1, {}, None, "not scheduled"),                      # slot 6: not C2-O's
    ("shop26c2ot1", 1, {}, None, "not scheduled"),                     # OT has no C2-O cell
    ("shop26co", 1, {}, None, "seed-slot copies"),                     # a C1 copy
    ("shop26c2p1", 1, {"cohort": {"P": [1, 2, 3, 4, 5, 6], "O": [1, 2, 3, 4, 5]}}, None, "eligibility receipt"),
    ("shop26c2p1", 1, {"eligible": False}, None, "eligibility receipt"),
    ("shop26c2p1", 1, {"o_verdict": "HOLD"}, None, "eligibility receipt"),
    ("shop26c2p1", 1, {"tool": sc.AMENDMENT_TOOL}, None, "eligibility receipt"),
    ("shop26c2p1", 1, {"no_collapse": {"p_blinds": 3000, "p_games": 1000, "arm_blinds": 0, "arm_games": 1000,
                                       "diff": 0.0, "pass": True}}, None, "eligibility receipt"),
    ("shop26c2p1", 1, {}, B1, "outside stage C2O"),                    # a C1 block
    ("shop26c2p1", 1, {}, C2O[:1000], "in full"),                      # one C2-O block: shard by copy only
]


@pytest.mark.parametrize("run,k,edit,deals,why", C2O_REFUSALS)
def test_c2o_refuses_unscheduled_slots_and_bad_receipts(tmp_path, run, k, edit, deals, why):
    a = fake_copy(tmp_path, run, k)
    with pytest.raises(SystemExit, match=why):
        admit(tmp_path, "C2O", [a], {a: deals or C2O}, eligibility(tmp_path, **edit))


def test_c2o_refuses_a_missing_or_other_receipt_and_a_copy_off_its_slot_seed(tmp_path):
    a = fake_copy(tmp_path, "shop26c2o2", 3)
    rb = eligibility(tmp_path)
    with pytest.raises(SystemExit, match="needs its receipt"):
        admit(tmp_path, "C2O", [a], {a: C2O}, None, bind=rb)
    with pytest.raises(SystemExit, match="needs its receipt"):                # the manifest binds another file
        admit(tmp_path, "C2O", [a], {a: C2O}, rb, bind=rb + b" ")
    d = (tmp_path / rsp.agent_row(a)[0]).parent                               # trained with the C1 seed of s3
    m = json.loads((d / "manifest.json").read_text())
    m["args"]["seed"] = m["effective"]["seed"] = 83
    (d / "manifest.json").write_text(json.dumps(m))
    write_record(tmp_path, a)
    with pytest.raises(SystemExit, match=f"seed {seed_of('shop26c2o2', 3)}"):
        admit(tmp_path, "C2O", [a], {a: C2O}, rb)


def test_the_panel_admission_takes_the_receipt_by_its_logged_sha256(tmp_path, monkeypatch):
    a = fake_copy(tmp_path, "shop26c2p3", 2)
    rb = eligibility(tmp_path)
    (tmp_path / "e.json").write_bytes(rb)
    esha = hashlib.sha256(rb).hexdigest()
    doc = sc.build_manifest("C2O", [a], ["AO1C"], {a: C2O}, root=tmp_path, receipt=rb)
    (tmp_path / "m.json").write_text(json.dumps(doc))
    msha = hashlib.sha256((tmp_path / "m.json").read_bytes()).hexdigest()
    monkeypatch.setattr(rsp, "ROOT", tmp_path)
    for k in rsp.SCORER_OVERRIDES:
        monkeypatch.delenv(k, raising=False)

    def ns(**kw):
        return argparse.Namespace(**{"agents": [a], "arms": ["AO1C"], "stage_c_manifest": str(tmp_path / "m.json"),
                                     "stage_c_manifest_sha256": msha, "stage_c_receipt": str(tmp_path / "e.json"),
                                     "stage_c_receipt_sha256": esha, **kw})
    got, lists = rsp.stage_c_admission(ns())
    assert got == doc and lists == {a: C2O}
    with pytest.raises(SystemExit, match="logged sha256"):
        rsp.stage_c_admission(ns(stage_c_receipt_sha256="0" * 64))
    with pytest.raises(SystemExit, match="needs its logged"):
        rsp.stage_c_admission(ns(stage_c_receipt_sha256=None))
    with pytest.raises(SystemExit, match="needs its receipt"):
        rsp.stage_c_admission(ns(stage_c_receipt=None, stage_c_receipt_sha256=None))


# ------------------------------------------------------------------------------------------------ conditional C2
LISTS = {"s1": [934001, 934017, 939000], "s2": [935002, 939001], "s3": [938999, 934000, 939999]}


def amendment(arm: str = "OT", n: int = 7, **edit) -> bytes:
    """An approved C2 amendment (prereg 5.4): the cohort, the realised per-lineage lists, and fields the evaluator does
    not read (screens, approval)."""
    doc = {"tool": sc.AMENDMENT_TOOL, "stage": "C2", "arm": arm, "n": n,
           "cohort": {"P": list(range(1, n + 1)), arm: list(range(1, n + 1))}, "lists": copy.deepcopy(LISTS),
           "screens": {"overlap": "pass", "precision": {"tau": 0.25, "n": n}}, "approved": "council round 1, AGREE"}
    return json.dumps({**doc, **edit}).encode()


@pytest.mark.parametrize("arm,run,k", [("OT", "shop26c2ot7", 2), ("OT", "shop26c2p1", 1), ("OT", "shop26c2p7", 3),
                                       ("O", "shop26c2o6", 3), ("O", "shop26c2p5", 2)])
def test_c2_admits_the_amendments_slots_on_their_lineage_list(tmp_path, arm, run, k):
    a = fake_copy(tmp_path, run, k)
    n = 7 if arm == "OT" else 6
    assert admit(tmp_path, "C2", [a], {a: LISTS[f"s{k}"]}, amendment(arm, n)) == {a: LISTS[f"s{k}"]}


C2_REFUSALS = [
    ("shop26c2ot8", 2, amendment(), "not scheduled"),                  # slot n + 1
    ("shop26c2o1", 1, amendment(), "not scheduled"),                   # the arm that did not advance
    ("shop26c2p1", 1, amendment(n=4), "approved C2 amendment"),        # n below 5
    ("shop26c2p1", 1, amendment(n=11), "approved C2 amendment"),       # n above 10
    ("shop26c2p1", 1, amendment(arm="P"), "approved C2 amendment"),
    ("shop26c2p1", 1, amendment(cohort={"P": [1, 2, 3, 4, 5, 6], "OT": [1, 2, 3, 4, 5, 6, 7]}), "approved C2 amendment"),
    ("shop26c2p1", 1, amendment(lists={"s1": LISTS["s1"], "s2": LISTS["s2"]}), "approved C2 amendment"),
    ("shop26c2p1", 1, amendment(lists={**LISTS, "s3": [974000]}), "approved C2 amendment"),     # C2-O's own block
    ("shop26c2p1", 1, amendment(lists={**LISTS, "s3": [934000, 934000]}), "approved C2 amendment"),
    ("shop26c2p1", 1, amendment(lists={**LISTS, "s2": []}), "approved C2 amendment"),
    ("shop26c2p1", 1, amendment(stage="C2O"), "approved C2 amendment"),
    ("shop26c2p1", 1, b"not json", "JSON object"),
]


@pytest.mark.parametrize("run,k,receipt,why", C2_REFUSALS)
def test_c2_refuses_unscheduled_slots_and_bad_amendments(tmp_path, run, k, receipt, why):
    a = fake_copy(tmp_path, run, k)
    with pytest.raises(SystemExit, match=why):
        admit(tmp_path, "C2", [a], {a: LISTS[f"s{k}"]}, receipt)


def test_c2_copies_play_their_lineage_list_exactly(tmp_path):
    a = fake_copy(tmp_path, "shop26c2p2", 2)
    for deals in (LISTS["s1"], LISTS["s2"][::-1], LISTS["s2"][:1]):
        with pytest.raises(SystemExit, match="lineage's list"):
            admit(tmp_path, "C2", [a], {a: deals}, amendment())


def test_each_receipt_belongs_to_its_own_stage(tmp_path):
    a = fake_copy(tmp_path, "shop26c2p1", 1)
    with pytest.raises(SystemExit, match="eligibility receipt"):
        admit(tmp_path, "C2O", [a], {a: C2O}, amendment())
    with pytest.raises(SystemExit, match="approved C2 amendment"):
        admit(tmp_path, "C2", [a], {a: LISTS["s1"]}, eligibility(tmp_path))
    c1 = fake_copy(tmp_path, "shop26cp", 1)                                  # C1 takes no receipt
    models = model_shas(tmp_path, [c1])
    doc = {"tool": sc.MANIFEST_TOOL, "stage": "C1", "cells": [[c1, "AO1C"]], "deals": {c1: B1}, "models": models,
           "code": sc.code_pins()}
    assert sc.check_manifest(doc, [c1], ["AO1C"], models, tmp_path) == {c1: B1}
    with pytest.raises(SystemExit, match="only stages"):
        sc.check_manifest(doc, [c1], ["AO1C"], models, tmp_path, amendment())
    with pytest.raises(SystemExit, match="needs exactly"):
        sc.check_manifest(dict(doc, receipt="0" * 64), [c1], ["AO1C"], models, tmp_path)


# ------------------------------------------------------------------------------------------------ Sol code review r3 finding 5
@pytest.mark.parametrize("run,k", [("shop26c2p1", 1), ("shop26c2o5", 3), ("shop26c2ot3", 2)])
def test_sol_r3_f5_a_full_budget_c2_lane_needs_its_family_receipt(lane, run, k):
    """Sol's probe: a full-budget C2 slot's DRY command returned the trainer invocation with no eligibility or family
    receipt. A full-budget seed-slot lane now refuses to start, DRY included, without the receipt that schedules it."""
    env = {"KK_OUT": str(lane.kk)} if "c2ot" in run else {}
    for dry in ("1", "<unset>"):
        r = lane.run(run, k, DRY=dry, **env)
        assert r.returncode == 2 and "receipt" in r.stdout + r.stderr and "next train" not in r.stdout, r.stdout
    assert not lane.trainer_calls() and not (lane.runs / f"{run}_s{k}").exists()


SOL_PROBES = {   # (the amendment Sol admitted, the deals the copy played)
    "unapproved, both screens failed": (dict(approved=False, screens={"overlap": "fail", "precision": "fail"}),
                                        LISTS["s1"]),
    "parent lists only": (dict(lists={s: [x for x in v if x < 939000] for s, v in LISTS.items()}),
                          [x for x in LISTS["s1"] if x < 939000]),
    "ordinary block only": (dict(lists={"s1": [939000], "s2": [939001], "s3": [939999]}), [939000]),
}


@pytest.mark.parametrize("probe", SOL_PROBES)
def test_sol_r3_f5_admission_refuses_sols_amendments(tmp_path, probe):
    """Sol's probes at evaluation admission: an amendment marked unapproved with both screens failed, and schedules
    holding only the parent-selected lists or only the ordinary block, were admitted."""
    edit, deals = SOL_PROBES[probe]
    a = fake_copy(tmp_path, "shop26c2ot3", 1)
    with pytest.raises(SystemExit):
        admit(tmp_path, "C2", [a], {a: deals}, amendment(**edit))
