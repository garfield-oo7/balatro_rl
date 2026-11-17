"""The hand-summary features must agree with the exhaustive diagnostic scorer, be observable
only (no deck order), and stay cheap."""
import pytest  # noqa: E402

pytest.importorskip("jackdaw.engine.card", reason="needs the retired Python engine (jackdaw 42404f6/ca0c061); "
                    "rebuild recipe: notes/decisions/disk/python_engine/README.md")

import sys
import time
from itertools import combinations
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from balatro_wrappers import RunWrapper, make_base_env  # noqa: E402
from diagnose_hand_play import prepare_state, score_combo  # noqa: E402
from hand_features import HAND_TYPES, N_FEATURES, HandSummaryWrapper, compute_features  # noqa: E402
from jackdaw.env import ActionType  # noqa: E402


def _hand_env(seed: int):
    env = RunWrapper(make_base_env(seed_prefix="FEAT"))
    env.reset(seed=seed)
    table = env.env._action_table  # noqa: SLF001
    env.step(next(i for i, a in enumerate(table) if a.action_type == ActionType.SelectBlind))
    return env


def test_best_score_and_clears_match_exhaustive_scorer():
    for seed in (100000, 100001, 100002, 100003, 100004, 100005):
        env = _hand_env(seed)
        f = compute_features(env.raw_state, env._phase())  # noqa: SLF001
        gs = prepare_state(env.raw_state)
        hand = gs["hand"]
        need = int(gs["blind"].chips) - int(gs.get("chips", 0))
        best = max(score_combo(gs, c) for n in range(1, 6) for c in combinations(range(len(hand)), n))
        assert abs(f[0] - min(3.0, best / need)) < 1e-5, (seed, f[0], best, need)
        assert f[1] == float(best >= need)
        assert f[2:14].sum() == 1.0                      # exactly one best hand type
        assert f[14:26].max() == f[0]                    # the per-type best includes the overall best


def test_deck_summary_counts_the_draw_pile_only():
    env = _hand_env(100001)
    f = compute_features(env.raw_state, env._phase())  # noqa: SLF001
    deck = env.raw_state["deck"]
    assert abs(f[28:41].sum() * 4 - len(deck)) < 1e-4
    assert abs(f[41:45].sum() * 13 - len(deck)) < 1e-4
    assert abs(f[45] * 52 - len(deck)) < 1e-4
    assert f[28:41].max() <= 1.0 + 1e-6


def test_wrapper_adds_the_key_and_zeroes_hand_part_outside_hand_play():
    env = HandSummaryWrapper(RunWrapper(make_base_env(seed_prefix="FEAT")))
    obs, _ = env.reset(seed=100001)                      # blind_select phase
    assert obs["hand_summary"].shape == (N_FEATURES,)
    assert obs["hand_summary"][:28].sum() == 0.0
    assert env.observation_space.contains(obs)
    mask = env.action_masks()
    assert mask.shape == (500,)


def test_feature_cost_is_small():
    env = _hand_env(100002)
    t0 = time.perf_counter()
    for _ in range(200):
        compute_features(env.raw_state, env._phase())  # noqa: SLF001
    per_call_ms = (time.perf_counter() - t0) / 200 * 1e3
    assert per_call_ms < 5.0, per_call_ms
