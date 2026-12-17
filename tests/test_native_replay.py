"""Unit 6.1 (`notes/decisions/upstream/jackdaw_130/adapter_design.md` sections 2, 3 and 5): the evaluation-only
`NativeEnv.replay_play_orders` and the `_jo_board` test boards.

- Self-check (T5's core) on at least 200 driver hands: the agent's-order replay lands on the live post-step state hash,
  its total is the live `sim.last_score.total` and its phase the live phase; with the scoring recorder on or off; the
  live game, table RNG and wrapper state are unchanged by the call; a swap and its undo give the agent's result again.
- Reorders against boards built in each order: on a `_jo_board` board, every order's replayed total equals the total
  of the same jokers added in that order.
- Refusals: not a PlayHand, a first order that is not the agent's, a non-permutation.
Deals 1098400-1098459 (outside every panel and v3 block; free in the test suite).
"""
from __future__ import annotations

import json

import pytest

import unit6_support as u

pytest.importorskip("balatro_native")

import balatro_native as bn  # noqa: E402
from native_env import NativeEnv  # noqa: E402

DEALS = range(1098400, 1098460)
MIN_HANDS = 200


def scoring_env() -> NativeEnv:
    return NativeEnv(seed_prefix="EVAL", **u.scoring_flags())


def jokers(env) -> list[dict]:
    return json.loads(env.native.snapshot())["areas"]["jokers"]


def live_state(env) -> tuple:
    n = env.native
    return n.state_hash(), n.np_rng_state, n.wrapper_state_json(), n.phase, n.step_count


def test_self_check_on_driver_hands():
    model, env = u.driver(), scoring_env()
    hands = multi = recorded = 0
    for deal in DEALS:
        obs, _ = env.reset(seed=deal)
        done = False
        while not done:
            mask = env.action_masks()
            a = int(model.predict(obs, action_masks=mask, deterministic=True)[0])
            table = env.native.table_tuples()
            if a < len(table) and table[a][0] == u.PLAY_HAND:
                n = len(jokers(env))
                ident = list(range(n))
                orders = [ident]
                if n >= 2:                              # a swap, then the agent's order again
                    swapped = list(ident)
                    swapped[0], swapped[1] = swapped[1], swapped[0]
                    orders += [swapped, ident]
                record = hands % 2 == 0
                before = live_state(env)
                outcomes, first_hash, play = env.native.replay_play_orders(a, orders, record)
                assert live_state(env) == before, f"deal {deal}: the replay changed the live env"
                obs, _, term, trunc, _ = env.step(a)
                done = term or trunc
                last = json.loads(env.native.snapshot())["sim"]["last_score"]
                total, phase, error = outcomes[0]
                assert error is None and first_hash == env.native.state_hash(), f"deal {deal} hand {hands}"
                assert u.same_total(total, last["total"]) and phase == env.native.phase
                if n >= 2:
                    assert outcomes[2][2] is None and u.same_total(outcomes[2][0], total) and outcomes[2][1] == phase
                    multi += 1
                if record:
                    p = json.loads(play)
                    assert u.same_total(p["total"], last["total"]) and p["hand"] == last["hand_type"]
                    recorded += 1
                else:
                    assert play is None
                hands += 1
            else:
                obs, _, term, trunc, _ = env.step(a)
                done = term or trunc
        if hands >= MIN_HANDS and multi >= 50:
            break
    print(f"self-check: {hands} hands ({multi} with 2+ jokers, {recorded} with the recorder on), deals "
          f"{DEALS.start}..{deal}")
    assert hands >= MIN_HANDS and multi >= 50


def selecting_hand_env(deal: int) -> NativeEnv:
    """A scoring env at the first hand of `deal` (the Small Blind selected)."""
    env = scoring_env()
    env.reset(seed=deal)
    sel = next(i for i, t in enumerate(env.native.table_tuples()) if t[0] == u.SELECT_BLIND)
    env.step(sel)
    assert env.native.phase == "selecting_hand"
    return env


BOARD = [{"op": "add", "key": "j_joker"}, {"op": "add", "key": "j_cavendish", "edition": "polychrome"},
         {"op": "add", "key": "j_greedy_joker"}, {"op": "add", "key": "j_banner", "edition": "foil"}]


def first_play(env) -> int:
    return next(i for i, t in enumerate(env.native.table_tuples()) if t[0] == u.PLAY_HAND and len(t[2] or []) == 5)


def test_every_order_matches_a_board_built_in_that_order():
    env = selecting_hand_env(1098460)
    base = env.native.snapshot()
    env.native.inject_snapshot(bn._native._jo_board(base, json.dumps(BOARD)))
    keys = [j["center"] for j in jokers(env)]
    assert keys == [o["key"] for o in BOARD]
    assert [j.get("edition") for j in jokers(env)][1] is not None
    a = first_play(env)
    play_cards = env.native.table_tuples()[a][2]
    orders = list(u.sjt_orders(len(BOARD)))
    outcomes, _, _ = env.native.replay_play_orders(a, orders)
    assert all(e is None for _, _, e in outcomes) and len(outcomes) == 24
    assert len({o[0] for o in outcomes}) > 1, "the board's orders should not all score the same"
    for order, (total, _, _) in zip(orders, outcomes):
        other = selecting_hand_env(1098460)
        other.native.inject_snapshot(bn._native._jo_board(base, json.dumps([BOARD[i] for i in order])))
        b = next(i for i, t in enumerate(other.native.table_tuples()) if t[0] == u.PLAY_HAND and t[2] == play_cards)
        ((want, _, _),), _, _ = other.native.replay_play_orders(b, [list(range(len(BOARD)))])
        assert u.same_total(total, want), f"order {order}: {total} != {want}"


def test_refusals():
    env = selecting_hand_env(1098461)
    env.native.inject_snapshot(bn._native._jo_board(env.native.snapshot(), json.dumps(BOARD[:2])))
    a = first_play(env)
    other = next(i for i, t in enumerate(env.native.table_tuples()) if t[0] != u.PLAY_HAND)
    with pytest.raises(ValueError, match="not PlayHand"):
        env.native.replay_play_orders(other, [[0, 1]])
    with pytest.raises(ValueError, match="outside the table"):
        env.native.replay_play_orders(10_000, [[0, 1]])
    with pytest.raises(ValueError, match="agent's order"):
        env.native.replay_play_orders(a, [[1, 0], [0, 1]])
    with pytest.raises(ValueError, match="not a permutation"):
        env.native.replay_play_orders(a, [[0, 1], [0, 0]])
    with pytest.raises(ValueError, match="unknown card key"):
        bn._native._jo_board(env.native.snapshot(), json.dumps([{"op": "add", "key": "j_nope"}]))
