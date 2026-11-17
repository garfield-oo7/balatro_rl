"""Probe: action-table lengths in the plain env at 640 slots, seeds 720001+ (why 500 and 640 slots differ)."""
import sys
from pathlib import Path
import numpy as np
wt = Path(sys.argv[1]); sys.path.insert(0, str(wt / "scripts"))
import balatro_wrappers as bw
env = bw.RunWrapper(bw.make_base_env(max_steps=600, seed_prefix="BENCH", full_combos=True, actions=640), mask_idle=True)
rng = np.random.default_rng(0); seed = 720001; env.reset(seed=seed); lens = []
for _ in range(20000):
    lens.append(len(env.unwrapped._action_table))
    _, _, t, tr, _ = env.step(int(rng.choice(np.flatnonzero(env.action_masks()))))
    if t or tr:
        seed += 1; env.reset(seed=seed)
lens = np.array(lens); print({"max": int(lens.max()), "over_500": int((lens > 500).sum()), "median": float(np.median(lens))})
