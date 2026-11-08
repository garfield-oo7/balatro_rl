"""Smoke test for the jackdaw simulator: play random runs for N seconds per env, report speed.

On jackdaw 0.2.3 (Stage 1 of the Rust port) it measures two envs, one labelled line each, `seconds` each:

* `compat env`: the project's base env, `balatro_wrappers.make_base_env()` (`CompatGymEnv` on upstream's Python-table
  path with 42404f6's action table, `max_free_moves=None`, `on_refusal="raise"`). This is the env 42404f6's smoke
  test measured (its `BalatroGymnasiumEnv(DirectAdapter)` was the Python engine's plain env).
* `fast path`: upstream's `BalatroGymnasiumEnv(adapter_factory=DirectAdapter)` with upstream's defaults (the Rust
  table, `max_free_moves=10`, `on_refusal="truncate"`): a different env, for scale only.

Random legal play over the env's own mask (idle actions included, as before). An empty table ends the episode and
is counted as a dead end (balatro_wrappers note 4). A smoke number, not the Stage 1 speed table.

Run from the project folder:  python scripts/sim_smoke.py [seconds]
"""
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from jackdaw.env import BalatroGymnasiumEnv, DirectAdapter  # noqa: E402

from balatro_wrappers import engine_label, make_base_env  # noqa: E402

LABELS = {
    "compat env": "make_base_env: CompatGymEnv, Python table, 42404f6's table, max_free_moves=None, on_refusal=raise",
    "fast path": "BalatroGymnasiumEnv(DirectAdapter), upstream defaults: Rust table, max_free_moves=10, "
                 "on_refusal=truncate",
}


def measure(env, seconds: float, rng: np.random.Generator, reset_first: bool = True) -> dict:
    """Random legal play for `seconds`. `reset_first=False` plays the env's current state first (tests)."""
    t0 = time.perf_counter()
    steps = episodes = wins = dead_ends = 0
    antes: list[int] = []
    fresh = reset_first
    while time.perf_counter() - t0 < seconds:
        if fresh:
            env.reset()
        fresh = True
        done, info = False, {}
        while not done:
            legal = np.flatnonzero(env.action_masks())
            if legal.size == 0:
                dead_ends += 1
                break
            _, _, term, trunc, info = env.step(int(rng.choice(legal)))
            steps += 1
            done = term or trunc
        episodes += 1
        antes.append(int(info.get("balatro/ante_reached", 0)))
        wins += int(bool(info.get("balatro/won", False)))
    dt = time.perf_counter() - t0
    return {"episodes": episodes, "steps": steps, "seconds": dt, "wins": wins, "dead_ends": dead_ends,
            "mean_ante": float(np.mean(antes)) if antes else 0.0}


def main(seconds: float = 20.0) -> None:
    print(f"engine: {engine_label()}; random legal play, {seconds:g} s per env")
    envs = {"compat env": make_base_env(), "fast path": BalatroGymnasiumEnv(adapter_factory=DirectAdapter)}
    for name, env in envs.items():
        r = measure(env, seconds, np.random.default_rng(0))
        print(f"{name} ({LABELS[name]}): {r['steps'] / r['seconds']:.0f} steps/s, {r['episodes']} episodes, "
              f"{r['steps']} steps in {r['seconds']:.1f}s, {r['steps'] / max(r['episodes'], 1):.1f} steps/episode, "
              f"mean ante reached {r['mean_ante']:.2f}, wins {r['wins']}, dead ends {r['dead_ends']}")
    env = envs["compat env"]
    print(f"  observation: {type(env.observation_space).__name__} with keys {list(env.observation_space.spaces)}")
    print(f"  action space: compat {envs['compat env'].action_space}, fast path {envs['fast path'].action_space}")


if __name__ == "__main__":
    main(float(sys.argv[1]) if len(sys.argv) > 1 else 20.0)
