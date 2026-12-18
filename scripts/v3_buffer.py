"""Compact, zero-copy rollout buffer and no-deepcopy VecNormalize for v3 native training.

Every optimization here is strictly bit-for-bit identical (0.0 ULP) to SB3's MaskableDictRolloutBuffer and VecNormalize:
- Pre-allocates the large observation and action_mask buffers once and reuses them across rollouts instead of
  reallocating ~890 MB on every reset().
- Keeps observations and action_masks in (n_steps, n_envs, ...) layout and indexes (step, env) directly in
  _get_samples(), eliminating swap_and_flatten()'s full duplicate copy (~890 MB) while yielding the exact same
  samples in the exact same order. Small scalar arrays (actions, values, log_probs, advantages, returns) still
  swap_and_flatten in environment order so explained_variance() matches SB3 bit-for-bit.
- Stores action_masks as bool (18 MB vs 72 MB), shop_refs as uint8 when exact integers in 0..255 (72 MB vs 288 MB),
  and the five menu* channels as their 436-slot prefix (68 MB vs 360 MB; table.rs guarantees play/discard slots are
  below 436), transparently widening to full float32 if any unexpected value or nonzero tail ever appears.
- FastVecNormalize skips VecNormalize.normalize_obs()'s copy.deepcopy(obs) when norm_obs=False (NativeVecEnv already
  returns freshly allocated arrays on every step).
"""
from __future__ import annotations

from collections.abc import Generator

import numpy as np
import torch as th
from gymnasium import spaces
from sb3_contrib.common.maskable.buffers import MaskableDictRolloutBuffer, MaskableDictRolloutBufferSamples
from stable_baselines3.common.vec_env import VecNormalize

MENU_PREFIX_KEYS = frozenset({"menu", "menu_high", "menu_hidden", "menu_discard", "menu_discard_ratio"})
MENU_PREFIX_LEN = 436
UINT8_CANDIDATE_KEYS = frozenset({"shop_refs"})


class FastVecNormalize(VecNormalize):
    """VecNormalize that avoids deepcopying every observation dict when norm_obs=False."""

    def normalize_obs(self, obs):
        if not self.norm_obs:
            return obs
        return super().normalize_obs(obs)


