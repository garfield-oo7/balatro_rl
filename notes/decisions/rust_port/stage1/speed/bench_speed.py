"""Stage 1 step 8 speed table: env-only steps/s, random legal play, one process, no network (entry 37 protocol).

Usage: <venv>/bin/python -I bench_speed.py <checkout> <kind> <actions> <budget> <steps> <rep> [profile]
kinds: plain   RunWrapper(make_base_env(max_steps=600, seed_prefix="BENCH", full_combos, actions), mask_idle=True)
               from <checkout>/scripts (42404f6 frozen checkout in py-42404f6, or this worktree in py-rust023)
       fast    BalatroGymnasiumEnv(adapter_factory=DirectAdapter), upstream defaults (b_red, stake 1, max_steps
               10000, max_free_moves 10, on_refusal truncate); <actions>/<budget> ignored
Every reset is seeded 720001, 720002, ... (never a panel seed). The action stream is default_rng(0) for every row and
repeat, so the trajectory (hash printed) is the same across repeats and, where the masks are equal, across engines.
mask and step time are measured separately; `profile` runs cProfile instead and prints cumulative times."""
import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np

wt, kind, actions, budget, steps, rep = Path(sys.argv[1]), sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5]), int(sys.argv[6])
profile = len(sys.argv) > 7 and sys.argv[7] == "profile"
if kind == "fast":
    from jackdaw.env import BalatroGymnasiumEnv, DirectAdapter
    env = BalatroGymnasiumEnv(adapter_factory=DirectAdapter)
else:
    sys.path.insert(0, str(wt / "scripts"))
    import balatro_wrappers as bw
    assert budget in (200, 218)
    env = bw.RunWrapper(bw.make_base_env(max_steps=600, seed_prefix="BENCH", full_combos=budget == 218, actions=actions),
                        mask_idle=True)
from importlib.metadata import version
engine = f"jackdaw {version('jackdaw')}"
try:
    sys.path.insert(0, str(wt / "scripts"))
    from reevaluate import jackdaw_commit  # 42404f6 side only; raises KeyError on the 0.2.3 wheel
    engine += f" ({jackdaw_commit()})"
except Exception:
    pass

rng = np.random.default_rng(0)
next_seed = 720001


def run():
    global next_seed
    episodes = trunc_n = dead = wins = 0
    t_mask = t_step = t_reset = 0.0
    h = hashlib.sha256()
    env.reset(seed=next_seed); next_seed += 1
    t0 = time.perf_counter()
    for _ in range(steps):
        a = time.perf_counter()
        m = env.action_masks()
        b = time.perf_counter()
        legal = np.flatnonzero(m)
        if legal.size == 0:          # empty mask: count, start the next game
            dead += 1; episodes += 1
            env.reset(seed=next_seed); next_seed += 1
            continue
        act = int(rng.choice(legal))
        h.update(act.to_bytes(2, "little"))
        c = time.perf_counter()
        _, _, term, trunc, info = env.step(act)
        d = time.perf_counter()
        t_mask += b - a; t_step += d - c
        if term or trunc:
            episodes += 1; trunc_n += int(trunc); dead += int("run/dead_end" in info)
            wins += int(bool(info.get("run/won", info.get("balatro/won", False))))
            e = time.perf_counter(); env.reset(seed=next_seed); next_seed += 1; t_reset += time.perf_counter() - e
    dt = time.perf_counter() - t0
    return dict(seconds=round(dt, 3), steps_per_s=round(steps / dt, 1), episodes=episodes,
                steps_per_episode=round(steps / max(episodes, 1), 2), truncated=trunc_n, dead_ends=dead, wins=wins,
                mask_frac=round(t_mask / dt, 3), step_frac=round(t_step / dt, 3), reset_frac=round(t_reset / dt, 3), traj=h.hexdigest()[:12])


if profile:
    import cProfile, pstats, io
    pr = cProfile.Profile(); pr.enable(); r = run(); pr.disable()
    s = io.StringIO(); pstats.Stats(pr, stream=s).sort_stats("cumulative").print_stats(45); print(s.getvalue())
    print(json.dumps({"engine": engine, "kind": kind, "profile": True, **r}))
else:
    r = run()
    print(json.dumps({"engine": engine, "kind": kind, "actions": actions, "budget": budget, "steps": steps, "rep": rep, **r}))
