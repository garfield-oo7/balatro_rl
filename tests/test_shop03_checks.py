"""shop03 checks (first Rust campaign, plan step 3; shop03_plan.md "Stop rules"): the shop02 stop rules read relative to
the run's first record (a warm start's records begin at 1,001,472), ft01's update-health rule, and the inverse trunk
gate (fires if hand play did not move). Synthetic TensorBoard logs; engine-free."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import shop02_checks as sc  # noqa: E402

START = 1_001_472


def _tb(run_dir: Path, records: dict[str, list[tuple[int, float]]]) -> str:
    from torch.utils.tensorboard import SummaryWriter
    w = SummaryWriter(str(run_dir / "tb" / "ppo_1"))
    for tag, series in records.items():
        for step, v in series:
            w.add_scalar(tag, v, step)
    w.close()
    return str(run_dir)


def _warm_curve(blinds=11.5, late_blinds=None, length=90.0, kl=0.006, clip=0.03, late_kl=None):
    steps = range(START + 10_240, START + 1_000_001, 10_240)
    eps = [(s - START) / 90 for s in steps]
    late = lambda s: s - START > 300_000  # noqa: E731
    return {"balatro/mean_rounds_beaten": [(s, late_blinds if (late_blinds is not None and late(s)) else blinds) for s in steps],
            "run/agent_steps": [(s, length) for s in steps],
            "balatro/episodes": list(zip(steps, eps)),
            "balatro/truncations": [(s, 0.0) for s in steps],
            "train/approx_kl": [(s, late_kl if (late_kl is not None and late(s)) else kl) for s in steps],
            "train/clip_fraction": [(s, clip) for s in steps]}


def test_first_record_is_the_warm_start_step(tmp_path):
    run = _tb(tmp_path / "w", _warm_curve())
    assert sc.first_step(run) == START + 10_240


def test_stop_rules_read_the_reference_window_after_the_start(tmp_path):
    run = _tb(tmp_path / "w", _warm_curve())
    ok, info = sc.stop(run, START + 250_000, start=START)
    assert ok and info["blinds_ref"] == 11.5 and info["start"] == START
    run2 = _tb(tmp_path / "c", _warm_curve(late_blinds=9.5))        # 2.0 below its own reference
    ok, info = sc.stop(run2, START + 500_000, start=START)
    assert not ok and any(f.startswith("S1") for f in info["fired"])


def test_stop_without_start_on_a_warm_start_is_a_broken_check_not_a_pass(tmp_path):
    run = _tb(tmp_path / "w", _warm_curve())
    try:
        sc.stop(run, START + 250_000)
    except SystemExit as e:
        assert "missing records" in str(e)
    else:
        raise AssertionError("absolute reference window must not silently pass on a warm start")


def _sidecar(run_dir: Path, step: int, kl: list[float], clip: float = 0.03) -> str:
    """A milestone sidecar as the trainer writes it: [n_updates, num_timesteps, approx_kl, clip_fraction] per update."""
    (run_dir / "ckpt").mkdir(parents=True, exist_ok=True)
    ups = [[i, step - (len(kl) - i) * 2560, k, clip] for i, k in enumerate(kl, 1)]
    (run_dir / "ckpt" / f"ppo_{step}_steps.json").write_text(json.dumps({"milestone": step, "updates": ups}))
    return str(run_dir)


def test_update_health_passes_a_calm_run_and_fires_on_kl_or_clip(tmp_path):
    ok, info = sc.health(_sidecar(tmp_path / "a", START + 250_000, [0.006] * 30), START + 250_000, START)
    assert ok and info["approx_kl"] == 0.006 and info["n_updates"] == 12
    ok, info = sc.health(_sidecar(tmp_path / "b", START + 400_000, [0.006] * 20 + [0.03] * 12), START + 400_000, START)
    assert not ok and any("approx_kl" in f for f in info["fired"])
    ok, info = sc.health(_sidecar(tmp_path / "c", START + 250_000, [0.006] * 12, clip=0.2), START + 250_000, START)
    assert not ok and any("clip" in f for f in info["fired"])


def test_update_health_applies_in_the_first_500k_only(tmp_path):
    ok, info = sc.health(_sidecar(tmp_path / "b", START + 750_000, [0.03] * 12), START + 750_000, START)
    assert ok and info["applies"] is False


def test_health_reads_the_last_update_from_the_sidecar_and_never_passes_on_too_few(tmp_path):
    """Sol r2 finding 2: the last update before the checkpoint must count, recoveries included; a sidecar that is
    missing or holds fewer than 12 updates is a broken check (SystemExit), never a pass."""
    ok, info = sc.health(_sidecar(tmp_path / "a", START + 500_000, [0.005] * 11 + [0.30]), START + 500_000, START)
    assert not ok and info["approx_kl"] > 0.02
    for run, kl in (("short", [0.005] * 11), ("none", None)):
        d = tmp_path / run
        if kl is not None:
            _sidecar(d, START + 500_000, kl)
        try:
            sc.health(str(d), START + 500_000, START)
        except SystemExit:
            continue
        raise AssertionError(f"{run}: must be a broken check")


def test_s3_counts_first_rollout_truncations_and_a_restart_without_a_drop(tmp_path):
    """Sol r1 finding 5: with the trainer's zero record at each process start, early truncations count and a new
    process whose first count is higher than the old one's last is still seen as a restart."""
    assert sc.increase([(START, 0), (START + 2560, 20), (START + 5120, 20)], START, START + 250_000) == 20
    assert sc.increase([(START + 249_000, 1), (START + 250_000, 0), (START + 252_000, 2)],
                       START + 250_000, START + 500_000) == 2


def _zips(tmp_path, move_trunk: bool):
    """Two checkpoints of a small ShopHeadPolicy-shaped state dict: B = A with the value branch moved, and the trunk
    moved too if move_trunk."""
    import torch
    a = {"mlp_extractor.policy_net.0.weight": torch.zeros(3, 3), "action_net.weight": torch.zeros(2, 3),
         "mlp_extractor.value_net.0.weight": torch.zeros(3, 3), "shop_out.weight": torch.zeros(1, 3)}
    b = {k: v.clone() for k, v in a.items()}
    b["mlp_extractor.value_net.0.weight"] += 1
    if move_trunk:
        b["action_net.weight"] += 1e-4
    return a, b


def test_inverse_trunk_gate_fires_on_a_silent_freeze_and_passes_when_hand_play_moved(tmp_path):
    a, b = _zips(tmp_path, move_trunk=False)
    ok, info = sc.untrunk_dicts(a, b)
    assert not ok and info["moved_trunk"] == []
    a, b = _zips(tmp_path, move_trunk=True)
    ok, info = sc.untrunk_dicts(a, b)
    assert ok and info["moved_trunk"] == ["action_net.weight"]
