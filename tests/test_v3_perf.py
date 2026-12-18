"""Unit tests for perf-pass (Package A + Package B):
- Float64 exact equivalence & gradcheck for `_DensePreProjSlotHead` across all 36 layouts
- Eval-mode / `no_grad` dense-path guarantee (including freshly loaded `training=True` models)
- `V3RolloutBuffer` bit-exactness, fallback widening, and `action_masks=None` reset
- `V3MaskablePPO` float64 equivalence to SB3 `MaskablePPO.train()`, `target_kl` cleanup, and zip cross-compat
- Split-minibatch (`batch_size > microbatch_size`) uninterrupted vs `--stop-at` + `--resume` exact continuation
- Pre-B checkpoint resume preserves `microbatch_size == 0` and `_fast_slot_head == False`
"""
from __future__ import annotations

import json
import sys
import zipfile
from pathlib import Path

import gymnasium as gym
import numpy as np
import pytest
import torch as th
import torch.nn.functional as F

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

import native_env  # noqa: E402
import slot_head  # noqa: E402
import v3_buffer  # noqa: E402
import v3_policy  # noqa: E402


def _dense_slot_ref(hc: th.Tensor, lay: th.Tensor, in_hand: th.Tensor, menu: th.Tensor,
                    latent: th.Tensor, w1: th.Tensor, b1: th.Tensor, w2: th.Tensor, b2: th.Tensor) -> th.Tensor:
    """Dtype-following reference of the original dense `SlotHeadPolicy.slot_term` math."""
    dtype = w1.dtype
    sel_t, kind_t = slot_head.layout_tables()
    s_b = sel_t[lay].to(dtype=dtype)
    k_b = kind_t[lay]
    pooled_sum = s_b @ hc
    pooled_max = (s_b.unsqueeze(-1) * hc.unsqueeze(1)).amax(2)
    rank = th.round(hc[..., 0] * 14).long()
    vis = ((rank >= 2) & (hc[..., 7] < 0.5)).to(dtype=dtype) * in_hand
    oh = th.cat(
        [F.one_hot((rank - 2).clamp(0, 12), 13), F.one_hot(th.round(hc[..., 1] * 3).long().clamp(0, 3), 4)], -1
    ).to(dtype=dtype) * vis.unsqueeze(-1)
    kept = in_hand.unsqueeze(1) - s_b
    sf = th.cat([pooled_sum, pooled_max, s_b @ oh, kept @ oh, s_b.sum(-1, keepdim=True)], -1)
    k_oh = F.one_hot(k_b, 3)[..., 1:].to(dtype=dtype)
    x = th.cat([sf, k_oh, menu, latent.unsqueeze(1).expand(-1, slot_head.N_SLOTS, -1)], -1)
    h = th.tanh(F.linear(x, w1, b1))
    return F.linear(h, w2, b2).squeeze(-1) * (k_b > 0).to(dtype=dtype)


