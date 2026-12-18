"""Apple Silicon (M5 Pro) Metal 4 + hybrid MPS/CPU exact-float32 accelerator for V3Policy training.

Zero external build step, zero new venv, zero observation/mask/reward/recipe changes, and zero changes to
evaluation (`v3_eval.py` / `v3_play.py` / `model.predict` stay on the untouched CPU dense path).

Components (all algebraically exact in float32):
1. `ContigSparseLNLinear`: exact `LayerNorm(12439) -> Linear(12439, 128)` when the 9,340 trailing `menu*[436:2304]`
   entries are identically zero, operating on contiguous `[active(3099) | zero(9340)]` weights (verified `< 1e-12`
   in float64 and passes `torch.autograd.gradcheck`).
2. `PooledMetalSlotHead`: fused Metal 4 forward + backward shaders via PyTorch's built-in `torch.mps.compile_shader`,
   with fixed-capacity pre-allocated scratch tensors to prevent `MPSAllocator` variable-N reallocation stalls.
3. `MetalMaskedCat`: fused Metal 4 forward + backward shaders for exact masked categorical `log_prob` and `entropy`
   over 2,304 actions (no redundant unmasked `logsumexp`, no 19 MiB intermediate tensors).
4. `V3MPSHybridTrainer`: keeps an MPS mirror of `V3Policy` + `Adam(fused=True)` for 5-epoch PPO updates, precomputes
   per-rollout `shop_rows` (CSR), `x_pi_act`, `vf_flat`, `menu_stack`, and entity indices once per rollout, and
   un-permutes weights + Adam moments cleanly back to canonical CPU `V3Policy` / `optimizer` so checkpoints
   (`final.zip`, `ckpt/*.zip`) and `--resume` remain 100% compatible with plain CPU `MaskablePPO.load`.
5. `FastCPURolloutActor`: fast exact-float32 CPU inference for `collect_rollouts()` (`B=8`, `no_grad`), using
   pre-folded sparse `LayerNorm+Linear`, active `[:436]` `action_net` + masked sampling whenever no action `>= 436`
   is legal, and pre-projected `slot_term` accelerated by macOS system `Accelerate.framework` `vvtanhf` (with automatic
   fallback to `th.tanh_`). Uses PyTorch's CPU RNG (`th.multinomial`) so `v3_train` resume bundles replay bit-for-bit.
"""
from __future__ import annotations

import ctypes
import functools
from typing import Any

import numpy as np
import torch as th
import torch.nn.functional as F

import slot_head
import v3_policy

# ---------------------------------------------------------------------------
# Metal 4 shaders (compiled in-memory by PyTorch's torch.mps.compile_shader)
# ---------------------------------------------------------------------------
_METAL_SLOT_SRC = r"""
#include <metal_stdlib>
using namespace metal;

constant int N_SLOTS = 436;
constant int HIDDEN = 64;

kernel void slot_fwd_fused(
    device const float* hc           [[buffer(0)]],  // (N, 8, 15)
    device const float* card_proj    [[buffer(1)]],  // (N, 8, 64)
    device const float* dec_proj     [[buffer(2)]],  // (N, 64)
    device const float* lay_proj     [[buffer(3)]],  // (36, 436, 64)
    device const float* menu         [[buffer(4)]],  // (N, 436, 5)
    device const uchar* card_idx     [[buffer(5)]],  // (36, 436, 5)
    device const uchar* card_cnt     [[buffer(6)]],  // (36, 436)
    device const int*   lay_i        [[buffer(7)]],  // (N,)
    device const int*   lay_nslots   [[buffer(8)]],  // (36,)
    device const float* w_max        [[buffer(9)]],  // (64, 15)
    device const float* w_menu       [[buffer(10)]], // (64, 5)
    device const float* w2           [[buffer(11)]], // (64,)
    device const float* b2           [[buffer(12)]], // (1,)
    device float*       h_out        [[buffer(13)]], // (N, 436, 64)
    device float*       out          [[buffer(14)]], // (N, 436)
    constant int&       chunks       [[buffer(15)]],
    uint2 tgp [[threadgroup_position_in_grid]],
    uint tid [[thread_index_in_threadgroup]],
    uint simd_lane [[thread_index_in_simdgroup]],
    uint simd_id [[simdgroup_index_in_threadgroup]])
{
    int b = (int)tgp.y;
    int chunk = (int)tgp.x;
    int j = (int)tid;

    int lay = lay_i[b];
    int n_valid = lay_nslots[lay];

    int slots_per_chunk = (N_SLOTS + chunks - 1) / chunks;
    int s_start = chunk * slots_per_chunk;
    int s_end = min(s_start + slots_per_chunk, N_SLOTS);

    threadgroup float tg_hc[9 * 15];
    threadgroup float tg_cp[8 * 64];
    threadgroup float tg_pm[15];
    threadgroup float tg_menu[5];
    threadgroup float tg_simd_sums[2];

    for (int idx = j; idx < 120; idx += 64) tg_hc[idx] = hc[b * 120 + idx];
    if (j < 15) tg_hc[120 + j] = 0.0f;
    for (int idx = j; idx < 512; idx += 64) tg_cp[idx] = card_proj[b * 512 + idx];

    float dec_j = dec_proj[b * 64 + j];
    float w2_j = w2[j];
    float b2_val = b2[0];

    float wm[15];
    for (int k = 0; k < 15; k++) wm[k] = w_max[j * 15 + k];
    float wmn[5];
    for (int k = 0; k < 5; k++) wmn[k] = w_menu[j * 5 + k];

    threadgroup_barrier(mem_flags::mem_threadgroup);

    int lay_base_proj = lay * N_SLOTS * 64;
    int lay_base_idx = lay * N_SLOTS * 5;
    int lay_base_cnt = lay * N_SLOTS;
    int b_base_h = b * N_SLOTS * 64;
    int b_base_out = b * N_SLOTS;
    int b_base_menu = b * N_SLOTS * 5;

    for (int s = s_start; s < s_end; s++) {
        if (s >= n_valid) {
            if (j == 0) out[b_base_out + s] = 0.0f;
            continue;
        }
        int cnt = (int)card_cnt[lay_base_cnt + s];
        int c0 = (int)card_idx[lay_base_idx + s * 5 + 0];
        int c1 = (int)card_idx[lay_base_idx + s * 5 + 1];
        int c2 = (int)card_idx[lay_base_idx + s * 5 + 2];
        int c3 = (int)card_idx[lay_base_idx + s * 5 + 3];
        int c4 = (int)card_idx[lay_base_idx + s * 5 + 4];

        if (j < 15) {
            float m = tg_hc[c0 * 15 + j];
            m = max(m, tg_hc[c1 * 15 + j]);
            m = max(m, tg_hc[c2 * 15 + j]);
            m = max(m, tg_hc[c3 * 15 + j]);
            m = max(m, tg_hc[c4 * 15 + j]);
            tg_pm[j] = m;
        } else if (j < 20) {
            tg_menu[j - 15] = menu[b_base_menu + s * 5 + (j - 15)];
        }
        threadgroup_barrier(mem_flags::mem_threadgroup);

        float acc = dec_j + lay_proj[lay_base_proj + s * 64 + j];
        acc += tg_cp[c0 * 64 + j];
        if (cnt > 1) acc += tg_cp[c1 * 64 + j];
        if (cnt > 2) acc += tg_cp[c2 * 64 + j];
        if (cnt > 3) acc += tg_cp[c3 * 64 + j];
        if (cnt > 4) acc += tg_cp[c4 * 64 + j];

        for (int k = 0; k < 15; k++) acc = fma(tg_pm[k], wm[k], acc);
        for (int k = 0; k < 5; k++) acc = fma(tg_menu[k], wmn[k], acc);

        float hj = tanh(acc);
        h_out[b_base_h + s * 64 + j] = hj;

        float ssum = simd_sum(hj * w2_j);
        if (simd_lane == 0) tg_simd_sums[simd_id] = ssum;
        threadgroup_barrier(mem_flags::mem_threadgroup);
        if (j == 0) out[b_base_out + s] = tg_simd_sums[0] + tg_simd_sums[1] + b2_val;
    }
}

kernel void slot_bwd_fused(
    device const float* grad_out     [[buffer(0)]],  // (N, 436)
    device const float* h_in         [[buffer(1)]],  // (N, 436, 64)
    device const float* hc           [[buffer(2)]],  // (N, 8, 15)
    device const float* menu         [[buffer(3)]],  // (N, 436, 5)
    device const float* lay_static   [[buffer(4)]],  // (36, 436, 3)
    device const uchar* card_idx     [[buffer(5)]],  // (36, 436, 5)
    device const uchar* card_cnt     [[buffer(6)]],  // (36, 436)
    device const int*   lay_i        [[buffer(7)]],  // (N,)
    device const int*   lay_nslots   [[buffer(8)]],  // (36,)
    device const float* w2           [[buffer(9)]],  // (64,)
    device float*       g_dec_out    [[buffer(10)]], // (N, 64)
    device float*       g_card_out   [[buffer(11)]], // (N, 8, 64)
    device float*       part_gw      [[buffer(12)]], // (NUM_BUCKETS, 64, 25)
    device float*       part_gb2     [[buffer(13)]], // (NUM_BUCKETS,)
    constant int&       N            [[buffer(14)]],
    constant int&       n_buckets    [[buffer(15)]],
    uint tgp_x [[threadgroup_position_in_grid]],
    uint tid [[thread_index_in_threadgroup]])
{
    int bucket = (int)tgp_x;
    int j = (int)tid;
    float w2_j = w2[j];

    float acc_wmax[15];
    for (int k = 0; k < 15; k++) acc_wmax[k] = 0.0f;
    float acc_wmenu[5];
    for (int k = 0; k < 5; k++) acc_wmenu[k] = 0.0f;
    float acc_wlay[3] = {0.0f, 0.0f, 0.0f};
    float acc_w2 = 0.0f;
    float acc_b1 = 0.0f;
    float acc_b2 = 0.0f;

    threadgroup float tg_hc[9 * 15];
    threadgroup float tg_pm[15];
    threadgroup float tg_menu[5];
    threadgroup float tg_lstat[3];

    if (j < 15) tg_hc[120 + j] = 0.0f;

    for (int b = bucket; b < N; b += n_buckets) {
        int lay = lay_i[b];
        int n_valid = lay_nslots[lay];

        for (int idx = j; idx < 120; idx += 64) tg_hc[idx] = hc[b * 120 + idx];
        threadgroup_barrier(mem_flags::mem_threadgroup);

        float g_dec_j = 0.0f;
        float g_card_j[8] = {0.0f, 0.0f, 0.0f, 0.0f, 0.0f, 0.0f, 0.0f, 0.0f};

        int lay_base_idx = lay * N_SLOTS * 5;
        int lay_base_cnt = lay * N_SLOTS;
        int lay_base_stat = lay * N_SLOTS * 3;
        int b_base_h = b * N_SLOTS * 64;
        int b_base_go = b * N_SLOTS;
        int b_base_menu = b * N_SLOTS * 5;

        for (int s = 0; s < n_valid; s++) {
            float go_s = grad_out[b_base_go + s];
            if (j == 0) acc_b2 += go_s;

            int cnt = (int)card_cnt[lay_base_cnt + s];
            int c0 = (int)card_idx[lay_base_idx + s * 5 + 0];
            int c1 = (int)card_idx[lay_base_idx + s * 5 + 1];
            int c2 = (int)card_idx[lay_base_idx + s * 5 + 2];
            int c3 = (int)card_idx[lay_base_idx + s * 5 + 3];
            int c4 = (int)card_idx[lay_base_idx + s * 5 + 4];

            if (j < 15) {
                float m = tg_hc[c0 * 15 + j];
                m = max(m, tg_hc[c1 * 15 + j]);
                m = max(m, tg_hc[c2 * 15 + j]);
                m = max(m, tg_hc[c3 * 15 + j]);
                m = max(m, tg_hc[c4 * 15 + j]);
                tg_pm[j] = m;
            } else if (j < 20) {
                tg_menu[j - 15] = menu[b_base_menu + s * 5 + (j - 15)];
            } else if (j < 23) {
                tg_lstat[j - 20] = lay_static[lay_base_stat + s * 3 + (j - 20)];
            }
            threadgroup_barrier(mem_flags::mem_threadgroup);

            float hj = h_in[b_base_h + s * 64 + j];
            acc_w2 = fma(go_s, hj, acc_w2);
            float dh = go_s * w2_j * (1.0f - hj * hj);

            g_dec_j += dh;
            acc_b1 += dh;
            g_card_j[c0] += dh;
            if (cnt > 1) g_card_j[c1] += dh;
            if (cnt > 2) g_card_j[c2] += dh;
            if (cnt > 3) g_card_j[c3] += dh;
            if (cnt > 4) g_card_j[c4] += dh;

            for (int k = 0; k < 15; k++) acc_wmax[k] = fma(dh, tg_pm[k], acc_wmax[k]);
            for (int k = 0; k < 5; k++) acc_wmenu[k] = fma(dh, tg_menu[k], acc_wmenu[k]);
            acc_wlay[0] = fma(dh, tg_lstat[0], acc_wlay[0]);
            acc_wlay[1] = fma(dh, tg_lstat[1], acc_wlay[1]);
            acc_wlay[2] = fma(dh, tg_lstat[2], acc_wlay[2]);
            threadgroup_barrier(mem_flags::mem_threadgroup);
        }

        g_dec_out[b * 64 + j] = g_dec_j;
        for (int c = 0; c < 8; c++) g_card_out[b * 512 + c * 64 + j] = g_card_j[c];
    }

    int base = (bucket * 64 + j) * 25;
    for (int k = 0; k < 15; k++) part_gw[base + k] = acc_wmax[k];
    for (int k = 0; k < 5; k++)  part_gw[base + 15 + k] = acc_wmenu[k];
    for (int k = 0; k < 3; k++)  part_gw[base + 20 + k] = acc_wlay[k];
    part_gw[base + 23] = acc_w2;
    part_gw[base + 24] = acc_b1;
    if (j == 0) part_gb2[bucket] = acc_b2;
}
"""

