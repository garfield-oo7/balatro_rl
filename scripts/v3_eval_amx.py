"""Apple Silicon (M5 Pro) exact-parity greedy evaluation actor and fast lazy snapshot decoder.

Builds `scripts/v3_eval_amx.cpp` on demand via Apple clang++ (`-O3 -mcpu=native -framework Accelerate`) into a
content-hashed cache file under `~/.cache/balatro_rl/` (atomic `os.replace`, safe under concurrent workers, zero
untracked files in the repository, zero edits to any Python venv or pinned file).

Strict mathematical exact-parity invariants (weight-independent & batch-size-independent):
- Actor trunk (`policy_net`) and `shop_head` run on canonical 0-ULP B=1 PyTorch CPU (bypassing SB3 `obs_to_tensor`,
  `deepcopy`, `preprocess_obs`, `MaskableCategorical` `logsumexp`, and wasted `action_net`/`slot_head` during shop).
- Non-shop head (`action_net` + `menu_weights` + pre-projected `slot_head` with Accelerate `vvtanhf`) runs at B=1 in
  C++ and simultaneously computes a mathematically proven Higham Theorem 3.1 forward-error upper bound `err_bound` from
  the actual weight norms and actual input norms.
- Whenever `margin <= 2 * err_bound + 1e-5` (or any edge case: 0 legal actions, non-finite value, nonzero menu[436:]
  tail), that single decision falls back to canonical CPU `model.predict(obs, action_masks=mask, deterministic=True)`.
- Lazy snapshot decoder (`_FastFaceGame` / `FastRunFace`): strips unread JSON sections (`areas.deck`, `rng`, `hands`,
  etc.) in C++ before `json.loads()`, skips `native_eval.from_json` when `'"$f"'` is absent, caches per-env on
  `cache.state`, and transparently expands from the original JSON string if any stripped key is ever accessed.
"""
from __future__ import annotations

import ctypes
import functools
import hashlib
import json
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

import native_eval as ne
import shop_view
import slot_head
import v3_copier
import v3_policy

_CPP_PATH = Path(__file__).resolve().with_name("v3_eval_amx.cpp")
SOFTMAX_TIE_MARGIN = 1e-5  # guarantees argmax(logits) == argmax(softmax(logits)) in float32
FAST_AMX_MARGIN = 1e-3     # opt-in --fast-amx margin guard (falls back to canonical CPU when top1 - top2 <= 1e-3)

_KEPT_TOP = frozenset({"game", "round_resets", "current_round", "modifiers", "blind", "sim", "phase", "pack", "areas"})
_KEPT_AREAS = frozenset({"jokers", "consumables", "shop_jokers", "shop_vouchers", "shop_booster", "pack_cards"})


class _FastTrunkWeightsC(ctypes.Structure):
    _fields_ = [
        ("d_pi", ctypes.c_int), ("d_act", ctypes.c_int), ("trunk_w", ctypes.c_int), ("ln_eps", ctypes.c_float),
        ("ln_w", ctypes.c_void_p), ("ln_b", ctypes.c_void_p),
        ("w1_act", ctypes.c_void_p), ("u_tail", ctypes.c_void_p), ("b1_eff", ctypes.c_void_p),
        ("w2", ctypes.c_void_p), ("b2", ctypes.c_void_p),
    ]


class _FastShopWeightsC(ctypes.Structure):
    _fields_ = [
        ("n_keys", ctypes.c_int), ("key_col", ctypes.c_int), ("ncards_col", ctypes.c_int),
        ("ctx_dim", ctypes.c_int), ("row_in_dim", ctypes.c_int),
        ("trunk_w", ctypes.c_int), ("head_w", ctypes.c_int),
        ("key_emb", ctypes.c_void_p),
        ("w_off", ctypes.c_void_p), ("b_off", ctypes.c_void_p),
        ("w_ctx", ctypes.c_void_p),
        ("w_row", ctypes.c_void_p), ("b_row", ctypes.c_void_p),
        ("w_mid", ctypes.c_void_p), ("b_mid", ctypes.c_void_p),
        ("w_out", ctypes.c_void_p), ("b_out", ctypes.c_float),
    ]


class _NonShopWeightsC(ctypes.Structure):
    _fields_ = [
        ("n_actions", ctypes.c_int), ("trunk_w", ctypes.c_int), ("head_w", ctypes.c_int),
        ("act_w", ctypes.c_void_p), ("act_b", ctypes.c_void_p), ("menu_w", ctypes.c_void_p),
        ("act_w_l2", ctypes.c_void_p), ("act_b_abs", ctypes.c_void_p),
        ("max_act_w_l2", ctypes.c_float), ("max_act_b_abs", ctypes.c_float),
        ("menu_w_abs", ctypes.c_float * 5),
        ("s_w_sum", ctypes.c_void_p), ("s_w_max_T", ctypes.c_void_p),
        ("s_w_smk", ctypes.c_void_p), ("s_w_kept", ctypes.c_void_p),
        ("s_w_menu_T", ctypes.c_void_p), ("s_w_lat", ctypes.c_void_p),
        ("s_lay_proj", ctypes.c_void_p), ("s_w2", ctypes.c_void_p), ("s_b2", ctypes.c_float),
        ("slot_c_sum", ctypes.c_float), ("slot_c_max", ctypes.c_float),
        ("slot_c_sel", ctypes.c_float), ("slot_c_kept", ctypes.c_float),
        ("slot_c_lay", ctypes.c_float), ("slot_c_menu", ctypes.c_float),
        ("slot_c_lat", ctypes.c_float), ("slot_c_b1", ctypes.c_float),
        ("slot_w2_l1", ctypes.c_float), ("slot_b2_abs", ctypes.c_float),
        ("card_idx", ctypes.c_void_p), ("card_cnt", ctypes.c_void_p), ("lay_nslots", ctypes.c_void_p),
        ("slot_act", ctypes.c_int), ("slot_center", ctypes.c_int),
    ]


def _cache_dir() -> Path:
    base = Path(os.environ.get("XDG_CACHE_HOME") or (Path.home() / ".cache"))
    return base / "balatro_rl"


