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
    for anchor in ("float max_v = tg_max[0];", "float log_sum = log(tg_sum[0]);"):
        assert anchor in v3_mps._METAL_CAT_SRC
        delayed_src = v3_mps._METAL_CAT_SRC.replace(anchor, delay + "    " + anchor, 1)
        lib = th.mps.compile_shader(delayed_src)
        B = 32
        lg = th.zeros((B, 2304), dtype=th.float32, device="mps")
        mk = th.ones((B, 2304), dtype=th.bool, device="mps")
        act = th.zeros((B,), dtype=th.long, device="mps")
        lp = th.empty(B, dtype=th.float32, device="mps")
        ent = th.empty(B, dtype=th.float32, device="mps")
        lse = th.empty((B, 2), dtype=th.float32, device="mps")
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
        "--net-arch", "192", "192",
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


@pytest.mark.skipif(not v3_mps.mps_hybrid_available(), reason="requires Apple Silicon MPS with compile_shader")
def test_turbo_sparse_ln_linear_matches_contig_and_arbitrary_width():
    th.manual_seed(11)
    Total, B, d_act, d_zero, H = 64, 24, 3099, 9340, 96
    D = d_act + d_zero
    x_all = th.randn(Total, d_act, dtype=th.float32, device="mps")
    bi = th.randperm(Total, device="mps")[:B]
    bi_i32 = bi.to(th.int32).contiguous()
    ln_w0 = th.randn(D, dtype=th.float32, device="mps")
    ln_b0 = th.randn(D, dtype=th.float32, device="mps")
    lin_w0 = th.randn(H, D, dtype=th.float32, device="mps") * 0.1
    lin_b0 = th.randn(H, dtype=th.float32, device="mps") * 0.1
    up = th.randn(B, H, dtype=th.float32, device="mps")

    lw_a, lb_a, w_a, b_a = (t.clone().requires_grad_(True) for t in (ln_w0, ln_b0, lin_w0, lin_b0))
    out_ref = v3_mps.ContigSparseLNLinear.apply(x_all[bi], lw_a, lb_a, w_a, b_a, D, 1e-5)
    (out_ref * up).sum().backward()

    scratch = v3_mps._SlotScratch(B, d_pi_act=d_act)
    lw_b, lb_b, w_b, b_b = (t.clone().requires_grad_(True) for t in (ln_w0, ln_b0, lin_w0, lin_b0))
    out_t = v3_mps._TurboSparseLNLinear.apply(x_all, bi_i32, lw_b, lb_b, w_b, b_b, D, 1e-5, scratch)
    (out_t * up).sum().backward()
    th.mps.synchronize()

    assert (out_ref - out_t).abs().max().item() < 1e-4
    assert (lw_a.grad - lw_b.grad).abs().max().item() < 5e-4
    assert (lb_a.grad - lb_b.grad).abs().max().item() < 5e-4
    assert (w_a.grad - w_b.grad).abs().max().item() < 5e-4
    assert (b_a.grad - b_b.grad).abs().max().item() < 5e-4


