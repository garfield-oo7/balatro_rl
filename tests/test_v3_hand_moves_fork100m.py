"""Tests for Option H1 (`v3_hand_moves_fork100m`): shape-expanding `--init-from` warm-start,
`--hmove-anchor` phase-invariant relative MoveCard logits (PyTorch / AMX / Metal parity),
`VecNormalize` `ret_rms` preservation, fresh deal seeding, CLI + `--resume` + `v3_eval`, and `gate_hm_fork100m.py`."""
from __future__ import annotations

import copy
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import gymnasium as gym
import numpy as np
import pytest
import torch as th

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
NATIVE_PY = ROOT / "native/python"
if str(NATIVE_PY) not in sys.path:
    sys.path.insert(0, str(NATIVE_PY))
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import ao_check  # noqa: E402
import balatro_native as bn  # noqa: E402
import public_view as pv  # noqa: E402
import v3_amx  # noqa: E402
import v3_buffer  # noqa: E402
import v3_eval  # noqa: E402
import v3_metal_train  # noqa: E402
import v3_play  # noqa: E402
import v3_policy  # noqa: E402
import v3_train  # noqa: E402
from native_env import NativeEnv  # noqa: E402
from native_vec_env import NativeVecEnv  # noqa: E402
from stable_baselines3.common.save_util import load_from_zip_file  # noqa: E402

V3_BASE = dict(
    obs_version="v3",
    actions=2304,
    honest_menu=True,
    discard_menu=True,
    shop_actions=True,
    max_steps=500,
    reward_mode="v3",
    shop_visit_cap=30,
    joker_moves=True,
)


def _has_hand_moves_native() -> bool:
    try:
        e = NativeEnv(**{**V3_BASE, "hand_moves": True})
        return bool(e.joker_moves and e.hand_moves)
    except Exception:
        return False


pytestmark = pytest.mark.skipif(not _has_hand_moves_native(), reason="balatro_native built without hand_moves")


def _make_parent_ckpt(tmp_path: Path, *, slot_act: str = "silu", with_bundle: bool = True) -> tuple[Path, object]:
    """Create a minimal no-hand-moves V3Policy checkpoint (+ optional .resume.pkl with realistic ret_rms)."""
    env = v3_train.RecordingNativeVecEnv(["TRAIN1x0", "TRAIN1x1"], **{**V3_BASE, "threads": 1})
    vn = v3_buffer.FastVecNormalize(env, norm_obs=False, norm_reward=True, clip_reward=10.0, gamma=0.99)
    try:
        vn.ret_rms.mean = 8.25
        vn.ret_rms.var = 19.36
        vn.ret_rms.count = 100_000_000.0
        model = v3_buffer.V3MaskablePPO(
            v3_policy.V3Policy,
            vn,
            n_steps=8,
            batch_size=16,
            n_epochs=1,
            seed=11,
            device="cpu",
            policy_kwargs={"slot_act": slot_act},
            rollout_buffer_class=v3_buffer.V3RolloutBuffer,
            substep_gamma=0.997,
            substep_lambda=0.95,
        )
        # Shift slot_head bias +60 to simulate trained SiLU logit offset in SelectingHand!
        with th.no_grad():
            model.policy.slot_head[2].bias.fill_(60.0)
            model.policy.shop_out.bias.fill_(-15.0)
        obs = vn.reset()
        model._last_obs = obs
        model._last_episode_starts = np.ones(2, dtype=bool)
        model.num_timesteps = 100_000_000
        ckpt_dir = tmp_path / "parent_run/ckpt"
        ckpt_dir.mkdir(parents=True)
        stem = ckpt_dir / "ppo_100000000_steps"
        sched = v3_train.Schedules(
            lr=3e-4, lr_kind="linear", lr_final=3e-5, ent=0.03, ent_kind="linear", ent_final=0.005, steps=200_000_000
        )
        if with_bundle:
            v3_train.save_bundle(model, stem, sched)
        else:
            model.save(str(stem) + ".zip")
        return stem.with_name(stem.name + ".zip"), copy.deepcopy(model.policy)
    finally:
        vn.close()


