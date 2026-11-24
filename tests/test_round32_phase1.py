"""Round 32 Phase 1 driver (scripts/round32_phase1.py; fix brief D item 5) on fixtures: a snapshot in fix C's
`accepted_snapshot` shape, small sample labels, synthetic games and pinned documents. No game is played and no saved
capture is read."""
from __future__ import annotations

import copy
import hashlib
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import round32_phase1 as P  # noqa: E402
import round32_rules as R  # noqa: E402

ALL = {f: True for f in R.COVERAGE_FIELDS}


def labels() -> dict:
    """A won arrival outside the 500 deals (deal 9), an arrival on deal 1, and four 500-deals in hash order 1-4 with
    two copies each (non-arrivals lost at A6 Big)."""
    def lab(arr, rank, end="A6_Big", won="0"):
        return {"won": won, "end_cell": end, "in_500": "1" if rank else "0", "a8_boss_arrival": arr,
                "hash_rank": str(rank) if rank else "", "design_weight": "1" if arr == "1" else "2"}
    out = {(1, 9): lab("1", None, "A8_Boss", "1"), (1, 1): lab("1", 1, "A8_Boss"), (2, 1): lab("0", 1)}
    for d in (2, 3, 4):
        out[(1, d)], out[(2, d)] = lab("0", d), lab("0", d)
    return out


def snapshot(cov: dict, disposition="complete", mode="production") -> dict:
    """A finalized accepted-run snapshot in fix C's shape (`round32_check.accepted_snapshot`, 73f328f67)."""
    cells, games = {}, {}
    for key, c in sorted(cov.items()):
        line_sha = hashlib.sha256(f"line {key}".encode()).hexdigest()
        receipt = {"record_sha256": line_sha, "copy": key[0], "deal": key[1],
                   "fields": {f: [] if ok else [f"{f} failed"] for f, ok in c.items()}}
        games[key] = {"line": {"row": {"seed": key[1]}}, "capture_dir": "/nonexistent",
                      "ledger": {"sha256": line_sha, "copy": key[0], "deal": key[1], "status": "pass"},
                      "coverage": receipt}
        cells[f"{key[0]}:{key[1]}"] = {"line_sha256": line_sha, "parts": {}, "coverage_sha256": "c" * 64,
                                       "coverage": dict(c), "run_id": "run1"}
    doc = {"schema": P.SNAPSHOT_SCHEMA, "out": "/runs/round32_phase1/prod", "mode": mode, "platform": "linux",
           "head": "capturehead", "host": "linux:box", "host_ledger": "/l", "run_ids": ["run1"],
           "manifest_run_id": "run1", "disposition": disposition, "closed": None, "ledger_sha256": "d" * 64,
           "launch_sha256": "e" * 64, "cells": {"production": cells}}
    doc["digest"] = P.sha(doc)
    return {"doc": doc, "games": {"production": games}}


def redigest(snap: dict) -> dict:
    snap["doc"]["digest"] = P.sha({k: v for k, v in snap["doc"].items() if k != "digest"})
    return snap


@pytest.fixture()
def docs(tmp_path):
    paths, pins = {}, {}
    for name in ("plan", "a1", "a2"):
        p = tmp_path / f"{name}.md"
        p.write_text(f"frozen {name}\n")
        paths[name], pins[name] = p, hashlib.sha256(p.read_bytes()).hexdigest()
    return paths, pins


def conv() -> dict:
    return R.conversion_table([(24, 1)] * 10 + [(c, 0) for c in range(24) for _ in range(5)])


def drive(snap, docs, loaded=None, **kw):
    labs = labels()

    def load(g, label):
        if loaded is not None:
            loaded.append(g.key)
        return {"copy": g.key[0], "deal": g.key[1], "records": {"decisions": [], "offers": []}, "states": {}}
    paths, pins = docs
    return P.run(snap, labels=(labs, "f" * 64), conv=conv(), load=load, docs=paths, pins=pins,
                 code={"head": "analysishead", "dirty": False}, **kw)


def windows(res, rule):
    return {w["window"]: w for c in res["table"] if c["rule"] == rule for w in c["windows"]}


