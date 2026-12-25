"""Tests for V3Policy width scaling (`--trunk-width 256 --head-width 128`) across CPU, AMX, Metal FP32, Metal NA, and eval."""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import numpy as np
import pytest
import torch as th
from sb3_contrib import MaskablePPO
from stable_baselines3.common.vec_env import DummyVecEnv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

import native_env  # noqa: E402
import train_ppo_baseline as tpb  # noqa: E402
import v3_amx  # noqa: E402
import v3_buffer  # noqa: E402
import v3_eval_amx  # noqa: E402
import v3_metal_train  # noqa: E402
import v3_mps  # noqa: E402
import v3_policy  # noqa: E402


def _make_rich_rollout(tw: int, hw: int, *, slot_act: str = "silu", jm: bool = True, n_steps: int = 32, n_envs: int = 2):
    """Build a V3MaskablePPO + V3RolloutBuffer guaranteed to exercise hand, shop, AND move_head slices."""
    vec = DummyVecEnv([
        (lambda: native_env.make_native_env(
            discard_menu=True, actions=2304, shop_actions=True, obs_version="v3", joker_moves=jm,
        ))
        for _ in range(n_envs)
    ])
    th.manual_seed(17)
    np.random.seed(17)
    pkw = dict(net_arch=dict(pi=[tw, tw], vf=[tw, tw]), slot_act=slot_act, head_width=hw)
    model = v3_buffer.V3MaskablePPO(
        v3_policy.V3Policy, vec,
        n_steps=n_steps, batch_size=n_steps, n_epochs=2,
        learning_rate=3e-4, ent_coef=0.03, vf_coef=0.5, max_grad_norm=0.5,
        policy_kwargs=pkw, device="cpu",
        rollout_buffer_class=v3_buffer.V3RolloutBuffer,
        mps_hybrid=False,
    )
    with th.no_grad():
        for n, p in model.policy.named_parameters():
            if any(k in n for k in ("out", "value_net", "action_net", "bias")):
                p.normal_(0.0, 0.15)
    model.policy.optimizer = th.optim.Adam(model.policy.parameters(), lr=3e-4, eps=1e-5)
    _, cb = model._setup_learn(n_steps * n_envs)
    model.collect_rollouts(vec, cb, model.rollout_buffer, n_rollout_steps=n_steps)

    # Inject synthetic shop rows, held jokers, shop items, and move rows on several rows so every single
    # head (slot_head, shop_head, move_head, vf_shop_row, vf_key_emb, key_emb, critic tail_len=264) gets
    # substantial non-zero gradients in BOTH CPU and Metal!
    buf = model.rollout_buffer
    obs = buf.observations
    rng = np.random.default_rng(2026)
    for t in range(4, 12):
        for e in range(n_envs):
            # Force shop phase with 3 held jokers, 4 shop items, and 6 shop action rows
            obs["global"][t, e, 1] = 0.0
            obs["global"][t, e, 3] = 1.0
            obs["global"][t, e, 4] = 0.0
            obs["entity_counts"][t, e, 1] = 3.0
            obs["entity_counts"][t, e, 3] = 4.0
            for j in range(3):
                obs["joker"][t, e, j, 0] = (10 + j * 7) / float(model.policy.n_keys)
                obs["joker"][t, e, j, 1:] = rng.uniform(0.1, 0.9, size=14).astype(np.float32)
            for i in range(4):
                obs["shop_item"][t, e, i, 0] = (20 + i * 5) / float(model.policy.n_keys)
                obs["shop_item"][t, e, i, 1:] = rng.uniform(0.1, 0.9, size=8).astype(np.float32)
            obs["shop_base"][t, e, :6, :] = rng.uniform(0.0, 0.5, size=(6, 63)).astype(np.float32)
            obs["shop_base"][t, e, :6, 1] = np.array([15, 25, 35, 45, 55, 65], dtype=np.float32)
            obs["shop_cards"][t, e, :4, :] = rng.uniform(0.0, 0.5, size=(4, 15)).astype(np.float32)
            obs["shop_refs"][t, e, :, :] = 0
            mask = np.zeros(2304, dtype=bool)
            for k in range(6):
                a = 600 + k
                obs["shop_refs"][t, e, a, 0] = k + 1
                obs["shop_refs"][t, e, a, 1] = (k % 4) + 1
                mask[a] = True
            if jm:
                obs["pending"][t, e, :] = 0.0
                obs["pending"][t, e, 0] = 1.0  # top-level
                obs["move_jokers"][t, e, :3, :] = obs["joker"][t, e, :3, :]
                obs["move_refs"][t, e, :, :] = 0.0
                # Top-level MoveJoker action (kind=1)
                obs["move_refs"][t, e, 0] = [1.0, 1900.0, 1.0, 2.0, 0.0]
                mask[1900] = True
                if t >= 8:
                    # Sub-step PickFrom / PickTo (kind=3): real engine always emits empty shop_refs on substeps
                    obs["pending"][t, e, 0] = 0.0
                    obs["pending"][t, e, 1] = 1.0
                    obs["shop_refs"][t, e, :, :] = 0
                    obs["move_refs"][t, e, 0] = [3.0, 1910.0, 1.0, 2.0, 0.0]
                    obs["move_refs"][t, e, 1] = [3.0, 1911.0, 2.0, 3.0, 1.0]
                    mask[:] = False
                    mask[1910] = True
                    mask[1911] = True
            buf.action_masks[t, e] = mask
            legal = np.flatnonzero(mask)
            buf.actions[t, e, 0] = float(legal[0])
    # Also ensure non-shop hand rows have move_refs when jm=True
    if jm:
        for t in range(16, 20):
            for e in range(n_envs):
                if obs["global"][t, e, 1] > 0.5:
                    obs["pending"][t, e, :] = 0.0
                    obs["pending"][t, e, 0] = 1.0
                    obs["move_jokers"][t, e, :2, 0] = np.array([12.0, 31.0], dtype=np.float32) / float(model.policy.n_keys)
                    obs["move_jokers"][t, e, :2, 1:] = 0.25
                    obs["move_refs"][t, e, 0] = [1.0, 1900.0, 1.0, 2.0, 0.0]
                    buf.action_masks[t, e, 1900] = True
    # Recompute old log_probs consistently for the injected synthetic states so approx_kl starts at 0.0
    for t in range(n_steps):
        o_t = {}
        for k, v in obs.items():
            arr = v[t]
            if k in model.policy.menu_keys and arr.shape[-1] < 2304:
                padded = np.zeros((*arr.shape[:-1], 2304), dtype=arr.dtype)
                padded[..., : arr.shape[-1]] = arr
                arr = padded
            o_t[k] = th.as_tensor(arr)
        m_t = th.as_tensor(buf.action_masks[t])
        a_t = th.as_tensor(buf.actions[t, :, 0], dtype=th.long)
        with th.no_grad():
            dist = model.policy.get_distribution(o_t, action_masks=m_t)
            buf.log_probs[t] = dist.log_prob(a_t).numpy()
    buf.advantages[:] = rng.normal(0.0, 1.0, size=buf.advantages.shape).astype(np.float32)
    buf.returns[:] = rng.normal(0.0, 2.0, size=buf.returns.shape).astype(np.float32)
    return vec, model