def test_expand_v3_policy_weight_transfer_and_guards(tmp_path):
    """Surgical weight expansion preserves policy/values, zeroes hand_pending Linear1 cols, and rejects mismatches."""
    parent_zip, parent_pol = _make_parent_ckpt(tmp_path, slot_act="silu", with_bundle=True)
    p_data, p_params, _ = load_from_zip_file(parent_zip, device="cpu")

    env_hm = NativeVecEnv(["TESTx0"], **{**V3_BASE, "hand_moves": True, "threads": 1})
    try:
        child = v3_buffer.V3MaskablePPO(
            v3_policy.V3Policy,
            env_hm,
            n_steps=8,
            batch_size=8,
            seed=12,
            device="cpu",
            policy_kwargs={"slot_act": "silu", "hmove_anchor": True, "hmove_init_bias": -4.0},
            rollout_buffer_class=v3_buffer.V3RolloutBuffer,
        )
        info = v3_policy.expand_v3_policy_for_hand_moves(
            p_data["observation_space"],
            p_data["action_space"],
            p_data["policy_class"],
            p_data.get("policy_kwargs"),
            p_params["policy"],
            child.policy,
        )
        assert info["actor_dim"] == [12455, 12471]
        assert info["critic_dim"] == [1071, 1087]
        a0, a1 = info["actor_hand_pending_slice"]
        c0, c1 = info["critic_hand_pending_slice"]
        assert a1 - a0 == 16 and c1 - c0 == 16

        # Inserted hand_pending slots have LayerNorm weight=1, bias=0, Linear1 cols=0
        pnet = child.policy.mlp_extractor.policy_net
        vnet = child.policy.mlp_extractor.value_net
        assert th.allclose(pnet[0].weight[a0:a1], th.ones(16))
        assert th.allclose(pnet[0].bias[a0:a1], th.zeros(16))
        assert float(pnet[1].weight[:, a0:a1].abs().max().item()) == 0.0
        assert th.allclose(vnet[0].weight[c0:c1], th.ones(16))
        assert th.allclose(vnet[0].bias[c0:c1], th.zeros(16))
        assert float(vnet[1].weight[:, c0:c1].abs().max().item()) == 0.0
        assert float(child.policy.hmove_out.weight.abs().max().item()) == 0.0
        assert abs(float(child.policy.hmove_out.bias.item()) - (-4.0)) < 1e-7

        # Step-0 distribution & value preservation + exact sigmoid(-4.0) p_hand_move despite +60 slot_head offset!
        e_p = NativeEnv(**V3_BASE)
        e_c = NativeEnv(**{**V3_BASE, "hand_moves": True})
        op, _ = e_p.reset(seed=1098991)
        oc, _ = e_c.reset(seed=1098991)
        # Advance to SelectingHand
        mp0 = e_p.action_masks()
        a_sel = int(np.where(mp0)[0][0])
        op, _, _, _, _ = e_p.step(a_sel)
        oc, _, _, _, _ = e_c.step(a_sel)
        mp, mc = e_p.action_masks(), e_c.action_masks()
        op_t = {k: th.as_tensor(v).unsqueeze(0) for k, v in op.items()}
        oc_t = {k: th.as_tensor(v).unsqueeze(0) for k, v in oc.items()}
        with th.no_grad():
            dp = parent_pol.get_distribution(op_t, action_masks=mp[None])
            probs_p = dp.distribution.probs[0].clone()
            dc_same = child.policy.get_distribution(oc_t, action_masks=mp[None])
            probs_same = dc_same.distribution.probs[0].clone()
            dc_full = child.policy.get_distribution(oc_t, action_masks=mc[None])
            probs_full = dc_full.distribution.probs[0].clone()
            vp = parent_pol.predict_values(op_t).item()
            vc = child.policy.predict_values(oc_t).item()
        l1_diff = float((probs_p - probs_same).abs().sum().item())
        max_p_diff = float((probs_p - probs_same).abs().max().item())
        assert l1_diff < 0.01 and max_p_diff < 1e-4, f"Expected tiny step-0 distribution diff, got L1={l1_diff}, max={max_p_diff}"
        assert abs(vp - vc) < 0.1, f"Expected tiny step-0 value diff, got {abs(vp - vc)}"
        hm_a = int(round(oc["hmove_refs"][0, 1]))
        p_hm = float(probs_full[hm_a].item())
        expected_p = 1.0 / (1.0 + np.exp(4.0))
        assert abs(p_hm - expected_p) < 1e-3, f"Expected anchored p_hand_move≈{expected_p:.4f}, got {p_hm:.4f}"

        # Guard checks: refuse slot_act mismatch, head_width mismatch, or unexpected obs diff
        bad_child = v3_buffer.V3MaskablePPO(
            v3_policy.V3Policy,
            env_hm,
            n_steps=8,
            batch_size=8,
            seed=13,
            device="cpu",
            policy_kwargs={"slot_act": "tanh"},
            rollout_buffer_class=v3_buffer.V3RolloutBuffer,
        )
        with pytest.raises(ValueError, match="slot_act mismatch"):
            v3_policy.expand_v3_policy_for_hand_moves(
                p_data["observation_space"],
                p_data["action_space"],
                p_data["policy_class"],
                p_data.get("policy_kwargs"),
                p_params["policy"],
                bad_child.policy,
            )
        bad_obs = gym.spaces.Dict({k: v for k, v in p_data["observation_space"].spaces.items() if k != "v3"})
        with pytest.raises(ValueError, match="Unsupported observation-space diff"):
            v3_policy.expand_v3_policy_for_hand_moves(
                bad_obs,
                p_data["action_space"],
                p_data["policy_class"],
                p_data.get("policy_kwargs"),
                p_params["policy"],
                child.policy,
            )
    finally:
        env_hm.close()


