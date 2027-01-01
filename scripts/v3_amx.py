"""Apple Silicon (M5 Pro) Tier 2 exact-float32 AMX + NEON rollout actor & buffer helpers for V3Policy training.

Builds `scripts/v3_amx.cpp` on demand via Apple clang++ (`-O3 -mcpu=native -framework Accelerate`) into a
content-hashed cache file under `~/.cache/balatro_rl/` (atomic `os.replace`, safe under concurrent 3-copy launches,
zero untracked files in the repository, zero edits to any Python venv).

Strict invariants:
- Exact float32 rollout math (Actor sparse LN+MLP, Critic LN+MLP, action_net, slot_head, shop critic + shop head,
  and masked categorical — all in C++ with zero PyTorch fallback on shop steps).
- Draws sampling uniforms from PyTorch's CPU RNG (`torch.rand`) so `v3_train` resume bundles replay bit-for-bit.
- 16-wide ARM NEON `float_to_u8_exact`, `check_menu_tails_zero`, `pack_obs_slices`, and `buf_copy_obs_and_masks`.
- Never used by evaluation (`v3_eval.py` / `v3_play.py` / `model.predict` stay on untouched CPU dense path).
"""
from __future__ import annotations

import ctypes
import functools
import hashlib
import importlib.machinery
import importlib.util
import os
import platform
import shutil
import subprocess
import sysconfig
from pathlib import Path
from typing import Any

import numpy as np
import torch as th
import torch.nn as nn
import torch.nn.functional as F

import shop_view
import slot_head
import v3_copier
import v3_mps
import v3_policy

_CPP_PATH = Path(__file__).resolve().with_name("v3_amx.cpp")


class _ActorWeightsC(ctypes.Structure):
    _fields_ = [
        ("d_pi", ctypes.c_int), ("d_pi_act", ctypes.c_int), ("d_vf", ctypes.c_int),
        ("d_vf_flat", ctypes.c_int), ("n_actions", ctypes.c_int), ("n_keys", ctypes.c_int),
        ("trunk_w", ctypes.c_int), ("head_w", ctypes.c_int),
        ("pi_ln_eps", ctypes.c_float), ("vf_ln_eps", ctypes.c_float),
        ("pi_ln_w_act", ctypes.c_void_p), ("pi_ln_b_act", ctypes.c_void_p),
        ("pi_lin1_w_act_T", ctypes.c_void_p), ("pi_lin1_w_act_T0", ctypes.c_void_p), ("pi_lin1_w_act_T1", ctypes.c_void_p),
        ("pi_lin1_b_eff", ctypes.c_void_p), ("pi_wz_gamma", ctypes.c_void_p),
        ("pi_lin2_w_T", ctypes.c_void_p), ("pi_lin2_b", ctypes.c_void_p),
        ("vf_key_emb", ctypes.c_void_p), ("vf_ln_w", ctypes.c_void_p), ("vf_ln_b", ctypes.c_void_p),
        ("vf_lin1_w_T", ctypes.c_void_p), ("vf_lin1_w_T0", ctypes.c_void_p), ("vf_lin1_w_T1", ctypes.c_void_p),
        ("vf_lin1_b", ctypes.c_void_p),
        ("vf_lin2_w_T", ctypes.c_void_p), ("vf_lin2_b", ctypes.c_void_p),
        ("val_w", ctypes.c_void_p), ("val_b", ctypes.c_float),
        ("act_w_T", ctypes.c_void_p), ("act_w_436_T", ctypes.c_void_p), ("act_w_row", ctypes.c_void_p),
        ("act_b", ctypes.c_void_p), ("menu_w", ctypes.c_void_p),
        ("s_w_sum", ctypes.c_void_p), ("s_w_pm_menu_T", ctypes.c_void_p),
        ("s_w_smk", ctypes.c_void_p), ("s_w_kept", ctypes.c_void_p),
        ("s_w_lat", ctypes.c_void_p), ("s_lay_proj", ctypes.c_void_p), ("s_lay_bias", ctypes.c_void_p),
        ("s_w2", ctypes.c_void_p), ("s_b2", ctypes.c_float),
        ("card_idx", ctypes.c_void_p), ("card_cnt", ctypes.c_void_p), ("slot_bias_idx", ctypes.c_void_p), ("lay_nslots", ctypes.c_void_p),
        ("combo_parent", ctypes.c_void_p), ("combo_added", ctypes.c_void_p),
        ("fast_tanh", ctypes.c_int), ("w_menu_nonfinite", ctypes.c_int), ("slot_act", ctypes.c_int), ("fast_silu", ctypes.c_int),
        ("shop_key_col", ctypes.c_int), ("shop_ncards_col", ctypes.c_int),
        ("shop_base_n", ctypes.c_int), ("shop_base_w", ctypes.c_int),
        ("shop_cards_n", ctypes.c_int), ("shop_cards_w", ctypes.c_int),
        ("shop_item_n", ctypes.c_int), ("shop_item_w", ctypes.c_int),
        ("consumable_dim", ctypes.c_int), ("shop_ctx_dim", ctypes.c_int),
        ("vf_shop_row_w", ctypes.c_void_p), ("vf_shop_row_w_T", ctypes.c_void_p), ("vf_shop_row_b", ctypes.c_void_p),
        ("pi_key_emb", ctypes.c_void_p),
        ("shop_offer_w", ctypes.c_void_p), ("shop_offer_b", ctypes.c_void_p),
        ("shop_ctx_w", ctypes.c_void_p),
        ("shop_row_w", ctypes.c_void_p), ("shop_row_w_T", ctypes.c_void_p), ("shop_row_b", ctypes.c_void_p),
        ("shop_mid_w", ctypes.c_void_p), ("shop_mid_w_T", ctypes.c_void_p), ("shop_mid_b", ctypes.c_void_p),
        ("shop_out_w", ctypes.c_void_p), ("shop_out_b", ctypes.c_float),
        ("has_move_head", ctypes.c_int),
        ("move_row_w", ctypes.c_void_p), ("move_row_b", ctypes.c_void_p),
        ("move_ctx_w", ctypes.c_void_p),
        ("move_mid_w", ctypes.c_void_p), ("move_mid_b", ctypes.c_void_p),
        ("move_out_w", ctypes.c_void_p), ("move_out_b", ctypes.c_float),
        ("has_tarot_steps", ctypes.c_int),
        ("has_hmove_head", ctypes.c_int),
        ("hmove_row_w", ctypes.c_void_p), ("hmove_row_b", ctypes.c_void_p),
        ("hmove_ctx_w", ctypes.c_void_p),
        ("hmove_mid_w", ctypes.c_void_p), ("hmove_mid_b", ctypes.c_void_p),
        ("hmove_out_w", ctypes.c_void_p), ("hmove_out_b", ctypes.c_float),
        ("hmove_anchor", ctypes.c_int),
        ("jmove_anchor", ctypes.c_int),
        ("slot_center", ctypes.c_int),
        ("has_move_phase_bias", ctypes.c_int),
        ("move_phase_b", ctypes.c_float * 4),
        ("hmove_phase_b", ctypes.c_float * 4),
        ("compact_actor", ctypes.c_int),
        ("actor_jk_emb", ctypes.c_void_p),
        ("copier_compat", ctypes.c_void_p), ("copier_blueprint", ctypes.c_int), ("copier_brainstorm", ctypes.c_int),
        ("vf_copy_w", ctypes.c_void_p), ("copy_shop_w", ctypes.c_void_p), ("copy_move_w", ctypes.c_void_p),
    ]


class _BufferSlabsC(ctypes.Structure):
    _fields_ = [
        ("n_pi_slices", ctypes.c_int), ("n_vf_slices", ctypes.c_int),
        ("pi_base_ptrs", ctypes.c_void_p), ("pi_step_bytes", ctypes.c_void_p),
        ("pi_src_strides", ctypes.c_void_p), ("pi_dst_offs", ctypes.c_void_p), ("pi_copy_ws", ctypes.c_void_p),
        ("vf_base_ptrs", ctypes.c_void_p), ("vf_step_bytes", ctypes.c_void_p),
        ("vf_src_strides", ctypes.c_void_p), ("vf_dst_offs", ctypes.c_void_p), ("vf_copy_ws", ctypes.c_void_p),
        ("vf_to_pi_idx", ctypes.c_void_p),
        ("joker_base", ctypes.c_uint64), ("joker_step", ctypes.c_int64),
        ("ec_base", ctypes.c_uint64), ("ec_step", ctypes.c_int64),
        ("hc_base", ctypes.c_uint64), ("hc_step", ctypes.c_int64),
        ("m0_base", ctypes.c_uint64), ("m0_step", ctypes.c_int64),
        ("m1_base", ctypes.c_uint64), ("m1_step", ctypes.c_int64),
        ("m2_base", ctypes.c_uint64), ("m2_step", ctypes.c_int64),
        ("m3_base", ctypes.c_uint64), ("m3_step", ctypes.c_int64),
        ("m4_base", ctypes.c_uint64), ("m4_step", ctypes.c_int64),
        ("menu_stride", ctypes.c_int),
        ("global_base", ctypes.c_uint64), ("global_step", ctypes.c_int64),
        ("v3_base", ctypes.c_uint64), ("v3_step", ctypes.c_int64),
        ("shop_base_base", ctypes.c_uint64), ("shop_base_step", ctypes.c_int64),
        ("shop_cards_base", ctypes.c_uint64), ("shop_cards_step", ctypes.c_int64),
        ("shop_refs_base", ctypes.c_uint64), ("shop_refs_step", ctypes.c_int64),
        ("shop_item_base", ctypes.c_uint64), ("shop_item_step", ctypes.c_int64),
        ("consumable_base", ctypes.c_uint64), ("consumable_step", ctypes.c_int64),
        ("masks_base", ctypes.c_uint64), ("masks_step", ctypes.c_int64),
        ("pending_base", ctypes.c_uint64), ("pending_step", ctypes.c_int64),
        ("move_jokers_base", ctypes.c_uint64), ("move_jokers_step", ctypes.c_int64),
        ("move_refs_base", ctypes.c_uint64), ("move_refs_step", ctypes.c_int64),
        ("tarot_pending_base", ctypes.c_uint64), ("tarot_pending_step", ctypes.c_int64),
        ("hand_pending_base", ctypes.c_uint64), ("hand_pending_step", ctypes.c_int64),
        ("hmove_refs_base", ctypes.c_uint64), ("hmove_refs_step", ctypes.c_int64),
    ]