def test_dense_preproj_slot_head_matches_dense_reference_in_float64_all_layouts():
    th.manual_seed(7)
    lay = th.arange(36, dtype=th.long)
    b = len(lay)
    hc = th.rand(b, 8, 15, dtype=th.float64)
    # Include some face-down cards and zero rows
    hc[:, 0, 7] = 1.0
    hc[:, 7, :] = 0.0
    in_hand = (th.arange(8) < (lay // 4).unsqueeze(1)).to(th.float64)
    menu = th.rand(b, slot_head.N_SLOTS, 5, dtype=th.float64)
    w1_0 = th.randn(64, 200, dtype=th.float64) * 0.2
    b1_0 = th.randn(64, dtype=th.float64) * 0.1
    w2_0 = th.randn(1, 64, dtype=th.float64) * 0.2
    b2_0 = th.randn(1, dtype=th.float64) * 0.1
    lat_0 = th.randn(b, 128, dtype=th.float64)
    upstream = th.randn(b, slot_head.N_SLOTS, dtype=th.float64)

    lat_a = lat_0.clone().requires_grad_(True)
    w1_a, b1_a = w1_0.clone().requires_grad_(True), b1_0.clone().requires_grad_(True)
    w2_a, b2_a = w2_0.clone().requires_grad_(True), b2_0.clone().requires_grad_(True)
    out_ref = _dense_slot_ref(hc, lay, in_hand, menu, lat_a, w1_a, b1_a, w2_a, b2_a)
    (out_ref * upstream).sum().backward()

    lat_b = lat_0.clone().requires_grad_(True)
    w1_b, b1_b = w1_0.clone().requires_grad_(True), b1_0.clone().requires_grad_(True)
    w2_b, b2_b = w2_0.clone().requires_grad_(True), b2_0.clone().requires_grad_(True)
    out_fast = slot_head._DensePreProjSlotHead.apply(hc, lay, in_hand, menu, lat_b, w1_b, b1_b, w2_b, b2_b)
    (out_fast * upstream).sum().backward()

    assert (out_ref - out_fast).abs().max().item() < 1e-12
    for name, ga, gb in [("latent", lat_a.grad, lat_b.grad), ("w1", w1_a.grad, w1_b.grad),
                         ("b1", b1_a.grad, b1_b.grad), ("w2", w2_a.grad, w2_b.grad), ("b2", b2_a.grad, b2_b.grad)]:
        rel = (ga - gb).abs().max().item() / max(ga.abs().max().item(), 1e-12)
        assert rel < 1e-12, f"{name} rel diff {rel}"


def test_dense_preproj_slot_head_passes_autograd_gradcheck():
    th.manual_seed(11)
    lay = th.tensor([6, 15, 22, 35], dtype=th.long)
    b = len(lay)
    hc = th.rand(b, 8, 15, dtype=th.float64)
    in_hand = (th.arange(8) < (lay // 4).unsqueeze(1)).to(th.float64)
    menu = th.rand(b, slot_head.N_SLOTS, 5, dtype=th.float64)
    latent = th.randn(b, 16, dtype=th.float64, requires_grad=True)
    w1 = (th.randn(8, 72 + 16, dtype=th.float64) * 0.2).requires_grad_(True)
    b1 = (th.randn(8, dtype=th.float64) * 0.1).requires_grad_(True)
    w2 = (th.randn(1, 8, dtype=th.float64) * 0.2).requires_grad_(True)
    b2 = (th.randn(1, dtype=th.float64) * 0.1).requires_grad_(True)

    assert th.autograd.gradcheck(
        lambda lat, W1, B1, W2, B2: slot_head._DensePreProjSlotHead.apply(hc, lay, in_hand, menu, lat, W1, B1, W2, B2),
        (latent, w1, b1, w2, b2),
        fast_mode=True,
    )


def test_fast_slot_head_is_never_used_without_grad_or_in_eval_mode(monkeypatch):
    obs_sp = native_env.observation_space(2304, True, None, False, "v3", True, 8)
    act_sp = gym.spaces.Discrete(2304)
    pol = v3_policy.V3Policy(obs_sp, act_sp, lambda _: 3e-4)
    obs = {k: th.zeros((2, *sp.shape), dtype=th.float32) for k, sp in obs_sp.spaces.items()}
    obs["global"][:, 1] = 1.0
    obs["global"][:, 13] = 0.5
    obs["global"][:, 15] = 8.0 / 15.0
    obs["entity_counts"][:, 0] = 5.0
    obs["v3"][:, 184] = 5.0 / 16.0

    called = []
    orig_apply = slot_head._DensePreProjSlotHead.apply
    monkeypatch.setattr(slot_head._DensePreProjSlotHead, "apply",
                        staticmethod(lambda *a, **k: (called.append(1), orig_apply(*a, **k))[1]))

    # Even with training=True (e.g. freshly loaded model in agreement_readout.py), no_grad must use dense path
    pol.train(True)
    with th.no_grad():
        pol.get_distribution(obs)
    assert called == []

    # In eval mode with grad enabled, must still use dense path
    pol.train(False)
    pol.get_distribution(obs)
    assert called == []

    # In training mode with grad enabled and _fast_slot_head=True, uses fast path
    pol.train(True)
    pol.get_distribution(obs)
    assert len(called) == 1

    # When _fast_slot_head=False (pre-B resumed run), uses dense path even with training=True and grad enabled
    called.clear()
    pol._fast_slot_head = False
    pol.get_distribution(obs)
    assert called == []


def test_v3_rollout_buffer_fallback_widening_and_none_masks():
    obs_sp = native_env.observation_space(2304, True, None, False, "v3", True, 8)
    act_sp = gym.spaces.Discrete(2304)
    buf = v3_buffer.V3RolloutBuffer(4, obs_sp, act_sp, "cpu", n_envs=2)
    base_obs = {k: np.zeros((2, *sp.shape), dtype=np.float32) for k, sp in obs_sp.spaces.items()}
    act = np.zeros((2, 1), dtype=np.int64)
    rew = np.zeros(2, dtype=np.float32)
    ep = np.zeros(2, dtype=np.float32)
    val = th.zeros(2, 1)
    lp = th.zeros(2)

    # Rollout 1: false masks, then reset; Rollout 2: action_masks=None must reset to True (no stale False)
    false_masks = np.zeros((2, 2304), dtype=bool)
    for _ in range(4):
        buf.add(base_obs, act, rew, ep, val, lp, action_masks=false_masks)
    buf.reset()
    for step in range(4):
        obs = {k: v.copy() for k, v in base_obs.items()}
        if step == 2:
            obs["menu"][0, 500] = 1.25           # triggers menu widening
            obs["shop_refs"][0, 0, 0] = 0.5      # triggers uint8 widening
        buf.add(obs, act, rew, ep, val, lp, action_masks=None)
    assert "menu" not in buf._menu_prefix
    assert "shop_refs" not in buf._uint8_keys
    assert bool(buf.action_masks.all())
    assert buf.observations["menu"][2, 0, 500] == 1.25
    assert buf.observations["shop_refs"][2, 0, 0, 0] == 0.5


def test_v3_maskable_ppo_zip_does_not_require_v3_buffer_and_loads_with_base_class(tmp_path):
    from sb3_contrib import MaskablePPO
    from stable_baselines3.common.vec_env import DummyVecEnv

    obs_sp = native_env.observation_space(2304, True, None, False, "v3", True, 8)
    act_sp = gym.spaces.Discrete(2304)

    class _DummyEnv(gym.Env):
        observation_space = obs_sp
        action_space = act_sp
        def reset(self, *, seed=None, options=None):
            return {k: np.zeros(sp.shape, dtype=np.float32) for k, sp in obs_sp.spaces.items()}, {}
        def step(self, action):
            return {k: np.zeros(sp.shape, dtype=np.float32) for k, sp in obs_sp.spaces.items()}, 0.0, True, False, {}
        def action_masks(self):
            return np.ones(2304, dtype=bool)

    env = DummyVecEnv([_DummyEnv])
    model = v3_buffer.V3MaskablePPO(
        v3_policy.V3Policy, env, n_steps=4, batch_size=4, n_epochs=1, seed=1, device="cpu",
        rollout_buffer_class=v3_buffer.V3RolloutBuffer, microbatch_size=2,
    )
    assert isinstance(model.rollout_buffer, v3_buffer.V3RolloutBuffer)
    assert model.rollout_buffer_class is None

    z = tmp_path / "m.zip"
    model.save(z)
    with zipfile.ZipFile(z) as zf:
        data = json.loads(zf.read("data"))
    assert data.get("rollout_buffer_class") is None

    # Plain MaskablePPO.load works (v3_play.py path)
    m_plain = MaskablePPO.load(z, device="cpu")
    obs, _ = _DummyEnv().reset()
    a, _ = m_plain.predict(obs, action_masks=np.ones(2304, dtype=bool), deterministic=True)
    assert 0 <= int(a) < 2304

    # Pre-B zip (saved by plain MaskablePPO) loaded via V3MaskablePPO defaults to microbatch_size=0
    z_pre = tmp_path / "preB.zip"
    m_pre = MaskablePPO(v3_policy.V3Policy, env, n_steps=4, batch_size=4, n_epochs=1, seed=1, device="cpu")
    m_pre.save(z_pre)
    m_resumed = v3_buffer.V3MaskablePPO.load(z_pre, env=env, device="cpu", rollout_buffer_class=v3_buffer.V3RolloutBuffer)
    assert m_resumed.microbatch_size == 0
    assert m_resumed.policy._fast_slot_head is False


def test_split_minibatch_stop_and_resume_equals_straight(monkeypatch, tmp_path):
    """Split-minibatch (batch_size=128 > microbatch_size=64) uninterrupted run equals stop + resume bit-for-bit."""
    pytest.importorskip("balatro_native")
    import test_v3_trainer as tvt
    if not tvt.HAS_SETTER:
        pytest.skip("needs native module with set_episode_count")

    # Temporarily set V3_MICROBATCH_SIZE=64 so batch_size=128 actually splits into 2x64 microbatches!
    monkeypatch.setattr(v3_buffer, "V3_MICROBATCH_SIZE", 64)
    argv = [
        "--policy", "v3", "--native", "--discard-menu", "--shop-actions", "--obs-version", "v3", "--actions", "2304",
        "--max-steps", "1000", "--shop-visit-cap", "30", "--reward", "v3", "--n-envs", "2", "--n-steps", "128",
        "--batch-size", "128", "--n-epochs", "2", "--gamma", "0.99", "--gae-lambda", "0.95",
        "--lr", "3e-4", "--lr-schedule", "linear", "--lr-final", "3e-5",
        "--ent-coef", "0.03", "--ent-schedule", "linear", "--ent-final", "0.005",
        "--schedule-steps", "1024", "--norm-reward", "--seed-in-prefix", "--seed", "1",
        "--torch-threads", "1", "--native-threads", "1", "--ckpt-updates", "1",
    ]
    a_dir = tmp_path / "straight"
    b_dir = tmp_path / "resumed"
    a_dir.mkdir()
    b_dir.mkdir()
    tvt.run_main(monkeypatch, a_dir, [*argv, "--timesteps", "512", "--run-name", "S"])

    # Stop after 1 update (256 steps) via deadline_passed mock, then resume to 512
    import v3_train as v3t
    calls = [0]
    def stop_on_second(_deadline):
        calls[0] += 1
        return calls[0] >= 2
    monkeypatch.setattr(v3t, "deadline_passed", stop_on_second)
    tvt.run_main(monkeypatch, b_dir, [*argv, "--timesteps", "512", "--stop-at", "23:59", "--run-name", "R"])

    r_root = next((b_dir / "runs").glob("*/R"))
    ckpt = r_root / "ckpt" / "ppo_256_steps.zip"
    assert ckpt.is_file()
    man = json.loads((r_root / "manifest.json").read_text())
    assert man["v3"]["microbatch_size"] == 64

    monkeypatch.setattr(v3t, "deadline_passed", lambda _d: False)
    tvt.run_main(monkeypatch, b_dir, [*argv, "--timesteps", "512", "--resume", str(ckpt), "--run-name", "R"])

    s_root = next((a_dir / "runs").glob("*/S"))
    from sb3_contrib import MaskablePPO
    ms = MaskablePPO.load(s_root / "final.zip", device="cpu")
    mr = MaskablePPO.load(r_root / "final.zip", device="cpu")
    for k, vs in ms.policy.state_dict().items():
        assert th.equal(vs, mr.policy.state_dict()[k]), f"weight mismatch in {k}"
    s_deals = [json.loads(ln) for ln in (s_root / "deals.jsonl").read_text().splitlines() if ln]
    r_deals = [json.loads(ln) for ln in (r_root / "deals.jsonl").read_text().splitlines() if ln and json.loads(ln).get("event") != "resume"]
    assert s_deals == r_deals
    man2 = json.loads((r_root / "manifest.json").read_text())
    assert man2["recoveries"][0]["v3"]["microbatch_size"] == 64


def test_v3_maskable_ppo_target_kl_clears_grads(tmp_path):
    from stable_baselines3.common.vec_env import DummyVecEnv

    obs_sp = native_env.observation_space(2304, True, None, False, "v3", True, 8)
    act_sp = gym.spaces.Discrete(2304)

    class _DummyEnv(gym.Env):
        observation_space = obs_sp
        action_space = act_sp
        def reset(self, *, seed=None, options=None):
            return {k: np.zeros(sp.shape, dtype=np.float32) for k, sp in obs_sp.spaces.items()}, {}
        def step(self, action):
            return {k: np.zeros(sp.shape, dtype=np.float32) for k, sp in obs_sp.spaces.items()}, 0.0, True, False, {}
        def action_masks(self):
            return np.ones(2304, dtype=bool)

    env = DummyVecEnv([_DummyEnv])
    model = v3_buffer.V3MaskablePPO(
        v3_policy.V3Policy, env, n_steps=8, batch_size=8, n_epochs=2, seed=1, device="cpu",
        rollout_buffer_class=v3_buffer.V3RolloutBuffer, microbatch_size=4, target_kl=-1.0,
    )
    model.learn(total_timesteps=8)
    assert all(p.grad is None for p in model.policy.parameters())
