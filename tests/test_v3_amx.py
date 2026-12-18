"""Unit & integration tests for M5 Pro Tier 2 AMX rollout actor (`scripts/v3_amx.py` + `scripts/v3_amx.cpp`)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import gymnasium as gym
import numpy as np
import pytest
import torch as th
import torch.nn as nn

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

import native_env  # noqa: E402
import v3_amx  # noqa: E402
import v3_buffer  # noqa: E402
import v3_mps  # noqa: E402
import v3_policy  # noqa: E402
import v3_train as v3t  # noqa: E402


@pytest.mark.skipif(not v3_amx.amx_actor_available(), reason="requires Apple Silicon Accelerate AMX dylib")
def test_amx_actor_matches_v3_policy_real_balatro_states(tmp_path):
    """AMXRolloutActor matches exact CPU V3Policy across real hand/blind/shop states and GCD=0 vs 1 is bit-identical."""
    pytest.importorskip("balatro_native")
    env = v3t.RecordingNativeVecEnv(
        [f"AMXTESTx{i}" for i in range(8)],
        honest_menu=True, discard_menu=True, actions=2304, max_steps=1000,
        threads=2, shop_actions=True, obs_version="v3", reward_mode="v3",
        shop_visit_cap=30, hand_cap=8, deal_log=tmp_path / "deals.jsonl",
    )
    try:
        env._reset_seeds()
        obs = env.reset()
        th.manual_seed(42)
        pol = v3_policy.V3Policy(env.observation_space, env.action_space, lambda _: 3e-4)
        # Randomize zero-initialized heads so slot_head, shop_head, and menu bias are non-trivial.
        with th.no_grad():
            pol.slot_head[-1].weight.normal_(0, 0.3)
            pol.slot_head[-1].bias.normal_(0, 0.3)
            pol.shop_out.weight.normal_(0, 0.3)
            pol.shop_out.bias.normal_(0, 0.3)
            pol.menu_weights.normal_(0, 0.5)
        pol.train(False)
        buf = v3_buffer.V3RolloutBuffer(8, env.observation_space, env.action_space, "cpu", n_envs=8)
        assert v3_amx.can_use_amx_actor(pol, buf)

        actor_gcd = v3_amx.AMXRolloutActor(pol, use_gcd=1)
        actor_seq = v3_amx.AMXRolloutActor(pol, use_gcd=0)

        max_v_diff = 0.0
        max_lp_diff = 0.0
        for _ in range(50):
            masks = env.action_masks()
            obs_t = {k: th.from_numpy(v) for k, v in obs.items()}
            th.manual_seed(999)
            a1, v1, lp1 = actor_gcd.forward_rollout(obs, masks)
            th.manual_seed(999)
            a0, v0, lp0 = actor_seq.forward_rollout(obs, masks)
            assert th.equal(a1, a0)
            assert th.equal(v1, v0)
            assert th.equal(lp1, lp0)
            with th.no_grad():
                v_ref, lp_ref, _ = pol.evaluate_actions(obs_t, a1, action_masks=th.from_numpy(masks))
            max_v_diff = max(max_v_diff, (v1.flatten() - v_ref.flatten()).abs().max().item())
            max_lp_diff = max(max_lp_diff, (lp1 - lp_ref).abs().max().item())
            obs, _, _, _ = env.step(a1.numpy())
        assert max_v_diff < 1e-4, f"value max_diff={max_v_diff}"
        assert max_lp_diff < 1e-4, f"log_prob max_diff={max_lp_diff}"
    finally:
        env.close()


@pytest.mark.skipif(not v3_amx.amx_actor_available(), reason="requires Apple Silicon Accelerate AMX dylib")
def test_amx_actor_handles_batch_over_16_and_negative_card_features():
    """Chunking B > 16 never overflows stack buffers and matches V3Policy even with negative hand_card entries."""
    obs_sp = native_env.observation_space(2304, True, None, False, "v3", True, 8)
    act_sp = gym.spaces.Discrete(2304)
    th.manual_seed(17)
    pol = v3_policy.V3Policy(obs_sp, act_sp, lambda _: 3e-4)
    with th.no_grad():
        pol.slot_head[-1].weight.normal_(0, 0.3)
        pol.slot_head[-1].bias.normal_(0, 0.3)
        pol.menu_weights.normal_(0, 0.5)
    pol.train(False)
    actor = v3_amx.AMXRolloutActor(pol, use_gcd=1)

    B = 24
    rng = np.random.default_rng(7)
    obs_np = {k: np.zeros((B, *sp.shape), dtype=np.float32) for k, sp in obs_sp.spaces.items()}
    obs_np["global"][:, 1] = 1.0
    obs_np["global"][:, 13] = 1.0
    obs_np["global"][:, 14] = 1.0
    obs_np["global"][:, 15] = 8.0 / 15.0
    obs_np["v3"][:, 184] = 6.0 / 16.0
    obs_np["entity_counts"][:, 0] = 6.0
    obs_np["hand_card"][:, :6, :] = rng.uniform(-0.5, 0.5, size=(B, 6, 15)).astype(np.float32)
    obs_np["hand_card"][:, :6, 0] = rng.integers(2, 15, size=(B, 6)).astype(np.float32) / 14.0
    obs_np["hand_card"][:, :6, 1] = rng.integers(0, 4, size=(B, 6)).astype(np.float32) / 3.0
    obs_np["hand_card"][:, :6, 7] = 0.0
    masks_np = np.zeros((B, 2304), dtype=bool)
    masks_np[:, :436] = True

    th.manual_seed(3)
    acts, vals, lps = actor.forward_rollout(obs_np, masks_np)
    assert acts.shape == (B,) and vals.shape == (B, 1) and lps.shape == (B,)
    with th.no_grad():
        obs_t = {k: th.from_numpy(v) for k, v in obs_np.items()}
        v_ref, lp_ref, _ = pol.evaluate_actions(obs_t, acts, action_masks=th.from_numpy(masks_np))
    assert (vals.flatten() - v_ref.flatten()).abs().max().item() < 1e-4
    assert (lps - lp_ref).abs().max().item() < 1e-4


@pytest.mark.skipif(not v3_amx.amx_actor_available(), reason="requires Apple Silicon Accelerate AMX dylib")
def test_float_to_u8_exact_accepts_integers_and_rejects_bad_values():
    """Zero-allocation C++ float_to_u8_exact matches uint8 exactness for integers, fractions, negatives, >255, NaN."""
    good = np.arange(256, dtype=np.float32)
    dst = np.empty(256, dtype=np.uint8)
    assert v3_amx.float_to_u8_exact(good, dst) is True
    assert np.array_equal(dst, np.arange(256, dtype=np.uint8))

    for bad_val in (-1.0, 256.0, 1.5, float("nan"), float("inf")):
        arr = np.array([0.0, 12.0, bad_val, 255.0], dtype=np.float32)
        out = np.empty(4, dtype=np.uint8)
        assert v3_amx.float_to_u8_exact(arr, out) is False


@pytest.mark.skipif(not v3_amx.amx_actor_available(), reason="requires Apple Silicon Accelerate AMX dylib")
def test_bounds_guards_prevent_oob_write_on_oversized_inputs():
    """Shape mismatches in float_to_u8_exact, V3RolloutBuffer.add, and AMXRolloutActor fail loudly without OOB writes."""
    backing = np.full((2, 4), 99, dtype=np.uint8)
    oversized = np.ones((8,), dtype=np.float32)
    with pytest.raises(ValueError, match="shape mismatch"):
        v3_amx.float_to_u8_exact(oversized, backing[0])
    assert np.all(backing[1] == 99)

    obs_sp = native_env.observation_space(2304, True, None, False, "v3", True, 8)
    act_sp = gym.spaces.Discrete(2304)
    buf = v3_buffer.V3RolloutBuffer(2, obs_sp, act_sp, "cpu", n_envs=1)
    buf.observations["shop_refs"][1].fill(77)
    bad_obs = {k: np.zeros((1, *sp.shape), dtype=np.float32) for k, sp in obs_sp.spaces.items()}
    bad_obs["shop_refs"] = np.ones((2, *obs_sp.spaces["shop_refs"].shape), dtype=np.float32)
    with pytest.raises(ValueError):
        buf.add(
            bad_obs, np.zeros((1, 1), dtype=np.int64), np.zeros(1, dtype=np.float32),
            np.zeros(1, dtype=np.float32), th.zeros(1, 1), th.zeros(1), action_masks=np.ones((1, 2304), dtype=bool),
        )
    assert np.all(buf.observations["shop_refs"][1] == 77)

    pol = v3_policy.V3Policy(obs_sp, act_sp, lambda _: 3e-4)
    actor = v3_amx.AMXRolloutActor(pol, use_gcd=0)
    good_obs = {k: np.zeros((2, *sp.shape), dtype=np.float32) for k, sp in obs_sp.spaces.items()}
    with pytest.raises(ValueError):
        actor.forward_rollout({**good_obs, "hand_card": np.zeros((1, 8, 15), dtype=np.float32)}, np.ones((2, 2304), dtype=bool))
    with pytest.raises(ValueError):
        actor.forward_rollout(good_obs, np.ones((2, 100), dtype=bool))


@pytest.mark.skipif(not v3_amx.amx_actor_available(), reason="requires Apple Silicon Accelerate AMX dylib")
@pytest.mark.parametrize(
    "kwargs",
    [
        {"net_arch": {"pi": [128], "vf": [128, 128]}},
        {"net_arch": {"pi": [256, 128], "vf": [128, 128]}},
        {"net_arch": {"pi": [128, 128, 128], "vf": [128, 128]}},
        {"net_arch": {"pi": [128, 128], "vf": [128]}},
        {"activation_fn": nn.ReLU},
        {"activation_fn": nn.Tanh},
    ],
)
def test_amx_actor_rejects_non_matching_architectures(kwargs):
    """Non-default actor/critic architectures fail can_use_amx_actor cleanly and fall back to Tier 1/CPU."""
    obs_sp = native_env.observation_space(2304, True, None, False, "v3", True, 8)
    act_sp = gym.spaces.Discrete(2304)
    pol = v3_policy.V3Policy(obs_sp, act_sp, lambda _: 3e-4, **kwargs)
    buf = v3_buffer.V3RolloutBuffer(4, obs_sp, act_sp, "cpu", n_envs=2)
    assert not v3_amx.can_use_amx_actor(pol, buf)


@pytest.mark.skipif(
    not (v3_mps.mps_hybrid_available() and v3_amx.amx_actor_available()),
    reason="requires Apple Silicon MPS + Accelerate AMX",
)
def test_tier2_amx_stop_and_resume_bit_identical(monkeypatch, tmp_path):
    """Uninterrupted vs --stop-at + --resume under Tier 2 (MPS + AMX) is bit-for-bit identical."""
    pytest.importorskip("balatro_native")
    from sb3_contrib import MaskablePPO
    import test_v3_trainer as tvt
    if not tvt.HAS_SETTER:
        pytest.skip("needs native module with set_episode_count")

    monkeypatch.delenv("BALATRO_MPS_HYBRID", raising=False)
    monkeypatch.delenv("BALATRO_AMX_ACTOR", raising=False)

    argv = [
        "--policy", "v3", "--native", "--discard-menu", "--shop-actions", "--obs-version", "v3", "--actions", "2304",
        "--max-steps", "1000", "--shop-visit-cap", "30", "--reward", "v3", "--n-envs", "4", "--n-steps", "64",
        "--batch-size", "128", "--n-epochs", "2", "--gamma", "0.99", "--gae-lambda", "0.95",
        "--lr", "3e-4", "--lr-schedule", "linear", "--lr-final", "3e-5",
        "--ent-coef", "0.03", "--ent-schedule", "linear", "--ent-final", "0.005",
        "--schedule-steps", "1024", "--norm-reward", "--seed-in-prefix", "--seed", "1",
        "--torch-threads", "1", "--native-threads", "2", "--ckpt-updates", "1",
    ]
    d_full = tmp_path / "full"
    d_split = tmp_path / "split"
    d_full.mkdir()
    d_split.mkdir()

    tvt.run_main(monkeypatch, d_full, [*argv, "--timesteps", "512", "--run-name", "T2"])
    full_root = next((d_full / "runs").glob("*/T2"))
    m_full = json.loads((full_root / "manifest.json").read_text())
    assert m_full["v3"]["mps_hybrid"] is True
    assert m_full["v3"]["amx_actor"] is True

    calls = [0]
    def stop_on_second(_d):
        calls[0] += 1
        return calls[0] >= 2

    monkeypatch.setattr(v3t, "deadline_passed", stop_on_second)
    tvt.run_main(monkeypatch, d_split, [*argv, "--timesteps", "512", "--stop-at", "23:59", "--run-name", "T2"])
    split_root = next((d_split / "runs").glob("*/T2"))
    ckpt = split_root / "ckpt" / "ppo_256_steps.zip"
    assert ckpt.is_file()

    monkeypatch.setattr(v3t, "deadline_passed", lambda _d: False)
    tvt.run_main(monkeypatch, d_split, [*argv, "--timesteps", "512", "--resume", str(ckpt), "--run-name", "T2"])

    m_a = MaskablePPO.load(str(full_root / "final.zip"), device="cpu")
    m_b = MaskablePPO.load(str(split_root / "final.zip"), device="cpu")
    for (n1, p1), (n2, p2) in zip(m_a.policy.named_parameters(), m_b.policy.named_parameters()):
        assert n1 == n2
        assert th.equal(p1, p2), f"param {n1} differed between full and split Tier 2 resume!"
    full_rows = [json.loads(l) for l in (full_root / "deals.jsonl").read_text().splitlines() if l.strip()]
    split_rows = [json.loads(l) for l in (split_root / "deals.jsonl").read_text().splitlines() if l.strip()]
    assert [r for r in split_rows if r["event"] != "resume"] == full_rows
    assert len([r for r in split_rows if r["event"] == "resume"]) == 4


@pytest.mark.skipif(
    not (v3_mps.mps_hybrid_available() and v3_amx.amx_actor_available()),
    reason="requires Apple Silicon MPS + Accelerate AMX",
)
def test_tier2_resume_guards_and_tier1_backward_compat(monkeypatch, tmp_path, capsys):
    """Tier 2 resume refuses if AMX disabled; Tier 1 manifests stay on Tier 1 without switching to AMX."""
    pytest.importorskip("balatro_native")
    import test_v3_trainer as tvt
    if not tvt.HAS_SETTER:
        pytest.skip("needs native module with set_episode_count")

    argv = [
        "--policy", "v3", "--native", "--discard-menu", "--shop-actions", "--obs-version", "v3", "--actions", "2304",
        "--max-steps", "1000", "--shop-visit-cap", "30", "--reward", "v3", "--n-envs", "2", "--n-steps", "64",
        "--batch-size", "64", "--n-epochs", "1", "--gamma", "0.99", "--gae-lambda", "0.95",
        "--lr", "3e-4", "--lr-schedule", "linear", "--lr-final", "3e-5",
        "--ent-coef", "0.03", "--ent-schedule", "linear", "--ent-final", "0.005",
        "--schedule-steps", "512", "--norm-reward", "--seed-in-prefix", "--seed", "1",
        "--torch-threads", "1", "--native-threads", "1", "--ckpt-updates", "1",
    ]
    calls = [0]
    def stop_on_second(_d):
        calls[0] += 1
        return calls[0] >= 2
    monkeypatch.setattr(v3t, "deadline_passed", stop_on_second)
    tvt.run_main(monkeypatch, tmp_path, [*argv, "--timesteps", "256", "--stop-at", "23:59", "--run-name", "T2G"])
    root = next((tmp_path / "runs").glob("*/T2G"))
    ckpt = root / "ckpt" / "ppo_128_steps.zip"
    m_path = root / "manifest.json"
    orig_text = m_path.read_text()

    monkeypatch.setattr(v3t, "deadline_passed", lambda _d: False)
    monkeypatch.setenv("BALATRO_AMX_ACTOR", "0")
    with pytest.raises(SystemExit):
        tvt.run_main(monkeypatch, tmp_path, [*argv, "--timesteps", "256", "--resume", str(ckpt), "--run-name", "T2G"])
    assert "v3.amx_actor=True" in capsys.readouterr().err
    assert m_path.read_text() == orig_text

    # Simulate a Tier 1 manifest (mps_hybrid=True, no amx_actor key) and verify resume stays on Tier 1.
    d_t1 = tmp_path / "t1"
    d_t1.mkdir()
    monkeypatch.setenv("BALATRO_AMX_ACTOR", "0")
    calls[0] = 0
    monkeypatch.setattr(v3t, "deadline_passed", stop_on_second)
    tvt.run_main(monkeypatch, d_t1, [*argv, "--timesteps", "256", "--stop-at", "23:59", "--run-name", "T1B"])
    t1_root = next((d_t1 / "runs").glob("*/T1B"))
    t1_ckpt = t1_root / "ckpt" / "ppo_128_steps.zip"
    t1_mpath = t1_root / "manifest.json"
    t1_m = json.loads(t1_mpath.read_text())
    t1_m["v3"].pop("amx_actor", None)
    t1_mpath.write_text(json.dumps(t1_m, indent=2))

    monkeypatch.delenv("BALATRO_AMX_ACTOR", raising=False)
    monkeypatch.setattr(v3t, "deadline_passed", lambda _d: False)
    tvt.run_main(monkeypatch, d_t1, [*argv, "--timesteps", "256", "--resume", str(t1_ckpt), "--run-name", "T1B"])
    t1_after = json.loads(t1_mpath.read_text())
    rec_v3 = t1_after["recoveries"][-1]["v3"]
    assert rec_v3["mps_hybrid"] is True
    assert rec_v3["amx_actor"] is False