_METAL_CAT_SRC = r"""
#include <metal_stdlib>
using namespace metal;

constant int A_DIM = 2304;
constant int TG_SZ = 256; // 8 SIMDgroups of 32; 2304 / 256 = 9 elements per thread

kernel void masked_cat_fwd(
    device const float* logits   [[buffer(0)]], // (B, 2304)
    device const uchar* masks    [[buffer(1)]], // (B, 2304)
    device const long*  actions  [[buffer(2)]], // (B,)
    device float*       out_lp   [[buffer(3)]], // (B,)
    device float*       out_ent  [[buffer(4)]], // (B,)
    device float*       out_lse  [[buffer(5)]], // (B,)
    uint b [[threadgroup_position_in_grid]],
    uint tid [[thread_index_in_threadgroup]],
    uint lane [[thread_index_in_simdgroup]],
    uint sid [[simdgroup_index_in_threadgroup]])
{
    const device float* lg = logits + (size_t)b * A_DIM;
    const device uchar* mk = masks + (size_t)b * A_DIM;

    float vals[9];
    uchar mks[9];
    float local_max = -1e30f;

    #pragma unroll
    for (int i = 0; i < 9; i++) {
        int a = i * TG_SZ + (int)tid;
        uchar m = mk[a];
        float v = m ? lg[a] : -1e8f;
        mks[i] = m;
        vals[i] = v;
        local_max = max(local_max, v);
    }

    threadgroup float tg_max[8];
    threadgroup float tg_sum[8];
    threadgroup float tg_ent[8];

    float smax = simd_max(local_max);
    if (lane == 0) tg_max[sid] = smax;
    threadgroup_barrier(mem_flags::mem_threadgroup);
    if (sid == 0) {
        float x = (lane < 8) ? tg_max[lane] : -1e30f;
        x = simd_max(x);
        if (lane == 0) tg_max[0] = x;
    }
    threadgroup_barrier(mem_flags::mem_threadgroup);
    float max_v = tg_max[0];

    float local_se = 0.0f;
    #pragma unroll
    for (int i = 0; i < 9; i++) local_se += exp(vals[i] - max_v);

    float sse = simd_sum(local_se);
    if (lane == 0) tg_sum[sid] = sse;
    threadgroup_barrier(mem_flags::mem_threadgroup);
    if (sid == 0) {
        float x = (lane < 8) ? tg_sum[lane] : 0.0f;
        x = simd_sum(x);
        if (lane == 0) tg_sum[0] = x;
    }
    threadgroup_barrier(mem_flags::mem_threadgroup);
    float lse = max_v + log(tg_sum[0]);

    float local_ent = 0.0f;
    #pragma unroll
    for (int i = 0; i < 9; i++) {
        if (mks[i]) {
            float lsm = vals[i] - lse;
            local_ent -= exp(lsm) * lsm;
        }
    }
    float sent = simd_sum(local_ent);
    if (lane == 0) tg_ent[sid] = sent;
    threadgroup_barrier(mem_flags::mem_threadgroup);
    if (sid == 0) {
        float x = (lane < 8) ? tg_ent[lane] : 0.0f;
        x = simd_sum(x);
        if (lane == 0) {
            out_ent[b] = x;
            out_lse[b] = lse;
            long act = actions[b];
            float va = mk[act] ? lg[act] : -1e8f;
            out_lp[b] = va - lse;
        }
    }
}

kernel void masked_cat_bwd(
    device const float* logits   [[buffer(0)]], // (B, 2304)
    device const uchar* masks    [[buffer(1)]], // (B, 2304)
    device const long*  actions  [[buffer(2)]], // (B,)
    device const float* lse_in   [[buffer(3)]], // (B,)
    device const float* ent_in   [[buffer(4)]], // (B,)
    device const float* g_lp_in  [[buffer(5)]], // (B,)
    device const float* g_ent_in [[buffer(6)]], // (B,)
    device float*       g_logits [[buffer(7)]], // (B, 2304)
    uint b [[threadgroup_position_in_grid]],
    uint tid [[thread_index_in_threadgroup]],
    uint lane [[thread_index_in_simdgroup]],
    uint sid [[simdgroup_index_in_threadgroup]])
{
    const device float* lg = logits + (size_t)b * A_DIM;
    const device uchar* mk = masks + (size_t)b * A_DIM;
    device float* gl = g_logits + (size_t)b * A_DIM;

    float lse = lse_in[b];
    float H = ent_in[b];
    float g_lp = g_lp_in[b];
    float g_ent = g_ent_in[b];
    int act = (int)actions[b];

    float lsm_v[9];
    float p_v[9];
    uchar mks[9];
    float local_mp = 0.0f;

    #pragma unroll
    for (int i = 0; i < 9; i++) {
        int a = i * TG_SZ + (int)tid;
        uchar m = mk[a];
        mks[i] = m;
        if (m) {
            float lsm = lg[a] - lse;
            float p = exp(lsm);
            lsm_v[i] = lsm;
            p_v[i] = p;
            local_mp += p;
        }
    }

    threadgroup float tg_red[8];
    float smp = simd_sum(local_mp);
    if (lane == 0) tg_red[sid] = smp;
    threadgroup_barrier(mem_flags::mem_threadgroup);
    if (sid == 0) {
        float x = (lane < 8) ? tg_red[lane] : 0.0f;
        x = simd_sum(x);
        if (lane == 0) tg_red[0] = x;
    }
    threadgroup_barrier(mem_flags::mem_threadgroup);
    float sum_mp = tg_red[0];

    #pragma unroll
    for (int i = 0; i < 9; i++) {
        int a = i * TG_SZ + (int)tid;
        if (!mks[i]) {
            gl[a] = 0.0f;
        } else {
            float p = p_v[i];
            float d_lp = ((a == act) ? 1.0f : 0.0f) - p;
            float d_ent = -p * ((lsm_v[i] + 1.0f) + H - sum_mp);
            gl[a] = g_lp * d_lp + g_ent * d_ent;
        }
    }
}

// Deterministic CSR segment sum (zero atomics! Each thread (b, j) sums sequentially over [off[b]..off[b+1])).
kernel void csr_seg_sum_fwd(
    device const float* h       [[buffer(0)]], // (P, D)
    device const int*   offs    [[buffer(1)]], // (B + 1,)
    device float*       out     [[buffer(2)]], // (B, D)
    constant int&       D       [[buffer(3)]],
    uint2 gid [[thread_position_in_grid]])
{
    int j = (int)gid.x;
    int b = (int)gid.y;
    if (j >= D) return;
    int s = offs[b];
    int e = offs[b + 1];
    float acc = 0.0f;
    for (int r = s; r < e; r++) acc += h[(size_t)r * D + j];
    out[(size_t)b * D + j] = acc;
}

// Deterministic zero-allocation embedding backward for dim=8 (zero atomics, zero one_hot allocation).
kernel void det_emb8_bwd(
    device const long*  idx   [[buffer(0)]], // (M,)
    device const float* go    [[buffer(1)]], // (M, 8)
    device float*       gw    [[buffer(2)]], // (V, 8)
    constant int&       M     [[buffer(3)]],
    constant int&       pad   [[buffer(4)]],
    uint v [[threadgroup_position_in_grid]],
    uint tid [[thread_index_in_threadgroup]],
    uint lane [[thread_index_in_simdgroup]],
    uint sid [[simdgroup_index_in_threadgroup]])
{
    int row = (int)v;
    if (row == pad) {
        if (tid < 8) gw[row * 8 + tid] = 0.0f;
        return;
    }
    float acc[8] = {0,0,0,0,0,0,0,0};
    for (int i = (int)tid; i < M; i += 64) {
        if ((int)idx[i] == row) {
            const device float* g = go + (size_t)i * 8;
            for (int d = 0; d < 8; d++) acc[d] += g[d];
        }
    }
    threadgroup float tg[2][8];
    for (int d = 0; d < 8; d++) {
        float s = simd_sum(acc[d]);
        if (lane == 0) tg[sid][d] = s;
    }
    threadgroup_barrier(mem_flags::mem_threadgroup);
    if (tid < 8) gw[row * 8 + tid] = tg[0][tid] + tg[1][tid];
}
"""


