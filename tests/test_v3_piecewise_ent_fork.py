"""Tests for Option B (v3_jm_silu_ent_fork50m): piecewise entropy knots, --fork-from, phase_diagnostics, and gate."""
from __future__ import annotations

import importlib.util
import json
import random
import sys
from pathlib import Path

import gymnasium as gym
import numpy as np
import pytest
import torch as th

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import train_ppo_baseline as tpb  # noqa: E402
import v3_eval  # noqa: E402
import v3_train as v3t  # noqa: E402

LAUNCHERS = ROOT / "notes/decisions/v3/jm_silu_ent_fork50m/launchers"


def load_gate():
    spec = importlib.util.spec_from_file_location("fork50m_gate", LAUNCHERS / "gate_fork50m.py")
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


def test_parse_ent_knots_and_piecewise_schedule():
    knots = v3t.parse_ent_knots("0:0.030,50000000:0.0175,200000000:0.005")
    assert knots == ((0, 0.03), (50_000_000, 0.0175), (200_000_000, 0.005))

    s = v3t.Schedules(
        lr=3e-4, lr_kind="linear", lr_final=3e-5,
        ent=0.03, ent_kind="piecewise", ent_final=None,
        steps=200_000_000, ent_knots=knots,
    )
    assert s.ent_at(0) == pytest.approx(0.03)
    assert s.ent_at(25_000_000) == pytest.approx(0.02375)
    assert s.ent_at(50_000_000) == pytest.approx(0.0175)
    assert s.ent_at(100_000_000) == pytest.approx(0.0175 + (0.005 - 0.0175) * (50 / 150))
    assert s.ent_at(150_000_000) == pytest.approx(0.0175 + (0.005 - 0.0175) * (100 / 150))
    assert s.ent_at(200_000_000) == pytest.approx(0.005)
    assert s.ent_at(250_000_000) == pytest.approx(0.005)
    assert s.lr_at(50_000_000) == pytest.approx(3e-4 + (3e-5 - 3e-4) * 0.25)

    cfg = s.config()
    assert cfg["ent_knots"] == [[0, 0.03], [50_000_000, 0.0175], [200_000_000, 0.005]]
    assert "ent_steps" not in cfg

    # Non-piecewise config omits ent_knots for byte-for-byte backward compatibility.
    s_lin = v3t.Schedules(lr=3e-4, lr_kind="linear", lr_final=3e-5, ent=0.03, ent_kind="linear", ent_final=0.005, steps=200_000_000)
    assert "ent_knots" not in s_lin.config()

    for bad in ("", "0:0.03", "0:0.03,0:0.01", "50:0.02,10:0.01", "0:-0.01,100:0.01", "0:nan,100:0.01", "0_0.03,100:0.01"):
        with pytest.raises(ValueError):
            v3t.parse_ent_knots(bad)


