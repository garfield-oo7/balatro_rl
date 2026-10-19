"""Wrapper note 8 (training-process audit items 2, 3, 10, 14): a step-cap truncation is not a loss, a
game over still is; a scripted controller's steps cost nothing and do not count towards the agent's
step cap; every agent step is counted by action type."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
from balatro_wrappers import IDLE_ACTION_TYPES, RunWrapper, make_base_env, make_env, run_wrapper_of  # noqa: E402

MODEL = ROOT / "runs" / "run07_s1" / "final.zip"
needs_model = pytest.mark.skipif(not MODEL.exists(), reason="run07_s1 model not present (runs/ is git-ignored)")


def _random_episode(env, rng):
    obs, _ = env.reset(seed=int(rng.integers(1, 10_000)))
    rewards, done, term, trunc, info = [], False, False, False, {}
    while not done:
        obs, r, term, trunc, info = env.step(int(rng.choice(np.flatnonzero(env.action_masks()))))
        rewards.append(r)
        done = term or trunc
    return rewards, term, trunc, info


def test_step_cap_truncation_gets_no_loss_penalty_and_a_game_over_still_does():
    rng = np.random.default_rng(3)
    capped = RunWrapper(make_base_env(max_steps=3, seed_prefix="TEST"))
    rewards, term, trunc, info = _random_episode(capped, rng)
    assert trunc and not term and len(rewards) == 3
    extra = rewards[-1] - capped.r_step                      # only whole blind/ante bonuses may remain
    assert extra >= -1e-9 and abs(extra - round(extra)) < 1e-9
    assert info["run/agent_steps"] == 3 and sum(info["run/action_counts"].values()) == 3
    lost = RunWrapper(make_base_env(max_steps=600, seed_prefix="TEST"))
    rewards, term, trunc, info = _random_episode(lost, rng)   # random loses the first blind in about 9 steps
    assert term and not trunc
    assert rewards[-1] == pytest.approx(lost.r_step + lost.r_loss)
    assert info["run/won"] is False and set(info["run/action_counts"]).isdisjoint({"SortHandRank", "SwapHandLeft"})


def test_agent_step_cap_counts_only_agent_steps():
    env = RunWrapper(make_base_env(max_steps=600, seed_prefix="TEST"), max_agent_steps=5)
    rng = np.random.default_rng(4)
    rewards, term, trunc, info = _random_episode(env, rng)
    assert trunc or term
    assert info["run/agent_steps"] <= 5 and len(rewards) == info["run/agent_steps"]


def test_scripted_steps_cost_nothing_and_are_not_agent_steps():
    env = make_env(seed_prefix="TEST")
    env.reset(seed=7)
    rw = run_wrapper_of(env)
    a = int(np.flatnonzero(env.action_masks())[0])             # SelectBlind
    rw.scripted = True
    _, r, _, _, _ = env.step(a)
    rw.scripted = False
    assert r == 0.0 and rw._agent_steps == 0 and not rw._action_counts  # noqa: SLF001
    a = int(np.flatnonzero(env.action_masks())[0])
    _, r, _, _, _ = env.step(a)
    assert r == pytest.approx(rw.r_step) and rw._agent_steps == 1 and sum(rw._action_counts.values()) == 1  # noqa: SLF001
    assert not set(rw._action_counts) & {t for t in IDLE_ACTION_TYPES}  # noqa: SLF001


@needs_model
def test_shop_in_loop_reward_is_agent_steps_plus_game_progress_and_the_cap_counts_agent_steps():
    from sb3_contrib import MaskablePPO
    from shop_in_loop import ScriptedShopWrapper
    from train_ppo_baseline import make_env as train_make_env

    model = MaskablePPO.load(MODEL, device="cpu")
    env = train_make_env(0, True, 600, True, honest_menu=True, shop="C")()
    rw = run_wrapper_of(env)
    obs, _ = env.reset(seed=100_003)
    total, done, n = 0.0, False, 0
    while not done:
        obs, r, term, trunc, info = env.step(int(model.predict(obs, action_masks=env.action_masks(), deterministic=True)[0]))
        total += r
        n += 1
        done = term or trunc
    assert info["shop/scripted_steps"] > 0 and info["run/agent_steps"] == n
    terminal = (rw.r_win if info["run/won"] else rw.r_loss) if term else rw.r_truncation
    expected = n * rw.r_step + info["run/blinds_beaten"] * rw.r_blind + (info["run/ante"] - 1) * rw.r_ante + terminal
    assert total == pytest.approx(expected)
    env.close()
    # the cap: 20 agent decisions, although the env took more steps for the shop
    env = train_make_env(0, True, 20, True, honest_menu=True, shop="C")()
    obs, _ = env.reset(seed=100_003)
    done, n = False, 0
    while not done:
        obs, r, term, trunc, info = env.step(int(model.predict(obs, action_masks=env.action_masks(), deterministic=True)[0]))
        n += 1
        done = term or trunc
    assert trunc and not term and n == 20 == info["run/agent_steps"]
    extra = r - run_wrapper_of(env).r_step - run_wrapper_of(env).r_truncation   # no loss penalty; a blind bonus may remain
    assert info["shop/scripted_steps"] > 0 and extra >= -1e-9 and abs(extra - round(extra)) < 1e-9
    env.close()


def test_curve_exporter_knows_the_menu_weights_and_action_shares():
    from export_tb_curves import OPTIONAL
    assert {"menu/w_low", "menu/w_high", "menu/w_hidden", "balatro/truncations", "actions/Discard"} <= set(OPTIONAL)
