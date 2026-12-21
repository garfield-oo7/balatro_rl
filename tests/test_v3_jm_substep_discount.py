"""Unit and CLI tests for --jm-substep-gamma / --jm-substep-lambda on joker-move sub-steps."""
import json
import sys
from pathlib import Path

import gymnasium as gym
import numpy as np
import pytest
import torch as th

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import train_ppo_baseline as tpb  # noqa: E402
from v3_buffer import V3RolloutBuffer  # noqa: E402


def _make_buf(steps: int, *, gamma: float = 0.99, gae_lambda: float = 0.95,
              substep_gamma: float = 1.0, substep_lambda: float = 1.0) -> V3RolloutBuffer:
    obs_sp = gym.spaces.Dict({"x": gym.spaces.Box(-1.0, 1.0, shape=(2,), dtype=np.float32)})
    act_sp = gym.spaces.Discrete(4)
    return V3RolloutBuffer(
        steps, obs_sp, act_sp, device="cpu", gae_lambda=gae_lambda, gamma=gamma, n_envs=1,
        substep_gamma=substep_gamma, substep_lambda=substep_lambda,
    )


def test_substep_discount_penalizes_useless_fidget_and_rewards_useful_move():
    # 3 sub-steps (one full joker move: Begin -> PickFrom -> PickTo) followed by 1 committing step.
    # Case 1: useless move (V stays 10.0 everywhere, real step gets expected reward so real advantage = 0).
    buf = _make_buf(4, gamma=0.99, gae_lambda=0.95, substep_gamma=0.997, substep_lambda=0.95)
    buf.values[:, 0] = np.array([10.0, 10.0, 10.0, 10.0], dtype=np.float32)
    buf.rewards[:, 0] = np.array([0.0, 0.0, 0.0, 0.1], dtype=np.float32)  # 0.1 + 0.99*10 - 10 = 0.0
    buf.episode_starts[:, 0] = 0.0
    buf.substeps[:, 0] = np.array([True, True, True, False], dtype=bool)
    buf.compute_returns_and_advantage(th.tensor([10.0]), np.array([False]))
    assert abs(float(buf.advantages[3, 0])) < 1e-5
    # Every sub-step of a useless move gets strictly negative advantage (delta = -0.03 per sub-step).
    assert float(buf.advantages[2, 0]) == pytest.approx(-0.03, abs=1e-4)
    assert float(buf.advantages[0, 0]) < -0.08

    # Case 2: useful move raises V from 10.0 to 11.5 on PickTo -> strongly positive advantage on all 3 sub-steps.
    buf2 = _make_buf(4, gamma=0.99, gae_lambda=0.95, substep_gamma=0.997, substep_lambda=0.95)
    buf2.values[:, 0] = np.array([10.0, 10.0, 10.0, 11.5], dtype=np.float32)
    buf2.rewards[:, 0] = np.array([0.0, 0.0, 0.0, 0.115], dtype=np.float32)
    buf2.episode_starts[:, 0] = 0.0
    buf2.substeps[:, 0] = np.array([True, True, True, False], dtype=bool)
    buf2.compute_returns_and_advantage(th.tensor([11.5]), np.array([False]))
    assert float(buf2.advantages[2, 0]) > 1.4
    assert float(buf2.advantages[0, 0]) > 1.2


def test_substep_lambda_decays_piggybacking_on_long_fidget_chain():
    # 10 useless moves (30 substeps) before a lucky committing action with A_real = +2.0.
    T = 31
    b_old = _make_buf(T, gamma=0.99, gae_lambda=0.95, substep_gamma=1.0, substep_lambda=1.0)
    b_new = _make_buf(T, gamma=0.99, gae_lambda=0.95, substep_gamma=0.997, substep_lambda=0.95)
    for b in (b_old, b_new):
        b.values[:, 0] = 10.0
        b.rewards[:, 0] = 0.0
        b.rewards[30, 0] = 2.1  # delta_30 = 2.1 + 0.99*10 - 10 = +2.0
        b.episode_starts[:, 0] = 0.0
        b.substeps[:30, 0] = True
        b.substeps[30, 0] = False
        b.compute_returns_and_advantage(th.tensor([10.0]), np.array([False]))
    # Old gamma=1, lam=1 lets step 0 inherit 100% of +2.0.
    assert float(b_old.advantages[0, 0]) == pytest.approx(2.0, abs=1e-4)
    # New gamma=0.997, lam=0.95 turns step 0 strictly negative despite A_real = +2.0.
    assert float(b_new.advantages[0, 0]) < 0.0


