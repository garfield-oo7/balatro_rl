"""shop26 Stage C counted admission (Sol code review r1 finding 2; prereg shop26/stageC_prereg.md sections 2, 5.1 route
1, 5.3 and 6; plan shop26_plan.md sections 4 and 7): the counted stages admit only their preregistered roles and model
artifacts, a C1 result counts only with both fixed blocks for the cohort (the `close` step), and the fixture stage stays
open to stand-in models.

C1 copies are fabricated run folders under `tmp_path` (a trainer manifest, a final.zip holding only its `data` counters,
the lane's gates folder), never under `runs/`; no trainer runs. The parents' sha256s are only compared as strings."""
from __future__ import annotations

import copy
import json
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import shop26_stage_c as sc  # noqa: E402
from rust_shop_panel import agent_row  # noqa: E402

B1, B2 = list(range(971000, 972000)), list(range(973000, 974000))
JD = "0.2.3+scoreapi.597d581"
PARENT = "shop13c_s{k}+ov2"
ARM = {"shop26cp": ("record", False), "shop26co": ("ao1", False), "shop26cot": ("ao1", True)}


def fake_copy(root: Path, run: str = "shop26cot", k: int = 1, final: int | None = None) -> str:
    """A finished C1 lane copy as the trainer and shop26c_mac_lanes.sh leave it; returns its agent name."""
    agent = f"{run}_s{k}+ov2"
    d = (root / agent_row(agent)[0]).parent
    d.mkdir(parents=True)
    anchor, seed = sc.PARENT_STEPS[k], k + 80
    with zipfile.ZipFile(d / "final.zip", "w") as z:
        z.writestr("data", json.dumps({"num_timesteps": anchor + (sc.C1_FINAL if final is None else final),
                                       "n_steps": 512, "n_envs": 5, "_n_updates": 10_000}))
    mode, teacher = ARM[run]
    args = {"seed": seed, "seed_in_prefix": True, "reseed": True, "resume": None, "n_envs": 5, "n_steps": 512,
            "init_from": agent_row(PARENT.format(k=k))[0], "timesteps": anchor + 1_000_000, "joker_layer": mode,
            **({"shop_teacher": "/kk", "shop_teacher_lineage": f"s{k}"} if teacher else {})}
    man = {"args": args, "init_from": {"path": args["init_from"], "sha256": sc.PARENT_SHA256[k]},
           "milestone_anchor": anchor, "effective": {"seed": seed},
           "joker_layer": {"mode": mode, "first_deals": [str(seed + i) for i in range(5)]},   # game_seed_of strings
           **({"shop_teacher": {"lineage": f"s{k}"}} if teacher else {})}
    (d / "manifest.json").write_text(json.dumps(man))
    g = d.with_name(d.name + ".gates")
    g.mkdir()
    (g / "lane_done").touch()
    (g / f"deals_s{k}.readout").write_text(json.dumps(
        {"first_reset": {str(i): str(seed + i) for i in range(5)},
         "first_autoreset": {str(i): f"TRAIN{seed}x{i}_1" for i in range(5)},
         "want_first_reset": {str(i): str(seed + i) for i in range(5)}, "want_prefix": f"TRAIN{seed}x", "match": True},
        sort_keys=True) + "\n")
    return agent


def edit(root: Path, agent: str, name: str, fn) -> None:
    d = (root / agent_row(agent)[0]).parent
    p = d / "manifest.json" if name == "manifest" else d.with_name(d.name + ".gates") / name
    doc = json.loads(p.read_text())
    fn(doc)
    p.write_text(json.dumps(doc))


def doc_of(stage: str, agents: list[str], arms: list[str], deals: list[int], models: dict[str, str]) -> dict:
    return {"tool": sc.MANIFEST_TOOL, "stage": stage, "cells": [[a, m] for a in agents for m in arms],
            "deals": {a: list(deals) for a in agents}, "models": models, "code": sc.code_pins()}


def check(root, stage, agents, arms, deals, models=None):
    models = models or {a: "f" * 64 for a in agents}
    return sc.check_manifest(doc_of(stage, agents, arms, deals, models), agents, arms, models, root=root)


# ------------------------------------------------------------------------------------------------ pins
def test_parent_pins_are_the_frozen_parents():
    import shop26_check
    assert {PARENT.format(k=k): v for k, v in sc.PARENT_SHA256.items()} == shop26_check.MODEL_SHA256
    for k in (1, 2, 3):                                         # the counters behind the +1,000,960 budget
        z = ROOT / agent_row(PARENT.format(k=k))[0]
        if z.exists():
            assert json.loads(zipfile.ZipFile(z).read("data"))["num_timesteps"] == sc.PARENT_STEPS[k]


