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
from sb3_contrib import MaskablePPO
from sb3_contrib.common.maskable.buffers import MaskableDictRolloutBuffer, MaskableDictRolloutBufferSamples
from sb3_contrib.common.maskable.utils import get_action_masks, is_masking_supported
from stable_baselines3.common.utils import explained_variance, obs_as_tensor
from stable_baselines3.common.vec_env import VecEnvWrapper, VecNormalize

MENU_PREFIX_KEYS = frozenset({"menu", "menu_high", "menu_hidden", "menu_discard", "menu_discard_ratio"})
MENU_PREFIX_LEN = 436
UINT8_CANDIDATE_KEYS = frozenset({"shop_refs"})
V3_MICROBATCH_SIZE = 256

_ORIG_GET_ACTION_MASKS = get_action_masks
_ORIG_VEC_ENV_WRAPPER_ENV_METHOD = VecEnvWrapper.env_method
try:
    from native_vec_env import NativeVecEnv as _NATIVE_VEC_ENV_CLS
    _ORIG_NATIVE_ENV_METHOD = _NATIVE_VEC_ENV_CLS.env_method
    _ORIG_NATIVE_ACTION_MASKS = _NATIVE_VEC_ENV_CLS.action_masks
    _ORIG_NATIVE_GET_INDICES = _NATIVE_VEC_ENV_CLS._get_indices
except ImportError:
    _NATIVE_VEC_ENV_CLS = None
    _ORIG_NATIVE_ENV_METHOD = None
    _ORIG_NATIVE_ACTION_MASKS = None
    _ORIG_NATIVE_GET_INDICES = None


class FastVecNormalize(VecNormalize):
    """VecNormalize that avoids deepcopying every observation dict when norm_obs=False."""

    def normalize_obs(self, obs):
        if not self.norm_obs:
            return obs
        return super().normalize_obs(obs)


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
        **kwargs,
    ) -> None:
        init_setup = kwargs.get("_init_setup_model", True)
        self.microbatch_size = int((V3_MICROBATCH_SIZE if init_setup else 0) if microbatch_size is None else microbatch_size)
        self.mps_hybrid = bool(mps_hybrid)
        self.amx_actor = bool(amx_actor)
        self._mps_retired = False
        self._widened_menu_keys: list[str] = []
        self._mps_trainer = None
        self._fast_rollout_actor = None
        super().__init__(*args, **kwargs)

    def _setup_model(self) -> None:
        super()._setup_model()
        # Leave rollout_buffer_class unset on the model after creating self.rollout_buffer so saved zips do not
        # require `v3_buffer` to be importable on older checkouts.
        if self.rollout_buffer_class is V3RolloutBuffer:
            self.rollout_buffer_class = None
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
        return super()._excluded_save_params() + ["_mps_trainer", "_fast_rollout_actor", "mps_hybrid", "amx_actor"]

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
        if not (self.mps_hybrid and use_masking and isinstance(rollout_buffer, V3RolloutBuffer)):
            return super().collect_rollouts(env, callback, rollout_buffer, n_rollout_steps, use_masking=use_masking)
        if len(rollout_buffer._menu_prefix) != len(self.policy.menu_keys):
            self._retire_mps_hybrid()
            return super().collect_rollouts(env, callback, rollout_buffer, n_rollout_steps, use_masking=use_masking)
        tr = self._ensure_mps_hybrid()
        actor = self._fast_rollout_actor
        if tr is None or actor is None:
            return super().collect_rollouts(env, callback, rollout_buffer, n_rollout_steps, use_masking=use_masking)

        assert self._last_obs is not None, "No previous observation was provided"
        if not is_masking_supported(env):
            raise ValueError("Environment does not support action masking. Consider using ActionMasker wrapper")

        self.policy.set_training_mode(False)
        actor.refresh_weights()
        rollout_buffer.reset()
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
        try:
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
                )
                self._last_obs = new_obs
                self._last_episode_starts = dones

            with th.no_grad():
                values = actor.predict_values(new_obs)
        finally:
            if th.get_num_threads() != prev_threads:
                th.set_num_threads(prev_threads)

        rollout_buffer.compute_returns_and_advantage(last_values=values, dones=dones)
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
                    res = tr.train_epochs(
                        buf,
                        batch_size=bs,
                        n_epochs=self.n_epochs,
                        clip_range=clip_range,
                        clip_range_vf=clip_range_vf,
                        ent_coef=self.ent_coef,
                        vf_coef=self.vf_coef,
                        max_grad_norm=self.max_grad_norm,
                        normalize_advantage=self.normalize_advantage,
                        target_kl=self.target_kl,
                        verbose=self.verbose,
                    )
                    self._n_updates += res["n_epochs_ran"]
                    explained_var = explained_variance(buf.values.flatten(), buf.returns.flatten())
                    self.logger.record("train/entropy_loss", np.mean(res["entropy_losses"]))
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

        if (
            self.microbatch_size <= 0
            or self.batch_size is None
            or self.batch_size <= self.microbatch_size
            or not isinstance(buf, V3RolloutBuffer)
        ):
            return super().train()

        self.policy.set_training_mode(True)
        self._update_learning_rate(self.policy.optimizer)
        clip_range = self.clip_range(self._current_progress_remaining)
        clip_range_vf = self.clip_range_vf(self._current_progress_remaining) if self.clip_range_vf is not None else None

        entropy_losses, pg_losses, value_losses, clip_fractions = [], [], [], []
        continue_training = True
        assert buf.full
        if not buf.generator_ready:
            for tensor in ("actions", "values", "log_probs", "advantages", "returns"):
                buf.__dict__[tensor] = buf.swap_and_flatten(buf.__dict__[tensor])
            buf.generator_ready = True

        total = buf.buffer_size * buf.n_envs
        mb_sz = self.microbatch_size
        loss_val = 0.0

        for epoch in range(self.n_epochs):
            approx_kl_divs = []
            indices = np.random.permutation(total)
            for start in range(0, total, self.batch_size):
                batch_inds = indices[start : start + self.batch_size]
                bs = len(batch_inds)
                full_adv = buf.to_torch(buf.advantages[batch_inds].flatten())
                if self.normalize_advantage and bs > 1:
                    full_adv = (full_adv - full_adv.mean()) / (full_adv.std() + 1e-8)

                self.policy.optimizer.zero_grad()
                log_ratios, ratios_det, pg_terms, vf_terms, ent_terms = [], [], [], [], []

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

                    mb_loss = (pg_per.sum() + self.ent_coef * ent_per.sum() + self.vf_coef * vf_per.sum()) / bs
                    mb_loss.backward()

                    with th.no_grad():
                        log_ratios.append(log_ratio.detach())
                        ratios_det.append(ratio.detach())
                        pg_terms.append(pg_per.detach())
                        vf_terms.append(vf_per.detach())
                        ent_terms.append(ent_per.detach())

                with th.no_grad():
                    all_lr = th.cat(log_ratios)
                    all_r = th.cat(ratios_det)
                    pg_loss_val = th.cat(pg_terms).mean().item()
                    vf_loss_val = th.cat(vf_terms).mean().item()
                    ent_loss_val = th.cat(ent_terms).mean().item()
                    loss_val = pg_loss_val + self.ent_coef * ent_loss_val + self.vf_coef * vf_loss_val
                    pg_losses.append(pg_loss_val)
                    value_losses.append(vf_loss_val)
                    entropy_losses.append(ent_loss_val)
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
