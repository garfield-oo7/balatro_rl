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