def _cache_dir() -> Path:
    base = Path(os.environ.get("XDG_CACHE_HOME") or (Path.home() / ".cache"))
    return base / "balatro_rl"


@functools.lru_cache(maxsize=1)
def _load_amx_lib():
    """Compile (once per source hash) and load `v3_amx.cpp`, or return None if unsupported/unavailable."""
    if platform.system() != "Darwin" or platform.machine() != "arm64":
        return None
    if not _CPP_PATH.is_file():
        return None
    clang = shutil.which("clang++")
    if clang is None:
        return None
    src_bytes = _CPP_PATH.read_bytes() + v3_copier.HEADER.read_bytes()
    py_inc = sysconfig.get_paths().get("include")
    has_py_h = bool(py_inc and (Path(py_inc) / "Python.h").is_file())
    base_flags = [
        "-std=c++17", "-O3", "-mcpu=native", "-ffp-contract=fast",
        "-shared", "-fPIC", "-DACCELERATE_NEW_LAPACK",
        "-framework", "Accelerate",
    ]
    pyext_flags = (
        [*base_flags, "-DBALATRO_PY_EXT", f"-I{py_inc}", "-undefined", "dynamic_lookup"]
        if has_py_h
        else base_flags
    )

    def _compile_cached(flags: list[str]) -> Path | None:
        tag = hashlib.sha256(src_bytes + ("\n" + " ".join(flags)).encode("utf-8")).hexdigest()[:12]
        cdir = _cache_dir()
        cdir.mkdir(parents=True, exist_ok=True)
        path = cdir / f"v3_amx_{tag}.dylib"
        if not path.is_file():
            tmp_path = cdir / f"v3_amx_{tag}.{os.getpid()}.tmp.dylib"
            try:
                subprocess.run(
                    [clang, *flags, str(_CPP_PATH), "-o", str(tmp_path)],
                    check=True,
                    capture_output=True,
                    text=True,
                )
                os.replace(tmp_path, path)
            except Exception:
                try:
                    tmp_path.unlink(missing_ok=True)
                except OSError:
                    pass
                return None
        return path

    so_path = _compile_cached(pyext_flags)
    built_pyext = has_py_h and so_path is not None
    if so_path is None and has_py_h:
        so_path = _compile_cached(base_flags)
    if so_path is None:
        return None
    try:
        lib = ctypes.CDLL(str(so_path))
        lib.rollout_forward_amx.argtypes = [
            ctypes.POINTER(_ActorWeightsC), ctypes.c_int,
            ctypes.c_void_p, ctypes.c_void_p,
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int,
            ctypes.c_void_p, ctypes.c_void_p,
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
            ctypes.c_void_p, ctypes.c_void_p,
            ctypes.c_void_p, ctypes.c_void_p,
            ctypes.c_int,
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
        ]
        lib.rollout_forward_amx.restype = ctypes.c_int
        lib.masked_sample_only.argtypes = [
            ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
        ]
        lib.masked_sample_only.restype = ctypes.c_int
        lib.float_to_u8_exact.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int64]
        lib.float_to_u8_exact.restype = ctypes.c_int
        lib.check_menu_tails_zero.argtypes = [
            ctypes.c_int, ctypes.c_int, ctypes.c_int,
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
        ]
        lib.check_menu_tails_zero.restype = ctypes.c_int
        lib.pack_obs_slices.argtypes = [
            ctypes.c_int, ctypes.c_int,
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
            ctypes.c_void_p, ctypes.c_int,
        ]
        lib.pack_obs_slices.restype = None
        lib.buf_copy_obs_and_masks.argtypes = [
            ctypes.c_int, ctypes.c_int,
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
            ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_int,
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int64,
        ]
        lib.buf_copy_obs_and_masks.restype = None
        lib.rollout_forward_amx_from_slabs.argtypes = [
            ctypes.POINTER(_ActorWeightsC), ctypes.POINTER(_BufferSlabsC),
            ctypes.c_int, ctypes.c_int,
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
            ctypes.c_int,
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
        ]
        lib.rollout_forward_amx_from_slabs.restype = ctypes.c_int
        lib.rollout_forward_amx_from_slabs_range.argtypes = [
            ctypes.POINTER(_ActorWeightsC), ctypes.POINTER(_BufferSlabsC),
            ctypes.c_int, ctypes.c_int, ctypes.c_int,
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
            ctypes.c_int,
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
        ]
        lib.rollout_forward_amx_from_slabs_range.restype = ctypes.c_int
        lib.vecnorm_step_reward.argtypes = [
            ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p,
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
            ctypes.c_double, ctypes.c_double, ctypes.c_double,
            ctypes.c_int, ctypes.c_int, ctypes.c_void_p,
        ]
        lib.vecnorm_step_reward.restype = None
        lib.vecnorm_rollout_reward.argtypes = [ctypes.c_int, *lib.vecnorm_step_reward.argtypes]
        lib.vecnorm_rollout_reward.restype = None
        lib.cpp_gae_f32.argtypes = [
            ctypes.c_int, ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_float, ctypes.c_float, ctypes.c_void_p, ctypes.c_void_p,
        ]
        lib.cpp_gae_f32.restype = None
        lib.amx_fast_tanh_test.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int]
        lib.amx_fast_tanh_test.restype = None
        lib.amx_fast_silu_test.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int]
        lib.amx_fast_silu_test.restype = None
        lib.predict_values_amx.argtypes = [
            ctypes.POINTER(_ActorWeightsC), ctypes.c_int,
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
            ctypes.c_int, ctypes.c_void_p,
        ]
        lib.predict_values_amx.restype = ctypes.c_int
        lib._py_ext = None
        if built_pyext:
            try:
                loader = importlib.machinery.ExtensionFileLoader("v3_amx_ext", str(so_path))
                spec = importlib.util.spec_from_loader("v3_amx_ext", loader)
                if spec is not None:
                    mod = importlib.util.module_from_spec(spec)
                    loader.exec_module(mod)
                    lib._py_ext = mod
            except Exception:
                lib._py_ext = None
        return lib
    except OSError:
        return None


def compute_gae(lib, buf, last_values: th.Tensor, dones: np.ndarray) -> None:
    """SB3's backwards pass on a contiguous, unflattened rollout."""
    shape = (buf.buffer_size, buf.n_envs)
    fields = (buf.rewards, buf.values, buf.episode_starts, buf.advantages, buf.returns)
    if not all(a.shape == shape and a.dtype == np.float32 and a.flags.c_contiguous for a in fields):
        raise ValueError("Expected contiguous float32 rollout fields of shape (steps, n_envs)")
    if not buf.advantages.flags.writeable or not buf.returns.flags.writeable:
        raise ValueError("Read-only GAE output buffer")
    substeps = getattr(buf, "substeps", None)
    if substeps is not None and bool(np.any(substeps)):
        raise ValueError("cpp_gae_f32 does not support joker-move substeps; use Python GAE")
    last = last_values.detach().cpu().contiguous().view(-1)
    done = np.ascontiguousarray(dones, dtype=np.bool_)
    if last.dtype != th.float32 or last.numel() != buf.n_envs or done.shape != (buf.n_envs,):
        raise ValueError("Expected one float32 last value and one done flag per environment")
    # SB3 multiplies the two Python floats before NumPy casts the result to float32.
    lib.cpp_gae_f32(
        *shape, buf.rewards.ctypes.data, buf.values.ctypes.data, buf.episode_starts.ctypes.data,
        last.data_ptr(), done.ctypes.data, buf.gamma, buf.gamma * buf.gae_lambda,
        buf.advantages.ctypes.data, buf.returns.ctypes.data,
    )


def amx_actor_available() -> bool:
    """True when the Apple Silicon Accelerate AMX rollout shared library is compiled and loadable."""
    return _load_amx_lib() is not None


def amx_fast_silu_enabled() -> bool:
    """True when the opt-in NEON fast SiLU in the --slot-act silu slot head is requested (default OFF, '0' or '1')."""
    raw = os.environ.get("BALATRO_AMX_FAST_SILU")
    if raw is None or raw == "0":
        return False
    if raw == "1":
        return True
    raise ValueError(f"Unsupported BALATRO_AMX_FAST_SILU={raw!r}; expected '0' or '1'")


def amx_fast_tanh_enabled() -> bool:
    """True when opt-in B2 NEON fast tanhf + O-2 paired slot_head is requested (default OFF)."""
    return os.environ.get("BALATRO_AMX_FAST_TANH", "0") not in ("", "0", "false", "False")


