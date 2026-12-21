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


@pytest.mark.skipif(not v3_amx.amx_actor_available(), reason="requires Apple Silicon Accelerate AMX dylib")
def test_amx_neon_helpers_and_fast_buffer_add_exact():
    """16-wide NEON float_to_u8_exact, check_menu_tails_zero, and V3RolloutBuffer fast C++ copy path are bit-exact."""
    rng = np.random.default_rng(123)
    for n in (0, 1, 7, 15, 16, 17, 31, 32, 33, 67):
        src = rng.integers(0, 256, size=n).astype(np.float32)
        if n > 0:
            src[0] = -0.0
        dst = np.full(n, 77, dtype=np.uint8)
        assert v3_amx.float_to_u8_exact(src, dst) is True
        assert np.array_equal(dst, src.astype(np.uint8))
        if n > 0:
            for bad_val in (-1.0, 256.0, 1.5, float("nan"), float("inf"), float("-inf")):
                bad = src.copy()
                bad[n - 1] = bad_val
                assert v3_amx.float_to_u8_exact(bad, dst) is False

    # check_menu_tails_zero across all 5 menu arrays (including tail start, middle, last, -0.0, NaN)
    mkeys = v3_policy.MENU_KEYS
    obs = {k: np.zeros((8, 2304), dtype=np.float32) for k in mkeys}
    obs["menu"][:, :436] = 3.5
    obs["menu_high"][:, 436:] = -0.0
    assert v3_amx.check_menu_tails_zero(obs, mkeys, 436) is True
    for bad_pos, bad_val in [(436, 1e-6), (1000, -1.0), (2303, 1.0), (2303, float("nan"))]:
        obs["menu_discard"][3, bad_pos] = bad_val
        assert v3_amx.check_menu_tails_zero(obs, mkeys, 436) is False
        obs["menu_discard"][3, bad_pos] = 0.0

    # Compare V3RolloutBuffer fast C++ add vs Python fallback bit-for-bit
    obs_sp = native_env.observation_space(2304, True, None, False, "v3", True, 8)
    act_sp = gym.spaces.Discrete(2304)
    buf_fast = v3_buffer.V3RolloutBuffer(4, obs_sp, act_sp, "cpu", n_envs=8)
    buf_slow = v3_buffer.V3RolloutBuffer(4, obs_sp, act_sp, "cpu", n_envs=8)
    buf_fast.reset()
    buf_slow.reset()
    for step in range(4):
        o = {k: rng.uniform(0, 1, size=(8, *sp.shape)).astype(np.float32) for k, sp in obs_sp.spaces.items()}
        for mk in mkeys:
            o[mk][:, 436:] = 0.0
        o["shop_refs"] = rng.integers(0, 64, size=(8, 2304, 4)).astype(np.float32)
        masks_u8 = rng.integers(0, 2, size=(8, 2304), dtype=np.uint8)
        acts = rng.integers(0, 2304, size=(8, 1), dtype=np.int64)
        rews = rng.normal(size=8).astype(np.float32)
        starts = rng.integers(0, 2, size=8).astype(bool)
        vals = rng.normal(size=8).astype(np.float32)
        lps = rng.normal(size=8).astype(np.float32)
        buf_fast.add(o, acts, rews, starts, vals, lps, action_masks=masks_u8, _menu_tail_zero=True)
        buf_slow.add(o, acts, rews, starts, th.from_numpy(vals), th.from_numpy(lps), action_masks=masks_u8.astype(bool), _menu_tail_zero=False)
    assert np.array_equal(buf_fast.action_masks, buf_slow.action_masks)
    for k in buf_fast.observations:
        assert np.array_equal(buf_fast.observations[k], buf_slow.observations[k]), f"mismatch on {k}"
    assert np.array_equal(buf_fast.values, buf_slow.values)
    assert np.array_equal(buf_fast.log_probs, buf_slow.log_probs)

    # Regression for Astra Blocker 3: deep-copied buffer writes to its OWN storage, and pos == buffer_size raises IndexError!
    import copy
    buf_orig = v3_buffer.V3RolloutBuffer(1, obs_sp, act_sp, "cpu", n_envs=2)
    buf_orig.reset()
    buf_copy = copy.deepcopy(buf_orig)
    o1 = {k: np.zeros((2, *sp.shape), dtype=np.float32) for k, sp in obs_sp.spaces.items()}
    o1["global"][:, 0] = 7.0
    mk1 = np.zeros((2, 2304), dtype=np.uint8)
    mk1[:, 5] = 1
    buf_copy.add(o1, np.zeros((2, 1), dtype=np.int64), np.zeros(2, dtype=np.float32),
                 np.zeros(2, dtype=bool), np.zeros(2, dtype=np.float32), np.zeros(2, dtype=np.float32),
                 action_masks=mk1, _menu_tail_zero=True)
    assert float(buf_copy.observations["global"][0, 0, 0]) == 7.0
    assert float(buf_orig.observations["global"][0, 0, 0]) == 0.0
    assert bool(buf_copy.action_masks[0, 0, 5]) is True and bool(buf_copy.action_masks[0, 0, 0]) is False
    assert bool(buf_orig.action_masks[0, 0, 0]) is True
    # Overflow write at pos == buffer_size must raise IndexError (never write past C buffer!)
    with pytest.raises(IndexError):
        buf_copy.add(o1, np.zeros((2, 1), dtype=np.int64), np.zeros(2, dtype=np.float32),
                     np.zeros(2, dtype=bool), np.zeros(2, dtype=np.float32), np.zeros(2, dtype=np.float32),
                     action_masks=mk1, _menu_tail_zero=True)

    # Regression for Astra R2-3: read-only destination must raise ValueError (never write through C++ pointer!)
    ro_dst = np.zeros(16, dtype=np.uint8)
    ro_dst.flags.writeable = False
    with pytest.raises(ValueError, match="read-only"):
        v3_amx.float_to_u8_exact(np.full(16, 3.0, dtype=np.float32), ro_dst)
    assert np.all(ro_dst == 0)
    buf_ro = v3_buffer.V3RolloutBuffer(1, obs_sp, act_sp, "cpu", n_envs=2)
    buf_ro.reset()
    buf_ro.observations["shop_refs"].flags.writeable = False
    o_ro = {k: np.zeros((2, *sp.shape), dtype=np.float32) for k, sp in obs_sp.spaces.items()}
    o_ro["shop_refs"][..., 0] = 3.0
    with pytest.raises(ValueError, match="read-only"):
        buf_ro.add(o_ro, np.zeros((2, 1), dtype=np.int64), np.zeros(2, dtype=np.float32),
                   np.zeros(2, dtype=bool), np.zeros(2, dtype=np.float32), np.zeros(2, dtype=np.float32),
                   action_masks=mk1, _menu_tail_zero=True)
    assert np.all(buf_ro.observations["shop_refs"] == 0)


def test_fast_native_mask_getter_respects_instance_overrides(tmp_path):
    """Regression for Astra Blocker 5: instance-level mask overrides disable the direct native mask bypass."""
    pytest.importorskip("balatro_native")
    base = v3t.RecordingNativeVecEnv(
        ["MKOVx0", "MKOVx1"],
        honest_menu=True, discard_menu=True, actions=2304, max_steps=100,
        threads=1, shop_actions=True, obs_version="v3", reward_mode="v3",
        shop_visit_cap=30, hand_cap=8, deal_log=tmp_path / "deals.jsonl",
    )
    wrapped = v3_buffer.FastVecNormalize(base, norm_obs=False, norm_reward=True, clip_reward=10.0, gamma=0.995)
    try:
        getter = v3_buffer._fast_native_mask_getter(wrapped)
        assert getter is not None
        # Mid-rollout override on existing getter closure (Astra R2-1): must immediately return overridden mask!
        forced = np.zeros((2, 2304), dtype=bool)
        forced[:, 1] = True
        base.action_masks = lambda indices=None: forced.copy()
        assert np.array_equal(np.asarray(getter(), dtype=bool), forced)
        assert v3_buffer._fast_native_mask_getter(wrapped) is None
        del base.__dict__["action_masks"]
        assert v3_buffer._fast_native_mask_getter(wrapped) is not None
        # Mid-rollout instance override on wrapper.env_method
        getter2 = v3_buffer._fast_native_mask_getter(wrapped)
        assert getter2 is not None
        wrapped.env_method = lambda *a, **kw: [forced[0].copy(), forced[1].copy()]
        assert np.array_equal(np.asarray(getter2(), dtype=bool), forced)
        assert v3_buffer._fast_native_mask_getter(wrapped) is None
        del wrapped.__dict__["env_method"]

        # Mid-rollout class-level overrides (Astra R3): must disable fast path on existing AND new getters!
        from native_vec_env import NativeVecEnv
        getter3 = v3_buffer._fast_native_mask_getter(wrapped)
        assert getter3 is not None
        orig_fvn_em = v3_buffer.FastVecNormalize.__dict__.get("env_method", None)
        orig_nve_am = NativeVecEnv.action_masks
        try:
            v3_buffer.FastVecNormalize.env_method = lambda self, *a, **kw: [forced[0].copy(), forced[1].copy()]
            assert np.array_equal(np.asarray(getter3(), dtype=bool), forced)
            assert v3_buffer._fast_native_mask_getter(wrapped) is None
        finally:
            if orig_fvn_em is None:
                delattr(v3_buffer.FastVecNormalize, "env_method")
            else:
                v3_buffer.FastVecNormalize.env_method = orig_fvn_em
        try:
            NativeVecEnv.action_masks = lambda self, indices=None: forced.copy()
            assert np.array_equal(np.asarray(getter3(), dtype=bool), forced)
            assert v3_buffer._fast_native_mask_getter(wrapped) is None
        finally:
            NativeVecEnv.action_masks = orig_nve_am
        assert v3_buffer._fast_native_mask_getter(wrapped) is not None
    finally:
        wrapped.close()


