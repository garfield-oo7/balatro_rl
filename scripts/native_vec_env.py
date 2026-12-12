"""SB3 vector env of native run07/run10 envs stepped in parallel in Rust (piece F, decision 21).

`NativeVecEnv(VecEnv)` holds N independent native envs (each exactly `native_env.NativeEnv`) inside one
`balatro_native._native.NativeVecEnv`, which steps them on a thread pool with the GIL released. The protocol is
`DummyVecEnv`'s (SB3 2.9.0, `stable_baselines3/common/vec_env/dummy_vec_env.py`) over Python `NativeEnv`s:

* `step_wait`: same-step autoreset (`reset()` with no seed and no options) for an env that terminated or truncated;
  its `info["TimeLimit.truncated"] = truncated and not terminated` (every env), `info["terminal_observation"]` the
  step's own observation dict; `reset_infos[i]` the autoreset's info. Rewards float32, dones bool.
* `reset`: env i reset with `self._seeds[i]` (`seed(s)` sets `s + i`; used once, later resets unseeded) and its
  options when non-empty (the native env ignores options, as `NativeEnv.reset` does).
* `get_attr`/`set_attr`/`env_method`/`env_is_wrapped`/`has_attr` act on `self.envs`: one `NativeEnvSlot` per env,
  a `native_env.NativeEnv` whose Rust half is env i of the vector, so `env_method("step", ...)` steps env i alone
  (no autoreset), as DummyVecEnv calls the env. `env_method("action_masks")` (sb3-contrib's `get_action_masks`)
  takes one Rust call for all envs; `action_masks()` returns the stacked `(n, A)` masks.
* Every array returned (observations, terminal observations, masks, rewards, dones) is freshly allocated: no later
  call writes into it, and it outlives `close()` (plan amendment 1).

Errors: an engine error in any env raises (the lowest env index's) after all envs were stepped; DummyVecEnv would
have stopped at the failing env. Before it propagates, `crash_capture` writes the failing candidates' state to a capture
file (shop04 plan R5); the exception itself is unchanged.

Usage:
    from native_vec_env import make_native_vec_env
    venv = make_native_vec_env(8, seed_prefix="TRAIN", honest_menu=True, discard_menu=True, actions=640, threads=4)
    venv.seed(785001); obs = venv.reset()
"""
from __future__ import annotations

import os
from collections import OrderedDict
from collections.abc import Sequence
from typing import Any

import numpy as np
from stable_baselines3.common.vec_env.base_vec_env import VecEnv, VecEnvIndices, VecEnvObs, VecEnvStepReturn
from stable_baselines3.common.vec_env.util import obs_space_info

import balatro_native as bn
from balatro_native import _native
from native_env import NativeEnv, config_kwargs, default_shop_rows
from crash_capture import step_one_captured, step_vec_captured


class _EnvRef:
    """Env `i` of a `_native.NativeVecEnv` with `balatro_native.NativeEnv`'s surface (what `NativeEnv._env` is)."""

    __slots__ = ("_v", "_i")

    def __init__(self, vec, i: int):
        self._v, self._i = vec, i

    def reset(self, seed=None):
        return self._v.reset_one(self._i, seed)

    def step(self, a):
        return self._v.step_one(self._i, a)

    def action_masks(self):
        return self._v.action_masks_one(self._i)

    def table_tuples(self):
        return self._v.table_tuples_one(self._i)

    def wrapper_state_json(self):
        return self._v.wrapper_state_json(self._i)

    def snapshot(self):
        return self._v.snapshot(self._i)

    def state_hash(self):
        return self._v.state_hash(self._i)

    @property
    def phase(self):
        return self._v.phase(self._i)

    @property
    def game_seed(self):
        return self._v.game_seed(self._i)

    @property
    def episode_count(self):
        return self._v.episode_count(self._i)

    @episode_count.setter
    def episode_count(self, n):
        self._v.set_episode_count(self._i, int(n))

    @property
    def step_count(self):
        return self._v.step_count(self._i)

    @property
    def actions(self):
        return self._v.actions(self._i)

    @property
    def obs_version(self):
        return self._v.obs_version(self._i)

    @property
    def np_rng_state(self):
        return self._v.np_rng_state(self._i)

    @np_rng_state.setter
    def np_rng_state(self, t):
        self._v.set_np_rng_state(self._i, t)


class NativeEnvSlot(NativeEnv):
    """Env `i` of a NativeVecEnv as a `native_env.NativeEnv` (same spaces, attributes and methods)."""

    def __init__(self, vec, i: int, **kwargs):
        super().__init__(**kwargs)
        self._env = _EnvRef(vec, i)      # replaces the env NativeEnv.__init__ built (never reset, so no game)
        self.index = i