@pytest.mark.skipif(not v3_metal_train.metal_train_available(), reason="requires Apple Silicon Metal 4 trainer")
@pytest.mark.parametrize("tw,hw", [(128, 64), (256, 64), (256, 128)])
@pytest.mark.parametrize("check_kl", [False, True])
def test_metal_fp32_and_na_all_42_slices_match_cpu(tw: int, hw: int, check_kl: bool):
    """Every single one of the 42 parameter slices (including move_head & critic tail_len=264) matches CPU."""
    vec, model = _make_rich_rollout(tw, hw, slot_act="silu", jm=True)
    try:
        assert v3_metal_train.can_use_metal_train(model.policy, model.rollout_buffer)
        assert v3_mps.can_use_mps_hybrid(model.policy, model.rollout_buffer)
        assert v3_amx.can_use_amx_actor(model.policy, model.rollout_buffer)

        init_sd = {k: v.detach().clone() for k, v in model.policy.state_dict().items()}
        init_buf = copy.deepcopy(model.rollout_buffer)
        target_kl = 10.0 if check_kl else None

        # 1. CPU reference
        model.policy.load_state_dict({k: v.clone() for k, v in init_sd.items()})
        model.policy.optimizer = th.optim.Adam(model.policy.parameters(), lr=3e-4, eps=1e-5)
        model.rollout_buffer = copy.deepcopy(init_buf)
        model.target_kl = target_kl
        model._mps_trainer = None
        model.mps_hybrid = False
        np.random.seed(909)
        model.train()
        cpu_sd = {k: v.detach().clone() for k, v in model.policy.state_dict().items()}

        # Confirm every non-trivial parameter actually moved on CPU (especially move_head, shop_head, vf_key_emb)
        for name in (
            "mlp_extractor.policy_net.1.weight",
            "mlp_extractor.value_net.1.weight",
            "slot_head.0.weight",
            "shop_ctx.weight",
            "shop_row.weight",
            "move_ctx.weight",
            "move_row.weight",
            "move_mid.weight",
            "move_out.weight",
            "key_emb.weight",
            "vf_features_extractor.vf_key_emb.weight",
            "vf_features_extractor.vf_shop_row.weight",
        ):
            assert (cpu_sd[name] - init_sd[name]).abs().max().item() > 1e-6, f"CPU did not exercise {name}"

        # 2. Metal FP32
        model.policy.load_state_dict({k: v.clone() for k, v in init_sd.items()})
        model.policy.optimizer = th.optim.Adam(model.policy.parameters(), lr=3e-4, eps=1e-5)
        model.rollout_buffer = copy.deepcopy(init_buf)
        model.target_kl = target_kl
        model.policy._balatro_force_metal_na = False
        model.policy._balatro_force_metal_fast_silu = False
        model._mps_trainer = v3_mps.V3MPSHybridTrainer(model.policy, batch_size=32)
        model.mps_hybrid = True
        np.random.seed(909)
        model.train()
        sd32 = {k: v.detach().clone() for k, v in model.policy.state_dict().items()}

        for name in cpu_sd:
            diff = (cpu_sd[name] - sd32[name]).abs().max().item()
            assert diff < 2e-5, f"Metal FP32 mismatch on {name} ({tw}/{hw}, check_kl={check_kl}): {diff:.3e}"

        # 3. Metal 4 NA (FP16-fwd / BF16-bwd, FP32 accum)
        model.policy.load_state_dict({k: v.clone() for k, v in init_sd.items()})
        model.policy.optimizer = th.optim.Adam(model.policy.parameters(), lr=3e-4, eps=1e-5)
        model.rollout_buffer = copy.deepcopy(init_buf)
        model.target_kl = target_kl
        model.policy._balatro_force_metal_na = True
        model.policy._balatro_force_metal_fast_silu = False
        model._mps_trainer = v3_mps.V3MPSHybridTrainer(model.policy, batch_size=32)
        model.mps_hybrid = True
        assert model._mps_trainer._metal_trainer.metal_na is True
        np.random.seed(909)
        model.train()
        sdna = {k: v.detach().clone() for k, v in model.policy.state_dict().items()}

        for name in cpu_sd:
            diff = (cpu_sd[name] - sdna[name]).abs().max().item()
            assert diff < 2e-3, f"Metal NA mismatch on {name} ({tw}/{hw}, check_kl={check_kl}): {diff:.3e}"
    finally:
        vec.close()


