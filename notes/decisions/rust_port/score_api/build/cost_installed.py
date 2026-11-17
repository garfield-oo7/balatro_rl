"""Score API speed, cost-per-call row (score_api/plan.md section 6; Stage 2 Follow-up 1's installed states without its
probe overhead): the 2.1 golden honest hand-play states with answers, installed into the env with Stage 1's test-only
install_game, and the wrapper's per-decision observation pass (`_augment`) timed alone (no step, no score check).
Each state is classed by rust_score.Scorer(live, view="honest").deterministic (outside the timer). No new game seed:
the states are Stage 2's 2.1 data (751001+). Usage: cost_installed.py PORT ENV N_PER_CLASS REPEATS OUT.json"""
from __future__ import annotations

import gzip
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

port, kind, n, reps, out = Path(sys.argv[1]), sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
sys.path.insert(0, str(port / "scripts"))
sys.path.insert(0, str(port / "tests"))
import rust_score as rs  # noqa: E402
import test_rs_support as S  # noqa: E402
from evaluate import make_env  # noqa: E402
from jackdaw.core import Game  # noqa: E402

FLAGS = {"run07": dict(honest_menu=True), "run10": dict(honest_menu=True, discard_menu=True, actions=640)}
rs.set_rng_mode("copy")
env = make_env(max_steps=600, seed_prefix="BENCH", full_combos=True, **FLAGS[kind])
d = Path(os.environ.get("JRU_S2DATA", "/tmp/jru/stage2_testdata")) / "golden" / "honest"
states = {"det": [], "random": []}
for p in sorted(d.glob("s*.jsonl.gz")):
    for ln in gzip.open(p, "rt"):
        rec = json.loads(ln)
        if rec["phase"] != "selecting_hand" or not rec.get("answers"):
            continue
        g = Game.from_dict(S.canon.from_json_compatible(rec["snap"]))
        cls = "det" if rs.Scorer(g, view="honest").deterministic else "random"
        if len(states[cls]) < n:
            states[cls].append((g, rec["memo_discards_left"]))
times = {"det": [], "random": []}
routes = {}
for _ in range(reps):
    for cls in ("random", "det"):
        for g, memo in states[cls]:
            o = S.install_game(env.env, g.clone())
            env.memo.value = memo
            t0 = time.perf_counter()
            env._augment(o)  # noqa: SLF001
            times[cls].append(time.perf_counter() - t0)
sc = rs.Scorer(states["random"][0][0], view="honest")
res = {"env": kind, "states": {k: len(v) for k, v in states.items()}, "repeats": reps,
       "route": getattr(sc, "route", "dict"), "setting": getattr(rs, "score_route", lambda: "head")()}
for cls, xs in times.items():
    a = np.array(xs) * 1000
    res[cls] = {"calls": len(xs), "median_ms": round(float(np.median(a)), 3), "mean_ms": round(float(a.mean()), 3),
                "p10_ms": round(float(np.percentile(a, 10)), 3), "p90_ms": round(float(np.percentile(a, 90)), 3)}
Path(out).write_text(json.dumps(res, indent=1))
print(json.dumps(res))