class NativeVecEnv(VecEnv):
    """N native envs; env i plays `seed_prefixes[i]`. `threads` (default min(N, cpu count)) step them."""

    def __init__(self, seed_prefixes: Sequence[str], honest_menu: bool = True, discard_menu: bool = False,
                 actions: int = 500, max_steps: int = 600, discard_draws: int = 6, threads: int | None = None,
                 rng_seeds: Sequence[int | None] | None = None, shop_actions: bool = False, shop_cap: int | None = None,
                 shop_swaps: bool = False, *, obs_version: str = "v1", reward_mode: str = "legacy",
                 shop_visit_cap: int | None = None):
        n = len(seed_prefixes)
        kw = config_kwargs(obs_version, reward_mode, shop_visit_cap)    # v1 legacy: the pre-shop09 calls, unchanged
        if threads is None:
            threads = max(1, min(n, os.cpu_count() or 1))
        self._vec = _native.NativeVecEnv(list(seed_prefixes), actions, max_steps, honest_menu, discard_menu,
                                         discard_draws, threads, None if rng_seeds is None else list(rng_seeds),
                                         shop_actions, (shop_cap or default_shop_rows(obs_version)) if shop_actions else None,
                                         shop_swaps, **kw)
        self.envs = [NativeEnvSlot(self._vec, i, seed_prefix=p, honest_menu=honest_menu, discard_menu=discard_menu,
                                   actions=actions, max_steps=max_steps, discard_draws=discard_draws,
                                   shop_actions=shop_actions, shop_cap=shop_cap, shop_swaps=shop_swaps, **kw)
                     for i, p in enumerate(seed_prefixes)]
        env = self.envs[0]
        super().__init__(n, env.observation_space, env.action_space)
        self.keys, shapes, _ = obs_space_info(self.observation_space)
        self._shapes = {k: tuple(shapes[k]) for k in self.keys}
        self._n_actions = actions
        self.obs_version = obs_version
        self.reward_mode = reward_mode
        self.shop_visit_cap = shop_visit_cap
        self.metadata = env.metadata
        self.actions: np.ndarray | None = None

    @property
    def threads(self) -> int:
        return self._vec.threads

    # ------------------------------------------------------------------ the vector protocol
    def _stacked(self, raw: dict) -> VecEnvObs:
        n = self.num_envs
        dt = self.envs[0]._dtypes                    # keys stored in another dtype than the module's float32
        out = OrderedDict((k, np.frombuffer(raw[k], dtype=np.float32).reshape((n, *self._shapes[k]))) for k in self.keys)
        for k in dt:
            out[k] = out[k].astype(dt[k])
        return out

    def reset(self) -> VecEnvObs:
        seeds = [None if s is None else int(s) for s in self._seeds]
        raw, infos = self._vec.reset(seeds)          # options: ignored by the native env (NativeEnv.reset)
        for i, info in enumerate(infos):
            self.reset_infos[i] = bn.as_info(info)
        self._reset_seeds()
        self._reset_options()
        return self._stacked(raw)

    def step_async(self, actions: np.ndarray) -> None:
        self.actions = actions

    def step_wait(self) -> VecEnvStepReturn:
        acts = [int(self.actions[i]) for i in range(self.num_envs)]
        raw, rewards, term, trunc, infos, terminal, reset_infos = step_vec_captured(self._vec, acts, "NativeVecEnv.step_wait")
        out_infos = []
        for i in range(self.num_envs):
            info = bn.as_info(infos[i])
            info["TimeLimit.truncated"] = trunc[i] and not term[i]
            if terminal[i] is not None:
                info["terminal_observation"] = self.envs[i]._arrays(terminal[i])
                self.reset_infos[i] = bn.as_info(reset_infos[i])
            out_infos.append(info)
        dones = np.array([t or u for t, u in zip(term, trunc)], dtype=bool)
        return self._stacked(raw), np.array(rewards, dtype=np.float32), dones, out_infos

    # ------------------------------------------------------------------ env i alone (the shop04 Spectral layer)
    def phase_of(self, i: int) -> str:
        return self._vec.phase(i)

    def snapshot_of(self, i: int) -> dict:
        import json
        return json.loads(self._vec.snapshot(i))

    def table_of(self, i: int) -> list[tuple]:
        return [(t, e, None if c is None else tuple(c)) for t, e, c in self._vec.table_tuples_one(i)]

    def mask_of(self, i: int) -> np.ndarray:
        return np.frombuffer(self._vec.action_masks_one(i), dtype=np.uint8).astype(bool)

    def game_seed_of(self, i: int) -> str:
        return self._vec.game_seed(i)

    def set_episode_count(self, i: int, n: int) -> None:
        """v3 build plan 2.7 (exact resume): env i's next unseeded reset (its own or the autoreset) plays
        `f"{prefix}_{n}"`."""
        self._vec.set_episode_count(i, int(n))

    def step_one_arrays(self, i: int, a: int, context: dict | None = None):
        """Env i alone, no autoreset (`step_one`), with the crash capture: (obs arrays, reward, terminated, truncated,
        info), the arrays freshly allocated."""
        raw, r, term, trunc, info = step_one_captured(self._vec, i, int(a), "NativeVecEnv.step_one_arrays", context)
        return self.envs[i]._arrays(raw), float(r), bool(term), bool(trunc), bn.as_info(info)

    def step_one_scripted(self, i: int, a: int, sort_id: int, context: dict | None = None):
        """shop26 Stage C: env i alone, one scripted SwapJokersLeft at table index `a` moving the joker `sort_id`
        (`NativeEnv::step_scripted`: no step cost, no agent step, the step cap raised by one; any guard failure raises,
        after the crash capture). No autoreset. Returns what `step_one_arrays` returns."""
        from crash_capture import capture_native, native_pre
        pre = native_pre(self._vec, {i: int(a)}, indices=[i])
        try:
            raw, r, term, trunc, info = self._vec.step_one_scripted(i, int(a), int(sort_id))
        except Exception as exc:
            capture_native(self._vec, pre, exc, "NativeVecEnv.step_one_scripted", {"sort_id": int(sort_id), **(context or {})})
            raise
        return self.envs[i]._arrays(raw), float(r), bool(term), bool(trunc), bn.as_info(info)

    def max_steps_of(self, i: int) -> int:
        """Env i's current step cap (scripted steps raise it by one each; a reset restores the configured cap)."""
        return int(self._vec.max_steps(i))

    def inject_snapshot_of(self, i: int, snapshot_text: str) -> dict:
        """Tests only: `NativeEnv::inject_snapshot` on env i (same phase required); the refreshed observation arrays."""
        return self.envs[i]._arrays(self._vec.inject_snapshot_one(i, snapshot_text))

    def reset_one_arrays(self, i: int):
        """`reset_one(i, None)`: what the vector's own autoreset does (vector.rs `step`)."""
        raw, info = self._vec.reset_one(i, None)
        return self.envs[i]._arrays(raw), bn.as_info(info)

    def action_masks(self, indices: VecEnvIndices = None) -> np.ndarray:
        """The masks of the selected envs, stacked `(len, A)` bool, freshly allocated."""
        idx = list(self._get_indices(indices))
        raw = self._vec.action_masks_all(idx)
        return np.frombuffer(raw, dtype=np.uint8).reshape(len(idx), self._n_actions).astype(bool)

    def close(self) -> None:
        for env in self.envs:
            env.close()
        self._vec.close()

    def get_images(self) -> Sequence[np.ndarray | None]:
        return [None for _ in self.envs]

    # ------------------------------------------------------------------ attributes (DummyVecEnv's bodies)
    def get_attr(self, attr_name: str, indices: VecEnvIndices = None) -> list[Any]:
        return [env_i.get_wrapper_attr(attr_name) for env_i in self._get_target_envs(indices)]

    def set_attr(self, attr_name: str, value: Any, indices: VecEnvIndices = None) -> None:
        for env_i in self._get_target_envs(indices):
            setattr(env_i, attr_name, value)

    def env_method(self, method_name: str, *method_args, indices: VecEnvIndices = None, **method_kwargs) -> list[Any]:
        if method_name == "action_masks" and not method_args and not method_kwargs:
            return list(self.action_masks(indices))   # one Rust call; rows of one fresh array
        return [env_i.get_wrapper_attr(method_name)(*method_args, **method_kwargs)
                for env_i in self._get_target_envs(indices)]

    def env_is_wrapped(self, wrapper_class, indices: VecEnvIndices = None) -> list[bool]:
        from stable_baselines3.common import env_util
        return [env_util.is_wrapped(env_i, wrapper_class) for env_i in self._get_target_envs(indices)]

    def _get_target_envs(self, indices: VecEnvIndices) -> list:
        return [self.envs[i] for i in self._get_indices(indices)]


def make_native_vec_env(n_envs: int, seed_prefix: str = "TRAIN", honest_menu: bool = True, discard_menu: bool = False,
                        actions: int = 500, max_steps: int = 600, threads: int | None = None,
                        shop_actions: bool = False, shop_cap: int | None = None, *,
                        obs_version: str = "v1", reward_mode: str = "legacy",
                        shop_visit_cap: int | None = None) -> NativeVecEnv:
    """The training factory's envs (`train_ppo_baseline.make_env(i, ...)`: env i plays prefix `f"{seed_prefix}{i}"`;
    pass `seed_prefix=f"TRAIN{seed}x"` for `--seed-in-prefix`)."""
    return NativeVecEnv([f"{seed_prefix}{i}" for i in range(n_envs)], honest_menu=honest_menu, discard_menu=discard_menu,
                        actions=actions, max_steps=max_steps, threads=threads, shop_actions=shop_actions,
                        shop_cap=shop_cap, obs_version=obs_version, reward_mode=reward_mode,
                        shop_visit_cap=shop_visit_cap)