@functools.lru_cache(maxsize=1)
def _slot_shader_lib():
    return th.mps.compile_shader(_METAL_SLOT_SRC)


@functools.lru_cache(maxsize=1)
def _cat_shader_lib():
    return th.mps.compile_shader(_METAL_CAT_SRC)


@functools.lru_cache(maxsize=1)
def _mps_slot_tables() -> dict[str, th.Tensor]:
    _, kind = slot_head.layout_tables()
    card_idx, sel_cnt, _ = slot_head._fast_layout_tables()
    lay_static, _ = slot_head._dense_preproj_tables()
    lay_nslots = (kind > 0).sum(dim=1).to(th.int32)
    return {
        "card_idx_u8": card_idx.to(th.uint8).contiguous().to("mps"),
        "card_cnt_u8": sel_cnt.squeeze(-1).to(th.uint8).contiguous().to("mps"),
        "lay_static": lay_static.contiguous().to("mps"),
        "lay_nslots": lay_nslots.contiguous().to("mps"),
    }


@functools.lru_cache(maxsize=1)
def _system_vvtanhf():
    """macOS system Accelerate.framework vvtanhf (zero compilation); None if unavailable."""
    for path in (
        "/System/Library/Frameworks/Accelerate.framework/Accelerate",
        "/System/Library/Frameworks/Accelerate.framework/Versions/A/Frameworks/vecLib.framework/libvForce.dylib",
    ):
        try:
            lib = ctypes.CDLL(path)
            fn = getattr(lib, "vvtanhf", None)
            if fn is not None:
                fn.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(ctypes.c_int)]
                return fn
        except OSError:
            continue
    return None


def mps_hybrid_available() -> bool:
    """True when PyTorch MPS and `torch.mps.compile_shader` are both available on this host."""
    return bool(th.backends.mps.is_available() and hasattr(th.mps, "compile_shader"))


def can_use_mps_hybrid(policy: Any, buf: Any) -> bool:
    """True when `policy` and `buf` satisfy every structural assumption of `V3MPSHybridTrainer`."""
    if not mps_hybrid_available():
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
    pnet = policy.mlp_extractor.policy_net
    if not (isinstance(pnet, th.nn.Sequential) and len(pnet) >= 3
            and isinstance(pnet[0], th.nn.LayerNorm) and isinstance(pnet[1], th.nn.Linear)):
        return False
    if policy.mlp_extractor.latent_dim_pi != 128:
        return False
    if policy.slot_head[0].in_features != 200 or policy.slot_head[0].out_features != 64:
        return False
    if not all(p.requires_grad for p in policy.parameters()):
        return False
    if not hasattr(buf, "_menu_prefix") or len(buf._menu_prefix) != len(policy.menu_keys):
        return False
    return True


def active_zero_column_indices(policy: v3_policy.V3Policy) -> tuple[th.Tensor, th.Tensor]:
    """Column indices in `pi_features_extractor` belonging to active features vs the 9,340 trailing menu zeros."""
    obs_sp = policy.observation_space.spaces
    keys = policy.pi_features_extractor._keys
    menu_set = set(policy.menu_keys)
    active, zero = [], []
    offset = 0
    for k in keys:
        sz = int(np.prod(obs_sp[k].shape))
        if k in menu_set and sz > slot_head.N_SLOTS:
            active.extend(range(offset, offset + slot_head.N_SLOTS))
            zero.extend(range(offset + slot_head.N_SLOTS, offset + sz))
        else:
            active.extend(range(offset, offset + sz))
        offset += sz
    if offset != policy.pi_features_extractor.features_dim:
        raise ValueError(f"Expected pi dim {policy.pi_features_extractor.features_dim}, got {offset}")
    return th.tensor(active, dtype=th.long), th.tensor(zero, dtype=th.long)


