"""scripts/shop06_check.py gates on hand-built jobs (no engine): a consistent game passes; each broken invariant fails."""
from __future__ import annotations

import copy
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import shop06_check as chk  # noqa: E402

SEEDS = range(796801, 796803)


def blind(no, ante, slot, outcome, entry, end):
    return {"seed": 0, "blind_no": no, "ante": ante, "slot": slot, "blind_index": 3 * (ante - 1) + chk.SLOTS[slot],
            "boss": slot == "Boss", "outcome": outcome, "entry_step": entry, "end_step": end}


def job():
    g1 = [blind(1, 1, "Small", "beaten", 2, 6), blind(2, 1, "Big", "lost", 9, 14)]
    g2 = [blind(1, 1, "Small", "beaten", 2, 5)]                                        # then truncated in the shop
    for b in g1:
        b["seed"] = SEEDS[0]
    for b in g2:
        b["seed"] = SEEDS[1]
    return {"agent": "a", "arm": "A",
            "rows": [{"seed": SEEDS[0], "blinds": 1, "won": 0, "dead_end": 0, "jokers_at_end": "j_joker"},
                     {"seed": SEEDS[1], "blinds": 1, "won": 0, "dead_end": 0, "jokers_at_end": ""}],
            "blinds": g1 + g2,
            "hands": [{"seed": SEEDS[0], "blind_no": 2, "step": 12}],
            "game_end": [{"seed": SEEDS[0], "outcome": "lost", "steps": 14, "blind_open": 1, "keys": "j_joker"},
                         {"seed": SEEDS[1], "outcome": "truncated", "steps": 30, "blind_open": 0, "keys": ""}]}


def test_a_consistent_job_passes():
    assert chk.gates(job(), SEEDS) == []


@pytest.mark.parametrize("edit,msg", [
    (lambda j: j["game_end"][0].update(keys="j_egg"), "keys"),
    (lambda j: j["blinds"][1].update(outcome="beaten"), "beaten rows"),
    (lambda j: j["blinds"][0].update(outcome="lost"), "before the last"),
    (lambda j: j["blinds"][1].update(end_step=13), "lost game"),
    (lambda j: j["blinds"][0].update(boss=True), "identity"),
    (lambda j: j["hands"][0].update(step=20), "outside"),
    (lambda j: j["game_end"][1].update(blind_open=1), "blind_open"),
    (lambda j: j["rows"].pop(), "deals"),
    (lambda j: j["game_end"].pop(), "game_end rows"),
])
def test_each_broken_invariant_fails(edit, msg):
    j = copy.deepcopy(job())
    edit(j)
    assert any(msg in b for b in chk.gates(j, SEEDS)), chk.gates(j, SEEDS)


def _af_folder(base, agent, changed_games, n=300, offset=100_000):
    import csv as _csv
    d = base / f"{agent}+shopAF"
    d.mkdir(parents=True)
    import fading_ban_rule as fbr
    cols = ["seed"] + [f"af_{k}" for k in fbr.Tracker.COLUMNS]
    with open(d / "runs.csv", "w", newline="") as f:
        w = _csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for i in range(n):
            w.writerow({"seed": offset + i, **{c: 0 for c in cols[1:]}, "af_changed": int(i < changed_games)})


@pytest.mark.parametrize("counts,code", [((30, 31, 90), 0), ((29, 31, 90), 1)])
def test_exposure_gate_at_30_games_per_copy(tmp_path, counts, code):
    import argparse
    for k, c in zip((1, 2, 3), counts):
        _af_folder(tmp_path, f"shop04c_s{k}", c)
    a = argparse.Namespace(baseline=str(tmp_path), agents=[f"shop04c_s{k}" for k in (1, 2, 3)], seeds=300, seed_offset=100_000)
    assert chk.cmd_exposure(a) == code


def test_exposure_refuses_an_incomplete_copy(tmp_path):
    import argparse
    _af_folder(tmp_path, "shop04c_s1", 50, n=299)
    a = argparse.Namespace(baseline=str(tmp_path), agents=["shop04c_s1"], seeds=300, seed_offset=100_000)
    assert chk.cmd_exposure(a) == 2