# ------------------------------------------------------------------------------------------------ parent scans
@pytest.mark.parametrize("stage", ["probe", "C2scan"])
def test_ao1sc_scans_only_the_frozen_parents(tmp_path, stage):
    deals = [925500] if stage == "probe" else [934000]
    parents = [PARENT.format(k=k) for k in (1, 2, 3)]
    check(tmp_path, stage, parents, ["AO1SC"], deals, {PARENT.format(k=k): sc.PARENT_SHA256[k] for k in (1, 2, 3)})
    with pytest.raises(SystemExit, match="frozen parent"):     # a parent name over another model file
        check(tmp_path, stage, [parents[0]], ["AO1SC"], deals, {parents[0]: sc.PARENT_SHA256[2]})
    cand = fake_copy(tmp_path, "shop26cot", 1)
    with pytest.raises(SystemExit, match="frozen parent"):     # a trained candidate in a parent scan
        check(tmp_path, stage, [cand], ["AO1SC"], deals)


# ------------------------------------------------------------------------------------------------ C1 copies
@pytest.mark.parametrize("run", sorted(ARM))
@pytest.mark.parametrize("deals", [B1, B2, B1 + B2])
def test_c1_admits_a_finished_lane_copy_on_whole_blocks(tmp_path, run, deals):
    agent = fake_copy(tmp_path, run, 2)
    assert check(tmp_path, "C1", [agent], ["AO1C"], deals) == {agent: deals}
    facts = sc.lane_copy(agent, tmp_path)
    assert (facts["arm"], facts["lineage"], facts["seed"]) == ({"shop26cp": "P", "shop26co": "O", "shop26cot": "OT"}[run],
                                                                2, 82)
    assert facts["final_steps"] == sc.PARENT_STEPS[2] + 1_000_960


@pytest.mark.parametrize("deals", [[971000], B1[:-1], B2 + B1, B1 + B2[1:]])
def test_c1_refuses_a_partial_block(tmp_path, deals):
    agent = fake_copy(tmp_path, "shop26co", 1)
    with pytest.raises(SystemExit, match="whole fixed blocks"):
        check(tmp_path, "C1", [agent], ["AO1C"], deals)


def test_c1_and_probe_screens_refuse_a_parent(tmp_path):
    for stage, deals in (("C1", B1), ("probe", [925500])):
        with pytest.raises(SystemExit, match="C1 lane copy"):
            check(tmp_path, stage, [PARENT.format(k=1)], ["AO1C"], deals, {PARENT.format(k=1): sc.PARENT_SHA256[1]})


@pytest.mark.parametrize("stage,deals", [("C2O", [939000]), ("C2", [934000])])
def test_c2_cells_wait_for_their_amendment(tmp_path, stage, deals):
    agent = fake_copy(tmp_path, "shop26co", 1)
    with pytest.raises(SystemExit, match="amendment"):
        check(tmp_path, stage, [agent], ["AO1C"], deals)


REFUSALS = [
    ("manifest", lambda m: m["args"].update(seed=99), "seed"),
    ("manifest", lambda m: m["effective"].update(seed=99), "seed"),
    ("manifest", lambda m: m["args"].update(seed_in_prefix=False), "prefix"),
    ("manifest", lambda m: m["args"].pop("reseed"), "reseed"),
    ("manifest", lambda m: m["args"].update(joker_layer="record"), "arm"),
    ("manifest", lambda m: m["joker_layer"].update(mode="record"), "arm"),
    ("manifest", lambda m: m.pop("shop_teacher"), "teacher"),
    ("manifest", lambda m: m["args"].update(shop_teacher_lineage="s2"), "teacher"),
    ("manifest", lambda m: m["init_from"].update(sha256=sc.PARENT_SHA256[2]), "parent"),
    ("manifest", lambda m: m["args"].update(init_from="runs/x/shop13c_s1/final.zip"), "parent"),
    ("manifest", lambda m: m["args"].update(resume="runs/x/ckpt/ppo_1_steps.zip"), "resume"),
    ("manifest", lambda m: m.update(recoveries=[{}]), "resume"),
    ("manifest", lambda m: m["args"].update(timesteps=m["milestone_anchor"] + 102_400), "budget"),
    ("manifest", lambda m: m.update(milestone_anchor=m["milestone_anchor"] + 1), "budget"),
    ("manifest", lambda m: m["joker_layer"].update(first_deals=[1, 2, 3, 4, 5]), "first deals"),
    (f"deals_s1.readout", lambda r: r.update(match=False), "first-deal"),
    (f"deals_s1.readout", lambda r: r.update(want_prefix="TRAIN99x"), "first-deal"),
    (f"deals_s1.readout", lambda r: r["first_reset"].update({"0": "1"}), "first-deal"),
]