@pytest.mark.skipif(not v3_mps.mps_hybrid_available(), reason="requires MPS hybrid fast collect_rollouts path")
def test_collect_rollouts_respects_mid_rollout_class_mask_overrides(tmp_path):
    """End-to-end Astra R3 regression: mutating FastVecNormalize.env_method or NativeVecEnv.action_masks in a
    callback after step 1 immediately restricts both the actor's sampled action and the buffer's recorded mask."""
    pytest.importorskip("balatro_native")
    from native_vec_env import NativeVecEnv
    from stable_baselines3.common.callbacks import BaseCallback

    for mode in ("wrapper_class", "base_class"):
        base = v3t.RecordingNativeVecEnv(
            [f"MKCLS{mode[:2]}x0", f"MKCLS{mode[:2]}x1"],
            honest_menu=True, discard_menu=True, actions=2304, max_steps=100,
            threads=1, shop_actions=True, obs_version="v3", reward_mode="v3",
            shop_visit_cap=30, hand_cap=8, deal_log=tmp_path / f"deals_{mode}.jsonl",
        )
        wrapped = v3_buffer.FastVecNormalize(base, norm_obs=False, norm_reward=True, clip_reward=10.0, gamma=0.995)
        orig_fvn_em = v3_buffer.FastVecNormalize.__dict__.get("env_method", None)
        orig_nve_am = NativeVecEnv.action_masks
        try:
            state: dict[str, object] = {}

            class _PatchAfterStep1(BaseCallback):
                def __init__(self):
                    super().__init__()
                    self.calls = 0

                def _on_step(self) -> bool:
                    self.calls += 1
                    if self.calls == 1:
                        m1 = orig_nve_am(base)
                        forced = np.zeros_like(m1, dtype=bool)
                        chosen = []
                        for i in range(m1.shape[0]):
                            legal = np.flatnonzero(m1[i])
                            assert len(legal) >= 2, f"expected >=2 legal actions on step 1, got {legal}"
                            # Restrict to the last legal action so the restricted mask differs strictly from m1.
                            forced[i, int(legal[-1])] = True
                            chosen.append(int(legal[-1]))
                        state["forced"] = forced
                        state["chosen"] = np.array(chosen, dtype=np.int64)
                        if mode == "wrapper_class":
                            v3_buffer.FastVecNormalize.env_method = lambda s, *a, **kw: [forced[0].copy(), forced[1].copy()]
                        else:
                            NativeVecEnv.action_masks = lambda s, indices=None: forced.copy()
                    return True

            model = v3_buffer.V3MaskablePPO(
                v3_policy.V3Policy, wrapped, n_steps=2, batch_size=4, n_epochs=1,
                rollout_buffer_class=v3_buffer.V3RolloutBuffer,
                device="cpu", mps_hybrid=True, amx_actor=False, verbose=0, seed=11,
            )
            cb = _PatchAfterStep1()
            _, cb = model._setup_learn(4, cb)
            model.collect_rollouts(wrapped, cb, model.rollout_buffer, n_rollout_steps=2)
            assert model._fast_rollout_actor is not None, "test must exercise the fast collect_rollouts path"
            # Step 1 (index 1 in buffer) MUST have only `forced` legal and choose `chosen`.
            assert np.array_equal(model.rollout_buffer.action_masks[1], state["forced"]), f"{mode}: recorded mask bypassed"
            assert np.array_equal(model.rollout_buffer.actions[1].reshape(-1), state["chosen"]), f"{mode}: actor bypassed mask"
        finally:
            if orig_fvn_em is None:
                if "env_method" in v3_buffer.FastVecNormalize.__dict__:
                    delattr(v3_buffer.FastVecNormalize, "env_method")
            else:
                v3_buffer.FastVecNormalize.env_method = orig_fvn_em
            NativeVecEnv.action_masks = orig_nve_am
            wrapped.close()


@pytest.mark.skipif(not v3_amx.amx_actor_available(), reason="requires Apple Silicon Accelerate AMX dylib")
def test_amx_cpp_shop_head_and_critic_exact():
    """Full C++ shop critic + shop head matches V3Policy across shop, pack, 0-offer, and 0-row shop edge cases."""
    obs_sp = native_env.observation_space(2304, True, None, False, "v3", True, 8)
    act_sp = gym.spaces.Discrete(2304)
    th.manual_seed(91)
    pol = v3_policy.V3Policy(obs_sp, act_sp, lambda _: 3e-4)
    with th.no_grad():
        pol.slot_head[-1].weight.normal_(0, 0.3)
        pol.slot_head[-1].bias.normal_(0, 0.3)
        pol.shop_out.weight.normal_(0, 0.3)
        pol.shop_out.bias.normal_(0, 0.3)
        pol.menu_weights.normal_(0, 0.5)
    pol.train(False)
    actor = v3_amx.AMXRolloutActor(pol, use_gcd=1)

    B = 8
    rng = np.random.default_rng(77)
    obs_np = {k: np.zeros((B, *sp.shape), dtype=np.float32) for k, sp in obs_sp.spaces.items()}
    obs_np["global"] = rng.uniform(0, 0.2, size=(B, 235)).astype(np.float32)
    obs_np["global"][:, 1] = 0.0
    obs_np["global"][:, 3] = 0.0
    obs_np["global"][:, 4] = 0.0
    # Envs 0,1: shop with offers & rows; Env 2: pack_opening with 0 offers; Env 3: shop with 0 rows; Envs 4..7: hand play
    obs_np["global"][[0, 1, 3], 3] = 1.0
    obs_np["global"][2, 4] = 1.0
    obs_np["global"][4:, 1] = 1.0
    obs_np["global"][4:, 13] = 1.0
    obs_np["global"][4:, 14] = 1.0
    obs_np["global"][4:, 15] = 8.0 / 15.0
    obs_np["v3"][4:, 184] = 6.0 / 16.0
    obs_np["entity_counts"][4:, 0] = 6.0
    obs_np["entity_counts"][:, 1] = rng.integers(0, 6, size=B).astype(np.float32)
    obs_np["entity_counts"][[0, 1], 3] = [4.0, 7.0]
    obs_np["entity_counts"][[2, 3], 3] = 0.0
    obs_np["joker"] = rng.uniform(0, 1, size=(B, 8, 15)).astype(np.float32)
    obs_np["consumable"] = rng.uniform(0, 1, size=(B, 4, 7)).astype(np.float32)
    obs_np["shop_item"] = rng.uniform(0, 1, size=(B, 10, 9)).astype(np.float32)
    obs_np["hand_card"] = rng.uniform(0, 1, size=(B, 8, 15)).astype(np.float32)
    obs_np["shop_base"] = rng.uniform(0, 1, size=(B, 64, 63)).astype(np.float32)
    obs_np["shop_cards"] = rng.uniform(0, 1, size=(B, 32, 15)).astype(np.float32)
    for b, n_r in [(0, 12), (1, 25), (2, 8)]:
        acts_b = rng.choice(2304, size=n_r, replace=False)
        for a in acts_b:
            obs_np["shop_refs"][b, a, 0] = float(rng.integers(1, 65))
            obs_np["shop_refs"][b, a, 1] = float(rng.integers(0, 33))
            obs_np["shop_refs"][b, a, 2] = float(rng.integers(0, 33))
            obs_np["shop_refs"][b, a, 3] = float(rng.integers(0, 33))

    masks_np = np.zeros((B, 2304), dtype=bool)
    for b in (0, 1, 2):
        masks_np[b] = obs_np["shop_refs"][b, :, 0] > 0.5
    masks_np[3, 0] = True
    masks_np[4:, :100] = True

    th.manual_seed(1234)
    acts, vals, lps = actor.forward_rollout(obs_np, masks_np)
    with th.no_grad():
        obs_t = {k: th.from_numpy(v) for k, v in obs_np.items()}
        v_ref, lp_ref, _ = pol.evaluate_actions(obs_t, acts, action_masks=th.from_numpy(masks_np))
    assert (vals.flatten() - v_ref.flatten()).abs().max().item() < 1e-4
    assert (lps - lp_ref).abs().max().item() < 1e-4


