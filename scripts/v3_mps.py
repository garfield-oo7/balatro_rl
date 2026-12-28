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

static inline float slot_act_eval(float x, int slot_act) {
    if (slot_act == 1) return metal::precise::divide(x, 1.0f + fabs(x));
    if (slot_act == 2) return (x > 0.0f) ? x : (0.1f * x);
    if (slot_act == 3) return isnan(x) ? x : clamp(x, -1.0f, 1.0f);
    if (slot_act == 4) return metal::precise::divide(x, 1.0f + metal::precise::exp(-x));
    return metal::precise::tanh(x);  // fast tanh returns 0 / NaN past 43.67 (v3_noao_s1)
}

static inline void slot_act_bwd_eval(float saved, int slot_act, thread float& h_out, thread float& d_out) {
    if (slot_act == 4) {
        float sig = metal::precise::divide(1.0f, 1.0f + metal::precise::exp(-saved));
        h_out = saved * sig;
        d_out = sig * (1.0f + saved * (1.0f - sig));
        return;
    }
    h_out = saved;
    if (slot_act == 1) {
        float sp = 1.0f - fabs(saved);
        d_out = sp * sp;
    } else if (slot_act == 2) {
        d_out = isnan(saved) ? saved : ((saved > 0.0f) ? 1.0f : 0.1f);
    } else if (slot_act == 3) {
        d_out = isnan(saved) ? saved : ((fabs(saved) < 1.0f) ? 1.0f : 0.0f);
    } else {
        d_out = 1.0f - saved * saved;
    }
}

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
    constant int&       slot_act     [[buffer(16)]], // 0=tanh, 1=softsign, 2=leaky_relu, 3=hardtanh, 4=silu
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

        float hj = slot_act_eval(acc, slot_act);
        h_out[b_base_h + s * 64 + j] = (slot_act == 4) ? acc : hj;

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
    constant int&       slot_act     [[buffer(16)]], // 0=tanh, 1=softsign, 2=leaky_relu, 3=hardtanh, 4=silu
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

            float hj, dact;
            slot_act_bwd_eval(h_in[b_base_h + s * 64 + j], slot_act, hj, dact);
            acc_w2 = fma(go_s, hj, acc_w2);
            float dh = go_s * w2_j * dact;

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
    float local_max = -INFINITY;

    #pragma unroll
    for (int i = 0; i < 9; i++) {
        int a = i * TG_SZ + (int)tid;
        uchar m = mk[a];
        float v = m ? lg[a] : -1e8f;
        mks[i] = m;
        vals[i] = v;
        if (m) local_max = max(local_max, v);
    }

    threadgroup float tg_max[8];
    threadgroup float tg_sum[8];
    threadgroup float tg_ent[8];

    float smax = simd_max(local_max);
    if (lane == 0) tg_max[sid] = smax;
    threadgroup_barrier(mem_flags::mem_threadgroup);
    if (sid == 0) {
        float x = (lane < 8) ? tg_max[lane] : -INFINITY;
        x = simd_max(x);
        if (lane == 0) tg_max[0] = x;
    }
    threadgroup_barrier(mem_flags::mem_threadgroup);
    float max_v = tg_max[0];
    bool any_legal = isfinite(max_v);
    if (!any_legal) max_v = -1e8f;

    float local_se = 0.0f;
    #pragma unroll
    for (int i = 0; i < 9; i++) {
        if (mks[i] || !any_legal) local_se += exp(vals[i] - max_v);
    }

    float sse = simd_sum(local_se);
    if (lane == 0) tg_sum[sid] = sse;
    threadgroup_barrier(mem_flags::mem_threadgroup);
    if (sid == 0) {
        float x = (lane < 8) ? tg_sum[lane] : 0.0f;
        x = simd_sum(x);
        if (lane == 0) tg_sum[0] = x;
    }
    threadgroup_barrier(mem_flags::mem_threadgroup);
    float log_sum = log(tg_sum[0]);

    float local_ent = 0.0f;
    #pragma unroll
    for (int i = 0; i < 9; i++) {
        if (mks[i]) {
            float lsm = (vals[i] - max_v) - log_sum;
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
            out_lse[2 * b + 0] = max_v;
            out_lse[2 * b + 1] = log_sum;
            long act = actions[b];
            float va = mk[act] ? lg[act] : -1e8f;
            out_lp[b] = (va - max_v) - log_sum;
        }
    }
}

