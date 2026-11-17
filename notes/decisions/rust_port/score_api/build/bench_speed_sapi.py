"""Score API speed arms (score_api/plan.md section 6): a copy of Stage 2's speed13/bench_speed2.py with the reset seeds
in this thread's block (780001-789999, asserted) and the scoring route recorded (`route`: rust_score.score_route() and
api_available(); `route_used`: the route the first hand-play Scorer took). Everything else is unchanged.

Stage 2 step 13 speed table (not a gate): env-only steps/s of the hand-feature stacks, random legal play, one
process, no network. A copy of stage1/speed/bench_speed.py (entry 37's protocol) with the env built by the checkout's
own `evaluate.make_env` and per-call timers.

Usage: <venv>/bin/python -I bench_speed2.py <checkout> <kind> <steps> <rep> [cost]
kinds (each checkout's evaluate.make_env(max_steps=600, seed_prefix="BENCH", full_combos=True, ...)):
  run07   honest_menu=True                        500 slots / budget 218
  run10   honest_menu=True, discard_menu=True     640 slots / budget 218
  legacy  scored_menu=True                        500 slots / budget 218
<checkout> is the frozen 42404f6 checkout (run in py-42404f6) or this worktree (py-rust023). The engine label comes
from package metadata (jackdaw version, plus the git commit on 42404f6 from reevaluate.jackdaw_commit()).
Resets are seeded 762001, 762002, ... and every reset seed is asserted outside the panel and pilot ranges and inside
the step 13 block (762001-769999). The action stream is default_rng(0) for every row and repeat, so the trajectory
(hash printed) repeats across repeats and, where the masks are equal, across engines.
`cost`: also time every call of the per-decision feature functions the wrapper makes (honest_view.score_bounds,
discard_menu.compute_discard_menu, hand_features.score_structural), patched at module level (the wrapper imports
score_bounds and compute_discard_menu at call time and calls score_structural through its module global), and on
the Rust checkout label each hand-play decision's board deterministic or random by rust_score.Scorer(live,
view="honest").deterministic (outside the timers). Writes the per-call times to <cost-out> when given as argv[6]."""
import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np

wt, kind, steps, rep = Path(sys.argv[1]), sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
cost = len(sys.argv) > 5 and sys.argv[5] == "cost"
cost_out = sys.argv[6] if len(sys.argv) > 6 else None
sys.path.insert(0, str(wt / "scripts"))
from evaluate import make_env  # noqa: E402

FLAGS = {"run07": dict(honest_menu=True), "run10": dict(honest_menu=True, discard_menu=True, actions=640),
         "legacy": dict(scored_menu=True)}
env = make_env(max_steps=600, seed_prefix="BENCH", full_combos=True, **FLAGS[kind])

from importlib.metadata import version  # noqa: E402
engine = f"jackdaw {version('jackdaw')}"
try:
    from reevaluate import jackdaw_commit  # 42404f6 side only; raises on the 0.2.3 wheel
    engine += f" ({jackdaw_commit()})"
except Exception:
    pass
rust = version("jackdaw").startswith("0.2")

SEED0, SEED_MAX = 780001, 789999


def check_seed(s):
    assert SEED0 <= s <= SEED_MAX and not (100000 <= s <= 100299 or 200000 <= s <= 200029 or 790001 <= s <= 799999), s
    return s


calls = []          # (fn, step index, seconds)
step_idx = [0]
if cost:
    import discard_menu as dm
    import hand_features as hf
    import honest_view as hv

    def timed(mod, name):
        real = getattr(mod, name)

        def f(*a, **k):
            t0 = time.perf_counter()
            out = real(*a, **k)
            calls.append((name, step_idx[0], time.perf_counter() - t0))
            return out
        setattr(mod, name, f)
    timed(hv, "score_bounds")
    timed(dm, "compute_discard_menu")
    timed(hf, "score_structural")
    det = {}                                  # step index -> deterministic (Rust only)
    if rust:
        import rust_score as rs

import collections  # noqa: E402
route_counts = collections.Counter()
if rust:                                       # which route each Scorer took (HEAD's code has no .route: "dict")
    import rust_score as _rs
    _real_init = _rs.Scorer.__init__

    def _counted_init(self, *a, **k):
        _real_init(self, *a, **k)
        route_counts[getattr(self, "route", "dict")] += 1
    _rs.Scorer.__init__ = _counted_init

rng = np.random.default_rng(0)
next_seed = SEED0


def run():
    global next_seed
    episodes = trunc_n = dead = wins = hand_steps = 0
    t_mask = t_step = t_reset = 0.0
    h = hashlib.sha256()
    env.reset(seed=check_seed(next_seed)); next_seed += 1
    t0 = time.perf_counter()
    for i in range(steps):
        step_idx[0] = i
        if cost and rust and env._phase() == "selecting_hand":  # noqa: SLF001
            det[i] = bool(rs.Scorer(env.cache, view="honest").deterministic)
        a = time.perf_counter()
        m = env.action_masks()
        b = time.perf_counter()
        legal = np.flatnonzero(m)
        if legal.size == 0:
            dead += 1; episodes += 1
            env.reset(seed=check_seed(next_seed)); next_seed += 1
            continue
        act = int(rng.choice(legal))
        h.update(act.to_bytes(2, "little"))
        hand_steps += env._phase() == "selecting_hand"  # noqa: SLF001
        c = time.perf_counter()
        _, _, term, trunc, info = env.step(act)
        d = time.perf_counter()
        t_mask += b - a; t_step += d - c
        if term or trunc:
            episodes += 1; trunc_n += int(trunc); dead += int("run/dead_end" in info)
            wins += int(bool(info.get("run/won", False)))
            e = time.perf_counter(); env.reset(seed=check_seed(next_seed)); next_seed += 1; t_reset += time.perf_counter() - e
    dt = time.perf_counter() - t0
    return dict(seconds=round(dt, 3), steps_per_s=round(steps / dt, 1), episodes=episodes,
                steps_per_episode=round(steps / max(episodes, 1), 2), hand_play_steps=hand_steps, truncated=trunc_n,
                dead_ends=dead, wins=wins, last_seed=next_seed - 1, mask_frac=round(t_mask / dt, 3),
                step_frac=round(t_step / dt, 3), reset_frac=round(t_reset / dt, 3), traj=h.hexdigest()[:12])


r = run()
row = {"engine": engine, "kind": kind, "steps": steps, "rep": rep, "cost": cost, **r}
if rust:
    row["route"] = {"setting": getattr(_rs, "score_route", lambda: "head")(),
                    "api_available": getattr(_rs, "api_available", lambda: False)(), "scorers": dict(route_counts)}
if cost:
    summ = {}
    for name in ("score_bounds", "compute_discard_menu", "score_structural"):
        xs = [s for n, _, s in calls if n == name]
        if not xs:
            continue
        ent = {"calls": len(xs), "median_ms": round(1000 * float(np.median(xs)), 3),
               "p90_ms": round(1000 * float(np.percentile(xs, 90)), 3), "mean_ms": round(1000 * float(np.mean(xs)), 3),
               "total_s": round(float(np.sum(xs)), 3)}
        summ[name] = ent
    row["calls"] = summ
    if cost_out:
        with open(cost_out, "w") as f:
            json.dump({"row": row, "calls": calls, "det": det if rust else None}, f)
print(json.dumps(row))
