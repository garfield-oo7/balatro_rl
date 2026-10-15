"""Wrapper note 5: with the full combo budget the action table of an 8-card hand is complete
and deterministic, and the change touches only the enumeration, never the game."""
import sys
from itertools import combinations
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from balatro_wrappers import RunWrapper, make_base_env  # noqa: E402
from jackdaw.env import ActionType  # noqa: E402


def _to_hand(env):
    table = env.env._action_table  # noqa: SLF001
    env.step(next(i for i, a in enumerate(table) if a.action_type == ActionType.SelectBlind))


def test_full_table_is_every_combo_in_order():
    env = RunWrapper(make_base_env(seed_prefix="T", full_combos=True))
    env.reset(seed=100001)
    _to_hand(env)
    table = env.env._action_table  # noqa: SLF001
    plays = [tuple(a.card_target) for a in table if a.action_type == ActionType.PlayHand]
    expected = [c for k in range(1, 6) for c in combinations(range(8), k)]
    assert plays == expected                       # all 218, lexicographic: index k means the k-th combo
    assert len(table) == 452                       # 218 plays + 218 discards + 14 swaps + 2 sorts


def test_legacy_table_drops_combos():
    env = RunWrapper(make_base_env(seed_prefix="T", full_combos=False))
    env.reset(seed=100001)
    _to_hand(env)
    plays = [a for a in env.env._action_table if a.action_type == ActionType.PlayHand]  # noqa: SLF001
    assert len(plays) == 200


def test_game_outcome_identical_under_both_tables():
    """Lockstep: the same card choices in both envs give the same chips, dollars and phases."""
    for seed in (100000, 100001, 100002, 100003):
        envs = [RunWrapper(make_base_env(seed_prefix="T", full_combos=f)) for f in (True, False)]
        for e in envs:
            e.reset(seed=seed)
        decisions = 0
        for _ in range(40):
            tables = [e.env._action_table for e in envs]  # noqa: SLF001
            if not all(tables):
                break
            plays = [{tuple(a.card_target): i for i, a in enumerate(t) if a.action_type == ActionType.PlayHand} for t in tables]
            if plays[0]:
                hand = envs[0].raw_state["hand"]
                want = tuple(sorted(sorted(range(len(hand)), key=lambda k: -hand[k].get_nominal())[:5]))
                if want not in plays[1]:  # dropped by the legacy table: take the first combo both offer
                    want = next(c for c in plays[0] if c in plays[1])
                idx = [plays[0][want], plays[1][want]]
                decisions += 1
            else:
                idx = [next(i for i, a in enumerate(t) if a.action_type not in (15, 16, 17, 18, 19, 20)) for t in tables]
            outs = [e.step(i) for e, i in zip(envs, idx)]
            states = [(e.raw_state.get("chips"), e.raw_state.get("dollars"), e._phase()) for e in envs]  # noqa: SLF001
            assert states[0] == states[1], (seed, states)
            if any(o[2] or o[3] for o in outs):
                break
        assert decisions >= 3
