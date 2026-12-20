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
import os
import platform
import shutil
import subprocess
from pathlib import Path
from typing import Any

import numpy as np
import torch as th
import torch.nn as nn
import torch.nn.functional as F

import shop_view
import slot_head
import v3_mps
import v3_policy

_CPP_PATH = Path(__file__).resolve().with_name("v3_amx.cpp")


class _ActorWeightsC(ctypes.Structure):
    _fields_ = [
        ("d_pi", ctypes.c_int), ("d_pi_act", ctypes.c_int), ("d_vf", ctypes.c_int),
        ("d_vf_flat", ctypes.c_int), ("n_actions", ctypes.c_int), ("n_keys", ctypes.c_int),
        ("pi_ln_eps", ctypes.c_float), ("vf_ln_eps", ctypes.c_float),
        ("pi_ln_w_act", ctypes.c_void_p), ("pi_ln_b_act", ctypes.c_void_p),
        ("pi_lin1_w_act_T", ctypes.c_void_p), ("pi_lin1_b_eff", ctypes.c_void_p), ("pi_wz_gamma", ctypes.c_void_p),
        ("pi_lin2_w_T", ctypes.c_void_p), ("pi_lin2_b", ctypes.c_void_p),
        ("vf_key_emb", ctypes.c_void_p), ("vf_ln_w", ctypes.c_void_p), ("vf_ln_b", ctypes.c_void_p),
        ("vf_lin1_w_T", ctypes.c_void_p), ("vf_lin1_b", ctypes.c_void_p),
        ("vf_lin2_w_T", ctypes.c_void_p), ("vf_lin2_b", ctypes.c_void_p),
        ("val_w", ctypes.c_void_p), ("val_b", ctypes.c_float),
        ("act_w_T", ctypes.c_void_p), ("act_b", ctypes.c_void_p), ("menu_w", ctypes.c_void_p),
        ("s_w_sum", ctypes.c_void_p), ("s_w_pm_menu_T", ctypes.c_void_p),
        ("s_w_smk", ctypes.c_void_p), ("s_w_kept", ctypes.c_void_p),
        ("s_w_lat", ctypes.c_void_p), ("s_lay_proj", ctypes.c_void_p), ("s_lay_bias", ctypes.c_void_p),
        ("s_w2", ctypes.c_void_p), ("s_b2", ctypes.c_float),
        ("card_idx", ctypes.c_void_p), ("card_cnt", ctypes.c_void_p), ("slot_bias_idx", ctypes.c_void_p), ("lay_nslots", ctypes.c_void_p),
        ("combo_parent", ctypes.c_void_p), ("combo_added", ctypes.c_void_p),
        ("fast_tanh", ctypes.c_int), ("w_menu_nonfinite", ctypes.c_int),
        ("shop_key_col", ctypes.c_int), ("shop_ncards_col", ctypes.c_int),
        ("shop_base_n", ctypes.c_int), ("shop_base_w", ctypes.c_int),
        ("shop_cards_n", ctypes.c_int), ("shop_cards_w", ctypes.c_int),
        ("shop_item_n", ctypes.c_int), ("shop_item_w", ctypes.c_int),
        ("consumable_dim", ctypes.c_int), ("shop_ctx_dim", ctypes.c_int),
        ("vf_shop_row_w", ctypes.c_void_p), ("vf_shop_row_b", ctypes.c_void_p),
        ("pi_key_emb", ctypes.c_void_p),
        ("shop_offer_w", ctypes.c_void_p), ("shop_offer_b", ctypes.c_void_p),
        ("shop_ctx_w", ctypes.c_void_p),
        ("shop_row_w", ctypes.c_void_p), ("shop_row_b", ctypes.c_void_p),
        ("shop_mid_w", ctypes.c_void_p), ("shop_mid_b", ctypes.c_void_p),
        ("shop_out_w", ctypes.c_void_p), ("shop_out_b", ctypes.c_float),
        ("has_move_head", ctypes.c_int),
        ("move_row_w", ctypes.c_void_p), ("move_row_b", ctypes.c_void_p),
        ("move_ctx_w", ctypes.c_void_p),
        ("move_mid_w", ctypes.c_void_p), ("move_mid_b", ctypes.c_void_p),
        ("move_out_w", ctypes.c_void_p), ("move_out_b", ctypes.c_float),
    ]


