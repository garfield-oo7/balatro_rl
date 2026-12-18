"""What this machine can run: physical cores, available memory, and a worker count for the panel scripts.

The panel and analysis scripts (scripted_shop.py, reevaluate.py, baselines.py, shop_sample_size.py) start
one process per --workers, and each holds torch plus a model: 645 MB peak PSS measured on the Linux box
(evaluate.py, run07_s1, honest menu, 19 Oct 2026). Their old defaults, 8 and 12, were sized for the MacBook
(15 cores, 24 GB). On the Linux box (8 cores / 16 threads, 14 GB, about 5 GB taken by the desktop) 12 such
workers next to other programs filled the swap (run08 decision log, incident rows of 19 Oct 2026).

recommended_workers() = min(physical cores, (available memory - reserve) / per-worker), at least 1. It is a
wall-clock choice only: every script's results are the same for any worker count (the panel is seed-paired
and each seed is played by one process). Pass --workers to override. Run this file to print the readout:

    .balatro/bin/python scripts/machine.py
"""
from __future__ import annotations

import os
import platform
import subprocess

PER_WORKER_GB = 0.75      # torch + one model + one env, with headroom over the 645 MB measured
RESERVE_GB = 1.5          # left for the desktop, the parent process and the page cache


def cap_torch_threads(n: int) -> None:
    """ProcessPoolExecutor initializer for the panel scripts (--worker-threads, shop02 Q7): cap Apple Accelerate
    (VECLIB_MAXIMUM_THREADS), OpenMP and PyTorch intra-op threads in each worker; 0 leaves defaults."""
    if n > 0:
        s = str(n)
        os.environ.setdefault("VECLIB_MAXIMUM_THREADS", s)
        os.environ.setdefault("OMP_NUM_THREADS", s)
        import torch
        torch.set_num_threads(n)


def physical_cores() -> int:
    """Physical cores (hyper-threads do not help: every worker is a busy Python interpreter)."""
    try:
        if platform.system() == "Darwin":
            return int(subprocess.run(["sysctl", "-n", "hw.physicalcpu"], capture_output=True, text=True, check=True).stdout)
        cores: set[tuple[str, str]] = set()
        pid = "0"
        with open("/proc/cpuinfo") as f:
            for line in f:
                if line.startswith("physical id"):
                    pid = line.split(":", 1)[1].strip()
                elif line.startswith("core id"):
                    cores.add((pid, line.split(":", 1)[1].strip()))
        if cores:
            return len(cores)
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    return max(1, (os.cpu_count() or 2) // 2)


def available_memory_gb() -> float:
    """Memory free for new processes right now (Linux MemAvailable; macOS free + inactive + speculative pages)."""
    try:
        if platform.system() == "Darwin":
            page = int(subprocess.run(["sysctl", "-n", "hw.pagesize"], capture_output=True, text=True, check=True).stdout)
            pages = 0
            for line in subprocess.run(["vm_stat"], capture_output=True, text=True, check=True).stdout.splitlines():
                key = line.split(":")[0].strip()
                if key in ("Pages free", "Pages inactive", "Pages speculative"):
                    pages += int(line.split(":")[1].strip().rstrip("."))
            return pages * page / 2**30
        with open("/proc/meminfo") as f:
            for line in f:
                if line.startswith("MemAvailable:"):
                    return int(line.split()[1]) / 2**20
    except (OSError, ValueError, subprocess.SubprocessError, IndexError):
        pass
    return 4.0


def total_memory_gb() -> float:
    try:
        if platform.system() == "Darwin":
            return int(subprocess.run(["sysctl", "-n", "hw.memsize"], capture_output=True, text=True, check=True).stdout) / 2**30
        with open("/proc/meminfo") as f:
            for line in f:
                if line.startswith("MemTotal:"):
                    return int(line.split()[1]) / 2**20
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    return 0.0


def recommended_workers(per_worker_gb: float = PER_WORKER_GB, reserve_gb: float = RESERVE_GB) -> int:
    by_memory = int((available_memory_gb() - reserve_gb) // per_worker_gb)
    return max(1, min(physical_cores(), by_memory))


def summary() -> str:
    return (f"{platform.system()} {platform.machine()}, {physical_cores()} physical cores ({os.cpu_count()} threads), "
            f"{total_memory_gb():.1f} GB total, {available_memory_gb():.1f} GB available -> {recommended_workers()} workers")


def resolve_workers(requested: int | None, label: str = "workers") -> int:
    """The --workers default: the machine's recommendation, printed so the log says what ran."""
    n = requested if requested else recommended_workers()
    print(f"[machine] {summary()}; using {n} {label}" + ("" if requested else " (default; pass --workers to override)"))
    return n


if __name__ == "__main__":
    print(summary())