def float_to_u8_exact(src: np.ndarray, dst: np.ndarray) -> bool:
    """Zero-allocation NEON exact float32->uint8 conversion into `dst`; returns False if non-integer/out-of-range."""
    if src.shape != dst.shape:
        raise ValueError(f"float_to_u8_exact shape mismatch: src {src.shape} != dst {dst.shape}")
    if not dst.flags.writeable:
        raise ValueError("assignment destination is read-only")
    lib = _load_amx_lib()
    if lib is not None and src.dtype == np.float32 and dst.dtype == np.uint8 and src.flags.c_contiguous and dst.flags.c_contiguous:
        return bool(lib.float_to_u8_exact(src.ctypes.data, dst.ctypes.data, int(src.size)))
    u8 = src.astype(np.uint8)
    if np.array_equal(u8.astype(np.float32), src):
        dst[...] = u8
        return True
    return False


def check_menu_tails_zero(obs_np: dict[str, np.ndarray], menu_keys: tuple[str, ...], prefix: int = slot_head.N_SLOTS) -> bool:
    """16-wide NEON zero check across trailing columns `[prefix:]` for all 5 menu arrays."""
    lib = _load_amx_lib()
    if lib is not None and len(menu_keys) == 5:
        arrs = [obs_np[k] for k in menu_keys]
        a0 = arrs[0]
        if (
            a0.ndim == 2 and a0.dtype == np.float32 and a0.flags.c_contiguous
            and all(a.shape == a0.shape and a.dtype == np.float32 and a.flags.c_contiguous for a in arrs[1:])
        ):
            return bool(lib.check_menu_tails_zero(
                int(a0.shape[0]), int(prefix), int(a0.shape[1]),
                arrs[0].ctypes.data, arrs[1].ctypes.data, arrs[2].ctypes.data, arrs[3].ctypes.data, arrs[4].ctypes.data,
            ))
    return not any(obs_np[k][:, prefix:].any() for k in menu_keys)


def can_use_amx_actor(policy: Any, buf: Any) -> bool:
    """True when `policy` and `buf` satisfy every structural assumption of `v3_amx.cpp`."""
    if not amx_actor_available():
        return False
    if not v3_mps.can_use_mps_hybrid(policy, buf):
        return False
    pnet = policy.mlp_extractor.policy_net
    vnet = policy.mlp_extractor.value_net
    if not (
        isinstance(pnet, nn.Sequential) and len(pnet) == 5
        and isinstance(pnet[0], nn.LayerNorm)
        and isinstance(pnet[1], nn.Linear)
        and isinstance(pnet[2], nn.SiLU)
        and isinstance(pnet[3], nn.Linear)
        and isinstance(pnet[4], nn.SiLU)
    ):
        return False
    tw = int(pnet[1].out_features)
    hw = int(getattr(policy, "head_width", 64))
    if tw not in v3_policy.SUPPORTED_TRUNK_WIDTHS or hw not in v3_policy.SUPPORTED_HEAD_WIDTHS:
        return False
    if not (pnet[3].in_features == tw and pnet[3].out_features == tw):
        return False
    if not (
        isinstance(vnet, nn.Sequential) and len(vnet) == 5
        and isinstance(vnet[0], nn.LayerNorm)
        and isinstance(vnet[1], nn.Linear) and vnet[1].out_features == tw
        and isinstance(vnet[2], nn.SiLU)
        and isinstance(vnet[3], nn.Linear) and vnet[3].in_features == tw and vnet[3].out_features == tw
        and isinstance(vnet[4], nn.SiLU)
    ):
        return False
    if not (isinstance(policy.value_net, nn.Linear) and policy.value_net.in_features == tw and policy.value_net.out_features == 1):
        return False
    if not (isinstance(policy.action_net, nn.Linear) and policy.action_net.in_features == tw and policy.action_net.out_features == 2304):
        return False
    if len(policy.menu_keys) != 5:
        return False
    sp = policy.observation_space.spaces
    if (
        sp.get("global") is None or tuple(sp["global"].shape) != (235,)
        or sp.get("v3") is None or tuple(sp["v3"].shape) != (185,)
        or sp.get("joker") is None or tuple(sp["joker"].shape) != (8, 15)
        or sp.get("hand_card") is None or tuple(sp["hand_card"].shape) != (8, 15)
        or sp.get("entity_counts") is None or tuple(sp["entity_counts"].shape) != (5,)
        or sp.get("shop_base") is None or tuple(sp["shop_base"].shape) != (64, 63)
        or sp.get("shop_cards") is None or tuple(sp["shop_cards"].shape) != (32, 15)
        or sp.get("shop_refs") is None or tuple(sp["shop_refs"].shape) != (2304, 4)
        or sp.get("shop_item") is None or len(sp["shop_item"].shape) != 2 or sp["shop_item"].shape[0] > 16
        or sp.get("consumable") is None
    ):
        return False
    for mk in policy.menu_keys:
        if tuple(sp[mk].shape) != (2304,):
            return False
    vf_ext = policy.vf_features_extractor
    vf_emb = vf_ext.vf_key_emb
    if vf_emb.embedding_dim != 8 or vf_emb.num_embeddings != policy.n_keys + 1:
        return False
    if not (isinstance(vf_ext.vf_shop_row, nn.Linear) and vf_ext.vf_shop_row.in_features == 115 and vf_ext.vf_shop_row.out_features == hw):
        return False
    if not getattr(policy, "offers", False):
        return False
    if policy.key_emb.embedding_dim != 8 or policy.key_emb.num_embeddings != policy.n_keys + 1:
        return False
    it_w = int(sp["shop_item"].shape[1])
    cons_dim = int(np.prod(sp["consumable"].shape))
    ctx_dim = tw + 235 + 120 + cons_dim + 8 + 32
    if ctx_dim > 768 or 8 + (it_w - 1) > 32:
        return False
    if not (
        isinstance(policy.shop_offer, nn.Linear) and policy.shop_offer.in_features == 8 + (it_w - 1) and policy.shop_offer.out_features == 16
        and isinstance(policy.shop_ctx, nn.Linear) and policy.shop_ctx.in_features == ctx_dim and policy.shop_ctx.out_features == hw and policy.shop_ctx.bias is None
        and isinstance(policy.shop_row, nn.Linear) and policy.shop_row.in_features == 115 and policy.shop_row.out_features == hw
        and isinstance(policy.shop_mid, nn.Linear) and policy.shop_mid.in_features == hw and policy.shop_mid.out_features == hw
        and isinstance(policy.shop_out, nn.Linear) and policy.shop_out.in_features == hw and policy.shop_out.out_features == 1
    ):
        return False
    if getattr(policy, "joker_moves", False):
        if (
            sp.get("pending") is None or tuple(sp["pending"].shape) != (16,)
            or sp.get("move_jokers") is None or tuple(sp["move_jokers"].shape) != (16, 15)
            or sp.get("move_refs") is None or tuple(sp["move_refs"].shape) != (32, 5)
            or not (
                isinstance(policy.move_row, nn.Linear) and policy.move_row.in_features == 83 and policy.move_row.out_features == hw
                and isinstance(policy.move_ctx, nn.Linear) and policy.move_ctx.in_features == tw and policy.move_ctx.out_features == hw and policy.move_ctx.bias is None
                and isinstance(policy.move_mid, nn.Linear) and policy.move_mid.in_features == hw and policy.move_mid.out_features == hw
                and isinstance(policy.move_out, nn.Linear) and policy.move_out.in_features == hw and policy.move_out.out_features == 1
            )
        ):
            return False
    if getattr(policy, "copier_facts", False):
        if not getattr(policy, "joker_moves", False):
            return False
        for m in (vf_ext.vf_copy, policy.copy_shop, policy.copy_move):
            if not (isinstance(m, nn.Linear) and m.in_features == v3_copier.IN and m.out_features == hw and m.bias is None):
                return False
    if getattr(policy, "tarot_steps", False):
        if sp.get("tarot_pending") is None or tuple(sp["tarot_pending"].shape) != (8,):
            return False
    if getattr(policy, "hand_moves", False):
        if (
            sp.get("hand_pending") is None or tuple(sp["hand_pending"].shape) != (16,)
            or sp.get("hmove_refs") is None or tuple(sp["hmove_refs"].shape) != (32, 5)
            or not (
                isinstance(policy.hmove_row, nn.Linear) and policy.hmove_row.in_features == 99 and policy.hmove_row.out_features == hw
                and isinstance(policy.hmove_ctx, nn.Linear) and policy.hmove_ctx.in_features == tw and policy.hmove_ctx.out_features == hw and policy.hmove_ctx.bias is None
                and isinstance(policy.hmove_mid, nn.Linear) and policy.hmove_mid.in_features == hw and policy.hmove_mid.out_features == hw
                and isinstance(policy.hmove_out, nn.Linear) and policy.hmove_out.in_features == hw and policy.hmove_out.out_features == 1
            )
        ):
            return False
    d_vf_flat = sum(int(np.prod(sp[k].shape)) for k in vf_ext.flat_keys)
    compact = bool(getattr(policy, "compact_actor", False))
    if compact:
        pi_emb = getattr(policy.pi_features_extractor, "pi_key_emb", None)
        if not (isinstance(pi_emb, nn.Embedding) and pi_emb.embedding_dim == 8 and pi_emb.num_embeddings == policy.n_keys + 1):
            return False
    jk_dim = 64 if compact else 8
    if vnet[0].normalized_shape != (d_vf_flat + 2 * hw + jk_dim,):
        return False
    return True


def _check_status(rc: int, where: str) -> None:
    """Raise like `MaskableCategorical` (ValueError) when the native sampler saw a non-finite logit or value."""
    if rc != 0:
        raise ValueError(
            f"AMXRolloutActor.{where}: non-finite legal logit, value or softmax normaliser (status {rc}); "
            "the policy weights or observations contain NaN/Inf"
        )


