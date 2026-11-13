"""shop09 H7 "shapes, dtypes, finite values and ranges as v1" (plan `notes/decisions/shop09_plan.md` section 4 H7).

- The v2 env's observation space equals the v1 env's: the same keys, and per key the same Box shape, dtype, low and high.
- Every v2 observation key has the dtype and shape of the same v1 key (v1's observation on the same deal) and lies
  inside the v1 observation space's bounds (`low <= x <= high`, finite), over whole games (deals 909760-909771, driven
  by shop09_support.menu_driver) and over every H1 fixture member A and B (gated, Acorn and Stone states). Keys whose Box bounds are infinite
  (`shop_actions`, possibly some base keys) are checked for finiteness only; the test prints which keys carry finite
  bounds. A v2 value outside a finite bound is checked against v1 on the same state before it is called a v2 bug.
"""
from __future__ import annotations

import functools

import numpy as np
import pytest

pytest.importorskip("jackdaw._core")

import shop09_support as S  # noqa: E402
import test_shop09_h1 as H1  # noqa: E402

GAMES = range(909760, 909772)


@functools.lru_cache(maxsize=None)
def _route(version: str) -> S.PyRoute:
    return S.PyRoute(version)


def _space(version: str) -> dict:
    return dict(_route(version).env.observation_space.spaces)


def _ref_obs() -> dict:
    o, _ = _route("v1").reset(GAMES[0])
    return {k: np.asarray(v) for k, v in o.items()}


def check_obs(obs: dict, where: str, ref: dict, sp1: dict) -> None:
    assert sorted(obs) == sorted(sp1), f"{where}: keys {sorted(set(obs) ^ set(sp1))}"
    for k, v in obs.items():
        a = np.asarray(v)
        box = sp1[k]
        assert a.dtype == ref[k].dtype == box.dtype, f"{where}: {k} dtype {a.dtype} v1 {ref[k].dtype} space {box.dtype}"
        assert a.shape == ref[k].shape == box.shape, f"{where}: {k} shape {a.shape} v1 {ref[k].shape}"
        assert np.isfinite(a).all(), f"{where}: {k} not finite"
        lo, hi = np.broadcast_to(box.low, a.shape), np.broadcast_to(box.high, a.shape)
        bad = np.flatnonzero(((a < lo) | (a > hi)).ravel())
        assert not bad.size, f"{where}: {k} outside the v1 bounds at {bad[:10]}: {a.ravel()[bad[:10]]}"


def test_v2_observation_space_equals_v1():
    sp1, sp2 = _space("v1"), _space("v2")
    assert sorted(sp1) == sorted(sp2)
    finite = []
    for k in sorted(sp1):
        a, b = sp1[k], sp2[k]
        assert type(a) is type(b) and a.shape == b.shape and a.dtype == b.dtype, k
        assert np.array_equal(a.low, b.low) and np.array_equal(a.high, b.high), k
        if np.isfinite(a.low).all() and np.isfinite(a.high).all():
            finite.append(f"{k}[{float(np.min(a.low))},{float(np.max(a.high))}]")
    print("keys with finite v1 bounds:", ", ".join(finite))
    print("keys with an infinite bound:", ", ".join(k for k in sorted(sp1)
                                                  if not (np.isfinite(sp1[k].low).all() and np.isfinite(sp1[k].high).all())))


@functools.lru_cache(maxsize=None)
def play_checked(deal: int) -> dict:
    """One whole v2 game, every observation checked; returns what it reached."""
    ref, sp1 = _ref_obs(), _space("v1")
    r = S.PyRoute("v2")
    obs, _ = r.reset(deal)
    rng = np.random.default_rng(deal)
    n, phases, ante = 0, set(), 1
    for t in range(600):
        check_obs(obs, f"deal {deal} step {t}", ref, sp1)
        n += 1
        phases.add(str(r.game.phase))
        ante = max(ante, int(r.game.ante))
        m = r.mask()
        if not m.any():
            break
        obs, _, term, trunc, _ = r.env.step(S.menu_driver(rng, m, r.table(), obs))
        if term or trunc:
            check_obs(obs, f"deal {deal} terminal", ref, sp1)
            break
    print(f"deal {deal}: {n} observations, ante {ante}, phases {sorted(phases)}")
    return {"n": n, "ante": ante, "phases": phases}


@pytest.mark.parametrize("deal", list(GAMES))
def test_v2_games_within_v1_ranges(deal):
    assert play_checked(deal)["n"] >= 5


def test_v2_games_reach_shops_and_packs():
    """The games together cover hand play, the shop, a pack and a second ante (so the ranges are checked there)."""
    stats = [play_checked(d) for d in GAMES]
    phases = set().union(*(s["phases"] for s in stats))
    assert {"selecting_hand", "shop", "pack_opening", "round_eval", "blind_select"} <= phases, phases
    assert sum(s["n"] for s in stats) > 100 and max(s["ante"] for s in stats) >= 2, stats


@pytest.mark.parametrize("name", H1.NAMES)
def test_v2_fixture_members_within_v1_ranges(name):
    ref, sp1 = _ref_obs(), _space("v1")
    fx = H1.fixtures()[name]
    for which in ("a", "b"):
        m = S.member(H1._route("v2"), fx, which)  # noqa: SLF001
        check_obs(m["obs"], f"{name}:{which}", ref, sp1)
