"""reevaluate.py with sampled rows (run09 readout 2, run10 readout 6; campaign log 24 Oct): a sampled row and the greedy
row of the same agent live side by side in data/jackdaw_<commit>/, an --agents run replaces only the (agent, mode) rows
it played, --agents without --modes keeps its old meaning (greedy and n/a rows only), and a sampled row is reproducible
(torch seeded per row). The reproducibility test needs run07_s1 (git-ignored under runs/) and skips without it."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import reevaluate as rv  # noqa: E402

RUN07 = ROOT / "runs" / "run07_s1" / "final.zip"


def test_sampled_rows_are_registered_for_run07_run09m_and_run10():
    sampled = {a for a, _, mode, _ in rv.ROWS if mode == "sampled"}
    assert {"run07_s1", "run07_s2", "run07_s3"} <= sampled
    assert {f"run09m_s{k}" for k in range(1, 6)} <= sampled
    assert {f"run10_s{k}" for k in (1, 3, 4, 5, 6)} <= sampled
    flags = {(a, m): f for a, _, m, f in rv.ROWS}
    assert flags[("run10_s1", "sampled")] == flags[("run10_s1", "greedy")]     # same env as its greedy row


def test_agents_without_modes_selects_only_greedy_rows():
    picked = rv.select_rows(["run10_s1", "run10_s1@2M"], None)
    assert {(r[0], r[2]) for r in picked} == {("run10_s1", "greedy"), ("run10_s1@2M", "greedy")}
    picked = rv.select_rows(["run10_s1"], ["sampled"])
    assert {(r[0], r[2]) for r in picked} == {("run10_s1", "sampled")}
    assert {(r[0], r[2]) for r in rv.select_rows(["run01"], None)} == {("run01", "greedy")}   # run01's sampled row needs --modes
    assert len(rv.select_rows(None, None)) == len(rv.ROWS)                      # a full re-evaluation plays every row


def test_merge_replaces_only_the_rows_played():
    old_summary = [{"agent": "run10_s1", "mode": "greedy", "x": "1"}, {"agent": "run10_s3", "mode": "greedy", "x": "2"}]
    new_summary = [{"agent": "run10_s1", "mode": "sampled", "x": "3"}]
    kept = rv.merge_rows("eval_summary.csv", old_summary, new_summary)
    assert {(r["agent"], r["mode"]) for r in kept} == {("run10_s1", "greedy"), ("run10_s3", "greedy"), ("run10_s1", "sampled")}
    old_hist = [{"agent": "run10_s1 greedy", "blinds_beaten": 3, "seeds": 9}, {"agent": "random", "blinds_beaten": 0, "seeds": 300}]
    new_hist = [{"agent": "run10_s1 sampled", "blinds_beaten": 3, "seeds": 7}]
    kept = rv.merge_rows("eval_histogram.csv", old_hist, new_hist)
    assert {r["agent"] for r in kept} == {"run10_s1 greedy", "random", "run10_s1 sampled"}
    redo = rv.merge_rows("eval_summary.csv", old_summary, [{"agent": "run10_s1", "mode": "greedy", "x": "9"}])
    assert [r["x"] for r in redo if r["agent"] == "run10_s1"] == ["9"]


@pytest.mark.skipif(not RUN07.exists(), reason="run07_s1 model not present (runs/ is git-ignored)")
def test_a_sampled_row_is_reproducible():
    row = next(r for r in rv.ROWS if r[0] == "run07_s1" and r[2] == "sampled")
    a = rv.evaluate_row(row, 3, 100_000)[2]["blinds"]
    b = rv.evaluate_row(row, 3, 100_000)[2]["blinds"]
    assert a == b
