"""W2 (Sol build review r1, finding 6): the native observation's integer arithmetic is Python's, unbounded.

Every check runs the Python function and the native port on the same inputs in one interpreter, and compares
results bit for bit, or the exception type and message:

1. `int(x)`, `a / b`, `float(a)` on edge and random values (`_native._w2_int`, `_w2_truediv`, `_w2_to_float`).
2. Whole-stack-free consumers on fixture game states with constructed huge values (no env, no trajectory):
   `honest_view.compute_honest_features` / `compute_honest_menus` (`min(3.0, s / need)`, `best >= need`),
   `discard_menu.compute_discard_menu` with `best_low` answered from a fixed list of huge scores (the hit rate,
   the ratio, and the crc32 seed whose repr carries `need`, `hands_left`, `discards_left`),
   `HandSummaryWrapper._record_check` (`info["score/last"]` with Python ints of any size; nan/inf totals raise),
   `ObsCompat._rebuild` (`hands_left / 10.0`, `math.log1p(base)`, `(bc - chips) / (base * hands_left)` with huge
   ints, `OverflowError` where Python raises it).

Needs the fixture files (`NOBS_FX_DIR`); fails, not skips, without them when `NOBS_REQUIRE=1`.
Run (Mac, through the queue): NOBS_FX_DIR=~/jru/native_obs/data/fx1 q.sh W2 <venv>/bin/python -m pytest -q
tests/test_native_W2.py
"""
from __future__ import annotations

import gzip
import json
import math
import os
import random
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from balatro_native import _native  # noqa: E402

FX = os.environ.get("NOBS_FX_DIR")
MAXF = sys.float_info.max
needs_fx = pytest.mark.skipif(not FX and os.environ.get("NOBS_REQUIRE") != "1", reason="NOBS_FX_DIR not set")


def outcome(f):
    try:
        return ("ok", f())
    except (ValueError, OverflowError, ZeroDivisionError) as e:
        return ("err", type(e).__name__, str(e))


def same(a, b) -> bool:
    """Equal results (floats bit for bit, ints by value and type) or the same exception."""
    if a[0] != b[0]:
        return False
    if a[0] == "err":
        return a[1:] == b[1:]
    x, y = a[1], b[1]
    if isinstance(x, float) or isinstance(y, float):
        return type(x) is type(y) and np.float64(x).view(np.uint64) == np.float64(y).view(np.uint64)
    return type(x) is type(y) and x == y


def bits(a) -> np.ndarray:
    return np.asarray(a, dtype=np.float32).view(np.uint32)


# ---------------------------------------------------------------- 1. numbers

def test_numbers_match_python():
    rnd = random.Random(785011)
    floats = [0.0, -0.0, 0.5, -2.7, 5e-324, MAXF, -MAXF, 1.7e308, 1e300, math.nan, math.inf, -math.inf,
              2.0 ** 53, 2.0 ** 63, 2.0 ** 127, -(2.0 ** 127), 2.0 ** 128]
    floats += [rnd.uniform(-1, 1) * 10.0 ** rnd.uniform(0, 308) for _ in range(300)]
    n = 0
    for x in floats:
        assert same(outcome(lambda x=x: int(x)), outcome(lambda x=x: _native._w2_int(x))), x
        n += 1
    ints = [0, 1, -1, 2 ** 53 + 1, 2 ** 63, 2 ** 127, -(2 ** 127), 2 ** 127 + 1, 2 ** 1024 - 2 ** 970,
            2 ** 1024 - 2 ** 970 - 1, 2 ** 1074, 2 ** 1075, 2 ** 1100, int(MAXF), int(1.7e308), 3, 7, 450]
    ints += [rnd.getrandbits(rnd.randint(1, 1100)) * rnd.choice((1, -1)) for _ in range(150)]
    for a in ints:
        assert same(outcome(lambda a=a: float(a)), outcome(lambda a=a: _native._w2_to_float(a))), a
        for b in rnd.sample(ints, 25) + [0, 1, 2 ** 1075]:
            assert same(outcome(lambda a=a, b=b: a / b), outcome(lambda a=a, b=b: _native._w2_truediv(a, b))), (a, b)
            n += 1
    # the exception classes the native env raises are Python's own
    with pytest.raises(ValueError, match="cannot convert float NaN to integer"):
        _native._w2_int(math.nan)
    with pytest.raises(OverflowError, match="cannot convert float infinity to integer"):
        _native._w2_int(-math.inf)
    with pytest.raises(ZeroDivisionError, match="division by zero"):
        _native._w2_truediv(5, 0)
    with pytest.raises(OverflowError, match="integer division result too large for a float"):
        _native._w2_truediv(2 ** 1024 - 2 ** 970, 1)
    with pytest.raises(OverflowError, match="int too large to convert to float"):
        _native._w2_to_float(2 ** 1024)
    print(f"\nnumbers: {n} cases equal to Python")