def test_a_complete_census_with_a_truncated_prefix(docs):
    """The census passes; game (2, 3) fails `shelves`, so the purchase rules' prefix stops at k = 2 of the 4 deals,
    while K3 (no shelf field) uses all 4. The JSON alone shows each rule's prefix, its archive prefix, the blocked
    fields and the coverage ledger, and the result is bound to its inputs and its own digest."""
    cov = {k: dict(ALL) for k in labels()}
    cov[(2, 3)]["shelves"] = False
    res = drive(snapshot(cov), docs)
    k1, k3 = res["rules"]["K1"], res["rules"]["K3"]
    assert k1["census"]["complete"] and k1["prefix"]["k"] == 2 and k1["prefix"]["deals"] == [1, 2]
    assert k1["prefix"]["archive_k"] == 4 and k1["prefix"]["archive_blocked"] == ["2:3"]
    assert k1["blocked_fields"] == {"2:3": ["shelves"]} and k1["coverage_ledger"][0]["game"] == "2:3"
    assert k1["prefix"]["non_arrival_weight"] == 500.0 and k1["denominators"]["weighed_games"] == 5
    assert k3["prefix"]["k"] == 4 and k3["blocked_fields"] == {} and k3["coverage_ledger"] == []
    assert windows(res, "K1")["mid"]["prefix"] == {"k": 2, "archive_k": 4}
    assert res["readouts"]["sample"]["deals"] == 2 and res["readouts"]["census"]["partial"] is False
    assert "all" not in res["readouts"]
    assert res["inputs"]["snapshot"]["digest"] == snapshot(cov)["doc"]["digest"]
    assert res["inputs"]["documents"] == docs[1] and res["inputs"]["code"]["head"] == "analysishead"
    assert P.verify_result(res)
    bad = copy.deepcopy(res)
    bad["rules"]["K1"]["prefix"]["k"] = 4
    assert not P.verify_result(bad)


def test_a_blocked_arrival_withholds_every_gate_and_is_carried_by_label(docs):
    """Arrival (1, 1) fails `masks`, a field every rule reads: every census is incomplete, every gate withheld (never
    failed), the census readout is partial, and the blocked game is never loaded."""
    cov = {k: dict(ALL) for k in labels()}
    cov[(1, 1)]["masks"] = False
    loaded = []
    res = drive(snapshot(cov), docs, loaded)
    assert (1, 1) not in loaded
    for rule in R.RULES:
        assert res["rules"][rule]["census"] == {"complete": False, "missing": ["1:1"], "arrivals_weighed": 1}
        for w in windows(res, rule).values():
            assert (w["status"], w["reason"]) == ("unresolved", "incomplete coverage (census incomplete)")
    assert res["readouts"]["census"]["partial"] is True and res["readouts"]["census"]["games"] == 1
    assert res["estimates"]["K1"] == {"withheld": "census incomplete"}


def test_a_blocked_non_arrival_flips_a_decision_in_one_scenario(docs):
    """Game (2, 2) fails `packs`. On K3's field-checked prefix (k = 1) nothing is exposed and the rule would fail; in
    the upper scenario on the archive prefix (k' = 4) the blocked game's A6 Big loss is within reach, so `failed` is
    withheld as incomplete coverage. K1 does not read `packs` and fails."""
    cov = {k: dict(ALL) for k in labels()}
    cov[(2, 2)]["packs"] = False
    res = drive(snapshot(cov), docs)
    mid = windows(res, "K3")["mid"]
    assert (mid["status"], mid["reason"]) == ("unresolved", "incomplete coverage")
    assert mid["coverage_test"]["failed"] == {"base": True, "lower": True, "upper": False, "withheld": True}
    assert mid["prefix"] == {"k": 1, "archive_k": 4}
    assert windows(res, "K1")["mid"]["status"] == "failed"