class V3RolloutBuffer(MaskableDictRolloutBuffer):
    """Bit-identical, low-memory replacement for MaskableDictRolloutBuffer on v3 Dict spaces."""

    def _init_large_buffers(self) -> None:
        if isinstance(self.action_space, spaces.Discrete):
            mask_dims = int(self.action_space.n)
        elif isinstance(self.action_space, spaces.MultiDiscrete):
            mask_dims = int(sum(self.action_space.nvec))
        elif isinstance(self.action_space, spaces.MultiBinary):
            assert isinstance(self.action_space.n, int)
            mask_dims = 2 * int(self.action_space.n)
        else:
            raise ValueError(f"Unsupported action space {type(self.action_space)}")

        self.mask_dims = mask_dims
        self.action_masks = np.ones((self.buffer_size, self.n_envs, self.mask_dims), dtype=bool)
        self._menu_prefix: dict[str, tuple[int, int]] = {}
        self._uint8_keys: set[str] = set()
        self.observations = {}
        for key, shape in self.obs_shape.items():
            sp = self.observation_space[key]
            if key in MENU_PREFIX_KEYS and len(shape) == 1 and shape[0] > MENU_PREFIX_LEN and sp.dtype == np.float32:
                self._menu_prefix[key] = (MENU_PREFIX_LEN, shape[0])
                self.observations[key] = np.zeros((self.buffer_size, self.n_envs, MENU_PREFIX_LEN), dtype=np.float32)
            elif (
                key in UINT8_CANDIDATE_KEYS
                and isinstance(sp, spaces.Box)
                and sp.dtype == np.float32
                and float(np.min(sp.low)) >= 0.0
                and float(np.max(sp.high)) <= 255.0
            ):
                self._uint8_keys.add(key)
                self.observations[key] = np.zeros((self.buffer_size, self.n_envs, *shape), dtype=np.uint8)
            else:
                self.observations[key] = np.zeros((self.buffer_size, self.n_envs, *shape), dtype=sp.dtype)
        self._large_allocated = True

    def reset(self) -> None:
        if not getattr(self, "_large_allocated", False):
            self._init_large_buffers()
        self.actions = np.zeros((self.buffer_size, self.n_envs, self.action_dim), dtype=self.action_space.dtype)
        self.rewards = np.zeros((self.buffer_size, self.n_envs), dtype=np.float32)
        self.returns = np.zeros((self.buffer_size, self.n_envs), dtype=np.float32)
        self.episode_starts = np.zeros((self.buffer_size, self.n_envs), dtype=np.float32)
        self.values = np.zeros((self.buffer_size, self.n_envs), dtype=np.float32)
        self.log_probs = np.zeros((self.buffer_size, self.n_envs), dtype=np.float32)
        self.advantages = np.zeros((self.buffer_size, self.n_envs), dtype=np.float32)
        self.generator_ready = False
        self.pos = 0
        self.full = False

    def _widen_menu_key(self, key: str) -> None:
        prefix, full_w = self._menu_prefix.pop(key)
        old = self.observations[key]
        wide = np.zeros((self.buffer_size, self.n_envs, full_w), dtype=np.float32)
        if self.pos > 0:
            wide[: self.pos, :, :prefix] = old[: self.pos]
        self.observations[key] = wide

    def _widen_uint8_key(self, key: str) -> None:
        self._uint8_keys.remove(key)
        old = self.observations[key]
        wide = np.zeros((self.buffer_size, self.n_envs, *self.obs_shape[key]), dtype=np.float32)
        if self.pos > 0:
            wide[: self.pos] = old[: self.pos]
        self.observations[key] = wide

    def add(  # type: ignore[override]
        self,
        obs: dict[str, np.ndarray],
        action: np.ndarray,
        reward: np.ndarray,
        episode_start: np.ndarray,
        value: th.Tensor,
        log_prob: th.Tensor,
        action_masks: np.ndarray | None = None,
    ) -> None:
        if len(log_prob.shape) == 0:
            log_prob = log_prob.reshape(-1, 1)

        pos = self.pos
        if action_masks is not None:
            self.action_masks[pos] = np.asarray(action_masks, dtype=bool).reshape((self.n_envs, self.mask_dims))

        for key in self.observations:
            arr = np.asarray(obs[key])
            if key in self._menu_prefix:
                prefix, _ = self._menu_prefix[key]
                if arr[:, prefix:].any():
                    self._widen_menu_key(key)
                    self.observations[key][pos] = arr
                else:
                    self.observations[key][pos] = arr[:, :prefix]
            elif key in self._uint8_keys:
                u8 = arr.astype(np.uint8)
                if np.array_equal(u8, arr):
                    self.observations[key][pos] = u8
                else:
                    self._widen_uint8_key(key)
                    self.observations[key][pos] = arr
            else:
                if isinstance(self.observation_space.spaces[key], spaces.Discrete):
                    arr = arr.reshape((self.n_envs,) + self.obs_shape[key])
                self.observations[key][pos] = arr

        self.actions[pos] = np.asarray(action).reshape((self.n_envs, self.action_dim))
        self.rewards[pos] = np.asarray(reward)
        self.episode_starts[pos] = np.asarray(episode_start)
        self.values[pos] = value.detach().cpu().numpy().flatten()
        self.log_probs[pos] = log_prob.detach().cpu().numpy()
        self.pos = pos + 1
        if self.pos == self.buffer_size:
            self.full = True

    def get(self, batch_size: int | None = None) -> Generator[MaskableDictRolloutBufferSamples, None, None]:
        assert self.full, ""
        indices = np.random.permutation(self.buffer_size * self.n_envs)
        if not self.generator_ready:
            # Only swap_and_flatten the small scalar arrays (<200 KB); observations & action_masks are indexed directly.
            for tensor in ("actions", "values", "log_probs", "advantages", "returns"):
                self.__dict__[tensor] = self.swap_and_flatten(self.__dict__[tensor])
            self.generator_ready = True

        if batch_size is None:
            batch_size = self.buffer_size * self.n_envs

        start_idx = 0
        total = self.buffer_size * self.n_envs
        while start_idx < total:
            yield self._get_samples(indices[start_idx : start_idx + batch_size])
            start_idx += batch_size

    def _get_samples(self, batch_inds: np.ndarray, env: VecNormalize | None = None) -> MaskableDictRolloutBufferSamples:
        env_idx = batch_inds // self.buffer_size
        step_idx = batch_inds % self.buffer_size
        flat_idx = step_idx * self.n_envs + env_idx
        total = self.buffer_size * self.n_envs
        n = len(batch_inds)
        obs_out: dict[str, th.Tensor] = {}
        for key, buf in self.observations.items():
            flat = buf.reshape(total, *buf.shape[2:])
            if key in self._menu_prefix:
                prefix, full_w = self._menu_prefix[key]
                out = th.zeros((n, full_w), dtype=th.float32, device=self.device)
                out[:, :prefix] = th.as_tensor(flat[flat_idx], device=self.device)
                obs_out[key] = out
            else:
                obs_out[key] = self.to_torch(flat[flat_idx])
        flat_masks = self.action_masks.reshape(total, self.mask_dims)
        return MaskableDictRolloutBufferSamples(
            observations=obs_out,
            actions=self.to_torch(self.actions[batch_inds].astype(np.float32, copy=False)),
            old_values=self.to_torch(self.values[batch_inds].flatten()),
            old_log_prob=self.to_torch(self.log_probs[batch_inds].flatten()),
            advantages=self.to_torch(self.advantages[batch_inds].flatten()),
            returns=self.to_torch(self.returns[batch_inds].flatten()),
            action_masks=self.to_torch(flat_masks[flat_idx]),
        )