class _BufferSlabsC(ctypes.Structure):
    _fields_ = [
        ("n_pi_slices", ctypes.c_int), ("n_vf_slices", ctypes.c_int),
        ("pi_base_ptrs", ctypes.c_void_p), ("pi_step_bytes", ctypes.c_void_p),
        ("pi_src_strides", ctypes.c_void_p), ("pi_dst_offs", ctypes.c_void_p), ("pi_copy_ws", ctypes.c_void_p),
        ("vf_base_ptrs", ctypes.c_void_p), ("vf_step_bytes", ctypes.c_void_p),
        ("vf_src_strides", ctypes.c_void_p), ("vf_dst_offs", ctypes.c_void_p), ("vf_copy_ws", ctypes.c_void_p),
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
    src_bytes = _CPP_PATH.read_bytes()
    build_flags = [
        "-std=c++17", "-O3", "-mcpu=native", "-ffp-contract=fast",
        "-shared", "-fPIC", "-DACCELERATE_NEW_LAPACK",
        "-framework", "Accelerate",
    ]
    tag = hashlib.sha256(src_bytes + ("\n" + " ".join(build_flags)).encode("utf-8")).hexdigest()[:12]
    cdir = _cache_dir()
    cdir.mkdir(parents=True, exist_ok=True)
    so_path = cdir / f"v3_amx_{tag}.dylib"
    if not so_path.is_file():
        tmp_path = cdir / f"v3_amx_{tag}.{os.getpid()}.tmp.dylib"
        try:
            subprocess.run(
                [clang, *build_flags, str(_CPP_PATH), "-o", str(tmp_path)],
                check=True,
                capture_output=True,
                text=True,
            )
            os.replace(tmp_path, so_path)
        except Exception:
            try:
                tmp_path.unlink(missing_ok=True)
            except OSError:
                pass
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
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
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
        and isinstance(pnet[1], nn.Linear) and pnet[1].out_features == 128
        and isinstance(pnet[2], nn.SiLU)
        and isinstance(pnet[3], nn.Linear) and pnet[3].in_features == 128 and pnet[3].out_features == 128
        and isinstance(pnet[4], nn.SiLU)
    ):
        return False
    if not (
        isinstance(vnet, nn.Sequential) and len(vnet) == 5
        and isinstance(vnet[0], nn.LayerNorm)
        and isinstance(vnet[1], nn.Linear) and vnet[1].out_features == 128
        and isinstance(vnet[2], nn.SiLU)
        and isinstance(vnet[3], nn.Linear) and vnet[3].in_features == 128 and vnet[3].out_features == 128
        and isinstance(vnet[4], nn.SiLU)
    ):
        return False
    if not (isinstance(policy.value_net, nn.Linear) and policy.value_net.in_features == 128 and policy.value_net.out_features == 1):
        return False
    if not (isinstance(policy.action_net, nn.Linear) and policy.action_net.in_features == 128 and policy.action_net.out_features == 2304):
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
    if not (isinstance(vf_ext.vf_shop_row, nn.Linear) and vf_ext.vf_shop_row.in_features == 115 and vf_ext.vf_shop_row.out_features == 64):
        return False
    if not getattr(policy, "offers", False):
        return False
    if policy.key_emb.embedding_dim != 8 or policy.key_emb.num_embeddings != policy.n_keys + 1:
        return False
    it_w = int(sp["shop_item"].shape[1])
    cons_dim = int(np.prod(sp["consumable"].shape))
    ctx_dim = 128 + 235 + 120 + cons_dim + 8 + 32
    if ctx_dim > 640 or 8 + (it_w - 1) > 32:
        return False
    if not (
        isinstance(policy.shop_offer, nn.Linear) and policy.shop_offer.in_features == 8 + (it_w - 1) and policy.shop_offer.out_features == 16
        and isinstance(policy.shop_ctx, nn.Linear) and policy.shop_ctx.in_features == ctx_dim and policy.shop_ctx.out_features == 64 and policy.shop_ctx.bias is None
        and isinstance(policy.shop_row, nn.Linear) and policy.shop_row.in_features == 115 and policy.shop_row.out_features == 64
        and isinstance(policy.shop_mid, nn.Linear) and policy.shop_mid.in_features == 64 and policy.shop_mid.out_features == 64
        and isinstance(policy.shop_out, nn.Linear) and policy.shop_out.in_features == 64 and policy.shop_out.out_features == 1
    ):
        return False
    if getattr(policy, "joker_moves", False):
        if (
            sp.get("pending") is None or tuple(sp["pending"].shape) != (16,)
            or sp.get("move_jokers") is None or tuple(sp["move_jokers"].shape) != (16, 15)
            or sp.get("move_refs") is None or tuple(sp["move_refs"].shape) != (32, 5)
            or not (
                isinstance(policy.move_row, nn.Linear) and policy.move_row.in_features == 83 and policy.move_row.out_features == 64
                and isinstance(policy.move_ctx, nn.Linear) and policy.move_ctx.in_features == 128 and policy.move_ctx.out_features == 64 and policy.move_ctx.bias is None
                and isinstance(policy.move_mid, nn.Linear) and policy.move_mid.in_features == 64 and policy.move_mid.out_features == 64
                and isinstance(policy.move_out, nn.Linear) and policy.move_out.in_features == 64 and policy.move_out.out_features == 1
            )
        ):
            return False
    d_vf_flat = sum(int(np.prod(sp[k].shape)) for k in vf_ext.flat_keys)
    if vnet[0].normalized_shape != (d_vf_flat + 128 + 8,):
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

    def __init__(self, pol: v3_policy.V3Policy, use_gcd: int | None = None, *, fast_tanh: bool | None = None) -> None:
        lib = _load_amx_lib()
        if lib is None:
            raise RuntimeError("v3_amx native library is unavailable on this host")
        self.pol = pol
        self.lib = lib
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
        self.act_idx, self.zero_idx = v3_mps.active_zero_column_indices(pol)
        self.pi_keys = tuple(pol.pi_features_extractor._keys)
        self.menu_keys = tuple(pol.menu_keys)
        self.menu_set = set(self.menu_keys)
        self.flat_vf_keys = tuple(pol.vf_features_extractor.flat_keys)
        self.n_keys = pol.n_keys
        self.d_pi = pol.pi_features_extractor.features_dim
        self.d_pi_act = len(self.act_idx)
        sp = pol.observation_space.spaces
        self.d_vf_flat = sum(int(np.prod(sp[k].shape)) for k in self.flat_vf_keys)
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
        self.W = _ActorWeightsC()
        self._bound_slabs: _BufferSlabsC | None = None
        self._bound_meta: tuple | None = None
        self._bound_keepalive: list[Any] = []
        self.refresh_weights()

    def _ensure_cap(self, B: int) -> None:
        if B <= self._cap:
            return
        cap = max(16, B)
        self._cap = cap
        self.x_pi_buf = np.empty((cap, self.d_pi_act), dtype=np.float32)
        self.vf_flat_buf = np.empty((cap, self.d_vf_flat), dtype=np.float32)
        self.out_values = np.empty(cap, dtype=np.float32)
        self.out_latent = np.empty((cap, 128), dtype=np.float32)
        self.out_logits = np.empty((cap, 2304), dtype=np.float32)
        self.out_actions = np.empty(cap, dtype=np.int64)
        self.out_lp = np.empty(cap, dtype=np.float32)

    @th.no_grad()
    def refresh_weights(self) -> None:
        pol = self.pol
        pnet = pol.mlp_extractor.policy_net
        vnet = pol.mlp_extractor.value_net
        ln0, lin1, lin2 = pnet[0], pnet[1], pnet[3]
        vln0, vlin1, vlin2 = vnet[0], vnet[1], vnet[3]
        vf_ext = pol.vf_features_extractor

        ln_w_act = ln0.weight[self.act_idx].contiguous()
        ln_b_act = ln0.bias[self.act_idx].contiguous()
        lin_w_act_T = lin1.weight[:, self.act_idx].t().contiguous()
        lin_w_zero = lin1.weight[:, self.zero_idx]
        wz_gamma = (lin_w_zero @ ln0.weight[self.zero_idx]).contiguous()
        lin_b_eff = (lin1.bias + lin_w_zero @ ln0.bias[self.zero_idx]).contiguous()

        w1, b1 = pol.slot_head[0].weight, pol.slot_head[0].bias
        s_w_sum = w1[:, 0:15].contiguous()
        s_w_pm_menu_T = th.cat([w1[:, 15:30].t(), w1[:, 67:72].t()], dim=0).contiguous()
        s_w_smk = (w1[:, 30:47] - w1[:, 47:64]).contiguous()
        s_w_kept = w1[:, 47:64].contiguous()
        s_w_lay = w1[:, 64:67].contiguous()
        s_w_lat = w1[:, 72:].contiguous()
        s_lay_proj = F.linear(self.lay_static, s_w_lay, b1).contiguous()
        s_lay_bias = s_lay_proj[35, self._lay_bias_slots].contiguous()
        s_w2 = pol.slot_head[2].weight.reshape(-1).contiguous()

        pi_lin2_w_T = lin2.weight.t().contiguous()
        pi_lin2_b = lin2.bias.contiguous()
        vf_key_emb = vf_ext.vf_key_emb.weight.contiguous()
        vf_ln_w = vln0.weight.contiguous()
        vf_ln_b = vln0.bias.contiguous()
        vf_lin1_w_T = vlin1.weight.t().contiguous()
        vf_lin1_b = vlin1.bias.contiguous()
        vf_lin2_w_T = vlin2.weight.t().contiguous()
        vf_lin2_b = vlin2.bias.contiguous()
        val_w = pol.value_net.weight.reshape(-1).contiguous()
        act_w_T = pol.action_net.weight.t().contiguous()
        act_b = pol.action_net.bias.contiguous()
        menu_w = pol.menu_weights.contiguous()

        vf_shop_row_w = vf_ext.vf_shop_row.weight.contiguous()
        vf_shop_row_b = vf_ext.vf_shop_row.bias.contiguous()
        pi_key_emb = pol.key_emb.weight.contiguous()
        shop_offer_w = pol.shop_offer.weight.contiguous()
        shop_offer_b = pol.shop_offer.bias.contiguous()
        shop_ctx_w = pol.shop_ctx.weight.contiguous()
        shop_row_w = pol.shop_row.weight.contiguous()
        shop_row_b = pol.shop_row.bias.contiguous()
        shop_mid_w = pol.shop_mid.weight.contiguous()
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

        self._keepalive = [
            ln_w_act, ln_b_act, lin_w_act_T, lin_b_eff, wz_gamma, pi_lin2_w_T, pi_lin2_b,
            vf_key_emb, vf_ln_w, vf_ln_b, vf_lin1_w_T, vf_lin1_b, vf_lin2_w_T, vf_lin2_b, val_w,
            act_w_T, act_b, menu_w, s_w_sum, s_w_pm_menu_T, s_w_smk, s_w_kept, s_w_lat,
            s_lay_proj, s_lay_bias, s_w2, self.card_idx_u8, self.card_cnt_u8, self.slot_bias_idx_u8, self.lay_nslots,
            self.combo_parent_i16, self.combo_added_u8,
            vf_shop_row_w, vf_shop_row_b, pi_key_emb, shop_offer_w, shop_offer_b,
            shop_ctx_w, shop_row_w, shop_row_b, shop_mid_w, shop_mid_b, shop_out_w,
            *move_tensors,
        ]
        W = self.W
        W.d_pi = self.d_pi
        W.d_pi_act = self.d_pi_act
        W.d_vf = int(vln0.normalized_shape[0])
        W.d_vf_flat = self.d_vf_flat
        W.n_actions = 2304
        W.n_keys = self.n_keys
        W.pi_ln_eps = float(ln0.eps)
        W.vf_ln_eps = float(vln0.eps)
        W.pi_ln_w_act = ln_w_act.data_ptr()
        W.pi_ln_b_act = ln_b_act.data_ptr()
        W.pi_lin1_w_act_T = lin_w_act_T.data_ptr()
        W.pi_lin1_b_eff = lin_b_eff.data_ptr()
        W.pi_wz_gamma = wz_gamma.data_ptr()
        W.pi_lin2_w_T = pi_lin2_w_T.data_ptr()
        W.pi_lin2_b = pi_lin2_b.data_ptr()
        W.vf_key_emb = vf_key_emb.data_ptr()
        W.vf_ln_w = vf_ln_w.data_ptr()
        W.vf_ln_b = vf_ln_b.data_ptr()
        W.vf_lin1_w_T = vf_lin1_w_T.data_ptr()
        W.vf_lin1_b = vf_lin1_b.data_ptr()
        W.vf_lin2_w_T = vf_lin2_w_T.data_ptr()
        W.vf_lin2_b = vf_lin2_b.data_ptr()
        W.val_w = val_w.data_ptr()
        W.val_b = float(pol.value_net.bias.item())
        W.act_w_T = act_w_T.data_ptr()
        W.act_b = act_b.data_ptr()
        W.menu_w = menu_w.data_ptr()
        W.s_w_sum = s_w_sum.data_ptr()
        W.s_w_pm_menu_T = s_w_pm_menu_T.data_ptr()
        W.s_w_smk = s_w_smk.data_ptr()
        W.s_w_kept = s_w_kept.data_ptr()
        W.s_w_lat = s_w_lat.data_ptr()
        W.s_lay_proj = s_lay_proj.data_ptr()
        W.s_lay_bias = s_lay_bias.data_ptr()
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
        W.vf_shop_row_b = vf_shop_row_b.data_ptr()
        W.pi_key_emb = pi_key_emb.data_ptr()
        W.shop_offer_w = shop_offer_w.data_ptr()
        W.shop_offer_b = shop_offer_b.data_ptr()
        W.shop_ctx_w = shop_ctx_w.data_ptr()
        W.shop_row_w = shop_row_w.data_ptr()
        W.shop_row_b = shop_row_b.data_ptr()
        W.shop_mid_w = shop_mid_w.data_ptr()
        W.shop_mid_b = shop_mid_b.data_ptr()
        W.shop_out_w = shop_out_w.data_ptr()
        W.shop_out_b = float(pol.shop_out.bias.item())
        W.has_move_head = 1 if has_mv else 0
        if has_mv:
            W.move_row_w = move_row_w.data_ptr()
            W.move_row_b = move_row_b.data_ptr()
            W.move_ctx_w = move_ctx_w.data_ptr()
            W.move_mid_w = move_mid_w.data_ptr()
            W.move_mid_b = move_mid_b.data_ptr()
            W.move_out_w = move_out_w.data_ptr()
            W.move_out_b = float(pol.move_out.bias.item())
        else:
            W.move_row_w = W.move_row_b = W.move_ctx_w = W.move_mid_w = W.move_mid_b = W.move_out_w = 0
            W.move_out_b = 0.0

    @th.no_grad()
    def predict_values(self, obs_np: dict[str, np.ndarray]) -> th.Tensor:
        pol = self.pol
        obs = {k: th.from_numpy(np.ascontiguousarray(v)) for k, v in obs_np.items()}
        B = obs["global"].shape[0]
        shop = v3_policy.shop_phase(obs)
        any_shop = bool(shop.any().item())
        vf_ext = pol.vf_features_extractor
        vf_flat = th.cat([obs[k].reshape(B, -1) for k in self.flat_vf_keys], dim=1)
        if any_shop:
            b_sh, _, rows_sh = v3_policy.shop_rows(obs)
            h_sh = F.silu(vf_ext.vf_shop_row(v3_policy.key_inputs(rows_sh, vf_ext.vf_key_emb)))
            zero = h_sh.new_zeros(B, v3_policy.VF_ROW)
            sh_tot = zero.index_add(0, b_sh, h_sh)
            sh_top = zero.scatter_reduce(0, b_sh.unsqueeze(1).expand_as(h_sh), h_sh, "amax", include_self=False)
        else:
            sh_tot = vf_flat.new_zeros(B, v3_policy.VF_ROW)
            sh_top = sh_tot
        jk = th.round(obs["joker"][..., 0] * self.n_keys).long().clamp(0, self.n_keys)
        held = (self.arange8 < th.round(obs["entity_counts"][:, 1]).unsqueeze(1)).unsqueeze(-1)
        vf_feat = th.cat([vf_flat, sh_tot, sh_top, (vf_ext.vf_key_emb(jk) * held).sum(1)], dim=1)
        return pol.value_net(pol.mlp_extractor.forward_critic(vf_feat))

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
        g_arr = self._ensure_f32_c(obs_np["global"])
        if g_arr.ndim != 2 or g_arr.shape[1] != 235:
            raise ValueError(f"AMXRolloutActor expected obs['global'] shape (B, 235), got {g_arr.shape}")
        B = g_arr.shape[0]
        if B == 0:
            return np.empty(0, dtype=np.int64), np.empty(0, dtype=np.float32), np.empty(0, dtype=np.float32)
        self._ensure_cap(B)

        jk_arr = self._ensure_f32_c(obs_np["joker"])
        ec_arr = self._ensure_f32_c(obs_np["entity_counts"])
        hc_arr = self._ensure_f32_c(obs_np["hand_card"])
        v3_arr = self._ensure_f32_c(obs_np["v3"])
        m_arrs = [self._ensure_f32_c(obs_np[k]) for k in self.menu_keys]
        mk_u8 = masks_np.view(np.uint8) if (masks_np.dtype == np.bool_ and masks_np.flags.c_contiguous) else (
            masks_np if (masks_np.dtype == np.uint8 and masks_np.flags.c_contiguous) else np.ascontiguousarray(masks_np, dtype=np.uint8)
        )
        if jk_arr.shape != (B, 8, 15):
            raise ValueError(f"AMXRolloutActor expected obs['joker'] shape {(B, 8, 15)}, got {jk_arr.shape}")
        if ec_arr.shape != (B, 5):
            raise ValueError(f"AMXRolloutActor expected obs['entity_counts'] shape {(B, 5)}, got {ec_arr.shape}")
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

        x_pi = self.x_pi_buf[:B]
        for k, s, e, is_m in self.pi_slices:
            arr = obs_np[k]
            x_pi[:, s:e] = arr[:, : slot_head.N_SLOTS] if is_m else arr.reshape(B, -1)
        vf_flat = self.vf_flat_buf[:B]
        for k, s, e in self.vf_slices:
            vf_flat[:, s:e] = obs_np[k].reshape(B, -1)

        sb_arr = self._ensure_f32_c(obs_np["shop_base"])
        sc_arr = self._ensure_f32_c(obs_np["shop_cards"])
        sr_arr = self._ensure_f32_c(obs_np["shop_refs"])
        si_arr = self._ensure_f32_c(obs_np["shop_item"])
        co_arr = self._ensure_f32_c(obs_np["consumable"])
        if sb_arr.shape != (B, 64, 63) or sc_arr.shape != (B, 32, 15) or sr_arr.shape != (B, 2304, 4):
            raise ValueError("AMXRolloutActor invalid shop_base/shop_cards/shop_refs shape")
        if si_arr.shape != (B, *self.shop_item_shape) or co_arr.shape != (B, *self.consumable_shape):
            raise ValueError("AMXRolloutActor invalid shop_item/consumable shape")

        pe_ptr = mj_ptr = mr_ptr = 0
        if self.W.has_move_head:
            pe_arr = self._ensure_f32_c(obs_np["pending"])
            mj_arr = self._ensure_f32_c(obs_np["move_jokers"])
            mr_arr = self._ensure_f32_c(obs_np["move_refs"])
            if pe_arr.shape != (B, 16) or mj_arr.shape != (B, 16, 15) or mr_arr.shape != (B, 32, 5):
                raise ValueError("AMXRolloutActor invalid pending/move_jokers/move_refs shape")
            pe_ptr = pe_arr.ctypes.data
            mj_ptr = mj_arr.ctypes.data
            mr_ptr = mr_arr.ctypes.data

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
            pe_ptr, mj_ptr, mr_ptr,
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
        if not (
            isinstance(mk, np.ndarray) and mk.dtype == np.bool_ and mk.flags.c_contiguous
            and len(buf._menu_prefix) == len(self.menu_keys)
            and "shop_refs" in buf._uint8_keys
        ):
            self._bound_slabs = None
            self._bound_meta = None
            return False
        T = int(buf.buffer_size)
        B = int(buf.n_envs)
        self._ensure_cap(B)
        # Validate every array's contiguity, dtype, and shape once
        sr = obs["shop_refs"]
        if not (isinstance(sr, np.ndarray) and sr.dtype == np.uint8 and sr.flags.c_contiguous and sr.shape == (T, B, 2304, 4)):
            self._bound_slabs = None
            self._bound_meta = None
            return False
        m_stride = int(obs[self.menu_keys[0]].shape[2])
        if m_stride < slot_head.N_SLOTS:
            self._bound_slabs = None
            self._bound_meta = None
            return False
        has_mv = bool(self.W.has_move_head)
        mv_arrays = [obs["pending"], obs["move_jokers"], obs["move_refs"]] if has_mv else []
        # Fast cache hit if exact buffer arrays unchanged
        key_arrays = [obs[k] for k in self.pi_keys] + [obs[k] for k in self.flat_vf_keys] + [
            obs["joker"], obs["entity_counts"], obs["hand_card"], obs["global"], obs["v3"],
            obs["shop_base"], obs["shop_cards"], sr, obs["shop_item"], obs["consumable"], *mv_arrays, mk,
        ]
        sig = (T, B, m_stride, tuple((a.ctypes.data, a.shape, a.dtype) for a in key_arrays))
        if self._bound_meta == sig and self._bound_slabs is not None:
            return True

        check_keys = set(self.pi_keys) | set(self.flat_vf_keys) | {
            "joker", "entity_counts", "hand_card", "global", "v3",
            "shop_base", "shop_cards", "shop_item", "consumable",
        }
        if has_mv:
            check_keys |= {"pending", "move_jokers", "move_refs"}
        for k in check_keys:
            a = obs[k]
            if not (isinstance(a, np.ndarray) and a.dtype == np.float32 and a.flags.c_contiguous and a.shape[:2] == (T, B)):
                self._bound_slabs = None
                self._bound_meta = None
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
        for i, (k, s, e) in enumerate(self.vf_slices):
            a = obs[k]
            vf_ptrs[i] = a.ctypes.data
            vf_steps[i] = int(a.strides[0])
            vf_strides[i] = int(a.strides[1] // 4)
            vf_offs[i] = int(s)
            vf_ws[i] = int(e - s)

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

        self._bound_slabs = S
        self._bound_meta = sig
        self._bound_keepalive = [
            pi_ptrs, pi_steps, pi_strides, pi_offs, pi_ws,
            vf_ptrs, vf_steps, vf_strides, vf_offs, vf_ws,
            *key_arrays,
        ]
        return True

    def forward_rollout_buf_row(
        self, B: int, pos: int, u_rand_ptr: int,
        out_values_ptr: int, out_actions_ptr: int, out_lp_ptr: int,
    ) -> None:
        """Single-call forward reading directly from bound `V3RolloutBuffer` row `pos` and writing
        `(values, actions, log_probs)` directly into caller-provided row buffers."""
        rc = self.lib.rollout_forward_amx_from_slabs(
            ctypes.byref(self.W), ctypes.byref(self._bound_slabs),
            B, pos,
            self.x_pi_buf.ctypes.data, self.vf_flat_buf.ctypes.data, u_rand_ptr,
            self.use_gcd,
            out_values_ptr, self.out_latent.ctypes.data, self.out_logits.ctypes.data,
            out_actions_ptr, out_lp_ptr,
        )
        _check_status(rc, "forward_rollout_buf_row")

    def forward_rollout_buf_range(
        self, env_start: int, env_count: int, pos: int, u_rand_ptr: int,
        out_values_ptr: int, out_actions_ptr: int, out_lp_ptr: int,
    ) -> None:
        """Forward pass over envs `[env_start, env_start + env_count)` from bound `V3RolloutBuffer` row `pos`,
        writing contiguous `(env_count,)` outputs into caller-provided row pointers (used by half-batch ping-pong)."""
        rc = self.lib.rollout_forward_amx_from_slabs_range(
            ctypes.byref(self.W), ctypes.byref(self._bound_slabs),
            env_start, env_count, pos,
            self.x_pi_buf.ctypes.data, self.vf_flat_buf.ctypes.data, u_rand_ptr,
            self.use_gcd,
            out_values_ptr, self.out_latent.ctypes.data, self.out_logits.ctypes.data,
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