@pytest.mark.parametrize("change", ["incomplete", "invalid", "identity", "altered", "verdict", "line", "missing"])
def test_a_stale_or_invalidated_snapshot_is_refused(docs, change):
    """An unfinished or invalidated run, an identity run, a doc altered after its digest, verdicts that are not the
    receipt's, a line that is not its acceptance record's, or a doc naming a game with no accepted line: refused."""
    cov = {k: dict(ALL) for k in labels()}
    snap = snapshot(cov, disposition={"incomplete": "incomplete", "invalid": "invalid"}.get(change, "complete"),
                    mode="identity" if change == "identity" else "production")
    cell = snap["doc"]["cells"]["production"]
    if change == "altered":
        cell["1:1"]["coverage"]["masks"] = False                 # changed after the digest
    if change == "verdict":
        cell["1:1"]["coverage"]["masks"] = False
        redigest(snap)                                            # re-hashed, but the receipt says it passes
    if change == "line":
        snap["games"]["production"][(1, 1)]["ledger"]["sha256"] = "0" * 64
    if change == "missing":
        del snap["games"]["production"][(1, 1)]
    with pytest.raises(P.Refused):
        drive(snap, docs)


def test_a_run_that_changes_before_publication_is_refused(docs):
    cov = {k: dict(ALL) for k in labels()}
    later = {k: dict(ALL) for k in labels()}
    later[(2, 4)]["values"] = False
    assert drive(snapshot(cov), docs, rebuild=lambda: snapshot(cov))["digest"]
    with pytest.raises(P.Refused, match="stale"):
        drive(snapshot(cov), docs, rebuild=lambda: snapshot(later))


def test_documents_must_hash_to_their_frozen_pins(docs, tmp_path):
    paths, pins = docs
    with pytest.raises(P.Refused, match="a2"):
        P.doc_digests(paths, {**pins, "a2": "0" * 64})
    assert P.PINS["a2"].startswith("39659fdaf4ad") and P.PINS["plan"].startswith("3945a7c15515")


def test_the_driver_hashes_like_the_checker():
    """The adapter recomputes fix C's snapshot digest with the checker's canonical JSON."""
    import round32_check as C
    x = {"b": [1, {"z": None, "a": 2.5}], "a": "x"}
    assert P.canonical(x) == C.canonical(x)


def test_the_real_sample_list_gives_the_plans_design():
    """The pinned sample.tsv through `rule_acceptance` with every game accepted and passing: 341 arrivals, k = k' =
    500, the weights sum to 2,969 (plan 3.1) and the ledger is empty; one failing non-arrival stops the prefix just
    before its deal's hash rank."""
    labs, pin = P.sample_labels()
    assert pin.startswith("42037e3a5220") and len(labs) == 1655
    cov = {k: dict(ALL) for k in labs}
    for t in P.TARGETS:
        acc = R.rule_acceptance(t, cov, labs)
        assert not acc.withheld() and acc.k == acc.archive.k == 500 and not acc.ledger and not acc.archive.blocked
        assert sum(1 for k in acc.weights if R._arrival(labs[k])) == 341            # noqa: SLF001
        assert sum(acc.weights.values()) == pytest.approx(341 + 1000 * 1314 / 500)
    assert 341 + 2 * 1314 == 2969                                                 # the design weights (plan 3.1)
    k = next(k for k, lab in labs.items() if lab["a8_boss_arrival"] == "0" and int(lab["hash_rank"]) > 100)
    cov[k]["shelves"] = False
    acc = R.rule_acceptance("K1", cov, labs)
    ranks = sorted({int(lab["hash_rank"]) for lab in labs.values() if lab["in_500"] == "1"})
    assert acc.k == ranks.index(int(labs[k]["hash_rank"])) and acc.archive.k == 500
    assert list(acc.ledger) == [k] and acc.ledger[k]["design_weight"] == 2.0


# ------------------------------------------------------------------------------------------------ code review r3
# Acceptance tests written before the r3 fixes (round32/test_brief_r3.md): each fails at add9def31 for the defect the
# review names. The fix may not edit these assertions. They build dispatcher outputs with the dispatcher tests'
# helpers (host-ledger rows in the shape `run` writes) and read them through every reader.
sys.path.insert(0, str(ROOT / "tests"))
import json  # noqa: E402

