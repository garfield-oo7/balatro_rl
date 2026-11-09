"""A5 step 3: where does one checkpoint-driven training-env step spend its time? (decision 12)

The bench_driver.py loop (MaskablePPO.load(device="cpu"), predict(deterministic=True), torch 1 thread; reset seeds
780001.., asserted) under cProfile for STEPS env steps, no classification Scorer. Writes OUT.pstats and prints the
top functions by cumulative and by own time. Bucketing into engine / what-if boards / encoding / wrapper / policy is
done from the printed table (profile_buckets.py), since the function names differ between the Python and Rust engines.
Usage: profile_step.py PORT ENV CKPT STEPS OUT_PREFIX"""
from __future__ import annotations

import cProfile
import io
import pstats
import sys
import time
from pathlib import Path

port, kind, ckpt, steps, prefix = Path(sys.argv[1]), sys.argv[2], sys.argv[3], int(sys.argv[4]), sys.argv[5]
sys.path.insert(0, str(port / "scripts"))
import torch  # noqa: E402
from sb3_contrib import MaskablePPO  # noqa: E402

from evaluate import make_env  # noqa: E402

torch.set_num_threads(1)
FLAGS = {"run07": dict(honest_menu=True), "run10": dict(honest_menu=True, discard_menu=True, actions=640)}
try:
    import rust_score as rs
    rs.set_rng_mode("copy")
except ImportError:
    rs = None
env = make_env(seed_prefix="SAPI", **FLAGS[kind])
model = MaskablePPO.load(ckpt, device="cpu")


def loop():
    n, seed = 0, 780001
    while n < steps:
        assert 780001 <= seed <= 789999
        obs, _ = env.reset(seed=seed)
        seed += 1
        done = False
        while not done:
            mask = env.action_masks()
            act, _ = model.predict(obs, action_masks=mask, deterministic=True)
            obs, _, term, trunc, _ = env.step(int(act))
            n += 1
            done = term or trunc
    return n


pr = cProfile.Profile()
t0 = time.perf_counter()
pr.enable()
n = loop()
pr.disable()
wall = time.perf_counter() - t0
pr.dump_stats(prefix + ".pstats")
s = io.StringIO()
st = pstats.Stats(pr, stream=s)
print(f"steps {n} wall_s {wall:.2f} steps_per_s_profiled {n / wall:.1f}", file=s)
st.sort_stats("cumulative").print_stats(60)
st.sort_stats("tottime").print_stats(40)
Path(prefix + ".txt").write_text(s.getvalue())
print(f"steps {n} wall_s {wall:.2f}")
