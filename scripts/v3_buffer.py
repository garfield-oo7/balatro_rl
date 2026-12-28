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

import json
import os
from collections.abc import Generator

import numpy as np
import torch as th
from gymnasium import spaces
from sb3_contrib import MaskablePPO
from sb3_contrib.common.maskable.buffers import MaskableDictRolloutBuffer, MaskableDictRolloutBufferSamples
from sb3_contrib.common.maskable.utils import get_action_masks, is_masking_supported
from stable_baselines3.common.callbacks import CallbackList
from stable_baselines3.common.utils import explained_variance, obs_as_tensor
from stable_baselines3.common.vec_env import VecEnvWrapper, VecNormalize

import v3_callbacks

v3_callbacks.rollout_callback(CallbackList)

MENU_PREFIX_KEYS = frozenset({"menu", "menu_high", "menu_hidden", "menu_discard", "menu_discard_ratio"})
MENU_PREFIX_LEN = 436
UINT8_CANDIDATE_KEYS = frozenset({"shop_refs"})
V3_MICROBATCH_SIZE = 256

_ORIG_GET_ACTION_MASKS = get_action_masks
_ORIG_VEC_ENV_WRAPPER_ENV_METHOD = VecEnvWrapper.env_method
_ORIG_VEC_NORM_STEP_WAIT = VecNormalize.step_wait
_ORIG_VEC_NORM_STEP_ASYNC = VecNormalize.step_async
_ORIG_VEC_NORM_STEP = VecNormalize.step
_ORIG_VEC_NORM_NORM_OBS = VecNormalize.normalize_obs
_ORIG_VEC_NORM_NORM_REW = VecNormalize.normalize_reward
_ORIG_VEC_NORM_UPD_REW = VecNormalize._update_reward
try:
    from native_vec_env import NativeVecEnv as _NATIVE_VEC_ENV_CLS
    _ORIG_NATIVE_ENV_METHOD = _NATIVE_VEC_ENV_CLS.env_method
    _ORIG_NATIVE_ACTION_MASKS = _NATIVE_VEC_ENV_CLS.action_masks
    _ORIG_NATIVE_GET_INDICES = _NATIVE_VEC_ENV_CLS._get_indices
    _ORIG_NATIVE_STEP_WAIT = _NATIVE_VEC_ENV_CLS.step_wait
    _ORIG_NATIVE_STEP_ASYNC = _NATIVE_VEC_ENV_CLS.step_async
    _ORIG_NATIVE_STEP = _NATIVE_VEC_ENV_CLS.step
except ImportError:
    _NATIVE_VEC_ENV_CLS = None
    _ORIG_NATIVE_ENV_METHOD = None
    _ORIG_NATIVE_ACTION_MASKS = None
    _ORIG_NATIVE_GET_INDICES = None
    _ORIG_NATIVE_STEP_WAIT = None
    _ORIG_NATIVE_STEP_ASYNC = None
    _ORIG_NATIVE_STEP = None
try:
    from v3_train import RecordingNativeVecEnv as _REC_NATIVE_VEC_ENV_CLS
    _ORIG_REC_STEP_WAIT = _REC_NATIVE_VEC_ENV_CLS.step_wait
except ImportError:
    _REC_NATIVE_VEC_ENV_CLS = None
    _ORIG_REC_STEP_WAIT = None


class FastVecNormalize(VecNormalize):
    """VecNormalize that avoids deepcopying every observation dict when norm_obs=False,
    and keeps returns undiscounted (`gamma = 1.0`) on `--joker-moves` sub-steps."""

    def normalize_obs(self, obs):
        if not self.norm_obs:
            return obs
        return super().normalize_obs(obs)

    def step_wait(self):
        obs, rewards, dones, infos = self.venv.step_wait()
        self.old_obs = obs
        self.old_reward = rewards
        if self.training and self.norm_obs:
            if isinstance(obs, dict) and isinstance(self.obs_rms, dict):
                for key in self.obs_rms.keys():
                    self.obs_rms[key].update(obs[key])
            else:
                self.obs_rms.update(obs)
        obs = self.normalize_obs(obs)
        if self.training:
            sub = np.fromiter((bool(i.get("substep", False)) for i in infos), dtype=bool, count=len(infos))
            if sub.any():
                g = np.where(sub, 1.0, self.gamma)
                self.returns = self.returns * g + rewards
                self.ret_rms.update(self.returns)
            else:
                self._update_reward(rewards)
        rewards = self.normalize_reward(rewards)
        self.returns[dones] = 0.0
        return obs, rewards, dones, infos


_ORIG_FAST_VEC_NORM_NORM_OBS = FastVecNormalize.normalize_obs
_ORIG_FAST_VEC_NORM_STEP_WAIT = FastVecNormalize.step_wait


def _infos_only(callback) -> bool:
    """Only the trainer's own callbacks can defer rewards and omit the rest of the step locals."""
    return (type(callback) is CallbackList and bool(callback.callbacks)
            and v3_callbacks.unchanged(callback)
            and all(type(cb) is not CallbackList and v3_callbacks.unchanged(cb) for cb in callback.callbacks))


def _fast_native_rollout_stack(env):
    """If `env` is a plain unmodified (0 or 1 FastVecNormalize/VecNormalize with norm_obs=False) over
    NativeVecEnv / RecordingNativeVecEnv whose Rust `_vec` supports `step_compact_into`, return
    `(base, vn_or_none, is_recording, is_unmodified_fn)`, else None."""
    if _NATIVE_VEC_ENV_CLS is None or get_action_masks is not _ORIG_GET_ACTION_MASKS:
        return None
    vn = None
    cur = env
    if type(cur) in (FastVecNormalize, VecNormalize):
        vn = cur
        if vn.norm_obs:
            return None
        cur = vn.venv
    if type(cur) not in tuple(c for c in (_NATIVE_VEC_ENV_CLS, _REC_NATIVE_VEC_ENV_CLS) if c is not None):
        return None
    base = cur
    vec = getattr(base, "_vec", None)
    if vec is None or not (
        hasattr(vec, "bind_rollout_buffer")
        and hasattr(vec, "step_compact_into")
        and hasattr(vec, "current_obs")
        and hasattr(vec, "action_masks_all")
        and hasattr(base, "_n_actions")
    ):
        return None
    is_rec = _REC_NATIVE_VEC_ENV_CLS is not None and isinstance(base, _REC_NATIVE_VEC_ENV_CLS)
    n_envs = base.num_envs
    n_act = base._n_actions
    expected_step_wait = _ORIG_REC_STEP_WAIT if is_rec else _ORIG_NATIVE_STEP_WAIT
    vn_blocked = frozenset({"env_method", "step", "step_wait", "step_async", "normalize_obs", "normalize_reward", "_update_reward"})
    base_blocked = frozenset({"env_method", "action_masks", "_get_indices", "step", "step_wait", "step_async"})
    vn_type = type(vn) if vn is not None else None
    vn_dict = vn.__dict__ if vn is not None else None
    exp_no = (_ORIG_FAST_VEC_NORM_NORM_OBS if vn_type is FastVecNormalize else _ORIG_VEC_NORM_NORM_OBS) if vn is not None else None
    exp_sw = (_ORIG_FAST_VEC_NORM_STEP_WAIT if vn_type is FastVecNormalize else _ORIG_VEC_NORM_STEP_WAIT) if vn is not None else None
    base_type = type(base)
    base_dict = base.__dict__
    g_ns = globals()

    def _is_unmodified() -> bool:
        if g_ns["get_action_masks"] is not _ORIG_GET_ACTION_MASKS:
            return False
        if vn is not None:
            if (
                type(vn) is not vn_type
                or vn_type not in (FastVecNormalize, VecNormalize)
                or vn.venv is not base
                or vn.norm_obs
                or not vn_blocked.isdisjoint(vn_dict)
                or vn_type.env_method is not _ORIG_VEC_ENV_WRAPPER_ENV_METHOD
                or vn_type.step_wait is not exp_sw
                or vn_type.step_async is not _ORIG_VEC_NORM_STEP_ASYNC
                or vn_type.step is not _ORIG_VEC_NORM_STEP
                or vn_type.normalize_obs is not exp_no
                or vn_type.normalize_reward is not _ORIG_VEC_NORM_NORM_REW
                or vn_type._update_reward is not _ORIG_VEC_NORM_UPD_REW
            ):
                return False
        if (
            type(base) is not base_type
            or not base_blocked.isdisjoint(base_dict)
            or base_type.env_method is not _ORIG_NATIVE_ENV_METHOD
            or base_type.action_masks is not _ORIG_NATIVE_ACTION_MASKS
            or base_type._get_indices is not _ORIG_NATIVE_GET_INDICES
            or base_type.step_wait is not expected_step_wait
            or base_type.step_async is not _ORIG_NATIVE_STEP_ASYNC
            or base_type.step is not _ORIG_NATIVE_STEP
            or base._vec is not vec
            or base.num_envs != n_envs
            or base._n_actions != n_act
        ):
            return False
        return True

    if not _is_unmodified():
        return None
    return base, vn, is_rec, _is_unmodified