# ---------------------------------------------------------------------------
# Exact autograd functions
# ---------------------------------------------------------------------------
class ContigSparseLNLinear(th.autograd.Function):
    """Algebraically exact `LayerNorm(D) -> Linear(D, H)` when columns `[D_act:D]` of the input are identically zero.

    `ln_w`, `ln_b`, `lin_w` must be laid out in contiguous `[active(D_act) | zero(D - D_act)]` column order.
    Works on both CPU (float64/float32) and MPS (float32).
    """

    @staticmethod
    def forward(ctx, x_act, ln_w, ln_b, lin_w, lin_b, D: int, eps: float):
        d_act = x_act.shape[1]
        d_zero = D - d_act
        mean = x_act.sum(dim=1, keepdim=True) / D
        diff_act = x_act - mean
        var = (diff_act.pow(2).sum(dim=1, keepdim=True) + d_zero * mean.pow(2)) / D
        rstd = th.rsqrt(var + eps)
        ln_w_act, ln_w_zero = ln_w[:d_act], ln_w[d_act:]
        ln_b_act, ln_b_zero = ln_b[:d_act], ln_b[d_act:]
        lin_w_act, lin_w_zero = lin_w[:, :d_act], lin_w[:, d_act:]
        y_act = diff_act * rstd * ln_w_act + ln_b_act
        wz_gamma = lin_w_zero @ ln_w_zero
        wz_beta = lin_w_zero @ ln_b_zero
        out = F.linear(y_act, lin_w_act, lin_b + wz_beta) + (-mean * rstd) * wz_gamma
        ctx.save_for_backward(diff_act, mean, rstd, y_act, ln_w, ln_b, lin_w)
        ctx.D = D
        return out

    @staticmethod
    def backward(ctx, grad_out):
        diff_act, mean, rstd, y_act, ln_w, ln_b, lin_w = ctx.saved_tensors
        D = ctx.D
        d_act = diff_act.shape[1]
        ln_w_act, ln_w_zero = ln_w[:d_act], ln_w[d_act:]
        ln_b_zero = ln_b[d_act:]
        lin_w_act, lin_w_zero = lin_w[:, :d_act], lin_w[:, d_act:]

        g_lin_b = grad_out.sum(0)
        g_lin_w_act = grad_out.t() @ y_act
        z_scale = -mean * rstd
        g_go_z = (grad_out * z_scale).sum(0)
        g_lin_w_zero = g_go_z.unsqueeze(1) * ln_w_zero.unsqueeze(0) + g_lin_b.unsqueeze(1) * ln_b_zero.unsqueeze(0)
        g_lin_w = th.cat([g_lin_w_act, g_lin_w_zero], dim=1)

        dy_act = grad_out @ lin_w_act
        g_ln_b = th.cat([dy_act.sum(0), g_lin_b @ lin_w_zero], dim=0)
        xhat_act = diff_act * rstd
        g_ln_w = th.cat([(dy_act * xhat_act).sum(0), g_go_z @ lin_w_zero], dim=0)

        g_x_act = None
        if ctx.needs_input_grad[0]:
            wz_gamma = lin_w_zero @ ln_w_zero
            sum_dhat_zero = (grad_out @ wz_gamma).unsqueeze(1)
            dhat_act = dy_act * ln_w_act
            c1 = dhat_act.sum(dim=1, keepdim=True) + sum_dhat_zero
            c2 = (dhat_act * xhat_act).sum(dim=1, keepdim=True) + sum_dhat_zero * z_scale
            g_x_act = (rstd / D) * (D * dhat_act - c1 - xhat_act * c2)

        return g_x_act, g_ln_w, g_ln_b, g_lin_w, g_lin_b, None, None


class _SlotScratch:
    """Fixed-capacity MPS scratch buffers so variable hand counts `n` never trigger MPSAllocator misses."""

    def __init__(self, max_n: int = 2048) -> None:
        self.max_n = 0
        self.part_gw = th.empty((256, 64, 25), dtype=th.float32, device="mps")
        self.part_gb2 = th.empty((256,), dtype=th.float32, device="mps")
        self.ensure(max(max_n, 256))

    def ensure(self, n: int) -> None:
        if n <= self.max_n:
            return
        self.max_n = n
        self.h_out = th.empty((n, slot_head.N_SLOTS, 64), dtype=th.float32, device="mps")
        self.out = th.empty((n, slot_head.N_SLOTS), dtype=th.float32, device="mps")
        self.g_dec = th.empty((n, 64), dtype=th.float32, device="mps")
        self.g_card = th.empty((n, 8, 64), dtype=th.float32, device="mps")


class PooledMetalSlotHead(th.autograd.Function):
    """Fused Metal 4 forward + backward for `SlotHeadPolicy.slot_head` on MPS (float32)."""

    @staticmethod
    def forward(ctx, hc, lay_i, in_hand, menu, latent, w1, b1, w2, b2, scratch: _SlotScratch):
        lib = _slot_shader_lib()
        tbl = _mps_slot_tables()
        n = hc.shape[0]
        scratch.ensure(n)
        dtype = w1.dtype

        w_sum, w_max, w_sel, w_kept, w_lay, w_menu, w_lat = (
            w1[:, 0:15], w1[:, 15:30], w1[:, 30:47], w1[:, 47:64], w1[:, 64:67], w1[:, 67:72], w1[:, 72:],
        )
        rank = th.round(hc[..., 0] * 14).long()
        vis = ((rank >= 2) & (hc[..., 7] < 0.5)).to(dtype=dtype) * in_hand
        oh = th.cat(
            [F.one_hot((rank - 2).clamp(0, 12), 13), F.one_hot(th.round(hc[..., 1] * 3).long().clamp(0, 3), 4)],
            dim=-1,
        ).to(dtype=dtype) * vis.unsqueeze(-1)
        oh_sum = oh.sum(1)

        card_proj = (F.linear(hc, w_sum) + F.linear(oh, w_sel - w_kept)).contiguous()
        dec_proj = (F.linear(latent, w_lat) + F.linear(oh_sum, w_kept)).contiguous()
        lay_proj = F.linear(tbl["lay_static"], w_lay, b1).contiguous()

        hc_c = hc.contiguous()
        menu_c = menu.contiguous()
        lay_i32 = lay_i.to(th.int32).contiguous()
        h_out = scratch.h_out[:n]
        out = scratch.out[:n]

        chunks = 4
        lib.slot_fwd_fused(
            hc_c, card_proj, dec_proj, lay_proj, menu_c,
            tbl["card_idx_u8"], tbl["card_cnt_u8"], lay_i32, tbl["lay_nslots"],
            w_max.contiguous(), w_menu.contiguous(), w2.reshape(-1).contiguous(), b2.reshape(-1).contiguous(),
            h_out, out, chunks,
            threads=(chunks * 64, n, 1),
            group_size=(64, 1, 1),
        )
        ctx.save_for_backward(hc_c, oh, oh_sum, menu_c, lay_i32, latent, h_out, w1, w2)
        ctx.scratch = scratch
        return out

    @staticmethod
    def backward(ctx, grad_out):
        hc_c, oh, oh_sum, menu_c, lay_i32, latent, h_out, w1, w2 = ctx.saved_tensors
        scratch = ctx.scratch
        lib = _slot_shader_lib()
        tbl = _mps_slot_tables()
        n = hc_c.shape[0]
        n_buckets = min(256, n)

        g_dec = scratch.g_dec[:n]
        g_card = scratch.g_card[:n]
        part_gw = scratch.part_gw[:n_buckets]
        part_gb2 = scratch.part_gb2[:n_buckets]

        lib.slot_bwd_fused(
            grad_out.contiguous(), h_out, hc_c, menu_c, tbl["lay_static"],
            tbl["card_idx_u8"], tbl["card_cnt_u8"], lay_i32, tbl["lay_nslots"],
            w2.reshape(-1).contiguous(), g_dec, g_card, part_gw, part_gb2, n, n_buckets,
            threads=(n_buckets * 64, 1, 1),
            group_size=(64, 1, 1),
        )

        sum_gw = part_gw.sum(dim=0)
        gw_max, gw_menu, gw_lay = sum_gw[:, 0:15], sum_gw[:, 15:20], sum_gw[:, 20:23]
        gw2 = sum_gw[:, 23:24].t()
        gb1 = sum_gw[:, 24]
        gb2 = part_gb2.sum().reshape(1)

        w_lat = w1[:, 72:]
        g_lat = g_dec @ w_lat
        gw_lat = g_dec.t() @ latent
        gc_flat = g_card.reshape(-1, 64)
        gw_sum = gc_flat.t() @ hc_c.reshape(-1, 15)
        gw_sel = gc_flat.t() @ oh.reshape(-1, 17)
        gw_kept = g_dec.t() @ oh_sum - gw_sel

        gw1 = th.cat([gw_sum, gw_max, gw_sel, gw_kept, gw_lay, gw_menu, gw_lat], dim=1)
        return None, None, None, None, g_lat, gw1, gb1, gw2, gb2, None


class MetalMaskedCat(th.autograd.Function):
    """Fused Metal 4 exact masked categorical `log_prob` + `entropy` (fwd + bwd) for A = 2,304."""

    @staticmethod
    def forward(ctx, logits, masks, actions):
        lib = _cat_shader_lib()
        B = logits.shape[0]
        lg_c = logits.contiguous()
        mk_c = masks.contiguous()
        act_c = actions.contiguous()
        out_lp = th.empty(B, dtype=th.float32, device=logits.device)
        out_ent = th.empty(B, dtype=th.float32, device=logits.device)
        out_lse = th.empty(B, dtype=th.float32, device=logits.device)
        lib.masked_cat_fwd(
            lg_c, mk_c, act_c, out_lp, out_ent, out_lse,
            threads=(B * 256, 1, 1), group_size=(256, 1, 1),
        )
        ctx.save_for_backward(lg_c, mk_c, act_c, out_lse, out_ent)
        return out_lp, out_ent

    @staticmethod
    def backward(ctx, g_lp, g_ent):
        lg_c, mk_c, act_c, out_lse, out_ent = ctx.saved_tensors
        lib = _cat_shader_lib()
        B = lg_c.shape[0]
        g_logits = th.empty_like(lg_c)
        lib.masked_cat_bwd(
            lg_c, mk_c, act_c, out_lse, out_ent, g_lp.contiguous(), g_ent.contiguous(), g_logits,
            threads=(B * 256, 1, 1), group_size=(256, 1, 1),
        )
        return g_logits, None, None