@pytest.mark.parametrize("name,fn,why", REFUSALS)
def test_c1_refuses_a_copy_off_its_preregistration(tmp_path, name, fn, why):
    agent = fake_copy(tmp_path, "shop26cot", 1)
    check(tmp_path, "C1", [agent], ["AO1C"], B1)
    edit(tmp_path, agent, name, fn)
    with pytest.raises(SystemExit, match=why):
        check(tmp_path, "C1", [agent], ["AO1C"], B1)


def test_c1_refuses_a_teacher_on_p_and_o(tmp_path):
    for run in ("shop26cp", "shop26co"):
        agent = fake_copy(tmp_path, run, 3)
        edit(tmp_path, agent, "manifest", lambda m: m.update(shop_teacher={"lineage": "s3"}))
        with pytest.raises(SystemExit, match="teacher"):
            check(tmp_path, "C1", [agent], ["AO1C"], B1)


@pytest.mark.parametrize("gone", ["lane_done", "deals_s1.readout", "manifest.json"])
def test_c1_refuses_a_copy_without_lane_evidence(tmp_path, gone):
    agent = fake_copy(tmp_path, "shop26cp", 1)
    d = (tmp_path / agent_row(agent)[0]).parent
    (d / gone if gone == "manifest.json" else d.with_name(d.name + ".gates") / gone).unlink()
    with pytest.raises(SystemExit, match="lane"):
        check(tmp_path, "C1", [agent], ["AO1C"], B1)


def test_c1_refuses_a_smoke_with_lane_done(tmp_path):
    """The smoke artifact the review named: a short-budget folder under a C1 copy's name, with lane_done."""
    agent = fake_copy(tmp_path, "shop26cot", 1, final=102_400)
    with pytest.raises(SystemExit, match="budget"):
        check(tmp_path, "C1", [agent], ["AO1C"], B1 + B2)


def test_fixture_stage_admits_stand_in_models(tmp_path):
    for a in (PARENT.format(k=1), fake_copy(tmp_path, "shop26co", 1)):
        assert check(tmp_path, "fixture", [a], ["AO1C", "AO1SC"], [989000]) == {a: [989000]}


# ------------------------------------------------------------------------------------------------ the cohort close
def shard(cells: dict[str, list[int]], code="c", ident=None, th=None) -> dict:
    """A C1 results document (only the fields the close reads): cells {agent: deals}, arm AO1C."""
    return {"thresholds": th or {"t": 1},
            "stage_c": {"stage": "C1", "manifest_sha256": "m" * 64, "code": {"x": code},
                        "cells": sorted(f"{a}|AO1C" for a in cells),
                        "identities": {f"{a}|AO1C": (ident or {}).get(a, a) for a in cells}},
            "results": [{"agent": a, "arm": "AO1C", "rows": [{"seed": x} for x in ds]} for a, ds in cells.items()]}


def copies(*runs, blocks=B1 + B2) -> dict[str, list[int]]:
    return {f"{r}_s{k}+ov2": list(blocks) for r in runs for k in (1, 2, 3)}


def test_close_counts_an_arm_only_with_its_cohort_on_both_blocks():
    full = sc.cohort([("a", "1" * 64, shard(copies("shop26cp", "shop26co"))),
                      ("b", "2" * 64, shard(copies("shop26cot", blocks=B1))),
                      ("c", "3" * 64, shard(copies("shop26cot", blocks=B2)))])
    assert full["complete"] and full["arms"]["O"]["verdict"] == full["arms"]["OT"]["verdict"] == "counted"
    assert [s["path"] for s in full["shards"]] == ["a", "b", "c"]
    one_block = sc.cohort([("a", "1" * 64, shard(copies("shop26cp", "shop26co", "shop26cot", blocks=B1)))])
    assert not one_block["complete"] and one_block["arms"]["O"]["verdict"].startswith("HOLD")
    assert one_block["cells"]["shop26cp_s1+ov2|AO1C"]["blocks"] == {"971000-971999": 1000, "973000-973999": 0}
    ot_held = copies("shop26cp", "shop26co", "shop26cot")       # OT s2 stopped: OT is HOLD, O still counts
    del ot_held["shop26cot_s2+ov2"]
    r = sc.cohort([("a", "1" * 64, shard(ot_held))])
    assert r["arms"]["O"]["verdict"] == "counted" and r["arms"]["OT"]["verdict"].startswith("HOLD")
    assert r["arms"]["OT"]["missing"] == ["shop26cot_s2+ov2|AO1C"] and not r["complete"]
    p_held = copies("shop26cp", "shop26co", "shop26cot")        # a P copy missing holds both candidate arms
    del p_held["shop26cp_s3+ov2"]
    r = sc.cohort([("a", "1" * 64, shard(p_held))])
    assert r["arms"]["O"]["verdict"].startswith("HOLD") and r["arms"]["OT"]["verdict"].startswith("HOLD")


