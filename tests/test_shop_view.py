"""shop01 P1 (advisor/shop01_plan.md section B): ShopActionsWrapper adds obs["shop_actions"], one row per shop-phase
action index describing that action's type and target, and leaves every other observation key bit-identical, so ft01
models see exactly what they saw before. Games are played by a scripted hand player (no model file: the best lower-bound combo every hand) with shop C."""
from __future__ import annotations

import pytest  # noqa: E402

pytest.importorskip("jackdaw.engine.card", reason="needs the retired Python engine (jackdaw 42404f6/ca0c061); "
                    "rebuild recipe: notes/decisions/disk/python_engine/README.md")

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import scripted_shop as ss  # noqa: E402
import shop_view as sv  # noqa: E402
from evaluate import make_env  # noqa: E402
from honest_view import score_bounds  # noqa: E402
from jackdaw.env import ActionType  # noqa: E402
from jackdaw.env.observation import NUM_CENTER_KEYS, center_key_id  # noqa: E402

SEEDS = (900000, 900002, 900006)   # non-panel deals (SHOPSMOKE range) that reach shops and open packs with this hand player
FLAGS = dict(honest_menu=True, discard_menu=True, actions=640, seed_prefix="SHOPSMOKE")


def hand_action(env, mask) -> int:
    """Select the blind, play the combo with the best lower bound, cash out; else the first legal action."""
    table, phase = env.action_table, env._phase()  # noqa: SLF001
    if phase == "selecting_hand":
        bounds = score_bounds(env.raw_state, phase)
        if bounds and bounds[1]:
            combo = max(bounds[1], key=lambda t: t[1])[0]
            hit = [i for i, fa in enumerate(table) if mask[i] and fa.action_type == ActionType.PlayHand and tuple(fa.card_target) == combo]
            if hit:
                return hit[0]
    for t in (ActionType.SelectBlind, ActionType.CashOut, ActionType.PlayHand):
        hit = [i for i, fa in enumerate(table) if mask[i] and fa.action_type == t]
        if hit:
            return hit[0]
    return int(np.flatnonzero(mask)[0])


def _play(seed: int, cap: int = sv.N_ROWS, with_plain: bool = True):
    """Play one game with the wrapper and, in lockstep, the same env without it. Returns, per decision, (obs,
    plain_obs, phase, table, mask, snap) and the final info. snap holds what the rows must show, read at decision time
    (the live raw state changes after): per table index, the target's (center key id, set), and the reroll cost."""
    env = make_env(shop_actions=True, shop_cap=cap, **FLAGS)
    plain = make_env(**FLAGS) if with_plain else None
    ctrl = ss.ShopController("C")
    obs, _ = env.reset(seed=seed)
    pobs = plain.reset(seed=seed)[0] if plain else None
    ctrl.start(seed)
    states, done, info = [], False, {}
    while not done:
        raw, phase = env.raw_state, env._phase()  # noqa: SLF001
        ctrl.observe(raw, phase)
        mask, table = env.action_masks(), env.action_table
        cr = raw.get("current_round") or {}
        snap = {"targets": [_target(raw, fa) for fa in table],
                "reroll": 0 if cr.get("free_rerolls", 0) > 0 else int(cr.get("reroll_cost", 5))}
        states.append((obs, pobs, phase, list(table), mask.copy(), snap))
        d = ctrl.act(raw, phase, mask, table)
        a = d[0] if d else hand_action(env, mask)
        ctrl.record_action(raw, phase, table[a], d[1] if d else "")
        obs, _, term, trunc, info = env.step(a)
        if plain:
            pobs = plain.step(a)[0]
        done = term or trunc
    return states, info


def _target(raw, fa):
    lst = sv.TARGET_LISTS.get(int(fa.action_type))
    if not lst or fa.entity_target is None:
        return None
    card = (raw.get(lst) or [])[fa.entity_target]
    return center_key_id(card.center_key), ss._set(card)


def test_rows_describe_the_action_table_and_other_keys_are_unchanged():
    n_shop, n_pack_jokers, n_rows = 0, 0, 0
    for seed in SEEDS:
        states, _ = _play(seed)
        for obs, pobs, phase, table, mask, snap in states:
            assert set(obs) == set(pobs) | {"shop_actions"}
            for k in pobs:                                   # bit-identical: ft01 sees exactly what it saw before
                assert np.array_equal(obs[k], pobs[k]), (seed, phase, k)
            sa = obs["shop_actions"]
            assert sa.shape == (sv.N_ROWS, sv.N_FEATURES) and sa.dtype == np.float32
            if phase not in sv.SHOP_PHASES:
                assert not sa.any(), phase
                continue
            n_shop += 1
            for i in range(sv.N_ROWS):
                row = sa[i]
                if i >= len(table) or int(table[i].action_type) not in sv.SHOP_TYPES:
                    assert not row.any(), (i, table[i] if i < len(table) else None)
                    continue
                fa = table[i]
                n_rows += 1
                assert row[sv.VALID] == 1.0
                assert np.flatnonzero(row[sv.TYPE]).tolist() == [sv.SHOP_TYPES.index(int(fa.action_type))]
                assert row[sv.ENTITY] == (0.0 if fa.entity_target is None else (fa.entity_target + 1) / 10)
                key, kind = snap["targets"][i] or (0, "")
                assert row[sv.KEY] == key
                if kind == "Joker":
                    assert abs(row[sv.JOKER][0] - key / NUM_CENTER_KEYS) < 1e-6
                    if phase == "pack_opening":
                        n_pack_jokers += 1
                if int(fa.action_type) in (sv.BUY, sv.OPEN, sv.REDEEM):
                    assert row[sv.COST] > 0 and row[sv.SHOP].any()
    assert n_shop > 20 and n_rows > 100 and n_pack_jokers >= 2, (n_shop, n_rows, n_pack_jokers)


def test_overflow_is_counted_and_rows_past_the_cap_are_left_out():
    states, info = _play(SEEDS[0], cap=4, with_plain=False)
    over = sum(1 for obs, _, phase, table, _, _ in states if phase in sv.SHOP_PHASES and len(table) > 4)
    assert over > 0
    assert info["shop/table_over_cap/shop"] + info["shop/table_over_cap/pack_opening"] == over
    for obs, _, phase, table, _, _ in states:
        assert obs["shop_actions"].shape == (4, sv.N_FEATURES)


def test_reroll_row_reads_its_cost_and_the_visit_s_reroll():
    """C rerolls once per visit: the Reroll row's cost is the live reroll cost (5 before, 6 after the visit's reroll)."""
    costs = set()
    for obs, _, phase, table, _, snap in (x for seed in SEEDS for x in _play(seed, with_plain=False)[0]):
        if phase != "shop":
            continue
        for i, fa in enumerate(table[:sv.N_ROWS]):
            if int(fa.action_type) == sv.REROLL:
                want = snap["reroll"]
                assert obs["shop_actions"][i, sv.COST] == sv.cost_feature(want)
                costs.add(want)
    assert {5, 6} <= costs, costs
