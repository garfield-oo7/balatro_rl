"""Smoke test for the jackdaw simulator: play random runs for N seconds, report speed.

Run from the project folder:  .balatro/bin/python scripts/sim_smoke.py [seconds]
"""
import sys
import time

import numpy as np
from jackdaw.env import BalatroGymnasiumEnv, DirectAdapter


def main(seconds: float = 20.0) -> None:
    env = BalatroGymnasiumEnv(adapter_factory=DirectAdapter)
    rng = np.random.default_rng(0)
    t0 = time.perf_counter()
    steps = episodes = wins = 0
    antes: list[int] = []
    while time.perf_counter() - t0 < seconds:
        _, info = env.reset()
        done = False
        while not done:
            legal = np.flatnonzero(env.action_masks())
            _, _, term, trunc, info = env.step(int(rng.choice(legal)))
            steps += 1
            done = term or trunc
        episodes += 1
        antes.append(int(info.get("balatro/ante_reached", 0)))
        wins += int(bool(info.get("balatro/won", False)))
    dt = time.perf_counter() - t0
    print(f"random agent: {episodes} episodes, {steps} steps in {dt:.1f}s")
    print(f"  {steps / dt:.0f} steps/s, {steps / max(episodes, 1):.1f} steps/episode")
    print(f"  mean ante reached {np.mean(antes):.2f}, wins {wins}")
    print(f"  observation: {type(env.observation_space).__name__} with keys {list(env.observation_space.spaces)}")
    print(f"  action space: {env.action_space}")


if __name__ == "__main__":
    main(float(sys.argv[1]) if len(sys.argv) > 1 else 20.0)