def test_hmove_anchor_amx_and_metal_parity(tmp_path):
    """AMX rollout actor and Metal FP32 trainer (check_kl=0 & 1) match PyTorch CPU with --hmove-anchor."""
    parent_zip, _ = _make_parent_ckpt(tmp_path, slot_act="silu", with_bundle=True)
    p_data, p_params, _ = load_from_zip_file(parent_zip, device="cpu")
    env = NativeVecEnv(["PARx0", "PARx1", "PARx2", "PARx3"], **{**V3_BASE, "hand_moves": True, "threads": 2})
    try:
        model = v3_buffer.V3MaskablePPO(
            v3_policy.V3Policy,
            env,
            n_steps=32,
            batch_size=64,
            n_epochs=1,
            seed=1,
            device="cpu",
            policy_kwargs={"slot_act": "silu", "hmove_anchor": True, "hmove_init_bias": -4.0},
            rollout_buffer_class=v3_buffer.V3RolloutBuffer,
            substep_gamma=0.997,
            substep_lambda=0.95,
        )
        v3_policy.expand_v3_policy_for_hand_moves(
            p_data["observation_space"],
            p_data["action_space"],
            p_data["policy_class"],
            p_data.get("policy_kwargs"),
            p_params["policy"],
            model.policy,
        )
        amx = v3_amx.AMXRolloutActor(model.policy, fast_tanh=False, fast_silu=False)
        obs = env.reset()
        buf = model.rollout_buffer
        buf.reset()
        ep_starts = np.ones(4, dtype=bool)
        max_v_diff, max_lp_diff = 0.0, 0.0
        for _ in range(32):
            masks = env.action_masks()
            a_amx, v_amx, lp_amx = amx.forward_rollout(obs, masks)
            ot = {k: th.as_tensor(v) for k, v in obs.items()}
            with th.no_grad():
                dist = model.policy.get_distribution(ot, action_masks=masks)
                v_pt = model.policy.predict_values(ot).reshape(-1).numpy()
                lp_pt = dist.log_prob(a_amx).reshape(-1).numpy()
            max_v_diff = max(max_v_diff, float(np.max(np.abs(v_amx.reshape(-1).numpy() - v_pt))))
            max_lp_diff = max(max_lp_diff, float(np.max(np.abs(lp_amx.reshape(-1).numpy() - lp_pt))))
            nobs, rew, done, _ = env.step(a_amx.numpy())
            buf.add(obs, a_amx.numpy(), rew, ep_starts, v_amx, lp_amx, action_masks=masks)
            obs, ep_starts = nobs, done
        with th.no_grad():
            lv = model.policy.predict_values({k: th.as_tensor(v) for k, v in obs.items()})
        buf.compute_returns_and_advantage(lv, ep_starts)
        assert max_v_diff < 1e-4, f"AMX value diff too large: {max_v_diff}"
        assert max_lp_diff < 2e-4, f"AMX logprob diff too large: {max_lp_diff}"

        if v3_metal_train.metal_train_available(check_env=False):
            for tkl in (None, 100.0):
                pol_pt = copy.deepcopy(model.policy)
                pol_mt = copy.deepcopy(model.policy)
                pol_pt.set_training_mode(True)
                np.random.seed(0)
                for batch in buf.get(128):
                    obs_b = {k: v for k, v in batch.observations.items()}
                    vals, lp, ent = pol_pt.evaluate_actions(
                        obs_b, batch.actions.long().flatten(), action_masks=batch.action_masks
                    )
                    vals = vals.flatten()
                    adv = (batch.advantages - batch.advantages.mean()) / (batch.advantages.std() + 1e-8)
                    ratio = th.exp(lp - batch.old_log_prob)
                    pg = -th.min(adv * ratio, adv * th.clamp(ratio, 0.8, 1.2)).mean()
                    vf = th.nn.functional.mse_loss(batch.returns, vals)
                    loss = pg - 0.005 * ent.mean() + 0.5 * vf
                    pol_pt.optimizer.zero_grad()
                    loss.backward()
                    th.nn.utils.clip_grad_norm_(pol_pt.parameters(), 0.5)
                    pol_pt.optimizer.step()
                    break
                np.random.seed(0)
                mt = v3_metal_train.V3MetalTrainer(pol_mt, fast_tanh=False, fast_silu=False, metal_na=False)
                mt.set_lr(float(pol_pt.optimizer.param_groups[0]["lr"]))
                mt.train_epochs(
                    buf,
                    batch_size=128,
                    n_epochs=1,
                    clip_range=0.2,
                    clip_range_vf=None,
                    ent_coef=0.005,
                    vf_coef=0.5,
                    max_grad_norm=0.5,
                    normalize_advantage=True,
                    target_kl=tkl,
                    jm_move_scale=1.0,
                )
                mt.sync_weights_to_cpu()
                max_pdiff = max(
                    float((pa - pb).abs().max().item())
                    for (_, pa), (_, pb) in zip(pol_pt.named_parameters(), pol_mt.named_parameters())
                )
                assert max_pdiff < 5e-6, f"Metal FP32 (target_kl={tkl}) max param diff {max_pdiff}"
    finally:
        env.close()