def test_cli_piecewise_and_fork_validation(capsys):
    base = [
        "--policy", "v3", "--native", "--discard-menu", "--shop-actions", "--seed-in-prefix",
        "--obs-version", "v3", "--n-envs", "2", "--n-steps", "64", "--batch-size", "64",
        "--lr", "0.0003", "--lr-schedule", "linear", "--lr-final", "3e-05", "--schedule-steps", "200000000",
    ]
    p = tpb.build_parser()

    # Valid Option B piecewise + fork flags
    args = p.parse_args([
        *base, "--ent-coef", "0.030", "--ent-schedule", "piecewise",
        "--ent-knots", "0:0.030,50000000:0.0175,200000000:0.005",
        "--fork-from", "/tmp/fake/ckpt/ppo_50000000_steps.zip",
    ])
    tpb.check_args(p, args)
    sched = v3t.schedules_of(args)
    assert sched.ent_at(50_000_000) == pytest.approx(0.0175)

    # Rejects --ent-knots without --ent-schedule piecewise
    with pytest.raises(SystemExit):
        tpb.check_args(p, p.parse_args([*base, "--ent-knots", "0:0.03,100:0.01"]))
    assert "--ent-schedule piecewise" in capsys.readouterr().err

    # Rejects --ent-schedule piecewise without --ent-knots
    with pytest.raises(SystemExit):
        tpb.check_args(p, p.parse_args([*base, "--ent-schedule", "piecewise"]))
    assert "requires --ent-knots" in capsys.readouterr().err

    # Rejects --ent-final with piecewise
    with pytest.raises(SystemExit):
        tpb.check_args(p, p.parse_args([
            *base, "--ent-coef", "0.03", "--ent-schedule", "piecewise",
            "--ent-knots", "0:0.03,100:0.01", "--ent-final", "0.01",
        ]))
    assert "--ent-final is not used" in capsys.readouterr().err

    # Rejects --ent-schedule-steps with piecewise
    with pytest.raises(SystemExit):
        tpb.check_args(p, p.parse_args([
            *base, "--ent-coef", "0.03", "--ent-schedule", "piecewise",
            "--ent-knots", "0:0.03,100:0.01", "--ent-schedule-steps", "100",
        ]))
    assert "not piecewise" in capsys.readouterr().err

    # Rejects step-0 knot mismatch with --ent-coef
    with pytest.raises(SystemExit):
        tpb.check_args(p, p.parse_args([
            *base, "--ent-coef", "0.02", "--ent-schedule", "piecewise",
            "--ent-knots", "0:0.03,100:0.01",
        ]))
    assert "must equal --ent-coef" in capsys.readouterr().err

    # Rejects knot not starting at 0
    with pytest.raises(SystemExit):
        tpb.check_args(p, p.parse_args([
            *base, "--ent-coef", "0.03", "--ent-schedule", "piecewise",
            "--ent-knots", "10:0.03,100:0.01",
        ]))
    assert "must start at step 0" in capsys.readouterr().err

    # Rejects --fork-from combined with --resume or --init-from
    with pytest.raises(SystemExit):
        tpb.check_args(p, p.parse_args([
            *base, "--resume", "/tmp/a.zip", "--fork-from", "/tmp/b.zip",
        ]))
    assert "exclude each other" in capsys.readouterr().err

    # Rejects --fork-from without --policy v3
    with pytest.raises(SystemExit):
        tpb.check_args(p, p.parse_args([
            "--native", "--discard-menu", "--shop-actions", "--obs-version", "v2",
            "--fork-from", "/tmp/a.zip",
        ]))
    assert "need --policy v3" in capsys.readouterr().err