class AMXRolloutActor:
    """Single-call Apple AMX + NEON + Accelerate + GCD exact-float32 rollout actor (`no_grad`).

    Handles all phases (hand-play, blind, shop, pack_opening) directly inside C++ with zero PyTorch fallback.
    Draws uniform samples from PyTorch's CPU RNG (`th.rand`) so `v3_train` resume bundles replay bit-for-bit.
    Never used by evaluation (`model.predict` / `v3_eval.py`).
    """

    def __init__(self, pol: v3_policy.V3Policy, use_gcd: int | None = None, *, fast_tanh: bool | None = None,
                 fast_silu: bool | None = None) -> None:
        lib = _load_amx_lib()
        if lib is None:
            raise RuntimeError("v3_amx native library is unavailable on this host")
        self.pol = pol
        self.lib = lib
        self.slot_act_id = slot_head.slot_act_id(pol)
        if use_gcd is None:
            use_gcd = 0 if os.environ.get("BALATRO_AMX_GCD", "1") in ("", "0", "false", "False") else 1
        self.use_gcd = int(use_gcd)
        forced_fast = getattr(pol, "_balatro_force_amx_fast_tanh", None)
        if forced_fast is not None:
            self.fast_tanh = bool(forced_fast)
        elif fast_tanh is not None:
            self.fast_tanh = bool(fast_tanh)
        else:
            self.fast_tanh = amx_fast_tanh_enabled()
        forced_silu = getattr(pol, "_balatro_force_amx_fast_silu", None)
        want_silu = forced_silu if forced_silu is not None else (fast_silu if fast_silu is not None else amx_fast_silu_enabled())
        self.fast_silu = bool(want_silu) and self.slot_act_id == slot_head.SLOT_ACT_IDS["silu"]
        self.act_idx, self.zero_idx = v3_mps.active_zero_column_indices(pol)
        self.pi_keys = tuple(pol.pi_features_extractor._keys)
        self.menu_keys = tuple(pol.menu_keys)
        self.menu_set = set(self.menu_keys)
        self.flat_vf_keys = tuple(pol.vf_features_extractor.flat_keys)
        self.n_keys = pol.n_keys
        self.compact_actor = bool(getattr(pol, "compact_actor", False))
        self.d_pi = pol.pi_features_extractor.features_dim
        self.d_pi_act = len(self.act_idx)
        self.trunk_w = int(pol.mlp_extractor.latent_dim_pi)
        self.head_w = int(getattr(pol, "head_width", 64))
        sp = pol.observation_space.spaces
        self.d_vf_flat = sum(int(np.prod(sp[k].shape)) for k in self.flat_vf_keys)
        self._obs_shapes = {k: tuple(int(d) for d in sp[k].shape) for k in sp}
        self.shop_item_shape = tuple(sp["shop_item"].shape)
        self.consumable_shape = tuple(sp["consumable"].shape)
        self.consumable_dim = int(np.prod(self.consumable_shape))
        self.arange8 = th.arange(8)

        _, kind = slot_head.layout_tables()
        card_idx, sel_cnt, _ = slot_head._fast_layout_tables()
        lay_static, _ = slot_head._dense_preproj_tables()
        self.card_idx_u8 = card_idx.to(th.uint8).contiguous()
        self.card_cnt_u8 = sel_cnt.squeeze(-1).to(th.uint8).contiguous()
        self.slot_bias_idx_u8 = (
            (kind - 1).clamp(min=0) * 5 + (sel_cnt.squeeze(-1).long() - 1).clamp(min=0)
        ).to(th.uint8).contiguous()
        self._lay_bias_slots = th.tensor([0, 8, 36, 92, 162, 218, 226, 254, 310, 380], dtype=th.long)
        self.lay_static = lay_static.contiguous()
        self.lay_nslots = (kind > 0).sum(dim=1).to(th.int32).contiguous()

        # Tree-DP parent & added-card tables for unique card subsets per hand size h in 0..8
        c_par = np.full((9, 218), -1, dtype=np.int16)
        c_add = np.zeros((9, 218), dtype=np.uint8)
        for h in range(1, 9):
            lay = h * 4 + 2  # Play-only layout holds exact nc unique combos in [0..nc)
            nc = int((kind[lay] > 0).sum().item())
            seen: dict[tuple[int, ...], int] = {}
            for s in range(nc):
                cnt = int(sel_cnt[lay, s, 0].item())
                tup = tuple(int(card_idx[lay, s, m].item()) for m in range(cnt))
                seen[tup] = s
                c_add[h, s] = tup[-1]
                c_par[h, s] = -1 if cnt == 1 else seen[tup[:-1]]
        self.combo_parent_i16 = th.from_numpy(c_par).contiguous()
        self.combo_added_u8 = th.from_numpy(c_add).contiguous()

        self.pi_slices: list[tuple[str, int, int, bool]] = []
        off = 0
        for k in self.pi_keys:
            is_m = k in self.menu_set
            w = slot_head.N_SLOTS if is_m else int(np.prod(sp[k].shape))
            self.pi_slices.append((k, off, off + w, is_m))
            off += w
        self.vf_slices: list[tuple[str, int, int]] = []
        off = 0
        for k in self.flat_vf_keys:
            w = int(np.prod(sp[k].shape))
            self.vf_slices.append((k, off, off + w))
            off += w

        self._cap = 0
        self._ensure_cap(16)
        self._keepalive: list[th.Tensor] = []
        self._w_cache: dict[str, th.Tensor] | None = None
        self.W = _ActorWeightsC()
        self._W_ptr = ctypes.addressof(self.W)
        self._W_ref = ctypes.byref(self.W)
        self._clear_binding()
        self._py_ext = getattr(lib, "_py_ext", None)
        self.refresh_weights()

    def _clear_binding(self) -> None:
        self._bound_slabs: _BufferSlabsC | None = None
        self._S_ptr = 0
        self._S_ref = None
        self._bound_meta: tuple | None = None
        self._bound_dims: tuple[int, int] | None = None
        self._bound_keepalive: list[Any] = []

    def _ensure_cap(self, B: int) -> None:
        if B <= self._cap:
            return
        cap = max(16, B)
        self._cap = cap
        self.x_pi_buf = np.empty((cap, self.d_pi_act), dtype=np.float32)
        self.vf_flat_buf = np.empty((cap, self.d_vf_flat), dtype=np.float32)
        self.out_values = np.empty(cap, dtype=np.float32)
        self.out_latent = np.empty((cap, self.trunk_w), dtype=np.float32)
        self.out_logits = np.empty((cap, 2304), dtype=np.float32)
        self.out_actions = np.empty(cap, dtype=np.int64)
        self.out_lp = np.empty(cap, dtype=np.float32)
        self._x_pi_ptr = int(self.x_pi_buf.ctypes.data)
        self._vf_flat_ptr = int(self.vf_flat_buf.ctypes.data)
        self._out_lat_ptr = int(self.out_latent.ctypes.data)
        self._out_lg_ptr = int(self.out_logits.ctypes.data)

    @th.no_grad()
    def refresh_weights(self) -> None:
        pol = self.pol
        pnet = pol.mlp_extractor.policy_net
        vnet = pol.mlp_extractor.value_net
        ln0, lin1, lin2 = pnet[0], pnet[1], pnet[3]
        vln0, vlin1, vlin2 = vnet[0], vnet[1], vnet[3]
        vf_ext = pol.vf_features_extractor

        c = self._w_cache
        tw = self.trunk_w
        tw_half = tw // 2
        hw = self.head_w
        if c is None:
            d_vf = int(vln0.normalized_shape[0])
            c = {
                "ln_w_act": th.empty(self.d_pi_act, dtype=th.float32),
                "ln_b_act": th.empty(self.d_pi_act, dtype=th.float32),
                "lin_w_act_T": th.empty((self.d_pi_act, tw), dtype=th.float32),
                "lin_w_act_T0": th.empty((self.d_pi_act, tw_half), dtype=th.float32),
                "lin_w_act_T1": th.empty((self.d_pi_act, tw_half), dtype=th.float32),
                "wz_gamma": th.empty(tw, dtype=th.float32),
                "lin_b_eff": th.empty(tw, dtype=th.float32),
                "pi_lin2_w_T": th.empty((tw, tw), dtype=th.float32),
                "vf_lin1_w_T": th.empty((d_vf, tw), dtype=th.float32),
                "vf_lin1_w_T0": th.empty((d_vf, tw_half), dtype=th.float32),
                "vf_lin1_w_T1": th.empty((d_vf, tw_half), dtype=th.float32),
                "vf_lin2_w_T": th.empty((tw, tw), dtype=th.float32),
                "act_w_T": th.empty((tw, 2304), dtype=th.float32),
                "act_w_436_T": th.empty((tw, 436), dtype=th.float32),
                "s_w_sum": th.empty((hw, 15), dtype=th.float32),
                "s_w_pm_menu_T": th.empty((20, hw), dtype=th.float32),
                "s_w_smk": th.empty((hw, 17), dtype=th.float32),
                "s_w_kept": th.empty((hw, 17), dtype=th.float32),
                "s_w_lat": th.empty((hw, tw), dtype=th.float32),
                "s_lay_proj": th.empty((36, 436, hw), dtype=th.float32),
                "s_lay_bias": th.empty((10, hw), dtype=th.float32),
                "vf_shop_row_w_T": th.empty((115, hw), dtype=th.float32),
                "shop_row_w_T": th.empty((115, hw), dtype=th.float32),
                "shop_mid_w_T": th.empty((hw, hw), dtype=th.float32),
            }
            self._w_cache = c

        # In-place buffer reuse eliminates ~30 PyTorch tensor allocations every rollout (A-PY1).
        th.index_select(ln0.weight, 0, self.act_idx, out=c["ln_w_act"])
        th.index_select(ln0.bias, 0, self.act_idx, out=c["ln_b_act"])
        lin_w_act = lin1.weight[:, self.act_idx]
        c["lin_w_act_T"].copy_(lin_w_act.t())
        c["lin_w_act_T0"].copy_(c["lin_w_act_T"][:, :tw_half])
        c["lin_w_act_T1"].copy_(c["lin_w_act_T"][:, tw_half:])
        if len(self.zero_idx) > 0:
            lin_w_zero = lin1.weight[:, self.zero_idx]
            th.mv(lin_w_zero, ln0.weight[self.zero_idx], out=c["wz_gamma"])
            th.mv(lin_w_zero, ln0.bias[self.zero_idx], out=c["lin_b_eff"])
            c["lin_b_eff"].add_(lin1.bias)
        else:
            c["wz_gamma"].zero_()
            c["lin_b_eff"].copy_(lin1.bias)

        w1, b1 = pol.slot_head[0].weight, pol.slot_head[0].bias
        c["s_w_sum"].copy_(w1[:, 0:15])
        c["s_w_pm_menu_T"][:15].copy_(w1[:, 15:30].t())
        c["s_w_pm_menu_T"][15:].copy_(w1[:, 67:72].t())
        th.sub(w1[:, 30:47], w1[:, 47:64], out=c["s_w_smk"])
        c["s_w_kept"].copy_(w1[:, 47:64])
        c["s_w_lat"].copy_(w1[:, 72:])
        s_w_lay = w1[:, 64:67]
        c["s_lay_proj"].copy_(F.linear(self.lay_static, s_w_lay, b1))
        c["s_lay_bias"].copy_(c["s_lay_proj"][35, self._lay_bias_slots])
        s_w2 = pol.slot_head[2].weight.reshape(-1).contiguous()

        c["pi_lin2_w_T"].copy_(lin2.weight.t())
        pi_lin2_b = lin2.bias.contiguous()
        vf_key_emb = vf_ext.vf_key_emb.weight.contiguous()
        vf_ln_w = vln0.weight.contiguous()
        vf_ln_b = vln0.bias.contiguous()
        c["vf_lin1_w_T"].copy_(vlin1.weight.t())
        c["vf_lin1_w_T0"].copy_(c["vf_lin1_w_T"][:, :tw_half])
        c["vf_lin1_w_T1"].copy_(c["vf_lin1_w_T"][:, tw_half:])
        vf_lin1_b = vlin1.bias.contiguous()
        c["vf_lin2_w_T"].copy_(vlin2.weight.t())
        vf_lin2_b = vlin2.bias.contiguous()
        val_w = pol.value_net.weight.reshape(-1).contiguous()
        act_w_row = pol.action_net.weight.contiguous()
        c["act_w_T"].copy_(act_w_row.t())
        c["act_w_436_T"].copy_(act_w_row[:436].t())
        act_b = pol.action_net.bias.contiguous()
        menu_w = pol.menu_weights.contiguous()

        vf_shop_row_w = vf_ext.vf_shop_row.weight.contiguous()
        c["vf_shop_row_w_T"].copy_(vf_shop_row_w.t())
        vf_shop_row_b = vf_ext.vf_shop_row.bias.contiguous()
        pi_key_emb = pol.key_emb.weight.contiguous()
        shop_offer_w = pol.shop_offer.weight.contiguous()
        shop_offer_b = pol.shop_offer.bias.contiguous()
        shop_ctx_w = pol.shop_ctx.weight.contiguous()
        shop_row_w = pol.shop_row.weight.contiguous()
        c["shop_row_w_T"].copy_(shop_row_w.t())
        shop_row_b = pol.shop_row.bias.contiguous()
        shop_mid_w = pol.shop_mid.weight.contiguous()
        c["shop_mid_w_T"].copy_(shop_mid_w.t())
        shop_mid_b = pol.shop_mid.bias.contiguous()
        shop_out_w = pol.shop_out.weight.reshape(-1).contiguous()
        has_mv = bool(getattr(pol, "joker_moves", False))
        move_tensors: list[th.Tensor] = []
        if has_mv:
            move_row_w = pol.move_row.weight.contiguous()
            move_row_b = pol.move_row.bias.contiguous()
            move_ctx_w = pol.move_ctx.weight.contiguous()
            move_mid_w = pol.move_mid.weight.contiguous()
            move_mid_b = pol.move_mid.bias.contiguous()
            move_out_w = pol.move_out.weight.reshape(-1).contiguous()
            move_tensors = [move_row_w, move_row_b, move_ctx_w, move_mid_w, move_mid_b, move_out_w]
        has_hmv = bool(getattr(pol, "hand_moves", False))
        hmove_tensors: list[th.Tensor] = []
        if has_hmv:
            hmove_row_w = pol.hmove_row.weight.contiguous()
            hmove_row_b = pol.hmove_row.bias.contiguous()
            hmove_ctx_w = pol.hmove_ctx.weight.contiguous()
            hmove_mid_w = pol.hmove_mid.weight.contiguous()
            hmove_mid_b = pol.hmove_mid.bias.contiguous()
            hmove_out_w = pol.hmove_out.weight.reshape(-1).contiguous()
            hmove_tensors = [hmove_row_w, hmove_row_b, hmove_ctx_w, hmove_mid_w, hmove_mid_b, hmove_out_w]

        actor_jk_emb = (
            pol.pi_features_extractor.pi_key_emb.weight.contiguous() if self.compact_actor else None
        )
        copier_tensors: list[th.Tensor] = []
        if getattr(pol, "copier_facts", False):
            compat, blueprint, brainstorm = v3_copier.table()
            copier_tensors = [th.from_numpy(compat), *(
                m.weight.contiguous() for m in (vf_ext.vf_copy, pol.copy_shop, pol.copy_move))]
        self._keepalive = [
            *c.values(), *copier_tensors,
            pi_lin2_b, vf_key_emb, vf_ln_w, vf_ln_b, vf_lin1_b, vf_lin2_b, val_w,
            act_w_row, act_b, menu_w, s_w2,
            self.card_idx_u8, self.card_cnt_u8, self.slot_bias_idx_u8, self.lay_nslots,
            self.combo_parent_i16, self.combo_added_u8,
            vf_shop_row_w, vf_shop_row_b, pi_key_emb, shop_offer_w, shop_offer_b,
            shop_ctx_w, shop_row_w, shop_row_b, shop_mid_w, shop_mid_b, shop_out_w,
            *move_tensors,
            *hmove_tensors,
            *([actor_jk_emb] if actor_jk_emb is not None else []),
        ]
        W = self.W
        W.d_pi = self.d_pi
        W.d_pi_act = self.d_pi_act
        W.d_vf = int(vln0.normalized_shape[0])
        W.d_vf_flat = self.d_vf_flat
        W.n_actions = 2304
        W.n_keys = self.n_keys
        W.trunk_w = tw
        W.head_w = hw
        W.pi_ln_eps = float(ln0.eps)
        W.vf_ln_eps = float(vln0.eps)
        W.pi_ln_w_act = c["ln_w_act"].data_ptr()
        W.pi_ln_b_act = c["ln_b_act"].data_ptr()
        W.pi_lin1_w_act_T = c["lin_w_act_T"].data_ptr()
        W.pi_lin1_w_act_T0 = c["lin_w_act_T0"].data_ptr()
        W.pi_lin1_w_act_T1 = c["lin_w_act_T1"].data_ptr()
        W.pi_lin1_b_eff = c["lin_b_eff"].data_ptr()
        W.pi_wz_gamma = c["wz_gamma"].data_ptr()
        W.pi_lin2_w_T = c["pi_lin2_w_T"].data_ptr()
        W.pi_lin2_b = pi_lin2_b.data_ptr()
        W.vf_key_emb = vf_key_emb.data_ptr()
        W.vf_ln_w = vf_ln_w.data_ptr()
        W.vf_ln_b = vf_ln_b.data_ptr()
        W.vf_lin1_w_T = c["vf_lin1_w_T"].data_ptr()
        W.vf_lin1_w_T0 = c["vf_lin1_w_T0"].data_ptr()
        W.vf_lin1_w_T1 = c["vf_lin1_w_T1"].data_ptr()
        W.vf_lin1_b = vf_lin1_b.data_ptr()
        W.vf_lin2_w_T = c["vf_lin2_w_T"].data_ptr()
        W.vf_lin2_b = vf_lin2_b.data_ptr()
        W.val_w = val_w.data_ptr()
        W.val_b = float(pol.value_net.bias.item())
        W.act_w_T = c["act_w_T"].data_ptr()
        W.act_w_436_T = c["act_w_436_T"].data_ptr()
        W.act_w_row = act_w_row.data_ptr()
        W.act_b = act_b.data_ptr()
        W.menu_w = menu_w.data_ptr()
        W.s_w_sum = c["s_w_sum"].data_ptr()
        W.s_w_pm_menu_T = c["s_w_pm_menu_T"].data_ptr()
        W.s_w_smk = c["s_w_smk"].data_ptr()
        W.s_w_kept = c["s_w_kept"].data_ptr()
        W.s_w_lat = c["s_w_lat"].data_ptr()
        W.s_lay_proj = c["s_lay_proj"].data_ptr()
        W.s_lay_bias = c["s_lay_bias"].data_ptr()
        W.s_w2 = s_w2.data_ptr()
        W.s_b2 = float(pol.slot_head[2].bias.item())
        W.card_idx = self.card_idx_u8.data_ptr()
        W.card_cnt = self.card_cnt_u8.data_ptr()
        W.slot_bias_idx = self.slot_bias_idx_u8.data_ptr()
        W.lay_nslots = self.lay_nslots.data_ptr()
        W.combo_parent = self.combo_parent_i16.data_ptr()
        W.combo_added = self.combo_added_u8.data_ptr()
        W.fast_tanh = 1 if self.fast_tanh else 0
        W.w_menu_nonfinite = 0 if bool(th.isfinite(w1[:, 67:72]).all().item()) else 1
        W.slot_act = self.slot_act_id
        W.fast_silu = 1 if self.fast_silu else 0

        W.shop_key_col = int(shop_view.KEY)
        W.shop_ncards_col = int(shop_view.NCARDS)
        W.shop_base_n = 64
        W.shop_base_w = 63
        W.shop_cards_n = 32
        W.shop_cards_w = 15
        W.shop_item_n = int(self.shop_item_shape[0])
        W.shop_item_w = int(self.shop_item_shape[1])
        W.consumable_dim = self.consumable_dim
        W.shop_ctx_dim = int(pol.shop_ctx.in_features)
        W.vf_shop_row_w = vf_shop_row_w.data_ptr()
        W.vf_shop_row_w_T = c["vf_shop_row_w_T"].data_ptr()
        W.vf_shop_row_b = vf_shop_row_b.data_ptr()
        W.pi_key_emb = pi_key_emb.data_ptr()
        W.shop_offer_w = shop_offer_w.data_ptr()
        W.shop_offer_b = shop_offer_b.data_ptr()
        W.shop_ctx_w = shop_ctx_w.data_ptr()
        W.shop_row_w = shop_row_w.data_ptr()
        W.shop_row_w_T = c["shop_row_w_T"].data_ptr()
        W.shop_row_b = shop_row_b.data_ptr()
        W.shop_mid_w = shop_mid_w.data_ptr()
        W.shop_mid_w_T = c["shop_mid_w_T"].data_ptr()
        W.shop_mid_b = shop_mid_b.data_ptr()
        W.shop_out_w = shop_out_w.data_ptr()
        W.shop_out_b = float(pol.shop_out.bias.item())
        W.has_move_head = 1 if has_mv else 0
        W.has_tarot_steps = 1 if bool(getattr(pol, "tarot_steps", False)) else 0
        W.has_hmove_head = 1 if has_hmv else 0
        if has_mv:
            W.move_row_w = move_row_w.data_ptr()
            W.move_row_b = move_row_b.data_ptr()
            W.move_ctx_w = move_ctx_w.data_ptr()
            W.move_mid_w = move_mid_w.data_ptr()
            W.move_mid_b = move_mid_b.data_ptr()
            W.move_out_w = move_out_w.data_ptr()
            W.move_out_b = float(pol.move_out.bias.item())
            W.jmove_anchor = 1 if bool(getattr(pol, "jmove_anchor", False)) else 0
        else:
            W.move_row_w = W.move_row_b = W.move_ctx_w = W.move_mid_w = W.move_mid_b = W.move_out_w = 0
            W.move_out_b = 0.0
            W.jmove_anchor = 0
        if has_hmv:
            W.hmove_row_w = hmove_row_w.data_ptr()
            W.hmove_row_b = hmove_row_b.data_ptr()
            W.hmove_ctx_w = hmove_ctx_w.data_ptr()
            W.hmove_mid_w = hmove_mid_w.data_ptr()
            W.hmove_mid_b = hmove_mid_b.data_ptr()
            W.hmove_out_w = hmove_out_w.data_ptr()
            W.hmove_out_b = float(pol.hmove_out.bias.item())
        W.hmove_anchor = 1 if (has_hmv and bool(getattr(pol, "hmove_anchor", False))) else 0
        W.slot_center = 1 if bool(getattr(pol, "slot_center", False)) else 0
        has_mpb = bool(getattr(pol, "use_move_phase_bias", False))
        W.has_move_phase_bias = 1 if has_mpb else 0
        mpb = getattr(pol, "move_phase_bias", None)
        hmpb = getattr(pol, "hmove_phase_bias", None)
        for i in range(4):
            W.move_phase_b[i] = float(mpb[i].item()) if (has_mpb and mpb is not None) else 0.0
            W.hmove_phase_b[i] = float(hmpb[i].item()) if (has_mpb and hmpb is not None) else 0.0
        W.compact_actor = 1 if self.compact_actor else 0
        W.actor_jk_emb = actor_jk_emb.data_ptr() if actor_jk_emb is not None else 0
        if copier_tensors:
            W.copier_blueprint, W.copier_brainstorm = blueprint, brainstorm
            W.copier_compat, W.vf_copy_w, W.copy_shop_w, W.copy_move_w = (t.data_ptr() for t in copier_tensors)

    def _validate_critic_obs(
        self, obs_np: dict[str, np.ndarray]
    ) -> tuple[int, np.ndarray, np.ndarray | None, np.ndarray | None, np.ndarray | None, np.ndarray | None, np.ndarray | None]:
        """Validate batch and trailing shapes for all critic inputs (shared by predict_values and forward_rollout_np)."""
        g_arr = self._ensure_f32_c(obs_np["global"])
        if g_arr.ndim != 2 or g_arr.shape[1] != 235:
            raise ValueError(f"AMXRolloutActor expected obs['global'] shape (B, 235), got {g_arr.shape}")
        B = int(g_arr.shape[0])
        if B == 0:
            return 0, g_arr, None, None, None, None, None
        jk_arr = self._ensure_f32_c(obs_np["joker"])
        ec_arr = self._ensure_f32_c(obs_np["entity_counts"])
        sb_arr = self._ensure_f32_c(obs_np["shop_base"])
        sc_arr = self._ensure_f32_c(obs_np["shop_cards"])
        sr_arr = self._ensure_f32_c(obs_np["shop_refs"])
        if jk_arr.shape != (B, 8, 15):
            raise ValueError(f"AMXRolloutActor expected obs['joker'] shape {(B, 8, 15)}, got {jk_arr.shape}")
        if ec_arr.shape != (B, 5):
            raise ValueError(f"AMXRolloutActor expected obs['entity_counts'] shape {(B, 5)}, got {ec_arr.shape}")
        if sb_arr.shape != (B, 64, 63) or sc_arr.shape != (B, 32, 15) or sr_arr.shape != (B, 2304, 4):
            raise ValueError(
                f"AMXRolloutActor invalid shop_base/shop_cards/shop_refs shape: "
                f"{sb_arr.shape}, {sc_arr.shape}, {sr_arr.shape}"
            )
        for k, _s, _e in self.vf_slices:
            arr = obs_np[k]
            exp = (B, *self._obs_shapes[k])
            if arr.shape != exp:
                raise ValueError(f"AMXRolloutActor expected obs[{k!r}] shape {exp}, got {arr.shape}")
        return B, g_arr, jk_arr, ec_arr, sb_arr, sc_arr, sr_arr

    @th.no_grad()
    def predict_values(self, obs_np: dict[str, np.ndarray]) -> th.Tensor:
        """C++ AMX critic-only value prediction (replaces PyTorch CPU fallback at end of rollout, A-PY1)."""
        B, g_arr, jk_arr, ec_arr, sb_arr, sc_arr, sr_arr = self._validate_critic_obs(obs_np)
        if B == 0:
            return th.empty((0, 1), dtype=th.float32)
        self._ensure_cap(B)
        vf_flat = self.vf_flat_buf[:B]
        for k, s, e in self.vf_slices:
            vf_flat[:, s:e] = obs_np[k].reshape(B, -1)
        pe_ptr = tp_ptr = hp_ptr = mj_ptr = 0
        if self.W.copier_compat:
            mj_arr = self._ensure_f32_c(obs_np["move_jokers"])
            if mj_arr.shape != (B, 16, 15):
                raise ValueError(f"AMXRolloutActor expected obs['move_jokers'] shape {(B, 16, 15)}, got {mj_arr.shape}")
            mj_ptr = mj_arr.ctypes.data
        if self.W.has_move_head:
            pe_arr = self._ensure_f32_c(obs_np["pending"])
            if pe_arr.shape != (B, 16):
                raise ValueError(f"AMXRolloutActor expected obs['pending'] shape {(B, 16)}, got {pe_arr.shape}")
            pe_ptr = pe_arr.ctypes.data
        if self.W.has_tarot_steps:
            tp_arr = self._ensure_f32_c(obs_np["tarot_pending"])
            if tp_arr.shape != (B, 8):
                raise ValueError(f"AMXRolloutActor expected obs['tarot_pending'] shape {(B, 8)}, got {tp_arr.shape}")
            tp_ptr = tp_arr.ctypes.data
        if self.W.has_hmove_head:
            hp_arr = self._ensure_f32_c(obs_np["hand_pending"])
            if hp_arr.shape != (B, 16):
                raise ValueError(f"AMXRolloutActor expected obs['hand_pending'] shape {(B, 16)}, got {hp_arr.shape}")
            hp_ptr = hp_arr.ctypes.data
        rc = self.lib.predict_values_amx(
            self._W_ref, B,
            self._vf_flat_ptr, jk_arr.ctypes.data, ec_arr.ctypes.data, g_arr.ctypes.data,
            sb_arr.ctypes.data, sc_arr.ctypes.data, sr_arr.ctypes.data,
            pe_ptr, tp_ptr, hp_ptr, mj_ptr,
            self.use_gcd, self.out_values.ctypes.data,
        )
        _check_status(rc, "predict_values")
        return th.from_numpy(self.out_values[:B].copy()).unsqueeze(1)

    @staticmethod
    def _ensure_f32_c(arr: np.ndarray) -> np.ndarray:
        if arr.dtype == np.float32 and arr.flags.c_contiguous:
            return arr
        return np.ascontiguousarray(arr, dtype=np.float32)

    @th.no_grad()
    def forward_rollout_np(
        self, obs_np: dict[str, np.ndarray], masks_np: np.ndarray
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Fast numpy-returning rollout forward (avoids unnecessary tensor/copy overhead inside collect_rollouts)."""
        B, g_arr, jk_arr, ec_arr, sb_arr, sc_arr, sr_arr = self._validate_critic_obs(obs_np)
        if B == 0:
            return np.empty(0, dtype=np.int64), np.empty(0, dtype=np.float32), np.empty(0, dtype=np.float32)
        self._ensure_cap(B)

        hc_arr = self._ensure_f32_c(obs_np["hand_card"])
        v3_arr = self._ensure_f32_c(obs_np["v3"])
        m_arrs = [self._ensure_f32_c(obs_np[k]) for k in self.menu_keys]
        mk_u8 = masks_np.view(np.uint8) if (masks_np.dtype == np.bool_ and masks_np.flags.c_contiguous) else (
            masks_np if (masks_np.dtype == np.uint8 and masks_np.flags.c_contiguous) else np.ascontiguousarray(masks_np, dtype=np.uint8)
        )
        if hc_arr.shape != (B, 8, 15):
            raise ValueError(f"AMXRolloutActor expected obs['hand_card'] shape {(B, 8, 15)}, got {hc_arr.shape}")
        if v3_arr.shape != (B, 185):
            raise ValueError(f"AMXRolloutActor expected obs['v3'] shape {(B, 185)}, got {v3_arr.shape}")
        if mk_u8.shape != (B, 2304):
            raise ValueError(f"AMXRolloutActor expected masks shape {(B, 2304)}, got {mk_u8.shape}")
        if m_arrs[0].ndim != 2 or m_arrs[0].shape[0] != B or m_arrs[0].shape[1] < slot_head.N_SLOTS:
            raise ValueError(f"AMXRolloutActor invalid menu shape {m_arrs[0].shape}")
        menu_stride = int(m_arrs[0].shape[1])
        for mk_name, m_arr in zip(self.menu_keys[1:], m_arrs[1:]):
            if m_arr.shape != (B, menu_stride):
                raise ValueError(f"AMXRolloutActor expected obs[{mk_name!r}] shape {(B, menu_stride)}, got {m_arr.shape}")
        si_arr = self._ensure_f32_c(obs_np["shop_item"])
        co_arr = self._ensure_f32_c(obs_np["consumable"])
        if si_arr.shape != (B, *self.shop_item_shape) or co_arr.shape != (B, *self.consumable_shape):
            raise ValueError("AMXRolloutActor invalid shop_item/consumable shape")
        for k, _s, _e, is_m in self.pi_slices:
            if not is_m:
                arr = obs_np[k]
                exp = (B, *self._obs_shapes[k])
                if arr.shape != exp:
                    raise ValueError(f"AMXRolloutActor expected obs[{k!r}] shape {exp}, got {arr.shape}")

        x_pi = self.x_pi_buf[:B]
        for k, s, e, is_m in self.pi_slices:
            arr = obs_np[k]
            x_pi[:, s:e] = arr[:, : slot_head.N_SLOTS] if is_m else arr.reshape(B, -1)
        vf_flat = self.vf_flat_buf[:B]
        for k, s, e in self.vf_slices:
            vf_flat[:, s:e] = obs_np[k].reshape(B, -1)

        pe_ptr = mj_ptr = mr_ptr = tp_ptr = hp_ptr = hmr_ptr = 0
        if self.W.has_move_head:
            pe_arr = self._ensure_f32_c(obs_np["pending"])
            mj_arr = self._ensure_f32_c(obs_np["move_jokers"])
            mr_arr = self._ensure_f32_c(obs_np["move_refs"])
            if pe_arr.shape != (B, 16) or mj_arr.shape != (B, 16, 15) or mr_arr.shape != (B, 32, 5):
                raise ValueError("AMXRolloutActor invalid pending/move_jokers/move_refs shape")
            pe_ptr = pe_arr.ctypes.data
            mj_ptr = mj_arr.ctypes.data
            mr_ptr = mr_arr.ctypes.data
        if self.W.has_tarot_steps:
            tp_arr = self._ensure_f32_c(obs_np["tarot_pending"])
            if tp_arr.shape != (B, 8):
                raise ValueError(f"AMXRolloutActor expected obs['tarot_pending'] shape {(B, 8)}, got {tp_arr.shape}")
            tp_ptr = tp_arr.ctypes.data
        if self.W.has_hmove_head:
            hp_arr = self._ensure_f32_c(obs_np["hand_pending"])
            hmr_arr = self._ensure_f32_c(obs_np["hmove_refs"])
            if hp_arr.shape != (B, 16) or hmr_arr.shape != (B, 32, 5):
                raise ValueError("AMXRolloutActor invalid hand_pending/hmove_refs shape")
            hp_ptr = hp_arr.ctypes.data
            hmr_ptr = hmr_arr.ctypes.data
        # Always draw from PyTorch CPU RNG once per call so resume bundles replay bit-for-bit.
        u_rand_t = th.rand(B, dtype=th.float32)

        rc = self.lib.rollout_forward_amx(
            ctypes.byref(self.W), B,
            self.x_pi_buf.ctypes.data, self.vf_flat_buf.ctypes.data,
            jk_arr.ctypes.data, ec_arr.ctypes.data, hc_arr.ctypes.data,
            m_arrs[0].ctypes.data, m_arrs[1].ctypes.data, m_arrs[2].ctypes.data,
            m_arrs[3].ctypes.data, m_arrs[4].ctypes.data, menu_stride,
            g_arr.ctypes.data, v3_arr.ctypes.data,
            sb_arr.ctypes.data, sc_arr.ctypes.data, sr_arr.ctypes.data, si_arr.ctypes.data, co_arr.ctypes.data,
            pe_ptr, mj_ptr, mr_ptr, tp_ptr, hp_ptr, hmr_ptr,
            mk_u8.ctypes.data, u_rand_t.data_ptr(),
            self.use_gcd,
            self.out_values.ctypes.data, self.out_latent.ctypes.data, self.out_logits.ctypes.data,
            self.out_actions.ctypes.data, self.out_lp.ctypes.data,
        )
        _check_status(rc, "forward_rollout_np")
        return self.out_actions[:B], self.out_values[:B], self.out_lp[:B]

    def bind_buffer(self, buf: Any) -> bool:
        """Bind a `V3RolloutBuffer` once per rollout for zero-Python-overhead `forward_rollout_buf_row`."""
        obs = buf.observations
        mk = buf.action_masks
        T = int(buf.buffer_size)
        B = int(buf.n_envs)
        if not (
            T > 0 and B > 0
            and isinstance(mk, np.ndarray) and mk.dtype == np.bool_ and mk.flags.c_contiguous
            and mk.shape == (T, B, 2304)
            and len(buf._menu_prefix) == len(self.menu_keys)
            and "shop_refs" in buf._uint8_keys
        ):
            self._clear_binding()
            return False
        self._ensure_cap(B)
        # Validate every array's contiguity, dtype, and shape once
        sr = obs["shop_refs"]
        if not (isinstance(sr, np.ndarray) and sr.dtype == np.uint8 and sr.flags.c_contiguous and sr.shape == (T, B, 2304, 4)):
            self._clear_binding()
            return False
        m0 = obs[self.menu_keys[0]]
        if not (isinstance(m0, np.ndarray) and m0.ndim == 3 and m0.shape[:2] == (T, B) and int(m0.shape[2]) >= slot_head.N_SLOTS):
            self._clear_binding()
            return False
        m_stride = int(m0.shape[2])
        has_mv = bool(self.W.has_move_head)
        has_tarot = bool(self.W.has_tarot_steps)
        has_hmv = bool(self.W.has_hmove_head)
        mv_arrays = [obs["pending"], obs["move_jokers"], obs["move_refs"]] if has_mv else []
        tarot_arrays = [obs["tarot_pending"]] if has_tarot else []
        hmv_arrays = [obs["hand_pending"], obs["hmove_refs"]] if has_hmv else []
        # Fast cache hit if exact buffer arrays unchanged
        key_arrays = [obs[k] for k in self.pi_keys] + [obs[k] for k in self.flat_vf_keys] + [
            obs["joker"], obs["entity_counts"], obs["hand_card"], obs["global"], obs["v3"],
            obs["shop_base"], obs["shop_cards"], sr, obs["shop_item"], obs["consumable"],
            *mv_arrays, *tarot_arrays, *hmv_arrays, mk,
        ]
        sig = (T, B, m_stride, tuple((a.ctypes.data, a.shape, a.dtype) for a in key_arrays))
        if self._bound_meta == sig and self._bound_slabs is not None and self._S_ptr != 0 and self._bound_dims == (T, B):
            return True

        check_keys = set(self.pi_keys) | set(self.flat_vf_keys) | {
            "joker", "entity_counts", "hand_card", "global", "v3",
            "shop_base", "shop_cards", "shop_item", "consumable",
        }
        if has_mv:
            check_keys |= {"pending", "move_jokers", "move_refs"}
        if has_tarot:
            check_keys.add("tarot_pending")
        if has_hmv:
            check_keys |= {"hand_pending", "hmove_refs"}
        for k in check_keys:
            a = obs[k]
            exp_shape = (T, B, m_stride) if k in self.menu_set else (T, B, *self._obs_shapes[k])
            if not (isinstance(a, np.ndarray) and a.dtype == np.float32 and a.flags.c_contiguous and a.shape == exp_shape):
                self._clear_binding()
                return False

        pi_ptrs = np.empty(len(self.pi_slices), dtype=np.uint64)
        pi_steps = np.empty(len(self.pi_slices), dtype=np.int64)
        pi_strides = np.empty(len(self.pi_slices), dtype=np.int32)
        pi_offs = np.empty(len(self.pi_slices), dtype=np.int32)
        pi_ws = np.empty(len(self.pi_slices), dtype=np.int32)
        for i, (k, s, e, is_m) in enumerate(self.pi_slices):
            a = obs[k]
            pi_ptrs[i] = a.ctypes.data
            pi_steps[i] = int(a.strides[0])
            pi_strides[i] = int(a.strides[1] // 4)
            pi_offs[i] = int(s)
            pi_ws[i] = int(e - s)

        vf_ptrs = np.empty(len(self.vf_slices), dtype=np.uint64)
        vf_steps = np.empty(len(self.vf_slices), dtype=np.int64)
        vf_strides = np.empty(len(self.vf_slices), dtype=np.int32)
        vf_offs = np.empty(len(self.vf_slices), dtype=np.int32)
        vf_ws = np.empty(len(self.vf_slices), dtype=np.int32)
        vf_to_pi = np.full(len(self.vf_slices), -1, dtype=np.int32)
        for i, (k, s, e) in enumerate(self.vf_slices):
            a = obs[k]
            vf_ptrs[i] = a.ctypes.data
            vf_steps[i] = int(a.strides[0])
            vf_strides[i] = int(a.strides[1] // 4)
            vf_offs[i] = int(s)
            vf_ws[i] = int(e - s)
            for p in range(len(self.pi_slices)):
                if (
                    pi_ptrs[p] == vf_ptrs[i]
                    and pi_steps[p] == vf_steps[i]
                    and pi_strides[p] == vf_strides[i]
                    and pi_ws[p] == vf_ws[i]
                ):
                    vf_to_pi[i] = p
                    break

        S = _BufferSlabsC()
        S.n_pi_slices = len(self.pi_slices)
        S.n_vf_slices = len(self.vf_slices)
        S.pi_base_ptrs = pi_ptrs.ctypes.data
        S.pi_step_bytes = pi_steps.ctypes.data
        S.pi_src_strides = pi_strides.ctypes.data
        S.pi_dst_offs = pi_offs.ctypes.data
        S.pi_copy_ws = pi_ws.ctypes.data
        S.vf_base_ptrs = vf_ptrs.ctypes.data
        S.vf_step_bytes = vf_steps.ctypes.data
        S.vf_src_strides = vf_strides.ctypes.data
        S.vf_dst_offs = vf_offs.ctypes.data
        S.vf_copy_ws = vf_ws.ctypes.data
        S.vf_to_pi_idx = vf_to_pi.ctypes.data

        def _set(name_b: str, name_s: str, arr: np.ndarray) -> None:
            setattr(S, name_b, int(arr.ctypes.data))
            setattr(S, name_s, int(arr.strides[0]))

        _set("joker_base", "joker_step", obs["joker"])
        _set("ec_base", "ec_step", obs["entity_counts"])
        _set("hc_base", "hc_step", obs["hand_card"])
        for idx, mk_name in enumerate(self.menu_keys):
            _set(f"m{idx}_base", f"m{idx}_step", obs[mk_name])
        S.menu_stride = m_stride
        _set("global_base", "global_step", obs["global"])
        _set("v3_base", "v3_step", obs["v3"])
        _set("shop_base_base", "shop_base_step", obs["shop_base"])
        _set("shop_cards_base", "shop_cards_step", obs["shop_cards"])
        _set("shop_refs_base", "shop_refs_step", sr)
        _set("shop_item_base", "shop_item_step", obs["shop_item"])
        _set("consumable_base", "consumable_step", obs["consumable"])
        _set("masks_base", "masks_step", mk)
        if has_mv:
            _set("pending_base", "pending_step", obs["pending"])
            _set("move_jokers_base", "move_jokers_step", obs["move_jokers"])
            _set("move_refs_base", "move_refs_step", obs["move_refs"])
        else:
            S.pending_base = S.move_jokers_base = S.move_refs_base = 0
            S.pending_step = S.move_jokers_step = S.move_refs_step = 0
        if has_tarot:
            _set("tarot_pending_base", "tarot_pending_step", obs["tarot_pending"])
        else:
            S.tarot_pending_base = 0
            S.tarot_pending_step = 0
        if has_hmv:
            _set("hand_pending_base", "hand_pending_step", obs["hand_pending"])
            _set("hmove_refs_base", "hmove_refs_step", obs["hmove_refs"])
        else:
            S.hand_pending_base = S.hmove_refs_base = 0
            S.hand_pending_step = S.hmove_refs_step = 0

        self._bound_slabs = S
        self._S_ptr = ctypes.addressof(S)
        self._S_ref = ctypes.byref(S)
        self._bound_meta = sig
        self._bound_dims = (T, B)
        self._bound_keepalive = [
            pi_ptrs, pi_steps, pi_strides, pi_offs, pi_ws,
            vf_ptrs, vf_steps, vf_strides, vf_offs, vf_ws, vf_to_pi,
            *key_arrays,
        ]
        return True

    def forward_rollout_buf_row(
        self, B: int, pos: int, u_rand_ptr: int,
        out_values_ptr: int, out_actions_ptr: int, out_lp_ptr: int,
    ) -> None:
        """Single-call forward reading directly from bound `V3RolloutBuffer` row `pos` and writing
        `(values, actions, log_probs)` directly into caller-provided row buffers."""
        if self._bound_slabs is None or self._S_ptr == 0 or self._S_ref is None or self._bound_dims is None:
            raise TypeError("AMXRolloutActor.forward_rollout_buf_row requires an active bind_buffer() binding")
        T, n_envs = self._bound_dims
        if pos < 0 or pos >= T or B < 0 or B > n_envs:
            raise ValueError(
                f"AMXRolloutActor.forward_rollout_buf_row out of bounds: B={B}, pos={pos}, bound=(T={T}, n_envs={n_envs})"
            )
        ext = getattr(self.lib, "_py_ext", None)
        if ext is not None:
            rc = ext.forward_row(
                self._W_ptr, self._S_ptr, B, pos,
                self._x_pi_ptr, self._vf_flat_ptr, u_rand_ptr, self.use_gcd,
                out_values_ptr, self._out_lat_ptr, self._out_lg_ptr, out_actions_ptr, out_lp_ptr,
            )
        else:
            rc = self.lib.rollout_forward_amx_from_slabs(
                self._W_ref, self._S_ref,
                B, pos,
                self._x_pi_ptr, self._vf_flat_ptr, u_rand_ptr,
                self.use_gcd,
                out_values_ptr, self._out_lat_ptr, self._out_lg_ptr,
                out_actions_ptr, out_lp_ptr,
            )
        _check_status(rc, "forward_rollout_buf_row")

    def forward_rollout_buf_range(
        self, env_start: int, env_count: int, pos: int, u_rand_ptr: int,
        out_values_ptr: int, out_actions_ptr: int, out_lp_ptr: int,
    ) -> None:
        """Forward pass over envs `[env_start, env_start + env_count)` from bound `V3RolloutBuffer` row `pos`,
        writing contiguous `(env_count,)` outputs into caller-provided row pointers (used by half-batch ping-pong)."""
        if self._bound_slabs is None or self._S_ptr == 0 or self._S_ref is None or self._bound_dims is None:
            raise TypeError("AMXRolloutActor.forward_rollout_buf_range requires an active bind_buffer() binding")
        T, n_envs = self._bound_dims
        if pos < 0 or pos >= T or env_start < 0 or env_count < 0 or env_start + env_count > n_envs:
            raise ValueError(
                f"AMXRolloutActor.forward_rollout_buf_range out of bounds: "
                f"env_start={env_start}, env_count={env_count}, pos={pos}, bound=(T={T}, n_envs={n_envs})"
            )
        ext = getattr(self.lib, "_py_ext", None)
        if ext is not None:
            rc = ext.forward_range(
                self._W_ptr, self._S_ptr, env_start, env_count, pos,
                self._x_pi_ptr, self._vf_flat_ptr, u_rand_ptr, self.use_gcd,
                out_values_ptr, self._out_lat_ptr, self._out_lg_ptr, out_actions_ptr, out_lp_ptr,
            )
        else:
            rc = self.lib.rollout_forward_amx_from_slabs_range(
                self._W_ref, self._S_ref,
                env_start, env_count, pos,
                self._x_pi_ptr, self._vf_flat_ptr, u_rand_ptr,
                self.use_gcd,
                out_values_ptr, self._out_lat_ptr, self._out_lg_ptr,
                out_actions_ptr, out_lp_ptr,
            )
        _check_status(rc, "forward_rollout_buf_range")

    @th.no_grad()
    def forward_rollout(
        self, obs_np: dict[str, np.ndarray], masks_np: np.ndarray
    ) -> tuple[th.Tensor, th.Tensor, th.Tensor]:
        acts, vals, lps = self.forward_rollout_np(obs_np, masks_np)
        return (
            th.from_numpy(acts.copy()),
            th.from_numpy(vals.copy()).unsqueeze(1),
            th.from_numpy(lps.copy()),
        )
