"""Unit, CLI, resume, and v3_eval whitelist tests for --ent-schedule-steps."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import train_ppo_baseline as tpb  # noqa: E402
import v3_eval  # noqa: E402
import v3_train as v3t  # noqa: E402


def test_schedules_decoupled_ent_steps_and_backward_compat():
    # Default: ent_steps omitted -> follows steps, and config() omits ent_steps for backwards parity.
    s_default = v3t.Schedules(lr=3e-4, lr_kind="linear", lr_final=3e-5,
                              ent=0.03, ent_kind="linear", ent_final=0.005, steps=200_000_000)
    assert s_default.ent_at(100_000_000) == pytest.approx(0.0175)
    assert "ent_steps" not in s_default.config()

    # Decoupled: lr decays over 300M, ent decays over 100M then holds at 0.005 through 300M.
    s = v3t.Schedules(lr=3e-4, lr_kind="linear", lr_final=3e-5,
                      ent=0.03, ent_kind="linear", ent_final=0.005,
                      steps=300_000_000, ent_steps=100_000_000)
    assert s.ent_at(0) == pytest.approx(0.03)
    assert s.ent_at(50_000_000) == pytest.approx(0.0175)
    assert s.ent_at(100_000_000) == pytest.approx(0.005)
    assert s.ent_at(200_000_000) == pytest.approx(0.005)
    assert s.ent_at(300_000_000) == pytest.approx(0.005)
    assert s.lr_at(0) == pytest.approx(3e-4)
    assert s.lr_at(100_000_000) == pytest.approx(2.1e-4)
    assert s.lr_at(200_000_000) == pytest.approx(1.2e-4)
    assert s.lr_at(300_000_000) == pytest.approx(3e-5)
    assert s.config()["ent_steps"] == 100_000_000
    assert s.config()["steps"] == 300_000_000


def test_cli_validation_and_schedules_of(capsys):
    base = ["--policy", "v3", "--native", "--discard-menu", "--shop-actions", "--seed-in-prefix",
            "--obs-version", "v3", "--n-envs", "2", "--n-steps", "64", "--batch-size", "64"]
    p = tpb.build_parser()

    # Absent in old arg lists
    old = p.parse_args(["--native", "--discard-menu", "--shop-actions", "--obs-version", "v2"])
    assert "ent_schedule_steps" not in vars(old)

    # Refused without --policy v3
    with pytest.raises(SystemExit):
        args = p.parse_args(["--native", "--discard-menu", "--shop-actions", "--obs-version", "v2",
                             "--ent-schedule-steps", "1000"])
        tpb.check_args(p, args)
    assert "need --policy v3" in capsys.readouterr().err

    # Refused when --ent-schedule is constant (absent)
    with pytest.raises(SystemExit):
        args = p.parse_args([*base, "--ent-schedule-steps", "1000"])
        tpb.check_args(p, args)
    assert "non-constant --ent-schedule" in capsys.readouterr().err

    # Refused when <= 0
    for bad in ("0", "-100"):
        with pytest.raises(SystemExit):
            args = p.parse_args([*base, "--ent-schedule", "linear", "--ent-final", "0.005",
                                 "--ent-schedule-steps", bad])
            tpb.check_args(p, args)
        assert "must be > 0" in capsys.readouterr().err

    # Valid decoupled LR (300M) + ent (100M)
    args = p.parse_args([*base, "--lr", "0.0003", "--lr-schedule", "linear", "--lr-final", "3e-05",
                         "--ent-coef", "0.03", "--ent-schedule", "linear", "--ent-final", "0.005",
                         "--schedule-steps", "300000000", "--ent-schedule-steps", "100000000"])
    tpb.check_args(p, args)
    sched = v3t.schedules_of(args)
    assert sched.steps == 300_000_000
    assert sched.ent_steps == 100_000_000
    assert sched.ent_at(100_000_000) == pytest.approx(0.005)
    assert sched.lr_at(100_000_000) == pytest.approx(2.1e-4)

    # Valid with constant LR and only --ent-schedule-steps (no --schedule-steps needed)
    args_ent_only = p.parse_args([*base, "--ent-coef", "0.03", "--ent-schedule", "linear", "--ent-final", "0.005",
                                  "--ent-schedule-steps", "100000000"])
    tpb.check_args(p, args_ent_only)
    assert v3t.schedules_of(args_ent_only).ent_at(100_000_000) == pytest.approx(0.005)


def test_resume_refuses_changed_ent_schedule_steps(capsys):
    base = ["--policy", "v3", "--native", "--discard-menu", "--shop-actions", "--seed-in-prefix",
            "--obs-version", "v3", "--n-envs", "2", "--n-steps", "64", "--batch-size", "64",
            "--lr", "0.0003", "--lr-schedule", "linear", "--lr-final", "3e-05",
            "--ent-coef", "0.03", "--ent-schedule", "linear", "--ent-final", "0.005",
            "--schedule-steps", "200000000"]
    p = tpb.build_parser()
    a1 = p.parse_args([*base, "--ent-schedule-steps", "100000000"])
    a2 = p.parse_args([*base, "--ent-schedule-steps", "150000000"])
    old_man = {"args": vars(a1), "engine": {}}
    with pytest.raises(SystemExit):
        tpb.check_resume_v3(p, a2, old_man)
    assert "ent_schedule_steps" in capsys.readouterr().err


def test_v3_eval_whitelists_ent_schedule_steps():
    assert "ent_schedule_steps" in v3_eval.TRAIN_ARGS
    sample = {
        "obs_version": "v3", "reward": "v3", "shop_visit_cap": 30, "max_steps": 1000, "actions": 2304,
        "discard_menu": True, "shop_actions": True, "native": True, "joker_moves": True,
        "honest_menu": True, "slot_act": "silu", "jm_substep_gamma": 0.997, "jm_substep_lambda": 0.95,
        "lr_schedule": "linear", "lr_final": 3e-05, "ent_schedule": "linear", "ent_final": 0.005,
        "schedule_steps": 300000000, "ent_schedule_steps": 100000000,
    }
    assert v3_eval.manifest_arm(sample, "test") == "V3"