def _fast_native_mask_getter(env):
    """If `env` is a plain (Fast)VecNormalize stack over unmodified NativeVecEnv/RecordingNativeVecEnv, return a
    zero-copy uint8 `(n_envs, A)` mask reader that rechecks class/instance overrides on every call against the
    original unbound methods captured at import time and falls back to SB3 `get_action_masks(env)` immediately
    if any restriction is installed mid-rollout."""
    if _NATIVE_VEC_ENV_CLS is None or get_action_masks is not _ORIG_GET_ACTION_MASKS:
        return None
    wrappers = []
    cur = env
    while type(cur) in (FastVecNormalize, VecNormalize):
        wrappers.append(cur)
        cur = cur.venv
    if not (
        isinstance(cur, _NATIVE_VEC_ENV_CLS)
        and hasattr(cur, "_vec")
        and hasattr(cur._vec, "action_masks_all")
        and hasattr(cur, "_n_actions")
    ):
        return None
    base = cur
    vec = base._vec
    n_envs = base.num_envs
    n_act = base._n_actions
    all_idx = list(range(n_envs))
    chain = tuple((wrappers[i], wrappers[i + 1] if i + 1 < len(wrappers) else base) for i in range(len(wrappers)))

    def _is_unmodified() -> bool:
        if get_action_masks is not _ORIG_GET_ACTION_MASKS:
            return False
        for w, expected_next in chain:
            wt = type(w)
            if (
                wt not in (FastVecNormalize, VecNormalize)
                or wt.env_method is not _ORIG_VEC_ENV_WRAPPER_ENV_METHOD
                or "env_method" in w.__dict__
                or w.venv is not expected_next
            ):
                return False
        bt = type(base)
        bd = base.__dict__
        if (
            "env_method" in bd
            or "action_masks" in bd
            or "_get_indices" in bd
            or bt.env_method is not _ORIG_NATIVE_ENV_METHOD
            or bt.action_masks is not _ORIG_NATIVE_ACTION_MASKS
            or bt._get_indices is not _ORIG_NATIVE_GET_INDICES
            or base._vec is not vec
            or base.num_envs != n_envs
            or base._n_actions != n_act
        ):
            return False
        return True

    if not _is_unmodified():
        return None

    def _get() -> np.ndarray:
        if not _is_unmodified():
            return get_action_masks(env)
        return np.frombuffer(vec.action_masks_all(all_idx), dtype=np.uint8).reshape(n_envs, n_act)

    return _get


def _float_to_u8_into(arr: np.ndarray, dst: np.ndarray) -> bool:
    """Zero-allocation exact float32->uint8 write into `dst`; returns False if widening to float32 is needed."""
    try:
        import v3_amx
    except ImportError:
        u8 = arr.astype(np.uint8)
        if np.array_equal(u8.astype(np.float32), arr):
            dst[...] = u8
            return True
        return False
    return v3_amx.float_to_u8_exact(arr, dst)


class V3RolloutBuffer(MaskableDictRolloutBuffer):
    """Bit-identical, low-memory replacement for MaskableDictRolloutBuffer on v3 Dict spaces."""

    def __init__(self, *args, substep_gamma: float = 1.0, substep_lambda: float = 1.0, **kwargs) -> None:
        sg = float(substep_gamma)
        sl = float(substep_lambda)
        if not (np.isfinite(sg) and 0.0 < sg <= 1.0):
            raise ValueError(f"substep_gamma must be finite in (0, 1], got {substep_gamma!r}")
        if not (np.isfinite(sl) and 0.0 < sl <= 1.0):
            raise ValueError(f"substep_lambda must be finite in (0, 1], got {substep_lambda!r}")
        self.substep_gamma = sg
        self.substep_lambda = sl
        super().__init__(*args, **kwargs)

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
        self._rebuild_fast_add_plan()

    def _rebuild_fast_add_plan(self) -> None:
        self._plain_keys = tuple(
            k for k in self.observations
            if k not in self._menu_prefix and k not in self._uint8_keys
            and not isinstance(self.observation_space.spaces[k], spaces.Discrete)
        )
        self._menu_keys_list = tuple(self._menu_prefix.keys())
        self._uint8_keys_list = tuple(self._uint8_keys)
        self._plain_srcs = np.empty(len(self._plain_keys), dtype=np.uint64)
        self._plain_dsts = np.empty(len(self._plain_keys), dtype=np.uint64)
        self._plain_bytes = np.array(
            [self.observations[k][0].nbytes for k in self._plain_keys], dtype=np.int64
        )
        self._plain_dtypes = tuple(self.observations[k].dtype for k in self._plain_keys)
        self._plain_shapes = tuple(self.observations[k].shape[1:] for k in self._plain_keys)
        self._menu_srcs = np.empty(len(self._menu_keys_list), dtype=np.uint64)
        self._menu_dsts = np.empty(len(self._menu_keys_list), dtype=np.uint64)
        self._menu_step_bytes = tuple(int(self.observations[k][0].nbytes) for k in self._menu_keys_list)
        self._masks_step_bytes = int(self.action_masks[0].nbytes)
        if self._menu_keys_list:
            p0, w0 = self._menu_prefix[self._menu_keys_list[0]]
            same_menu = all(self._menu_prefix[k] == (p0, w0) for k in self._menu_keys_list)
            self._menu_fast_pw = (p0, w0) if same_menu else None
        else:
            self._menu_fast_pw = (0, 0)
        self._has_discrete_obs = any(
            isinstance(self.observation_space.spaces[k], spaces.Discrete) for k in self.observations
        )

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
        self.substeps = np.zeros((self.buffer_size, self.n_envs), dtype=np.uint8)
        self.generator_ready = False
        self.pos = 0
        self.full = False

    def infer_substeps_from_pending(
        self,
        next_pending: np.ndarray | None,
        dones: np.ndarray,
        next_tarot_pending: np.ndarray | None = None,
        next_hand_pending: np.ndarray | None = None,
    ) -> None:
        """Populate `self.substeps` (`0=commit, 1=joker_move, 2=tarot, 3=hand_move`) when filled by SB3's base collect_rollouts."""
        has_p = "pending" in self.observations
        has_tp = "tarot_pending" in self.observations
        has_hp = "hand_pending" in self.observations
        if not has_p and not has_tp and not has_hp:
            return
        T = self.buffer_size
        sub = np.zeros((T, self.n_envs), dtype=np.uint8)
        if has_tp:
            tp = self.observations["tarot_pending"][:, :, 0] > 0.5
            tr = tp.copy()
            if T > 1:
                tr[:-1] |= (self.episode_starts[1:] < 0.5) & tp[1:]
            if next_tarot_pending is not None:
                tr[T - 1] |= (~np.asarray(dones, dtype=bool)) & (np.asarray(next_tarot_pending)[:, 0] > 0.5)
            sub[tr] = 2
        if has_hp:
            hp_sub = (self.observations["hand_pending"][:, :, 1] > 0.5) | (self.observations["hand_pending"][:, :, 2] > 0.5)
            hm = hp_sub.copy()
            if T > 1:
                hm[:-1] |= (self.episode_starts[1:] < 0.5) & hp_sub[1:]
            if next_hand_pending is not None:
                nhp = np.asarray(next_hand_pending)
                nhp_sub = (nhp[:, 1] > 0.5) | (nhp[:, 2] > 0.5)
                hm[T - 1] |= (~np.asarray(dones, dtype=bool)) & nhp_sub
            sub[hm & (sub == 0)] = 3
        if has_p:
            p_sub = (self.observations["pending"][:, :, 1] > 0.5) | (self.observations["pending"][:, :, 2] > 0.5)
            if not has_hp:
                p_sub = self.observations["pending"][:, :, 0] <= 0.5
                if has_tp:
                    p_sub = p_sub & ~(self.observations["tarot_pending"][:, :, 0] > 0.5)
            mv = p_sub.copy()
            if T > 1:
                mv[:-1] |= (self.episode_starts[1:] < 0.5) & p_sub[1:]
            if next_pending is not None:
                np_arr = np.asarray(next_pending)
                if has_hp:
                    np_sub = (np_arr[:, 1] > 0.5) | (np_arr[:, 2] > 0.5)
                else:
                    np_sub = np_arr[:, 0] <= 0.5
                    if next_tarot_pending is not None:
                        np_sub = np_sub & ~(np.asarray(next_tarot_pending)[:, 0] > 0.5)
                mv[T - 1] |= (~np.asarray(dones, dtype=bool)) & np_sub
            sub[mv & (sub == 0)] = 1
        self.substeps[:] = sub

    def compute_returns_and_advantage(self, last_values: th.Tensor, dones: np.ndarray) -> None:
        if not self.substeps.any():
            return super().compute_returns_and_advantage(last_values, dones)
        last_vals = last_values.clone().cpu().numpy().flatten()
        last_gae_lam = 0
        for step in reversed(range(self.buffer_size)):
            if step == self.buffer_size - 1:
                next_non_terminal = 1.0 - dones.astype(np.float32)
                next_values = last_vals
            else:
                next_non_terminal = 1.0 - self.episode_starts[step + 1]
                next_values = self.values[step + 1]
            sk = self.substeps[step]
            is_mv = (sk == 1) | (sk == 3)
            is_tr = (sk == 2)
            g = np.where(is_tr, 1.0, np.where(is_mv, self.substep_gamma, self.gamma))
            lam = np.where(is_tr, 1.0, np.where(is_mv, self.substep_lambda, self.gae_lambda))
            delta = self.rewards[step] + g * next_values * next_non_terminal - self.values[step]
            last_gae_lam = delta + g * lam * next_non_terminal * last_gae_lam
            self.advantages[step] = last_gae_lam
        self.returns = self.advantages + self.values

    def _widen_menu_key(self, key: str) -> None:
        prefix, full_w = self._menu_prefix.pop(key)
        old = self.observations[key]
        wide = np.zeros((self.buffer_size, self.n_envs, full_w), dtype=np.float32)
        if self.pos > 0:
            wide[: self.pos, :, :prefix] = old[: self.pos]
        self.observations[key] = wide
        self._rebuild_fast_add_plan()

    def _widen_uint8_key(self, key: str) -> None:
        self._uint8_keys.remove(key)
        old = self.observations[key]
        wide = np.zeros((self.buffer_size, self.n_envs, *self.obs_shape[key]), dtype=np.float32)
        if self.pos > 0:
            wide[: self.pos] = old[: self.pos]
        self.observations[key] = wide
        self._rebuild_fast_add_plan()

    def _try_add_obs_fast_c(self, obs: dict[str, np.ndarray], pos: int, action_masks: np.ndarray | None) -> bool:
        if pos < 0 or pos >= self.buffer_size or self._has_discrete_obs or self._menu_fast_pw is None:
            return False
        try:
            import v3_amx
        except ImportError:
            return False
        lib = v3_amx._load_amx_lib()
        if lib is None:
            return False

        # Derive destination pointers live from current buffer arrays (safe across deepcopy, replacement, or read-only views!)
        p_srcs = self._plain_srcs
        p_dsts = self._plain_dsts
        p_bytes = self._plain_bytes
        for i, k in enumerate(self._plain_keys):
            arr = obs[k]
            dst_buf = self.observations[k]
            exp_shape = self._plain_shapes[i]
            exp_dtype = self._plain_dtypes[i]
            if not (
                isinstance(arr, np.ndarray) and arr.dtype == exp_dtype and arr.shape == exp_shape and arr.flags.c_contiguous
                and isinstance(dst_buf, np.ndarray) and dst_buf.dtype == exp_dtype
                and dst_buf.shape == (self.buffer_size, *exp_shape)
                and dst_buf.flags.c_contiguous and dst_buf.flags.writeable
            ):
                return False
            p_srcs[i] = arr.ctypes.data
            p_dsts[i] = dst_buf.ctypes.data + pos * int(p_bytes[i])

        m_prefix, m_full = self._menu_fast_pw
        m_srcs = self._menu_srcs
        m_dsts = self._menu_dsts
        m_sbytes = self._menu_step_bytes
        for i, k in enumerate(self._menu_keys_list):
            arr = obs[k]
            dst_buf = self.observations[k]
            if not (
                isinstance(arr, np.ndarray) and arr.dtype == np.float32 and arr.shape == (self.n_envs, m_full) and arr.flags.c_contiguous
                and isinstance(dst_buf, np.ndarray) and dst_buf.dtype == np.float32
                and dst_buf.shape == (self.buffer_size, self.n_envs, m_prefix)
                and dst_buf.flags.c_contiguous and dst_buf.flags.writeable
            ):
                return False
            m_srcs[i] = arr.ctypes.data
            m_dsts[i] = dst_buf.ctypes.data + pos * m_sbytes[i]

        mk_src_ptr = 0
        mk_dst_ptr = 0
        mk_len = 0
        mk_buf = self.action_masks
        if not (
            isinstance(mk_buf, np.ndarray) and mk_buf.dtype == np.bool_
            and mk_buf.shape == (self.buffer_size, self.n_envs, self.mask_dims)
            and mk_buf.flags.c_contiguous and mk_buf.flags.writeable
        ):
            return False
        if action_masks is not None:
            if not (
                isinstance(action_masks, np.ndarray)
                and action_masks.dtype in (np.bool_, np.uint8)
                and action_masks.size == self.n_envs * self.mask_dims
                and action_masks.flags.c_contiguous
            ):
                return False
            mk_src_ptr = action_masks.ctypes.data
            mk_dst_ptr = mk_buf.ctypes.data + pos * self._masks_step_bytes
            mk_len = self.n_envs * self.mask_dims
        else:
            mk_buf[pos] = True

        # Pre-check uint8 destination buffers before doing any writes
        for k in self._uint8_keys_list:
            dst_buf = self.observations[k]
            if not (
                isinstance(dst_buf, np.ndarray) and dst_buf.dtype == np.uint8
                and dst_buf.shape == (self.buffer_size, self.n_envs, *self.obs_shape[k])
                and dst_buf.flags.c_contiguous and dst_buf.flags.writeable
            ):
                return False

        lib.buf_copy_obs_and_masks(
            self.n_envs,
            len(self._plain_keys),
            p_srcs.ctypes.data if len(self._plain_keys) else 0,
            p_dsts.ctypes.data if len(self._plain_keys) else 0,
            self._plain_bytes.ctypes.data if len(self._plain_keys) else 0,
            len(self._menu_keys_list),
            m_srcs.ctypes.data if len(self._menu_keys_list) else 0,
            m_dsts.ctypes.data if len(self._menu_keys_list) else 0,
            m_prefix,
            m_full,
            mk_src_ptr,
            mk_dst_ptr,
            mk_len,
        )

        # NEON exact float32->uint8 for shop_refs (widening cleanly if needed)
        for k in list(self._uint8_keys_list):
            arr = np.asarray(obs[k])
            dst = self.observations[k][pos]
            if arr.dtype == np.float32 and arr.shape == dst.shape and arr.flags.c_contiguous and dst.flags.c_contiguous and dst.flags.writeable:
                ok = bool(lib.float_to_u8_exact(arr.ctypes.data, dst.ctypes.data, int(arr.size)))
            else:
                ok = _float_to_u8_into(arr, dst)
            if not ok:
                self._widen_uint8_key(k)
                self.observations[k][pos] = arr
        return True

    def add(  # type: ignore[override]
        self,
        obs: dict[str, np.ndarray],
        action: np.ndarray,
        reward: np.ndarray,
        episode_start: np.ndarray,
        value: th.Tensor | np.ndarray,
        log_prob: th.Tensor | np.ndarray,
        action_masks: np.ndarray | None = None,
        _menu_tail_zero: bool = False,
        _substep: np.ndarray | None = None,
    ) -> None:
        if len(log_prob.shape) == 0:
            log_prob = log_prob.reshape(-1, 1)

        pos = self.pos
        if not (_menu_tail_zero and self._try_add_obs_fast_c(obs, pos, action_masks)):
            if action_masks is not None:
                self.action_masks[pos] = np.asarray(action_masks, dtype=bool).reshape((self.n_envs, self.mask_dims))
            else:
                self.action_masks[pos] = True

            for key in self.observations:
                arr = np.asarray(obs[key])
                if key in self._menu_prefix:
                    prefix, _ = self._menu_prefix[key]
                    if (not _menu_tail_zero) and arr[:, prefix:].any():
                        self._widen_menu_key(key)
                        self.observations[key][pos] = arr
                    else:
                        self.observations[key][pos] = arr[:, :prefix]
                elif key in self._uint8_keys:
                    if not _float_to_u8_into(arr, self.observations[key][pos]):
                        self._widen_uint8_key(key)
                        self.observations[key][pos] = arr
                else:
                    if isinstance(self.observation_space.spaces[key], spaces.Discrete):
                        arr = arr.reshape((self.n_envs,) + self.obs_shape[key])
                    self.observations[key][pos] = arr

        self.actions[pos] = np.asarray(action).reshape((self.n_envs, self.action_dim))
        self.rewards[pos] = np.asarray(reward)
        self.episode_starts[pos] = np.asarray(episode_start)
        if isinstance(value, np.ndarray):
            self.values[pos] = value.reshape(-1)
        else:
            self.values[pos] = value.detach().cpu().numpy().flatten()
        if isinstance(log_prob, np.ndarray):
            self.log_probs[pos] = log_prob.reshape(-1)
        else:
            self.log_probs[pos] = log_prob.detach().cpu().numpy()
        if _substep is not None:
            self.substeps[pos] = np.asarray(_substep, dtype=np.uint8)
        else:
            self.substeps[pos] = 0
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