import round32_check as C  # noqa: E402
import round32_dispatch as D  # noqa: E402
import rust_scripted_shop as rss  # noqa: E402
from test_round31_dispatch import Sim  # noqa: E402
from test_round32_dispatch import (HERE, MODELS3, accept, finalize_real, launch_rows, sim_run,  # noqa: E402,F401
                                   stub_checks)

RSHA = "r" * 64                                    # the production receipt's sha256 bound in the launch binding
FINAL_FOR_ANALYSIS = ("complete", "capped")


def readers(out: Path) -> dict:
    """Each reader's verdict on one output: the snapshot's disposition, the prefix file's run status (written by
    `round32_dispatch.py prefix`, read back through `read_prefix`) and the driver adapter's disposition; "refused"
    where the reader refuses the output."""
    try:
        snap = C.accepted_snapshot(out)
    except ValueError:
        return {"snapshot": "refused", "prefix": "refused", "driver": "refused"}
    v = {"snapshot": snap["doc"]["disposition"]}
    try:
        D.main(["prefix", str(out)])
        v["prefix"] = C.read_prefix(out / "prefix.json")["run"]["status"]
    except (SystemExit, ValueError):
        v["prefix"] = "refused"
    try:
        v["driver"] = P.adapt(snap).disposition
    except P.Refused:
        v["driver"] = "refused"
    return v


def not_final(v: dict) -> bool:
    """No reader uses the output for the analysis: the prefix reader and the driver refuse it, and the snapshot (if it
    reads it at all) does not call it complete or capped."""
    return v["prefix"] == v["driver"] == "refused" and v["snapshot"] not in FINAL_FOR_ANALYSIS


def production_out(tmp_path: Path, led: Path, monkeypatch, n: int = 2, closed: str = "interrupted") -> Path:
    """A production output under the real launch binding: n census games accepted by launch r1, which closed
    `closed` (manifest and host stop row)."""
    monkeypatch.setattr(D, "HOST_LEDGER", led)
    monkeypatch.setattr(D, "model_pins", lambda: MODELS3)
    monkeypatch.setattr(D.r31d, "head", lambda: ("h0", False))
    out = (tmp_path / "prod").resolve()
    for r in rss.round32_list("sample")[:n]:
        accept(out, D.Job(int(r["copy"]), int(r["deal"]), "census"))
    finalize_real(out, "production", led, complete=False, closed=closed)
    bind = json.loads(json.dumps(D.binding("production", list(D.PRODUCTION_CELLS), "linux", "h0", None, led, RSHA)))
    (out / "launch.json").write_text(json.dumps(bind, indent=1, sort_keys=True))
    (out / "manifest.json").write_text(json.dumps({**bind, "run_id": "r1", "complete": False, "closed": closed}))
    return out


def resume(tmp_path: Path, out: Path, led: Path, monkeypatch) -> None:
    """A same-binding production resume of OUT (receipt checks stubbed, a simulated runner that plays nothing)."""
    monkeypatch.setattr(D, "receipt_failures", lambda *a, **k: [])
    rf = tmp_path / "receipt.json"
    rf.write_text("{}")
    sim = Sim({})
    sim.close = lambda: None
    try:
        D.run("production", out, "linux", 2, 22.0, 18.3, rf, RSHA, led, None, skip_host_checks=True,
              runner_factory=lambda: sim, clock=sim.clock, sleep=sim.sleep, power=sim.power,
              dispatcher_kw={"call": sim.call, "tick": 1.0, "power_every": 1.0})
    except SystemExit:
        pass                                                            # a refused resume (the caps prevent it)


