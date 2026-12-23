"""Tests for Option A1 (`--jm-ent-move`): decoupled MoveJoker entropy tax across PyTorch, Metal FP32, Metal NA, CLI & resume."""
from __future__ import annotations

import copy
import math
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
import torch as th

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

import test_v3_jm_heff as thf  # noqa: E402
import test_v3_joker_moves as tjm  # noqa: E402
import train_ppo_baseline as tpb  # noqa: E402
import v3_eval  # noqa: E402
import v3_metal_train  # noqa: E402
import v3_mps  # noqa: E402
import v3_policy  # noqa: E402
import v3_train as v3t  # noqa: E402

needs_metal = pytest.mark.skipif(not v3_metal_train.metal_train_available(check_env=False), reason="requires Metal 4 trainer")


@pytest.mark.parametrize("pm", [0.0, 0.2, 0.95, 0.999999])
@pytest.mark.parametrize("scale", [0.0, 0.5, 1.0, 3.0])
def test_decoupled_heff_gradcheck_and_closed_form(pm: float, scale: float):
    z, legal, real = thf._row(pm)
    z.requires_grad_(True)
    f = lambda x: v3_policy._jm_effective_entropy(x, legal, real, move_tax_scale=scale)  # noqa: E731
    assert th.autograd.gradcheck(f, (z,))
    h = f(z)
    h.sum().backward()
    with th.no_grad():
        p = th.softmax(z.masked_fill(~legal, -float("inf")), -1)[0]
        p_m = float(p[8]) if pm > 0 else 0.0
        q = th.softmax(z[0, :8], 0)
        h_real = float(-(q * q.log()).sum())
        want_h = (1.0 - scale * p_m) * h_real
        assert math.isclose(float(h), want_h, rel_tol=1e-11, abs_tol=1e-14)
        g_real = -scale * p[:8] * (q.log() + (1.0 - p_m) * h_real) - (1.0 - scale) * q * (q.log() + h_real)
        assert th.allclose(z.grad[0, :8], g_real, rtol=1e-9, atol=1e-15)
        tol = max(1e-9, 16 * 2.0**-52 / max(1.0 - p_m, 1e-12))
        assert math.isclose(float(z.grad[0, 8]), -scale * p_m * (1.0 - p_m) * h_real, rel_tol=tol, abs_tol=1e-15)
        assert abs(float(z.grad.sum())) < 1e-11
        assert float(z.grad[0, 9:].abs().max()) == 0.0


@pytest.mark.parametrize("scale", [0.0, 0.5, 3.0])
def test_decoupled_heff_saturated_and_substep_finite(scale: float):
    z, legal, real = thf._row(0.5, th.float32)
    z = z.detach().clone()
    z[0, 8] = 2000.0
    z.requires_grad_(True)
    h = v3_policy._jm_effective_entropy(z, legal, real, move_tax_scale=scale)
    h.sum().backward()
    with th.no_grad():
        q = th.softmax(z[0, :8], 0)
        h_real = float(-(q * q.log()).sum())
    assert math.isclose(float(h.detach()), (1.0 - scale) * h_real, rel_tol=1e-5, abs_tol=1e-6)
    assert th.isfinite(z.grad).all()
    assert float(z.grad[0, 8]) == 0.0

    z_sub = th.full((1, 12), -1e4, requires_grad=True)
    h_sub = v3_policy._jm_effective_entropy(z_sub, th.ones(1, 12, dtype=th.bool), th.zeros(1, 12, dtype=th.bool), move_tax_scale=scale)
    h_sub.sum().backward()
    assert float(h_sub.detach()) == 0.0
    assert th.isfinite(z_sub.grad).all() and float(z_sub.grad.abs().max()) == 0.0


@pytest.fixture(scope="module")
def rollout():
    buf, obs, masks = tjm._collect_diverse_rollout(n_steps=48, n_envs=2)
    return thf._swap_flat(buf), obs, masks