def test_cli_warm_start_resume_and_v3_eval_roundtrip(tmp_path):
    """End-to-end CLI warm-start (--init-from + --hand-moves + --hmove-anchor + --deal-seed 101),
    refusal without .resume.pkl under --norm-reward, --resume continuation, and v3_eval --fast-amx."""
    parent_zip, _ = _make_parent_ckpt(tmp_path / "p_ok", slot_act="silu", with_bundle=True)
    parent_nobundle, _ = _make_parent_ckpt(tmp_path / "p_nob", slot_act="silu", with_bundle=False)

    env_vars = {
        **os.environ,
        "PYTHONPATH": f"{NATIVE_PY}:{os.environ.get('PYTHONPATH', '')}",
        "BALATRO_METAL_FAST_SILU": "0",
        "BALATRO_AMX_FAST_SILU": "0",
        "BALATRO_METAL_NA": "1",
    }
    common = [
        sys.executable,
        str(SCRIPTS / "train_ppo_baseline.py"),
        "--policy", "v3", "--obs-version", "v3", "--reward", "v3", "--native",
        "--discard-menu", "--shop-actions", "--actions", "2304",
        "--max-steps", "500", "--shop-visit-cap", "30",
        "--n-envs", "2", "--n-steps", "16", "--batch-size", "32", "--n-epochs", "1",
        "--lr", "0.000165", "--lr-schedule", "linear", "--lr-final", "3e-05", "--schedule-steps", "100000000",
        "--ent-coef", "0.005", "--ent-schedule", "constant",
        "--gamma", "0.99", "--gae-lambda", "0.95", "--norm-reward",
        "--seed-in-prefix", "--deal-seed", "101",
        "--joker-moves", "--hand-moves", "--hmove-anchor", "--slot-act", "silu",
        "--jm-substep-gamma", "0.997", "--jm-substep-lambda", "0.95",
        "--seed", "1", "--native-threads", "1", "--log-interval", "1",
    ]

    # 1. Missing parent .resume.pkl under --norm-reward must fail loudly!
    bad = subprocess.run(
        common + ["--timesteps", "64", "--run-name", "hm_bad_nobundle", "--init-from", str(parent_nobundle)],
        cwd=str(tmp_path), env=env_vars, capture_output=True, text=True,
    )
    assert bad.returncode != 0
    assert "resume.pkl" in (bad.stderr + bad.stdout)

    # 2. Clean warm-start launch -> 64 steps with checkpoint at update 1
    r1 = subprocess.run(
        common + ["--timesteps", "64", "--ckpt-updates", "1", "--run-name", "hm_fork_s1", "--init-from", str(parent_zip)],
        cwd=str(tmp_path), env=env_vars, capture_output=True, text=True,
    )
    assert r1.returncode == 0, f"Warm-start failed:\nSTDOUT:\n{r1.stdout}\nSTDERR:\n{r1.stderr}"
    run_dir = next((tmp_path / "runs").glob("*/hm_fork_s1"))
    man = json.loads((run_dir / "manifest.json").read_text())
    assert man["init_from"]["hand_moves_expand"] is True
    assert man["init_from"]["parent_num_timesteps"] == 100_000_000
    assert man["init_from"]["vecnorm_ret_rms"]["var"] == pytest.approx(19.36)
    assert man["v3"]["hmove_anchor"] is True
    assert man["v3"]["hmove_init_bias"] == -4.0
    deals = [json.loads(line)["deal"] for line in (run_dir / "deals.jsonl").read_text().splitlines() if line.strip()]
    assert deals and all(d.startswith("TRAIN101x") for d in deals), f"Expected TRAIN101x deals, got {deals[:5]}"

    # 3. Clean --resume (without --init-from!) from saved checkpoint to 96 steps
    ckpts = sorted((run_dir / "ckpt").glob("ppo_*_steps.zip"))
    assert ckpts
    r2 = subprocess.run(
        common + ["--timesteps", "96", "--ckpt-updates", "1", "--run-name", "hm_fork_s1", "--resume", str(ckpts[-1])],
        cwd=str(tmp_path), env=env_vars, capture_output=True, text=True,
    )
    assert r2.returncode == 0, f"Resume failed:\nSTDOUT:\n{r2.stdout}\nSTDERR:\n{r2.stderr}"
    assert (run_dir / "final.zip").is_file()

    # 4. End-to-end v3_eval --fast-amx round-trip on 2 scratch deals outside all V3_* blocks
    final_zip = run_dir / "final.zip"
    spec = v3_eval.copy_spec(final_zip)
    assert spec["arm"] == "V3" and spec["flags"].get("hand_moves") is True
    source = {
        "model": str(final_zip),
        "flags": spec["flags"],
        "trained_obs_version": "v3",
        "joker_order": True,
        "batch_size": 1,
        "fast_amx": True,
    }
    res = v3_play.run_job(("hm_fork_s1", 2, 1098992), str(tmp_path / "eval_ckpt"), "", source)
    data = {"thresholds": v3_play.THRESHOLDS, "seed_offset": 1098992, "n": 2, "block": "TEST", "results": [res]}
    summary = v3_eval.summarize(data)
    assert ao_check.failures(data) == []
    c = summary["copies"]["hm_fork_s1"]
    assert c["games"] == 2 and c["dead_ends"] == 0 and c["masked_taken"] == 0 and c["truncations"] == 0


