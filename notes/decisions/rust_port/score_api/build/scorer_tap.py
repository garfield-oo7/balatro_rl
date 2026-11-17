"""The score API oracle tap: records every public `rust_score.Scorer` call and every env step's observation, so a
second run (the patched wheel, the new route) can be compared with the recorded one record for record.

Nothing in `scripts/` is edited; the tap wraps the methods at install time.

Records (one JSON object per line, `json.dumps(sort_keys=True)`, floats by repr, so equal values give equal bytes):
  {"k": "init", "sc": n, "node", "lh": live state_hash, "view", "hand": board hand sort ids, "arg_hand": the
   caller's ids or null, "seed", "det", "tooth", "ld": live dollars, "err": null | "Type: message"}
  {"k": <method>, "sc": n, "node", "args": [...], "out": RsScore fields | [low, high] | {"err": "Type: message"}}
    for score, total, bounds, low, bounds_per_hand, switched_off; only the outermost call is recorded (bounds on a
    deterministic board calls score: one record).
  {"k": "reset" | "step", "node", "a": action, "obs": sha256 of the observation (keys sorted; dtype, shape and bytes
   per key), "r": reward, "term", "trunc"}  for envs made by `evaluate.make_env` after install.
Unseeded env table generators get a fixed seed per env build (see install), so the oversized-hand subsample repeats.
`node` is the running pytest test (PYTEST_CURRENT_TEST without the phase), or "" outside pytest.

Install: `install(path)`. As a pytest plugin: `JRU_TAP=<path> python -m pytest -p scorer_tap ...` with this folder on
PYTHONPATH. For a script: `tap_run.py <path> <script> [args...]`.
"""
from __future__ import annotations

import functools
import hashlib
import json
import os
import sys
from pathlib import Path

PORT = Path(os.environ.get("JRU_PORT") or Path(__file__).resolve().parents[5])   # the checkout whose scripts run
METHODS = ("score", "total", "bounds", "low", "bounds_per_hand", "switched_off")

_out = None
_depth = [0]
_ids = [0]


def _node() -> str:
    v = os.environ.get("PYTEST_CURRENT_TEST", "")
    return v.rsplit(" (", 1)[0] if v else ""


def _write(rec: dict) -> None:
    _out.write(json.dumps(rec, sort_keys=True, default=_default) + "\n")


def _default(x):
    if isinstance(x, (set, frozenset)):
        return sorted(x)
    if hasattr(x, "item"):
        return x.item()
    if hasattr(x, "tolist"):
        return x.tolist()
    return repr(x)


def _ser(r):
    if r is None or isinstance(r, (int, float, str, bool)):
        return r
    if isinstance(r, tuple) and r and all(hasattr(x, "__slots__") for x in r):
        return [_ser(x) for x in r]
    if hasattr(r, "__slots__") and hasattr(r, "fields"):
        return {k: _jsonable(getattr(r, k)) for k in r.__slots__}
    return _jsonable(r)


def _jsonable(v):
    if isinstance(v, (list, tuple)):
        return [_jsonable(x) for x in v]
    if isinstance(v, dict):
        return {str(k): _jsonable(x) for k, x in v.items()}
    if hasattr(v, "item"):
        return v.item()
    return v


def _err(e: BaseException) -> str:
    return f"{type(e).__name__}: {e}"


def _sid(c):
    return int(c) if isinstance(c, int) else int(c["sort_id"]) if isinstance(c, dict) else int(c.sort_id)


def install(path: str | os.PathLike) -> None:
    global _out
    if _out is not None:
        return
    sys.path.insert(0, str(PORT / "scripts"))
    _out = open(path, "a", buffering=1)
    import rust_score as rs
    S = rs.Scorer
    real_init = S.__init__

    @functools.wraps(real_init)
    def init(self, live, hand=None, view="legacy", *a, **k):
        _depth[0] += 1
        err = None
        try:
            real_init(self, live, hand, view, *a, **k)
        except BaseException as e:
            err = _err(e)
            raise
        finally:
            _depth[0] -= 1
            _ids[0] += 1
            self._tap_id = _ids[0]
            if _depth[0] == 0:
                g = rs._live_game(live)  # noqa: SLF001
                rec = {"k": "init", "sc": self._tap_id, "node": _node(), "lh": g.state_hash(),
                       "view": getattr(self, "view", None) and self.view.name,
                       "arg_hand": None if hand is None else [_sid(c) for c in hand], "err": err}
                if err is None:
                    rec.update(hand=[int(c.sort_id) for c in self.hand], seed=self.seed, det=bool(self.deterministic),
                               tooth=bool(self.tooth), ld=self.live_dollars)
                _write(rec)
    S.__init__ = init

    def wrap(name):
        real = getattr(S, name)

        @functools.wraps(real)
        def f(self, *a, **k):
            _depth[0] += 1
            try:
                out = real(self, *a, **k)
                res = {"out": _ser(out)}
                return out
            except BaseException as e:
                res = {"out": {"err": _err(e)}}
                raise
            finally:
                _depth[0] -= 1
                if _depth[0] == 0:
                    _write({"k": name, "sc": getattr(self, "_tap_id", None), "node": _node(),
                            "args": _jsonable(list(a)), "kw": _jsonable(k), **res})
        setattr(S, name, f)
    for m in METHODS:
        wrap(m)

    # The env's table generator (compat_env.py:192, `np.random.default_rng()`, as 42404f6) is unseeded until a seeded
    # reset; the fixture gates install states without one, so their oversized-hand table subsample (and the drawn
    # hands after it) changed from run to run. Every env built after install gets a fixed seed, by build order.
    import compat_env
    import numpy as np
    real_ce_init = compat_env.CompatGymEnv.__init__
    built = [0]

    @functools.wraps(real_ce_init)
    def ce_init(self, *a, **k):
        real_ce_init(self, *a, **k)
        built[0] += 1
        self._np_rng = np.random.default_rng([0x5A91, built[0]])
    compat_env.CompatGymEnv.__init__ = ce_init

    import evaluate
    real_make = evaluate.make_env

    @functools.wraps(real_make)
    def make_env(*a, **k):
        return _tap_env(real_make(*a, **k))
    evaluate.make_env = make_env


def obs_hash(obs) -> str:
    import numpy as np
    h = hashlib.sha256()
    if isinstance(obs, dict):
        items = sorted(obs.items())
    else:
        items = [("", obs)]
    for key, v in items:
        a = np.asarray(v)
        h.update(f"{key}|{a.dtype.str}|{a.shape}|".encode())
        h.update(np.ascontiguousarray(a).tobytes())
    return h.hexdigest()


def _tap_env(env):
    """Record reset and step on the made env itself (instance attributes; the env keeps its type)."""
    real_reset, real_step = env.reset, env.step

    def reset(*a, **k):
        obs, info = real_reset(*a, **k)
        _write({"k": "reset", "node": _node(), "kw": _jsonable(k), "obs": obs_hash(obs)})
        return obs, info

    def step(action):
        obs, r, term, trunc, info = real_step(action)
        _write({"k": "step", "node": _node(), "a": int(action), "obs": obs_hash(obs), "r": float(r),
                "term": bool(term), "trunc": bool(trunc)})
        return obs, r, term, trunc, info
    env.reset, env.step = reset, step
    return env


# pytest plugin entry: `-p scorer_tap` installs when JRU_TAP is set.
if os.environ.get("JRU_TAP"):
    install(os.environ["JRU_TAP"])
