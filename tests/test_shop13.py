"""shop13 late-game starts (scripts/late_starts.py, trainer flags). Mac only (needs balatro_native)."""
import json
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
bn = pytest.importorskip("balatro_native")
import late_starts as ls  # noqa: E402


def test_draw_deterministic_and_rate():
    a = [ls.late_draw(3, 2, n, 0.5) for n in range(4000)]
    assert a == [ls.late_draw(3, 2, n, 0.5) for n in range(4000)]
    assert 0.46 < sum(a) / len(a) < 0.54
    assert not any(ls.late_draw(3, 2, n, 0.0) for n in range(100))
    assert a != [ls.late_draw(4, 2, n, 0.5) for n in range(4000)]


def test_deals_disjoint_from_panel_and_labels():
    for k in (1, 2, 3):
        lo, hi = ls.deal_of(k, 0), ls.deal_of(k, ls.DEAL_STRIDE - 1)
        assert lo > 400_000 and hi < 14_000_000
    with pytest.raises(ValueError):
        ls.deal_of(1, ls.DEAL_STRIDE)


def _first_legal(venv, i):
    return int(np.flatnonzero(venv.mask_of(i))[0])


def _digest(o):
    return ls._digest(o)


def test_restore_is_exact_without_a_model():
    """Env A plays first-legal actions; env 1 of another vector (dirtied by another deal) replays the prefix with
    `restore` and must match A's hash and observation at the cut and for every later step."""
    va = ls.make_vec(1)
    va._vec.reset_one(0, 13_999_001)
    n = 0
    while True:                                  # the game length under first-legal play, then cut at half
        _o, _r, term, trunc, _ = va.step_one_arrays(0, _first_legal(va, 0))
        n += 1
        if term or trunc:
            break
    assert n >= 6
    va._vec.reset_one(0, 13_999_001)
    acts = []
    for _ in range(n // 2):
        a = _first_legal(va, 0)
        o, r, term, trunc, _ = va.step_one_arrays(0, a)
        acts.append(a)
    h, d = va._vec.state_hash(0), _digest(o)
    later = []
    while True:
        a = _first_legal(va, 0)
        o, r, term, trunc, _ = va.step_one_arrays(0, a)
        later.append((a, va._vec.state_hash(0), _digest(o), r, term, trunc))
        if term or trunc:
            break
    vb = ls.make_vec(2)
    vb._vec.reset_one(1, 13_999_002)
    for _ in range(7):
        vb.step_one_arrays(1, _first_legal(vb, 1))
    ob, _ = ls.restore(vb, 1, {"deal": 13_999_001, "actions": acts, "hash": h})
    assert _digest(ob) == d
    for a, hh, dd, r, term, trunc in later:
        o2, r2, t2, u2, _ = vb.step_one_arrays(1, a)
        assert (vb._vec.state_hash(1), _digest(o2), r2, t2, u2) == (hh, dd, r, term, trunc)
    with pytest.raises(RuntimeError, match="not an exact replay"):
        ls.restore(vb, 1, {"deal": 13_999_001, "actions": acts, "hash": "0" * len(h)})


def test_exposure_sums_process_segments(tmp_path):
    p = tmp_path / "late.jsonl"
    rows = [{"event": "totals", "total_steps": 100, "late_steps": 30}, {"event": "totals", "total_steps": 200, "late_steps": 70},
            {"event": "totals", "total_steps": 50, "late_steps": 10}]     # a recovery: a new process
    p.write_text("".join(json.dumps(r) + "\n" for r in rows))
    e = ls.exposure([str(p)])
    assert (e["total_steps"], e["late_steps"]) == (250, 80)


def test_trainer_flags():
    import train_ppo_baseline as t
    p = t.build_parser()
    base = ["--run-name", "x", "--native", "--discard-menu", "--shop-actions", "--actions", "640", "--init-from", "a.zip"]
    a = p.parse_args(base)
    t.check_args(p, a)
    assert not hasattr(a, "late_starts") and not hasattr(a, "late_frac")       # flag-absent path unchanged
    with pytest.raises(SystemExit):
        t.check_args(p, p.parse_args(base + ["--late-starts", "b"]))           # needs obs v2
    a = p.parse_args(base + ["--obs-version", "v2", "--late-starts", "b", "--late-frac", "0.5"])
    t.check_args(p, a)
    assert ls.env_flags_of(a) == ls.ENV_FLAGS
    with pytest.raises(SystemExit):
        t.check_args(p, p.parse_args(base + ["--obs-version", "v2", "--late-frac", "0.5"]))