class _DetCSRSegSum(th.autograd.Function):
    """Bit-deterministic CSR segment sum on MPS (replaces atomic `index_add` in `pool_rows`)."""

    @staticmethod
    def forward(ctx, h, offs_i32, b_local, B: int):
        D = h.shape[1]
        out = th.empty((B, D), dtype=h.dtype, device=h.device)
        if h.shape[0] == 0:
            out.zero_()
        else:
            lib = _cat_shader_lib()
            lib.csr_seg_sum_fwd(h.contiguous(), offs_i32, out, D, threads=(D, B, 1), group_size=(min(D, 64), 1, 1))
        ctx.save_for_backward(b_local)
        return out

    @staticmethod
    def backward(ctx, grad_out):
        (b_local,) = ctx.saved_tensors
        return grad_out[b_local], None, None, None


class _DetCSRGather(th.autograd.Function):
    """Bit-deterministic `x[b_local]` whose backward uses `csr_seg_sum_fwd` instead of atomic MPS `index_add`."""

    @staticmethod
    def forward(ctx, x, offs_i32, b_local):
        ctx.save_for_backward(offs_i32)
        ctx.B = x.shape[0]
        return x[b_local]

    @staticmethod
    def backward(ctx, grad_out):
        (offs_i32,) = ctx.saved_tensors
        B = ctx.B
        D = grad_out.shape[1]
        gx = th.empty((B, D), dtype=grad_out.dtype, device=grad_out.device)
        if grad_out.shape[0] == 0:
            gx.zero_()
        else:
            lib = _cat_shader_lib()
            lib.csr_seg_sum_fwd(grad_out.contiguous(), offs_i32, gx, D, threads=(D, B, 1), group_size=(min(D, 64), 1, 1))
        return gx, None, None


class _DetEmbedding(th.autograd.Function):
    """Bit-deterministic Embedding lookup + zero-alloc Metal backward (replaces atomic MPS embedding backward)."""

    @staticmethod
    def forward(ctx, indices, weight, padding_idx: int):
        ctx.save_for_backward(indices)
        ctx.num_emb = weight.shape[0]
        ctx.padding_idx = -1 if padding_idx is None else int(padding_idx)
        return weight[indices]

    @staticmethod
    def backward(ctx, grad_out):
        (indices,) = ctx.saved_tensors
        num_emb = ctx.num_emb
        dim = grad_out.shape[-1]
        flat_idx = indices.reshape(-1).contiguous()
        flat_g = grad_out.reshape(-1, dim).contiguous()
        m = flat_idx.numel()
        if m == 0:
            gw = grad_out.new_zeros((num_emb, dim))
        elif dim == 8 and grad_out.device.type == "mps" and grad_out.dtype == th.float32:
            gw = th.empty((num_emb, 8), dtype=th.float32, device=grad_out.device)
            lib = _cat_shader_lib()
            lib.det_emb8_bwd(
                flat_idx, flat_g, gw, m, ctx.padding_idx,
                threads=(num_emb * 64, 1, 1), group_size=(64, 1, 1),
            )
        else:
            oh = F.one_hot(flat_idx, num_emb).to(dtype=grad_out.dtype)
            gw = oh.t() @ flat_g
            if 0 <= ctx.padding_idx < num_emb:
                gw[ctx.padding_idx].zero_()
        return None, gw, None


def _det_emb(emb: th.nn.Embedding, indices: th.Tensor) -> th.Tensor:
    return _DetEmbedding.apply(indices, emb.weight, emb.padding_idx)


def _det_key_inputs(rows: th.Tensor, emb: th.nn.Embedding) -> th.Tensor:
    key = th.round(rows[..., v3_policy.KEY]).long().clamp(0, emb.num_embeddings - 1)
    return th.cat([rows[..., : v3_policy.KEY], rows[..., v3_policy.KEY + 1 :], _det_emb(emb, key)], -1)


def _det_score_rows(pol: v3_policy.V3Policy, rows: th.Tensor, ctx: th.Tensor) -> th.Tensor:
    key = th.round(rows[..., v3_policy.KEY]).long().clamp(0, pol.n_keys)
    x = th.cat([rows[..., : v3_policy.KEY], rows[..., v3_policy.KEY + 1 :], _det_emb(pol.key_emb, key)], -1)
    h = th.tanh(pol.shop_row(x) + ctx)
    return pol.shop_out(th.tanh(pol.shop_mid(h))).squeeze(-1)


