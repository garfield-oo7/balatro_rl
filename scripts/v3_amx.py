"""Apple Silicon (M5 Pro) Tier 2 exact-float32 AMX rollout actor for V3Policy training.

Builds `scripts/v3_amx.cpp` on demand via Apple clang++ (`-O3 -mcpu=native -framework Accelerate`) into a
content-hashed cache file under `~/.cache/balatro_rl/` (atomic `os.replace`, safe under concurrent 3-copy launches,
zero untracked files in the repository, zero edits to any Python venv).

Strict invariants:
- Exact float32 rollout math (Actor sparse LN+MLP, Critic LN+MLP, action_net, slot_head, masked categorical).
- Draws sampling uniforms from PyTorch's CPU RNG (`torch.rand`) so `v3_train` resume bundles replay bit-for-bit.
- `float_to_u8_exact` converts `shop_refs` float32 -> uint8 in-place with zero temporary allocations.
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
        ("pi_lin1_w_act", ctypes.c_void_p), ("pi_lin1_b_eff", ctypes.c_void_p), ("pi_wz_gamma", ctypes.c_void_p),
        ("pi_lin2_w", ctypes.c_void_p), ("pi_lin2_b", ctypes.c_void_p),
        ("vf_key_emb", ctypes.c_void_p), ("vf_ln_w", ctypes.c_void_p), ("vf_ln_b", ctypes.c_void_p),
        ("vf_lin1_w", ctypes.c_void_p), ("vf_lin1_b", ctypes.c_void_p),
        ("vf_lin2_w", ctypes.c_void_p), ("vf_lin2_b", ctypes.c_void_p),
        ("val_w", ctypes.c_void_p), ("val_b", ctypes.c_float),
        ("act_w", ctypes.c_void_p), ("act_b", ctypes.c_void_p), ("menu_w", ctypes.c_void_p),
        ("s_w_sum", ctypes.c_void_p), ("s_w_max_T", ctypes.c_void_p),
        ("s_w_smk", ctypes.c_void_p), ("s_w_kept", ctypes.c_void_p),
        ("s_w_menu_T", ctypes.c_void_p), ("s_w_lat", ctypes.c_void_p),
        ("s_lay_proj", ctypes.c_void_p), ("s_w2", ctypes.c_void_p), ("s_b2", ctypes.c_float),
        ("card_idx", ctypes.c_void_p), ("card_cnt", ctypes.c_void_p), ("lay_nslots", ctypes.c_void_p),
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
    tag = hashlib.sha256(src_bytes).hexdigest()[:12]
    cdir = _cache_dir()
    cdir.mkdir(parents=True, exist_ok=True)
    so_path = cdir / f"v3_amx_{tag}.dylib"
    if not so_path.is_file():
        tmp_path = cdir / f"v3_amx_{tag}.{os.getpid()}.tmp.dylib"
        try:
            subprocess.run(
                [
                    clang, "-O3", "-mcpu=native", "-ffp-contract=fast",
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
        lib.rollout_forward_amx.argtypes = [
            ctypes.POINTER(_ActorWeightsC), ctypes.c_int,
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int,
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
            ctypes.c_int, ctypes.c_int,
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
        ]
        lib.rollout_forward_amx.restype = None
        lib.masked_sample_only.argtypes = [
            ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
        ]
        lib.masked_sample_only.restype = None
        lib.float_to_u8_exact.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int64]
        lib.float_to_u8_exact.restype = ctypes.c_int
        return lib
    except OSError:
        return None


def amx_actor_available() -> bool:
    """True when the Apple Silicon Accelerate AMX rollout shared library is compiled and loadable."""
    return _load_amx_lib() is not None


def float_to_u8_exact(src: np.ndarray, dst: np.ndarray) -> bool:
    """Zero-allocation exact float32->uint8 conversion into `dst`; returns False if any value is non-integer/out-of-range."""
    if src.shape != dst.shape:
        raise ValueError(f"float_to_u8_exact shape mismatch: src {src.shape} != dst {dst.shape}")
    lib = _load_amx_lib()
    if lib is not None and src.dtype == np.float32 and dst.dtype == np.uint8 and src.flags.c_contiguous and dst.flags.c_contiguous:
        return bool(lib.float_to_u8_exact(src.ctypes.data, dst.ctypes.data, int(src.size)))
    u8 = src.astype(np.uint8)
    if np.array_equal(u8.astype(np.float32), src):
        dst[...] = u8
        return True
    return False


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
    ):
        return False
    for mk in policy.menu_keys:
        if tuple(sp[mk].shape) != (2304,):
            return False
    vf_emb = policy.vf_features_extractor.vf_key_emb
    if vf_emb.embedding_dim != 8 or vf_emb.num_embeddings != policy.n_keys + 1:
        return False
    d_vf_flat = sum(int(np.prod(sp[k].shape)) for k in policy.vf_features_extractor.flat_keys)
    if vnet[0].normalized_shape != (d_vf_flat + 128 + 8,):
        return False
    return True


class AMXRolloutActor:
    """Single-call Apple AMX + Accelerate + GCD exact-float32 rollout actor (`no_grad`).

    Draws uniform samples from PyTorch's CPU RNG (`th.rand`) so `v3_train` resume bundles replay bit-for-bit.
    Never used by evaluation (`model.predict` / `v3_eval.py`).
    """

    def __init__(self, pol: v3_policy.V3Policy, use_gcd: int | None = None) -> None:
        lib = _load_amx_lib()
        if lib is None:
            raise RuntimeError("v3_amx native library is unavailable on this host")
        self.pol = pol
        self.lib = lib
        if use_gcd is None:
            use_gcd = 0 if os.environ.get("BALATRO_AMX_GCD", "1") in ("", "0", "false", "False") else 1
        self.use_gcd = int(use_gcd)
        self.act_idx, self.zero_idx = v3_mps.active_zero_column_indices(pol)
        self.pi_keys = pol.pi_features_extractor._keys
        self.menu_keys = pol.menu_keys
        self.menu_set = set(self.menu_keys)
        self.flat_vf_keys = pol.vf_features_extractor.flat_keys
        self.n_keys = pol.n_keys
        self.d_pi = pol.pi_features_extractor.features_dim
        self.d_vf_flat = sum(int(np.prod(pol.observation_space.spaces[k].shape)) for k in self.flat_vf_keys)
        self.arange8 = th.arange(8)

        _, kind = slot_head.layout_tables()
        card_idx, sel_cnt, _ = slot_head._fast_layout_tables()
        lay_static, _ = slot_head._dense_preproj_tables()
        self.card_idx_u8 = card_idx.to(th.uint8).contiguous()
        self.card_cnt_u8 = sel_cnt.squeeze(-1).to(th.uint8).contiguous()
        self.lay_static = lay_static.contiguous()
        self.lay_nslots = (kind > 0).sum(dim=1).to(th.int32).contiguous()

        self.pi_slices: list[tuple[str, int, int, bool]] = []
        off = 0
        for k in self.pi_keys:
            w = slot_head.N_SLOTS if k in self.menu_set else int(np.prod(pol.observation_space.spaces[k].shape))
            self.pi_slices.append((k, off, off + w, k in self.menu_set))
            off += w
        self.vf_slices: list[tuple[str, int, int]] = []
        off = 0
        for k in self.flat_vf_keys:
            w = int(np.prod(pol.observation_space.spaces[k].shape))
            self.vf_slices.append((k, off, off + w))
            off += w

        self._cap = 0
        self._ensure_cap(16)
        self._keepalive: list[th.Tensor] = []
        self.W = _ActorWeightsC()
        self.refresh_weights()

    def _ensure_cap(self, B: int) -> None:
        if B <= self._cap:
            return
        cap = max(16, B)
        self._cap = cap
        self.x_pi_buf = np.empty((cap, len(self.act_idx)), dtype=np.float32)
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

        ln_w_act = ln0.weight[self.act_idx].contiguous()
        ln_b_act = ln0.bias[self.act_idx].contiguous()
        lin_w_act = lin1.weight[:, self.act_idx].contiguous()
        lin_w_zero = lin1.weight[:, self.zero_idx]
        wz_gamma = (lin_w_zero @ ln0.weight[self.zero_idx]).contiguous()
        lin_b_eff = (lin1.bias + lin_w_zero @ ln0.bias[self.zero_idx]).contiguous()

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

        pi_lin2_w = lin2.weight.contiguous()
        pi_lin2_b = lin2.bias.contiguous()
        vf_key_emb = pol.vf_features_extractor.vf_key_emb.weight.contiguous()
        vf_ln_w = vln0.weight.contiguous()
        vf_ln_b = vln0.bias.contiguous()
        vf_lin1_w = vlin1.weight.contiguous()
        vf_lin1_b = vlin1.bias.contiguous()
        vf_lin2_w = vlin2.weight.contiguous()
        vf_lin2_b = vlin2.bias.contiguous()
        val_w = pol.value_net.weight.reshape(-1).contiguous()
        act_w = pol.action_net.weight.contiguous()
        act_b = pol.action_net.bias.contiguous()
        menu_w = pol.menu_weights.contiguous()

        self._keepalive = [
            ln_w_act, ln_b_act, lin_w_act, lin_b_eff, wz_gamma, pi_lin2_w, pi_lin2_b,
            vf_key_emb, vf_ln_w, vf_ln_b, vf_lin1_w, vf_lin1_b, vf_lin2_w, vf_lin2_b, val_w,
            act_w, act_b, menu_w, s_w_sum, s_w_max_T, s_w_smk, s_w_kept, s_w_menu_T, s_w_lat,
            s_lay_proj, s_w2, self.card_idx_u8, self.card_cnt_u8, self.lay_nslots,
        ]
        W = self.W
        W.d_pi = self.d_pi
        W.d_pi_act = len(self.act_idx)
        W.d_vf = int(vln0.normalized_shape[0])
        W.d_vf_flat = self.d_vf_flat
        W.n_actions = 2304
        W.n_keys = self.n_keys
        W.pi_ln_eps = float(ln0.eps)
        W.vf_ln_eps = float(vln0.eps)
        W.pi_ln_w_act = ln_w_act.data_ptr()
        W.pi_ln_b_act = ln_b_act.data_ptr()
        W.pi_lin1_w_act = lin_w_act.data_ptr()
        W.pi_lin1_b_eff = lin_b_eff.data_ptr()
        W.pi_wz_gamma = wz_gamma.data_ptr()
        W.pi_lin2_w = pi_lin2_w.data_ptr()
        W.pi_lin2_b = pi_lin2_b.data_ptr()
        W.vf_key_emb = vf_key_emb.data_ptr()
        W.vf_ln_w = vf_ln_w.data_ptr()
        W.vf_ln_b = vf_ln_b.data_ptr()
        W.vf_lin1_w = vf_lin1_w.data_ptr()
        W.vf_lin1_b = vf_lin1_b.data_ptr()
        W.vf_lin2_w = vf_lin2_w.data_ptr()
        W.vf_lin2_b = vf_lin2_b.data_ptr()
        W.val_w = val_w.data_ptr()
        W.val_b = float(pol.value_net.bias.item())
        W.act_w = act_w.data_ptr()
        W.act_b = act_b.data_ptr()
        W.menu_w = menu_w.data_ptr()
        W.s_w_sum = s_w_sum.data_ptr()
        W.s_w_max_T = s_w_max_T.data_ptr()
        W.s_w_smk = s_w_smk.data_ptr()
        W.s_w_kept = s_w_kept.data_ptr()
        W.s_w_menu_T = s_w_menu_T.data_ptr()
        W.s_w_lat = s_w_lat.data_ptr()
        W.s_lay_proj = s_lay_proj.data_ptr()
        W.s_w2 = s_w2.data_ptr()
        W.s_b2 = float(pol.slot_head[2].bias.item())
        W.card_idx = self.card_idx_u8.data_ptr()
        W.card_cnt = self.card_cnt_u8.data_ptr()
        W.lay_nslots = self.lay_nslots.data_ptr()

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

    @th.no_grad()
    def forward_rollout(
        self, obs_np: dict[str, np.ndarray], masks_np: np.ndarray
    ) -> tuple[th.Tensor, th.Tensor, th.Tensor]:
        g_arr = np.ascontiguousarray(obs_np["global"], dtype=np.float32)
        if g_arr.ndim != 2 or g_arr.shape[1] != 235:
            raise ValueError(f"AMXRolloutActor expected obs['global'] shape (B, 235), got {g_arr.shape}")
        B = g_arr.shape[0]
        if B == 0:
            return th.empty(0, dtype=th.int64), th.empty((0, 1), dtype=th.float32), th.empty(0, dtype=th.float32)
        self._ensure_cap(B)

        jk_arr = np.ascontiguousarray(obs_np["joker"], dtype=np.float32)
        ec_arr = np.ascontiguousarray(obs_np["entity_counts"], dtype=np.float32)
        hc_arr = np.ascontiguousarray(obs_np["hand_card"], dtype=np.float32)
        v3_arr = np.ascontiguousarray(obs_np["v3"], dtype=np.float32)
        m_arrs = [np.ascontiguousarray(obs_np[k], dtype=np.float32) for k in self.menu_keys]
        mk_u8 = np.ascontiguousarray(masks_np, dtype=np.uint8)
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

        shop_mask = (g_arr[:, v3_policy.G_PHASE_SHOP] > 0.5) | (g_arr[:, v3_policy.G_PHASE_PACK] > 0.5)
        any_shop = int(shop_mask.any())

        # Always draw from PyTorch CPU RNG once per call so resume bundles replay bit-for-bit.
        u_rand_t = th.rand(B, dtype=th.float32)
        u_rand_ptr = u_rand_t.data_ptr()

        sh_tot_ptr = 0
        sh_top_ptr = 0
        obs_t = None
        b_sh = a_sh = rows_sh = None
        if any_shop:
            obs_t = {k: th.from_numpy(np.ascontiguousarray(v)) for k, v in obs_np.items()}
            b_sh, a_sh, rows_sh = v3_policy.shop_rows(obs_t)
            vf_ext = self.pol.vf_features_extractor
            h_sh = F.silu(vf_ext.vf_shop_row(v3_policy.key_inputs(rows_sh, vf_ext.vf_key_emb)))
            zero = h_sh.new_zeros(B, v3_policy.VF_ROW)
            sh_tot_t = zero.index_add(0, b_sh, h_sh).contiguous()
            sh_top_t = zero.scatter_reduce(0, b_sh.unsqueeze(1).expand_as(h_sh), h_sh, "amax", include_self=False).contiguous()
            sh_tot_ptr = sh_tot_t.data_ptr()
            sh_top_ptr = sh_top_t.data_ptr()

        self.lib.rollout_forward_amx(
            ctypes.byref(self.W), B,
            x_pi.ctypes.data, vf_flat.ctypes.data, sh_tot_ptr, sh_top_ptr,
            jk_arr.ctypes.data, ec_arr.ctypes.data, hc_arr.ctypes.data,
            m_arrs[0].ctypes.data, m_arrs[1].ctypes.data, m_arrs[2].ctypes.data,
            m_arrs[3].ctypes.data, m_arrs[4].ctypes.data, menu_stride,
            g_arr.ctypes.data, v3_arr.ctypes.data, mk_u8.ctypes.data, u_rand_ptr,
            any_shop, self.use_gcd,
            self.out_values.ctypes.data, self.out_latent.ctypes.data, self.out_logits.ctypes.data,
            self.out_actions.ctypes.data, self.out_lp.ctypes.data,
        )

        if any_shop:
            latent_t = th.from_numpy(self.out_latent[:B])
            ctx = self.pol.shop_context(obs_t, latent_t)
            z = self.pol.score_rows(rows_sh, ctx[b_sh])
            logits_t = th.from_numpy(self.out_logits[:B])
            shop_t = th.from_numpy(shop_mask)
            logits_t = th.where(shop_t.unsqueeze(1), -1e8, logits_t).index_put((b_sh, a_sh), z).contiguous()
            self.lib.masked_sample_only(
                B, logits_t.data_ptr(), mk_u8.ctypes.data, u_rand_ptr,
                self.out_actions.ctypes.data, self.out_lp.ctypes.data,
            )

        return (
            th.from_numpy(self.out_actions[:B].copy()),
            th.from_numpy(self.out_values[:B].copy()).unsqueeze(1),
            th.from_numpy(self.out_lp[:B].copy()),
        )