kernel void masked_cat_bwd(
    device const float* logits   [[buffer(0)]], // (B, 2304)
    device const uchar* masks    [[buffer(1)]], // (B, 2304)
    device const long*  actions  [[buffer(2)]], // (B,)
    device const float* lse_in   [[buffer(3)]], // (B, 2) = (max_v, log_sum)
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

    float max_v = lse_in[2 * b + 0];
    float log_sum = lse_in[2 * b + 1];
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
            float lsm = (lg[a] - max_v) - log_sum;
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

_METAL_TURBO_SRC = r"""
#include <metal_stdlib>
using namespace metal;

constant int N_SLOTS = 436;
constant int A_DIM = 2304;

// 1. Fused Gather + Exact Sparse LayerNorm forward (1 read of x_all[bi[b]], separate tg_sum/tg_var -> zero WAR race).
kernel void sparse_ln_gather_fwd(
    device const float* x_all   [[buffer(0)]], // (Total, D_act)
    device const int*   bi      [[buffer(1)]], // (B,)
    device const float* ln_w    [[buffer(2)]], // (D_act,)
    device const float* ln_b    [[buffer(3)]], // (D_act,)
    device float*       xhat_o  [[buffer(4)]], // (B, D_act)
    device float*       y_o     [[buffer(5)]], // (B, D_act)
    device float*       zscale  [[buffer(6)]], // (B,)
    constant int&       D_act   [[buffer(7)]],
    constant int&       D       [[buffer(8)]],
    constant float&     eps     [[buffer(9)]],
    uint b [[threadgroup_position_in_grid]],
    uint tid [[thread_index_in_threadgroup]],
    uint lane [[thread_index_in_simdgroup]],
    uint sid [[simdgroup_index_in_threadgroup]])
{
    int src_row = bi[b];
    const device float* x = x_all + (size_t)src_row * D_act;
    device float* xh = xhat_o + (size_t)b * D_act;
    device float* yo = y_o + (size_t)b * D_act;

    threadgroup float tg_sum[8];
    threadgroup float tg_var[8];

    float lsum = 0.0f;
    for (int d = (int)tid; d < D_act; d += 256) lsum += x[d];
    float ss = simd_sum(lsum);
    if (lane == 0) tg_sum[sid] = ss;
    threadgroup_barrier(mem_flags::mem_threadgroup);
    if (sid == 0) {
        float v = (lane < 8) ? tg_sum[lane] : 0.0f;
        v = simd_sum(v);
        if (lane == 0) tg_sum[0] = v / (float)D;
    }
    threadgroup_barrier(mem_flags::mem_threadgroup);
    float mean = tg_sum[0];

    float lvar = 0.0f;
    for (int d = (int)tid; d < D_act; d += 256) {
        float df = x[d] - mean;
        lvar = fma(df, df, lvar);
    }
    float sv = simd_sum(lvar);
    if (lane == 0) tg_var[sid] = sv;
    threadgroup_barrier(mem_flags::mem_threadgroup);
    if (sid == 0) {
        float v = (lane < 8) ? tg_var[lane] : 0.0f;
        v = simd_sum(v);
        if (lane == 0) {
            float d_zero = (float)(D - D_act);
            float var = (v + d_zero * mean * mean) / (float)D;
            float rstd = rsqrt(var + eps);
            tg_var[0] = rstd;
            zscale[b] = -mean * rstd;
        }
    }
    threadgroup_barrier(mem_flags::mem_threadgroup);
    float rstd = tg_var[0];

    for (int d = (int)tid; d < D_act; d += 256) {
        float xhd = (x[d] - mean) * rstd;
        xh[d] = xhd;
        yo[d] = fma(xhd, ln_w[d], ln_b[d]);
    }
}

// 2. Fused Sparse Linear weight grad assembly (arbitrary hidden width H, zero th.cat allocation).
kernel void sparse_lin_gw_assemble(
    device const float* M       [[buffer(0)]], // (H, D_act) = grad_out.T @ xhat_act
    device const float* g_go_z  [[buffer(1)]], // (H,)
    device const float* g_lin_b [[buffer(2)]], // (H,)
    device const float* ln_w    [[buffer(3)]], // (D,)
    device const float* ln_b    [[buffer(4)]], // (D,)
    device float*       g_lin_w [[buffer(5)]], // (H, D)
    constant int&       H       [[buffer(6)]],
    constant int&       D_act   [[buffer(7)]],
    constant int&       D       [[buffer(8)]],
    uint2 gid [[thread_position_in_grid]])
{
    int d = (int)gid.x;
    int h = (int)gid.y;
    if (d >= D || h >= H) return;
    if (d < D_act) {
        g_lin_w[(size_t)h * D + d] = fma(M[(size_t)h * D_act + d], ln_w[d], g_lin_b[h] * ln_b[d]);
    } else {
        g_lin_w[(size_t)h * D + d] = fma(g_go_z[h], ln_w[d], g_lin_b[h] * ln_b[d]);
    }
}

// 3. Fused Slot Head one-hot prep (zero F.one_hot MPSGraph overhead; zeros padded rows [n_real..n_pad) cleanly).
kernel void slot_oh_prep(
    device const float* hc_all   [[buffer(0)]], // (Total, 8, 15)
    device const float* inh_all  [[buffer(1)]], // (Total, 8)
    device const int*   bi_hand  [[buffer(2)]], // (N_pad,)
    device float*       hc_out   [[buffer(3)]], // (N_pad, 8, 15)
    device float*       oh_out   [[buffer(4)]], // (N_pad, 8, 17)
    device float*       oh_sum   [[buffer(5)]], // (N_pad, 17)
    constant int&       n_real   [[buffer(6)]],
    uint n_idx [[threadgroup_position_in_grid]],
    uint c     [[thread_index_in_threadgroup]])
{
    device float* h_dst = hc_out + (size_t)n_idx * 120 + c * 15;
    device float* od = oh_out + (size_t)n_idx * 136 + c * 17;
    if ((int)n_idx >= n_real) {
        for (int k = 0; k < 15; k++) h_dst[k] = 0.0f;
        for (int k = 0; k < 17; k++) od[k] = 0.0f;
        for (int k = (int)c; k < 17; k += 8) oh_sum[(size_t)n_idx * 17 + k] = 0.0f;
        return;
    }
    int b = bi_hand[n_idx];
    const device float* h_src = hc_all + (size_t)b * 120 + c * 15;
    for (int k = 0; k < 15; k++) h_dst[k] = h_src[k];

    float inh = inh_all[(size_t)b * 8 + c];
    int rank = (int)rint(h_src[0] * 14.0f);
    float vis = (rank >= 2 && h_src[7] < 0.5f) ? inh : 0.0f;

    for (int k = 0; k < 17; k++) od[k] = 0.0f;
    int r_idx = clamp(rank - 2, 0, 12);
    int s_idx = clamp((int)rint(h_src[1] * 3.0f), 0, 3);
    if (vis != 0.0f) {
        od[r_idx] = vis;
        od[13 + s_idx] = vis;
    }

    threadgroup float tg_oh[8 * 17];
    for (int k = 0; k < 17; k++) tg_oh[c * 17 + k] = od[k];
    threadgroup_barrier(mem_flags::mem_threadgroup);
    for (int k = (int)c; k < 17; k += 8) {
        float s = 0.0f;
        for (int cc = 0; cc < 8; cc++) s += tg_oh[cc * 17 + k];
        oh_sum[(size_t)n_idx * 17 + k] = s;
    }
}

static inline float slot_act_eval_t(float x, int slot_act) {
    if (slot_act == 1) return metal::precise::divide(x, 1.0f + fabs(x));
    if (slot_act == 2) return (x > 0.0f) ? x : (0.1f * x);
    if (slot_act == 3) return isnan(x) ? x : clamp(x, -1.0f, 1.0f);
    if (slot_act == 4) return metal::precise::divide(x, 1.0f + metal::precise::exp(-x));
    return metal::precise::tanh(x);
}

static inline void slot_act_bwd_eval_t(float saved, int slot_act, thread float& h_out, thread float& d_out) {
    if (slot_act == 4) {
        float sig = metal::precise::divide(1.0f, 1.0f + metal::precise::exp(-saved));
        h_out = saved * sig;
        d_out = sig * (1.0f + saved * (1.0f - sig));
        return;
    }
    h_out = saved;
    if (slot_act == 1) {
        float sp = 1.0f - fabs(saved);
        d_out = sp * sp;
    } else if (slot_act == 2) {
        d_out = isnan(saved) ? saved : ((saved > 0.0f) ? 1.0f : 0.1f);
    } else if (slot_act == 3) {
        d_out = isnan(saved) ? saved : ((fabs(saved) < 1.0f) ? 1.0f : 0.0f);
    } else {
        d_out = 1.0f - saved * saved;
    }
}

// 4. Barrier-free 32-lane SIMDgroup Slot Forward (2 hidden dims/lane, simd_shuffle for pm/menu, 0 barriers in loop!).
kernel void slot_fwd_simd(
    device const float* hc_all       [[buffer(0)]],  // (Total, 8, 15)
    device const float* card_proj    [[buffer(1)]],  // (N_pad, 8, 64)
    device const float* dec_proj     [[buffer(2)]],  // (N_pad, 64)
    device const float* lay_proj     [[buffer(3)]],  // (36, 436, 64)
    device const float* menu_all     [[buffer(4)]],  // (Total, 436, 5)
    device const uchar* card_idx     [[buffer(5)]],  // (36, 436, 5)
    device const uchar* card_cnt     [[buffer(6)]],  // (36, 436)
    device const int*   lay_all      [[buffer(7)]],  // (Total,)
    device const int*   lay_nslots   [[buffer(8)]],  // (36,)
    device const int*   bi_hand      [[buffer(9)]],  // (N_pad,)
    device const float* w_max        [[buffer(10)]], // (64, 15)
    device const float* w_menu       [[buffer(11)]], // (64, 5)
    device const float* w2           [[buffer(12)]], // (64,)
    device const float* b2           [[buffer(13)]], // (1,)
    device float*       h_out        [[buffer(14)]], // (N_pad, 436, 64)
    device float*       out          [[buffer(15)]], // (N_pad, 436)
    constant int&       chunks       [[buffer(16)]],
    constant int&       slot_act     [[buffer(17)]], // 0=tanh, 1=softsign, 2=leaky_relu, 3=hardtanh, 4=silu
    uint2 tgp [[threadgroup_position_in_grid]],
    uint lane [[thread_index_in_simdgroup]])
{
    int n_idx = (int)tgp.y;
    int chunk = (int)tgp.x;
    int j0 = (int)lane;
    int j1 = j0 + 32;

    int b_orig = bi_hand[n_idx];
    int lay = lay_all[b_orig];
    int n_valid = lay_nslots[lay];

    int slots_per_chunk = (N_SLOTS + chunks - 1) / chunks;
    int s_start = chunk * slots_per_chunk;
    int s_end = min(s_start + slots_per_chunk, N_SLOTS);

    threadgroup float tg_hc[9 * 15];
    threadgroup float tg_cp[8 * 64];

    for (int idx = j0; idx < 120; idx += 32) tg_hc[idx] = hc_all[(size_t)b_orig * 120 + idx];
    if (j0 < 15) tg_hc[120 + j0] = 0.0f;
    for (int idx = j0; idx < 512; idx += 32) tg_cp[idx] = card_proj[(size_t)n_idx * 512 + idx];
    simdgroup_barrier(mem_flags::mem_threadgroup);

    float dec0 = dec_proj[(size_t)n_idx * 64 + j0];
    float dec1 = dec_proj[(size_t)n_idx * 64 + j1];
    float w2_0 = w2[j0];
    float w2_1 = w2[j1];
    float b2_val = b2[0];

    float wm0[15], wm1[15];
    for (int k = 0; k < 15; k++) {
        wm0[k] = w_max[j0 * 15 + k];
        wm1[k] = w_max[j1 * 15 + k];
    }
    float wmn0[5], wmn1[5];
    for (int k = 0; k < 5; k++) {
        wmn0[k] = w_menu[j0 * 5 + k];
        wmn1[k] = w_menu[j1 * 5 + k];
    }

    int lay_base_proj = lay * N_SLOTS * 64;
    int lay_base_idx = lay * N_SLOTS * 5;
    int lay_base_cnt = lay * N_SLOTS;
    size_t b_base_h = (size_t)n_idx * N_SLOTS * 64;
    size_t b_base_out = (size_t)n_idx * N_SLOTS;
    size_t b_base_menu = (size_t)b_orig * N_SLOTS * 5;

    for (int s = s_start; s < s_end; s++) {
        if (s >= n_valid) {
            if (j0 == 0) out[b_base_out + s] = 0.0f;
            continue;
        }
        int cnt = (int)card_cnt[lay_base_cnt + s];
        int c0 = (int)card_idx[lay_base_idx + s * 5 + 0];
        int c1 = (int)card_idx[lay_base_idx + s * 5 + 1];
        int c2 = (int)card_idx[lay_base_idx + s * 5 + 2];
        int c3 = (int)card_idx[lay_base_idx + s * 5 + 3];
        int c4 = (int)card_idx[lay_base_idx + s * 5 + 4];

        float my_val = 0.0f;
        if (j0 < 15) {
            float m = tg_hc[c0 * 15 + j0];
            m = max(m, tg_hc[c1 * 15 + j0]);
            m = max(m, tg_hc[c2 * 15 + j0]);
            m = max(m, tg_hc[c3 * 15 + j0]);
            m = max(m, tg_hc[c4 * 15 + j0]);
            my_val = m;
        } else if (j0 < 20) {
            my_val = menu_all[b_base_menu + s * 5 + (j0 - 15)];
        }

        float acc0 = dec0 + lay_proj[lay_base_proj + s * 64 + j0] + tg_cp[c0 * 64 + j0];
        float acc1 = dec1 + lay_proj[lay_base_proj + s * 64 + j1] + tg_cp[c0 * 64 + j1];
        if (cnt > 1) { acc0 += tg_cp[c1 * 64 + j0]; acc1 += tg_cp[c1 * 64 + j1]; }
        if (cnt > 2) { acc0 += tg_cp[c2 * 64 + j0]; acc1 += tg_cp[c2 * 64 + j1]; }
        if (cnt > 3) { acc0 += tg_cp[c3 * 64 + j0]; acc1 += tg_cp[c3 * 64 + j1]; }
        if (cnt > 4) { acc0 += tg_cp[c4 * 64 + j0]; acc1 += tg_cp[c4 * 64 + j1]; }

        #pragma unroll
        for (int k = 0; k < 15; k++) {
            float pmk = simd_shuffle(my_val, (ushort)k);
            acc0 = fma(pmk, wm0[k], acc0);
            acc1 = fma(pmk, wm1[k], acc1);
        }
        #pragma unroll
        for (int k = 0; k < 5; k++) {
            float mnk = simd_shuffle(my_val, (ushort)(15 + k));
            acc0 = fma(mnk, wmn0[k], acc0);
            acc1 = fma(mnk, wmn1[k], acc1);
        }

        float h0 = slot_act_eval_t(acc0, slot_act);
        float h1 = slot_act_eval_t(acc1, slot_act);
        h_out[b_base_h + s * 64 + j0] = (slot_act == 4) ? acc0 : h0;
        h_out[b_base_h + s * 64 + j1] = (slot_act == 4) ? acc1 : h1;

        float ssum = simd_sum(fma(h0, w2_0, h1 * w2_1));
        if (j0 == 0) out[b_base_out + s] = ssum + b2_val;
    }
}

// 5. Barrier-free 32-lane SIMDgroup Slot Backward (2 hidden dims/lane, deterministic bucketed reduction).
kernel void slot_bwd_simd(
    device const float* grad_out     [[buffer(0)]],  // (N_pad, 436)
    device const float* h_in         [[buffer(1)]],  // (N_pad, 436, 64)
    device const float* hc_all       [[buffer(2)]],  // (Total, 8, 15)
    device const float* menu_all     [[buffer(3)]],  // (Total, 436, 5)
    device const float* lay_static   [[buffer(4)]],  // (36, 436, 3)
    device const uchar* card_idx     [[buffer(5)]],  // (36, 436, 5)
    device const uchar* card_cnt     [[buffer(6)]],  // (36, 436)
    device const int*   lay_all      [[buffer(7)]],  // (Total,)
    device const int*   lay_nslots   [[buffer(8)]],  // (36,)
    device const int*   bi_hand      [[buffer(9)]],  // (N_pad,)
    device const float* w2           [[buffer(10)]], // (64,)
    device float*       g_dec_out    [[buffer(11)]], // (N_pad, 64)
    device float*       g_card_out   [[buffer(12)]], // (N_pad, 8, 64)
    device float*       part_gw      [[buffer(13)]], // (NUM_BUCKETS, 64, 25)
    device float*       part_gb2     [[buffer(14)]], // (NUM_BUCKETS,)
    constant int&       N_real       [[buffer(15)]],
    constant int&       n_buckets    [[buffer(16)]],
    constant int&       slot_act     [[buffer(17)]], // 0=tanh, 1=softsign, 2=leaky_relu, 3=hardtanh, 4=silu
    uint tgp_x [[threadgroup_position_in_grid]],
    uint lane [[thread_index_in_simdgroup]])
{
    int bucket = (int)tgp_x;
    int j0 = (int)lane;
    int j1 = j0 + 32;
    float w2_0 = w2[j0];
    float w2_1 = w2[j1];

    float acc_wmax0[15], acc_wmax1[15];
    for (int k = 0; k < 15; k++) { acc_wmax0[k] = 0.0f; acc_wmax1[k] = 0.0f; }
    float acc_wmenu0[5], acc_wmenu1[5];
    for (int k = 0; k < 5; k++) { acc_wmenu0[k] = 0.0f; acc_wmenu1[k] = 0.0f; }
    float acc_wlay0[3] = {0,0,0}, acc_wlay1[3] = {0,0,0};
    float acc_w2_0 = 0.0f, acc_w2_1 = 0.0f;
    float acc_b1_0 = 0.0f, acc_b1_1 = 0.0f;
    float acc_b2 = 0.0f;

    threadgroup float tg_hc[9 * 15];
    if (j0 < 15) tg_hc[120 + j0] = 0.0f;

    for (int n_idx = bucket; n_idx < N_real; n_idx += n_buckets) {
        int b_orig = bi_hand[n_idx];
        int lay = lay_all[b_orig];
        int n_valid = lay_nslots[lay];

        for (int idx = j0; idx < 120; idx += 32) tg_hc[idx] = hc_all[(size_t)b_orig * 120 + idx];
        simdgroup_barrier(mem_flags::mem_threadgroup);

        float g_dec0 = 0.0f, g_dec1 = 0.0f;
        float g_card0[8] = {0,0,0,0,0,0,0,0};
        float g_card1[8] = {0,0,0,0,0,0,0,0};

        int lay_base_idx = lay * N_SLOTS * 5;
        int lay_base_cnt = lay * N_SLOTS;
        int lay_base_stat = lay * N_SLOTS * 3;
        size_t b_base_h = (size_t)n_idx * N_SLOTS * 64;
        size_t b_base_go = (size_t)n_idx * N_SLOTS;
        size_t b_base_menu = (size_t)b_orig * N_SLOTS * 5;

        for (int s = 0; s < n_valid; s++) {
            float go_s = grad_out[b_base_go + s];
            if (j0 == 0) acc_b2 += go_s;

            int cnt = (int)card_cnt[lay_base_cnt + s];
            int c0 = (int)card_idx[lay_base_idx + s * 5 + 0];
            int c1 = (int)card_idx[lay_base_idx + s * 5 + 1];
            int c2 = (int)card_idx[lay_base_idx + s * 5 + 2];
            int c3 = (int)card_idx[lay_base_idx + s * 5 + 3];
            int c4 = (int)card_idx[lay_base_idx + s * 5 + 4];

            float my_val = 0.0f;
            if (j0 < 15) {
                float m = tg_hc[c0 * 15 + j0];
                m = max(m, tg_hc[c1 * 15 + j0]);
                m = max(m, tg_hc[c2 * 15 + j0]);
                m = max(m, tg_hc[c3 * 15 + j0]);
                m = max(m, tg_hc[c4 * 15 + j0]);
                my_val = m;
            } else if (j0 < 20) {
                my_val = menu_all[b_base_menu + s * 5 + (j0 - 15)];
            } else if (j0 < 23) {
                my_val = lay_static[lay_base_stat + s * 3 + (j0 - 20)];
            }

            float h0, d0, h1, d1;
            slot_act_bwd_eval_t(h_in[b_base_h + s * 64 + j0], slot_act, h0, d0);
            slot_act_bwd_eval_t(h_in[b_base_h + s * 64 + j1], slot_act, h1, d1);
            acc_w2_0 = fma(go_s, h0, acc_w2_0);
            acc_w2_1 = fma(go_s, h1, acc_w2_1);
            float dh0 = go_s * w2_0 * d0;
            float dh1 = go_s * w2_1 * d1;

            g_dec0 += dh0; g_dec1 += dh1;
            acc_b1_0 += dh0; acc_b1_1 += dh1;
            g_card0[c0] += dh0; g_card1[c0] += dh1;
            if (cnt > 1) { g_card0[c1] += dh0; g_card1[c1] += dh1; }
            if (cnt > 2) { g_card0[c2] += dh0; g_card1[c2] += dh1; }
            if (cnt > 3) { g_card0[c3] += dh0; g_card1[c3] += dh1; }
            if (cnt > 4) { g_card0[c4] += dh0; g_card1[c4] += dh1; }

            #pragma unroll
            for (int k = 0; k < 15; k++) {
                float pmk = simd_shuffle(my_val, (ushort)k);
                acc_wmax0[k] = fma(dh0, pmk, acc_wmax0[k]);
                acc_wmax1[k] = fma(dh1, pmk, acc_wmax1[k]);
            }
            #pragma unroll
            for (int k = 0; k < 5; k++) {
                float mnk = simd_shuffle(my_val, (ushort)(15 + k));
                acc_wmenu0[k] = fma(dh0, mnk, acc_wmenu0[k]);
                acc_wmenu1[k] = fma(dh1, mnk, acc_wmenu1[k]);
            }
            float ls0 = simd_shuffle(my_val, 20);
            float ls1 = simd_shuffle(my_val, 21);
            float ls2 = simd_shuffle(my_val, 22);
            acc_wlay0[0] = fma(dh0, ls0, acc_wlay0[0]); acc_wlay1[0] = fma(dh1, ls0, acc_wlay1[0]);
            acc_wlay0[1] = fma(dh0, ls1, acc_wlay0[1]); acc_wlay1[1] = fma(dh1, ls1, acc_wlay1[1]);
            acc_wlay0[2] = fma(dh0, ls2, acc_wlay0[2]); acc_wlay1[2] = fma(dh1, ls2, acc_wlay1[2]);
        }

        g_dec_out[(size_t)n_idx * 64 + j0] = g_dec0;
        g_dec_out[(size_t)n_idx * 64 + j1] = g_dec1;
        for (int c = 0; c < 8; c++) {
            g_card_out[(size_t)n_idx * 512 + c * 64 + j0] = g_card0[c];
            g_card_out[(size_t)n_idx * 512 + c * 64 + j1] = g_card1[c];
        }
    }

    int base0 = (bucket * 64 + j0) * 25;
    int base1 = (bucket * 64 + j1) * 25;
    for (int k = 0; k < 15; k++) { part_gw[base0 + k] = acc_wmax0[k]; part_gw[base1 + k] = acc_wmax1[k]; }
    for (int k = 0; k < 5; k++)  { part_gw[base0 + 15 + k] = acc_wmenu0[k]; part_gw[base1 + 15 + k] = acc_wmenu1[k]; }
    for (int k = 0; k < 3; k++)  { part_gw[base0 + 20 + k] = acc_wlay0[k]; part_gw[base1 + 20 + k] = acc_wlay1[k]; }
    part_gw[base0 + 23] = acc_w2_0; part_gw[base1 + 23] = acc_w2_1;
    part_gw[base0 + 24] = acc_b1_0; part_gw[base1 + 24] = acc_b1_1;
    if (j0 == 0) part_gb2[bucket] = acc_b2;
}

// 6. Deterministic Fused CSR Segment Sum + Max (replaces _DetCSRSegSum + scatter_reduce("amax")).
kernel void csr_seg_sum_max_fwd(
    device const float* h       [[buffer(0)]], // (P_pad, D)
    device const int*   offs    [[buffer(1)]], // (B + 1,)
    device float*       out_sum [[buffer(2)]], // (B, D)
    device float*       out_max [[buffer(3)]], // (B, D)
    constant int&       D       [[buffer(4)]],
    uint2 gid [[thread_position_in_grid]])
{
    int j = (int)gid.x;
    int b = (int)gid.y;
    if (j >= D) return;
    int s = offs[b];
    int e = offs[b + 1];
    if (s == e) {
        out_sum[(size_t)b * D + j] = 0.0f;
        out_max[(size_t)b * D + j] = 0.0f;
        return;
    }
    float acc = h[(size_t)s * D + j];
    float mx = acc;
    for (int r = s + 1; r < e; r++) {
        float v = h[(size_t)r * D + j];
        acc += v;
        if (v > mx) mx = v;
    }
    out_sum[(size_t)b * D + j] = acc;
    out_max[(size_t)b * D + j] = mx;
}

kernel void csr_seg_sum_max_bwd(
    device const float* h       [[buffer(0)]], // (P_pad, D)
    device const int*   offs    [[buffer(1)]], // (B + 1,)
    device const float* out_max [[buffer(2)]], // (B, D)
    device const float* g_sum   [[buffer(3)]], // (B, D)
    device const float* g_max   [[buffer(4)]], // (B, D)
    device float*       g_h     [[buffer(5)]], // (P_pad, D)
    constant int&       D       [[buffer(6)]],
    uint2 gid [[thread_position_in_grid]])
{
    int j = (int)gid.x;
    int b = (int)gid.y;
    if (j >= D) return;
    int s = offs[b];
    int e = offs[b + 1];
    if (s == e) return;
    float gs = g_sum[(size_t)b * D + j];
    float gm = g_max[(size_t)b * D + j];
    float mx = out_max[(size_t)b * D + j];
    // Match PyTorch zero.scatter_reduce(..., "amax", include_self=False): when mx == 0.0f, PyTorch's
    // backward counts the zero-initialized destination in the tie divisor (+1).
    int n_ties = (mx == 0.0f) ? 1 : 0;
    for (int r = s; r < e; r++) {
        if (h[(size_t)r * D + j] == mx) n_ties++;
    }
    float gm_each = (n_ties > 0) ? (gm / (float)n_ties) : 0.0f;
    for (int r = s; r < e; r++) {
        g_h[(size_t)r * D + j] = gs + ((h[(size_t)r * D + j] == mx) ? gm_each : 0.0f);
    }
}

// 7. Fused Logits Assembly + Masked Categorical Forward & Backward (separate tg_max/tg_sum/tg_ent -> zero WAR race).
kernel void fused_logits_cat_fwd(
    device const float* base_lg   [[buffer(0)]],  // (B, 2304)
    device const float* menu_all  [[buffer(1)]],  // (Total, 436, 5)
    device const float* menu_w    [[buffer(2)]],  // (5,)
    device const float* slot_out  [[buffer(3)]],  // (N_h_pad, 436)
    device const int*   hand_row  [[buffer(4)]],  // (B,) -1 if not hand, else 0..N_h_real-1
    device const uchar* shop_b    [[buffer(5)]],  // (B,)
    device const int*   sh_offs   [[buffer(6)]],  // (B+1,)
    device const int*   sh_a      [[buffer(7)]],  // (P_pad,)
    device const float* z_shop    [[buffer(8)]],  // (P_pad,)
    device const uchar* masks_all [[buffer(9)]],  // (Total, 2304)
    device const int*   bi        [[buffer(10)]], // (B,)
    device const long*  actions   [[buffer(11)]], // (B,)
    device float*       eff_lg    [[buffer(12)]], // (B, 2304)
    device float*       out_lp    [[buffer(13)]], // (B,)
    device float*       out_ent   [[buffer(14)]], // (B,)
    device float*       out_lse   [[buffer(15)]], // (B,)
    uint b [[threadgroup_position_in_grid]],
    uint tid [[thread_index_in_threadgroup]],
    uint lane [[thread_index_in_simdgroup]],
    uint sid [[simdgroup_index_in_threadgroup]])
{
    int b_orig = bi[b];
    const device float* blg = base_lg + (size_t)b * A_DIM;
    const device uchar* mk = masks_all + (size_t)b_orig * A_DIM;
    device float* elg = eff_lg + (size_t)b * A_DIM;

    uchar is_shop = shop_b[b];
    int hrow = hand_row[b];
    float mw0 = menu_w[0], mw1 = menu_w[1], mw2 = menu_w[2], mw3 = menu_w[3], mw4 = menu_w[4];
    const device float* mn = menu_all + (size_t)b_orig * N_SLOTS * 5;
    const device float* so = (hrow >= 0) ? (slot_out + (size_t)hrow * N_SLOTS) : nullptr;

    float vals[9];
    uchar mks[9];

    if (!is_shop) {
        #pragma unroll
        for (int i = 0; i < 9; i++) {
            int a = i * 256 + (int)tid;
            float v = blg[a];
            if (a < N_SLOTS) {
                const device float* mna = mn + a * 5;
                v += mw0 * mna[0] + mw1 * mna[1] + mw2 * mna[2] + mw3 * mna[3] + mw4 * mna[4];
                if (hrow >= 0) v += so[a];
            }
            elg[a] = v;
            uchar m = mk[a];
            mks[i] = m;
            vals[i] = m ? v : -1e8f;
        }
    } else {
        #pragma unroll
        for (int i = 0; i < 9; i++) {
            int a = i * 256 + (int)tid;
            elg[a] = -1e8f;
        }
        threadgroup_barrier(mem_flags::mem_device);
        int s = sh_offs[b];
        int e = sh_offs[b + 1];
        for (int r = s + (int)tid; r < e; r += 256) {
            elg[sh_a[r]] = z_shop[r];
        }
        threadgroup_barrier(mem_flags::mem_device);
        #pragma unroll
        for (int i = 0; i < 9; i++) {
            int a = i * 256 + (int)tid;
            uchar m = mk[a];
            mks[i] = m;
            vals[i] = m ? elg[a] : -1e8f;
        }
    }

    int act = (int)actions[b];
    float local_max = -INFINITY;
    threadgroup float tg_act_val;
    if (tid == 0) tg_act_val = -1e8f;
    threadgroup_barrier(mem_flags::mem_threadgroup);

    #pragma unroll
    for (int i = 0; i < 9; i++) {
        int a = i * 256 + (int)tid;
        if (mks[i]) local_max = max(local_max, vals[i]);
        if (a == act) tg_act_val = vals[i];
    }

    threadgroup float tg_max[8];
    threadgroup float tg_sum[8];
    threadgroup float tg_ent[8];

    float smax = simd_max(local_max);
    if (lane == 0) tg_max[sid] = smax;
    threadgroup_barrier(mem_flags::mem_threadgroup);
    if (sid == 0) {
        float x = (lane < 8) ? tg_max[lane] : -INFINITY;
        x = simd_max(x);
        if (lane == 0) tg_max[0] = x;
    }
    threadgroup_barrier(mem_flags::mem_threadgroup);
    float max_v = tg_max[0];
    bool any_legal = isfinite(max_v);
    if (!any_legal) max_v = -1e8f;

    float local_se = 0.0f;
    #pragma unroll
    for (int i = 0; i < 9; i++) {
        if (mks[i] || !any_legal) local_se += exp(vals[i] - max_v);
    }
    float sse = simd_sum(local_se);
    if (lane == 0) tg_sum[sid] = sse;
    threadgroup_barrier(mem_flags::mem_threadgroup);
    if (sid == 0) {
        float x = (lane < 8) ? tg_sum[lane] : 0.0f;
        x = simd_sum(x);
        if (lane == 0) tg_sum[0] = x;
    }
    threadgroup_barrier(mem_flags::mem_threadgroup);
    float log_sum = log(tg_sum[0]);

    float local_ent = 0.0f;
    #pragma unroll
    for (int i = 0; i < 9; i++) {
        if (mks[i]) {
            float lsm = (vals[i] - max_v) - log_sum;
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
            out_lse[2 * b + 0] = max_v;
            out_lse[2 * b + 1] = log_sum;
            out_lp[b] = (tg_act_val - max_v) - log_sum;
        }
    }
}

kernel void fused_logits_cat_bwd(
    device const float* eff_lg     [[buffer(0)]],  // (B, 2304)
    device const float* menu_all   [[buffer(1)]],  // (Total, 436, 5)
    device const int*   hand_row   [[buffer(2)]],  // (B,)
    device const uchar* shop_b     [[buffer(3)]],  // (B,)
    device const int*   sh_offs    [[buffer(4)]],  // (B+1,)
    device const int*   sh_a       [[buffer(5)]],  // (P_pad,)
    device const uchar* masks_all  [[buffer(6)]],  // (Total, 2304)
    device const int*   bi         [[buffer(7)]],  // (B,)
    device const long*  actions    [[buffer(8)]],  // (B,)
    device const float* lse_in     [[buffer(9)]],  // (B, 2) = (max_v, log_sum)
    device const float* ent_in     [[buffer(10)]], // (B,)
    device const float* g_lp_in    [[buffer(11)]], // (B,)
    device const float* g_ent_in   [[buffer(12)]], // (B,)
    device float*       g_base_lg  [[buffer(13)]], // (B, 2304)
    device float*       g_slot_out [[buffer(14)]], // (N_h_pad, 436)
    device float*       g_z_shop   [[buffer(15)]], // (P_pad,)
    device float*       part_gmw   [[buffer(16)]], // (B, 5)
    uint b [[threadgroup_position_in_grid]],
    uint tid [[thread_index_in_threadgroup]],
    uint lane [[thread_index_in_simdgroup]],
    uint sid [[simdgroup_index_in_threadgroup]])
{
    int b_orig = bi[b];
    const device float* elg = eff_lg + (size_t)b * A_DIM;
    const device uchar* mk = masks_all + (size_t)b_orig * A_DIM;
    device float* gblg = g_base_lg + (size_t)b * A_DIM;

    float max_v = lse_in[2 * b + 0];
    float log_sum = lse_in[2 * b + 1];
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
        int a = i * 256 + (int)tid;
        uchar m = mk[a];
        mks[i] = m;
        if (m) {
            float lsm = (elg[a] - max_v) - log_sum;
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

    uchar is_shop = shop_b[b];
    int hrow = hand_row[b];
    const device float* mn = menu_all + (size_t)b_orig * N_SLOTS * 5;
    device float* gso = (hrow >= 0) ? (g_slot_out + (size_t)hrow * N_SLOTS) : nullptr;

    float l_gmw[5] = {0,0,0,0,0};

    if (!is_shop) {
        #pragma unroll
        for (int i = 0; i < 9; i++) {
            int a = i * 256 + (int)tid;
            float gl = 0.0f;
            if (mks[i]) {
                float p = p_v[i];
                float d_lp = ((a == act) ? 1.0f : 0.0f) - p;
                float d_ent = -p * ((lsm_v[i] + 1.0f) + H - sum_mp);
                gl = g_lp * d_lp + g_ent * d_ent;
            }
            gblg[a] = gl;
            if (a < N_SLOTS) {
                if (hrow >= 0) gso[a] = gl;
                const device float* mna = mn + a * 5;
                l_gmw[0] = fma(gl, mna[0], l_gmw[0]);
                l_gmw[1] = fma(gl, mna[1], l_gmw[1]);
                l_gmw[2] = fma(gl, mna[2], l_gmw[2]);
                l_gmw[3] = fma(gl, mna[3], l_gmw[3]);
                l_gmw[4] = fma(gl, mna[4], l_gmw[4]);
            }
        }
        threadgroup float tg_mw[8][5];
        for (int k = 0; k < 5; k++) {
            float sk = simd_sum(l_gmw[k]);
            if (lane == 0) tg_mw[sid][k] = sk;
        }
        threadgroup_barrier(mem_flags::mem_threadgroup);
        if (sid == 0 && lane < 5) {
            float s = 0.0f;
            for (int r = 0; r < 8; r++) s += tg_mw[r][lane];
            part_gmw[b * 5 + lane] = s;
        }
    } else {
        #pragma unroll
        for (int i = 0; i < 9; i++) {
            int a = i * 256 + (int)tid;
            gblg[a] = 0.0f;
            if (hrow >= 0 && a < N_SLOTS) gso[a] = 0.0f;
        }
        if (tid < 5) part_gmw[b * 5 + tid] = 0.0f;
        int s = sh_offs[b];
        int e = sh_offs[b + 1];
        for (int r = s + (int)tid; r < e; r += 256) {
            int a = sh_a[r];
            float gl = 0.0f;
            if (mk[a]) {
                float lsm = (elg[a] - max_v) - log_sum;
                float p = exp(lsm);
                float d_lp = ((a == act) ? 1.0f : 0.0f) - p;
                float d_ent = -p * ((lsm + 1.0f) + H - sum_mp);
                gl = g_lp * d_lp + g_ent * d_ent;
            }
            g_z_shop[r] = gl;
        }
    }
}

// 8. Fused Multi-Tensor Gradient Clipping (replaces ~50ms PyTorch clip_grad_norm_ with ~2.7ms Metal kernels).
kernel void grad_norm_sq_8(
    device const float* g0 [[buffer(0)]], constant int& n0 [[buffer(1)]],
    device const float* g1 [[buffer(2)]], constant int& n1 [[buffer(3)]],
    device const float* g2 [[buffer(4)]], constant int& n2 [[buffer(5)]],
    device const float* g3 [[buffer(6)]], constant int& n3 [[buffer(7)]],
    device const float* g4 [[buffer(8)]], constant int& n4 [[buffer(9)]],
    device const float* g5 [[buffer(10)]], constant int& n5 [[buffer(11)]],
    device const float* g6 [[buffer(12)]], constant int& n6 [[buffer(13)]],
    device const float* g7 [[buffer(14)]], constant int& n7 [[buffer(15)]],
    device float*       out_sq [[buffer(16)]],
    constant int&       tgs_per_t [[buffer(17)]],
    constant int&       out_offset [[buffer(18)]],
    uint2 tgp [[threadgroup_position_in_grid]],
    uint tid [[thread_index_in_threadgroup]],
    uint lane [[thread_index_in_simdgroup]],
    uint sid [[simdgroup_index_in_threadgroup]])
{
    int which = (int)tgp.y;
    int blk = (int)tgp.x;
    const device float* ptr = nullptr;
    int n = 0;
    if (which == 0) { ptr = g0; n = n0; }
    else if (which == 1) { ptr = g1; n = n1; }
    else if (which == 2) { ptr = g2; n = n2; }
    else if (which == 3) { ptr = g3; n = n3; }
    else if (which == 4) { ptr = g4; n = n4; }
    else if (which == 5) { ptr = g5; n = n5; }
    else if (which == 6) { ptr = g6; n = n6; }
    else { ptr = g7; n = n7; }

    float acc = 0.0f;
    int stride = tgs_per_t * 256;
    for (int i = blk * 256 + (int)tid; i < n; i += stride) {
        float v = ptr[i];
        acc = fma(v, v, acc);
    }
    threadgroup float tg[8];
    float s = simd_sum(acc);
    if (lane == 0) tg[sid] = s;
    threadgroup_barrier(mem_flags::mem_threadgroup);
    if (sid == 0) {
        float v = (lane < 8) ? tg[lane] : 0.0f;
        v = simd_sum(v);
        if (lane == 0) out_sq[out_offset + which * tgs_per_t + blk] = v;
    }
}

kernel void grad_clip_scale_reduce(
    device const float* part_sq [[buffer(0)]],
    device float*       scale_o [[buffer(1)]],
    constant int&       count   [[buffer(2)]],
    constant float&     max_n   [[buffer(3)]],
    uint tid [[thread_index_in_threadgroup]],
    uint lane [[thread_index_in_simdgroup]],
    uint sid [[simdgroup_index_in_threadgroup]])
{
    float acc = 0.0f;
    for (int i = (int)tid; i < count; i += 256) acc += part_sq[i];
    threadgroup float tg[8];
    float s = simd_sum(acc);
    if (lane == 0) tg[sid] = s;
    threadgroup_barrier(mem_flags::mem_threadgroup);
    if (sid == 0) {
        float v = (lane < 8) ? tg[lane] : 0.0f;
        v = simd_sum(v);
        if (lane == 0) {
            float norm = sqrt(v);
            float coef = max_n / (norm + 1e-6f);
            // IEEE-754: NaN >= 1.0f is false, so NaN propagates faithfully like torch.clamp(..., max=1.0).
            scale_o[0] = (coef >= 1.0f) ? 1.0f : coef;
        }
    }
}

kernel void grad_scale_8_strided(
    device float* g0 [[buffer(0)]], constant int& n0 [[buffer(1)]],
    device float* g1 [[buffer(2)]], constant int& n1 [[buffer(3)]],
    device float* g2 [[buffer(4)]], constant int& n2 [[buffer(5)]],
    device float* g3 [[buffer(6)]], constant int& n3 [[buffer(7)]],
    device float* g4 [[buffer(8)]], constant int& n4 [[buffer(9)]],
    device float* g5 [[buffer(10)]], constant int& n5 [[buffer(11)]],
    device float* g6 [[buffer(12)]], constant int& n6 [[buffer(13)]],
    device float* g7 [[buffer(14)]], constant int& n7 [[buffer(15)]],
    device const float* scale_in [[buffer(16)]],
    constant int& tgs_per_t [[buffer(17)]],
    uint2 tgp [[threadgroup_position_in_grid]],
    uint tid [[thread_index_in_threadgroup]])
{
    float sc = scale_in[0];
    if (sc == 1.0f) return;
    int which = (int)tgp.y;
    int blk = (int)tgp.x;
    device float* ptr = nullptr;
    int n = 0;
    if (which == 0) { ptr = g0; n = n0; }
    else if (which == 1) { ptr = g1; n = n1; }
    else if (which == 2) { ptr = g2; n = n2; }
    else if (which == 3) { ptr = g3; n = n3; }
    else if (which == 4) { ptr = g4; n = n4; }
    else if (which == 5) { ptr = g5; n = n5; }
    else if (which == 6) { ptr = g6; n = n6; }
    else { ptr = g7; n = n7; }

    int stride = tgs_per_t * 256;
    for (int i = blk * 256 + (int)tid; i < n; i += stride) {
        ptr[i] *= sc;
    }
}
"""


@functools.lru_cache(maxsize=1)
def _turbo_shader_lib():
    return th.mps.compile_shader(_METAL_TURBO_SRC)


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
    tw = int(policy.mlp_extractor.latent_dim_pi)
    hw = int(getattr(policy, "head_width", 64))
    if tw not in v3_policy.SUPPORTED_TRUNK_WIDTHS or hw not in v3_policy.SUPPORTED_HEAD_WIDTHS:
        return False
    if not (
        isinstance(policy.slot_head[0], th.nn.Linear)
        and policy.slot_head[0].in_features == 72 + tw and policy.slot_head[0].out_features == hw
        and slot_head.is_supported_slot_act(policy.slot_head[1])
        and isinstance(policy.slot_head[2], th.nn.Linear)
        and policy.slot_head[2].in_features == hw and policy.slot_head[2].out_features == 1
    ):
        return False
    if not all(p.requires_grad for p in policy.parameters()):
        return False
    if not hasattr(buf, "_menu_prefix") or len(buf._menu_prefix) != len(policy.menu_keys):
        return False
    if (
        getattr(policy, "joker_moves", False)
        or getattr(policy, "tarot_steps", False)
        or getattr(policy, "hand_moves", False)
        or getattr(policy, "compact_actor", False)
        or tw != 128 or hw != 64
    ):
        import v3_metal_train
        return v3_metal_train.can_use_metal_train(policy, buf)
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
    if getattr(policy, "compact_actor", False):
        active.extend(range(offset, offset + 64))
        offset += 64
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

    def __init__(self, max_n: int = 2048, d_pi_act: int = 3099) -> None:
        self.max_n = 0
        self.d_pi_act = d_pi_act
        self.part_gw = th.empty((256, 64, 25), dtype=th.float32, device="mps")
        self.part_gb2 = th.empty((256,), dtype=th.float32, device="mps")
        self.dummy_f1 = th.zeros((1,), dtype=th.float32, device="mps")
        self.dummy_i1 = th.zeros((1,), dtype=th.int32, device="mps")
        self.dummy_slot1 = th.zeros((1, slot_head.N_SLOTS), dtype=th.float32, device="mps")
        self.ensure(max(max_n, 256))

    def ensure(self, n: int) -> None:
        if n <= self.max_n:
            return
        self.max_n = n
        self.h_out = th.empty((n, slot_head.N_SLOTS, 64), dtype=th.float32, device="mps")
        self.out = th.empty((n, slot_head.N_SLOTS), dtype=th.float32, device="mps")
        self.g_dec = th.empty((n, 64), dtype=th.float32, device="mps")
        self.g_card = th.empty((n, 8, 64), dtype=th.float32, device="mps")
        self.hc_h = th.empty((n, 8, 15), dtype=th.float32, device="mps")
        self.oh_h = th.empty((n, 8, 17), dtype=th.float32, device="mps")
        self.oh_sum = th.empty((n, 17), dtype=th.float32, device="mps")
        self.xhat = th.empty((n, self.d_pi_act), dtype=th.float32, device="mps")
        self.y_ln = th.empty((n, self.d_pi_act), dtype=th.float32, device="mps")
        self.zscale = th.empty((n,), dtype=th.float32, device="mps")
        self.eff_lg = th.empty((n, 2304), dtype=th.float32, device="mps")
        self.part_gmw = th.empty((n, 5), dtype=th.float32, device="mps")


class _TurboSparseLNLinear(th.autograd.Function):
    """Fused Metal 4 gather + exact sparse LayerNorm(D) -> Linear(D, H) for constant input `x_all[bi]`."""

    @staticmethod
    def forward(ctx, x_all, bi_i32, ln_w, ln_b, lin_w, lin_b, D: int, eps: float, scratch: _SlotScratch):
        lib = _turbo_shader_lib()
        b_sz = bi_i32.shape[0]
        d_a = x_all.shape[1]
        scratch.ensure(b_sz)
        xh = scratch.xhat[:b_sz]
        y = scratch.y_ln[:b_sz]
        zs = scratch.zscale[:b_sz]
        lib.sparse_ln_gather_fwd(
            x_all, bi_i32, ln_w[:d_a].contiguous(), ln_b[:d_a].contiguous(),
            xh, y, zs, d_a, D, float(eps),
            threads=(b_sz * 256, 1, 1), group_size=(256, 1, 1),
        )
        lin_w_act, lin_w_zero = lin_w[:, :d_a], lin_w[:, d_a:]
        wz_gamma = lin_w_zero @ ln_w[d_a:]
        wz_beta = lin_w_zero @ ln_b[d_a:]
        out = F.linear(y, lin_w_act, lin_b + wz_beta) + zs.unsqueeze(1) * wz_gamma
        ctx.save_for_backward(xh, zs, ln_w, ln_b, lin_w)
        ctx.D = D
        ctx.d_a = d_a
        return out

    @staticmethod
    def backward(ctx, grad_out):
        xh, zs, ln_w, ln_b, lin_w = ctx.saved_tensors
        d_a, D = ctx.d_a, ctx.D
        H = lin_w.shape[0]
        lin_w_act, lin_w_zero = lin_w[:, :d_a], lin_w[:, d_a:]
        g_lin_b = grad_out.sum(0)
        g_go_z = (grad_out * zs.unsqueeze(1)).sum(0)
        M = grad_out.t() @ xh
        g_lin_w = th.empty_like(lin_w)
        lib = _turbo_shader_lib()
        lib.sparse_lin_gw_assemble(
            M.contiguous(), g_go_z.contiguous(), g_lin_b.contiguous(),
            ln_w.contiguous(), ln_b.contiguous(), g_lin_w, H, d_a, D,
            threads=(D, H, 1), group_size=(min(D, 256), 1, 1),
        )
        g_ln_b = th.cat([g_lin_b @ lin_w_act, g_lin_b @ lin_w_zero], dim=0)
        g_ln_w = th.cat([(lin_w_act * M).sum(0), g_go_z @ lin_w_zero], dim=0)
        return None, None, g_ln_w, g_ln_b, g_lin_w, g_lin_b, None, None, None


class _TurboSlotHead(th.autograd.Function):
    """Barrier-free 32-lane SIMDgroup Metal 4 slot head reading `hc_all`/`menu_all` directly via `bi_hand`."""

    @staticmethod
    def forward(
        ctx, hc_a, inh_a, lay_a, menu_a, bi_hand_i32, latent_h, w1, b1, w2, b2,
        scratch: _SlotScratch, n_real: int, slot_act_id: int = 0,
    ):
        lib = _turbo_shader_lib()
        tbl = _mps_slot_tables()
        n_pad = bi_hand_i32.shape[0]
        scratch.ensure(n_pad)
        hc_h = scratch.hc_h[:n_pad]
        oh = scratch.oh_h[:n_pad]
        oh_sum = scratch.oh_sum[:n_pad]
        lib.slot_oh_prep(
            hc_a, inh_a, bi_hand_i32, hc_h, oh, oh_sum, n_real,
            threads=(n_pad * 8, 1, 1), group_size=(8, 1, 1),
        )
        w_sum, w_max, w_sel, w_kept, w_lay, w_menu, w_lat = (
            w1[:, 0:15], w1[:, 15:30], w1[:, 30:47], w1[:, 47:64], w1[:, 64:67], w1[:, 67:72], w1[:, 72:],
        )
        card_proj = (F.linear(hc_h, w_sum) + F.linear(oh, w_sel - w_kept)).contiguous()
        dec_proj = (F.linear(latent_h, w_lat) + F.linear(oh_sum, w_kept)).contiguous()
        lay_proj = F.linear(tbl["lay_static"], w_lay, b1).contiguous()
        h_out = scratch.h_out[:n_pad]
        out = scratch.out[:n_pad]
        chunks = 8
        act_i = int(slot_act_id)
        lib.slot_fwd_simd(
            hc_a, card_proj, dec_proj, lay_proj, menu_a,
            tbl["card_idx_u8"], tbl["card_cnt_u8"], lay_a, tbl["lay_nslots"], bi_hand_i32,
            w_max.contiguous(), w_menu.contiguous(), w2.reshape(-1).contiguous(), b2.reshape(-1).contiguous(),
            h_out, out, chunks, act_i,
            threads=(chunks * 32, n_real, 1), group_size=(32, 1, 1),
        )
        ctx.save_for_backward(hc_a, menu_a, lay_a, bi_hand_i32, hc_h, oh, oh_sum, latent_h, h_out, w1, w2)
        ctx.scratch = scratch
        ctx.n_real = n_real
        ctx.slot_act_i = act_i
        return out

    @staticmethod
    def backward(ctx, grad_out):
        hc_a, menu_a, lay_a, bi_hand_i32, hc_h, oh, oh_sum, latent_h, h_out, w1, w2 = ctx.saved_tensors
        scratch = ctx.scratch
        lib = _turbo_shader_lib()
        tbl = _mps_slot_tables()
        n_pad = bi_hand_i32.shape[0]
        n_real = ctx.n_real
        n_buckets = min(256, n_real)

        g_dec = scratch.g_dec[:n_pad]
        g_card = scratch.g_card[:n_pad]
        if n_pad > n_real:
            g_dec[n_real:].zero_()
            g_card[n_real:].zero_()
        part_gw = scratch.part_gw[:n_buckets]
        part_gb2 = scratch.part_gb2[:n_buckets]
        lib.slot_bwd_simd(
            grad_out.contiguous(), h_out, hc_a, menu_a, tbl["lay_static"],
            tbl["card_idx_u8"], tbl["card_cnt_u8"], lay_a, tbl["lay_nslots"], bi_hand_i32,
            w2.reshape(-1).contiguous(), g_dec, g_card, part_gw, part_gb2, n_real, n_buckets, ctx.slot_act_i,
            threads=(n_buckets * 32, 1, 1), group_size=(32, 1, 1),
        )
        sum_gw = part_gw.sum(dim=0)
        gw_max, gw_menu, gw_lay = sum_gw[:, 0:15], sum_gw[:, 15:20], sum_gw[:, 20:23]
        gw2 = sum_gw[:, 23:24].t()
        gb1 = sum_gw[:, 24]
        gb2 = part_gb2.sum().reshape(1)

        w_lat = w1[:, 72:]
        g_lat = g_dec @ w_lat
        gw_lat = g_dec.t() @ latent_h
        gc_flat = g_card.reshape(-1, 64)
        gw_sum = gc_flat.t() @ hc_h.reshape(-1, 15)
        gw_sel = gc_flat.t() @ oh.reshape(-1, 17)
        gw_kept = g_dec.t() @ oh_sum - gw_sel
        gw1 = th.cat([gw_sum, gw_max, gw_sel, gw_kept, gw_lay, gw_menu, gw_lat], dim=1)
        return None, None, None, None, None, g_lat, gw1, gb1, gw2, gb2, None, None, None


class _DetCSRSegSumMax(th.autograd.Function):
    """Bit-deterministic fused CSR segment sum + amax on MPS (replaces `_DetCSRSegSum` + `scatter_reduce("amax")`)."""

    @staticmethod
    def forward(ctx, h, offs_i32, B: int):
        D = h.shape[1]
        out_s = th.empty((B, D), dtype=h.dtype, device=h.device)
        out_m = th.empty((B, D), dtype=h.dtype, device=h.device)
        if h.shape[0] == 0:
            out_s.zero_()
            out_m.zero_()
        else:
            lib = _turbo_shader_lib()
            lib.csr_seg_sum_max_fwd(
                h.contiguous(), offs_i32, out_s, out_m, D,
                threads=(D, B, 1), group_size=(min(D, 64), 1, 1),
            )
        ctx.save_for_backward(h, offs_i32, out_m)
        ctx.B = B
        return out_s, out_m

    @staticmethod
    def backward(ctx, g_sum, g_max):
        h, offs_i32, out_m = ctx.saved_tensors
        if h.shape[0] == 0:
            return th.empty_like(h), None, None
        D = h.shape[1]
        gh = th.zeros_like(h)
        lib = _turbo_shader_lib()
        lib.csr_seg_sum_max_bwd(
            h.contiguous(), offs_i32, out_m, g_sum.contiguous(), g_max.contiguous(), gh, D,
            threads=(D, ctx.B, 1), group_size=(min(D, 64), 1, 1),
        )
        return gh, None, None


class _FusedLogitsMaskedCat(th.autograd.Function):
    """Fused Metal 4 logits assembly (menu bias + slot head + shop scatter) + masked categorical `log_prob`/`entropy`."""

    @staticmethod
    def forward(
        ctx, base_lg, menu_w, slot_out, z_shop,
        menu_a, hand_row_i32, shop_u8, sh_offs, sh_a_i32, masks_u8, bi_i32, actions,
        scratch: _SlotScratch, has_hand: bool, has_shop_rows: bool,
    ):
        lib = _turbo_shader_lib()
        b_sz = base_lg.shape[0]
        scratch.ensure(b_sz)
        eff_lg = scratch.eff_lg[:b_sz]
        out_lp = th.empty(b_sz, dtype=th.float32, device=base_lg.device)
        out_ent = th.empty(b_sz, dtype=th.float32, device=base_lg.device)
        out_lse = th.empty((b_sz, 2), dtype=th.float32, device=base_lg.device)
        so_buf = slot_out.contiguous() if has_hand else scratch.dummy_slot1
        z_buf = z_shop.contiguous() if has_shop_rows else scratch.dummy_f1
        a_buf = sh_a_i32 if has_shop_rows else scratch.dummy_i1
        lib.fused_logits_cat_fwd(
            base_lg.contiguous(), menu_a, menu_w.contiguous(),
            so_buf, hand_row_i32, shop_u8, sh_offs, a_buf, z_buf,
            masks_u8, bi_i32, actions.contiguous(), eff_lg, out_lp, out_ent, out_lse,
            threads=(b_sz * 256, 1, 1), group_size=(256, 1, 1),
        )
        ctx.save_for_backward(eff_lg, menu_a, hand_row_i32, shop_u8, sh_offs, a_buf, masks_u8, bi_i32, actions, out_lse, out_ent)
        ctx.scratch = scratch
        ctx.has_hand = has_hand
        ctx.has_shop_rows = has_shop_rows
        ctx.n_h = slot_out.shape[0] if has_hand else 0
        ctx.n_s = z_shop.shape[0] if has_shop_rows else 0
        return out_lp, out_ent

    @staticmethod
    def backward(ctx, g_lp, g_ent):
        eff_lg, menu_a, hand_row_i32, shop_u8, sh_offs, a_buf, masks_u8, bi_i32, actions, out_lse, out_ent = ctx.saved_tensors
        scratch = ctx.scratch
        lib = _turbo_shader_lib()
        b_sz = eff_lg.shape[0]
        g_base = th.empty_like(eff_lg)
        g_slot = th.zeros((ctx.n_h, slot_head.N_SLOTS), dtype=th.float32, device=eff_lg.device) if ctx.has_hand else scratch.dummy_slot1
        g_z = th.zeros((ctx.n_s,), dtype=th.float32, device=eff_lg.device) if ctx.has_shop_rows else scratch.dummy_f1
        part_gmw = scratch.part_gmw[:b_sz]
        lib.fused_logits_cat_bwd(
            eff_lg, menu_a, hand_row_i32, shop_u8, sh_offs, a_buf, masks_u8, bi_i32, actions,
            out_lse, out_ent, g_lp.contiguous(), g_ent.contiguous(),
            g_base, g_slot, g_z, part_gmw,
            threads=(b_sz * 256, 1, 1), group_size=(256, 1, 1),
        )
        g_mw = part_gmw.sum(dim=0)
        return (
            g_base,
            g_mw,
            g_slot if ctx.has_hand else None,
            g_z if ctx.has_shop_rows else None,
            None, None, None, None, None, None, None, None, None, None, None,
        )


class PooledMetalSlotHead(th.autograd.Function):
    """Fused Metal 4 forward + backward for `SlotHeadPolicy.slot_head` on MPS (float32)."""

    @staticmethod
    def forward(ctx, hc, lay_i, in_hand, menu, latent, w1, b1, w2, b2, scratch: _SlotScratch, slot_act_id: int = 0):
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
        act_i = int(slot_act_id)
        lib.slot_fwd_fused(
            hc_c, card_proj, dec_proj, lay_proj, menu_c,
            tbl["card_idx_u8"], tbl["card_cnt_u8"], lay_i32, tbl["lay_nslots"],
            w_max.contiguous(), w_menu.contiguous(), w2.reshape(-1).contiguous(), b2.reshape(-1).contiguous(),
            h_out, out, chunks, act_i,
            threads=(chunks * 64, n, 1),
            group_size=(64, 1, 1),
        )
        ctx.save_for_backward(hc_c, oh, oh_sum, menu_c, lay_i32, latent, h_out, w1, w2)
        ctx.scratch = scratch
        ctx.slot_act_i = act_i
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
            w2.reshape(-1).contiguous(), g_dec, g_card, part_gw, part_gb2, n, n_buckets, ctx.slot_act_i,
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
        return None, None, None, None, g_lat, gw1, gb1, gw2, gb2, None, None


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
        out_lse = th.empty((B, 2), dtype=th.float32, device=logits.device)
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
        self.slot_act = slot_head.slot_act_name(pol)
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

        # 2. Critic (skip shop_rows when !tarot_steps and no env is in shop/pack!)
        tarot_on = bool(getattr(pol, "tarot_steps", False))
        shop = v3_policy.shop_replace_phase(obs) if tarot_on else v3_policy.shop_phase(obs)
        any_shop = bool(shop.any().item())
        vf_ext = pol.vf_features_extractor
        vf_flat = th.cat([obs[k].reshape(B, -1) for k in self.flat_vf_keys], dim=1)
        if any_shop or tarot_on:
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
        any_mv_substep = bool(
            (getattr(pol, "joker_moves", False) or getattr(pol, "hand_moves", False))
            and v3_policy.is_move_substep(obs).any().item()
        )
        any_sh_rows = bool(b_sh is not None and len(b_sh) > 0)
        head_only = (
            (not any_shop)
            and (not any_mv_substep)
            and (not any_sh_rows)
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
            if self.slot_act == "softsign":
                h.div_(h.abs().add_(1.0))
            elif self.slot_act == "leaky_relu":
                h = F.leaky_relu(h, negative_slope=slot_head.LEAKY_RELU_SLOPE)
            elif self.slot_act == "hardtanh":
                h = F.hardtanh(h, -1.0, 1.0)
            elif self.slot_act == "silu":
                h = F.silu(h)
            elif self.vvtanhf is not None and h.is_contiguous():
                cnt = ctypes.c_int(h.numel())
                self.vvtanhf(h.data_ptr(), h.data_ptr(), ctypes.byref(cnt))
            else:
                h.tanh_()
            m_valid = self.valid_mask_t[lay_i]
            term = F.linear(h, self.w2, self.b2).squeeze(-1) * m_valid
            if getattr(pol, "slot_center", False):
                cnt = m_valid.sum(dim=-1, keepdim=True).clamp(min=1.0)
                term = (term - term.sum(dim=-1, keepdim=True) / cnt) * m_valid
            if head_only:
                logits[idx] += term
            else:
                logits[idx, :436] += term

        # 5. Shop head (shop/pack, tarot target substeps, or held consumables in non-shop phases)
        if any_shop:
            logits = th.where(shop.unsqueeze(1), -1e8, logits)
        if any_sh_rows:
            ctx = pol.shop_context(obs, latent_pi)
            z = pol.score_rows(rows_sh, ctx[b_sh])
            logits = logits.index_put((b_sh, a_sh), z)

        # 5b/5c. Move heads (--joker-moves / --hand-moves)
        if getattr(pol, "joker_moves", False) or getattr(pol, "hand_moves", False):
            substep = v3_policy.is_move_substep(obs)
            if substep.any():
                logits = th.where(substep.unsqueeze(1), -1e8, logits)
        if getattr(pol, "joker_moves", False):
            bm, am, base67, fk, tk = v3_policy.move_rows(obs, pol.n_keys)
            if len(bm) > 0:
                xm = th.cat([base67, pol.key_emb(fk), pol.key_emb(tk)], dim=1)
                hm = th.tanh(pol.move_row(xm) + pol.move_ctx(latent_pi)[bm])
                zm = pol.move_out(th.tanh(pol.move_mid(hm))).squeeze(-1)
                zm = pol._add_move_phase_bias(zm, obs, bm, base67[:, 0] > 0.5, is_hand=False)
                logits = logits.index_put((bm, am), zm)
        if getattr(pol, "hand_moves", False):
            bh, ah, xh = v3_policy.hmove_rows(obs)
            if len(bh) > 0:
                hh = th.tanh(pol.hmove_row(xh) + pol.hmove_ctx(latent_pi)[bh])
                zh = pol.hmove_out(th.tanh(pol.hmove_mid(hh))).squeeze(-1)
                zh = pol._add_move_phase_bias(zh, obs, bh, xh[:, 0] > 0.5, is_hand=True)
                logits = logits.index_put((bh, ah), zh)
        jm_anc = bool(getattr(pol, "jmove_anchor", False) and getattr(pol, "joker_moves", False))
        hm_anc = bool(getattr(pol, "hmove_anchor", False) and getattr(pol, "hand_moves", False))
        if jm_anc or hm_anc:
            anc_masks = masks_np[:, : slot_head.N_SLOTS] if head_only else masks_np
            logits = v3_policy._apply_move_anchors(logits, obs, anc_masks, jmove_anchor=jm_anc, hmove_anchor=hm_anc)

        # 6. Single-pass masked log_softmax + PyTorch multinomial sample (preserves exact PyTorch RNG!).
        #    Use finfo(float32).min (matching SB3 MaskableCategorical) so even empty-shop -1e8 legal logits
        #    never mix with illegal actions.
        masks_t = th.from_numpy(masks_np[:, : slot_head.N_SLOTS] if head_only else masks_np).bool()
        ml = th.where(masks_t, logits, th.finfo(logits.dtype).min)
        lsm = F.log_softmax(ml, dim=-1)
        probs = lsm.exp()
        actions = th.multinomial(probs, num_samples=1).squeeze(1)
        log_prob = lsm.gather(1, actions.unsqueeze(1)).squeeze(1)
        return actions, values, log_prob


def _has_module_hooks(mod: th.nn.Module | None) -> bool:
    if mod is None:
        return False
    for m in mod.modules():
        if m._forward_hooks or m._forward_pre_hooks or m._backward_hooks or m._backward_pre_hooks:
            return True
    return False


# ---------------------------------------------------------------------------
# Hybrid MPS PPO trainer mirror
# ---------------------------------------------------------------------------
class V3MPSHybridTrainer:
    """Apple Silicon Metal 4 PPO trainer for `V3Policy` (native ObjC++/Metal 4 fast path + PyTorch MPS fallback)."""

    def __init__(self, cpu_policy: v3_policy.V3Policy, batch_size: int = 2048) -> None:
        self.cpu_policy = cpu_policy
        self._init_batch_size = int(batch_size)

        act_idx, zero_idx = active_zero_column_indices(cpu_policy)
        perm = th.cat([act_idx, zero_idx])
        inv_perm = th.empty_like(perm)
        inv_perm[perm] = th.arange(len(perm))
        self.perm_cpu = perm
        self.inv_perm_cpu = inv_perm

        # Parameter identity indices for the 3 permuted actor tensors
        self._pnet_perm_names = frozenset({
            "mlp_extractor.policy_net.0.weight",
            "mlp_extractor.policy_net.0.bias",
            "mlp_extractor.policy_net.1.weight",
        })
        self._param_names = [n for n, _ in cpu_policy.named_parameters()]

        self.d_pi = cpu_policy.pi_features_extractor.features_dim
        self.d_pi_act = len(act_idx)
        self.pi_keys = cpu_policy.pi_features_extractor._keys
        self.menu_keys = cpu_policy.menu_keys
        self.menu_set = set(self.menu_keys)
        self.flat_vf_keys = cpu_policy.vf_features_extractor.flat_keys
        self.n_keys = cpu_policy.n_keys

        # Lazy PyTorch MPS mirror (only allocated when native Metal 4 trainer cannot be used or caller touches mps_policy)
        self._torch_mps_ready = False
        self._mps_policy_obj: v3_policy.V3Policy | None = None
        self._mps_optimizer_obj: th.optim.Optimizer | None = None
        self._mps_params_list: list[th.nn.Parameter] | None = None
        self._scratch_obj: _SlotScratch | None = None

        self._metal_trainer = None
        force_metal = getattr(cpu_policy, "_balatro_force_metal_train", None)
        if force_metal is not False:
            import v3_metal_train
            if force_metal is True:
                if not v3_metal_train.can_use_metal_train(cpu_policy, check_env=False):
                    raise RuntimeError("Policy/environment requires native Metal trainer, but can_use_metal_train is False")
                self._metal_trainer = v3_metal_train.V3MetalTrainer(cpu_policy)
            elif v3_metal_train.can_use_metal_train(cpu_policy):
                self._metal_trainer = v3_metal_train.V3MetalTrainer(cpu_policy)

        if self._metal_trainer is None:
            self._ensure_torch_mps()

    def _ensure_torch_mps(self) -> None:
        if self._torch_mps_ready:
            return
        cpu_policy = self.cpu_policy
        if getattr(cpu_policy, "joker_moves", False) or getattr(cpu_policy, "tarot_steps", False) or getattr(cpu_policy, "hand_moves", False):
            # The torch-MPS mirror has no move/hand-move head or tarot-steps path; train on native Metal or CPU only.
            raise RuntimeError("--joker-moves / --tarot-steps / --hand-moves need the native Metal trainer (or the CPU policy); "
                               "the torch-MPS mirror does not support them")
        if int(cpu_policy.mlp_extractor.latent_dim_pi) != 128 or int(getattr(cpu_policy, "head_width", 64)) != 64:
            raise RuntimeError("Non-default trunk/head widths need the native Metal trainer (or the CPU policy); "
                               "the torch-MPS mirror supports only (128, 64)")
        # Fork CPU RNG so constructing the MPS mirror never perturbs PyTorch's global RNG stream on --resume!
        with th.random.fork_rng(devices=[]):
            self._mps_policy_obj = v3_policy.V3Policy(
                cpu_policy.observation_space,
                cpu_policy.action_space,
                lambda _: float(cpu_policy.optimizer.param_groups[0]["lr"]),
                net_arch=cpu_policy.net_arch,
                activation_fn=cpu_policy.activation_fn,
                slot_act=slot_head.slot_act_name(cpu_policy),
                ortho_init=False,
            ).to("mps")
        self._mps_policy_obj.train(True)

        self.perm_mps = self.perm_cpu.to("mps")
        self.inv_perm_mps = self.inv_perm_cpu.to("mps")

        pg0 = cpu_policy.optimizer.param_groups[0]
        opt_kw: dict[str, Any] = {
            "lr": float(pg0["lr"]),
            "eps": float(pg0.get("eps", 1e-5)),
            "betas": tuple(pg0.get("betas", (0.9, 0.999))),
            "weight_decay": float(pg0.get("weight_decay", 0.0)),
        }
        try:
            self._mps_optimizer_obj = th.optim.Adam(self._mps_policy_obj.parameters(), fused=True, **opt_kw)
        except Exception:
            self._mps_optimizer_obj = th.optim.Adam(self._mps_policy_obj.parameters(), foreach=True, **opt_kw)

        self.arange8_mps = th.arange(8, device="mps")
        self.arange10_mps = th.arange(10, device="mps")
        self._scratch_obj = _SlotScratch(self._init_batch_size, d_pi_act=self.d_pi_act)
        self._mps_params_list = list(self._mps_policy_obj.parameters())
        self._clip_tgs = 32
        n_clip_groups = (len(self._mps_params_list) + 7) // 8
        self._clip_part_sq = th.empty(n_clip_groups * 8 * self._clip_tgs, dtype=th.float32, device="mps")
        self._clip_scale = th.empty(1, dtype=th.float32, device="mps")
        _slot_shader_lib()
        _cat_shader_lib()
        _turbo_shader_lib()
        _mps_slot_tables()
        self._torch_mps_ready = True
        self._sync_torch_mps_from_cpu()

    @property
    def mps_policy(self) -> v3_policy.V3Policy:
        was_ready = self._torch_mps_ready
        self._ensure_torch_mps()
        assert self._mps_policy_obj is not None
        if not was_ready and self._metal_trainer is not None:
            presence = self._metal_trainer.get_last_grad_presence()
            for name, p_m in self._mps_policy_obj.named_parameters():
                p_m.grad = th.zeros_like(p_m) if presence.get(name, False) else None
        return self._mps_policy_obj

    @property
    def mps_optimizer(self) -> th.optim.Optimizer:
        self._ensure_torch_mps()
        assert self._mps_optimizer_obj is not None
        return self._mps_optimizer_obj

    @property
    def _mps_params(self) -> list[th.nn.Parameter]:
        self._ensure_torch_mps()
        assert self._mps_params_list is not None
        return self._mps_params_list

    @property
    def scratch(self) -> _SlotScratch:
        self._ensure_torch_mps()
        assert self._scratch_obj is not None
        return self._scratch_obj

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
    def _sync_torch_mps_from_cpu(self) -> None:
        cpu_params = list(self.cpu_policy.parameters())
        mps_params = list(self.mps_policy.parameters())
        for name, p_c, p_m in zip(self._param_names, cpu_params, mps_params):
            p_m.copy_(self._perm_tensor(name, p_c, inverse=False).to("mps"))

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
                        st_m[k] = v.to(device="mps", dtype=th.float32).clone()
                else:
                    st_m[k] = v
            self.mps_optimizer.state[p_m] = st_m

        for g_c, g_m in zip(self.cpu_policy.optimizer.param_groups, self.mps_optimizer.param_groups):
            g_m["lr"] = g_c["lr"]
        th.mps.synchronize()

    @th.no_grad()
    def sync_from_cpu(self) -> None:
        """Load canonical CPU policy weights and Adam state onto the active GPU trainer."""
        if self._metal_trainer is not None:
            self._metal_trainer.sync_from_cpu()
        if self._torch_mps_ready:
            self._sync_torch_mps_from_cpu()

    @th.no_grad()
    def sync_weights_to_cpu(self) -> None:
        """Copy updated weights from the active GPU trainer back to canonical CPU `V3Policy`."""
        if self._metal_trainer is not None:
            self._metal_trainer.sync_weights_to_cpu()
            return
        for name, p_c, p_m in zip(self._param_names, self.cpu_policy.parameters(), self.mps_policy.parameters()):
            p_c.copy_(self._perm_tensor(name, p_m, inverse=True).cpu())

    @th.no_grad()
    def sync_optimizer_to_cpu(self) -> None:
        """Copy GPU Adam state back to canonical CPU `policy.optimizer` before `model.save()`."""
        if self._metal_trainer is not None:
            self._metal_trainer.sync_optimizer_to_cpu()
            return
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
        if self._metal_trainer is not None:
            self._metal_trainer.set_lr(lr)
        if self._torch_mps_ready:
            for g in self.mps_optimizer.param_groups:
                g["lr"] = lr

    def _clip_grad_norm_metal(self, max_grad_norm: float) -> None:
        """Exact L2 gradient clipping via fused Metal 4 shaders (~2.7ms/rollout vs ~50ms PyTorch clip_grad_norm_)."""
        grads = [p.grad for p in self._mps_params if p.grad is not None]
        if not grads:
            return
        if any((g.dtype != th.float32 or not g.is_contiguous()) for g in grads):
            th.nn.utils.clip_grad_norm_(self._mps_params, max_grad_norm)
            return
        lib = _turbo_shader_lib()
        ng = len(grads)
        tgs = self._clip_tgs
        groups = (ng + 7) // 8
        dummy = self.scratch.dummy_f1
        for g_idx in range(groups):
            args: list[Any] = []
            for j in range(8):
                k = g_idx * 8 + j
                args.extend((grads[k], grads[k].numel()) if k < ng else (dummy, 0))
            lib.grad_norm_sq_8(
                *args, self._clip_part_sq, tgs, g_idx * 8 * tgs,
                threads=(tgs * 256, 8, 1), group_size=(256, 1, 1),
            )
        lib.grad_clip_scale_reduce(
            self._clip_part_sq, self._clip_scale, groups * 8 * tgs, float(max_grad_norm),
            threads=(256, 1, 1), group_size=(256, 1, 1),
        )
        for g_idx in range(groups):
            args = []
            for j in range(8):
                k = g_idx * 8 + j
                args.extend((grads[k], grads[k].numel()) if k < ng else (dummy, 0))
            lib.grad_scale_8_strided(
                *args, self._clip_scale, tgs,
                threads=(tgs * 256, 8, 1), group_size=(256, 1, 1),
            )

    def _fast_shop_rows_cpu(self, buf: Any, total: int) -> tuple[th.Tensor, th.Tensor, th.Tensor]:
        """Shop-phase-filtered CPU extraction of populated shop rows (~3ms vs ~20ms full-rollout scan)."""
        obs = buf.observations
        if "shop_refs" not in obs:
            cpu_obs_flat = {k: th.from_numpy(arr.reshape(total, *arr.shape[2:])) for k, arr in obs.items()}
            return v3_policy.shop_rows(cpu_obs_flat)
        g_np = obs["global"].reshape(total, obs["global"].shape[-1])
        sh_mask = (g_np[:, v3_policy.G_PHASE_SHOP] > 0.5) | (g_np[:, v3_policy.G_PHASE_PACK] > 0.5)
        sh_idx = np.flatnonzero(sh_mask)
        base_shape = obs["shop_base"].shape[2:]
        cards_shape = obs["shop_cards"].shape[2:]
        refs_shape = obs["shop_refs"].shape[2:]
        row_w = base_shape[1] + (refs_shape[1] - 1) * cards_shape[1]
        if len(sh_idx) == 0:
            return (
                th.empty(0, dtype=th.long),
                th.empty(0, dtype=th.long),
                th.empty((0, row_w), dtype=th.float32),
            )
        refs_flat = obs["shop_refs"].reshape(total, *refs_shape)
        refs_sub = refs_flat[sh_idx]
        b_sub, a_sub = np.nonzero(refs_sub[..., 0] > 0.5)
        if len(b_sub) == 0:
            return (
                th.empty(0, dtype=th.long),
                th.empty(0, dtype=th.long),
                th.empty((0, row_w), dtype=th.float32),
            )
        b_orig_np = sh_idx[b_sub]
        r_raw = refs_sub[b_sub, a_sub]
        r_sub = np.rint(r_raw).astype(np.int64) if np.issubdtype(r_raw.dtype, np.floating) else r_raw.astype(np.int64)
        base_flat = obs["shop_base"].reshape(total, *base_shape)
        cards_flat = obs["shop_cards"].reshape(total, *cards_shape)
        base_sel = base_flat[b_orig_np, r_sub[:, 0] - 1]
        c_pad = np.zeros((len(sh_idx), cards_shape[0] + 1, cards_shape[1]), dtype=base_sel.dtype)
        c_pad[:, 1:, :] = cards_flat[sh_idx]
        cards_sel = c_pad[b_sub[:, None], r_sub[:, 1:]].reshape(len(b_orig_np), -1)
        n_tgt = (r_sub[:, 1:] > 0).sum(axis=1, keepdims=True).astype(base_sel.dtype) / 5.0
        rows_np = np.empty((len(b_orig_np), row_w), dtype=base_sel.dtype)
        nc = v3_policy.NCARDS
        bw = base_shape[1]
        rows_np[:, :nc] = base_sel[:, :nc]
        rows_np[:, nc : nc + 1] = n_tgt
        rows_np[:, nc + 1 : bw] = base_sel[:, nc + 1 :]
        rows_np[:, bw:] = cards_sel
        return th.from_numpy(b_orig_np.astype(np.int64)), th.from_numpy(a_sub.astype(np.int64)), th.from_numpy(rows_np)

    def _precompute_rollout_gpu(self, buf: Any) -> dict[str, Any]:
        """Transfer compact rollout tensors once to MPS and precompute CSR `shop_rows` & flat feature tensors."""
        bs_steps = buf.buffer_size
        n_envs = buf.n_envs
        total = bs_steps * n_envs

        cpu_obs_flat = {k: th.from_numpy(arr.reshape(total, *arr.shape[2:])) for k, arr in buf.observations.items()}
        bi_all = th.arange(total, dtype=th.long)
        fi_all = (bi_all % bs_steps) * n_envs + (bi_all // bs_steps)
        fi_np = fi_all.numpy()

        # Precompute shop_rows once on CPU (filtered by shop_phase -> ~3ms, drops transferring 222 MB of shop_refs/base!)
        b_orig, a_sh_cpu, rows_sh_cpu = self._fast_shop_rows_cpu(buf, total)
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

        # Compute on_hand_np and shop_phase_np on CPU (eliminates 2 GPU->CPU syncs per rollout!)
        g_env = buf.observations["global"].reshape(total, -1)[fi_np]
        ec_env = buf.observations["entity_counts"].reshape(total, -1)[fi_np]
        h_env = np.clip(np.rint(ec_env[:, 0]).astype(np.int64), 0, slot_head.N_CARDS)
        on_hand_np = (
            (g_env[:, slot_head.G_PHASE_HAND] > 0.5)
            & (np.rint(g_env[:, slot_head.G_HAND_SIZE] * 15.0) <= 8.0)
            & (h_env > 0)
        )
        if "v3" in buf.observations:
            v3_env = buf.observations["v3"].reshape(total, -1)[fi_np]
            on_hand_np = on_hand_np & (np.rint(v3_env[:, slot_head.V3_HAND] * 16.0) <= slot_head.N_CARDS)
        shop_phase_np = (g_env[:, v3_policy.G_PHASE_SHOP] > 0.5) | (g_env[:, v3_policy.G_PHASE_PACK] > 0.5)

        fi_mps = fi_all.to("mps")
        needed_keys = (
            set(self.pi_keys) | set(self.flat_vf_keys)
            | {"global", "joker", "consumable", "shop_item", "hand_card", "entity_counts", "v3"}
        ) - {"shop_base", "shop_cards", "shop_refs"}
        g_obs = {k: cpu_obs_flat[k].to("mps")[fi_mps] for k in needed_keys}

        x_pi_act = th.cat([g_obs[k] if k in self.menu_set else g_obs[k].flatten(1) for k in self.pi_keys], dim=1).contiguous()
        vf_flat = th.cat([g_obs[k].flatten(1) for k in self.flat_vf_keys], dim=1)
        menu_stack = th.stack([g_obs[k] for k in self.menu_keys], dim=-1).contiguous()
        lay_all, _ = slot_head._slot_layout_idx(g_obs)
        lay_i32_all = lay_all.to(th.int32).contiguous()
        shop_u8_all = th.from_numpy(shop_phase_np.astype(np.uint8)).to("mps")

        jk_all = th.round(g_obs["joker"][..., 0] * self.n_keys).long().clamp(0, self.n_keys)
        held_j_all = (self.arange8_mps < th.round(g_obs["entity_counts"][:, 1]).unsqueeze(1)).float()
        in_hand_all = (self.arange8_mps < th.round(g_obs["entity_counts"][:, 0]).unsqueeze(1)).float().contiguous()
        it_key_all = th.round(g_obs["shop_item"][..., 0] * self.n_keys).long().clamp(0, self.n_keys)
        it_rest_all = g_obs["shop_item"][..., 1:].contiguous()
        n_it_all = th.round(g_obs["entity_counts"][:, 3])
        val_it_all = (self.arange10_mps < n_it_all.unsqueeze(1)).unsqueeze(-1)
        shop_ctx_flat_all = th.cat([g_obs["global"], g_obs["joker"].flatten(1), g_obs["consumable"].flatten(1)], dim=1)

        return {
            "x_pi_act": x_pi_act,
            "vf_flat": vf_flat,
            "menu_stack": menu_stack,
            "hand_card": g_obs["hand_card"].contiguous(),
            "lay_i32": lay_i32_all,
            "on_hand_np": on_hand_np,
            "in_hand": in_hand_all,
            "shop_u8": shop_u8_all,
            "shop_phase_np": shop_phase_np,
            "jk": jk_all,
            "held_j": held_j_all,
            "it_key": it_key_all,
            "it_rest": it_rest_all,
            "n_it": n_it_all,
            "val_it": val_it_all,
            "shop_ctx_flat": shop_ctx_flat_all,
            "masks_u8": th.from_numpy(buf.action_masks.reshape(total, buf.mask_dims).view(np.uint8)).to("mps")[fi_mps].contiguous(),
            "actions": th.from_numpy(buf.actions.reshape(total)).long().to("mps"),
            "old_values": th.from_numpy(buf.values.reshape(total)).to("mps"),
            "advantages": th.from_numpy(buf.advantages.reshape(total)).to("mps"),
            "returns": th.from_numpy(buf.returns.reshape(total)).to("mps"),
            "old_log_probs": th.from_numpy(buf.log_probs.reshape(total)).to("mps"),
            "sh_off_np": sh_off.numpy(),
            "sh_a_i32_mps": a_sh_cpu.to(th.int32).to("mps"),
            "sh_rows_mps": rows_sh_cpu.to("mps"),
        }

    def _gather_shop_rows_for_batch(
        self, cache: dict[str, Any], bi_np: np.ndarray, pad_ns: int = 0
    ) -> tuple[th.Tensor, th.Tensor, th.Tensor, th.Tensor, int]:
        sh_off = cache["sh_off_np"]
        starts = sh_off[bi_np]
        lens = sh_off[bi_np + 1] - starts
        B = len(bi_np)
        batch_offs = np.zeros(B + 1, dtype=np.int32)
        np.cumsum(lens, out=batch_offs[1:])
        n_s_real = int(batch_offs[-1])
        offs_mps = th.from_numpy(batch_offs).to("mps")
        if n_s_real == 0:
            empty_l = th.empty(0, dtype=th.long, device="mps")
            empty_i32 = th.empty(0, dtype=th.int32, device="mps")
            empty_r = th.empty((0, cache["sh_rows_mps"].shape[1]), dtype=th.float32, device="mps")
            return empty_l, empty_i32, empty_r, offs_mps, 0
        nz = np.flatnonzero(lens)
        nz_starts = starts[nz]
        nz_lens = lens[nz]
        b_local = np.repeat(nz, nz_lens)
        cum = np.cumsum(nz_lens)
        base = np.repeat(nz_starts - (cum - nz_lens), nz_lens)
        row_idx = base + np.arange(n_s_real)
        n_s_pad = ((n_s_real + pad_ns - 1) // pad_ns) * pad_ns if pad_ns > 0 else n_s_real
        if n_s_pad > n_s_real:
            b_pad = np.zeros(n_s_pad, dtype=np.int64)
            b_pad[:n_s_real] = b_local
            r_pad = np.zeros(n_s_pad, dtype=np.int64)
            r_pad[:n_s_real] = row_idx
            b_local, row_idx = b_pad, r_pad
        row_idx_mps = th.from_numpy(row_idx).to("mps")
        return (
            th.from_numpy(b_local).to("mps"),
            cache["sh_a_i32_mps"][row_idx_mps],
            cache["sh_rows_mps"][row_idx_mps],
            offs_mps,
            n_s_real,
        )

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
        _pad_nh: int | None = None,
        _pad_ns: int | None = None,
    ) -> dict[str, Any]:
        """Run full PPO `n_epochs` on Apple Silicon Metal 4 and return SB3-compatible logging aggregates."""
        if self._metal_trainer is not None and not _has_module_hooks(self._mps_policy_obj):
            res = self._metal_trainer.train_epochs(
                buf,
                batch_size=batch_size,
                n_epochs=n_epochs,
                clip_range=clip_range,
                clip_range_vf=clip_range_vf,
                ent_coef=ent_coef,
                jm_move_scale=jm_move_scale,
                move_prior_coef=move_prior_coef,
                jm_prior=jm_prior,
                hm_prior=hm_prior,
                move_prior_mode=move_prior_mode,
                sell_prior_coef=sell_prior_coef,
                sell_prior=sell_prior,
                vf_coef=vf_coef,
                max_grad_norm=max_grad_norm,
                normalize_advantage=normalize_advantage,
                target_kl=target_kl,
                verbose=verbose,
            )
            if self._mps_policy_obj is not None:
                presence = self._metal_trainer.get_last_grad_presence()
                for name, p_m in self._mps_policy_obj.named_parameters():
                    p_m.grad = th.zeros_like(p_m) if presence.get(name, False) else None
            return res

        if jm_move_scale != 1.0 or move_prior_coef != 0.0 or sell_prior_coef != 0.0:
            raise NotImplementedError("jm_move_scale != 1.0, move_prior_coef != 0.0, or sell_prior_coef != 0.0 requires native Metal trainer without PyTorch module hooks")

        if self._metal_trainer is not None:
            # Caller attached PyTorch hooks to mps_policy: run PyTorch MPS fallback and keep native mirror synced!
            self._metal_trainer.sync_weights_to_cpu()
            self._metal_trainer.sync_optimizer_to_cpu()
            self._sync_torch_mps_from_cpu()

        cache = self._precompute_rollout_gpu(buf)
        on_np = cache["on_hand_np"]
        sh_np = cache["shop_phase_np"]
        total = buf.buffer_size * buf.n_envs
        pad_nh = (256 if batch_size >= 512 else 0) if _pad_nh is None else int(_pad_nh)
        pad_ns = (512 if batch_size >= 512 else 0) if _pad_ns is None else int(_pad_ns)

        pol = self.mps_policy
        pol.train(True)
        pnet = pol.mlp_extractor.policy_net
        ln0, lin1 = pnet[0], pnet[1]
        pnet_tail = pnet[2:]
        vf_ext = pol.vf_features_extractor
        lin1_s, lin2_s = pol.slot_head[0], pol.slot_head[2]

        x_pi_all = cache["x_pi_act"]
        hc_all = cache["hand_card"]
        inh_all = cache["in_hand"]
        lay_i32_all = cache["lay_i32"]
        menu_all = cache["menu_stack"]
        masks_u8_all = cache["masks_u8"]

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
                bi_i32 = th.from_numpy(bi_np.astype(np.int32)).to("mps")

                b_sh, a_sh_i32, rows_sh, sh_offs, n_s_real = self._gather_shop_rows_for_batch(cache, bi_np, pad_ns=pad_ns)
                has_shop_phase = bool(sh_np[bi_np].any())
                idx_np = np.flatnonzero(on_np[bi_np])
                n_h_real = len(idx_np)
                hand_row_np = np.full(B, -1, dtype=np.int32)
                if n_h_real > 0:
                    hand_row_np[idx_np] = np.arange(n_h_real, dtype=np.int32)
                hand_row_i32 = th.from_numpy(hand_row_np).to("mps")

                vf_flat = cache["vf_flat"][bi]
                shop_u8 = cache["shop_u8"][bi]
                act_b = cache["actions"][bi]
                olp_b = cache["old_log_probs"][bi]
                ret_b = cache["returns"][bi]
                adv_b = cache["advantages"][bi]
                if normalize_advantage and B > 1:
                    adv_b = (adv_b - adv_b.mean()) / (adv_b.std() + 1e-8)

                self.mps_optimizer.zero_grad(set_to_none=True)

                # 1. Actor trunk (fused Metal gather + exact sparse LayerNorm + algebraic backward)
                latent_pi = _TurboSparseLNLinear.apply(
                    x_pi_all, bi_i32, ln0.weight, ln0.bias, lin1.weight, lin1.bias, self.d_pi, ln0.eps, self.scratch,
                )
                for layer in pnet_tail:
                    latent_pi = layer(latent_pi)

                # 2. Critic: always run vf_shop_row (even on empty rows_sh) so zero grads match CPU Adam step parity!
                h_sh = F.silu(vf_ext.vf_shop_row(_det_key_inputs(rows_sh, vf_ext.vf_key_emb)))
                sh_tot, sh_top = _DetCSRSegSumMax.apply(h_sh, sh_offs, B)
                jk_b = cache["jk"][bi]
                held_j_b = cache["held_j"][bi]
                vf_feat = th.cat([vf_flat, sh_tot, sh_top, (_det_emb(vf_ext.vf_key_emb, jk_b) * held_j_b.unsqueeze(-1)).sum(1)], dim=1)
                values = pol.value_net(pol.mlp_extractor.forward_critic(vf_feat)).flatten()

                # 3. Action net + barrier-free SIMDgroup SlotHead (bucket-padded to avoid MPSGraph recompiles)
                base_logits = pol.action_net(latent_pi)
                if n_h_real > 0:
                    n_h_pad = ((n_h_real + pad_nh - 1) // pad_nh) * pad_nh if pad_nh > 0 else n_h_real
                    if n_h_pad > n_h_real:
                        idx_p = np.zeros(n_h_pad, dtype=np.int64)
                        idx_p[:n_h_real] = idx_np
                        bih_p = np.zeros(n_h_pad, dtype=np.int32)
                        bih_p[:n_h_real] = bi_np[idx_np]
                        idx_m = th.from_numpy(idx_p).to("mps")
                        bi_hand_i32 = th.from_numpy(bih_p).to("mps")
                    else:
                        idx_m = th.from_numpy(idx_np).to("mps")
                        bi_hand_i32 = th.from_numpy(bi_np[idx_np].astype(np.int32)).to("mps")
                    slot_out = _TurboSlotHead.apply(
                        hc_all, inh_all, lay_i32_all, menu_all, bi_hand_i32, latent_pi[idx_m],
                        lin1_s.weight, lin1_s.bias, lin2_s.weight, lin2_s.bias,
                        self.scratch, n_h_real, slot_head.slot_act_id(pol),
                    )
                else:
                    slot_out = self.scratch.dummy_slot1

                # 4. Shop head: run whenever any shop decision exists (even with 0 rows -> matches CPU zero grads;
                #    keep disconnected when !has_shop_phase -> matches CPU `if not shop.any(): return logits`).
                empty_shop_touch = None
                if has_shop_phase:
                    pooled_a = (_det_emb(pol.key_emb, jk_b) * held_j_b.unsqueeze(-1)).sum(1)
                    e_it = th.tanh(pol.shop_offer(th.cat([_det_emb(pol.key_emb, cache["it_key"][bi]), cache["it_rest"][bi]], -1)))
                    val_it = cache["val_it"][bi]
                    off_tot = (e_it * val_it).sum(1)
                    off_top = e_it.masked_fill(~val_it, -2.0).amax(1) * (cache["n_it"][bi] > 0).unsqueeze(1)
                    ctx_in = th.cat([latent_pi, cache["shop_ctx_flat"][bi], pooled_a, off_tot, off_top], -1)
                    z_shop = _det_score_rows(pol, rows_sh, _DetCSRGather.apply(pol.shop_ctx(ctx_in), sh_offs, b_sh))
                    if n_s_real == 0:
                        empty_shop_touch = z_shop.sum() * 0.0
                        z_shop = self.scratch.dummy_f1
                else:
                    z_shop = self.scratch.dummy_f1

                # 5. Fused Metal 4 logits assembly (menu + slot + shop scatter) + masked log_prob & entropy
                log_prob, entropy = _FusedLogitsMaskedCat.apply(
                    base_logits, pol.menu_weights, slot_out, z_shop,
                    menu_all, hand_row_i32, shop_u8, sh_offs, a_sh_i32, masks_u8_all, bi_i32, act_b,
                    self.scratch, n_h_real > 0, n_s_real > 0,
                )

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
                if empty_shop_touch is not None:
                    loss = loss + empty_shop_touch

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
                self._clip_grad_norm_metal(max_grad_norm)
                self.mps_optimizer.step()

            n_epochs_ran += 1
            if not continue_training:
                break

        th.mps.synchronize()
        with th.no_grad():
            for name, p_c, p_m in zip(self._param_names, self.cpu_policy.parameters(), self.mps_policy.parameters()):
                p_c.copy_(self._perm_tensor(name, p_m, inverse=True).cpu())
        if self._metal_trainer is not None:
            # Sync PyTorch MPS fallback weights & optimizer back into native Metal trainer
            cpu_params = list(self.cpu_policy.parameters())
            mps_params = list(self.mps_policy.parameters())
            cpu_state = self.cpu_policy.optimizer.state
            cpu_state.clear()
            for name, p_c, p_m in zip(self._param_names, cpu_params, mps_params):
                st_m = self.mps_optimizer.state.get(p_m)
                if not st_m:
                    continue
                cpu_state[p_c] = {
                    k: (self._perm_tensor(name, v, inverse=True).cpu().clone() if (isinstance(v, th.Tensor) and v.ndim > 0)
                        else (v.cpu().clone() if isinstance(v, th.Tensor) else v))
                    for k, v in st_m.items()
                }
            self._metal_trainer.sync_from_cpu()
        return {
            "entropy_losses": [float(x) for x in th.stack(entropy_losses).cpu().tolist()] if entropy_losses else [],
            "pg_losses": [float(x) for x in th.stack(pg_losses).cpu().tolist()] if pg_losses else [],
            "value_losses": [float(x) for x in th.stack(value_losses).cpu().tolist()] if value_losses else [],
            "clip_fractions": [float(x) for x in th.stack(clip_fractions).cpu().tolist()] if clip_fractions else [],
            "approx_kl_divs": [float(x) for x in th.stack(approx_kl_divs).cpu().tolist()] if approx_kl_divs else [],
            "loss_val": float(loss_t.item()) if loss_t is not None else 0.0,
            "n_epochs_ran": n_epochs_ran,
        }