# ---------------------------------------------------------------------------
# Fast exact CPU rollout actor (Zero C++ compilation; PyTorch + system vvtanhf)
# ---------------------------------------------------------------------------
class FastCPURolloutActor:
    """Fast exact float32 `collect_rollouts` forward pass on CPU (`B=8`, `no_grad`).

    Uses PyTorch's CPU RNG (`th.multinomial`) so `v3_train` resume bundles replay bit-for-bit.
    Never used by evaluation (`model.predict` / `v3_eval.py`).
    """

    def __init__(self, pol: v3_policy.V3Policy) -> None:
        self.pol = pol
        self.vvtanhf = _system_vvtanhf()
        self.act_idx, self.zero_idx = active_zero_column_indices(pol)
        self.pi_keys = pol.pi_features_extractor._keys
        self.menu_keys = pol.menu_keys
        self.menu_set = set(self.menu_keys)
        self.flat_vf_keys = pol.vf_features_extractor.flat_keys
        self.n_keys = pol.n_keys
        self.d_pi = pol.pi_features_extractor.features_dim

        self.sel_t, _ = slot_head.layout_tables()
        self.card_idx_t, _, _ = slot_head._fast_layout_tables()
        self.lay_static, self.valid_mask_t = slot_head._dense_preproj_tables()
        self.arange8 = th.arange(8)
        self.refresh_weights()

    @th.no_grad()
    def refresh_weights(self) -> None:
        pol = self.pol
        pnet = pol.mlp_extractor.policy_net
        ln0, lin1 = pnet[0], pnet[1]
        self.ln_eps = ln0.eps
        self.ln_w_act = ln0.weight[self.act_idx].contiguous()
        self.ln_b_act = ln0.bias[self.act_idx].contiguous()
        self.lin_w_act = lin1.weight[:, self.act_idx].contiguous()
        lin_w_zero = lin1.weight[:, self.zero_idx]
        self.wz_gamma = (lin_w_zero @ ln0.weight[self.zero_idx]).contiguous()
        self.lin_b_eff = (lin1.bias + lin_w_zero @ ln0.bias[self.zero_idx]).contiguous()

        self.act_w_head = pol.action_net.weight[: slot_head.N_SLOTS].contiguous()
        self.act_b_head = pol.action_net.bias[: slot_head.N_SLOTS].contiguous()

        w1, b1 = pol.slot_head[0].weight, pol.slot_head[0].bias
        self.w_sum = w1[:, 0:15].contiguous()
        self.w_max = w1[:, 15:30].contiguous()
        self.w_smk = (w1[:, 30:47] - w1[:, 47:64]).contiguous()
        self.w_kept = w1[:, 47:64].contiguous()
        self.w_lay = w1[:, 64:67].contiguous()
        self.w_menu = w1[:, 67:72].contiguous()
        self.w_lat = w1[:, 72:].contiguous()
        self.lay_proj = F.linear(self.lay_static, self.w_lay, b1).contiguous()
        self.w2 = pol.slot_head[2].weight
        self.b2 = pol.slot_head[2].bias

    @th.no_grad()
    def predict_values(self, obs_np: dict[str, np.ndarray]) -> th.Tensor:
        pol = self.pol
        obs = {k: th.from_numpy(v) for k, v in obs_np.items()}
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
    def forward_rollout(self, obs_np: dict[str, np.ndarray], masks_np: np.ndarray) -> tuple[th.Tensor, th.Tensor, th.Tensor]:
        pol = self.pol
        obs = {k: th.from_numpy(v) for k, v in obs_np.items()}
        B = obs["global"].shape[0]

        # 1. Actor trunk via pre-folded exact sparse LayerNorm(12439) + Linear(12439, 128)
        x_act = th.cat([obs[k][:, :436] if k in self.menu_set else obs[k].reshape(B, -1) for k in self.pi_keys], dim=1)
        D = self.d_pi
        d_zero = D - x_act.shape[1]
        mean = x_act.sum(dim=1, keepdim=True) / D
        diff = x_act - mean
        var = (diff.pow(2).sum(dim=1, keepdim=True) + d_zero * mean.pow(2)) / D
        rstd = th.rsqrt(var + self.ln_eps)
        y_act = diff * rstd * self.ln_w_act + self.ln_b_act
        h_pi = F.linear(y_act, self.lin_w_act, self.lin_b_eff) + (-mean * rstd) * self.wz_gamma
        pnet = pol.mlp_extractor.policy_net
        latent_pi = h_pi
        for layer in pnet[2:]:
            latent_pi = layer(latent_pi)

        # 2. Critic (skip shop_rows entirely when no env is in shop/pack!)
        shop = v3_policy.shop_phase(obs)
        any_shop = bool(shop.any().item())
        vf_ext = pol.vf_features_extractor
        vf_flat = th.cat([obs[k].reshape(B, -1) for k in self.flat_vf_keys], dim=1)
        if any_shop:
            b_sh, a_sh, rows_sh = v3_policy.shop_rows(obs)
            h_sh = F.silu(vf_ext.vf_shop_row(v3_policy.key_inputs(rows_sh, vf_ext.vf_key_emb)))
            zero = h_sh.new_zeros(B, v3_policy.VF_ROW)
            sh_tot = zero.index_add(0, b_sh, h_sh)
            sh_top = zero.scatter_reduce(0, b_sh.unsqueeze(1).expand_as(h_sh), h_sh, "amax", include_self=False)
        else:
            b_sh = a_sh = rows_sh = None
            sh_tot = vf_flat.new_zeros(B, v3_policy.VF_ROW)
            sh_top = sh_tot
        jk = th.round(obs["joker"][..., 0] * self.n_keys).long().clamp(0, self.n_keys)
        held = (self.arange8 < th.round(obs["entity_counts"][:, 1]).unsqueeze(1)).unsqueeze(-1)
        vf_feat = th.cat([vf_flat, sh_tot, sh_top, (vf_ext.vf_key_emb(jk) * held).sum(1)], dim=1)
        values = pol.value_net(pol.mlp_extractor.forward_critic(vf_feat))

        # 3. Check if any legal action >= 436 exists; if not (and every row has >=1 legal action < 436) and !any_shop,
        #    only score & sample [:436] (0-ULP identical because exp(-1e8 - max_l) == 0.0 in float32).
        head_only = (
            (not any_shop)
            and (not bool(masks_np[:, slot_head.N_SLOTS :].any()))
            and bool(masks_np[:, : slot_head.N_SLOTS].any(axis=1).all())
        )
        menu_436 = th.stack([obs[k][:, :436] for k in self.menu_keys], dim=-1)
        if head_only:
            logits = F.linear(latent_pi, self.act_w_head, self.act_b_head)
            logits.add_(menu_436 @ pol.menu_weights)
        else:
            logits = pol.action_net(latent_pi)
            logits[:, :436].add_(menu_436 @ pol.menu_weights)

        # 4. Pre-projected slot_head on hand-play rows with macOS Accelerate vvtanhf
        lay, on = slot_head._slot_layout_idx(obs)
        idx = th.nonzero(on).squeeze(1)
        n_hand = len(idx)
        if n_hand > 0:
            hc = obs["hand_card"][idx]
            lay_i = lay[idx]
            in_hand = (self.arange8 < th.round(obs["entity_counts"][idx, 0]).unsqueeze(1)).float()
            rank = th.round(hc[..., 0] * 14).long()
            vis = ((rank >= 2) & (hc[..., 7] < 0.5)).float() * in_hand
            oh = th.cat(
                [F.one_hot((rank - 2).clamp(0, 12), 13), F.one_hot(th.round(hc[..., 1] * 3).long().clamp(0, 3), 4)],
                dim=-1,
            ).float() * vis.unsqueeze(-1)
            card_proj = F.linear(hc, self.w_sum) + F.linear(oh, self.w_smk)
            dec_proj = F.linear(latent_pi[idx], self.w_lat) + F.linear(oh.sum(1), self.w_kept)
            hc_pad = F.pad(hc, (0, 0, 0, 1))
            idx_c = self.card_idx_t[lay_i]
            b_ix = th.arange(n_hand).unsqueeze(1)
            pm = hc_pad[b_ix, idx_c[:, :, 0]]
            for k in range(1, 5):
                pm = th.maximum(pm, hc_pad[b_ix, idx_c[:, :, k]])
            h = th.bmm(self.sel_t[lay_i], card_proj)
            h.add_(dec_proj.unsqueeze(1))
            h.add_(self.lay_proj[lay_i])
            h.add_(F.linear(pm, self.w_max))
            h.add_(F.linear(menu_436[idx], self.w_menu))
            if self.vvtanhf is not None and h.is_contiguous():
                cnt = ctypes.c_int(h.numel())
                self.vvtanhf(h.data_ptr(), h.data_ptr(), ctypes.byref(cnt))
            else:
                h.tanh_()
            term = F.linear(h, self.w2, self.b2).squeeze(-1) * self.valid_mask_t[lay_i]
            if head_only:
                logits[idx] += term
            else:
                logits[idx, :436] += term

        # 5. Shop head (only when any env is in shop/pack)
        if any_shop:
            ctx = pol.shop_context(obs, latent_pi)
            z = pol.score_rows(rows_sh, ctx[b_sh])
            logits = th.where(shop.unsqueeze(1), -1e8, logits).index_put((b_sh, a_sh), z)

        # 6. Single-pass masked log_softmax + PyTorch multinomial sample (preserves exact PyTorch RNG!)
        masks_t = th.from_numpy(masks_np[:, : slot_head.N_SLOTS] if head_only else masks_np)
        ml = th.where(masks_t, logits, -1e8)
        lsm = F.log_softmax(ml, dim=-1)
        probs = lsm.exp()
        actions = th.multinomial(probs, num_samples=1).squeeze(1)
        log_prob = lsm.gather(1, actions.unsqueeze(1)).squeeze(1)
        return actions, values, log_prob


