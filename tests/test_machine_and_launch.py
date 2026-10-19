"""The two-machine setup (audit of 19 Oct 2026): worker defaults follow the machine, the learner stays on
the CPU, and the forkserver preloads SB3's worker module so env workers share torch's pages."""
from __future__ import annotations

import multiprocessing as mp
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import machine  # noqa: E402
import train_ppo_baseline as tpb  # noqa: E402


def test_recommended_workers_is_within_the_machine():
    n = machine.recommended_workers()
    assert 1 <= n <= max(1, machine.physical_cores())
    assert machine.physical_cores() <= (os.cpu_count() or 1)
    assert machine.available_memory_gb() > 0


def test_resolve_workers_keeps_an_explicit_request(capsys):
    assert machine.resolve_workers(3) == 3
    assert "using 3 workers" in capsys.readouterr().out
    assert machine.resolve_workers(None) == machine.recommended_workers()


def test_learner_device_defaults_to_cpu():
    """SB3's 'auto' would pick the Linux box's GPU; the history is CPU-only on both machines."""
    args = tpb.build_parser().parse_args([])
    assert args.device == "cpu"
    assert tpb.build_parser().parse_args(["--device", "cuda"]).device == "cuda"


@pytest.mark.skipif("forkserver" not in mp.get_all_start_methods(), reason="no forkserver on this platform")
def test_forkserver_preload_names_sb3_worker_module_and_main():
    from multiprocessing import forkserver
    tpb.preload_forkserver()
    assert set(tpb.FORKSERVER_PRELOAD) <= set(forkserver._forkserver._preload_modules)  # noqa: SLF001
    assert "__main__" in tpb.FORKSERVER_PRELOAD and "stable_baselines3.common.vec_env.subproc_vec_env" in tpb.FORKSERVER_PRELOAD


def test_run_manifest_records_what_changes_the_trajectory():
    """Training-process audit: every run writes a manifest, not only --shop runs, with the non-flag
    settings that change a trajectory (device, threads, VecEnv kind, enumeration cache, versions)."""
    args = tpb.build_parser().parse_args(["--subproc", "--torch-threads", "1"])
    m = tpb.run_manifest(args)
    for key in ("args", "git_commit", "jackdaw_commit", "device", "torch_threads", "vec_env", "fast_enum", "torch", "python", "platform"):
        assert key in m, key
    assert m["device"] == "cpu" and m["torch_threads"] == 1 and m["vec_env"] == "SubprocVecEnv"
    assert "shop_arm" not in m
