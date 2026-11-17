"""structural_combos must contain the best play; keep_sets must respect the 5-discard cap."""
import pytest  # noqa: E402

pytest.importorskip("jackdaw.engine.card", reason="needs the retired Python engine (jackdaw 42404f6/ca0c061); "
                    "rebuild recipe: notes/decisions/disk/python_engine/README.md")

import sys
from itertools import combinations
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from balatro_wrappers import RunWrapper, make_base_env  # noqa: E402
from baselines import all_combos, best_play, keep_sets, structural_combos  # noqa: E402
from diagnose_hand_play import prepare_state  # noqa: E402
from jackdaw.env import ActionType  # noqa: E402


def _hand_state(seed: int):
    env = RunWrapper(make_base_env(seed_prefix="TEST"))
    env.reset(seed=seed)
    table = env.env._action_table  # noqa: SLF001
    env.step(next(i for i, a in enumerate(table) if a.action_type == ActionType.SelectBlind))
    return prepare_state(env.raw_state)


def test_structural_combos_contain_the_best_play_without_jokers():
    for seed in (100000, 100001, 100002, 100003, 100004):
        gs = _hand_state(seed)
        hand = gs["hand"]
        _, s_all = best_play(gs, hand, all_combos(len(hand)))
        _, s_struct = best_play(gs, hand, structural_combos(hand))
        assert s_struct == s_all, (seed, s_struct, s_all)
        assert len(structural_combos(hand)) < 40


def test_keep_sets_discard_between_one_and_five_cards():
    gs = _hand_state(100001)
    hand = gs["hand"]
    best, _ = best_play(gs, hand, structural_combos(hand))
    for keep in keep_sets(hand, best):
        assert 1 <= len(hand) - len(keep) <= 5
        assert all(0 <= i < len(hand) for i in keep)
