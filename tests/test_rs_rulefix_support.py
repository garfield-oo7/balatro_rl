"""Support for the Stage 2 step 9 rule-fix reproducers (py-rust023, jackdaw 0.2.3). No tests here.

Records: `notes/decisions/rust_port/stage2/build/rulefix_py.py` (42404f6 side, seeds 759001-759999), in JRU_S9DATA
(default /tmp/jru/stage2_910/rf/rulefix.jsonl.gz). Each holds `pre` (the 42404f6 state converted by the Stage 2
converter with the run history), `actions` (engine tape) and, after each action, 42404f6's own values (`py`) and its
converted state (`after`). A reproducer loads `pre` on Rust, plays the same actions natively, shows the difference
against 42404f6, and then plays them on a Rust board with the candidate's effect switched off, which must give
42404f6's values. Notes and the admission table: `stage2/build/notes_9_10.md`."""
from __future__ import annotations

import copy
import dataclasses
import gzip
import json
import os
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_rs_support as S  # noqa: E402
import canon  # noqa: E402
import jackdaw.engine.actions as A  # noqa: E402
from jackdaw.core import Game  # noqa: E402

RF = os.environ.get("JRU_S9DATA", "/tmp/jru/stage2_910/rf/rulefix.jsonl.gz")
SEEDS = range(759001, 760000)
HINT = ("make it with notes/decisions/rust_port/stage2/build/rulefix_py.py (py-42404f6; notes_9_10.md, Commands) and "
        "point JRU_S9DATA at it")
_cache: dict = {}


def records() -> dict[str, dict]:
    if not os.path.exists(RF):
        pytest.skip(f"{RF} missing: {HINT}")
    if RF not in _cache:
        with gzip.open(RF, "rt") as f:
            _cache[RF] = {r["id"]: r for r in map(json.loads, f)}
    return _cache[RF]


def rec(fid: str) -> dict:
    return copy.deepcopy(records()[fid])


def plain(snap: dict) -> dict:
    """A record's snapshot as the dict Game.from_dict takes (canon's non-finite float form undone)."""
    return canon.from_json_compatible(copy.deepcopy(snap))


def act(t: list):
    cls = getattr(A, t[0])
    names = [f.name for f in dataclasses.fields(cls)]
    return cls(**{n: (tuple(v) if isinstance(v, list) else v) for n, v in zip(names, t[1:])})


def run(d: dict, tapes: list) -> list[dict]:
    """Load `d` on Rust, play `tapes` natively; the state dict after each action."""
    g = Game.from_dict(d)
    out = []
    for t in tapes:
        g.step(act(t))
        out.append(g.to_dict())
    return out


def score(d: dict) -> tuple:
    s = d["sim"]["last_score"] or {}
    return (float(s.get("total", 0)), float(s.get("chips", 0)), float(s.get("mult", 0)), float(s.get("dollars", 0)))


def py_score(py: dict) -> tuple:
    s = py["score"]
    return (float(s["total"]), float(s["chips"]), float(s["mult"]), float(s["dollars_earned"]))


def diff_paths(rs_dict: dict, py_snap: dict) -> list[str]:
    """Paths where Rust's state and 42404f6's converted state differ (sort ids by rank, list positions kept)."""
    return [ln.partition(": ")[0] for ln in canon.diff(S.norm_ids(rs_dict), S.norm_ids(py_snap), limit=10000)]


def matching(paths: list[str], patterns: list[str]) -> tuple[list[str], list[str]]:
    """(paths matched by some pattern, the rest)."""
    hit = [p for p in paths if any(re.fullmatch(x, p) for x in patterns)]
    return hit, [p for p in paths if p not in hit]


def seeds_of(r: dict) -> set[int]:
    out = {int(r["seed"])}
    for s in [r["pre"], *r["after"], r.get("pre_off_B")]:
        if s:
            out |= {int(s["rng"]["seed"]), int(s["run"]["seed"])}
    for x in r.get("seeds_tried", []):
        out.add(int(x[0]))
    return out
