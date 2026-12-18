"""Unit tests for M5 Pro Metal 4 + hybrid MPS/CPU accelerator (`scripts/v3_mps.py`).

Checks:
1. `ContigSparseLNLinear` exact float64 equivalence (`<= 1e-12`) to dense `LayerNorm + Linear` AND `gradcheck == True`.
2. `PooledMetalSlotHead` forward + backward parity vs CPU `_DensePreProjSlotHead` across all 36 layouts.
3. `MetalMaskedCat` forward (`log_prob`, `entropy`) + backward (`grad_logits`) parity vs `MaskableCategorical`.
4. `FastCPURolloutActor` value & log_prob exact parity vs `V3Policy` across real Balatro states (hand + shop + blind).
5. `V3MPSHybridTrainer` full PPO minibatch forward/backward parity vs CPU `V3Policy` + `target_kl` grad cleanup +
   checkpoint save/load canonical CPU compatibility (un-permuted weights & Adam state).
6. Uninterrupted vs `--stop-at` + `--resume` bit-for-bit identical weights & `deals.jsonl` under `mps_hybrid=True`.
7. Pre-perf-4x checkpoint (no `"mps_hybrid"` in manifest) resumes on CPU without silently switching to MPS hybrid.
"""
from __future__ import annotations

import copy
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
import v3_mps  # noqa: E402
import v3_policy  # noqa: E402


def test_contig_sparse_ln_linear_float64_exact_and_gradcheck():
    th.manual_seed(42)
    B, d_act, d_zero, H = 6, 37, 53, 12
    D = d_act + d_zero
    x_act = th.randn(B, d_act, dtype=th.float64)
    x_full = th.cat([x_act, th.zeros(B, d_zero, dtype=th.float64)], dim=1)
    ln_w0 = th.randn(D, dtype=th.float64)
    ln_b0 = th.randn(D, dtype=th.float64)
    lin_w0 = th.randn(H, D, dtype=th.float64) * 0.2
    lin_b0 = th.randn(H, dtype=th.float64) * 0.1
    up = th.randn(B, H, dtype=th.float64)

    xa = x_full.clone().requires_grad_(True)
    lwa, lba = ln_w0.clone().requires_grad_(True), ln_b0.clone().requires_grad_(True)
    wa, ba = lin_w0.clone().requires_grad_(True), lin_b0.clone().requires_grad_(True)
    out_ref = F.linear(F.layer_norm(xa, (D,), lwa, lba, 1e-5), wa, ba)
    (out_ref * up).sum().backward()

    xb = x_act.clone().requires_grad_(True)
    lwb, lbb = ln_w0.clone().requires_grad_(True), ln_b0.clone().requires_grad_(True)
    wb, bb = lin_w0.clone().requires_grad_(True), lin_b0.clone().requires_grad_(True)
    out_sp = v3_mps.ContigSparseLNLinear.apply(xb, lwb, lbb, wb, bb, D, 1e-5)
    (out_sp * up).sum().backward()

    assert (out_ref - out_sp).abs().max().item() < 1e-12
    assert (xa.grad[:, :d_act] - xb.grad).abs().max().item() < 1e-12
    assert (lwa.grad - lwb.grad).abs().max().item() < 1e-12
    assert (lba.grad - lbb.grad).abs().max().item() < 1e-12
    assert (wa.grad - wb.grad).abs().max().item() < 1e-12
    assert (ba.grad - bb.grad).abs().max().item() < 1e-12

    assert th.autograd.gradcheck(
        lambda x, lw, lb, w, b: v3_mps.ContigSparseLNLinear.apply(x, lw, lb, w, b, D, 1e-5),
        (
            x_act[:2].clone().requires_grad_(True),
            ln_w0.clone().requires_grad_(True),
            ln_b0.clone().requires_grad_(True),
            lin_w0.clone().requires_grad_(True),
            lin_b0.clone().requires_grad_(True),
        ),
        fast_mode=True,
    )