class V3MaskablePPO(MaskablePPO):
    """MaskablePPO with exact microbatch gradient accumulation over V3RolloutBuffer.

    Splits each PPO minibatch of `batch_size` (e.g. 2,048) into chunks of `microbatch_size` (e.g. 256) to keep
    peak activation memory small and L2-cache resident. Advantage normalization, `target_kl` early stopping, and
    all logged losses are reduced over the full minibatch in sample order, and `clip_grad_norm_` + `optimizer.step()`
    run once per `batch_size` minibatch.

    `microbatch_size <= 0` disables microbatching and also turns off `_fast_slot_head` on `SlotHeadPolicy` so a
    pre-Package-B checkpoint resumed under `V3MaskablePPO` keeps its exact pre-B update arithmetic.
    """

    def __init__(
        self,
        *args,
        microbatch_size: int | None = None,
        mps_hybrid: bool = False,
        amx_actor: bool = False,
        substep_gamma: float = 1.0,
        substep_lambda: float = 1.0,
        **kwargs,
    ) -> None:
        init_setup = kwargs.get("_init_setup_model", True)
        sg = float(substep_gamma)
        sl = float(substep_lambda)
        if not (np.isfinite(sg) and 0.0 < sg <= 1.0):
            raise ValueError(f"substep_gamma must be finite in (0, 1], got {substep_gamma!r}")
        if not (np.isfinite(sl) and 0.0 < sl <= 1.0):
            raise ValueError(f"substep_lambda must be finite in (0, 1], got {substep_lambda!r}")
        self.substep_gamma = sg
        self.substep_lambda = sl
        self.microbatch_size = int((V3_MICROBATCH_SIZE if init_setup else 0) if microbatch_size is None else microbatch_size)
        self.mps_hybrid = bool(mps_hybrid)
        self.amx_actor = bool(amx_actor)
        self._mps_retired = False
        self._widened_menu_keys: list[str] = []
        self._mps_trainer = None
        self._fast_rollout_actor = None
        self._rollout_binding_cache = None
        self._total_env_steps = 0
        super().__init__(*args, **kwargs)

    def _setup_model(self) -> None:
        super()._setup_model()
        # Leave rollout_buffer_class unset on the model after creating self.rollout_buffer so saved zips do not
        # require `v3_buffer` to be importable on older checkouts.
        if self.rollout_buffer_class is V3RolloutBuffer:
            self.rollout_buffer_class = None
        if isinstance(self.rollout_buffer, V3RolloutBuffer):
            self.rollout_buffer.substep_gamma = float(getattr(self, "substep_gamma", 1.0))
            self.rollout_buffer.substep_lambda = float(getattr(self, "substep_lambda", 1.0))
        if hasattr(self.policy, "_fast_slot_head"):
            self.policy._fast_slot_head = self.microbatch_size > 0
        # Restore per-checkpoint menu widening and MPS/AMX retirement before any rollout/update runs.
        widened = list(getattr(self, "_widened_menu_keys", ()) or ())
        if widened and isinstance(self.rollout_buffer, V3RolloutBuffer):
            for k in widened:
                if k in self.rollout_buffer._menu_prefix:
                    self.rollout_buffer._widen_menu_key(k)
        if getattr(self, "_mps_retired", False):
            self.mps_hybrid = False
            self.amx_actor = False
        self._mps_trainer = None
        self._fast_rollout_actor = None
        self._rollout_binding_cache = None

    def _record_widened_menus(self) -> None:
        buf = getattr(self, "rollout_buffer", None)
        pol = getattr(self, "policy", None)
        if isinstance(buf, V3RolloutBuffer) and pol is not None and hasattr(pol, "menu_keys"):
            widened = set(getattr(self, "_widened_menu_keys", ()) or ())
            widened.update(k for k in pol.menu_keys if k not in buf._menu_prefix)
            self._widened_menu_keys = sorted(widened)

    def _ensure_mps_hybrid(self):
        """Lazily initialize the MPS trainer mirror & fast CPU/AMX rollout actor when `self.mps_hybrid` is enabled."""
        if not self.mps_hybrid or getattr(self, "_mps_retired", False):
            return None
        if self._mps_trainer is not None:
            return self._mps_trainer
        import v3_mps
        if not v3_mps.can_use_mps_hybrid(self.policy, self.rollout_buffer):
            return None
        bs = self.batch_size or (self.rollout_buffer.buffer_size * self.rollout_buffer.n_envs)
        self._mps_trainer = v3_mps.V3MPSHybridTrainer(self.policy, batch_size=bs)
        actor = None
        if getattr(self, "amx_actor", False):
            import v3_amx
            if v3_amx.can_use_amx_actor(self.policy, self.rollout_buffer):
                actor = v3_amx.AMXRolloutActor(self.policy)
        if actor is None:
            actor = v3_mps.FastCPURolloutActor(self.policy)
        self._fast_rollout_actor = actor
        return self._mps_trainer

    def _retire_mps_hybrid(self) -> None:
        """Transfer latest weights + Adam state from MPS to CPU and permanently retire MPS/AMX."""
        if self._mps_trainer is not None:
            self._mps_trainer.sync_weights_to_cpu()
            self._mps_trainer.sync_optimizer_to_cpu()
            self._mps_trainer = None
        self._fast_rollout_actor = None
        self.mps_hybrid = False
        self.amx_actor = False
        self._mps_retired = True
        self._record_widened_menus()

    def _excluded_save_params(self) -> list[str]:
        return super()._excluded_save_params() + [
            "_mps_trainer", "_fast_rollout_actor", "_rollout_binding_cache", "mps_hybrid", "amx_actor",
            "substep_gamma", "substep_lambda",
        ]

    def save(self, *args, **kwargs) -> None:
        self._record_widened_menus()
        if getattr(self, "_widened_menu_keys", None) and (self.mps_hybrid or self._mps_trainer is not None):
            self._retire_mps_hybrid()
        elif self._mps_trainer is not None:
            self._mps_trainer.sync_weights_to_cpu()
            self._mps_trainer.sync_optimizer_to_cpu()
        return super().save(*args, **kwargs)

    def collect_rollouts(
        self,
        env,
        callback,
        rollout_buffer,
        n_rollout_steps: int,
        use_masking: bool = True,
    ) -> bool:
        def _invalidate_binding_shop_dirty() -> None:
            c = getattr(self, "_rollout_binding_cache", None)
            if c is not None:
                c[1].mark_all_dirty()

        def _super_collect() -> bool:
            if not hasattr(self, "_total_env_steps"):
                self._total_env_steps = int(self.num_timesteps)
            jm_flag = bool(getattr(self.policy, "joker_moves", False))
            tarot_flag = bool(getattr(self.policy, "tarot_steps", False))
            hm_flag = bool(getattr(self.policy, "hand_moves", False))
            if not jm_flag and not tarot_flag and not hm_flag:
                t_before = int(self.num_timesteps)
                ok = super(V3MaskablePPO, self).collect_rollouts(env, callback, rollout_buffer, n_rollout_steps, use_masking=use_masking)
                self._total_env_steps += int(self.num_timesteps) - t_before
                return ok

            # CPU fallback with --joker-moves / --tarot-steps / --hand-moves ON: account for substeps BEFORE callback.on_step()
            # and callback.on_rollout_end() so schedules and checkpoint boundaries see real committing steps.
            assert self._last_obs is not None, "No previous observation was provided"
            self.policy.set_training_mode(False)
            n_steps = 0
            action_masks = None
            rollout_buffer.reset()
            if use_masking and not is_masking_supported(env):
                raise ValueError("Environment does not support action masking. Consider using ActionMasker wrapper")

            callback.on_rollout_start()
            is_discrete = isinstance(self.action_space, spaces.Discrete)
            is_v3_buf = isinstance(rollout_buffer, V3RolloutBuffer)
            rollout_mv_substeps = 0
            rollout_tr_substeps = 0
            rollout_hm_substeps = 0
            rollout_env_steps = 0
            while n_steps < n_rollout_steps:
                with th.no_grad():
                    obs_tensor = obs_as_tensor(self._last_obs, self.device)
                    if use_masking:
                        action_masks = get_action_masks(env)
                    actions, values, log_probs = self.policy(obs_tensor, action_masks=action_masks)

                actions = actions.cpu().numpy()
                new_obs, rewards, dones, infos = env.step(actions)

                sub_kind = np.fromiter(
                    (int(info.get("substep_kind", int(bool(info.get("substep", False))))) for info in infos),
                    dtype=np.uint8,
                    count=len(infos),
                )
                n_sub_step = int(np.count_nonzero(sub_kind))
                rollout_mv_substeps += int((sub_kind == 1).sum())
                rollout_tr_substeps += int((sub_kind == 2).sum())
                rollout_hm_substeps += int((sub_kind == 3).sum())
                rollout_env_steps += env.num_envs
                self._total_env_steps += env.num_envs
                self.num_timesteps += int(env.num_envs - n_sub_step)

                callback.update_locals(locals())
                if not callback.on_step():
                    return False

                self._update_info_buffer(infos, dones)
                n_steps += 1

                if is_discrete:
                    actions = actions.reshape(-1, 1)

                for idx, done in enumerate(dones):
                    if (
                        done
                        and infos[idx].get("terminal_observation") is not None
                        and infos[idx].get("TimeLimit.truncated", False)
                    ):
                        terminal_obs = self.policy.obs_to_tensor(infos[idx]["terminal_observation"])[0]
                        with th.no_grad():
                            terminal_value = self.policy.predict_values(terminal_obs)[0]
                        rewards[idx] += self.gamma * terminal_value

                if is_v3_buf:
                    rollout_buffer.add(
                        self._last_obs,
                        actions,
                        rewards,
                        self._last_episode_starts,
                        values,
                        log_probs,
                        action_masks=action_masks,
                        _substep=sub_kind,
                    )
                else:
                    rollout_buffer.add(
                        self._last_obs,
                        actions,
                        rewards,
                        self._last_episode_starts,
                        values,
                        log_probs,
                        action_masks=action_masks,
                    )
                self._last_obs = new_obs
                self._last_episode_starts = dones

            with th.no_grad():
                values = self.policy.predict_values(obs_as_tensor(new_obs, self.device))
            rollout_buffer.compute_returns_and_advantage(last_values=values, dones=dones)
            self.logger.record("time/total_env_steps", int(self._total_env_steps))
            if jm_flag:
                self.logger.record("move/substep_share", float(rollout_mv_substeps) / float(max(rollout_env_steps, 1)))
            if tarot_flag:
                self.logger.record("tarot/tarot_substep_share", float(rollout_tr_substeps) / float(max(rollout_env_steps, 1)))
            if hm_flag:
                self.logger.record("hand_move/substep_share", float(rollout_hm_substeps) / float(max(rollout_env_steps, 1)))
            callback.on_rollout_end()
            return True

        if not (self.mps_hybrid and use_masking and isinstance(rollout_buffer, V3RolloutBuffer)):
            _invalidate_binding_shop_dirty()
            return _super_collect()
        if len(rollout_buffer._menu_prefix) != len(self.policy.menu_keys):
            _invalidate_binding_shop_dirty()
            self._retire_mps_hybrid()
            return _super_collect()
        tr = self._ensure_mps_hybrid()
        actor = self._fast_rollout_actor
        if tr is None or actor is None:
            _invalidate_binding_shop_dirty()
            return _super_collect()

        assert self._last_obs is not None, "No previous observation was provided"
        if not is_masking_supported(env):
            raise ValueError("Environment does not support action masking. Consider using ActionMasker wrapper")

        self.policy.set_training_mode(False)
        actor.refresh_weights()
        rollout_buffer.reset()
        jm_on = bool(getattr(self.policy, "joker_moves", False))
        tarot_on = bool(getattr(self.policy, "tarot_steps", False))
        hm_on = bool(getattr(self.policy, "hand_moves", False))
        sub_modes_on = jm_on or tarot_on or hm_on
        if not hasattr(self, "_total_env_steps"):
            self._total_env_steps = int(self.num_timesteps)
        callback.on_rollout_start()

        n_steps = 0
        prev_threads = th.get_num_threads()
        if prev_threads > 1:
            th.set_num_threads(1)
        fast_masks_fn = _fast_native_mask_getter(env)
        use_fast_np = hasattr(actor, "forward_rollout_np")
        menu_keys = tuple(self.policy.menu_keys)
        n_menu_keys = len(menu_keys)
        try:
            import v3_amx as _v3_amx
            check_tails_fn = _v3_amx.check_menu_tails_zero
        except ImportError:
            check_tails_fn = None
        is_discrete = isinstance(self.action_space, spaces.Discrete)
        fast_stack = (
            _fast_native_rollout_stack(env)
            if (
                is_discrete
                and hasattr(actor, "bind_buffer")
                and hasattr(actor, "forward_rollout_buf_row")
                and len(rollout_buffer._menu_prefix) == n_menu_keys
                and "shop_refs" in rollout_buffer._uint8_keys
                and rollout_buffer.actions.dtype == np.int64
                and rollout_buffer.action_dim == 1
                and n_rollout_steps <= rollout_buffer.buffer_size
            )
            else None
        )
        try:
            if fast_stack is not None and actor.bind_buffer(rollout_buffer):
                base, vn, is_rec, stack_unmodified = fast_stack
                vec = base._vec
                n_envs = base.num_envs
                obs_sig = (
                    id(vec),
                    int(rollout_buffer.buffer_size),
                    n_envs,
                    int(rollout_buffer.action_masks.ctypes.data),
                    tuple((k, int(rollout_buffer.observations[k].ctypes.data)) for k in sorted(rollout_buffer.observations)),
                )
                cache = getattr(self, "_rollout_binding_cache", None)
                if cache is not None and cache[0] == obs_sig:
                    _, binding, raw_rewards_buf, dones_buf, substeps_buf = cache
                else:
                    raw_rewards_buf = np.empty(n_envs, dtype=np.float32)
                    dones_buf = np.empty(n_envs, dtype=np.bool_)
                    substeps_buf = np.zeros(n_envs, dtype=np.uint8)
                    binding = vec.bind_rollout_buffer(
                        rollout_buffer.observations,
                        rollout_buffer.action_masks,
                        raw_rewards_buf,
                        dones_buf,
                        int(rollout_buffer.buffer_size),
                        MENU_PREFIX_LEN,
                        substeps_buf,
                    )
                    self._rollout_binding_cache = (obs_sig, binding, raw_rewards_buf, dones_buf, substeps_buf)

                if check_tails_fn is not None:
                    row0_tail_zero = check_tails_fn(self._last_obs, menu_keys, MENU_PREFIX_LEN)
                else:
                    row0_tail_zero = not any(self._last_obs[k][:, MENU_PREFIX_LEN:].any() for k in menu_keys)
                masks_0 = fast_masks_fn() if fast_masks_fn is not None else get_action_masks(env)
                row0_ok = (
                    row0_tail_zero
                    and rollout_buffer._try_add_obs_fast_c(self._last_obs, 0, masks_0)
                    and "shop_refs" in rollout_buffer._uint8_keys
                )
                if row0_ok:
                    import balatro_native as bn
                    import crash_capture

                    amx_lib = actor.lib
                    rng_before = th.get_rng_state()
                    u_rand_all = th.rand((n_rollout_steps, n_envs), dtype=th.float32)
                    u_rand_base = int(u_rand_all.data_ptr())
                    u_rand_step = n_envs * 4

                    val_base = int(rollout_buffer.values.ctypes.data)
                    val_step = int(rollout_buffer.values.strides[0])
                    act_base = int(rollout_buffer.actions.ctypes.data)
                    act_step = int(rollout_buffer.actions.strides[0])
                    lp_base = int(rollout_buffer.log_probs.ctypes.data)
                    lp_step = int(rollout_buffer.log_probs.strides[0])
                    rew_base = int(rollout_buffer.rewards.ctypes.data)
                    rew_step = int(rollout_buffer.rewards.strides[0])
                    raw_rew_ptr = int(raw_rewards_buf.ctypes.data)
                    dones_u8_ptr = int(dones_buf.ctypes.data)

                    infos_only = _infos_only(callback)
                    noop_empty_cbs = ()
                    active_empty_cbs = ()
                    if infos_only:
                        _ne, _ae = [], []
                        for _cb in callback.callbacks:
                            if type(_cb).__name__ in ("Boundary", "BalatroStatsCallback"):
                                _ne.append(_cb)
                            else:
                                _ae.append(_cb)
                        noop_empty_cbs = tuple(_ne)
                        active_empty_cbs = tuple(_ae)
                    use_cpp_vn = vn is not None and n_envs in (1, 2, 8, 16)
                    batch_vn = infos_only and use_cpp_vn and not sub_modes_on
                    vn_steps = 0
                    if batch_vn:
                        raw_slab = np.empty((n_rollout_steps, n_envs), dtype=np.float32)
                        dones_slab = np.empty(raw_slab.shape, dtype=np.bool_)
                        bootstraps = []
                    if use_cpp_vn:
                        vn_returns = np.ascontiguousarray(vn.returns, dtype=np.float64)
                        vn.returns = vn_returns
                        rms_m = np.array(vn.ret_rms.mean, dtype=np.float64)
                        rms_v = np.array(vn.ret_rms.var, dtype=np.float64)
                        rms_c = np.array(vn.ret_rms.count, dtype=np.float64)
                        vn_ret_ptr = int(vn_returns.ctypes.data)
                        rms_m_ptr = int(rms_m.ctypes.data)
                        rms_v_ptr = int(rms_v.ctypes.data)
                        rms_c_ptr = int(rms_c.ctypes.data)
                        vn_gamma = float(vn.gamma)
                        vn_clip = float(vn.clip_reward)
                        vn_eps = float(vn.epsilon)
                        vn_train = int(bool(vn.training))
                        vn_norm_rew = int(bool(vn.norm_reward))

                    shared_empty_infos = tuple({"TimeLimit.truncated": False} for _ in range(n_envs))
                    if infos_only:
                        callback.update_locals({"infos": shared_empty_infos})
                    pending_deals: list[str] = []
                    rec_moves = base.moves if is_rec else None
                    rec_appends = [m.append for m in rec_moves] if is_rec else None
                    rec_has_deal_log = bool(is_rec and base.deal_log is not None)
                    ep_starts = np.asarray(self._last_episode_starts, dtype=np.float32)
                    actor_fwd_range = actor.forward_rollout_buf_range
                    actor_fwd_row = actor.forward_rollout_buf_row
                    vec_start_range = vec.start_step_compact_range if hasattr(vec, "start_step_compact_range") else None
                    vec_finish_range = vec.finish_step_compact_range if hasattr(vec, "finish_step_compact_range") else None
                    buf_vals = rollout_buffer.values
                    buf_acts = rollout_buffer.actions
                    buf_lps = rollout_buffer.log_probs
                    buf_ep_starts = rollout_buffer.episode_starts

                    def _flush_deals_and_vn(sync_obs=None) -> None:
                        nonlocal vn_steps
                        if rec_has_deal_log:
                            if pending_deals:
                                base._write_deal_text("".join(pending_deals))
                                pending_deals.clear()
                            base._flush_deal_log()
                        if vn_steps:
                            amx_lib.vecnorm_rollout_reward(
                                vn_steps, n_envs, raw_slab.ctypes.data, dones_slab.ctypes.data,
                                vn_ret_ptr, rms_m_ptr, rms_v_ptr, rms_c_ptr, vn_gamma, vn_clip,
                                vn_eps, vn_train, vn_norm_rew, rew_base,
                            )
                            vn_steps = 0  # A fallback flush can be followed by the finally block.
                            for step, ei, bonus in bootstraps:
                                rollout_buffer.rewards[step, ei] += bonus
                        if vn is not None:
                            if use_cpp_vn:
                                vn.ret_rms.mean = rms_m.copy()
                                vn.ret_rms.var = rms_v.copy()
                                vn.ret_rms.count = float(rms_c)
                            vn.old_reward = raw_rewards_buf.copy()
                            if sync_obs is not None:
                                vn.old_obs = sync_obs

                    def _restore_rng_to_step(step_done: int) -> None:
                        if step_done < n_rollout_steps:
                            th.set_rng_state(rng_before)
                            if step_done > 0:
                                th.rand((step_done, n_envs), dtype=th.float32)

                    use_pingpong = (
                        os.environ.get("BALATRO_PINGPONG", "1") != "0"
                        and hasattr(vec, "start_step_compact_range")
                        and hasattr(vec, "finish_step_compact_range")
                        and hasattr(actor, "forward_rollout_buf_range")
                        and getattr(vec, "threads", 1) >= 2
                        and n_envs >= 4
                        and (n_envs % 4 == 0)
                    )
                    half = n_envs // 2
                    pref_val_a = np.empty(half, dtype=np.float32) if use_pingpong else None
                    pref_act_a = np.empty(half, dtype=np.int64) if use_pingpong else None
                    pref_lp_a = np.empty(half, dtype=np.float32) if use_pingpong else None
                    pref_val_a_ptr = int(pref_val_a.ctypes.data) if use_pingpong else 0
                    pref_act_a_ptr = int(pref_act_a.ctypes.data) if use_pingpong else 0
                    pref_lp_a_ptr = int(pref_lp_a.ctypes.data) if use_pingpong else 0
                    has_prefetched_a = False

                    fast_fell_back = False
                    full_obs_raw = None
                    range_in_flight = False
                    try:
                        while n_steps < n_rollout_steps:
                            if not stack_unmodified():
                                has_prefetched_a = False
                                _flush_deals_and_vn()
                                _restore_rng_to_step(n_steps)
                                if n_steps > 0:
                                    raw_full = vec.current_obs()
                                    self._last_obs = base._stacked(raw_full)
                                    if vn is not None:
                                        vn.old_obs = self._last_obs
                                fast_fell_back = True
                                break

                            t = n_steps
                            dst_pos = t + 1 if (t + 1) < n_rollout_steps else None
                            if use_pingpong:
                                u_t = u_rand_base + t * u_rand_step
                                v_t = val_base + t * val_step
                                a_t = act_base + t * act_step
                                lp_t = lp_base + t * lp_step
                                if has_prefetched_a:
                                    buf_vals[t, :half] = pref_val_a
                                    buf_acts[t, :half, 0] = pref_act_a
                                    buf_lps[t, :half] = pref_lp_a
                                    acts_a = pref_act_a.tolist()
                                    has_prefetched_a = False
                                else:
                                    actor_fwd_range(0, half, t, u_t, v_t, a_t, lp_t)
                                    acts_a = buf_acts[t, :half, 0].tolist()

                                vec_start_range(acts_a, binding, dst_pos, 0, half)
                                range_in_flight = True
                                try:
                                    actor_fwd_range(
                                        half, half, t,
                                        u_t + half * 4, v_t + half * 4, a_t + half * 8, lp_t + half * 4,
                                    )
                                    acts_b = buf_acts[t, half:, 0].tolist()
                                except BaseException:
                                    try:
                                        vec_finish_range()
                                    except BaseException:
                                        pass
                                    range_in_flight = False
                                    raise
                                try:
                                    tz_a, re_a, ev_a = vec_finish_range()
                                    range_in_flight = False
                                except Exception as exc:
                                    range_in_flight = False
                                    _flush_deals_and_vn()
                                    _restore_rng_to_step(t + 1)
                                    pre = vec.last_step_pre() if hasattr(vec, "last_step_pre") else crash_capture.native_pre(vec, acts_a, indices=range(0, half))
                                    crash_capture.capture_native(vec, pre, exc, "V3MaskablePPO.step_compact_range_a")
                                    raise

                                vec_start_range(acts_b, binding, dst_pos, half, n_envs)
                                range_in_flight = True
                                try:
                                    if dst_pos is not None and tz_a and re_a:
                                        actor_fwd_range(
                                            0, half, dst_pos,
                                            u_rand_base + dst_pos * u_rand_step,
                                            pref_val_a_ptr, pref_act_a_ptr, pref_lp_a_ptr,
                                        )
                                        has_prefetched_a = True
                                except BaseException:
                                    has_prefetched_a = False
                                    try:
                                        vec_finish_range()
                                    except BaseException:
                                        pass
                                    range_in_flight = False
                                    raise
                                try:
                                    tz_b, re_b, ev_b = vec_finish_range()
                                    range_in_flight = False
                                except Exception as exc:
                                    range_in_flight = False
                                    has_prefetched_a = False
                                    _flush_deals_and_vn()
                                    _restore_rng_to_step(t + 1)
                                    pre = vec.last_step_pre() if hasattr(vec, "last_step_pre") else crash_capture.native_pre(vec, acts_a + acts_b, indices=range(half, n_envs))
                                    crash_capture.capture_native(vec, pre, exc, "V3MaskablePPO.step_compact_range_b")
                                    raise

                                next_tail_zero = tz_a and tz_b
                                next_refs_exact = re_a and re_b
                                done_events = ev_a + ev_b if (ev_a or ev_b) else ev_a
                                full_obs_raw = vec.current_obs() if dst_pos is None else None
                            else:
                                actor_fwd_row(
                                    n_envs,
                                    t,
                                    u_rand_base + t * u_rand_step,
                                    val_base + t * val_step,
                                    act_base + t * act_step,
                                    lp_base + t * lp_step,
                                )
                                acts_list = buf_acts[t, :, 0].tolist()
                                try:
                                    next_tail_zero, next_refs_exact, done_events, full_obs_raw = vec.step_compact_into(
                                        acts_list, binding, dst_pos
                                    )
                                except Exception as exc:
                                    _flush_deals_and_vn()
                                    _restore_rng_to_step(t + 1)
                                    pre = vec.last_step_pre() if hasattr(vec, "last_step_pre") else crash_capture.native_pre(vec, acts_list)
                                    crash_capture.capture_native(vec, pre, exc, "V3MaskablePPO.step_compact_into")
                                    raise

                            if is_rec:
                                if not done_events:
                                    if use_pingpong:
                                        for i_e in range(half):
                                            rec_appends[i_e](acts_a[i_e])
                                        for i_e in range(half):
                                            rec_appends[half + i_e](acts_b[i_e])
                                    else:
                                        for i_e in range(n_envs):
                                            rec_appends[i_e](acts_list[i_e])
                                else:
                                    acts_full = (acts_a + acts_b) if use_pingpong else acts_list
                                    done_set = set()
                                    for ev in done_events:
                                        if ev[1] or ev[2]:
                                            ei = ev[0]
                                            done_set.add(ei)
                                            new_m: list = []
                                            rec_moves[ei] = new_m
                                            rec_appends[ei] = new_m.append
                                            if rec_has_deal_log:
                                                pending_deals.append(
                                                    json.dumps({"env": ei, "deal": ev[5], "episode_count": ev[6], "event": "autoreset"}) + "\n"
                                                )
                                    for i_e in range(n_envs):
                                        if i_e not in done_set:
                                            rec_appends[i_e](acts_full[i_e])

                            rollout_buffer.substeps[t] = substeps_buf
                            if batch_vn:
                                raw_slab[t] = raw_rewards_buf
                                dones_slab[t] = dones_buf
                                vn_steps = t + 1
                            elif use_cpp_vn and not substeps_buf.any():
                                amx_lib.vecnorm_step_reward(
                                    n_envs,
                                    raw_rew_ptr,
                                    dones_u8_ptr,
                                    vn_ret_ptr,
                                    rms_m_ptr,
                                    rms_v_ptr,
                                    rms_c_ptr,
                                    vn_gamma,
                                    vn_clip,
                                    vn_eps,
                                    vn_train,
                                    vn_norm_rew,
                                    rew_base + t * rew_step,
                                )
                            elif use_cpp_vn:
                                # Sync C++ RMS scalars, update vn_returns IN PLACE (keeping vn.returns is vn_returns
                                # so C++ vn_ret_ptr stays aliased across subsequent non-substep calls!).
                                vn.ret_rms.mean = rms_m.copy()
                                vn.ret_rms.var = rms_v.copy()
                                vn.ret_rms.count = float(rms_c)
                                if vn.training:
                                    g_sub = np.where(substeps_buf, 1.0, vn.gamma)
                                    vn_returns *= g_sub
                                    vn_returns += raw_rewards_buf
                                    vn.ret_rms.update(vn_returns)
                                rollout_buffer.rewards[t] = vn.normalize_reward(raw_rewards_buf) if vn.norm_reward else raw_rewards_buf
                                vn_returns[dones_buf] = 0.0
                                rms_m[...] = vn.ret_rms.mean
                                rms_v[...] = vn.ret_rms.var
                                rms_c[...] = vn.ret_rms.count
                            elif vn is not None:
                                if vn.training:
                                    g_sub = np.where(substeps_buf, 1.0, vn.gamma) if substeps_buf.any() else vn.gamma
                                    vn.returns[:] = vn.returns * g_sub + raw_rewards_buf
                                    vn.ret_rms.update(vn.returns)
                                rollout_buffer.rewards[t] = vn.normalize_reward(raw_rewards_buf) if vn.norm_reward else raw_rewards_buf
                                vn.returns[dones_buf] = 0.0
                            else:
                                rollout_buffer.rewards[t] = raw_rewards_buf

                            buf_ep_starts[t] = ep_starts
                            dones = dones_slab[t] if batch_vn else dones_buf.copy()
                            ep_starts = dones if batch_vn else dones.astype(np.float32)
                            self._last_episode_starts = dones

                            self._total_env_steps += n_envs
                            if sub_modes_on:
                                self.num_timesteps += int(n_envs - int(np.count_nonzero(substeps_buf)))
                            else:
                                self.num_timesteps += n_envs
                            if not done_events and infos_only:
                                ts_now = self.num_timesteps
                                callback.n_calls += 1
                                callback.num_timesteps = ts_now
                                for _cb in noop_empty_cbs:
                                    _cb.n_calls += 1
                                    _cb.num_timesteps = ts_now
                                for _cb in active_empty_cbs:
                                    if not _cb.on_step():
                                        _flush_deals_and_vn()
                                        _restore_rng_to_step(t + 1)
                                        return False
                            else:
                                if not done_events:
                                    infos = shared_empty_infos
                                else:
                                    infos = list(shared_empty_infos)
                                    for ev in done_events:
                                        ei, term, trunc, info_d, tobs_raw, _, _ = ev
                                        info = bn.as_info(info_d)
                                        info["TimeLimit.truncated"] = bool(trunc and not term)
                                        if tobs_raw is not None:
                                            info["terminal_observation"] = bn.as_arrays(tobs_raw, base.envs[ei]._shapes)
                                            terminal_obs = self.policy.obs_to_tensor(info["terminal_observation"])[0]
                                            with th.no_grad():
                                                terminal_value = self.policy.predict_values(terminal_obs)[0]
                                            if batch_vn:
                                                # SB3 adds the terminal value after normalizing the raw reward.
                                                bootstraps.append((t, ei, self.gamma * terminal_value))
                                            else:
                                                rollout_buffer.rewards[t, ei] += self.gamma * terminal_value
                                        infos[ei] = info

                                if infos_only:
                                    callback.update_locals({"infos": infos})
                                else:
                                    actions = buf_acts[t]
                                    rewards = rollout_buffer.rewards[t]
                                    values = buf_vals[t]
                                    log_probs = buf_lps[t]
                                    callback.update_locals(locals())
                                if not callback.on_step():
                                    _flush_deals_and_vn()
                                    _restore_rng_to_step(t + 1)
                                    return False

                                if done_events:
                                    self._update_info_buffer(infos, dones)

                            n_steps = t + 1
                            rollout_buffer.pos = n_steps
                            if n_steps == rollout_buffer.buffer_size:
                                rollout_buffer.full = True

                            if dst_pos is not None and (not next_tail_zero or not next_refs_exact):
                                _flush_deals_and_vn()
                                _restore_rng_to_step(n_steps)
                                raw_full = vec.current_obs()
                                self._last_obs = base._stacked(raw_full)
                                if vn is not None:
                                    vn.old_obs = self._last_obs
                                fast_fell_back = True
                                break
                    finally:
                        if range_in_flight:
                            try:
                                vec.finish_step_compact_range()
                            except BaseException:
                                pass
                            range_in_flight = False
                        if not fast_fell_back and full_obs_raw is not None:
                            new_obs = base._stacked(full_obs_raw)
                            self._last_obs = new_obs
                            _flush_deals_and_vn(sync_obs=new_obs)
                        else:
                            _flush_deals_and_vn()

                    if not fast_fell_back:
                        with th.no_grad():
                            values = actor.predict_values(self._last_obs)
                        has_substeps = (
                            rollout_buffer.substeps is not None
                            and bool(rollout_buffer.substeps.any())
                        )
                        if infos_only and type(rollout_buffer) is V3RolloutBuffer and not has_substeps:
                            _v3_amx.compute_gae(amx_lib, rollout_buffer, values, self._last_episode_starts)
                        else:
                            rollout_buffer.compute_returns_and_advantage(last_values=values, dones=self._last_episode_starts)
                        if sub_modes_on:
                            rollout_env_steps = int(rollout_buffer.buffer_size * rollout_buffer.n_envs)
                            self.logger.record("time/total_env_steps", int(self._total_env_steps))
                            if jm_on:
                                rollout_mv_substeps = int((rollout_buffer.substeps == 1).sum())
                                self.logger.record("move/substep_share", float(rollout_mv_substeps) / float(max(rollout_env_steps, 1)))
                            if tarot_on:
                                rollout_tr_substeps = int((rollout_buffer.substeps == 2).sum())
                                self.logger.record("tarot/tarot_substep_share", float(rollout_tr_substeps) / float(max(rollout_env_steps, 1)))
                            if hm_on:
                                rollout_hm_substeps = int((rollout_buffer.substeps == 3).sum())
                                self.logger.record("hand_move/substep_share", float(rollout_hm_substeps) / float(max(rollout_env_steps, 1)))
                        callback.on_rollout_end()
                        return True

            # Any legacy rollout path writes directly into rollout_buffer.observations without updating Rust's
            # shop_slot_dirty flags, so invalidate cached bindings before legacy writes begin.
            _invalidate_binding_shop_dirty()
            while n_steps < n_rollout_steps:
                with th.no_grad():
                    action_masks = fast_masks_fn() if fast_masks_fn is not None else get_action_masks(env)
                    if len(rollout_buffer._menu_prefix) == n_menu_keys:
                        if check_tails_fn is not None:
                            menu_tail_zero = check_tails_fn(self._last_obs, menu_keys, MENU_PREFIX_LEN)
                        else:
                            menu_tail_zero = not any(self._last_obs[k][:, MENU_PREFIX_LEN:].any() for k in menu_keys)
                    else:
                        menu_tail_zero = False
                    if menu_tail_zero:
                        if use_fast_np:
                            actions, values, log_probs = actor.forward_rollout_np(self._last_obs, action_masks)
                        else:
                            actions_t, values, log_probs = actor.forward_rollout(self._last_obs, action_masks)
                            actions = actions_t.cpu().numpy()
                    else:
                        obs_tensor = obs_as_tensor(self._last_obs, self.device)
                        actions_t, values, log_probs = self.policy(obs_tensor, action_masks=np.asarray(action_masks, dtype=bool))
                        actions = actions_t.cpu().numpy()

                new_obs, rewards, dones, infos = env.step(actions)
                sub_mask = np.fromiter(
                    (int(info.get("substep_kind", int(bool(info.get("substep", False))))) for info in infos),
                    dtype=np.uint8,
                    count=len(infos),
                )
                self._total_env_steps += env.num_envs
                if sub_modes_on:
                    self.num_timesteps += int(env.num_envs - int(np.count_nonzero(sub_mask)))
                else:
                    self.num_timesteps += env.num_envs

                callback.update_locals(locals())
                if not callback.on_step():
                    return False

                self._update_info_buffer(infos, dones)
                n_steps += 1

                if is_discrete:
                    actions = actions.reshape(-1, 1)

                for idx, done in enumerate(dones):
                    if (
                        done
                        and infos[idx].get("terminal_observation") is not None
                        and infos[idx].get("TimeLimit.truncated", False)
                    ):
                        terminal_obs = self.policy.obs_to_tensor(infos[idx]["terminal_observation"])[0]
                        with th.no_grad():
                            terminal_value = self.policy.predict_values(terminal_obs)[0]
                        rewards[idx] += self.gamma * terminal_value

                rollout_buffer.add(
                    self._last_obs,
                    actions,
                    rewards,
                    self._last_episode_starts,
                    values,
                    log_probs,
                    action_masks=action_masks,
                    _menu_tail_zero=menu_tail_zero,
                    _substep=sub_mask,
                )
                self._last_obs = new_obs
                self._last_episode_starts = dones

            with th.no_grad():
                values = actor.predict_values(new_obs)
        finally:
            if th.get_num_threads() != prev_threads:
                th.set_num_threads(prev_threads)

        rollout_buffer.compute_returns_and_advantage(last_values=values, dones=dones)
        if sub_modes_on:
            rollout_env_steps = int(rollout_buffer.buffer_size * rollout_buffer.n_envs)
            self.logger.record("time/total_env_steps", int(self._total_env_steps))
            if jm_on:
                rollout_mv_substeps = int((rollout_buffer.substeps == 1).sum())
                self.logger.record("move/substep_share", float(rollout_mv_substeps) / float(max(rollout_env_steps, 1)))
            if tarot_on:
                rollout_tr_substeps = int((rollout_buffer.substeps == 2).sum())
                self.logger.record("tarot/tarot_substep_share", float(rollout_tr_substeps) / float(max(rollout_env_steps, 1)))
            if hm_on:
                rollout_hm_substeps = int((rollout_buffer.substeps == 3).sum())
                self.logger.record("hand_move/substep_share", float(rollout_hm_substeps) / float(max(rollout_env_steps, 1)))
        callback.on_rollout_end()
        return True

    def train(self) -> None:
        buf = self.rollout_buffer
        if self.mps_hybrid and isinstance(buf, V3RolloutBuffer):
            if len(buf._menu_prefix) != len(self.policy.menu_keys):
                # Menu widened past 436: transfer MPS weights + Adam moments and retire mirror before CPU update.
                self._retire_mps_hybrid()
            else:
                tr = self._ensure_mps_hybrid()
                if tr is not None:
                    self.policy.set_training_mode(True)
                    self._update_learning_rate(self.policy.optimizer)
                    tr.set_lr(float(self.policy.optimizer.param_groups[0]["lr"]))
                    clip_range = self.clip_range(self._current_progress_remaining)
                    clip_range_vf = self.clip_range_vf(self._current_progress_remaining) if self.clip_range_vf is not None else None
                    assert buf.full
                    if not buf.generator_ready:
                        for tensor in ("actions", "values", "log_probs", "advantages", "returns"):
                            buf.__dict__[tensor] = buf.swap_and_flatten(buf.__dict__[tensor])
                        buf.generator_ready = True
                    bs = self.batch_size or (buf.buffer_size * buf.n_envs)
                    prior_coef = float(getattr(self.policy, "_move_prior_coef", 0.0))
                    prior_mode = str(getattr(self.policy, "_move_prior_mode", "two_sided"))
                    sell_prior_coef = float(getattr(self.policy, "_sell_prior_coef", 0.0))
                    sell_prior = float(getattr(self.policy, "_sell_prior", 0.0))
                    if sell_prior_coef > 0.0 and not (
                        getattr(self.policy, "joker_moves", False)
                        or getattr(self.policy, "tarot_steps", False)
                        or getattr(self.policy, "hand_moves", False)
                    ):
                        tr = None
                    if tr is not None:
                        res = tr.train_epochs(
                            buf,
                            batch_size=bs,
                            n_epochs=self.n_epochs,
                            clip_range=clip_range,
                            clip_range_vf=clip_range_vf,
                            ent_coef=self.ent_coef,
                            jm_move_scale=float(getattr(self.policy, "_jm_ent_move_scale", 1.0)),
                            move_prior_coef=prior_coef,
                            jm_prior=float(getattr(self.policy, "_jm_prior", 0.0)),
                            hm_prior=float(getattr(self.policy, "_hm_prior", 0.0)),
                            move_prior_mode=prior_mode,
                            sell_prior_coef=sell_prior_coef,
                            sell_prior=sell_prior,
                            vf_coef=self.vf_coef,
                            max_grad_norm=self.max_grad_norm,
                            normalize_advantage=self.normalize_advantage,
                            target_kl=self.target_kl,
                            verbose=self.verbose,
                        )
                        self._n_updates += res["n_epochs_ran"]
                        explained_var = explained_variance(buf.values.flatten(), buf.returns.flatten())
                        self.logger.record("train/entropy_loss", np.mean(res["entropy_losses"]))
                        if prior_coef > 0.0 and res.get("prior_kls"):
                            self.logger.record("train/move_prior_kl", np.mean(res["prior_kls"]))
                            self.logger.record("train/move_prior_coef", prior_coef)
                        if sell_prior_coef > 0.0 and res.get("sell_prior_kls"):
                            self.logger.record("train/sell_prior_kl", float(np.mean(res["sell_prior_kls"])))
                            elig_fracs = res.get("sell_prior_elig_fracs") or []
                            if elig_fracs:
                                bs_list = res.get("sell_prior_batch_sizes") or [1] * len(elig_fracs)
                                tot_rows = float(sum(bs_list))
                                tot_elig = float(sum(ef * b for ef, b in zip(elig_fracs, bs_list)))
                                tot_kl = float(sum(kl * b for kl, b in zip(res["sell_prior_kls"], bs_list)))
                                self.logger.record("train/sell_prior_eligible_frac", tot_elig / tot_rows if tot_rows > 0.0 else 0.0)
                                self.logger.record("train/sell_prior_kl_eligible", tot_kl / tot_elig if tot_elig > 0.0 else 0.0)
                            self.logger.record("train/sell_prior_coef", sell_prior_coef)
                        elif sell_prior > 0.0:
                            self.logger.record("train/sell_prior_coef", 0.0)
                        self.logger.record("train/policy_gradient_loss", np.mean(res["pg_losses"]))
                        self.logger.record("train/value_loss", np.mean(res["value_losses"]))
                        self.logger.record("train/approx_kl", np.mean(res["approx_kl_divs"]))
                        self.logger.record("train/clip_fraction", np.mean(res["clip_fractions"]))
                        self.logger.record("train/loss", res["loss_val"])
                        self.logger.record("train/explained_variance", explained_var)
                        self.logger.record("train/n_updates", self._n_updates, exclude="tensorboard")
                        self.logger.record("train/clip_range", clip_range)
                        if clip_range_vf is not None:
                            self.logger.record("train/clip_range_vf", clip_range_vf)
                        return

        prior_coef = float(getattr(self.policy, "_move_prior_coef", 0.0))
        sell_prior_coef = float(getattr(self.policy, "_sell_prior_coef", 0.0))
        sell_prior = float(getattr(self.policy, "_sell_prior", 0.0))
        if (
            prior_coef == 0.0
            and sell_prior_coef == 0.0
            and (
                self.microbatch_size <= 0
                or self.batch_size is None
                or self.batch_size <= self.microbatch_size
                or not isinstance(buf, V3RolloutBuffer)
            )
        ):
            if sell_prior > 0.0:
                self.logger.record("train/sell_prior_coef", 0.0)
            return super().train()

        self.policy.set_training_mode(True)
        self._update_learning_rate(self.policy.optimizer)
        clip_range = self.clip_range(self._current_progress_remaining)
        clip_range_vf = self.clip_range_vf(self._current_progress_remaining) if self.clip_range_vf is not None else None

        entropy_losses, pg_losses, value_losses, clip_fractions, prior_kls, sell_prior_kls = [], [], [], [], [], []
        sell_prior_kl_sum = 0.0
        sell_prior_elig_count = 0.0
        sell_prior_row_count = 0.0
        continue_training = True
        assert buf.full
        if not buf.generator_ready:
            for tensor in ("actions", "values", "log_probs", "advantages", "returns"):
                buf.__dict__[tensor] = buf.swap_and_flatten(buf.__dict__[tensor])
            buf.generator_ready = True

        total = buf.buffer_size * buf.n_envs
        batch_size = self.batch_size or total
        mb_sz = self.microbatch_size if self.microbatch_size > 0 else batch_size
        loss_val = 0.0

        for epoch in range(self.n_epochs):
            approx_kl_divs = []
            indices = np.random.permutation(total)
            for start in range(0, total, batch_size):
                batch_inds = indices[start : start + batch_size]
                bs = len(batch_inds)
                full_adv = buf.to_torch(buf.advantages[batch_inds].flatten())
                if self.normalize_advantage and bs > 1:
                    full_adv = (full_adv - full_adv.mean()) / (full_adv.std() + 1e-8)

                self.policy.optimizer.zero_grad()
                log_ratios, ratios_det, pg_terms, vf_terms, ent_terms, prior_terms, sell_prior_terms, sell_prior_act_terms = [], [], [], [], [], [], [], []

                for m_start in range(0, bs, mb_sz):
                    m_end = min(m_start + mb_sz, bs)
                    rd = buf._get_samples(batch_inds[m_start:m_end])
                    actions = rd.actions.long().flatten() if isinstance(self.action_space, spaces.Discrete) else rd.actions
                    values, log_prob, entropy = self.policy.evaluate_actions(
                        rd.observations, actions, action_masks=rd.action_masks,
                    )
                    values = values.flatten()
                    adv = full_adv[m_start:m_end]

                    log_ratio = log_prob - rd.old_log_prob
                    ratio = th.exp(log_ratio)
                    pl1 = adv * ratio
                    pl2 = adv * th.clamp(ratio, 1 - clip_range, 1 + clip_range)
                    pg_per = -th.min(pl1, pl2)

                    if clip_range_vf is None:
                        v_pred = values
                    else:
                        v_pred = rd.old_values + th.clamp(values - rd.old_values, -clip_range_vf, clip_range_vf)
                    vf_per = (rd.returns - v_pred) ** 2
                    ent_per = log_prob if entropy is None else -entropy
                    prior_per = getattr(self.policy, "_last_move_prior_kl", None) if prior_coef > 0.0 else None
                    self.policy._last_move_prior_kl = None
                    sell_prior_per = getattr(self.policy, "_last_sell_prior_kl", None) if sell_prior_coef > 0.0 else None
                    sell_prior_act = getattr(self.policy, "_last_sell_prior_active", None) if sell_prior_coef > 0.0 else None
                    self.policy._last_sell_prior_kl = None
                    self.policy._last_sell_prior_active = None

                    loss_num = pg_per.sum() + self.ent_coef * ent_per.sum() + self.vf_coef * vf_per.sum()
                    if prior_per is not None:
                        loss_num = loss_num + prior_coef * prior_per.sum()
                    if sell_prior_per is not None:
                        loss_num = loss_num + sell_prior_coef * sell_prior_per.sum()
                    mb_loss = loss_num / bs
                    mb_loss.backward()

                    with th.no_grad():
                        log_ratios.append(log_ratio.detach())
                        ratios_det.append(ratio.detach())
                        pg_terms.append(pg_per.detach())
                        vf_terms.append(vf_per.detach())
                        ent_terms.append(ent_per.detach())
                        if prior_per is not None:
                            prior_terms.append(prior_per.detach())
                        if sell_prior_per is not None:
                            sell_prior_terms.append(sell_prior_per.detach())
                        if sell_prior_act is not None:
                            sell_prior_act_terms.append(sell_prior_act.detach())

                with th.no_grad():
                    all_lr = th.cat(log_ratios)
                    all_r = th.cat(ratios_det)
                    pg_loss_val = th.cat(pg_terms).mean().item()
                    vf_loss_val = th.cat(vf_terms).mean().item()
                    ent_loss_val = th.cat(ent_terms).mean().item()
                    prior_kl_val = th.cat(prior_terms).mean().item() if prior_terms else 0.0
                    sell_prior_kl_val = th.cat(sell_prior_terms).mean().item() if sell_prior_terms else 0.0
                    loss_val = (
                        pg_loss_val + self.ent_coef * ent_loss_val
                        + prior_coef * prior_kl_val + sell_prior_coef * sell_prior_kl_val
                        + self.vf_coef * vf_loss_val
                    )
                    pg_losses.append(pg_loss_val)
                    value_losses.append(vf_loss_val)
                    entropy_losses.append(ent_loss_val)
                    if prior_terms:
                        prior_kls.append(prior_kl_val)
                    if sell_prior_terms:
                        sell_prior_kls.append(sell_prior_kl_val)
                        sell_prior_kl_sum += float(th.cat(sell_prior_terms).sum().item())
                        sell_prior_row_count += float(bs)
                        if sell_prior_act_terms:
                            sell_prior_elig_count += float(th.cat(sell_prior_act_terms).float().sum().item())
                    clip_fractions.append((th.abs(all_r - 1) > clip_range).float().mean().item())
                    approx_kl_div = th.mean((th.exp(all_lr) - 1) - all_lr).cpu().numpy()
                    approx_kl_divs.append(approx_kl_div)

                if self.target_kl is not None and approx_kl_div > 1.5 * self.target_kl:
                    self.policy.optimizer.zero_grad(set_to_none=True)
                    continue_training = False
                    if self.verbose >= 1:
                        print(f"Early stopping at step {epoch} due to reaching max kl: {approx_kl_div:.2f}")
                    break

                th.nn.utils.clip_grad_norm_(self.policy.parameters(), self.max_grad_norm)
                self.policy.optimizer.step()

            self._n_updates += 1
            if not continue_training:
                break

        explained_var = explained_variance(buf.values.flatten(), buf.returns.flatten())
        self.logger.record("train/entropy_loss", np.mean(entropy_losses))
        if prior_kls:
            self.logger.record("train/move_prior_kl", np.mean(prior_kls))
            self.logger.record("train/move_prior_coef", prior_coef)
        if sell_prior_kls:
            self.logger.record("train/sell_prior_kl", float(np.mean(sell_prior_kls)))
            self.logger.record(
                "train/sell_prior_eligible_frac",
                sell_prior_elig_count / sell_prior_row_count if sell_prior_row_count > 0.0 else 0.0,
            )
            self.logger.record(
                "train/sell_prior_kl_eligible",
                sell_prior_kl_sum / sell_prior_elig_count if sell_prior_elig_count > 0.0 else 0.0,
            )
            self.logger.record("train/sell_prior_coef", sell_prior_coef)
        elif sell_prior > 0.0:
            self.logger.record("train/sell_prior_coef", 0.0)
        self.logger.record("train/policy_gradient_loss", np.mean(pg_losses))
        self.logger.record("train/value_loss", np.mean(value_losses))
        self.logger.record("train/approx_kl", np.mean(approx_kl_divs))
        self.logger.record("train/clip_fraction", np.mean(clip_fractions))
        self.logger.record("train/loss", loss_val)
        self.logger.record("train/explained_variance", explained_var)
        self.logger.record("train/n_updates", self._n_updates, exclude="tensorboard")
        self.logger.record("train/clip_range", clip_range)
        if clip_range_vf is not None:
            self.logger.record("train/clip_range_vf", clip_range_vf)