@needs_metal
@pytest.mark.parametrize("act", ["tanh", "silu"])
@pytest.mark.parametrize("scale", [0.0, 0.5, 3.0])
@pytest.mark.parametrize("move_bias", [8.0, 200.0])
@pytest.mark.parametrize("target_kl", [None, 1e9])
def test_decoupled_metal_fp32_and_na_match_cpu(rollout, act, scale, move_bias, target_kl):
    """Exact CPU vs Metal FP32 (fused & unfused) vs Metal NA parity for decoupled MoveJoker tax."""
    buf, _, _ = rollout
    pol_cpu = thf._jm_policy(act, 47, move_bias)
    pol_cpu._jm_ent_move_scale = scale
    pol_mtl = copy.deepcopy(pol_cpu)
    pol_na = copy.deepcopy(pol_cpu)
    total = buf.buffer_size * buf.n_envs
    np.random.seed(7777)
    perms = [np.random.permutation(total).astype(np.int32) for _ in range(2)]
    kw = dict(clip_range=0.2, ent_coef=0.02, vf_coef=0.5, max_grad_norm=0.5)
    cpu_stats = tjm._run_cpu_ppo_epochs(pol_cpu, buf, perms, batch_size=32, **kw)
    res = {}
    for name, pol, na in (("fp32", pol_mtl, False), ("na", pol_na, True)):
        tr = v3_metal_train.V3MetalTrainer(pol, fast_tanh=na, metal_na=na)
        np.random.seed(7777)
        res[name] = tr.train_epochs(
            buf, batch_size=32, n_epochs=2, clip_range_vf=None, normalize_advantage=True,
            target_kl=target_kl, jm_move_scale=scale, **kw,
        )
        tr.sync_weights_to_cpu()
    for i, cs in enumerate(cpu_stats):
        tol = 1e-5 if i == 0 else max(1e-5, 1e-5 * max(1.0, scale))
        for key, ck in (("entropy_losses", "ent_loss"), ("pg_losses", "pg_loss"), ("value_losses", "vf_loss")):
            assert math.isclose(res["fp32"][key][i], cs[ck], rel_tol=tol, abs_tol=tol), (act, scale, move_bias, key, i)
    for (n, pc), (_, pm), (_, pn) in zip(pol_cpu.named_parameters(), pol_mtl.named_parameters(), pol_na.named_parameters()):
        assert th.isfinite(pm).all() and th.isfinite(pn).all(), n
        d = float((pc.detach() - pm.detach()).abs().max())
        assert d < 1e-5, f"{act} scale={scale} bias={move_bias} tkl={target_kl}: CPU vs Metal FP32 {n} {d}"
        d_na = float((pm.detach() - pn.detach()).abs().max())
        assert d_na < 1e-4, f"{act} scale={scale} bias={move_bias} tkl={target_kl}: FP32 vs NA {n} {d_na}"