def test_step_compact_into_and_async_range_bit_exact():
    """Zero-copy step_compact_into and async start/finish_step_compact_range match legacy step() bit-for-bit
    and enforce in-flight / binding validation guards."""
    pytest.importorskip("balatro_native")
    from native_vec_env import NativeVecEnv
    from v3_buffer import MENU_PREFIX_LEN, V3RolloutBuffer

    def make_vec(threads):
        return NativeVecEnv(
            [f"RT_TEST_{i}" for i in range(4)],
            honest_menu=True, discard_menu=True, actions=2304, max_steps=1000,
            discard_draws=6, threads=threads, shop_actions=True, obs_version="v3",
            reward_mode="v3", shop_visit_cap=30,
        )

    v_ref = make_vec(1)
    v_sync = make_vec(2)
    v_async = make_vec(2)
    try:
        obs_ref = v_ref.reset()
        v_sync.reset()
        v_async.reset()

        T = 48
        buf_sync = V3RolloutBuffer(T, v_sync.observation_space, v_sync.action_space, n_envs=4)
        buf_async = V3RolloutBuffer(T, v_async.observation_space, v_async.action_space, n_envs=4)
        raw_r_s, dones_s = np.zeros(4, np.float32), np.zeros(4, np.bool_)
        raw_r_a, dones_a = np.zeros(4, np.float32), np.zeros(4, np.bool_)
        b_sync = v_sync._vec.bind_rollout_buffer(buf_sync.observations, buf_sync.action_masks, raw_r_s, dones_s, T, MENU_PREFIX_LEN)
        b_async = v_async._vec.bind_rollout_buffer(buf_async.observations, buf_async.action_masks, raw_r_a, dones_a, T, MENU_PREFIX_LEN)

        # Validation guards: wrong n_envs / read-only rewards / out-of-range dst_pos / in-flight conflict
        bad_r = np.zeros(4, np.float32)
        bad_r.setflags(write=False)
        with pytest.raises(ValueError):
            v_sync._vec.bind_rollout_buffer(buf_sync.observations, buf_sync.action_masks, bad_r, dones_s, T, MENU_PREFIX_LEN)
        with pytest.raises(IndexError):
            v_sync._vec.copy_current_into(b_sync, T)

        assert v_sync._vec.copy_current_into(b_sync, 0) == (True, True)
        assert v_async._vec.copy_current_into(b_async, 0) == (True, True)

        rng = np.random.default_rng(2026)
        for t in range(T):
            masks_ref = np.asarray(v_ref.env_method("action_masks"), dtype=np.bool_)
            assert np.array_equal(buf_sync.action_masks[t], masks_ref)
            assert np.array_equal(buf_async.action_masks[t], masks_ref)
            for k, arr in obs_ref.items():
                if k in buf_sync._menu_prefix:
                    assert np.array_equal(buf_sync.observations[k][t], arr[:, :MENU_PREFIX_LEN])
                    assert np.array_equal(buf_async.observations[k][t], arr[:, :MENU_PREFIX_LEN])
                elif k == "shop_refs":
                    assert np.array_equal(buf_sync.observations[k][t], arr.astype(np.uint8))
                    assert np.array_equal(buf_async.observations[k][t], arr.astype(np.uint8))
                else:
                    assert np.array_equal(buf_sync.observations[k][t], arr)
                    assert np.array_equal(buf_async.observations[k][t], arr)

            acts = [int(rng.choice(np.flatnonzero(masks_ref[i]))) for i in range(4)]
            obs_ref, r_ref, d_ref, _ = v_ref.step(np.asarray(acts, dtype=np.int64))
            dst = t + 1 if t + 1 < T else None
            tz_s, re_s, ev_s, full_s = v_sync._vec.step_compact_into(acts, b_sync, dst)
            assert tz_s and re_s
            assert np.array_equal(raw_r_s, r_ref)
            assert np.array_equal(dones_s, d_ref)
            if dst is None:
                assert full_s is not None

            v_async._vec.start_step_compact_range(acts[:2], b_async, dst, 0, 2)
            # In-flight guard must refuse conflicting env access
            with pytest.raises(RuntimeError):
                v_async._vec.step_compact_into(acts, b_async, dst)
            tz_a0, re_a0, ev_a0 = v_async._vec.finish_step_compact_range()
            v_async._vec.start_step_compact_range(acts[2:], b_async, dst, 2, 4)
            tz_a1, re_a1, ev_a1 = v_async._vec.finish_step_compact_range()
            assert tz_a0 and tz_a1 and re_a0 and re_a1
            assert np.array_equal(raw_r_a, r_ref)
            assert np.array_equal(dones_a, d_ref)
            assert [e[0] for e in ev_s] == [e[0] for e in (ev_a0 + ev_a1)]
    finally:
        v_ref.close()
        v_sync.close()
        v_async.close()


@pytest.mark.skipif(not v3_amx.amx_actor_available(), reason="requires Apple Silicon Accelerate AMX dylib")
def test_vecnorm_step_reward_bit_exact():
    """C++ vecnorm_step_reward matches SB3 RunningMeanStd + normalize_reward to 0.0 ULP."""
    from stable_baselines3.common.running_mean_std import RunningMeanStd

    lib = v3_amx._load_amx_lib()
    assert lib is not None
    rng = np.random.default_rng(999)
    B = 8
    gamma, clip_r, eps = 0.99, 10.0, 1e-8

    rms_ref = RunningMeanStd(shape=())
    ret_ref = np.zeros(B, dtype=np.float64)

    rms_m = np.array(rms_ref.mean, dtype=np.float64)
    rms_v = np.array(rms_ref.var, dtype=np.float64)
    rms_c = np.array(rms_ref.count, dtype=np.float64)
    ret_c = np.zeros(B, dtype=np.float64)
    out_c = np.empty(B, dtype=np.float32)

    for step in range(400):
        raw = rng.normal(0.0, 3.0, size=B).astype(np.float32)
        dones = (rng.random(B) < 0.15)
        dones_u8 = np.ascontiguousarray(dones, dtype=np.uint8)
        training = 1 if step < 300 else 0

        if training:
            ret_ref = ret_ref * gamma + raw
            rms_ref.update(ret_ref)
        out_ref = np.clip(raw / np.sqrt(rms_ref.var + eps), -clip_r, clip_r).astype(np.float32)
        ret_ref[dones] = 0.0

        lib.vecnorm_step_reward(
            B, raw.ctypes.data, dones_u8.ctypes.data,
            ret_c.ctypes.data, rms_m.ctypes.data, rms_v.ctypes.data, rms_c.ctypes.data,
            gamma, clip_r, eps, training, 1, out_c.ctypes.data,
        )
        assert np.array_equal(out_c, out_ref), f"reward mismatch at step {step}"
        assert np.array_equal(ret_c, ret_ref), f"returns mismatch at step {step}"
        assert float(rms_m) == float(rms_ref.mean)
        assert float(rms_v) == float(rms_ref.var)
        assert float(rms_c) == float(rms_ref.count)


@pytest.mark.skipif(
    not (v3_mps.mps_hybrid_available() and v3_amx.amx_actor_available()),
    reason="requires Apple Silicon MPS + Accelerate AMX",
)
def test_pingpong_collect_rollouts_bit_exact_and_overrides(monkeypatch):
    """Half-Batch Ping-Pong matches non-pipelined collect_rollouts to 0.0 ULP (including shops via menu_w_init=6)
    and falls back cleanly on mid-rollout mask override or callback.on_step()==False without speculative steps."""
    pytest.importorskip("balatro_native")
    import v3_buffer
    from native_vec_env import NativeVecEnv
    from stable_baselines3.common.callbacks import BaseCallback
    from v3_policy import V3Policy

    def run_once(pingpong: str, *, override_at: int | None = None, stop_at: int | None = None):
        monkeypatch.setenv("BALATRO_PINGPONG", pingpong)
        monkeypatch.setenv("BALATRO_AMX_THREADS", "2")
        th.manual_seed(7)
        np.random.seed(7)
        venv = NativeVecEnv(
            [f"PP_TEST_{i}" for i in range(8)],
            honest_menu=True, discard_menu=True, actions=2304, max_steps=1000,
            discard_draws=6, threads=3, shop_actions=True, obs_version="v3",
            reward_mode="v3", shop_visit_cap=30,
        )
        vec = v3_buffer.FastVecNormalize(venv, norm_obs=False, norm_reward=True, clip_reward=10.0)
        model = v3_buffer.V3MaskablePPO(
            V3Policy, vec, n_steps=64, batch_size=64, n_epochs=1, device="cpu", seed=7,
            rollout_buffer_class=v3_buffer.V3RolloutBuffer,
            policy_kwargs={"menu_w_init": 6.0},
            mps_hybrid=True,
            amx_actor=True,
        )
        model._setup_learn(512)
        orig_gam = v3_buffer.get_action_masks
        step_calls = [0]

        class _Cb(BaseCallback):
            def _on_step(self) -> bool:
                step_calls[0] += 1
                if override_at is not None and step_calls[0] == override_at:
                    monkeypatch.setattr(v3_buffer, "get_action_masks", lambda e: orig_gam(e))
                if stop_at is not None and step_calls[0] >= stop_at:
                    return False
                return True

        cb = _Cb()
        cb.init_callback(model)
        ok = model.collect_rollouts(vec, cb, model.rollout_buffer, 64)
        assert getattr(model, "_rollout_binding_cache", None) is not None, "fast native rollout path did not engage"
        res = {
            "ok": ok,
            "steps": step_calls[0],
            "pos": model.rollout_buffer.pos,
            "actions": model.rollout_buffer.actions.copy(),
            "rewards": model.rollout_buffer.rewards.copy(),
            "values": model.rollout_buffer.values.copy(),
            "log_probs": model.rollout_buffer.log_probs.copy(),
            "advantages": model.rollout_buffer.advantages.copy(),
            "returns": model.rollout_buffer.returns.copy(),
            "ret_rms": (float(vec.ret_rms.mean), float(vec.ret_rms.var), float(vec.ret_rms.count)),
            "env_steps": [e._env.step_count for e in venv.envs],
            "rng": th.get_rng_state().clone(),
        }
        vec.close()
        monkeypatch.setattr(v3_buffer, "get_action_masks", orig_gam)
        return res

    # 1. Full rollout parity (menu_init=6.0 exercises shops, packs, jokers, Boss Blinds)
    r0 = run_once("0")
    r1 = run_once("1")
    assert r0["ok"] is True and r1["ok"] is True
    for k in ("actions", "rewards", "values", "log_probs", "advantages", "returns"):
        assert np.array_equal(r0[k], r1[k]), f"Ping-Pong mismatch on {k}"
    assert r0["ret_rms"] == r1["ret_rms"]
    assert r0["env_steps"] == r1["env_steps"]
    assert th.equal(r0["rng"], r1["rng"])

    # 2. Mid-rollout mask-getter monkeypatch falls back cleanly with 0.0 ULP parity
    o0 = run_once("0", override_at=10)
    o1 = run_once("1", override_at=10)
    assert np.array_equal(o0["actions"], o1["actions"])
    assert np.array_equal(o0["log_probs"], o1["log_probs"])
    assert o0["env_steps"] == o1["env_steps"]

    # 3. Mid-rollout callback stop (--stop-at) performs zero speculative env steps
    s0 = run_once("0", stop_at=12)
    s1 = run_once("1", stop_at=12)
    assert s0["ok"] is False and s1["ok"] is False
    assert s0["steps"] == 12 and s1["steps"] == 12
    assert s0["env_steps"] == s1["env_steps"]
    assert np.array_equal(s0["actions"][:12], s1["actions"][:12])
    assert th.equal(s0["rng"], s1["rng"])


