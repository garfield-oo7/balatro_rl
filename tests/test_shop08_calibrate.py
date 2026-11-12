"""shop08 AM1 calibration (scripts/shop08_calibrate.py): the frozen solver and per-state gap as pure numpy, the stop
conditions, and the ordered records hash shared with scripts/shop08_acceptance.py. No model files or jackdaw needed."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import shop08_acceptance as sa  # noqa: E402
import shop08_calibrate as sc  # noqa: E402


def test_frozen_constants():
    assert (sc.TARGET, sc.TOL, sc.LO0, sc.HI0, sc.MAX_EXPANSIONS, sc.ITERATIONS) == (0.02, 1e-5, -1.0, 0.0, 20, 60)
    assert sc.EXPECTED_STATES == {1: 701, 2: 706, 3: 709}
    assert sa.CALIB_TARGET == sc.TARGET and sa.CALIB_TOL == sc.TOL


def test_logsumexp_and_sigmoid():
    z = np.array([1000.0, 999.0, -5.0])
    assert sc.logsumexp(z) == pytest.approx(1000.0 + np.log1p(np.exp(-1.0) + np.exp(-1005.0)), abs=1e-12)
    x = np.array([-800.0, -1.0, 0.0, 2.5, 800.0])
    s = sc.sigmoid(x)
    assert np.all(np.isfinite(s)) and s[2] == 0.5 and s[0] >= 0 and s[-1] == 1.0
    assert s[1] == pytest.approx(1 / (1 + np.e)) and s[3] == pytest.approx(1 / (1 + np.exp(-2.5)))


def test_state_gap_matches_softmax():
    """sigmoid(b + d) is the softmax mass on S after adding b to the S logits."""
    rng = np.random.default_rng(0)
    raw = rng.normal(size=40) * 3
    mask = rng.random(40) < 0.7
    rep = np.zeros(40, dtype=bool)
    rep[np.flatnonzero(mask)[:3]] = True
    d, margin = sc.state_gap(raw, mask, rep)
    for b in (0.0, -2.0, -7.3):
        z = raw.copy()
        z[rep] += b
        assert sa.softmax_masked(z, mask)[rep].sum() == pytest.approx(float(sc.sigmoid(np.array([b + d]))[0]), abs=1e-12)
    assert margin == pytest.approx(raw[rep].max() - raw[mask & ~rep].max())


@pytest.mark.parametrize("case", ["empty_S", "empty_N", "swap_outside_mask", "nonfinite"])
def test_state_gap_stops(case):
    raw = np.zeros(6)
    mask = np.array([1, 1, 1, 0, 0, 0], dtype=bool)
    rep = np.array([1, 0, 0, 0, 0, 0], dtype=bool)
    if case == "empty_S":
        rep[:] = False
    elif case == "empty_N":
        rep = mask.copy()
    elif case == "swap_outside_mask":
        rep[4] = True
    else:
        raw[1] = np.nan
    with pytest.raises(sc.CalibrationStop):
        sc.state_gap(raw, mask, rep)


@pytest.mark.parametrize("scale", [0.5, 3.0, 12.0])
def test_solve_hits_target(scale):
    d = np.random.default_rng(1).normal(loc=scale, scale=2.0, size=700)
    b, tr = sc.solve(d)
    assert b < 0 and tr["iterations"] == 60
    assert abs(sc.mean_mass(b, d) - 0.02) < 1e-12
    assert abs(sc.mean_mass(float(np.float32(b)), d) - 0.02) < 1e-6        # float32 rounding stays far inside 1e-5
    assert tr["lo_after_expansion"] == -(2.0 ** tr["expansions"])
    assert sc.mean_mass(tr["lo_after_expansion"], d) < 0.02 <= sc.mean_mass(tr["lo_after_expansion"] / 2 if tr["expansions"] else 0.0, d)


def test_solve_expansion_count_is_the_rule():
    d = np.full(10, 20.0)                     # root at b = logit(0.02) - 20 = -23.89: lo goes -1 .. -32, five doublings
    b, tr = sc.solve(d)
    assert tr["expansions"] == 5 and tr["lo_after_expansion"] == -32.0
    assert b == pytest.approx(np.log(0.02 / 0.98) - 20.0, abs=1e-12)


def test_solve_is_deterministic():
    d = np.random.default_rng(2).normal(loc=4, scale=3, size=701)
    assert sc.solve(d)[0] == sc.solve(d.copy())[0]


@pytest.mark.parametrize("case", ["below_target_at_0", "no_bracket", "nonfinite", "empty"])
def test_solve_stops(case):
    d = {"below_target_at_0": np.full(5, -10.0), "no_bracket": np.full(5, 1e8), "nonfinite": np.array([1.0, np.inf]),
         "empty": np.array([])}[case]
    with pytest.raises(sc.CalibrationStop):
        sc.solve(d)


def test_records_hash_order_and_content():
    m = np.zeros(640, dtype=bool)
    m[[3, 7]] = True
    r1 = [(797500, 10, "123", m), (797500, 11, "456", m)]
    h = sa.records_sha256(1, r1)
    assert h == sa.records_sha256(1, [tuple(x) for x in r1])
    assert h != sa.records_sha256(2, r1)                          # the copy is part of the record
    assert h != sa.records_sha256(1, r1[::-1])                    # order matters
    m2 = m.copy()
    m2[8] = True
    assert h != sa.records_sha256(1, [r1[0], (797500, 11, "456", m2)])   # the mask bytes matter