@needs_metal
@pytest.mark.parametrize("scale", [0.5, 1.0, 3.0])
def test_mps_hybrid_trainer_forwards_jm_move_scale(rollout, monkeypatch, scale: float):
    """V3MPSHybridTrainer (used by BALATRO_MPS_HYBRID=1 + BALATRO_METAL_TRAIN=1) accepts and forwards jm_move_scale."""
    monkeypatch.setenv("BALATRO_METAL_TRAIN", "1")
    monkeypatch.setenv("BALATRO_METAL_NA", "0")
    monkeypatch.setenv("BALATRO_METAL_FAST_TANH", "0")
    monkeypatch.setenv("BALATRO_METAL_FAST_SILU", "0")
    buf, _, _ = rollout
    pol_cpu = thf._jm_policy("silu", 53, 8.0)
    pol_cpu._jm_ent_move_scale = scale
    pol_hyb = copy.deepcopy(pol_cpu)
    assert v3_mps.can_use_mps_hybrid(pol_hyb, buf)
    total = buf.buffer_size * buf.n_envs
    np.random.seed(8888)
    perms = [np.random.permutation(total).astype(np.int32) for _ in range(2)]
    kw = dict(clip_range=0.2, ent_coef=0.02, vf_coef=0.5, max_grad_norm=0.5)
    cpu_stats = tjm._run_cpu_ppo_epochs(pol_cpu, buf, perms, batch_size=32, **kw)
    tr = v3_mps.V3MPSHybridTrainer(pol_hyb, batch_size=32)
    np.random.seed(8888)
    res = tr.train_epochs(
        buf, batch_size=32, n_epochs=2, clip_range_vf=None, normalize_advantage=True,
        target_kl=None, jm_move_scale=scale, **kw,
    )
    tr.sync_weights_to_cpu()
    for i, cs in enumerate(cpu_stats):
        tol = 1e-5 if i == 0 else max(1e-5, 1e-5 * max(1.0, scale))
        for key, ck in (("entropy_losses", "ent_loss"), ("pg_losses", "pg_loss"), ("value_losses", "vf_loss")):
            assert math.isclose(res[key][i], cs[ck], rel_tol=tol, abs_tol=tol), (scale, key, i)
    for (n, pc), (_, ph) in zip(pol_cpu.named_parameters(), pol_hyb.named_parameters()):
        d = float((pc.detach() - ph.detach()).abs().max())
        assert d < 1e-5, f"Hybrid vs CPU scale={scale} {n}: {d}"


def test_schedules_cli_resume_and_eval_for_jm_ent_move(capsys):
    base = [
        "--policy", "v3", "--native", "--discard-menu", "--shop-actions", "--seed-in-prefix",
        "--obs-version", "v3", "--n-envs", "2", "--n-steps", "64", "--batch-size", "64",
        "--lr", "0.0003", "--lr-schedule", "linear", "--lr-final", "3e-05", "--schedule-steps", "200000000",
        "--ent-coef", "0.03", "--ent-schedule", "linear", "--ent-final", "0.005",
        "--joker-moves", "--slot-act", "silu",
    ]
    p = tpb.build_parser()
    args = p.parse_args([*base, "--jm-ent-move", "0.015"])
    tpb.check_args(p, args)
    sched = v3t.schedules_of(args)
    assert sched.ent_move == pytest.approx(0.015)
    assert sched.jm_move_scale_at(0) == pytest.approx(0.5)
    assert sched.jm_move_scale_at(200_000_000) == pytest.approx(3.0)
    assert sched.config()["ent_move"] == pytest.approx(0.015)

    # Absent omits ent_move from config() for backward compatibility
    args_off = p.parse_args(base)
    assert "ent_move" not in v3t.schedules_of(args_off).config()
    assert v3t.schedules_of(args_off).jm_move_scale_at(0) == 1.0

    # Refuses negative or without --joker-moves or with ent_final=0
    with pytest.raises(SystemExit):
        tpb.check_args(p, p.parse_args([*base, "--jm-ent-move", "-0.01"]))
    assert ">= 0" in capsys.readouterr().err

    with pytest.raises(SystemExit):
        tpb.check_args(p, p.parse_args([*[x for x in base if x != "--joker-moves"], "--jm-ent-move", "0.015"]))
    assert "requires --joker-moves" in capsys.readouterr().err

    with pytest.raises(SystemExit):
        tpb.check_args(p, p.parse_args([
            "--policy", "v3", "--native", "--discard-menu", "--shop-actions", "--seed-in-prefix",
            "--obs-version", "v3", "--n-envs", "2", "--n-steps", "64", "--batch-size", "64",
            "--ent-coef", "0.03", "--ent-schedule", "linear", "--ent-final", "0.0", "--schedule-steps", "1000",
            "--joker-moves", "--jm-ent-move", "0.015",
        ]))
    assert "positive --ent-coef" in capsys.readouterr().err

    # Refuses non-finite entropy endpoints and FP32-overflowing jm_ent_move / ent_coef scales
    for bad_extra, needle in (
        (["--ent-coef", "inf"], "--ent-coef must be finite"),
        (["--ent-final", "nan"], "--ent-final must be finite"),
        (["--jm-ent-move", "1e38"], "overflows safe FP32 scale"),
        (["--jm-ent-move", "nan"], "--jm-ent-move must be finite"),
    ):
        cmd = [x for x in base]
        if "--ent-coef" in bad_extra:
            i = cmd.index("--ent-coef")
            cmd[i + 1] = bad_extra[1]
        elif "--ent-final" in bad_extra:
            i = cmd.index("--ent-final")
            cmd[i + 1] = bad_extra[1]
        else:
            cmd.extend(bad_extra)
        if "--jm-ent-move" not in cmd:
            cmd.extend(["--jm-ent-move", "0.015"])
        with pytest.raises(SystemExit):
            tpb.check_args(p, p.parse_args(cmd))
        assert needle in capsys.readouterr().err

    # Resume refuses mismatched joker_moves_ent_move
    old_man = {"v3": {"joker_moves_ent_mode": "weighted_real", "joker_moves_ent_move": 0.015}}
    with pytest.raises(SystemExit):
        tpb.check_resume_jm_ent_mode(p, args_off, old_man)
    assert "joker_moves_ent_move" in capsys.readouterr().err

    # v3_eval admits jm_ent_move
    assert "jm_ent_move" in v3_eval.TRAIN_ARGS


