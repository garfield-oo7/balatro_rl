"""run10 recipe pieces (campaign log run09_campaign.tsv): the discard menu sits on the Discard slots, is a pure
function of the player's view, never writes to the live game, and is zero where it must be; the action
space can be 640 wide; a training seed in the deal prefix changes the games; the five-weight head trains
and reloads."""
from __future__ import annotations

import pytest  # noqa: E402

pytest.importorskip("jackdaw.engine.card", reason="needs the retired Python engine (jackdaw 42404f6/ca0c061); "
                    "rebuild recipe: notes/decisions/disk/python_engine/README.md")

import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import pure_score  # noqa: E402
from balatro_wrappers import make_base_env  # noqa: E402
from discard_menu import DISCARD_TYPE, compute_discard_menu  # noqa: E402
from evaluate import make_env  # noqa: E402
from hand_features import PLAYING_PHASE  # noqa: E402
from honest_view import score_bounds  # noqa: E402


def _walk_hand_states(env, seed, check, want=6):
    """Random legal play; `check(obs)` runs at each hand-play state with a discard left, while the state is live."""
    rng = np.random.default_rng(seed)
    obs, _ = env.reset(seed=seed)
    n, done = 0, False
    while not done and n < want:
        if env._phase() == PLAYING_PHASE and int(env.raw_state.get("discards_left", 0)) > 0:  # noqa: SLF001
            check(obs)
            n += 1
        obs, _, term, trunc, _ = env.step(int(rng.choice(np.flatnonzero(env.action_masks()))))
        done = term or trunc


def test_discard_menu_sits_on_discard_slots_is_pure_and_leaves_the_game_alone():
    env = make_env(discard_menu=True)
    assert set(env.observation_space.spaces) >= {"menu", "menu_high", "menu_hidden", "menu_discard", "menu_discard_ratio"}
    seen = {"nonzero": 0}

    def check(obs):
        raw, table = env.raw_state, env.action_table
        p, r = obs["menu_discard"], obs["menu_discard_ratio"]
        assert p.shape == (500,) and r.shape == (500,) and p.min() >= 0 and p.max() <= 1 and r.min() >= 0 and r.max() <= 3
        for i in np.flatnonzero(p + r):
            assert int(table[i].action_type) == DISCARD_TYPE
        if obs["menu"].max() >= 1.0:                      # a play clears: the discard menu is silent
            assert not (p + r).any()
        seen["nonzero"] += int((p + r).any())
        bounds = score_bounds(raw, PLAYING_PHASE)
        with pure_score.score_guard(raw):                 # the live game must not change (entry 19)
            p2, r2 = compute_discard_menu(raw, PLAYING_PHASE, bounds, table, 500)
        assert np.array_equal(p, p2) and np.array_equal(r, r2)   # same state, same numbers

    for seed in (11, 12, 13):
        _walk_hand_states(env, seed, check)
    assert seen["nonzero"] >= 3


def test_discard_menu_is_zero_outside_hand_play_and_without_discards():
    env = make_env(discard_menu=True)
    obs, _ = env.reset(seed=5)                                  # blind select
    assert not obs["menu_discard"].any() and not obs["menu_discard_ratio"].any()
    raw, table = env.raw_state, env.action_table
    assert not compute_discard_menu(raw, "shop", None, table, 500)[0].any()


def test_discard_menu_cost_is_reported():
    env = make_env(discard_menu=True)
    times = []

    def check(obs):
        raw, table = env.raw_state, env.action_table
        bounds = score_bounds(raw, PLAYING_PHASE)
        t0 = time.perf_counter()
        compute_discard_menu(raw, PLAYING_PHASE, bounds, table, 500)
        times.append(time.perf_counter() - t0)

    _walk_hand_states(env, 21, check, want=8)
    assert times and max(times) < 2.0                           # a loose bound; the measured number goes in the pre-registration


def test_action_space_can_be_640_wide_and_the_menus_follow():
    env = make_env(honest_menu=True, actions=640)
    assert env.action_space.n == 640 and env.observation_space["menu"].shape == (640,)
    obs, _ = env.reset(seed=3)
    assert env.action_masks().shape == (640,) and obs["menu"].shape == (640,)
    env.step(int(np.flatnonzero(env.action_masks())[0]))
    assert env.action_masks().shape == (640,)
    make_base_env(actions=500)                                   # restore the process-wide default for the other tests


def test_seed_in_prefix_deals_different_games_to_different_seeds():
    from train_ppo_baseline import make_env as train_make_env
    hands = []
    for seed in (1, 2):
        env = train_make_env(0, True, 600, True, honest_menu=True, seed_prefix=f"TRAIN{seed}x")()
        env.reset()
        inner = env.unwrapped._inner  # noqa: SLF001
        assert inner._seed_prefix == f"TRAIN{seed}x0" and "TRAIN" in inner._seed_prefix  # noqa: SLF001
        env.step(int(np.flatnonzero(env.action_masks())[0]))     # select the blind: a hand is dealt
        hands.append([(str(c.base.suit), c.base.nominal) for c in env.raw_state["hand"]])
    assert hands[0] != hands[1]
    same = train_make_env(0, True, 600, True, honest_menu=True)()
    same.reset()
    assert same.unwrapped._inner._seed_prefix == "TRAIN0"  # noqa: SLF001


LOAD = """
import sys; sys.path.insert(0, sys.argv[1])
from sb3_contrib import MaskablePPO
m = MaskablePPO.load(sys.argv[2], device="cpu")
print(m.policy.menu_weights.detach().tolist(), m.policy.menu_keys)
"""


def test_five_weight_head_trains_and_reloads(tmp_path):
    from sb3_contrib import MaskablePPO
    from stable_baselines3.common.vec_env import DummyVecEnv

    from scored_menu import ScoredMenuPolicy
    env = DummyVecEnv([lambda: make_env(discard_menu=True)])
    m = MaskablePPO(ScoredMenuPolicy, env, n_steps=64, batch_size=64, n_epochs=1, seed=0, verbose=0)
    assert m.policy.menu_weights.detach().tolist() == [0.5, 0.5, 0.0, 0.0, 0.0] and len(m.policy.menu_keys) == 5
    m.learn(128)
    path = tmp_path / "m.zip"
    m.save(str(path))
    script = tmp_path / "load.py"
    script.write_text(LOAD)
    out = subprocess.run([sys.executable, str(script), str(ROOT / "scripts"), str(path)], capture_output=True, text=True, check=True).stdout
    assert "menu_discard_ratio" in out and out.count(",") >= 4