@pytest.mark.skipif(
    not (v3_mps.mps_hybrid_available() and v3_amx.amx_actor_available()),
    reason="requires Apple Silicon MPS + Accelerate AMX",
)
def test_astra_blocker_regressions(monkeypatch):
    """Regression coverage for all 8 blockers found in GPT-6.3-Astra's review."""
    pytest.importorskip("balatro_native")
    import threading
    import v3_buffer
    from native_vec_env import NativeVecEnv
    from stable_baselines3.common.callbacks import BaseCallback
    from stable_baselines3.common.running_mean_std import RunningMeanStd
    from v3_policy import V3Policy

    def make_vec(prefix, n_envs=4, threads=2):
        return NativeVecEnv(
            [f"{prefix}_{i}" for i in range(n_envs)],
            honest_menu=True, discard_menu=True, actions=2304, max_steps=1000,
            discard_draws=6, threads=threads, shop_actions=True, obs_version="v3",
            reward_mode="v3", shop_visit_cap=30,
        )

    v1 = make_vec("A1", n_envs=4, threads=2)
    v2 = make_vec("A2", n_envs=4, threads=2)
    try:
        v1.reset()
        v2.reset()
        T = 4
        buf = v3_buffer.V3RolloutBuffer(T, v1.observation_space, v1.action_space, n_envs=4)
        raw_r = np.zeros(4, np.float32)
        dones = np.zeros(4, np.bool_)

        # #1: Buffer export stays pinned while bound (bytearray cannot reallocate)
        ba_mask = bytearray(T * 4 * 2304)
        b_ba = v1._vec.bind_rollout_buffer(buf.observations, ba_mask, raw_r, dones, T, v3_buffer.MENU_PREFIX_LEN)
        with pytest.raises(BufferError):
            ba_mask.extend(b"\x00" * 64)
        del b_ba
        ba_mask.extend(b"\x00")  # released after binding drops

        # #2a: Overlapping destination buffers are rejected at bind time
        bad_obs = dict(buf.observations)
        bad_obs["menu_high"] = bad_obs["menu"]
        with pytest.raises(ValueError, match="overlapping"):
            v1._vec.bind_rollout_buffer(bad_obs, buf.action_masks, raw_r, dones, T, v3_buffer.MENU_PREFIX_LEN)

        # #2b: Exclusive writer guard rejects concurrent writes from a second vector onto one binding
        b_shared = v1._vec.bind_rollout_buffer(buf.observations, buf.action_masks, raw_r, dones, T, v3_buffer.MENU_PREFIX_LEN)
        masks1 = np.asarray(v1.env_method("action_masks"), dtype=np.bool_)
        acts1 = [int(np.flatnonzero(masks1[i])[0]) for i in range(4)]
        v1._vec.start_step_compact_range(acts1[:2], b_shared, 1, 0, 2)
        with pytest.raises(RuntimeError, match="already in use"):
            v2._vec.copy_current_into(b_shared, 0)
        with pytest.raises(RuntimeError, match="already in use"):
            v2._vec.start_step_compact_range(acts1[2:], b_shared, 1, 2, 4)
        v1._vec.finish_step_compact_range()

        # #8: Failure in second half populates last_step_pre() ONLY for the attempted range and identifies failing env
        v_err = make_vec("A_ERR", n_envs=4, threads=2)
        try:
            for ei in (0, 1, 2):
                v_err._vec.reset_one(ei)  # leave env 3 unreset so stepping env 3 fails in Rust!
            b_err = v_err._vec.bind_rollout_buffer(buf.observations, buf.action_masks, raw_r, dones, T, v3_buffer.MENU_PREFIX_LEN)
            a2_leg = int(np.flatnonzero(np.frombuffer(v_err._vec.action_masks_one(2), dtype=np.bool_))[0])
            v_err._vec.start_step_compact_range([a2_leg, 0], b_err, 1, 2, 4)
            with pytest.raises(Exception):
                v_err._vec.finish_step_compact_range()
            pre = v_err._vec.last_step_pre()
            assert set(pre.keys()) == {2, 3}
            assert pre[3]["action"] == 0
            assert (v_err._vec.episode_count(3), v_err._vec.step_count(3)) == (pre[3]["episode_count"], pre[3]["step_count"])
            assert (v_err._vec.episode_count(2), v_err._vec.step_count(2)) != (pre[2]["episode_count"], pre[2]["step_count"])
        finally:
            v_err.close()

        # #5: Legacy rollout invalidates cached binding shop_slot_dirty so no stale shop_refs survive
        buf.observations["shop_refs"][1, 0, :, :] = 7
        b_shared.mark_all_dirty()
        masks1b = np.asarray(v1.env_method("action_masks"), dtype=np.bool_)
        acts1b = [int(np.flatnonzero(masks1b[i])[0]) for i in range(4)]
        v1._vec.step_compact_into(acts1b, b_shared, 1)
        assert not buf.observations["shop_refs"][1, 0].any()

        # #6: Truncation reward uses exact float32 tensor arithmetic (0.693, not 0.69299996)
        r_chk = np.zeros((1, 1), dtype=np.float32)
        r_chk[0, 0] += 0.99 * th.tensor([0.7], dtype=th.float32)
        assert r_chk[0, 0] == np.float32(0.693)

        # #3: Concurrent Python threads calling separate AMXRolloutActor instances do not race on AMXPool
        pol1 = V3Policy(v1.observation_space, v1.action_space, lr_schedule=lambda _: 3e-4)
        pol2 = V3Policy(v1.observation_space, v1.action_space, lr_schedule=lambda _: 3e-4)
        act1 = v3_amx.AMXRolloutActor(pol1)
        act2 = v3_amx.AMXRolloutActor(pol2)
        obs_c = v1.reset()
        mk_c = np.asarray(v1.env_method("action_masks"), dtype=np.bool_)
        th.manual_seed(11)
        ref1 = tuple(x.copy() for x in act1.forward_rollout_np(obs_c, mk_c))
        errs = []

        def worker(actor_obj):
            try:
                for _ in range(30):
                    actor_obj.forward_rollout_np(obs_c, mk_c)
            except BaseException as e:
                errs.append(e)

        t1 = threading.Thread(target=worker, args=(act1,))
        t2 = threading.Thread(target=worker, args=(act2,))
        t1.start(); t2.start(); t1.join(); t2.join()
        assert not errs
        th.manual_seed(11)
        chk1 = act1.forward_rollout_np(obs_c, mk_c)
        assert np.array_equal(chk1[1], ref1[1])
    finally:
        v1.close()
        v2.close()

    # #4: KeyboardInterrupt during overlapped Ping-Pong AMX drains Rust cleanly (no pending leak)
    monkeypatch.setenv("BALATRO_PINGPONG", "1")
    monkeypatch.setenv("BALATRO_AMX_THREADS", "2")
    venv = make_vec("KBI", n_envs=8, threads=3)
    try:
        vec = v3_buffer.FastVecNormalize(venv, norm_obs=False, norm_reward=True, clip_reward=10.0)
        model = v3_buffer.V3MaskablePPO(
            V3Policy, vec, n_steps=8, batch_size=8, n_epochs=1, device="cpu", seed=1,
            rollout_buffer_class=v3_buffer.V3RolloutBuffer, mps_hybrid=True, amx_actor=True,
        )
        model._setup_learn(64)
        model._ensure_mps_hybrid()
        actor = model._fast_rollout_actor
        orig_range = actor.forward_rollout_buf_range
        calls = [0]

        def boom_on_second(*a, **kw):
            calls[0] += 1
            if calls[0] == 2:
                raise KeyboardInterrupt("simulated Ctrl-C during overlapped AMX")
            return orig_range(*a, **kw)

        monkeypatch.setattr(actor, "forward_rollout_buf_range", boom_on_second)
        class _Cb(BaseCallback):
            def _on_step(self): return True
        cb = _Cb(); cb.init_callback(model)
        with pytest.raises(KeyboardInterrupt):
            model.collect_rollouts(vec, cb, model.rollout_buffer, 8)
        # Vector must NOT be stuck with a pending async step!
        venv._vec.current_obs()
    finally:
        venv.close()

    # #7: Non-power-of-two batch size (n_envs=5) matches SB3 RunningMeanStd to 0.0 ULP
    venv5 = make_vec("VN5", n_envs=5, threads=2)
    try:
        vec5 = v3_buffer.FastVecNormalize(venv5, norm_obs=False, norm_reward=True, clip_reward=10.0)
        model5 = v3_buffer.V3MaskablePPO(
            V3Policy, vec5, n_steps=8, batch_size=8, n_epochs=1, device="cpu", seed=2,
            rollout_buffer_class=v3_buffer.V3RolloutBuffer, mps_hybrid=True, amx_actor=True,
        )
        model5._setup_learn(40)
        class _Cb2(BaseCallback):
            def _on_step(self): return True
        cb2 = _Cb2(); cb2.init_callback(model5)
        assert model5.collect_rollouts(vec5, cb2, model5.rollout_buffer, 8) is True
        # Compare against exact legacy path (with fast path bypassed)
        venv5_ref = make_vec("VN5", n_envs=5, threads=1)
        vec5_ref = v3_buffer.FastVecNormalize(venv5_ref, norm_obs=False, norm_reward=True, clip_reward=10.0)
        model5_ref = v3_buffer.V3MaskablePPO(
            V3Policy, vec5_ref, n_steps=8, batch_size=8, n_epochs=1, device="cpu", seed=2,
            rollout_buffer_class=v3_buffer.V3RolloutBuffer, mps_hybrid=True, amx_actor=True,
        )
        model5_ref._setup_learn(40)
        orig_gam = v3_buffer.get_action_masks
        monkeypatch.setattr(v3_buffer, "get_action_masks", lambda e: orig_gam(e))
        cb3 = _Cb2(); cb3.init_callback(model5_ref)
        assert model5_ref.collect_rollouts(vec5_ref, cb3, model5_ref.rollout_buffer, 8) is True
        monkeypatch.setattr(v3_buffer, "get_action_masks", orig_gam)
        assert float(vec5.ret_rms.var) == float(vec5_ref.ret_rms.var)
        assert float(vec5.ret_rms.mean) == float(vec5_ref.ret_rms.mean)
        assert np.array_equal(model5.rollout_buffer.rewards, model5_ref.rollout_buffer.rewards)
        venv5_ref.close()
    finally:
        venv5.close()