@pytest.mark.skipif(not v3_amx.amx_actor_available(), reason="requires Apple Silicon AMX rollout actor")
@pytest.mark.parametrize("tw,hw", [(128, 64), (256, 128)])
def test_amx_rollout_and_eval_match_cpu_with_shop_and_moves(tw: int, hw: int):
    """Exact-FP32 AMX rollout actor AND AMX evaluator match canonical CPU V3Policy across hand/shop/move rows."""
    vec, model = _make_rich_rollout(tw, hw, slot_act="silu", jm=True, n_steps=20, n_envs=2)
    try:
        pol = model.policy
        pol.eval()
        # Extract 12 diverse rows (hand + shop + top-level move + substep move), expanding compressed menu keys to 2304
        buf = model.rollout_buffer
        obs_b = {}
        for k, v in buf.observations.items():
            arr = v[4:16, 0].copy()
            if k in pol.menu_keys and arr.shape[-1] < 2304:
                padded = np.zeros((*arr.shape[:-1], 2304), dtype=arr.dtype)
                padded[..., : arr.shape[-1]] = arr
                arr = padded
            obs_b[k] = arr
        masks_b = buf.action_masks[4:16, 0].copy()
        obs_t = {k: th.as_tensor(v) for k, v in obs_b.items()}
        masks_t = th.as_tensor(masks_b)

        with th.no_grad():
            dist_pt = pol.get_distribution(obs_t, action_masks=masks_t)
            vals_pt = pol.predict_values(obs_t).squeeze(-1).numpy()
            greedy_pt = dist_pt.mode().numpy()

        # 1. AMX Rollout Actor
        actor = v3_amx.AMXRolloutActor(pol, fast_tanh=False)
        vals_amx = actor.predict_values(obs_b).squeeze(-1).numpy()
        assert float(np.max(np.abs(vals_amx - vals_pt))) < 1e-4
        acts_amx, vals_f, logp_amx = actor.forward_rollout_np(obs_b, masks_b)[:3]
        vals_f_np = vals_f.squeeze(-1).numpy() if hasattr(vals_f, "numpy") else np.asarray(vals_f).reshape(-1)
        logp_amx_np = logp_amx.numpy() if hasattr(logp_amx, "numpy") else np.asarray(logp_amx)
        logp_pt = dist_pt.log_prob(th.as_tensor(acts_amx)).detach().numpy()
        assert float(np.max(np.abs(vals_f_np - vals_pt))) < 1e-4
        assert float(np.max(np.abs(logp_amx_np - logp_pt))) < 1e-4

        # 2. AMX Eval Actor (both exact and fast_amx)
        assert v3_eval_amx.can_use_eval_amx(model)
        for fast_amx in (False, True):
            ev = v3_eval_amx.AMXEvalActor(model, fast_amx=fast_amx)
            for i in range(len(greedy_pt)):
                o_i = {k: v[i] for k, v in obs_b.items()}
                a_ev = ev.predict_one(o_i, masks_b[i])
                assert int(a_ev) == int(greedy_pt[i]), f"eval mismatch row={i} fast_amx={fast_amx}: {a_ev} != {greedy_pt[i]}"
    finally:
        vec.close()


