"""Micro-benchmark: V3Policy (A2's network) vs V31Policy on the same real decisions (v3.1 build plan, Track P).

    .venvs/py-v31/bin/python tests/bench_v31_policy.py [--driver MODEL.zip] [--n 2048] [--policies v3 v31] [--hand-only]

Plays --n decisions (with --hand-only, the first --n hand-play decisions) of the native obs v3 env (the --driver model sampling, else tests/v31_obs.py's scripted player),
gives V31Policy the hand_cap 16 view of them (tests/v31_obs.py), and times on 2 torch threads, fresh weights:
    minibatch   evaluate_actions on all --n decisions + PPO-style loss backward + optimizer step (one PPO minibatch)
    rollout     forward on 8 decisions under no_grad (one vector step of the 8-lane recipe)
Prints the phase mix, populated hand and shop rows per decision, median milliseconds, parameter counts and peak RSS.
Not collected by pytest (no test_ prefix).
"""
from __future__ import annotations

import argparse
import resource
import statistics
import sys
import time
from pathlib import Path

import numpy as np
import torch as th

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "tests")]


def env():
    from native_vec_env import NativeVecEnv
    from v3_shapes import ACTIONS_V3
    return NativeVecEnv(["V31BENCH"], honest_menu=True, discard_menu=True, actions=ACTIONS_V3, max_steps=1000, threads=1,
                        shop_actions=True, obs_version="v3", reward_mode="v3", shop_visit_cap=30)


def drive(model_path: str, n: int) -> tuple[dict, np.ndarray]:
    from sb3_contrib import MaskablePPO
    model = MaskablePPO.load(model_path, device="cpu")
    e = env()
    o = e.reset()
    rows, masks = [], []
    for _ in range(n):
        m = e.action_masks()
        rows.append({k: v[0].copy() for k, v in o.items()})
        masks.append(m[0])
        a, _ = model.predict(o, action_masks=m, deterministic=False)
        o, _r, _d, _ = e.step(a)
    e.close()
    return {k: np.stack([r[k] for r in rows]) for k in rows[0]}, np.stack(masks)


def timed(fn, reps: int) -> float:
    for _ in range(2):
        fn()
    out = []
    for _ in range(reps):
        t = time.perf_counter()
        fn()
        out.append(time.perf_counter() - t)
    return 1000 * statistics.median(out)


def bench(name: str, pol, obs: dict, masks: np.ndarray, reps: int) -> dict:
    t = {k: th.as_tensor(v) for k, v in obs.items()}
    m = th.as_tensor(masks)
    g = np.random.default_rng(0)
    acts = th.as_tensor([g.choice(np.flatnonzero(x)) for x in masks])
    adv = th.as_tensor(g.normal(size=len(acts)), dtype=th.float32)

    def minibatch():
        values, logp, ent = pol.evaluate_actions(t, acts, action_masks=m)
        loss = -(logp * adv).mean() + 0.5 * ((values.squeeze(1) - adv) ** 2).mean() - 0.01 * ent.mean()
        pol.optimizer.zero_grad()
        loss.backward()
        pol.optimizer.step()

    t8, m8 = {k: v[:8] for k, v in t.items()}, m[:8]

    def rollout():
        with th.no_grad():
            pol.forward(t8, action_masks=m8)

    pol.set_training_mode(True)
    mb = timed(minibatch, reps)
    pol.set_training_mode(False)
    ro = timed(rollout, 10 * reps)
    params = {k: sum(p.numel() for p in mod.parameters()) for k, mod in pol.named_children()}
    params = {k: v for k, v in params.items() if v}
    return {"policy": name, "minibatch_ms": mb, "rollout8_ms": ro, "params": sum(p.numel() for p in pol.parameters()),
            "by_module": params}


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--driver", default=None)
    p.add_argument("--n", type=int, default=2048)
    p.add_argument("--reps", type=int, default=10)
    p.add_argument("--policies", nargs="+", default=["v3", "v31"])
    p.add_argument("--hand-only", action="store_true", help="time hand-play decisions only (the hand head's worst case)")
    args = p.parse_args()
    th.set_num_threads(2)
    import gymnasium as gym
    from v3_policy import V3Policy
    from v31_obs import hand_cap16, play, v31_space
    from v31_policy import V31Policy
    n = 4 * args.n if args.hand_only else args.n
    obs, masks = drive(args.driver, n) if args.driver else play(n)
    if args.hand_only:
        keep = np.flatnonzero(obs["global"][:, 1] > 0.5)[:args.n]
        assert len(keep) == args.n, f"only {len(keep)} hand-play decisions in {n}"
        obs, masks = {k: v[keep] for k, v in obs.items()}, masks[keep]
    obs16 = hand_cap16(obs)
    g = obs["global"]
    hand = g[:, 1] > 0.5
    print(f"driver {args.driver or 'scripted (tests/v31_obs.play)'}; {args.n} decisions: hand play {hand.sum()}, "
          f"shop {(g[:, 3] > 0.5).sum()}, pack {(g[:, 4] > 0.5).sum()}, other {args.n - hand.sum() - ((g[:, 3] > 0.5) | (g[:, 4] > 0.5)).sum()}; "
          f"populated hand slots per decision {(obs16['hand_refs'][..., 0] > 0).sum() / args.n:.1f} "
          f"(per hand-play decision {(obs16['hand_refs'][..., 0] > 0).sum() / max(1, hand.sum()):.1f}), "
          f"shop rows per decision {(obs['shop_refs'][..., 0] > 0).sum() / args.n:.1f}; "
          f"first 8: hand slots {(obs16['hand_refs'][:8, :, 0] > 0).sum()}, shop rows {(obs['shop_refs'][:8, :, 0] > 0).sum()}")
    e = env()
    space = e.observation_space
    e.close()
    for name in args.policies:
        th.manual_seed(0)
        if name == "v3":
            pol = V3Policy(space, gym.spaces.Discrete(space["menu"].shape[0]), lambda _: 3e-4)
            r = bench("V3Policy (A2)", pol, obs, masks, args.reps)
        else:
            sp = v31_space(space)
            pol = V31Policy(sp, gym.spaces.Discrete(sp["menu"].shape[0]), lambda _: 3e-4)
            r = bench("V31Policy", pol, obs16, masks, args.reps)
        print(f"{r['policy']}: minibatch {r['minibatch_ms']:.1f} ms, rollout(8) {r['rollout8_ms']:.2f} ms, "
              f"params {r['params']:,} {r['by_module']}")
    print(f"peak RSS {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**30:.2f} GiB")


if __name__ == "__main__":
    main()