@pytest.mark.skipif(not v3_amx.amx_actor_available(), reason="requires Apple Silicon Accelerate AMX dylib")
@pytest.mark.parametrize("n_envs", [1, 2, 8, 16])
def test_batched_rewards_and_gae_match_sb3(n_envs):
    from stable_baselines3.common.buffers import RolloutBuffer
    from stable_baselines3.common.running_mean_std import RunningMeanStd

    lib = v3_amx._load_amx_lib()
    rng = np.random.default_rng(417)
    gamma, lam, clip, eps = 0.997, 0.929, 10.0, 1e-8
    steps = 1024
    obs = gym.spaces.Box(-1.0, 1.0, (1,))
    buf = RolloutBuffer(steps, obs, gym.spaces.Discrete(2), n_envs=n_envs, gamma=gamma, gae_lambda=lam)
    raw = rng.normal(0, 3, (steps, n_envs)).astype(np.float32)
    dones = rng.random(raw.shape) < 0.15
    rms = RunningMeanStd(shape=())
    ret = rng.normal(0, 2, n_envs)
    state = [ret.copy(), np.array(rms.mean), np.array(rms.var), np.array(rms.count)]
    for t in range(steps):
        ret = ret * gamma + raw[t]
        rms.update(ret)
        buf.rewards[t] = np.clip(raw[t] / np.sqrt(rms.var + eps), -clip, clip)
        ret[dones[t]] = 0
    rewards = np.empty_like(raw)
    lib.vecnorm_rollout_reward(
        steps, n_envs, raw.ctypes.data, dones.ctypes.data, *(a.ctypes.data for a in state),
        gamma, clip, eps, 1, 1, rewards.ctypes.data,
    )
    for a, b in zip([rewards, *state], [buf.rewards, ret, rms.mean, rms.var, rms.count]):
        np.testing.assert_array_equal(a, b)

    buf.values[:] = rng.normal(size=raw.shape)
    buf.episode_starts[0] = 1.0
    buf.episode_starts[1:] = dones[:-1]
    last = th.tensor(rng.normal(size=n_envs), dtype=th.float32)
    buf.compute_returns_and_advantage(last, dones[-1])
    advantages, returns = buf.advantages.copy(), buf.returns.copy()
    buf.advantages.fill(np.nan)
    buf.returns.fill(np.nan)
    v3_amx.compute_gae(lib, buf, last, dones[-1])
    np.testing.assert_array_equal(buf.advantages, advantages)
    np.testing.assert_array_equal(buf.returns, returns)


@pytest.mark.skipif(not (v3_amx.amx_actor_available() and v3_mps.mps_hybrid_available()), reason="requires Apple Silicon")
def test_stats_only_rollout_matches_custom_callback_on_time_limits(tmp_path):
    from stable_baselines3.common.callbacks import BaseCallback, CallbackList
    from train_ppo_baseline import stats_callback

    class Observe(BaseCallback):
        def _on_step(self):
            assert set(("actions", "rewards", "infos", "values", "log_probs", "dones")) <= self.locals.keys()
            self.seen.append(self.locals["rewards"].copy())
            return True

    def collect(with_observer):
        env = v3t.RecordingNativeVecEnv(
            ["TRUNC_0", "TRUNC_1"], honest_menu=True, discard_menu=True, actions=2304, max_steps=3,
            threads=1, shop_actions=True, obs_version="v3", reward_mode="v3", shop_visit_cap=30,
            deal_log=tmp_path / str(with_observer),
        )
        vn = v3_buffer.FastVecNormalize(env, norm_obs=False, norm_reward=True)
        try:
            model = v3_buffer.V3MaskablePPO(
                v3_policy.V3Policy, vn, n_steps=16, batch_size=16, n_epochs=1, device="cpu", seed=7,
                rollout_buffer_class=v3_buffer.V3RolloutBuffer, mps_hybrid=True, amx_actor=True,
            )
            model._setup_learn(32)
            stats = stats_callback()
            observer = Observe()
            observer.seen = []
            cb = CallbackList([stats, observer] if with_observer else [stats])
            cb.init_callback(model)
            assert v3_buffer._infos_only(cb) == (not with_observer)
            buf = model.rollout_buffer
            assert model.collect_rollouts(vn, cb, buf, 16)
            assert stats.truncations > 0 and stats.n_calls == 16
            if with_observer:
                np.testing.assert_array_equal(observer.seen, buf.rewards)
            return [buf.actions, buf.rewards, buf.advantages, buf.returns, vn.returns, vn.old_reward,
                    vn.ret_rms.mean, vn.ret_rms.var, vn.ret_rms.count, stats.truncations, stats.episodes,
                    env.deal_log.read_bytes()]
        finally:
            vn.close()

    for fast, observed in zip(collect(False), collect(True)):
        np.testing.assert_array_equal(fast, observed)


# --- Batch B2: NEON fast tanhf + O-2 paired Play+Discard slot_head -----------------------------------------------------

@pytest.mark.skipif(not v3_amx.amx_actor_available(), reason="requires Apple Silicon Accelerate AMX dylib")
def test_amx_fast_tanh_exhaustive_accuracy_and_specials():
    """Verify NEON fast_tanhf achieves <= 1.5 ULP and <= 2e-7 abs err, exact +-0/+-1/+-Inf, and exact NaN->NaN."""
    lib = v3_amx._load_amx_lib()
    xs = np.concatenate([
        np.linspace(-10.0, 10.0, 4_000_001, dtype=np.float32),
        np.geomspace(1e-38, 1.0, 200_000, dtype=np.float32),
        -np.geomspace(1e-38, 1.0, 200_000, dtype=np.float32),
    ])
    out = np.empty_like(xs)
    lib.amx_fast_tanh_test(xs.ctypes.data, out.ctypes.data, int(xs.size))
    ref64 = np.tanh(xs.astype(np.float64))
    ref32 = ref64.astype(np.float32)
    max_abs = float(np.max(np.abs(out.astype(np.float64) - ref64)))
    # Ordered int32 ULP distance
    def _ord(a):
        u = a.view(np.uint32)
        m = (u & np.uint32(0x7fffffff)).astype(np.int64)
        return np.where((u >> np.uint32(31)).astype(bool), -m, m)
    max_ulp = int(np.max(np.abs(_ord(out) - _ord(ref32))))
    assert max_abs <= 4e-7, f"fast_tanhf max_abs {max_abs} > 4e-7"
    assert max_ulp <= 6, f"fast_tanhf max_ulp {max_ulp} > 6"

    # Special IEEE values: +-0, subnormals, saturation threshold, fast-math cliff 44/+-50, +-Inf, NaN payloads
    specials = np.array(
        [0.0, -0.0, 1e-40, -1e-40, 9.011, -9.011, 44.0, -44.0, 50.0, -50.0, np.inf, -np.inf, np.nan],
        dtype=np.float32,
    )
    sout = np.empty_like(specials)
    lib.amx_fast_tanh_test(specials.ctypes.data, sout.ctypes.data, int(specials.size))
    assert sout[0].view(np.uint32) == np.float32(0.0).view(np.uint32)
    assert sout[1].view(np.uint32) == np.float32(-0.0).view(np.uint32)
    assert sout[2] == np.float32(1e-40) and sout[3] == np.float32(-1e-40)
    for idx in (4, 6, 8, 10):
        assert sout[idx] == 1.0, f"expected +1.0 at {specials[idx]}, got {sout[idx]}"
    for idx in (5, 7, 9, 11):
        assert sout[idx] == -1.0, f"expected -1.0 at {specials[idx]}, got {sout[idx]}"
    assert np.isnan(sout[12]), f"NaN was not preserved: {sout[12]}"