def test_option_a1_launchers_and_gate(tmp_path):
    import importlib.util
    import json

    launchers = ROOT / "notes/decisions/v3/jm_silu_ent_move/launchers"
    rows = [line.split("\t") for line in (launchers / "batches.tsv").read_text().strip().splitlines()]
    assert len(rows) == 1
    assert rows[0][1] == "jm_silu_200m_entmv015"
    assert "--jm-ent-move 0.015" in rows[0][5]
    assert "--ent-coef 0.030 --ent-schedule linear --ent-final 0.005" in rows[0][5]

    spec = importlib.util.spec_from_file_location("ent_move_gate", launchers / "gate_ent_move.py")
    gate = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(gate)

    batch, run = "jm_silu_200m_entmv015", "v3_entmv_jm200_entmv015"
    eval_dir = tmp_path / f"run/eval/{run}_s1-3_{batch}_dev"
    eval_dir.mkdir(parents=True)
    eval_dir.with_suffix(".VALID").write_text("ok\n")
    log_dir = tmp_path / f"run/logs/{batch}"
    log_dir.mkdir(parents=True)
    copies, bstats = {}, {}
    for k, wr in ((1, 0.43), (2, 0.41), (3, 0.42)):
        nm = f"{run}_s{k}"
        rd = tmp_path / f"run/runs/jackdaw_1.3.0/{nm}"
        rd.mkdir(parents=True)
        (rd / "final.zip").write_bytes(b"zip")
        (log_dir / f"{nm}.log").write_text(
            "----\n| total_timesteps | 150000000 |\n| entropy_loss | -0.60 |\n| substep_share | 0.10 |\n| sells_per_game | 4.0 |\n----\n"
        )
        copies[nm] = {"games": 1000, "win_rate": wr, "joker_moves": {"moves_per_game": 5.0, "cap_hits_total": 1}}
        bstats[nm] = {"lost_blinds": 580, "mean_lost_blind_extra_steps": 1.2, "max_lost_blind_extra_steps": 9.0}
    out = tmp_path / "gate.json"
    rc = gate.evaluate_gate(
        tmp_path, out,
        validated_summary_fn=lambda *_a, **_kw: {"copies": copies, "pooled": {"win_rate": 0.42}},
        blind_stats_fn=lambda *_a, **_kw: bstats,
    )
    assert rc == 0
    assert json.loads(out.read_text())["verdict"] == "PASS_NEW_RECORD"

    # Regression for Blocker 3: second recovery (.resume.TIMESTAMP.log) must be sorted AFTER .resume.log
    s1_base = log_dir / f"{run}_s1.log"
    s1_r1 = log_dir / f"{run}_s1.resume.log"
    s1_r2 = log_dir / f"{run}_s1.resume.20261224T010203Z.log"
    s1_base.write_text("".join(
        f"----\n| total_timesteps | {t} |\n| substep_share | 0.08 |\n| sells_per_game | 4.0 |\n----\n"
        for t in (10_000_000, 20_000_000, 50_000_000, 58_000_000)
    ))
    s1_r1.write_text("".join(
        f"----\n| total_timesteps | {t} |\n| substep_share | 0.11 |\n| sells_per_game | 4.0 |\n----\n"
        for t in (57_000_000, 80_000_000, 100_000_000, 110_000_000, 120_000_000)
    ))
    s1_r2.write_text("".join(
        f"----\n| total_timesteps | {t} |\n| substep_share | 0.31 |\n| sells_per_game | 4.0 |\n----\n"
        for t in (119_000_000, 140_000_000, 160_000_000, 180_000_000, 200_000_000)
    ))
    m_s1 = gate.parse_log_metrics(s1_base)
    assert m_s1["last5_substep_share"] == pytest.approx(0.31)
    rc_fail = gate.evaluate_gate(
        tmp_path, out,
        validated_summary_fn=lambda *_a, **_kw: {"copies": copies, "pooled": {"win_rate": 0.42}},
        blind_stats_fn=lambda *_a, **_kw: bstats,
    )
    assert rc_fail == 1
    assert json.loads(out.read_text())["verdict"] == "FAIL"


