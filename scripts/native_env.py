"""The run07/run10 env on the native Rust route (decision 21, `notes/decisions/rust_port/native_obs/plan.md`).

`make_native_env(...)` mirrors `evaluate.make_env(honest_menu=True)` (run07, 500 actions) and
`evaluate.make_env(honest_menu=True, discard_menu=True, actions=640)` (run10): the same `gymnasium.spaces.Dict`
(keys, shapes, dtypes, Box bounds) and `Discrete(A)`, with the whole stack stepped inside `balatro_native`
(built from `native/`, see `notes/decisions/rust_port/native_obs/pieces/A.md`).

Status (piece A): the base layer is ported and proven (G0, A-fixture, A-replay). The pieces below are STUBS
until they land and give zeros or nothing; do not train or evaluate on this env before they do:
  E table + RunWrapper mask   -> reset/step raise UnsupportedError ("piece E not built yet")
  O ObsCompat, [232], reward, run/* and score/* info -> pass-through / reward 0 / no keys
  B hand_summary -> zeros;  C menu, menu_high, menu_hidden -> zeros;  D menu_discard, menu_discard_ratio -> zeros

Every array `reset`, `step` and `action_masks` return is freshly allocated (no buffer reused across calls).

Usage:
    from native_env import make_native_env
    env = make_native_env(seed_prefix="EVAL", honest_menu=True, discard_menu=True, actions=640)
    obs, info = env.reset(seed=785001)
"""
from __future__ import annotations

import gymnasium as gym
import numpy as np

import balatro_native as bn

STUB_PIECES = ("B", "C", "D", "E", "O")   # remove a letter when its piece is merged

_MAX_COUNTS = [8, 5, 2, 10, 5]
_ENTITIES = [("hand_card", 8, 15), ("joker", 5, 15), ("consumable", 2, 7), ("shop_item", 10, 9), ("pack_card", 5, 15)]


def observation_space(actions: int, discard_menu: bool) -> gym.spaces.Dict:
    """The Python stack's observation space: CompatGymEnv's (`jd env/gymnasium_wrapper.py`) plus
    HandSummaryWrapper's keys (`scripts/hand_features.py:209-221`)."""
    s: dict[str, gym.spaces.Space] = {"global": gym.spaces.Box(-np.inf, np.inf, shape=(235,), dtype=np.float32)}
    for name, n, w in _ENTITIES:
        s[name] = gym.spaces.Box(-np.inf, np.inf, shape=(n, w), dtype=np.float32)
    s["entity_counts"] = gym.spaces.Box(low=0, high=np.array(_MAX_COUNTS, dtype=np.float32), shape=(5,),
                                        dtype=np.float32)
    s["hand_summary"] = gym.spaces.Box(low=0.0, high=3.0, shape=(61,), dtype=np.float32)
    s["menu"] = gym.spaces.Box(low=0.0, high=3.0, shape=(actions,), dtype=np.float32)
    s["menu_high"] = gym.spaces.Box(low=0.0, high=3.0, shape=(actions,), dtype=np.float32)
    s["menu_hidden"] = gym.spaces.Box(low=0.0, high=1.0, shape=(actions,), dtype=np.float32)
    if discard_menu:
        s["menu_discard"] = gym.spaces.Box(low=0.0, high=1.0, shape=(actions,), dtype=np.float32)
        s["menu_discard_ratio"] = gym.spaces.Box(low=0.0, high=3.0, shape=(actions,), dtype=np.float32)
    return gym.spaces.Dict(s)


class NativeEnv(gym.Env):
    """One native env. `reset(seed=None)`: a seeded reset plays game seed `str(seed)` with the table RNG
    `default_rng(seed)`; an unseeded one plays `f"{seed_prefix}_{n}"` (n counts every reset) and keeps the RNG."""

    metadata = {"render_modes": []}

    def __init__(self, seed_prefix: str = "EVAL", honest_menu: bool = True, discard_menu: bool = False,
                 actions: int = 500, max_steps: int = 600, discard_draws: int = 6, rng_seed: int | None = None):
        super().__init__()
        if not honest_menu:
            raise ValueError("only honest_menu=True (the run07/run10 envs) is ported")
        self._env = bn.NativeEnv(seed_prefix, actions, max_steps, honest_menu, discard_menu, discard_draws, rng_seed)
        self.observation_space = observation_space(actions, discard_menu)
        self.action_space = gym.spaces.Discrete(actions)
        self._shapes = bn.shapes(actions, discard_menu)
        self.seed_prefix = seed_prefix

    def reset(self, *, seed: int | None = None, options=None):
        super().reset(seed=seed)
        raw, info = self._env.reset(None if seed is None else int(seed))
        return bn.as_arrays(raw, self._shapes), bn.as_info(info)

    def step(self, action):
        raw, reward, term, trunc, info = self._env.step(int(action))
        return bn.as_arrays(raw, self._shapes), float(reward), bool(term), bool(trunc), bn.as_info(info)

    def action_masks(self) -> np.ndarray:
        return np.frombuffer(self._env.action_masks(), dtype=np.uint8).astype(bool)

    def table_tuples(self) -> list:
        return [[t, e, None if c is None else list(c)] for t, e, c in self._env.table_tuples()]

    # read-outs for tests and the oracle
    @property
    def native(self):
        return self._env


def make_native_env(seed_prefix: str = "EVAL", honest_menu: bool = True, discard_menu: bool = False,
                    actions: int = 500, max_steps: int = 600) -> NativeEnv:
    return NativeEnv(seed_prefix=seed_prefix, honest_menu=honest_menu, discard_menu=discard_menu, actions=actions,
                     max_steps=max_steps)