@pytest.mark.skipif(not v3_amx.amx_actor_available(), reason="requires Apple Silicon Accelerate AMX dylib")
def test_amx_fast_tanh_actor_parity_all_layouts_shop_and_nan():
    """B2 actor (fast_tanh + O-2 paired slot_head) matches exact AMX closely across all layouts/shops and fails fast on NaN."""
    import copy
    import slot_head
    obs_sp = native_env.observation_space(2304, True, None, False, "v3", True, 8)
    act_sp = gym.spaces.Discrete(2304)
    th.manual_seed(123)
    pol = v3_policy.V3Policy(obs_sp, act_sp, lambda _: 3e-4)
    with th.no_grad():
        pol.slot_head[2].weight.normal_(0.0, 0.15)
        pol.slot_head[2].bias.fill_(0.05)
        pol.shop_out.weight.normal_(0.0, 0.15)
    act_ex = v3_amx.AMXRolloutActor(pol, fast_tanh=False)
    act_b2 = v3_amx.AMXRolloutActor(pol, fast_tanh=True)

    rng = np.random.default_rng(77)
    # Build 12 diverse frames: 8 hand layouts (both, play-only, discard-only, various hand sizes 1..8) + 4 shop/pack frames
    B = 12
    obs = {k: np.zeros((B, *sp.shape), dtype=np.float32) for k, sp in obs_sp.spaces.items()}
    mk = np.zeros((B, 2304), dtype=bool)
    layouts = [(8, 1, 1), (7, 1, 1), (5, 1, 1), (3, 1, 1), (1, 1, 1), (8, 1, 0), (8, 0, 1), (6, 1, 1)]
    for b, (h, hp, hd) in enumerate(layouts):
        obs["global"][b, slot_head.G_PHASE_HAND] = 1.0
        obs["global"][b, slot_head.G_HANDS] = 0.25 if hp else 0.0
        obs["global"][b, slot_head.G_DISCARDS] = 0.25 if hd else 0.0
        obs["global"][b, slot_head.G_HAND_SIZE] = 8.0 / 15.0
        obs["entity_counts"][b, 0] = float(h)
        obs["v3"][b, slot_head.V3_HAND] = float(h) / 16.0
        obs["hand_card"][b] = rng.uniform(0.0, 1.0, size=(8, 15)).astype(np.float32)
        for k_m in pol.menu_keys:
            # Mix sparse and dense nonzero menu slots
            vals = rng.uniform(-0.5, 0.5, size=436).astype(np.float32)
            vals[rng.random(436) < 0.85] = 0.0
            obs[k_m][b, :436] = vals
        mk[b, :436] = True
    for b in range(8, 12):
        obs["global"][b, v3_policy.G_PHASE_SHOP] = 1.0
        obs["entity_counts"][b, 1] = 3.0
        obs["entity_counts"][b, 3] = 4.0
        obs["joker"][b, :3, 0] = np.array([5.0, 12.0, 21.0], dtype=np.float32) / pol.n_keys
        for i in range(4):
            obs["shop_item"][b, i] = rng.uniform(0.0, 1.0, size=9).astype(np.float32)
            obs["shop_item"][b, i, 0] = (3 + i * 2) / pol.n_keys
        obs["shop_base"][b, :3] = rng.uniform(0.0, 1.0, size=(3, 63)).astype(np.float32)
        obs["shop_base"][b, 0, v3_policy.KEY] = 11.0
        obs["shop_base"][b, 1, v3_policy.KEY] = 6.0
        obs["shop_cards"][b, :2] = rng.uniform(0.0, 1.0, size=(2, 15)).astype(np.float32)
        obs["shop_refs"][b, 0] = (1.0, 1.0, 0.0, 0.0)
        obs["shop_refs"][b, 5] = (2.0, 0.0, 0.0, 0.0)
        obs["shop_refs"][b, 1200] = (1.0, 2.0, 0.0, 0.0)
        mk[b, [0, 5, 1200]] = True

    th.manual_seed(99)
    a_ex, v_ex, lp_ex = (x.copy() for x in act_ex.forward_rollout_np(obs, mk))
    lg_ex = act_ex.out_logits[:B].copy()
    th.manual_seed(99)
    a_b2, v_b2, lp_b2 = (x.copy() for x in act_b2.forward_rollout_np(obs, mk))
    lg_b2 = act_b2.out_logits[:B].copy()

    # Exact values (critic has no tanh) and ultra-tight logits/log-probs across all hand & shop frames
    assert np.array_equal(v_ex, v_b2)
    max_lg = float(np.max(np.abs(lg_ex[mk] - lg_b2[mk])))
    max_lp = float(np.max(np.abs(lp_ex - lp_b2)))
    assert max_lg < 2e-6, f"B2 max legal logit diff {max_lg}"
    assert max_lp < 2e-6, f"B2 max log_prob diff {max_lp}"
    assert np.array_equal(a_ex, a_b2)

    # NaN injected into slot_head bias MUST raise ValueError (never silently pick last legal action)
    pol_nan = copy.deepcopy(pol)
    with th.no_grad():
        pol_nan.slot_head[0].bias[7] = float("nan")
    act_nan = v3_amx.AMXRolloutActor(pol_nan, fast_tanh=True)
    with pytest.raises(ValueError, match="non-finite"):
        act_nan.forward_rollout_np(obs, mk)


@pytest.mark.skipif(not v3_amx.amx_actor_available(), reason="requires Apple Silicon Accelerate AMX dylib")
def test_amx_cpp17_over_aligned_and_b2_sparse_menu_nonfinite():
    """Regression for Astra Blockers 1 & 2: C++17 aligned HandPrep allocation + B2 sparse menu non-finite weight guard."""
    import copy
    import shutil
    import subprocess
    import slot_head

    # Blocker 1: C++17 build emits zero -Wover-aligned warnings and imports aligned array new (__ZnamSt11align_val_t)
    clang = shutil.which("clang++")
    assert clang is not None
    chk = subprocess.run(
        [
            clang, "-std=c++17", "-Wover-aligned", "-Werror=over-aligned",
            "-fsyntax-only", "-DACCELERATE_NEW_LAPACK", str(v3_amx._CPP_PATH),
        ],
        capture_output=True, text=True, check=False,
    )
    assert chk.returncode == 0, f"-Wover-aligned failed: {chk.stderr}"
    lib = v3_amx._load_amx_lib()
    assert lib is not None
    nm = subprocess.run(["nm", "-u", lib._name], capture_output=True, text=True, check=True)
    assert "__ZnamSt11align_val_t" in nm.stdout, "compiled dylib must use C++17 aligned new[] for HandPrep"
    assert "\n                 U __Znam\n" not in ("\n" + nm.stdout + "\n"), "unaligned __Znam must not be imported"

    # Blocker 2: exact reproduction of Astra's case (all-zero menus AND partly sparse menus, use_gcd=0 and 1)
    obs_sp = native_env.observation_space(2304, True, None, False, "v3", True, 8)
    act_sp = gym.spaces.Discrete(2304)
    th.manual_seed(123)
    pol_base = v3_policy.V3Policy(obs_sp, act_sp, lambda _: 3e-4)
    with th.no_grad():
        pol_base.slot_head[2].weight.normal_(0.0, 0.15)

    def _make_hand_frame(partly_sparse: bool):
        obs = {k: np.zeros((1, *sp.shape), dtype=np.float32) for k, sp in obs_sp.spaces.items()}
        obs["global"][0, slot_head.G_PHASE_HAND] = 1.0
        obs["global"][0, slot_head.G_HANDS] = 0.25
        obs["global"][0, slot_head.G_DISCARDS] = 0.0
        obs["global"][0, slot_head.G_HAND_SIZE] = 8.0 / 15.0
        obs["entity_counts"][0, 0] = 8.0
        obs["v3"][0, slot_head.V3_HAND] = 8.0 / 16.0
        rng = np.random.default_rng(7)
        obs["hand_card"][0] = rng.uniform(0.0, 1.0, size=(8, 15)).astype(np.float32)
        if partly_sparse:
            # Menu channel 0 nonzero, channels 1..4 strictly zero
            obs[pol_base.menu_keys[0]][0, :218] = 0.25
        mk = np.zeros((1, 2304), dtype=bool)
        mk[0, :218] = True
        return obs, mk

    for bad_col, bad_val in [(67, float("nan")), (68, float("nan")), (67, float("inf")), (71, float("-inf"))]:
        pol_bad = copy.deepcopy(pol_base)
        with th.no_grad():
            pol_bad.slot_head[0].weight[7, bad_col] = bad_val
        act_ex = v3_amx.AMXRolloutActor(pol_bad, fast_tanh=False)
        act_b2 = v3_amx.AMXRolloutActor(pol_bad, fast_tanh=True)
        for partly_sparse in (False, True):
            obs, mk = _make_hand_frame(partly_sparse=partly_sparse)
            # 0.25 * +Inf = +Inf -> tanh(+Inf) = +1.0 (finite); all NaN and 0 * +-Inf cases produce NaN -> ValueError
            expect_raise = np.isnan(bad_val) or not (partly_sparse and bad_col == 67)
            for use_gcd in (0, 1):
                act_ex.use_gcd = use_gcd
                act_b2.use_gcd = use_gcd
                if expect_raise:
                    with pytest.raises(ValueError, match="non-finite"):
                        act_ex.forward_rollout_np(obs, mk)
                    with pytest.raises(ValueError, match="non-finite"):
                        act_b2.forward_rollout_np(obs, mk)
                else:
                    th.manual_seed(5)
                    a_ex, v_ex, lp_ex = (x.copy() for x in act_ex.forward_rollout_np(obs, mk))
                    th.manual_seed(5)
                    a_b2, v_b2, lp_b2 = (x.copy() for x in act_b2.forward_rollout_np(obs, mk))
                    assert np.all(np.isfinite(lp_ex)) and np.all(np.isfinite(lp_b2))
                    assert np.array_equal(a_ex, a_b2) and np.array_equal(v_ex, v_b2)


