"""Native Apple Silicon Metal 4 exact-float32 PPO trainer for V3Policy (`mps-train-turbo-2`).

Compiles `scripts/v3_metal_train.mm` on demand via Apple clang++ (`-O3 -ObjC++ -fobjc-arc -framework Foundation
-framework Metal -framework MetalPerformanceShaders`) into a content-hashed cache dylib under
`~/.cache/balatro_rl/` (atomic `os.replace`, safe under concurrent multi-copy launches, zero edits to any venv).

All 34 V3Policy parameters, gradients, and Adam moments live in a flat 16-byte-aligned `MTLResourceStorageModeShared`
buffer with exact per-parameter Adam step counters and gradient-presence parity against canonical CPU PyTorch Adam.

Training copies share a per-user lock only during native minibatch execution. Set BALATRO_GPU_FLOCK=0 to disable
it, or set BALATRO_GPU_LOCK_PATH to the same private file for every copy that shares the GPU.
"""
from __future__ import annotations

import ctypes
import functools
import hashlib
import math
import os
import platform
import shutil
import stat
import subprocess
import tempfile
from pathlib import Path
from typing import Any

import numpy as np
import torch as th
import torch.nn as nn

import shop_view
import slot_head
import v3_copier
import v3_policy

_MM_PATH = Path(__file__).resolve().with_name("v3_metal_train.mm")

# Parameter slice indices matching `enum ParamSlice` in v3_metal_train.mm
P_MENU_W = 0
P_VF_KEY_EMB = 1
P_VF_SHOP_ROW_W = 2
P_VF_SHOP_ROW_B = 3
P_PI_LN0_W = 4
P_PI_LN0_B = 5
P_PI_LIN1_W_ACT = 6
P_PI_LIN1_W_ZERO = 7
P_PI_LIN1_B = 8
P_PI_LIN2_W = 9
P_PI_LIN2_B = 10
P_VF_LN0_W = 11
P_VF_LN0_B = 12
P_VF_LIN1_W = 13
P_VF_LIN1_B = 14
P_VF_LIN2_W = 15
P_VF_LIN2_B = 16
P_ACT_W = 17
P_ACT_B = 18
P_VAL_W = 19
P_VAL_B = 20
P_SLOT_W1 = 21
P_SLOT_B1 = 22
P_SLOT_W2 = 23
P_SLOT_B2 = 24
P_KEY_EMB = 25
P_SHOP_ROW_W = 26
P_SHOP_ROW_B = 27
P_SHOP_CTX_W = 28
P_SHOP_MID_W = 29
P_SHOP_MID_B = 30
P_SHOP_OUT_W = 31
P_SHOP_OUT_B = 32
P_SHOP_OFFER_W = 33
P_SHOP_OFFER_B = 34
P_MOVE_ROW_W = 35
P_MOVE_ROW_B = 36
P_MOVE_CTX_W = 37
P_MOVE_MID_W = 38
P_MOVE_MID_B = 39
P_MOVE_OUT_W = 40
P_MOVE_OUT_B = 41
P_HMOVE_ROW_W = 42
P_HMOVE_ROW_B = 43
P_HMOVE_CTX_W = 44
P_HMOVE_MID_W = 45
P_HMOVE_MID_B = 46
P_HMOVE_OUT_W = 47
P_HMOVE_OUT_B = 48
P_MOVE_PHASE_B = 49
P_HMOVE_PHASE_B = 50
P_PI_KEY_EMB = 51
P_VF_COPY_W = 52
P_COPY_SHOP_W = 53
P_COPY_MOVE_W = 54
P_NUM_SLICES = 55

# Canonical parameter names corresponding to each slice (P_PI_LIN1_W_ACT & P_PI_LIN1_W_ZERO share policy_net.1.weight)
_SLICE_PARAM_NAMES: tuple[str, ...] = (
    "menu_weights",
    "vf_features_extractor.vf_key_emb.weight",
    "vf_features_extractor.vf_shop_row.weight",
    "vf_features_extractor.vf_shop_row.bias",
    "mlp_extractor.policy_net.0.weight",
    "mlp_extractor.policy_net.0.bias",
    "mlp_extractor.policy_net.1.weight",
    "mlp_extractor.policy_net.1.weight",
    "mlp_extractor.policy_net.1.bias",
    "mlp_extractor.policy_net.3.weight",
    "mlp_extractor.policy_net.3.bias",
    "mlp_extractor.value_net.0.weight",
    "mlp_extractor.value_net.0.bias",
    "mlp_extractor.value_net.1.weight",
    "mlp_extractor.value_net.1.bias",
    "mlp_extractor.value_net.3.weight",
    "mlp_extractor.value_net.3.bias",
    "action_net.weight",
    "action_net.bias",
    "value_net.weight",
    "value_net.bias",
    "slot_head.0.weight",
    "slot_head.0.bias",
    "slot_head.2.weight",
    "slot_head.2.bias",
    "key_emb.weight",
    "shop_row.weight",
    "shop_row.bias",
    "shop_ctx.weight",
    "shop_mid.weight",
    "shop_mid.bias",
    "shop_out.weight",
    "shop_out.bias",
    "shop_offer.weight",
    "shop_offer.bias",
    "move_row.weight",
    "move_row.bias",
    "move_ctx.weight",
    "move_mid.weight",
    "move_mid.bias",
    "move_out.weight",
    "move_out.bias",
    "hmove_row.weight",
    "hmove_row.bias",
    "hmove_ctx.weight",
    "hmove_mid.weight",
    "hmove_mid.bias",
    "hmove_out.weight",
    "hmove_out.bias",
    "move_phase_bias",
    "hmove_phase_bias",
    "features_extractor.pi_key_emb.weight",
    *v3_copier.PARAMS,
)


class _RolloutObsPtrsC(ctypes.Structure):
    _fields_ = [
        ("vf_keys", ctypes.c_void_p * 9),
        ("vf_widths", ctypes.c_int * 9),
        ("menu_keys", ctypes.c_void_p * 5),
        ("menu_strides", ctypes.c_int * 5),
        ("shop_base", ctypes.c_void_p),
        ("shop_cards", ctypes.c_void_p),
        ("shop_refs", ctypes.c_void_p),
        ("shop_refs_is_u8", ctypes.c_int),
        ("masks_u8", ctypes.c_void_p),
        ("actions", ctypes.c_void_p),
        ("old_values", ctypes.c_void_p),
        ("old_log_probs", ctypes.c_void_p),
        ("advantages", ctypes.c_void_p),
        ("returns_", ctypes.c_void_p),
        ("bs_steps", ctypes.c_int),
        ("n_envs", ctypes.c_int),
        ("shop_key_col", ctypes.c_int),
        ("shop_ncards_col", ctypes.c_int),
        ("shop_base_n", ctypes.c_int),
        ("shop_base_w", ctypes.c_int),
        ("shop_cards_n", ctypes.c_int),
        ("shop_cards_w", ctypes.c_int),
        ("has_v3", ctypes.c_int),
        ("v3_hand_col", ctypes.c_int),
        ("pending", ctypes.c_void_p),
        ("move_jokers", ctypes.c_void_p),
        ("move_refs", ctypes.c_void_p),
        ("has_move_head", ctypes.c_int),
        ("tarot_pending", ctypes.c_void_p),
        ("has_tarot_steps", ctypes.c_int),
        ("hand_pending", ctypes.c_void_p),
        ("hmove_refs", ctypes.c_void_p),
        ("has_hmove_head", ctypes.c_int),
    ]