# ---------------------------------------------------------------------------
# Hybrid MPS PPO trainer mirror
# ---------------------------------------------------------------------------
class V3MPSHybridTrainer:
    """MPS mirror of `V3Policy` + `Adam(fused=True)` for exact float32 PPO updates on Apple Silicon GPU."""

    def __init__(self, cpu_policy: v3_policy.V3Policy, batch_size: int = 2048) -> None:
        self.cpu_policy = cpu_policy
        # Fork CPU RNG so constructing the MPS mirror never perturbs PyTorch's global RNG stream on --resume!
        with th.random.fork_rng(devices=[]):
            self.mps_policy = v3_policy.V3Policy(
                cpu_policy.observation_space,
                cpu_policy.action_space,
                lambda _: float(cpu_policy.optimizer.param_groups[0]["lr"]),
                net_arch=cpu_policy.net_arch,
                activation_fn=cpu_policy.activation_fn,
                ortho_init=False,
            ).to("mps")
        self.mps_policy.train(True)

        act_idx, zero_idx = active_zero_column_indices(cpu_policy)
        perm = th.cat([act_idx, zero_idx])
        inv_perm = th.empty_like(perm)
        inv_perm[perm] = th.arange(len(perm))
        self.perm_cpu = perm
        self.inv_perm_cpu = inv_perm
        self.perm_mps = perm.to("mps")
        self.inv_perm_mps = inv_perm.to("mps")

        # Parameter identity indices for the 3 permuted actor tensors
        self._pnet_perm_names = frozenset({
            "mlp_extractor.policy_net.0.weight",
            "mlp_extractor.policy_net.0.bias",
            "mlp_extractor.policy_net.1.weight",
        })
        self._param_names = [n for n, _ in cpu_policy.named_parameters()]

        # Match CPU optimizer hyperparameters (lr, eps, betas, weight_decay)
        pg0 = cpu_policy.optimizer.param_groups[0]
        opt_kw: dict[str, Any] = {
            "lr": float(pg0["lr"]),
            "eps": float(pg0.get("eps", 1e-5)),
            "betas": tuple(pg0.get("betas", (0.9, 0.999))),
            "weight_decay": float(pg0.get("weight_decay", 0.0)),
        }
        try:
            self.mps_optimizer = th.optim.Adam(self.mps_policy.parameters(), fused=True, **opt_kw)
        except Exception:
            self.mps_optimizer = th.optim.Adam(self.mps_policy.parameters(), foreach=True, **opt_kw)

        self.d_pi = cpu_policy.pi_features_extractor.features_dim
        self.pi_keys = cpu_policy.pi_features_extractor._keys
        self.menu_keys = cpu_policy.menu_keys
        self.menu_set = set(self.menu_keys)
        self.flat_vf_keys = cpu_policy.vf_features_extractor.flat_keys
        self.n_keys = cpu_policy.n_keys
        self.arange8_mps = th.arange(8, device="mps")
        self.arange10_mps = th.arange(10, device="mps")

        self.scratch = _SlotScratch(batch_size)
        _slot_shader_lib()
        _cat_shader_lib()
        _mps_slot_tables()

        # Copy initial (or resumed!) weights and Adam optimizer state from CPU to MPS
        self.sync_from_cpu()

    def _perm_tensor(self, name: str, t: th.Tensor, inverse: bool) -> th.Tensor:
        idx = (self.inv_perm_mps if inverse else self.perm_mps) if t.device.type == "mps" else (
            self.inv_perm_cpu if inverse else self.perm_cpu
        )
        if name in ("mlp_extractor.policy_net.0.weight", "mlp_extractor.policy_net.0.bias"):
            return t[idx]
        if name == "mlp_extractor.policy_net.1.weight":
            return t[:, idx]
        return t

    @th.no_grad()
    def sync_from_cpu(self) -> None:
        """Load canonical CPU policy weights and Adam state onto the MPS mirror (permuting actor LN0/Lin1)."""
        cpu_params = list(self.cpu_policy.parameters())
        mps_params = list(self.mps_policy.parameters())
        for name, p_c, p_m in zip(self._param_names, cpu_params, mps_params):
            p_m.copy_(self._perm_tensor(name, p_c, inverse=False).to("mps"))

        # Sync Adam state if CPU optimizer already has state (e.g., after --resume!)
        cpu_state = self.cpu_policy.optimizer.state
        self.mps_optimizer.state.clear()
        for name, p_c, p_m in zip(self._param_names, cpu_params, mps_params):
            st_c = cpu_state.get(p_c)
            if not st_c:
                continue
            st_m = {}
            for k, v in st_c.items():
                if isinstance(v, th.Tensor):
                    if v.ndim > 0:
                        st_m[k] = self._perm_tensor(name, v, inverse=False).to(device="mps", dtype=v.dtype).clone()
                    else:
                        # Scalar step tensor: fused Adam on MPS expects step on MPS (float32)
                        st_m[k] = v.to(device="mps", dtype=th.float32).clone()
                else:
                    st_m[k] = v
            self.mps_optimizer.state[p_m] = st_m

        # Sync param group lr
        for g_c, g_m in zip(self.cpu_policy.optimizer.param_groups, self.mps_optimizer.param_groups):
            g_m["lr"] = g_c["lr"]
        th.mps.synchronize()

    @th.no_grad()
    def sync_weights_to_cpu(self) -> None:
        """Copy updated weights from MPS back to canonical CPU `V3Policy` (un-permuting actor LN0/Lin1)."""
        for name, p_c, p_m in zip(self._param_names, self.cpu_policy.parameters(), self.mps_policy.parameters()):
            p_c.copy_(self._perm_tensor(name, p_m, inverse=True).cpu())

    @th.no_grad()
    def sync_optimizer_to_cpu(self) -> None:
        """Copy MPS Adam state back to canonical CPU `policy.optimizer` (un-permuted) before `model.save()`."""
        cpu_params = list(self.cpu_policy.parameters())
        mps_params = list(self.mps_policy.parameters())
        cpu_state = self.cpu_policy.optimizer.state
        cpu_state.clear()
        for name, p_c, p_m in zip(self._param_names, cpu_params, mps_params):
            st_m = self.mps_optimizer.state.get(p_m)
            if not st_m:
                continue
            st_c = {}
            for k, v in st_m.items():
                if isinstance(v, th.Tensor):
                    if v.ndim > 0:
                        st_c[k] = self._perm_tensor(name, v, inverse=True).cpu().clone()
                    else:
                        st_c[k] = v.cpu().clone()
                else:
                    st_c[k] = v
            cpu_state[p_c] = st_c
        for g_c, g_m in zip(self.cpu_policy.optimizer.param_groups, self.mps_optimizer.param_groups):
            g_c["lr"] = g_m["lr"]

    def set_lr(self, lr: float) -> None:
        for g in self.mps_optimizer.param_groups:
            g["lr"] = lr

    def _precompute_rollout_gpu(self, buf: Any) -> dict[str, Any]:
        """Transfer compact rollout tensors once to MPS and precompute CSR `shop_rows` & flat feature tensors."""
        bs_steps = buf.buffer_size
        n_envs = buf.n_envs
        total = bs_steps * n_envs

        cpu_obs_flat = {k: th.from_numpy(arr.reshape(total, *arr.shape[2:])) for k, arr in buf.observations.items()}
        bi_all = th.arange(total, dtype=th.long)
        fi_all = (bi_all % bs_steps) * n_envs + (bi_all // bs_steps)

        # Precompute shop_rows once on CPU in env-major order (drops transferring 222 MB of shop_refs/shop_base!)
        b_orig, a_sh_cpu, rows_sh_cpu = v3_policy.shop_rows(cpu_obs_flat)
        b_bi_cpu = (b_orig % n_envs) * bs_steps + (b_orig // n_envs)
        if len(b_bi_cpu) > 0:
            order = th.argsort(b_bi_cpu, stable=True)
            b_bi_cpu = b_bi_cpu[order]
            a_sh_cpu = a_sh_cpu[order]
            rows_sh_cpu = rows_sh_cpu[order]
            counts = th.bincount(b_bi_cpu, minlength=total)
            sh_off = th.zeros(total + 1, dtype=th.long)
            sh_off[1:] = th.cumsum(counts, dim=0)
        else:
            sh_off = th.zeros(total + 1, dtype=th.long)

        fi_mps = fi_all.to("mps")
        needed_keys = (
            set(self.pi_keys) | set(self.flat_vf_keys)
            | {"global", "joker", "consumable", "shop_item", "hand_card", "entity_counts", "v3"}
        ) - {"shop_base", "shop_cards", "shop_refs"}
        g_obs = {k: cpu_obs_flat[k].to("mps")[fi_mps] for k in needed_keys}

        x_pi_act = th.cat([g_obs[k] if k in self.menu_set else g_obs[k].flatten(1) for k in self.pi_keys], dim=1)
        vf_flat = th.cat([g_obs[k].flatten(1) for k in self.flat_vf_keys], dim=1)
        menu_stack = th.stack([g_obs[k] for k in self.menu_keys], dim=-1)
        lay_all, on_all = slot_head._slot_layout_idx(g_obs)
        shop_all = v3_policy.shop_phase(g_obs)

        jk_all = th.round(g_obs["joker"][..., 0] * self.n_keys).long().clamp(0, self.n_keys)
        held_j_all = (self.arange8_mps < th.round(g_obs["entity_counts"][:, 1]).unsqueeze(1)).float()
        in_hand_all = (self.arange8_mps < th.round(g_obs["entity_counts"][:, 0]).unsqueeze(1)).float()
        it_key_all = th.round(g_obs["shop_item"][..., 0] * self.n_keys).long().clamp(0, self.n_keys)
        it_rest_all = g_obs["shop_item"][..., 1:].contiguous()
        n_it_all = th.round(g_obs["entity_counts"][:, 3])
        val_it_all = (self.arange10_mps < n_it_all.unsqueeze(1)).unsqueeze(-1)
        shop_ctx_flat_all = th.cat([g_obs["global"], g_obs["joker"].flatten(1), g_obs["consumable"].flatten(1)], dim=1)

        return {
            "x_pi_act": x_pi_act,
            "vf_flat": vf_flat,
            "menu_stack": menu_stack,
            "hand_card": g_obs["hand_card"],
            "lay": lay_all,
            "on_hand_np": on_all.cpu().numpy(),
            "in_hand": in_hand_all,
            "shop_phase": shop_all,
            "shop_phase_np": shop_all.cpu().numpy(),
            "jk": jk_all,
            "held_j": held_j_all,
            "it_key": it_key_all,
            "it_rest": it_rest_all,
            "n_it": n_it_all,
            "val_it": val_it_all,
            "shop_ctx_flat": shop_ctx_flat_all,
            "masks": th.from_numpy(buf.action_masks.reshape(total, buf.mask_dims)).to("mps")[fi_mps],
            "actions": th.from_numpy(buf.actions.reshape(total)).long().to("mps"),
            "old_values": th.from_numpy(buf.values.reshape(total)).to("mps"),
            "advantages": th.from_numpy(buf.advantages.reshape(total)).to("mps"),
            "returns": th.from_numpy(buf.returns.reshape(total)).to("mps"),
            "old_log_probs": th.from_numpy(buf.log_probs.reshape(total)).to("mps"),
            "sh_off_np": sh_off.numpy(),
            "sh_a_mps": a_sh_cpu.to("mps"),
            "sh_rows_mps": rows_sh_cpu.to("mps"),
        }

    def _gather_shop_rows_for_batch(
        self, cache: dict[str, Any], bi_np: np.ndarray
    ) -> tuple[th.Tensor, th.Tensor, th.Tensor, th.Tensor]:
        sh_off = cache["sh_off_np"]
        starts = sh_off[bi_np]
        lens = sh_off[bi_np + 1] - starts
        B = len(bi_np)
        batch_offs = np.zeros(B + 1, dtype=np.int32)
        np.cumsum(lens, out=batch_offs[1:])
        total_rows = int(batch_offs[-1])
        offs_mps = th.from_numpy(batch_offs).to("mps")
        if total_rows == 0:
            empty_l = th.empty(0, dtype=th.long, device="mps")
            empty_r = th.empty((0, cache["sh_rows_mps"].shape[1]), dtype=th.float32, device="mps")
            return empty_l, empty_l, empty_r, offs_mps
        nz = np.flatnonzero(lens)
        nz_starts = starts[nz]
        nz_lens = lens[nz]
        b_local = np.repeat(nz, nz_lens)
        cum = np.cumsum(nz_lens)
        base = np.repeat(nz_starts - (cum - nz_lens), nz_lens)
        row_idx = base + np.arange(total_rows)
        row_idx_mps = th.from_numpy(row_idx).to("mps")
        return th.from_numpy(b_local).to("mps"), cache["sh_a_mps"][row_idx_mps], cache["sh_rows_mps"][row_idx_mps], offs_mps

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
    ) -> dict[str, Any]:
        """Run full PPO `n_epochs` on MPS and return SB3-compatible logging aggregates."""
        cache = self._precompute_rollout_gpu(buf)
        on_np = cache["on_hand_np"]
        sh_np = cache["shop_phase_np"]
        total = buf.buffer_size * buf.n_envs

        pol = self.mps_policy
        pol.train(True)
        pnet = pol.mlp_extractor.policy_net
        ln0, lin1 = pnet[0], pnet[1]
        pnet_tail = pnet[2:]
        vf_ext = pol.vf_features_extractor
        lin1_s, lin2_s = pol.slot_head[0], pol.slot_head[2]

        entropy_losses: list[th.Tensor] = []
        pg_losses: list[th.Tensor] = []
        value_losses: list[th.Tensor] = []
        clip_fractions: list[th.Tensor] = []
        approx_kl_divs: list[th.Tensor] = []
        continue_training = True
        loss_t: th.Tensor | None = None
        n_epochs_ran = 0

        for epoch in range(n_epochs):
            approx_kl_divs = []
            perm_np = np.random.permutation(total)
            for start in range(0, total, batch_size):
                bi_np = perm_np[start : start + batch_size]
                B = len(bi_np)
                bi = th.from_numpy(bi_np).to("mps")

                b_sh, a_sh, rows_sh, sh_offs = self._gather_shop_rows_for_batch(cache, bi_np)
                idx_np = np.flatnonzero(on_np[bi_np])
                has_shop = bool(sh_np[bi_np].any())

                x_pi_act = cache["x_pi_act"][bi]
                vf_flat = cache["vf_flat"][bi]
                menu_b = cache["menu_stack"][bi]
                masks_b = cache["masks"][bi]
                act_b = cache["actions"][bi]
                olp_b = cache["old_log_probs"][bi]
                ret_b = cache["returns"][bi]
                adv_b = cache["advantages"][bi]
                if normalize_advantage and B > 1:
                    adv_b = (adv_b - adv_b.mean()) / (adv_b.std() + 1e-8)

                self.mps_optimizer.zero_grad(set_to_none=True)

                # 1. Actor trunk (exact ContigSparseLNLinear + full remaining actor tail)
                latent_pi = ContigSparseLNLinear.apply(x_pi_act, ln0.weight, ln0.bias, lin1.weight, lin1.bias, self.d_pi, ln0.eps)
                for layer in pnet_tail:
                    latent_pi = layer(latent_pi)

                # 2. Critic (bit-deterministic CSR segment sum + deterministic 300x8 embedding backward)
                h_sh = F.silu(vf_ext.vf_shop_row(_det_key_inputs(rows_sh, vf_ext.vf_key_emb)))
                sh_tot = _DetCSRSegSum.apply(h_sh, sh_offs, b_sh, B)
                zero = h_sh.new_zeros(B, v3_policy.VF_ROW)
                sh_top = zero.scatter_reduce(0, b_sh.unsqueeze(1).expand_as(h_sh), h_sh, "amax", include_self=False)
                jk_b = cache["jk"][bi]
                held_j_b = cache["held_j"][bi]
                vf_feat = th.cat([vf_flat, sh_tot, sh_top, (_det_emb(vf_ext.vf_key_emb, jk_b) * held_j_b.unsqueeze(-1)).sum(1)], dim=1)
                values = pol.value_net(pol.mlp_extractor.forward_critic(vf_feat)).flatten()

                # 3. Logits + compact menu bias + PooledMetalSlotHead
                logits = pol.action_net(latent_pi)
                logits_head = logits[:, :436] + (menu_b * pol.menu_weights).sum(-1)
                if len(idx_np) > 0:
                    idx = th.from_numpy(idx_np).to("mps")
                    bi_hand = th.from_numpy(bi_np[idx_np]).to("mps")
                    slot_out = PooledMetalSlotHead.apply(
                        cache["hand_card"][bi_hand], cache["lay"][bi_hand], cache["in_hand"][bi_hand],
                        menu_b[idx], latent_pi[idx],
                        lin1_s.weight, lin1_s.bias, lin2_s.weight, lin2_s.bias, self.scratch,
                    )
                    logits_head = logits_head.index_add(0, idx, slot_out)
                logits = th.cat([logits_head, logits[:, 436:]], dim=1)

                # 4. Shop head
                if has_shop:
                    shop_b = cache["shop_phase"][bi]
                    pooled_a = (_det_emb(pol.key_emb, jk_b) * held_j_b.unsqueeze(-1)).sum(1)
                    e_it = th.tanh(pol.shop_offer(th.cat([_det_emb(pol.key_emb, cache["it_key"][bi]), cache["it_rest"][bi]], -1)))
                    val_it = cache["val_it"][bi]
                    off_tot = (e_it * val_it).sum(1)
                    off_top = e_it.masked_fill(~val_it, -2.0).amax(1) * (cache["n_it"][bi] > 0).unsqueeze(1)
                    ctx_in = th.cat([latent_pi, cache["shop_ctx_flat"][bi], pooled_a, off_tot, off_top], -1)
                    z = _det_score_rows(pol, rows_sh, _DetCSRGather.apply(pol.shop_ctx(ctx_in), sh_offs, b_sh))
                    logits = th.where(shop_b.unsqueeze(1), -1e8, logits).index_put((b_sh, a_sh), z)

                # 5. Fused Metal 4 masked log_prob & entropy
                log_prob, entropy = MetalMaskedCat.apply(logits, masks_b, act_b)

                log_ratio = log_prob - olp_b
                ratio = th.exp(log_ratio)
                pg_loss = -th.min(adv_b * ratio, adv_b * th.clamp(ratio, 1 - clip_range, 1 + clip_range)).mean()

                if clip_range_vf is None:
                    v_pred = values
                else:
                    old_v = cache["old_values"][bi]
                    v_pred = old_v + th.clamp(values - old_v, -clip_range_vf, clip_range_vf)
                vf_loss = F.mse_loss(ret_b, v_pred)
                ent_loss = -entropy.mean()
                loss = pg_loss + ent_coef * ent_loss + vf_coef * vf_loss

                with th.no_grad():
                    kl_t = th.mean((ratio - 1) - log_ratio)
                    approx_kl_divs.append(kl_t)
                    pg_losses.append(pg_loss.detach())
                    value_losses.append(vf_loss.detach())
                    entropy_losses.append(ent_loss.detach())
                    clip_fractions.append((th.abs(ratio - 1) > clip_range).float().mean())
                    loss_t = loss.detach()

                if target_kl is not None:
                    approx_kl_div = float(kl_t.item())
                    if approx_kl_div > 1.5 * target_kl:
                        self.mps_optimizer.zero_grad(set_to_none=True)
                        self.cpu_policy.optimizer.zero_grad(set_to_none=True)
                        continue_training = False
                        if verbose >= 1:
                            print(f"Early stopping at step {epoch} due to reaching max kl: {approx_kl_div:.2f}")
                        break

                loss.backward()
                th.nn.utils.clip_grad_norm_(pol.parameters(), max_grad_norm)
                self.mps_optimizer.step()

            n_epochs_ran += 1
            if not continue_training:
                break

        th.mps.synchronize()
        self.sync_weights_to_cpu()
        return {
            "entropy_losses": [float(x) for x in th.stack(entropy_losses).cpu().tolist()] if entropy_losses else [],
            "pg_losses": [float(x) for x in th.stack(pg_losses).cpu().tolist()] if pg_losses else [],
            "value_losses": [float(x) for x in th.stack(value_losses).cpu().tolist()] if value_losses else [],
            "clip_fractions": [float(x) for x in th.stack(clip_fractions).cpu().tolist()] if clip_fractions else [],
            "approx_kl_divs": [float(x) for x in th.stack(approx_kl_divs).cpu().tolist()] if approx_kl_divs else [],
            "loss_val": float(loss_t.item()) if loss_t is not None else 0.0,
            "n_epochs_ran": n_epochs_ran,
        }