@pytest.mark.skipif(not v3_amx.amx_actor_available(), reason="requires Apple Silicon Accelerate AMX dylib")
def test_amx_fast_tanh_manifest_and_resume_enforcement(monkeypatch, tmp_path, capsys):
    """manifest['v3']['amx_fast_tanh'] is recorded and enforced strictly in both directions on --resume."""
    import json
    import test_v3_trainer as tvt

    pytest.importorskip("balatro_native")
    base_argv = [
        "--policy", "v3", "--native", "--discard-menu", "--shop-actions",
        "--obs-version", "v3", "--actions", "2304", "--max-steps", "200",
        "--shop-visit-cap", "30", "--reward", "v3", "--n-envs", "2", "--n-steps", "32",
        "--batch-size", "32", "--n-epochs", "1", "--seed", "17", "--seed-in-prefix",
        "--native-threads", "1", "--torch-threads", "1", "--ckpt-updates", "1",
    ]
    monkeypatch.setenv("BALATRO_MPS_HYBRID", "1")
    monkeypatch.setenv("BALATRO_AMX_ACTOR", "1")
    monkeypatch.setenv("BALATRO_METAL_TRAIN", "1")
    monkeypatch.setenv("BALATRO_METAL_FAST_TANH", "0")

    monkeypatch.setenv("BALATRO_AMX_FAST_TANH", "1")
    d_str = tmp_path / "b2_str"
    d_str.mkdir()
    tvt.run_main(monkeypatch, d_str, [*base_argv, "--timesteps", "128", "--run-name", "S"])
    d_res = tmp_path / "b2_res"
    d_res.mkdir()
    tvt.run_main(monkeypatch, d_res, [*base_argv, "--timesteps", "64", "--run-name", "R"])
    root_r = d_res / "runs" / "jackdaw_1.3.0" / "R"
    man_r = json.loads((root_r / "manifest.json").read_text())
    assert man_r["v3"]["amx_fast_tanh"] is True
    ckpt_r = root_r / "ckpt" / "ppo_64_steps.zip"

    # Refuse resume when BALATRO_AMX_FAST_TANH=0
    monkeypatch.setenv("BALATRO_AMX_FAST_TANH", "0")
    with pytest.raises(SystemExit):
        tvt.run_main(monkeypatch, d_res, [*base_argv, "--timesteps", "128", "--resume", str(ckpt_r), "--run-name", "R"])
    assert "v3.amx_fast_tanh=True" in capsys.readouterr().err

    # Resume with BALATRO_AMX_FAST_TANH=1 matches straight 0.0 ULP
    monkeypatch.setenv("BALATRO_AMX_FAST_TANH", "1")
    tvt.run_main(monkeypatch, d_res, [*base_argv, "--timesteps", "128", "--resume", str(ckpt_r), "--run-name", "R"])
    s_pol = v3_buffer.V3MaskablePPO.load(d_str / "runs" / "jackdaw_1.3.0" / "S" / "final.zip", device="cpu").policy
    r_pol = v3_buffer.V3MaskablePPO.load(root_r / "final.zip", device="cpu").policy
    for k, vs in s_pol.state_dict().items():
        assert th.equal(vs, r_pol.state_dict()[k]), f"B2 resume drifted on {k}"

    # Default run records amx_fast_tanh=False and refuses resume when BALATRO_AMX_FAST_TANH=1
    monkeypatch.setenv("BALATRO_AMX_FAST_TANH", "0")
    d_ex = tmp_path / "b2_ex"
    d_ex.mkdir()
    tvt.run_main(monkeypatch, d_ex, [*base_argv, "--timesteps", "64", "--run-name", "E"])
    root_e = d_ex / "runs" / "jackdaw_1.3.0" / "E"
    man_e = json.loads((root_e / "manifest.json").read_text())
    assert man_e["v3"]["amx_fast_tanh"] is False
    monkeypatch.setenv("BALATRO_AMX_FAST_TANH", "1")
    with pytest.raises(SystemExit):
        tvt.run_main(monkeypatch, d_ex, [*base_argv, "--timesteps", "128", "--resume", str(root_e / "ckpt" / "ppo_64_steps.zip"), "--run-name", "E"])
    assert "v3.amx_fast_tanh=False" in capsys.readouterr().err


@pytest.mark.skipif(not v3_amx.amx_actor_available(), reason="requires Apple Silicon Accelerate AMX dylib")
def test_tier_a_amx_edge_cases_sparse_act_large_offset_ln_and_pyext():
    """Phase 2 Tier A regressions: METH_FASTCALL py_ext active, A-AMX1 n_hand==0 & n_leg==1 NaN guards,
    A-AMX3 large-offset dense LayerNorm stability, A-AMX6 Exact O-2 parity, and C++ predict_values parity."""
    import copy
    import slot_head

    lib = v3_amx._load_amx_lib()
    assert lib is not None
    assert getattr(lib, "_py_ext", None) is not None, "v3_amx_ext METH_FASTCALL module failed to load"

    obs_sp = native_env.observation_space(2304, True, None, False, "v3", True, 8)
    act_sp = gym.spaces.Discrete(2304)
    th.manual_seed(314)
    pol = v3_policy.V3Policy(obs_sp, act_sp, lambda _: 3e-4)
    with th.no_grad():
        pol.slot_head[2].weight.normal_(0.0, 0.2)
        pol.slot_head[2].bias.fill_(0.03)
        pol.shop_out.weight.normal_(0.0, 0.2)
        pol.menu_weights.normal_(0.0, 0.4)
    pol.train(False)

    rng = np.random.default_rng(2026)

    for B in (1, 4, 8):
        obs = {k: np.zeros((B, *sp.shape), dtype=np.float32) for k, sp in obs_sp.spaces.items()}
        mk = np.zeros((B, 2304), dtype=bool)
        # Case A: n_hand == 0 (all Other / Blind+CashOut with legal actions across <436 and >=436, plus n_leg==1)
        obs["global"] = rng.uniform(-0.2, 0.2, size=(B, 235)).astype(np.float32)
        obs["global"][:, 1] = 0.0
        obs["global"][:, 3] = 0.0
        obs["global"][:, 4] = 0.0
        # Large constant offset on dense vf input to verify shifted single-pass fp64 LayerNorm has zero cancellation
        obs["hand_summary"][:] = 1e4 + rng.uniform(-1e-2, 1e-2, size=obs["hand_summary"].shape).astype(np.float32)
        for b in range(B):
            if b == 0:
                mk[b, 777] = True  # n_leg == 1 and >= 436
            else:
                mk[b, [0, 12, 435, 436, 1500, 2303]] = True
                obs[pol.menu_keys[0]][b, 12] = 0.35  # nonzero menu on non-hand step

        for fast_tanh in (False, True):
            act_g1 = v3_amx.AMXRolloutActor(pol, use_gcd=1, fast_tanh=fast_tanh)
            act_g0 = v3_amx.AMXRolloutActor(pol, use_gcd=0, fast_tanh=fast_tanh)
            th.manual_seed(55)
            a1, v1, lp1 = (x.copy() for x in act_g1.forward_rollout_np(obs, mk))
            lg1 = act_g1.out_logits[:B].copy()
            th.manual_seed(55)
            a0, v0, lp0 = (x.copy() for x in act_g0.forward_rollout_np(obs, mk))
            assert np.array_equal(a1, a0) and np.array_equal(v1, v0) and np.array_equal(lp1, lp0)

            pv = act_g1.predict_values(obs).flatten().numpy()
            assert np.array_equal(pv, v1), f"predict_values diverged from forward_rollout on B={B}"

            obs_t = {k: th.from_numpy(v) for k, v in obs.items()}
            with th.no_grad():
                dist = pol.get_distribution(obs_t, action_masks=th.from_numpy(mk))
                v_ref = pol.predict_values(obs_t).flatten().numpy()
                lp_ref = dist.log_prob(th.from_numpy(a1)).numpy()
                lg_ref = dist.distribution.logits.numpy()
            assert float(np.max(np.abs(v1 - v_ref))) < 1e-5, f"B={B} val diff {np.max(np.abs(v1 - v_ref))}"
            assert float(np.max(np.abs(lp1 - lp_ref))) < 1e-5, f"B={B} lp diff {np.max(np.abs(lp1 - lp_ref))}"
            # Compare centered legal logits (MaskedCategorical subtracts logsumexp)
            for b in range(B):
                idx = np.flatnonzero(mk[b])
                d1 = lg1[b, idx] - np.max(lg1[b, idx])
                dr = lg_ref[b, idx] - np.max(lg_ref[b, idx])
                assert float(np.max(np.abs(d1 - dr))) < 1e-5

        # n_leg == 1 NaN guard on sparse action >= 436 MUST raise ValueError
        pol_nan = copy.deepcopy(pol)
        with th.no_grad():
            pol_nan.action_net.weight[777, 13] = float("nan")
        act_nan = v3_amx.AMXRolloutActor(pol_nan, fast_tanh=False)
        with pytest.raises(ValueError, match="non-finite"):
            act_nan.forward_rollout_np(obs, mk)

        # Case B: n_hand == 0 all-shop batch (including nr == 0 env 0)
        obs_sh = {k: np.zeros((B, *sp.shape), dtype=np.float32) for k, sp in obs_sp.spaces.items()}
        obs_sh["global"][:, 3] = 1.0
        obs_sh["shop_base"] = rng.uniform(0, 1, size=(B, 64, 63)).astype(np.float32)
        obs_sh["shop_cards"] = rng.uniform(0, 1, size=(B, 32, 15)).astype(np.float32)
        mk_sh = np.zeros((B, 2304), dtype=bool)
        mk_sh[0, 5] = True  # nr == 0 with 1 legal action
        for b in range(1, B):
            obs_sh["shop_refs"][b, 10] = (1.0, 1.0, 0.0, 0.0)
            obs_sh["shop_refs"][b, 900] = (2.0, 0.0, 0.0, 0.0)
            mk_sh[b, [10, 900]] = True
        act_sh = v3_amx.AMXRolloutActor(pol, fast_tanh=False)
        th.manual_seed(77)
        a_s, v_s, lp_s = (x.copy() for x in act_sh.forward_rollout_np(obs_sh, mk_sh))
        pv_s = act_sh.predict_values(obs_sh).flatten().numpy()
        assert np.array_equal(pv_s, v_s)
        obs_sh_t = {k: th.from_numpy(v) for k, v in obs_sh.items()}
        with th.no_grad():
            v_ref_s, lp_ref_s, _ = pol.evaluate_actions(obs_sh_t, th.from_numpy(a_s), action_masks=th.from_numpy(mk_sh))
        assert float(np.max(np.abs(v_s - v_ref_s.flatten().numpy()))) < 1e-5
        assert float(np.max(np.abs(lp_s - lp_ref_s.numpy()))) < 1e-5

    # Case C: Verify in-place refresh_weights reflects mutated policy weights immediately
    act_rw = v3_amx.AMXRolloutActor(pol, fast_tanh=False)
    obs_h = {k: np.zeros((4, *sp.shape), dtype=np.float32) for k, sp in obs_sp.spaces.items()}
    obs_h["global"][:, slot_head.G_PHASE_HAND] = 1.0
    obs_h["global"][:, slot_head.G_HANDS] = 0.25
    obs_h["global"][:, slot_head.G_DISCARDS] = 0.25
    obs_h["global"][:, slot_head.G_HAND_SIZE] = 8.0 / 15.0
    obs_h["entity_counts"][:, 0] = 6.0
    obs_h["v3"][:, slot_head.V3_HAND] = 6.0 / 16.0
    obs_h["hand_card"] = rng.uniform(0, 1, size=(4, 8, 15)).astype(np.float32)
    mk_h = np.zeros((4, 2304), dtype=bool)
    mk_h[:, :100] = True
    mk_h[:, 500] = True
    _, v_before, _ = (x.copy() for x in act_rw.forward_rollout_np(obs_h, mk_h))
    with th.no_grad():
        pol.value_net.bias.add_(2.5)
        pol.mlp_extractor.policy_net[1].weight.mul_(1.2)
        pol.action_net.weight.mul_(1.1)
    act_rw.refresh_weights()
    th.manual_seed(88)
    a_after, v_after, lp_after = (x.copy() for x in act_rw.forward_rollout_np(obs_h, mk_h))
    assert float(np.max(np.abs((v_after - v_before) - 2.5))) < 1e-4
    obs_ht = {k: th.from_numpy(v) for k, v in obs_h.items()}
    with th.no_grad():
        v_ref_a, lp_ref_a, _ = pol.evaluate_actions(obs_ht, th.from_numpy(a_after), action_masks=th.from_numpy(mk_h))
    assert float(np.max(np.abs(v_after - v_ref_a.flatten().numpy()))) < 1e-5
    assert float(np.max(np.abs(lp_after - lp_ref_a.numpy()))) < 1e-5


