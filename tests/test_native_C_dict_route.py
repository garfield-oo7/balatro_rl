"""Piece C (native obs): Python's dict route on every fixture state with bounds.

The fx1 fixtures were recorded on the score-API wheel (`python:api`): only face-down hands took the dict route there.
This test runs `honest_view.score_bounds` with the route forced to "dict" (`rust_score.set_route`) on the game
imported from each record's `fx.snap`, and reports (1) whether the dict route raises `BoundsRouteError` on any
fixture state, (2) whether its bounds equal the recorded ones. The native port (piece C) uses `roll_bound` boards
on both routes; this is the Python side of that question. Needs the fixtures: skipped unless `NOBS_FX_DIR` is set.

Run (Mac, through the queue): NOBS_FX_DIR=~/jru/native_obs/data/fx1 q.sh C <venv>/bin/python -m pytest -q -s
tests/test_native_C_dict_route.py
"""
from __future__ import annotations

import gzip
import json
import os
import sys
from collections import Counter
from pathlib import Path

import pytest

FX = os.environ.get("NOBS_FX_DIR")
pytestmark = pytest.mark.skipif(not FX, reason="NOBS_FX_DIR not set (fixture files)")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))


def test_dict_route_on_fixture_states():
    from jackdaw import _core
    from jackdaw.core import Game

    import honest_view
    import rust_score as rs

    rs.set_rng_mode("copy")
    prev = rs.set_route("dict")
    routes: Counter = Counter()
    _init_dict = rs.Scorer._init_dict

    def counted(self, g, hand):              # proof that the dict route ran (not the API route)
        routes["dict"] += 1
        return _init_dict(self, g, hand)
    rs.Scorer._init_dict = counted
    counts: Counter = Counter()
    diffs, errors = [], []
    try:
        for f in sorted(Path(FX).glob("*.jsonl.gz")):
            for line in gzip.open(f, "rt"):
                r = json.loads(line)
                fx = r.get("fx")
                if not fx or fx.get("bounds") is None or "snap" not in fx:
                    continue
                g = Game(_core.Game.from_snapshot(fx["snap"]))
                counts["records"] += 1
                if (r.get("flags") or {}).get("facedown"):
                    counts["facedown"] += 1
                try:
                    b = honest_view.score_bounds(g, "selecting_hand")
                except rs.BoundsRouteError as e:
                    errors.append(f"{f.name} k={r['k']} t={r['t']}: {e}")
                    continue
                got = [b[0], [[list(c), lo, hi, t] for c, lo, hi, t in b[1]]]
                if got != fx["bounds"]:
                    diffs.append(f"{f.name} k={r['k']} t={r['t']}: recorded {fx['bounds']} dict {got}")
                else:
                    counts["equal"] += 1
    finally:
        rs.set_route(prev)
        rs.Scorer._init_dict = _init_dict
    print(f"\ndict route on fixture states: {dict(counts)}; BoundsRouteError {len(errors)}; differences {len(diffs)}; "
          f"dict-route Scorers built {routes['dict']}")
    for x in errors[:20] + diffs[:20]:
        print("  ", x)
    assert counts["records"] > 0
    assert routes["dict"] > 0
    assert not errors, f"{len(errors)} BoundsRouteError"
    assert not diffs, f"{len(diffs)} differences"