def test_fork_varying_allows_only_entropy_and_run_name(capsys):
    import balatro_native as bn
    import public_view as pv

    base = [
        "--policy", "v3", "--native", "--discard-menu", "--shop-actions", "--seed-in-prefix",
        "--obs-version", "v3", "--n-envs", "2", "--n-steps", "64", "--batch-size", "64",
        "--lr", "0.0003", "--lr-schedule", "linear", "--lr-final", "3e-05", "--schedule-steps", "200000000",
        "--joker-moves", "--slot-act", "silu", "--jm-substep-gamma", "0.997", "--jm-substep-lambda", "0.95",
    ]
    p = tpb.build_parser()
    parent_args = p.parse_args([
        *base, "--run-name", "v3_ent100_jm200_s1", "--seed", "1",
        "--ent-coef", "0.03", "--ent-schedule", "linear", "--ent-final", "0.005", "--ent-schedule-steps", "100000000",
    ])
    parent_man = {
        "args": vars(parent_args),
        "engine": {"v2_digest": pv.digest(), "jackdaw_source_commit": bn.JACKDAW_SHA},
    }

    # Fork with changed entropy schedule and run_name -> accepted under fork allowlist
    fork_args = p.parse_args([
        *base, "--run-name", "v3_fork50m_s1", "--seed", "1",
        "--ent-coef", "0.030", "--ent-schedule", "piecewise",
        "--ent-knots", "0:0.030,50000000:0.0175,200000000:0.005",
        "--fork-from", "/tmp/parent/ckpt/ppo_50001746_steps.zip",
    ])
    tpb.check_resume_v3(p, fork_args, parent_man, allow_varying=tpb.V3_RESUME_VARYING | tpb.V3_FORK_VARYING)

    # Fork with altered LR -> refused!
    bad_lr = p.parse_args([
        *base, "--lr", "0.0002", "--run-name", "v3_fork50m_s1", "--seed", "1",
        "--ent-coef", "0.030", "--ent-schedule", "piecewise",
        "--ent-knots", "0:0.030,50000000:0.0175,200000000:0.005",
        "--fork-from", "/tmp/parent/ckpt/ppo_50001746_steps.zip",
    ])
    with pytest.raises(SystemExit):
        tpb.check_resume_v3(p, bad_lr, parent_man, allow_varying=tpb.V3_RESUME_VARYING | tpb.V3_FORK_VARYING)
    assert "'lr'" in capsys.readouterr().err

    # Fork with altered seed -> refused!
    bad_seed = p.parse_args([
        *base, "--run-name", "v3_fork50m_s2", "--seed", "2",
        "--ent-coef", "0.030", "--ent-schedule", "piecewise",
        "--ent-knots", "0:0.030,50000000:0.0175,200000000:0.005",
        "--fork-from", "/tmp/parent/ckpt/ppo_50001746_steps.zip",
    ])
    with pytest.raises(SystemExit):
        tpb.check_resume_v3(p, bad_seed, parent_man, allow_varying=tpb.V3_RESUME_VARYING | tpb.V3_FORK_VARYING)
    assert "'seed'" in capsys.readouterr().err

    # Regular --resume of the parent STILL refuses changed entropy schedule!
    with pytest.raises(SystemExit):
        tpb.check_resume_v3(p, fork_args, parent_man)
    assert "ent_schedule" in capsys.readouterr().err

    # Regular --resume of a forked run allows omitting --fork-from while still locking ent_knots!
    forked_man = {
        "args": vars(fork_args),
        "engine": {"v2_digest": pv.digest(), "jackdaw_source_commit": bn.JACKDAW_SHA},
    }
    resume_forked = p.parse_args([
        *base, "--run-name", "v3_fork50m_s1", "--seed", "1",
        "--ent-coef", "0.030", "--ent-schedule", "piecewise",
        "--ent-knots", "0:0.030,50000000:0.0175,200000000:0.005",
        "--resume", "/tmp/forked/ckpt/ppo_100000000_steps.zip",
    ])
    tpb.check_resume_v3(p, resume_forked, forked_man)

    bad_resume_knots = p.parse_args([
        *base, "--run-name", "v3_fork50m_s1", "--seed", "1",
        "--ent-coef", "0.030", "--ent-schedule", "piecewise",
        "--ent-knots", "0:0.030,50000000:0.015,200000000:0.005",
        "--resume", "/tmp/forked/ckpt/ppo_100000000_steps.zip",
    ])
    with pytest.raises(SystemExit):
        tpb.check_resume_v3(p, bad_resume_knots, forked_man)
    assert "ent_knots" in capsys.readouterr().err


def test_v3_eval_admits_ent_knots_and_fork_from():
    assert "ent_knots" in v3_eval.TRAIN_ARGS
    assert "fork_from" in v3_eval.TRAIN_ARGS
    sample = {
        "obs_version": "v3", "reward": "v3", "shop_visit_cap": 30, "max_steps": 1000, "actions": 2304,
        "discard_menu": True, "shop_actions": True, "native": True, "joker_moves": True,
        "honest_menu": True, "slot_act": "silu", "jm_substep_gamma": 0.997, "jm_substep_lambda": 0.95,
        "lr_schedule": "linear", "lr_final": 3e-05, "ent_schedule": "piecewise",
        "ent_knots": "0:0.030,50000000:0.0175,200000000:0.005",
        "schedule_steps": 200000000, "fork_from": "/tmp/parent/ckpt/ppo_50001746_steps.zip",
    }
    assert v3_eval.manifest_arm(sample, "test") == "V3"