class _MinibatchResultC(ctypes.Structure):
    _fields_ = [
        ("pg_loss", ctypes.c_float),
        ("ent_loss", ctypes.c_float),
        ("vf_loss", ctypes.c_float),
        ("clip_frac", ctypes.c_float),
        ("approx_kl", ctypes.c_float),
        ("total_loss", ctypes.c_float),
        ("prior_kl", ctypes.c_float),
        ("sell_prior_kl", ctypes.c_float),
        ("sell_prior_elig_frac", ctypes.c_float),
        ("sell_prior_kl_elig", ctypes.c_float),
        ("stopped_early", ctypes.c_int),
    ]


_RESULT_FLOATS = (
    "pg_loss", "ent_loss", "vf_loss", "clip_frac", "approx_kl", "total_loss",
    "prior_kl", "sell_prior_kl", "sell_prior_elig_frac", "sell_prior_kl_elig",
)


def _cache_dir() -> Path:
    base = Path(os.environ.get("XDG_CACHE_HOME") or (Path.home() / ".cache"))
    return base / "balatro_rl"


@functools.lru_cache(maxsize=1)
def _load_metal_train_lib():
    """Compile (once per source hash) and load `v3_metal_train.mm`, or return None if unavailable."""
    if platform.system() != "Darwin" or platform.machine() != "arm64":
        return None
    if not _MM_PATH.is_file():
        return None
    clang = shutil.which("clang++")
    if clang is None:
        return None
    src_bytes = _MM_PATH.read_bytes() + v3_copier.HEADER.read_bytes()
    tag = hashlib.sha256(src_bytes).hexdigest()[:12]
    cdir = _cache_dir()
    cdir.mkdir(parents=True, exist_ok=True)
    so_path = cdir / f"v3_metal_train_{tag}.dylib"
    if not so_path.is_file():
        tmp_path = cdir / f"v3_metal_train_{tag}.{os.getpid()}.tmp.dylib"
        try:
            subprocess.run(
                [
                    clang, "-O3", "-ObjC++", "-fobjc-arc", "-shared", "-fPIC",
                    "-framework", "Foundation",
                    "-framework", "Metal",
                    "-framework", "MetalPerformanceShaders",
                    str(_MM_PATH), "-o", str(tmp_path),
                ],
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
        lib.metal_trainer_create.argtypes = [
            ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
            ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
            ctypes.c_float, ctypes.c_float,
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
            ctypes.c_void_p, ctypes.c_int, ctypes.c_int,
        ]
        lib.metal_trainer_create.restype = ctypes.c_void_p
        lib.metal_trainer_destroy.argtypes = [ctypes.c_void_p]
        lib.metal_trainer_destroy.restype = None
        lib.metal_trainer_set_adam.argtypes = [
            ctypes.c_void_p, ctypes.c_double, ctypes.c_double, ctypes.c_double, ctypes.c_double, ctypes.c_double,
        ]
        lib.metal_trainer_set_adam.restype = None
        lib.metal_trainer_set_lr.argtypes = [ctypes.c_void_p, ctypes.c_double]
        lib.metal_trainer_set_lr.restype = None
        lib.metal_trainer_set_fast_tanh.argtypes = [ctypes.c_void_p, ctypes.c_int]
        lib.metal_trainer_set_fast_tanh.restype = None
        lib.metal_trainer_set_slot_act.argtypes = [ctypes.c_void_p, ctypes.c_int]
        lib.metal_trainer_set_slot_act.restype = None
        lib.metal_trainer_set_slot_center.argtypes = [ctypes.c_void_p, ctypes.c_int]
        lib.metal_trainer_set_slot_center.restype = None
        lib.metal_trainer_set_fast_silu.argtypes = [ctypes.c_void_p, ctypes.c_int]
        lib.metal_trainer_set_fast_silu.restype = None
        lib.metal_trainer_set_hmove_anchor.argtypes = [ctypes.c_void_p, ctypes.c_int]
        lib.metal_trainer_set_hmove_anchor.restype = None
        lib.metal_trainer_set_jmove_anchor.argtypes = [ctypes.c_void_p, ctypes.c_int]
        lib.metal_trainer_set_jmove_anchor.restype = None
        lib.metal_trainer_set_na_mode.argtypes = [ctypes.c_void_p, ctypes.c_int]
        lib.metal_trainer_set_na_mode.restype = None
        lib.metal_trainer_get_na_active.argtypes = [ctypes.c_void_p]
        lib.metal_trainer_get_na_active.restype = ctypes.c_int
        lib.metal_trainer_get_layout.argtypes = [
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
            ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(ctypes.c_void_p),
            ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(ctypes.c_void_p),
        ]
        lib.metal_trainer_get_layout.restype = None
        lib.metal_trainer_set_steps.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        lib.metal_trainer_set_steps.restype = None
        lib.metal_trainer_get_steps.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
        lib.metal_trainer_get_steps.restype = None
        lib.metal_trainer_is_poisoned.argtypes = [ctypes.c_void_p]
        lib.metal_trainer_is_poisoned.restype = ctypes.c_int
        lib.metal_trainer_nonfinite_grads.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_int)]
        lib.metal_trainer_nonfinite_grads.restype = ctypes.c_int
        lib.metal_trainer_stage_rollout.argtypes = [ctypes.c_void_p, ctypes.POINTER(_RolloutObsPtrsC)]
        lib.metal_trainer_stage_rollout.restype = None
        lib.metal_trainer_prep_minibatches.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_int]
        lib.metal_trainer_prep_minibatches.restype = None
        lib.metal_trainer_run_minibatches.argtypes = [
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_int,
            ctypes.c_float, ctypes.c_int, ctypes.c_float, ctypes.c_float, ctypes.c_float, ctypes.c_float,
            ctypes.c_float, ctypes.c_float, ctypes.c_float, ctypes.c_int,
            ctypes.c_float, ctypes.c_float,
            ctypes.c_float, ctypes.c_int, ctypes.c_int, ctypes.c_float,
            ctypes.POINTER(_MinibatchResultC),
        ]
        lib.metal_trainer_run_minibatches.restype = ctypes.c_int
        lib.metal_trainer_unpermute_rows.argtypes = [
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
            ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        ]
        lib.metal_trainer_unpermute_rows.restype = None
        return lib
    except OSError:
        return None


def metal_train_available(*, check_env: bool = True) -> bool:
    """True when the native Metal 4 trainer dylib is compiled and loadable."""
    if check_env and os.environ.get("BALATRO_METAL_TRAIN", "1") in ("", "0", "false", "False"):
        return False
    return _load_metal_train_lib() is not None


def metal_fast_tanh_enabled() -> bool:
    """True when opt-in clamped fast::tanh in slot_fwd_paired_f2 (+ parallel reductions) is requested (default OFF)."""
    return os.environ.get("BALATRO_METAL_FAST_TANH", "0") not in ("", "0", "false", "False")


def metal_fast_silu_enabled() -> bool:
    """True when the opt-in fast::exp / fast::divide SiLU slot kernels are requested for --slot-act silu (default OFF)."""
    raw = os.environ.get("BALATRO_METAL_FAST_SILU")
    if raw is None or raw == "0":
        return False
    if raw == "1":
        return True
    raise ValueError(f"Unsupported BALATRO_METAL_FAST_SILU={raw!r}; expected '0' or '1'")


def metal_na_enabled() -> bool:
    """True when opt-in Metal 4 Neural Accelerators (FP16-fwd / BF16-bwd, FP32 accum) is requested (default OFF)."""
    raw = os.environ.get("BALATRO_METAL_NA")
    if raw is None or raw == "0":
        return False
    if raw == "1":
        return True
    raise ValueError(f"Unsupported BALATRO_METAL_NA={raw!r}; expected '0' or '1'")