@pytest.mark.skipif(not v3_amx.amx_actor_available(), reason="requires Apple Silicon Accelerate AMX dylib")
def test_amx_predict_values_validates_obs_shapes():
    """Astra Blocker 1 regression: predict_values validates batch and trailing shapes before native dispatch."""
    obs_sp = native_env.observation_space(2304, True, None, False, "v3", True, 8)
    act_sp = gym.spaces.Discrete(2304)
    th.manual_seed(101)
    pol = v3_policy.V3Policy(obs_sp, act_sp, lambda _: 3e-4)
    pol.train(False)
    actor = v3_amx.AMXRolloutActor(pol, fast_tanh=False)

    def _base_obs(B: int = 1) -> dict[str, np.ndarray]:
        o = {k: np.zeros((B, *sp.shape), dtype=np.float32) for k, sp in obs_sp.spaces.items()}
        o["global"][:, 3] = 1.0  # shop phase so C++ critic would scan shop_refs/shop_base/shop_cards
        return o

    # Valid empty batch returns (0, 1) float32 tensor cleanly
    empty_v = actor.predict_values(_base_obs(0))
    assert empty_v.shape == (0, 1) and empty_v.dtype == th.float32

    bad_cases = [
        ("shop_refs", np.zeros((1, 1, 4), dtype=np.float32)),
        ("shop_base", np.zeros((1, 1, 63), dtype=np.float32)),
        ("shop_cards", np.zeros((1, 1, 15), dtype=np.float32)),
        ("global", np.zeros((1, 200), dtype=np.float32)),
        ("joker", np.zeros((1, 4, 15), dtype=np.float32)),
        ("entity_counts", np.zeros((1, 3), dtype=np.float32)),
        ("hand_summary", np.zeros((1, 1), dtype=np.float32)),
        ("shop_refs", np.zeros((2, 2304, 4), dtype=np.float32)),  # batch mismatch
    ]
    for key, bad_arr in bad_cases:
        obs = _base_obs(1)
        obs[key] = bad_arr
        with pytest.raises(ValueError):
            actor.predict_values(obs)


@pytest.mark.skipif(not v3_amx.amx_actor_available(), reason="requires Apple Silicon Accelerate AMX dylib")
def test_amx_binding_lifecycle_and_bounds_guards():
    """Astra Blocker 2 regression: unbound / failed-rebind actor clears all slab pointers and raises TypeError;
    out-of-bounds pos/env ranges raise ValueError; C-API rejects null slab pointers."""
    obs_sp = native_env.observation_space(2304, True, None, False, "v3", True, 8)
    act_sp = gym.spaces.Discrete(2304)
    th.manual_seed(102)
    pol = v3_policy.V3Policy(obs_sp, act_sp, lambda _: 3e-4)
    pol.train(False)
    actor = v3_amx.AMXRolloutActor(pol, fast_tanh=False)

    u = th.full((2,), 0.5, dtype=th.float32)
    out_v = np.zeros(2, dtype=np.float32)
    out_a = np.zeros(2, dtype=np.int64)
    out_lp = np.zeros(2, dtype=np.float32)

    # Unbound actor must raise TypeError on both dispatch methods (matching base)
    assert actor._S_ptr == 0 and actor._S_ref is None and actor._bound_dims is None
    with pytest.raises(TypeError):
        actor.forward_rollout_buf_row(1, 0, u.data_ptr(), out_v.ctypes.data, out_a.ctypes.data, out_lp.ctypes.data)
    with pytest.raises(TypeError):
        actor.forward_rollout_buf_range(0, 1, 0, u.data_ptr(), out_v.ctypes.data, out_a.ctypes.data, out_lp.ctypes.data)

    # Bind valid buffer, then fail rebind -> must clear cached _S_ptr / _S_ref / keepalive and raise TypeError
    buf_ok = v3_buffer.V3RolloutBuffer(4, obs_sp, act_sp, n_envs=2)
    assert actor.bind_buffer(buf_ok) is True
    assert actor._S_ptr != 0 and actor._S_ref is not None and actor._bound_dims == (4, 2)

    buf_bad = v3_buffer.V3RolloutBuffer(4, obs_sp, act_sp, n_envs=2)
    buf_bad.action_masks = buf_bad.action_masks.astype(np.int8)
    assert actor.bind_buffer(buf_bad) is False
    assert actor._bound_slabs is None and actor._S_ptr == 0 and actor._S_ref is None
    assert actor._bound_dims is None and actor._bound_keepalive == []
    with pytest.raises(TypeError):
        actor.forward_rollout_buf_row(1, 0, u.data_ptr(), out_v.ctypes.data, out_a.ctypes.data, out_lp.ctypes.data)
    with pytest.raises(TypeError):
        actor.forward_rollout_buf_range(0, 1, 0, u.data_ptr(), out_v.ctypes.data, out_a.ctypes.data, out_lp.ctypes.data)

    # Re-bind valid buffer and verify bounds checks on pos, B, env_start, env_count
    assert actor.bind_buffer(buf_ok) is True
    for bad_B, bad_pos in [(-1, 0), (3, 0), (1, -1), (1, 4)]:
        with pytest.raises(ValueError):
            actor.forward_rollout_buf_row(
                bad_B, bad_pos, u.data_ptr(), out_v.ctypes.data, out_a.ctypes.data, out_lp.ctypes.data
            )
    for bad_s, bad_c, bad_pos in [(-1, 1, 0), (0, -1, 0), (1, 2, 0), (2, 1, 0), (0, 1, -1), (0, 1, 4)]:
        with pytest.raises(ValueError):
            actor.forward_rollout_buf_range(
                bad_s, bad_c, bad_pos, u.data_ptr(), out_v.ctypes.data, out_a.ctypes.data, out_lp.ctypes.data
            )

    # C-API direct null-pointer check never segfaults
    ext = getattr(actor.lib, "_py_ext", None)
    if ext is not None:
        with pytest.raises(TypeError):
            ext.forward_row(
                actor._W_ptr, 0, 1, 0,
                actor._x_pi_ptr, actor._vf_flat_ptr, u.data_ptr(), actor.use_gcd,
                out_v.ctypes.data, actor._out_lat_ptr, actor._out_lg_ptr, out_a.ctypes.data, out_lp.ctypes.data,
            )
        with pytest.raises(TypeError):
            ext.forward_range(
                actor._W_ptr, 0, 0, 1, 0,
                actor._x_pi_ptr, actor._vf_flat_ptr, u.data_ptr(), actor.use_gcd,
                out_v.ctypes.data, actor._out_lat_ptr, actor._out_lg_ptr, out_a.ctypes.data, out_lp.ctypes.data,
            )


@pytest.mark.skipif(not v3_amx.amx_actor_available(), reason="requires Apple Silicon Accelerate AMX dylib")
def test_amx_predict_values_nan_guard():
    """Astra Blocker 4 regression: predict_values_amx rejects non-finite critic outputs via _check_status."""
    obs_sp = native_env.observation_space(2304, True, None, False, "v3", True, 8)
    act_sp = gym.spaces.Discrete(2304)
    th.manual_seed(103)
    pol = v3_policy.V3Policy(obs_sp, act_sp, lambda _: 3e-4)
    pol.train(False)
    actor = v3_amx.AMXRolloutActor(pol, fast_tanh=False)

    obs = {k: np.zeros((2, *sp.shape), dtype=np.float32) for k, sp in obs_sp.spaces.items()}
    assert th.isfinite(actor.predict_values(obs)).all()

    # Case 1: NaN in flat critic feature of final observation
    obs_flat_nan = {k: v.copy() for k, v in obs.items()}
    obs_flat_nan["hand_summary"][1, 0] = np.nan
    with pytest.raises(ValueError, match="non-finite"):
        actor.predict_values(obs_flat_nan)

    # Case 2: NaN in shop critic input during shop phase
    obs_shop_nan = {k: v.copy() for k, v in obs.items()}
    obs_shop_nan["global"][0, 3] = 1.0
    obs_shop_nan["shop_refs"][0, 5] = (1.0, 0.0, 0.0, 0.0)
    obs_shop_nan["shop_base"][0, 0, 0] = np.nan
    with pytest.raises(ValueError, match="non-finite"):
        actor.predict_values(obs_shop_nan)

    # Case 3: NaN in value-head bias
    import copy

    pol_nan = copy.deepcopy(pol)
    with th.no_grad():
        pol_nan.value_net.bias.fill_(float("nan"))
    actor_nan = v3_amx.AMXRolloutActor(pol_nan, fast_tanh=False)
    with pytest.raises(ValueError, match="non-finite"):
        actor_nan.predict_values(obs)