def old_termination_then_incomplete(tmp_path: Path, led: Path, monkeypatch) -> Path:
    """Launch r1 accepted a game, had one terminated at the deadline and closed `deadline`; a resume r2 accepted one
    more game and closed `incomplete` (no cap): the latest attempt is incomplete."""
    out = production_out(tmp_path, led, monkeypatch, n=1, closed="deadline")
    rows = rss.round32_list("sample")
    term = {"copy": int(rows[5]["copy"]), "deal": int(rows[5]["deal"]), "cell": "census", "status": "terminated",
            "failures": ["terminated: deadline"], "run_id": "r1"}
    with open(out / "ledger.jsonl", "a") as f:
        f.write(json.dumps(term) + "\n")
    accept(out, D.Job(int(rows[1]["copy"]), int(rows[1]["deal"]), "census"), run_id="r2")
    launch_rows(led, out, "r2", "production", closed="incomplete")
    man = json.loads((out / "manifest.json").read_text())
    (out / "manifest.json").write_text(json.dumps({**man, "run_id": "r2", "complete": False, "closed": "incomplete"}))
    return out


@pytest.mark.parametrize("case", ["time_remaining", "time_exhausted", "disk_exhausted",
                                  "old_termination_then_incomplete"])
def test_interrupted_prefix_requires_cap_refusal_and_uses_latest_attempt(tmp_path, stub_checks, monkeypatch, case):
    """Code review r3 item 7 (B4, A2 item 1, fix C point 6). A production launch closed `interrupted` (a worker crash)
    is resumable while the caps permit, so no reader uses its prefix: the snapshot does not call it final (Sol's probe:
    its disposition is not `interrupted`), and the prefix reader and the driver refuse it alike. Only a refused resume
    (time exhausted, or the disk at the cut-off) moves it to one final capped state that the checker and the driver
    both read. A historical terminated row never makes a newer incomplete attempt look capped."""
    led = tmp_path / "h.jsonl"
    if case == "old_termination_then_incomplete":
        v = readers(old_termination_then_incomplete(tmp_path, led, monkeypatch))
        assert not_final(v), f"item 7: an incomplete latest attempt after an old termination reads as {v}"
        return
    out = production_out(tmp_path, led, monkeypatch)
    v = readers(out)
    assert not_final(v) and v["snapshot"] not in ("interrupted", "refused"), \
        f"item 7: a resumable interrupted production run is read as {v} (checker and driver must both refuse it)"
    if case == "time_remaining":
        return
    if case == "time_exhausted":
        D.append_ledger(led, {"event": "charge", "host": HERE, "source_sha256": "a" * 64, "t": 1.0,
                              "active_seconds": 22 * 3600.0, "runs": 1, "outs": []})
    else:
        monkeypatch.setattr(D, "DISK_CAP", D.DISK_MARGIN * 2 + D.LOG_LIMIT + 1)   # a cut-off of one byte
    resume(tmp_path, out, led, monkeypatch)
    v = readers(out)
    assert v == {"snapshot": "capped", "prefix": "capped", "driver": "capped"}, \
        f"item 7: after a resume the caps refused, the readers give {v}, not one final capped state"


EVERY_READER_STATES = ["old_termination_then_incomplete", "settled_then_resumed", "cap_blocked_final",
                       "sibling_ledger"]


