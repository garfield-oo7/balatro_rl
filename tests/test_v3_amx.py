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