def test_phase_diagnostics_matches_distribution_and_preserves_rng():
    from native_vec_env import NativeVecEnv
    from shop_head import E_JOKER, G_PHASE_PACK, G_PHASE_SHOP, SELL_COL
    from slot_head import G_PHASE_HAND
    from v3_buffer import V3RolloutBuffer
    from v3_policy import V3Policy

    env = NativeVecEnv(
        ["TEST_DIAG0", "TEST_DIAG1"],
        honest_menu=True, discard_menu=True, actions=2304, max_steps=1000,
        shop_actions=True, obs_version="v3", reward_mode="v3", shop_visit_cap=30, joker_moves=True,
    )
    try:
        th.manual_seed(7)
        policy = V3Policy(env.observation_space, env.action_space, lambda _: 3e-4, slot_act="silu")
        buf = V3RolloutBuffer(4, env.observation_space, env.action_space, device="cpu", n_envs=2)
        obs = env.reset()
        # Craft 4 distinct top-level phase states across the 4 steps x 2 envs = 8 rows:
        # step 0: blind, step 1: hand + move, step 2: shop full-board + sell + move, step 3: pack
        for step in range(4):
            o = {k: np.zeros_like(v) for k, v in obs.items()}
            o["pending"][:, 0] = 1.0
            masks = np.zeros((2, 2304), dtype=bool)
            if step == 0:
                o["global"][:, v3t.G_PHASE_BLIND] = 1.0
                masks[:, :2] = True
            elif step == 1:
                o["global"][:, G_PHASE_HAND] = 1.0
                o["global"][:, 13] = 1.0
                o["global"][:, 15] = 8.0 / 15.0
                o["entity_counts"][:, 0] = 5.0
                o["v3"][:, 184] = 5.0 / 16.0
                o["menu"][:, 0] = 0.8
                masks[:, [0, 1, 2, 100]] = True
                o["move_refs"][:, 0] = [1.0, 100.0, 0.0, 0.0, 0.0]
            elif step == 2:
                o["global"][:, G_PHASE_SHOP] = 1.0
                o["entity_counts"][:, E_JOKER] = 5.0
                o["shop_base"][:, 0, SELL_COL] = 1.0
                o["shop_base"][:, 1, 0] = 1.0
                o["shop_refs"][:, 10, 0] = 1.0
                o["shop_refs"][:, 11, 0] = 2.0
                o["move_refs"][:, 0] = [1.0, 200.0, 0.0, 0.0, 0.0]
                masks[:, [10, 11, 200]] = True
            else:
                o["global"][:, G_PHASE_PACK] = 1.0
                o["shop_base"][:, 0, 0] = 1.0
                o["shop_base"][:, 1, 1] = 1.0
                o["shop_refs"][:, 20, 0] = 1.0
                o["shop_refs"][:, 21, 0] = 2.0
                masks[:, [20, 21]] = True
            buf.add(
                o,
                np.zeros((2, 1), dtype=np.int64),
                np.zeros(2, dtype=np.float32),
                np.zeros(2, dtype=np.float32),
                th.zeros(2),
                th.zeros(2),
                action_masks=masks,
            )

        assert buf.full and not buf.generator_ready

        py_state = random.getstate()
        np_state = np.random.get_state()
        th_state = th.get_rng_state().clone()

        diag = v3t.phase_diagnostics(policy, buf, max_rows=8)

        # Must not mutate generator_ready or any RNG state
        assert not buf.generator_ready
        assert random.getstate() == py_state
        assert np.array_equal(np.random.get_state()[1], np_state[1])
        assert th.equal(th.get_rng_state(), th_state)

        expected_keys = {
            "diag/h_blind", "diag/h_hand", "diag/h_shop", "diag/h_pack",
            "diag/p_move_hand", "diag/p_move_shop", "diag/p_sell_full_shop",
            "diag/p_joker_move_hand", "diag/p_joker_move_shop",
            "diag/p_jm_first", "diag/jm_entries_rollout",
            "diag/jm_logodds_sd_hand", "diag/jm_logodds_sd_shop",
            "diag/hand_lse_real",
        }
        assert expected_keys.issubset(set(diag.keys()))
        for k, v in diag.items():
            assert np.isfinite(v), f"{k} not finite: {v}"
            if k.startswith("diag/p_"):
                assert 0.0 <= v <= 1.0

        # Cross-check shop full-board sell probability directly against policy.get_distribution on row 4 (step 2, env 0)
        shop_obs = {
            k: th.as_tensor(
                np.pad(v[2:3, 0], ((0, 0), (0, 2304 - v.shape[-1]))) if k in buf._menu_prefix else v[2:3, 0],
                dtype=th.float32,
            )
            for k, v in buf.observations.items()
        }
        shop_mask = th.as_tensor(buf.action_masks[2:3, 0], dtype=th.bool)
        with th.no_grad():
            dist = policy.get_distribution(shop_obs, action_masks=shop_mask)
            probs = dist.distribution.probs[0]
        assert diag["diag/p_sell_full_shop"] == pytest.approx(float(probs[10]), abs=1e-5)
        assert diag["diag/p_move_shop"] == pytest.approx(float(probs[200]), abs=1e-5)

        # Tiny p_move (~1e-10) must NOT suffer FP32 1 - exp(...) cancellation to 0.0 (Astra blocker #2).
        with th.no_grad():
            policy.move_out.bias.fill_(-23.0)
        diag_tiny = v3t.phase_diagnostics(policy, buf, max_rows=8)
        with th.no_grad():
            probs_tiny = policy.get_distribution(shop_obs, action_masks=shop_mask).distribution.probs[0]
        assert diag_tiny["diag/p_move_shop"] > 0.0
        assert diag_tiny["diag/p_move_shop"] == pytest.approx(float(probs_tiny[200]), rel=1e-4)
    finally:
        env.close()