def test_close_refuses_conflicting_shards():
    a = shard(copies("shop26cp", blocks=B1))
    with pytest.raises(SystemExit, match="twice"):
        sc.cohort([("a", "1" * 64, a), ("b", "2" * 64, copy.deepcopy(a))])
    for other, why in ((shard(copies("shop26cp", blocks=B2), code="d"), "code"),
                       (shard(copies("shop26cp", blocks=B2), th={"t": 2}), "thresholds"),
                       (shard(copies("shop26cp", blocks=B2), ident={"shop26cp_s1+ov2": "other"}), "identities")):
        with pytest.raises(SystemExit, match=why):
            sc.cohort([("a", "1" * 64, a), ("b", "2" * 64, other)])
    with pytest.raises(SystemExit, match="C1"):
        sc.cohort([("a", "1" * 64, dict(a, stage_c=dict(a["stage_c"], stage="probe")))])


def test_record_needs_a_receipt_that_names_the_shard_and_still_holds(tmp_path):
    docs = {"a": shard(copies("shop26cp", "shop26co", "shop26cot"))}
    close = lambda paths: sc.cohort([(p, "1" * 64, docs[p]) for p in paths])   # noqa: E731
    rec = tmp_path / "cohort.json"
    sha = sc.write_receipt(rec, close(["a"]))
    assert sc.check_receipt(rec, sha, "1" * 64, close)["complete"]
    with pytest.raises(SystemExit, match="logged sha256"):
        sc.check_receipt(rec, "0" * 64, "1" * 64, close)
    with pytest.raises(SystemExit, match="does not name"):
        sc.check_receipt(rec, sha, "9" * 64, close)
    docs["a"]["results"][0]["rows"].pop()                       # a shard changed after the close
    with pytest.raises(SystemExit, match="no longer"):
        sc.check_receipt(rec, sha, "1" * 64, close)


def test_close_binds_each_shard_by_its_content_also_after_finalize(tmp_path):
    """`close` re-admits each file (here a stub that records the call) and binds it by the sha256 of its content, which
    finalize_panel's .gz keeps; a receipt written before the finalize still holds after it."""
    import gzip
    import hashlib
    doc = shard(copies("shop26cp", "shop26co", "shop26cot"))
    f = tmp_path / "out/results.json"
    f.parent.mkdir()
    f.write_text(json.dumps(doc))
    seen = []
    rec = sc.close([str(f)], lambda d, p: seen.append(p))
    assert seen == [str(f)] and rec["complete"]
    assert rec["shards"][0]["content_sha256"] == hashlib.sha256(f.read_bytes()).hexdigest()
    sha = sc.write_receipt(tmp_path / "cohort.json", rec)
    f.with_name("results.json.gz").write_bytes(gzip.compress(f.read_bytes()))
    f.unlink()
    assert sc.check_receipt(tmp_path / "cohort.json", sha, rec["shards"][0]["content_sha256"],
                            lambda paths: sc.close(paths, lambda d, p: None)) == rec


# ------------------------------------------------------------------------------------------------ probe gates
# Sol code review r1 finding 4: (took) and (stayed) read the admitted lane artifacts of one lineage (the OT copy, and for
# (stayed) its matched P copy), never arbitrary zips; the general `probe` command keeps taking any checkpoint.
import shop26_probe as pr  # noqa: E402

ROLL = 2560


