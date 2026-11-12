"""shop08 evaluation route: `rust_scripted_shop.play_seed` with a `shop_swaps` env (plan 3.4, section 4 V2/V3).

A stand-in agent (shop04c_s1 greedy on the old mask and the first 62 shop columns, plus seeded swap injection in the
shop) plays non-panel deals with arm AO and arm A. Checked: the per-swap log, the per-visit and per-game fields, the
cap per visit, undo counts, the step accounting with AO (`steps = agent_steps + rule_swaps`), AO firing after a visit
that used all 10 agent swaps (AO is never restricted by the agent's cap), and flag-off rows carrying none of the new
fields. Needs the shop04c_s1 final on the Mac.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import rust_scripted_shop as rss  # noqa: E402
import shop_swap_rule as ssr  # noqa: E402
from evaluate import make_env  # noqa: E402

POLICY = Path.home() / "jru/wt_launch/runs/jackdaw_0.2.3+scoreapi.597d581/shop04c_s1/final.zip"
FLAGS = dict(honest_menu=True, discard_menu=True, actions=640, shop_actions=True)
DEALS = (797503, 797504, 797505)


class SwapInjector:
    """shop04c_s1 greedy on the old mask, with probability `p` a random legal Left in the shop instead."""

    def __init__(self, model, p: float, seed: int = 0) -> None:
        self.model, self.p, self.rng = model, p, np.random.default_rng(seed)

    def predict(self, obs, action_masks=None, deterministic=True):
        m = np.asarray(action_masks, dtype=bool)
        sa = obs["shop_actions"]
        swap_rows = np.flatnonzero(sa[:, 62] > 0.5) if sa.shape[1] == 63 else np.array([], int)
        legal_sw = [int(i) for i in swap_rows if m[i]]
        if legal_sw and self.rng.random() < self.p:
            return np.array(int(self.rng.choice(legal_sw))), None
        old = m.copy()
        old[legal_sw] = False
        o = {k: (v[:, :62] if k == "shop_actions" else v) for k, v in obs.items()}
        if sa.shape[1] == 63:                         # a flag-off observation has all-zero swap rows
            o["shop_actions"] = o["shop_actions"].copy()
            o["shop_actions"][swap_rows] = 0.0
        return self.model.predict(o, action_masks=old, deterministic=True)


@pytest.fixture(scope="module")
def model():
    if not POLICY.exists():
        pytest.skip(f"needs {POLICY}")
    from sb3_contrib import MaskablePPO
    return MaskablePPO.load(str(POLICY), device="cpu")


def _play(model, deal, arm, swaps, p=0.5, seed=0):
    env = make_env(shop_swaps=swaps, **FLAGS)
    ctrl = rss.ShopController(arm, rss.Thresholds())
    return rss.play_seed(env, SwapInjector(model, p, seed), ctrl, deal)


def test_flag_on_ao_readouts(model):
    tot_swaps, cap_then_ao = 0, 0
    for deal in DEALS:
        row = _play(model, deal, "AO", True, p=0.7, seed=deal)
        log, visits = row["swap_log"], row["visits"]
        assert row["agent_swaps"] == len(log) == sum(v["agent_swaps"] for v in visits)
        assert row["swap_undos"] == sum(r["undo"] for r in log) == sum(v["swap_undos"] for v in visits)
        assert row["visits_at_cap"] == sum(v["swap_cap_reached"] for v in visits)
        assert row["visits_with_swaps"] == sum(1 for v in visits if v["agent_swaps"])
        assert all(v["agent_swaps"] <= ssr.CAP for v in visits)
        assert row["steps"] == row["engine_steps"] == row["agent_steps"] + row["rule_swaps"]
        assert row["rule_swaps"] == row["ao_swaps"]
        assert row["masked_taken"] == 0 and row["dead_end"] == 0
        assert row["net_reorder_exits"] == sum(int(v["net_reorder"] or 0) for v in visits)
        for r in log:                                # each logged swap exchanged the named pair, Left of `entity`
            before, after = r["board_before"].split(), r["board_after"].split()
            j = r["entity"]
            assert after[j - 1] == before[j] and after[j] == before[j - 1]
            assert {int(before[j - 1]), int(before[j])} == {r["sid_a"], r["sid_b"]}
        cap_then_ao += sum(1 for v in visits if v["swap_cap_reached"] and v["ao_fired"])
        tot_swaps += len(log)
    assert tot_swaps > 0
    assert cap_then_ao > 0, "no AO firing after a visit at the agent's cap: raise p or add deals"


def test_flag_on_arm_a_has_no_ao(model):
    row = _play(model, DEALS[0], "A", True, p=0.5)
    assert "ao_firings" not in row and row["rule_swaps"] == 0 and row["agent_swaps"] == len(row["swap_log"])
    assert all(v["ao_fired"] == 0 for v in row["visits"])


def test_flag_off_rows_unchanged(model):
    row = _play(model, DEALS[0], "AO", False)
    for k in (*ssr.GAME_FIELDS, "swap_log"):
        assert k not in row, k
    assert all(not set(ssr.VISIT_FIELDS) & set(v) for v in row["visits"])


def test_order_readout_cases():
    assert ssr.order_readout([1, 2, 3], [1, 2, 3], []) == {"acquisition_changes": 0, "net_reorder": 0, "acquired_moved": 0}
    assert ssr.order_readout([1, 2, 3], [2, 1, 3], [])["net_reorder"] == 1
    r = ssr.order_readout([1, 2, 3], [1, 3, 4], [4])                   # sold 2, bought 4 appended: no reorder
    assert r == {"acquisition_changes": 2, "net_reorder": 0, "acquired_moved": 0}
    r = ssr.order_readout([1, 2], [4, 1, 2], [4])                      # bought 4 then moved it to the front
    assert r == {"acquisition_changes": 1, "net_reorder": 0, "acquired_moved": 1}


def _visit(boards: list[tuple[str, list[int]]], exit_board: list[int]) -> dict:
    """SwapReadout over one visit: (phase, board) observations from the shop entry, then the exit decision."""
    swr = ssr.SwapReadout()
    swr.observe("blind_select", [9], 0)
    for phase, b in boards:
        swr.observe(phase, b, 1)
    swr.exit(exit_board)
    return swr.exits[1]


def test_acquisition_changes_count_every_transition_of_the_visit():
    # Sol code r1 finding 2: bought 3 then sold 3 in the same visit -> 2 changes, though entry == exit
    e = _visit([("shop", [1, 2]), ("shop", [1, 2, 3]), ("shop", [1, 2])], [1, 2])
    assert (e["acquisition_changes"], e["net_reorder"], e["acquired_moved"]) == (2, 0, 0)
    # a pack excursion: gained 5 in the pack, sold 1 back in the shop -> 2 changes
    e = _visit([("shop", [1, 2]), ("pack_opening", [1, 2]), ("pack_opening", [1, 2, 5]), ("shop", [2, 5])], [2, 5])
    assert (e["acquisition_changes"], e["net_reorder"], e["acquired_moved"]) == (2, 0, 0)
    # swaps only: reorders are not acquisitions
    e = _visit([("shop", [1, 2, 3]), ("shop", [2, 1, 3]), ("shop", [2, 3, 1])], [2, 3, 1])
    assert (e["acquisition_changes"], e["net_reorder"], e["acquired_moved"]) == (0, 1, 0)
    # an exit board not yet observed still counts its transition
    e = _visit([("shop", [1, 2])], [1, 2, 7])
    assert e["acquisition_changes"] == 1