def test_no_substeps_path_unchanged():
    b1 = _make_buf(8, gamma=0.99, gae_lambda=0.95, substep_gamma=1.0, substep_lambda=1.0)
    b2 = _make_buf(8, gamma=0.99, gae_lambda=0.95, substep_gamma=0.997, substep_lambda=0.95)
    rng = np.random.default_rng(7)
    vals = rng.normal(5.0, 1.0, size=(8, 1)).astype(np.float32)
    rews = rng.normal(0.2, 0.5, size=(8, 1)).astype(np.float32)
    for b in (b1, b2):
        b.values[:] = vals
        b.rewards[:] = rews
        b.compute_returns_and_advantage(th.tensor([4.0]), np.array([False]))
    np.testing.assert_array_equal(b1.advantages, b2.advantages)
    np.testing.assert_array_equal(b1.returns, b2.returns)


def test_cli_validation_and_resume_guard(capsys):
    base = ["--policy", "v3", "--native", "--discard-menu", "--shop-actions", "--seed-in-prefix",
            "--obs-version", "v3", "--n-envs", "2", "--n-steps", "64", "--batch-size", "64"]
    p = tpb.build_parser()
    # Refused without --joker-moves
    with pytest.raises(SystemExit):
        args = p.parse_args([*base, "--jm-substep-gamma", "0.997"])
        tpb.check_args(p, args)
    assert "require --joker-moves" in capsys.readouterr().err

    # Out-of-range refused
    for bad in ("0.0", "-0.5", "1.01", "nan"):
        with pytest.raises(SystemExit):
            args = p.parse_args([*base, "--joker-moves", "--jm-substep-gamma", bad])
            tpb.check_args(p, args)
        assert "in (0, 1]" in capsys.readouterr().err

    # Valid with --joker-moves
    args = p.parse_args([*base, "--joker-moves", "--jm-substep-gamma", "0.997", "--jm-substep-lambda", "0.95"])
    tpb.check_args(p, args)
    assert tpb.jm_substep_gamma(args) == pytest.approx(0.997)
    assert tpb.jm_substep_lambda(args) == pytest.approx(0.95)

    # Resume refuses mismatched substep discount
    old_man = {"v3": {"joker_moves_ent_mode": "weighted_real",
                      "joker_moves_substep_gamma": 1.0, "joker_moves_substep_lambda": 1.0}}
    with pytest.raises(SystemExit):
        tpb.check_resume_jm_ent_mode(p, args, old_man)
    assert "substep (gamma, lambda)" in capsys.readouterr().err

    # Resume passes when matching
    old_man["v3"]["joker_moves_substep_gamma"] = 0.997
    old_man["v3"]["joker_moves_substep_lambda"] = 0.95
    tpb.check_resume_jm_ent_mode(p, args, old_man)


def test_v3_maskable_ppo_save_and_resume_restores_substep_discount(tmp_path):
    from stable_baselines3.common.vec_env import DummyVecEnv
    from v3_buffer import V3MaskablePPO

    class TinyEnv(gym.Env):
        def __init__(self):
            self.observation_space = gym.spaces.Dict({"x": gym.spaces.Box(-1, 1, (4,), np.float32)})
            self.action_space = gym.spaces.Discrete(4)

        def reset(self, seed=None, options=None):
            return {"x": np.zeros(4, np.float32)}, {}

        def step(self, a):
            return {"x": np.zeros(4, np.float32)}, 0.0, True, False, {}

        def action_masks(self):
            return np.ones(4, dtype=bool)

    env = DummyVecEnv([TinyEnv])
    m = V3MaskablePPO(
        "MultiInputPolicy", env, n_steps=8, batch_size=4, rollout_buffer_class=V3RolloutBuffer,
        substep_gamma=0.997, substep_lambda=0.95, verbose=0,
    )
    assert m.rollout_buffer.substep_gamma == pytest.approx(0.997)
    assert m.rollout_buffer.substep_lambda == pytest.approx(0.95)
    zp = tmp_path / "ckpt.zip"
    m.save(zp)
    m2 = V3MaskablePPO.load(
        zp, env=env, rollout_buffer_class=V3RolloutBuffer, substep_gamma=0.997, substep_lambda=0.95,
    )
    assert m2.rollout_buffer.substep_gamma == pytest.approx(0.997)
    assert m2.rollout_buffer.substep_lambda == pytest.approx(0.95)