def test_gate_hm_fork100m_rejects_missing_evidence_and_passes_valid(tmp_path):
    """gate_hm_fork100m.py rejects missing/stale evidence, guard stops, and lost-blind stalls, and passes clean runs."""
    gate_path = ROOT / "notes/decisions/v3/hand_moves_fork100m/launchers/gate_hm_fork100m.py"
    spec = importlib.util.spec_from_file_location("gate_hm_fork100m", gate_path)
    gate = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gate)

    job = tmp_path / "job"
    eval_dir = job / "run/eval/v3_hm_fork100m_s1-3_hm_fork100m_dev"
    eval_dir.mkdir(parents=True)
    eval_dir.with_suffix(".VALID").write_text("ok\n")
    log_dir = job / "run/logs/hm_fork100m"
    log_dir.mkdir(parents=True)
    for k in (1, 2, 3):
        rd = job / f"run/runs/jackdaw_1.3.0/v3_hm_fork100m_s{k}"
        rd.mkdir(parents=True)
        (rd / "final.zip").write_bytes(b"zip")

    def _write_logs(include_hm: bool, n_blocks: int = 5):
        for k in (1, 2, 3):
            lines = []
            for b in range(n_blocks):
                ts = (b + 1) * 20_000_000 if n_blocks == 5 else (b + 1) * 15_000_000
                if b == 2:
                    ts = 50_000_000  # 150M cumulative
                lines += [
                    "--------------------------------",
                    "| move/                  |       |",
                    "|    substep_share       | 0.08  |",
                ]
                if include_hm:
                    lines += [
                        "| hand_move/             |       |",
                        "|    moves               | 1.2   |",
                        "|    plays_after_move    | 0.8   |",
                        "|    score_improved_plays| 0.1   |",
                        "|    substep_share       | 0.03  |",
                    ]
                lines += [
                    "| balatro/               |       |",
                    "|    sells_per_game      | 3.8   |",
                    "| diag/                  |       |",
                    "|    p_hand_move         | 0.02  |",
                    "| time/                  |       |",
                    f"|    total_timesteps     | {ts} |",
                    "| train/                 |       |",
                    "|    entropy_loss        | -0.25 |",
                    "--------------------------------",
                ]
            (log_dir / f"v3_hm_fork100m_s{k}.log").write_text("\n".join(lines) + "\n")

    def _summary(include_hm: bool, wr: float = 0.42):
        copies = {}
        for k in (1, 2, 3):
            c = {"games": 1000, "win_rate": wr, "joker_moves": {"moves_per_game": 4.5, "cap_hits_total": 1}}
            if include_hm:
                c["hand_moves"] = {
                    "moves_per_game": 1.2,
                    "cap_hits_total": 0,
                    "plays_after_move_per_game": 0.8,
                    "play_order_changed_per_game": 0.4,
                    "held_order_changed_per_game": 0.1,
                    "score_improved_plays_per_game": 0.1,
                }
            copies[f"v3_hm_fork100m_s{k}"] = c
        return {"copies": copies, "pooled": {"win_rate": wr}}

    ok_blinds = lambda _d: {
        f"v3_hm_fork100m_s{k}": {"lost_blinds": 500, "sum_lost_blind_extra_steps": 600.0, "mean_lost_blind_extra_steps": 1.2}
        for k in (1, 2, 3)
    }
    bad_blinds = lambda _d: {
        f"v3_hm_fork100m_s{k}": {"lost_blinds": 500, "sum_lost_blind_extra_steps": 9000.0, "mean_lost_blind_extra_steps": 18.0}
        for k in (1, 2, 3)
    }
    out = tmp_path / "gate.json"

    _write_logs(include_hm=False, n_blocks=5)
    assert gate.evaluate_gate(job, out, validated_summary_fn=lambda *a, **kw: _summary(True), blind_stats_fn=ok_blinds) == 1

    _write_logs(include_hm=True, n_blocks=4)
    assert gate.evaluate_gate(job, out, validated_summary_fn=lambda *a, **kw: _summary(True), blind_stats_fn=ok_blinds) == 1

    _write_logs(include_hm=True, n_blocks=5)
    assert gate.evaluate_gate(job, out, validated_summary_fn=lambda *a, **kw: _summary(False), blind_stats_fn=ok_blinds) == 1
    assert gate.evaluate_gate(job, out, validated_summary_fn=lambda *a, **kw: _summary(True), blind_stats_fn=bad_blinds) == 1

    rc = gate.evaluate_gate(job, out, validated_summary_fn=lambda *a, **kw: _summary(True, 0.42), blind_stats_fn=ok_blinds)
    res = json.loads(out.read_text())
    assert rc == 0 and res["verdict"] == "PASS_NEW_RECORD"
    assert res["active_hand_moves_copies"] == 3
    assert res["copies"]["s1"]["train_h_150m"] == 0.25

    rc2 = gate.evaluate_gate(job, out, validated_summary_fn=lambda *a, **kw: _summary(True, 0.38), blind_stats_fn=ok_blinds)
    assert rc2 == 2 and json.loads(out.read_text())["verdict"] == "PASS_HEALTHY"