def make_fake_fork_job(
    tmp_path: Path, wrs, moves, lost_extras, h150s=(0.60, 0.58, 0.62),
    subs=(0.10, 0.11, 0.12), caps=(0, 0, 0), sells=(3.5, 3.6, 3.8), valid=True, stopped=False,
):
    batch = "jm_silu_200m_fork50m"
    run = "v3_fork50m_jm200_fork50m"
    eval_dir = tmp_path / f"run/eval/{run}_s1-3_{batch}_dev"
    eval_dir.mkdir(parents=True)
    if valid:
        eval_dir.with_suffix(".VALID").write_text("ok\n")
    log_dir = tmp_path / f"run/logs/{batch}"
    log_dir.mkdir(parents=True)
    if stopped:
        (log_dir / "guard.STOPPED").write_text("STOPPED: fidget\n")

    copies = {}
    blind_stats = {}
    for idx, k in enumerate((1, 2, 3)):
        name = f"{run}_s{k}"
        rdir = tmp_path / f"run/runs/jackdaw_1.3.0/{name}"
        rdir.mkdir(parents=True)
        (rdir / "final.zip").write_bytes(b"zip")
        lines = []
        for ts in (148_000_000, 150_000_000, 152_000_000, 196_000_000, 198_000_000, 200_000_000):
            lines.extend([
                "-----------------------------------------",
                f"|    total_timesteps   | {ts}      |",
                f"|    entropy_loss      | {-h150s[idx]:.4f}       |",
                f"|    substep_share     | {subs[idx]:.4f}       |",
                f"|    sells_per_game    | {sells[idx]:.3f}       |",
                "-----------------------------------------",
            ])
        (log_dir / f"{name}.log").write_text("\n".join(lines) + "\n")
        copies[name] = {
            "games": 1000,
            "win_rate": wrs[idx],
            "joker_moves": {"moves_per_game": moves[idx], "cap_hits_total": caps[idx]},
        }
        blind_stats[name] = {
            "lost_blinds": 600,
            "mean_lost_blind_extra_steps": lost_extras[idx],
            "max_lost_blind_extra_steps": lost_extras[idx] * 3.0,
            "beaten_blinds": 10000,
            "mean_beaten_blind_extra_steps": 0.2,
        }
    summary = {"copies": copies, "pooled": {"win_rate": sum(wrs) / 3.0}}
    return (lambda *_a, **_kw: summary), (lambda *_a, **_kw: blind_stats)