def probe_copies(root: Path, k: int = 1) -> tuple[Path, Path]:
    """An OT copy with its +500k milestone (the weights after update 195, bound by its sidecar) and teacher log
    (updates 1-195 and the off row at 196), and the matched P copy; returns both run folders."""
    ot, p = fake_copy(root, "shop26cot", k), fake_copy(root, "shop26cp", k)
    a = sc.PARENT_STEPS[k]
    d = (root / agent_row(ot)[0]).parent
    (d / "ckpt").mkdir()
    m = a + 500_000
    with zipfile.ZipFile(d / f"ckpt/ppo_{m}_steps.zip", "w") as z:
        z.writestr("data", json.dumps({"num_timesteps": m, "_n_updates": 1950, "n_steps": 512, "n_envs": 5}))
    (d / f"ckpt/ppo_{m}_steps.json").write_text(json.dumps(
        {"milestone": m, "num_timesteps": m, "anchor": a, "updates": [[1950, a + 195 * ROLL, 0.01, 0.1]]}))
    rows = [{"update": u, "num_timesteps": a + u * ROLL, "ce": 1.0} for u in range(1, 196)]
    rows.append({"update": 196, "num_timesteps": a + 196 * ROLL, "teacher": "off"})
    (d / "shop_teacher.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    return d, (root / agent_row(p)[0]).parent


def test_took_and_stayed_read_the_admitted_lane_artifacts(tmp_path):
    ot, p = probe_copies(tmp_path, 2)
    t = pr.gate_models("took", "s2", tmp_path)
    assert t["model"] == ot / f"ckpt/ppo_{sc.PARENT_STEPS[2] + 500_000}_steps.zip"
    assert (t["bound"]["completed_updates"], t["bound"]["source"]) == (195, "sidecar")
    s = pr.gate_models("stayed", "s2", tmp_path)
    assert (s["model"], s["p_model"]) == (ot / "final.zip", p / "final.zip")
    assert s["bound"]["completed_updates"] == s["p_bound"]["completed_updates"] == 391


def _log_rows(d: Path, fn) -> None:
    rows = [json.loads(x) for x in (d / "shop_teacher.jsonl").read_text().splitlines()]
    (d / "shop_teacher.jsonl").write_text("".join(json.dumps(r) + "\n" for r in fn(rows)))


def _zip_bytes(n: int) -> bytes:
    import io
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("data", json.dumps({"num_timesteps": n, "_n_updates": 400, "n_steps": 512, "n_envs": 5}))
    return b.getvalue()


def _manifest_edit(d: Path, **kw) -> None:
    (d / "manifest.json").write_text(json.dumps({**json.loads((d / "manifest.json").read_text()), **kw}))


GATE_REFUSALS = [
    ("took", lambda ot, p: (ot / f"ckpt/ppo_{sc.PARENT_STEPS[1] + 500_000}_steps.zip").unlink(), "milestone"),
    ("took", lambda ot, p: (ot / "shop_teacher.jsonl").unlink(), "update-195"),
    ("took", lambda ot, p: _log_rows(ot, lambda r: [x for x in r if x["update"] != 195]), "update-195"),
    ("took", lambda ot, p: _log_rows(ot, lambda r: [x for x in r if x["update"] != 196]), "update-195"),
    ("took", lambda ot, p: _log_rows(ot, lambda r: r + [{"update": 197, "num_timesteps": 0, "ce": 1.0}]),
     "update-195"),
    ("stayed", lambda ot, p: _log_rows(ot, lambda r: r[:-1]), "update-195"),
    ("took", lambda ot, p: _manifest_edit(ot, shop_teacher=None), "teacher"),
    ("stayed", lambda ot, p: _manifest_edit(p, init_from={"sha256": sc.PARENT_SHA256[3]}), "parent"),
    ("stayed", lambda ot, p: (p.with_name(p.name + ".gates") / "lane_done").unlink(), "lane"),
    ("stayed", lambda ot, p: (p / "final.zip").write_bytes(_zip_bytes(sc.PARENT_STEPS[1] + 102_400)), "budget"),
]


@pytest.mark.parametrize("gate,fn,why", GATE_REFUSALS)
def test_took_and_stayed_refuse_artifacts_off_their_lane(tmp_path, gate, fn, why):
    ot, p = probe_copies(tmp_path, 1)
    pr.gate_models(gate, "s1", tmp_path)
    fn(ot, p)
    with pytest.raises(SystemExit, match=why):
        pr.gate_models(gate, "s1", tmp_path)


def test_the_gate_commands_take_no_model_path():
    """`took` and `stayed` name a lineage, not files; `probe` still reads any checkpoint (diagnostics)."""
    import subprocess
    for cmd in ("took", "stayed"):
        r = subprocess.run([sys.executable, str(ROOT / "scripts/shop26_probe.py"), cmd, "--lineage", "s1", "--model",
                            "x.zip"], capture_output=True, text=True)
        assert r.returncode == 2 and "unrecognized arguments: --model" in r.stderr
    r = subprocess.run([sys.executable, str(ROOT / "scripts/shop26_probe.py"), "probe", "--lineage", "s1"],
                       capture_output=True, text=True)
    assert r.returncode == 2 and "--model" in r.stderr
