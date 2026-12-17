"""Shared pieces of the unit 6 tests (`notes/decisions/upstream/jackdaw_130/adapter_design.md` section 5).

- The driver: an archived obs v3 final (A2's copy 1), loaded with `MaskablePPO.load` outside `v3_eval`. Its play only
  drives the games to later antes with jokers; it is never a result. A missing driver fails the test (a skip would
  prove nothing; amendment "Skips count as failures").
- The No-AO baseline's flags from one builder: the A2 launch list of `tests/test_v3_trainer.py` without
  `--joker-layer ao1` (`NO_AO`), parsed by the trainer's own parser. The trainer's vector and the scoring env are both
  built from that one parsed `args`.
- Steinhaus-Johnson-Trotter orders: every permutation of `range(n)`, each one adjacent swap from the last, the
  identity first (the agent's order).
"""
from __future__ import annotations

import functools
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "scripts", ROOT / "tests"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

DRIVER = Path.home() / "personal_projects/balatro_rl/jobs/v3a2/run/runs/jackdaw_0.2.3/v3_0_short_s1/final.zip"
PLAY_HAND, SELECT_BLIND = 0, 2


@functools.cache
def driver():
    """The driver model (read only)."""
    if not DRIVER.is_file():
        pytest.fail(f"the unit 6 driver model {DRIVER} is missing; these tests need a real model to reach later antes")
    from sb3_contrib import MaskablePPO
    return MaskablePPO.load(str(DRIVER), device="cpu")


def no_ao_args(n_envs: int = 1):
    """The No-AO baseline's parsed training args (A2's launch without `--joker-layer ao1`), with `n_envs` envs."""
    import test_v3_trainer as tvt
    args = tvt.parse(tvt.NO_AO)
    assert getattr(args, "joker_layer", None) is None and args.obs_version == "v3" and args.native
    args.n_envs = n_envs
    return args


def scoring_flags(args=None) -> dict:
    """`v3_eval.env_flags` of the No-AO baseline's args: the flags the scoring env is built with."""
    import v3_eval as ve
    return ve.env_flags(vars(args if args is not None else no_ao_args()))


def sjt_orders(n: int) -> Iterator[list[int]]:
    """Every permutation of range(n) in Steinhaus-Johnson-Trotter order (Even's speedup): identity first, each next
    one an adjacent swap of the last."""
    perm, dirs = list(range(n)), [-1] * n                 # dirs[v]: where value v moves
    yield list(perm)
    while True:
        mobile, at = -1, -1
        for i, v in enumerate(perm):
            j = i + dirs[v]
            if 0 <= j < n and perm[j] < v and v > mobile:
                mobile, at = v, i
        if mobile < 0:
            return
        j = at + dirs[mobile]
        perm[at], perm[j] = perm[j], perm[at]
        for v in range(mobile + 1, n):
            dirs[v] = -dirs[v]
        yield list(perm)


def decode_f(x):
    """A snapshot number: `{"$f": "inf"}` and the like as a float (jackdaw `core/game.py` `_from_json`)."""
    return float(x["$f"]) if isinstance(x, dict) and set(x) == {"$f"} else x


def same_total(a, b) -> bool:
    """Equal totals, nan equal to nan."""
    a, b = decode_f(a), decode_f(b)
    if isinstance(a, float) and isinstance(b, float) and a != a and b != b:
        return True
    return a == b
