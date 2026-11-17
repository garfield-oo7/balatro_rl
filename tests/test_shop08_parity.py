"""shop08 A5 parity on scripted trajectories (notes/decisions/shop08_plan.md section 4 A5, 3.2-3.3).

The Python route (`evaluate.make_env(..., shop_swaps=...)`: RunWrapper + ShopActionsWrapper) and the native route
(`native_env.make_native_env(..., shop_swaps=...)` plus the Python cap filter of `shop_swap_rule`) play the same
non-panel deals in lockstep with the same actions, chosen by a seeded RNG that takes a legal swap in the shop most of
the time (so visits reach the cap and immediate undos happen). At every decision state: equal action tables, equal
agent masks (the native mask after the cap filter, with a counter kept beside it), equal shop rows (62 columns flag
off, 63 flag on), equal state hashes after every step, equal rewards. Needs the native module (Mac).
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
pytest.importorskip("balatro_native", reason="needs the native module (shop08 dev or acceptance venv)")

import shop_swap_rule as ssr  # noqa: E402
from evaluate import make_env  # noqa: E402
from native_env import make_native_env  # noqa: E402

DEALS = (797500, 797501, 797502)        # the shop08 non-panel block (797500-797519)
FLAGS = dict(honest_menu=True, discard_menu=True, actions=640, shop_actions=True)
MAX_STEPS = 450
POLICY = Path.home() / "jru/wt_launch/runs/jackdaw_0.2.3+scoreapi.597d581/shop04c_s1/final.zip"   # the Mac's shop04c_s1


@pytest.fixture(scope="module")
def policy():
    """shop04c_s1 greedy on the old mask (swaps cleared) and the first 62 shop columns: it reaches shops, so the
    lockstep games cover them; the test injects the swaps."""
    if not POLICY.exists():
        pytest.skip(f"needs {POLICY}")
    from sb3_contrib import MaskablePPO
    return MaskablePPO.load(str(POLICY), device="cpu")


def _rw(env):
    from balatro_wrappers import run_wrapper_of
    return run_wrapper_of(env)


def _native_pair(ne, j: int):
    import json
    sids = [int(c["sort_id"]) for c in json.loads(ne.native.snapshot())["areas"]["jokers"]]
    return ssr.left_pair(sids, j)


def play_lockstep(model, deal: int, swaps: bool, p_swap: float = 0.6, seed: int = 0) -> dict:
    py = make_env(seed_prefix="EVAL", shop_swaps=swaps, **FLAGS)
    ne = make_native_env(seed_prefix="EVAL", shop_swaps=swaps, **FLAGS)
    rw = _rw(py)
    o_py, _ = py.reset(seed=deal)
    o_ne, _ = ne.reset(seed=deal)
    counter = ssr.SwapCounter()
    rng = np.random.default_rng(seed)
    stats = {"steps": 0, "swaps": 0, "undos": 0, "cap_visits": 0, "shop_states": 0}
    width = 63 if swaps else 62

    def observe():
        ph = ne.native.phase
        types = [t for t, _, _ in ne.table_tuples()] if ph == "shop" else None
        counter.observe(ph, types, 640)

    observe()
    for _ in range(MAX_STEPS):
        t_py = [(int(fa.action_type), fa.entity_target, None if fa.card_target is None else list(fa.card_target))
                for fa in rw.action_table]
        t_ne = [tuple(x) for x in ne.table_tuples()]
        assert t_py == t_ne, f"deal {deal} step {stats['steps']}: tables differ"
        types = [t for t, _, _ in t_ne]
        m_py = np.asarray(py.action_masks(), dtype=bool)
        m_ne = ne.action_masks()
        if swaps:
            m_ne = ssr.cap_filter(m_ne, types, counter.k)
            ssr.check_invariant(m_ne, types, ne.native.phase, counter.k)
            assert rw.swaps.k == counter.k
        np.testing.assert_array_equal(m_py, m_ne, err_msg=f"deal {deal} step {stats['steps']}: masks differ")
        assert o_py["shop_actions"].shape == (32, width) == o_ne["shop_actions"].shape
        np.testing.assert_array_equal(o_py["shop_actions"], o_ne["shop_actions"],
                                      err_msg=f"deal {deal} step {stats['steps']}: shop rows differ")
        legal = np.flatnonzero(m_py)
        sw = [a for a in legal if a < len(types) and types[a] == ssr.SWAP_LEFT]
        if ne.native.phase == "shop":
            stats["shop_states"] += 1
        if sw and rng.random() < p_swap:
            a = int(rng.choice(sw))
        else:
            old = m_py.copy()
            old[sw] = False
            obs = {k: (v[:, :62] if k == "shop_actions" else v) for k, v in o_py.items()}
            a = int(model.predict(obs, action_masks=old, deterministic=True)[0])
        if swaps:
            pair = _native_pair(ne, t_ne[a][1]) if types[a] == ssr.SWAP_LEFT else None
            undo = counter.took(types[a], pair)
            stats["undos"] += int(undo)
            stats["swaps"] += int(types[a] == ssr.SWAP_LEFT)
        else:
            assert types[a] not in range(15, 21)
        o_py, r_py, te_py, tr_py, _ = py.step(a)
        o_ne, r_ne, te_ne, tr_ne, _ = ne.step(a)
        stats["steps"] += 1
        assert rw.cache.game.state_hash() == ne.native.state_hash(), f"deal {deal} step {stats['steps']}: state differs"
        assert (r_py, te_py, tr_py) == (r_ne, te_ne, tr_ne)
        if swaps:
            assert rw.last_swap_undo == undo
        observe()
        if te_py or tr_py:
            break
    if swaps:
        stats["cap_visits"] = sum(v.at_cap for v in counter.visits)
        assert rw.swaps.readout() == counter.readout()
    return stats


@pytest.mark.parametrize("deal", DEALS)
def test_flag_off_routes_agree(policy, deal):
    s = play_lockstep(policy, deal, swaps=False)
    assert s["steps"] > 10


@pytest.mark.parametrize("deal", DEALS)
def test_flag_on_routes_agree(policy, deal):
    s = play_lockstep(policy, deal, swaps=True)
    assert s["steps"] > 10 and s["shop_states"] > 0 and s["swaps"] > 0


def test_flag_on_exercises_cap_and_undo(policy):
    tot = {"swaps": 0, "undos": 0, "cap_visits": 0}
    for deal in DEALS:
        s = play_lockstep(policy, deal, swaps=True, p_swap=0.9, seed=1)
        for k in tot:
            tot[k] += s[k]
    assert tot["swaps"] > 0 and tot["undos"] > 0 and tot["cap_visits"] > 0, tot
