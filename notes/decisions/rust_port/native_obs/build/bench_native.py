"""Native-obs speed (copy of score_api/build/bench_driver.py; NATIVE=1 uses scripts/native_env.make_native_env, no Scorer classing).
Score API speed, checkpoint-driven arm (plan.md addendum 1, Stage 2 council R2): steps/s and cost per decision on the
trajectories a trained policy plays, which meet far more random boards than random Ante 1 play.

Driver: MaskablePPO.load(CKPT, device="cpu"), predict(obs, action_masks=mask, deterministic=True), torch 1 thread;
inference only. Env: this checkout's evaluate.make_env (run07: honest_menu=True; run10: honest_menu=True,
discard_menu=True, actions=640), seed_prefix "SAPI". Whole games from reset seeds SEED0, SEED0+1, ... (each asserted in
780001-789999, never panel or pilot) until STEPS env steps have been taken (the last game is finished).
Per step: wall time of env.step only (the policy's predict and the mask read are timed apart). Each hand-play
decision is classed deterministic or random by rust_score.Scorer(live.clone(), view="honest").deterministic, outside
the timers (Rust checkouts only; on the frozen 42404f6 checkout, which has no rust_score, every step is "other").
Trajectory hash: sha256 of the action sequence (equal on every arm when the observations are bit-equal).
Usage: bench_driver.py PORT ENV CKPT SEED0 STEPS [OUT.json]"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np

port, kind, ckpt, seed0, steps = Path(sys.argv[1]), sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5])
out = sys.argv[6] if len(sys.argv) > 6 else None
sys.path.insert(0, str(port / "scripts"))
import torch  # noqa: E402
from sb3_contrib import MaskablePPO  # noqa: E402

import os  # noqa: E402
NATIVE = os.environ.get("NATIVE") == "1"
if NATIVE:
    from native_env import make_native_env as _mne  # noqa: E402

    def make_env(seed_prefix, **kw):
        return _mne(seed_prefix=seed_prefix, **kw)
else:
    from evaluate import make_env  # noqa: E402

try:
    import rust_score as rs  # noqa: E402
    if NATIVE:
        rs = None
except ImportError:  # the 42404f6 checkout: Python engine, no Scorer
    rs = None

torch.set_num_threads(1)
FLAGS = {"run07": dict(honest_menu=True), "run10": dict(honest_menu=True, discard_menu=True, actions=640)}


def check_seed(s: int) -> int:
    assert 785001 <= s <= 789999 and not (100000 <= s <= 100299 or 200000 <= s <= 200029 or 790001 <= s <= 799999), s
    return s


from importlib.metadata import version  # noqa: E402
if rs is not None:
    rs.set_rng_mode("copy")
env = make_env(seed_prefix="SAPI", **FLAGS[kind])
model = MaskablePPO.load(ckpt, device="cpu")
h = hashlib.sha256()
t_step = {"det": [], "random": [], "other": []}
t_pred = 0.0
n, seed, games, seeds = 0, seed0, 0, []
routes = {}
t0 = time.perf_counter()
while n < steps:
    obs, _ = env.reset(seed=check_seed(seed))
    seeds.append(seed)
    seed += 1
    games += 1
    done = False
    while not done:
        cls = "other"
        g = env.cache.game if rs is not None else None
        if g is not None and (g.phase.value if hasattr(g.phase, "value") else str(g.phase)) == "selecting_hand":
            sc = rs.Scorer(g.clone(), view="honest")
            cls = "det" if sc.deterministic else "random"
            routes[getattr(sc, "route", "dict")] = routes.get(getattr(sc, "route", "dict"), 0) + 1
        mask = env.action_masks()
        a = time.perf_counter()
        act, _ = model.predict(obs, action_masks=mask, deterministic=True)
        t_pred += time.perf_counter() - a
        act = int(act)
        h.update(act.to_bytes(2, "little"))
        b = time.perf_counter()
        obs, _, term, trunc, _ = env.step(act)
        t_step[cls].append(time.perf_counter() - b)
        n += 1
        done = term or trunc
wall = time.perf_counter() - t0


def summ(xs):
    if not xs:
        return {"n": 0}
    a = np.array(xs) * 1000
    return {"n": len(xs), "mean_ms": round(float(a.mean()), 3), "median_ms": round(float(np.median(a)), 3),
            "total_s": round(float(a.sum() / 1000), 3)}


env_s = sum(sum(v) for v in t_step.values())
try:
    from reevaluate import jackdaw_commit  # the 42404f6 checkout labels its engine by commit
    engine = f"jackdaw {version('jackdaw')} ({jackdaw_commit()[:7]})" if rs is None else f"jackdaw {version('jackdaw')}"
except Exception:  # noqa: BLE001
    engine = f"jackdaw {version('jackdaw')}"
row = {"engine": engine, "env": kind, "ckpt": Path(ckpt).name, "steps": n, "games": games,
       "seeds": [seeds[0], seeds[-1]], "traj": h.hexdigest()[:16], "wall_s": round(wall, 2),
       "env_steps_per_s": round(n / env_s, 1), "steps_per_s_with_policy": round(n / (env_s + t_pred), 1),
       "predict_s": round(t_pred, 2), "route_setting": getattr(rs, "score_route", lambda: "head" if rs is not None else "python")(), "scorers": routes,
       **{k: summ(v) for k, v in t_step.items()}}
print(json.dumps(row))
if out:
    Path(out).write_text(json.dumps(row, indent=1))
