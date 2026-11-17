"""Piece F speed measurement (one measurement, not a test; pytest collects nothing here).

Steps/s of `NativeVecEnv(8)` (threads 1, 4, 8) and of `SubprocVecEnv(8)` of the Python stack
(`train_ppo_baseline.make_env`, forkserver with the training preload), each driven for STEPS vector steps after a seeded
reset by (a) uniform random legal actions (own `default_rng`) or (b) `MaskablePPO.predict` of run07_s1 / run10_s1
(deterministic, torch 1 thread) with `get_action_masks` in the loop, as training's rollout calls it.
steps/s = env steps (STEPS x 8) / wall time of the loop; one run per row. Also the time inside `venv.step` and
inside `get_action_masks` (the rest is the driver: the random choice or the policy's forward pass).

Usage: python tests/test_native_F_bench.py OUT.json STEPS ROWS
  ROWS: comma list of route:driver, route in native1, native4, native8, single (NativeVecEnv(1), 1 thread), subproc;
  driver in rand07, rand10, ckpt07, ckpt10.
"""
from __future__ import annotations

import json
import os
import platform
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
CKPT_DIR = Path(os.environ.get("NOBS_CKPT_DIR", str(Path.home() / "jru/stage2_1113/ckpt")))
FLAGS = {"07": dict(honest_menu=True, discard_menu=False, actions=500),
         "10": dict(honest_menu=True, discard_menu=True, actions=640)}


def make(route: str, env: str):
    if route == "subproc":
        import train_ppo_baseline as tpb
        from stable_baselines3.common.vec_env import SubprocVecEnv
        tpb.preload_forkserver()
        f = FLAGS[env]
        return SubprocVecEnv([tpb.make_env(i, True, 600, wrapped=True, honest_menu=True, discard_menu=f["discard_menu"],
                                           actions=f["actions"], seed_prefix="FB") for i in range(8)])
    from native_vec_env import make_native_vec_env
    if route == "single":
        return make_native_vec_env(1, seed_prefix="FB", threads=1, **FLAGS[env])
    return make_native_vec_env(8, seed_prefix="FB", threads=int(route[len("native"):]), **FLAGS[env])


def row(route: str, driver: str, steps: int) -> dict:
    import torch
    from sb3_contrib.common.maskable.utils import get_action_masks
    torch.set_num_threads(1)
    env_name = driver[-2:]
    venv = make(route, env_name)
    model = None
    if driver.startswith("ckpt"):
        from sb3_contrib import MaskablePPO
        model = MaskablePPO.load(str(CKPT_DIR / f"run{env_name}_s1_final.zip"), device="cpu")
    rng = np.random.default_rng(785891)
    venv.seed(785881)
    obs = venv.reset()
    dones, in_step, in_masks = 0, 0.0, 0.0
    t0 = time.perf_counter()
    for _ in range(steps):
        ta = time.perf_counter()
        masks = get_action_masks(venv)
        in_masks += time.perf_counter() - ta
        if model is None:
            acts = np.array([rng.choice(np.flatnonzero(m)) for m in masks])
        else:
            acts, _ = model.predict(obs, action_masks=masks, deterministic=True)
        ta = time.perf_counter()
        obs, _, d, _ = venv.step(acts)
        in_step += time.perf_counter() - ta
        dones += int(d.sum())
    dt = time.perf_counter() - t0
    venv.close()
    n = venv.num_envs
    locks = Path.home() / "jru/native_obs/locks"
    busy = len(list(locks.iterdir())) - 1 if locks.exists() else -1
    return {"other_queue_slots_busy_at_end": busy, "load1": os.getloadavg()[0],"route": route, "driver": driver, "envs": n, "vec_steps": steps, "env_steps": steps * n, "seconds": dt, "seconds_in_step": in_step, "seconds_in_masks": in_masks,
            "env_steps_per_s": steps * n / dt, "episodes_ended": dones}


def main() -> None:
    out, steps, rows = sys.argv[1], int(sys.argv[2]), sys.argv[3].split(",")
    res = {"machine": platform.platform(), "cpus": os.cpu_count(), "rows": []}
    for r in rows:
        route, driver = r.split(":")
        x = row(route, driver, steps)
        print(json.dumps(x), flush=True)
        res["rows"].append(x)
        Path(out).write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
