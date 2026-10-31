"""Env-only steps/s: random legal actions, one process, no policy network (JOB 1 smoke part a, JOB 2 env layer).
Usage: <venv>/bin/python -I bench_env.py <worktree> <kind> <steps> <seed>
kinds: base (make_base_env, Python 0.1), run07 (evaluate.make_env(honest_menu=True)), run10 (discard menu, 640
actions), rustgym (Rust 0.2.2 BalatroGymnasiumEnv, DirectAdapter, its defaults incl. the 10-free-move cap)."""
import json
import sys
import time
from pathlib import Path

import numpy as np

wt, kind, steps, seed = Path(sys.argv[1]), sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
if kind == "rustgym":
    from jackdaw.env import BalatroGymnasiumEnv, DirectAdapter
    env = BalatroGymnasiumEnv(adapter_factory=DirectAdapter, back_keys=["b_red"], stakes=[1], max_steps=600, seed_prefix="BENCH")
    engine = "rust 0.2.2"
else:
    sys.path.insert(0, str(wt / "scripts"))
    from evaluate import make_env
    from reevaluate import jackdaw_commit
    env = {"base": lambda: make_env(seed_prefix="BENCH"),
           "run07": lambda: make_env(honest_menu=True, seed_prefix="BENCH"),
           "run10": lambda: make_env(discard_menu=True, actions=640, seed_prefix="BENCH")}[kind]()
    engine = f"python {jackdaw_commit()}"
rng = np.random.default_rng(seed)
masks = getattr(env, "action_masks", None)
env.reset(seed=seed)
episodes, t0 = 0, time.perf_counter()
for _ in range(steps):
    m = masks() if masks else env.unwrapped.action_masks()
    _, _, term, trunc, _ = env.step(int(rng.choice(np.flatnonzero(m))))
    if term or trunc:
        episodes += 1
        env.reset(seed=int(rng.integers(1, 1 << 30)))
dt = time.perf_counter() - t0
print(json.dumps({"engine": engine, "kind": kind, "steps": steps, "seconds": round(dt, 2), "steps_per_s": round(steps / dt, 1),
                  "episodes": episodes}))