@functools.lru_cache(maxsize=1)
def _load_eval_lib():
    """Compile (once per source hash) and load `v3_eval_amx.cpp`, or return None if unavailable."""
    if platform.system() != "Darwin" or platform.machine() != "arm64":
        return None
    if not _CPP_PATH.is_file():
        return None
    clang = shutil.which("clang++")
    if clang is None:
        return None
    src_bytes = _CPP_PATH.read_bytes()
    tag = hashlib.sha256(src_bytes).hexdigest()[:12]
    cdir = _cache_dir()
    cdir.mkdir(parents=True, exist_ok=True)
    so_path = cdir / f"v3_eval_amx_{tag}.dylib"
    if not so_path.is_file():
        tmp_path = cdir / f"v3_eval_amx_{tag}.{os.getpid()}.tmp.dylib"
        try:
            subprocess.run(
                [
                    clang, "-O3", "-mcpu=native",
                    "-shared", "-fPIC", "-DACCELERATE_NEW_LAPACK",
                    "-framework", "Accelerate",
                    str(_CPP_PATH), "-o", str(tmp_path),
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
        lib.check_menu_tails_zero.argtypes = [
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int,
        ]
        lib.check_menu_tails_zero.restype = ctypes.c_int
        lib.eval_nonshop_exact_amx.argtypes = [
            ctypes.POINTER(_NonShopWeightsC),
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
            ctypes.c_void_p,
            ctypes.c_int, ctypes.c_float, ctypes.c_int, ctypes.c_float, ctypes.c_int, ctypes.c_int,
            ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p,
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
        ]
        lib.eval_nonshop_exact_amx.restype = None
        lib.eval_trunk_fast_amx.argtypes = [
            ctypes.POINTER(_FastTrunkWeightsC), ctypes.c_void_p, ctypes.c_void_p,
        ]
        lib.eval_trunk_fast_amx.restype = ctypes.c_int
        lib.eval_shop_fast_amx.argtypes = [
            ctypes.POINTER(_FastShopWeightsC),
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
        ]
        lib.eval_shop_fast_amx.restype = None
        lib.strip_snapshot_json.argtypes = [
            ctypes.c_char_p, ctypes.c_int64,
            ctypes.c_char_p, ctypes.c_int64,
            ctypes.POINTER(ctypes.c_int32),
        ]
        lib.strip_snapshot_json.restype = ctypes.c_int64
        return lib
    except OSError:
        return None


def amx_eval_available() -> bool:
    return _load_eval_lib() is not None


def can_use_eval_amx(model: Any) -> bool:
    """True when `model` is an un-monkeypatched MaskablePPO with a compatible V3Policy."""
    if not amx_eval_available():
        return False
    if "predict" in getattr(model, "__dict__", {}):
        return False
    pol = getattr(model, "policy", None)
    if type(pol) is not v3_policy.V3Policy:
        return False
    if not getattr(pol, "reference", False) or not getattr(pol, "offers", False) or getattr(pol, "swaps", False):
        return False
    if getattr(pol, "sell_rule", None) is not None:
        return False
    if int(pol.action_space.n) != 2304 or not getattr(pol.pi_features_extractor, "_flat_only", False):
        return False
    if len(pol.menu_keys) != 5:
        return False
    pnet = pol.mlp_extractor.policy_net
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
    hw = int(getattr(pol, "head_width", 64))
    if tw not in v3_policy.SUPPORTED_TRUNK_WIDTHS or hw not in v3_policy.SUPPORTED_HEAD_WIDTHS:
        return False
    if not (pnet[3].in_features == tw and pnet[3].out_features == tw):
        return False
    if not (isinstance(pol.action_net, nn.Linear) and pol.action_net.in_features == tw and pol.action_net.out_features == 2304):
        return False
    if not (
        isinstance(pol.slot_head[0], nn.Linear) and pol.slot_head[0].in_features == 72 + tw and pol.slot_head[0].out_features == hw
        and slot_head.is_supported_slot_act(pol.slot_head[1])
        and isinstance(pol.slot_head[2], nn.Linear) and pol.slot_head[2].in_features == hw and pol.slot_head[2].out_features == 1
    ):
        return False
    if not (
        pol.shop_ctx.in_features == 423 + tw and pol.shop_ctx.out_features == hw and pol.shop_ctx.bias is None
        and pol.shop_row.in_features == 115 and pol.shop_row.out_features == hw
        and pol.shop_mid.in_features == hw and pol.shop_mid.out_features == hw
        and pol.shop_out.in_features == hw and pol.shop_out.out_features == 1
        and pol.shop_offer.in_features == 16 and pol.shop_offer.out_features == 16
        and pol.key_emb.embedding_dim == 8
    ):
        return False
    sp = pol.observation_space.spaces
    expected_shapes = {
        "global": (235,), "v3": (185,), "joker": (8, 15), "hand_card": (8, 15),
        "consumable": (4, 7), "shop_item": (10, 9), "entity_counts": (5,),
        "shop_base": (64, 63), "shop_cards": (32, 15), "shop_refs": (2304, 4),
    }
    for k, shp in expected_shapes.items():
        if k not in sp or tuple(sp[k].shape) != shp:
            return False
    for mk in pol.menu_keys:
        if tuple(sp[mk].shape) != (2304,):
            return False
    if getattr(pol, "joker_moves", False):
        if (
            "pending" not in sp or tuple(sp["pending"].shape) != (16,)
            or "move_jokers" not in sp or tuple(sp["move_jokers"].shape) != (16, 15)
            or "move_refs" not in sp or tuple(sp["move_refs"].shape) != (32, 5)
            or not (isinstance(pol.move_row, nn.Linear) and pol.move_row.in_features == 83 and pol.move_row.out_features == hw)
            or not (isinstance(pol.move_ctx, nn.Linear) and pol.move_ctx.in_features == tw and pol.move_ctx.out_features == hw and pol.move_ctx.bias is None)
            or not (isinstance(pol.move_mid, nn.Linear) and pol.move_mid.in_features == hw and pol.move_mid.out_features == hw)
            or not (isinstance(pol.move_out, nn.Linear) and pol.move_out.in_features == hw and pol.move_out.out_features == 1)
        ):
            return False
    if getattr(pol, "tarot_steps", False):
        if "tarot_pending" not in sp or tuple(sp["tarot_pending"].shape) != (8,):
            return False
    if getattr(pol, "hand_moves", False):
        if (
            "hand_pending" not in sp or tuple(sp["hand_pending"].shape) != (16,)
            or "hmove_refs" not in sp or tuple(sp["hmove_refs"].shape) != (32, 5)
            or not (isinstance(pol.hmove_row, nn.Linear) and pol.hmove_row.in_features == 99 and pol.hmove_row.out_features == hw)
            or not (isinstance(pol.hmove_ctx, nn.Linear) and pol.hmove_ctx.in_features == tw and pol.hmove_ctx.out_features == hw and pol.hmove_ctx.bias is None)
            or not (isinstance(pol.hmove_mid, nn.Linear) and pol.hmove_mid.in_features == hw and pol.hmove_mid.out_features == hw)
            or not (isinstance(pol.hmove_out, nn.Linear) and pol.hmove_out.in_features == hw and pol.hmove_out.out_features == 1)
        ):
            return False
    if getattr(pol, "compact_actor", False):
        pi_emb = getattr(pol.pi_features_extractor, "pi_key_emb", None)
        if not (isinstance(pi_emb, nn.Embedding) and pi_emb.embedding_dim == 8 and pi_emb.num_embeddings == pol.n_keys + 1):
            return False
    return True


class AMXEvalActor:
    """0-ULP + Higham-proven exact greedy evaluator for V3Policy (with optional `--fast-amx` C++ AMX trunk + shop)."""

    def __init__(self, model: Any, tie_margin: float = SOFTMAX_TIE_MARGIN,
                 fast_amx: bool = False, fast_amx_margin: float = FAST_AMX_MARGIN) -> None:
        lib = _load_eval_lib()
        if lib is None:
            raise RuntimeError("v3_eval_amx native library is unavailable on this host")
        self.model = model
        self.pol: v3_policy.V3Policy = model.policy
        self.pol.set_training_mode(False)
        self.joker_moves = bool(getattr(self.pol, "joker_moves", False))
        self.tarot_steps = bool(getattr(self.pol, "tarot_steps", False))
        self.hand_moves = bool(getattr(self.pol, "hand_moves", False))
        self.jmove_anchor = bool(self.joker_moves and getattr(self.pol, "jmove_anchor", False))
        self.hmove_anchor = bool(self.hand_moves and getattr(self.pol, "hmove_anchor", False))
        self.lib = lib
        self.tie_margin = float(tie_margin)
        self.fast_amx = bool(fast_amx)
        self.fast_amx_margin = float(fast_amx_margin)
        self.total_decisions = 0
        self.fallback_count = 0

        pol = self.pol
        self.pi_keys = pol.pi_features_extractor._keys
        self.menu_keys = pol.menu_keys
        self.menu_set = set(self.menu_keys)
        self.d_pi = pol.pi_features_extractor.features_dim
        self.n_keys = pol.n_keys
        self.arange8 = th.arange(8)
        self.arange10 = th.arange(10)
        self._zero_card = th.zeros((1, 15), dtype=th.float32)

        self.compact_actor = bool(getattr(pol, "compact_actor", False))
        self.copier_facts = bool(getattr(pol, "copier_facts", False))
        self.pi_flat_off = 0
        self.pi_act_off = 0
        self.pi_key_emb_np = (
            pol.pi_features_extractor.pi_key_emb.weight.detach().numpy() if self.compact_actor else None
        )
        # Pre-zeroed (1, d_pi) actor input buffer; menu[436:] stays identically 0.0f when tail check passes!
        self.flat_t = th.zeros((1, self.d_pi), dtype=th.float32)
        self.flat_np = self.flat_t.numpy()[0]
        self.pi_slices: list[tuple[str, int, int, int, bool]] = []
        self.active_slices: list[tuple[str, int, int, bool]] = []
        active_idx: list[int] = []
        tail_idx: list[int] = []
        off = 0
        act_off = 0
        for k in self.pi_keys:
            sz = int(np.prod(pol.observation_space.spaces[k].shape))
            is_m = k in self.menu_set
            w = slot_head.N_SLOTS if is_m else sz
            self.pi_slices.append((k, off, off + w, off + sz, is_m))
            self.active_slices.append((k, act_off, act_off + w, is_m))
            active_idx.extend(range(off, off + w))
            if is_m and sz > w:
                tail_idx.extend(range(off + w, off + sz))
            off += sz
            act_off += w
        if self.compact_actor:
            self.pi_flat_off = off
            self.pi_act_off = act_off
            active_idx.extend(range(off, off + 64))
            off += 64
            act_off += 64
        self.d_act = act_off
        self.trunk_w = int(pol.mlp_extractor.latent_dim_pi)
        self.head_w = int(getattr(pol, "head_width", 64))
        self._active_idx = th.tensor(active_idx, dtype=th.long)
        self._tail_idx = th.tensor(tail_idx, dtype=th.long)
        self.active_np = np.empty(self.d_act, dtype=np.float32)
        self.fast_latent_np = np.empty(self.trunk_w, dtype=np.float32)

        _, kind = slot_head.layout_tables()
        card_idx, sel_cnt, _ = slot_head._fast_layout_tables()
        lay_static, _ = slot_head._dense_preproj_tables()
        self.card_idx_u8 = card_idx.to(th.uint8).contiguous()
        self.card_cnt_u8 = sel_cnt.squeeze(-1).to(th.uint8).contiguous()
        self.lay_static = lay_static.contiguous()
        self.lay_nslots = (kind > 0).sum(dim=1).to(th.int32).contiguous()

        self.mk_u8 = np.empty(2304, dtype=np.uint8)
        self.out_action = np.empty(1, dtype=np.int64)
        self.out_margin = np.empty(1, dtype=np.float32)
        self.out_err_bound = np.empty(1, dtype=np.float32)
        # Keep out_margins array for diagnostics / tests
        self.out_margins = np.empty(32, dtype=np.float32)

        self._keepalive: list[th.Tensor] = []
        self.W = _NonShopWeightsC()
        self.T = _FastTrunkWeightsC()
        self.S = _FastShopWeightsC()
        self._load_weights()

    @th.no_grad()
    def _load_weights(self) -> None:
        pol = self.pol
        act_w = pol.action_net.weight.contiguous()
        act_b = pol.action_net.bias.contiguous()
        menu_w = pol.menu_weights.contiguous()

        act_w_l2 = th.linalg.vector_norm(act_w.double(), dim=1).to(th.float32).contiguous()
        act_b_abs = act_b.abs().contiguous()

        w1, b1 = pol.slot_head[0].weight, pol.slot_head[0].bias
        s_w_sum = w1[:, 0:15].contiguous()
        s_w_max_T = w1[:, 15:30].t().contiguous()
        s_w_smk = (w1[:, 30:47] - w1[:, 47:64]).contiguous()
        s_w_kept = w1[:, 47:64].contiguous()
        s_w_lay = w1[:, 64:67].contiguous()
        s_w_menu_T = w1[:, 67:72].t().contiguous()
        s_w_lat = w1[:, 72:].contiguous()
        s_lay_proj = F.linear(self.lay_static, s_w_lay, b1).contiguous()
        s_w2 = pol.slot_head[2].weight.reshape(-1).contiguous()

        # Double-precision block-wise Cauchy-Schwarz norms for Higham Theorem 3.1 slot_head bound
        w1d = w1.double()
        b1d = b1.double()
        w2a = s_w2.double().abs()
        def _blk_c(mat: th.Tensor) -> float:
            return float((w2a @ th.linalg.vector_norm(mat, dim=1)).item())

        slot_c_sum = _blk_c(w1d[:, 0:15])
        slot_c_max = _blk_c(w1d[:, 15:30])
        slot_c_sel = _blk_c(w1d[:, 30:47].abs() + w1d[:, 47:64].abs())
        slot_c_kept = _blk_c(w1d[:, 47:64])
        slot_c_lay = _blk_c(w1d[:, 64:67])
        slot_c_menu = _blk_c(w1d[:, 67:72])
        slot_c_lat = _blk_c(w1d[:, 72:])
        slot_c_b1 = float((w2a @ b1d.abs()).item())
        slot_w2_l1 = float(w2a.sum().item())
        slot_b2_abs = abs(float(pol.slot_head[2].bias.item()))

        self._keepalive = [
            act_w, act_b, menu_w, act_w_l2, act_b_abs,
            s_w_sum, s_w_max_T, s_w_smk, s_w_kept, s_w_menu_T, s_w_lat, s_lay_proj, s_w2,
            self.card_idx_u8, self.card_cnt_u8, self.lay_nslots,
        ]
        W = self.W
        W.n_actions = 2304
        W.trunk_w = self.trunk_w
        W.head_w = self.head_w
        W.act_w = act_w.data_ptr()
        W.act_b = act_b.data_ptr()
        W.menu_w = menu_w.data_ptr()
        W.act_w_l2 = act_w_l2.data_ptr()
        W.act_b_abs = act_b_abs.data_ptr()
        W.max_act_w_l2 = float(act_w_l2.max().item())
        W.max_act_b_abs = float(act_b_abs.max().item())
        for i in range(5):
            W.menu_w_abs[i] = abs(float(menu_w[i].item()))
        W.s_w_sum = s_w_sum.data_ptr()
        W.s_w_max_T = s_w_max_T.data_ptr()
        W.s_w_smk = s_w_smk.data_ptr()
        W.s_w_kept = s_w_kept.data_ptr()
        W.s_w_menu_T = s_w_menu_T.data_ptr()
        W.s_w_lat = s_w_lat.data_ptr()
        W.s_lay_proj = s_lay_proj.data_ptr()
        W.s_w2 = s_w2.data_ptr()
        W.s_b2 = float(pol.slot_head[2].bias.item())
        W.slot_c_sum = slot_c_sum
        W.slot_c_max = slot_c_max
        W.slot_c_sel = slot_c_sel
        W.slot_c_kept = slot_c_kept
        W.slot_c_lay = slot_c_lay
        W.slot_c_menu = slot_c_menu
        W.slot_c_lat = slot_c_lat
        W.slot_c_b1 = slot_c_b1
        W.slot_w2_l1 = slot_w2_l1
        W.slot_b2_abs = slot_b2_abs
        W.card_idx = self.card_idx_u8.data_ptr()
        W.card_cnt = self.card_cnt_u8.data_ptr()
        W.lay_nslots = self.lay_nslots.data_ptr()
        W.slot_act = slot_head.slot_act_id(pol)
        W.slot_center = 1 if bool(getattr(pol, "slot_center", False)) else 0

        if self.fast_amx:
            pnet = pol.mlp_extractor.policy_net
            ln, fc1, fc2 = pnet[0], pnet[1], pnet[3]
            ln_w_full = ln.weight.detach() if ln.weight is not None else th.ones(self.d_pi, dtype=th.float32)
            ln_b_full = ln.bias.detach() if ln.bias is not None else th.zeros(self.d_pi, dtype=th.float32)
            ln_w_act = ln_w_full[self._active_idx].contiguous()
            ln_b_act = ln_b_full[self._active_idx].contiguous()
            w1_full = fc1.weight.detach()
            b1_full = fc1.bias.detach()
            w1_act = w1_full[:, self._active_idx].contiguous()
            if len(self._tail_idx) > 0:
                w1_tail_d = w1_full[:, self._tail_idx].double()
                u_tail = (w1_tail_d @ ln_w_full[self._tail_idx].double()).to(th.float32).contiguous()
                b1_eff = (b1_full.double() + (w1_tail_d @ ln_b_full[self._tail_idx].double())).to(th.float32).contiguous()
            else:
                u_tail = th.zeros(self.trunk_w, dtype=th.float32)
                b1_eff = b1_full.contiguous()
            w2 = fc2.weight.detach().contiguous()
            b2 = fc2.bias.detach().contiguous()

            key_emb = pol.key_emb.weight.detach().contiguous()
            w_off = pol.shop_offer.weight.detach().contiguous()
            b_off = pol.shop_offer.bias.detach().contiguous()
            w_ctx = pol.shop_ctx.weight.detach().contiguous()
            w_row = pol.shop_row.weight.detach().contiguous()
            b_row = pol.shop_row.bias.detach().contiguous()
            w_mid = pol.shop_mid.weight.detach().contiguous()
            b_mid = pol.shop_mid.bias.detach().contiguous()
            w_out = pol.shop_out.weight.detach().reshape(-1).contiguous()

            self._keepalive.extend([
                ln_w_act, ln_b_act, w1_act, u_tail, b1_eff, w2, b2,
                key_emb, w_off, b_off, w_ctx, w_row, b_row, w_mid, b_mid, w_out,
            ])
            T = self.T
            T.d_pi = self.d_pi
            T.d_act = self.d_act
            T.trunk_w = self.trunk_w
            T.ln_eps = float(ln.eps)
            T.ln_w = ln_w_act.data_ptr()
            T.ln_b = ln_b_act.data_ptr()
            T.w1_act = w1_act.data_ptr()
            T.u_tail = u_tail.data_ptr()
            T.b1_eff = b1_eff.data_ptr()
            T.w2 = w2.data_ptr()
            T.b2 = b2.data_ptr()

            S = self.S
            S.n_keys = int(self.n_keys)
            S.key_col = int(shop_view.KEY)
            S.ncards_col = int(shop_view.NCARDS)
            S.ctx_dim = int(pol.shop_ctx.in_features)
            S.row_in_dim = int(pol.shop_row.in_features)
            S.trunk_w = self.trunk_w
            S.head_w = self.head_w
            S.key_emb = key_emb.data_ptr()
            S.w_off = w_off.data_ptr()
            S.b_off = b_off.data_ptr()
            S.w_ctx = w_ctx.data_ptr()
            S.w_row = w_row.data_ptr()
            S.b_row = b_row.data_ptr()
            S.w_mid = w_mid.data_ptr()
            S.b_mid = b_mid.data_ptr()
            S.w_out = w_out.data_ptr()
            S.b_out = float(pol.shop_out.bias.item())

    @th.no_grad()
    def _score_move_exact(self, obs: dict[str, np.ndarray], latent_pi: th.Tensor) -> tuple[th.Tensor, th.Tensor]:
        """Exact B=1 PyTorch move_head logits for populated `move_refs` rows: returns `(a_idx, z)`."""
        pol = self.pol
        sub_obs = {
            "move_refs": th.from_numpy(obs["move_refs"]).unsqueeze(0),
            "move_jokers": th.from_numpy(obs["move_jokers"]).unsqueeze(0),
        }
        bm, am, base67, fk, tk = v3_policy.move_rows(sub_obs, self.n_keys)
        if len(bm) == 0:
            return am, latent_pi.new_empty(0)
        xm = th.cat([base67, pol.key_emb(fk), pol.key_emb(tk)], dim=1)
        ctx = pol.move_ctx(latent_pi)[bm]
        if self.copier_facts:
            sub_obs["entity_counts"] = th.from_numpy(obs["entity_counts"]).unsqueeze(0)
            ctx = ctx + pol.copy_move(v3_copier.inputs(v3_copier.move_facts(sub_obs, self.n_keys), pol.key_emb))
        hm = th.tanh(pol.move_row(xm) + ctx)
        zm = pol.move_out(th.tanh(pol.move_mid(hm))).squeeze(-1)
        if getattr(pol, "move_phase_bias", None) is not None:
            ph_obs = {"global": th.from_numpy(obs["global"]).unsqueeze(0)}
            if "pending" in obs:
                ph_obs["pending"] = th.from_numpy(obs["pending"]).unsqueeze(0)
            if "hand_pending" in obs:
                ph_obs["hand_pending"] = th.from_numpy(obs["hand_pending"]).unsqueeze(0)
            if "tarot_pending" in obs:
                ph_obs["tarot_pending"] = th.from_numpy(obs["tarot_pending"]).unsqueeze(0)
            zm = pol._add_move_phase_bias(zm, ph_obs, bm, base67[:, 0] > 0.5, is_hand=False)
        return am, zm

    @th.no_grad()
    def _score_hmove_exact(self, obs: dict[str, np.ndarray], latent_pi: th.Tensor) -> tuple[th.Tensor, th.Tensor]:
        """Exact B=1 PyTorch hand_move_head logits for populated `hmove_refs` rows: returns `(a_idx, z)`."""
        pol = self.pol
        sub_obs = {
            "hmove_refs": th.from_numpy(obs["hmove_refs"]).unsqueeze(0),
            "shop_cards": th.from_numpy(obs["shop_cards"]).unsqueeze(0),
        }
        bhm, ahm, xhm = v3_policy.hmove_rows(sub_obs)
        if len(bhm) == 0:
            return ahm, latent_pi.new_empty(0)
        hhm = th.tanh(pol.hmove_row(xhm) + pol.hmove_ctx(latent_pi)[bhm])
        zhm = pol.hmove_out(th.tanh(pol.hmove_mid(hhm))).squeeze(-1)
        if getattr(pol, "hmove_phase_bias", None) is not None:
            ph_obs = {"global": th.from_numpy(obs["global"]).unsqueeze(0)}
            if "pending" in obs:
                ph_obs["pending"] = th.from_numpy(obs["pending"]).unsqueeze(0)
            if "hand_pending" in obs:
                ph_obs["hand_pending"] = th.from_numpy(obs["hand_pending"]).unsqueeze(0)
            if "tarot_pending" in obs:
                ph_obs["tarot_pending"] = th.from_numpy(obs["tarot_pending"]).unsqueeze(0)
            zhm = pol._add_move_phase_bias(zhm, ph_obs, bhm, xhm[:, 0] > 0.5, is_hand=True)
        return ahm, zhm

    @th.no_grad()
    def _predict_substep_exact(self, obs: dict[str, np.ndarray], mask: np.ndarray, latent_pi: th.Tensor,
                               extra_margin: float = 0.0) -> int:
        logits = latent_pi.new_full((2304,), v3_policy.NEG)
        max_all_z = -1e30
        n_pop = 0
        if self.joker_moves:
            am, zm = self._score_move_exact(obs, latent_pi)
            if len(am) > 0:
                logits[am] = zm
                max_all_z = max(max_all_z, float(zm.max().item()))
                n_pop += len(am)
        if self.hand_moves:
            ahm, zhm = self._score_hmove_exact(obs, latent_pi)
            if len(ahm) > 0:
                logits[ahm] = zhm
                max_all_z = max(max_all_z, float(zhm.max().item()))
                n_pop += len(ahm)
        if n_pop == 0:
            self.fallback_count += 1
            return int(self.model.predict(obs, action_masks=mask, deterministic=True)[0])
        masked = th.where(th.from_numpy(mask), logits, -1e8)
        top2_vals, top2_idx = th.topk(masked, 2)
        t1, t2 = float(top2_vals[0].item()), float(top2_vals[1].item())
        u32 = 5.960464477539063e-8
        lse_ub = abs(max_all_z) + 7.75
        norm_guard = max(self.tie_margin, extra_margin, 8.0 * u32 * (abs(t1) + lse_ub + 1.0))
        if (
            np.isfinite(t1) and np.isfinite(t2) and np.isfinite(max_all_z)
            and (t1 - lse_ub) > -1e7
            and (t1 - t2) > norm_guard
        ):
            return int(top2_idx[0].item())
        self.fallback_count += 1
        return int(self.model.predict(obs, action_masks=mask, deterministic=True)[0])

    @th.no_grad()
    def _score_shop_rows_exact(self, obs: dict[str, np.ndarray], latent_pi: th.Tensor) -> tuple[np.ndarray, th.Tensor]:
        """Exact B=1 PyTorch shop_head logits for populated `shop_refs` rows: returns `(a_np, z)`."""
        pol = self.pol
        refs_np = obs["shop_refs"]
        a_np = np.flatnonzero(refs_np[:, 0] > 0.5)
        n_rows = len(a_np)
        if n_rows == 0:
            return a_np, latent_pi.new_empty(0)

        g_t = th.from_numpy(obs["global"]).unsqueeze(0)
        jk_t = th.from_numpy(obs["joker"]).unsqueeze(0)
        cons_t = th.from_numpy(obs["consumable"]).unsqueeze(0)
        ec_t = th.from_numpy(obs["entity_counts"]).unsqueeze(0)
        it_t = th.from_numpy(obs["shop_item"]).unsqueeze(0)

        jk_k = th.round(jk_t[..., 0] * self.n_keys).long().clamp(0, self.n_keys)
        held = (self.arange8 < th.round(ec_t[:, 1]).unsqueeze(1)).float()
        pooled = (pol.key_emb(jk_k) * held.unsqueeze(-1)).sum(1)

        it_k = th.round(it_t[..., 0] * self.n_keys).long().clamp(0, self.n_keys)
        e_it = th.tanh(pol.shop_offer(th.cat([pol.key_emb(it_k), it_t[..., 1:]], -1)))
        n_it = th.round(ec_t[:, 3])
        valid_it = (self.arange10 < n_it.unsqueeze(1)).unsqueeze(-1)
        off_tot = (e_it * valid_it).sum(1)
        off_top = e_it.masked_fill(~valid_it, -2.0).amax(1) * (n_it > 0).unsqueeze(1)

        ctx_in = th.cat([latent_pi, g_t, jk_t.flatten(1), cons_t.flatten(1), pooled, off_tot, off_top], -1)
        ctx = pol.shop_ctx(ctx_in)  # (1, head_w)

        r = th.round(th.from_numpy(refs_np[a_np])).long()
        base = th.from_numpy(obs["shop_base"])[r[:, 0] - 1]
        sc_pad = th.cat([self._zero_card, th.from_numpy(obs["shop_cards"])], 0)
        cards = sc_pad[r[:, 1:]].flatten(1)
        n_c = (r[:, 1:] > 0).sum(1, keepdim=True).to(base.dtype) / 5
        rows = th.cat([base[:, :shop_view.NCARDS], n_c, base[:, shop_view.NCARDS + 1:], cards], 1)

        ctx = ctx.expand(n_rows, -1)
        if self.copier_facts:
            held = {"move_jokers": th.from_numpy(obs["move_jokers"]).unsqueeze(0), "entity_counts": ec_t}
            facts = v3_copier.shop_facts(held, th.zeros(n_rows, dtype=th.long), rows, self.n_keys)
            ctx = ctx + pol.copy_shop(v3_copier.inputs(facts, pol.key_emb))
        z = pol.score_rows(rows, ctx)
        return a_np, z

    @th.no_grad()
    def _predict_shop_exact(self, obs: dict[str, np.ndarray], mask: np.ndarray, latent_pi: th.Tensor,
                            extra_margin: float = 0.0) -> int:
        """0-ULP bit-exact shop/pack greedy prediction using canonical PyTorch B=1 ops (skips action_net/slot_head)."""
        a_np, z = self._score_shop_rows_exact(obs, latent_pi)
        if len(a_np) == 0:
            self.fallback_count += 1
            return int(self.model.predict(obs, action_masks=mask, deterministic=True)[0])

        logits = latent_pi.new_full((2304,), v3_policy.NEG)
        logits[th.from_numpy(a_np)] = z
        max_all_z = float(z.max().item())
        am_list = None
        ahm_list = None
        if self.joker_moves:
            am, zm = self._score_move_exact(obs, latent_pi)
            if len(am) > 0:
                logits[am] = zm
                max_all_z = max(max_all_z, float(zm.max().item()))
                am_list = am
        if self.hand_moves:
            ahm, zhm = self._score_hmove_exact(obs, latent_pi)
            if len(ahm) > 0:
                logits[ahm] = zhm
                max_all_z = max(max_all_z, float(zhm.max().item()))
                ahm_list = ahm
        is_tarot_sub = self.tarot_steps and float(obs["tarot_pending"][0]) > 0.5
        if (not is_tarot_sub) and (self.jmove_anchor or self.hmove_anchor):
            jm_entries = (
                np.where(np.rint(obs["move_refs"][:, 0]).astype(np.int64) == 1)[0]
                if (self.jmove_anchor and am_list is not None)
                else np.empty(0, dtype=np.int64)
            )
            hm_entries = (
                np.where(np.rint(obs["hmove_refs"][:, 0]).astype(np.int64) == 1)[0]
                if (self.hmove_anchor and ahm_list is not None)
                else np.empty(0, dtype=np.int64)
            )
            if len(jm_entries) > 0 or len(hm_entries) > 0:
                real_mask = mask.astype(bool, copy=True)
                if am_list is not None:
                    real_mask[am_list.numpy()] = False
                if ahm_list is not None:
                    real_mask[ahm_list.numpy()] = False
                if real_mask.any():
                    lse_real = float(th.logsumexp(logits[th.from_numpy(real_mask)], dim=0).item())
                    for r_i in jm_entries:
                        a_jm = int(round(float(obs["move_refs"][r_i, 1])))
                        logits[a_jm] = logits[a_jm] + lse_real
                        max_all_z = max(max_all_z, float(logits[a_jm].item()))
                    for r_i in hm_entries:
                        a_hm = int(round(float(obs["hmove_refs"][r_i, 1])))
                        logits[a_hm] = logits[a_hm] + lse_real
                        max_all_z = max(max_all_z, float(logits[a_hm].item()))
        # Exact SB3 pre-mask logsumexp guard: unpopulated slots are -1e8, so max_all_z bounds logsumexp(logits).
        masked = th.where(th.from_numpy(mask), logits, -1e8)
        top2_vals, top2_idx = th.topk(masked, 2)
        t1, t2 = float(top2_vals[0].item()), float(top2_vals[1].item())
        u32 = 5.960464477539063e-8
        lse_ub = abs(max_all_z) + 7.75
        norm_guard = max(self.tie_margin, extra_margin, 8.0 * u32 * (abs(t1) + lse_ub + 1.0))
        if (
            np.isfinite(t1) and np.isfinite(t2) and np.isfinite(max_all_z)
            and (t1 - lse_ub) > -1e7
            and (t1 - t2) > norm_guard
        ):
            return int(top2_idx[0].item())
        # Fall back to canonical SB3 MaskableCategorical (exact double-normalization & tie-break)
        self.fallback_count += 1
        return int(self.model.predict(obs, action_masks=mask, deterministic=True)[0])

    @th.no_grad()
    def predict_one(self, obs: dict[str, np.ndarray], mask: np.ndarray) -> int:
        self.total_decisions += 1
        mk0, mk1, mk2, mk3, mk4 = self.menu_keys
        m_arrs = [obs[k] for k in (mk0, mk1, mk2, mk3, mk4)]
        m_cont = [a if (a.dtype == np.float32 and a.flags.c_contiguous) else np.ascontiguousarray(a, dtype=np.float32)
                  for a in m_arrs]

        # 1. Strict-aliasing-safe menu[436:] tail zero check
        tails_zero = bool(self.lib.check_menu_tails_zero(
            m_cont[0].ctypes.data, m_cont[1].ctypes.data, m_cont[2].ctypes.data,
            m_cont[3].ctypes.data, m_cont[4].ctypes.data, 2304,
        ))
        if not tails_zero:
            self.fallback_count += 1
            self.out_margins[0] = -1.0
            return int(self.model.predict(obs, action_masks=mask, deterministic=True)[0])

        g = obs["global"]
        if self.fast_amx:
            return self._predict_one_fast_amx(obs, mask, m_cont, g)

        # 2. Pack active columns into pre-zeroed (1, d_pi) buffer -> exact 0-ULP PyTorch B=1 policy_net!
        flat_np = self.flat_np
        for k, s, e, _full_e, is_m in self.pi_slices:
            arr = obs[k]
            flat_np[s:e] = arr[:436] if is_m else arr.ravel()
        if self.compact_actor:
            self._fill_compact_joker_emb(flat_np, self.pi_flat_off, obs)
        latent_pi = self.pol.mlp_extractor.policy_net(self.flat_t).contiguous()

        g = obs["global"]
        is_tarot_sub = self.tarot_steps and float(obs["tarot_pending"][0]) > 0.5
        is_mv_sub = (not is_tarot_sub) and (
            (self.joker_moves and float(obs["pending"][0]) <= 0.5)
            or (self.hand_moves and float(obs["hand_pending"][0]) <= 0.5)
        )
        if is_mv_sub:
            self.out_margins[0] = 1e9
            return self._predict_substep_exact(obs, mask, latent_pi)
        if is_tarot_sub or g[3] > 0.5 or g[4] > 0.5:
            self.out_margins[0] = 1e9
            return self._predict_shop_exact(obs, mask, latent_pi)

        n_shop_ov = 0
        shop_ov_a_np = None
        shop_ov_z_np = None
        if self.tarot_steps and bool((obs["shop_refs"][:, 0] > 0.5).any()):
            sa_np, sz_t = self._score_shop_rows_exact(obs, latent_pi)
            n_shop_ov = len(sa_np)
            if n_shop_ov > 0:
                shop_ov_a_np = np.ascontiguousarray(sa_np, dtype=np.int32)
                shop_ov_z_np = np.ascontiguousarray(sz_t.numpy(), dtype=np.float32)

        override_a = -1
        override_z = 0.0
        override_a2 = -1
        override_z2 = 0.0
        jmove_anc = 0
        hmove_anc = 0
        if self.joker_moves and bool((obs["move_refs"][:, 0] > 0.5).any()):
            am, zm = self._score_move_exact(obs, latent_pi)
            if len(am) == 1:
                override_a = int(am[0].item())
                override_z = float(zm[0].item())
                if self.jmove_anchor and bool((np.rint(obs["move_refs"][:, 0]).astype(np.int64) == 1).any()):
                    jmove_anc = 1
            elif len(am) > 1:
                self.fallback_count += 1
                return int(self.model.predict(obs, action_masks=mask, deterministic=True)[0])
        if self.hand_moves and bool((obs["hmove_refs"][:, 0] > 0.5).any()):
            ahm, zhm = self._score_hmove_exact(obs, latent_pi)
            if len(ahm) == 1:
                override_a2 = int(ahm[0].item())
                override_z2 = float(zhm[0].item())
                if self.hmove_anchor and bool((np.rint(obs["hmove_refs"][:, 0]).astype(np.int64) == 1).any()):
                    hmove_anc = 1
            elif len(ahm) > 1:
                self.fallback_count += 1
                return int(self.model.predict(obs, action_masks=mask, deterministic=True)[0])

        # 3. Non-shop: B=1 C++ AMX action_net + slot_head + proven Higham Theorem 3.1 error bound
        hc = obs["hand_card"]
        if not (hc.dtype == np.float32 and hc.flags.c_contiguous):
            hc = np.ascontiguousarray(hc, dtype=np.float32)
        ec = obs["entity_counts"]
        if not (ec.dtype == np.float32 and ec.flags.c_contiguous):
            ec = np.ascontiguousarray(ec, dtype=np.float32)
        gb = g if (g.dtype == np.float32 and g.flags.c_contiguous) else np.ascontiguousarray(g, dtype=np.float32)
        v3 = obs["v3"]
        if not (v3.dtype == np.float32 and v3.flags.c_contiguous):
            v3 = np.ascontiguousarray(v3, dtype=np.float32)
        self.mk_u8[:] = mask

        self.lib.eval_nonshop_exact_amx(
            ctypes.byref(self.W),
            latent_pi.data_ptr(), hc.ctypes.data, ec.ctypes.data, gb.ctypes.data, v3.ctypes.data,
            m_cont[0].ctypes.data, m_cont[1].ctypes.data, m_cont[2].ctypes.data,
            m_cont[3].ctypes.data, m_cont[4].ctypes.data,
            self.mk_u8.ctypes.data,
            override_a, override_z, override_a2, override_z2, jmove_anc, hmove_anc,
            n_shop_ov,
            shop_ov_a_np.ctypes.data if shop_ov_a_np is not None else 0,
            shop_ov_z_np.ctypes.data if shop_ov_z_np is not None else 0,
            self.out_action.ctypes.data, self.out_margin.ctypes.data, self.out_err_bound.ctypes.data,
        )
        margin = float(self.out_margin[0])
        err_bound = float(self.out_err_bound[0])
        self.out_margins[0] = margin
        if margin <= 2.0 * err_bound + self.tie_margin:
            self.fallback_count += 1
            return int(self.model.predict(obs, action_masks=mask, deterministic=True)[0])
        return int(self.out_action[0])

    @staticmethod
    def _f32_c(arr: np.ndarray) -> np.ndarray:
        return arr if (arr.dtype == np.float32 and arr.flags.c_contiguous) else np.ascontiguousarray(arr, dtype=np.float32)

    def _fill_compact_joker_emb(self, dst: np.ndarray, off: int, obs: dict[str, np.ndarray]) -> None:
        dst[off : off + 64] = 0.0
        n_j = max(0, min(8, int(np.rint(float(obs["entity_counts"][1])))))
        if n_j > 0:
            jk = obs["joker"]
            emb = self.pi_key_emb_np
            nk = self.n_keys
            for c in range(n_j):
                kid = max(0, min(nk, int(np.rint(float(jk[c, 0]) * nk))))
                dst[off + c * 8 : off + (c + 1) * 8] = emb[kid]

    @th.no_grad()
    def _predict_one_fast_amx(self, obs: dict[str, np.ndarray], mask: np.ndarray,
                              m_cont: list[np.ndarray], g: np.ndarray) -> int:
        """Opt-in --fast-amx B=1 C++ AMX policy_net + shop_head / non-shop head with 1e-3 + pre-mask guard."""
        active_np = self.active_np
        for k, s, e, is_m in self.active_slices:
            arr = obs[k]
            active_np[s:e] = arr[:436] if is_m else arr.ravel()
        if self.compact_actor:
            self._fill_compact_joker_emb(active_np, self.pi_act_off, obs)
        ok = bool(self.lib.eval_trunk_fast_amx(
            ctypes.byref(self.T), active_np.ctypes.data, self.fast_latent_np.ctypes.data,
        ))
        if not ok:
            self.fallback_count += 1
            self.out_margins[0] = -1.0
            return int(self.model.predict(obs, action_masks=mask, deterministic=True)[0])

        self.mk_u8[:] = mask
        gb = self._f32_c(g)
        ec = self._f32_c(obs["entity_counts"])
        is_tarot_sub = self.tarot_steps and float(obs["tarot_pending"][0]) > 0.5
        is_mv_sub = (not is_tarot_sub) and (
            (self.joker_moves and float(obs["pending"][0]) <= 0.5)
            or (self.hand_moves and float(obs["hand_pending"][0]) <= 0.5)
        )
        if is_mv_sub:
            lat_t = th.from_numpy(self.fast_latent_np).unsqueeze(0)
            self.out_margins[0] = 1e9
            return self._predict_substep_exact(obs, mask, lat_t, extra_margin=self.fast_amx_margin)
        if is_tarot_sub or g[3] > 0.5 or g[4] > 0.5:
            has_shop_mv = (
                (self.joker_moves and bool((obs["move_refs"][:, 0] > 0.5).any()))
                or (self.hand_moves and bool((obs["hmove_refs"][:, 0] > 0.5).any()))
            )
            # The C++ shop head has no copier facts, so a decision that has any goes to the exact path.
            has_copier = self.copier_facts and bool(np.isin(obs["shop_base"][:, shop_view.KEY], v3_copier.table()[1:]).any())
            if has_copier or ((not is_tarot_sub) and has_shop_mv):
                lat_t = th.from_numpy(self.fast_latent_np).unsqueeze(0)
                self.out_margins[0] = 1e9
                return self._predict_shop_exact(obs, mask, lat_t, extra_margin=self.fast_amx_margin)
            jk = self._f32_c(obs["joker"])
            co = self._f32_c(obs["consumable"])
            si = self._f32_c(obs["shop_item"])
            sb = self._f32_c(obs["shop_base"])
            sc = self._f32_c(obs["shop_cards"])
            sr = self._f32_c(obs["shop_refs"])
            self.lib.eval_shop_fast_amx(
                ctypes.byref(self.S),
                self.fast_latent_np.ctypes.data, gb.ctypes.data, jk.ctypes.data, co.ctypes.data,
                ec.ctypes.data, si.ctypes.data, sb.ctypes.data, sc.ctypes.data, sr.ctypes.data,
                self.mk_u8.ctypes.data,
                self.out_action.ctypes.data, self.out_margin.ctypes.data, self.out_err_bound.ctypes.data,
            )
            margin = float(self.out_margin[0])
            guard = float(self.out_err_bound[0])
            self.out_margins[0] = margin
            if margin <= max(self.fast_amx_margin, guard):
                self.fallback_count += 1
                return int(self.model.predict(obs, action_masks=mask, deterministic=True)[0])
            return int(self.out_action[0])
        n_shop_ov = 0
        shop_ov_a_np = None
        shop_ov_z_np = None
        lat_t = None
        if self.tarot_steps and bool((obs["shop_refs"][:, 0] > 0.5).any()):
            lat_t = th.from_numpy(self.fast_latent_np).unsqueeze(0)
            sa_np, sz_t = self._score_shop_rows_exact(obs, lat_t)
            n_shop_ov = len(sa_np)
            if n_shop_ov > 0:
                shop_ov_a_np = np.ascontiguousarray(sa_np, dtype=np.int32)
                shop_ov_z_np = np.ascontiguousarray(sz_t.numpy(), dtype=np.float32)

        override_a = -1
        override_z = 0.0
        override_a2 = -1
        override_z2 = 0.0
        jmove_anc = 0
        hmove_anc = 0
        if self.joker_moves and bool((obs["move_refs"][:, 0] > 0.5).any()):
            if lat_t is None:
                lat_t = th.from_numpy(self.fast_latent_np).unsqueeze(0)
            am, zm = self._score_move_exact(obs, lat_t)
            if len(am) == 1:
                override_a = int(am[0].item())
                override_z = float(zm[0].item())
                if self.jmove_anchor and bool((np.rint(obs["move_refs"][:, 0]).astype(np.int64) == 1).any()):
                    jmove_anc = 1
            elif len(am) > 1:
                self.fallback_count += 1
                return int(self.model.predict(obs, action_masks=mask, deterministic=True)[0])
        if self.hand_moves and bool((obs["hmove_refs"][:, 0] > 0.5).any()):
            if lat_t is None:
                lat_t = th.from_numpy(self.fast_latent_np).unsqueeze(0)
            ahm, zhm = self._score_hmove_exact(obs, lat_t)
            if len(ahm) == 1:
                override_a2 = int(ahm[0].item())
                override_z2 = float(zhm[0].item())
                if self.hmove_anchor and bool((np.rint(obs["hmove_refs"][:, 0]).astype(np.int64) == 1).any()):
                    hmove_anc = 1
            elif len(ahm) > 1:
                self.fallback_count += 1
                return int(self.model.predict(obs, action_masks=mask, deterministic=True)[0])

        hc = self._f32_c(obs["hand_card"])
        v3 = self._f32_c(obs["v3"])
        self.lib.eval_nonshop_exact_amx(
            ctypes.byref(self.W),
            self.fast_latent_np.ctypes.data, hc.ctypes.data, ec.ctypes.data, gb.ctypes.data, v3.ctypes.data,
            m_cont[0].ctypes.data, m_cont[1].ctypes.data, m_cont[2].ctypes.data,
            m_cont[3].ctypes.data, m_cont[4].ctypes.data,
            self.mk_u8.ctypes.data,
            override_a, override_z, override_a2, override_z2, jmove_anc, hmove_anc,
            n_shop_ov,
            shop_ov_a_np.ctypes.data if shop_ov_a_np is not None else 0,
            shop_ov_z_np.ctypes.data if shop_ov_z_np is not None else 0,
            self.out_action.ctypes.data, self.out_margin.ctypes.data, self.out_err_bound.ctypes.data,
        )
        margin = float(self.out_margin[0])
        err_bound = float(self.out_err_bound[0])
        self.out_margins[0] = margin
        if margin <= max(self.fast_amx_margin, 2.0 * err_bound + self.tie_margin):
            self.fallback_count += 1
            return int(self.model.predict(obs, action_masks=mask, deterministic=True)[0])
        return int(self.out_action[0])

    def predict_batch(self, obs_list: list[dict[str, np.ndarray]], masks_list: list[np.ndarray]) -> list[int]:
        """Batch-size-invariant prediction: identical result for any batch size B >= 1."""
        B = len(obs_list)
        if B > len(self.out_margins):
            self.out_margins = np.empty(B, dtype=np.float32)
        acts: list[int] = []
        margins: list[float] = []
        for obs, mask in zip(obs_list, masks_list):
            acts.append(self.predict_one(obs, mask))
            margins.append(float(self.out_margins[0]))
        for i, m in enumerate(margins):
            self.out_margins[i] = m
        return acts


# ------------------------------------------------------------------------------------------------
# Fast lazy snapshot decoder + lazy action_table RunFace subclass (never touches native_eval.py)
# ------------------------------------------------------------------------------------------------
class _LazyAreasDict(dict):
    __slots__ = ("_parent",)

    def __init__(self, initial: dict, parent: _LazySnapDict) -> None:
        super().__init__(initial)
        self._parent = parent

    def __missing__(self, key: str) -> Any:
        if key not in _KEPT_AREAS and not self._parent._expanded:
            self._parent._expand()
            if key in self:
                return super().__getitem__(key)
        raise KeyError(key)

    def get(self, key: str, default: Any = None) -> Any:
        if key not in self and key not in _KEPT_AREAS and not self._parent._expanded:
            self._parent._expand()
        return super().get(key, default)

    def __contains__(self, key: object) -> bool:
        if super().__contains__(key):
            return True
        if isinstance(key, str) and key not in _KEPT_AREAS and not self._parent._expanded:
            self._parent._expand()
            return super().__contains__(key)
        return False

    def __iter__(self):
        if not self._parent._expanded:
            self._parent._expand()
        return super().__iter__()

    def __bool__(self) -> bool:
        if super().__len__() > 0:
            return True
        if not self._parent._expanded:
            self._parent._expand()
        return super().__len__() > 0

    def __len__(self) -> int:
        if not self._parent._expanded:
            self._parent._expand()
        return super().__len__()

    def keys(self):
        if not self._parent._expanded:
            self._parent._expand()
        return super().keys()

    def items(self):
        if not self._parent._expanded:
            self._parent._expand()
        return super().items()

    def values(self):
        if not self._parent._expanded:
            self._parent._expand()
        return super().values()

    def __eq__(self, other: object) -> bool:
        if not self._parent._expanded:
            self._parent._expand()
        return super().__eq__(other)


class _LazySnapDict(dict):
    """Snapshot dict populated from the fast C++-stripped JSON; expands from raw JSON on any stripped key access."""

    __slots__ = ("_raw", "_expanded")

    def __init__(self, initial: dict, raw: str) -> None:
        super().__init__(initial)
        self._raw = raw
        self._expanded = False
        if "areas" in self and isinstance(self["areas"], dict):
            self["areas"] = _LazyAreasDict(self["areas"], self)

    def _expand(self) -> None:
        if self._expanded:
            return
        self._expanded = True
        raw = self._raw
        self._raw = ""
        full = json.loads(raw)
        if '"$f"' in raw:
            full = ne.from_json(full)
        areas = full.pop("areas", None)
        super().update(full)
        if isinstance(areas, dict):
            cur = super().get("areas")
            if isinstance(cur, _LazyAreasDict):
                dict.update(cur, areas)
            else:
                super().__setitem__("areas", areas)

    def __missing__(self, key: str) -> Any:
        if key not in _KEPT_TOP and not self._expanded:
            self._expand()
            if key in self:
                return super().__getitem__(key)
        raise KeyError(key)

    def get(self, key: str, default: Any = None) -> Any:
        if key not in self and key not in _KEPT_TOP and not self._expanded:
            self._expand()
        return super().get(key, default)

    def __contains__(self, key: object) -> bool:
        if super().__contains__(key):
            return True
        if isinstance(key, str) and key not in _KEPT_TOP and not self._expanded:
            self._expand()
            return super().__contains__(key)
        return False

    def __iter__(self):
        if not self._expanded:
            self._expand()
        return super().__iter__()

    def __bool__(self) -> bool:
        if super().__len__() > 0:
            return True
        if not self._expanded:
            self._expand()
        return super().__len__() > 0

    def __len__(self) -> int:
        if not self._expanded:
            self._expand()
        return super().__len__()

    def keys(self):
        if not self._expanded:
            self._expand()
        return super().keys()

    def items(self):
        if not self._expanded:
            self._expand()
        return super().items()

    def values(self):
        if not self._expanded:
            self._expand()
        return super().values()

    def __eq__(self, other: object) -> bool:
        if not self._expanded:
            self._expand()
        return super().__eq__(other)


class _FastFaceGame:
    """Drop-in replacement for `native_eval.FaceGame` with C++ JSON stripping + per-env state memo."""

    __slots__ = ("_n", "_cache", "_memo_state", "_memo_dict", "_lib", "_buf")

    def __init__(self, native: Any, cache: Any) -> None:
        self._n = native
        self._cache = cache
        self._memo_state = None
        self._memo_dict = None
        self._lib = _load_eval_lib()
        self._buf = ctypes.create_string_buffer(65536)

    def to_dict(self) -> dict[str, Any]:
        st = self._cache.state
        if self._memo_state is st and self._memo_dict is not None:
            return self._memo_dict
        s = self._n.snapshot()
        lib = self._lib
        if lib is not None:
            b = s.encode("utf-8")
            n = len(b)
            if n > len(self._buf):
                self._buf = ctypes.create_string_buffer(n + 16384)
            has_f = ctypes.c_int32(0)
            out_len = lib.strip_snapshot_json(b, n, self._buf, len(self._buf), ctypes.byref(has_f))
            if out_len > 0:
                obj = json.loads(ctypes.string_at(self._buf, out_len))
                if has_f.value:
                    obj = ne.from_json(obj)
                d: dict[str, Any] = _LazySnapDict(obj, s)
                self._memo_state = st
                self._memo_dict = d
                return d
        obj = json.loads(s)
        if '"$f"' in s:
            obj = ne.from_json(obj)
        self._memo_state = st
        self._memo_dict = obj
        return obj

    def view(self, name: str) -> Any:
        if name != "last_score":
            raise KeyError(f"the native face has only view('last_score'), not {name!r}")
        return self.to_dict()["sim"]["last_score"]

    def state_hash(self) -> str:
        return self._n.state_hash()


class _LazyActionTable:
    """Lazy view over `native.table_tuples()`: constructs `FactoredAction` only for indexed entries."""

    __slots__ = ("_raw", "_cache")

    def __init__(self, raw: list) -> None:
        self._raw = raw
        self._cache: dict[int, ne.FactoredAction] = {}

    def __len__(self) -> int:
        return len(self._raw)

    def __getitem__(self, idx: int) -> ne.FactoredAction:
        fa = self._cache.get(idx)
        if fa is None:
            t, e, c = self._raw[idx]
            fa = ne.FactoredAction(int(t), e, None if c is None else tuple(c))
            self._cache[idx] = fa
        return fa

    def __iter__(self):
        for i in range(len(self._raw)):
            yield self[i]


class FastRunFace(ne.RunFace):
    """`native_eval.RunFace` subclass using `_FastFaceGame` and `_LazyActionTable`."""

    def __init__(self, env) -> None:
        super().__init__(env)
        self.cache.game = _FastFaceGame(self.native, self.cache)

    @property
    def action_table(self):
        if self._table is None:
            self._table = _LazyActionTable(self.native.table_tuples())
        return self._table


def make_fast_env(seed_prefix: str = "EVAL", **flags) -> FastRunFace:
    """Drop-in fast equivalent of `native_eval.make_env(**flags)`."""
    from native_env import NativeEnv
    return FastRunFace(NativeEnv(seed_prefix=seed_prefix, **flags))