@pytest.mark.skipif(not v3_mps.mps_hybrid_available(), reason="requires Apple Silicon MPS with compile_shader")
def test_pooled_metal_slot_head_matches_cpu_all_layouts():
    th.manual_seed(7)
    lay = th.arange(36, dtype=th.long).repeat(8)
    n = len(lay)
    hc = th.rand(n, 8, 15, dtype=th.float32)
    hc[:, 0, 7] = (th.rand(n) < 0.15).float()
    in_hand = (th.arange(8) < (lay // 4).unsqueeze(1)).float()
    menu = th.rand(n, slot_head.N_SLOTS, 5, dtype=th.float32)
    lat0 = th.randn(n, 128, dtype=th.float32)
    w1_0 = th.randn(64, 200, dtype=th.float32) * 0.15
    b1_0 = th.randn(64, dtype=th.float32) * 0.1
    w2_0 = th.randn(1, 64, dtype=th.float32) * 0.15
    b2_0 = th.randn(1, dtype=th.float32) * 0.1
    up = th.randn(n, slot_head.N_SLOTS, dtype=th.float32)

    lat_c = lat0.clone().requires_grad_(True)
    w1_c, b1_c = w1_0.clone().requires_grad_(True), b1_0.clone().requires_grad_(True)
    w2_c, b2_c = w2_0.clone().requires_grad_(True), b2_0.clone().requires_grad_(True)
    out_c = slot_head._DensePreProjSlotHead.apply(hc, lay, in_hand, menu, lat_c, w1_c, b1_c, w2_c, b2_c)
    (out_c * up).sum().backward()

    scratch = v3_mps._SlotScratch(n)
    lat_m = lat0.to("mps").requires_grad_(True)
    w1_m, b1_m = w1_0.to("mps").requires_grad_(True), b1_0.to("mps").requires_grad_(True)
    w2_m, b2_m = w2_0.to("mps").requires_grad_(True), b2_0.to("mps").requires_grad_(True)
    out_m = v3_mps.PooledMetalSlotHead.apply(
        hc.to("mps"), lay.to("mps"), in_hand.to("mps"), menu.to("mps"),
        lat_m, w1_m, b1_m, w2_m, b2_m, scratch,
    )
    (out_m * up.to("mps")).sum().backward()
    th.mps.synchronize()

    assert (out_c - out_m.cpu()).abs().max().item() < 5e-6
    for name, gc, gm in [
        ("latent", lat_c.grad, lat_m.grad.cpu()),
        ("w1", w1_c.grad, w1_m.grad.cpu()),
        ("b1", b1_c.grad, b1_m.grad.cpu()),
        ("w2", w2_c.grad, w2_m.grad.cpu()),
        ("b2", b2_c.grad, b2_m.grad.cpu()),
    ]:
        rel = (gc - gm).abs().max().item() / max(gc.abs().max().item(), 1e-8)
        assert rel < 2e-5, f"{name} rel diff {rel}"


@pytest.mark.skipif(not v3_mps.mps_hybrid_available(), reason="requires Apple Silicon MPS with compile_shader")
def test_metal_masked_cat_matches_maskable_categorical():
    from sb3_contrib.common.maskable.distributions import MaskableCategorical

    th.manual_seed(13)
    B = 64
    lg0 = th.randn(B, 2304, dtype=th.float32)
    mk = th.rand(B, 2304) < 0.15
    mk[:, 0] = True
    mk[0, :] = False
    mk[0, 5] = True  # single legal action
    act = th.argmax(mk.to(th.int32), dim=1)

    lga = lg0.clone().requires_grad_(True)
    dist = MaskableCategorical(logits=lga, masks=mk)
    lpa = dist.log_prob(act)
    enta = dist.entropy()
    (-lpa.mean() - 0.03 * enta.mean()).backward()

    lgb = lg0.to("mps").requires_grad_(True)
    lpb, entb = v3_mps.MetalMaskedCat.apply(lgb, mk.to("mps"), act.to("mps"))
    (-lpb.mean() - 0.03 * entb.mean()).backward()
    th.mps.synchronize()

    assert (lpa - lpb.cpu()).abs().max().item() < 1e-5
    assert (enta - entb.cpu()).abs().max().item() < 2e-5
    assert (lga.grad - lgb.grad.cpu()).abs().max().item() < 1e-6


@pytest.mark.skipif(not v3_mps.mps_hybrid_available(), reason="requires Apple Silicon MPS with compile_shader")
def test_fast_cpu_rollout_actor_matches_v3_policy_real_states(tmp_path):
    pytest.importorskip("balatro_native")
    import v3_train as v3t

    env = v3t.RecordingNativeVecEnv(
        [f"TRAIN1x{i}" for i in range(4)],
        honest_menu=True, discard_menu=True, actions=2304, max_steps=1000,
        threads=1, shop_actions=True, obs_version="v3", reward_mode="v3",
        shop_visit_cap=30, hand_cap=8, deal_log=tmp_path / "deals.jsonl",
    )
    env._reset_seeds()
    obs = env.reset()
    pol = v3_policy.V3Policy(env.observation_space, env.action_space, lambda _: 3e-4)
    pol.train(False)
    actor = v3_mps.FastCPURolloutActor(pol)
    try:
        for _ in range(25):
            masks = env.action_masks()
            acts_t, vals, lps = actor.forward_rollout(obs, masks)
            with th.no_grad():
                obs_t = {k: th.from_numpy(v) for k, v in obs.items()}
                v_ref, lp_ref, _ = pol.evaluate_actions(obs_t, acts_t, action_masks=th.from_numpy(masks))
            assert (vals.flatten() - v_ref.flatten()).abs().max().item() < 1e-5
            assert (lps - lp_ref).abs().max().item() < 1e-5
            obs, _, _, _ = env.step(acts_t.numpy())
    finally:
        env.close()


@pytest.mark.skipif(not v3_mps.mps_hybrid_available(), reason="requires Apple Silicon MPS with compile_shader")
def test_mps_hybrid_target_kl_clears_grads_and_zip_loads_on_cpu(tmp_path):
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
            m = np.zeros(2304, dtype=bool)
            m[0] = True
            return m

    env = DummyVecEnv([_DummyEnv])
    model = v3_buffer.V3MaskablePPO(
        v3_policy.V3Policy, env, n_steps=8, batch_size=8, n_epochs=2, seed=1, device="cpu",
        rollout_buffer_class=v3_buffer.V3RolloutBuffer, microbatch_size=4, mps_hybrid=True, target_kl=-1.0,
    )
    model.learn(total_timesteps=8)
    assert model._mps_trainer is not None
    assert all(p.grad is None for p in model.policy.parameters())
    assert all(p.grad is None for p in model._mps_trainer.mps_policy.parameters())

    # Save & verify plain CPU MaskablePPO.load works with canonical weights
    z = tmp_path / "mps_hybrid.zip"
    model.save(z)
    with zipfile.ZipFile(z) as zf:
        data = json.loads(zf.read("data"))
    assert "mps_hybrid" not in data and "_mps_trainer" not in data
    loaded = MaskablePPO.load(z, device="cpu")
    obs, _ = _DummyEnv().reset()
    a, _ = loaded.predict(obs, action_masks=np.ones(2304, dtype=bool), deterministic=True)
    assert 0 <= int(a) < 2304


@pytest.mark.skipif(not v3_mps.mps_hybrid_available(), reason="requires Apple Silicon MPS with compile_shader")
def test_mps_hybrid_stop_and_resume_equals_straight(monkeypatch, tmp_path):
    """Uninterrupted vs --stop-at + --resume under MPS hybrid produces bit-for-bit identical weights & deals."""
    pytest.importorskip("balatro_native")
    import test_v3_trainer as tvt
    import v3_train as v3t
    if not tvt.HAS_SETTER:
        pytest.skip("needs native module with set_episode_count")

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
    assert man["v3"]["mps_hybrid"] is True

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
    assert man2["recoveries"][0]["v3"]["mps_hybrid"] is True


@pytest.mark.skipif(not v3_mps.mps_hybrid_available(), reason="requires Apple Silicon MPS with compile_shader")
def test_pre_perf4x_manifest_resume_keeps_cpu_mode(monkeypatch, tmp_path):
    """A pre-perf-4x run whose manifest lacks `v3.mps_hybrid` resumes with `mps_hybrid=False` (CPU path)."""
    pytest.importorskip("balatro_native")
    import test_v3_trainer as tvt
    import v3_train as v3t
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
    monkeypatch.setenv("BALATRO_MPS_HYBRID", "0")
    calls = [0]
    def stop_on_second(_d):
        calls[0] += 1
        return calls[0] >= 2
    monkeypatch.setattr(v3t, "deadline_passed", stop_on_second)
    tvt.run_main(monkeypatch, tmp_path, [*argv, "--timesteps", "256", "--stop-at", "23:59", "--run-name", "OLD"])

    root = next((tmp_path / "runs").glob("*/OLD"))
    man_path = root / "manifest.json"
    man = json.loads(man_path.read_text())
    man["v3"].pop("mps_hybrid", None)  # simulate pre-perf-4x manifest
    man_path.write_text(json.dumps(man, indent=2))

    # Even with BALATRO_MPS_HYBRID=1, resuming a pre-perf-4x manifest must keep mps_hybrid=False
    monkeypatch.setenv("BALATRO_MPS_HYBRID", "1")
    monkeypatch.setattr(v3t, "deadline_passed", lambda _d: False)
    ckpt = root / "ckpt" / "ppo_128_steps.zip"
    tvt.run_main(monkeypatch, tmp_path, [*argv, "--timesteps", "256", "--resume", str(ckpt), "--run-name", "OLD"])
    man2 = json.loads(man_path.read_text())
    assert man2["recoveries"][0]["v3"]["mps_hybrid"] is False


@pytest.mark.skipif(not v3_mps.mps_hybrid_available(), reason="requires Apple Silicon MPS with compile_shader")
def test_det_emb8_and_csr_seg_sum_match_pytorch_exact():
    th.manual_seed(21)
    emb = th.nn.Embedding(300, 8, padding_idx=0).to("mps")
    idx = th.randint(0, 300, (512, 8), device="mps")
    up = th.randn(512, 8, 8, device="mps")

    emb.zero_grad()
    (emb(idx) * up).sum().backward()
    g_ref = emb.weight.grad.clone()

    emb.zero_grad()
    (v3_mps._det_emb(emb, idx) * up).sum().backward()
    g_det1 = emb.weight.grad.clone()

    emb.zero_grad()
    (v3_mps._det_emb(emb, idx) * up).sum().backward()
    g_det2 = emb.weight.grad.clone()
    th.mps.synchronize()

    assert th.equal(g_det1, g_det2)
    assert (g_det1[0] == 0).all()
    assert (g_ref - g_det1).abs().max().item() < 1e-5

    # CSR seg sum & gather determinism + exactness
    B = 32
    lens = th.randint(0, 12, (B,))
    offs = th.zeros(B + 1, dtype=th.int32)
    offs[1:] = th.cumsum(lens, dim=0)
    b_local = th.repeat_interleave(th.arange(B, dtype=th.long), lens).to("mps")
    P = len(b_local)
    offs_m = offs.to("mps")

    h = th.randn(P, 64, device="mps", requires_grad=True)
    h_ref = h.detach().clone().requires_grad_(True)
    up_o = th.randn(B, 64, device="mps")
    o_det = v3_mps._DetCSRSegSum.apply(h, offs_m, b_local, B)
    o_ref = h_ref.new_zeros(B, 64).index_add(0, b_local, h_ref)
    (o_det * up_o).sum().backward()
    (o_ref * up_o).sum().backward()
    th.mps.synchronize()
    assert (o_det - o_ref).abs().max().item() < 1e-5
    assert th.equal(h.grad, h_ref.grad)

    x = th.randn(B, 64, device="mps", requires_grad=True)
    x_ref = x.detach().clone().requires_grad_(True)
    up_g = th.randn(P, 64, device="mps")
    (v3_mps._DetCSRGather.apply(x, offs_m, b_local) * up_g).sum().backward()
    (x_ref[b_local] * up_g).sum().backward()
    th.mps.synchronize()
    assert (x.grad - x_ref.grad).abs().max().item() < 1e-5


@pytest.mark.skipif(not v3_mps.mps_hybrid_available(), reason="requires Apple Silicon MPS with compile_shader")
def test_metal_cat_fwd_has_no_barrier_race_under_delayed_readers():
    """Regression for Astra Blocker 1: delaying simdgroup != 0 reads in masked_cat_fwd must not corrupt lp/entropy."""
    delay = "\n    if (sid != 0) { volatile float t = 0.0f; for (int k = 0; k < 2000; k++) t = t + 1.0f; }\n"
    for anchor in ("float max_v = tg_max[0];", "float lse = max_v + log(tg_sum[0]);"):
        assert anchor in v3_mps._METAL_CAT_SRC
        delayed_src = v3_mps._METAL_CAT_SRC.replace(anchor, delay + "    " + anchor, 1)
        lib = th.mps.compile_shader(delayed_src)
        B = 32
        lg = th.zeros((B, 2304), dtype=th.float32, device="mps")
        mk = th.ones((B, 2304), dtype=th.bool, device="mps")
        act = th.zeros((B,), dtype=th.long, device="mps")
        lp = th.empty(B, dtype=th.float32, device="mps")
        ent = th.empty(B, dtype=th.float32, device="mps")
        lse = th.empty(B, dtype=th.float32, device="mps")
        expected = float(np.log(2304.0))
        for _ in range(3):
            lib.masked_cat_fwd(lg, mk, act, lp, ent, lse, threads=(B * 256, 1, 1), group_size=(256, 1, 1))
            th.mps.synchronize()
            assert (lp.cpu() + expected).abs().max().item() < 1e-4
            assert (ent.cpu() - expected).abs().max().item() < 1e-4


@pytest.mark.skipif(not v3_mps.mps_hybrid_available(), reason="requires Apple Silicon MPS with compile_shader")
def test_menu_widening_retires_mps_mirror_and_preserves_cpu_updates(monkeypatch):
    """Regression for Astra Blocker 2: widening menu retires MPS mirror so save() never rolls back CPU updates."""
    import io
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
        v3_policy.V3Policy, env, n_steps=2, batch_size=2, n_epochs=1, seed=1, device="cpu",
        rollout_buffer_class=v3_buffer.V3RolloutBuffer, microbatch_size=2, mps_hybrid=True,
    )
    assert model._ensure_mps_hybrid() is not None
    # Trigger menu widening on buffer
    obs = {k: np.zeros((1, *sp.shape), dtype=np.float32) for k, sp in obs_sp.spaces.items()}
    obs["menu"][0, 436] = 1.0
    for _ in range(2):
        model.rollout_buffer.add(
            obs, np.zeros((1, 1), dtype=np.int64), np.zeros(1, dtype=np.float32),
            np.zeros(1, dtype=np.float32), th.zeros(1, 1), th.zeros(1), action_masks=np.ones((1, 2304), dtype=bool),
        )
    assert "menu" not in model.rollout_buffer._menu_prefix

    def fake_cpu_train(self):
        with th.no_grad():
            self.policy.value_net.bias.fill_(42.0)
        self.policy.optimizer.state[self.policy.value_net.bias] = {"step": th.tensor(7.0)}

    monkeypatch.setattr(MaskablePPO, "train", fake_cpu_train)
    model.train()
    assert model._mps_trainer is None and model.mps_hybrid is False and model._mps_retired is True
    buf_io = io.BytesIO()
    model.save(buf_io)
    assert float(model.policy.value_net.bias.item()) == 42.0
    assert float(model.policy.optimizer.state[model.policy.value_net.bias]["step"].item()) == 7.0

    # Regression for Astra Round 2 Blocker 1: reload with launch mps_hybrid=True override must keep MPS retired
    # and preserve widened buffer keys, exact next sampled actions, and exact Torch RNG state.
    import train_ppo_baseline as tpb
    buf_io.seek(0)
    reloaded = tpb.load_for_resume(
        buf_io, env, device="cpu", algo_cls=v3_buffer.V3MaskablePPO,
        rollout_buffer_class=v3_buffer.V3RolloutBuffer, microbatch_size=2, mps_hybrid=True,
    )
    assert float(reloaded.policy.value_net.bias.item()) == 42.0
    assert reloaded.mps_hybrid is False
    assert reloaded._mps_retired is True
    assert reloaded._mps_trainer is None
    assert reloaded._fast_rollout_actor is None
    assert reloaded._ensure_mps_hybrid() is None
    assert "menu" not in reloaded.rollout_buffer._menu_prefix
    assert set(reloaded.rollout_buffer._menu_prefix) == set(model.rollout_buffer._menu_prefix)

    # Plain CPU MaskablePPO.load must also remain compatible with the saved zip.
    buf_io.seek(0)
    plain = MaskablePPO.load(buf_io, device="cpu")
    assert float(plain.policy.value_net.bias.item()) == 42.0

    # Compare next decision + Torch RNG state between live retired model and reloaded model.
    obs8 = {k: th.zeros((8, *sp.shape), dtype=th.float32) for k, sp in obs_sp.spaces.items()}
    masks8 = np.zeros((8, 2304), dtype=bool)
    masks8[:, :100] = True
    model.policy.set_training_mode(False)
    reloaded.policy.set_training_mode(False)
    th.manual_seed(123)
    with th.no_grad():
        a_live, v_live, lp_live = model.policy(obs8, action_masks=masks8)
    rng_live = th.get_rng_state()
    th.manual_seed(123)
    with th.no_grad():
        a_rel, v_rel, lp_rel = reloaded.policy(obs8, action_masks=masks8)
    rng_rel = th.get_rng_state()
    assert th.equal(a_live, a_rel)
    assert th.equal(v_live, v_rel)
    assert th.equal(lp_live, lp_rel)
    assert th.equal(rng_live, rng_rel)


@pytest.mark.skipif(not v3_mps.mps_hybrid_available(), reason="requires Apple Silicon MPS with compile_shader")
@pytest.mark.parametrize("pi_arch", ([128], [128, 128], [256, 128], [128, 128, 128]))
def test_arbitrary_actor_depth_matches_v3_policy(pi_arch):
    """Regression for Astra Blocker 3: any supported actor depth executes every layer in rollout & MPS train."""
    th.manual_seed(7)
    obs_sp = native_env.observation_space(2304, True, None, False, "v3", True, 8)
    act_sp = gym.spaces.Discrete(2304)
    pol = v3_policy.V3Policy(obs_sp, act_sp, lambda _: 3e-4, net_arch={"pi": pi_arch, "vf": [128, 128]})
    pol.train(False)
    buf = v3_buffer.V3RolloutBuffer(4, obs_sp, act_sp, "cpu", n_envs=2)
    assert v3_mps.can_use_mps_hybrid(pol, buf)

    obs_np = {k: np.zeros((2, *sp.shape), dtype=np.float32) for k, sp in obs_sp.spaces.items()}
    obs_np["global"][:, 0] = 1.0
    obs_np["global"][:, 1] = 0.5
    masks_np = np.ones((2, 2304), dtype=bool)
    actor = v3_mps.FastCPURolloutActor(pol)
    hooks_hit = []
    # policy_net[0..1] are fused into sparse LN+Linear; policy_net[2:] (final Tanh, plus all deeper layers) run directly.
    target_layer = pol.mlp_extractor.policy_net[-2] if len(pi_arch) >= 2 else pol.mlp_extractor.policy_net[-1]
    h = target_layer.register_forward_hook(lambda *_a: hooks_hit.append(1))
    try:
        acts, vals, lps = actor.forward_rollout(obs_np, masks_np)
        assert len(hooks_hit) == 1
        with th.no_grad():
            v_ref, lp_ref, _ = pol.evaluate_actions(
                {k: th.from_numpy(v) for k, v in obs_np.items()}, acts, action_masks=th.from_numpy(masks_np)
            )
        assert (vals.flatten() - v_ref.flatten()).abs().max().item() < 1e-5
        assert (lps - lp_ref).abs().max().item() < 1e-5
    finally:
        h.remove()

    # Also verify V3MPSHybridTrainer executes all layers & matches CPU V3Policy on a real PPO update.
    for _ in range(4):
        buf.add(
            obs_np,
            acts.numpy(),
            np.array([0.5, -0.25], dtype=np.float32),
            np.array([False, False], dtype=bool),
            vals.flatten(),
            lps,
            action_masks=masks_np,
        )
    buf.compute_returns_and_advantage(vals.flatten(), np.array([False, False], dtype=bool))

    pol_cpu = copy.deepcopy(pol)
    pol_cpu.train(True)
    trainer = v3_mps.V3MPSHybridTrainer(pol, batch_size=8)
    mps_hooks_hit = []
    mps_target = (
        trainer.mps_policy.mlp_extractor.policy_net[-2]
        if len(pi_arch) >= 2
        else trainer.mps_policy.mlp_extractor.policy_net[-1]
    )
    hm = mps_target.register_forward_hook(lambda *_a: mps_hooks_hit.append(1))
    try:
        np.random.seed(11)
        res = trainer.train_epochs(
            buf, batch_size=8, n_epochs=1, clip_range=0.2, clip_range_vf=None,
            ent_coef=0.03, vf_coef=0.5, max_grad_norm=0.5, normalize_advantage=True, target_kl=None,
        )
    finally:
        hm.remove()
    assert len(mps_hooks_hit) == 1

    # Compare against exact CPU forward/backward/step on the same batch order.
    np.random.seed(11)
    rd = next(buf.get(8))
    pol_cpu.optimizer.zero_grad(set_to_none=True)
    v_c, lp_c, ent_c = pol_cpu.evaluate_actions(rd.observations, rd.actions.long().flatten(), action_masks=rd.action_masks)
    adv_c = (rd.advantages - rd.advantages.mean()) / (rd.advantages.std() + 1e-8)
    ratio_c = th.exp(lp_c - rd.old_log_prob)
    pg_c = -th.min(adv_c * ratio_c, adv_c * th.clamp(ratio_c, 0.8, 1.2)).mean()
    vf_c = F.mse_loss(rd.returns, v_c.flatten())
    ent_loss_c = -ent_c.mean()
    loss_c = pg_c + 0.03 * ent_loss_c + 0.5 * vf_c
    loss_c.backward()
    th.nn.utils.clip_grad_norm_(pol_cpu.parameters(), 0.5)
    pol_cpu.optimizer.step()

    assert abs(res["loss_val"] - float(loss_c.item())) < 1e-4
    max_param_diff = max(
        (p1.detach() - p2.detach()).abs().max().item()
        for p1, p2 in zip(pol.parameters(), pol_cpu.parameters())
    )
    assert max_param_diff < 1e-5


@pytest.mark.skipif(not v3_mps.mps_hybrid_available(), reason="requires Apple Silicon MPS with compile_shader")
def test_hybrid_resume_refuses_loudly_when_mps_unavailable(monkeypatch, tmp_path, capsys):
    """Regression for Astra Blocker 4: resuming a v3.mps_hybrid=True run refuses loudly if MPS is unavailable."""
    pytest.importorskip("balatro_native")
    import test_v3_trainer as tvt
    import v3_train as v3t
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
    tvt.run_main(monkeypatch, tmp_path, [*argv, "--timesteps", "256", "--stop-at", "23:59", "--run-name", "HYB"])

    root = next((tmp_path / "runs").glob("*/HYB"))
    ckpt = root / "ckpt" / "ppo_128_steps.zip"
    assert json.loads((root / "manifest.json").read_text())["v3"]["mps_hybrid"] is True

    monkeypatch.setattr(v3t, "deadline_passed", lambda _d: False)
    monkeypatch.setattr(v3_mps, "mps_hybrid_available", lambda: False)
    with pytest.raises(SystemExit):
        tvt.run_main(monkeypatch, tmp_path, [*argv, "--timesteps", "256", "--resume", str(ckpt), "--run-name", "HYB"])
    assert "v3.mps_hybrid=True" in capsys.readouterr().err


@pytest.mark.skipif(not v3_mps.mps_hybrid_available(), reason="requires Apple Silicon MPS with compile_shader")
def test_ineligible_net_arch_records_cpu_and_resumes_without_mps(monkeypatch, tmp_path, capsys):
    """Regression for Astra Round 2 Blocker 2: ineligible architecture records mps_hybrid=False and resumes on CPU."""
    pytest.importorskip("balatro_native")
    import test_v3_trainer as tvt
    import v3_train as v3t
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
        "--net-arch", "256", "256",
    ]
    calls = [0]
    def stop_on_second(_d):
        calls[0] += 1
        return calls[0] >= 2
    monkeypatch.setattr(v3t, "deadline_passed", stop_on_second)
    tvt.run_main(monkeypatch, tmp_path, [*argv, "--timesteps", "256", "--stop-at", "23:59", "--run-name", "WIDE"])

    root = next((tmp_path / "runs").glob("*/WIDE"))
    ckpt = root / "ckpt" / "ppo_128_steps.zip"
    m_path = root / "manifest.json"
    m_data = json.loads(m_path.read_text())
    assert m_data["v3"]["mps_hybrid"] is False

    # Resuming an ineligible CPU run must succeed even with MPS disabled and BALATRO_MPS_HYBRID=0.
    monkeypatch.setattr(v3t, "deadline_passed", lambda _d: False)
    monkeypatch.setenv("BALATRO_MPS_HYBRID", "0")
    monkeypatch.setattr(v3_mps, "mps_hybrid_available", lambda: False)
    tvt.run_main(monkeypatch, tmp_path, [*argv, "--timesteps", "256", "--resume", str(ckpt), "--run-name", "WIDE"])
    assert (root / "final.zip").is_file()

    # Conversely, if a manifest claims v3.mps_hybrid=True for an ineligible policy, resume must refuse before writing.
    monkeypatch.delenv("BALATRO_MPS_HYBRID", raising=False)
    monkeypatch.setattr(v3_mps, "mps_hybrid_available", lambda: True)
    m_bad = json.loads(m_path.read_text())
    m_bad["v3"]["mps_hybrid"] = True
    m_bad_text = json.dumps(m_bad, indent=2)
    m_path.write_text(m_bad_text)
    with pytest.raises(SystemExit):
        tvt.run_main(monkeypatch, tmp_path, [*argv, "--timesteps", "256", "--resume", str(ckpt), "--run-name", "WIDE"])
    assert "cannot use the MPS hybrid trainer" in capsys.readouterr().err
    assert m_path.read_text() == m_bad_text