@pytest.mark.skipif(not v3_mps.mps_hybrid_available(), reason="requires Apple Silicon MPS hybrid")
def test_capacity_256_128_stop_and_resume_deterministic_and_cli_guards(monkeypatch, tmp_path, capsys):
    """End-to-end CLI test: --trunk-width 256 --head-width 128 runs under Metal NA, stop/resume is bit-identical,
    manifest records exact widths, and mismatched resume/fork or --net-arch combos are refused."""
    pytest.importorskip("balatro_native")
    import test_v3_trainer as tvt
    import v3_train as v3t
    if not tvt.HAS_SETTER:
        pytest.skip("needs native module with set_episode_count")

    base_argv = [
        "--policy", "v3", "--native", "--discard-menu", "--shop-actions", "--obs-version", "v3", "--actions", "2304",
        "--max-steps", "1000", "--shop-visit-cap", "30", "--reward", "v3", "--joker-moves", "--slot-act", "silu",
        "--jm-substep-gamma", "0.997", "--jm-substep-lambda", "0.95",
        "--trunk-width", "256", "--head-width", "128",
        "--n-envs", "2", "--n-steps", "64", "--batch-size", "64", "--n-epochs", "1",
        "--gamma", "0.99", "--gae-lambda", "0.95",
        "--lr", "3e-4", "--lr-schedule", "linear", "--lr-final", "3e-5",
        "--ent-coef", "0.03", "--ent-schedule", "linear", "--ent-final", "0.005",
        "--schedule-steps", "512", "--ent-schedule-steps", "256",
        "--norm-reward", "--seed-in-prefix", "--seed", "1",
        "--torch-threads", "1", "--native-threads", "1", "--ckpt-updates", "1",
    ]
    monkeypatch.setenv("BALATRO_METAL_NA", "1")
    monkeypatch.setenv("BALATRO_METAL_FAST_SILU", "0")
    monkeypatch.setenv("BALATRO_AMX_FAST_SILU", "0")

    a_dir = tmp_path / "straight"
    b_dir = tmp_path / "resumed"
    a_dir.mkdir()
    b_dir.mkdir()
    tvt.run_main(monkeypatch, a_dir, [*base_argv, "--timesteps", "256", "--run-name", "S"])

    calls = [0]
    def stop_on_second(_d):
        calls[0] += 1
        return calls[0] >= 2
    monkeypatch.setattr(v3t, "deadline_passed", stop_on_second)
    tvt.run_main(monkeypatch, b_dir, [*base_argv, "--timesteps", "256", "--stop-at", "23:59", "--run-name", "R"])

    r_root = next((b_dir / "runs").glob("*/R"))
    ckpt = r_root / "ckpt" / "ppo_128_steps.zip"
    assert ckpt.is_file()
    man = json.loads((r_root / "manifest.json").read_text())
    assert man["args"]["trunk_width"] == 256
    assert man["args"]["head_width"] == 128
    assert man["v3"]["trunk_width"] == 256
    assert man["v3"]["head_width"] == 128
    assert man["v3"]["mps_hybrid"] is True
    assert man["v3"]["metal_na"] is True
    assert man["v3"]["metal_fast_silu"] is False
    assert man["v3"]["amx_fast_silu"] is False
    assert man["effective"]["v3"]["net_arch"] == {"pi": [256, 256], "vf": [256, 256]}
    assert man["effective"]["v3"]["head_width"] == 128

    monkeypatch.setattr(v3t, "deadline_passed", lambda _d: False)
    tvt.run_main(monkeypatch, b_dir, [*base_argv, "--timesteps", "256", "--resume", str(ckpt), "--run-name", "R"])

    s_root = next((a_dir / "runs").glob("*/S"))
    ms = MaskablePPO.load(s_root / "final.zip", device="cpu")
    mr = MaskablePPO.load(r_root / "final.zip", device="cpu")
    assert ms.policy.mlp_extractor.latent_dim_pi == 256
    assert ms.policy.head_width == 128
    assert ms.policy.vf_features_extractor.vf_row == 128
    for k, vs in ms.policy.state_dict().items():
        assert th.equal(vs, mr.policy.state_dict()[k]), f"resume mismatch in {k}"

    # Refusal: combining --trunk-width with --net-arch
    with pytest.raises(SystemExit):
        tvt.run_main(monkeypatch, tmp_path, [*base_argv, "--net-arch", "256", "256", "--timesteps", "128", "--run-name", "BAD1"])
    assert "--net-arch" in capsys.readouterr().err

    # Refusal: resuming 256/128 checkpoint with mismatched --head-width 64
    bad_resume = [x for x in base_argv]
    hw_idx = bad_resume.index("--head-width") + 1
    bad_resume[hw_idx] = "64"
    with pytest.raises(SystemExit):
        tvt.run_main(monkeypatch, b_dir, [*bad_resume, "--timesteps", "256", "--resume", str(ckpt), "--run-name", "R"])
    assert "head_width" in capsys.readouterr().err
