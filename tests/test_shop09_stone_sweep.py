"""shop09 Stone preview sweep (plan `notes/decisions/shop09_plan.md` section 2, "Preview fail-closed"): the runtime
regression evidence for the static Stone audit, run by `notes/decisions/rust_port/shop09/build/stone_sweep.py`.

By default a fast representative subset runs in-process: the two suppression-set members (the positive control),
DNA and Sixth Sense (first-hand jokers), Raised Fist (the one raw base reader, audit C3), Blueprint, Pareidolia and the
plain Joker, on every variant (a1, a, b, b_many, c, d) with every B base. Set SHOP09_STONE_SWEEP_FULL=1 to sweep every
joker the engine knows (150 on jackdaw 0.2.3; about 7 minutes on 6 workers, SHOP09_STONE_SWEEP_WORKERS, default 6).
The native tests need the balatro_native module in the same venv (Mac: ~/jru/shop09_work/clean3/venv).
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

pytest.importorskip("jackdaw._core")

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "notes/decisions/rust_port/shop09/build/stone_sweep.py"
SUBSET = ["j_vampire", "j_midas_mask", "j_dna", "j_sixth_sense", "j_raised_fist", "j_blueprint", "j_pareidolia",
          "j_joker"]
FULL = os.environ.get("SHOP09_STONE_SWEEP_FULL") == "1"
WORKERS = int(os.environ.get("SHOP09_STONE_SWEEP_WORKERS", "6")) if FULL else 1
#: pairs the full sweep cannot exercise, with the reason (stone_sweep_report.md); every other pair must be exercised
KNOWN_UNEXERCISED = {("j_turtle_bean", "b"): "13-card hand on deal 909851: the action table (218 of its PlayHand and "
                                             "Discard subsets) holds no candidate play or keep-set discard, so both "
                                             "menus are empty; Turtle Bean's discard draws run in b_many"}


sys.path.insert(0, str(SCRIPT.parent))      # importable by name, so spawned workers (the full run) can unpickle jobs
import stone_sweep as W  # noqa: E402


@pytest.fixture(scope="module")
def py_sweep():
    return W.sweep("py", None if FULL else SUBSET, list(W.VARIANTS), WORKERS)


def test_joker_list_matches_the_vendored_engine():
    keys, _src = W.wheel_jokers()
    assert len(keys) == 150 and "j_vampire" in keys and "j_midas_mask" in keys
    vend = W.vendored_jokers()
    if vend:
        assert keys == vend


def test_real_run_identical(py_sweep):
    s = py_sweep["summary"]
    assert not s["skips"], s["skips"]
    assert not s["real_not_identical"], s["real_not_identical"]


def test_every_pair_exercised(py_sweep):
    """Each pair ran in hand play on the intended board with the intended Stones, scores on (probe scores for the set
    members) and, for b and b_many, the discard trials running; otherwise its identity would be vacuous."""
    s = py_sweep["summary"]
    missed = {(j, v) for j, vs in s["not_exercised"].items() for v in vs}
    assert missed <= set(KNOWN_UNEXERCISED), s["not_exercised"]


def test_probe_sensitive_set_within_vampire_midas(py_sweep):
    s = py_sweep["summary"]
    assert s["subset_of_vampire_midas"], f"FINDING: the probe differs for {s['probe_outside_set']}: {s['probe_sensitive']}"
    assert not s["variant_b_non_discard_keys"], s["variant_b_non_discard_keys"]


def test_positive_control(py_sweep):
    """The probe detects the known leaks: Vampire with a Stone in hand and through the discard draws, Midas Mask with
    Pareidolia."""
    sens = py_sweep["summary"]["probe_sensitive"]
    assert {"a", "b", "b_many"} <= set(sens.get("j_vampire", {})), sens
    assert "c" in sens.get("j_midas_mask", {}), sens


def test_native_route():
    pytest.importorskip("balatro_native")
    res = W.sweep("nat", None if FULL else SUBSET, ["a"], WORKERS)
    s = res["summary"]
    assert not s["skips"], s["skips"]
    assert not s["board_wrong"], s["board_wrong"]
    assert not s["not_exercised"], s["not_exercised"]
    assert not s["real_not_identical"], s["real_not_identical"]
    assert not s["py_nat_differ"], s["py_nat_differ"]


@pytest.mark.parametrize("kind,variant,joker", [
    ("py", "a1", "j_joker"),
    ("py", "b", "j_vampire"),
    ("py", "b", "j_turtle_bean"),
    ("py", "b_many", "j_juggler"),
    ("nat", "a", "j_vampire"),
    ("nat", "a", "j_joker"),
])
def test_snapshot_matches_replay(monkeypatch, kind, variant, joker):
    if kind == "nat":
        pytest.importorskip("balatro_native")
    import shop09_support as S

    monkeypatch.setattr(W, "BASES", W.BASES[::4])
    route = W._route(kind)
    deal = 909851 if variant == "b" else 909850
    diff = S.diff
    members = []

    def capture(a, b):
        members.append(b)
        return diff(a, b)

    monkeypatch.setattr(S, "diff", capture)
    run = W.run_probe if joker == "j_vampire" and kind == "py" else W.run_variant
    reference = run(route, variant, joker, deal, fresh_prefix=True)
    expected = members.copy()
    members.clear()
    actual = run(route, variant, joker, deal)
    assert not diff(reference.pop("a"), actual.pop("a"))
    assert actual == reference
    assert len(members) == actual["bases_compared"] > 0
    for before, after in zip(expected, members, strict=True):
        assert not diff(before, after)


@pytest.mark.parametrize("kind,probe", [("py", False), ("py", True), ("nat", False)])
def test_snapshot_reports_corrupt_member(monkeypatch, kind, probe):
    if kind == "nat":
        pytest.importorskip("balatro_native")
    import shop09_support as S

    monkeypatch.setattr(W, "BASES", W.BASES[:3])
    diff = S.diff

    def corrupt(a, b):
        b["obs"]["global"].view("uint8").flat[0] ^= 1
        b["mask"][0] = not b["mask"][0]
        b["table"][0][0] += 1
        return diff(a, b)

    monkeypatch.setattr(S, "diff", corrupt)
    run = W.run_probe if probe else W.run_variant
    route = W._route(kind)
    reference = run(route, "a", "j_joker", 909850, fresh_prefix=True)
    actual = run(route, "a", "j_joker", 909850)
    assert actual["per_base"] == reference["per_base"]
    assert len(actual["per_base"]) == actual["bases_compared"] >= 2
    assert all(set(d) == {"global", "mask", "table"} for d in actual["per_base"].values())