@pytest.mark.parametrize("state", EVERY_READER_STATES)
def test_one_ledger_state_gives_every_reader_the_same_disposition(tmp_path, stub_checks, monkeypatch, state):
    """Code review r3 process note (one checker function, every reader calls it). The same ledger and manifest state
    reaches certification, the snapshot, `read_prefix` and the driver's `adapt`, and they reach one disposition:
    - old_termination_then_incomplete (item 7): no reader treats the newer incomplete attempt as capped;
    - settled_then_resumed (item 5): launch r1 accepted games and was killed and settled; a resume r2 closed at the
      deadline. Every reader reads one capped run;
    - cap_blocked_final (item 7): an interrupted run whose resume the time cap refused. Every reader reads it capped;
    - sibling_ledger (items 1 and 8): an identity run bound to a file beside the campaign ledger, not the ledger
      itself. Certification refuses it, and so does the snapshot every other reader builds on."""
    led = tmp_path / "h.jsonl"
    if state == "old_termination_then_incomplete":
        v = readers(old_termination_then_incomplete(tmp_path, led, monkeypatch))
        assert not_final(v), f"one state, every reader: the readers give {v}"
    elif state == "settled_then_resumed":
        out = production_out(tmp_path, led, monkeypatch, closed="deadline")
        led.write_text("")
        launch_rows(led, out, "r1", "production", closed=None)          # r1 killed: start row only
        D.settle(led, "r1", now=lambda: 5000.0, alive=lambda pid: False, unit=lambda u: (False, None),
                 procs=lambda o: [])
        rows = rss.round32_list("sample")
        accept(out, D.Job(int(rows[2]["copy"]), int(rows[2]["deal"]), "census"), run_id="r2")
        launch_rows(led, out, "r2", "production", closed="deadline")
        man = json.loads((out / "manifest.json").read_text())
        (out / "manifest.json").write_text(json.dumps({**man, "run_id": "r2", "closed": "deadline"}))
        v = readers(out)
        assert v == {"snapshot": "capped", "prefix": "capped", "driver": "capped"}, \
            f"one state, every reader: a settled then resumed run reads as {v}"
    elif state == "cap_blocked_final":
        out = production_out(tmp_path, led, monkeypatch)
        D.append_ledger(led, {"event": "charge", "host": HERE, "source_sha256": "a" * 64, "t": 1.0,
                              "active_seconds": 22 * 3600.0, "runs": 1, "outs": []})
        resume(tmp_path, out, led, monkeypatch)
        v = readers(out)
        assert v == {"snapshot": "capped", "prefix": "capped", "driver": "capped"}, \
            f"one state, every reader: a cap-blocked interrupted run reads as {v}"
    else:
        monkeypatch.setattr(D, "HOST_LEDGER", led)
        sib = tmp_path / "sibling.jsonl"
        out = tmp_path / "ident"
        for cell in ("off", "on"):
            for key in D.identity_keys():
                accept(out, D.Job(*key, cell))
        finalize_real(out, "identity", sib)
        cert = D.certification_failures(out, "linux", "h0", MODELS3, D.list_pins(), led)
        snap = readers(out)["snapshot"]
        assert cert, "control: certification against the campaign ledger refuses the sibling-bound run"
        assert snap == "refused", f"one state, every reader: certification refuses the run, the snapshot reads {snap}"


def test_production_analysis_rechecks_coverage_by_default_and_records_it(docs, tmp_path, monkeypatch):
    """Code review r3, fix D point 2. The production analysis (`round32_phase1.py OUT --json R`, no flag) re-runs the
    coverage checks on every accepted game by default and records that setting and the checker's head in the
    result's provenance (`inputs.snapshot.recheck_coverage`, `inputs.snapshot.checker_head`); the second snapshot
    read, just before writing, verifies the file bindings and the disposition without rebuilding coverage."""
    import subprocess
    cov = {k: dict(ALL) for k in labels()}
    calls = []

    def snap_of(out, recheck_coverage=False):
        calls.append(recheck_coverage)
        return snapshot(cov)
    monkeypatch.setattr(C, "accepted_snapshot", snap_of)
    monkeypatch.setattr(P, "sample_labels", lambda: (labels(), "f" * 64))
    monkeypatch.setattr(R, "world_outcomes", lambda: [(24, 1)] * 10 + [(c, 0) for c in range(24) for _ in range(5)])
    monkeypatch.setattr(P, "DOCS", docs[0])
    monkeypatch.setattr(P, "PINS", docs[1])
    monkeypatch.setattr(R, "load_game", lambda line, cdir, label: {"copy": 1, "deal": int(line["row"]["seed"]),
                                                                   "records": {"decisions": [], "offers": []},
                                                                   "states": {}})
    res_f = tmp_path / "result.json"
    assert P.main([str(tmp_path / "prod"), "--json", str(res_f), "--allow-dirty"]) == 0
    res = json.loads(res_f.read_text())
    head = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    assert calls[:1] == [True], "fix D point 2: the production analysis does not re-run coverage by default"
    assert calls[1:] == [False], "fix D point 2: the second snapshot read rebuilds coverage"
    prov = res["inputs"]["snapshot"]
    assert prov.get("recheck_coverage") is True and prov.get("checker_head") == head, \
        "fix D point 2: the result does not record the coverage recheck setting and the checker head"