def test_train_batch_sh_bash32_recipe_args_and_guard_stop_preservation(tmp_path):
    """Blocker 2 & 4 regressions: Bash 3.2 empty RES_ARGS works under set -u, and guard.STOPPED is never erased."""
    launchers = ROOT / "notes/decisions/v3/jm_silu_ent_move/launchers"
    script_src = (launchers / "train_batch.sh").read_text()
    # Extract recipe_args definition and exercise it directly under system /bin/bash with set -u
    start = script_src.index("recipe_args() {")
    end = script_src.index("\n}\n", start) + 3
    fn_src = script_src[start:end]
    extra = (launchers / "batches.tsv").read_text().strip().split("\t")[5]

    for mode in ("full", "smoke"):
        cmd = (
            f"set -u\nMODE={mode}\nRUN=v3_entmv_jm200_entmv015\nSTEPS=200000000\nLOG_INT=10\n"
            f"EXTRA='{extra}'\n{fn_src}\nrecipe_args 1\n"
        )
        proc = subprocess.run(["/bin/bash", "-c", cmd], capture_output=True, text=True, check=False)
        assert proc.returncode == 0, proc.stderr
        tokens = proc.stdout.strip().splitlines()
        assert "--jm-ent-move" in tokens and "0.015" in tokens
        assert "--resume" not in tokens

    # Exercise guard.STOPPED refusal in a sandboxed copy of train_batch.sh
    jdir = tmp_path / "job"
    (jdir / "run/logs/jm_silu_200m_entmv015").mkdir(parents=True)
    (jdir / "batches.tsv").write_text((launchers / "batches.tsv").read_text())
    patched = script_src.replace(
        "J=/Users/garfield007/personal_projects/balatro_rl/jobs/v3_jm_silu_ent_move",
        f"J={jdir}",
    )
    tb = jdir / "train_batch.sh"
    tb.write_text(patched)
    guard_stop = jdir / "run/logs/jm_silu_200m_entmv015/guard.STOPPED"
    guard_stop.write_text("swap_growth_test\n")
    proc = subprocess.run(["/bin/bash", str(tb), "jm_silu_200m_entmv015", "resume"], capture_output=True, text=True)
    assert proc.returncode == 5, proc.stderr
    assert guard_stop.is_file(), "guard.STOPPED must NOT be deleted without explicit ALLOW_GUARD_RECOVERY=1"