@functools.lru_cache(maxsize=1)
def _paired_combo_tables() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Compact (9, 218, 5) card_idx, (9, 218) card_cnt, and (9,) n_combos for paired Play+Discard SlotHead."""
    card_idx_all, sel_cnt_all, _ = slot_head._fast_layout_tables()
    _, kind_all = slot_head.layout_tables()
    cidx = np.full((9, 218, 5), 8, dtype=np.uint8)
    ccnt = np.zeros((9, 218), dtype=np.uint8)
    h_nc = np.zeros((9,), dtype=np.int32)
    for h in range(9):
        lay_play = h * 4 + 2  # hp=1, hd=0 -> slots 0..nc-1 are the exact combos for hand size h
        nc = int((kind_all[lay_play] > 0).sum().item())
        h_nc[h] = nc
        if nc > 0:
            cidx[h, :nc] = card_idx_all[lay_play, :nc].numpy().astype(np.uint8)
            ccnt[h, :nc] = sel_cnt_all[lay_play, :nc, 0].numpy().astype(np.uint8)
    return np.ascontiguousarray(cidx), np.ascontiguousarray(ccnt), np.ascontiguousarray(h_nc)


def _metal_pi_permutation(policy: v3_policy.V3Policy) -> tuple[th.Tensor, th.Tensor, int]:
    """Column permutation mapping canonical `V3ActorExtractor` flat order -> `[vf_flat(919..943) | menu_stack(436x5) | zero(9340)]`.

    Optional `"pending"` (16 floats) and `"tarot_pending"` (8 floats) are appended in that fixed order after offset 919
    so every existing flat offset (`consumable=0`, `global=33`, `hand_card=268`, `joker=449`, `shop_item=644`, `v3=734`)
    stays identical in the Metal shaders.
    """
    obs_sp = policy.observation_space.spaces
    pi_keys = policy.pi_features_extractor._keys
    menu_keys = tuple(policy.menu_keys)
    menu_set = set(menu_keys)
    flat_vf_keys = list(policy.vf_features_extractor.flat_keys)
    extra = (
        (["pending"] if "pending" in flat_vf_keys else [])
        + (["tarot_pending"] if "tarot_pending" in flat_vf_keys else [])
        + (["hand_pending"] if "hand_pending" in flat_vf_keys else [])
    )
    metal_vf_keys = [k for k in flat_vf_keys if k not in ("pending", "tarot_pending", "hand_pending")] + extra

    # Offset of each key in canonical pi_features_extractor
    key_off: dict[str, int] = {}
    key_sz: dict[str, int] = {}
    off = 0
    for k in pi_keys:
        sz = int(np.prod(obs_sp[k].shape))
        key_off[k] = off
        key_sz[k] = sz
        off += sz

    active: list[int] = []
    # 1. Exact Metal vf_flat order (919 cols, or 935/943/959 with pending/tarot/hand_pending appended)
    for k in metal_vf_keys:
        active.extend(range(key_off[k], key_off[k] + key_sz[k]))
    if getattr(policy, "compact_actor", False):
        # 2. Positional held-joker key_emb (8 x 8 = 64 cols) appended directly after vf_flat; no menu or zero cols
        active.extend(range(off, off + 64))
        zero: list[int] = []
    else:
        # 2. Interleaved menu_stack order: for s in 0..435, for ch in menu_keys (2180 cols)
        for s in range(slot_head.N_SLOTS):
            for mk in menu_keys:
                active.append(key_off[mk] + s)
        # 3. Trailing zero columns (9340 cols)
        zero = []
        for k in pi_keys:
            if k in menu_set and key_sz[k] > slot_head.N_SLOTS:
                zero.extend(range(key_off[k] + slot_head.N_SLOTS, key_off[k] + key_sz[k]))

    perm = th.tensor(active + zero, dtype=th.long)
    if len(perm) != policy.pi_features_extractor.features_dim:
        raise ValueError(f"Permutation length {len(perm)} != {policy.pi_features_extractor.features_dim}")
    inv_perm = th.empty_like(perm)
    inv_perm[perm] = th.arange(len(perm), dtype=th.long)
    return perm, inv_perm, len(active)


def _metal_vf_permutation(policy: v3_policy.V3Policy) -> tuple[np.ndarray, np.ndarray, bool]:
    """Column permutation mapping canonical `V3CriticExtractor` order -> Metal critic order (pending/tarot_pending appended)."""
    obs_sp = policy.observation_space.spaces
    flat_vf_keys = list(policy.vf_features_extractor.flat_keys)
    d_vf = policy.vf_features_extractor.features_dim
    extra = (
        (["pending"] if "pending" in flat_vf_keys else [])
        + (["tarot_pending"] if "tarot_pending" in flat_vf_keys else [])
        + (["hand_pending"] if "hand_pending" in flat_vf_keys else [])
    )
    if not extra:
        ident = np.arange(d_vf, dtype=np.int64)
        return ident, ident, True
    metal_vf_keys = [k for k in flat_vf_keys if k not in ("pending", "tarot_pending", "hand_pending")] + extra
    key_off: dict[str, int] = {}
    key_sz: dict[str, int] = {}
    off = 0
    for k in flat_vf_keys:
        sz = int(np.prod(obs_sp[k].shape))
        key_off[k] = off
        key_sz[k] = sz
        off += sz
    perm_list: list[int] = []
    for k in metal_vf_keys:
        perm_list.extend(range(key_off[k], key_off[k] + key_sz[k]))
    # Tail (136 pooled floats) stays at off..d_vf
    perm_list.extend(range(off, d_vf))
    perm = np.array(perm_list, dtype=np.int64)
    inv_perm = np.empty_like(perm)
    inv_perm[perm] = np.arange(d_vf, dtype=np.int64)
    return perm, inv_perm, False


def can_use_metal_train(policy: Any, buf: Any = None, *, check_env: bool = True) -> bool:
    """True when `policy` (and optionally `buf`) match canonical V3Policy supported by `v3_metal_train.mm`."""
    if not metal_train_available(check_env=check_env):
        return False
    if type(policy) is not v3_policy.V3Policy:
        return False
    if not getattr(policy, "reference", False):
        return False
    if getattr(policy, "sell_rule", None) is not None:
        return False
    if int(policy.action_space.n) != 2304:
        return False
    if not getattr(policy.pi_features_extractor, "_flat_only", False):
        return False
    if not all(p.requires_grad and p.dtype == th.float32 for p in policy.parameters()):
        return False
    if buf is not None:
        if not hasattr(buf, "_menu_prefix") or len(buf._menu_prefix) != len(policy.menu_keys):
            return False

    # Optimizer check: canonical PyTorch Adam with 1 param group, no amsgrad/maximize
    opt = getattr(policy, "optimizer", None)
    if not isinstance(opt, th.optim.Adam) or len(opt.param_groups) != 1:
        return False
    pg0 = opt.param_groups[0]
    if pg0.get("amsgrad", False) or pg0.get("maximize", False):
        return False

    # Architecture checks matching canonical V3Policy (128/64 default or 256/128 widened)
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
    if not (
        isinstance(policy.slot_head[0], nn.Linear) and policy.slot_head[0].in_features == 72 + tw and policy.slot_head[0].out_features == hw
        and slot_head.is_supported_slot_act(policy.slot_head[1])
        and isinstance(policy.slot_head[2], nn.Linear) and policy.slot_head[2].in_features == hw and policy.slot_head[2].out_features == 1
    ):
        return False
    if len(policy.menu_keys) != 5:
        return False

    sp = policy.observation_space.spaces
    joker_moves = bool(getattr(policy, "joker_moves", False))
    tarot_steps = bool(getattr(policy, "tarot_steps", False))
    hand_moves = bool(getattr(policy, "hand_moves", False))
    base_vf_keys = ["consumable", "entity_counts", "global", "hand_card", "hand_summary", "joker", "pack_card", "shop_item", "v3"]
    expected_vf_keys = sorted(
        base_vf_keys
        + (["pending"] if joker_moves else [])
        + (["tarot_pending"] if tarot_steps else [])
        + (["hand_pending"] if hand_moves else [])
    )
    vf_ext = policy.vf_features_extractor
    if list(vf_ext.flat_keys) != expected_vf_keys:
        return False
    if (
        tuple(sp["consumable"].shape) != (4, 7)
        or tuple(sp["entity_counts"].shape) != (5,)
        or tuple(sp["global"].shape) != (235,)
        or tuple(sp["hand_card"].shape) != (8, 15)
        or tuple(sp["hand_summary"].shape) != (61,)
        or tuple(sp["joker"].shape) != (8, 15)
        or tuple(sp["pack_card"].shape) != (5, 15)
        or tuple(sp["shop_item"].shape) != (10, 9)
        or tuple(sp["v3"].shape) != (185,)
        or tuple(sp["shop_base"].shape) != (64, 63)
        or tuple(sp["shop_cards"].shape) != (32, 15)
        or tuple(sp["shop_refs"].shape) != (2304, 4)
    ):
        return False
    if joker_moves:
        if (
            "pending" not in sp or tuple(sp["pending"].shape) != (16,)
            or "move_jokers" not in sp or tuple(sp["move_jokers"].shape) != (16, 15)
            or "move_refs" not in sp or tuple(sp["move_refs"].shape) != (32, 5)
            or not (isinstance(policy.move_row, nn.Linear) and policy.move_row.in_features == 83 and policy.move_row.out_features == hw)
            or not (isinstance(policy.move_ctx, nn.Linear) and policy.move_ctx.in_features == tw and policy.move_ctx.out_features == hw and policy.move_ctx.bias is None)
            or not (isinstance(policy.move_mid, nn.Linear) and policy.move_mid.in_features == hw and policy.move_mid.out_features == hw)
            or not (isinstance(policy.move_out, nn.Linear) and policy.move_out.in_features == hw and policy.move_out.out_features == 1)
        ):
            return False
    if tarot_steps:
        if "tarot_pending" not in sp or tuple(sp["tarot_pending"].shape) != (8,):
            return False
    if hand_moves:
        if (
            "hand_pending" not in sp or tuple(sp["hand_pending"].shape) != (16,)
            or "hmove_refs" not in sp or tuple(sp["hmove_refs"].shape) != (32, 5)
            or not (isinstance(policy.hmove_row, nn.Linear) and policy.hmove_row.in_features == 99 and policy.hmove_row.out_features == hw)
            or not (isinstance(policy.hmove_ctx, nn.Linear) and policy.hmove_ctx.in_features == tw and policy.hmove_ctx.out_features == hw and policy.hmove_ctx.bias is None)
            or not (isinstance(policy.hmove_mid, nn.Linear) and policy.hmove_mid.in_features == hw and policy.hmove_mid.out_features == hw)
            or not (isinstance(policy.hmove_out, nn.Linear) and policy.hmove_out.in_features == hw and policy.hmove_out.out_features == 1)
        ):
            return False
    for mk in policy.menu_keys:
        if tuple(sp[mk].shape) != (2304,):
            return False
    if (
        vf_ext.vf_key_emb.embedding_dim != 8 or vf_ext.vf_key_emb.padding_idx != 0
        or vf_ext.vf_key_emb.num_embeddings != policy.n_keys + 1
        or not (isinstance(vf_ext.vf_shop_row, nn.Linear) and vf_ext.vf_shop_row.in_features == 115 and vf_ext.vf_shop_row.out_features == hw)
        or not getattr(policy, "offers", False)
        or policy.key_emb.embedding_dim != 8 or policy.key_emb.padding_idx != 0
        or policy.key_emb.num_embeddings != policy.n_keys + 1
        or not (isinstance(policy.shop_offer, nn.Linear) and policy.shop_offer.in_features == 16 and policy.shop_offer.out_features == 16)
        or not (isinstance(policy.shop_ctx, nn.Linear) and policy.shop_ctx.in_features == tw + 423 and policy.shop_ctx.out_features == hw and policy.shop_ctx.bias is None)
        or not (isinstance(policy.shop_row, nn.Linear) and policy.shop_row.in_features == 115 and policy.shop_row.out_features == hw)
        or not (isinstance(policy.shop_mid, nn.Linear) and policy.shop_mid.in_features == hw and policy.shop_mid.out_features == hw)
        or not (isinstance(policy.shop_out, nn.Linear) and policy.shop_out.in_features == hw and policy.shop_out.out_features == 1)
    ):
        return False
    compact = bool(getattr(policy, "compact_actor", False))
    if compact:
        pi_emb = getattr(policy.pi_features_extractor, "pi_key_emb", None)
        if not (
            isinstance(pi_emb, nn.Embedding)
            and pi_emb.embedding_dim == 8
            and pi_emb.padding_idx == 0
            and pi_emb.num_embeddings == policy.n_keys + 1
        ):
            return False
    if getattr(policy, "copier_facts", False):
        for m in (policy.vf_features_extractor.vf_copy, policy.copy_shop, policy.copy_move):
            if not (isinstance(m, nn.Linear) and m.in_features == v3_copier.IN and m.out_features == hw and m.bias is None):
                return False
    expected_d_vf = (919 + (16 if joker_moves else 0) + (8 if tarot_steps else 0) + (16 if hand_moves else 0)) + 2 * hw + (64 if compact else 8)
    if vnet[0].normalized_shape != (expected_d_vf,):
        return False
    return True


def _run_minibatches(run, *args) -> int:
    """Queue the Metal work across copies. Staging and CPU weight sync stay concurrent."""
    if os.environ.get("BALATRO_GPU_FLOCK", "1") in ("", "0", "false", "False"):
        return run(*args)

    import fcntl
    path = os.environ.get("BALATRO_GPU_LOCK_PATH") or (
        Path(tempfile.gettempdir()) / f"balatro-metal-{os.getuid()}.lock"
    )
    fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_nlink != 1:
            raise OSError(f"Expected a private Metal lock file owned by this user at {path}")
        fcntl.flock(fd, fcntl.LOCK_EX)
        return run(*args)
    finally:
        os.close(fd)  # Releases the lock. Unlinking the path could split waiters across two inodes.


class V3MetalTrainer:
    """Direct Objective-C++ / Metal 4 exact-float32 PPO trainer for canonical V3Policy."""

    def __init__(
        self,
        cpu_policy: v3_policy.V3Policy,
        *,
        fast_tanh: bool | None = None,
        metal_na: bool | None = None,
        fast_silu: bool | None = None,
    ) -> None:
        lib = _load_metal_train_lib()
        if lib is None:
            raise RuntimeError("v3_metal_train native library is unavailable on this host")
        self.lib = lib
        self.cpu_policy = cpu_policy
        self.has_move_head = bool(getattr(cpu_policy, "joker_moves", False))
        self.has_tarot_steps = bool(getattr(cpu_policy, "tarot_steps", False))
        self.has_hmove_head = bool(getattr(cpu_policy, "hand_moves", False))
        self.has_jmove_anchor = bool(self.has_move_head and getattr(cpu_policy, "jmove_anchor", False))
        self.has_hmove_anchor = bool(self.has_hmove_head and getattr(cpu_policy, "hmove_anchor", False))
        self.has_move_phase_bias = bool(getattr(cpu_policy, "use_move_phase_bias", False))
        self.has_slot_center = bool(getattr(cpu_policy, "slot_center", False))
        self.has_compact_actor = bool(getattr(cpu_policy, "compact_actor", False))
        forced_fast = getattr(cpu_policy, "_balatro_force_metal_fast_tanh", None)
        if forced_fast is not None:
            self.fast_tanh = bool(forced_fast)
        elif fast_tanh is not None:
            self.fast_tanh = bool(fast_tanh)
        else:
            self.fast_tanh = metal_fast_tanh_enabled()
        forced_na = getattr(cpu_policy, "_balatro_force_metal_na", None)
        if forced_na is not None:
            self.metal_na = bool(forced_na)
        elif metal_na is not None:
            self.metal_na = bool(metal_na)
        else:
            self.metal_na = metal_na_enabled()
        self.perm_cpu, self.inv_perm_cpu, self.d_pi_act = _metal_pi_permutation(cpu_policy)
        self._vf_perm_np, self._vf_inv_perm_np, self._vf_is_ident = _metal_vf_permutation(cpu_policy)
        self.d_pi = cpu_policy.pi_features_extractor.features_dim
        self.trunk_w = int(cpu_policy.mlp_extractor.policy_net[1].out_features)
        self.head_w = int(getattr(cpu_policy, "head_width", 64))
        self.d_vf_flat = (
            919
            + (16 if self.has_move_head else 0)
            + (8 if self.has_tarot_steps else 0)
            + (16 if self.has_hmove_head else 0)
        )
        self.d_vf = self.d_vf_flat + 2 * self.head_w + (64 if self.has_compact_actor else 8)
        self.n_keys = cpu_policy.n_keys
        self.vf_keys = tuple(
            k for k in cpu_policy.vf_features_extractor.flat_keys
            if k not in ("pending", "tarot_pending", "hand_pending")
        )
        self.menu_keys = tuple(cpu_policy.menu_keys)
        sp = cpu_policy.observation_space.spaces
        self.vf_widths = tuple(int(np.prod(sp[k].shape)) for k in self.vf_keys)
        self._named_params = dict(cpu_policy.named_parameters())

        cidx, ccnt, h_nc = _paired_combo_tables()
        compat, blueprint, brainstorm = v3_copier.table()
        pi_eps = float(cpu_policy.mlp_extractor.policy_net[0].eps)
        vf_eps = float(cpu_policy.mlp_extractor.value_net[0].eps)
        self._handle = lib.metal_trainer_create(
            self.d_pi, self.d_pi_act, self.d_vf_flat, self.d_vf, self.n_keys,
            268, 1 if self.has_move_head else 0, 1 if self.has_tarot_steps else 0, 1 if self.has_hmove_head else 0,
            1 if self.has_move_phase_bias else 0, 1 if self.has_compact_actor else 0,
            self.trunk_w, self.head_w, pi_eps, vf_eps,
            cidx.ctypes.data, ccnt.ctypes.data, h_nc.ctypes.data,
            compat.ctypes.data if getattr(cpu_policy, "copier_facts", False) else None, blueprint, brainstorm,
        )
        if not self._handle:
            raise RuntimeError("Failed to initialize MetalTrainerEngine")
        lib.metal_trainer_set_fast_tanh(self._handle, 1 if self.fast_tanh else 0)
        self.slot_act_id = slot_head.slot_act_id(cpu_policy)
        lib.metal_trainer_set_slot_act(self._handle, self.slot_act_id)
        lib.metal_trainer_set_slot_center(self._handle, 1 if self.has_slot_center else 0)
        forced_silu = getattr(cpu_policy, "_balatro_force_metal_fast_silu", None)
        want_silu = forced_silu if forced_silu is not None else (fast_silu if fast_silu is not None else metal_fast_silu_enabled())
        self.fast_silu = bool(want_silu) and self.slot_act_id == slot_head.SLOT_ACT_IDS["silu"]
        lib.metal_trainer_set_fast_silu(self._handle, 1 if self.fast_silu else 0)
        lib.metal_trainer_set_hmove_anchor(self._handle, 1 if self.has_hmove_anchor else 0)
        lib.metal_trainer_set_jmove_anchor(self._handle, 1 if self.has_jmove_anchor else 0)
        if self.metal_na:
            lib.metal_trainer_set_na_mode(self._handle, 1)
            if int(lib.metal_trainer_get_na_active(self._handle)) != 1:
                lib.metal_trainer_destroy(self._handle)
                self._handle = None
                raise RuntimeError(
                    "Requested BALATRO_METAL_NA=1, but Metal 4 Neural Accelerator pipelines failed to initialize on this host"
                )

        # Retrieve zero-copy pointers to unified-memory parameter, grad, and Adam moment buffers
        self._off = np.zeros(P_NUM_SLICES, dtype=np.uint32)
        self._cnt = np.zeros(P_NUM_SLICES, dtype=np.uint32)
        p_ptr = ctypes.c_void_p()
        g_ptr = ctypes.c_void_p()
        m_ptr = ctypes.c_void_p()
        v_ptr = ctypes.c_void_p()
        lib.metal_trainer_get_layout(
            self._handle, self._off.ctypes.data, self._cnt.ctypes.data,
            ctypes.byref(p_ptr), ctypes.byref(g_ptr), ctypes.byref(m_ptr), ctypes.byref(v_ptr),
        )
        total_floats = int(self._off[-1] + self._cnt[-1])
        self._param_buf = np.ctypeslib.as_array((ctypes.c_float * total_floats).from_address(p_ptr.value))
        self._grad_buf = np.ctypeslib.as_array((ctypes.c_float * total_floats).from_address(g_ptr.value))
        self._exp_a_buf = np.ctypeslib.as_array((ctypes.c_float * total_floats).from_address(m_ptr.value))
        self._exp_s_buf = np.ctypeslib.as_array((ctypes.c_float * total_floats).from_address(v_ptr.value))

        # Precompute numpy index arrays for fast un/permutation on CPU
        self._perm_np = self.perm_cpu.numpy()
        self._perm_i32 = np.ascontiguousarray(self._perm_np, dtype=np.int32)
        self._inv_perm_np = self.inv_perm_cpu.numpy()
        self._poisoned = False

        self.sync_from_cpu()

    def _check_healthy(self) -> None:
        if self._poisoned or (self._handle and self.lib.metal_trainer_is_poisoned(self._handle)):
            self._poisoned = True
            raise RuntimeError("Native Metal trainer was invalidated after a GPU command buffer failure")

    def _fail_if_non_finite(self, results: Any, mb_offset: int, n_per_epoch: int) -> None:
        """Raise `FloatingPointError` (and poison the trainer) if the last native call produced a non-finite loss
        statistic (approx_kl included: +inf means a ratio overflowed) or a non-finite global grad norm.

        The GPU skipped the Adam step of every minibatch with a non-finite grad norm, so no NaN reaches the Metal
        weights; the other minibatches of the same call did step them. The CPU policy keeps its weights from before
        the call, because nothing is synced after a raise.
        """
        first = ctypes.c_int(-1)
        n_bad_grad = int(self.lib.metal_trainer_nonfinite_grads(self._handle, ctypes.byref(first)))
        for i, r in enumerate(results):
            vals = {f: float(getattr(r, f)) for f in _RESULT_FLOATS}
            bad = [f for f, v in vals.items() if not math.isfinite(v)]
            if bad:
                mb = mb_offset + i
                self._poisoned = True
                raise FloatingPointError(
                    f"V3MetalTrainer: non-finite {', '.join(bad)} at minibatch {mb} (epoch {mb // n_per_epoch}): {vals}; "
                    f"{n_bad_grad} minibatch(es) in this call had a non-finite grad norm and skipped their Adam step"
                )
        if n_bad_grad:
            self._poisoned = True
            raise FloatingPointError(
                f"V3MetalTrainer: non-finite global grad norm at minibatch {mb_offset + first.value} "
                f"(epoch {(mb_offset + first.value) // n_per_epoch}); {n_bad_grad} minibatch(es) skipped their Adam step"
            )

    def __del__(self) -> None:
        h = getattr(self, "_handle", None)
        if h:
            self._handle = None
            try:
                self.lib.metal_trainer_destroy(h)
            except Exception:
                pass

    def _slice_view(self, flat: np.ndarray, sl: int) -> np.ndarray:
        o = int(self._off[sl])
        c = int(self._cnt[sl])
        return flat[o : o + c]

    def _write_param_tensor(self, flat: np.ndarray, sl: int, t: th.Tensor) -> None:
        arr = t.detach().cpu().contiguous().numpy()
        if sl in (P_PI_LN0_W, P_PI_LN0_B):
            self._slice_view(flat, sl)[:] = arr[self._perm_np]
        elif sl == P_PI_LIN1_W_ACT:
            perm_w = arr[:, self._perm_np]
            self._slice_view(flat, P_PI_LIN1_W_ACT)[:] = np.ascontiguousarray(perm_w[:, : self.d_pi_act]).ravel()
            self._slice_view(flat, P_PI_LIN1_W_ZERO)[:] = np.ascontiguousarray(perm_w[:, self.d_pi_act :]).ravel()
        elif sl == P_PI_LIN1_W_ZERO:
            return
        elif not self._vf_is_ident and sl in (P_VF_LN0_W, P_VF_LN0_B):
            self._slice_view(flat, sl)[:] = arr[self._vf_perm_np]
        elif not self._vf_is_ident and sl == P_VF_LIN1_W:
            self._slice_view(flat, sl)[:] = np.ascontiguousarray(arr[:, self._vf_perm_np]).ravel()
        else:
            self._slice_view(flat, sl)[:] = arr.ravel()

    def _read_param_tensor(self, flat: np.ndarray, sl: int, dst: th.Tensor) -> None:
        dst_np = dst.detach().numpy()
        if sl in (P_PI_LN0_W, P_PI_LN0_B):
            dst_np[:] = self._slice_view(flat, sl)[self._inv_perm_np]
        elif sl == P_PI_LIN1_W_ACT:
            w_act = self._slice_view(flat, P_PI_LIN1_W_ACT)
            w_zero = self._slice_view(flat, P_PI_LIN1_W_ZERO)
            self.lib.metal_trainer_unpermute_rows(
                w_act.ctypes.data, w_zero.ctypes.data, dst_np.ctypes.data,
                self._perm_i32.ctypes.data, self.trunk_w, self.d_pi_act, self.d_pi,
            )
        elif sl == P_PI_LIN1_W_ZERO:
            return
        elif not self._vf_is_ident and sl in (P_VF_LN0_W, P_VF_LN0_B):
            dst_np[:] = self._slice_view(flat, sl)[self._vf_inv_perm_np]
        elif not self._vf_is_ident and sl == P_VF_LIN1_W:
            dst_np[:] = self._slice_view(flat, sl).reshape(dst_np.shape)[:, self._vf_inv_perm_np]
        else:
            dst_np[:] = self._slice_view(flat, sl).reshape(dst_np.shape)

    @th.no_grad()
    def sync_from_cpu(self) -> None:
        """Load canonical CPU policy weights and Adam state into unified-memory Metal buffers."""
        pg0 = self.cpu_policy.optimizer.param_groups[0]
        betas = tuple(pg0.get("betas", (0.9, 0.999)))
        self.lib.metal_trainer_set_adam(
            self._handle,
            float(pg0["lr"]),
            float(betas[0]),
            float(betas[1]),
            float(pg0.get("eps", 1e-5)),
            float(pg0.get("weight_decay", 0.0)),
        )
        cpu_state = self.cpu_policy.optimizer.state
        steps = np.zeros(P_NUM_SLICES, dtype=np.uint32)
        self._exp_a_buf.fill(0.0)
        self._exp_s_buf.fill(0.0)
        for sl in range(P_NUM_SLICES):
            if sl == P_PI_LIN1_W_ZERO or int(self._cnt[sl]) == 0:
                continue
            p = self._named_params[_SLICE_PARAM_NAMES[sl]]
            self._write_param_tensor(self._param_buf, sl, p)
            st = cpu_state.get(p)
            if st and "step" in st:
                s_val = int(st["step"].item()) if isinstance(st["step"], th.Tensor) else int(st["step"])
                steps[sl] = s_val
                if sl == P_PI_LIN1_W_ACT:
                    steps[P_PI_LIN1_W_ZERO] = s_val
                if "exp_avg" in st:
                    self._write_param_tensor(self._exp_a_buf, sl, st["exp_avg"])
                if "exp_avg_sq" in st:
                    self._write_param_tensor(self._exp_s_buf, sl, st["exp_avg_sq"])
        self.lib.metal_trainer_set_steps(self._handle, steps.ctypes.data)

    @th.no_grad()
    def sync_weights_to_cpu(self) -> None:
        """Copy updated weights from shared Metal buffer directly back to canonical CPU V3Policy (~0.3 ms!)."""
        self._check_healthy()
        for sl in range(P_NUM_SLICES):
            if sl == P_PI_LIN1_W_ZERO or int(self._cnt[sl]) == 0:
                continue
            p = self._named_params[_SLICE_PARAM_NAMES[sl]]
            self._read_param_tensor(self._param_buf, sl, p)

    @th.no_grad()
    def sync_optimizer_to_cpu(self) -> None:
        """Copy Metal Adam state (step, exp_avg, exp_avg_sq) back to canonical CPU optimizer before save()."""
        self._check_healthy()
        steps = np.zeros(P_NUM_SLICES, dtype=np.uint32)
        has_grad = np.zeros(P_NUM_SLICES, dtype=np.uint8)
        self.lib.metal_trainer_get_steps(self._handle, steps.ctypes.data, has_grad.ctypes.data)
        cpu_state = self.cpu_policy.optimizer.state
        cpu_state.clear()
        for sl in range(P_NUM_SLICES):
            if sl == P_PI_LIN1_W_ZERO or int(self._cnt[sl]) == 0:
                continue
            s_val = int(steps[sl])
            if s_val == 0:
                continue
            p = self._named_params[_SLICE_PARAM_NAMES[sl]]
            ea = th.empty_like(p)
            es = th.empty_like(p)
            self._read_param_tensor(self._exp_a_buf, sl, ea)
            self._read_param_tensor(self._exp_s_buf, sl, es)
            cpu_state[p] = {
                "step": th.tensor(float(s_val), dtype=th.float32),
                "exp_avg": ea,
                "exp_avg_sq": es,
            }

    def get_last_grad_presence(self) -> dict[str, bool]:
        """Return `{param_name: bool}` indicating which parameters received gradients on the last minibatch."""
        self._check_healthy()
        steps = np.zeros(P_NUM_SLICES, dtype=np.uint32)
        has_grad = np.zeros(P_NUM_SLICES, dtype=np.uint8)
        self.lib.metal_trainer_get_steps(self._handle, steps.ctypes.data, has_grad.ctypes.data)
        out: dict[str, bool] = {}
        for sl in range(P_NUM_SLICES):
            if sl == P_PI_LIN1_W_ZERO or int(self._cnt[sl]) == 0:
                continue
            out[_SLICE_PARAM_NAMES[sl]] = bool(has_grad[sl])
        return out

    def set_lr(self, lr: float) -> None:
        self._check_healthy()
        self.lib.metal_trainer_set_lr(self._handle, float(lr))

    def _stage_rollout(self, buf: Any) -> int:
        self._check_healthy()
        bs_steps = int(buf.buffer_size)
        n_envs = int(buf.n_envs)
        total = bs_steps * n_envs
        obs = buf.observations

        # Keep contiguous references alive across the C call
        keep: list[np.ndarray] = []
        c_obs = _RolloutObsPtrsC()
        for i, k in enumerate(self.vf_keys):
            arr = np.ascontiguousarray(obs[k], dtype=np.float32)
            keep.append(arr)
            c_obs.vf_keys[i] = arr.ctypes.data
            c_obs.vf_widths[i] = self.vf_widths[i]
        for i, k in enumerate(self.menu_keys):
            arr = np.ascontiguousarray(obs[k], dtype=np.float32)
            keep.append(arr)
            c_obs.menu_keys[i] = arr.ctypes.data
            c_obs.menu_strides[i] = int(arr.shape[-1])

        sb = np.ascontiguousarray(obs["shop_base"], dtype=np.float32)
        sc = np.ascontiguousarray(obs["shop_cards"], dtype=np.float32)
        sr_raw = obs["shop_refs"]
        if sr_raw.dtype == np.uint8:
            sr = np.ascontiguousarray(sr_raw, dtype=np.uint8)
            sr_is_u8 = 1
        else:
            sr = np.ascontiguousarray(sr_raw, dtype=np.float32)
            sr_is_u8 = 0
        mk = np.ascontiguousarray(buf.action_masks.reshape(total, buf.mask_dims).view(np.uint8))
        act = np.ascontiguousarray(buf.actions.reshape(total), dtype=np.int64)
        ov = np.ascontiguousarray(buf.values.reshape(total), dtype=np.float32)
        olp = np.ascontiguousarray(buf.log_probs.reshape(total), dtype=np.float32)
        adv = np.ascontiguousarray(buf.advantages.reshape(total), dtype=np.float32)
        ret = np.ascontiguousarray(buf.returns.reshape(total), dtype=np.float32)
        keep.extend([sb, sc, sr, mk, act, ov, olp, adv, ret])

        c_obs.shop_base = sb.ctypes.data
        c_obs.shop_cards = sc.ctypes.data
        c_obs.shop_refs = sr.ctypes.data
        c_obs.shop_refs_is_u8 = sr_is_u8
        c_obs.masks_u8 = mk.ctypes.data
        c_obs.actions = act.ctypes.data
        c_obs.old_values = ov.ctypes.data
        c_obs.old_log_probs = olp.ctypes.data
        c_obs.advantages = adv.ctypes.data
        c_obs.returns_ = ret.ctypes.data
        c_obs.bs_steps = bs_steps
        c_obs.n_envs = n_envs
        c_obs.shop_key_col = int(shop_view.KEY)
        c_obs.shop_ncards_col = int(shop_view.NCARDS)
        c_obs.shop_base_n = int(sb.shape[2])
        c_obs.shop_base_w = int(sb.shape[3])
        c_obs.shop_cards_n = int(sc.shape[2])
        c_obs.shop_cards_w = int(sc.shape[3])
        c_obs.has_v3 = 1 if "v3" in obs else 0
        c_obs.v3_hand_col = int(slot_head.V3_HAND)
        if self.has_move_head:
            pend = np.ascontiguousarray(obs["pending"], dtype=np.float32)
            mj = np.ascontiguousarray(obs["move_jokers"], dtype=np.float32)
            mr = np.ascontiguousarray(obs["move_refs"], dtype=np.float32)
            keep.extend([pend, mj, mr])
            c_obs.pending = pend.ctypes.data
            c_obs.move_jokers = mj.ctypes.data
            c_obs.move_refs = mr.ctypes.data
            c_obs.has_move_head = 1
        else:
            c_obs.pending = 0
            c_obs.move_jokers = 0
            c_obs.move_refs = 0
            c_obs.has_move_head = 0
        if self.has_tarot_steps:
            tp = np.ascontiguousarray(obs["tarot_pending"], dtype=np.float32)
            keep.append(tp)
            c_obs.tarot_pending = tp.ctypes.data
            c_obs.has_tarot_steps = 1
        else:
            c_obs.tarot_pending = 0
            c_obs.has_tarot_steps = 0
        if self.has_hmove_head:
            hpend = np.ascontiguousarray(obs["hand_pending"], dtype=np.float32)
            hmr = np.ascontiguousarray(obs["hmove_refs"], dtype=np.float32)
            keep.extend([hpend, hmr])
            c_obs.hand_pending = hpend.ctypes.data
            c_obs.hmove_refs = hmr.ctypes.data
            c_obs.has_hmove_head = 1
        else:
            c_obs.hand_pending = 0
            c_obs.hmove_refs = 0
            c_obs.has_hmove_head = 0

        self.lib.metal_trainer_stage_rollout(self._handle, ctypes.byref(c_obs))
        return total

    def train_epochs(
        self,
        buf: Any,
        *,
        batch_size: int,
        n_epochs: int,
        clip_range: float,
        clip_range_vf: float | None,
        ent_coef: float,
        vf_coef: float,
        max_grad_norm: float,
        normalize_advantage: bool,
        target_kl: float | None,
        verbose: int = 0,
        jm_move_scale: float = 1.0,
        move_prior_coef: float = 0.0,
        jm_prior: float = 0.0,
        hm_prior: float = 0.0,
        move_prior_mode: str = "two_sided",
        sell_prior_coef: float = 0.0,
        sell_prior: float = 0.0,
    ) -> dict[str, Any]:
        """Run full PPO `n_epochs` natively on Metal 4 and return SB3-compatible logging aggregates."""
        if move_prior_mode == "two_sided":
            prior_mode_id = 0
        elif move_prior_mode == "floor":
            prior_mode_id = 1
        else:
            raise ValueError(f"Unsupported move_prior_mode {move_prior_mode!r}; expected 'two_sided' or 'floor'")
        if sell_prior_coef > 0.0:
            import shop_head
            if int(shop_head.SELL_COL) != 4:
                raise ValueError(f"V3MetalTrainer assumes shop_head.SELL_COL == 4, got {shop_head.SELL_COL}")
            if not (self.has_move_head or self.has_tarot_steps or self.has_hmove_head):
                raise ValueError("V3MetalTrainer sell_prior_coef > 0 requires unified logits path (move/tarot head)")
        total = self._stage_rollout(buf)
        use_clip_vf = 0 if clip_range_vf is None else 1
        clip_vf = 0.0 if clip_range_vf is None else float(clip_range_vf)
        check_kl = 0 if target_kl is None else 1
        t_kl = 0.0 if target_kl is None else float(target_kl)
        norm_adv = 1 if normalize_advantage else 0

        entropy_losses: list[float] = []
        prior_kls: list[float] = []
        sell_prior_kls: list[float] = []
        sell_prior_elig_fracs: list[float] = []
        sell_prior_kl_eligs: list[float] = []
        sell_prior_batch_sizes: list[int] = []
        pg_losses: list[float] = []
        value_losses: list[float] = []
        clip_fractions: list[float] = []
        approx_kl_divs: list[float] = []
        loss_val = 0.0
        n_epochs_ran = 0
        continue_training = True

        # Fast path: uniform batch size & no target_kl -> generate all epoch permutations & execute in ONE C call!
        if total % batch_size == 0 and target_kl is None:
            n_mb_ep = total // batch_size
            all_bi = np.empty((n_epochs * n_mb_ep, batch_size), dtype=np.int32)
            for ep in range(n_epochs):
                perm = np.random.permutation(total).astype(np.int32)
                all_bi[ep * n_mb_ep : (ep + 1) * n_mb_ep] = perm.reshape(n_mb_ep, batch_size)
            n_mb_tot = n_epochs * n_mb_ep
            res_arr = (_MinibatchResultC * n_mb_tot)()
            self.lib.metal_trainer_prep_minibatches(self._handle, all_bi.ctypes.data, n_mb_tot, batch_size)
            ran = _run_minibatches(
                self.lib.metal_trainer_run_minibatches,
                self._handle, all_bi.ctypes.data, n_mb_tot, batch_size,
                float(clip_range), use_clip_vf, clip_vf, float(ent_coef), float(jm_move_scale), float(vf_coef),
                float(move_prior_coef), float(jm_prior), float(hm_prior), int(prior_mode_id),
                float(sell_prior_coef), float(sell_prior),
                float(max_grad_norm), norm_adv, check_kl, t_kl, res_arr,
            )
            if ran != n_mb_tot:
                self._poisoned = True
                raise RuntimeError(f"Native Metal trainer command buffer failed (rc={ran}, expected={n_mb_tot})")
            self._fail_if_non_finite(res_arr, 0, n_mb_ep)
            for i in range(ran):
                r = res_arr[i]
                pg_losses.append(float(r.pg_loss))
                entropy_losses.append(float(r.ent_loss))
                value_losses.append(float(r.vf_loss))
                clip_fractions.append(float(r.clip_frac))
                prior_kls.append(float(r.prior_kl))
                sell_prior_kls.append(float(r.sell_prior_kl))
                sell_prior_elig_fracs.append(float(r.sell_prior_elig_frac))
                sell_prior_kl_eligs.append(float(r.sell_prior_kl_elig))
                sell_prior_batch_sizes.append(int(batch_size))
                loss_val = float(r.total_loss)
            last_start = (n_epochs - 1) * n_mb_ep
            for i in range(last_start, ran):
                approx_kl_divs.append(float(res_arr[i].approx_kl))
            n_epochs_ran = n_epochs
        else:
            for epoch in range(n_epochs):
                approx_kl_divs = []
                perm = np.random.permutation(total).astype(np.int32)
                if total % batch_size == 0:
                    n_mb_ep = total // batch_size
                    ep_bi = np.ascontiguousarray(perm.reshape(n_mb_ep, batch_size))
                    res_arr = (_MinibatchResultC * n_mb_ep)()
                    self.lib.metal_trainer_prep_minibatches(self._handle, ep_bi.ctypes.data, n_mb_ep, batch_size)
                    ran = _run_minibatches(
                        self.lib.metal_trainer_run_minibatches,
                        self._handle, ep_bi.ctypes.data, n_mb_ep, batch_size,
                        float(clip_range), use_clip_vf, clip_vf, float(ent_coef), float(jm_move_scale), float(vf_coef),
                        float(move_prior_coef), float(jm_prior), float(hm_prior), int(prior_mode_id),
                        float(sell_prior_coef), float(sell_prior),
                        float(max_grad_norm), norm_adv, check_kl, t_kl, res_arr,
                    )
                    if ran < 0 or (not check_kl and ran != n_mb_ep):
                        self._poisoned = True
                        raise RuntimeError(f"Native Metal trainer command buffer failed (rc={ran})")
                    self._fail_if_non_finite(res_arr[:ran], epoch * n_mb_ep, n_mb_ep)
                    for i in range(ran):
                        r = res_arr[i]
                        pg_losses.append(float(r.pg_loss))
                        entropy_losses.append(float(r.ent_loss))
                        value_losses.append(float(r.vf_loss))
                        clip_fractions.append(float(r.clip_frac))
                        approx_kl_divs.append(float(r.approx_kl))
                        prior_kls.append(float(r.prior_kl))
                        sell_prior_kls.append(float(r.sell_prior_kl))
                        sell_prior_elig_fracs.append(float(r.sell_prior_elig_frac))
                        sell_prior_kl_eligs.append(float(r.sell_prior_kl_elig))
                        sell_prior_batch_sizes.append(int(batch_size))
                        loss_val = float(r.total_loss)
                        if r.stopped_early:
                            self.cpu_policy.optimizer.zero_grad(set_to_none=True)
                            continue_training = False
                            if verbose >= 1:
                                print(f"Early stopping at step {epoch} due to reaching max kl: {r.approx_kl:.2f}")
                            break
                else:
                    for start in range(0, total, batch_size):
                        bi = np.ascontiguousarray(perm[start : start + batch_size])
                        B = len(bi)
                        res_one = (_MinibatchResultC * 1)()
                        self.lib.metal_trainer_prep_minibatches(self._handle, bi.ctypes.data, 1, B)
                        ran_one = _run_minibatches(
                            self.lib.metal_trainer_run_minibatches,
                            self._handle, bi.ctypes.data, 1, B,
                            float(clip_range), use_clip_vf, clip_vf, float(ent_coef), float(jm_move_scale), float(vf_coef),
                            float(move_prior_coef), float(jm_prior), float(hm_prior), int(prior_mode_id),
                            float(sell_prior_coef), float(sell_prior),
                            float(max_grad_norm), norm_adv, check_kl, t_kl, res_one,
                        )
                        if ran_one != 1:
                            self._poisoned = True
                            raise RuntimeError(f"Native Metal trainer command buffer failed on tail minibatch (rc={ran_one})")
                        n_mb_ep = -(-total // batch_size)
                        self._fail_if_non_finite(res_one, epoch * n_mb_ep + start // batch_size, n_mb_ep)
                        r = res_one[0]
                        pg_losses.append(float(r.pg_loss))
                        entropy_losses.append(float(r.ent_loss))
                        value_losses.append(float(r.vf_loss))
                        clip_fractions.append(float(r.clip_frac))
                        approx_kl_divs.append(float(r.approx_kl))
                        prior_kls.append(float(r.prior_kl))
                        sell_prior_kls.append(float(r.sell_prior_kl))
                        sell_prior_elig_fracs.append(float(r.sell_prior_elig_frac))
                        sell_prior_kl_eligs.append(float(r.sell_prior_kl_elig))
                        sell_prior_batch_sizes.append(int(B))
                        loss_val = float(r.total_loss)
                        if r.stopped_early:
                            self.cpu_policy.optimizer.zero_grad(set_to_none=True)
                            continue_training = False
                            if verbose >= 1:
                                print(f"Early stopping at step {epoch} due to reaching max kl: {r.approx_kl:.2f}")
                            break
                n_epochs_ran += 1
                if not continue_training:
                    break

        if not np.isfinite(self._param_buf).all():
            self._poisoned = True
            raise FloatingPointError("V3MetalTrainer: non-finite weights after the Adam step; not copied to the CPU policy")
        self.sync_weights_to_cpu()
        return {
            "entropy_losses": entropy_losses,
            "prior_kls": prior_kls,
            "sell_prior_kls": sell_prior_kls,
            "sell_prior_elig_fracs": sell_prior_elig_fracs,
            "sell_prior_kl_eligs": sell_prior_kl_eligs,
            "sell_prior_batch_sizes": sell_prior_batch_sizes,
            "pg_losses": pg_losses,
            "value_losses": value_losses,
            "clip_fractions": clip_fractions,
            "approx_kl_divs": approx_kl_divs,
            "loss_val": loss_val,
            "n_epochs_ran": n_epochs_ran,
        }