def test_astra_blockers_eval_amx_and_phase_diagnostics(tmp_path):
    """Regression tests for GPT-6.3-Astra pre-launch blockers #1 and #2:
    1) V3EvalAMX (both fast_amx=False and fast_amx=True) applies the exact same hmove_anchor as canonical model.predict
       across both SelectingHand (+60 slot_head offset) and Shop/Pack (-15 shop_head offset), including when MoveCard wins!
    2) v3_train.phase_diagnostics passes legal action_masks so diag/p_hand_move matches true sigmoid(-4.0)=0.0180
       (not 0.9975 from illegal logits), and _apply_hmove_anchor refuses action_masks=None loudly."""
    import v3_eval_amx

    parent_zip, _ = _make_parent_ckpt(tmp_path, slot_act="silu", with_bundle=True)
    p_data, p_params, _ = load_from_zip_file(parent_zip, device="cpu")
    env_v = NativeVecEnv(["ASTRAx0", "ASTRAx1"], **{**V3_BASE, "hand_moves": True, "threads": 1})
    try:
        model = v3_buffer.V3MaskablePPO(
            v3_policy.V3Policy,
            env_v,
            n_steps=16,
            batch_size=32,
            n_epochs=1,
            seed=21,
            device="cpu",
            policy_kwargs={"slot_act": "silu", "hmove_anchor": True, "hmove_init_bias": -4.0},
            rollout_buffer_class=v3_buffer.V3RolloutBuffer,
            substep_gamma=0.997,
            substep_lambda=0.95,
        )
        v3_policy.expand_v3_policy_for_hand_moves(
            p_data["observation_space"],
            p_data["action_space"],
            p_data["policy_class"],
            p_data.get("policy_kwargs"),
            p_params["policy"],
            model.policy,
        )

        # Blocker #2a: _apply_hmove_anchor must refuse action_masks=None loudly
        e_single = NativeEnv(**{**V3_BASE, "hand_moves": True})
        o0, _ = e_single.reset(seed=1098991)
        m0 = e_single.action_masks()
        o1, _, _, _, _ = e_single.step(int(np.where(m0)[0][0]))
        m1 = e_single.action_masks()
        o1_t = {k: th.as_tensor(v).unsqueeze(0) for k, v in o1.items()}
        with pytest.raises(RuntimeError, match="requires action_masks"):
            v3_policy._apply_hmove_anchor(th.zeros((1, 2304)), o1_t, None)

        # Blocker #2b: v3_train.phase_diagnostics reports exact ~0.0180 (not ~0.9975!)
        buf = model.rollout_buffer
        buf.reset()
        obs = env_v.reset()
        ep_s = np.ones(2, dtype=bool)
        for _ in range(16):
            mk = env_v.action_masks()
            a_arr = np.array([int(np.where(mk[i])[0][0]) for i in range(2)], dtype=np.int64)
            buf.add(obs, a_arr, np.zeros(2, dtype=np.float32), ep_s, th.zeros(2), th.zeros(2), action_masks=mk)
            obs, _, done, _ = env_v.step(a_arr)
            ep_s = done
        diag = v3_train.phase_diagnostics(model.policy, buf, max_rows=32)
        assert "diag/p_hand_move" in diag
        expected_p = 1.0 / (1.0 + np.exp(4.0))
        assert abs(diag["diag/p_hand_move"] - expected_p) < 2e-3, (
            f"phase_diagnostics diag/p_hand_move={diag['diag/p_hand_move']} != {expected_p:.4f}"
        )

        # Blocker #1: AMXEvalActor (fast_amx=False AND fast_amx=True) must match canonical model.predict
        # Give legal play action 0 a realistic peaked logit (+10) so lse_real ≈ max_real (like trained 100M policy).
        with th.no_grad():
            model.policy.action_net.bias[0] = 10.0
            model.policy.hmove_out.bias.fill_(2.0)
        hm_a = int(round(float(o1["hmove_refs"][0, 1])))
        for fast_flag in (False, True):
            ev = v3_eval_amx.AMXEvalActor(model, fast_amx=fast_flag)
            a_canon = int(model.predict(o1, action_masks=m1, deterministic=True)[0])
            a_amx = ev.predict_one(o1, m1)
            assert a_canon == hm_a, f"Expected canonical MoveCard {hm_a}, got {a_canon}"
            assert a_amx == a_canon, f"AMXEvalActor(fast_amx={fast_flag}) chose {a_amx}, canonical chose {a_canon}"
            assert ev.fallback_count == 0, f"Expected AMX path without fallback, got fallback_count={ev.fallback_count}"

        # Case B: bias = -4.0 -> MoveCard must NOT win in SelectingHand OR in Pack/Shop (-15 shop_head offset)!
        with th.no_grad():
            model.policy.hmove_out.bias.fill_(-4.0)
        # Construct a synthetic PackOpening obs with negative shop_head logits (-15) and legal MoveCard
        o_pack = {k: v.copy() for k, v in o1.items()}
        o_pack["global"][:] = 0.0
        o_pack["global"][4] = 1.0  # G_PHASE_PACK
        o_pack["shop_base"][0, :] = 0.0
        o_pack["shop_refs"][:, :] = 0.0
        o_pack["shop_refs"][0, 0] = 1.0
        o_pack["shop_refs"][1, 0] = 1.0
        m_pack = np.zeros(2304, dtype=bool)
        m_pack[0] = True
        m_pack[1] = True
        m_pack[hm_a] = True
        for fast_flag in (False, True):
            ev = v3_eval_amx.AMXEvalActor(model, fast_amx=fast_flag)
            for test_obs, test_mk, lbl in ((o1, m1, "SelectingHand"), (o_pack, m_pack, "PackOpening")):
                a_canon = int(model.predict(test_obs, action_masks=test_mk, deterministic=True)[0])
                a_amx = ev.predict_one(test_obs, test_mk)
                assert a_canon != hm_a, f"{lbl}: MoveCard should not win at bias=-4.0"
                assert a_amx == a_canon, f"{lbl} AMXEvalActor(fast_amx={fast_flag}) chose {a_amx}, canonical {a_canon}"
    finally:
        env_v.close()