# ---------------------------------------------------------------- fixture states

def records(pred, limit: int, files=("run07_ckpt", "run10_ckpt", "run07_rand_chain", "run10_rand_chain")):
    if not FX:
        pytest.fail("NOBS_FX_DIR not set")
    out = []
    for name in files:
        for line in gzip.open(Path(FX) / f"{name}.jsonl.gz", "rt"):
            r = json.loads(line)
            fx = r.get("fx")
            if fx and "snap" in fx and pred(r, fx):
                out.append((name, r))
                if len([o for o in out if o[0] == name]) >= limit:
                    break
    assert out, "no fixture record matched"
    return out


def game_of(snap: str):
    from jackdaw import _core
    from jackdaw.core import Game
    return Game(_core.Game.from_snapshot(snap))


def table_objs(table):
    return [SimpleNamespace(action_type=t, card_target=None if c is None else list(c)) for t, _, c in table]


HUGE = [int(1.5e300), int(MAXF), int(1.7e308), 2 ** 127 + 1, 2 ** 127 - 1, 2 ** 64, 2 ** 53 + 1, int(1e200)]


@needs_fx
def test_honest_features_and_menus_with_huge_scores():
    import honest_view
    from hand_features import live_hand

    rnd = random.Random(785012)
    recs = records(lambda r, fx: fx.get("bounds") and fx["bounds"][1], 15)
    n = n_err = 0
    for name, r in recs:
        fx = r["fx"]
        g = game_of(fx["snap"])
        need0, entries0 = fx["bounds"]
        size = max(len(fx["table"]), 500)
        for need in [need0, 1, *HUGE]:
            pool = [0, 1, need - 1, need, need + 1, 3 * need, 3 * need + 1, *HUGE, *(rnd.choice(HUGE) // rnd.randint(1, 10 ** 6) for _ in range(4))]
            entries = []
            for combo, _, _, t in entries0:
                lo = rnd.choice(pool)
                hi = lo + rnd.choice([0, 1, need, *HUGE])
                entries.append((tuple(combo), lo, hi if rnd.random() < 0.1 else min(hi, int(MAXF)), t))
            bounds = (need, entries)
            # a high above int(MAXF) (not reachable from a float total) makes Python raise: compared too
            want = outcome(lambda: (honest_view.compute_honest_features(g, "selecting_hand", bounds),
                                    *honest_view.compute_honest_menus(table_objs(fx["table"]), bounds,
                                                                      list(live_hand(g)), size)))
            got = outcome(lambda: _native._w2_honest(
                fx["snap"], need, [(list(c), lo, hi, t) for c, lo, hi, t in entries],
                [(t, None if c is None else list(c)) for t, _, c in fx["table"]], size))
            assert want[0] == got[0], (name, r["k"], r["t"], need, want[:3], got[:3])
            if want[0] == "err":
                assert want[1:] == got[1:]
                n_err += 1
            else:
                for o, w in zip(got[1], want[1]):
                    assert np.array_equal(bits(o), bits(w)), (name, r["k"], r["t"], need)
            n += 1
        # forced: high / need past f64 (need 1, high 2 * int(MAXF)) raises OverflowError in both
        bad = (1, [(tuple(entries0[0][0]), 5, 2 * int(MAXF), entries0[0][3])])
        want = outcome(lambda: honest_view.compute_honest_features(g, "selecting_hand", bad))
        got = outcome(lambda: _native._w2_honest(fx["snap"], 1, [(list(c), lo, hi, t) for c, lo, hi, t in bad[1]],
                                                 [], 1))
        assert want[0] == "err" and want == got, (want, got)
        n_err += 1
    assert n_err < n
    print(f"\nhonest features + menus: {n} constructed bounds on {len(recs)} states, equal ({n_err} raise in both)")


@needs_fx
def test_discard_menu_with_huge_scores(monkeypatch):
    import discard_menu

    rnd = random.Random(785013)
    orig_seed = discard_menu._state_seed
    recs = records(lambda r, fx: fx.get("dseed") is not None, 15, files=("run10_ckpt", "run10_rand_chain"))
    n, drawn = 0, 0
    for name, r in recs:
        fx = r["fx"]
        snap0 = json.loads(fx["snap"])
        need0, entries0 = fx["bounds"]
        for need, hands, discards in [(need0, None, None), (int(1.5e300), None, None), (2 ** 127 + 1, 1e300, None),
                                      (int(MAXF), 1.7e308, 1e300), (2 ** 64, None, 2.0 ** 127)]:
            snap = json.loads(json.dumps(snap0))
            if hands is not None:
                snap["current_round"]["hands_left"] = hands
            if discards is not None:
                snap["current_round"]["discards_left"] = discards
            text = json.dumps(snap)
            g = game_of(text)
            entries = [(tuple(c), need - 1 - rnd.randrange(3), need + rnd.choice([0, 5]), t) for c, _, _, t in entries0]
            scores = [rnd.choice([0, 1, need - 1, need, need + 1, 3 * need, 3 * need + 7, int(MAXF), need // 7])
                      for _ in range(600)]
            it = iter(scores)
            used = []
            monkeypatch.setattr(discard_menu, "best_low", lambda live, hand: (used.append(1), next(it))[1])
            seeds = []
            monkeypatch.setattr(discard_menu, "_state_seed", lambda *a: (seeds.append(orig_seed(*a)), seeds[-1])[1])
            table = [SimpleNamespace(action_type=t, card_target=None if c is None else list(c)) for t, _, c in fx["table"]]
            size = len(fx["table"])
            memo = fx["memo"]
            want = outcome(lambda: discard_menu.compute_discard_menu(g, "selecting_hand", (need, entries), table, size, 6,
                                                                     memo=memo))
            got = outcome(lambda: _native._w2_discard(text, need, [(list(c), lo, hi, t) for c, lo, hi, t in entries],
                                                      [(t, None if c is None else list(c)) for t, _, c in fx["table"]],
                                                      size, 6, memo, scores))
            assert want[0] == got[0], (want, got)
            if want[0] == "err":
                assert want[1:] == got[1:]
                continue
            (p, ratio), (gp, gr, gseed, gused) = want[1], got[1]
            assert np.array_equal(bits(gp), bits(p)) and np.array_equal(bits(gr), bits(ratio)), (name, r["k"], r["t"], need)
            assert gseed == (seeds[0] if seeds else None) and gused == len(used), (gseed, seeds, gused, len(used))
            drawn += gused > 0
            n += 1
    assert drawn > 0
    print(f"\ndiscard menu: {n} constructed cases on {len(recs)} states ({drawn} drew), equal")


@needs_fx
def test_record_check_score_last_with_huge_totals():
    from hand_features import HandSummaryWrapper

    recs = records(lambda r, fx: True, 2)
    totals = [44, 1e300, 1.7e308, MAXF, 2.0 ** 127, -(2.0 ** 127), 2.0 ** 64 + 4096, {"$f": "nan"}, {"$f": "inf"},
              {"$f": "-inf"}]
    preds = [(1, 2), (int(1e300), int(1.7e308)), (int(1.7e308), int(MAXF)), (2 ** 127, 2 ** 127), (-(2 ** 127), 0)]
    n, errs = 0, set()
    for _, r in recs:
        snap = json.loads(r["fx"]["snap"])
        for total in totals:
            snap.setdefault("sim", {})["last_score"] = {"chips": 1, "debuffed": False, "dollars": 0, "hand_type": "Pair",
                                                        "mult": 1, "total": total}
            text = json.dumps(snap)
            g = game_of(text)
            for pred in preds:
                for reasons in ([], ["hidden"]):
                    fake = SimpleNamespace(cache=SimpleNamespace(game=g), honest=True,
                                           score_check=dict.fromkeys(HandSummaryWrapper.SCORE_KEYS, 0))
                    info: dict = {}
                    want = outcome(lambda: (HandSummaryWrapper._record_check(fake, (pred, reasons), info), info)[1])
                    got = outcome(lambda: _native._w2_record_check(text, pred[0], pred[1], reasons))
                    assert want[0] == got[0], (total, pred, want, got)
                    if want[0] == "err":
                        assert want[1:] == got[1:], (total, want, got)
                        errs.add(want[1:])
                    else:
                        w, o = want[1], got[1]
                        assert list(w) == list(o) and w == o, (w, o)
                        (lo, hi), act, rs = o["score/last"]
                        assert all(type(x) is int for x in (lo, hi, act)) and act == w["score/last"][1]
                    n += 1
    assert len(errs) == 2, errs
    print(f"\nrecord_check: {n} cases equal (score/last ints of any size); raised in both: {sorted(errs)}")


@needs_fx
def test_obscompat_rebuild_with_huge_ints():
    import obs_compat
    from obs_compat import HAND_ORDER, HAND_TYPE_COL, ObsCompat, _Record

    recs = records(lambda r, fx: True, 2)
    n = n_err = 0
    for _, r in recs:
        snap0 = json.loads(r["fx"]["snap"])
        for j in (0, 5, 10, 11):
            for level in (1, 3, 1e150, 1e300, -1e300):
                snap = json.loads(json.dumps(snap0))
                snap["hands"][HAND_ORDER[j]]["level"] = level
                text = json.dumps(snap)
                g = game_of(text)
                for hl, dl, bc, chips in [(3, 2, 450.0, 100.0), (10 ** 30, 2, 1e300, 1.0), (10 ** 400, 2, 450.0, 0.0),
                                          (3, 10 ** 400, 450.0, 0.0), (2 ** 127 + 1, -(2 ** 70), 1e10, 2e10),
                                          (-5, 0, 450.0, 100.0), (int(1e300), 1, 1.7e308, -1.7e308)]:
                    glob = np.zeros(235, dtype=np.float32)
                    glob[HAND_TYPE_COL + j] = 1.0
                    oc = ObsCompat()
                    oc._rec = _Record(blind_chips=bc, chips=chips, hands_left=hl, discards_left=dl)
                    oc._post_round = False
                    v = glob.copy()
                    want = outcome(lambda: (oc._rebuild(v, g.phase, g), v)[1])
                    got = outcome(lambda: _native._w2_obscompat_rebuild(text, glob.tolist(), bc, chips, hl, dl))
                    assert want[0] == got[0], (level, hl, dl, want, got)
                    if want[0] == "err":
                        assert want[1:] == got[1:], (want, got)
                        n_err += 1
                    else:
                        assert np.array_equal(bits(got[1]), bits(want[1])), (level, hl, dl)
                    n += 1
    assert obs_compat is not None
    assert 0 < n_err < n
    print(f"\nObsCompat._rebuild: {n} cases equal ({n_err} raise OverflowError in both)")