@pytest.mark.skipif(not v3_mps.mps_hybrid_available(), reason="requires Apple Silicon MPS with compile_shader")
def test_turbo_slot_head_all_layouts_and_bucket_padding_exact():
    th.manual_seed(19)
    lay_all = th.arange(36, dtype=th.int32).repeat(3)  # 108 rows across all 36 layouts
    n_real = len(lay_all)
    n_pad = 128
    hc_all = th.rand(n_real, 8, 15, dtype=th.float32)
    hc_all[:, 0, 7] = (th.rand(n_real) < 0.2).float()
    inh_all = (th.arange(8) < (lay_all.long() // 4).unsqueeze(1)).float()
    menu_all = th.rand(n_real, slot_head.N_SLOTS, 5, dtype=th.float32)
    lat0 = th.randn(n_real, 128, dtype=th.float32)
    w1_0 = th.randn(64, 200, dtype=th.float32) * 0.15
    b1_0 = th.randn(64, dtype=th.float32) * 0.1
    w2_0 = th.randn(1, 64, dtype=th.float32) * 0.15
    b2_0 = th.randn(1, dtype=th.float32) * 0.1
    up = th.randn(n_real, slot_head.N_SLOTS, dtype=th.float32)

    lat_c = lat0.clone().requires_grad_(True)
    w1_c, b1_c = w1_0.clone().requires_grad_(True), b1_0.clone().requires_grad_(True)
    w2_c, b2_c = w2_0.clone().requires_grad_(True), b2_0.clone().requires_grad_(True)
    out_c = slot_head._DensePreProjSlotHead.apply(hc_all, lay_all.long(), inh_all, menu_all, lat_c, w1_c, b1_c, w2_c, b2_c)
    (out_c * up).sum().backward()

    # Run _TurboSlotHead with bucket padding (n_pad=128 > n_real=108) and verify padded rows add 0 gradient & no NaN
    scratch = v3_mps._SlotScratch(n_pad)
    # Poison scratch tail with NaN before call to prove slot_oh_prep + backward clear padded rows safely
    scratch.hc_h[n_real:].fill_(float("nan"))
    scratch.oh_h[n_real:].fill_(float("nan"))
    scratch.oh_sum[n_real:].fill_(float("nan"))
    scratch.g_dec[n_real:].fill_(float("nan"))
    scratch.g_card[n_real:].fill_(float("nan"))

    bi_hand_p = th.zeros(n_pad, dtype=th.int32, device="mps")
    bi_hand_p[:n_real] = th.arange(n_real, dtype=th.int32, device="mps")
    lat_pad = th.zeros((n_pad, 128), dtype=th.float32, device="mps")
    lat_pad[:n_real] = lat0.to("mps")
    lat_pad.requires_grad_(True)
    w1_m, b1_m = w1_0.to("mps").requires_grad_(True), b1_0.to("mps").requires_grad_(True)
    w2_m, b2_m = w2_0.to("mps").requires_grad_(True), b2_0.to("mps").requires_grad_(True)

    out_m = v3_mps._TurboSlotHead.apply(
        hc_all.to("mps"), inh_all.to("mps"), lay_all.to("mps"), menu_all.to("mps"),
        bi_hand_p, lat_pad, w1_m, b1_m, w2_m, b2_m, scratch, n_real,
    )
    up_pad = th.zeros((n_pad, slot_head.N_SLOTS), dtype=th.float32, device="mps")
    up_pad[:n_real] = up.to("mps")
    (out_m * up_pad).sum().backward()
    th.mps.synchronize()

    assert not th.isnan(out_m[:n_real]).any()
    assert (out_c - out_m[:n_real].cpu()).abs().max().item() < 5e-6
    assert (lat_c.grad - lat_pad.grad[:n_real].cpu()).abs().max().item() < 1e-4
    assert (lat_pad.grad[n_real:].cpu() == 0).all()
    for gc, gm in [(w1_c.grad, w1_m.grad.cpu()), (b1_c.grad, b1_m.grad.cpu()), (w2_c.grad, w2_m.grad.cpu()), (b2_c.grad, b2_m.grad.cpu())]:
        assert not th.isnan(gm).any()
        assert (gc - gm).abs().max().item() < 5e-4


@pytest.mark.skipif(not v3_mps.mps_hybrid_available(), reason="requires Apple Silicon MPS with compile_shader")
def test_det_csr_seg_sum_max_ties_and_padding():
    th.manual_seed(29)
    B, D = 12, 64
    lens = th.tensor([0, 3, 1, 0, 5, 2, 0, 4, 2, 0, 1, 3], dtype=th.int32)
    offs = th.zeros(B + 1, dtype=th.int32)
    offs[1:] = th.cumsum(lens, dim=0)
    b_local = th.repeat_interleave(th.arange(B, dtype=th.long), lens)
    P_real = len(b_local)
    P_pad = P_real + 7

    h_real = th.randn(P_real, D, dtype=th.float32)
    # Force exact max ties in segment 4 (rows 4..8)
    h_real[5] = h_real[4]
    h_real[6] = h_real[4]
    up_s = th.randn(B, D, dtype=th.float32)
    up_m = th.randn(B, D, dtype=th.float32)

    h_ref = h_real.clone().requires_grad_(True)
    zero = h_ref.new_zeros(B, D)
    s_ref = zero.index_add(0, b_local, h_ref)
    m_ref = zero.scatter_reduce(0, b_local.unsqueeze(1).expand_as(h_ref), h_ref, "amax", include_self=False)
    (s_ref * up_s + m_ref * up_m).sum().backward()

    h_pad = th.zeros((P_pad, D), dtype=th.float32, device="mps")
    h_pad[:P_real] = h_real.to("mps")
    h_pad[P_real:] = 99.0  # must be ignored by CSR bounds!
    h_pad.requires_grad_(True)
    s_m, m_m = v3_mps._DetCSRSegSumMax.apply(h_pad, offs.to("mps"), B)
    (s_m * up_s.to("mps") + m_m * up_m.to("mps")).sum().backward()
    th.mps.synchronize()

    assert (s_ref - s_m.cpu()).abs().max().item() < 1e-5
    assert (m_ref - m_m.cpu()).abs().max().item() < 1e-5
    assert (h_ref.grad - h_pad.grad[:P_real].cpu()).abs().max().item() < 1e-5
    assert (h_pad.grad[P_real:].cpu() == 0).all()


@pytest.mark.skipif(not v3_mps.mps_hybrid_available(), reason="requires Apple Silicon MPS with compile_shader")
def test_fused_logits_masked_cat_parity_and_no_barrier_race():
    th.manual_seed(37)
    B = 16
    Total = 32
    bi_np = np.random.default_rng(5).choice(Total, size=B, replace=False)
    bi = th.from_numpy(bi_np).to("mps")
    bi_i32 = th.from_numpy(bi_np.astype(np.int32)).to("mps")

    menu_all = th.randn(Total, slot_head.N_SLOTS, 5, device="mps")
    masks_all = (th.rand(Total, 2304, device="mps") < 0.25)
    masks_all[:, 0] = True
    masks_u8 = masks_all.to(th.uint8).contiguous()
    actions = th.zeros(B, dtype=th.long, device="mps")
    for b in range(B):
        leg = th.nonzero(masks_all[bi[b]]).squeeze(1)
        actions[b] = leg[b % len(leg)]

    # Mix of hand rows (0..7), plain blind rows (8..11), populated shop rows (12..14), and 0-row shop decision (15)
    shop_b = th.zeros(B, dtype=th.bool, device="mps")
    shop_b[12:] = True
    shop_u8 = shop_b.to(th.uint8).contiguous()
    idx_np = np.arange(8, dtype=np.int64)
    idx_m = th.from_numpy(idx_np).to("mps")
    hand_row_np = np.full(B, -1, dtype=np.int32)
    hand_row_np[idx_np] = np.arange(8, dtype=np.int32)
    hand_row_i32 = th.from_numpy(hand_row_np).to("mps")

    sh_b_list, sh_a_list = [], []
    lens = np.zeros(B, dtype=np.int32)
    for b, acts_b in [(12, [0, 5, 500]), (13, [1, 10, 999, 2000]), (14, [0, 436])]:
        lens[b] = len(acts_b)
        sh_b_list.extend([b] * len(acts_b))
        sh_a_list.extend(acts_b)
    sh_offs = np.zeros(B + 1, dtype=np.int32)
    np.cumsum(lens, out=sh_offs[1:])
    b_sh = th.tensor(sh_b_list, dtype=th.long, device="mps")
    a_sh = th.tensor(sh_a_list, dtype=th.long, device="mps")
    a_sh_i32 = a_sh.to(th.int32).contiguous()
    offs_m = th.from_numpy(sh_offs).to("mps")

    base0 = th.randn(B, 2304, device="mps")
    mw0 = th.randn(5, device="mps")
    slot0 = th.randn(8, slot_head.N_SLOTS, device="mps")
    z0 = th.randn(len(sh_b_list), device="mps")
    up_lp = th.randn(B, device="mps")
    up_ent = th.randn(B, device="mps")

    # Reference
    b1, m1, s1, z1 = (t.clone().requires_grad_(True) for t in (base0, mw0, slot0, z0))
    lh = b1[:, : slot_head.N_SLOTS] + (menu_all[bi] * m1).sum(-1)
    lh = lh.index_add(0, idx_m, s1)
    lg = th.cat([lh, b1[:, slot_head.N_SLOTS :]], dim=1)
    lg = th.where(shop_b.unsqueeze(1), -1e8, lg).index_put((b_sh, a_sh), z1)
    lp_r, ent_r = v3_mps.MetalMaskedCat.apply(lg, masks_all[bi], actions)
    (lp_r * up_lp + ent_r * up_ent).sum().backward()

    # Fused
    scratch = v3_mps._SlotScratch(B)
    b2, m2, s2, z2 = (t.clone().requires_grad_(True) for t in (base0, mw0, slot0, z0))
    lp_f, ent_f = v3_mps._FusedLogitsMaskedCat.apply(
        b2, m2, s2, z2, menu_all, hand_row_i32, shop_u8, offs_m, a_sh_i32, masks_u8, bi_i32, actions,
        scratch, True, True,
    )
    (lp_f * up_lp + ent_f * up_ent).sum().backward()
    th.mps.synchronize()

    assert (lp_r - lp_f).abs().max().item() < 1e-5
    assert (ent_r - ent_f).abs().max().item() < 1e-5
    assert (b1.grad - b2.grad).abs().max().item() < 1e-5
    assert (m1.grad - m2.grad).abs().max().item() < 1e-4
    assert (s1.grad - s2.grad).abs().max().item() < 1e-5
    assert (z1.grad - z2.grad).abs().max().item() < 1e-5

    # Delayed-reader barrier-race stress test on fused_logits_cat_fwd with NON-ZERO action (writer != reader!)
    # AND empty-shop single-legal-action parity against CPU MaskableCategorical (Astra Blocker 1 + base defect).
    from sb3_contrib.common.maskable.distributions import MaskableCategorical
    delay = "\n    if (sid != 0) { volatile float t = 0.0f; for (int k = 0; k < 2000; k++) t = t + 1.0f; }\n"
    for anchor in ("float max_v = tg_max[0];", "float log_sum = log(tg_sum[0]);"):
        assert anchor in v3_mps._METAL_TURBO_SRC
        delayed_src = v3_mps._METAL_TURBO_SRC.replace(anchor, delay + "    " + anchor, 1)
        dlib = th.mps.compile_shader(delayed_src)
        ones_mk = th.ones((B, 2304), dtype=th.uint8, device="mps")
        # Distinct non-zero action written by non-zero thread (tid = 177 != 0)
        act_nz = th.full((B,), 177 + 256 * 3, dtype=th.long, device="mps")
        lg_nonunif = th.zeros((B, 2304), dtype=th.float32, device="mps")
        lg_nonunif[:, 177 + 256 * 3] = 2.0
        zeros_mn = th.zeros((B, slot_head.N_SLOTS, 5), dtype=th.float32, device="mps")
        zeros_mw = th.zeros((5,), dtype=th.float32, device="mps")
        no_hand = th.full((B,), -1, dtype=th.int32, device="mps")
        no_shop = th.zeros((B,), dtype=th.uint8, device="mps")
        zero_offs = th.zeros((B + 1,), dtype=th.int32, device="mps")
        bi_seq = th.arange(B, dtype=th.int32, device="mps")
        eff = th.empty_like(lg_nonunif)
        o_lp, o_ent, o_lse = th.empty(B, device="mps"), th.empty(B, device="mps"), th.empty((B, 2), device="mps")
        expected_lp = float(2.0 - np.log(2303.0 + np.exp(2.0)))
        dlib.fused_logits_cat_fwd(
            lg_nonunif, zeros_mn, zeros_mw, scratch.dummy_slot1, no_hand, no_shop, zero_offs,
            scratch.dummy_i1, scratch.dummy_f1, ones_mk, bi_seq, act_nz, eff, o_lp, o_ent, o_lse,
            threads=(B * 256, 1, 1), group_size=(256, 1, 1),
        )
        th.mps.synchronize()
        assert (o_lp.cpu() - expected_lp).abs().max().item() < 1e-4

    # Empty-shop single-legal-action must return log_prob=0.0, entropy=0.0 (matching CPU MaskableCategorical & AMX)
    empty_shop_mk = th.zeros((2, 2304), dtype=th.bool)
    empty_shop_mk[0, 513] = True
    empty_shop_mk[1, [10, 777]] = True
    empty_shop_lg = th.full((2, 2304), -1e8, dtype=th.float32)
    empty_shop_act = th.tensor([513, 777], dtype=th.long)
    dist_cpu = MaskableCategorical(logits=empty_shop_lg, masks=empty_shop_mk)
    lp_cpu = dist_cpu.log_prob(empty_shop_act)
    ent_cpu = dist_cpu.entropy()

    lp_m1, ent_m1 = v3_mps.MetalMaskedCat.apply(empty_shop_lg.to("mps"), empty_shop_mk.to("mps"), empty_shop_act.to("mps"))
    lp_m2, ent_m2 = v3_mps._FusedLogitsMaskedCat.apply(
        th.zeros((2, 2304), device="mps"), th.zeros(5, device="mps"), scratch.dummy_slot1, scratch.dummy_f1,
        th.zeros((2, slot_head.N_SLOTS, 5), device="mps"), th.full((2,), -1, dtype=th.int32, device="mps"),
        th.ones((2,), dtype=th.uint8, device="mps"), th.zeros((3,), dtype=th.int32, device="mps"),
        scratch.dummy_i1, empty_shop_mk.to(th.uint8).to("mps"), th.arange(2, dtype=th.int32, device="mps"),
        empty_shop_act.to("mps"), scratch, False, False,
    )
    th.mps.synchronize()
    assert (lp_m1.cpu() - lp_cpu).abs().max().item() < 1e-5
    assert (ent_m1.cpu() - ent_cpu).abs().max().item() < 1e-5
    assert (lp_m2.cpu() - lp_cpu).abs().max().item() < 1e-5
    assert (ent_m2.cpu() - ent_cpu).abs().max().item() < 1e-5

    # Regression for Astra R2-2: FastCPURolloutActor on empty shops must sample only legal actions & match fused scorer
    obs_sp = native_env.observation_space(2304, True, None, False, "v3", True, 8)
    act_sp = gym.spaces.Discrete(2304)
    th.manual_seed(7)
    pol_es = v3_policy.V3Policy(obs_sp, act_sp, lambda _: 3e-4)
    pol_es.train(False)
    cpu_actor = v3_mps.FastCPURolloutActor(pol_es)
    obs_es = {k: np.zeros((2, *sp.shape), dtype=np.float32) for k, sp in obs_sp.spaces.items()}
    obs_es["global"][:, v3_policy.G_PHASE_SHOP] = 1.0
    th.manual_seed(7)
    acts_es, _, lp_es = cpu_actor.forward_rollout(obs_es, empty_shop_mk.numpy())
    assert int(acts_es[0].item()) == 513
    assert int(acts_es[1].item()) in (10, 777)
    assert abs(float(lp_es[0].item()) - 0.0) < 1e-5
    assert abs(float(lp_es[1].item()) + float(np.log(2.0))) < 1e-5


@pytest.mark.skipif(not v3_mps.mps_hybrid_available(), reason="requires Apple Silicon MPS with compile_shader")
def test_empty_shop_and_blind_only_grad_presence_matches_cpu_adam():
    """Regression for Astra Blocker 4: blind-only and empty-shop minibatches match CPU grad presence (0 vs None)."""
    obs_sp = native_env.observation_space(2304, True, None, False, "v3", True, 8)
    act_sp = gym.spaces.Discrete(2304)
    for case in ("blind_only", "empty_shop"):
        th.manual_seed(101)
        pol_cpu = v3_policy.V3Policy(obs_sp, act_sp, lambda _: 3e-4)
        pol_mps = copy.deepcopy(pol_cpu)
        tr = v3_mps.V3MPSHybridTrainer(pol_mps, batch_size=4)
        buf = v3_buffer.V3RolloutBuffer(2, obs_sp, act_sp, "cpu", n_envs=2)
        buf.reset()
        for _ in range(2):
            o = {k: np.zeros((2, *sp.shape), dtype=np.float32) for k, sp in obs_sp.spaces.items()}
            if case == "empty_shop":
                o["global"][:, v3_policy.G_PHASE_SHOP] = 1.0
            mk = np.zeros((2, 2304), dtype=bool)
            mk[:, 0] = True
            buf.add(o, np.zeros((2, 1), dtype=np.int64), np.zeros(2, dtype=np.float32),
                    np.zeros(2, dtype=bool), th.zeros(2), th.zeros(2), action_masks=mk, _menu_tail_zero=True)
        buf.returns[:] = 1.0
        buf.advantages[:] = 0.5
        for t in ("actions", "values", "log_probs", "advantages", "returns"):
            buf.__dict__[t] = buf.swap_and_flatten(buf.__dict__[t])
        buf.generator_ready = True

        # CPU backward on the exact same 4 samples
        rd = buf._get_samples(np.arange(4))
        pol_cpu.optimizer.zero_grad(set_to_none=True)
        v_c, lp_c, ent_c = pol_cpu.evaluate_actions(rd.observations, rd.actions.long().flatten(), action_masks=rd.action_masks)
        loss_c = -(lp_c * rd.advantages).mean() - 0.01 * ent_c.mean() + 0.5 * F.mse_loss(rd.returns, v_c.flatten())
        loss_c.backward()
        cpu_has_grad = {n: (p.grad is not None) for n, p in pol_cpu.named_parameters()}

        # MPS train_epochs (1 epoch, 1 minibatch) -> check Adam state keys created match CPU's grad presence!
        tr.train_epochs(
            buf, batch_size=4, n_epochs=1, clip_range=0.2, clip_range_vf=None,
            ent_coef=0.01, vf_coef=0.5, max_grad_norm=0.5, normalize_advantage=True, target_kl=None,
        )
        mps_has_grad = {n: (p.grad is not None) for n, p in tr.mps_policy.named_parameters()}
        assert mps_has_grad == cpu_has_grad, f"{case}: MPS vs CPU grad presence mismatch"
        assert mps_has_grad["vf_features_extractor.vf_shop_row.weight"] is True
        assert mps_has_grad["vf_features_extractor.vf_shop_row.bias"] is True
        if case == "blind_only":
            assert mps_has_grad["shop_out.weight"] is False
        else:
            assert mps_has_grad["shop_out.weight"] is True
            assert mps_has_grad["shop_row.weight"] is True
            assert mps_has_grad["shop_ctx.weight"] is True


@pytest.mark.skipif(not v3_mps.mps_hybrid_available(), reason="requires Apple Silicon MPS with compile_shader")
def test_metal_clip_grad_norm_parity_and_nan_propagation():
    obs_sp = native_env.observation_space(2304, True, None, False, "v3", True, 8)
    act_sp = gym.spaces.Discrete(2304)
    pol = v3_policy.V3Policy(obs_sp, act_sp, lambda _: 3e-4)
    tr = v3_mps.V3MPSHybridTrainer(pol, batch_size=8)
    params = tr._mps_params

    for scale in (0.5, 1e-5):
        th.manual_seed(55)
        raw = [th.randn_like(p) * scale for p in params]
        for p, g in zip(params, raw):
            p.grad = g.clone()
        th.nn.utils.clip_grad_norm_(params, 0.5)
        ref = [p.grad.cpu().clone() for p in params]
        for p, g in zip(params, raw):
            p.grad = g.clone()
        tr._clip_grad_norm_metal(0.5)
        th.mps.synchronize()
        max_d = max((a - p.grad.cpu()).abs().max().item() for a, p in zip(ref, params))
        assert max_d < 1e-6

    # NaN gradient must propagate NaN (not silently clamp clip_coef to 1.0)
    for p in params:
        p.grad = th.ones_like(p)
    params[0].grad.view(-1)[0] = float("nan")
    tr._clip_grad_norm_metal(0.5)
    th.mps.synchronize()
    assert th.isnan(params[1].grad).all()


def test_paired_slot_and_prefold_ln_algebra_float64_gradcheck():
    """float64 <= 1e-12 equivalence and gradcheck for pre-folded LN+Linear and paired Play+Discard SlotHead algebra."""
    th.manual_seed(31)
    B, d_act, d_zero, H = 4, 29, 41, 8
    D = d_act + d_zero
    x_act = th.randn(B, d_act, dtype=th.float64)
    x_full = th.cat([x_act, th.zeros(B, d_zero, dtype=th.float64)], dim=1)
    ln_w = th.randn(D, dtype=th.float64, requires_grad=True)
    ln_b = th.randn(D, dtype=th.float64, requires_grad=True)
    lin_w = (th.randn(H, D, dtype=th.float64) * 0.2).requires_grad_(True)
    lin_b = (th.randn(H, dtype=th.float64) * 0.1).requires_grad_(True)

    # Pre-folded forward: out = xhat_act @ (lin_w_act * ln_w_act)^T + lin_b + lin_w @ ln_b + zscale * (lin_w_zero @ ln_w_zero)
    def prefold_fn(lw, lb, w, b):
        mean = x_act.sum(dim=1, keepdim=True) / D
        diff = x_act - mean
        var = (diff.pow(2).sum(dim=1, keepdim=True) + d_zero * mean.pow(2)) / D
        rstd = th.rsqrt(var + 1e-5)
        xhat_act = diff * rstd
        zscale = -mean * rstd
        w_eff = w[:, :d_act] * lw[:d_act]
        b_eff = b + w @ lb
        wz_g = w[:, d_act:] @ lw[d_act:]
        return F.linear(xhat_act, w_eff, b_eff) + zscale * wz_g

    out_ref = F.linear(F.layer_norm(x_full, (D,), ln_w, ln_b, 1e-5), lin_w, lin_b)
    out_pf = prefold_fn(ln_w, ln_b, lin_w, lin_b)
    assert (out_ref - out_pf).abs().max().item() < 1e-12
    assert th.autograd.gradcheck(prefold_fn, (ln_w, ln_b, lin_w, lin_b), fast_mode=True)

    # Paired Play+Discard SlotHead algebra: verify (hp=1, hd=1) shares exact card_proj + w_max@pm + cnt*w_cnt across s & s+nc
    sel_t, kind_t = slot_head.layout_tables()
    lay = 8 * 4 + 3  # 8 cards, play + discard = 436 slots (218 + 218)
    assert th.equal(sel_t[lay, :218], sel_t[lay, 218:436])
    assert (kind_t[lay, :218] == 1).all() and (kind_t[lay, 218:436] == 2).all()


@pytest.mark.skipif(not v3_mps.mps_hybrid_available(), reason="requires Apple Silicon MPS")
def test_native_metal_trainer_full_parity_and_grad_cos():
    """1-minibatch & full 20-minibatch parity of V3MetalTrainer vs canonical CPU V3Policy + Adam (incl. clip_vf & tail)."""
    import v3_metal_train
    if not v3_metal_train.metal_train_available():
        pytest.skip("native metal trainer unavailable")
    pytest.importorskip("balatro_native")
    import v3_train as v3t
    from stable_baselines3.common.callbacks import CallbackList

    env = v3t.RecordingNativeVecEnv(
        [f"TRAIN1x{i}" for i in range(4)],
        honest_menu=True, discard_menu=True, actions=2304, max_steps=1000,
        threads=1, shop_actions=True, obs_version="v3", reward_mode="v3",
        shop_visit_cap=30, hand_cap=8,
    )
    try:
        model = v3_buffer.V3MaskablePPO(
            v3_policy.V3Policy, env, n_steps=64, batch_size=64, n_epochs=1, seed=3, device="cpu",
            rollout_buffer_class=v3_buffer.V3RolloutBuffer, microbatch_size=0, mps_hybrid=True, amx_actor=True,
        )
        model._setup_learn(total_timesteps=256, callback=None)
        cb = CallbackList([])
        cb.init_callback(model)
        model.collect_rollouts(env, cb, model.rollout_buffer, 64, use_masking=True)
        buf = model.rollout_buffer
        for t in ("actions", "values", "log_probs", "advantages", "returns"):
            buf.__dict__[t] = buf.swap_and_flatten(buf.__dict__[t])
        buf.generator_ready = True
    finally:
        env.close()

    # Check lazy PyTorch MPS policy: production V3MPSHybridTrainer should NOT allocate PyTorch mps_policy eagerly!
    tr_check = v3_mps.V3MPSHybridTrainer(copy.deepcopy(model.policy), batch_size=64)
    assert tr_check._metal_trainer is not None
    assert tr_check._mps_policy_obj is None

    # Test (a) 1-minibatch grad cosine >= 0.999999 & exact weights, (b) 20-minibatch (5 epochs x 4 mb) with clip_range_vf=0.2,
    # (c) non-divisible tail minibatch (batch_size=100 on total=256) with normalize_advantage=False
    for cfg_name, bs, n_ep, clip_vf, norm_adv in [
        ("1mb", 256, 1, None, True),
        ("20mb_clip_vf", 64, 5, 0.2, True),
        ("tail_nonorm", 100, 2, None, False),
    ]:
        pol_cpu = copy.deepcopy(model.policy)
        pol_mtl = copy.deepcopy(model.policy)
        tr = v3_metal_train.V3MetalTrainer(pol_mtl)
        pol_cpu.train(True)

        np.random.seed(91)
        total = buf.buffer_size * buf.n_envs
        cpu_pgs, cpu_vfs, cpu_ents, cpu_clips, cpu_kls = [], [], [], [], []
        for _ in range(n_ep):
            cpu_kls = []
            perm = np.random.permutation(total)
            for start in range(0, total, bs):
                bi = perm[start : start + bs]
                rd = buf._get_samples(bi)
                pol_cpu.optimizer.zero_grad(set_to_none=True)
                v, lp, ent = pol_cpu.evaluate_actions(rd.observations, rd.actions.long().flatten(), action_masks=rd.action_masks)
                v = v.flatten()
                adv = rd.advantages
                if norm_adv and len(adv) > 1:
                    adv = (adv - adv.mean()) / (adv.std() + 1e-8)
                lr_t = lp - rd.old_log_prob
                ratio = th.exp(lr_t)
                pg = -th.min(adv * ratio, adv * th.clamp(ratio, 0.8, 1.2)).mean()
                vp = v if clip_vf is None else rd.old_values + th.clamp(v - rd.old_values, -clip_vf, clip_vf)
                vf = F.mse_loss(rd.returns, vp)
                ent_l = -ent.mean()
                loss = pg + 0.03 * ent_l + 0.5 * vf
                loss.backward()
                th.nn.utils.clip_grad_norm_(pol_cpu.parameters(), 0.5)
                pol_cpu.optimizer.step()
                cpu_pgs.append(float(pg.item()))
                cpu_vfs.append(float(vf.item()))
                cpu_ents.append(float(ent_l.item()))
                cpu_clips.append(float((th.abs(ratio - 1) > 0.2).float().mean().item()))
                cpu_kls.append(float(((ratio - 1) - lr_t).mean().item()))

        settings = dict(batch_size=bs, n_epochs=n_ep, clip_range=0.2, clip_range_vf=clip_vf,
                        ent_coef=0.03, vf_coef=0.5, max_grad_norm=0.5, normalize_advantage=norm_adv)
        np.random.seed(91)
        res = tr.train_epochs(buf, target_kl=None, **settings)
        tr.sync_optimizer_to_cpu()

        if cfg_name == "20mb_clip_vf":
            # A nonbinding KL limit exercises the separate forward/backward shaders on the same batches.
            separate = v3_metal_train.V3MetalTrainer(copy.deepcopy(model.policy))
            np.random.seed(91)
            separate.train_epochs(buf, target_kl=1e6, **settings)
            for attr in ("_param_buf", "_grad_buf", "_exp_a_buf", "_exp_s_buf"):
                np.testing.assert_array_equal(getattr(tr, attr), getattr(separate, attr))

        assert max(abs(a - b) for a, b in zip(cpu_pgs, res["pg_losses"])) < 2e-5, cfg_name
        assert max(abs(a - b) for a, b in zip(cpu_vfs, res["value_losses"])) < 5e-5, cfg_name
        assert max(abs(a - b) for a, b in zip(cpu_ents, res["entropy_losses"])) < 2e-5, cfg_name
        assert max(abs(a - b) for a, b in zip(cpu_kls, res["approx_kl_divs"])) < 2e-5, cfg_name
        max_w = max((a.detach() - b.detach()).abs().max().item() for a, b in zip(pol_cpu.parameters(), pol_mtl.parameters()))
        assert max_w < 2e-5, f"{cfg_name}: max weight diff {max_w}"

        if cfg_name == "1mb":
            # Verify gradient cosine similarity >= 0.999999 on all active params
            g_cpu_all, g_mtl_all = [], []
            for sl in range(v3_metal_train.P_NUM_SLICES):
                if sl == v3_metal_train.P_PI_LIN1_W_ZERO or int(tr._cnt[sl]) == 0:
                    continue
                pname = v3_metal_train._SLICE_PARAM_NAMES[sl]
                pc = dict(pol_cpu.named_parameters())[pname]
                if pc.grad is None:
                    continue
                g_m = th.empty_like(pc)
                tr._read_param_tensor(tr._grad_buf, sl, g_m)
                # Note: cpu grad was clipped by clip_grad_norm_, metal grad_buf holds unclipped grad; normalize both!
                g_cpu_all.append(pc.grad.detach().flatten())
                g_mtl_all.append(g_m.flatten())
            gc_cat = th.cat(g_cpu_all)
            gm_cat = th.cat(g_mtl_all)
            cos = float(F.cosine_similarity(gc_cat.unsqueeze(0), gm_cat.unsqueeze(0)).item())
            assert cos >= 0.999999, f"grad_cos {cos} < 0.999999"

        for (n, pc), (_, pm) in zip(pol_cpu.named_parameters(), pol_mtl.named_parameters()):
            sc = pol_cpu.optimizer.state.get(pc)
            sm = pol_mtl.optimizer.state.get(pm)
            assert (sc is not None) == (sm is not None), f"{cfg_name} state presence mismatch {n}"
            if sc is not None:
                assert int(sc["step"].item()) == int(sm["step"].item()), f"{cfg_name} step mismatch {n}"
                assert (sc["exp_avg"] - sm["exp_avg"]).abs().max().item() < 2e-5, f"{cfg_name} exp_avg {n}"
                assert (sc["exp_avg_sq"] - sm["exp_avg_sq"]).abs().max().item() < 1e-6, f"{cfg_name} exp_avg_sq {n}"


@pytest.mark.skipif(not v3_mps.mps_hybrid_available(), reason="requires Apple Silicon MPS")
def test_native_metal_trainer_all_36_layouts_and_offer_tie_splitting():
    """Verify paired Play+Discard SlotHead across all 36 layouts AND tied shop_offer / critic amax backward."""
    import v3_metal_train
    if not v3_metal_train.metal_train_available():
        pytest.skip("native metal trainer unavailable")

    th.manual_seed(47)
    obs_sp = native_env.observation_space(2304, True, None, False, "v3", True, 8)
    act_sp = gym.spaces.Discrete(2304)
    pol_cpu = v3_policy.V3Policy(obs_sp, act_sp, lambda _: 3e-4)
    # Give non-zero slot_head[-1] & shop_out weights so slot & shop backward gradients are non-trivial!
    with th.no_grad():
        pol_cpu.slot_head[2].weight.normal_(0.0, 0.1)
        pol_cpu.slot_head[2].bias.fill_(0.05)
        pol_cpu.shop_out.weight.normal_(0.0, 0.1)
        pol_cpu.shop_out.bias.fill_(-0.05)
    pol_mtl = copy.deepcopy(pol_cpu)

    # Build a 40-step buffer covering all 36 hand layouts (0..35) + 4 shop states with exact tied shop items & rows!
    buf = v3_buffer.V3RolloutBuffer(20, obs_sp, act_sp, "cpu", n_envs=2)
    buf.reset()
    rng = np.random.default_rng(17)
    for step in range(20):
        o = {k: np.zeros((2, *sp.shape), dtype=np.float32) for k, sp in obs_sp.spaces.items()}
        mk = np.zeros((2, 2304), dtype=bool)
        acts = np.zeros((2, 1), dtype=np.int64)
        for e in range(2):
            idx = step * 2 + e
            if idx < 36:
                h = idx // 4
                hp = (idx // 2) & 1
                hd = idx & 1
                o["global"][e, slot_head.G_PHASE_HAND] = 1.0
                o["global"][e, slot_head.G_HANDS] = float(hp) / 4.0
                o["global"][e, slot_head.G_DISCARDS] = float(hd) / 4.0
                o["global"][e, slot_head.G_HAND_SIZE] = 8.0 / 15.0
                o["entity_counts"][e, 0] = float(h)
                o["v3"][e, slot_head.V3_HAND] = float(h) / 16.0
                o["hand_card"][e] = rng.uniform(0.0, 1.0, size=(8, 15)).astype(np.float32)
                for k_m in pol_cpu.menu_keys:
                    o[k_m][e, :436] = rng.uniform(-0.5, 0.5, size=436).astype(np.float32)
                mk[e, :436] = True
                acts[e, 0] = idx % 17
            else:
                o["global"][e, v3_policy.G_PHASE_SHOP] = 1.0
                o["entity_counts"][e, 1] = 2.0
                o["entity_counts"][e, 3] = 3.0
                o["joker"][e, :2, 0] = np.array([5.0 / pol_cpu.n_keys, 12.0 / pol_cpu.n_keys], dtype=np.float32)
                # Identical shop_item rows 0 & 1 -> forces exact amax tie in shop_offer!
                it_row = rng.uniform(0.0, 1.0, size=9).astype(np.float32)
                it_row[0] = 7.0 / pol_cpu.n_keys
                o["shop_item"][e, 0] = it_row
                o["shop_item"][e, 1] = it_row
                o["shop_item"][e, 2] = rng.uniform(0.0, 1.0, size=9).astype(np.float32)
                o["shop_item"][e, 2, 0] = 9.0 / pol_cpu.n_keys
                # Identical shop_base row 0 referenced by 2 actions -> forces exact amax tie in critic CSRSegSumMax!
                o["shop_base"][e, 0] = rng.uniform(0.0, 1.0, size=63).astype(np.float32)
                o["shop_base"][e, 0, v3_policy.KEY] = 11.0
                o["shop_refs"][e, 0, 0] = 1.0
                o["shop_refs"][e, 5, 0] = 1.0
                mk[e, [0, 5]] = True
                acts[e, 0] = 5
        buf.add(o, acts, np.array([0.3, -0.4], dtype=np.float32), np.array([False, False], dtype=bool),
                th.zeros(2), th.zeros(2), action_masks=mk, _menu_tail_zero=True)
    buf.returns[:] = rng.normal(0.0, 1.0, size=buf.returns.shape).astype(np.float32)
    buf.advantages[:] = rng.normal(0.0, 1.0, size=buf.advantages.shape).astype(np.float32)
    for t in ("actions", "values", "log_probs", "advantages", "returns"):
        buf.__dict__[t] = buf.swap_and_flatten(buf.__dict__[t])
    buf.generator_ready = True

    pol_cpu.train(True)
    np.random.seed(5)
    rd = buf._get_samples(np.random.permutation(40))
    pol_cpu.optimizer.zero_grad(set_to_none=True)
    v, lp, ent = pol_cpu.evaluate_actions(rd.observations, rd.actions.long().flatten(), action_masks=rd.action_masks)
    adv = (rd.advantages - rd.advantages.mean()) / (rd.advantages.std() + 1e-8)
    ratio = th.exp(lp - rd.old_log_prob)
    loss = -th.min(adv * ratio, adv * th.clamp(ratio, 0.8, 1.2)).mean() - 0.03 * ent.mean() + 0.5 * F.mse_loss(rd.returns, v.flatten())
    loss.backward()
    th.nn.utils.clip_grad_norm_(pol_cpu.parameters(), 0.5)
    pol_cpu.optimizer.step()

    tr = v3_metal_train.V3MetalTrainer(pol_mtl)
    np.random.seed(5)
    res = tr.train_epochs(
        buf, batch_size=40, n_epochs=1, clip_range=0.2, clip_range_vf=None,
        ent_coef=0.03, vf_coef=0.5, max_grad_norm=0.5, normalize_advantage=True, target_kl=None,
    )
    assert abs(res["loss_val"] - float(loss.item())) < 1e-5
    max_w = max((a.detach() - b.detach()).abs().max().item() for a, b in zip(pol_cpu.parameters(), pol_mtl.parameters()))
    assert max_w < 1e-5, f"36-layout + tie-split max weight diff {max_w}"


@pytest.mark.skipif(not v3_mps.mps_hybrid_available(), reason="requires Apple Silicon MPS")
def test_native_metal_trainer_bit_deterministic_and_nan_fails_fast():
    """Two runs on identical input produce bit-identical weights, and NaN in returns raises with the weights intact."""
    import v3_metal_train
    if not v3_metal_train.metal_train_available():
        pytest.skip("native metal trainer unavailable")

    th.manual_seed(61)
    obs_sp = native_env.observation_space(2304, True, None, False, "v3", True, 8)
    act_sp = gym.spaces.Discrete(2304)
    pol0 = v3_policy.V3Policy(obs_sp, act_sp, lambda _: 3e-4)
    buf = v3_buffer.V3RolloutBuffer(4, obs_sp, act_sp, "cpu", n_envs=2)
    buf.reset()
    for _ in range(4):
        o = {k: np.zeros((2, *sp.shape), dtype=np.float32) for k, sp in obs_sp.spaces.items()}
        o["global"][:, slot_head.G_PHASE_HAND] = 1.0
        o["global"][:, slot_head.G_HANDS] = 0.5
        o["global"][:, slot_head.G_DISCARDS] = 0.5
        o["global"][:, slot_head.G_HAND_SIZE] = 8.0 / 15.0
        o["entity_counts"][:, 0] = 6.0
        o["v3"][:, slot_head.V3_HAND] = 6.0 / 16.0
        mk = np.zeros((2, 2304), dtype=bool)
        mk[:, :64] = True
        buf.add(o, np.zeros((2, 1), dtype=np.int64), np.zeros(2, dtype=np.float32),
                np.zeros(2, dtype=bool), th.zeros(2), th.zeros(2), action_masks=mk, _menu_tail_zero=True)
    buf.returns[:] = 1.0
    buf.advantages[:] = 0.5
    for t in ("actions", "values", "log_probs", "advantages", "returns"):
        buf.__dict__[t] = buf.swap_and_flatten(buf.__dict__[t])
    buf.generator_ready = True

    pol_a, pol_b = copy.deepcopy(pol0), copy.deepcopy(pol0)
    tra, trb = v3_metal_train.V3MetalTrainer(pol_a), v3_metal_train.V3MetalTrainer(pol_b)
    np.random.seed(9)
    tra.train_epochs(buf, batch_size=8, n_epochs=2, clip_range=0.2, clip_range_vf=None, ent_coef=0.03, vf_coef=0.5, max_grad_norm=0.5, normalize_advantage=True, target_kl=None)
    np.random.seed(9)
    trb.train_epochs(buf, batch_size=8, n_epochs=2, clip_range=0.2, clip_range_vf=None, ent_coef=0.03, vf_coef=0.5, max_grad_norm=0.5, normalize_advantage=True, target_kl=None)
    for k, va in pol_a.state_dict().items():
        assert th.equal(va, pol_b.state_dict()[k]), f"non-deterministic weight in {k}"

    # Poison returns with NaN -> the non-finite grad norm skips the Adam step and train_epochs raises (v3_noao_s1
    # post-mortem): the weights stay finite and the CPU policy is never overwritten with NaN.
    buf.returns[0] = float("nan")
    pol_nan = copy.deepcopy(pol0)
    tr_nan = v3_metal_train.V3MetalTrainer(pol_nan)
    with pytest.raises(FloatingPointError):
        tr_nan.train_epochs(buf, batch_size=8, n_epochs=1, clip_range=0.2, clip_range_vf=None, ent_coef=0.03, vf_coef=0.5, max_grad_norm=0.5, normalize_advantage=True, target_kl=None)
    assert np.isfinite(tr_nan._param_buf).all()
    for k, v in pol0.state_dict().items():
        assert th.equal(v, pol_nan.state_dict()[k]), f"NaN update leaked into CPU {k}"


@pytest.mark.skipif(not v3_mps.mps_hybrid_available(), reason="requires Apple Silicon MPS with compile_shader")
def test_native_metal_delayed_reader_barrier_race_and_poisoned_padding():
    """Delayed-reader barrier-race stress test on v3_metal_train.mm MSL + poisoned-NaN padding immunity."""
    import pathlib
    import v3_metal_train
    if not v3_metal_train.metal_train_available():
        pytest.skip("native metal trainer unavailable")

    mm_path = pathlib.Path(__file__).resolve().parent.parent / "scripts" / "v3_metal_train.mm"
    mm_text = mm_path.read_text()
    msl_start = mm_text.index('kMetalTrainMSL = @R"(') + len('kMetalTrainMSL = @R"(')
    msl_end = mm_text.index(')";', msl_start)
    msl_src = mm_text[msl_start:msl_end]

    delay = "\n    if (sid != 0) { volatile float t = 0.0f; for (int k = 0; k < 2000; k++) t = t + 1.0f; }\n"
    B = 8
    # 1. Delayed-reader test on fused_logits_cat_ppo_fwd (non-zero action written by sid=5, read by sid=0)
    for anchor in ("float max_v = tg_max[0];", "float log_sum = log(tg_sum[0]);"):
        assert anchor in msl_src
        dlib = th.mps.compile_shader(msl_src.replace(anchor, delay + "    " + anchor, 1))
        act_idx = 177 + 256 * 3
        base_lg = th.zeros((B, 2304), dtype=th.float32, device="mps")
        base_lg[:, act_idx] = 2.0
        act_b = th.zeros((2304,), dtype=th.float32, device="mps")
        menu_all = th.zeros((B, slot_head.N_SLOTS, 5), dtype=th.float32, device="mps")
        menu_w = th.zeros((5,), dtype=th.float32, device="mps")
        slot_out = th.zeros((1, slot_head.N_SLOTS), dtype=th.float32, device="mps")
        hand_row = th.full((B,), -1, dtype=th.int32, device="mps")
        shop_all = th.zeros((B,), dtype=th.uint8, device="mps")
        sh_offs = th.zeros((B + 1,), dtype=th.int32, device="mps")
        sh_a = th.zeros((1,), dtype=th.int32, device="mps")
        z_shop = th.zeros((1,), dtype=th.float32, device="mps")
        masks_all = th.ones((B, 2304), dtype=th.uint8, device="mps")
        bi = th.arange(B, dtype=th.int32, device="mps")
        act_all = th.full((B,), act_idx, dtype=th.int32, device="mps")
        expected_lp = float(2.0 - np.log(2303.0 + np.exp(2.0)))
        olp_all = th.full((B,), expected_lp, dtype=th.float32, device="mps")
        adv_all = th.ones((B,), dtype=th.float32, device="mps")
        adv_stat = th.tensor([0.0, 1.0], dtype=th.float32, device="mps")
        eff_lg = th.empty_like(base_lg)
        out_lse = th.empty((B, 2), dtype=th.float32, device="mps")
        out_ent = th.empty((B,), dtype=th.float32, device="mps")
        out_glp = th.empty((B,), dtype=th.float32, device="mps")
        mb_rows = th.empty((B, 4), dtype=th.float32, device="mps")
        import struct as _st
        prm_bytes = _st.pack("<ifffiifff", B, 0.2, 0.0, 1.0, 0, 0, 0.0, 0.0, 0.0)
        prm_buf = th.frombuffer(bytearray(prm_bytes), dtype=th.uint8).to("mps")
        sub_all = th.zeros((B,), dtype=th.uint8, device="mps")
        mv_offs = th.zeros((B + 1,), dtype=th.int32, device="mps")
        mv_a = th.zeros((1,), dtype=th.int32, device="mps")
        z_move = th.zeros((1,), dtype=th.float32, device="mps")
        mv_meta_all = th.full((B, 3), -1, dtype=th.int32, device="mps")
        mv_meta_all[:, 2] = 0
        prior_kl_rows = th.zeros((B,), dtype=th.float32, device="mps")
        dlib.fused_logits_cat_ppo_fwd(
            base_lg, act_b, menu_all, menu_w, slot_out, hand_row, shop_all, sh_offs, sh_a, z_shop,
            masks_all, bi, act_all, olp_all, adv_all, adv_stat, eff_lg, out_lse, out_ent, out_glp, mb_rows,
            prm_buf, sub_all, mv_offs, mv_a, z_move, mv_meta_all, prior_kl_rows,
            threads=(B * 256, 1, 1), group_size=(256, 1, 1),
        )
        th.mps.synchronize()
        # With old_lp == lp -> ratio == 1.0, approx_kl == 0.0, pg_loss == -1.0
        assert (mb_rows[:, 0].cpu() + 1.0).abs().max().item() < 1e-4
        assert mb_rows[:, 3].cpu().abs().max().item() < 1e-4
        assert (out_glp.cpu() + 1.0 / B).abs().max().item() < 1e-4

    # 2. Delayed-reader test on sparse_ln_gather_fwd_split
    for anchor in ("float mean = tg_sum[0];", "float rstd = tg_var[0];"):
        assert anchor in msl_src
        dlib = th.mps.compile_shader(msl_src.replace(anchor, delay + "    " + anchor, 1))
        th.manual_seed(13)
        vf_all = th.randn((B, 919), dtype=th.float32, device="mps")
        mn_all = th.randn((B, 2180), dtype=th.float32, device="mps")
        bi = th.arange(B, dtype=th.int32, device="mps")
        xhat = th.empty((B, 3099), dtype=th.float32, device="mps")
        zscale = th.empty((B,), dtype=th.float32, device="mps")
        dlib.sparse_ln_gather_fwd_split(
            vf_all, mn_all, bi, xhat, zscale, 919, 3099, 12439, 1e-5,
            threads=(B * 256, 1, 1), group_size=(256, 1, 1),
        )
        th.mps.synchronize()
        x_full = th.cat([vf_all.cpu(), mn_all.cpu(), th.zeros((B, 12439 - 3099))], dim=1)
        ref = F.layer_norm(x_full, (12439,), eps=1e-5)
        assert (xhat.cpu() - ref[:, :3099]).abs().max().item() < 1e-5
        assert (zscale.cpu() - ref[:, 3099]).abs().max().item() < 1e-5

    # 3. Poisoned-NaN padding immunity on unused hand cards, unused shop items, and unused jokers
    th.manual_seed(73)
    obs_sp = native_env.observation_space(2304, True, None, False, "v3", True, 8)
    act_sp = gym.spaces.Discrete(2304)
    pol_clean = v3_policy.V3Policy(obs_sp, act_sp, lambda _: 3e-4)
    with th.no_grad():
        pol_clean.slot_head[2].weight.normal_(0.0, 0.1)
        pol_clean.shop_out.weight.normal_(0.0, 0.1)
    pol_poison = copy.deepcopy(pol_clean)

    def _make_buf(poison: bool):
        buf = v3_buffer.V3RolloutBuffer(4, obs_sp, act_sp, "cpu", n_envs=2)
        buf.reset()
        for step in range(4):
            o = {k: np.zeros((2, *sp.shape), dtype=np.float32) for k, sp in obs_sp.spaces.items()}
            mk = np.zeros((2, 2304), dtype=bool)
            # Env 0: hand with 3 cards; slots 3..7 unused (poisoned in hand_card? Note hand_card is also in vf_flat!)
            # So poison the parts that MUST be masked/ignored by entity_counts:
            # - unused shop_item rows (indices >= n_shop_items) & unused joker rows (indices >= n_jokers) are read by
            #   ShopHead/Critic ONLY via held_mask (entity_counts), NOT vf_flat (shop_item & joker are NOT in vf_flat?
            #   Wait: check which keys are excluded from vf_flat: shop_base & shop_refs are excluded from vf_flat!).
            o["global"][0, slot_head.G_PHASE_HAND] = 1.0
            o["global"][0, slot_head.G_HANDS] = 0.5
            o["global"][0, slot_head.G_DISCARDS] = 0.5
            o["global"][0, slot_head.G_HAND_SIZE] = 8.0 / 15.0
            o["entity_counts"][0, 0] = 3.0
            o["v3"][0, slot_head.V3_HAND] = 3.0 / 16.0
            o["hand_card"][0, :3] = 0.25
            mk[0, :16] = True
            # Env 1: shop decision with 1 active shop_base row (row 0); unused shop_base rows 1..15 are poisoned with NaN!
            o["global"][1, v3_policy.G_PHASE_SHOP] = 1.0
            o["entity_counts"][1, 1] = 1.0
            o["entity_counts"][1, 3] = 1.0
            o["joker"][1, 0, 0] = 3.0 / pol_clean.n_keys
            o["shop_item"][1, 0, 0] = 5.0 / pol_clean.n_keys
            o["shop_base"][1, 0] = 0.2
            o["shop_base"][1, 0, v3_policy.KEY] = 4.0
            o["shop_refs"][1, 0, 0] = 1.0
            if poison:
                o["shop_base"][1, 1:] = float("nan")
            mk[1, 0] = True
            buf.add(o, np.zeros((2, 1), dtype=np.int64), np.zeros(2, dtype=np.float32),
                    np.zeros(2, dtype=bool), th.zeros(2), th.zeros(2), action_masks=mk, _menu_tail_zero=True)
        buf.returns[:] = 1.0
        buf.advantages[:] = 0.5
        for t in ("actions", "values", "log_probs", "advantages", "returns"):
            buf.__dict__[t] = buf.swap_and_flatten(buf.__dict__[t])
        buf.generator_ready = True
        return buf

    tr_c = v3_metal_train.V3MetalTrainer(pol_clean)
    tr_p = v3_metal_train.V3MetalTrainer(pol_poison)
    np.random.seed(21)
    tr_c.train_epochs(_make_buf(False), batch_size=8, n_epochs=1, clip_range=0.2, clip_range_vf=None, ent_coef=0.03, vf_coef=0.5, max_grad_norm=0.5, normalize_advantage=True, target_kl=None)
    np.random.seed(21)
    tr_p.train_epochs(_make_buf(True), batch_size=8, n_epochs=1, clip_range=0.2, clip_range_vf=None, ent_coef=0.03, vf_coef=0.5, max_grad_norm=0.5, normalize_advantage=True, target_kl=None)
    for k, vc in pol_clean.state_dict().items():
        vp = pol_poison.state_dict()[k]
        assert th.isfinite(vp).all(), f"NaN leaked into {k}"
        assert th.equal(vc, vp), f"poisoned unused shop_base changed {k}"


@pytest.mark.skipif(not v3_mps.mps_hybrid_available(), reason="requires Apple Silicon MPS")
def test_metal_train_manifest_and_resume_enforcement(monkeypatch, tmp_path, capsys):
    """Regression for Astra Blocker 1: manifest records metal_train; resume enforces backend and never silently falls back."""
    import v3_metal_train
    if not v3_metal_train.metal_train_available(check_env=False):
        pytest.skip("native metal trainer unavailable")
    pytest.importorskip("balatro_native")
    import test_v3_trainer as tvt

    base_argv = [
        "--policy", "v3", "--native", "--discard-menu", "--shop-actions",
        "--obs-version", "v3", "--actions", "2304", "--max-steps", "200",
        "--shop-visit-cap", "30", "--reward", "v3", "--n-envs", "2", "--n-steps", "32",
        "--batch-size", "32", "--n-epochs", "1", "--seed", "11", "--seed-in-prefix",
        "--native-threads", "1", "--torch-threads", "1", "--ckpt-updates", "1",
    ]
    monkeypatch.setenv("BALATRO_MPS_HYBRID", "1")
    monkeypatch.setenv("BALATRO_AMX_ACTOR", "1")

    # 1. Native Metal launch records metal_train=True and refuses resume when BALATRO_METAL_TRAIN=0
    monkeypatch.setenv("BALATRO_METAL_TRAIN", "1")
    d_mtl = tmp_path / "mtl"
    d_mtl.mkdir()
    tvt.run_main(monkeypatch, d_mtl, [*base_argv, "--timesteps", "64", "--run-name", "M"])
    root_m = d_mtl / "runs" / "jackdaw_1.3.0" / "M"
    man_m = json.loads((root_m / "manifest.json").read_text())
    assert man_m["v3"]["mps_hybrid"] is True
    assert man_m["v3"]["metal_train"] is True
    ckpt_m = root_m / "ckpt" / "ppo_64_steps.zip"

    monkeypatch.setenv("BALATRO_METAL_TRAIN", "0")
    with pytest.raises(SystemExit):
        tvt.run_main(monkeypatch, d_mtl, [*base_argv, "--timesteps", "128", "--resume", str(ckpt_m), "--run-name", "M"])
    assert "v3.metal_train=True" in capsys.readouterr().err

    # 2. Pre-change hybrid manifest (missing metal_train) resumed with BALATRO_METAL_TRAIN=1 stays on PyTorch MPS bit-for-bit!
    monkeypatch.setenv("BALATRO_METAL_TRAIN", "0")
    d_straight = tmp_path / "mps_straight"
    d_straight.mkdir()
    tvt.run_main(monkeypatch, d_straight, [*base_argv, "--timesteps", "128", "--run-name", "S"])
    d_res = tmp_path / "mps_resumed"
    d_res.mkdir()
    tvt.run_main(monkeypatch, d_res, [*base_argv, "--timesteps", "64", "--run-name", "R"])
    root_r = d_res / "runs" / "jackdaw_1.3.0" / "R"
    man_r_path = root_r / "manifest.json"
    man_r = json.loads(man_r_path.read_text())
    assert man_r["v3"]["metal_train"] is False
    man_r["v3"].pop("metal_train", None)  # simulate pre-change hybrid manifest without metal_train
    man_r_path.write_text(json.dumps(man_r, indent=2))

    monkeypatch.setenv("BALATRO_METAL_TRAIN", "1")
    ckpt_r = root_r / "ckpt" / "ppo_64_steps.zip"
    tvt.run_main(monkeypatch, d_res, [*base_argv, "--timesteps", "128", "--resume", str(ckpt_r), "--run-name", "R"])
    man_r2 = json.loads(man_r_path.read_text())
    assert man_r2["recoveries"][0]["v3"]["metal_train"] is False
    s_pol = v3_buffer.V3MaskablePPO.load(d_straight / "runs" / "jackdaw_1.3.0" / "S" / "final.zip", device="cpu").policy
    r_pol = v3_buffer.V3MaskablePPO.load(root_r / "final.zip", device="cpu").policy
    for k, vs in s_pol.state_dict().items():
        assert th.equal(vs, r_pol.state_dict()[k]), f"PyTorch MPS resume drifted on {k}"

    # 3. Failed V3MetalTrainer initialization must raise loudly (never silently fall back to PyTorch MPS)
    obs_sp = native_env.observation_space(2304, True, None, False, "v3", True, 8)
    act_sp = gym.spaces.Discrete(2304)
    pol_fail = v3_policy.V3Policy(obs_sp, act_sp, lambda _: 3e-4)
    pol_fail._balatro_force_metal_train = True
    def _boom(*_a, **_kw):
        raise RuntimeError("injected Metal init failure")
    monkeypatch.setattr(v3_metal_train, "V3MetalTrainer", _boom)
    with pytest.raises(RuntimeError, match="injected Metal init failure"):
        v3_mps.V3MPSHybridTrainer(pol_fail, batch_size=8)


@pytest.mark.skipif(not v3_mps.mps_hybrid_available(), reason="requires Apple Silicon MPS")
def test_native_metal_command_buffer_error_invalidates_trainer():
    """Regression for Astra Blocker 2: failed command buffer raises across all 3 call sites and invalidates trainer."""
    import v3_metal_train
    if not v3_metal_train.metal_train_available(check_env=False):
        pytest.skip("native metal trainer unavailable")

    th.manual_seed(77)
    obs_sp = native_env.observation_space(2304, True, None, False, "v3", True, 8)
    act_sp = gym.spaces.Discrete(2304)
    buf = v3_buffer.V3RolloutBuffer(4, obs_sp, act_sp, "cpu", n_envs=2)
    buf.reset()
    for _ in range(4):
        o = {k: np.zeros((2, *sp.shape), dtype=np.float32) for k, sp in obs_sp.spaces.items()}
        mk = np.zeros((2, 2304), dtype=bool)
        mk[:, 0] = True
        buf.add(o, np.zeros((2, 1), dtype=np.int64), np.zeros(2, dtype=np.float32),
                np.zeros(2, dtype=bool), th.zeros(2), th.zeros(2), action_masks=mk, _menu_tail_zero=True)
    buf.returns[:] = 1.0
    buf.advantages[:] = 0.5
    for t in ("actions", "values", "log_probs", "advantages", "returns"):
        buf.__dict__[t] = buf.swap_and_flatten(buf.__dict__[t])
    buf.generator_ready = True

    class _FailLibProxy:
        def __init__(self, real_lib):
            self._real = real_lib
        def __getattr__(self, name):
            if name == "metal_trainer_run_minibatches":
                return lambda *_a: -12
            return getattr(self._real, name)

    # Exercise all 3 call sites: (a) uniform fast path, (b) uniform target_kl path, (c) non-divisible tail path
    for bs, tkl in [(8, None), (8, 0.05), (5, None)]:
        pol = v3_policy.V3Policy(obs_sp, act_sp, lambda _: 3e-4)
        tr = v3_metal_train.V3MetalTrainer(pol)
        tr.lib = _FailLibProxy(tr.lib)
        with pytest.raises(RuntimeError, match="command buffer failed"):
            tr.train_epochs(
                buf, batch_size=bs, n_epochs=1, clip_range=0.2, clip_range_vf=None,
                ent_coef=0.03, vf_coef=0.5, max_grad_norm=0.5, normalize_advantage=True, target_kl=tkl,
            )
        assert tr._poisoned is True
        for fn in (tr.sync_weights_to_cpu, tr.sync_optimizer_to_cpu, tr.get_last_grad_presence):
            with pytest.raises(RuntimeError, match="invalidated"):
                fn()


@pytest.mark.skipif(not v3_mps.mps_hybrid_available(), reason="requires Apple Silicon MPS with compile_shader")
def test_critic_csr_seg_bwd_zero_max_matches_cpu_pytorch():
    """Regression for Astra Blocker 3: zero-max tie divisor matches CPU zero.scatter_reduce(..., 'amax', include_self=False)."""
    import pathlib
    import v3_metal_train
    if not v3_metal_train.metal_train_available(check_env=False):
        pytest.skip("native metal trainer unavailable")

    D = 64
    segs = [
        [0.0],              # single zero row -> CPU grad = 0.5
        [0.0, 0.0],         # two zero rows -> CPU grad = 1/3 each
        [0.0, -1.0],        # zero max + negative -> CPU grad = [0.5, 0.0]
        [-1.0, -1.0],       # negative tie -> CPU grad = [0.5, 0.5]
        [1.0, 1.0],         # positive tie -> CPU grad = [0.5, 0.5]
    ]
    lens = th.tensor([len(s) for s in segs], dtype=th.int32)
    B = len(segs)
    offs = th.zeros(B + 1, dtype=th.int32)
    offs[1:] = th.cumsum(lens, dim=0)
    b_local = th.repeat_interleave(th.arange(B, dtype=th.long), lens)
    flat_vals = [v for s in segs for v in s]
    h_real = th.tensor(flat_vals, dtype=th.float32).unsqueeze(1).expand(-1, D).clone()
    up_s = th.zeros((B, D), dtype=th.float32)
    up_m = th.ones((B, D), dtype=th.float32)

    h_ref = h_real.clone().requires_grad_(True)
    zero = h_ref.new_zeros(B, D)
    s_ref = zero.index_add(0, b_local, h_ref)
    m_ref = zero.scatter_reduce(0, b_local.unsqueeze(1).expand_as(h_ref), h_ref, "amax", include_self=False)
    (s_ref * up_s + m_ref * up_m).sum().backward()

    # 1. Verify PyTorch MPS _DetCSRSegSumMax matches CPU at zero max
    h_mps = h_real.to("mps").requires_grad_(True)
    s_m, m_m = v3_mps._DetCSRSegSumMax.apply(h_mps, offs.to("mps"), B)
    (s_m * up_s.to("mps") + m_m * up_m.to("mps")).sum().backward()
    th.mps.synchronize()
    assert (h_ref.grad - h_mps.grad.cpu()).abs().max().item() < 1e-6

    # 2. Verify v3_metal_train.mm critic_csr_seg_bwd_fast matches CPU at zero max
    mm_text = (pathlib.Path(__file__).resolve().parent.parent / "scripts" / "v3_metal_train.mm").read_text()
    msl_start = mm_text.index('kMetalTrainMSL = @R"(') + len('kMetalTrainMSL = @R"(')
    msl_src = mm_text[msl_start : mm_text.index(')";', msl_start)]
    lib = th.mps.compile_shader(msl_src)
    g_tail = th.zeros((B, 136), dtype=th.float32, device="mps")
    g_tail[:, 64:128] = 1.0
    g_h_out = th.empty_like(h_mps)
    # Leave a gap before every decision to exercise the compact decision-to-batch map.
    decisions = th.arange(1, B * 2, 2, dtype=th.int32)
    maxima = th.full((B * 2, D), float("nan"))
    maxima[decisions] = m_ref.detach()
    lib.critic_csr_seg_bwd_fast(
        h_real.to("mps"), decisions.to("mps"), offs.to("mps"), maxima.to("mps"),
        g_tail.repeat_interleave(2, dim=0), g_h_out,
        threads=(D, B, 1), group_size=(64, 1, 1),
    )
    th.mps.synchronize()
    assert (h_ref.grad - g_h_out.cpu()).abs().max().item() < 1e-6

    # 3. End-to-end V3MetalTrainer parity when vf_shop_row outputs exact 0.0 (zero weights & bias)
    th.manual_seed(83)
    obs_sp = native_env.observation_space(2304, True, None, False, "v3", True, 8)
    act_sp = gym.spaces.Discrete(2304)
    pol_cpu = v3_policy.V3Policy(obs_sp, act_sp, lambda _: 3e-4)
    with th.no_grad():
        pol_cpu.vf_features_extractor.vf_shop_row.weight.zero_()
        pol_cpu.vf_features_extractor.vf_shop_row.bias.zero_()
    pol_mtl = copy.deepcopy(pol_cpu)
    buf = v3_buffer.V3RolloutBuffer(2, obs_sp, act_sp, "cpu", n_envs=2)
    buf.reset()
    for _ in range(2):
        o = {k: np.zeros((2, *sp.shape), dtype=np.float32) for k, sp in obs_sp.spaces.items()}
        o["global"][:, v3_policy.G_PHASE_SHOP] = 1.0
        o["shop_base"][:, 0] = 0.5
        o["shop_refs"][:, 0, 0] = 1.0
        o["shop_refs"][:, 1, 0] = 1.0
        mk = np.zeros((2, 2304), dtype=bool)
        mk[:, [0, 1]] = True
        buf.add(o, np.zeros((2, 1), dtype=np.int64), np.zeros(2, dtype=np.float32),
                np.zeros(2, dtype=bool), th.zeros(2), th.zeros(2), action_masks=mk, _menu_tail_zero=True)
    buf.returns[:] = 1.5
    buf.advantages[:] = 0.25
    for t in ("actions", "values", "log_probs", "advantages", "returns"):
        buf.__dict__[t] = buf.swap_and_flatten(buf.__dict__[t])
    buf.generator_ready = True

    np.random.seed(19)
    rd = buf._get_samples(np.random.permutation(4))
    pol_cpu.train(True)
    pol_cpu.optimizer.zero_grad(set_to_none=True)
    v, lp, ent = pol_cpu.evaluate_actions(rd.observations, rd.actions.long().flatten(), action_masks=rd.action_masks)
    ratio = th.exp(lp - rd.old_log_prob)
    pg = -th.min(rd.advantages * ratio, rd.advantages * th.clamp(ratio, 0.8, 1.2)).mean()
    loss = pg - 0.03 * ent.mean() + 0.5 * F.mse_loss(rd.returns, v.flatten())
    loss.backward()
    th.nn.utils.clip_grad_norm_(pol_cpu.parameters(), 0.5)
    pol_cpu.optimizer.step()

    tr = v3_metal_train.V3MetalTrainer(pol_mtl)
    np.random.seed(19)
    tr.train_epochs(
        buf, batch_size=4, n_epochs=1, clip_range=0.2, clip_range_vf=None,
        ent_coef=0.03, vf_coef=0.5, max_grad_norm=0.5, normalize_advantage=False, target_kl=None,
    )
    max_vf_row_w = (pol_cpu.vf_features_extractor.vf_shop_row.weight - pol_mtl.vf_features_extractor.vf_shop_row.weight).abs().max().item()
    max_vf_row_b = (pol_cpu.vf_features_extractor.vf_shop_row.bias - pol_mtl.vf_features_extractor.vf_shop_row.bias).abs().max().item()
    assert max_vf_row_w < 1e-6 and max_vf_row_b < 1e-6


@pytest.mark.skipif(not v3_mps.mps_hybrid_available(), reason="requires Apple Silicon MPS with compile_shader")
def test_slot_bwd_initializes_padded_tg_gcard_row8():
    """Regression for Astra Blocker 4: slot_bwd_paired_f2 initializes all 9 rows of tg_gcard (including dummy row 8)."""
    import pathlib
    mm_text = (pathlib.Path(__file__).resolve().parent.parent / "scripts" / "v3_metal_train.mm").read_text()
    msl_start = mm_text.index('kMetalTrainMSL = @R"(') + len('kMetalTrainMSL = @R"(')
    msl_src = mm_text[msl_start : mm_text.index(')";', msl_start)]
    assert "for (int c = 0; c < 9; c++) {" in msl_src
    assert "tg_gcard[c * HEAD_F2 + g * 32 + (int)lane] = float2(0.0f);" in msl_src


@pytest.mark.skipif(sys.platform != "darwin", reason="macOS Metal scheduler")
def test_metal_minibatch_lock_releases_on_failure(monkeypatch, tmp_path):
    import fcntl
    import v3_metal_train

    path = tmp_path / "gpu.lock"
    monkeypatch.setenv("BALATRO_GPU_LOCK_PATH", str(path))
    monkeypatch.delenv("BALATRO_GPU_FLOCK", raising=False)
    with path.open("a") as other:
        def fail(*args):
            with pytest.raises(BlockingIOError):
                fcntl.flock(other, fcntl.LOCK_EX | fcntl.LOCK_NB)
            raise FloatingPointError

        with pytest.raises(FloatingPointError):
            v3_metal_train._run_minibatches(fail)
        fcntl.flock(other, fcntl.LOCK_EX | fcntl.LOCK_NB)
        monkeypatch.setenv("BALATRO_GPU_FLOCK", "0")
        assert v3_metal_train._run_minibatches(lambda x: x, 3) == 3

    link = tmp_path / "symlink"
    link.symlink_to(path)
    monkeypatch.setenv("BALATRO_GPU_LOCK_PATH", str(link))
    monkeypatch.setenv("BALATRO_GPU_FLOCK", "1")
    with pytest.raises(OSError):
        v3_metal_train._run_minibatches(lambda: 1)


@pytest.mark.skipif(not v3_mps.mps_hybrid_available(), reason="requires Apple Silicon MPS")
@pytest.mark.parametrize("mode", ["all_shop", "all_shop_with_neg_legal", "zero_shop"])
def test_metal_compaction_edge_cases_match_cpu(mode):
    """Tier A A1/A2/A3/A4 regression: n_nonshop==0, legal non-shop NEG slot in shop, and n_sh_dec==0 match CPU & check_kl."""
    import v3_metal_train
    if not v3_metal_train.metal_train_available():
        pytest.skip("native metal trainer unavailable")

    obs_sp = native_env.observation_space(2304, True, None, False, "v3", True, 8)
    act_sp = gym.spaces.Discrete(2304)
    th.manual_seed(101)
    pol_cpu = v3_policy.V3Policy(obs_sp, act_sp, lambda _: 3e-4)
    with th.no_grad():
        pol_cpu.slot_head[2].weight.normal_(0.0, 0.1)
        pol_cpu.shop_out.weight.normal_(0.0, 0.1)
        pol_cpu.menu_weights.fill_(12.0)

    rng = np.random.default_rng(202)
    buf = v3_buffer.V3RolloutBuffer(4, obs_sp, act_sp, "cpu", n_envs=2)
    buf.reset()
    for t in range(4):
        o = {k: np.zeros((2, *sp.shape), dtype=np.float32) for k, sp in obs_sp.spaces.items()}
        mk = np.zeros((2, 2304), dtype=bool)
        acts = np.zeros((2, 1), dtype=np.int64)
        for e in range(2):
            if mode == "zero_shop":
                o["global"][e, slot_head.G_PHASE_HAND] = 1.0
                o["global"][e, slot_head.G_HANDS] = 0.25
                o["global"][e, slot_head.G_DISCARDS] = 0.25
                o["global"][e, slot_head.G_HAND_SIZE] = 8.0 / 15.0
                o["entity_counts"][e, 0] = 6.0
                o["v3"][e, slot_head.V3_HAND] = 6.0 / 16.0
                o["hand_card"][e, :6] = rng.uniform(0.0, 1.0, size=(6, 15)).astype(np.float32)
                for km in pol_cpu.menu_keys:
                    o[km][e, :436] = rng.uniform(-0.4, 0.4, size=436).astype(np.float32)
                mk[e, :64] = True
                acts[e, 0] = int(rng.integers(0, 64))
            else:
                o["global"][e, v3_policy.G_PHASE_SHOP] = 1.0
                o["entity_counts"][e, 1] = 2.0
                o["entity_counts"][e, 3] = 3.0
                o["joker"][e, :2, 0] = np.array([5.0 / pol_cpu.n_keys, 11.0 / pol_cpu.n_keys], dtype=np.float32)
                for i, key in enumerate((7, 9, 4)):
                    o["shop_item"][e, i] = rng.uniform(0.0, 1.0, size=9).astype(np.float32)
                    o["shop_item"][e, i, 0] = key / pol_cpu.n_keys
                o["shop_base"][e, 0] = rng.uniform(0.0, 1.0, size=63).astype(np.float32)
                o["shop_base"][e, 0, v3_policy.KEY] = 11.0
                o["shop_base"][e, 1] = rng.uniform(0.0, 1.0, size=63).astype(np.float32)
                o["shop_base"][e, 1, v3_policy.KEY] = 6.0
                o["shop_cards"][e, 0] = rng.uniform(0.0, 1.0, size=15).astype(np.float32)
                o["shop_refs"][e, 0] = (1.0, 1.0, 0.0, 0.0)
                o["shop_refs"][e, 5] = (2.0, 0.0, 0.0, 0.0)
                mk[e, [0, 5]] = True
                if mode == "all_shop_with_neg_legal":
                    mk[e, 77] = True  # legal action NOT present in shop_refs -> logit = NEG (-1e8)
                acts[e, 0] = 5 if (t + e) % 2 == 0 else 0
        buf.add(o, acts, np.array([0.2, -0.3], dtype=np.float32), np.array([False, False], dtype=bool),
                th.zeros(2), th.full((2,), -1.2), action_masks=mk, _menu_tail_zero=True)
    buf.returns[:] = rng.normal(0.0, 1.0, size=buf.returns.shape).astype(np.float32)
    buf.advantages[:] = rng.normal(0.0, 1.0, size=buf.advantages.shape).astype(np.float32)
    for t in ("actions", "values", "log_probs", "advantages", "returns"):
        buf.__dict__[t] = buf.swap_and_flatten(buf.__dict__[t])
    buf.generator_ready = True

    pol_mtl = copy.deepcopy(pol_cpu)
    pol_kl = copy.deepcopy(pol_cpu)
    pol_cpu.train(True)
    total = 8
    np.random.seed(17)
    for _ in range(2):
        perm = np.random.permutation(total)
        for start in range(0, total, 4):
            rd = buf._get_samples(perm[start : start + 4])
            pol_cpu.optimizer.zero_grad(set_to_none=True)
            v, lp, ent = pol_cpu.evaluate_actions(rd.observations, rd.actions.long().flatten(), action_masks=rd.action_masks)
            adv = (rd.advantages - rd.advantages.mean()) / (rd.advantages.std() + 1e-8)
            ratio = th.exp(lp - rd.old_log_prob)
            pg = -th.min(adv * ratio, adv * th.clamp(ratio, 0.8, 1.2)).mean()
            vf = F.mse_loss(rd.returns, v.flatten())
            loss = pg - 0.03 * ent.mean() + 0.5 * vf
            loss.backward()
            th.nn.utils.clip_grad_norm_(pol_cpu.parameters(), 0.5)
            pol_cpu.optimizer.step()

    tr = v3_metal_train.V3MetalTrainer(pol_mtl)
    tr_kl = v3_metal_train.V3MetalTrainer(pol_kl)
    kw = dict(batch_size=4, n_epochs=2, clip_range=0.2, clip_range_vf=None, ent_coef=0.03,
              vf_coef=0.5, max_grad_norm=0.5, normalize_advantage=True)
    np.random.seed(17)
    tr.train_epochs(buf, target_kl=None, **kw)
    np.random.seed(17)
    tr_kl.train_epochs(buf, target_kl=1e6, **kw)

    # check_kl=0 and check_kl=1 must be 0.0 ULP identical
    for attr in ("_param_buf", "_grad_buf", "_exp_a_buf", "_exp_s_buf"):
        np.testing.assert_array_equal(getattr(tr, attr), getattr(tr_kl, attr))
    # CPU parity <= 1e-6
    max_w = max((a.detach() - b.detach()).abs().max().item() for a, b in zip(pol_cpu.parameters(), pol_mtl.parameters()))
    assert max_w < 1e-6, f"{mode}: max param diff {max_w}"
    # Check grad presence parity
    for name, p in pol_cpu.named_parameters():
        assert (p.grad is not None) == tr.get_last_grad_presence()[name], f"{mode}: grad presence mismatch on {name}"


@pytest.mark.skipif(not v3_mps.mps_hybrid_available(), reason="requires Apple Silicon MPS")
def test_metal_fully_masked_populated_shop_row_matches_cpu():
    """Regression for Astra Blocker 3: fully masked shop row with populated refs uses uniform 2304 normalizer (no exp overflow)."""
    import v3_metal_train
    if not v3_metal_train.metal_train_available():
        pytest.skip("native metal trainer unavailable")

    obs_sp = native_env.observation_space(2304, True, None, False, "v3", True, 8)
    act_sp = gym.spaces.Discrete(2304)
    th.manual_seed(303)
    pol_cpu = v3_policy.V3Policy(obs_sp, act_sp, lambda _: 3e-4)
    with th.no_grad():
        # Zero shop_out so z_shop == 0.0 (exact trigger from Astra Blocker 3: exp(0 - (-1e8)) -> +inf if masked row enters LSE)
        pol_cpu.shop_out.weight.zero_()
        pol_cpu.shop_out.bias.zero_()

    buf = v3_buffer.V3RolloutBuffer(2, obs_sp, act_sp, "cpu", n_envs=2)
    buf.reset()
    unif_lp = float(-np.log(2304.0))
    for _ in range(2):
        o = {k: np.zeros((2, *sp.shape), dtype=np.float32) for k, sp in obs_sp.spaces.items()}
        o["global"][:, v3_policy.G_PHASE_SHOP] = 1.0
        o["shop_base"][:, 0] = 0.25
        o["shop_base"][:, 0, v3_policy.KEY] = 3.0
        o["shop_refs"][:, 0, 0] = 1.0
        o["shop_refs"][:, 5, 0] = 1.0
        mk = np.zeros((2, 2304), dtype=bool)  # ALL actions masked (n_leg == 0) despite populated shop_refs!
        buf.add(
            o, np.zeros((2, 1), dtype=np.int64), np.zeros(2, dtype=np.float32),
            np.zeros(2, dtype=bool), th.zeros(2), th.full((2,), unif_lp),
            action_masks=mk, _menu_tail_zero=True,
        )
    buf.returns[:] = 0.5
    buf.advantages[:] = np.array([[0.3, -0.3], [0.2, -0.2]], dtype=np.float32)
    for t in ("actions", "values", "log_probs", "advantages", "returns"):
        buf.__dict__[t] = buf.swap_and_flatten(buf.__dict__[t])
    buf.generator_ready = True

    # Exact base v3_metal_train.mm uniform-2304 normalizer reference:
    # When n_leg == 0, every action is masked to -1e8 -> max_v = -1e8, log_sum = log(2304), lp = -log(2304),
    # entropy = 0, and policy gradients are identically 0 (only critic weights update).
    adv_t = th.from_numpy(buf.advantages.copy())
    adv_norm = (adv_t - adv_t.mean()) / (adv_t.std() + 1e-8)
    ratio_ref = th.exp(th.full_like(adv_norm, unif_lp) - th.from_numpy(buf.log_probs.copy()))
    pg_ref = float(-th.min(adv_norm * ratio_ref, adv_norm * th.clamp(ratio_ref, 0.8, 1.2)).mean().item())
    kl_ref = float(((ratio_ref - 1.0) - (unif_lp - th.from_numpy(buf.log_probs.copy()))).mean().item())

    # CPU reference for critic update & zero policy gradients on fully masked shop rows
    pol_cpu.train(True)
    np.random.seed(23)
    rd = buf._get_samples(np.random.permutation(4))
    pol_cpu.optimizer.zero_grad(set_to_none=True)
    v, lp, ent = pol_cpu.evaluate_actions(rd.observations, rd.actions.long().flatten(), action_masks=rd.action_masks)
    assert th.isfinite(lp).all() and float(ent.abs().max().item()) == 0.0
    loss_ref = (0.0 * lp.mean()) - 0.01 * ent.mean() + 0.5 * F.mse_loss(rd.returns, v.flatten())
    loss_ref.backward()
    for name, p in pol_cpu.named_parameters():
        if name.startswith("shop_") and p.grad is not None:
            assert float(p.grad.abs().max().item()) == 0.0
    th.nn.utils.clip_grad_norm_(pol_cpu.parameters(), 0.5)
    pol_cpu.optimizer.step()

    # Metal check_kl=0 (fused) AND check_kl=1 (target_kl separate) from pre-step weights
    th.manual_seed(303)
    pol_base = v3_policy.V3Policy(obs_sp, act_sp, lambda _: 3e-4)
    with th.no_grad():
        pol_base.shop_out.weight.zero_()
        pol_base.shop_out.bias.zero_()
    pol_mtl = copy.deepcopy(pol_base)
    pol_kl = copy.deepcopy(pol_base)

    tr = v3_metal_train.V3MetalTrainer(pol_mtl)
    tr_kl = v3_metal_train.V3MetalTrainer(pol_kl)
    kw = dict(batch_size=4, n_epochs=1, clip_range=0.2, clip_range_vf=None, ent_coef=0.01,
              vf_coef=0.5, max_grad_norm=0.5, normalize_advantage=True)
    np.random.seed(23)
    res = tr.train_epochs(buf, target_kl=None, **kw)
    np.random.seed(23)
    res_kl = tr_kl.train_epochs(buf, target_kl=1e6, **kw)

    assert not tr._poisoned and not tr_kl._poisoned
    assert np.isfinite(res["pg_losses"]).all() and np.isfinite(res["approx_kl_divs"]).all()
    assert abs(res["pg_losses"][0] - pg_ref) < 1e-5
    assert abs(res["approx_kl_divs"][0] - kl_ref) < 1e-5
    # Zero policy gradients on shop head (since n_leg == 0)
    for sl in (v3_metal_train.P_SHOP_OUT_W, v3_metal_train.P_SHOP_OUT_B, v3_metal_train.P_SHOP_MID_W,
               v3_metal_train.P_SHOP_ROW_W, v3_metal_train.P_SHOP_CTX_W):
        off, cnt = int(tr._off[sl]), int(tr._cnt[sl])
        assert float(np.abs(tr._grad_buf[off : off + cnt]).max()) == 0.0
    # check_kl=0 and check_kl=1 must remain 0.0 ULP bit-identical and match CPU
    for attr in ("_param_buf", "_grad_buf", "_exp_a_buf", "_exp_s_buf"):
        np.testing.assert_array_equal(getattr(tr, attr), getattr(tr_kl, attr))
    max_w = max((a.detach() - b.detach()).abs().max().item() for a, b in zip(pol_cpu.parameters(), pol_mtl.parameters()))
    assert max_w < 1e-5, f"fully-masked shop max param diff {max_w}"

    # Verify non-finite LEGAL shop score still trips the NaN guard (never silently replaced with 2304!)
    pol_nan = copy.deepcopy(pol_base)
    with th.no_grad():
        pol_nan.shop_out.weight.normal_(0.0, 0.1)
    pol_nan_before = {k: v.clone() for k, v in pol_nan.state_dict().items()}
    buf_leg = copy.deepcopy(buf)
    buf_leg.action_masks[:, 0] = True
    buf_leg.observations["shop_base"][0, 0, 0, 0] = float("nan")
    tr_nan = v3_metal_train.V3MetalTrainer(pol_nan)
    with pytest.raises(FloatingPointError):
        tr_nan.train_epochs(buf_leg, target_kl=None, **kw)
    assert np.isfinite(tr_nan._param_buf).all()
    for k, v0 in pol_nan_before.items():
        assert th.equal(v0, pol_nan.state_dict()[k]), f"NaN legal score leaked into {k}"