def test_gate_fork50m_verdicts_and_required_lost_blind_ceiling(tmp_path):
    gate = load_gate()

    # 1. Beats ent100 cleanly
    fn, bfn = make_fake_fork_job(tmp_path / "pass", wrs=(0.43, 0.41, 0.42), moves=(5.0, 4.5, 4.8), lost_extras=(2.0, 3.5, 1.5))
    out = tmp_path / "pass.json"
    assert gate.evaluate_gate(tmp_path / "pass", out, validated_summary_fn=fn, blind_stats_fn=bfn) == 0
    res = json.loads(out.read_text())
    assert res["verdict"] == "PASS_BEAT_ENT100"
    assert res["gates"]["G1b_lost_blind_extra_steps_lt_15"] is True

    # 2. Healthy but flat (below 39.90%)
    fn2, bfn2 = make_fake_fork_job(tmp_path / "flat", wrs=(0.40, 0.37, 0.41), moves=(4.0, 3.8, 4.2), lost_extras=(2.0, 3.0, 1.5))
    out2 = tmp_path / "flat.json"
    assert gate.evaluate_gate(tmp_path / "flat", out2, validated_summary_fn=fn2, blind_stats_fn=bfn2) == 2
    assert json.loads(out2.read_text())["verdict"] == "PASS_HEALTHY_FLAT"

    # 3. REQUIRED lost-blind stalling ceiling catches s3-style stalling even if cap_hits/g < 1.0, substep < 0.25, moves >= 1.0!
    fn3, bfn3 = make_fake_fork_job(tmp_path / "stall", wrs=(0.43, 0.42, 0.41), moves=(5.0, 4.5, 20.2), lost_extras=(2.0, 3.0, 48.5), subs=(0.10, 0.11, 0.20), caps=(5, 10, 500))
    out3 = tmp_path / "stall.json"
    assert gate.evaluate_gate(tmp_path / "stall", out3, validated_summary_fn=fn3, blind_stats_fn=bfn3) == 1
    res3 = json.loads(out3.read_text())
    assert res3["verdict"] == "FAIL"
    assert res3["gates"]["G1b_lost_blind_extra_steps_lt_15"] is False


def test_fork50m_launchers_invariants():
    rows = [line.split("\t") for line in (LAUNCHERS / "batches.tsv").read_text().strip().splitlines()]
    assert len(rows) == 1
    assert rows[0][1] == "jm_silu_200m_fork50m"
    assert "--ent-schedule piecewise --ent-knots 0:0.030,50000000:0.0175,200000000:0.005" in rows[0][5]
    train = (LAUNCHERS / "train_batch.sh").read_text()
    assert "ppo_50001746_steps.zip" in train
    assert "ppo_50007592_steps.zip" in train
    assert "ppo_50001470_steps.zip" in train
    assert "REFUSING TO OVERWRITE EXISTING RUN OR LOG" in train
    guard = (LAUNCHERS / "guard.sh").read_text()
    assert "sells_per_game" in guard
    assert "ALARM" in guard
    assert 's${k}_sell=${sg_k}' in guard
    prereg = (LAUNCHERS.parent / "prereg.md").read_text()
    assert "426cfd8643715cc81a6eba97465e51b4f807a6431441bca59e4d6b6577648d43" in prereg
