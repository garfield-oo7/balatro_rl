// Native Apple Silicon Metal 4 exact-float32 PPO trainer for V3Policy (`mps-train-turbo-2`).
//
// Runs the entire 5-epoch PPO minibatch loop (forward, PPO/VF/entropy loss, backward, global L2
// gradient clipping, and Adam step) natively in Objective-C++ / Metal 4 using persistent
// MTLResourceStorageModeShared workspaces, MPSMatrixMultiplication, paired Play+Discard SIMDgroup
// SlotHead shaders, shop-decision-only ShopHead, and zero-copy unified-memory staging.
//
// Invariants:
// - 100% exact float32 math matching canonical CPU V3Policy + th.optim.Adam.
// - Zero atomics anywhere -> bit-deterministic across runs and --stop-at/--resume boundaries.
// - Per-parameter Adam step counters & gradient presence flags match CPU PyTorch Adam exactly
//   (including blind-only, empty-shop, and zero-hand minibatches).
// - Zero changes to evaluation, observations, masks, rewards, or the NO_AO recipe.

#import <Foundation/Foundation.h>
#import <Metal/Metal.h>
#import <MetalPerformanceShaders/MetalPerformanceShaders.h>

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <unordered_map>
#include <vector>
#include <dispatch/dispatch.h>

#include "v3_copier.h"

// ---------------------------------------------------------------------------
// Constants & Parameter Layout (35 contiguous 16-byte-aligned slices in flat buffer)
// Note: mlp_extractor.policy_net.1.weight (128, 12439) is stored as two slices:
//       P_PI_LIN1_W_ACT (128, 3099) and P_PI_LIN1_W_ZERO (128, 9340) so MPSMatrix
//       reads pi_lin1_w_act contiguously with zero copy.
// ---------------------------------------------------------------------------
enum ParamSlice : int {
    // Group 0: Always active (core actor + critic)
    P_MENU_W = 0,         // (5,)
    P_VF_KEY_EMB,         // (n_keys+1, 8)
    P_VF_SHOP_ROW_W,      // (64, 115)
    P_VF_SHOP_ROW_B,      // (64,)
    P_PI_LN0_W,           // (d_pi,)       [active(d_pi_act) | zero(d_pi - d_pi_act)]
    P_PI_LN0_B,           // (d_pi,)
    P_PI_LIN1_W_ACT,      // (128, d_pi_act)
    P_PI_LIN1_W_ZERO,     // (128, d_pi - d_pi_act)
    P_PI_LIN1_B,          // (128,)
    P_PI_LIN2_W,          // (128, 128)
    P_PI_LIN2_B,          // (128,)
    P_VF_LN0_W,           // (d_vf,)
    P_VF_LN0_B,           // (d_vf,)
    P_VF_LIN1_W,          // (128, d_vf)
    P_VF_LIN1_B,          // (128,)
    P_VF_LIN2_W,          // (128, 128)
    P_VF_LIN2_B,          // (128,)
    P_ACT_W,              // (2304, 128)
    P_ACT_B,              // (2304,)
    P_VAL_W,              // (1, 128)
    P_VAL_B,              // (1,)
    // Group 1: Slot head (active iff n_h > 0)
    P_SLOT_W1,            // (64, 200)
    P_SLOT_B1,            // (64,)
    P_SLOT_W2,            // (1, 64)
    P_SLOT_B2,            // (1,)
    // Group 2: Shop head (active iff has_shop_phase; P_KEY_EMB also active when has_move_rows)
    P_KEY_EMB,            // (n_keys+1, 8)
    P_SHOP_ROW_W,         // (64, 115)
    P_SHOP_ROW_B,         // (64,)
    P_SHOP_CTX_W,         // (64, 551)
    P_SHOP_MID_W,         // (64, 64)
    P_SHOP_MID_B,         // (64,)
    P_SHOP_OUT_W,         // (1, 64)
    P_SHOP_OUT_B,         // (1,)
    P_SHOP_OFFER_W,       // (16, 16)
    P_SHOP_OFFER_B,       // (16,)
    // Group 3: Move head (active iff has_move_rows; zero-sized when has_move_head == 0)
    P_MOVE_ROW_W,         // (64, 83)
    P_MOVE_ROW_B,         // (64,)
    P_MOVE_CTX_W,         // (64, 128)
    P_MOVE_MID_W,         // (64, 64)
    P_MOVE_MID_B,         // (64,)
    P_MOVE_OUT_W,         // (1, 64)
    P_MOVE_OUT_B,         // (1,)
    // Group 4: Hand move head (active iff has_hmove_rows; zero-sized when has_hmove_head == 0)
    P_HMOVE_ROW_W,        // (64, 99)
    P_HMOVE_ROW_B,        // (64,)
    P_HMOVE_CTX_W,        // (64, 128)
    P_HMOVE_MID_W,        // (64, 64)
    P_HMOVE_MID_B,        // (64,)
    P_HMOVE_OUT_W,        // (1, 64)
    P_HMOVE_OUT_B,        // (1,)
    // Group 5: Optional phase-indexed move entry biases (zero-sized when has_move_phase_bias == 0)
    P_MOVE_PHASE_B,       // (4,)
    P_HMOVE_PHASE_B,      // (4,)
    // Group 6: Optional compact actor held-joker embedding (zero-sized when compact_actor == 0)
    P_PI_KEY_EMB,         // (n_keys+1, 8)
    // Group 7: Optional copier facts (zero-sized when off). Each is added to its head's first layer.
    P_VF_COPY_W,          // (64, 25)  always active, like P_VF_SHOP_ROW_W
    P_COPY_SHOP_W,        // (64, 25)  active iff there are shop rows
    P_COPY_MOVE_W,        // (64, 25)  active iff there are move rows
    P_NUM_SLICES
};

static constexpr int N_SLOTS = 436;
static constexpr int A_DIM = 2304;
static constexpr int VF_ROW = 64;
static constexpr int EMB = 8;
static constexpr int OFFER = 16;
static constexpr int MOVE_JOKERS_N = 16;
static constexpr int MOVE_REFS_N = 32;
static constexpr int MOVE_REFS_W = 5;
static constexpr int MOVE_BASE_W = 67;
static constexpr int MOVE_IN_W = 83;
static constexpr int HMOVE_SLOTS_N = 32;
static constexpr int HMOVE_REFS_N = 32;
static constexpr int HMOVE_REFS_W = 5;
static constexpr int HMOVE_IN_W = 99;

// Must match MSL struct ParamInfo exactly!
struct ParamInfo {
    uint32_t offset;      // in floats
    uint32_t count;       // in floats
    uint32_t active;      // 1 if param received grad this minibatch
    float    step_size;   // lr / (1 - beta1^t)
    float    inv_bc2_rt;  // 1 / sqrt(1 - beta2^t)
    float    _pad0;
};

struct AdamHyper {
    float beta1;
    float beta2;
    float eps;
    float weight_decay;
    int   n_tgs;
};

struct RolloutObsPtrs {
    const float* vf_keys[9];    // consumable, entity_counts, global, hand_card, hand_summary, joker, pack_card, shop_item, v3
    int          vf_widths[9];  // 28, 5, 235, 120, 61, 120, 75, 90, 185 (sum = 919)
    const float* menu_keys[5];  // in pol.menu_keys order: menu, menu_high, menu_hidden, menu_discard, menu_discard_ratio
    int          menu_strides[5]; // row stride in floats (436 when compressed, 2304 if widened)
    const float* shop_base;     // (Total, 64, 63)
    const float* shop_cards;    // (Total, 32, 15)
    const void*  shop_refs;     // (Total, 2304, 4) uint8 or float32
    int          shop_refs_is_u8;
    const uint8_t* masks_u8;    // (Total, 2304)
    const int64_t* actions;     // (Total,)
    const float* old_values;    // (Total,)
    const float* old_log_probs; // (Total,)
    const float* advantages;    // (Total,)
    const float* returns_;      // (Total,)
    int          bs_steps;
    int          n_envs;
    int          shop_key_col;
    int          shop_ncards_col;
    int          shop_base_n;
    int          shop_base_w;
    int          shop_cards_n;
    int          shop_cards_w;
    int          has_v3;
    int          v3_hand_col;
    const float* pending;      // (Total, 16) or nullptr
    const float* move_jokers;  // (Total, 16, 15) or nullptr
    const float* move_refs;    // (Total, 32, 5) or nullptr
    int          has_move_head;
    const float* tarot_pending; // (Total, 8) or nullptr
    int          has_tarot_steps;
    const float* hand_pending;  // (Total, 16) or nullptr
    const float* hmove_refs;    // (Total, 32, 5) or nullptr
    int          has_hmove_head;
};

struct MinibatchResult {
    float pg_loss;
    float ent_loss;
    float vf_loss;
    float clip_frac;
    float approx_kl;
    float total_loss;
    float prior_kl;
    float sell_prior_kl;
    float sell_prior_elig_frac;
    float sell_prior_kl_elig;
    int   stopped_early;
};

// ---------------------------------------------------------------------------
// Metal 4 Shaders (compiled once per engine with TRUNK_W / HEAD_W macros)
// ---------------------------------------------------------------------------
static NSString *const kMetalTrainMSL = @R"(
#include <metal_stdlib>
using namespace metal;

#ifndef TRUNK_W
#define TRUNK_W 128
#endif
#ifndef HEAD_W
#define HEAD_W 64
#endif
#ifndef COMPACT_ACTOR
#define COMPACT_ACTOR 0
#endif

constant int N_SLOTS = 436;
constant int A_DIM = 2304;
constant int H_TRUNK = TRUNK_W;
constant int H_HEAD = HEAD_W;
constant int HEAD_F2 = HEAD_W / 2;
constant int F2_PER_LANE = HEAD_W / 64;
constant int VF_ROW = HEAD_W;
constant int EMB = 8;
#if COMPACT_ACTOR
constant int VF_TAIL = 2 * HEAD_W + 64;
#else
constant int VF_TAIL = 2 * HEAD_W + EMB;
#endif
constant int SLOT_IN = 72 + TRUNK_W;
constant int SHOP_CTX_IN = TRUNK_W + 423;
constant int OFFER = 16;

struct ParamInfo {
    uint  offset;
    uint  count;
    uint  active;
    float step_size;
    float inv_bc2_rt;
    float _pad0;
};

struct AdamHyper {
    float beta1;
    float beta2;
    float eps;
    float weight_decay;
    int   n_tgs;
};

// 1. Pre-fold LayerNorm affine weights into Linear1 for Actor:
//    w_eff_act[h, d] = lin_w_act[h, d] * ln_w_act[d]  (eliminates writing & reading y_ln (25.4 MB/mb)!)
//    wz_gamma[h]     = sum_{d>=D_act} lin_w_zero[h, d] * ln_w_zero[d]
//    b_eff[h]        = lin_b[h] + sum_d lin_w[h, d] * ln_b[d]
kernel void actor_wz_precomp(
    device const float* lin_w_act  [[buffer(0)]], // (128, D_act)
    device const float* lin_w_zero [[buffer(1)]], // (128, D_zero)
    device const float* ln_w       [[buffer(2)]], // (D,)
    device const float* ln_b       [[buffer(3)]], // (D,)
    device const float* lin_b      [[buffer(4)]], // (128,)
    device float*       w_eff_act  [[buffer(5)]], // (128, D_act)
    device float*       wz_gamma   [[buffer(6)]], // (128,)
    device float*       b_eff      [[buffer(7)]], // (128,)
    constant int&       D_act      [[buffer(8)]],
    constant int&       D_zero     [[buffer(9)]],
    uint h    [[threadgroup_position_in_grid]],
    uint tid  [[thread_index_in_threadgroup]],
    uint lane [[thread_index_in_simdgroup]],
    uint sid  [[simdgroup_index_in_threadgroup]])
{
    const device float* wa = lin_w_act  + (size_t)h * D_act;
    const device float* wz = lin_w_zero + (size_t)h * D_zero;
    device float* we = w_eff_act + (size_t)h * D_act;
    float ag = 0.0f, ab = 0.0f;
    for (int d = (int)tid; d < D_act; d += 256) {
        float w = wa[d];
        we[d] = w * ln_w[d];
        ab = fma(w, ln_b[d], ab);
    }
    for (int d = (int)tid; d < D_zero; d += 256) {
        float w = wz[d];
        ag = fma(w, ln_w[D_act + d], ag);
        ab = fma(w, ln_b[D_act + d], ab);
    }
    threadgroup float tg_g[8];
    threadgroup float tg_b[8];
    float sg = simd_sum(ag), sb = simd_sum(ab);
    if (lane == 0) { tg_g[sid] = sg; tg_b[sid] = sb; }
    threadgroup_barrier(mem_flags::mem_threadgroup);
    if (sid == 0) {
        float vg = simd_sum((lane < 8) ? tg_g[lane] : 0.0f);
        float vb = simd_sum((lane < 8) ? tg_b[lane] : 0.0f);
        if (lane == 0) {
            wz_gamma[h] = vg;
            b_eff[h] = lin_b[h] + vb;
        }
    }
}

// 1b. Pre-fold Critic LayerNorm affine weights into Critic Lin1:
//     vf_w_eff[h, d] = vf_lin1_w[h, d] * vf_ln0_w[d]
//     vf_b_eff[h]    = vf_lin1_b[h] + sum_d vf_lin1_w[h, d] * vf_ln0_b[d]
kernel void critic_ln_precomp(
    device const float* lin_w  [[buffer(0)]], // (128, D_vf)
    device const float* ln_w   [[buffer(1)]], // (D_vf,)
    device const float* ln_b   [[buffer(2)]], // (D_vf,)
    device const float* lin_b  [[buffer(3)]], // (128,)
    device float*       w_eff  [[buffer(4)]], // (128, D_vf)
    device float*       b_eff  [[buffer(5)]], // (128,)
    constant int&       D_vf   [[buffer(6)]],
    uint h    [[threadgroup_position_in_grid]],
    uint tid  [[thread_index_in_threadgroup]],
    uint lane [[thread_index_in_simdgroup]],
    uint sid  [[simdgroup_index_in_threadgroup]])
{
    const device float* wr = lin_w + (size_t)h * D_vf;
    device float* we = w_eff + (size_t)h * D_vf;
    float ab = 0.0f;
    for (int d = (int)tid; d < D_vf; d += 256) {
        float w = wr[d];
        we[d] = w * ln_w[d];
        ab = fma(w, ln_b[d], ab);
    }
    threadgroup float tg_b[8];
    float sb = simd_sum(ab);
    if (lane == 0) tg_b[sid] = sb;
    threadgroup_barrier(mem_flags::mem_threadgroup);
    if (sid == 0) {
        float vb = simd_sum((lane < 8) ? tg_b[lane] : 0.0f);
        if (lane == 0) b_eff[h] = lin_b[h] + vb;
    }
}

// 2. Fused Gather + Exact Sparse LayerNorm forward (writes ONLY xhat & zscale — NO y_ln write!)
kernel void sparse_ln_gather_fwd_split(
    device const float* vf_flat_all [[buffer(0)]], // (Total, D_vf_flat)
    device const float* menu_all    [[buffer(1)]], // (Total, 2180)
    device const int*   bi          [[buffer(2)]], // (B,)
    device float*       xhat_o      [[buffer(3)]], // (B, D_act)
    device float*       zscale      [[buffer(4)]], // (B,)
    constant int&       D_vf_flat   [[buffer(5)]], // 919
    constant int&       D_act       [[buffer(6)]], // 3099
    constant int&       D           [[buffer(7)]], // 12439
    constant float&     eps         [[buffer(8)]],
    uint b    [[threadgroup_position_in_grid]],
    uint tid  [[thread_index_in_threadgroup]],
    uint lane [[thread_index_in_simdgroup]],
    uint sid  [[simdgroup_index_in_threadgroup]])
{
    int src = bi[b];
    const device float* x_vf = vf_flat_all + (size_t)src * D_vf_flat;
    const device float* x_mn = menu_all    + (size_t)src * (D_act - D_vf_flat);
    device float* xh = xhat_o + (size_t)b * D_act;

    threadgroup float tg_sum[8];
    threadgroup float tg_var[8];

    float lsum = 0.0f;
    for (int d = (int)tid; d < D_act; d += 256) {
        lsum += (d < D_vf_flat) ? x_vf[d] : x_mn[d - D_vf_flat];
    }
    float ss = simd_sum(lsum);
    if (lane == 0) tg_sum[sid] = ss;
    threadgroup_barrier(mem_flags::mem_threadgroup);
    if (sid == 0) {
        float v = simd_sum((lane < 8) ? tg_sum[lane] : 0.0f);
        if (lane == 0) tg_sum[0] = v / (float)D;
    }
    threadgroup_barrier(mem_flags::mem_threadgroup);
    float mean = tg_sum[0];

    float lvar = 0.0f;
    for (int d = (int)tid; d < D_act; d += 256) {
        float v = (d < D_vf_flat) ? x_vf[d] : x_mn[d - D_vf_flat];
        float df = v - mean;
        lvar = fma(df, df, lvar);
    }
    float sv = simd_sum(lvar);
    if (lane == 0) tg_var[sid] = sv;
    threadgroup_barrier(mem_flags::mem_threadgroup);
    if (sid == 0) {
        float v = simd_sum((lane < 8) ? tg_var[lane] : 0.0f);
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
        float v = (d < D_vf_flat) ? x_vf[d] : x_mn[d - D_vf_flat];
        xh[d] = (v - mean) * rstd;
    }
}

// 2b. Compact Actor Gather (vf_flat + positional 8x8 pi_key_emb) + LayerNorm forward
kernel void compact_pi_ln_fwd(
    device const float* vf_flat_all [[buffer(0)]], // (Total, D_vf_flat)
    device const int*   jk_all      [[buffer(1)]], // (Total, 8)
    device const float* held_j_all  [[buffer(2)]], // (Total, 8)
    device const float* pi_key_emb  [[buffer(3)]], // (V, 8)
    device const int*   bi          [[buffer(4)]], // (B,)
    device float*       xhat_o      [[buffer(5)]], // (B, D_pi)
    device float*       rstd_o      [[buffer(6)]], // (B,)
    constant int&       D_vf_flat   [[buffer(7)]],
    constant int&       D_pi        [[buffer(8)]], // D_vf_flat + 64
    constant float&     eps         [[buffer(9)]],
    uint b    [[threadgroup_position_in_grid]],
    uint tid  [[thread_index_in_threadgroup]],
    uint lane [[thread_index_in_simdgroup]],
    uint sid  [[simdgroup_index_in_threadgroup]])
{
    int src = bi[b];
    const device float* x_vf = vf_flat_all + (size_t)src * D_vf_flat;
    threadgroup float tg_jk[64];
    threadgroup float tg_sum[8];
    threadgroup float tg_var[8];

    if (tid < 64u) {
        int j = (int)(tid >> 3);
        int col = (int)(tid & 7u);
        float hj = held_j_all[(size_t)src * 8 + j];
        int k = (hj != 0.0f) ? jk_all[(size_t)src * 8 + j] : 0;
        tg_jk[tid] = (hj != 0.0f) ? (pi_key_emb[(size_t)k * 8 + col] * hj) : 0.0f;
    }
    threadgroup_barrier(mem_flags::mem_threadgroup);

    float xv[5];
    int n_loc = 0;
    float lsum = 0.0f;
    for (int d = (int)tid; d < D_pi; d += 256) {
        float v = (d < D_vf_flat) ? x_vf[d] : tg_jk[d - D_vf_flat];
        xv[n_loc++] = v;
        lsum += v;
    }
    float ss = simd_sum(lsum);
    if (lane == 0) tg_sum[sid] = ss;
    threadgroup_barrier(mem_flags::mem_threadgroup);
    if (sid == 0) {
        float v = simd_sum((lane < 8) ? tg_sum[lane] : 0.0f);
        if (lane == 0) tg_sum[0] = v / (float)D_pi;
    }
    threadgroup_barrier(mem_flags::mem_threadgroup);
    float mean = tg_sum[0];

    float lvar = 0.0f;
    for (int k = 0; k < n_loc; k++) {
        float df = xv[k] - mean;
        lvar = fma(df, df, lvar);
    }
    float sv = simd_sum(lvar);
    if (lane == 0) tg_var[sid] = sv;
    threadgroup_barrier(mem_flags::mem_threadgroup);
    if (sid == 0) {
        float v = simd_sum((lane < 8) ? tg_var[lane] : 0.0f);
        if (lane == 0) {
            float rstd = rsqrt(v / (float)D_pi + eps);
            tg_var[0] = rstd;
            rstd_o[b] = rstd;
        }
    }
    threadgroup_barrier(mem_flags::mem_threadgroup);
    float rstd = tg_var[0];

    device float* xh = xhat_o + (size_t)b * D_pi;
    for (int k = 0; k < n_loc; k++) {
        int d = (int)tid + k * 256;
        xh[d] = (xv[k] - mean) * rstd;
    }
}

// 2c. Deterministic compact-actor pi_key_emb backward reading kind==0u entries of vf_eoffs/vf_eent
kernel void det_emb8_bwd_pi_jk_csr(
    device const int*   offs    [[buffer(0)]], // (V + 1,)
    device const uint*  entries [[buffer(1)]], // (nnz,)
    device const float* g_pi_jk [[buffer(2)]], // (B, 64)
    device float*       gw      [[buffer(3)]], // (V, 8)
    uint v   [[threadgroup_position_in_grid]],
    uint tid [[thread_index_in_threadgroup]])
{
    int row = (int)v;
    int e = (int)(tid & 7);
    int stripe = (int)(tid >> 3);
    if (row == 0) {
        if (stripe == 0) gw[e] = 0.0f;
        return;
    }
    int s = offs[row], end = offs[row + 1];
    float acc = 0.0f;
    for (int i = s + stripe; i < end; i += 16) {
        uint ent = entries[i];
        if ((ent >> 30) == 0u) {
            uint idx = ent & 0x3FFFFFFFu;
            acc += g_pi_jk[(size_t)(idx >> 3) * 64u + (idx & 7u) * 8u + e];
        }
    }
    threadgroup float tg[16][8];
    tg[stripe][e] = acc;
    threadgroup_barrier(mem_flags::mem_threadgroup);
    if (stripe == 0) {
        float sum = 0.0f;
        for (int r = 0; r < 16; r++) sum += tg[r][e];
        gw[(size_t)row * 8 + e] = sum;
    }
}

// 3. Add bias + optional zscale*wz_gamma + SiLU forward (saves pre-activation z and post-activation a)
kernel void add_bias_wz_silu_fwd(
    device float*       z       [[buffer(0)]], // (B, H) in/out: pre-act after bias+wz
    device float*       a_out   [[buffer(1)]], // (B, H)
    device const float* bias    [[buffer(2)]], // (H,)
    device const float* wz_gam  [[buffer(3)]], // (H,) or dummy
    device const float* zscale  [[buffer(4)]], // (B,) or dummy
    constant int&       B       [[buffer(5)]],
    constant int&       H       [[buffer(6)]],
    constant int&       use_wz  [[buffer(7)]],
    uint2 gid [[thread_position_in_grid]])
{
    int h = (int)gid.x;
    int b = (int)gid.y;
    if (h >= H || b >= B) return;
    size_t idx = (size_t)b * H + h;
    float v = z[idx] + bias[h];
    if (use_wz) v = fma(zscale[b], wz_gam[h], v);
    z[idx] = v;
    float sig = 1.0f / (1.0f + exp(-v));
    a_out[idx] = v * sig;
}

// 4. SiLU backward: g_z = g_a * silu'(z)
kernel void silu_bwd_elem(
    device const float* g_a  [[buffer(0)]],
    device const float* z    [[buffer(1)]],
    device float*       g_z  [[buffer(2)]],
    constant int&       N    [[buffer(3)]],
    uint gid [[thread_position_in_grid]])
{
    int i = (int)gid;
    if (i >= N) return;
    float v = z[i];
    float sig = 1.0f / (1.0f + exp(-v));
    float ds = sig * (1.0f + v * (1.0f - sig));
    g_z[i] = g_a[i] * ds;
}

// 5. Reduce independent row ranges, then combine them in ascending order.
kernel void col_sum_split_p1(
    device const float* X      [[buffer(0)]], // (B, H)
    device const float* zscale [[buffer(1)]], // (B,) or dummy
    device float*       part_b [[buffer(2)]], // (8, H)
    device float*       part_z [[buffer(3)]], // (8, H) or dummy
    constant int&       B      [[buffer(4)]],
    constant int&       H      [[buffer(5)]],
    constant int&       S      [[buffer(6)]], // number of row splits
    constant int&       do_z   [[buffer(7)]],
    uint2 tgp [[threadgroup_position_in_grid]],
    uint lane [[thread_index_in_simdgroup]])
{
    // Preserve the eight original accumulation chains in both layouts. For
    // narrow matrices four groups share a 32-column tile, each loading four
    // successive rows of its stripe at a time.
    int stripe = (int)tgp.y % 8;
    int width = 256 / S;
    int h = (int)tgp.x * 32 + (int)tgp.y / 8 * width + (int)lane % width;
    bool valid_h = (h < H);
    float acc = 0.0f, accz = 0.0f;
    if (S == 8) {
        if (!valid_h) return;
        for (int b = stripe; b < B; b += 8) {
            float v = X[(size_t)b * H + h];
            acc += v;
            if (do_z) accz = fma(v, zscale[b], accz);
        }
    } else {
        for (int b = stripe; b < B; b += 32) {
            int row = b + ((int)lane / 8) * 8;
            float x = (valid_h && row < B) ? X[(size_t)row * H + h] : 0.0f;
            float z = (do_z && row < B) ? zscale[row] : 0.0f;
            #pragma unroll
            for (int i = 0; i < 4; ++i) {
                if (b + 8 * i >= B) break;
                ushort src = (ushort)(lane % 8 + 8 * i);
                float v = simd_shuffle(x, src);
                acc += v;
                if (do_z) accz = fma(v, simd_shuffle(z, src), accz);
            }
        }
    }
    if ((int)lane < width && valid_h) {
        part_b[stripe * H + h] = acc;
        if (do_z) part_z[stripe * H + h] = accz;
    }
}

kernel void col_sum_split_p2(
    device const float* part_b [[buffer(0)]],
    device const float* part_z [[buffer(1)]],
    device float*       out_b  [[buffer(2)]],
    device float*       out_z  [[buffer(3)]],
    constant int&       H      [[buffer(4)]],
    constant int&       do_z   [[buffer(5)]],
    uint gid [[thread_position_in_grid]])
{
    int h = (int)gid;
    if (h >= H) return;
    float s0 = 0.0f, s1 = 0.0f;
    for (int sp = 0; sp < 8; sp++) {
        s0 += part_b[(size_t)sp * H + h];
        if (do_z) s1 += part_z[(size_t)sp * H + h];
    }
    out_b[h] = s0;
    if (do_z) out_z[h] = s1;
}

// 5b. Opt-in Tier B / O-4 parallel column reduction (zero simd_shuffle serial chain, det_ulp=0).
kernel void col_sum_split_p1_par(
    device const float* X      [[buffer(0)]],
    device const float* zscale [[buffer(1)]],
    device float*       part_b [[buffer(2)]], // (S, H)
    device float*       part_z [[buffer(3)]], // (S, H) or dummy
    constant int&       B      [[buffer(4)]],
    constant int&       H      [[buffer(5)]],
    constant int&       S      [[buffer(6)]], // 8 (wide) or 32 (narrow)
    constant int&       do_z   [[buffer(7)]],
    uint2 tgp [[threadgroup_position_in_grid]],
    uint lane [[thread_index_in_simdgroup]])
{
    int sp = (int)tgp.y;
    int h = (int)tgp.x * 32 + (int)lane;
    if (h >= H) return;
    float acc = 0.0f, accz = 0.0f;
    for (int b = sp; b < B; b += S) {
        float v = X[(size_t)b * H + h];
        acc += v;
        if (do_z) accz = fma(v, zscale[b], accz);
    }
    part_b[(size_t)sp * H + h] = acc;
    if (do_z) part_z[(size_t)sp * H + h] = accz;
}

kernel void col_sum_split_p2_par(
    device const float* part_b [[buffer(0)]],
    device const float* part_z [[buffer(1)]],
    device float*       out_b  [[buffer(2)]],
    device float*       out_z  [[buffer(3)]],
    constant int&       H      [[buffer(4)]],
    constant int&       S      [[buffer(5)]],
    constant int&       do_z   [[buffer(6)]],
    uint gid [[thread_position_in_grid]])
{
    int h = (int)gid;
    if (h >= H) return;
    float s0 = 0.0f, s1 = 0.0f;
    for (int sp = 0; sp < S; sp++) {
        s0 += part_b[(size_t)sp * H + h];
        if (do_z) s1 += part_z[(size_t)sp * H + h];
    }
    out_b[h] = s0;
    if (do_z) out_z[h] = s1;
}

// 6. Sparse Linear + LayerNorm backward assembly (caches g_lin_b & g_go_z in threadgroup memory!)
kernel void sparse_ln_lin_bwd_assemble(
    device const float* M          [[buffer(0)]], // (128, D_act) = g_z1^T @ xhat
    device const float* g_go_z     [[buffer(1)]], // (128,)
    device const float* g_lin_b    [[buffer(2)]], // (128,)
    device const float* ln_w       [[buffer(3)]], // (D,)
    device const float* ln_b       [[buffer(4)]], // (D,)
    device const float* lin_w_act  [[buffer(5)]], // (128, D_act)
    device const float* lin_w_zero [[buffer(6)]], // (128, D_zero)
    device float*       g_w_act    [[buffer(7)]], // (128, D_act)
    device float*       g_w_zero   [[buffer(8)]], // (128, D_zero)
    device float*       g_ln_w     [[buffer(9)]], // (D,)
    device float*       g_ln_b     [[buffer(10)]],// (D,)
    constant int&       D_act      [[buffer(11)]],
    constant int&       D          [[buffer(12)]],
    uint gid [[thread_position_in_grid]],
    uint tid [[thread_index_in_threadgroup]])
{
    threadgroup float tg_gb[H_TRUNK];
    threadgroup float tg_gz[H_TRUNK];
    if (tid < (uint)H_TRUNK) { tg_gb[tid] = g_lin_b[tid]; tg_gz[tid] = g_go_z[tid]; }
    threadgroup_barrier(mem_flags::mem_threadgroup);

    int d = (int)gid;
    if (d >= D) return;
    float lw = ln_w[d];
    float lb = ln_b[d];
    float acc_lnw = 0.0f;
    float acc_lnb = 0.0f;
    if (d < D_act) {
        for (int h = 0; h < H_TRUNK; h++) {
            size_t idx = (size_t)h * D_act + d;
            float mh = M[idx];
            float gb = tg_gb[h];
            float wa = lin_w_act[idx];
            g_w_act[idx] = fma(mh, lw, gb * lb);
            acc_lnw = fma(wa, mh, acc_lnw);
            acc_lnb = fma(gb, wa, acc_lnb);
        }
    } else {
        int dz = d - D_act;
        int D_zero = D - D_act;
        for (int h = 0; h < H_TRUNK; h++) {
            size_t idx = (size_t)h * D_zero + dz;
            float gz = tg_gz[h];
            float gb = tg_gb[h];
            float wz = lin_w_zero[idx];
            g_w_zero[idx] = fma(gz, lw, gb * lb);
            acc_lnw = fma(gz, wz, acc_lnw);
            acc_lnb = fma(gb, wz, acc_lnb);
        }
    }
    g_ln_w[d] = acc_lnw;
    g_ln_b[d] = acc_lnb;
}

// 7. Unpack slot_head.0.weight (HEAD_W, SLOT_IN) -> contiguous small slices for MPSMatrix + paired kernels
kernel void prep_slot_weights(
    device const float* w1     [[buffer(0)]], // (HEAD_W, SLOT_IN)
    device float*       w_sum  [[buffer(1)]], // (HEAD_W, 15)
    device float*       w_max  [[buffer(2)]], // (HEAD_W, 15)
    device float*       w_smk  [[buffer(3)]], // (HEAD_W, 17) = w_sel - w_kept
    device float*       w_kept [[buffer(4)]], // (HEAD_W, 17)
    device float*       w_lay  [[buffer(5)]], // (HEAD_W, 3)
    device float*       w_menu [[buffer(6)]], // (HEAD_W, 5)
    device float*       w_lat  [[buffer(7)]], // (HEAD_W, H_TRUNK)
    uint h [[threadgroup_position_in_grid]],
    uint tid [[thread_index_in_threadgroup]])
{
    const device float* row = w1 + (size_t)h * SLOT_IN;
    for (int k = (int)tid; k < 15; k += 64) {
        w_sum[h * 15 + k] = row[0 + k];
        w_max[h * 15 + k] = row[15 + k];
    }
    for (int k = (int)tid; k < 17; k += 64) {
        float ws = row[30 + k];
        float wk = row[47 + k];
        w_smk[h * 17 + k] = ws - wk;
        w_kept[h * 17 + k] = wk;
    }
    if (tid < 3) w_lay[h * 3 + tid] = row[64 + tid];
    if (tid < 5) w_menu[h * 5 + tid] = row[67 + tid];
    for (int k = (int)tid; k < H_TRUNK; k += 64) w_lat[(size_t)h * H_TRUNK + k] = row[72 + k];
}

// 8. SlotHead one-hot + hand_card + latent gather directly from vf_flat_all (hand_card at col offset 268)
kernel void slot_oh_prep_split(
    device const float* vf_flat_all [[buffer(0)]], // (Total, D_vf_flat)
    device const float* inh_all     [[buffer(1)]], // (Total, 8)
    device const float* latent_pi   [[buffer(2)]], // (B, H_TRUNK)
    device const int*   hand_bi     [[buffer(3)]], // (n_h,)
    device const int*   hand_b      [[buffer(4)]], // (n_h,)
    device float*       hc_out      [[buffer(5)]], // (n_h, 8, 15)
    device float*       oh_out      [[buffer(6)]], // (n_h, 8, 17)
    device float*       oh_sum      [[buffer(7)]], // (n_h, 17)
    device float*       lat_h_out   [[buffer(8)]], // (n_h, H_TRUNK)
    constant int&       D_vf_flat   [[buffer(9)]],
    constant int&       hc_col_off  [[buffer(10)]], // 268
    uint n_idx [[threadgroup_position_in_grid]],
    uint tid   [[thread_index_in_threadgroup]])     // 0..31 (1 simdgroup)
{
    int b_orig = hand_bi[n_idx];
    int b_loc  = hand_b[n_idx];

    // Copy latent_pi[b_loc] -> lat_h_out[n_idx] (H_TRUNK floats across 32 lanes)
    const device float* lsrc = latent_pi + (size_t)b_loc * H_TRUNK;
    device float* ldst = lat_h_out + (size_t)n_idx * H_TRUNK;
    for (int k = (int)tid; k < H_TRUNK; k += 32) ldst[k] = lsrc[k];

    // Copy hc (8*15 = 120 floats)
    const device float* hc_src = vf_flat_all + (size_t)b_orig * D_vf_flat + hc_col_off;
    device float* hc_dst = hc_out + (size_t)n_idx * 120;
    for (int k = (int)tid; k < 120; k += 32) hc_dst[k] = hc_src[k];

    threadgroup float tg_oh[8 * 17];
    if (tid < 8) {
        int c = (int)tid;
        const device float* h_c = hc_src + c * 15;
        device float* od = oh_out + (size_t)n_idx * 136 + c * 17;
        float inh = inh_all[(size_t)b_orig * 8 + c];
        int rank = (int)rint(h_c[0] * 14.0f);
        float vis = (rank >= 2 && h_c[7] < 0.5f) ? inh : 0.0f;
        for (int k = 0; k < 17; k++) { od[k] = 0.0f; tg_oh[c * 17 + k] = 0.0f; }
        if (vis != 0.0f) {
            int r_idx = clamp(rank - 2, 0, 12);
            int s_idx = clamp((int)rint(h_c[1] * 3.0f), 0, 3);
            od[r_idx] = vis;
            od[13 + s_idx] = vis;
            tg_oh[c * 17 + r_idx] = vis;
            tg_oh[c * 17 + 13 + s_idx] = vis;
        }
    }
    simdgroup_barrier(mem_flags::mem_threadgroup);
    if (tid < 17) {
        float s = 0.0f;
        for (int c = 0; c < 8; c++) s += tg_oh[c * 17 + tid];
        oh_sum[(size_t)n_idx * 17 + tid] = s;
    }
}

// 9. Add bias b1 to dec_proj (n_h, 64) in-place
kernel void add_row_bias_inplace(
    device float*       X    [[buffer(0)]],
    device const float* bias [[buffer(1)]],
    constant int&       R    [[buffer(2)]],
    constant int&       C    [[buffer(3)]],
    uint2 gid [[thread_position_in_grid]])
{
    int c = (int)gid.x, r = (int)gid.y;
    if (c < C && r < R) X[(size_t)r * C + c] += bias[c];
}

// 10. Paired Play+Discard float2 SIMDgroup SlotHead Forward (exact or opt-in clamped fast::tanh)
static inline float2 clamped_fast_tanh_f2(float2 x) {
    float2 c = clamp(x, float2(-10.0f), float2(10.0f));
    float2 t = metal::fast::tanh(c);
    return select(t, x, isnan(x));
}

// Opt-in (BALATRO_METAL_FAST_SILU=1, --slot-act silu) fast SiLU: fast::exp and fast::divide on x clamped to
// [-80, 20]; x < -80 gives 0, x > 20 gives x, NaN stays NaN. The backward recomputes from the saved pre-activation.
static inline float2 fast_silu_f2(float2 x) {
    float2 c = clamp(x, float2(-80.0f), float2(20.0f));
    float2 e = metal::fast::exp(-c);
    float2 y = metal::fast::divide(x, float2(1.0f) + e);
    y = select(y, float2(0.0f), x < float2(-80.0f));
    y = select(y, x, x > float2(20.0f));
    return select(y, x, isnan(x));
}

static inline void fast_silu_bwd_f2(float2 x, thread float2& h_val, thread float2& d_val) {
    // silu'(x) = sig + x sig (1 - sig), and 1 - sig = e sig with e = exp(-x), so d = sig + h e sig.
    float2 c = clamp(x, float2(-80.0f), float2(20.0f));
    float2 e = metal::fast::exp(-c);
    float2 sig = metal::fast::divide(float2(1.0f), float2(1.0f) + e);
    float2 h = x * sig;
    float2 d = fma(h, e * sig, sig);
    bool2 lo = x < float2(-80.0f);
    bool2 hi = x > float2(20.0f);
    bool2 nn = isnan(x);
    h_val = select(select(select(h, float2(0.0f), lo), x, hi), x, nn);
    d_val = select(select(select(d, float2(0.0f), lo), float2(1.0f), hi), x, nn);
}

template <int ACT_MODE>
static inline float2 slot_act_f2(float2 x) {
    if (ACT_MODE == 2) return x / (float2(1.0f) + fabs(x));
    if (ACT_MODE == 3) return select(x * 0.1f, x, x > float2(0.0f));
    if (ACT_MODE == 4) {
        float2 c = clamp(x, float2(-1.0f), float2(1.0f));
        return select(c, x, isnan(x));
    }
    if (ACT_MODE == 5) return x / (float2(1.0f) + exp(-x));
    if (ACT_MODE == 6) return fast_silu_f2(x);
    return (ACT_MODE == 1) ? clamped_fast_tanh_f2(x) : tanh(x);
}

template <int ACT_MODE>
static inline void slot_fwd_paired_f2_impl(
    device const float*  hc_h,
    device const float2* card_proj,
    device const float2* dec_proj,
    device const float*  menu_all,
    device const uchar*  card_idx,
    device const uchar*  card_cnt,
    device const int*    lay_all,
    device const int*    h_ncombos,
    device const int*    bi_hand,
    device const float*  w_max,
    device const float*  w_menu,
    device const float*  w_lay,
    device const float2* w2,
    device const float*  b2,
    device float2*       h_out,
    device float*        out,
    int                  chunks,
    threadgroup float*   tg_hc,
    threadgroup float2*  tg_cp,
    uint2 tgp,
    uint lane)
{
    int n_idx = (int)tgp.y;
    int chunk = (int)tgp.x;

    int b_orig = bi_hand[n_idx];
    int lay = lay_all[b_orig];
    int h = lay >> 2;
    int hp = (lay >> 1) & 1;
    int hd = lay & 1;
    int nc = h_ncombos[h];
    int n_valid = nc * (hp + hd);

    int combos_per_chunk = (218 + chunks - 1) / chunks;
    int s_start = chunk * combos_per_chunk;
    int s_end = min(s_start + combos_per_chunk, 218);

    size_t b_base_out = (size_t)n_idx * N_SLOTS;
    if (n_valid == 0 || s_start >= nc) {
        if (lane == 0) {
            for (int s = s_start; s < s_end; s++) {
                if (s >= n_valid) out[b_base_out + s] = 0.0f;
                int s2 = s + 218;
                if (s2 >= n_valid && s2 < N_SLOTS) out[b_base_out + s2] = 0.0f;
            }
        }
        return;
    }

    for (int idx = (int)lane; idx < 120; idx += 32) tg_hc[idx] = hc_h[(size_t)n_idx * 120 + idx];
    if (lane < 15) tg_hc[120 + lane] = 0.0f;
    for (int idx = (int)lane; idx < 8 * HEAD_F2; idx += 32) tg_cp[idx] = card_proj[(size_t)n_idx * (8 * HEAD_F2) + idx];
    #pragma unroll
    for (int g = 0; g < F2_PER_LANE; g++) tg_cp[8 * HEAD_F2 + g * 32 + (int)lane] = float2(0.0f);
    simdgroup_barrier(mem_flags::mem_threadgroup);

    float2 dec[F2_PER_LANE], wcnt[F2_PER_LANE], wpl[F2_PER_LANE], wds[F2_PER_LANE], w2v[F2_PER_LANE];
    float2 wm[F2_PER_LANE][15];
    float2 wmn[F2_PER_LANE][5];
    #pragma unroll
    for (int g = 0; g < F2_PER_LANE; g++) {
        int fl = (int)lane + g * 32;
        int j0 = fl * 2;
        int j1 = j0 + 1;
        dec[g]  = dec_proj[(size_t)n_idx * HEAD_F2 + fl];
        wcnt[g] = float2(w_lay[j0 * 3 + 0], w_lay[j1 * 3 + 0]);
        wpl[g]  = float2(w_lay[j0 * 3 + 1], w_lay[j1 * 3 + 1]);
        wds[g]  = float2(w_lay[j0 * 3 + 2], w_lay[j1 * 3 + 2]);
        w2v[g]  = w2[fl];
        for (int k = 0; k < 15; k++) wm[g][k] = float2(w_max[j0 * 15 + k], w_max[j1 * 15 + k]);
        for (int k = 0; k < 5; k++)  wmn[g][k] = float2(w_menu[j0 * 5 + k], w_menu[j1 * 5 + k]);
    }
    float b2_val = b2[0];

    int h_base_idx = h * 218 * 5;
    int h_base_cnt = h * 218;
    size_t b_base_h = (size_t)n_idx * N_SLOTS * HEAD_F2;
    size_t b_base_menu = (size_t)b_orig * N_SLOTS * 5;
    bool both = (hp == 1 && hd == 1);

    int loop_end = min(s_end, nc);
    for (int s = s_start; s < loop_end; s++) {
        int cnt = (int)card_cnt[h_base_cnt + s];
        int c0 = (int)card_idx[h_base_idx + s * 5 + 0];
        int c1 = (int)card_idx[h_base_idx + s * 5 + 1];
        int c2 = (int)card_idx[h_base_idx + s * 5 + 2];
        int c3 = (int)card_idx[h_base_idx + s * 5 + 3];
        int c4 = (int)card_idx[h_base_idx + s * 5 + 4];

        float my_val = 0.0f;
        if (lane < 15) {
            float m = tg_hc[c0 * 15 + lane];
            m = max(m, tg_hc[c1 * 15 + lane]);
            m = max(m, tg_hc[c2 * 15 + lane]);
            m = max(m, tg_hc[c3 * 15 + lane]);
            m = max(m, tg_hc[c4 * 15 + lane]);
            my_val = m;
        } else if (lane < 20) {
            my_val = menu_all[b_base_menu + s * 5 + (lane - 15)];
        } else if (both && lane < 25) {
            my_val = menu_all[b_base_menu + (s + nc) * 5 + (lane - 20)];
        }

        if (both) {
            float acc_p = 0.0f, acc_d = 0.0f;
            #pragma unroll
            for (int g = 0; g < F2_PER_LANE; g++) {
                int fl = (int)lane + g * 32;
                float2 base = fma((float)cnt, wcnt[g], dec[g])
                            + tg_cp[c0 * HEAD_F2 + fl] + tg_cp[c1 * HEAD_F2 + fl] + tg_cp[c2 * HEAD_F2 + fl]
                            + tg_cp[c3 * HEAD_F2 + fl] + tg_cp[c4 * HEAD_F2 + fl];
                #pragma unroll
                for (int k = 0; k < 15; k++) base = fma(simd_shuffle(my_val, (ushort)k), wm[g][k], base);
                float2 p = base + wpl[g];
                float2 d = base + wds[g];
                #pragma unroll
                for (int k = 0; k < 5; k++) {
                    p = fma(simd_shuffle(my_val, (ushort)(15 + k)), wmn[g][k], p);
                    d = fma(simd_shuffle(my_val, (ushort)(20 + k)), wmn[g][k], d);
                }
                float2 hpv = slot_act_f2<ACT_MODE>(p);
                float2 hdv = slot_act_f2<ACT_MODE>(d);
                // SiLU (ACT_MODE 5 exact, 6 fast) is non-invertible from h; save the pre-activation x for the backward.
                h_out[b_base_h + s * HEAD_F2 + fl] = (ACT_MODE >= 5) ? p : hpv;
                h_out[b_base_h + (s + nc) * HEAD_F2 + fl] = (ACT_MODE >= 5) ? d : hdv;
                acc_p += fma(hpv.x, w2v[g].x, hpv.y * w2v[g].y);
                acc_d += fma(hdv.x, w2v[g].x, hdv.y * w2v[g].y);
            }
            float sp = simd_sum(acc_p);
            float sd = simd_sum(acc_d);
            if (lane == 0) {
                out[b_base_out + s] = sp + b2_val;
                out[b_base_out + s + nc] = sd + b2_val;
            }
        } else {
            float acc_p = 0.0f;
            #pragma unroll
            for (int g = 0; g < F2_PER_LANE; g++) {
                int fl = (int)lane + g * 32;
                float2 base = fma((float)cnt, wcnt[g], dec[g])
                            + tg_cp[c0 * HEAD_F2 + fl] + tg_cp[c1 * HEAD_F2 + fl] + tg_cp[c2 * HEAD_F2 + fl]
                            + tg_cp[c3 * HEAD_F2 + fl] + tg_cp[c4 * HEAD_F2 + fl];
                #pragma unroll
                for (int k = 0; k < 15; k++) base = fma(simd_shuffle(my_val, (ushort)k), wm[g][k], base);
                float2 a = base + (hp ? wpl[g] : wds[g]);
                #pragma unroll
                for (int k = 0; k < 5; k++) a = fma(simd_shuffle(my_val, (ushort)(15 + k)), wmn[g][k], a);
                float2 hv = slot_act_f2<ACT_MODE>(a);
                h_out[b_base_h + s * HEAD_F2 + fl] = (ACT_MODE >= 5) ? a : hv;
                acc_p += fma(hv.x, w2v[g].x, hv.y * w2v[g].y);
            }
            float sp = simd_sum(acc_p);
            if (lane == 0) out[b_base_out + s] = sp + b2_val;
        }
    }
    if (lane == 0) {
        for (int s = s_start; s < s_end; s++) {
            if (s >= n_valid) out[b_base_out + s] = 0.0f;
            int s2 = s + 218;
            if (s2 >= n_valid && s2 < N_SLOTS) out[b_base_out + s2] = 0.0f;
        }
    }
}

kernel void slot_fwd_paired_f2(
    device const float*  hc_h        [[buffer(0)]],
    device const float2* card_proj   [[buffer(1)]],
    device const float2* dec_proj    [[buffer(2)]],
    device const float*  menu_all    [[buffer(3)]],
    device const uchar*  card_idx    [[buffer(4)]],
    device const uchar*  card_cnt    [[buffer(5)]],
    device const int*    lay_all     [[buffer(6)]],
    device const int*    h_ncombos   [[buffer(7)]],
    device const int*    bi_hand     [[buffer(8)]],
    device const float*  w_max       [[buffer(9)]],
    device const float*  w_menu      [[buffer(10)]],
    device const float*  w_lay       [[buffer(11)]],
    device const float2* w2          [[buffer(12)]],
    device const float*  b2          [[buffer(13)]],
    device float2*       h_out       [[buffer(14)]],
    device float*        out         [[buffer(15)]],
    constant int&        chunks      [[buffer(16)]],
    uint2 tgp [[threadgroup_position_in_grid]],
    uint lane [[thread_index_in_simdgroup]])
{
    threadgroup float tg_hc[9 * 15];
    threadgroup float2 tg_cp[9 * HEAD_F2];
    slot_fwd_paired_f2_impl<0>(
        hc_h, card_proj, dec_proj, menu_all, card_idx, card_cnt, lay_all, h_ncombos,
        bi_hand, w_max, w_menu, w_lay, w2, b2, h_out, out, chunks, tg_hc, tg_cp, tgp, lane);
}

#define DEFINE_SLOT_FWD_KERNEL(NAME, MODE) \
kernel void NAME( \
    device const float*  hc_h        [[buffer(0)]], \
    device const float2* card_proj   [[buffer(1)]], \
    device const float2* dec_proj    [[buffer(2)]], \
    device const float*  menu_all    [[buffer(3)]], \
    device const uchar*  card_idx    [[buffer(4)]], \
    device const uchar*  card_cnt    [[buffer(5)]], \
    device const int*    lay_all     [[buffer(6)]], \
    device const int*    h_ncombos   [[buffer(7)]], \
    device const int*    bi_hand     [[buffer(8)]], \
    device const float*  w_max       [[buffer(9)]], \
    device const float*  w_menu      [[buffer(10)]], \
    device const float*  w_lay       [[buffer(11)]], \
    device const float2* w2          [[buffer(12)]], \
    device const float*  b2          [[buffer(13)]], \
    device float2*       h_out       [[buffer(14)]], \
    device float*        out         [[buffer(15)]], \
    constant int&        chunks      [[buffer(16)]], \
    uint2 tgp [[threadgroup_position_in_grid]], \
    uint lane [[thread_index_in_simdgroup]]) \
{ \
    threadgroup float tg_hc[9 * 15]; \
    threadgroup float2 tg_cp[9 * HEAD_F2]; \
    slot_fwd_paired_f2_impl<MODE>( \
        hc_h, card_proj, dec_proj, menu_all, card_idx, card_cnt, lay_all, h_ncombos, \
        bi_hand, w_max, w_menu, w_lay, w2, b2, h_out, out, chunks, tg_hc, tg_cp, tgp, lane); \
}

DEFINE_SLOT_FWD_KERNEL(slot_fwd_paired_f2_fast, 1)
DEFINE_SLOT_FWD_KERNEL(slot_fwd_paired_f2_softsign, 2)
DEFINE_SLOT_FWD_KERNEL(slot_fwd_paired_f2_leaky_relu, 3)
DEFINE_SLOT_FWD_KERNEL(slot_fwd_paired_f2_hardtanh, 4)
DEFINE_SLOT_FWD_KERNEL(slot_fwd_paired_f2_silu, 5)
DEFINE_SLOT_FWD_KERNEL(slot_fwd_paired_f2_silu_fast, 6)

// 10b. Symmetric orthogonal projection P = I - (1/N) 1 1^T over valid slots [0..n_valid) for both
//      --slot-center forward (on slot_out) and backward (on g_slot_out). Zero atomics, 100% deterministic.
kernel void slot_center_inplace(
    device float*       buf       [[buffer(0)]], // (n_h, 436)
    device const int*   lay_all   [[buffer(1)]], // (Total,)
    device const int*   h_ncombos [[buffer(2)]], // (9,)
    device const int*   bi_hand   [[buffer(3)]], // (n_h,)
    uint n_idx [[threadgroup_position_in_grid]],
    uint tid   [[thread_index_in_threadgroup]],
    uint lane  [[thread_index_in_simdgroup]],
    uint sid   [[simdgroup_index_in_threadgroup]])
{
    int b_orig = bi_hand[n_idx];
    int lay = lay_all[b_orig];
    int h = lay >> 2;
    int hp = (lay >> 1) & 1;
    int hd = lay & 1;
    int n_valid = h_ncombos[h] * (hp + hd);
    if (n_valid <= 0) return;
    device float* row = buf + (size_t)n_idx * N_SLOTS;
    float acc = 0.0f;
    for (int s = (int)tid; s < n_valid; s += 256) acc += row[s];
    threadgroup float tg[8];
    float ss = simd_sum(acc);
    if (lane == 0) tg[sid] = ss;
    threadgroup_barrier(mem_flags::mem_threadgroup);
    if (sid == 0) {
        float v = simd_sum((lane < 8) ? tg[lane] : 0.0f);
        if (lane == 0) tg[0] = v / (float)n_valid;
    }
    threadgroup_barrier(mem_flags::mem_threadgroup);
    float mean = tg[0];
    for (int s = (int)tid; s < n_valid; s += 256) row[s] -= mean;
}

// 10c. Phase-indexed move entry bias forward & deterministic backward (0=Blind, 1=Hand, 2=Shop, 3=Pack, -1=none)
kernel void add_phase_bias_inplace(
    device float*       z         [[buffer(0)]], // (n_rows,)
    device const float* phase_b   [[buffer(1)]], // (4,)
    device const char*  row_phase [[buffer(2)]], // (n_rows,)
    constant int&       n_rows    [[buffer(3)]],
    uint gid [[thread_position_in_grid]])
{
    int r = (int)gid;
    if (r >= n_rows) return;
    int ph = (int)row_phase[r];
    if (ph >= 0 && ph < 4) z[r] += phase_b[ph];
}

kernel void phase_bias_bwd(
    device const float* g_z       [[buffer(0)]], // (n_rows,)
    device const char*  row_phase [[buffer(1)]], // (n_rows,)
    device float*       g_phase_b [[buffer(2)]], // (4,)
    constant int&       n_rows    [[buffer(3)]],
    uint tid [[thread_index_in_threadgroup]])    // 0..3
{
    if (tid >= 4) return;
    int target = (int)tid;
    float acc = 0.0f;
    for (int r = 0; r < n_rows; r++) {
        if ((int)row_phase[r] == target) acc += g_z[r];
    }
    g_phase_b[target] = acc;
}

// 11. Paired Play+Discard float2 SIMDgroup SlotHead Backward (1 TG per hand -> zero tail imbalance!)
template <int BWD_MODE>
static inline void slot_bwd_act_f2(float2 saved, thread float2& h_val, thread float2& d_val) {
    if (BWD_MODE == 5) {
        fast_silu_bwd_f2(saved, h_val, d_val);
        return;
    }
    if (BWD_MODE == 4) {
        float2 sig = float2(1.0f) / (float2(1.0f) + exp(-saved));
        h_val = saved * sig;
        d_val = sig * (float2(1.0f) + saved * (float2(1.0f) - sig));
        return;
    }
    h_val = saved;
    if (BWD_MODE == 1) {
        float2 sp = float2(1.0f) - fabs(saved);
        d_val = sp * sp;
    } else if (BWD_MODE == 2) {
        d_val = select(select(float2(0.1f), float2(1.0f), saved > float2(0.0f)), saved, isnan(saved));
    } else if (BWD_MODE == 3) {
        d_val = select(select(float2(0.0f), float2(1.0f), fabs(saved) < float2(1.0f)), saved, isnan(saved));
    } else {
        d_val = float2(1.0f) - saved * saved;
    }
}

template <int BWD_MODE>
static inline void slot_bwd_paired_f2_impl(
    device const float*  grad_out,
    device const float2* h_in,
    device const float*  hc_h,
    device const float*  menu_all,
    device const uchar*  card_idx,
    device const uchar*  card_cnt,
    device const int*    lay_all,
    device const int*    h_ncombos,
    device const int*    bi_hand,
    device const float2* w2,
    device float2*       g_dec_out,
    device float2*       g_card_out,
    device float*        part_gw,
    device float*        part_gb2,
    int                  N_real,
    int                  n_buckets,
    threadgroup float*   tg_hc,
    threadgroup float2*  tg_gcard,
    uint tgp_x,
    uint lane)
{
    int bucket = (int)tgp_x;
    float2 w2v[F2_PER_LANE];
    float2 acc_wmax[F2_PER_LANE][15];
    float2 acc_wmenu[F2_PER_LANE][5];
    float2 acc_wlay[F2_PER_LANE][3];
    float2 acc_w2[F2_PER_LANE];
    float2 acc_b1[F2_PER_LANE];
    #pragma unroll
    for (int g = 0; g < F2_PER_LANE; g++) {
        w2v[g] = w2[(int)lane + g * 32];
        for (int k = 0; k < 15; k++) acc_wmax[g][k] = float2(0.0f);
        for (int k = 0; k < 5; k++)  acc_wmenu[g][k] = float2(0.0f);
        for (int k = 0; k < 3; k++)  acc_wlay[g][k] = float2(0.0f);
        acc_w2[g] = float2(0.0f);
        acc_b1[g] = float2(0.0f);
    }
    float acc_b2 = 0.0f;

    if (lane < 15) tg_hc[120 + lane] = 0.0f;

    for (int n_idx = bucket; n_idx < N_real; n_idx += n_buckets) {
        int b_orig = bi_hand[n_idx];
        int lay = lay_all[b_orig];
        int h = lay >> 2;
        int hp = (lay >> 1) & 1;
        int hd = lay & 1;
        int nc = h_ncombos[h];
        bool both = (hp == 1 && hd == 1);

        for (int idx = (int)lane; idx < 120; idx += 32) tg_hc[idx] = hc_h[(size_t)n_idx * 120 + idx];
        for (int c = 0; c < 9; c++) {
            #pragma unroll
            for (int g = 0; g < F2_PER_LANE; g++) tg_gcard[c * HEAD_F2 + g * 32 + (int)lane] = float2(0.0f);
        }
        simdgroup_barrier(mem_flags::mem_threadgroup);

        float2 g_dec[F2_PER_LANE];
        #pragma unroll
        for (int g = 0; g < F2_PER_LANE; g++) g_dec[g] = float2(0.0f);
        int h_base_idx = h * 218 * 5;
        int h_base_cnt = h * 218;
        size_t b_base_h = (size_t)n_idx * N_SLOTS * HEAD_F2;
        size_t b_base_go = (size_t)n_idx * N_SLOTS;
        size_t b_base_menu = (size_t)b_orig * N_SLOTS * 5;

        if (hp + hd > 0) {
            for (int s = 0; s < nc; s++) {
                int cnt = (int)card_cnt[h_base_cnt + s];
                int c0 = (int)card_idx[h_base_idx + s * 5 + 0];
                int c1 = (int)card_idx[h_base_idx + s * 5 + 1];
                int c2 = (int)card_idx[h_base_idx + s * 5 + 2];
                int c3 = (int)card_idx[h_base_idx + s * 5 + 3];
                int c4 = (int)card_idx[h_base_idx + s * 5 + 4];

                float my_val = 0.0f;
                if (lane < 15) {
                    float m = tg_hc[c0 * 15 + lane];
                    m = max(m, tg_hc[c1 * 15 + lane]);
                    m = max(m, tg_hc[c2 * 15 + lane]);
                    m = max(m, tg_hc[c3 * 15 + lane]);
                    m = max(m, tg_hc[c4 * 15 + lane]);
                    my_val = m;
                } else if (lane < 20) {
                    my_val = menu_all[b_base_menu + s * 5 + (lane - 15)];
                } else if (both && lane < 25) {
                    my_val = menu_all[b_base_menu + (s + nc) * 5 + (lane - 20)];
                }

                float go_p = grad_out[b_base_go + s];
                float go_d = both ? grad_out[b_base_go + s + nc] : 0.0f;
                if (lane == 0) acc_b2 += both ? (go_p + go_d) : go_p;

                #pragma unroll
                for (int g = 0; g < F2_PER_LANE; g++) {
                    int fl = (int)lane + g * 32;
                    float2 hpv, dact_p;
                    slot_bwd_act_f2<BWD_MODE>(h_in[b_base_h + s * HEAD_F2 + fl], hpv, dact_p);
                    acc_w2[g] = fma(go_p, hpv, acc_w2[g]);
                    float2 dhp = (go_p * w2v[g]) * dact_p;

                    float2 dh_sum = dhp;
                    if (both) {
                        float2 hdv, dact_d;
                        slot_bwd_act_f2<BWD_MODE>(h_in[b_base_h + (s + nc) * HEAD_F2 + fl], hdv, dact_d);
                        acc_w2[g] = fma(go_d, hdv, acc_w2[g]);
                        float2 dhd = (go_d * w2v[g]) * dact_d;
                        dh_sum += dhd;
                        acc_wlay[g][1] += dhp;
                        acc_wlay[g][2] += dhd;
                        #pragma unroll
                        for (int k = 0; k < 5; k++) {
                            float mp = simd_shuffle(my_val, (ushort)(15 + k));
                            float md = simd_shuffle(my_val, (ushort)(20 + k));
                            acc_wmenu[g][k] = fma(dhp, mp, fma(dhd, md, acc_wmenu[g][k]));
                        }
                    } else {
                        if (hp) acc_wlay[g][1] += dhp; else acc_wlay[g][2] += dhp;
                        #pragma unroll
                        for (int k = 0; k < 5; k++)
                            acc_wmenu[g][k] = fma(dhp, simd_shuffle(my_val, (ushort)(15 + k)), acc_wmenu[g][k]);
                    }

                    acc_wlay[g][0] = fma(dh_sum, (float)cnt, acc_wlay[g][0]);
                    g_dec[g] += dh_sum;
                    acc_b1[g] += dh_sum;
                    tg_gcard[c0 * HEAD_F2 + fl] += dh_sum;
                    tg_gcard[c1 * HEAD_F2 + fl] += dh_sum;
                    tg_gcard[c2 * HEAD_F2 + fl] += dh_sum;
                    tg_gcard[c3 * HEAD_F2 + fl] += dh_sum;
                    tg_gcard[c4 * HEAD_F2 + fl] += dh_sum;

                    #pragma unroll
                    for (int k = 0; k < 15; k++)
                        acc_wmax[g][k] = fma(dh_sum, simd_shuffle(my_val, (ushort)k), acc_wmax[g][k]);
                }
            }
        }
        #pragma unroll
        for (int g = 0; g < F2_PER_LANE; g++) {
            int fl = (int)lane + g * 32;
            g_dec_out[(size_t)n_idx * HEAD_F2 + fl] = g_dec[g];
            for (int c = 0; c < 8; c++) g_card_out[(size_t)n_idx * (8 * HEAD_F2) + c * HEAD_F2 + fl] = tg_gcard[c * HEAD_F2 + fl];
        }
    }

    // Store part_gw as (n_buckets, 25, H_HEAD) for 100% coalesced writes AND coalesced reduction!
    size_t bk_base = (size_t)bucket * 25 * H_HEAD;
    #pragma unroll
    for (int g = 0; g < F2_PER_LANE; g++) {
        int fl = (int)lane + g * 32;
        int j0 = fl * 2;
        int j1 = j0 + 1;
        for (int k = 0; k < 15; k++) { part_gw[bk_base + k * H_HEAD + j0] = acc_wmax[g][k].x; part_gw[bk_base + k * H_HEAD + j1] = acc_wmax[g][k].y; }
        for (int k = 0; k < 5; k++)  { part_gw[bk_base + (15 + k) * H_HEAD + j0] = acc_wmenu[g][k].x; part_gw[bk_base + (15 + k) * H_HEAD + j1] = acc_wmenu[g][k].y; }
        for (int k = 0; k < 3; k++)  { part_gw[bk_base + (20 + k) * H_HEAD + j0] = acc_wlay[g][k].x; part_gw[bk_base + (20 + k) * H_HEAD + j1] = acc_wlay[g][k].y; }
        part_gw[bk_base + 23 * H_HEAD + j0] = acc_w2[g].x; part_gw[bk_base + 23 * H_HEAD + j1] = acc_w2[g].y;
        part_gw[bk_base + 24 * H_HEAD + j0] = acc_b1[g].x; part_gw[bk_base + 24 * H_HEAD + j1] = acc_b1[g].y;
    }
    if (lane == 0) part_gb2[bucket] = acc_b2;
}

#define DEFINE_SLOT_BWD_KERNEL(NAME, MODE) \
kernel void NAME( \
    device const float*  grad_out    [[buffer(0)]], \
    device const float2* h_in        [[buffer(1)]], \
    device const float*  hc_h        [[buffer(2)]], \
    device const float*  menu_all    [[buffer(3)]], \
    device const uchar*  card_idx    [[buffer(4)]], \
    device const uchar*  card_cnt    [[buffer(5)]], \
    device const int*    lay_all     [[buffer(6)]], \
    device const int*    h_ncombos   [[buffer(7)]], \
    device const int*    bi_hand     [[buffer(8)]], \
    device const float2* w2          [[buffer(9)]], \
    device float2*       g_dec_out   [[buffer(10)]], \
    device float2*       g_card_out  [[buffer(11)]], \
    device float*        part_gw     [[buffer(12)]], \
    device float*        part_gb2    [[buffer(13)]], \
    constant int&        N_real      [[buffer(14)]], \
    constant int&        n_buckets   [[buffer(15)]], \
    uint tgp_x [[threadgroup_position_in_grid]], \
    uint lane  [[thread_index_in_simdgroup]]) \
{ \
    threadgroup float tg_hc[9 * 15]; \
    threadgroup float2 tg_gcard[9 * HEAD_F2]; \
    slot_bwd_paired_f2_impl<MODE>( \
        grad_out, h_in, hc_h, menu_all, card_idx, card_cnt, lay_all, h_ncombos, bi_hand, \
        w2, g_dec_out, g_card_out, part_gw, part_gb2, N_real, n_buckets, tg_hc, tg_gcard, tgp_x, lane); \
}

DEFINE_SLOT_BWD_KERNEL(slot_bwd_paired_f2, 0)
DEFINE_SLOT_BWD_KERNEL(slot_bwd_paired_f2_softsign, 1)
DEFINE_SLOT_BWD_KERNEL(slot_bwd_paired_f2_leaky_relu, 2)
DEFINE_SLOT_BWD_KERNEL(slot_bwd_paired_f2_hardtanh, 3)
DEFINE_SLOT_BWD_KERNEL(slot_bwd_paired_f2_silu, 4)
DEFINE_SLOT_BWD_KERNEL(slot_bwd_paired_f2_silu_fast, 5)

// 12a. Stage-1 parallel split-bucket reduction of slot part_gw (n_buckets, 25, H_HEAD) -> part_red (8, 25, H_HEAD)
kernel void slot_red_p1(
    device const float* part_gw   [[buffer(0)]], // (n_buckets, 25, H_HEAD)
    device float*       part_red  [[buffer(1)]], // (8, 25, H_HEAD)
    constant int&       n_buckets [[buffer(2)]],
    uint2 tgp [[threadgroup_position_in_grid]],  // x = k (0..24), y = sp (0..7)
    uint  tid [[thread_index_in_threadgroup]])   // 0..H_HEAD-1 = h
{
    int k = (int)tgp.x;
    int sp = (int)tgp.y;
    int h = (int)tid;
    float acc = 0.0f;
    for (int bk = sp; bk < n_buckets; bk += 8) {
        acc += part_gw[((size_t)bk * 25 + k) * H_HEAD + h];
    }
    part_red[((size_t)sp * 25 + k) * H_HEAD + h] = acc;
}

// 12b. Stage-2 reduction of part_red (8, 25, H_HEAD) + assemble all 7 slices of g_slot_w1 (H_HEAD, SLOT_IN)!
kernel void reduce_and_assemble_slot_grads(
    device const float* part_red  [[buffer(0)]], // (8, 25, H_HEAD)
    device const float* part_gb2  [[buffer(1)]], // (n_buckets,)
    device const float* gw_sum    [[buffer(2)]], // (H_HEAD, 15)
    device const float* gw_sel    [[buffer(3)]], // (H_HEAD, 17)
    device const float* gw_kept_p [[buffer(4)]], // (H_HEAD, 17)
    device const float* gw_lat    [[buffer(5)]], // (H_HEAD, H_TRUNK)
    device float*       g_w1      [[buffer(6)]], // (H_HEAD, SLOT_IN)
    device float*       g_b1      [[buffer(7)]], // (H_HEAD,)
    device float*       g_w2      [[buffer(8)]], // (H_HEAD,)
    device float*       g_b2      [[buffer(9)]], // (1,)
    constant int&       n_buckets [[buffer(10)]],
    uint k_tg [[threadgroup_position_in_grid]],  // 0..25 (0..24 = part_red k, 25 = assemble gw_sum/sel/kept/lat + gb2)
    uint tid  [[thread_index_in_threadgroup]])   // 0..255
{
    if (k_tg < 25) {
        if (tid < (uint)H_HEAD) {
            int h = (int)tid;
            float v = 0.0f;
            #pragma unroll
            for (int sp = 0; sp < 8; sp++) v += part_red[((size_t)sp * 25 + k_tg) * H_HEAD + h];
            device float* row = g_w1 + (size_t)h * SLOT_IN;
            if (k_tg < 15) row[15 + k_tg] = v;
            else if (k_tg < 20) row[67 + (k_tg - 15)] = v;
            else if (k_tg < 23) row[64 + (k_tg - 20)] = v;
            else if (k_tg == 23) g_w2[h] = v;
            else g_b1[h] = v;
        }
    } else {
        // Reduce gb2 + copy gw_sum/sel/kept/lat into g_w1 (H_HEAD rows)
        threadgroup float tg_b2[256];
        float ab2 = 0.0f;
        for (int bk = (int)tid; bk < n_buckets; bk += 256) ab2 += part_gb2[bk];
        tg_b2[tid] = ab2;
        threadgroup_barrier(mem_flags::mem_threadgroup);
        if (tid == 0) {
            float s = 0.0f;
            for (int i = 0; i < 256; i++) s += tg_b2[i];
            g_b2[0] = s;
        }
        for (int idx = (int)tid; idx < H_HEAD * 15; idx += 256) {
            int h = idx / 15, c = idx % 15;
            g_w1[(size_t)h * SLOT_IN + c] = gw_sum[idx];
        }
        for (int idx = (int)tid; idx < H_HEAD * 17; idx += 256) {
            int h = idx / 17, c = idx % 17;
            float gs = gw_sel[idx];
            g_w1[(size_t)h * SLOT_IN + 30 + c] = gs;
            g_w1[(size_t)h * SLOT_IN + 47 + c] = gw_kept_p[idx] - gs;
        }
        for (int idx = (int)tid; idx < H_HEAD * H_TRUNK; idx += 256) {
            int h = idx / H_TRUNK, c = idx % H_TRUNK;
            g_w1[(size_t)h * SLOT_IN + 72 + c] = gw_lat[idx];
        }
    }
}

// 13a. Gather H_TRUNK-wide rows for non-shop ActionNet compaction: dst[k, d] = src[idx[k], d]
kernel void gather_rows_128(
    device const float* src [[buffer(0)]], // (B, H_TRUNK)
    device const int*   idx [[buffer(1)]], // (N_sub,)
    device float*       dst [[buffer(2)]], // (N_sub, H_TRUNK)
    constant int&       N_sub [[buffer(3)]],
    uint2 gid [[thread_position_in_grid]])
{
    int d = (int)gid.x, k = (int)gid.y;
    if (d < H_TRUNK && k < N_sub) dst[(size_t)k * H_TRUNK + d] = src[(size_t)idx[k] * H_TRUNK + d];
}

// 13b. Scatter-or-zero H_TRUNK-wide rows from compacted non-shop g_latent_pi: dst[b, d] = (ns>=0) ? src[ns, d] : 0
kernel void scatter_or_zero_rows_128(
    device const float* src    [[buffer(0)]], // (N_sub, H_TRUNK)
    device const int*   ns_row [[buffer(1)]], // (B,) -1 or 0..N_sub-1
    device float*       dst    [[buffer(2)]], // (B, H_TRUNK)
    constant int&       B      [[buffer(3)]],
    uint2 gid [[thread_position_in_grid]])
{
    int d = (int)gid.x, b = (int)gid.y;
    if (d < H_TRUNK && b < B) {
        int r = ns_row[b];
        dst[(size_t)b * H_TRUNK + d] = (r >= 0) ? src[(size_t)r * H_TRUNK + d] : 0.0f;
    }
}

// 13. Scatter-add g_sub (N_sub, 128) into g_latent_pi[dst_idx[n], 0..127] (unique indices -> zero atomics!)
kernel void scatter_add_unique_rows(
    device const float* src     [[buffer(0)]], // (N_sub, D)
    device const int*   dst_idx [[buffer(1)]], // (N_sub,) strictly distinct
    device float*       dst     [[buffer(2)]], // (B, D)
    constant int&       N_sub   [[buffer(3)]],
    constant int&       D       [[buffer(4)]],
    uint2 gid [[thread_position_in_grid]])
{
    int d = (int)gid.x, n = (int)gid.y;
    if (d < D && n < N_sub) {
        int row = dst_idx[n];
        dst[(size_t)row * D + d] += src[(size_t)n * D + d];
    }
}

// 14. Shop row gather + embedding concat: out[r] = [sh_rows_nokey[src[r]] (107), emb[sh_key[src[r]]] (8)]
kernel void shop_row_gather_emb(
    device const float* rows_nokey [[buffer(0)]], // (P_tot, 107)
    device const int*   keys_all   [[buffer(1)]], // (P_tot,)
    device const int*   row_src    [[buffer(2)]], // (n_s,)
    device const float* emb_w      [[buffer(3)]], // (V, 8)
    device float*       out_x      [[buffer(4)]], // (n_s, 115)
    constant int&       n_s        [[buffer(5)]],
    uint2 gid [[thread_position_in_grid]])
{
    int c = (int)gid.x;
    int r = (int)gid.y;
    if (c >= 115 || r >= n_s) return;
    int s = row_src[r];
    if (c < 107) {
        out_x[(size_t)r * 115 + c] = rows_nokey[(size_t)s * 107 + c];
    } else {
        int k = keys_all[s];
        out_x[(size_t)r * 115 + c] = emb_w[(size_t)k * 8 + (c - 107)];
    }
}

// 15. Shop Head context prep (runs ONLY on n_sh_dec ~ 37 shop decisions, NOT all 2048!)
//     Computes pooled_a (8), shop_offer(16->16) + tanh + sum/max -> off_tot(16), off_top(16),
//     and assembles ctx_in (n_sh_dec, 551) = [latent_pi, global(235), joker(120), consumable(28), pooled_a(8), off_tot(16), off_top(16)].
kernel void shop_ctx_prep_fwd(
    device const float* latent_pi   [[buffer(0)]], // (B, 128)
    device const float* vf_flat_all [[buffer(1)]], // (Total, 919)
    device const int*   jk_all      [[buffer(2)]], // (Total, 8)
    device const float* held_j_all  [[buffer(3)]], // (Total, 8)
    device const int*   it_key_all  [[buffer(4)]], // (Total, 10)
    device const int*   n_it_all    [[buffer(5)]], // (Total,)
    device const int*   sh_dec_b    [[buffer(6)]], // (n_sh_dec,)
    device const int*   sh_dec_bi   [[buffer(7)]], // (n_sh_dec,)
    device const float* key_emb     [[buffer(8)]], // (V, 8)
    device const float* offer_w     [[buffer(9)]], // (16, 16)
    device const float* offer_b     [[buffer(10)]],// (16,)
    device float*       e_it_out    [[buffer(11)]],// (n_sh_dec, 10, 16)
    device float*       off_top_out [[buffer(12)]],// (n_sh_dec, 16)
    device float*       ctx_in_out  [[buffer(13)]],// (n_sh_dec, 551)
    constant int&       D_vf_flat   [[buffer(14)]],// 919
    device float*       x_it_out    [[buffer(15)]],// (n_sh_dec, 10, 16) pre-packed offer input for fast GEMM bwd
    uint d_idx [[threadgroup_position_in_grid]],   // 0..n_sh_dec-1
    uint tid   [[thread_index_in_threadgroup]])    // 0..127
{
    int b_loc = sh_dec_b[d_idx];
    int b_orig = sh_dec_bi[d_idx];
    const device float* vf = vf_flat_all + (size_t)b_orig * D_vf_flat;
    device float* ctx = ctx_in_out + (size_t)d_idx * SHOP_CTX_IN;

    // 0..H_TRUNK-1: latent_pi
    ctx[tid] = latent_pi[(size_t)b_loc * H_TRUNK + tid];
    // H_TRUNK..H_TRUNK+234: global (235 floats at vf[33..267])
    for (int k = (int)tid; k < 235; k += H_TRUNK) ctx[H_TRUNK + k] = vf[33 + k];
    // H_TRUNK+235..H_TRUNK+354: joker (120 floats at vf[449..568])
    if (tid < 120) ctx[H_TRUNK + 235 + tid] = vf[449 + tid];
    // H_TRUNK+355..H_TRUNK+382: consumable (28 floats at vf[0..27])
    if (tid < 28) ctx[H_TRUNK + 355 + tid] = vf[0 + tid];
    // H_TRUNK+383..H_TRUNK+390: pooled_a (8 floats)
    if (tid < 8) {
        float acc = 0.0f;
        for (int j = 0; j < 8; j++) {
            float hj = held_j_all[(size_t)b_orig * 8 + j];
            if (hj != 0.0f) {
                int k = jk_all[(size_t)b_orig * 8 + j];
                acc = fma(key_emb[(size_t)k * 8 + tid], hj, acc);
            }
        }
        ctx[H_TRUNK + 383 + tid] = acc;
    }

    // Shop offer: 10 items x 16 hidden dims = 160 outputs (compute in tid 0..15 for each item i=0..9)
    int n_it = n_it_all[b_orig];
    if (tid < 16) {
        int o = (int)tid;
        const device float* ow = offer_w + o * 16;
        float ob = offer_b[o];
        float sum_e = 0.0f;
        float max_e = -2.0f;
        for (int i = 0; i < 10; i++) {
            int ik = it_key_all[(size_t)b_orig * 10 + i];
            const device float* emb_r = key_emb + (size_t)ik * 8;
            const device float* it_r = vf + 644 + i * 9 + 1; // shop_item at offset 644, cols 1..8
            // Pre-pack x_it (zero when i >= n_it so unused slots never cause 0*NaN in backward GEMM)
            x_it_out[((size_t)d_idx * 10 + i) * 16 + o] = (i < n_it) ? ((o < 8) ? emb_r[o] : it_r[o - 8]) : 0.0f;
            float acc = ob;
            for (int k = 0; k < 8; k++) acc = fma(ow[k], emb_r[k], acc);
            for (int k = 0; k < 8; k++) acc = fma(ow[8 + k], it_r[k], acc);
            float ev = tanh(acc);
            e_it_out[((size_t)d_idx * 10 + i) * 16 + o] = ev;
            if (i < n_it) {
                sum_e += ev;
                if (ev > max_e) max_e = ev;
            }
        }
        float top_v = (n_it > 0) ? max_e : 0.0f;
        off_top_out[(size_t)d_idx * 16 + o] = top_v;
        ctx[H_TRUNK + 391 + o] = sum_e;
        ctx[H_TRUNK + 407 + o] = top_v;
    }
}

// 16. Shop row add ctx + bias + tanh: sh_a1[r, h] = tanh(sh_h1[r, h] + row_b[h] + ctx_out[b_loc[r], h])
kernel void shop_row_add_ctx_tanh_fwd(
    device float*       sh_a1   [[buffer(0)]], // (n_s, H_HEAD) in=sh_h1, out=sh_a1
    device const float* row_b   [[buffer(1)]], // (H_HEAD,)
    device const float* ctx_out [[buffer(2)]], // (n_sh_dec, H_HEAD)
    device const int*   sh_b    [[buffer(3)]], // (n_s,) local 0..n_sh_dec-1
    constant int&       n_s     [[buffer(4)]],
    uint2 gid [[thread_position_in_grid]])
{
    int h = (int)gid.x, r = (int)gid.y;
    if (h >= H_HEAD || r >= n_s) return;
    int d = sh_b[r];
    float v = sh_a1[(size_t)r * H_HEAD + h] + row_b[h] + ctx_out[(size_t)d * H_HEAD + h];
    sh_a1[(size_t)r * H_HEAD + h] = tanh(v);
}

// 17. Shop mid bias + tanh + fused dot with shop_out_w + shop_out_b -> z_shop (n_s,)
kernel void shop_mid_out_fwd(
    device float*       sh_a2   [[buffer(0)]], // (n_s, H_HEAD) in=sh_h2, out=sh_a2
    device const float* mid_b   [[buffer(1)]], // (H_HEAD,)
    device const float* out_w   [[buffer(2)]], // (H_HEAD,)
    device const float* out_b   [[buffer(3)]], // (1,)
    device float*       z_shop  [[buffer(4)]], // (n_s,)
    uint r    [[threadgroup_position_in_grid]],
    uint lane [[thread_index_in_simdgroup]])   // 32 lanes
{
    size_t base = (size_t)r * H_HEAD;
#if HEAD_W == 64
    int h0 = (int)lane, h1 = h0 + 32;
    float a0 = tanh(sh_a2[base + h0] + mid_b[h0]);
    float a1 = tanh(sh_a2[base + h1] + mid_b[h1]);
    sh_a2[base + h0] = a0;
    sh_a2[base + h1] = a1;
    float s = simd_sum(fma(a0, out_w[h0], a1 * out_w[h1]));
#else
    float acc = 0.0f;
    for (int h = (int)lane; h < H_HEAD; h += 32) {
        float a = tanh(sh_a2[base + h] + mid_b[h]);
        sh_a2[base + h] = a;
        acc = fma(a, out_w[h], acc);
    }
    float s = simd_sum(acc);
#endif
    if (lane == 0) z_shop[r] = s + out_b[0];
}

// 18. Shop out + mid tanh backward: g_sh_h2 = g_z * out_w * (1 - a2^2)
kernel void shop_out_mid_bwd(
    device const float* g_z     [[buffer(0)]], // (n_s,)
    device const float* sh_a2   [[buffer(1)]], // (n_s, H_HEAD)
    device const float* out_w   [[buffer(2)]], // (H_HEAD,)
    device float*       g_sh_h2 [[buffer(3)]], // (n_s, H_HEAD)
    constant int&       n_s     [[buffer(4)]],
    uint2 gid [[thread_position_in_grid]])
{
    int h = (int)gid.x, r = (int)gid.y;
    if (h >= H_HEAD || r >= n_s) return;
    float a = sh_a2[(size_t)r * H_HEAD + h];
    g_sh_h2[(size_t)r * H_HEAD + h] = g_z[r] * out_w[h] * (1.0f - a * a);
}

// 19. Coalesced 2-stage reduction of g_shop_out_w (H_HEAD), g_shop_out_b (1), g_shop_mid_b (H_HEAD)
kernel void shop_out_mid_grad_p1(
    device const float* g_z     [[buffer(0)]], // (n_s,)
    device const float* sh_a2   [[buffer(1)]], // (n_s, H_HEAD)
    device const float* g_sh_h2 [[buffer(2)]], // (n_s, H_HEAD)
    device float*       part    [[buffer(3)]], // [0..32*H_HEAD-1]=w, [32*H_HEAD..64*H_HEAD-1]=m, [64*H_HEAD..64*H_HEAD+31]=b
    constant int&       n_s     [[buffer(4)]],
    uint2 tgp  [[threadgroup_position_in_grid]], // x=0..(H_HEAD/32-1), y=sp (0..31)
    uint  lane [[thread_index_in_simdgroup]])
{
    int h = (int)tgp.x * 32 + (int)lane;
    int sp = (int)tgp.y;
    float aw = 0.0f, am = 0.0f, ab = 0.0f;
    for (int r = sp; r < n_s; r += 32) {
        float gz = g_z[r];
        aw = fma(gz, sh_a2[(size_t)r * H_HEAD + h], aw);
        am += g_sh_h2[(size_t)r * H_HEAD + h];
        if (h == 0) ab += gz;
    }
    part[(size_t)sp * H_HEAD + h] = aw;
    part[(size_t)(32 + sp) * H_HEAD + h] = am;
    if (h == 0) part[(size_t)64 * H_HEAD + sp] = ab;
}

kernel void shop_out_mid_grad_p2(
    device const float* part    [[buffer(0)]],
    device float*       g_out_w [[buffer(1)]],
    device float*       g_out_b [[buffer(2)]],
    device float*       g_mid_b [[buffer(3)]],
    uint gid [[thread_position_in_grid]])
{
    int h = (int)gid;
    if (h >= H_HEAD) return;
    float sw = 0.0f, sm = 0.0f, sb = 0.0f;
    for (int sp = 0; sp < 32; sp++) {
        sw += part[(size_t)sp * H_HEAD + h];
        sm += part[(size_t)(32 + sp) * H_HEAD + h];
        if (h == 0) sb += part[(size_t)64 * H_HEAD + sp];
    }
    g_out_w[h] = sw;
    g_mid_b[h] = sm;
    if (h == 0) g_out_b[0] = sb;
}

// 20. Shop row tanh backward: g_sh_h1 = g_sh_a1 * (1 - sh_a1^2)
kernel void tanh_bwd_elem(
    device const float* g_a [[buffer(0)]],
    device const float* a   [[buffer(1)]],
    device float*       g_z [[buffer(2)]],
    constant int&       N   [[buffer(3)]],
    uint gid [[thread_position_in_grid]])
{
    int i = (int)gid;
    if (i < N) {
        float av = a[i];
        g_z[i] = g_a[i] * (1.0f - av * av);
    }
}

// 21. Deterministic CSR segment sum (used for g_shop_ctx_out from g_sh_h1)
kernel void csr_seg_sum_fwd(
    device const float* h    [[buffer(0)]], // (P, D)
    device const int*   offs [[buffer(1)]], // (N_seg + 1,)
    device float*       out  [[buffer(2)]], // (N_seg, D)
    constant int&       D    [[buffer(3)]],
    uint2 gid [[thread_position_in_grid]])
{
    int j = (int)gid.x, b = (int)gid.y;
    if (j >= D) return;
    int s = offs[b], e = offs[b + 1];
    float acc = 0.0f;
    for (int r = s; r < e; r++) acc += h[(size_t)r * D + j];
    out[(size_t)b * D + j] = acc;
}

// 22. Compute g_emb_rows (n_s, 8) = g_h (n_s, H_HEAD) @ row_w[:, 107:115] (H_HEAD, 8)
kernel void row_w_emb_bwd_fast(
    device const float* g_h   [[buffer(0)]], // (n_s, H_HEAD)
    device const float* row_w [[buffer(1)]], // (H_HEAD, 115)
    device float*       g_emb [[buffer(2)]], // (n_s, 8)
    constant int&       n_s   [[buffer(3)]],
    uint tgp [[threadgroup_position_in_grid]],   // 0..ceil(n_s/32)-1
    uint tid [[thread_index_in_threadgroup]])    // 0..255 -> r_loc=tid/8 (0..31), e=tid%8
{
    threadgroup float tg_w[H_HEAD][8];
    // Load H_HEAD*8 floats once per 32 rows.
    for (int i = (int)tid; i < H_HEAD * 8; i += 256) {
        int h = i >> 3, e = i & 7;
        tg_w[h][e] = row_w[(size_t)h * 115 + 107 + e];
    }
    threadgroup_barrier(mem_flags::mem_threadgroup);
    int r = (int)tgp * 32 + (int)(tid >> 3);
    int e = (int)(tid & 7);
    if (r >= n_s) return;
    const device float* gh = g_h + (size_t)r * H_HEAD;
    float acc = 0.0f;
    #pragma unroll
    for (int h = 0; h < H_HEAD; h++) acc = fma(gh[h], tg_w[h][e], acc);
    g_emb[(size_t)r * 8 + e] = acc;
}

// 22b. Move row gather + dual embedding concat: out[r] = [feat67[src[r]], emb[fk[src[r]]], emb[tk[src[r]]]]
kernel void move_row_gather_emb(
    device const float* feat67  [[buffer(0)]], // (M_tot, 67)
    device const int*   fk_all  [[buffer(1)]], // (M_tot,)
    device const int*   tk_all  [[buffer(2)]], // (M_tot,)
    device const int*   row_src [[buffer(3)]], // (n_m,)
    device const float* emb_w   [[buffer(4)]], // (V, 8)
    device float*       out_x   [[buffer(5)]], // (n_m, 83)
    constant int&       n_m     [[buffer(6)]],
    uint2 gid [[thread_position_in_grid]])
{
    int c = (int)gid.x;
    int r = (int)gid.y;
    if (c >= 83 || r >= n_m) return;
    int s = row_src[r];
    if (c < 67) {
        out_x[(size_t)r * 83 + c] = feat67[(size_t)s * 67 + c];
    } else if (c < 75) {
        int k = fk_all[s];
        out_x[(size_t)r * 83 + c] = emb_w[(size_t)k * 8 + (c - 67)];
    } else {
        int k = tk_all[s];
        out_x[(size_t)r * 83 + c] = emb_w[(size_t)k * 8 + (c - 75)];
    }
}

// 22b2. Copier facts (--copier-facts): x (n, 25) = [feat (17), sum of emb_w over the row's keys (8)]. Key 0 = none.
kernel void copier_gather(
    device const float* feat_all [[buffer(0)]], // (R_tot, 17)
    device const int*   keys_all [[buffer(1)]], // (R_tot, 16)
    device const int*   row_src  [[buffer(2)]], // (n,)
    device const float* emb_w    [[buffer(3)]], // (V, 8)
    device float*       out_x    [[buffer(4)]], // (n, 25)
    uint2 gid [[thread_position_in_grid]])
{
    int c = (int)gid.x;
    size_t r = (size_t)gid.y;
    size_t s = (size_t)row_src[r];
    float v = 0.0f;
    if (c < 17) {
        v = feat_all[s * 17 + c];
    } else {
        for (int j = 0; j < 16; j++) {
            int k = keys_all[s * 16 + j];
            if (k > 0) v += emb_w[(size_t)k * 8 + (c - 17)];
        }
    }
    out_x[r * 25 + c] = v;
}

// 22c. Compute g_mv_emb (2*n_m, 8): [2*r] = g_h[r] @ move_row_w[:, 67:75], [2*r+1] = g_h[r] @ move_row_w[:, 75:83]
kernel void move_row_w_emb_bwd(
    device const float* g_h   [[buffer(0)]], // (n_m, H_HEAD)
    device const float* row_w [[buffer(1)]], // (H_HEAD, 83)
    device float*       g_emb [[buffer(2)]], // (2*n_m, 8)
    constant int&       n_m   [[buffer(3)]],
    uint2 gid [[thread_position_in_grid]])   // (c=0..15, r=0..n_m-1)
{
    int c = (int)gid.x, r = (int)gid.y;
    if (c >= 16 || r >= n_m) return;
    const device float* gh = g_h + (size_t)r * H_HEAD;
    int col = 67 + c;
    float acc = 0.0f;
    for (int h = 0; h < H_HEAD; h++) acc = fma(gh[h], row_w[(size_t)h * 83 + col], acc);
    int out_row = (c < 8) ? (2 * r) : (2 * r + 1);
    int e = c & 7;
    g_emb[(size_t)out_row * 8 + e] = acc;
}

// 22d. Hand-move row gather: out[r, c] = feat99[row_src[r], c]
kernel void hmove_row_gather(
    device const float* feat99  [[buffer(0)]], // (HM_tot, 99)
    device const int*   row_src [[buffer(1)]], // (n_hm,)
    device float*       out_x   [[buffer(2)]], // (n_hm, 99)
    constant int&       n_hm    [[buffer(3)]],
    uint2 gid [[thread_position_in_grid]])
{
    int c = (int)gid.x;
    int r = (int)gid.y;
    if (c >= 99 || r >= n_hm) return;
    int s = row_src[r];
    out_x[(size_t)r * 99 + c] = feat99[(size_t)s * 99 + c];
}

// 22e. Sparse 1D float scatter/gather to merge move_head + hand_move_head logits into one stream
kernel void scatter_f32_idx(
    device const float* src [[buffer(0)]],
    device const int*   idx [[buffer(1)]],
    device float*       dst [[buffer(2)]],
    constant int&       n   [[buffer(3)]],
    uint tid [[thread_position_in_grid]])
{
    if ((int)tid < n) dst[idx[tid]] = src[tid];
}

kernel void gather_f32_idx(
    device const float* src [[buffer(0)]],
    device const int*   idx [[buffer(1)]],
    device float*       dst [[buffer(2)]],
    constant int&       n   [[buffer(3)]],
    uint tid [[thread_position_in_grid]])
{
    if ((int)tid < n) dst[tid] = src[idx[tid]];
}

// 23. Shop context backward:
//     - adds g_ctx_in[:, 0:H_TRUNK] to g_latent_pi[sh_dec_b]
//     - computes g_e_it_z (n_sh_dec, 10, 16) with exact amax tie-splitting
//     - computes g_it_emb (n_sh_dec, 10, 8) = g_e_it_z @ offer_w[:, 0:8]
kernel void shop_ctx_bwd_prep(
    device const float* g_ctx_in    [[buffer(0)]], // (n_sh_dec, SHOP_CTX_IN)
    device const float* e_it        [[buffer(1)]], // (n_sh_dec, 10, 16)
    device const float* off_top     [[buffer(2)]], // (n_sh_dec, 16)
    device const int*   n_it_all    [[buffer(3)]], // (Total,)
    device const int*   sh_dec_b    [[buffer(4)]], // (n_sh_dec,)
    device const int*   sh_dec_bi   [[buffer(5)]], // (n_sh_dec,)
    device const float* offer_w     [[buffer(6)]], // (16, 16)
    device float*       g_latent_pi [[buffer(7)]], // (B, H_TRUNK)
    device float*       g_e_it_z    [[buffer(8)]], // (n_sh_dec, 10, 16)
    device float*       g_it_emb    [[buffer(9)]], // (n_sh_dec, 10, 8)
    uint d_idx [[threadgroup_position_in_grid]],
    uint tid   [[thread_index_in_threadgroup]])    // 0..H_TRUNK-1
{
    int b_loc = sh_dec_b[d_idx];
    int b_orig = sh_dec_bi[d_idx];
    const device float* gc = g_ctx_in + (size_t)d_idx * SHOP_CTX_IN;

    // Add g_ctx_in[0..H_TRUNK-1] into g_latent_pi[b_loc] (unique per d_idx!)
    g_latent_pi[(size_t)b_loc * H_TRUNK + tid] += gc[tid];

    threadgroup float tg_gez[10 * 16];
    int n_it = n_it_all[b_orig];
    if (tid < 16) {
        int o = (int)tid;
        float g_tot = gc[H_TRUNK + 391 + o];
        float g_top = (n_it > 0) ? gc[H_TRUNK + 407 + o] : 0.0f;
        float mx = off_top[(size_t)d_idx * 16 + o];
        int ties = 0;
        for (int i = 0; i < n_it; i++) {
            if (e_it[((size_t)d_idx * 10 + i) * 16 + o] == mx) ties++;
        }
        float gm_each = (ties > 0) ? (g_top / (float)ties) : 0.0f;
        for (int i = 0; i < 10; i++) {
            float gz = 0.0f;
            if (i < n_it) {
                float ev = e_it[((size_t)d_idx * 10 + i) * 16 + o];
                float ge = g_tot + ((ev == mx) ? gm_each : 0.0f);
                gz = ge * (1.0f - ev * ev);
            }
            tg_gez[i * 16 + o] = gz;
            g_e_it_z[((size_t)d_idx * 10 + i) * 16 + o] = gz;
        }
    }
    threadgroup_barrier(mem_flags::mem_threadgroup);
    // Compute g_it_emb[d_idx, i, e] for tid < 80 (i = tid/8, e = tid%8)
    if (tid < 80) {
        int i = (int)tid / 8;
        int e = (int)tid % 8;
        float acc = 0.0f;
        for (int o = 0; o < 16; o++) acc = fma(tg_gez[i * 16 + o], offer_w[o * 16 + e], acc);
        g_it_emb[((size_t)d_idx * 10 + i) * 8 + e] = acc;
    }
}

// 24. Compute g_shop_offer_w (16, 16) and g_shop_offer_b (16,) over n_sh_dec shop decisions
kernel void shop_offer_grad_w_fast(
    device const float* g_e_it_z    [[buffer(0)]], // (n_sh_dec, 10, 16)
    device const int*   it_key_all  [[buffer(1)]], // (Total, 10)
    device const float* key_emb     [[buffer(2)]], // (V, 8)
    device const float* vf_flat_all [[buffer(3)]], // (Total, 919)
    device const int*   sh_dec_bi   [[buffer(4)]], // (n_sh_dec,)
    device float*       g_offer_w   [[buffer(5)]], // (16, 16)
    device float*       g_offer_b   [[buffer(6)]], // (16,)
    constant int&       n_sh_dec    [[buffer(7)]],
    constant int&       D_vf_flat   [[buffer(8)]],
    uint2 tgp  [[threadgroup_position_in_grid]],   // x=k(0..15), y=o(0..15) -> 256 TGs x 32 lanes
    uint  lane [[thread_index_in_simdgroup]])
{
    int k = (int)tgp.x, o = (int)tgp.y;
    // Each SIMD group owns one output. Gather 32 offers in parallel, but
    // accumulate their products in deal order so even the last bit matches.
    float aw = 0.0f, ab = 0.0f;
    int count = n_sh_dec * 10;
    for (int start = 0; start < count; start += 32) {
        int di = start + (int)lane;
        float gz = 0.0f, xv = 0.0f;
        if (di < count) {
            int d = di / 10, i = di % 10;
            int b_orig = sh_dec_bi[d];
            gz = g_e_it_z[(size_t)di * 16 + o];
            if (k < 8) {
                int ik = it_key_all[(size_t)b_orig * 10 + i];
                xv = key_emb[(size_t)ik * 8 + k];
            } else {
                xv = vf_flat_all[(size_t)b_orig * D_vf_flat + 644 + i * 9 + 1 + (k - 8)];
            }
        }
        #pragma unroll
        for (int i = 0; i < 32; ++i) {
            if (start + i < count) {
                float g = simd_shuffle(gz, (ushort)i);
                aw = fma(g, simd_shuffle(xv, (ushort)i), aw);
                if (k == 0) ab += g;
            }
        }
    }
    if (lane == 0) {
        g_offer_w[o * 16 + k] = aw;
        if (k == 0) g_offer_b[o] = ab;
    }
}

// 24b. Opt-in Tier B / O-4 parallel shop_offer grad (32-lane parallel FMA + simd_sum, det_ulp=0).
kernel void shop_offer_grad_w_par(
    device const float* g_e_it_z    [[buffer(0)]], // (n_sh_dec, 10, 16)
    device const int*   it_key_all  [[buffer(1)]], // (Total, 10)
    device const float* key_emb     [[buffer(2)]], // (V, 8)
    device const float* vf_flat_all [[buffer(3)]], // (Total, 919)
    device const int*   sh_dec_bi   [[buffer(4)]], // (n_sh_dec,)
    device float*       g_offer_w   [[buffer(5)]], // (16, 16)
    device float*       g_offer_b   [[buffer(6)]], // (16,)
    constant int&       n_sh_dec    [[buffer(7)]],
    constant int&       D_vf_flat   [[buffer(8)]],
    uint2 tgp  [[threadgroup_position_in_grid]],
    uint  lane [[thread_index_in_simdgroup]])
{
    int k = (int)tgp.x, o = (int)tgp.y;
    float aw = 0.0f, ab = 0.0f;
    int count = n_sh_dec * 10;
    for (int di = (int)lane; di < count; di += 32) {
        int d = di / 10, i = di % 10;
        int b_orig = sh_dec_bi[d];
        float gz = g_e_it_z[(size_t)di * 16 + o];
        float xv;
        if (k < 8) {
            int ik = it_key_all[(size_t)b_orig * 10 + i];
            xv = key_emb[(size_t)ik * 8 + k];
        } else {
            xv = vf_flat_all[(size_t)b_orig * D_vf_flat + 644 + i * 9 + 1 + (k - 8)];
        }
        aw = fma(gz, xv, aw);
        if (k == 0) ab += gz;
    }
    aw = simd_sum(aw);
    if (k == 0) ab = simd_sum(ab);
    if (lane == 0) {
        g_offer_w[o * 16 + k] = aw;
        if (k == 0) g_offer_b[o] = ab;
    }
}

// 25. Inverted-CSR deterministic actor key_emb backward (128 threads = 16 stripes x 8 dims -> 16x faster on hot keys!)
kernel void det_emb8_bwd_shop_csr(
    device const int*   offs     [[buffer(0)]], // (V + 1,)
    device const uint*  entries  [[buffer(1)]], // (nnz,)
    device const float* g_sh_emb [[buffer(2)]], // (n_s, 8)
    device const float* g_ctx_in [[buffer(3)]], // (n_sh_dec, 551) -> pooled_a at 511..518
    device const float* g_it_emb [[buffer(4)]], // (n_sh_dec*10, 8)
    device const float* g_mv_emb [[buffer(5)]], // (2*n_m, 8)
    device float*       gw       [[buffer(6)]], // (V, 8)
    uint v   [[threadgroup_position_in_grid]],
    uint tid [[thread_index_in_threadgroup]])   // 0..127 -> stripe = tid>>3 (0..15), dim = tid&7 (0..7)
{
    int row = (int)v;
    int e = (int)(tid & 7);
    int stripe = (int)(tid >> 3);
    if (row == 0) {
        if (stripe == 0) gw[e] = 0.0f;
        return;
    }
    int s = offs[row], end = offs[row + 1];
    float acc = 0.0f;
    for (int i = s + stripe; i < end; i += 16) {
        uint ent = entries[i];
        uint kind = ent >> 30;
        uint idx = ent & 0x3FFFFFFFu;
        if (kind == 0u)      acc += g_sh_emb[(size_t)idx * 8 + e];
        else if (kind == 1u) acc += g_ctx_in[(size_t)idx * SHOP_CTX_IN + (H_TRUNK + 383) + e];
        else if (kind == 2u) acc += g_it_emb[(size_t)idx * 8 + e];
        else                 acc += g_mv_emb[(size_t)idx * 8 + e];
    }
    threadgroup float tg[16][8];
    tg[stripe][e] = acc;
    threadgroup_barrier(mem_flags::mem_threadgroup);
    if (stripe == 0) {
        float sum = 0.0f;
        for (int r = 0; r < 16; r++) sum += tg[r][e];
        gw[(size_t)row * 8 + e] = sum;
    }
}

// 26. Fused Critic Pooling (CSRSegSumMax + vf_key_emb jokers) + cat(vf_flat) + LayerNorm(1055) forward (writes ONLY vf_xhat!)
kernel void critic_pool_ln_fwd(
    device const float* vf_flat_all [[buffer(0)]], // (Total, 919)
    device const float* vf_sh_h     [[buffer(1)]], // (n_s, 64) or dummy
    device const int*   sh_offs     [[buffer(2)]], // (B + 1,)
    device const int*   jk_all      [[buffer(3)]], // (Total, 8)
    device const float* held_j_all  [[buffer(4)]], // (Total, 8)
    device const float* vf_key_emb  [[buffer(5)]], // (V, 8)
    device const int*   bi          [[buffer(6)]], // (B,)
    device float*       vf_xhat     [[buffer(7)]], // (B, 1055)
    device float*       vf_rstd     [[buffer(8)]], // (B,)
    device float*       sh_top_out  [[buffer(9)]], // (B, 64)
    constant int&       D_vf_flat   [[buffer(10)]],// 919
    constant int&       D_vf        [[buffer(11)]],// 1055
    constant float&     eps         [[buffer(12)]],
    uint b    [[threadgroup_position_in_grid]],
    uint tid  [[thread_index_in_threadgroup]],     // 0..255
    uint lane [[thread_index_in_simdgroup]],
    uint sid  [[simdgroup_index_in_threadgroup]])
{
    int src = bi[b];
    const device float* x_vf = vf_flat_all + (size_t)src * D_vf_flat;
    threadgroup float tg_tail[VF_TAIL]; // [0..H_HEAD-1]=sh_tot, [H_HEAD..2*H_HEAD-1]=sh_top, [2*H_HEAD..2*H_HEAD+7]=jk_sum
    threadgroup float tg_sum[8];
    threadgroup float tg_var[8];

    int s = sh_offs[b], e = sh_offs[b + 1];
    if (tid < (uint)H_HEAD) {
        if (s == e) {
            tg_tail[tid] = 0.0f;
            tg_tail[H_HEAD + tid] = 0.0f;
            sh_top_out[(size_t)b * H_HEAD + tid] = 0.0f;
        } else {
            float acc = vf_sh_h[(size_t)s * H_HEAD + tid];
            float mx = acc;
            for (int r = s + 1; r < e; r++) {
                float v = vf_sh_h[(size_t)r * H_HEAD + tid];
                acc += v;
                if (v > mx) mx = v;
            }
            tg_tail[tid] = acc;
            tg_tail[H_HEAD + tid] = mx;
            sh_top_out[(size_t)b * H_HEAD + tid] = mx;
        }
#if COMPACT_ACTOR
    } else if (tid < (uint)(H_HEAD + 64)) {
        int t = (int)tid - H_HEAD;
        int j = t >> 3;
        int col = t & 7;
        float hj = held_j_all[(size_t)src * 8 + j];
        int k = (hj != 0.0f) ? jk_all[(size_t)src * 8 + j] : 0;
        tg_tail[2 * H_HEAD + t] = (hj != 0.0f) ? (vf_key_emb[(size_t)k * 8 + col] * hj) : 0.0f;
    }
#else
    } else if (tid < (uint)(H_HEAD + 8)) {
        int col = (int)tid - H_HEAD;
        float acc = 0.0f;
        for (int j = 0; j < 8; j++) {
            float hj = held_j_all[(size_t)src * 8 + j];
            if (hj != 0.0f) {
                int k = jk_all[(size_t)src * 8 + j];
                acc = fma(vf_key_emb[(size_t)k * 8 + col], hj, acc);
            }
        }
        tg_tail[2 * H_HEAD + col] = acc;
    }
#endif
    threadgroup_barrier(mem_flags::mem_threadgroup);

    float xv[5];
    int n_loc = 0;
    float lsum = 0.0f;
    for (int d = (int)tid; d < D_vf; d += 256) {
        float v = (d < D_vf_flat) ? x_vf[d] : tg_tail[d - D_vf_flat];
        xv[n_loc++] = v;
        lsum += v;
    }
    float ss = simd_sum(lsum);
    if (lane == 0) tg_sum[sid] = ss;
    threadgroup_barrier(mem_flags::mem_threadgroup);
    if (sid == 0) {
        float v = simd_sum((lane < 8) ? tg_sum[lane] : 0.0f);
        if (lane == 0) tg_sum[0] = v / (float)D_vf;
    }
    threadgroup_barrier(mem_flags::mem_threadgroup);
    float mean = tg_sum[0];

    float lvar = 0.0f;
    for (int k = 0; k < n_loc; k++) {
        float df = xv[k] - mean;
        lvar = fma(df, df, lvar);
    }
    float sv = simd_sum(lvar);
    if (lane == 0) tg_var[sid] = sv;
    threadgroup_barrier(mem_flags::mem_threadgroup);
    if (sid == 0) {
        float v = simd_sum((lane < 8) ? tg_var[lane] : 0.0f);
        if (lane == 0) {
            float rstd = rsqrt(v / (float)D_vf + eps);
            tg_var[0] = rstd;
            vf_rstd[b] = rstd;
        }
    }
    threadgroup_barrier(mem_flags::mem_threadgroup);
    float rstd = tg_var[0];

    device float* xh = vf_xhat + (size_t)b * D_vf;
    for (int k = 0; k < n_loc; k++) {
        int d = (int)tid + k * 256;
        xh[d] = (xv[k] - mean) * rstd;
    }
}

// 27. Fused Critic final SiLU + value_net(H_TRUNK->1) + MSE loss (with optional clip_range_vf) + g_vf_z2!
kernel void critic_val_loss_fwd_bwd(
    device float*       vf_z2    [[buffer(0)]], // (B, H_TRUNK) in=pre-bias linear, out=post-bias z2
    device float*       vf_a2    [[buffer(1)]], // (B, H_TRUNK)
    device const float* lin2_b   [[buffer(2)]], // (H_TRUNK,)
    device const float* val_w    [[buffer(3)]], // (H_TRUNK,)
    device const float* val_b    [[buffer(4)]], // (1,)
    device const float* ret_all  [[buffer(5)]], // (Total,)
    device const float* old_v_a  [[buffer(6)]], // (Total,)
    device const int*   bi       [[buffer(7)]], // (B,)
    device float*       g_vf_z2  [[buffer(8)]], // (B, H_TRUNK)
    device float*       g_val_b  [[buffer(9)]], // (B,) per-sample g_val (reduced next)
    device float*       vf_sq    [[buffer(10)]],// (B,) per-sample (v_pred - ret)^2
    constant int&       B        [[buffer(11)]],
    constant float&     vf_coef  [[buffer(12)]],
    constant float&     clip_vf  [[buffer(13)]], // < 0 means None
    uint b    [[threadgroup_position_in_grid]],
    uint tid  [[thread_index_in_threadgroup]],   // 0..H_TRUNK-1 (H_TRUNK/32 simdgroups)
    uint lane [[thread_index_in_simdgroup]],
    uint sid  [[simdgroup_index_in_threadgroup]])
{
    size_t idx = (size_t)b * H_TRUNK + tid;
    float z = vf_z2[idx] + lin2_b[tid];
    vf_z2[idx] = z;
    float sig = 1.0f / (1.0f + exp(-z));
    float a = z * sig;
    vf_a2[idx] = a;
    float vw = val_w[tid];

    constexpr int NSG = TRUNK_W / 32;
    threadgroup float tg[NSG];
    float s = simd_sum(a * vw);
    if (lane == 0) tg[sid] = s;
    threadgroup_barrier(mem_flags::mem_threadgroup);
    if (sid == 0) {
        float v = simd_sum(((int)lane < NSG) ? tg[lane] : 0.0f);
        if (lane == 0) tg[0] = v + val_b[0];
    }
    threadgroup_barrier(mem_flags::mem_threadgroup);
    float val = tg[0];

    int src = bi[b];
    float ret = ret_all[src];
    float v_pred = val;
    float dv_mask = 1.0f;
    if (clip_vf >= 0.0f) {
        float ov = old_v_a[src];
        float diff = val - ov;
        v_pred = ov + clamp(diff, -clip_vf, clip_vf);
        dv_mask = (diff > -clip_vf && diff < clip_vf) ? 1.0f : 0.0f;
    }
    float err = v_pred - ret;
    float g_v = (2.0f * vf_coef / (float)B) * err * dv_mask;
    if (tid == 0) {
        vf_sq[b] = err * err;
        g_val_b[b] = g_v;
    }
    float dsilu = sig * (1.0f + z * (1.0f - sig));
    g_vf_z2[idx] = (g_v * vw) * dsilu;
}

// 28. Coalesced 2-stage reduction of g_val_w (H_TRUNK), g_val_b (1), g_vf_lin2_b (H_TRUNK), and mean vf_loss
kernel void critic_val_grad_p1(
    device const float* vf_a2   [[buffer(0)]], // (B, H_TRUNK)
    device const float* g_val_b [[buffer(1)]], // (B,)
    device const float* g_vf_z2 [[buffer(2)]], // (B, H_TRUNK)
    device const float* vf_sq   [[buffer(3)]], // (B,)
    device float*       part    [[buffer(4)]], // [0..16*H_TRUNK-1]=w, [16*H_TRUNK..32*H_TRUNK-1]=l2b, [32*H_TRUNK..+15]=vb, [+16..+31]=sq
    constant int&       B       [[buffer(5)]],
    uint2 tgp  [[threadgroup_position_in_grid]], // x=0..(H_TRUNK/32-1), y=sp (0..15)
    uint  lane [[thread_index_in_simdgroup]])
{
    int h = (int)tgp.x * 32 + (int)lane;
    int sp = (int)tgp.y;
    float aw = 0.0f, al2 = 0.0f, avb = 0.0f, asq = 0.0f;
    for (int b = sp; b < B; b += 16) {
        float gv = g_val_b[b];
        aw = fma(gv, vf_a2[(size_t)b * H_TRUNK + h], aw);
        al2 += g_vf_z2[(size_t)b * H_TRUNK + h];
        if (h == 0) { avb += gv; asq += vf_sq[b]; }
    }
    part[(size_t)sp * H_TRUNK + h] = aw;
    part[(size_t)(16 + sp) * H_TRUNK + h] = al2;
    if (h == 0) {
        part[(size_t)32 * H_TRUNK + sp] = avb;
        part[(size_t)32 * H_TRUNK + 16 + sp] = asq;
    }
}

kernel void critic_val_grad_p2(
    device const float* part    [[buffer(0)]],
    device float*       g_val_w [[buffer(1)]],
    device float*       g_vb    [[buffer(2)]],
    device float*       g_l2_b  [[buffer(3)]],
    device float*       stats   [[buffer(4)]],
    constant int&       B       [[buffer(5)]],
    uint gid [[thread_position_in_grid]])
{
    int h = (int)gid;
    if (h >= H_TRUNK) return;
    float sw = 0.0f, sl2 = 0.0f, svb = 0.0f, ssq = 0.0f;
    for (int sp = 0; sp < 16; sp++) {
        sw += part[(size_t)sp * H_TRUNK + h];
        sl2 += part[(size_t)(16 + sp) * H_TRUNK + h];
        if (h == 0) {
            svb += part[(size_t)32 * H_TRUNK + sp];
            ssq += part[(size_t)32 * H_TRUNK + 16 + sp];
        }
    }
    g_val_w[h] = sw;
    g_l2_b[h] = sl2;
    if (h == 0) {
        g_vb[0] = svb;
        stats[2] = ssq / (float)B;
    }
}

// 29. Critic LayerNorm backward: dhat = g_vf_z1 @ vf_w_eff is ALREADY multiplied by ln_w!
kernel void critic_ln_bwd_dx_tail(
    device const float* dhat_in [[buffer(0)]], // (B, D_vf) = g_vf_z1 @ vf_w_eff
    device const float* xhat    [[buffer(1)]], // (B, D_vf)
    device const float* rstd    [[buffer(2)]], // (B,)
    device float*       g_tail  [[buffer(3)]], // (B, VF_TAIL)
    constant int&       D_vf_flat [[buffer(4)]],
    constant int&       D_vf    [[buffer(5)]],
    uint b    [[threadgroup_position_in_grid]],
    uint tid  [[thread_index_in_threadgroup]],   // 0..255
    uint lane [[thread_index_in_simdgroup]],
    uint sid  [[simdgroup_index_in_threadgroup]])
{
    const device float* dh_row = dhat_in + (size_t)b * D_vf;
    const device float* xh = xhat + (size_t)b * D_vf;
    float c1 = 0.0f, c2 = 0.0f;
    for (int d = (int)tid; d < D_vf; d += 256) {
        float dh = dh_row[d];
        c1 += dh;
        c2 = fma(dh, xh[d], c2);
    }
    threadgroup float t1[8], t2[8];
    float s1 = simd_sum(c1), s2 = simd_sum(c2);
    if (lane == 0) { t1[sid] = s1; t2[sid] = s2; }
    threadgroup_barrier(mem_flags::mem_threadgroup);
    if (sid == 0) {
        float v1 = simd_sum((lane < 8) ? t1[lane] : 0.0f);
        float v2 = simd_sum((lane < 8) ? t2[lane] : 0.0f);
        if (lane == 0) { t1[0] = v1; t2[0] = v2; }
    }
    threadgroup_barrier(mem_flags::mem_threadgroup);
    float C1 = t1[0], C2 = t2[0];
    float rs_d = rstd[b] / (float)D_vf;
    int tail_len = D_vf - D_vf_flat;
    for (int t = (int)tid; t < tail_len; t += 256) {
        int d = D_vf_flat + t;
        g_tail[(size_t)b * tail_len + t] = rs_d * ((float)D_vf * dh_row[d] - C1 - xh[d] * C2);
    }
}

// 30. Algebraic Critic Lin1 + LN0 weight/bias grad assembly from M_vf = g_vf_z1^T @ vf_xhat (0.05 ms!)
kernel void critic_ln_lin_bwd_assemble(
    device const float* M       [[buffer(0)]], // (H_TRUNK, D_vf)
    device const float* g_lin_b [[buffer(1)]], // (H_TRUNK,)
    device const float* ln_w    [[buffer(2)]], // (D_vf,)
    device const float* ln_b    [[buffer(3)]], // (D_vf,)
    device const float* lin_w   [[buffer(4)]], // (H_TRUNK, D_vf)
    device float*       g_lin_w [[buffer(5)]], // (H_TRUNK, D_vf)
    device float*       g_ln_w  [[buffer(6)]], // (D_vf,)
    device float*       g_ln_b  [[buffer(7)]], // (D_vf,)
    constant int&       D_vf    [[buffer(8)]],
    uint gid [[thread_position_in_grid]],
    uint tid [[thread_index_in_threadgroup]])
{
    threadgroup float tg_gb[H_TRUNK];
    if (tid < (uint)H_TRUNK) tg_gb[tid] = g_lin_b[tid];
    threadgroup_barrier(mem_flags::mem_threadgroup);

    int d = (int)gid;
    if (d >= D_vf) return;
    float lw = ln_w[d], lb = ln_b[d];
    float aw = 0.0f, ab = 0.0f;
    for (int h = 0; h < H_TRUNK; h++) {
        size_t idx = (size_t)h * D_vf + d;
        float mh = M[idx];
        float gb = tg_gb[h];
        float w  = lin_w[idx];
        g_lin_w[idx] = fma(mh, lw, gb * lb);
        aw = fma(w, mh, aw);
        ab = fma(gb, w, ab);
    }
    g_ln_w[d] = aw;
    g_ln_b[d] = ab;
}

// 31. Critic CSRSegSumMax backward (reads g_sum = g_tail[:, 0:H_HEAD], g_max = g_tail[:, H_HEAD:2*H_HEAD], exact tie-splitting!)
kernel void critic_csr_seg_bwd_fast(
    device const float* h          [[buffer(0)]], // (n_s, H_HEAD)
    device const int*   sh_dec_b   [[buffer(1)]], // (n_sh_dec,)
    device const int*   sh_dec_off [[buffer(2)]], // (n_sh_dec + 1,)
    device const float* out_max    [[buffer(3)]], // (B, H_HEAD)
    device const float* g_tail     [[buffer(4)]], // (B, VF_TAIL)
    device float*       g_h        [[buffer(5)]], // (n_s, H_HEAD)
    uint2 gid [[thread_position_in_grid]])        // x = j (0..H_HEAD-1), y = d_idx (0..n_sh_dec-1)
{
    int j = (int)gid.x, d = (int)gid.y;
    if (j >= H_HEAD) return;
    int s = sh_dec_off[d], e = sh_dec_off[d + 1];
    if (s == e) return;
    int b = sh_dec_b[d];
    float gs = g_tail[(size_t)b * VF_TAIL + j];
    float gm = g_tail[(size_t)b * VF_TAIL + H_HEAD + j];
    float mx = out_max[(size_t)b * H_HEAD + j];
    // PyTorch counts the zero-initialized destination in the tie divisor at zero.
    int n_ties = (mx == 0.0f) ? 1 : 0;
    for (int r = s; r < e; r++) if (h[(size_t)r * H_HEAD + j] == mx) n_ties++;
    float gm_each = (n_ties > 0) ? (gm / (float)n_ties) : 0.0f;
    for (int r = s; r < e; r++) {
        g_h[(size_t)r * H_HEAD + j] = gs + ((h[(size_t)r * H_HEAD + j] == mx) ? gm_each : 0.0f);
    }
}

// 32. Inverted-CSR deterministic critic vf_key_emb backward (128 threads = 16 stripes x 8 dims -> 16x faster on hot keys!)
kernel void det_emb8_bwd_vf_csr(
    device const int*   offs        [[buffer(0)]], // (V + 1,)
    device const uint*  entries     [[buffer(1)]], // (nnz,)
    device const float* g_tail      [[buffer(2)]], // (B, VF_TAIL) -> jk at 2*H_HEAD..2*H_HEAD+7
    device const float* g_vf_sh_emb [[buffer(3)]], // (n_s, 8)
    device float*       gw          [[buffer(4)]], // (V, 8)
    uint v   [[threadgroup_position_in_grid]],
    uint tid [[thread_index_in_threadgroup]])      // 0..127 -> stripe = tid>>3 (0..15), dim = tid&7 (0..7)
{
    int row = (int)v;
    int e = (int)(tid & 7);
    int stripe = (int)(tid >> 3);
    if (row == 0) {
        if (stripe == 0) gw[e] = 0.0f;
        return;
    }
    int s = offs[row], end = offs[row + 1];
    float acc = 0.0f;
    for (int i = s + stripe; i < end; i += 16) {
        uint ent = entries[i];
        uint kind = ent >> 30;
        uint idx = ent & 0x3FFFFFFFu;
#if COMPACT_ACTOR
        if (kind == 0u) acc += g_tail[(size_t)(idx >> 3) * VF_TAIL + 2 * H_HEAD + (idx & 7u) * 8u + e];
#else
        if (kind == 0u) acc += g_tail[(size_t)idx * VF_TAIL + 2 * H_HEAD + e];
#endif
        else            acc += g_vf_sh_emb[(size_t)idx * 8 + e];
    }
    threadgroup float tg[16][8];
    tg[stripe][e] = acc;
    threadgroup_barrier(mem_flags::mem_threadgroup);
    if (stripe == 0) {
        float sum = 0.0f;
        for (int r = 0; r < 16; r++) sum += tg[r][e];
        gw[(size_t)row * 8 + e] = sum;
    }
}

// 33. Advantage normalization stats (mean and sample std ddof=1, 1 TG of 256 threads)
kernel void adv_norm_stats(
    device const float* adv_all   [[buffer(0)]], // (Total,)
    device const int*   bi        [[buffer(1)]], // (B,)
    device float*       adv_stat  [[buffer(2)]], // [0]=mean, [1]=inv_std_plus_eps
    constant int&       B         [[buffer(3)]],
    constant int&       norm_adv  [[buffer(4)]],
    uint tid  [[thread_index_in_threadgroup]],
    uint lane [[thread_index_in_simdgroup]],
    uint sid  [[simdgroup_index_in_threadgroup]])
{
    if (!norm_adv || B <= 1) {
        if (tid == 0) { adv_stat[0] = 0.0f; adv_stat[1] = 1.0f; }
        return;
    }
    threadgroup float tg_s[8], tg_v[8];
    float ls = 0.0f;
    for (int b = (int)tid; b < B; b += 256) ls += adv_all[bi[b]];
    float ss = simd_sum(ls);
    if (lane == 0) tg_s[sid] = ss;
    threadgroup_barrier(mem_flags::mem_threadgroup);
    if (sid == 0) {
        float v = simd_sum((lane < 8) ? tg_s[lane] : 0.0f);
        if (lane == 0) tg_s[0] = v / (float)B;
    }
    threadgroup_barrier(mem_flags::mem_threadgroup);
    float mean = tg_s[0];

    float lv = 0.0f;
    for (int b = (int)tid; b < B; b += 256) {
        float df = adv_all[bi[b]] - mean;
        lv = fma(df, df, lv);
    }
    float sv = simd_sum(lv);
    if (lane == 0) tg_v[sid] = sv;
    threadgroup_barrier(mem_flags::mem_threadgroup);
    if (sid == 0) {
        float v = simd_sum((lane < 8) ? tg_v[lane] : 0.0f);
        if (lane == 0) {
            float std_v = sqrt(v / (float)(B - 1)); // PyTorch adv.std() uses ddof=1!
            adv_stat[0] = mean;
            adv_stat[1] = 1.0f / (std_v + 1e-8f);
        }
    }
}

// 34. Fused Logits Assembly (incl. act_b!) + MaskedCat + Exact PPO Loss & g_lp/g_ent!
// joker_moves entropy bonus: H_eff = (1 - p_M) * H_real(q) = H_full - H_2(p_M), where p_M is the probability of the
// legal move actions and q the policy renormalised over legal real (committing) actions. Move sub-steps get 0.
// The (1 - p_M) weight makes the bonus shrink as the policy moves more, so fidgeting cannot farm it.
inline float safe_softplus_f(float x) {
    return (x > 0.0f) ? (x + log(1.0f + exp(-x))) : log(1.0f + exp(x));
}

inline float safe_sigmoid_f(float x) {
    if (x >= 0.0f) {
        float e = exp(-x);
        return 1.0f / (1.0f + e);
    } else {
        float e = exp(x);
        return e / (1.0f + e);
    }
}

inline void write_logits_grad(
    thread const float* p_v, thread const float* lsm_v, thread const uchar* mks, thread const uchar* mke,
    device const float* mn, device const float* elg, device const uchar* mk,
    device const int* sh_offs, device const int* sh_a, device const uchar* sh_sell,
    device const int* mv_offs, device const int* mv_a,
    device float* gblg, device float* gso,
    device float* g_z_shop, device float* g_z_move,
    device float* part_gmw, threadgroup float (*tg_mw)[5], threadgroup const int* tg_mva, int mv_cnt,
    float max_v, float log_sum, float H_out, float sum_p, float log_s, float s_r,
    float H_real, float max_r, float log_sum_r, float jm_move_scale,
    float g_lp, float g_ent_eff, bool jm_w,
    int hm_ent_a, int jm_ent_a, int hm_anc_a, int jm_anc_a,
    float g_prior, float pi0_j, float pi0_h, int move_prior_mode, float d_prior_j, float d_prior_h,
    float g_sell, float d_sell, float max_s, float log_sum_s, float max_o, float log_sum_o,
    int act, int hrow, uchar is_sub, uchar is_shop, uint b, uint tid, uint lane, uint sid)
{
    // Entropy gradients, with p and lsm = log p over the legal actions and H_out = H_eff (when jm_w) or H_full.
    // No legal move: d H / d z_a = -p_a ((lsm_a + 1) + H - sum_p), the exact gradient of -sum p lsm as computed.
    // jm_w (a legal move on a top-level row): decoupled bonus is (1 - s) * H_real + s * H_eff where s = jm_move_scale.
    // When s == 1.0 (default), g_df == 0 and this is bit-for-bit identical to pure H_eff.
    float g_mv = g_ent_eff * jm_move_scale;
    float g_df = g_ent_eff * (1.0f - jm_move_scale);
    // Exact chain-rule through anchored lse_real: z_final[a_m] = lse_R(z_R) + z_m_raw
    // => dL / dz_j += (sum_{a_m anchored} dL / dz_final[a_m]) * (p_j / s_r) for every legal real action j in R.
    // Note: for the Reverse-KL prior, anchored move entries cancel identically against real actions
    // (d D_KL / d z_{j,raw} == 0 for anchored moves), while unanchored move entries contribute
    // -g_prior * (p_m - pi0_m) * q_j directly to legal real actions j in R.
    float g_anc_over_sr = 0.0f;
    if (!is_sub && s_r > 1e-30f && (hm_anc_a >= 0 || jm_anc_a >= 0)) {
        float g_anc_sum = 0.0f;
        if (hm_anc_a >= 0 && mk[hm_anc_a]) {
            float lsm_a = (elg[hm_anc_a] - max_v) - log_sum;
            float p_a = exp(lsm_a);
            float ga = g_lp * (((hm_anc_a == act) ? 1.0f : 0.0f) - p_a);
            if (jm_w && g_mv != 0.0f) ga += g_mv * (-p_a * H_out);
            g_anc_sum += ga;
        }
        if (jm_anc_a >= 0 && jm_anc_a != hm_anc_a && mk[jm_anc_a]) {
            float lsm_a = (elg[jm_anc_a] - max_v) - log_sum;
            float p_a = exp(lsm_a);
            float ga = g_lp * (((jm_anc_a == act) ? 1.0f : 0.0f) - p_a);
            if (jm_w && g_mv != 0.0f) ga += g_mv * (-p_a * H_out);
            g_anc_sum += ga;
        }
        g_anc_over_sr = g_anc_sum / s_r;
    }
    float g_prior_unanc_q = 0.0f;
    if (g_prior != 0.0f && !is_sub) {
        float unanc_delta = 0.0f;
        if (jm_ent_a >= 0 && jm_anc_a < 0 && mk[jm_ent_a]) {
            unanc_delta += (move_prior_mode == 1) ? d_prior_j : (exp((elg[jm_ent_a] - max_v) - log_sum) - pi0_j);
        }
        if (hm_ent_a >= 0 && hm_anc_a < 0 && hm_ent_a != jm_ent_a && mk[hm_ent_a]) {
            unanc_delta += (move_prior_mode == 1) ? d_prior_h : (exp((elg[hm_ent_a] - max_v) - log_sum) - pi0_h);
        }
        g_prior_unanc_q = -g_prior * unanc_delta;
    }
    int sh_s = sh_offs[b], sh_e = sh_offs[b + 1];
    int mv_s = mv_offs[b], mv_e = mv_offs[b + 1];
    float l_gmw[5] = {0,0,0,0,0};

    if (!is_sub && !is_shop) {
        #pragma unroll
        for (int i = 0; i < 9; i++) {
            int a = i * 256 + (int)tid;
            float gl = 0.0f;
            if (mks[i]) {
                float p = p_v[i];
                float d_lp = ((a == act) ? 1.0f : 0.0f) - p;
                gl = g_lp * d_lp;
                if (mke[i]) {
                    if (g_ent_eff != 0.0f) {
                        if (jm_w) {
                            gl += g_mv * (-p * ((lsm_v[i] - log_s) + H_out));
                            if (g_df != 0.0f) {
                                float lsm_r = (elg[a] - max_r) - log_sum_r;
                                float q = exp(lsm_r);
                                gl += g_df * (-q * (lsm_r + H_real));
                            }
                        } else {
                            gl += g_ent_eff * (-p * ((lsm_v[i] + 1.0f) + H_out - sum_p));
                        }
                    }
                    if (g_anc_over_sr != 0.0f) gl += g_anc_over_sr * p;
                    if (g_prior_unanc_q != 0.0f) {
                        float q = exp((elg[a] - max_r) - log_sum_r);
                        gl += g_prior_unanc_q * q;
                    }
                }
            }
            if (mv_cnt > 0) {
                for (int k = 0; k < mv_cnt; k++) {
                    if (tg_mva[k] == a) { gl = 0.0f; break; }
                }
            }
            if (sh_s < sh_e && gl != 0.0f) {
                for (int r = sh_s; r < sh_e; r++) {
                    if (sh_a[r] == a) { gl = 0.0f; break; }
                }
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
        // Held consumable rows in non-shop phases (--tarot-steps): real actions scored by shop_head.
        if (sh_s < sh_e) {
            for (int r = sh_s + (int)tid; r < sh_e; r += 256) {
                int a = sh_a[r];
                float gl = 0.0f;
                if (mk[a]) {
                    bool is_mv_a = false;
                    for (int k = 0; k < mv_cnt; k++) {
                        if (tg_mva[k] == a) { is_mv_a = true; break; }
                    }
                    if (!is_mv_a) {
                        float lsm = (elg[a] - max_v) - log_sum;
                        float p = exp(lsm);
                        float d_lp = ((a == act) ? 1.0f : 0.0f) - p;
                        gl = g_lp * d_lp;
                        if (g_ent_eff != 0.0f) {
                            if (jm_w) {
                                gl += g_mv * (-p * ((lsm - log_s) + H_out));
                                if (g_df != 0.0f) {
                                    float lsm_r = (elg[a] - max_r) - log_sum_r;
                                    float q = exp(lsm_r);
                                    gl += g_df * (-q * (lsm_r + H_real));
                                }
                            } else {
                                gl += g_ent_eff * (-p * ((lsm + 1.0f) + H_out - sum_p));
                            }
                        }
                        if (g_anc_over_sr != 0.0f) gl += g_anc_over_sr * p;
                        if (g_prior_unanc_q != 0.0f) {
                            float q = exp((elg[a] - max_r) - log_sum_r);
                            gl += g_prior_unanc_q * q;
                        }
                    }
                }
                g_z_shop[r] = gl;
            }
        }
        // Top-level MoveJoker / MoveCard entry: policy gradient + H_eff weight + Reverse-KL prior.
        for (int r = mv_s + (int)tid; r < mv_e; r += 256) {
            int a = mv_a[r];
            float gl = 0.0f;
            if (mk[a]) {
                float lsm = (elg[a] - max_v) - log_sum;
                float p = exp(lsm);
                float d_lp = ((a == act) ? 1.0f : 0.0f) - p;
                gl = g_lp * d_lp;
                if (jm_w && g_mv != 0.0f) gl += g_mv * (-p * H_out);
                if (g_prior != 0.0f) {
                    if (a == jm_ent_a) gl += g_prior * ((move_prior_mode == 1) ? d_prior_j : (p - pi0_j));
                    else if (a == hm_ent_a) gl += g_prior * ((move_prior_mode == 1) ? d_prior_h : (p - pi0_h));
                }
            }
            g_z_move[r] = gl;
        }
    } else {
        #pragma unroll
        for (int i = 0; i < 9; i++) {
            int a = i * 256 + (int)tid;
            gblg[a] = 0.0f;
            if (hrow >= 0 && a < N_SLOTS) gso[a] = 0.0f;
        }
        if (tid < 5) part_gmw[b * 5 + tid] = 0.0f;
        if (is_shop) {
            for (int r = sh_s + (int)tid; r < sh_e; r += 256) {
                int a = sh_a[r];
                float gl = 0.0f;
                if (mk[a]) {
                    bool is_mv_a = false;
                    for (int k = 0; k < mv_cnt; k++) {
                        if (tg_mva[k] == a) { is_mv_a = true; break; }
                    }
                    if (!is_mv_a) {
                        float lsm = (elg[a] - max_v) - log_sum;
                        float p = exp(lsm);
                        float d_lp = ((a == act) ? 1.0f : 0.0f) - p;
                        gl = g_lp * d_lp;
                        if (g_ent_eff != 0.0f) {
                            if (jm_w) {
                                gl += g_mv * (-p * ((lsm - log_s) + H_out));
                                if (g_df != 0.0f) {
                                    float lsm_r = (elg[a] - max_r) - log_sum_r;
                                    float q = exp(lsm_r);
                                    gl += g_df * (-q * (lsm_r + H_real));
                                }
                            } else {
                                gl += g_ent_eff * (-p * ((lsm + 1.0f) + H_out - sum_p));
                            }
                        }
                        if (g_anc_over_sr != 0.0f) gl += g_anc_over_sr * p;
                        if (g_prior_unanc_q != 0.0f) {
                            float q = exp((elg[a] - max_r) - log_sum_r);
                            gl += g_prior_unanc_q * q;
                        }
                        if (g_sell != 0.0f) {
                            if (sh_sell[r]) {
                                gl += g_sell * d_sell * exp((elg[a] - max_s) - log_sum_s);
                            } else {
                                gl -= g_sell * d_sell * exp((elg[a] - max_o) - log_sum_o);
                            }
                        }
                    }
                }
                g_z_shop[r] = gl;
            }
        } else if (sh_s < sh_e) {
            for (int r = sh_s + (int)tid; r < sh_e; r += 256) g_z_shop[r] = 0.0f;
        }
        // Move rows: top-level MoveJoker/MoveCard in Shop/Pack gets H_eff + Reverse-KL prior; sub-steps get none.
        for (int r = mv_s + (int)tid; r < mv_e; r += 256) {
            int a = mv_a[r];
            float gl = 0.0f;
            if (mk[a]) {
                float lsm = (elg[a] - max_v) - log_sum;
                float p = exp(lsm);
                float d_lp = ((a == act) ? 1.0f : 0.0f) - p;
                gl = g_lp * d_lp;
                if (jm_w && g_mv != 0.0f) gl += g_mv * (-p * H_out);
                if (g_prior != 0.0f) {
                    if (a == jm_ent_a) gl += g_prior * ((move_prior_mode == 1) ? d_prior_j : (p - pi0_j));
                    else if (a == hm_ent_a) gl += g_prior * ((move_prior_mode == 1) ? d_prior_h : (p - pi0_h));
                }
            }
            g_z_move[r] = gl;
        }
    }
}

// A KL limit needs the losses before deciding whether to compute any gradients.
// Otherwise each lane keeps its nine probabilities for the backward pass.
struct LogitsPpoParams {
    int   B;
    float clip_rng;
    float g_ent_val;
    float jm_move_scale;
    int   has_hmove_anchor;
    int   has_jmove_anchor;
    float move_prior_coef;
    float jm_prior;
    float hm_prior;
    int   move_prior_mode;
    float sell_prior_coef;
    float sell_prior;
};

template <bool fused>
inline void logits_ppo(
    device const float* base_lg, device const float* act_b, device const float* menu_all,
    device const float* menu_w, device const float* slot_out, device const int* hand_row,
    device const uchar* shop_all, device const int* sh_offs, device const int* sh_a,
    device const uchar* sh_sell, device const float* z_shop,
    device const uchar* sub_all, device const int* mv_offs, device const int* mv_a,
    device const float* z_move, device const int* mv_meta_all, device float* prior_kl_rows,
    device const uchar* masks_all, device const int* bi,
    device const int* act_all, device const float* olp_all, device const float* adv_all,
    device const float* adv_stat, device float* eff_lg, device float* mb_rows,
    device float* out_lse, device float* out_ent, device float* out_glp,
    device float* g_base_lg, device float* g_slot_out, device float* g_z_shop,
    device float* g_z_move, device float* part_gmw,
    int B, float clip_rng, float g_ent_val, float jm_move_scale, int has_hmove_anchor, int has_jmove_anchor,
    float move_prior_coef, float jm_prior, float hm_prior, int move_prior_mode,
    float sell_prior_coef, float sell_prior,
    uint b, uint tid, uint lane, uint sid,
    threadgroup float& tg_act_val, threadgroup float* tg_max, threadgroup float* tg_sum,
    threadgroup float* tg_ent, threadgroup float* tg_mp, threadgroup float& tg_glp,
    threadgroup float (*tg_mw)[5], threadgroup int* tg_mva, threadgroup atomic_uint* tg_sell_bits)
{
    int b_orig = bi[b];
    const device float* blg = base_lg + (size_t)b * A_DIM;
    const device uchar* mk  = masks_all + (size_t)b_orig * A_DIM;
    device float* elg = eff_lg + (size_t)b * A_DIM;

    uchar is_sub  = sub_all[b_orig];
    uchar is_shop = shop_all[b_orig];
    int mv_s = mv_offs[b], mv_e = mv_offs[b + 1];
    int mv_cnt = min(mv_e - mv_s, 64);
    if (mv_cnt > 0) {
        if ((int)tid < mv_cnt) tg_mva[tid] = mv_a[mv_s + (int)tid];
        threadgroup_barrier(mem_flags::mem_threadgroup);
    }
    int hrow = hand_row[b];
    float mw0 = menu_w[0], mw1 = menu_w[1], mw2 = menu_w[2], mw3 = menu_w[3], mw4 = menu_w[4];
    const device float* mn = menu_all + (size_t)b_orig * N_SLOTS * 5;
    const device float* so = (hrow >= 0) ? (slot_out + (size_t)hrow * N_SLOTS) : nullptr;

    float vals[9];
    uchar mks[9];

    if (is_sub) {
        #pragma unroll
        for (int i = 0; i < 9; i++) {
            int a = i * 256 + (int)tid;
            elg[a] = -1e8f;
        }
        threadgroup_barrier(mem_flags::mem_device);
        for (int r = mv_s + (int)tid; r < mv_e; r += 256) elg[mv_a[r]] = z_move[r];
        threadgroup_barrier(mem_flags::mem_device);
        #pragma unroll
        for (int i = 0; i < 9; i++) {
            int a = i * 256 + (int)tid;
            uchar m = mk[a];
            mks[i] = m;
            vals[i] = m ? elg[a] : -1e8f;
        }
    } else if (!is_shop) {
        int sh_s = sh_offs[b], sh_e = sh_offs[b + 1];
        bool need_elg = (!fused) || (sh_s < sh_e) || (mv_s < mv_e);
        #pragma unroll
        for (int i = 0; i < 9; i++) {
            int a = i * 256 + (int)tid;
            float v = blg[a] + act_b[a];
            if (a < N_SLOTS) {
                const device float* mna = mn + a * 5;
                v += mw0 * mna[0] + mw1 * mna[1] + mw2 * mna[2] + mw3 * mna[3] + mw4 * mna[4];
                if (hrow >= 0) v += so[a];
            }
            if (need_elg) elg[a] = v;
            uchar m = mk[a];
            mks[i] = m;
            vals[i] = m ? v : -1e8f;
        }
        if (sh_s < sh_e || mv_s < mv_e) {
            threadgroup_barrier(mem_flags::mem_device);
            for (int r = sh_s + (int)tid; r < sh_e; r += 256) elg[sh_a[r]] = z_shop[r];
            if (mv_s < mv_e) {
                if (sh_s < sh_e) threadgroup_barrier(mem_flags::mem_device);
                for (int r = mv_s + (int)tid; r < mv_e; r += 256) elg[mv_a[r]] = z_move[r];
            }
            threadgroup_barrier(mem_flags::mem_device);
            #pragma unroll
            for (int i = 0; i < 9; i++) {
                int a = i * 256 + (int)tid;
                vals[i] = mks[i] ? elg[a] : -1e8f;
            }
        }
    } else {
        #pragma unroll
        for (int i = 0; i < 9; i++) {
            int a = i * 256 + (int)tid;
            elg[a] = -1e8f;
        }
        threadgroup_barrier(mem_flags::mem_device);
        int s = sh_offs[b], e = sh_offs[b + 1];
        for (int r = s + (int)tid; r < e; r += 256) elg[sh_a[r]] = z_shop[r];
        if (mv_s < mv_e) {
            threadgroup_barrier(mem_flags::mem_device);
            for (int r = mv_s + (int)tid; r < mv_e; r += 256) elg[mv_a[r]] = z_move[r];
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

    bool need_mv_meta = (!is_sub) && (has_hmove_anchor != 0 || has_jmove_anchor != 0 || move_prior_coef > 0.0f || sell_prior_coef > 0.0f);
    int hm_ent_a = need_mv_meta ? mv_meta_all[3 * b_orig + 0] : -1;
    int jm_ent_a = need_mv_meta ? mv_meta_all[3 * b_orig + 1] : -1;
    int mv_rep_f = need_mv_meta ? mv_meta_all[3 * b_orig + 2] : 0;
    int hm_anc_a = (has_hmove_anchor != 0) ? hm_ent_a : -1;
    int jm_anc_a = (has_jmove_anchor != 0) ? jm_ent_a : -1;
    if (hm_anc_a >= 0 || jm_anc_a >= 0) {
        float lmr = -INFINITY;
        #pragma unroll
        for (int i = 0; i < 9; i++) {
            if (mks[i]) {
                int a = i * 256 + (int)tid;
                bool is_ex = false;
                for (int k = 0; k < mv_cnt; k++) if (tg_mva[k] == a) { is_ex = true; break; }
                if (!is_ex) lmr = max(lmr, vals[i]);
            }
        }
        float smr = simd_max(lmr);
        if (lane == 0) tg_max[sid] = smr;
        threadgroup_barrier(mem_flags::mem_threadgroup);
        if (sid == 0) {
            float x = simd_max((lane < 8) ? tg_max[lane] : -INFINITY);
            if (lane == 0) tg_max[0] = x;
        }
        threadgroup_barrier(mem_flags::mem_threadgroup);
        float max_r0 = tg_max[0];
        if (isfinite(max_r0)) {
            float lser = 0.0f;
            #pragma unroll
            for (int i = 0; i < 9; i++) {
                if (mks[i]) {
                    int a = i * 256 + (int)tid;
                    bool is_ex = false;
                    for (int k = 0; k < mv_cnt; k++) if (tg_mva[k] == a) { is_ex = true; break; }
                    if (!is_ex) lser += exp(vals[i] - max_r0);
                }
            }
            float sser = simd_sum(lser);
            if (lane == 0) tg_sum[sid] = sser;
            threadgroup_barrier(mem_flags::mem_threadgroup);
            if (sid == 0) {
                float x = simd_sum((lane < 8) ? tg_sum[lane] : 0.0f);
                if (lane == 0) tg_sum[0] = x;
            }
            threadgroup_barrier(mem_flags::mem_threadgroup);
            float lse_r0 = max_r0 + log(tg_sum[0]);
            #pragma unroll
            for (int i = 0; i < 9; i++) {
                int a = i * 256 + (int)tid;
                if (a == hm_anc_a || a == jm_anc_a) {
                    elg[a] += lse_r0;
                    if (mks[i]) vals[i] = elg[a];
                }
            }
            threadgroup_barrier(mem_flags::mem_device);
        }
    }

    int act = act_all[b_orig];
    float local_max = -INFINITY;
    if (tid == 0) tg_act_val = -1e8f;
    threadgroup_barrier(mem_flags::mem_threadgroup);

    #pragma unroll
    for (int i = 0; i < 9; i++) {
        int a = i * 256 + (int)tid;
        if (mks[i]) local_max = max(local_max, vals[i]);
        if (a == act) tg_act_val = vals[i];
    }

    float smax = simd_max(local_max);
    if (lane == 0) tg_max[sid] = smax;
    threadgroup_barrier(mem_flags::mem_threadgroup);
    if (sid == 0) {
        float x = simd_max((lane < 8) ? tg_max[lane] : -INFINITY);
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
        float x = simd_sum((lane < 8) ? tg_sum[lane] : 0.0f);
        if (lane == 0) tg_sum[0] = x;
    }
    threadgroup_barrier(mem_flags::mem_threadgroup);
    float log_sum = log(tg_sum[0]);

    // Pass 3: the entropy H_full and sum p over the legal actions and, on a top-level row that lists moves, the real
    // (non-move) part: ent_r = -sum_R p lsm, s_r = sum_R p = 1 - p_M, the real count and the legal-move count.
    // H_eff = s_r * H_real(q) with q = p / s_r on R, and log q = lsm - log s_r, so H_eff = ent_r + s_r log s_r:
    // no second softmax over the real actions. s_r == 0 (every real p underflowed) gives H_eff = ent_r = 0;
    // a NaN logit makes s_r NaN and H_eff NaN.
    bool chk = !is_sub && mv_cnt > 0;
    float lsm_v[9];
    float p_v[9];
    uchar mke[9];
    float local_ent = 0.0f;
    float local_mp = 0.0f;
    float l_entr = 0.0f, l_sr = 0.0f, l_cntr = 0.0f, l_mvl = 0.0f;
    #pragma unroll
    for (int i = 0; i < 9; i++) {
        uchar me = is_sub ? 0 : mks[i];
        if (mks[i]) {
            float lsm = (vals[i] - max_v) - log_sum;
            float p = exp(lsm);
            lsm_v[i] = lsm;
            p_v[i] = p;
            local_ent -= p * lsm;
            local_mp += p;
            if (chk) {
                int a = i * 256 + (int)tid;
                for (int k = 0; k < mv_cnt; k++) {
                    if (tg_mva[k] == a) { me = 0; break; }
                }
                if (me) { l_entr -= p * lsm; l_sr += p; l_cntr += 1.0f; } else { l_mvl += 1.0f; }
            }
        }
        mke[i] = me;
    }
    float sent = simd_sum(local_ent);
    float smp  = simd_sum(local_mp);
    // tg_mw is free until write_logits_grad, which runs after the barrier that follows the loss block below.
    float r_entr = chk ? simd_sum(l_entr) : 0.0f;
    float r_sr   = chk ? simd_sum(l_sr)   : 0.0f;
    float r_cntr = chk ? simd_sum(l_cntr) : 0.0f;
    float r_mvl  = chk ? simd_sum(l_mvl)  : 0.0f;
    if (lane == 0) {
        tg_ent[sid] = sent; tg_mp[sid] = smp;
        tg_mw[sid][0] = r_entr; tg_mw[sid][1] = r_sr; tg_mw[sid][2] = r_cntr; tg_mw[sid][3] = r_mvl;
    }
    threadgroup_barrier(mem_flags::mem_threadgroup);
    if (sid == 0) {
        float x_ent = simd_sum((lane < 8) ? tg_ent[lane] : 0.0f);
        float x_mp  = simd_sum((lane < 8) ? tg_mp[lane]  : 0.0f);
        float x_e = 0.0f, x_s = 0.0f, x_c = 0.0f, x_m = 0.0f;
        if (chk) {
            x_e = simd_sum((lane < 8) ? tg_mw[lane][0] : 0.0f);
            x_s = simd_sum((lane < 8) ? tg_mw[lane][1] : 0.0f);
            x_c = simd_sum((lane < 8) ? tg_mw[lane][2] : 0.0f);
            x_m = simd_sum((lane < 8) ? tg_mw[lane][3] : 0.0f);
        }
        if (lane == 0) {
            tg_ent[0] = x_ent;
            tg_mp[0]  = x_mp;
            tg_mw[0][0] = x_e; tg_mw[0][1] = x_s; tg_mw[0][2] = x_c; tg_mw[0][3] = x_m;
        }
    }
    threadgroup_barrier(mem_flags::mem_threadgroup);

    // Entropy bonus: H_full without a listed move, 0 on a sub-step or a row with no legal real action, else H_eff
    // when a listed move is legal (jm_w) and H_real == H_full when none is.
    float H_full = tg_ent[0], sum_p = tg_mp[0];
    bool any_ent = any_legal;
    bool has_mv = false;
    float ent_r = 0.0f, s_r = 0.0f;
    if (is_sub) {
        any_ent = false;
    } else if (chk) {
        ent_r = tg_mw[0][0];
        s_r = tg_mw[0][1];
        any_ent = tg_mw[0][2] > 0.0f;
        has_mv = tg_mw[0][3] > 0.0f;
    }
    bool jm_w = has_mv && any_ent;
    float log_s = (s_r > 0.0f) ? log(s_r) : 0.0f;
    float H_eff = jm_w ? (ent_r + s_r * log_s) : 0.0f;
    float H_real = 0.0f, max_r = 0.0f, log_sum_r = 0.0f;
    if (jm_w && (jm_move_scale != 1.0f || move_prior_coef > 0.0f)) {
        float lmr = -INFINITY;
        #pragma unroll
        for (int i = 0; i < 9; i++) {
            if (mke[i]) lmr = max(lmr, vals[i]);
        }
        float smr = simd_max(lmr);
        if (lane == 0) tg_max[sid] = smr;
        threadgroup_barrier(mem_flags::mem_threadgroup);
        if (sid == 0) {
            float x = simd_max((lane < 8) ? tg_max[lane] : -INFINITY);
            if (lane == 0) tg_max[0] = x;
        }
        threadgroup_barrier(mem_flags::mem_threadgroup);
        max_r = tg_max[0];
        float lser = 0.0f;
        #pragma unroll
        for (int i = 0; i < 9; i++) {
            if (mke[i]) lser += exp(vals[i] - max_r);
        }
        float sser = simd_sum(lser);
        if (lane == 0) tg_sum[sid] = sser;
        threadgroup_barrier(mem_flags::mem_threadgroup);
        if (sid == 0) {
            float x = simd_sum((lane < 8) ? tg_sum[lane] : 0.0f);
            if (lane == 0) tg_sum[0] = x;
        }
        threadgroup_barrier(mem_flags::mem_threadgroup);
        log_sum_r = log(tg_sum[0]);
        if (jm_move_scale != 1.0f) {
            float lhr = 0.0f;
            #pragma unroll
            for (int i = 0; i < 9; i++) {
                if (mke[i]) {
                    float lsm_r = (vals[i] - max_r) - log_sum_r;
                    lhr -= exp(lsm_r) * lsm_r;
                }
            }
            float shr = simd_sum(lhr);
            if (lane == 0) tg_ent[sid] = shr;
            threadgroup_barrier(mem_flags::mem_threadgroup);
            if (sid == 0) {
                float x = simd_sum((lane < 8) ? tg_ent[lane] : 0.0f);
                if (lane == 0) tg_ent[0] = x;
            }
            threadgroup_barrier(mem_flags::mem_threadgroup);
            H_real = tg_ent[0];
        }
    }
    float H_out = (is_sub || (chk && !any_ent)) ? 0.0f : (jm_w ? H_eff : H_full);
    float H_loss = (is_sub || (chk && !any_ent)) ? 0.0f
                 : (jm_w ? ((jm_move_scale == 1.0f) ? H_eff : ((1.0f - jm_move_scale) * H_real + jm_move_scale * H_eff))
                         : H_full);
    bool leg_jm = (jm_ent_a >= 0 && mk[jm_ent_a]);
    bool leg_hm = (hm_ent_a >= 0 && mk[hm_ent_a]);
    float pi0_j = (jm_w && leg_jm && !(mv_rep_f & 1)) ? jm_prior : 0.0f;
    float pi0_h = (jm_w && leg_hm && !(mv_rep_f & 2)) ? hm_prior : 0.0f;
    float g_prior = (jm_w && move_prior_coef > 0.0f && (leg_jm || leg_hm)) ? (move_prior_coef / (float)B) : 0.0f;
    float d_prior_j = 0.0f, d_prior_h = 0.0f;
    if (jm_w && move_prior_coef > 0.0f && move_prior_mode == 1) {
        float lse_r = max_r + log_sum_r;
        if (leg_jm && jm_prior > 0.0f) {
            float dj = elg[jm_ent_a] - lse_r;
            if (mv_rep_f & 1) {
                d_prior_j = safe_sigmoid_f(dj);
            } else if (dj < log(jm_prior / (1.0f - jm_prior))) {
                d_prior_j = safe_sigmoid_f(dj) - jm_prior;
            }
        }
        if (leg_hm && hm_prior > 0.0f) {
            float dh = elg[hm_ent_a] - lse_r;
            if (mv_rep_f & 2) {
                d_prior_h = safe_sigmoid_f(dh);
            } else if (dh < log(hm_prior / (1.0f - hm_prior))) {
                d_prior_h = safe_sigmoid_f(dh) - hm_prior;
            }
        }
    }

    float g_sell = 0.0f, d_sell = 0.0f, max_s = 0.0f, log_sum_s = 0.0f, max_o = 0.0f, log_sum_o = 0.0f;
    float kl_sell = 0.0f;
    float sell_active = 0.0f;
    bool sell_elig = (!is_sub) && is_shop && (sell_prior_coef > 0.0f) && (sell_prior > 0.0f) && ((mv_rep_f & 4) != 0);
    if (sell_elig) {
        if (tid < 72) atomic_store_explicit(&tg_sell_bits[tid], 0u, memory_order_relaxed);
        threadgroup_barrier(mem_flags::mem_threadgroup);
        int sh_s = sh_offs[b], sh_e = sh_offs[b + 1];
        for (int r = sh_s + (int)tid; r < sh_e; r += 256) {
            if (sh_sell[r]) {
                int a = sh_a[r];
                atomic_fetch_or_explicit(&tg_sell_bits[a >> 5], 1u << (a & 31), memory_order_relaxed);
            }
        }
        threadgroup_barrier(mem_flags::mem_threadgroup);
        float lms = -INFINITY, lmo = -INFINITY;
        #pragma unroll
        for (int i = 0; i < 9; i++) {
            if (mke[i]) {
                int a = i * 256 + (int)tid;
                bool is_s = ((atomic_load_explicit(&tg_sell_bits[a >> 5], memory_order_relaxed) >> (a & 31)) & 1u) != 0u;
                if (is_s) lms = max(lms, vals[i]);
                else      lmo = max(lmo, vals[i]);
            }
        }
        float sms = simd_max(lms), smo = simd_max(lmo);
        if (lane == 0) { tg_max[sid] = sms; tg_sum[sid] = smo; }
        threadgroup_barrier(mem_flags::mem_threadgroup);
        if (sid == 0) {
            float xs = simd_max((lane < 8) ? tg_max[lane] : -INFINITY);
            float xo = simd_max((lane < 8) ? tg_sum[lane] : -INFINITY);
            if (lane == 0) { tg_max[0] = xs; tg_sum[0] = xo; }
        }
        threadgroup_barrier(mem_flags::mem_threadgroup);
        max_s = tg_max[0];
        max_o = tg_sum[0];
        if (isfinite(max_s) && isfinite(max_o)) {
            sell_active = 1.0f;
            float lses = 0.0f, lseo = 0.0f;
            #pragma unroll
            for (int i = 0; i < 9; i++) {
                if (mke[i]) {
                    int a = i * 256 + (int)tid;
                    bool is_s = ((atomic_load_explicit(&tg_sell_bits[a >> 5], memory_order_relaxed) >> (a & 31)) & 1u) != 0u;
                    if (is_s) lses += exp(vals[i] - max_s);
                    else      lseo += exp(vals[i] - max_o);
                }
            }
            float sses = simd_sum(lses), sseo = simd_sum(lseo);
            if (lane == 0) { tg_ent[sid] = sses; tg_mp[sid] = sseo; }
            threadgroup_barrier(mem_flags::mem_threadgroup);
            if (sid == 0) {
                float xs = simd_sum((lane < 8) ? tg_ent[lane] : 0.0f);
                float xo = simd_sum((lane < 8) ? tg_mp[lane]  : 0.0f);
                if (lane == 0) { tg_ent[0] = xs; tg_mp[0] = xo; }
            }
            threadgroup_barrier(mem_flags::mem_threadgroup);
            log_sum_s = log(tg_ent[0]);
            log_sum_o = log(tg_mp[0]);
            float delta_s = (max_s + log_sum_s) - (max_o + log_sum_o);
            if (delta_s < log(sell_prior / (1.0f - sell_prior))) {
                g_sell = sell_prior_coef / (float)B;
                d_sell = safe_sigmoid_f(delta_s) - sell_prior;
                if (tid == 0) {
                    float h_s = -(sell_prior * log(sell_prior) + (1.0f - sell_prior) * log(1.0f - sell_prior));
                    kl_sell = sell_prior * safe_softplus_f(-delta_s) + (1.0f - sell_prior) * safe_softplus_f(delta_s) - h_s;
                }
            }
        }
    }

    if (tid == 0) {
        float kl_prior = 0.0f;
        if (jm_w && move_prior_coef > 0.0f && (leg_jm || leg_hm)) {
            if (move_prior_mode == 1) {
                float lse_r = max_r + log_sum_r;
                if (leg_jm && jm_prior > 0.0f) {
                    float dj = elg[jm_ent_a] - lse_r;
                    if (mv_rep_f & 1) {
                        kl_prior += safe_softplus_f(dj);
                    } else if (dj < log(jm_prior / (1.0f - jm_prior))) {
                        float h_j = -(jm_prior * log(jm_prior) + (1.0f - jm_prior) * log(1.0f - jm_prior));
                        kl_prior += jm_prior * safe_softplus_f(-dj) + (1.0f - jm_prior) * safe_softplus_f(dj) - h_j;
                    }
                }
                if (leg_hm && hm_prior > 0.0f) {
                    float dh = elg[hm_ent_a] - lse_r;
                    if (mv_rep_f & 2) {
                        kl_prior += safe_softplus_f(dh);
                    } else if (dh < log(hm_prior / (1.0f - hm_prior))) {
                        float h_h = -(hm_prior * log(hm_prior) + (1.0f - hm_prior) * log(1.0f - hm_prior));
                        kl_prior += hm_prior * safe_softplus_f(-dh) + (1.0f - hm_prior) * safe_softplus_f(dh) - h_h;
                    }
                }
            } else {
                float pi0_r = 1.0f - pi0_j - pi0_h;
                float lse_leg = max_v + log_sum;
                float log_r = (max_r + log_sum_r) - lse_leg;
                float log_pj = (pi0_j > 0.0f) ? ((elg[jm_ent_a] - max_v) - log_sum) : 0.0f;
                float log_ph = (pi0_h > 0.0f) ? ((elg[hm_ent_a] - max_v) - log_sum) : 0.0f;
                float h_pi0 = -(pi0_r * log(pi0_r)
                              + ((pi0_j > 0.0f) ? pi0_j * log(pi0_j) : 0.0f)
                              + ((pi0_h > 0.0f) ? pi0_h * log(pi0_h) : 0.0f));
                float ce = -(pi0_r * log_r + pi0_j * log_pj + pi0_h * log_ph);
                kl_prior = ce - h_pi0;
            }
        }
        if (move_prior_coef > 0.0f) prior_kl_rows[b] = kl_prior;
        if (sell_prior_coef > 0.0f) {
            prior_kl_rows[(uint)B + b] = kl_sell;
            prior_kl_rows[(uint)(2 * B) + b] = sell_active;
        }
        float lp = (tg_act_val - max_v) - log_sum;
        if (!fused) {
            out_ent[b] = H_out;
            out_lse[2 * b] = max_v;
            out_lse[2 * b + 1] = log_sum;
        }
        float log_ratio = lp - olp_all[b_orig];
        float ratio = exp(log_ratio);
        float adv = (adv_all[b_orig] - adv_stat[0]) * adv_stat[1];
        float lo = 1.0f - clip_rng;
        float hi = 1.0f + clip_rng;
        float s1 = adv * ratio;
        float rc = clamp(ratio, lo, hi);
        float s2 = adv * rc;
        float dc = (ratio > lo && ratio < hi) ? 1.0f : 0.0f;
        float w1 = (s1 < s2) ? 1.0f : ((s1 == s2) ? 0.5f : 0.0f);
        float w2 = (s2 < s1) ? 1.0f : ((s1 == s2) ? 0.5f : 0.0f);
        // The clipped branch has a zero subgradient, even if the ratio overflows.
        // Keep NaN ratios visible so the gradient guard can skip the Adam step.
        float g_mult = w1 + w2 * dc;
        tg_glp = (g_mult == 0.0f && !isnan(ratio)) ? 0.0f : (-(1.0f / (float)B) * g_mult * adv * ratio);
        if (!fused) out_glp[b] = tg_glp;
        bool bad = isnan(ratio) || isnan(s1) || isnan(s2);
        mb_rows[4 * b + 0] = bad ? NAN : -min(s1, s2);
        mb_rows[4 * b + 1] = -H_loss;
        mb_rows[4 * b + 2] = bad ? NAN : ((fabs(ratio - 1.0f) > clip_rng) ? 1.0f : 0.0f);
        mb_rows[4 * b + 3] = (ratio - 1.0f) - log_ratio;
    }
    threadgroup_barrier(mem_flags::mem_threadgroup);

    if (!fused) return;
    device float* gblg = g_base_lg + (size_t)b * A_DIM;
    device float* gso = hrow >= 0 ? g_slot_out + (size_t)hrow * N_SLOTS : nullptr;
    float g_lp = tg_glp;
    float g_ent_eff = any_ent ? g_ent_val : 0.0f;
    write_logits_grad(p_v, lsm_v, mks, mke, mn, elg, mk, sh_offs, sh_a, sh_sell, mv_offs, mv_a,
                      gblg, gso, g_z_shop, g_z_move, part_gmw, tg_mw, tg_mva, mv_cnt,
                      max_v, log_sum, H_out, sum_p, log_s, s_r, H_real, max_r, log_sum_r, jm_move_scale,
                      g_lp, g_ent_eff, jm_w, hm_ent_a, jm_ent_a, hm_anc_a, jm_anc_a, g_prior, pi0_j, pi0_h,
                      move_prior_mode, d_prior_j, d_prior_h,
                      g_sell, d_sell, max_s, log_sum_s, max_o, log_sum_o,
                      act, hrow, is_sub, is_shop, b, tid, lane, sid);
}

kernel void fused_logits_cat_ppo_fwd(
    device const float* base_lg   [[buffer(0)]],  // (B, 2304) without act_b!
    device const float* act_b     [[buffer(1)]],  // (2304,)
    device const float* menu_all  [[buffer(2)]],  // (Total, 436, 5)
    device const float* menu_w    [[buffer(3)]],  // (5,)
    device const float* slot_out  [[buffer(4)]],  // (n_h, 436) or dummy
    device const int*   hand_row  [[buffer(5)]],  // (B,) -1 or 0..n_h-1
    device const uchar* shop_all  [[buffer(6)]],  // (Total,)
    device const int*   sh_offs   [[buffer(7)]],  // (B+1,)
    device const int*   sh_a      [[buffer(8)]],  // (n_s,) or dummy
    device const float* z_shop    [[buffer(9)]],  // (n_s,) or dummy
    device const uchar* masks_all [[buffer(10)]], // (Total, 2304)
    device const int*   bi        [[buffer(11)]], // (B,)
    device const int*   act_all   [[buffer(12)]], // (Total,)
    device const float* olp_all   [[buffer(13)]], // (Total,)
    device const float* adv_all   [[buffer(14)]], // (Total,)
    device const float* adv_stat  [[buffer(15)]], // [mean, inv_std]
    device float*       eff_lg    [[buffer(16)]], // (B, 2304)
    device float*       out_lse   [[buffer(17)]], // (B, 2)
    device float*       out_ent   [[buffer(18)]], // (B,)
    device float*       out_glp   [[buffer(19)]], // (B,)
    device float*       mb_rows   [[buffer(20)]], // (B, 4): [pg_loss_i, ent_i, clip_i, kl_i]
    constant LogitsPpoParams& prm [[buffer(21)]],
    device const uchar* sub_all   [[buffer(22)]], // (Total,)
    device const int*   mv_offs   [[buffer(23)]], // (B+1,)
    device const int*   mv_a      [[buffer(24)]], // (n_m,) or dummy
    device const float* z_move    [[buffer(25)]], // (n_m,) or dummy
    device const int*   mv_meta_all [[buffer(26)]], // (Total, 3): [hm_ent_a, jm_ent_a, rep_flags]
    device float*       prior_kl_rows [[buffer(27)]], // (2*B,) or dummy
    device const uchar* sh_sell   [[buffer(28)]], // (n_s,) or dummy
    uint b    [[threadgroup_position_in_grid]],
    uint tid  [[thread_index_in_threadgroup]],
    uint lane [[thread_index_in_simdgroup]],
    uint sid  [[simdgroup_index_in_threadgroup]])
{
    threadgroup float tg_act_val, tg_max[8], tg_sum[8], tg_ent[8], tg_mp[8], tg_glp, tg_mw[8][5];
    threadgroup int tg_mva[64];
    threadgroup atomic_uint tg_sell_bits[72];
    logits_ppo<false>(base_lg, act_b, menu_all, menu_w, slot_out, hand_row,
                     shop_all, sh_offs, sh_a, sh_sell, z_shop,
                     sub_all, mv_offs, mv_a, z_move, mv_meta_all, prior_kl_rows,
                     masks_all, bi, act_all,
                     olp_all, adv_all, adv_stat, eff_lg, mb_rows,
                     out_lse, out_ent, out_glp, nullptr, nullptr, nullptr, nullptr, nullptr,
                     prm.B, prm.clip_rng, 0.0f, prm.jm_move_scale, prm.has_hmove_anchor, prm.has_jmove_anchor,
                     prm.move_prior_coef, prm.jm_prior, prm.hm_prior, prm.move_prior_mode,
                     prm.sell_prior_coef, prm.sell_prior, b, tid, lane, sid,
                     tg_act_val, tg_max, tg_sum, tg_ent, tg_mp, tg_glp, tg_mw, tg_mva, tg_sell_bits);
}

// Compacted + zero-skip shop PPO logits kernel (shared by check_kl=0 fused and check_kl=1 separate paths -> 0.0 ULP identical!).
template <bool fused>
inline void logits_ppo_compact_impl(
    device const float* base_lg,
    device const float* act_b,
    device const float* menu_all,
    device const float* menu_w,
    device const float* slot_out,
    device const int*   hand_row,
    device const uchar* shop_all,
    device const int*   sh_offs,
    device const int*   sh_a,
    device const float* z_shop,
    device const uchar* masks_all,
    device const int*   bi,
    device const int*   act_all,
    device const float* olp_all,
    device const float* adv_all,
    device const float* adv_stat,
    device float*       eff_lg,
    device float*       mb_rows,
    device float*       out_lse,
    device float*       out_ent,
    device float*       out_glp,
    device float*       g_base_lg,
    device float*       g_slot_out,
    device float*       g_z_shop,
    device float*       part_gmw,
    device const int*   nonshop_row,
    int B, float clip_rng, float g_ent_val,
    uint b, uint tid, uint lane, uint sid,
    threadgroup float& tg_act_val, threadgroup float* tg_max, threadgroup float* tg_sum,
    threadgroup float* tg_ent, threadgroup float* tg_mp, threadgroup float& tg_glp,
    threadgroup float (*tg_mw)[5], threadgroup int* tg_nleg, threadgroup int* tg_nsh_leg)
{
    int b_orig = bi[b];
    const device uchar* mk = masks_all + (size_t)b_orig * A_DIM;
    uchar is_shop = shop_all[b_orig];
    int hrow = hand_row[b];
    int act = act_all[b_orig];

    if (!is_shop) {
        int ns_row = nonshop_row[b];
        const device float* blg = base_lg + (size_t)ns_row * A_DIM;
        device float* elg = (!fused) ? (eff_lg + (size_t)ns_row * A_DIM) : nullptr;
        float mw0 = menu_w[0], mw1 = menu_w[1], mw2 = menu_w[2], mw3 = menu_w[3], mw4 = menu_w[4];
        const device float* mn = menu_all + (size_t)b_orig * N_SLOTS * 5;
        const device float* so = (hrow >= 0) ? (slot_out + (size_t)hrow * N_SLOTS) : nullptr;

        float vals[9];
        uchar mks[9];
        float local_max = -INFINITY;
        if (tid == 0) tg_act_val = -1e8f;
        threadgroup_barrier(mem_flags::mem_threadgroup);

        #pragma unroll
        for (int i = 0; i < 9; i++) {
            int a = i * 256 + (int)tid;
            float v = blg[a] + act_b[a];
            if (a < N_SLOTS) {
                const device float* mna = mn + a * 5;
                v += mw0 * mna[0] + mw1 * mna[1] + mw2 * mna[2] + mw3 * mna[3] + mw4 * mna[4];
                if (hrow >= 0) v += so[a];
            }
            if (!fused) elg[a] = v;
            uchar m = mk[a];
            mks[i] = m;
            float fv = m ? v : -1e8f;
            vals[i] = fv;
            if (m) local_max = max(local_max, fv);
            if (a == act) tg_act_val = fv;
        }

        float smax = simd_max(local_max);
        if (lane == 0) tg_max[sid] = smax;
        threadgroup_barrier(mem_flags::mem_threadgroup);
        if (sid == 0) {
            float x = simd_max((lane < 8) ? tg_max[lane] : -INFINITY);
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
            float x = simd_sum((lane < 8) ? tg_sum[lane] : 0.0f);
            if (lane == 0) tg_sum[0] = x;
        }
        threadgroup_barrier(mem_flags::mem_threadgroup);
        float log_sum = log(tg_sum[0]);

        float lsm_v[9];
        float p_v[9];
        float local_ent = 0.0f;
        float local_mp = 0.0f;
        #pragma unroll
        for (int i = 0; i < 9; i++) {
            if (mks[i]) {
                float lsm = (vals[i] - max_v) - log_sum;
                float p = exp(lsm);
                lsm_v[i] = lsm;
                p_v[i] = p;
                local_ent -= p * lsm;
                local_mp += p;
            }
        }
        float sent = simd_sum(local_ent);
        float smp  = simd_sum(local_mp);
        if (lane == 0) { tg_ent[sid] = sent; tg_mp[sid] = smp; }
        threadgroup_barrier(mem_flags::mem_threadgroup);
        if (sid == 0) {
            float x_ent = simd_sum((lane < 8) ? tg_ent[lane] : 0.0f);
            float x_mp  = simd_sum((lane < 8) ? tg_mp[lane]  : 0.0f);
            if (lane == 0) {
                tg_ent[0] = x_ent;
                tg_mp[0]  = x_mp;
                float lp = (tg_act_val - max_v) - log_sum;
                if (!fused) {
                    out_ent[b] = x_ent;
                    out_lse[2 * b] = max_v;
                    out_lse[2 * b + 1] = log_sum;
                }
                float log_ratio = lp - olp_all[b_orig];
                float ratio = exp(log_ratio);
                float adv = (adv_all[b_orig] - adv_stat[0]) * adv_stat[1];
                float lo = 1.0f - clip_rng;
                float hi = 1.0f + clip_rng;
                float s1 = adv * ratio;
                float rc = clamp(ratio, lo, hi);
                float s2 = adv * rc;
                float dc = (ratio > lo && ratio < hi) ? 1.0f : 0.0f;
                float w1 = (s1 < s2) ? 1.0f : ((s1 == s2) ? 0.5f : 0.0f);
                float w2 = (s2 < s1) ? 1.0f : ((s1 == s2) ? 0.5f : 0.0f);
                float g_mult = w1 + w2 * dc;
                tg_glp = (g_mult == 0.0f && !isnan(ratio)) ? 0.0f : (-(1.0f / (float)B) * g_mult * adv * ratio);
                if (!fused) out_glp[b] = tg_glp;
                bool bad = isnan(ratio) || isnan(s1) || isnan(s2);
                mb_rows[4 * b + 0] = bad ? NAN : -min(s1, s2);
                mb_rows[4 * b + 1] = -x_ent;
                mb_rows[4 * b + 2] = bad ? NAN : ((fabs(ratio - 1.0f) > clip_rng) ? 1.0f : 0.0f);
                mb_rows[4 * b + 3] = (ratio - 1.0f) - log_ratio;
            }
        }
        threadgroup_barrier(mem_flags::mem_threadgroup);
        if (!fused) return;

        device float* gblg = g_base_lg + (size_t)ns_row * A_DIM;
        device float* gso = (hrow >= 0) ? (g_slot_out + (size_t)hrow * N_SLOTS) : nullptr;
        float H = tg_ent[0];
        float sum_mp = tg_mp[0];
        float g_lp = tg_glp;
        float g_ent = g_ent_val;
        float l_gmw[5] = {0,0,0,0,0};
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
        for (int k = 0; k < 5; k++) {
            float sk = simd_sum(l_gmw[k]);
            if (lane == 0) tg_mw[sid][k] = sk;
        }
        threadgroup_barrier(mem_flags::mem_threadgroup);
        if (sid == 0 && lane < 5) {
            float s = 0.0f;
            for (int r = 0; r < 8; r++) s += tg_mw[r][lane];
            part_gmw[(size_t)ns_row * 5 + lane] = s;
        }
        return;
    }

    // Shop decision zero-skip path: NEVER touches eff_lg, g_base_lg, or part_gmw!
    int s = sh_offs[b], e = sh_offs[b + 1];
    int n_sh_rows = e - s;
    int local_n_leg = 0;
    #pragma unroll
    for (int i = 0; i < 9; i++) {
        int a = i * 256 + (int)tid;
        local_n_leg += (mk[a] != 0) ? 1 : 0;
    }

    float z0 = 0.0f;
    uchar m0 = 0;
    int a0 = -1;
    float local_max = -INFINITY;
    int local_n_sh_leg = 0;
    if (tid == 0) tg_act_val = -1e8f;
    threadgroup_barrier(mem_flags::mem_threadgroup);

    for (int r = s + (int)tid; r < e; r += 256) {
        int a = sh_a[r];
        uchar m = mk[a];
        float zv = z_shop[r];
        if (r == s + (int)tid) { a0 = a; m0 = m; z0 = zv; }
        if (m) {
            local_max = max(local_max, zv);
            local_n_sh_leg++;
        }
        if (a == act) tg_act_val = m ? zv : -1e8f;
    }

    float smax = simd_max(local_max);
    int snl = simd_sum(local_n_leg);
    int snsh = simd_sum(local_n_sh_leg);
    if (lane == 0) { tg_max[sid] = smax; tg_nleg[sid] = snl; tg_nsh_leg[sid] = snsh; }
    threadgroup_barrier(mem_flags::mem_threadgroup);
    if (sid == 0) {
        float x = simd_max((lane < 8) ? tg_max[lane] : -INFINITY);
        int tl = simd_sum((lane < 8) ? tg_nleg[lane] : 0);
        int tsh = simd_sum((lane < 8) ? tg_nsh_leg[lane] : 0);
        if (lane == 0) {
            int n_neg = tl - tsh;
            tg_max[0] = (n_neg > 0) ? max(x, -1e8f) : x;
            tg_nleg[0] = n_neg;
            tg_nsh_leg[0] = tl;
        }
    }
    threadgroup_barrier(mem_flags::mem_threadgroup);
    float max_v = tg_max[0];
    int n_neg_leg = tg_nleg[0];
    int total_leg = tg_nsh_leg[0];
    if (total_leg == 0 || !isfinite(max_v)) max_v = -1e8f;

    float local_se = 0.0f;
    if (total_leg == 0) {
        if (tid == 0) local_se = (float)A_DIM;
    } else {
        if (n_sh_rows <= 256) {
            if ((int)tid < n_sh_rows && m0) local_se += exp(z0 - max_v);
        } else {
            for (int r = s + (int)tid; r < e; r += 256) {
                if (mk[sh_a[r]]) local_se += exp(z_shop[r] - max_v);
            }
        }
        if (tid == 0 && n_neg_leg > 0) {
            local_se += (float)n_neg_leg * exp(-1e8f - max_v);
        }
    }
    float sse = simd_sum(local_se);
    if (lane == 0) tg_sum[sid] = sse;
    threadgroup_barrier(mem_flags::mem_threadgroup);
    if (sid == 0) {
        float x = simd_sum((lane < 8) ? tg_sum[lane] : 0.0f);
        if (lane == 0) tg_sum[0] = x;
    }
    threadgroup_barrier(mem_flags::mem_threadgroup);
    float log_sum = log(tg_sum[0]);

    float lsm0 = 0.0f, p0 = 0.0f;
    float local_ent = 0.0f, local_mp = 0.0f;
    if (n_sh_rows <= 256) {
        if ((int)tid < n_sh_rows && m0) {
            lsm0 = (z0 - max_v) - log_sum;
            p0 = exp(lsm0);
            local_ent -= p0 * lsm0;
            local_mp += p0;
        }
    } else {
        for (int r = s + (int)tid; r < e; r += 256) {
            if (mk[sh_a[r]]) {
                float lsm = (z_shop[r] - max_v) - log_sum;
                float p = exp(lsm);
                local_ent -= p * lsm;
                local_mp += p;
            }
        }
    }
    if (tid == 0 && n_neg_leg > 0) {
        float lsm_n = (-1e8f - max_v) - log_sum;
        float p_n = exp(lsm_n);
        local_ent -= (float)n_neg_leg * p_n * lsm_n;
        local_mp += (float)n_neg_leg * p_n;
    }
    float sent = simd_sum(local_ent);
    float smp  = simd_sum(local_mp);
    if (lane == 0) { tg_ent[sid] = sent; tg_mp[sid] = smp; }
    threadgroup_barrier(mem_flags::mem_threadgroup);
    if (sid == 0) {
        float x_ent = simd_sum((lane < 8) ? tg_ent[lane] : 0.0f);
        float x_mp  = simd_sum((lane < 8) ? tg_mp[lane]  : 0.0f);
        if (lane == 0) {
            tg_ent[0] = x_ent;
            tg_mp[0]  = x_mp;
            float lp = (tg_act_val - max_v) - log_sum;
            if (!fused) {
                out_ent[b] = x_ent;
                out_lse[2 * b] = max_v;
                out_lse[2 * b + 1] = log_sum;
            }
            float log_ratio = lp - olp_all[b_orig];
            float ratio = exp(log_ratio);
            float adv = (adv_all[b_orig] - adv_stat[0]) * adv_stat[1];
            float lo = 1.0f - clip_rng;
            float hi = 1.0f + clip_rng;
            float s1 = adv * ratio;
            float rc = clamp(ratio, lo, hi);
            float s2 = adv * rc;
            float dc = (ratio > lo && ratio < hi) ? 1.0f : 0.0f;
            float w1 = (s1 < s2) ? 1.0f : ((s1 == s2) ? 0.5f : 0.0f);
            float w2 = (s2 < s1) ? 1.0f : ((s1 == s2) ? 0.5f : 0.0f);
            float g_mult = w1 + w2 * dc;
            tg_glp = (g_mult == 0.0f && !isnan(ratio)) ? 0.0f : (-(1.0f / (float)B) * g_mult * adv * ratio);
            if (!fused) out_glp[b] = tg_glp;
            bool bad = isnan(ratio) || isnan(s1) || isnan(s2);
            mb_rows[4 * b + 0] = bad ? NAN : -min(s1, s2);
            mb_rows[4 * b + 1] = -x_ent;
            mb_rows[4 * b + 2] = bad ? NAN : ((fabs(ratio - 1.0f) > clip_rng) ? 1.0f : 0.0f);
            mb_rows[4 * b + 3] = (ratio - 1.0f) - log_ratio;
        }
    }
    threadgroup_barrier(mem_flags::mem_threadgroup);
    if (!fused) return;

    if (hrow >= 0) {
        device float* gso = g_slot_out + (size_t)hrow * N_SLOTS;
        for (int a = (int)tid; a < N_SLOTS; a += 256) gso[a] = 0.0f;
    }
    float H = tg_ent[0];
    float sum_mp = tg_mp[0];
    float g_lp = tg_glp;
    float g_ent = g_ent_val;
    if (n_sh_rows <= 256) {
        if ((int)tid < n_sh_rows) {
            float gl = 0.0f;
            if (m0) {
                float d_lp = ((a0 == act) ? 1.0f : 0.0f) - p0;
                float d_ent = -p0 * ((lsm0 + 1.0f) + H - sum_mp);
                gl = g_lp * d_lp + g_ent * d_ent;
            }
            g_z_shop[s + (int)tid] = gl;
        }
    } else {
        for (int r = s + (int)tid; r < e; r += 256) {
            int a = sh_a[r];
            float gl = 0.0f;
            if (mk[a]) {
                float lsm = (z_shop[r] - max_v) - log_sum;
                float p = exp(lsm);
                float d_lp = ((a == act) ? 1.0f : 0.0f) - p;
                float d_ent = -p * ((lsm + 1.0f) + H - sum_mp);
                gl = g_lp * d_lp + g_ent * d_ent;
            }
            g_z_shop[r] = gl;
        }
    }
}

kernel void fused_logits_cat_ppo_fwd_compact(
    device const float* base_lg     [[buffer(0)]],
    device const float* act_b       [[buffer(1)]],
    device const float* menu_all    [[buffer(2)]],
    device const float* menu_w      [[buffer(3)]],
    device const float* slot_out    [[buffer(4)]],
    device const int*   hand_row    [[buffer(5)]],
    device const uchar* shop_all    [[buffer(6)]],
    device const int*   sh_offs     [[buffer(7)]],
    device const int*   sh_a        [[buffer(8)]],
    device const float* z_shop      [[buffer(9)]],
    device const uchar* masks_all   [[buffer(10)]],
    device const int*   bi          [[buffer(11)]],
    device const int*   act_all     [[buffer(12)]],
    device const float* olp_all     [[buffer(13)]],
    device const float* adv_all     [[buffer(14)]],
    device const float* adv_stat    [[buffer(15)]],
    device float*       eff_lg      [[buffer(16)]],
    device float*       out_lse     [[buffer(17)]],
    device float*       out_ent     [[buffer(18)]],
    device float*       out_glp     [[buffer(19)]],
    device float*       mb_rows     [[buffer(20)]],
    constant int&       B           [[buffer(21)]],
    constant float&     clip_rng    [[buffer(22)]],
    device const int*   nonshop_row [[buffer(23)]],
    uint b    [[threadgroup_position_in_grid]],
    uint tid  [[thread_index_in_threadgroup]],
    uint lane [[thread_index_in_simdgroup]],
    uint sid  [[simdgroup_index_in_threadgroup]])
{
    threadgroup float tg_act_val, tg_max[8], tg_sum[8], tg_ent[8], tg_mp[8], tg_glp, tg_mw[8][5];
    threadgroup int tg_nleg[8], tg_nsh_leg[8];
    logits_ppo_compact_impl<false>(
        base_lg, act_b, menu_all, menu_w, slot_out, hand_row, shop_all, sh_offs, sh_a, z_shop,
        masks_all, bi, act_all, olp_all, adv_all, adv_stat, eff_lg, mb_rows,
        out_lse, out_ent, out_glp, nullptr, nullptr, nullptr, nullptr, nonshop_row,
        B, clip_rng, 0.0f, b, tid, lane, sid,
        tg_act_val, tg_max, tg_sum, tg_ent, tg_mp, tg_glp, tg_mw, tg_nleg, tg_nsh_leg);
}

kernel void fused_logits_cat_ppo_fwd_bwd(
    device const float* base_lg    [[buffer(0)]],
    device const float* act_b      [[buffer(1)]],
    device const float* menu_all   [[buffer(2)]],
    device const float* menu_w     [[buffer(3)]],
    device const float* slot_out   [[buffer(4)]],
    device const int*   hand_row   [[buffer(5)]],
    device const uchar* shop_all   [[buffer(6)]],
    device const int*   sh_offs    [[buffer(7)]],
    device const int*   sh_a       [[buffer(8)]],
    device const float* z_shop     [[buffer(9)]],
    device const uchar* masks_all  [[buffer(10)]],
    device const int*   bi         [[buffer(11)]],
    device const int*   act_all    [[buffer(12)]],
    device const float* olp_all    [[buffer(13)]],
    device const float* adv_all    [[buffer(14)]],
    device const float* adv_stat   [[buffer(15)]],
    device float*       eff_lg     [[buffer(16)]],
    device float*       mb_rows    [[buffer(17)]],
    device float*       g_base_lg  [[buffer(18)]],
    device float*       g_slot_out [[buffer(19)]],
    device float*       g_z_shop   [[buffer(20)]],
    device float*       part_gmw   [[buffer(21)]],
    constant LogitsPpoParams& prm  [[buffer(22)]],
    device const uchar* sub_all    [[buffer(23)]],
    device const int*   mv_offs    [[buffer(24)]],
    device const int*   mv_a       [[buffer(25)]],
    device const float* z_move     [[buffer(26)]],
    device float*       g_z_move   [[buffer(27)]],
    device const int*   mv_meta_all   [[buffer(28)]],
    device float*       prior_kl_rows [[buffer(29)]],
    device const uchar* sh_sell       [[buffer(30)]],
    uint b    [[threadgroup_position_in_grid]],
    uint tid  [[thread_index_in_threadgroup]],
    uint lane [[thread_index_in_simdgroup]],
    uint sid  [[simdgroup_index_in_threadgroup]])
{
    threadgroup float tg_act_val, tg_max[8], tg_sum[8], tg_ent[8], tg_mp[8], tg_glp, tg_mw[8][5];
    threadgroup int tg_mva[64];
    threadgroup atomic_uint tg_sell_bits[72];
    logits_ppo<true>(base_lg, act_b, menu_all, menu_w, slot_out, hand_row,
                     shop_all, sh_offs, sh_a, sh_sell, z_shop,
                     sub_all, mv_offs, mv_a, z_move, mv_meta_all, prior_kl_rows,
                     masks_all, bi, act_all,
                     olp_all, adv_all, adv_stat, eff_lg, mb_rows,
                     nullptr, nullptr, nullptr, g_base_lg, g_slot_out, g_z_shop, g_z_move, part_gmw,
                     prm.B, prm.clip_rng, prm.g_ent_val, prm.jm_move_scale, prm.has_hmove_anchor, prm.has_jmove_anchor,
                     prm.move_prior_coef, prm.jm_prior, prm.hm_prior, prm.move_prior_mode,
                     prm.sell_prior_coef, prm.sell_prior, b, tid, lane, sid,
                     tg_act_val, tg_max, tg_sum, tg_ent, tg_mp, tg_glp, tg_mw, tg_mva, tg_sell_bits);
}

kernel void fused_logits_cat_ppo_bwd_compact(
    device const float* eff_lg      [[buffer(0)]],  // (n_nonshop, 2304) compacted
    device const float* menu_all    [[buffer(1)]],
    device const int*   hand_row    [[buffer(2)]],
    device const uchar* shop_all    [[buffer(3)]],
    device const int*   sh_offs     [[buffer(4)]],
    device const int*   sh_a        [[buffer(5)]],
    device const uchar* masks_all   [[buffer(6)]],
    device const int*   bi          [[buffer(7)]],
    device const int*   act_all     [[buffer(8)]],
    device const float* lse_in      [[buffer(9)]],
    device const float* ent_in      [[buffer(10)]],
    device const float* g_lp_in     [[buffer(11)]],
    device float*       g_base_lg   [[buffer(12)]], // (n_nonshop, 2304) compacted
    device float*       g_slot_out  [[buffer(13)]],
    device float*       g_z_shop    [[buffer(14)]],
    device float*       part_gmw    [[buffer(15)]], // (n_nonshop, 5) compacted
    constant float&     g_ent_val   [[buffer(16)]],
    device const int*   nonshop_row [[buffer(17)]],
    device const float* z_shop      [[buffer(18)]],
    uint b    [[threadgroup_position_in_grid]],
    uint tid  [[thread_index_in_threadgroup]],
    uint lane [[thread_index_in_simdgroup]],
    uint sid  [[simdgroup_index_in_threadgroup]])
{
    int b_orig = bi[b];
    const device uchar* mk = masks_all + (size_t)b_orig * A_DIM;
    uchar is_shop = shop_all[b_orig];
    int hrow = hand_row[b];
    int act = act_all[b_orig];
    float max_v = lse_in[2 * b + 0];
    float log_sum = lse_in[2 * b + 1];
    float H = ent_in[b];
    float g_lp = g_lp_in[b];
    float g_ent = g_ent_val;
    threadgroup float tg_red[8];

    if (!is_shop) {
        int ns_row = nonshop_row[b];
        const device float* elg = eff_lg + (size_t)ns_row * A_DIM;
        device float* gblg = g_base_lg + (size_t)ns_row * A_DIM;
        const device float* mn = menu_all + (size_t)b_orig * N_SLOTS * 5;
        device float* gso = (hrow >= 0) ? (g_slot_out + (size_t)hrow * N_SLOTS) : nullptr;

        float lsm_v[9], p_v[9];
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
        float smp = simd_sum(local_mp);
        if (lane == 0) tg_red[sid] = smp;
        threadgroup_barrier(mem_flags::mem_threadgroup);
        if (sid == 0) {
            float x = simd_sum((lane < 8) ? tg_red[lane] : 0.0f);
            if (lane == 0) tg_red[0] = x;
        }
        threadgroup_barrier(mem_flags::mem_threadgroup);
        float sum_mp = tg_red[0];

        float l_gmw[5] = {0,0,0,0,0};
        threadgroup float tg_mw[8][5];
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
        for (int k = 0; k < 5; k++) {
            float sk = simd_sum(l_gmw[k]);
            if (lane == 0) tg_mw[sid][k] = sk;
        }
        threadgroup_barrier(mem_flags::mem_threadgroup);
        if (sid == 0 && lane < 5) {
            float s = 0.0f;
            for (int r = 0; r < 8; r++) s += tg_mw[r][lane];
            part_gmw[(size_t)ns_row * 5 + lane] = s;
        }
        return;
    }

    // Shop decision backward (matches logits_ppo_compact_impl<true> 0.0 ULP!)
    int s = sh_offs[b], e = sh_offs[b + 1];
    int n_sh_rows = e - s;
    int local_n_leg = 0;
    #pragma unroll
    for (int i = 0; i < 9; i++) local_n_leg += (mk[i * 256 + (int)tid] != 0) ? 1 : 0;
    float lsm0 = 0.0f, p0 = 0.0f;
    uchar m0 = 0;
    int a0 = -1;
    int local_n_sh_leg = 0;
    float local_mp = 0.0f;
    for (int r = s + (int)tid; r < e; r += 256) {
        int a = sh_a[r];
        uchar m = mk[a];
        float lsm = 0.0f, p = 0.0f;
        if (m) {
            local_n_sh_leg++;
            lsm = (z_shop[r] - max_v) - log_sum;
            p = exp(lsm);
            local_mp += p;
        }
        if (r == s + (int)tid) { a0 = a; m0 = m; lsm0 = lsm; p0 = p; }
    }
    threadgroup int tg_nl[8], tg_nsh[8];
    int snl = simd_sum(local_n_leg), snsh = simd_sum(local_n_sh_leg);
    float smp = simd_sum(local_mp);
    if (lane == 0) { tg_nl[sid] = snl; tg_nsh[sid] = snsh; tg_red[sid] = smp; }
    threadgroup_barrier(mem_flags::mem_threadgroup);
    if (sid == 0) {
        int tl = simd_sum((lane < 8) ? tg_nl[lane] : 0);
        int tsh = simd_sum((lane < 8) ? tg_nsh[lane] : 0);
        float x = simd_sum((lane < 8) ? tg_red[lane] : 0.0f);
        if (lane == 0) {
            int n_neg = tl - tsh;
            if (n_neg > 0) x += (float)n_neg * exp((-1e8f - max_v) - log_sum);
            tg_red[0] = x;
        }
    }
    threadgroup_barrier(mem_flags::mem_threadgroup);
    float sum_mp = tg_red[0];

    if (hrow >= 0) {
        device float* gso = g_slot_out + (size_t)hrow * N_SLOTS;
        for (int a = (int)tid; a < N_SLOTS; a += 256) gso[a] = 0.0f;
    }
    if (n_sh_rows <= 256) {
        if ((int)tid < n_sh_rows) {
            float gl = 0.0f;
            if (m0) {
                float d_lp = ((a0 == act) ? 1.0f : 0.0f) - p0;
                float d_ent = -p0 * ((lsm0 + 1.0f) + H - sum_mp);
                gl = g_lp * d_lp + g_ent * d_ent;
            }
            g_z_shop[s + (int)tid] = gl;
        }
    } else {
        for (int r = s + (int)tid; r < e; r += 256) {
            int a = sh_a[r];
            float gl = 0.0f;
            if (mk[a]) {
                float lsm = (z_shop[r] - max_v) - log_sum;
                float p = exp(lsm);
                float d_lp = ((a == act) ? 1.0f : 0.0f) - p;
                float d_ent = -p * ((lsm + 1.0f) + H - sum_mp);
                gl = g_lp * d_lp + g_ent * d_ent;
            }
            g_z_shop[r] = gl;
        }
    }
}

kernel void fused_logits_cat_ppo_fwd_bwd_compact(
    device const float* base_lg     [[buffer(0)]],  // (n_nonshop, 2304) compacted!
    device const float* act_b       [[buffer(1)]],
    device const float* menu_all    [[buffer(2)]],
    device const float* menu_w      [[buffer(3)]],
    device const float* slot_out    [[buffer(4)]],
    device const int*   hand_row    [[buffer(5)]],
    device const uchar* shop_all    [[buffer(6)]],
    device const int*   sh_offs     [[buffer(7)]],
    device const int*   sh_a        [[buffer(8)]],
    device const float* z_shop      [[buffer(9)]],
    device const uchar* masks_all   [[buffer(10)]],
    device const int*   bi          [[buffer(11)]],
    device const int*   act_all     [[buffer(12)]],
    device const float* olp_all     [[buffer(13)]],
    device const float* adv_all     [[buffer(14)]],
    device const float* adv_stat    [[buffer(15)]],
    device float*       eff_lg      [[buffer(16)]], // unused on zero-skip path
    device float*       mb_rows     [[buffer(17)]],
    device float*       g_base_lg   [[buffer(18)]], // (n_nonshop, 2304) compacted!
    device float*       g_slot_out  [[buffer(19)]],
    device float*       g_z_shop    [[buffer(20)]],
    device float*       part_gmw    [[buffer(21)]], // (n_nonshop, 5) compacted!
    constant int&       B           [[buffer(22)]],
    constant float&     clip_rng    [[buffer(23)]],
    constant float&     g_ent_val   [[buffer(24)]],
    device const int*   nonshop_row [[buffer(25)]], // (B,) -1 if shop, else 0..n_nonshop-1
    uint b    [[threadgroup_position_in_grid]],
    uint tid  [[thread_index_in_threadgroup]],
    uint lane [[thread_index_in_simdgroup]],
    uint sid  [[simdgroup_index_in_threadgroup]])
{
    threadgroup float tg_act_val, tg_max[8], tg_sum[8], tg_ent[8], tg_mp[8], tg_glp, tg_mw[8][5];
    threadgroup int tg_nleg[8], tg_nsh_leg[8];
    logits_ppo_compact_impl<true>(
        base_lg, act_b, menu_all, menu_w, slot_out, hand_row, shop_all, sh_offs, sh_a, z_shop,
        masks_all, bi, act_all, olp_all, adv_all, adv_stat, eff_lg, mb_rows,
        nullptr, nullptr, nullptr, g_base_lg, g_slot_out, g_z_shop, part_gmw, nonshop_row,
        B, clip_rng, g_ent_val, b, tid, lane, sid,
        tg_act_val, tg_max, tg_sum, tg_ent, tg_mp, tg_glp, tg_mw, tg_nleg, tg_nsh_leg);
}

// 35. Reduce mb_rows (B, 4) [+ prior_kl_rows (3*B,)] -> stats [pg_loss, ent_loss, (vf_loss), clip_frac, approx_kl, total_loss, prior_kl, sell_prior_kl, sell_prior_elig_frac, sell_prior_kl_elig]
kernel void reduce_ppo_stats(
    device const float* mb_rows         [[buffer(0)]], // (B, 4)
    device float*       stats           [[buffer(1)]], // (10,)
    constant int&       B               [[buffer(2)]],
    constant float&     ent_coef        [[buffer(3)]],
    constant float&     vf_coef         [[buffer(4)]],
    device const float* prior_kl_rows   [[buffer(5)]], // (3*B,) or dummy
    constant float&     prior_coef      [[buffer(6)]],
    constant float&     sell_prior_coef [[buffer(7)]],
    uint tid  [[thread_index_in_threadgroup]],
    uint lane [[thread_index_in_simdgroup]],
    uint sid  [[simdgroup_index_in_threadgroup]])
{
    float a0 = 0.0f, a1 = 0.0f, a2 = 0.0f, a3 = 0.0f, a4 = 0.0f, a5 = 0.0f, a6 = 0.0f;
    bool has_pr = (prior_coef > 0.0f);
    bool has_sp = (sell_prior_coef > 0.0f);
    for (int b = (int)tid; b < B; b += 256) {
        a0 += mb_rows[4 * b + 0];
        a1 += mb_rows[4 * b + 1];
        a2 += mb_rows[4 * b + 2];
        a3 += mb_rows[4 * b + 3];
        if (has_pr) a4 += prior_kl_rows[b];
        if (has_sp) {
            a5 += prior_kl_rows[B + b];
            a6 += prior_kl_rows[2 * B + b];
        }
    }
    threadgroup float t0[8], t1[8], t2[8], t3[8], t4[8], t5[8], t6[8];
    float s0 = simd_sum(a0), s1 = simd_sum(a1), s2 = simd_sum(a2), s3 = simd_sum(a3);
    float s4 = has_pr ? simd_sum(a4) : 0.0f;
    float s5 = has_sp ? simd_sum(a5) : 0.0f;
    float s6 = has_sp ? simd_sum(a6) : 0.0f;
    if (lane == 0) { t0[sid] = s0; t1[sid] = s1; t2[sid] = s2; t3[sid] = s3; t4[sid] = s4; t5[sid] = s5; t6[sid] = s6; }
    threadgroup_barrier(mem_flags::mem_threadgroup);
    if (sid == 0) {
        float v0 = simd_sum((lane < 8) ? t0[lane] : 0.0f) / (float)B;
        float v1 = simd_sum((lane < 8) ? t1[lane] : 0.0f) / (float)B;
        float v2 = simd_sum((lane < 8) ? t2[lane] : 0.0f) / (float)B;
        float v3 = simd_sum((lane < 8) ? t3[lane] : 0.0f) / (float)B;
        float v4 = has_pr ? (simd_sum((lane < 8) ? t4[lane] : 0.0f) / (float)B) : 0.0f;
        float sum_sp_kl = has_sp ? simd_sum((lane < 8) ? t5[lane] : 0.0f) : 0.0f;
        float sum_sp_el = has_sp ? simd_sum((lane < 8) ? t6[lane] : 0.0f) : 0.0f;
        float v5 = has_sp ? (sum_sp_kl / (float)B) : 0.0f;
        float v6 = has_sp ? (sum_sp_el / (float)B) : 0.0f;
        float v7 = (has_sp && sum_sp_el > 0.0f) ? (sum_sp_kl / sum_sp_el) : 0.0f;
        if (lane == 0) {
            stats[0] = v0;
            stats[1] = v1;
            stats[3] = v2;
            stats[4] = v3;
            stats[5] = v0 + ent_coef * v1 + vf_coef * stats[2]
                     + (has_pr ? (prior_coef * v4) : 0.0f)
                     + (has_sp ? (sell_prior_coef * v5) : 0.0f);
            stats[6] = v4;
            stats[7] = v5;
            stats[8] = v6;
            stats[9] = v7;
        }
    }
}

// 36. Fused Logits + MaskedCat backward (g_ent is constant = -ent_coef / B!)
kernel void fused_logits_cat_ppo_bwd(
    device const float* eff_lg     [[buffer(0)]],  // (B, 2304)
    device const float* menu_all   [[buffer(1)]],  // (Total, 436, 5)
    device const int*   hand_row   [[buffer(2)]],  // (B,)
    device const uchar* shop_all   [[buffer(3)]],  // (Total,)
    device const int*   sh_offs    [[buffer(4)]],  // (B+1,)
    device const int*   sh_a       [[buffer(5)]],  // (n_s,) or dummy
    device const uchar* masks_all  [[buffer(6)]],  // (Total, 2304)
    device const int*   bi         [[buffer(7)]],  // (B,)
    device const int*   act_all    [[buffer(8)]],  // (Total,)
    device const float* lse_in     [[buffer(9)]],  // (B, 2)
    device const float* ent_in     [[buffer(10)]], // (B,)
    device const float* g_lp_in    [[buffer(11)]], // (B,)
    device float*       g_base_lg  [[buffer(12)]], // (B, 2304)
    device float*       g_slot_out [[buffer(13)]], // (n_h, 436) or dummy
    device float*       g_z_shop   [[buffer(14)]], // (n_s,) or dummy
    device float*       part_gmw   [[buffer(15)]], // (B, 5)
    constant LogitsPpoParams& prm  [[buffer(16)]],
    device const uchar* sub_all    [[buffer(17)]], // (Total,)
    device const int*   mv_offs    [[buffer(18)]], // (B+1,)
    device const int*   mv_a       [[buffer(19)]], // (n_m,) or dummy
    device float*       g_z_move   [[buffer(20)]], // (n_m,) or dummy
    device const int*   mv_meta_all [[buffer(21)]], // (Total, 3): [hm_ent_a, jm_ent_a, rep_flags]
    device const uchar* sh_sell    [[buffer(22)]], // (n_s,) or dummy
    uint b    [[threadgroup_position_in_grid]],
    uint tid  [[thread_index_in_threadgroup]],
    uint lane [[thread_index_in_simdgroup]],
    uint sid  [[simdgroup_index_in_threadgroup]])
{
    int b_orig = bi[b];
    const device float* elg = eff_lg + (size_t)b * A_DIM;
    const device uchar* mk  = masks_all + (size_t)b_orig * A_DIM;
    device float* gblg = g_base_lg + (size_t)b * A_DIM;

    float max_v = lse_in[2 * b + 0];
    float log_sum = lse_in[2 * b + 1];
    float H = ent_in[b];
    float g_lp = g_lp_in[b];
    int act = act_all[b_orig];

    uchar is_sub  = sub_all[b_orig];
    uchar is_shop = shop_all[b_orig];
    int mv_s = mv_offs[b], mv_e = mv_offs[b + 1];
    int mv_cnt = min(mv_e - mv_s, 64);
    threadgroup int tg_mva[64];
    if (mv_cnt > 0) {
        if ((int)tid < mv_cnt) tg_mva[tid] = mv_a[mv_s + (int)tid];
        threadgroup_barrier(mem_flags::mem_threadgroup);
    }

    // Real-set sums for H_eff (see write_logits_grad): s_r = sum over legal real actions of p, their count, and the
    // count of legal listed moves; reduced with sum p in one barrier pair. H itself (ent_in) is the forward's H_out.
    bool chk = !is_sub && mv_cnt > 0;
    float lsm_v[9];
    float p_v[9];
    uchar mks[9];
    uchar mke[9];
    float local_mp = 0.0f, l_sr = 0.0f, l_cntr = 0.0f, l_mvl = 0.0f;

    #pragma unroll
    for (int i = 0; i < 9; i++) {
        int a = i * 256 + (int)tid;
        uchar m = mk[a];
        mks[i] = m;
        uchar me = is_sub ? 0 : m;
        if (m) {
            float lsm = (elg[a] - max_v) - log_sum;
            float p = exp(lsm);
            lsm_v[i] = lsm;
            p_v[i] = p;
            local_mp += p;
            if (chk) {
                for (int k = 0; k < mv_cnt; k++) {
                    if (tg_mva[k] == a) { me = 0; break; }
                }
                if (me) { l_sr += p; l_cntr += 1.0f; } else { l_mvl += 1.0f; }
            }
        }
        mke[i] = me;
    }

    threadgroup float tg_mp[8], tg_sr[8], tg_cr[8], tg_mvl[8];
    float smp = simd_sum(local_mp);
    float ssr = chk ? simd_sum(l_sr) : 0.0f;
    float scr = chk ? simd_sum(l_cntr) : 0.0f;
    float smv = chk ? simd_sum(l_mvl) : 0.0f;
    if (lane == 0) { tg_mp[sid] = smp; tg_sr[sid] = ssr; tg_cr[sid] = scr; tg_mvl[sid] = smv; }
    threadgroup_barrier(mem_flags::mem_threadgroup);
    if (sid == 0) {
        float x = simd_sum((lane < 8) ? tg_mp[lane] : 0.0f);
        float xs = simd_sum((lane < 8) ? tg_sr[lane] : 0.0f);
        float xc = simd_sum((lane < 8) ? tg_cr[lane] : 0.0f);
        float xm = simd_sum((lane < 8) ? tg_mvl[lane] : 0.0f);
        if (lane == 0) { tg_mp[0] = x; tg_sr[0] = xs; tg_cr[0] = xc; tg_mvl[0] = xm; }
    }
    threadgroup_barrier(mem_flags::mem_threadgroup);
    float sum_mp = tg_mp[0];

    bool any_ent = (sum_mp > 0.0f);
    bool has_mv = false;
    float s_r = 0.0f;
    if (is_sub) {
        any_ent = false;
    } else if (chk) {
        s_r = tg_sr[0];
        any_ent = tg_cr[0] > 0.0f;
        has_mv = tg_mvl[0] > 0.0f;
    }
    bool jm_w = has_mv && any_ent;
    float log_s = (s_r > 0.0f) ? log(s_r) : 0.0f;
    float H_real = 0.0f, max_r = 0.0f, log_sum_r = 0.0f;
    if (jm_w && (prm.jm_move_scale != 1.0f || prm.move_prior_coef > 0.0f)) {
        float lmr = -INFINITY;
        #pragma unroll
        for (int i = 0; i < 9; i++) {
            if (mke[i]) lmr = max(lmr, elg[i * 256 + (int)tid]);
        }
        float smr = simd_max(lmr);
        if (lane == 0) tg_mp[sid] = smr;
        threadgroup_barrier(mem_flags::mem_threadgroup);
        if (sid == 0) {
            float x = simd_max((lane < 8) ? tg_mp[lane] : -INFINITY);
            if (lane == 0) tg_mp[0] = x;
        }
        threadgroup_barrier(mem_flags::mem_threadgroup);
        max_r = tg_mp[0];
        float lser = 0.0f;
        #pragma unroll
        for (int i = 0; i < 9; i++) {
            if (mke[i]) lser += exp(elg[i * 256 + (int)tid] - max_r);
        }
        float sser = simd_sum(lser);
        if (lane == 0) tg_sr[sid] = sser;
        threadgroup_barrier(mem_flags::mem_threadgroup);
        if (sid == 0) {
            float x = simd_sum((lane < 8) ? tg_sr[lane] : 0.0f);
            if (lane == 0) tg_sr[0] = x;
        }
        threadgroup_barrier(mem_flags::mem_threadgroup);
        log_sum_r = log(tg_sr[0]);
        if (prm.jm_move_scale != 1.0f) {
            float lhr = 0.0f;
            #pragma unroll
            for (int i = 0; i < 9; i++) {
                if (mke[i]) {
                    float lsm_r = (elg[i * 256 + (int)tid] - max_r) - log_sum_r;
                    lhr -= exp(lsm_r) * lsm_r;
                }
            }
            float shr = simd_sum(lhr);
            if (lane == 0) tg_cr[sid] = shr;
            threadgroup_barrier(mem_flags::mem_threadgroup);
            if (sid == 0) {
                float x = simd_sum((lane < 8) ? tg_cr[lane] : 0.0f);
                if (lane == 0) tg_cr[0] = x;
            }
            threadgroup_barrier(mem_flags::mem_threadgroup);
            H_real = tg_cr[0];
        }
    }

    int hrow = hand_row[b];
    const device float* mn = menu_all + (size_t)b_orig * N_SLOTS * 5;
    device float* gso = (hrow >= 0) ? (g_slot_out + (size_t)hrow * N_SLOTS) : nullptr;
    threadgroup float tg_mw[8][5];
    float g_ent_eff = any_ent ? prm.g_ent_val : 0.0f;
    bool need_mv_meta = (!is_sub) && (prm.has_hmove_anchor != 0 || prm.has_jmove_anchor != 0 || prm.move_prior_coef > 0.0f || prm.sell_prior_coef > 0.0f);
    int hm_ent_a = need_mv_meta ? mv_meta_all[3 * b_orig + 0] : -1;
    int jm_ent_a = need_mv_meta ? mv_meta_all[3 * b_orig + 1] : -1;
    int mv_rep_f = need_mv_meta ? mv_meta_all[3 * b_orig + 2] : 0;
    int hm_anc_a = (prm.has_hmove_anchor != 0) ? hm_ent_a : -1;
    int jm_anc_a = (prm.has_jmove_anchor != 0) ? jm_ent_a : -1;
    bool leg_jm = (jm_ent_a >= 0 && mk[jm_ent_a]);
    bool leg_hm = (hm_ent_a >= 0 && mk[hm_ent_a]);
    float pi0_j = (jm_w && leg_jm && !(mv_rep_f & 1)) ? prm.jm_prior : 0.0f;
    float pi0_h = (jm_w && leg_hm && !(mv_rep_f & 2)) ? prm.hm_prior : 0.0f;
    float g_prior = (jm_w && prm.move_prior_coef > 0.0f && (leg_jm || leg_hm)) ? (prm.move_prior_coef / (float)prm.B) : 0.0f;
    float d_prior_j = 0.0f, d_prior_h = 0.0f;
    if (jm_w && prm.move_prior_coef > 0.0f && prm.move_prior_mode == 1) {
        float lse_r = max_r + log_sum_r;
        if (leg_jm && prm.jm_prior > 0.0f) {
            float dj = elg[jm_ent_a] - lse_r;
            if (mv_rep_f & 1) {
                d_prior_j = safe_sigmoid_f(dj);
            } else if (dj < log(prm.jm_prior / (1.0f - prm.jm_prior))) {
                d_prior_j = safe_sigmoid_f(dj) - prm.jm_prior;
            }
        }
        if (leg_hm && prm.hm_prior > 0.0f) {
            float dh = elg[hm_ent_a] - lse_r;
            if (mv_rep_f & 2) {
                d_prior_h = safe_sigmoid_f(dh);
            } else if (dh < log(prm.hm_prior / (1.0f - prm.hm_prior))) {
                d_prior_h = safe_sigmoid_f(dh) - prm.hm_prior;
            }
        }
    }
    threadgroup atomic_uint tg_sell_bits[72];
    float g_sell = 0.0f, d_sell = 0.0f, max_s = 0.0f, log_sum_s = 0.0f, max_o = 0.0f, log_sum_o = 0.0f;
    bool sell_elig = (!is_sub) && is_shop && (prm.sell_prior_coef > 0.0f) && (prm.sell_prior > 0.0f) && ((mv_rep_f & 4) != 0);
    if (sell_elig) {
        if (tid < 72) atomic_store_explicit(&tg_sell_bits[tid], 0u, memory_order_relaxed);
        threadgroup_barrier(mem_flags::mem_threadgroup);
        int sh_s = sh_offs[b], sh_e = sh_offs[b + 1];
        for (int r = sh_s + (int)tid; r < sh_e; r += 256) {
            if (sh_sell[r]) {
                int a = sh_a[r];
                atomic_fetch_or_explicit(&tg_sell_bits[a >> 5], 1u << (a & 31), memory_order_relaxed);
            }
        }
        threadgroup_barrier(mem_flags::mem_threadgroup);
        float lms = -INFINITY, lmo = -INFINITY;
        #pragma unroll
        for (int i = 0; i < 9; i++) {
            if (mke[i]) {
                int a = i * 256 + (int)tid;
                bool is_s = ((atomic_load_explicit(&tg_sell_bits[a >> 5], memory_order_relaxed) >> (a & 31)) & 1u) != 0u;
                if (is_s) lms = max(lms, elg[a]);
                else      lmo = max(lmo, elg[a]);
            }
        }
        float sms = simd_max(lms), smo = simd_max(lmo);
        if (lane == 0) { tg_mp[sid] = sms; tg_sr[sid] = smo; }
        threadgroup_barrier(mem_flags::mem_threadgroup);
        if (sid == 0) {
            float xs = simd_max((lane < 8) ? tg_mp[lane] : -INFINITY);
            float xo = simd_max((lane < 8) ? tg_sr[lane] : -INFINITY);
            if (lane == 0) { tg_mp[0] = xs; tg_sr[0] = xo; }
        }
        threadgroup_barrier(mem_flags::mem_threadgroup);
        max_s = tg_mp[0];
        max_o = tg_sr[0];
        if (isfinite(max_s) && isfinite(max_o)) {
            float lses = 0.0f, lseo = 0.0f;
            #pragma unroll
            for (int i = 0; i < 9; i++) {
                if (mke[i]) {
                    int a = i * 256 + (int)tid;
                    bool is_s = ((atomic_load_explicit(&tg_sell_bits[a >> 5], memory_order_relaxed) >> (a & 31)) & 1u) != 0u;
                    if (is_s) lses += exp(elg[a] - max_s);
                    else      lseo += exp(elg[a] - max_o);
                }
            }
            float sses = simd_sum(lses), sseo = simd_sum(lseo);
            if (lane == 0) { tg_cr[sid] = sses; tg_mvl[sid] = sseo; }
            threadgroup_barrier(mem_flags::mem_threadgroup);
            if (sid == 0) {
                float xs = simd_sum((lane < 8) ? tg_cr[lane]  : 0.0f);
                float xo = simd_sum((lane < 8) ? tg_mvl[lane] : 0.0f);
                if (lane == 0) { tg_cr[0] = xs; tg_mvl[0] = xo; }
            }
            threadgroup_barrier(mem_flags::mem_threadgroup);
            log_sum_s = log(tg_cr[0]);
            log_sum_o = log(tg_mvl[0]);
            float delta_s = (max_s + log_sum_s) - (max_o + log_sum_o);
            if (delta_s < log(prm.sell_prior / (1.0f - prm.sell_prior))) {
                g_sell = prm.sell_prior_coef / (float)prm.B;
                d_sell = safe_sigmoid_f(delta_s) - prm.sell_prior;
            }
        }
    }
    write_logits_grad(p_v, lsm_v, mks, mke, mn, elg, mk, sh_offs, sh_a, sh_sell, mv_offs, mv_a,
                      gblg, gso, g_z_shop, g_z_move, part_gmw, tg_mw, tg_mva, mv_cnt,
                      max_v, log_sum, H, sum_mp, log_s, s_r, H_real, max_r, log_sum_r, prm.jm_move_scale,
                      g_lp, g_ent_eff, jm_w, hm_ent_a, jm_ent_a, hm_anc_a, jm_anc_a, g_prior, pi0_j, pi0_h,
                      prm.move_prior_mode, d_prior_j, d_prior_h,
                      g_sell, d_sell, max_s, log_sum_s, max_o, log_sum_o,
                      act, hrow, is_sub, is_shop, b, tid, lane, sid);
}

// 37. Global L2 grad norm squared across all active parameter slices (256 TGs x 256 threads)
kernel void flat_grad_norm_sq(
    device const float*     grads    [[buffer(0)]],
    device const ParamInfo* pinfo    [[buffer(1)]],
    device const uint*      tg_map   [[buffer(2)]], // (n_tgs,) packed: (slice_id << 24) | local_blk
    device float*           part_sq  [[buffer(3)]], // (256,)
    constant int&           n_tgs    [[buffer(4)]],
    uint blk  [[threadgroup_position_in_grid]],     // 0..255
    uint tid  [[thread_index_in_threadgroup]],
    uint lane [[thread_index_in_simdgroup]],
    uint sid  [[simdgroup_index_in_threadgroup]])
{
    float acc = 0.0f;
    for (int t = (int)blk; t < n_tgs; t += 256) {
        uint entry = tg_map[t];
        uint p_id = entry >> 24;
        uint lblk = entry & 0x00FFFFFFu;
        ParamInfo pi = pinfo[p_id];
        if (!pi.active) continue;
        uint i = lblk * 256u + tid;
        if (i < pi.count) {
            float g = grads[pi.offset + i];
            acc = fma(g, g, acc);
        }
    }
    threadgroup float tg[8];
    float s = simd_sum(acc);
    if (lane == 0) tg[sid] = s;
    threadgroup_barrier(mem_flags::mem_threadgroup);
    if (sid == 0) {
        float v = simd_sum((lane < 8) ? tg[lane] : 0.0f);
        if (lane == 0) part_sq[blk] = v;
    }
}

// 38. Grad clip scale reduce. A non-finite global norm (NaN or +inf) writes the -1 sentinel, which makes
// flat_adam_step skip the update, and records it in the run's sticky flag: scale_o[1] counts non-finite minibatches,
// scale_o[2] holds the first one's index (the host clears both before each run_minibatches call).
kernel void grad_clip_scale_reduce(
    device const float* part_sq [[buffer(0)]],
    device float*       scale_o [[buffer(1)]], // [scale, n_nonfinite, first_nonfinite_mb, unused]
    constant int&       count   [[buffer(2)]],
    constant float&     max_n   [[buffer(3)]],
    constant int&       mb_idx  [[buffer(4)]],
    uint tid  [[thread_index_in_threadgroup]],
    uint lane [[thread_index_in_simdgroup]],
    uint sid  [[simdgroup_index_in_threadgroup]])
{
    float acc = 0.0f;
    for (int i = (int)tid; i < count; i += 256) acc += part_sq[i];
    threadgroup float tg[8];
    float s = simd_sum(acc);
    if (lane == 0) tg[sid] = s;
    threadgroup_barrier(mem_flags::mem_threadgroup);
    if (sid == 0) {
        float v = simd_sum((lane < 8) ? tg[lane] : 0.0f);
        if (lane == 0) {
            if (!isfinite(v)) {
                scale_o[0] = -1.0f;
                if (scale_o[1] == 0.0f) scale_o[2] = (float)mb_idx;
                scale_o[1] = scale_o[1] + 1.0f;
            } else {
                float norm = sqrt(v);
                float coef = max_n / (norm + 1e-6f);
                scale_o[0] = (coef >= 1.0f) ? 1.0f : coef;
            }
        }
    }
}

// 39. Single-dispatch fused Grad-Clip + Adam across ALL active parameters (3.5 ms / 20 steps!)
kernel void flat_adam_step(
    device float*           params   [[buffer(0)]],
    device const float*     grads    [[buffer(1)]],
    device float*           exp_a    [[buffer(2)]],
    device float*           exp_s    [[buffer(3)]],
    device const float*     scale_in [[buffer(4)]],
    device const ParamInfo* pinfo    [[buffer(5)]],
    device const uint*      tg_map   [[buffer(6)]],
    constant AdamHyper&     hp       [[buffer(7)]],
    uint tgp [[threadgroup_position_in_grid]],
    uint tid [[thread_index_in_threadgroup]])
{
    if ((int)tgp >= hp.n_tgs) return;
    uint entry = tg_map[tgp];
    uint p_id = entry >> 24;
    uint lblk = entry & 0x00FFFFFFu;
    ParamInfo pi = pinfo[p_id];
    if (!pi.active) return;
    uint i = lblk * 256u + tid;
    if (i >= pi.count) return;
    float scale = scale_in[0];
    if (!(scale >= 0.0f)) return; // non-finite grad norm: keep params and moments intact for diagnosis
    uint idx = pi.offset + i;
    float g = grads[idx] * scale;
    float p = params[idx];
    if (hp.weight_decay != 0.0f) g = fma(hp.weight_decay, p, g);
    float m = fma(hp.beta1, exp_a[idx], (1.0f - hp.beta1) * g);
    float v = fma(hp.beta2, exp_s[idx], (1.0f - hp.beta2) * g * g);
    exp_a[idx] = m;
    exp_s[idx] = v;
    float denom = sqrt(v) * pi.inv_bc2_rt + hp.eps;
    params[idx] = p - pi.step_size * (m / denom);
}
)";


// ---------------------------------------------------------------------------
// Opt-in Tier B Metal 4 Neural Accelerator Shaders (`BALATRO_METAL_NA=1|2`)
// Compiled separately with MTLLanguageVersion4_0 + MTLMathModeSafe + Precise!
// ---------------------------------------------------------------------------
static NSString *const kMetal4NaMSL = @R"(
#include <metal_stdlib>
#include <metal_tensor>
#include <MetalPerformancePrimitives/MetalPerformancePrimitives.h>

using namespace metal;
using namespace mpp::tensor_ops;

#ifndef TRUNK_W
#define TRUNK_W 128
#endif
#ifndef HEAD_W
#define HEAD_W 64
#endif
#ifndef COMPACT_ACTOR
#define COMPACT_ACTOR 0
#endif

constant int A_DIM = 2304;
constant int N_SLOTS = 436;
constant int H_TRUNK = TRUNK_W;
constant int H_HEAD = HEAD_W;
#if COMPACT_ACTOR
constant int VF_TAIL = 2 * HEAD_W + 64;
#else
constant int VF_TAIL = 2 * HEAD_W + 8;
#endif
constant int SHOP_CTX_IN = TRUNK_W + 423;

// Generic 1D casts (used for small weights & fused-buffer fallback)
kernel void na_cast_f32_to_fp16(device const float* src [[buffer(0)]], device half* dst [[buffer(1)]],
                                constant uint& N [[buffer(2)]], uint gid [[thread_position_in_grid]]) {
    if (gid < N) dst[gid] = half(src[gid]);
}
kernel void na_cast_f32_to_bf16(device const float* src [[buffer(0)]], device bfloat* dst [[buffer(1)]],
                                constant uint& N [[buffer(2)]], uint gid [[thread_position_in_grid]]) {
    if (gid < N) dst[gid] = bfloat(src[gid]);
}

// Fused producer kernels writing 2-byte half/bfloat directly (eliminates separate cast DRAM round-trips!)
template <typename T16>
inline void actor_wz_precomp_16_impl(
    device const float* lin_w_act, device const float* lin_w_zero,
    device const float* ln_w, device const float* ln_b, device const float* lin_b,
    device T16* w_eff_16, device float* wz_gamma, device float* b_eff,
    int D_act, int D_zero, uint h, uint tid, uint lane, uint sid,
    threadgroup float* tg_g, threadgroup float* tg_b)
{
    const device float* wa = lin_w_act  + (size_t)h * D_act;
    const device float* wz = lin_w_zero + (size_t)h * D_zero;
    device T16* we = w_eff_16 + (size_t)h * D_act;
    float ag = 0.0f, ab = 0.0f;
    for (int d = (int)tid; d < D_act; d += 256) {
        float w = wa[d];
        we[d] = T16(w * ln_w[d]);
        ab = fma(w, ln_b[d], ab);
    }
    for (int d = (int)tid; d < D_zero; d += 256) {
        float w = wz[d];
        ag = fma(w, ln_w[D_act + d], ag);
        ab = fma(w, ln_b[D_act + d], ab);
    }
    float sg = simd_sum(ag), sb = simd_sum(ab);
    if (lane == 0) { tg_g[sid] = sg; tg_b[sid] = sb; }
    threadgroup_barrier(mem_flags::mem_threadgroup);
    if (sid == 0) {
        float vg = simd_sum((lane < 8) ? tg_g[lane] : 0.0f);
        float vb = simd_sum((lane < 8) ? tg_b[lane] : 0.0f);
        if (lane == 0) { wz_gamma[h] = vg; b_eff[h] = lin_b[h] + vb; }
    }
}

kernel void na_actor_wz_precomp_fp16(
    device const float* a [[buffer(0)]], device const float* b [[buffer(1)]],
    device const float* c [[buffer(2)]], device const float* d [[buffer(3)]],
    device const float* e [[buffer(4)]], device half* f [[buffer(5)]],
    device float* g [[buffer(6)]], device float* h_o [[buffer(7)]],
    constant int& da [[buffer(8)]], constant int& dz [[buffer(9)]],
    uint hh [[threadgroup_position_in_grid]], uint tid [[thread_index_in_threadgroup]],
    uint lane [[thread_index_in_simdgroup]], uint sid [[simdgroup_index_in_threadgroup]]) {
    threadgroup float tg_g[8], tg_b[8];
    actor_wz_precomp_16_impl<half>(a, b, c, d, e, f, g, h_o, da, dz, hh, tid, lane, sid, tg_g, tg_b);
}
kernel void na_actor_wz_precomp_bf16(
    device const float* a [[buffer(0)]], device const float* b [[buffer(1)]],
    device const float* c [[buffer(2)]], device const float* d [[buffer(3)]],
    device const float* e [[buffer(4)]], device bfloat* f [[buffer(5)]],
    device float* g [[buffer(6)]], device float* h_o [[buffer(7)]],
    constant int& da [[buffer(8)]], constant int& dz [[buffer(9)]],
    uint hh [[threadgroup_position_in_grid]], uint tid [[thread_index_in_threadgroup]],
    uint lane [[thread_index_in_simdgroup]], uint sid [[simdgroup_index_in_threadgroup]]) {
    threadgroup float tg_g[8], tg_b[8];
    actor_wz_precomp_16_impl<bfloat>(a, b, c, d, e, f, g, h_o, da, dz, hh, tid, lane, sid, tg_g, tg_b);
}

template <typename T16>
inline void sparse_ln_16_impl(
    device const float* vf_flat_all, device const float* menu_all, device const int* bi,
    device T16* xhat_16, device float* zscale,
    int D_vf_flat, int D_act, int D, float eps,
    uint b, uint tid, uint lane, uint sid,
    threadgroup float* tg_sum, threadgroup float* tg_var)
{
    int src = bi[b];
    const device float* x_vf = vf_flat_all + (size_t)src * D_vf_flat;
    const device float* x_mn = menu_all    + (size_t)src * (D_act - D_vf_flat);
    device T16* xh = xhat_16 + (size_t)b * D_act;
    float lsum = 0.0f;
    for (int d = (int)tid; d < D_act; d += 256) lsum += (d < D_vf_flat) ? x_vf[d] : x_mn[d - D_vf_flat];
    float ss = simd_sum(lsum);
    if (lane == 0) tg_sum[sid] = ss;
    threadgroup_barrier(mem_flags::mem_threadgroup);
    if (sid == 0) {
        float v = simd_sum((lane < 8) ? tg_sum[lane] : 0.0f);
        if (lane == 0) tg_sum[0] = v / (float)D;
    }
    threadgroup_barrier(mem_flags::mem_threadgroup);
    float mean = tg_sum[0];
    float lvar = 0.0f;
    for (int d = (int)tid; d < D_act; d += 256) {
        float v = (d < D_vf_flat) ? x_vf[d] : x_mn[d - D_vf_flat];
        float df = v - mean;
        lvar = fma(df, df, lvar);
    }
    float sv = simd_sum(lvar);
    if (lane == 0) tg_var[sid] = sv;
    threadgroup_barrier(mem_flags::mem_threadgroup);
    if (sid == 0) {
        float v = simd_sum((lane < 8) ? tg_var[lane] : 0.0f);
        if (lane == 0) {
            float var = (v + (float)(D - D_act) * mean * mean) / (float)D;
            float rstd = rsqrt(var + eps);
            tg_var[0] = rstd;
            zscale[b] = -mean * rstd;
        }
    }
    threadgroup_barrier(mem_flags::mem_threadgroup);
    float rstd = tg_var[0];
    for (int d = (int)tid; d < D_act; d += 256) {
        float v = (d < D_vf_flat) ? x_vf[d] : x_mn[d - D_vf_flat];
        xh[d] = T16((v - mean) * rstd);
    }
}

kernel void na_sparse_ln_fp16(
    device const float* vf [[buffer(0)]], device const float* mn [[buffer(1)]],
    device const int* bi [[buffer(2)]], device half* xh [[buffer(3)]], device float* zs [[buffer(4)]],
    constant int& dvf [[buffer(5)]], constant int& da [[buffer(6)]], constant int& D [[buffer(7)]], constant float& eps [[buffer(8)]],
    uint b [[threadgroup_position_in_grid]], uint tid [[thread_index_in_threadgroup]],
    uint lane [[thread_index_in_simdgroup]], uint sid [[simdgroup_index_in_threadgroup]]) {
    threadgroup float tg_sum[8], tg_var[8];
    sparse_ln_16_impl<half>(vf, mn, bi, xh, zs, dvf, da, D, eps, b, tid, lane, sid, tg_sum, tg_var);
}
kernel void na_sparse_ln_bf16(
    device const float* vf [[buffer(0)]], device const float* mn [[buffer(1)]],
    device const int* bi [[buffer(2)]], device bfloat* xh [[buffer(3)]], device float* zs [[buffer(4)]],
    constant int& dvf [[buffer(5)]], constant int& da [[buffer(6)]], constant int& D [[buffer(7)]], constant float& eps [[buffer(8)]],
    uint b [[threadgroup_position_in_grid]], uint tid [[thread_index_in_threadgroup]],
    uint lane [[thread_index_in_simdgroup]], uint sid [[simdgroup_index_in_threadgroup]]) {
    threadgroup float tg_sum[8], tg_var[8];
    sparse_ln_16_impl<bfloat>(vf, mn, bi, xh, zs, dvf, da, D, eps, b, tid, lane, sid, tg_sum, tg_var);
}

template <typename T16>
inline void na_compact_pi_ln_impl(
    device const float* vf_flat_all, device const int* jk_all, device const float* held_j_all,
    device const float* pi_key_emb, device const int* bi,
    device float* xhat_o, device float* rstd_o,
    int D_vf_flat, int D_pi, float eps, device T16* xhat_16,
    uint b, uint tid, uint lane, uint sid,
    threadgroup float* tg_jk, threadgroup float* tg_sum, threadgroup float* tg_var)
{
    int src = bi[b];
    const device float* x_vf = vf_flat_all + (size_t)src * D_vf_flat;
    if (tid < 64u) {
        int j = (int)(tid >> 3);
        int col = (int)(tid & 7u);
        float hj = held_j_all[(size_t)src * 8 + j];
        int k = (hj != 0.0f) ? jk_all[(size_t)src * 8 + j] : 0;
        tg_jk[tid] = (hj != 0.0f) ? (pi_key_emb[(size_t)k * 8 + col] * hj) : 0.0f;
    }
    threadgroup_barrier(mem_flags::mem_threadgroup);
    float xv[5];
    int n_loc = 0;
    float lsum = 0.0f;
    for (int d = (int)tid; d < D_pi; d += 256) {
        float v = (d < D_vf_flat) ? x_vf[d] : tg_jk[d - D_vf_flat];
        xv[n_loc++] = v;
        lsum += v;
    }
    float ss = simd_sum(lsum);
    if (lane == 0) tg_sum[sid] = ss;
    threadgroup_barrier(mem_flags::mem_threadgroup);
    if (sid == 0) {
        float v = simd_sum((lane < 8) ? tg_sum[lane] : 0.0f);
        if (lane == 0) tg_sum[0] = v / (float)D_pi;
    }
    threadgroup_barrier(mem_flags::mem_threadgroup);
    float mean = tg_sum[0];
    float lvar = 0.0f;
    for (int k = 0; k < n_loc; k++) {
        float df = xv[k] - mean;
        lvar = fma(df, df, lvar);
    }
    float sv = simd_sum(lvar);
    if (lane == 0) tg_var[sid] = sv;
    threadgroup_barrier(mem_flags::mem_threadgroup);
    if (sid == 0) {
        float v = simd_sum((lane < 8) ? tg_var[lane] : 0.0f);
        if (lane == 0) {
            float rstd = rsqrt(v / (float)D_pi + eps);
            tg_var[0] = rstd;
            rstd_o[b] = rstd;
        }
    }
    threadgroup_barrier(mem_flags::mem_threadgroup);
    float rstd = tg_var[0];
    device float* xh = xhat_o + (size_t)b * D_pi;
    device T16* xh16 = xhat_16 + (size_t)b * D_pi;
    for (int k = 0; k < n_loc; k++) {
        int d = (int)tid + k * 256;
        float val = (xv[k] - mean) * rstd;
        xh[d] = val;
        xh16[d] = T16(val);
    }
}
kernel void na_compact_pi_ln_fp16(
    device const float* vf [[buffer(0)]], device const int* jk [[buffer(1)]], device const float* hj [[buffer(2)]],
    device const float* emb [[buffer(3)]], device const int* bi [[buffer(4)]],
    device float* xh [[buffer(5)]], device float* rs [[buffer(6)]],
    constant int& dvf [[buffer(7)]], constant int& dpi [[buffer(8)]], constant float& eps [[buffer(9)]],
    device half* xh16 [[buffer(10)]],
    uint b [[threadgroup_position_in_grid]], uint tid [[thread_index_in_threadgroup]],
    uint lane [[thread_index_in_simdgroup]], uint sid [[simdgroup_index_in_threadgroup]]) {
    threadgroup float tg_jk[64], tg_sum[8], tg_var[8];
    na_compact_pi_ln_impl<half>(vf, jk, hj, emb, bi, xh, rs, dvf, dpi, eps, xh16, b, tid, lane, sid, tg_jk, tg_sum, tg_var);
}
kernel void na_compact_pi_ln_bf16(
    device const float* vf [[buffer(0)]], device const int* jk [[buffer(1)]], device const float* hj [[buffer(2)]],
    device const float* emb [[buffer(3)]], device const int* bi [[buffer(4)]],
    device float* xh [[buffer(5)]], device float* rs [[buffer(6)]],
    constant int& dvf [[buffer(7)]], constant int& dpi [[buffer(8)]], constant float& eps [[buffer(9)]],
    device bfloat* xh16 [[buffer(10)]],
    uint b [[threadgroup_position_in_grid]], uint tid [[thread_index_in_threadgroup]],
    uint lane [[thread_index_in_simdgroup]], uint sid [[simdgroup_index_in_threadgroup]]) {
    threadgroup float tg_jk[64], tg_sum[8], tg_var[8];
    na_compact_pi_ln_impl<bfloat>(vf, jk, hj, emb, bi, xh, rs, dvf, dpi, eps, xh16, b, tid, lane, sid, tg_jk, tg_sum, tg_var);
}

// Fused bias+wz+silu writing BOTH FP32 a_out (for heads/LN) AND 2-byte a_out_16 (for NA GEMMs!)
template <typename T16>
inline void bias_wz_silu_16_impl(
    device float* z, device float* a_out, device T16* a_out_16,
    device const float* bias, device const float* wz_gam, device const float* zscale,
    int B, int H, int use_wz, uint2 gid)
{
    int h = (int)gid.x, b = (int)gid.y;
    if (h >= H || b >= B) return;
    size_t idx = (size_t)b * H + h;
    float v = z[idx] + bias[h];
    if (use_wz) v = fma(zscale[b], wz_gam[h], v);
    z[idx] = v;
    float sig = 1.0f / (1.0f + exp(-v));
    float a = v * sig;
    a_out[idx] = a;
    a_out_16[idx] = T16(a);
}
kernel void na_bias_wz_silu_fp16(
    device float* z [[buffer(0)]], device float* ao [[buffer(1)]], device half* a16 [[buffer(2)]],
    device const float* bi [[buffer(3)]], device const float* wz [[buffer(4)]], device const float* zs [[buffer(5)]],
    constant int& B [[buffer(6)]], constant int& H [[buffer(7)]], constant int& uw [[buffer(8)]], uint2 gid [[thread_position_in_grid]]) {
    bias_wz_silu_16_impl<half>(z, ao, a16, bi, wz, zs, B, H, uw, gid);
}
kernel void na_bias_wz_silu_bf16(
    device float* z [[buffer(0)]], device float* ao [[buffer(1)]], device bfloat* a16 [[buffer(2)]],
    device const float* bi [[buffer(3)]], device const float* wz [[buffer(4)]], device const float* zs [[buffer(5)]],
    constant int& B [[buffer(6)]], constant int& H [[buffer(7)]], constant int& uw [[buffer(8)]], uint2 gid [[thread_position_in_grid]]) {
    bias_wz_silu_16_impl<bfloat>(z, ao, a16, bi, wz, zs, B, H, uw, gid);
}

// Fused SiLU backward writing FP32 g_z AND BF16 g_z_bf16
kernel void na_silu_bwd_bf16(
    device const float* g_a [[buffer(0)]], device const float* z [[buffer(1)]],
    device float* g_z [[buffer(2)]], device bfloat* g_z_bf16 [[buffer(3)]],
    constant int& N [[buffer(4)]], uint gid [[thread_position_in_grid]])
{
    int i = (int)gid;
    if (i >= N) return;
    float v = z[i];
    float sig = 1.0f / (1.0f + exp(-v));
    float gz = g_a[i] * (sig * (1.0f + v * (1.0f - sig)));
    g_z[i] = gz;
    g_z_bf16[i] = bfloat(gz);
}

// Gather H_TRUNK-wide rows directly into 2-byte lat_ns_16
kernel void na_gather_rows_128_fp16(device const float* src [[buffer(0)]], device const int* idx [[buffer(1)]],
                                    device half* dst [[buffer(2)]], constant int& N_sub [[buffer(3)]], uint2 gid [[thread_position_in_grid]]) {
    int d = (int)gid.x, k = (int)gid.y;
    if (d < H_TRUNK && k < N_sub) dst[(size_t)k * H_TRUNK + d] = half(src[(size_t)idx[k] * H_TRUNK + d]);
}
kernel void na_gather_rows_128_bf16(device const float* src [[buffer(0)]], device const int* idx [[buffer(1)]],
                                    device bfloat* dst [[buffer(2)]], constant int& N_sub [[buffer(3)]], uint2 gid [[thread_position_in_grid]]) {
    int d = (int)gid.x, k = (int)gid.y;
    if (d < H_TRUNK && k < N_sub) dst[(size_t)k * H_TRUNK + d] = bfloat(src[(size_t)idx[k] * H_TRUNK + d]);
}

// Fused critic_ln_precomp writing 2-byte vf_w_eff_16
template <typename T16>
inline void critic_precomp_16_impl(
    device const float* lin_w, device const float* ln_w, device const float* ln_b, device const float* lin_b,
    device T16* w_eff_16, device float* b_eff, int D_vf, uint h, uint tid, uint lane, uint sid,
    threadgroup float* tg_b)
{
    const device float* wr = lin_w + (size_t)h * D_vf;
    device T16* we = w_eff_16 + (size_t)h * D_vf;
    float ab = 0.0f;
    for (int d = (int)tid; d < D_vf; d += 256) {
        float w = wr[d];
        we[d] = T16(w * ln_w[d]);
        ab = fma(w, ln_b[d], ab);
    }
    float sb = simd_sum(ab);
    if (lane == 0) tg_b[sid] = sb;
    threadgroup_barrier(mem_flags::mem_threadgroup);
    if (sid == 0) {
        float vb = simd_sum((lane < 8) ? tg_b[lane] : 0.0f);
        if (lane == 0) b_eff[h] = lin_b[h] + vb;
    }
}
kernel void na_critic_precomp_fp16(
    device const float* a [[buffer(0)]], device const float* b [[buffer(1)]],
    device const float* c [[buffer(2)]], device const float* d [[buffer(3)]],
    device half* e [[buffer(4)]], device float* f [[buffer(5)]], constant int& D [[buffer(6)]],
    uint h [[threadgroup_position_in_grid]], uint tid [[thread_index_in_threadgroup]],
    uint lane [[thread_index_in_simdgroup]], uint sid [[simdgroup_index_in_threadgroup]]) {
    threadgroup float tg_b[8];
    critic_precomp_16_impl<half>(a, b, c, d, e, f, D, h, tid, lane, sid, tg_b);
}
kernel void na_critic_precomp_bf16(
    device const float* a [[buffer(0)]], device const float* b [[buffer(1)]],
    device const float* c [[buffer(2)]], device const float* d [[buffer(3)]],
    device bfloat* e [[buffer(4)]], device float* f [[buffer(5)]], constant int& D [[buffer(6)]],
    uint h [[threadgroup_position_in_grid]], uint tid [[thread_index_in_threadgroup]],
    uint lane [[thread_index_in_simdgroup]], uint sid [[simdgroup_index_in_threadgroup]]) {
    threadgroup float tg_b[8];
    critic_precomp_16_impl<bfloat>(a, b, c, d, e, f, D, h, tid, lane, sid, tg_b);
}

// Metal 4 mpp::tensor_ops::matmul2d kernels (FP32 accumulation!)
template <typename TA, typename TB, int BM, int BN, bool tA, bool tB>
inline void na_matmul_impl(device TA* ptrA, device TB* ptrB, device float* ptrC,
                           int M, int N, int K, uint2 tgid)
{
    constexpr auto desc = matmul2d_descriptor(
        BM, BN, static_cast<int>(dynamic_extent),
        tA, tB, false, matmul2d_descriptor::mode::multiply);
    matmul2d<desc, execution_simdgroups<4>> op;
    auto tA_ten = tensor<device TA,    dextents<int32_t, 2>, tensor_inline>(ptrA, dextents<int32_t, 2>(tA ? M : K, tA ? K : M));
    auto tB_ten = tensor<device TB,    dextents<int32_t, 2>, tensor_inline>(ptrB, dextents<int32_t, 2>(tB ? K : N, tB ? N : K));
    auto tC_ten = tensor<device float, dextents<int32_t, 2>, tensor_inline>(ptrC, dextents<int32_t, 2>(N, M));
    auto mA = tA ? tA_ten.slice((int)tgid.y * BM, 0) : tA_ten.slice(0, (int)tgid.y * BM);
    auto mB = tB ? tB_ten.slice(0, (int)tgid.x * BN) : tB_ten.slice((int)tgid.x * BN, 0);
    auto mC = tC_ten.slice((int)tgid.x * BN, (int)tgid.y * BM);
    op.run(mA, mB, mC);
}

#define DEF_NA_MM(NAME, TA, TB, BM, BN) \
kernel void NAME##_NN(device TA* A [[buffer(0)]], device TB* B [[buffer(1)]], device float* C [[buffer(2)]], \
                      constant int& M [[buffer(3)]], constant int& N [[buffer(4)]], constant int& K [[buffer(5)]], \
                      uint2 tgid [[threadgroup_position_in_grid]]) { na_matmul_impl<TA,TB,BM,BN,false,false>(A,B,C,M,N,K,tgid); } \
kernel void NAME##_NT(device TA* A [[buffer(0)]], device TB* B [[buffer(1)]], device float* C [[buffer(2)]], \
                      constant int& M [[buffer(3)]], constant int& N [[buffer(4)]], constant int& K [[buffer(5)]], \
                      uint2 tgid [[threadgroup_position_in_grid]]) { na_matmul_impl<TA,TB,BM,BN,false,true>(A,B,C,M,N,K,tgid); } \
kernel void NAME##_TN(device TA* A [[buffer(0)]], device TB* B [[buffer(1)]], device float* C [[buffer(2)]], \
                      constant int& M [[buffer(3)]], constant int& N [[buffer(4)]], constant int& K [[buffer(5)]], \
                      uint2 tgid [[threadgroup_position_in_grid]]) { na_matmul_impl<TA,TB,BM,BN,true,false>(A,B,C,M,N,K,tgid); }


// Fused Critic Pool + LN writing BOTH FP32 vf_xhat AND 2-byte vf_xhat_16 (eliminates standalone cast!)
template <typename T16>
inline void na_critic_pool_ln_impl(
    device const float* vf_flat_all, device const float* vf_sh_h, device const int* sh_offs,
    device const int* jk_all, device const float* held_j_all, device const float* vf_key_emb,
    device const int* bi, device float* vf_xhat, device float* vf_rstd, device float* sh_top_out,
    int D_vf_flat, int D_vf, float eps, device T16* vf_xhat_16,
    uint b, uint tid, uint lane, uint sid,
    threadgroup float* tg_tail, threadgroup float* tg_sum, threadgroup float* tg_var)
{
    int src = bi[b];
    const device float* x_vf = vf_flat_all + (size_t)src * D_vf_flat;
    int s = sh_offs[b], e = sh_offs[b + 1];
    if (tid < (uint)H_HEAD) {
        if (s == e) {
            tg_tail[tid] = 0.0f;
            tg_tail[H_HEAD + tid] = 0.0f;
            sh_top_out[(size_t)b * H_HEAD + tid] = 0.0f;
        } else {
            float acc = vf_sh_h[(size_t)s * H_HEAD + tid];
            float mx = acc;
            for (int r = s + 1; r < e; r++) {
                float v = vf_sh_h[(size_t)r * H_HEAD + tid];
                acc += v;
                if (v > mx) mx = v;
            }
            tg_tail[tid] = acc;
            tg_tail[H_HEAD + tid] = mx;
            sh_top_out[(size_t)b * H_HEAD + tid] = mx;
        }
#if COMPACT_ACTOR
    } else if (tid < (uint)(H_HEAD + 64)) {
        int t = (int)tid - H_HEAD;
        int j = t >> 3;
        int col = t & 7;
        float hj = held_j_all[(size_t)src * 8 + j];
        int k = (hj != 0.0f) ? jk_all[(size_t)src * 8 + j] : 0;
        tg_tail[2 * H_HEAD + t] = (hj != 0.0f) ? (vf_key_emb[(size_t)k * 8 + col] * hj) : 0.0f;
    }
#else
    } else if (tid < (uint)(H_HEAD + 8)) {
        int col = (int)tid - H_HEAD;
        float acc = 0.0f;
        for (int j = 0; j < 8; j++) {
            float hj = held_j_all[(size_t)src * 8 + j];
            if (hj != 0.0f) {
                int k = jk_all[(size_t)src * 8 + j];
                acc = fma(vf_key_emb[(size_t)k * 8 + col], hj, acc);
            }
        }
        tg_tail[2 * H_HEAD + col] = acc;
    }
#endif
    threadgroup_barrier(mem_flags::mem_threadgroup);

    float xv[5];
    int n_loc = 0;
    float lsum = 0.0f;
    for (int d = (int)tid; d < D_vf; d += 256) {
        float v = (d < D_vf_flat) ? x_vf[d] : tg_tail[d - D_vf_flat];
        xv[n_loc++] = v;
        lsum += v;
    }
    float ss = simd_sum(lsum);
    if (lane == 0) tg_sum[sid] = ss;
    threadgroup_barrier(mem_flags::mem_threadgroup);
    if (sid == 0) {
        float v = simd_sum((lane < 8) ? tg_sum[lane] : 0.0f);
        if (lane == 0) tg_sum[0] = v / (float)D_vf;
    }
    threadgroup_barrier(mem_flags::mem_threadgroup);
    float mean = tg_sum[0];

    float lvar = 0.0f;
    for (int k = 0; k < n_loc; k++) {
        float df = xv[k] - mean;
        lvar = fma(df, df, lvar);
    }
    float sv = simd_sum(lvar);
    if (lane == 0) tg_var[sid] = sv;
    threadgroup_barrier(mem_flags::mem_threadgroup);
    if (sid == 0) {
        float v = simd_sum((lane < 8) ? tg_var[lane] : 0.0f);
        if (lane == 0) {
            float rstd = rsqrt(v / (float)D_vf + eps);
            tg_var[0] = rstd;
            vf_rstd[b] = rstd;
        }
    }
    threadgroup_barrier(mem_flags::mem_threadgroup);
    float rstd = tg_var[0];

    device float* xh = vf_xhat + (size_t)b * D_vf;
    device T16* xh16 = vf_xhat_16 + (size_t)b * D_vf;
    for (int k = 0; k < n_loc; k++) {
        int d = (int)tid + k * 256;
        float val = (xv[k] - mean) * rstd;
        xh[d] = val;
        xh16[d] = T16(val);
    }
}
kernel void na_critic_pool_ln_fp16(
    device const float* vf_flat_all [[buffer(0)]], device const float* vf_sh_h [[buffer(1)]],
    device const int* sh_offs [[buffer(2)]], device const int* jk_all [[buffer(3)]],
    device const float* held_j_all [[buffer(4)]], device const float* vf_key_emb [[buffer(5)]],
    device const int* bi [[buffer(6)]], device float* vf_xhat [[buffer(7)]],
    device float* vf_rstd [[buffer(8)]], device float* sh_top_out [[buffer(9)]],
    constant int& D_vf_flat [[buffer(10)]], constant int& D_vf [[buffer(11)]],
    constant float& eps [[buffer(12)]], device half* vf_xhat_16 [[buffer(13)]],
    uint b [[threadgroup_position_in_grid]], uint tid [[thread_index_in_threadgroup]],
    uint lane [[thread_index_in_simdgroup]], uint sid [[simdgroup_index_in_threadgroup]]) {
    threadgroup float tg_tail[VF_TAIL], tg_sum[8], tg_var[8];
    na_critic_pool_ln_impl<half>(vf_flat_all, vf_sh_h, sh_offs, jk_all, held_j_all, vf_key_emb,
                                 bi, vf_xhat, vf_rstd, sh_top_out, D_vf_flat, D_vf, eps, vf_xhat_16,
                                 b, tid, lane, sid, tg_tail, tg_sum, tg_var);
}
kernel void na_critic_pool_ln_bf16(
    device const float* vf_flat_all [[buffer(0)]], device const float* vf_sh_h [[buffer(1)]],
    device const int* sh_offs [[buffer(2)]], device const int* jk_all [[buffer(3)]],
    device const float* held_j_all [[buffer(4)]], device const float* vf_key_emb [[buffer(5)]],
    device const int* bi [[buffer(6)]], device float* vf_xhat [[buffer(7)]],
    device float* vf_rstd [[buffer(8)]], device float* sh_top_out [[buffer(9)]],
    constant int& D_vf_flat [[buffer(10)]], constant int& D_vf [[buffer(11)]],
    constant float& eps [[buffer(12)]], device bfloat* vf_xhat_16 [[buffer(13)]],
    uint b [[threadgroup_position_in_grid]], uint tid [[thread_index_in_threadgroup]],
    uint lane [[thread_index_in_simdgroup]], uint sid [[simdgroup_index_in_threadgroup]]) {
    threadgroup float tg_tail[VF_TAIL], tg_sum[8], tg_var[8];
    na_critic_pool_ln_impl<bfloat>(vf_flat_all, vf_sh_h, sh_offs, jk_all, held_j_all, vf_key_emb,
                                   bi, vf_xhat, vf_rstd, sh_top_out, D_vf_flat, D_vf, eps, vf_xhat_16,
                                   b, tid, lane, sid, tg_tail, tg_sum, tg_var);
}

// Fused Critic val_loss writing BOTH FP32 g_vf_z2 AND BF16 g_vf_z2_16
kernel void na_critic_val_loss_bf16(
    device float* vf_z2 [[buffer(0)]], device float* vf_a2 [[buffer(1)]],
    device const float* lin2_b [[buffer(2)]], device const float* val_w [[buffer(3)]],
    device const float* val_b [[buffer(4)]], device const float* ret_all [[buffer(5)]],
    device const float* old_v_a [[buffer(6)]], device const int* bi [[buffer(7)]],
    device float* g_vf_z2 [[buffer(8)]], device float* g_val_b [[buffer(9)]],
    device float* vf_sq [[buffer(10)]], constant int& B [[buffer(11)]],
    constant float& vf_coef [[buffer(12)]], constant float& clip_vf [[buffer(13)]],
    device bfloat* g_vf_z2_16 [[buffer(14)]],
    uint b [[threadgroup_position_in_grid]], uint tid [[thread_index_in_threadgroup]],
    uint lane [[thread_index_in_simdgroup]], uint sid [[simdgroup_index_in_threadgroup]])
{
    size_t idx = (size_t)b * H_TRUNK + tid;
    float z = vf_z2[idx] + lin2_b[tid];
    vf_z2[idx] = z;
    float sig = 1.0f / (1.0f + exp(-z));
    float a = z * sig;
    vf_a2[idx] = a;
    float vw = val_w[tid];
    constexpr int NSG = TRUNK_W / 32;
    threadgroup float tg[NSG];
    float s = simd_sum(a * vw);
    if (lane == 0) tg[sid] = s;
    threadgroup_barrier(mem_flags::mem_threadgroup);
    if (sid == 0) {
        float v = simd_sum(((int)lane < NSG) ? tg[lane] : 0.0f);
        if (lane == 0) tg[0] = v + val_b[0];
    }
    threadgroup_barrier(mem_flags::mem_threadgroup);
    float val = tg[0];
    int src = bi[b];
    float ret = ret_all[src];
    float v_pred = val;
    float dv_mask = 1.0f;
    if (clip_vf >= 0.0f) {
        float ov = old_v_a[src];
        float diff = val - ov;
        v_pred = ov + clamp(diff, -clip_vf, clip_vf);
        dv_mask = (diff > -clip_vf && diff < clip_vf) ? 1.0f : 0.0f;
    }
    float err = v_pred - ret;
    float g_v = (2.0f * vf_coef / (float)B) * err * dv_mask;
    if (tid == 0) {
        vf_sq[b] = err * err;
        g_val_b[b] = g_v;
    }
    float dsilu = sig * (1.0f + z * (1.0f - sig));
    float gz = (g_v * vw) * dsilu;
    g_vf_z2[idx] = gz;
    g_vf_z2_16[idx] = bfloat(gz);
}

// Fused Logits + MaskedCat + PPO Fwd+Bwd writing BOTH FP32 g_base_lg AND BF16 g_base_lg_16!
kernel void na_logits_cat_ppo_fwd_bwd(
    device const float* base_lg     [[buffer(0)]],
    device const float* act_b       [[buffer(1)]],
    device const float* menu_all    [[buffer(2)]],
    device const float* menu_w      [[buffer(3)]],
    device const float* slot_out    [[buffer(4)]],
    device const int*   hand_row    [[buffer(5)]],
    device const uchar* shop_all    [[buffer(6)]],
    device const int*   sh_offs     [[buffer(7)]],
    device const int*   sh_a        [[buffer(8)]],
    device const float* z_shop      [[buffer(9)]],
    device const uchar* masks_all   [[buffer(10)]],
    device const int*   bi          [[buffer(11)]],
    device const int*   act_all     [[buffer(12)]],
    device const float* olp_all     [[buffer(13)]],
    device const float* adv_all     [[buffer(14)]],
    device const float* adv_stat    [[buffer(15)]],
    device float*       eff_lg      [[buffer(16)]],
    device float*       mb_rows     [[buffer(17)]],
    device float*       g_base_lg   [[buffer(18)]],
    device float*       g_slot_out  [[buffer(19)]],
    device float*       g_z_shop    [[buffer(20)]],
    device float*       part_gmw    [[buffer(21)]],
    constant int&       B           [[buffer(22)]],
    constant float&     clip_rng    [[buffer(23)]],
    constant float&     g_ent_val   [[buffer(24)]],
    device const int*   nonshop_row [[buffer(25)]],
    device bfloat*      g_base_lg16 [[buffer(26)]],
    uint b    [[threadgroup_position_in_grid]],
    uint tid  [[thread_index_in_threadgroup]],
    uint lane [[thread_index_in_simdgroup]],
    uint sid  [[simdgroup_index_in_threadgroup]])
{
    threadgroup float tg_act_val, tg_max[8], tg_sum[8], tg_ent[8], tg_mp[8], tg_glp, tg_mw[8][5];
    threadgroup int tg_nleg[8], tg_nsh_leg[8];
    int b_orig = bi[b];
    const device uchar* mk = masks_all + (size_t)b_orig * A_DIM;
    uchar is_shop = shop_all[b_orig];
    int hrow = hand_row[b];
    int act = act_all[b_orig];

    if (!is_shop) {
        int ns_row = nonshop_row[b];
        const device float* blg = base_lg + (size_t)ns_row * A_DIM;
        float mw0 = menu_w[0], mw1 = menu_w[1], mw2 = menu_w[2], mw3 = menu_w[3], mw4 = menu_w[4];
        const device float* mn = menu_all + (size_t)b_orig * N_SLOTS * 5;
        const device float* so = (hrow >= 0) ? (slot_out + (size_t)hrow * N_SLOTS) : nullptr;

        float vals[9];
        uchar mks[9];
        float local_max = -INFINITY;
        if (tid == 0) tg_act_val = -1e8f;
        threadgroup_barrier(mem_flags::mem_threadgroup);

        #pragma unroll
        for (int i = 0; i < 9; i++) {
            int a = i * 256 + (int)tid;
            float v = blg[a] + act_b[a];
            if (a < N_SLOTS) {
                const device float* mna = mn + a * 5;
                v += mw0 * mna[0] + mw1 * mna[1] + mw2 * mna[2] + mw3 * mna[3] + mw4 * mna[4];
                if (hrow >= 0) v += so[a];
            }
            uchar m = mk[a];
            mks[i] = m;
            float fv = m ? v : -1e8f;
            vals[i] = fv;
            if (m) local_max = max(local_max, fv);
            if (a == act) tg_act_val = fv;
        }

        float smax = simd_max(local_max);
        if (lane == 0) tg_max[sid] = smax;
        threadgroup_barrier(mem_flags::mem_threadgroup);
        if (sid == 0) {
            float x = simd_max((lane < 8) ? tg_max[lane] : -INFINITY);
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
            float x = simd_sum((lane < 8) ? tg_sum[lane] : 0.0f);
            if (lane == 0) tg_sum[0] = x;
        }
        threadgroup_barrier(mem_flags::mem_threadgroup);
        float log_sum = log(tg_sum[0]);

        float lsm_v[9], p_v[9];
        float local_ent = 0.0f, local_mp = 0.0f;
        #pragma unroll
        for (int i = 0; i < 9; i++) {
            if (mks[i]) {
                float lsm = (vals[i] - max_v) - log_sum;
                float p = exp(lsm);
                lsm_v[i] = lsm;
                p_v[i] = p;
                local_ent -= p * lsm;
                local_mp += p;
            }
        }
        float sent = simd_sum(local_ent);
        float smp  = simd_sum(local_mp);
        if (lane == 0) { tg_ent[sid] = sent; tg_mp[sid] = smp; }
        threadgroup_barrier(mem_flags::mem_threadgroup);
        if (sid == 0) {
            float x_ent = simd_sum((lane < 8) ? tg_ent[lane] : 0.0f);
            float x_mp  = simd_sum((lane < 8) ? tg_mp[lane]  : 0.0f);
            if (lane == 0) {
                tg_ent[0] = x_ent;
                tg_mp[0]  = x_mp;
                float lp = (tg_act_val - max_v) - log_sum;
                float log_ratio = lp - olp_all[b_orig];
                float ratio = exp(log_ratio);
                float adv = (adv_all[b_orig] - adv_stat[0]) * adv_stat[1];
                float lo = 1.0f - clip_rng;
                float hi = 1.0f + clip_rng;
                float s1 = adv * ratio;
                float rc = clamp(ratio, lo, hi);
                float s2 = adv * rc;
                float dc = (ratio > lo && ratio < hi) ? 1.0f : 0.0f;
                float w1 = (s1 < s2) ? 1.0f : ((s1 == s2) ? 0.5f : 0.0f);
                float w2 = (s2 < s1) ? 1.0f : ((s1 == s2) ? 0.5f : 0.0f);
                float g_mult = w1 + w2 * dc;
                tg_glp = (g_mult == 0.0f && !isnan(ratio)) ? 0.0f : (-(1.0f / (float)B) * g_mult * adv * ratio);
                bool bad = isnan(ratio) || isnan(s1) || isnan(s2);
                mb_rows[4 * b + 0] = bad ? NAN : -min(s1, s2);
                mb_rows[4 * b + 1] = -x_ent;
                mb_rows[4 * b + 2] = bad ? NAN : ((fabs(ratio - 1.0f) > clip_rng) ? 1.0f : 0.0f);
                mb_rows[4 * b + 3] = (ratio - 1.0f) - log_ratio;
            }
        }
        threadgroup_barrier(mem_flags::mem_threadgroup);

        device float* gblg = g_base_lg + (size_t)ns_row * A_DIM;
        device bfloat* gblg16 = g_base_lg16 + (size_t)ns_row * A_DIM;
        device float* gso = (hrow >= 0) ? (g_slot_out + (size_t)hrow * N_SLOTS) : nullptr;
        float H = tg_ent[0];
        float sum_mp = tg_mp[0];
        float g_lp = tg_glp;
        float g_ent = g_ent_val;
        float l_gmw[5] = {0,0,0,0,0};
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
            gblg16[a] = bfloat(gl);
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
        for (int k = 0; k < 5; k++) {
            float sk = simd_sum(l_gmw[k]);
            if (lane == 0) tg_mw[sid][k] = sk;
        }
        threadgroup_barrier(mem_flags::mem_threadgroup);
        if (sid == 0 && lane < 5) {
            float s = 0.0f;
            for (int r = 0; r < 8; r++) s += tg_mw[r][lane];
            part_gmw[(size_t)ns_row * 5 + lane] = s;
        }
        return;
    }

    // Shop decision zero-skip path
    int s = sh_offs[b], e = sh_offs[b + 1];
    int n_sh_rows = e - s;
    int local_n_leg = 0;
    #pragma unroll
    for (int i = 0; i < 9; i++) local_n_leg += (mk[i * 256 + (int)tid] != 0) ? 1 : 0;
    float z0 = 0.0f; uchar m0 = 0; int a0 = -1;
    float local_max = -INFINITY; int local_n_sh_leg = 0;
    if (tid == 0) tg_act_val = -1e8f;
    threadgroup_barrier(mem_flags::mem_threadgroup);
    for (int r = s + (int)tid; r < e; r += 256) {
        int a = sh_a[r]; uchar m = mk[a]; float zv = z_shop[r];
        if (r == s + (int)tid) { a0 = a; m0 = m; z0 = zv; }
        if (m) { local_max = max(local_max, zv); local_n_sh_leg++; }
        if (a == act) tg_act_val = m ? zv : -1e8f;
    }
    float smax = simd_max(local_max);
    int snl = simd_sum(local_n_leg), snsh = simd_sum(local_n_sh_leg);
    if (lane == 0) { tg_max[sid] = smax; tg_nleg[sid] = snl; tg_nsh_leg[sid] = snsh; }
    threadgroup_barrier(mem_flags::mem_threadgroup);
    if (sid == 0) {
        float x = simd_max((lane < 8) ? tg_max[lane] : -INFINITY);
        int tl = simd_sum((lane < 8) ? tg_nleg[lane] : 0);
        int tsh = simd_sum((lane < 8) ? tg_nsh_leg[lane] : 0);
        if (lane == 0) {
            int n_neg = tl - tsh;
            tg_max[0] = (n_neg > 0) ? max(x, -1e8f) : x;
            tg_nleg[0] = n_neg;
            tg_nsh_leg[0] = tl;
        }
    }
    threadgroup_barrier(mem_flags::mem_threadgroup);
    float max_v = tg_max[0]; int n_neg_leg = tg_nleg[0]; int total_leg = tg_nsh_leg[0];
    if (total_leg == 0 || !isfinite(max_v)) max_v = -1e8f;
    float local_se = 0.0f;
    if (total_leg == 0) {
        if (tid == 0) local_se = (float)A_DIM;
    } else {
        if (n_sh_rows <= 256) {
            if ((int)tid < n_sh_rows && m0) local_se += exp(z0 - max_v);
        } else {
            for (int r = s + (int)tid; r < e; r += 256)
                if (mk[sh_a[r]]) local_se += exp(z_shop[r] - max_v);
        }
        if (tid == 0 && n_neg_leg > 0) local_se += (float)n_neg_leg * exp(-1e8f - max_v);
    }
    float sse = simd_sum(local_se);
    if (lane == 0) tg_sum[sid] = sse;
    threadgroup_barrier(mem_flags::mem_threadgroup);
    if (sid == 0) {
        float x = simd_sum((lane < 8) ? tg_sum[lane] : 0.0f);
        if (lane == 0) tg_sum[0] = x;
    }
    threadgroup_barrier(mem_flags::mem_threadgroup);
    float log_sum = log(tg_sum[0]);
    float lsm0 = 0.0f, p0 = 0.0f, local_ent = 0.0f, local_mp = 0.0f;
    if (n_sh_rows <= 256) {
        if ((int)tid < n_sh_rows && m0) {
            lsm0 = (z0 - max_v) - log_sum; p0 = exp(lsm0);
            local_ent -= p0 * lsm0; local_mp += p0;
        }
    } else {
        for (int r = s + (int)tid; r < e; r += 256) {
            if (mk[sh_a[r]]) {
                float lsm = (z_shop[r] - max_v) - log_sum; float p = exp(lsm);
                local_ent -= p * lsm; local_mp += p;
            }
        }
    }
    if (tid == 0 && n_neg_leg > 0) {
        float lsm_n = (-1e8f - max_v) - log_sum; float p_n = exp(lsm_n);
        local_ent -= (float)n_neg_leg * p_n * lsm_n; local_mp += (float)n_neg_leg * p_n;
    }
    float sent = simd_sum(local_ent), smp = simd_sum(local_mp);
    if (lane == 0) { tg_ent[sid] = sent; tg_mp[sid] = smp; }
    threadgroup_barrier(mem_flags::mem_threadgroup);
    if (sid == 0) {
        float x_ent = simd_sum((lane < 8) ? tg_ent[lane] : 0.0f);
        float x_mp  = simd_sum((lane < 8) ? tg_mp[lane]  : 0.0f);
        if (lane == 0) {
            tg_ent[0] = x_ent; tg_mp[0] = x_mp;
            float lp = (tg_act_val - max_v) - log_sum;
            float log_ratio = lp - olp_all[b_orig];
            float ratio = exp(log_ratio);
            float adv = (adv_all[b_orig] - adv_stat[0]) * adv_stat[1];
            float lo = 1.0f - clip_rng, hi = 1.0f + clip_rng;
            float s1 = adv * ratio, rc = clamp(ratio, lo, hi), s2 = adv * rc;
            float dc = (ratio > lo && ratio < hi) ? 1.0f : 0.0f;
            float w1 = (s1 < s2) ? 1.0f : ((s1 == s2) ? 0.5f : 0.0f);
            float w2 = (s2 < s1) ? 1.0f : ((s1 == s2) ? 0.5f : 0.0f);
            float g_mult = w1 + w2 * dc;
            tg_glp = (g_mult == 0.0f && !isnan(ratio)) ? 0.0f : (-(1.0f / (float)B) * g_mult * adv * ratio);
            bool bad = isnan(ratio) || isnan(s1) || isnan(s2);
            mb_rows[4 * b + 0] = bad ? NAN : -min(s1, s2);
            mb_rows[4 * b + 1] = -x_ent;
            mb_rows[4 * b + 2] = bad ? NAN : ((fabs(ratio - 1.0f) > clip_rng) ? 1.0f : 0.0f);
            mb_rows[4 * b + 3] = (ratio - 1.0f) - log_ratio;
        }
    }
    threadgroup_barrier(mem_flags::mem_threadgroup);
    if (hrow >= 0) {
        device float* gso = g_slot_out + (size_t)hrow * N_SLOTS;
        for (int a = (int)tid; a < N_SLOTS; a += 256) gso[a] = 0.0f;
    }
    float H = tg_ent[0], sum_mp = tg_mp[0], g_lp = tg_glp, g_ent = g_ent_val;
    if (n_sh_rows <= 256) {
        if ((int)tid < n_sh_rows) {
            float gl = 0.0f;
            if (m0) {
                float d_lp = ((a0 == act) ? 1.0f : 0.0f) - p0;
                float d_ent = -p0 * ((lsm0 + 1.0f) + H - sum_mp);
                gl = g_lp * d_lp + g_ent * d_ent;
            }
            g_z_shop[s + (int)tid] = gl;
        }
    } else {
        for (int r = s + (int)tid; r < e; r += 256) {
            int a = sh_a[r]; float gl = 0.0f;
            if (mk[a]) {
                float lsm = (z_shop[r] - max_v) - log_sum; float p = exp(lsm);
                float d_lp = ((a == act) ? 1.0f : 0.0f) - p;
                float d_ent = -p * ((lsm + 1.0f) + H - sum_mp);
                gl = g_lp * d_lp + g_ent * d_ent;
            }
            g_z_shop[r] = gl;
        }
    }
}

kernel void na_logits_cat_ppo_bwd_compact(
    device const float* eff_lg      [[buffer(0)]],
    device const float* menu_all    [[buffer(1)]],
    device const int*   hand_row    [[buffer(2)]],
    device const uchar* shop_all    [[buffer(3)]],
    device const int*   sh_offs     [[buffer(4)]],
    device const int*   sh_a        [[buffer(5)]],
    device const uchar* masks_all   [[buffer(6)]],
    device const int*   bi          [[buffer(7)]],
    device const int*   act_all     [[buffer(8)]],
    device const float* lse_in      [[buffer(9)]],
    device const float* ent_in      [[buffer(10)]],
    device const float* g_lp_in     [[buffer(11)]],
    device float*       g_base_lg   [[buffer(12)]],
    device float*       g_slot_out  [[buffer(13)]],
    device float*       g_z_shop    [[buffer(14)]],
    device float*       part_gmw    [[buffer(15)]],
    constant float&     g_ent_val   [[buffer(16)]],
    device const int*   nonshop_row [[buffer(17)]],
    device const float* z_shop      [[buffer(18)]],
    device bfloat*      g_base_lg16 [[buffer(19)]],
    uint b    [[threadgroup_position_in_grid]],
    uint tid  [[thread_index_in_threadgroup]],
    uint lane [[thread_index_in_simdgroup]],
    uint sid  [[simdgroup_index_in_threadgroup]])
{
    int b_orig = bi[b];
    const device uchar* mk = masks_all + (size_t)b_orig * A_DIM;
    uchar is_shop = shop_all[b_orig];
    int hrow = hand_row[b];
    int act = act_all[b_orig];
    float max_v = lse_in[2 * b + 0];
    float log_sum = lse_in[2 * b + 1];
    float H = ent_in[b];
    float g_lp = g_lp_in[b];
    float g_ent = g_ent_val;
    threadgroup float tg_red[8];

    if (!is_shop) {
        int ns_row = nonshop_row[b];
        const device float* elg = eff_lg + (size_t)ns_row * A_DIM;
        device float* gblg = g_base_lg + (size_t)ns_row * A_DIM;
        device bfloat* gblg16 = g_base_lg16 + (size_t)ns_row * A_DIM;
        const device float* mn = menu_all + (size_t)b_orig * N_SLOTS * 5;
        device float* gso = (hrow >= 0) ? (g_slot_out + (size_t)hrow * N_SLOTS) : nullptr;
        float lsm_v[9], p_v[9]; uchar mks[9]; float local_mp = 0.0f;
        #pragma unroll
        for (int i = 0; i < 9; i++) {
            int a = i * 256 + (int)tid; uchar m = mk[a]; mks[i] = m;
            if (m) {
                float lsm = (elg[a] - max_v) - log_sum; float p = exp(lsm);
                lsm_v[i] = lsm; p_v[i] = p; local_mp += p;
            }
        }
        float smp = simd_sum(local_mp);
        if (lane == 0) tg_red[sid] = smp;
        threadgroup_barrier(mem_flags::mem_threadgroup);
        if (sid == 0) {
            float x = simd_sum((lane < 8) ? tg_red[lane] : 0.0f);
            if (lane == 0) tg_red[0] = x;
        }
        threadgroup_barrier(mem_flags::mem_threadgroup);
        float sum_mp = tg_red[0];
        float l_gmw[5] = {0,0,0,0,0};
        threadgroup float tg_mw[8][5];
        #pragma unroll
        for (int i = 0; i < 9; i++) {
            int a = i * 256 + (int)tid; float gl = 0.0f;
            if (mks[i]) {
                float p = p_v[i];
                float d_lp = ((a == act) ? 1.0f : 0.0f) - p;
                float d_ent = -p * ((lsm_v[i] + 1.0f) + H - sum_mp);
                gl = g_lp * d_lp + g_ent * d_ent;
            }
            gblg[a] = gl;
            gblg16[a] = bfloat(gl);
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
        for (int k = 0; k < 5; k++) {
            float sk = simd_sum(l_gmw[k]);
            if (lane == 0) tg_mw[sid][k] = sk;
        }
        threadgroup_barrier(mem_flags::mem_threadgroup);
        if (sid == 0 && lane < 5) {
            float s = 0.0f;
            for (int r = 0; r < 8; r++) s += tg_mw[r][lane];
            part_gmw[(size_t)ns_row * 5 + lane] = s;
        }
        return;
    }

    int s = sh_offs[b], e = sh_offs[b + 1], n_sh_rows = e - s, local_n_leg = 0;
    #pragma unroll
    for (int i = 0; i < 9; i++) local_n_leg += (mk[i * 256 + (int)tid] != 0) ? 1 : 0;
    float lsm0 = 0.0f, p0 = 0.0f, local_mp = 0.0f; uchar m0 = 0; int a0 = -1, local_n_sh_leg = 0;
    for (int r = s + (int)tid; r < e; r += 256) {
        int a = sh_a[r]; uchar m = mk[a]; float lsm = 0.0f, p = 0.0f;
        if (m) { local_n_sh_leg++; lsm = (z_shop[r] - max_v) - log_sum; p = exp(lsm); local_mp += p; }
        if (r == s + (int)tid) { a0 = a; m0 = m; lsm0 = lsm; p0 = p; }
    }
    threadgroup int tg_nl[8], tg_nsh[8];
    int snl = simd_sum(local_n_leg), snsh = simd_sum(local_n_sh_leg);
    float smp = simd_sum(local_mp);
    if (lane == 0) { tg_nl[sid] = snl; tg_nsh[sid] = snsh; tg_red[sid] = smp; }
    threadgroup_barrier(mem_flags::mem_threadgroup);
    if (sid == 0) {
        int tl = simd_sum((lane < 8) ? tg_nl[lane] : 0);
        int tsh = simd_sum((lane < 8) ? tg_nsh[lane] : 0);
        float x = simd_sum((lane < 8) ? tg_red[lane] : 0.0f);
        if (lane == 0) {
            int n_neg = tl - tsh;
            if (n_neg > 0) x += (float)n_neg * exp((-1e8f - max_v) - log_sum);
            tg_red[0] = x;
        }
    }
    threadgroup_barrier(mem_flags::mem_threadgroup);
    float sum_mp = tg_red[0];
    if (hrow >= 0) {
        device float* gso = g_slot_out + (size_t)hrow * N_SLOTS;
        for (int a = (int)tid; a < N_SLOTS; a += 256) gso[a] = 0.0f;
    }
    if (n_sh_rows <= 256) {
        if ((int)tid < n_sh_rows) {
            float gl = 0.0f;
            if (m0) {
                float d_lp = ((a0 == act) ? 1.0f : 0.0f) - p0;
                float d_ent = -p0 * ((lsm0 + 1.0f) + H - sum_mp);
                gl = g_lp * d_lp + g_ent * d_ent;
            }
            g_z_shop[s + (int)tid] = gl;
        }
    } else {
        for (int r = s + (int)tid; r < e; r += 256) {
            int a = sh_a[r]; float gl = 0.0f;
            if (mk[a]) {
                float lsm = (z_shop[r] - max_v) - log_sum; float p = exp(lsm);
                float d_lp = ((a == act) ? 1.0f : 0.0f) - p;
                float d_ent = -p * ((lsm + 1.0f) + H - sum_mp);
                gl = g_lp * d_lp + g_ent * d_ent;
            }
            g_z_shop[r] = gl;
        }
    }
}

// Fused Shop NA producer kernels (zero standalone activation/grad casts!)
template <typename T16>
inline void na_sh_ctx_prep_impl(
    device const float* latent_pi, device const float* vf_flat_all,
    device const int* jk_all, device const float* held_j_all,
    device const int* it_key_all, device const int* n_it_all,
    device const int* sh_dec_b, device const int* sh_dec_bi,
    device const float* key_emb, device const float* offer_w, device const float* offer_b,
    device float* e_it_out, device float* off_top_out, device T16* ctx_in_16,
    int D_vf_flat, device float* x_it_out, uint d_idx, uint tid)
{
    int b_loc = sh_dec_b[d_idx];
    int b_orig = sh_dec_bi[d_idx];
    const device float* vf = vf_flat_all + (size_t)b_orig * D_vf_flat;
    device T16* ctx = ctx_in_16 + (size_t)d_idx * SHOP_CTX_IN;

    ctx[tid] = T16(latent_pi[(size_t)b_loc * H_TRUNK + tid]);
    for (int k = (int)tid; k < 235; k += H_TRUNK) ctx[H_TRUNK + k] = T16(vf[33 + k]);
    if (tid < 120) ctx[H_TRUNK + 235 + tid] = T16(vf[449 + tid]);
    if (tid < 28) ctx[H_TRUNK + 355 + tid] = T16(vf[0 + tid]);
    if (tid < 8) {
        float acc = 0.0f;
        for (int j = 0; j < 8; j++) {
            float hj = held_j_all[(size_t)b_orig * 8 + j];
            if (hj != 0.0f) {
                int k = jk_all[(size_t)b_orig * 8 + j];
                acc = fma(key_emb[(size_t)k * 8 + tid], hj, acc);
            }
        }
        ctx[H_TRUNK + 383 + tid] = T16(acc);
    }
    int n_it = n_it_all[b_orig];
    if (tid < 16) {
        int o = (int)tid;
        const device float* ow = offer_w + o * 16;
        float ob = offer_b[o];
        float sum_e = 0.0f, max_e = -2.0f;
        for (int i = 0; i < 10; i++) {
            int ik = it_key_all[(size_t)b_orig * 10 + i];
            const device float* emb_r = key_emb + (size_t)ik * 8;
            const device float* it_r = vf + 644 + i * 9 + 1;
            x_it_out[((size_t)d_idx * 10 + i) * 16 + o] = (i < n_it) ? ((o < 8) ? emb_r[o] : it_r[o - 8]) : 0.0f;
            float acc = ob;
            for (int k = 0; k < 8; k++) acc = fma(ow[k], emb_r[k], acc);
            for (int k = 0; k < 8; k++) acc = fma(ow[8 + k], it_r[k], acc);
            float ev = tanh(acc);
            e_it_out[((size_t)d_idx * 10 + i) * 16 + o] = ev;
            if (i < n_it) {
                sum_e += ev;
                if (ev > max_e) max_e = ev;
            }
        }
        float top_v = (n_it > 0) ? max_e : 0.0f;
        off_top_out[(size_t)d_idx * 16 + o] = top_v;
        ctx[H_TRUNK + 391 + o] = T16(sum_e);
        ctx[H_TRUNK + 407 + o] = T16(top_v);
    }
}
kernel void na_sh_ctx_prep_fp16(
    device const float* a [[buffer(0)]], device const float* b [[buffer(1)]],
    device const int* c [[buffer(2)]], device const float* d [[buffer(3)]],
    device const int* e [[buffer(4)]], device const int* f [[buffer(5)]],
    device const int* g [[buffer(6)]], device const int* h [[buffer(7)]],
    device const float* i [[buffer(8)]], device const float* j [[buffer(9)]],
    device const float* k [[buffer(10)]], device float* l [[buffer(11)]],
    device float* m [[buffer(12)]], device half* n [[buffer(13)]],
    constant int& o [[buffer(14)]], device float* p [[buffer(15)]],
    uint d_idx [[threadgroup_position_in_grid]], uint tid [[thread_index_in_threadgroup]]) {
    na_sh_ctx_prep_impl<half>(a,b,c,d,e,f,g,h,i,j,k,l,m,n,o,p,d_idx,tid);
}
kernel void na_sh_ctx_prep_bf16(
    device const float* a [[buffer(0)]], device const float* b [[buffer(1)]],
    device const int* c [[buffer(2)]], device const float* d [[buffer(3)]],
    device const int* e [[buffer(4)]], device const int* f [[buffer(5)]],
    device const int* g [[buffer(6)]], device const int* h [[buffer(7)]],
    device const float* i [[buffer(8)]], device const float* j [[buffer(9)]],
    device const float* k [[buffer(10)]], device float* l [[buffer(11)]],
    device float* m [[buffer(12)]], device bfloat* n [[buffer(13)]],
    constant int& o [[buffer(14)]], device float* p [[buffer(15)]],
    uint d_idx [[threadgroup_position_in_grid]], uint tid [[thread_index_in_threadgroup]]) {
    na_sh_ctx_prep_impl<bfloat>(a,b,c,d,e,f,g,h,i,j,k,l,m,n,o,p,d_idx,tid);
}

template <typename T16>
inline void na_sh_gather_impl(
    device const float* rows_nokey, device const int* keys_all, device const int* row_src,
    device const float* emb_w, device float* out_x, device T16* out_x_16, int n_s, uint2 gid)
{
    int c = (int)gid.x, r = (int)gid.y;
    if (c >= 115 || r >= n_s) return;
    int s = row_src[r];
    float v = (c < 107) ? rows_nokey[(size_t)s * 107 + c] : emb_w[(size_t)keys_all[s] * 8 + (c - 107)];
    size_t idx = (size_t)r * 115 + c;
    out_x[idx] = v;
    out_x_16[idx] = T16(v);
}
kernel void na_sh_gather_fp16(
    device const float* a [[buffer(0)]], device const int* b [[buffer(1)]],
    device const int* c [[buffer(2)]], device const float* d [[buffer(3)]],
    device float* e [[buffer(4)]], constant int& n_s [[buffer(5)]],
    device half* f [[buffer(6)]], uint2 gid [[thread_position_in_grid]]) {
    na_sh_gather_impl<half>(a,b,c,d,e,f,n_s,gid);
}
kernel void na_sh_gather_bf16(
    device const float* a [[buffer(0)]], device const int* b [[buffer(1)]],
    device const int* c [[buffer(2)]], device const float* d [[buffer(3)]],
    device float* e [[buffer(4)]], constant int& n_s [[buffer(5)]],
    device bfloat* f [[buffer(6)]], uint2 gid [[thread_position_in_grid]]) {
    na_sh_gather_impl<bfloat>(a,b,c,d,e,f,n_s,gid);
}

template <typename T16>
inline void na_sh_row_tanh_impl(
    device float* sh_a1, device const float* row_b, device const float* ctx_out,
    device const int* sh_b, int n_s, device T16* sh_a1_16, uint2 gid)
{
    int h = (int)gid.x, r = (int)gid.y;
    if (h >= H_HEAD || r >= n_s) return;
    int d = sh_b[r];
    size_t idx = (size_t)r * H_HEAD + h;
    float v = tanh(sh_a1[idx] + row_b[h] + ctx_out[(size_t)d * H_HEAD + h]);
    sh_a1[idx] = v;
    sh_a1_16[idx] = T16(v);
}
kernel void na_sh_row_tanh_fp16(
    device float* a [[buffer(0)]], device const float* b [[buffer(1)]],
    device const float* c [[buffer(2)]], device const int* d [[buffer(3)]],
    constant int& n_s [[buffer(4)]], device half* e [[buffer(5)]], uint2 gid [[thread_position_in_grid]]) {
    na_sh_row_tanh_impl<half>(a,b,c,d,n_s,e,gid);
}
kernel void na_sh_row_tanh_bf16(
    device float* a [[buffer(0)]], device const float* b [[buffer(1)]],
    device const float* c [[buffer(2)]], device const int* d [[buffer(3)]],
    constant int& n_s [[buffer(4)]], device bfloat* e [[buffer(5)]], uint2 gid [[thread_position_in_grid]]) {
    na_sh_row_tanh_impl<bfloat>(a,b,c,d,n_s,e,gid);
}

kernel void na_sh_out_bwd_bf16(
    device const float* g_z [[buffer(0)]], device const float* sh_a2 [[buffer(1)]],
    device const float* out_w [[buffer(2)]], device float* g_sh_h2 [[buffer(3)]],
    constant int& n_s [[buffer(4)]], device bfloat* g_sh_h2_16 [[buffer(5)]],
    uint2 gid [[thread_position_in_grid]])
{
    int h = (int)gid.x, r = (int)gid.y;
    if (h >= H_HEAD || r >= n_s) return;
    size_t idx = (size_t)r * H_HEAD + h;
    float a = sh_a2[idx];
    float gh = g_z[r] * out_w[h] * (1.0f - a * a);
    g_sh_h2[idx] = gh;
    g_sh_h2_16[idx] = bfloat(gh);
}

kernel void na_csr_sum_bf16(
    device const float* h [[buffer(0)]], device const int* offs [[buffer(1)]],
    device bfloat* out_16 [[buffer(2)]], constant int& D [[buffer(3)]],
    uint2 gid [[thread_position_in_grid]])
{
    int j = (int)gid.x, b = (int)gid.y;
    if (j >= D) return;
    int s = offs[b], e = offs[b + 1];
    float acc = 0.0f;
    for (int r = s; r < e; r++) acc += h[(size_t)r * D + j];
    out_16[(size_t)b * D + j] = bfloat(acc);
}

DEF_NA_MM(na_mm_f16_f16_64x64,  half,   half,   64, 64)
DEF_NA_MM(na_mm_f16_f16_64x32,  half,   half,   64, 32)
DEF_NA_MM(na_mm_f16_f16_32x32,  half,   half,   32, 32)
DEF_NA_MM(na_mm_b16_b16_64x64,  bfloat, bfloat, 64, 64)
DEF_NA_MM(na_mm_b16_b16_64x32,  bfloat, bfloat, 64, 32)
DEF_NA_MM(na_mm_b16_b16_32x32,  bfloat, bfloat, 32, 32)
DEF_NA_MM(na_mm_b16_f16_64x64,  bfloat, half,   64, 64)
DEF_NA_MM(na_mm_b16_f16_64x32,  bfloat, half,   64, 32)
DEF_NA_MM(na_mm_b16_f16_32x32,  bfloat, half,   32, 32)
)";

// ---------------------------------------------------------------------------
// Metal Trainer Engine Class
// ---------------------------------------------------------------------------
struct GEMMKey {
    uint8_t tA, tB, beta1;
    int M, N, K;
    bool operator==(const GEMMKey& o) const {
        return tA == o.tA && tB == o.tB && beta1 == o.beta1 && M == o.M && N == o.N && K == o.K;
    }
};
struct GEMMKeyHash {
    size_t operator()(const GEMMKey& k) const {
        size_t h = ((size_t)k.tA << 2) | ((size_t)k.tB << 1) | k.beta1;
        h ^= (size_t)k.M * 2654435761ULL;
        h ^= (size_t)k.N * 2246822519ULL;
        h ^= (size_t)k.K * 3266489917ULL;
        return h;
    }
};

struct MetalTrainerEngine {
    id<MTLDevice> dev = nil;
    id<MTLCommandQueue> queue = nil;
    id<MTLLibrary> lib = nil;

    // Pipelines
    id<MTLComputePipelineState> p_actor_wz = nil;
    id<MTLComputePipelineState> p_critic_pre = nil;
    id<MTLComputePipelineState> p_sparse_ln = nil;
    id<MTLComputePipelineState> p_compact_pi_ln = nil;
    id<MTLComputePipelineState> p_emb_pi_jk_bwd = nil;
    id<MTLComputePipelineState> p_bias_wz_silu = nil;
    id<MTLComputePipelineState> p_silu_bwd = nil;
    id<MTLComputePipelineState> p_col_part = nil;
    id<MTLComputePipelineState> p_col_sum = nil;
    id<MTLComputePipelineState> p_col_part_par = nil;
    id<MTLComputePipelineState> p_col_sum_par = nil;
    id<MTLComputePipelineState> p_sparse_bwd = nil;
    id<MTLComputePipelineState> p_prep_slot_w = nil;
    id<MTLComputePipelineState> p_slot_oh = nil;
    id<MTLComputePipelineState> p_add_row_bias = nil;
    id<MTLComputePipelineState> p_slot_fwd = nil;
    id<MTLComputePipelineState> p_slot_fwd_fast = nil;
    id<MTLComputePipelineState> p_slot_fwd_act[5] = {};
    id<MTLComputePipelineState> p_slot_bwd = nil;
    id<MTLComputePipelineState> p_slot_bwd_act[5] = {};
    id<MTLComputePipelineState> p_slot_fwd_silu_fast = nil;
    id<MTLComputePipelineState> p_slot_bwd_silu_fast = nil;
    id<MTLComputePipelineState> p_slot_center = nil;
    id<MTLComputePipelineState> p_add_phase_bias = nil;
    id<MTLComputePipelineState> p_phase_bias_bwd = nil;
    id<MTLComputePipelineState> p_slot_red_p1 = nil;
    id<MTLComputePipelineState> p_slot_red = nil;
    id<MTLComputePipelineState> p_gather_128 = nil;
    id<MTLComputePipelineState> p_scatter_zero_128 = nil;
    id<MTLComputePipelineState> p_scatter_add = nil;
    id<MTLComputePipelineState> p_sh_gather = nil;
    id<MTLComputePipelineState> p_sh_ctx_fwd = nil;
    id<MTLComputePipelineState> p_sh_row_tanh = nil;
    id<MTLComputePipelineState> p_sh_mid_out = nil;
    id<MTLComputePipelineState> p_sh_out_bwd = nil;
    id<MTLComputePipelineState> p_sh_out_red_p1 = nil;
    id<MTLComputePipelineState> p_sh_out_red_p2 = nil;
    id<MTLComputePipelineState> p_tanh_bwd = nil;
    id<MTLComputePipelineState> p_csr_sum = nil;
    id<MTLComputePipelineState> p_row_w_emb = nil;
    id<MTLComputePipelineState> p_mv_gather = nil;
    id<MTLComputePipelineState> p_mv_row_w_emb = nil;
    id<MTLComputePipelineState> p_hmv_gather = nil;
    id<MTLComputePipelineState> p_scatter_f32 = nil;
    id<MTLComputePipelineState> p_gather_f32 = nil;
    id<MTLComputePipelineState> p_sh_ctx_bwd = nil;
    id<MTLComputePipelineState> p_sh_off_gw = nil;
    id<MTLComputePipelineState> p_sh_off_gw_par = nil;
    id<MTLComputePipelineState> p_emb_shop_bwd = nil;
    id<MTLComputePipelineState> p_vf_pool_ln = nil;
    id<MTLComputePipelineState> p_vf_val_loss = nil;
    id<MTLComputePipelineState> p_vf_val_red_p1 = nil;
    id<MTLComputePipelineState> p_vf_val_red_p2 = nil;
    id<MTLComputePipelineState> p_vf_ln_dx = nil;
    id<MTLComputePipelineState> p_vf_ln_bwd = nil;
    id<MTLComputePipelineState> p_vf_csr_bwd = nil;
    id<MTLComputePipelineState> p_emb_vf_bwd = nil;
    id<MTLComputePipelineState> p_adv_stats = nil;
    id<MTLComputePipelineState> p_logits_fused = nil;
    id<MTLComputePipelineState> p_logits_fwd = nil;
    id<MTLComputePipelineState> p_logits_bwd = nil;
    id<MTLComputePipelineState> p_logits_fused_mv = nil;
    id<MTLComputePipelineState> p_logits_fwd_mv = nil;
    id<MTLComputePipelineState> p_logits_bwd_mv = nil;
    id<MTLComputePipelineState> p_ppo_stats = nil;
    id<MTLComputePipelineState> p_grad_norm = nil;
    id<MTLComputePipelineState> p_clip_red = nil;
    id<MTLComputePipelineState> p_adam = nil;

    // Model dimensions
    int d_pi = 12439;
    bool fast_tanh = false;
    bool fast_silu = false; // opt-in fast SiLU slot kernels; used only when slot_act == 4
    int slot_act = 0; // 0=tanh, 1=softsign, 2=leaky_relu, 3=hardtanh, 4=silu
    // Opt-in Tier B Metal 4 Neural Accelerators (0=off, 1=hybrid FP16-fwd/BF16-bwd)
    int na_mode = 0;
    bool na_ready = false;
    int cap_na_B = 0;
    int cap_na_ns = 0;
    id<MTLLibrary> lib_na = nil;
    id<MTLComputePipelineState> p_na_cast_f16 = nil, p_na_cast_b16 = nil;
    id<MTLComputePipelineState> p_na_actor_wz_f16 = nil, p_na_actor_wz_b16 = nil;
    id<MTLComputePipelineState> p_na_sparse_ln_f16 = nil, p_na_sparse_ln_b16 = nil;
    id<MTLComputePipelineState> p_na_compact_pi_ln_f16 = nil, p_na_compact_pi_ln_b16 = nil;
    id<MTLComputePipelineState> p_na_bias_silu_f16 = nil, p_na_bias_silu_b16 = nil;
    id<MTLComputePipelineState> p_na_silu_bwd_b16 = nil;
    id<MTLComputePipelineState> p_na_gather128_f16 = nil, p_na_gather128_b16 = nil;
    id<MTLComputePipelineState> p_na_critic_pre_f16 = nil, p_na_critic_pre_b16 = nil;
    id<MTLComputePipelineState> p_na_vf_pool_ln_f16 = nil, p_na_vf_pool_ln_b16 = nil;
    id<MTLComputePipelineState> p_na_vf_val_loss_b16 = nil;
    id<MTLComputePipelineState> p_na_logits_fused = nil, p_na_logits_bwd = nil;
    id<MTLComputePipelineState> p_na_sh_ctx_prep_f16 = nil, p_na_sh_ctx_prep_b16 = nil;
    id<MTLComputePipelineState> p_na_sh_gather_f16 = nil, p_na_sh_gather_b16 = nil;
    id<MTLComputePipelineState> p_na_sh_row_tanh_f16 = nil, p_na_sh_row_tanh_b16 = nil;
    id<MTLComputePipelineState> p_na_sh_out_bwd_b16 = nil, p_na_csr_sum_b16 = nil;
    id<MTLComputePipelineState> p_na_f16_64_NN = nil, p_na_f16_64_NT = nil, p_na_f16_64_TN = nil;
    id<MTLComputePipelineState> p_na_f16_32_NN = nil, p_na_f16_32_NT = nil, p_na_f16_32_TN = nil;
    id<MTLComputePipelineState> p_na_f16_32x32_NN = nil, p_na_f16_32x32_NT = nil, p_na_f16_32x32_TN = nil;
    id<MTLComputePipelineState> p_na_b16_64_NN = nil, p_na_b16_64_NT = nil, p_na_b16_64_TN = nil;
    id<MTLComputePipelineState> p_na_b16_32_NN = nil, p_na_b16_32_NT = nil, p_na_b16_32_TN = nil;
    id<MTLComputePipelineState> p_na_b16_32x32_NN = nil, p_na_b16_32x32_NT = nil, p_na_b16_32x32_TN = nil;
    id<MTLComputePipelineState> p_na_bf_64_NN = nil, p_na_bf_64_NT = nil, p_na_bf_64_TN = nil;
    id<MTLComputePipelineState> p_na_bf_32_NN = nil, p_na_bf_32_NT = nil, p_na_bf_32_TN = nil;
    id<MTLComputePipelineState> p_na_bf_32x32_NN = nil, p_na_bf_32x32_NT = nil, p_na_bf_32x32_TN = nil;

    // 2-byte NA scratch buffers
    id<MTLBuffer> b_na_pi_w_eff = nil, b_na_vf_w_eff = nil;
    id<MTLBuffer> b_na_act_w = nil, b_na_pi_lin2_w = nil, b_na_vf_lin2_w = nil;
    id<MTLBuffer> b_na_sh_ctx_w = nil, b_na_sh_row_w = nil, b_na_sh_mid_w = nil, b_na_vf_sh_row_w = nil;
    id<MTLBuffer> b_na_xhat = nil, b_na_vf_xhat = nil;
    id<MTLBuffer> b_na_pi_a1 = nil, b_na_latent_pi = nil, b_na_lat_ns = nil, b_na_vf_a1 = nil;
    id<MTLBuffer> b_na_g_base_lg = nil, b_na_g_pi_z2 = nil, b_na_g_pi_z1 = nil;
    id<MTLBuffer> b_na_g_vf_z2 = nil, b_na_g_vf_z1 = nil;
    id<MTLBuffer> b_na_sh_ctx_in = nil, b_na_g_sh_ctx_out = nil;
    id<MTLBuffer> b_na_sh_x = nil, b_na_vf_sh_x = nil, b_na_sh_a1 = nil, b_na_g_sh_h2 = nil;

    void init_na_pipelines() {
        if (na_ready) return;
        MTLCompileOptions *opts4 = [MTLCompileOptions new];
        if (@available(macOS 26.0, *)) {
            opts4.languageVersion = MTLLanguageVersion4_0;
        } else {
            return;
        }
        if (@available(macOS 15.0, *)) {
            opts4.mathMode = MTLMathModeSafe;
            opts4.mathFloatingPointFunctions = MTLMathFloatingPointFunctionsPrecise;
        }
        opts4.preprocessorMacros = @{ @"TRUNK_W": @(trunk_w), @"HEAD_W": @(head_w), @"COMPACT_ACTOR": @(compact_actor) };
        NSError *err = nil;
        lib_na = [dev newLibraryWithSource:kMetal4NaMSL options:opts4 error:&err];
        if (!lib_na) {
            fprintf(stderr, "[v3_metal_train] Metal 4 NA compile error: %s\n", err.localizedDescription.UTF8String);
            return;
        }
        bool ok = true;
        auto mk = [&](NSString *nm) -> id<MTLComputePipelineState> {
            id<MTLFunction> fn = [lib_na newFunctionWithName:nm];
            NSError *e = nil;
            id<MTLComputePipelineState> pso = fn ? [dev newComputePipelineStateWithFunction:fn error:&e] : nil;
            if (!pso) {
                fprintf(stderr, "[v3_metal_train] Metal 4 NA pipeline error (%s): %s\n",
                        nm.UTF8String, e ? e.localizedDescription.UTF8String : "missing function");
                ok = false;
            }
            return pso;
        };
        p_na_cast_f16 = mk(@"na_cast_f32_to_fp16"); p_na_cast_b16 = mk(@"na_cast_f32_to_bf16");
        p_na_actor_wz_f16 = mk(@"na_actor_wz_precomp_fp16"); p_na_actor_wz_b16 = mk(@"na_actor_wz_precomp_bf16");
        p_na_sparse_ln_f16 = mk(@"na_sparse_ln_fp16"); p_na_sparse_ln_b16 = mk(@"na_sparse_ln_bf16");
        p_na_compact_pi_ln_f16 = mk(@"na_compact_pi_ln_fp16"); p_na_compact_pi_ln_b16 = mk(@"na_compact_pi_ln_bf16");
        p_na_bias_silu_f16 = mk(@"na_bias_wz_silu_fp16"); p_na_bias_silu_b16 = mk(@"na_bias_wz_silu_bf16");
        p_na_silu_bwd_b16 = mk(@"na_silu_bwd_bf16");
        p_na_gather128_f16 = mk(@"na_gather_rows_128_fp16"); p_na_gather128_b16 = mk(@"na_gather_rows_128_bf16");
        p_na_critic_pre_f16 = mk(@"na_critic_precomp_fp16"); p_na_critic_pre_b16 = mk(@"na_critic_precomp_bf16");
        p_na_vf_pool_ln_f16 = mk(@"na_critic_pool_ln_fp16"); p_na_vf_pool_ln_b16 = mk(@"na_critic_pool_ln_bf16");
        p_na_vf_val_loss_b16 = mk(@"na_critic_val_loss_bf16");
        p_na_logits_fused = mk(@"na_logits_cat_ppo_fwd_bwd"); p_na_logits_bwd = mk(@"na_logits_cat_ppo_bwd_compact");
        p_na_sh_ctx_prep_f16 = mk(@"na_sh_ctx_prep_fp16"); p_na_sh_ctx_prep_b16 = mk(@"na_sh_ctx_prep_bf16");
        p_na_sh_gather_f16 = mk(@"na_sh_gather_fp16"); p_na_sh_gather_b16 = mk(@"na_sh_gather_bf16");
        p_na_sh_row_tanh_f16 = mk(@"na_sh_row_tanh_fp16"); p_na_sh_row_tanh_b16 = mk(@"na_sh_row_tanh_bf16");
        p_na_sh_out_bwd_b16 = mk(@"na_sh_out_bwd_bf16"); p_na_csr_sum_b16 = mk(@"na_csr_sum_bf16");
        p_na_f16_64_NN = mk(@"na_mm_f16_f16_64x64_NN"); p_na_f16_64_NT = mk(@"na_mm_f16_f16_64x64_NT"); p_na_f16_64_TN = mk(@"na_mm_f16_f16_64x64_TN");
        p_na_f16_32_NN = mk(@"na_mm_f16_f16_64x32_NN"); p_na_f16_32_NT = mk(@"na_mm_f16_f16_64x32_NT"); p_na_f16_32_TN = mk(@"na_mm_f16_f16_64x32_TN");
        p_na_f16_32x32_NN = mk(@"na_mm_f16_f16_32x32_NN"); p_na_f16_32x32_NT = mk(@"na_mm_f16_f16_32x32_NT"); p_na_f16_32x32_TN = mk(@"na_mm_f16_f16_32x32_TN");
        p_na_b16_64_NN = mk(@"na_mm_b16_b16_64x64_NN"); p_na_b16_64_NT = mk(@"na_mm_b16_b16_64x64_NT"); p_na_b16_64_TN = mk(@"na_mm_b16_b16_64x64_TN");
        p_na_b16_32_NN = mk(@"na_mm_b16_b16_64x32_NN"); p_na_b16_32_NT = mk(@"na_mm_b16_b16_64x32_NT"); p_na_b16_32_TN = mk(@"na_mm_b16_b16_64x32_TN");
        p_na_b16_32x32_NN = mk(@"na_mm_b16_b16_32x32_NN"); p_na_b16_32x32_NT = mk(@"na_mm_b16_b16_32x32_NT"); p_na_b16_32x32_TN = mk(@"na_mm_b16_b16_32x32_TN");
        p_na_bf_64_NN  = mk(@"na_mm_b16_f16_64x64_NN"); p_na_bf_64_NT  = mk(@"na_mm_b16_f16_64x64_NT"); p_na_bf_64_TN  = mk(@"na_mm_b16_f16_64x64_TN");
        p_na_bf_32_NN  = mk(@"na_mm_b16_f16_64x32_NN"); p_na_bf_32_NT  = mk(@"na_mm_b16_f16_64x32_NT"); p_na_bf_32_TN  = mk(@"na_mm_b16_f16_64x32_TN");
        p_na_bf_32x32_NN = mk(@"na_mm_b16_f16_32x32_NN"); p_na_bf_32x32_NT = mk(@"na_mm_b16_f16_32x32_NT"); p_na_bf_32x32_TN = mk(@"na_mm_b16_f16_32x32_TN");

        b_na_pi_w_eff    = alloc_shared((size_t)trunk_w * d_pi_act * 2);
        b_na_vf_w_eff    = alloc_shared((size_t)trunk_w * d_vf * 2);
        b_na_act_w       = alloc_shared((size_t)A_DIM * trunk_w * 2);
        b_na_pi_lin2_w   = alloc_shared((size_t)trunk_w * trunk_w * 2);
        b_na_vf_lin2_w   = alloc_shared((size_t)trunk_w * trunk_w * 2);
        b_na_sh_ctx_w    = alloc_shared((size_t)head_w * shop_ctx_in * 2);
        b_na_sh_row_w    = alloc_shared((size_t)head_w * 115 * 2);
        b_na_sh_mid_w    = alloc_shared((size_t)head_w * head_w * 2);
        b_na_vf_sh_row_w = alloc_shared((size_t)head_w * 115 * 2);
        if (!ok || !b_na_pi_w_eff || !b_na_vf_w_eff || !b_na_act_w || !b_na_pi_lin2_w ||
            !b_na_vf_lin2_w || !b_na_sh_ctx_w || !b_na_sh_row_w || !b_na_sh_mid_w || !b_na_vf_sh_row_w) {
            lib_na = nil;
            na_ready = false;
            return;
        }
        na_ready = true;
    }

    // kind: 0 = f16xf16 (fwd hybrid), 1 = b16xb16 (all-bf16), 2 = b16xf16 (bwd hybrid)
    void encode_na_gemm(id<MTLCommandBuffer> cb, int kind, bool tA, bool tB, int M, int N, int K,
                        id<MTLBuffer> bA, id<MTLBuffer> bB, id<MTLBuffer> bC, size_t offC) {
        if (M <= 0 || N <= 0 || K <= 0) return;
        bool use32x32 = (M <= 64 && N <= 576) || (N <= 64 && M <= 1024);
        bool use64x32 = !use32x32 && ((N <= 128 && M <= 128) || (M < 256 && N < 256));
        int BM = use32x32 ? 32 : 64;
        int BN = (use32x32 || use64x32) ? 32 : 64;
        id<MTLComputePipelineState> pso = nil;
        if (kind == 0) {
            pso = use32x32 ? ((!tA && !tB) ? p_na_f16_32x32_NN : (!tA && tB) ? p_na_f16_32x32_NT : p_na_f16_32x32_TN)
                : use64x32 ? ((!tA && !tB) ? p_na_f16_32_NN    : (!tA && tB) ? p_na_f16_32_NT    : p_na_f16_32_TN)
                :            ((!tA && !tB) ? p_na_f16_64_NN    : (!tA && tB) ? p_na_f16_64_NT    : p_na_f16_64_TN);
        } else if (kind == 1) {
            pso = use32x32 ? ((!tA && !tB) ? p_na_b16_32x32_NN : (!tA && tB) ? p_na_b16_32x32_NT : p_na_b16_32x32_TN)
                : use64x32 ? ((!tA && !tB) ? p_na_b16_32_NN    : (!tA && tB) ? p_na_b16_32_NT    : p_na_b16_32_TN)
                :            ((!tA && !tB) ? p_na_b16_64_NN    : (!tA && tB) ? p_na_b16_64_NT    : p_na_b16_64_TN);
        } else {
            pso = use32x32 ? ((!tA && !tB) ? p_na_bf_32x32_NN  : (!tA && tB) ? p_na_bf_32x32_NT  : p_na_bf_32x32_TN)
                : use64x32 ? ((!tA && !tB) ? p_na_bf_32_NN     : (!tA && tB) ? p_na_bf_32_NT     : p_na_bf_32_TN)
                :            ((!tA && !tB) ? p_na_bf_64_NN     : (!tA && tB) ? p_na_bf_64_NT     : p_na_bf_64_TN);
        }
        id<MTLComputeCommandEncoder> enc = [cb computeCommandEncoder];
        [enc setComputePipelineState:pso];
        [enc setBuffer:bA offset:0 atIndex:0];
        [enc setBuffer:bB offset:0 atIndex:1];
        [enc setBuffer:bC offset:offC atIndex:2];
        [enc setBytes:&M length:4 atIndex:3];
        [enc setBytes:&N length:4 atIndex:4];
        [enc setBytes:&K length:4 atIndex:5];
        NSUInteger sw = pso.threadExecutionWidth;
        [enc dispatchThreadgroups:MTLSizeMake((N + BN - 1) / BN, (M + BM - 1) / BM, 1)
            threadsPerThreadgroup:MTLSizeMake(sw * 4, 1, 1)];
        [enc endEncoding];
    }

    void encode_cast16(id<MTLComputeCommandEncoder> enc, bool to_fp16,
                       id<MTLBuffer> src, size_t offSrc, id<MTLBuffer> dst, uint32_t N) {
        [enc setComputePipelineState:(to_fp16 ? p_na_cast_f16 : p_na_cast_b16)];
        [enc setBuffer:src offset:offSrc atIndex:0];
        [enc setBuffer:dst offset:0 atIndex:1];
        [enc setBytes:&N length:4 atIndex:2];
        [enc dispatchThreads:MTLSizeMake(N, 1, 1) threadsPerThreadgroup:MTLSizeMake(256, 1, 1)];
    }

    int d_pi_act = 3099;
    int d_pi_zero = 9340;
    int d_vf_flat = 919;
    int d_vf = 1055;
    int trunk_w = 128;
    int head_w = 64;
    int slot_in = 200;
    int shop_ctx_in = 551;
    int vf_tail = 136;
    int n_keys = 299;
    int hc_col_off = 268;
    int has_move_head = 0;
    int has_tarot_steps = 0;
    int has_hmove_head = 0;
    int has_hmove_anchor = 0;
    int has_jmove_anchor = 0;
    int has_move_phase_bias = 0;
    int has_slot_center = 0;
    int compact_actor = 0;
    float pi_ln_eps = 1e-5f;
    float vf_ln_eps = 1e-5f;

    // Optimizer hyperparams & per-slice state
    double lr = 3e-4;
    double beta1 = 0.9;
    double beta2 = 0.999;
    double adam_eps = 1e-5;
    double weight_decay = 0.0;
    uint32_t param_step[P_NUM_SLICES] = {};
    uint32_t param_off[P_NUM_SLICES] = {};
    uint32_t param_cnt[P_NUM_SLICES] = {};
    uint32_t total_param_floats = 0;
    int      n_adam_tgs = 0;
    bool     last_has_grad[P_NUM_SLICES] = {};
    bool     poisoned = false;

    bool wait_and_check(id<MTLCommandBuffer> cb, const char* where) {
        if (cb == nil) return true;
        [cb waitUntilCompleted];
        if (cb.status != MTLCommandBufferStatusCompleted) {
            NSError* err = cb.error;
            fprintf(stderr, "v3_metal_train: Metal command buffer failed at %s (status=%ld, err=%s)\n",
                    where, (long)cb.status, err ? err.localizedDescription.UTF8String : "none");
            poisoned = true;
            return false;
        }
        return true;
    }

    // Flat parameter + grad + Adam buffers (shared unified memory!)
    id<MTLBuffer> b_param = nil;
    id<MTLBuffer> b_grad = nil;
    id<MTLBuffer> b_exp_a = nil;
    id<MTLBuffer> b_exp_s = nil;
    id<MTLBuffer> b_tg_map = nil;
    id<MTLBuffer> b_part_sq = nil;
    id<MTLBuffer> b_clip_scale = nil;
    id<MTLBuffer> b_dummy = nil;
    id<MTLBuffer> b_col_part_b = nil;
    id<MTLBuffer> b_col_part_z = nil;

    // Static SlotHead tables (9 x 218)
    id<MTLBuffer> b_card_idx = nil;
    id<MTLBuffer> b_card_cnt = nil;
    id<MTLBuffer> b_h_ncombos = nil;

    // Rollout staging buffers (grown on demand)
    int cap_total = 0;
    int cap_p_tot = 0;
    int cap_m_tot = 0;
    int cap_hm_tot = 0;
    id<MTLBuffer> b_vf_flat_all = nil;
    id<MTLBuffer> b_menu_all = nil;
    id<MTLBuffer> b_masks_all = nil;
    id<MTLBuffer> b_act_all = nil;
    id<MTLBuffer> b_olp_all = nil;
    id<MTLBuffer> b_ov_all = nil;
    id<MTLBuffer> b_adv_all = nil;
    id<MTLBuffer> b_ret_all = nil;
    id<MTLBuffer> b_lay_all = nil;
    id<MTLBuffer> b_on_hand_all = nil;
    id<MTLBuffer> b_shop_all = nil;
    id<MTLBuffer> b_sub_all = nil;
    id<MTLBuffer> b_mv_meta_all = nil; // (Total, 3) int32: [hm_ent_a, jm_ent_a, rep_flags]
    id<MTLBuffer> b_jk_all = nil;
    id<MTLBuffer> b_held_j_all = nil;
    id<MTLBuffer> b_inh_all = nil;
    id<MTLBuffer> b_it_key_all = nil;
    id<MTLBuffer> b_n_it_all = nil;
    id<MTLBuffer> b_sh_rows_nokey = nil;
    id<MTLBuffer> b_sh_key_all = nil;
    id<MTLBuffer> b_mv_feat_all = nil;
    id<MTLBuffer> b_mv_fk_all = nil;
    id<MTLBuffer> b_mv_tk_all = nil;
    id<MTLBuffer> b_hmv_feat_all = nil;
    struct ShopHit { int bi, a, r0, r1, r2, r3; };
    static constexpr int max_chunks = 4;
    std::vector<ShopHit> shop_hits[max_chunks];
    std::vector<int32_t> h_sh_off;
    std::vector<int32_t> h_sh_a;
    std::vector<uint8_t> h_sh_sell;
    std::vector<int32_t> h_mv_off;
    std::vector<int32_t> h_mv_a;
    std::vector<int8_t>  h_mv_phase;
    std::vector<int32_t> h_hmv_off;
    std::vector<int32_t> h_hmv_a;
    std::vector<int8_t>  h_hmv_phase;
    int cur_total = 0;
    int cur_p_tot = 0;
    int cur_m_tot = 0;
    int cur_hm_tot = 0;

    // Per-minibatch pre-built index/CSR buffers (prepared in parallel BEFORE acquiring GPU flock!)
    static constexpr int RING = 4;
    struct MBPrepped {
        int cap_B = 0;
        int cap_ns = 0;
        int cap_nm = 0;
        int cap_nhm = 0;
        int cap_ncomb = 0;
        int cap_emb = 0;
        int n_h = 0;
        int n_nonshop = 0;
        int n_sh_dec = 0;
        int n_s = 0;
        int n_m = 0;
        int n_hm = 0;
        int n_comb = 0;
        int n_jm_ent = 0;
        int n_hm_ent = 0;
        id<MTLBuffer> bi = nil;
        id<MTLBuffer> hand_row = nil;
        id<MTLBuffer> hand_bi = nil;
        id<MTLBuffer> hand_b = nil;
        id<MTLBuffer> nonshop_b = nil;
        id<MTLBuffer> nonshop_row = nil;
        id<MTLBuffer> sh_offs = nil;
        id<MTLBuffer> sh_dec_b = nil;
        id<MTLBuffer> sh_dec_bi = nil;
        id<MTLBuffer> sh_dec_offs = nil;
        id<MTLBuffer> sh_row_src = nil;
        id<MTLBuffer> sh_b_loc = nil;
        id<MTLBuffer> sh_a = nil;
        id<MTLBuffer> sh_sell = nil;
        id<MTLBuffer> mv_offs = nil;
        id<MTLBuffer> mv_row_src = nil;
        id<MTLBuffer> mv_b = nil;
        id<MTLBuffer> mv_a = nil;
        id<MTLBuffer> mv_row_phase = nil;
        id<MTLBuffer> mv_to_comb = nil;
        id<MTLBuffer> hmv_offs = nil;
        id<MTLBuffer> hmv_row_src = nil;
        id<MTLBuffer> hmv_b = nil;
        id<MTLBuffer> hmv_a = nil;
        id<MTLBuffer> hmv_row_phase = nil;
        id<MTLBuffer> hmv_to_comb = nil;
        id<MTLBuffer> comb_mv_offs = nil;
        id<MTLBuffer> comb_mv_a = nil;
        id<MTLBuffer> vf_eoffs = nil;
        id<MTLBuffer> vf_eent = nil;
        id<MTLBuffer> sh_eoffs = nil;
        id<MTLBuffer> sh_eent = nil;
    };
    std::vector<MBPrepped> prepped_mbs;
    bool prepped_valid = false;
    int prepped_n_mb = 0;
    int prepped_B = 0;
    const int32_t* prepped_bi_ptr = nullptr;

    int cap_B = 0;
    int cap_ns = 0;
    int cap_nm = 0;
    int cap_nhm = 0;
    int cap_ncomb = 0;
    id<MTLBuffer> b_mb_pinfo[RING] = {};
    id<MTLBuffer> b_mb_stats = nil; // (max_mb_stats, 6)
    int cap_stats = 0;

    // Scratch activation / gradient buffers (reused across minibatches, grown on demand)
    id<MTLBuffer> b_pi_w_eff = nil;
    id<MTLBuffer> b_vf_w_eff = nil;
    id<MTLBuffer> b_vf_b_eff = nil;
    id<MTLBuffer> b_M_vf = nil;
    id<MTLBuffer> b_wz_gamma = nil;
    id<MTLBuffer> b_wz_beta_b = nil;
    id<MTLBuffer> b_xhat = nil;
    id<MTLBuffer> b_zscale = nil;
    id<MTLBuffer> b_pi_z1 = nil;
    id<MTLBuffer> b_pi_a1 = nil;
    id<MTLBuffer> b_pi_z2 = nil;
    id<MTLBuffer> b_latent_pi = nil;
    id<MTLBuffer> b_lat_ns = nil;
    id<MTLBuffer> b_g_lat_ns = nil;
    id<MTLBuffer> b_base_lg = nil;
    id<MTLBuffer> b_eff_lg = nil;
    id<MTLBuffer> b_lse = nil;
    id<MTLBuffer> b_ent = nil;
    id<MTLBuffer> b_glp = nil;
    id<MTLBuffer> b_mb_rows = nil;
    id<MTLBuffer> b_prior_kl_rows = nil;
    id<MTLBuffer> b_adv_stat = nil;
    id<MTLBuffer> b_g_base_lg = nil;
    id<MTLBuffer> b_part_gmw = nil;
    id<MTLBuffer> b_g_latent_pi = nil;
    id<MTLBuffer> b_g_pi_z2 = nil;
    id<MTLBuffer> b_g_pi_a1 = nil;
    id<MTLBuffer> b_g_pi_z1 = nil;
    id<MTLBuffer> b_g_go_z = nil;
    id<MTLBuffer> b_M_pi = nil;

    // SlotHead scratch
    id<MTLBuffer> b_sw_sum = nil, b_sw_max = nil, b_sw_smk = nil, b_sw_kept = nil;
    id<MTLBuffer> b_sw_lay = nil, b_sw_menu = nil, b_sw_lat = nil;
    id<MTLBuffer> b_hc_h = nil, b_oh_h = nil, b_oh_sum = nil, b_lat_h = nil;
    id<MTLBuffer> b_card_proj = nil, b_dec_proj = nil;
    id<MTLBuffer> b_h_slot = nil, b_slot_out = nil;
    id<MTLBuffer> b_g_slot_out = nil, b_g_dec = nil, b_g_card = nil;
    id<MTLBuffer> b_part_gw = nil, b_part_gb2 = nil;
    id<MTLBuffer> b_g_lat_h = nil, b_gw_sum = nil, b_gw_sel = nil, b_gw_kept_p = nil, b_gw_lat = nil;

    // Critic scratch
    id<MTLBuffer> b_vf_xhat = nil, b_vf_rstd = nil, b_sh_top = nil;
    id<MTLBuffer> b_vf_z1 = nil, b_vf_a1 = nil, b_vf_z2 = nil, b_vf_a2 = nil;
    id<MTLBuffer> b_g_vf_z2 = nil, b_g_val_b = nil, b_vf_sq = nil;
    id<MTLBuffer> b_g_vf_a1 = nil, b_g_vf_z1 = nil, b_g_vf_dhat = nil, b_g_vf_tail = nil;

    // Shop dynamic scratch (sized by cap_ns and cap_B)
    id<MTLBuffer> b_vf_sh_x = nil, b_vf_sh_z = nil, b_vf_sh_h = nil;
    id<MTLBuffer> b_g_vf_sh_h = nil, b_g_vf_sh_z = nil, b_g_vf_sh_emb = nil;
    id<MTLBuffer> b_sh_e_it = nil, b_sh_x_it = nil, b_sh_off_top = nil, b_sh_ctx_in = nil, b_sh_ctx_out = nil;
    id<MTLBuffer> b_sh_x = nil, b_sh_a1 = nil, b_sh_a2 = nil, b_z_shop = nil;
    id<MTLBuffer> b_g_z_shop = nil, b_g_sh_h2 = nil, b_g_sh_a1 = nil, b_g_sh_h1 = nil;
    id<MTLBuffer> b_g_sh_emb = nil, b_g_sh_ctx_out = nil, b_g_sh_ctx_in = nil;
    id<MTLBuffer> b_g_e_it_z = nil, b_g_it_emb = nil;

    // Move head dynamic scratch (sized by cap_nm and cap_B when has_move_head == 1)
    id<MTLBuffer> b_mv_ctx_out = nil, b_g_mv_ctx_out = nil;
    // Copier facts: staged per shop or move row, gathered per minibatch
    id<MTLComputePipelineState> p_copier_gather = nil;
    id<MTLBuffer> b_cp_sh_feat = nil, b_cp_sh_keys = nil, b_cp_mv_feat = nil, b_cp_mv_keys = nil;
    id<MTLBuffer> b_cp_vf_x = nil, b_cp_sh_x = nil, b_cp_mv_x = nil;
    std::vector<uint8_t> copier_compat;
    copier::Table copier_table{};
    bool copier_on() const { return !copier_compat.empty(); }

    id<MTLBuffer> b_mv_x = nil, b_mv_a1 = nil, b_mv_a2 = nil, b_z_move = nil;
    id<MTLBuffer> b_g_z_move = nil, b_g_mv_h2 = nil, b_g_mv_a1 = nil, b_g_mv_h1 = nil, b_g_mv_emb = nil;

    // Hand move head dynamic scratch (sized by cap_nhm, cap_ncomb, and cap_B when has_hmove_head == 1)
    id<MTLBuffer> b_hmv_ctx_out = nil, b_g_hmv_ctx_out = nil;
    id<MTLBuffer> b_hmv_x = nil, b_hmv_a1 = nil, b_hmv_a2 = nil, b_z_hmove = nil;
    id<MTLBuffer> b_g_z_hmove = nil, b_g_hmv_h2 = nil, b_g_hmv_a1 = nil, b_g_hmv_h1 = nil;
    id<MTLBuffer> b_z_move_comb = nil, b_g_z_move_comb = nil;

    // MPSMatrixMultiplication cache
    std::unordered_map<GEMMKey, MPSMatrixMultiplication*, GEMMKeyHash> gemm_cache;

    id<MTLBuffer> alloc_shared(size_t bytes) {
        size_t sz = std::max<size_t>(bytes, 16);
        return [dev newBufferWithLength:sz options:MTLResourceStorageModeShared];
    }

    MPSMatrixMultiplication* get_gemm(bool tA, bool tB, int M, int N, int K, bool beta1 = false) {
        GEMMKey key{(uint8_t)tA, (uint8_t)tB, (uint8_t)beta1, M, N, K};
        auto it = gemm_cache.find(key);
        if (it != gemm_cache.end()) return it->second;
        MPSMatrixMultiplication *mm = [[MPSMatrixMultiplication alloc]
            initWithDevice:dev
            transposeLeft:tA ? YES : NO
            transposeRight:tB ? YES : NO
            resultRows:M resultColumns:N interiorColumns:K
            alpha:1.0 beta:(beta1 ? 1.0 : 0.0)];
        if (gemm_cache.size() < 256) gemm_cache[key] = mm;
        return mm;
    }

    void encode_gemm(id<MTLCommandBuffer> cb,
                     bool tA, bool tB, int M, int N, int K,
                     id<MTLBuffer> bA, size_t offA,
                     id<MTLBuffer> bB, size_t offB,
                     id<MTLBuffer> bC, size_t offC,
                     bool beta1 = false) {
        if (M <= 0 || N <= 0 || K <= 0) return;
        int rA = tA ? K : M, cA = tA ? M : K;
        int rB = tB ? N : K, cB = tB ? K : N;
        MPSMatrix *mA = [[MPSMatrix alloc] initWithBuffer:bA offset:offA
            descriptor:[MPSMatrixDescriptor matrixDescriptorWithRows:rA columns:cA rowBytes:(size_t)cA * 4 dataType:MPSDataTypeFloat32]];
        MPSMatrix *mB = [[MPSMatrix alloc] initWithBuffer:bB offset:offB
            descriptor:[MPSMatrixDescriptor matrixDescriptorWithRows:rB columns:cB rowBytes:(size_t)cB * 4 dataType:MPSDataTypeFloat32]];
        MPSMatrix *mC = [[MPSMatrix alloc] initWithBuffer:bC offset:offC
            descriptor:[MPSMatrixDescriptor matrixDescriptorWithRows:M columns:N rowBytes:(size_t)N * 4 dataType:MPSDataTypeFloat32]];
        MPSMatrixMultiplication *mm = get_gemm(tA, tB, M, N, K, beta1);
        [mm encodeToCommandBuffer:cb leftMatrix:mA rightMatrix:mB resultMatrix:mC];
    }

    void encode_copier_gather(id<MTLCommandBuffer> cb, id<MTLBuffer> feat, id<MTLBuffer> keys, id<MTLBuffer> row_src,
                              int emb_slice, id<MTLBuffer> out, int n) {
        id<MTLComputeCommandEncoder> enc = [cb computeCommandEncoder];
        [enc setComputePipelineState:p_copier_gather];
        [enc setBuffer:feat offset:0 atIndex:0];
        [enc setBuffer:keys offset:0 atIndex:1];
        [enc setBuffer:row_src offset:0 atIndex:2];
        [enc setBuffer:b_param offset:(size_t)param_off[emb_slice]*4 atIndex:3];
        [enc setBuffer:out offset:0 atIndex:4];
        [enc dispatchThreads:MTLSizeMake(copier::IN, n, 1) threadsPerThreadgroup:MTLSizeMake(copier::IN, 8, 1)];
        [enc endEncoding];
    }

    bool init(int d_pi_, int d_pi_act_, int d_vf_flat_, int d_vf_, int n_keys_,
              int hc_col_off_, int has_move_head_, int has_tarot_steps_, int has_hmove_head_, int has_move_phase_bias_, int compact_actor_, int trunk_w_, int head_w_, float pi_eps_, float vf_eps_,
              const uint8_t* card_idx_9x218x5, const uint8_t* card_cnt_9x218, const int32_t* h_ncombos_9,
              const uint8_t* copier_compat_, int copier_blueprint_, int copier_brainstorm_) {
        if ((trunk_w_ != 128 && trunk_w_ != 256) || (head_w_ != 64 && head_w_ != 128)) {
            fprintf(stderr, "[v3_metal_train] Unsupported (trunk_w=%d, head_w=%d)\n", trunk_w_, head_w_);
            return false;
        }
        int vf_jk_dim = compact_actor_ ? 64 : EMB;
        if (d_vf_ != d_vf_flat_ + 2 * head_w_ + vf_jk_dim || d_vf_ > 1280) {
            fprintf(stderr, "[v3_metal_train] Unexpected d_vf=%d (flat=%d, head_w=%d, compact=%d)\n", d_vf_, d_vf_flat_, head_w_, compact_actor_);
            return false;
        }
        d_pi = d_pi_; d_pi_act = d_pi_act_; d_pi_zero = d_pi - d_pi_act;
        d_vf_flat = d_vf_flat_; d_vf = d_vf_; n_keys = n_keys_;
        trunk_w = trunk_w_; head_w = head_w_;
        if (copier_compat_ != nullptr) {
            if (!has_move_head_) return false;
            copier_compat.assign(copier_compat_, copier_compat_ + n_keys_ + 1);
            copier_table = {copier_compat.data(), n_keys_, copier_blueprint_, copier_brainstorm_};
        }
        slot_in = 72 + trunk_w;
        shop_ctx_in = trunk_w + 423;
        vf_tail = 2 * head_w + vf_jk_dim;
        hc_col_off = hc_col_off_; has_move_head = has_move_head_; has_tarot_steps = has_tarot_steps_; has_hmove_head = has_hmove_head_; has_move_phase_bias = has_move_phase_bias_; compact_actor = compact_actor_; pi_ln_eps = pi_eps_; vf_ln_eps = vf_eps_;

        dev = MTLCreateSystemDefaultDevice();
        if (!dev) return false;
        queue = [dev newCommandQueue];
        if (!queue) return false;

        NSError *err = nil;
        // Default (fast) math, and MTLMathModeSafe alone, compile tanh(x) to 0.0 for x in [43.67, 44.36] and NaN past
        // ln(FLT_MAX)/2 on Apple GPUs (v3_noao_s1 post-mortem). Safe mode plus precise functions keeps tanh, exp, log,
        // sqrt and isnan IEEE-exact (+1 past the cliff, NaN stays NaN) for about +1% end-to-end.
        MTLCompileOptions *opts = [MTLCompileOptions new];
        if (@available(macOS 15.0, *)) {
            opts.mathMode = MTLMathModeSafe;
            opts.mathFloatingPointFunctions = MTLMathFloatingPointFunctionsPrecise;
        } else {
#pragma clang diagnostic push
#pragma clang diagnostic ignored "-Wdeprecated-declarations"
            opts.fastMathEnabled = NO;
#pragma clang diagnostic pop
        }
        opts.preprocessorMacros = @{ @"TRUNK_W": @(trunk_w), @"HEAD_W": @(head_w), @"COMPACT_ACTOR": @(compact_actor) };
        lib = [dev newLibraryWithSource:kMetalTrainMSL options:opts error:&err];
        if (!lib) {
            fprintf(stderr, "[v3_metal_train] Metal compile error: %s\n", err.localizedDescription.UTF8String);
            return false;
        }
        bool pipelines_ok = true;
        auto make_pso = [&](NSString *name) -> id<MTLComputePipelineState> {
            id<MTLFunction> fn = [lib newFunctionWithName:name];
            if (!fn) {
                pipelines_ok = false;
                fprintf(stderr, "[v3_metal_train] Missing kernel: %s\n", name.UTF8String);
                return nil;
            }
            NSError *e = nil;
            id<MTLComputePipelineState> p = [dev newComputePipelineStateWithFunction:fn error:&e];
            if (!p) {
                pipelines_ok = false;
                fprintf(stderr, "[v3_metal_train] PSO error %s: %s\n", name.UTF8String, e.localizedDescription.UTF8String);
            }
            return p;
        };

        p_actor_wz     = make_pso(@"actor_wz_precomp");
        p_critic_pre   = make_pso(@"critic_ln_precomp");
        p_sparse_ln    = make_pso(@"sparse_ln_gather_fwd_split");
        p_compact_pi_ln = make_pso(@"compact_pi_ln_fwd");
        p_emb_pi_jk_bwd = make_pso(@"det_emb8_bwd_pi_jk_csr");
        p_bias_wz_silu = make_pso(@"add_bias_wz_silu_fwd");
        p_silu_bwd     = make_pso(@"silu_bwd_elem");
        p_col_part     = make_pso(@"col_sum_split_p1");
        p_col_sum      = make_pso(@"col_sum_split_p2");
        p_col_part_par = make_pso(@"col_sum_split_p1_par");
        p_col_sum_par  = make_pso(@"col_sum_split_p2_par");
        p_sparse_bwd   = make_pso(@"sparse_ln_lin_bwd_assemble");
        p_prep_slot_w  = make_pso(@"prep_slot_weights");
        p_slot_oh      = make_pso(@"slot_oh_prep_split");
        p_add_row_bias = make_pso(@"add_row_bias_inplace");
        p_slot_fwd        = make_pso(@"slot_fwd_paired_f2");
        p_slot_fwd_fast   = make_pso(@"slot_fwd_paired_f2_fast");
        p_slot_fwd_act[0] = p_slot_fwd;
        p_slot_fwd_act[1] = make_pso(@"slot_fwd_paired_f2_softsign");
        p_slot_fwd_act[2] = make_pso(@"slot_fwd_paired_f2_leaky_relu");
        p_slot_fwd_act[3] = make_pso(@"slot_fwd_paired_f2_hardtanh");
        p_slot_fwd_act[4] = make_pso(@"slot_fwd_paired_f2_silu");
        p_slot_bwd        = make_pso(@"slot_bwd_paired_f2");
        p_slot_bwd_act[0] = p_slot_bwd;
        p_slot_bwd_act[1] = make_pso(@"slot_bwd_paired_f2_softsign");
        p_slot_bwd_act[2] = make_pso(@"slot_bwd_paired_f2_leaky_relu");
        p_slot_bwd_act[3] = make_pso(@"slot_bwd_paired_f2_hardtanh");
        p_slot_bwd_act[4] = make_pso(@"slot_bwd_paired_f2_silu");
        p_slot_fwd_silu_fast = make_pso(@"slot_fwd_paired_f2_silu_fast");
        p_slot_bwd_silu_fast = make_pso(@"slot_bwd_paired_f2_silu_fast");
        p_slot_center        = make_pso(@"slot_center_inplace");
        p_add_phase_bias     = make_pso(@"add_phase_bias_inplace");
        p_phase_bias_bwd     = make_pso(@"phase_bias_bwd");
        p_slot_red_p1  = make_pso(@"slot_red_p1");
        p_slot_red     = make_pso(@"reduce_and_assemble_slot_grads");
        p_gather_128   = make_pso(@"gather_rows_128");
        p_scatter_zero_128 = make_pso(@"scatter_or_zero_rows_128");
        p_scatter_add  = make_pso(@"scatter_add_unique_rows");
        p_sh_gather    = make_pso(@"shop_row_gather_emb");
        p_sh_ctx_fwd   = make_pso(@"shop_ctx_prep_fwd");
        p_sh_row_tanh  = make_pso(@"shop_row_add_ctx_tanh_fwd");
        p_sh_mid_out   = make_pso(@"shop_mid_out_fwd");
        p_sh_out_bwd   = make_pso(@"shop_out_mid_bwd");
        p_sh_out_red_p1= make_pso(@"shop_out_mid_grad_p1");
        p_sh_out_red_p2= make_pso(@"shop_out_mid_grad_p2");
        p_tanh_bwd     = make_pso(@"tanh_bwd_elem");
        p_csr_sum      = make_pso(@"csr_seg_sum_fwd");
        p_row_w_emb    = make_pso(@"row_w_emb_bwd_fast");
        p_mv_gather    = make_pso(@"move_row_gather_emb");
        p_mv_row_w_emb = make_pso(@"move_row_w_emb_bwd");
        if (copier_on()) p_copier_gather = make_pso(@"copier_gather");
        p_hmv_gather   = make_pso(@"hmove_row_gather");
        p_scatter_f32  = make_pso(@"scatter_f32_idx");
        p_gather_f32   = make_pso(@"gather_f32_idx");
        p_sh_ctx_bwd   = make_pso(@"shop_ctx_bwd_prep");
        p_sh_off_gw    = make_pso(@"shop_offer_grad_w_fast");
        p_sh_off_gw_par= make_pso(@"shop_offer_grad_w_par");
        p_emb_shop_bwd = make_pso(@"det_emb8_bwd_shop_csr");
        p_vf_pool_ln   = make_pso(@"critic_pool_ln_fwd");
        p_vf_val_loss  = make_pso(@"critic_val_loss_fwd_bwd");
        p_vf_val_red_p1= make_pso(@"critic_val_grad_p1");
        p_vf_val_red_p2= make_pso(@"critic_val_grad_p2");
        p_vf_ln_dx     = make_pso(@"critic_ln_bwd_dx_tail");
        p_vf_ln_bwd    = make_pso(@"critic_ln_lin_bwd_assemble");
        p_vf_csr_bwd   = make_pso(@"critic_csr_seg_bwd_fast");
        p_emb_vf_bwd   = make_pso(@"det_emb8_bwd_vf_csr");
        p_adv_stats    = make_pso(@"adv_norm_stats");
        p_logits_fused    = make_pso(@"fused_logits_cat_ppo_fwd_bwd_compact");
        p_logits_fwd      = make_pso(@"fused_logits_cat_ppo_fwd_compact");
        p_logits_bwd      = make_pso(@"fused_logits_cat_ppo_bwd_compact");
        p_logits_fused_mv = make_pso(@"fused_logits_cat_ppo_fwd_bwd");
        p_logits_fwd_mv   = make_pso(@"fused_logits_cat_ppo_fwd");
        p_logits_bwd_mv   = make_pso(@"fused_logits_cat_ppo_bwd");
        p_ppo_stats       = make_pso(@"reduce_ppo_stats");
        p_grad_norm    = make_pso(@"flat_grad_norm_sq");
        p_clip_red     = make_pso(@"grad_clip_scale_reduce");
        p_adam         = make_pso(@"flat_adam_step");
        if (!pipelines_ok) return false;

        // Lay out the parameter slices (16-byte = 4-float aligned; optional slices zero-sized when off)
        int V = n_keys + 1;
        uint32_t mv_on = has_move_head ? 1u : 0u;
        uint32_t hmv_on = has_hmove_head ? 1u : 0u;
        uint32_t mpb_on = has_move_phase_bias ? 1u : 0u;
        uint32_t ca_on = compact_actor ? 1u : 0u;
        uint32_t cf_on = copier_on() ? 1u : 0u;
        uint32_t tw = (uint32_t)trunk_w;
        uint32_t hw = (uint32_t)head_w;
        uint32_t cnts[P_NUM_SLICES] = {
            5u, (uint32_t)(V * 8), hw * 115u, hw,
            (uint32_t)d_pi, (uint32_t)d_pi,
            tw * (uint32_t)d_pi_act, tw * (uint32_t)d_pi_zero, tw,
            tw * tw, tw,
            (uint32_t)d_vf, (uint32_t)d_vf,
            tw * (uint32_t)d_vf, tw,
            tw * tw, tw,
            (uint32_t)A_DIM * tw, (uint32_t)A_DIM,
            tw, 1u,
            hw * (uint32_t)slot_in, hw, hw, 1u,
            (uint32_t)(V * 8), hw * 115u, hw, hw * (uint32_t)shop_ctx_in, hw * hw, hw, hw, 1u, 16u * 16u, 16u,
            mv_on * (hw * (uint32_t)MOVE_IN_W), mv_on * hw, mv_on * (hw * tw),
            mv_on * (hw * hw), mv_on * hw, mv_on * hw, mv_on * 1u,
            hmv_on * (hw * (uint32_t)HMOVE_IN_W), hmv_on * hw, hmv_on * (hw * tw),
            hmv_on * (hw * hw), hmv_on * hw, hmv_on * hw, hmv_on * 1u,
            mv_on * mpb_on * 4u, hmv_on * mpb_on * 4u,
            ca_on * (uint32_t)(V * 8),
            cf_on * hw * (uint32_t)copier::IN, cf_on * hw * (uint32_t)copier::IN, cf_on * hw * (uint32_t)copier::IN
        };
        uint32_t off = 0;
        std::vector<uint32_t> tg_map;
        for (int p = 0; p < P_NUM_SLICES; p++) {
            off = (off + 3u) & ~3u; // 16-byte aligned!
            param_off[p] = off;
            param_cnt[p] = cnts[p];
            off += cnts[p];
            uint32_t blocks = (cnts[p] + 255u) / 256u;
            for (uint32_t b = 0; b < blocks; b++) tg_map.push_back(((uint32_t)p << 24) | b);
        }
        total_param_floats = (off + 3u) & ~3u;
        n_adam_tgs = (int)tg_map.size();

        b_param      = alloc_shared((size_t)total_param_floats * 4);
        b_grad       = alloc_shared((size_t)total_param_floats * 4);
        b_exp_a      = alloc_shared((size_t)total_param_floats * 4);
        b_exp_s      = alloc_shared((size_t)total_param_floats * 4);
        memset(b_param.contents, 0, total_param_floats * 4);
        memset(b_grad.contents, 0, total_param_floats * 4);
        memset(b_exp_a.contents, 0, total_param_floats * 4);
        memset(b_exp_s.contents, 0, total_param_floats * 4);

        b_tg_map     = alloc_shared(tg_map.size() * 4);
        memcpy(b_tg_map.contents, tg_map.data(), tg_map.size() * 4);
        b_part_sq    = alloc_shared(256 * 4);
        b_clip_scale = alloc_shared(16);
        b_dummy      = alloc_shared(1024 * 4);
        size_t col_part_floats = std::max({
            (size_t)8 * A_DIM,
            (size_t)8 * 25 * head_w,
            (size_t)32 * trunk_w + 32,
            (size_t)64 * head_w + 32,
        });
        b_col_part_b = alloc_shared(col_part_floats * sizeof(float));
        memset(b_dummy.contents, 0, 1024 * 4);

        b_card_idx  = alloc_shared(9 * 218 * 5);
        b_card_cnt  = alloc_shared(9 * 218);
        b_h_ncombos = alloc_shared(9 * 4);
        memcpy(b_card_idx.contents, card_idx_9x218x5, 9 * 218 * 5);
        memcpy(b_card_cnt.contents, card_cnt_9x218, 9 * 218);
        memcpy(b_h_ncombos.contents, h_ncombos_9, 9 * 4);

        // Fixed small scratch buffers
        b_pi_w_eff  = alloc_shared((size_t)trunk_w * d_pi_act * 4);
        b_vf_w_eff  = alloc_shared((size_t)trunk_w * d_vf * 4);
        b_vf_b_eff  = alloc_shared((size_t)trunk_w * 4);
        b_M_vf      = alloc_shared((size_t)trunk_w * d_vf * 4);
        b_wz_gamma  = alloc_shared((size_t)trunk_w * 4);
        b_wz_beta_b = alloc_shared((size_t)trunk_w * 4);
        b_g_go_z    = alloc_shared((size_t)trunk_w * 4);
        b_M_pi      = alloc_shared((size_t)trunk_w * d_pi_act * 4);
        b_adv_stat  = alloc_shared(16);
        b_col_part_z = alloc_shared((size_t)32 * trunk_w * sizeof(float));
        b_sw_sum    = alloc_shared((size_t)head_w * 15 * 4);
        b_sw_max    = alloc_shared((size_t)head_w * 15 * 4);
        b_sw_smk    = alloc_shared((size_t)head_w * 17 * 4);
        b_sw_kept   = alloc_shared((size_t)head_w * 17 * 4);
        b_sw_lay    = alloc_shared((size_t)head_w * 3 * 4);
        b_sw_menu   = alloc_shared((size_t)head_w * 5 * 4);
        b_sw_lat    = alloc_shared((size_t)head_w * trunk_w * 4);
        b_gw_sum    = alloc_shared((size_t)head_w * 15 * 4);
        b_gw_sel    = alloc_shared((size_t)head_w * 17 * 4);
        b_gw_kept_p = alloc_shared((size_t)head_w * 17 * 4);
        b_gw_lat    = alloc_shared((size_t)head_w * trunk_w * 4);
        for (int r = 0; r < RING; r++) {
            b_mb_pinfo[r] = alloc_shared(P_NUM_SLICES * sizeof(ParamInfo));
        }
        return true;
    }

    void ensure_rollout_cap(int total, int p_tot, int m_tot, int hm_tot = 0) {
        if (total > cap_total) {
            cap_total = total;
            b_vf_flat_all = alloc_shared((size_t)total * d_vf_flat * 4);
            b_menu_all    = alloc_shared((size_t)total * N_SLOTS * 5 * 4);
            b_masks_all   = alloc_shared((size_t)total * A_DIM);
            b_act_all     = alloc_shared((size_t)total * 4);
            b_olp_all     = alloc_shared((size_t)total * 4);
            b_ov_all      = alloc_shared((size_t)total * 4);
            b_adv_all     = alloc_shared((size_t)total * 4);
            b_ret_all     = alloc_shared((size_t)total * 4);
            b_lay_all     = alloc_shared((size_t)total * 4);
            b_on_hand_all = alloc_shared((size_t)total);
            b_shop_all    = alloc_shared((size_t)total);
            b_sub_all     = alloc_shared((size_t)total);
            b_mv_meta_all = alloc_shared((size_t)total * 3 * 4);
            b_jk_all      = alloc_shared((size_t)total * 8 * 4);
            b_held_j_all  = alloc_shared((size_t)total * 8 * 4);
            b_inh_all     = alloc_shared((size_t)total * 8 * 4);
            b_it_key_all  = alloc_shared((size_t)total * 10 * 4);
            b_n_it_all    = alloc_shared((size_t)total * 4);
        }
        int need_p = std::max(p_tot, 1024);
        if (need_p > cap_p_tot) {
            cap_p_tot = need_p + (need_p >> 2);
            b_sh_rows_nokey = alloc_shared((size_t)cap_p_tot * 107 * 4);
            b_sh_key_all    = alloc_shared((size_t)cap_p_tot * 4);
            if (copier_on()) {
                b_cp_sh_feat = alloc_shared((size_t)cap_p_tot * copier::FEAT * 4);
                b_cp_sh_keys = alloc_shared((size_t)cap_p_tot * copier::JOKERS * 4);
            }
        }
        if (has_move_head) {
            int need_m = std::max(m_tot, 1024);
            if (need_m > cap_m_tot) {
                cap_m_tot = need_m + (need_m >> 2);
                b_mv_feat_all = alloc_shared((size_t)cap_m_tot * MOVE_BASE_W * 4);
                b_mv_fk_all   = alloc_shared((size_t)cap_m_tot * 4);
                b_mv_tk_all   = alloc_shared((size_t)cap_m_tot * 4);
                if (copier_on()) {
                    b_cp_mv_feat = alloc_shared((size_t)cap_m_tot * copier::FEAT * 4);
                    b_cp_mv_keys = alloc_shared((size_t)cap_m_tot * copier::JOKERS * 4);
                }
            }
        }
        if (has_hmove_head) {
            int need_hm = std::max(hm_tot, 1024);
            if (need_hm > cap_hm_tot) {
                cap_hm_tot = need_hm + (need_hm >> 2);
                b_hmv_feat_all = alloc_shared((size_t)cap_hm_tot * HMOVE_IN_W * 4);
            }
        }
    }

    void ensure_batch_cap(int B, int n_s, int n_m, int n_hm, int n_comb, int n_mb_total) {
        if (B > cap_B) {
            cap_B = B;
            b_xhat        = alloc_shared((size_t)B * d_pi_act * 4);
            b_zscale      = alloc_shared((size_t)B * 4);
            b_pi_z1       = alloc_shared((size_t)B * trunk_w * 4);
            b_pi_a1       = alloc_shared((size_t)B * trunk_w * 4);
            b_pi_z2       = alloc_shared((size_t)B * trunk_w * 4);
            b_latent_pi   = alloc_shared((size_t)B * trunk_w * 4);
            b_lat_ns      = alloc_shared((size_t)B * trunk_w * 4);
            b_g_lat_ns    = alloc_shared((size_t)B * trunk_w * 4);
            b_base_lg     = alloc_shared((size_t)B * A_DIM * 4);
            b_eff_lg      = alloc_shared((size_t)B * A_DIM * 4);
            b_lse         = alloc_shared((size_t)B * 2 * 4);
            b_ent         = alloc_shared((size_t)B * 4);
            b_glp         = alloc_shared((size_t)B * 4);
            b_mb_rows     = alloc_shared((size_t)B * 4 * 4);
            b_prior_kl_rows = alloc_shared((size_t)B * 3 * 4);
            b_g_base_lg   = alloc_shared((size_t)B * A_DIM * 4);
            b_part_gmw    = alloc_shared((size_t)B * 5 * 4);
            b_g_latent_pi = alloc_shared((size_t)B * trunk_w * 4);
            b_g_pi_z2     = alloc_shared((size_t)B * trunk_w * 4);
            b_g_pi_a1     = alloc_shared((size_t)B * trunk_w * 4);
            b_g_pi_z1     = alloc_shared((size_t)B * trunk_w * 4);

            // SlotHead scratch sized for up to B hands
            b_hc_h       = alloc_shared((size_t)B * 8 * 15 * 4);
            b_oh_h       = alloc_shared((size_t)B * 8 * 17 * 4);
            b_oh_sum     = alloc_shared((size_t)B * 17 * 4);
            b_lat_h      = alloc_shared((size_t)B * trunk_w * 4);
            b_card_proj  = alloc_shared((size_t)B * 8 * head_w * 4);
            b_dec_proj   = alloc_shared((size_t)B * head_w * 4);
            b_h_slot     = alloc_shared((size_t)B * N_SLOTS * head_w * 4);
            b_slot_out   = alloc_shared((size_t)B * N_SLOTS * 4);
            b_g_slot_out = alloc_shared((size_t)B * N_SLOTS * 4);
            b_g_dec      = alloc_shared((size_t)B * head_w * 4);
            b_g_card     = alloc_shared((size_t)B * 8 * head_w * 4);
            b_part_gw    = alloc_shared((size_t)B * head_w * 25 * 4);
            b_part_gb2   = alloc_shared((size_t)B * 4);
            b_g_lat_h    = alloc_shared((size_t)B * trunk_w * 4);

            // Critic scratch
            b_vf_xhat    = alloc_shared((size_t)B * d_vf * 4);
            b_vf_rstd    = alloc_shared((size_t)B * 4);
            b_sh_top     = alloc_shared((size_t)B * head_w * 4);
            b_vf_z1      = alloc_shared((size_t)B * trunk_w * 4);
            b_vf_a1      = alloc_shared((size_t)B * trunk_w * 4);
            b_vf_z2      = alloc_shared((size_t)B * trunk_w * 4);
            b_vf_a2      = alloc_shared((size_t)B * trunk_w * 4);
            b_g_vf_z2    = alloc_shared((size_t)B * trunk_w * 4);
            b_g_val_b    = alloc_shared((size_t)B * 4);
            b_vf_sq      = alloc_shared((size_t)B * 4);
            b_g_vf_a1    = alloc_shared((size_t)B * trunk_w * 4);
            b_g_vf_z1    = alloc_shared((size_t)B * trunk_w * 4);
            b_g_vf_dhat  = alloc_shared((size_t)B * d_vf * 4);
            b_g_vf_tail  = alloc_shared((size_t)B * vf_tail * 4);

            // Shop decision scratch (worst case B shop decisions)
            b_sh_e_it      = alloc_shared((size_t)B * 10 * 16 * 4);
            b_sh_x_it      = alloc_shared((size_t)B * 10 * 16 * 4);
            b_sh_off_top   = alloc_shared((size_t)B * 16 * 4);
            b_sh_ctx_in    = alloc_shared((size_t)B * shop_ctx_in * 4);
            b_sh_ctx_out   = alloc_shared((size_t)B * head_w * 4);
            b_g_sh_ctx_out = alloc_shared((size_t)B * head_w * 4);
            b_g_sh_ctx_in  = alloc_shared((size_t)B * shop_ctx_in * 4);
            b_g_e_it_z     = alloc_shared((size_t)B * 10 * 16 * 4);
            b_g_it_emb     = alloc_shared((size_t)B * 10 * 8 * 4);
            if (has_move_head) {
                b_mv_ctx_out   = alloc_shared((size_t)B * head_w * 4);
                b_g_mv_ctx_out = alloc_shared((size_t)B * head_w * 4);
            }
            if (has_hmove_head) {
                b_hmv_ctx_out   = alloc_shared((size_t)B * head_w * 4);
                b_g_hmv_ctx_out = alloc_shared((size_t)B * head_w * 4);
            }
        }
        int need_ns = std::max(n_s, 1024);
        if (need_ns > cap_ns) {
            cap_ns = need_ns + (need_ns >> 2);
            b_vf_sh_x     = alloc_shared((size_t)cap_ns * 115 * 4);
            b_vf_sh_z     = alloc_shared((size_t)cap_ns * head_w * 4);
            b_vf_sh_h     = alloc_shared((size_t)cap_ns * head_w * 4);
            b_g_vf_sh_h   = alloc_shared((size_t)cap_ns * head_w * 4);
            b_g_vf_sh_z   = alloc_shared((size_t)cap_ns * head_w * 4);
            b_g_vf_sh_emb = alloc_shared((size_t)cap_ns * 8 * 4);
            b_sh_x        = alloc_shared((size_t)cap_ns * 115 * 4);
            b_sh_a1       = alloc_shared((size_t)cap_ns * head_w * 4);
            b_sh_a2       = alloc_shared((size_t)cap_ns * head_w * 4);
            b_z_shop      = alloc_shared((size_t)cap_ns * 4);
            b_g_z_shop    = alloc_shared((size_t)cap_ns * 4);
            b_g_sh_h2     = alloc_shared((size_t)cap_ns * head_w * 4);
            b_g_sh_a1     = alloc_shared((size_t)cap_ns * head_w * 4);
            b_g_sh_h1     = alloc_shared((size_t)cap_ns * head_w * 4);
            b_g_sh_emb    = alloc_shared((size_t)cap_ns * 8 * 4);
            if (copier_on()) {
                b_cp_vf_x = alloc_shared((size_t)cap_ns * copier::IN * 4);
                b_cp_sh_x = alloc_shared((size_t)cap_ns * copier::IN * 4);
            }
        }
        int need_nm = has_move_head ? std::max(n_m, 1024) : 0;
        if (has_move_head && need_nm > cap_nm) {
            cap_nm = need_nm + (need_nm >> 2);
            b_mv_x     = alloc_shared((size_t)cap_nm * MOVE_IN_W * 4);
            b_mv_a1    = alloc_shared((size_t)cap_nm * head_w * 4);
            b_mv_a2    = alloc_shared((size_t)cap_nm * head_w * 4);
            b_z_move   = alloc_shared((size_t)cap_nm * 4);
            b_g_z_move = alloc_shared((size_t)cap_nm * 4);
            b_g_mv_h2  = alloc_shared((size_t)cap_nm * head_w * 4);
            b_g_mv_a1  = alloc_shared((size_t)cap_nm * head_w * 4);
            b_g_mv_h1  = alloc_shared((size_t)cap_nm * head_w * 4);
            b_g_mv_emb = alloc_shared((size_t)cap_nm * 2 * 8 * 4);
            if (copier_on()) b_cp_mv_x = alloc_shared((size_t)cap_nm * copier::IN * 4);
        }
        int need_nhm = has_hmove_head ? std::max(n_hm, 1024) : 0;
        if (has_hmove_head && need_nhm > cap_nhm) {
            cap_nhm = need_nhm + (need_nhm >> 2);
            b_hmv_x     = alloc_shared((size_t)cap_nhm * HMOVE_IN_W * 4);
            b_hmv_a1    = alloc_shared((size_t)cap_nhm * head_w * 4);
            b_hmv_a2    = alloc_shared((size_t)cap_nhm * head_w * 4);
            b_z_hmove   = alloc_shared((size_t)cap_nhm * 4);
            b_g_z_hmove = alloc_shared((size_t)cap_nhm * 4);
            b_g_hmv_h2  = alloc_shared((size_t)cap_nhm * head_w * 4);
            b_g_hmv_a1  = alloc_shared((size_t)cap_nhm * head_w * 4);
            b_g_hmv_h1  = alloc_shared((size_t)cap_nhm * head_w * 4);
        }
        int need_ncomb = has_hmove_head ? std::max(n_comb, 1024) : 0;
        if (has_hmove_head && need_ncomb > cap_ncomb) {
            cap_ncomb = need_ncomb + (need_ncomb >> 2);
            b_z_move_comb   = alloc_shared((size_t)cap_ncomb * 4);
            b_g_z_move_comb = alloc_shared((size_t)cap_ncomb * 4);
        }
        if (na_mode == 1 && na_ready) {
            if (B > cap_na_B) {
                cap_na_B = B;
                b_na_xhat         = alloc_shared((size_t)B * d_pi_act * 2);
                b_na_vf_xhat      = alloc_shared((size_t)B * d_vf * 2);
                b_na_pi_a1        = alloc_shared((size_t)B * trunk_w * 2);
                b_na_latent_pi    = alloc_shared((size_t)B * trunk_w * 2);
                b_na_lat_ns       = alloc_shared((size_t)B * trunk_w * 2);
                b_na_vf_a1        = alloc_shared((size_t)B * trunk_w * 2);
                b_na_g_base_lg    = alloc_shared((size_t)B * A_DIM * 2);
                b_na_g_pi_z2      = alloc_shared((size_t)B * trunk_w * 2);
                b_na_g_pi_z1      = alloc_shared((size_t)B * trunk_w * 2);
                b_na_g_vf_z2      = alloc_shared((size_t)B * trunk_w * 2);
                b_na_g_vf_z1      = alloc_shared((size_t)B * trunk_w * 2);
                b_na_sh_ctx_in    = alloc_shared((size_t)B * shop_ctx_in * 2);
                b_na_g_sh_ctx_out = alloc_shared((size_t)B * head_w * 2);
            }
            if (need_ns > cap_na_ns) {
                cap_na_ns = std::max(cap_ns, need_ns + (need_ns >> 2));
                b_na_sh_x     = alloc_shared((size_t)cap_na_ns * 115 * 2);
                b_na_vf_sh_x  = alloc_shared((size_t)cap_na_ns * 115 * 2);
                b_na_sh_a1    = alloc_shared((size_t)cap_na_ns * head_w * 2);
                b_na_g_sh_h2  = alloc_shared((size_t)cap_na_ns * head_w * 2);
            }
        }
        if (n_mb_total > cap_stats) {
            cap_stats = std::max(n_mb_total, 32);
            b_mb_stats = alloc_shared((size_t)cap_stats * 10 * 4);
        }
    }

    void ensure_prepped_cap(int n_mb, int B, int max_ns, int max_nm, int max_nhm, int max_ncomb) {
        if ((int)prepped_mbs.size() < n_mb) prepped_mbs.resize(n_mb);
        int need_ns = std::max(max_ns, 256);
        int need_nm = has_move_head ? std::max(max_nm, 256) : 0;
        int need_nhm = has_hmove_head ? std::max(max_nhm, 256) : 0;
        int need_ncomb = has_hmove_head ? std::max(max_ncomb, 256) : 0;
        int need_emb = std::max(B * 18 + need_ns + 2 * need_nm, 1024);
        for (int m = 0; m < n_mb; m++) {
            MBPrepped& mp = prepped_mbs[m];
            if (mp.vf_eoffs == nil) {
                mp.vf_eoffs = alloc_shared((size_t)(n_keys + 2) * 4);
                mp.sh_eoffs = alloc_shared((size_t)(n_keys + 2) * 4);
            }
            if (B > mp.cap_B) {
                mp.cap_B = B;
                mp.bi          = alloc_shared((size_t)B * 4);
                mp.hand_row    = alloc_shared((size_t)B * 4);
                mp.hand_bi     = alloc_shared((size_t)B * 4);
                mp.hand_b      = alloc_shared((size_t)B * 4);
                mp.nonshop_b   = alloc_shared((size_t)B * 4);
                mp.nonshop_row = alloc_shared((size_t)B * 4);
                mp.sh_offs     = alloc_shared((size_t)(B + 1) * 4);
                mp.sh_dec_b    = alloc_shared((size_t)B * 4);
                mp.sh_dec_bi   = alloc_shared((size_t)B * 4);
                mp.sh_dec_offs = alloc_shared((size_t)(B + 1) * 4);
                mp.mv_offs     = alloc_shared((size_t)(B + 1) * 4);
                memset(mp.mv_offs.contents, 0, (size_t)(B + 1) * 4);
                if (has_hmove_head) {
                    mp.hmv_offs     = alloc_shared((size_t)(B + 1) * 4);
                    mp.comb_mv_offs = alloc_shared((size_t)(B + 1) * 4);
                    memset(mp.hmv_offs.contents, 0, (size_t)(B + 1) * 4);
                    memset(mp.comb_mv_offs.contents, 0, (size_t)(B + 1) * 4);
                }
            }
            if (need_ns > mp.cap_ns) {
                mp.cap_ns = need_ns + (need_ns >> 2);
                mp.sh_row_src = alloc_shared((size_t)mp.cap_ns * 4);
                mp.sh_b_loc   = alloc_shared((size_t)mp.cap_ns * 4);
                mp.sh_a       = alloc_shared((size_t)mp.cap_ns * 4);
                mp.sh_sell    = alloc_shared((size_t)mp.cap_ns);
            }
            if (has_move_head && need_nm > mp.cap_nm) {
                mp.cap_nm = need_nm + (need_nm >> 2);
                mp.mv_row_src = alloc_shared((size_t)mp.cap_nm * 4);
                mp.mv_b       = alloc_shared((size_t)mp.cap_nm * 4);
                mp.mv_a       = alloc_shared((size_t)mp.cap_nm * 4);
                mp.mv_row_phase = alloc_shared((size_t)mp.cap_nm);
                if (has_hmove_head) mp.mv_to_comb = alloc_shared((size_t)mp.cap_nm * 4);
            }
            if (has_hmove_head && need_nhm > mp.cap_nhm) {
                mp.cap_nhm = need_nhm + (need_nhm >> 2);
                mp.hmv_row_src = alloc_shared((size_t)mp.cap_nhm * 4);
                mp.hmv_b       = alloc_shared((size_t)mp.cap_nhm * 4);
                mp.hmv_a       = alloc_shared((size_t)mp.cap_nhm * 4);
                mp.hmv_row_phase = alloc_shared((size_t)mp.cap_nhm);
                mp.hmv_to_comb = alloc_shared((size_t)mp.cap_nhm * 4);
            }
            if (has_hmove_head && need_ncomb > mp.cap_ncomb) {
                mp.cap_ncomb = need_ncomb + (need_ncomb >> 2);
                mp.comb_mv_a = alloc_shared((size_t)mp.cap_ncomb * 4);
            }
            if (need_emb > mp.cap_emb) {
                mp.cap_emb = need_emb + (need_emb >> 2);
                mp.vf_eent = alloc_shared((size_t)mp.cap_emb * 4);
                mp.sh_eent = alloc_shared((size_t)mp.cap_emb * 4);
            }
        }
    }

    // Build all per-minibatch index & inverted-CSR tables in parallel BEFORE acquiring GPU flock!
    // Strictly 0.0 ULP identical to building them inline; safe for any n_mb, B, n_envs.
    void prep_minibatches(const int32_t* all_bi, int n_mb, int B) {
        @autoreleasepool {
            prepped_valid = false;
            if (poisoned || n_mb <= 0 || B <= 0) return;
            int max_ns = 0, max_nm = 0, max_nhm = 0, max_ncomb = 0;
            for (int m = 0; m < n_mb; m++) {
                const int32_t* bi_m = all_bi + (size_t)m * B;
                int ns = 0, nm = 0, nhm = 0;
                for (int b = 0; b < B; b++) {
                    int idx = bi_m[b];
                    ns += h_sh_off[idx + 1] - h_sh_off[idx];
                    if (has_move_head) nm += h_mv_off[idx + 1] - h_mv_off[idx];
                    if (has_hmove_head) nhm += h_hmv_off[idx + 1] - h_hmv_off[idx];
                }
                if (ns > max_ns) max_ns = ns;
                if (nm > max_nm) max_nm = nm;
                if (nhm > max_nhm) max_nhm = nhm;
                if (nm + nhm > max_ncomb) max_ncomb = nm + nhm;
            }
            ensure_batch_cap(B, max_ns, max_nm, max_nhm, max_ncomb, n_mb);
            ensure_prepped_cap(n_mb, B, max_ns, max_nm, max_nhm, max_ncomb);

            const uint8_t* on_hand  = (const uint8_t*)b_on_hand_all.contents;
            const uint8_t* shop_all = (const uint8_t*)b_shop_all.contents;
            const int32_t* jk_all   = (const int32_t*)b_jk_all.contents;
            const float*   hj_all   = (const float*)b_held_j_all.contents;
            const int32_t* ik_all   = (const int32_t*)b_it_key_all.contents;
            const int32_t* sk_all   = (const int32_t*)b_sh_key_all.contents;
            const int32_t* mfk_all  = (has_move_head && b_mv_fk_all != nil) ? (const int32_t*)b_mv_fk_all.contents : nullptr;
            const int32_t* mtk_all  = (has_move_head && b_mv_tk_all != nil) ? (const int32_t*)b_mv_tk_all.contents : nullptr;
            const int V_cnt = n_keys + 1;
            const int32_t* sh_off_ptr = h_sh_off.data();
            const int32_t* sh_a_ptr   = h_sh_a.data();
            const uint8_t* sh_sell_ptr = h_sh_sell.data();
            const int32_t* mv_off_ptr = has_move_head ? h_mv_off.data() : nullptr;
            const int32_t* mv_a_ptr   = (has_move_head && !h_mv_a.empty()) ? h_mv_a.data() : nullptr;
            const int8_t*  mv_ph_ptr  = (has_move_head && !h_mv_phase.empty()) ? h_mv_phase.data() : nullptr;
            const int32_t* hmv_off_ptr = has_hmove_head ? h_hmv_off.data() : nullptr;
            const int32_t* hmv_a_ptr   = (has_hmove_head && !h_hmv_a.empty()) ? h_hmv_a.data() : nullptr;
            const int8_t*  hmv_ph_ptr  = (has_hmove_head && !h_hmv_phase.empty()) ? h_hmv_phase.data() : nullptr;
            const bool mv_on = (has_move_head != 0);
            const bool hmv_on = (has_hmove_head != 0);
            const bool unified_lg = (has_move_head != 0 || has_tarot_steps != 0 || has_hmove_head != 0);
            MBPrepped* mbs = prepped_mbs.data();

            auto prep_one = ^(size_t m) {
                MBPrepped& mp = mbs[m];
                const int32_t* bi_m = all_bi + m * (size_t)B;
                int32_t* mb_bi          = (int32_t*)mp.bi.contents;
                int32_t* mb_hrow        = (int32_t*)mp.hand_row.contents;
                int32_t* mb_hbi         = (int32_t*)mp.hand_bi.contents;
                int32_t* mb_hb          = (int32_t*)mp.hand_b.contents;
                int32_t* mb_ns_b        = (int32_t*)mp.nonshop_b.contents;
                int32_t* mb_ns_row      = (int32_t*)mp.nonshop_row.contents;
                int32_t* mb_sh_offs     = (int32_t*)mp.sh_offs.contents;
                int32_t* mb_sh_dec_b    = (int32_t*)mp.sh_dec_b.contents;
                int32_t* mb_sh_dec_bi   = (int32_t*)mp.sh_dec_bi.contents;
                int32_t* mb_sh_dec_offs = (int32_t*)mp.sh_dec_offs.contents;
                int32_t* mb_sh_src      = (int32_t*)mp.sh_row_src.contents;
                int32_t* mb_sh_bl       = (int32_t*)mp.sh_b_loc.contents;
                int32_t* mb_sh_a        = (int32_t*)mp.sh_a.contents;
                uint8_t* mb_sh_sell     = (uint8_t*)mp.sh_sell.contents;
                int32_t* mb_mv_offs     = (int32_t*)mp.mv_offs.contents;
                int32_t* mb_mv_src      = mv_on ? (int32_t*)mp.mv_row_src.contents : nullptr;
                int32_t* mb_mv_b        = mv_on ? (int32_t*)mp.mv_b.contents : nullptr;
                int32_t* mb_mv_a        = mv_on ? (int32_t*)mp.mv_a.contents : nullptr;
                int8_t*  mb_mv_ph       = mv_on ? (int8_t*)mp.mv_row_phase.contents : nullptr;
                int32_t* mb_mv_to_comb  = (mv_on && hmv_on) ? (int32_t*)mp.mv_to_comb.contents : nullptr;
                int32_t* mb_hmv_offs    = hmv_on ? (int32_t*)mp.hmv_offs.contents : nullptr;
                int32_t* mb_hmv_src     = hmv_on ? (int32_t*)mp.hmv_row_src.contents : nullptr;
                int32_t* mb_hmv_b       = hmv_on ? (int32_t*)mp.hmv_b.contents : nullptr;
                int32_t* mb_hmv_a       = hmv_on ? (int32_t*)mp.hmv_a.contents : nullptr;
                int8_t*  mb_hmv_ph      = hmv_on ? (int8_t*)mp.hmv_row_phase.contents : nullptr;
                int32_t* mb_hmv_to_comb = hmv_on ? (int32_t*)mp.hmv_to_comb.contents : nullptr;
                int32_t* mb_comb_offs   = hmv_on ? (int32_t*)mp.comb_mv_offs.contents : nullptr;
                int32_t* mb_comb_a      = hmv_on ? (int32_t*)mp.comb_mv_a.contents : nullptr;

                int n_h = 0, n_nonshop = 0, n_sh_dec = 0, n_s = 0, n_m = 0, n_hm = 0, n_comb = 0, n_jm_ent = 0, n_hm_ent = 0;
                mb_sh_offs[0] = 0;
                mb_sh_dec_offs[0] = 0;
                mb_mv_offs[0] = 0;
                if (hmv_on) {
                    mb_hmv_offs[0] = 0;
                    mb_comb_offs[0] = 0;
                }
                for (int b = 0; b < B; b++) {
                    int idx = bi_m[b];
                    mb_bi[b] = idx;
                    if (on_hand[idx]) {
                        mb_hrow[b] = n_h;
                        mb_hbi[n_h] = idx;
                        mb_hb[n_h] = b;
                        n_h++;
                    } else {
                        mb_hrow[b] = -1;
                    }
                    int s0 = sh_off_ptr[idx], s1 = sh_off_ptr[idx + 1];
                    int d_local = -1;
                    if (shop_all[idx] || s1 > s0) {
                        d_local = n_sh_dec;
                        mb_sh_dec_b[n_sh_dec] = b;
                        mb_sh_dec_bi[n_sh_dec] = idx;
                        n_sh_dec++;
                    }
                    if (shop_all[idx]) {
                        mb_ns_row[b] = unified_lg ? b : -1;
                    } else {
                        mb_ns_row[b] = unified_lg ? b : n_nonshop;
                        mb_ns_b[n_nonshop] = b;
                        n_nonshop++;
                    }
                    for (int r = s0; r < s1; r++) {
                        mb_sh_src[n_s] = r;
                        mb_sh_bl[n_s]  = d_local;
                        mb_sh_a[n_s]   = sh_a_ptr[r];
                        mb_sh_sell[n_s] = sh_sell_ptr[r];
                        n_s++;
                    }
                    mb_sh_offs[b + 1] = n_s;
                    if (d_local >= 0) mb_sh_dec_offs[n_sh_dec] = n_s;
                    if (mv_on) {
                        int m0 = mv_off_ptr[idx], m1 = mv_off_ptr[idx + 1];
                        for (int r = m0; r < m1; r++) {
                            mb_mv_src[n_m] = r;
                            mb_mv_b[n_m]   = b;
                            mb_mv_a[n_m]   = mv_a_ptr[r];
                            int8_t ph = mv_ph_ptr ? mv_ph_ptr[r] : (int8_t)-1;
                            mb_mv_ph[n_m]  = ph;
                            if (ph >= 0) n_jm_ent++;
                            if (hmv_on) {
                                mb_mv_to_comb[n_m] = n_comb;
                                mb_comb_a[n_comb] = mv_a_ptr[r];
                                n_comb++;
                            }
                            n_m++;
                        }
                    }
                    mb_mv_offs[b + 1] = n_m;
                    if (hmv_on) {
                        int h0 = hmv_off_ptr[idx], h1 = hmv_off_ptr[idx + 1];
                        for (int r = h0; r < h1; r++) {
                            mb_hmv_src[n_hm] = r;
                            mb_hmv_b[n_hm]   = b;
                            mb_hmv_a[n_hm]   = hmv_a_ptr[r];
                            int8_t ph = hmv_ph_ptr ? hmv_ph_ptr[r] : (int8_t)-1;
                            mb_hmv_ph[n_hm]  = ph;
                            if (ph >= 0) n_hm_ent++;
                            mb_hmv_to_comb[n_hm] = n_comb;
                            mb_comb_a[n_comb] = hmv_a_ptr[r];
                            n_comb++;
                            n_hm++;
                        }
                        mb_hmv_offs[b + 1] = n_hm;
                        mb_comb_offs[b + 1] = n_comb;
                    }
                }
                mp.n_h = n_h;
                mp.n_nonshop = unified_lg ? B : n_nonshop;
                mp.n_sh_dec = n_sh_dec;
                mp.n_s = n_s;
                mp.n_m = n_m;
                mp.n_hm = n_hm;
                mp.n_comb = hmv_on ? n_comb : n_m;
                mp.n_jm_ent = n_jm_ent;
                mp.n_hm_ent = n_hm_ent;

                // 1. Critic vf_key_emb inverted CSR
                int32_t* vf_offs = (int32_t*)mp.vf_eoffs.contents;
                uint32_t* vf_ent = (uint32_t*)mp.vf_eent.contents;
                std::vector<int32_t> cnt(V_cnt, 0);
                for (int b = 0; b < B; b++) {
                    int idx = mb_bi[b];
                    for (int j = 0; j < 8; j++) {
                        if (hj_all[(size_t)idx * 8 + j] != 0.0f) {
                            int k = jk_all[(size_t)idx * 8 + j];
                            if (k > 0) cnt[k]++;
                        }
                    }
                }
                for (int r = 0; r < n_s; r++) {
                    int k = sk_all[mb_sh_src[r]];
                    if (k > 0) cnt[k]++;
                }
                vf_offs[0] = 0;
                for (int v = 0; v < V_cnt; v++) vf_offs[v + 1] = vf_offs[v] + cnt[v];
                std::vector<int32_t> cur(vf_offs, vf_offs + V_cnt);
                for (int b = 0; b < B; b++) {
                    int idx = mb_bi[b];
                    for (int j = 0; j < 8; j++) {
                        if (hj_all[(size_t)idx * 8 + j] != 0.0f) {
                            int k = jk_all[(size_t)idx * 8 + j];
                            if (k > 0) vf_ent[cur[k]++] = compact_actor ? (uint32_t)(b * 8 + j) : (uint32_t)b;
                        }
                    }
                }
                for (int r = 0; r < n_s; r++) {
                    int k = sk_all[mb_sh_src[r]];
                    if (k > 0) vf_ent[cur[k]++] = (1u << 30) | (uint32_t)r;
                }

                // 2. Actor key_emb inverted CSR (when n_s > 0 or n_m > 0;
                //    kind 0 = shop row r, 1 = shop_dec joker d, 2 = shop_item d*10+i, 3 = move row 2*r / 2*r+1)
                if (n_s > 0 || (mv_on && n_m > 0)) {
                    int32_t* sh_offs = (int32_t*)mp.sh_eoffs.contents;
                    uint32_t* sh_ent = (uint32_t*)mp.sh_eent.contents;
                    std::fill(cnt.begin(), cnt.end(), 0);
                    if (n_s > 0) {
                        for (int r = 0; r < n_s; r++) {
                            int k = sk_all[mb_sh_src[r]];
                            if (k > 0) cnt[k]++;
                        }
                        for (int d = 0; d < n_sh_dec; d++) {
                            int idx = mb_sh_dec_bi[d];
                            for (int j = 0; j < 8; j++) {
                                if (hj_all[(size_t)idx * 8 + j] != 0.0f) {
                                    int k = jk_all[(size_t)idx * 8 + j];
                                    if (k > 0) cnt[k]++;
                                }
                            }
                            for (int i = 0; i < 10; i++) {
                                int k = ik_all[(size_t)idx * 10 + i];
                                if (k > 0) cnt[k]++;
                            }
                        }
                    }
                    if (mv_on && n_m > 0) {
                        for (int r = 0; r < n_m; r++) {
                            int fk = mfk_all[mb_mv_src[r]];
                            int tk = mtk_all[mb_mv_src[r]];
                            if (fk > 0) cnt[fk]++;
                            if (tk > 0) cnt[tk]++;
                        }
                    }
                    sh_offs[0] = 0;
                    for (int v = 0; v < V_cnt; v++) sh_offs[v + 1] = sh_offs[v] + cnt[v];
                    cur.assign(sh_offs, sh_offs + V_cnt);
                    if (n_s > 0) {
                        for (int r = 0; r < n_s; r++) {
                            int k = sk_all[mb_sh_src[r]];
                            if (k > 0) sh_ent[cur[k]++] = (uint32_t)r;
                        }
                        for (int d = 0; d < n_sh_dec; d++) {
                            int idx = mb_sh_dec_bi[d];
                            for (int j = 0; j < 8; j++) {
                                if (hj_all[(size_t)idx * 8 + j] != 0.0f) {
                                    int k = jk_all[(size_t)idx * 8 + j];
                                    if (k > 0) sh_ent[cur[k]++] = (1u << 30) | (uint32_t)d;
                                }
                            }
                            for (int i = 0; i < 10; i++) {
                                int k = ik_all[(size_t)idx * 10 + i];
                                if (k > 0) sh_ent[cur[k]++] = (2u << 30) | (uint32_t)(d * 10 + i);
                            }
                        }
                    }
                    if (mv_on && n_m > 0) {
                        for (int r = 0; r < n_m; r++) {
                            int fk = mfk_all[mb_mv_src[r]];
                            int tk = mtk_all[mb_mv_src[r]];
                            if (fk > 0) sh_ent[cur[fk]++] = (3u << 30) | (uint32_t)(2 * r);
                            if (tk > 0) sh_ent[cur[tk]++] = (3u << 30) | (uint32_t)(2 * r + 1);
                        }
                    }
                }
            };

            if (n_mb >= 4 && B >= 256) {
                dispatch_apply((size_t)n_mb, dispatch_get_global_queue(QOS_CLASS_USER_INITIATED, 0), prep_one);
            } else {
                for (int m = 0; m < n_mb; m++) prep_one((size_t)m);
            }
            prepped_valid = true;
            prepped_n_mb = n_mb;
            prepped_B = B;
            prepped_bi_ptr = all_bi;
        }
    }

    void encode_col_sum(id<MTLComputeCommandEncoder> enc, id<MTLBuffer> X, int B_r, int H_c, ParamSlice bias) {
        int do_z = (bias == P_PI_LIN1_B && !compact_actor);
        int S = (H_c >= 1024) ? 8 : 32;
        [enc setComputePipelineState:p_col_part_par];
        [enc setBuffer:X offset:0 atIndex:0];
        [enc setBuffer:(do_z ? b_zscale : b_dummy) offset:0 atIndex:1];
        [enc setBuffer:b_col_part_b offset:0 atIndex:2];
        [enc setBuffer:b_col_part_z offset:0 atIndex:3];
        [enc setBytes:&B_r length:4 atIndex:4];
        [enc setBytes:&H_c length:4 atIndex:5];
        [enc setBytes:&S length:4 atIndex:6];
        [enc setBytes:&do_z length:4 atIndex:7];
        [enc dispatchThreadgroups:MTLSizeMake((H_c + 31) / 32, S, 1) threadsPerThreadgroup:MTLSizeMake(32, 1, 1)];
        [enc setComputePipelineState:p_col_sum_par];
        [enc setBuffer:b_col_part_b offset:0 atIndex:0];
        [enc setBuffer:b_col_part_z offset:0 atIndex:1];
        [enc setBuffer:b_grad offset:(size_t)param_off[bias] * 4 atIndex:2];
        [enc setBuffer:(do_z ? b_g_go_z : b_dummy) offset:0 atIndex:3];
        [enc setBytes:&H_c length:4 atIndex:4];
        [enc setBytes:&S length:4 atIndex:5];
        [enc setBytes:&do_z length:4 atIndex:6];
        [enc dispatchThreads:MTLSizeMake(H_c, 1, 1) threadsPerThreadgroup:MTLSizeMake(std::min(H_c, 256), 1, 1)];
    }

    // Stage into shared Metal buffers.
    void stage_rollout(const RolloutObsPtrs& obs) {
        prepped_valid = false;
        int bs = obs.bs_steps;
        int ne = obs.n_envs;
        int total = bs * ne;
        cur_total = total;

        // Pass 1: fast count of shop rows in (env, t) order!
        ensure_rollout_cap(total, cap_p_tot > 0 ? cap_p_tot : 4096, cap_m_tot > 0 ? cap_m_tot : 4096, cap_hm_tot > 0 ? cap_hm_tot : 4096);
        h_sh_off.resize(total + 1);
        h_sh_off[0] = 0;

        float* vf_dst = (float*)b_vf_flat_all.contents;
        float* mn_dst = (float*)b_menu_all.contents;
        uint8_t* mk_dst = (uint8_t*)b_masks_all.contents;
        int32_t* act_dst = (int32_t*)b_act_all.contents;
        float* olp_dst = (float*)b_olp_all.contents;
        float* ov_dst  = (float*)b_ov_all.contents;
        float* adv_dst = (float*)b_adv_all.contents;
        float* ret_dst = (float*)b_ret_all.contents;
        int32_t* lay_dst = (int32_t*)b_lay_all.contents;
        uint8_t* oh_dst  = (uint8_t*)b_on_hand_all.contents;
        uint8_t* sh_dst  = (uint8_t*)b_shop_all.contents;
        uint8_t* sub_dst = (uint8_t*)b_sub_all.contents;
        int32_t* jk_dst  = (int32_t*)b_jk_all.contents;
        float* hj_dst    = (float*)b_held_j_all.contents;
        float* inh_dst   = (float*)b_inh_all.contents;
        int32_t* ik_dst  = (int32_t*)b_it_key_all.contents;
        int32_t* nit_dst = (int32_t*)b_n_it_all.contents;

        int key_offs[9];
        int cur = 0;
        for (int k = 0; k < 9; k++) { key_offs[k] = cur; cur += obs.vf_widths[k]; }
        const int pend_off = cur;
        const int* key_offs_ptr = key_offs;
        const bool use_move = (has_move_head != 0 && obs.has_move_head != 0 && obs.pending != nullptr);
        const bool use_tarot = (has_tarot_steps != 0 && obs.has_tarot_steps != 0 && obs.tarot_pending != nullptr);
        const bool use_hmove = (has_hmove_head != 0 && obs.has_hmove_head != 0 && obs.hand_pending != nullptr);
        const int tarot_off = pend_off + (use_move ? 16 : 0);
        const int hpend_off = tarot_off + (use_tarot ? 8 : 0);

        // Parallelize staging across up to 4 GCD chunks over t (sequential fi reads -> L1/L2 friendly!)
        int n_chunks = (bs >= 256) ? max_chunks : ((bs >= 64) ? 2 : 1);
        auto stage_queue = dispatch_get_global_queue(QOS_CLASS_USER_INITIATED, 0);
        dispatch_apply(n_chunks, stage_queue, ^(size_t ch) {
            int t_s = (int)((size_t)bs * ch / n_chunks);
            int t_e = (int)((size_t)bs * (ch + 1) / n_chunks);
            for (int t = t_s; t < t_e; t++) {
              for (int env = 0; env < ne; env++) {
                int bi = env * bs + t;
                size_t fi = (size_t)t * ne + env;

                // Pack 9 vf_flat keys (+ pending(16) + tarot_pending(8) + hand_pending(16) appended at offset 919..)
                float* vrow = vf_dst + (size_t)bi * d_vf_flat;
                for (int k = 0; k < 9; k++) {
                    int w = obs.vf_widths[k];
                    memcpy(vrow + key_offs_ptr[k], obs.vf_keys[k] + fi * w, (size_t)w * 4);
                }
                bool is_tarot_sub = false;
                if (use_tarot) {
                    const float* tp = obs.tarot_pending + fi * 8;
                    memcpy(vrow + tarot_off, tp, 8 * 4);
                    is_tarot_sub = (tp[0] > 0.5f);
                }
                bool is_sub = false;
                if (use_move) {
                    const float* pend = obs.pending + fi * 16;
                    memcpy(vrow + pend_off, pend, 16 * 4);
                    is_sub = is_sub || ((!is_tarot_sub) && (pend[0] <= 0.5f));
                }
                if (use_hmove) {
                    const float* hpend = obs.hand_pending + fi * 16;
                    memcpy(vrow + hpend_off, hpend, 16 * 4);
                    is_sub = is_sub || ((!is_tarot_sub) && (hpend[0] <= 0.5f));
                }
                sub_dst[bi] = is_sub ? 1 : 0;

                // Pack & transpose 5 menu keys -> (436, 5)
                float* mrow = mn_dst + (size_t)bi * N_SLOTS * 5;
                const float* m0 = obs.menu_keys[0] + fi * obs.menu_strides[0];
                const float* m1 = obs.menu_keys[1] + fi * obs.menu_strides[1];
                const float* m2 = obs.menu_keys[2] + fi * obs.menu_strides[2];
                const float* m3 = obs.menu_keys[3] + fi * obs.menu_strides[3];
                const float* m4 = obs.menu_keys[4] + fi * obs.menu_strides[4];
                for (int s = 0; s < N_SLOTS; s++) {
                    mrow[s * 5 + 0] = m0[s];
                    mrow[s * 5 + 1] = m1[s];
                    mrow[s * 5 + 2] = m2[s];
                    mrow[s * 5 + 3] = m3[s];
                    mrow[s * 5 + 4] = m4[s];
                }

                // Masks + flat rollout vectors (actions/old_values/etc. are ALREADY in bi (env, t) order after swap_and_flatten!)
                memcpy(mk_dst + (size_t)bi * A_DIM, obs.masks_u8 + fi * A_DIM, A_DIM);
                act_dst[bi] = (int32_t)obs.actions[bi];
                olp_dst[bi] = obs.old_log_probs[bi];
                ov_dst[bi]  = obs.old_values[bi];
                adv_dst[bi] = obs.advantages[bi];
                ret_dst[bi] = obs.returns_[bi];

                // Per-decision metadata from vrow
                const float* ec = vrow + key_offs_ptr[1]; // entity_counts (5)
                const float* g  = vrow + key_offs_ptr[2]; // global (235)
                const float* jk = vrow + key_offs_ptr[5]; // joker (8, 15)
                const float* it = vrow + key_offs_ptr[7]; // shop_item (10, 9)
                const float* v3 = vrow + key_offs_ptr[8]; // v3 (185)

                int h_raw = (int)lrintf(ec[0]);
                int h_clamped = std::max(0, std::min(8, h_raw));
                int hp = (g[13] > 0.0f) ? 1 : 0;
                int hd = (g[14] > 0.0f) ? 1 : 0;
                lay_dst[bi] = h_clamped * 4 + hp * 2 + hd;

                bool on_h = !is_sub && !is_tarot_sub && (g[1] > 0.5f) && (lrintf(g[15] * 15.0f) <= 8) && (h_clamped > 0);
                if (obs.has_v3) on_h = on_h && (lrintf(v3[obs.v3_hand_col] * 16.0f) <= 8);
                oh_dst[bi] = on_h ? 1 : 0;
                sh_dst[bi] = (is_tarot_sub || (!is_sub && ((g[3] > 0.5f) || (g[4] > 0.5f)))) ? 1 : 0;

                int n_jk = (int)lrintf(ec[1]);
                int n_hc = (int)lrintf(ec[0]);
                for (int c = 0; c < 8; c++) {
                    int k = (int)lrintf(jk[c * 15 + 0] * (float)n_keys);
                    jk_dst[bi * 8 + c] = std::max(0, std::min(n_keys, k));
                    hj_dst[bi * 8 + c] = (c < n_jk) ? 1.0f : 0.0f;
                    inh_dst[bi * 8 + c] = (c < n_hc) ? 1.0f : 0.0f;
                }
                int n_it = (int)lrintf(ec[3]);
                nit_dst[bi] = n_it;
                for (int i = 0; i < 10; i++) {
                    int k = (int)lrintf(it[i * 9 + 0] * (float)n_keys);
                    ik_dst[bi * 10 + i] = std::max(0, std::min(n_keys, k));
                }
              }
            }
        });

        // Scan contiguous ranges in (env, step) order. Prefix sums give each chunk
        // a disjoint slice of the packed shop rows, regardless of scheduling order.
        dispatch_apply(n_chunks, stage_queue, ^(size_t ch) {
            auto& hits = shop_hits[ch];
            hits.clear();
            for (int bi = total * ch / n_chunks; bi < total * (ch + 1) / n_chunks; ++bi) {
                h_sh_off[bi] = (int32_t)hits.size();
                if (sub_dst[bi] || (!use_tarot && !sh_dst[bi])) continue;
                int t = bi % bs;
                int env = bi / bs;
                size_t fi = (size_t)t * ne + env;
                if (obs.shop_refs_is_u8) {
                    const uint8_t* refs = (const uint8_t*)obs.shop_refs + fi * A_DIM * 4;
                    for (int a = 0; a < A_DIM; a++) {
                        uint8_t r0 = refs[a * 4 + 0];
                        if (r0 > 0) {
                            hits.push_back({bi, a, (int)r0, (int)refs[a * 4 + 1], (int)refs[a * 4 + 2], (int)refs[a * 4 + 3]});
                        }
                    }
                } else {
                    const float* refs = (const float*)obs.shop_refs + fi * A_DIM * 4;
                    for (int a = 0; a < A_DIM; a++) {
                        float r0f = refs[a * 4 + 0];
                        if (r0f > 0.5f) {
                            hits.push_back({bi, a, (int)lrintf(r0f), (int)lrintf(refs[a * 4 + 1]), (int)lrintf(refs[a * 4 + 2]), (int)lrintf(refs[a * 4 + 3])});
                        }
                    }
                }
            }
        });
        int offsets[max_chunks + 1] = {};
        for (int ch = 0; ch < n_chunks; ++ch)
            offsets[ch + 1] = offsets[ch] + (int)shop_hits[ch].size();
        int p_tot = offsets[n_chunks];
        h_sh_off[total] = p_tot;
        cur_p_tot = p_tot;

        // Pass 3: Extract move rows + per-decision move metadata ([hm_ent_a, jm_ent_a, rep_flags])
        int32_t* mv_meta_dst = (int32_t*)b_mv_meta_all.contents;
        for (int bi = 0; bi < total; bi++) {
            mv_meta_dst[3 * bi + 0] = -1;
            mv_meta_dst[3 * bi + 1] = -1;
            int t = bi % bs;
            int env = bi / bs;
            size_t fi = (size_t)t * ne + env;
            int rep_f = 0;
            if (use_move && obs.pending[fi * 16 + 3] > 0.0f) rep_f |= 1;
            if (use_hmove && obs.hand_pending[fi * 16 + 3] > 0.0f) rep_f |= 2;
            bool is_tarot_bi = (use_tarot && obs.tarot_pending != nullptr && obs.tarot_pending[fi * 8] > 0.5f);
            const float* ec_bi = vf_dst + (size_t)bi * d_vf_flat + key_offs[1];
            const float* g_bi  = vf_dst + (size_t)bi * d_vf_flat + key_offs[2];
            if (sub_dst[bi] == 0 && !is_tarot_bi && g_bi[3] > 0.5f && (int)lrintf(ec_bi[1]) >= 5) rep_f |= 4;
            mv_meta_dst[3 * bi + 2] = rep_f;
        }
        struct MoveHit { int bi; int kind; int a; int fr; int to; int is_undo; int8_t phase; };
        std::vector<MoveHit> mhits;
        if (use_move && obs.move_refs != nullptr && obs.move_jokers != nullptr) {
            h_mv_off.resize(total + 1);
            mhits.reserve(total * 2);
            for (int bi = 0; bi < total; bi++) {
                h_mv_off[bi] = (int32_t)mhits.size();
                int t = bi % bs;
                int env = bi / bs;
                size_t fi = (size_t)t * ne + env;
                bool is_tarot_bi = (use_tarot && obs.tarot_pending != nullptr && obs.tarot_pending[fi * 8] > 0.5f);
                const float* g = vf_dst + (size_t)bi * d_vf_flat + key_offs[2];
                int8_t ph_bi = -1;
                if (g[0] > 0.5f) ph_bi = 0;
                if (g[1] > 0.5f) ph_bi = 1;
                if (g[3] > 0.5f) ph_bi = 2;
                if (g[4] > 0.5f) ph_bi = 3;
                const float* refs = obs.move_refs + fi * MOVE_REFS_N * MOVE_REFS_W;
                for (int r = 0; r < MOVE_REFS_N; r++) {
                    const float* rr = refs + r * MOVE_REFS_W;
                    if (rr[0] > 0.5f) {
                        int knd = (int)lrintf(rr[0]);
                        int a_idx = (int)lrintf(rr[1]);
                        bool is_top_ent = (knd == 1 && sub_dst[bi] == 0 && !is_tarot_bi);
                        if (is_top_ent) {
                            mv_meta_dst[3 * bi + 1] = a_idx;
                        }
                        mhits.push_back({
                            bi, knd, a_idx,
                            (int)lrintf(rr[2]), (int)lrintf(rr[3]), (int)lrintf(rr[4]),
                            is_top_ent ? ph_bi : (int8_t)-1
                        });
                    }
                }
            }
            h_mv_off[total] = (int32_t)mhits.size();
        } else {
            h_mv_off.assign(total + 1, 0);
        }
        int m_tot = (int)mhits.size();
        cur_m_tot = m_tot;

        // Pass 3b: Extract hand-move rows when has_hmove_head (in bi order)
        std::vector<MoveHit> hmhits;
        if (use_hmove && obs.hmove_refs != nullptr && obs.shop_cards != nullptr) {
            h_hmv_off.resize(total + 1);
            hmhits.reserve(total * 2);
            for (int bi = 0; bi < total; bi++) {
                h_hmv_off[bi] = (int32_t)hmhits.size();
                int t = bi % bs;
                int env = bi / bs;
                size_t fi = (size_t)t * ne + env;
                bool is_tarot_bi = (use_tarot && obs.tarot_pending != nullptr && obs.tarot_pending[fi * 8] > 0.5f);
                const float* g = vf_dst + (size_t)bi * d_vf_flat + key_offs[2];
                int8_t ph_bi = -1;
                if (g[0] > 0.5f) ph_bi = 0;
                if (g[1] > 0.5f) ph_bi = 1;
                if (g[3] > 0.5f) ph_bi = 2;
                if (g[4] > 0.5f) ph_bi = 3;
                const float* refs = obs.hmove_refs + fi * HMOVE_REFS_N * HMOVE_REFS_W;
                for (int r = 0; r < HMOVE_REFS_N; r++) {
                    const float* rr = refs + r * HMOVE_REFS_W;
                    if (rr[0] > 0.5f) {
                        int knd = (int)lrintf(rr[0]);
                        int a_idx = (int)lrintf(rr[1]);
                        bool is_top_ent = (knd == 1 && sub_dst[bi] == 0 && !is_tarot_bi);
                        if (is_top_ent) {
                            mv_meta_dst[3 * bi + 0] = a_idx;
                        }
                        hmhits.push_back({
                            bi, knd, a_idx,
                            (int)lrintf(rr[2]), (int)lrintf(rr[3]), (int)lrintf(rr[4]),
                            is_top_ent ? ph_bi : (int8_t)-1
                        });
                    }
                }
            }
            h_hmv_off[total] = (int32_t)hmhits.size();
        } else {
            h_hmv_off.assign(total + 1, 0);
        }
        int hm_tot = (int)hmhits.size();
        cur_hm_tot = hm_tot;
        ensure_rollout_cap(total, p_tot, m_tot, hm_tot);

        h_sh_a.resize(p_tot);
        h_sh_sell.resize(p_tot);
        float* rn_dst = (float*)b_sh_rows_nokey.contents;
        int32_t* rk_dst = (int32_t*)b_sh_key_all.contents;
        int key_col = obs.shop_key_col;
        int nc_col  = obs.shop_ncards_col;
        int bw = obs.shop_base_w;   // 63
        int cw = obs.shop_cards_w;  // 15
        int bn = obs.shop_base_n;   // 64
        int cn = obs.shop_cards_n;  // 32

        const int* starts = offsets;
        const int n_jokers_col = key_offs[1] + 1;    // entity_counts[1]
        dispatch_apply(n_chunks, stage_queue, ^(size_t ch) {
            int idx = starts[ch];
            for (int bi = total * ch / n_chunks; bi < total * (ch + 1) / n_chunks; ++bi)
                h_sh_off[bi] += idx;
            for (const ShopHit& hit : shop_hits[ch]) {
                h_sh_a[idx] = hit.a;
                int t = hit.bi % bs;
                int env = hit.bi / bs;
                size_t fi = (size_t)t * ne + env;
                // Same bounds as v3_amx.cpp extract_shop_rows_env(_u8): base row clamped, card targets past cn zero-filled.
                int bidx = std::min(std::max(hit.r0 - 1, 0), bn - 1);
                const float* base_row = obs.shop_base + (fi * bn + bidx) * bw;
                h_sh_sell[idx] = (base_row[4] > 0.5f) ? 1 : 0;
                const float* cards_base = obs.shop_cards + fi * cn * cw;

                // Build full 108-float row on stack, extract KEY, store 107 nokey floats!
                float full_row[108];
                memcpy(full_row, base_row, (size_t)bw * 4);
                int n_tgt = (hit.r1 > 0) + (hit.r2 > 0) + (hit.r3 > 0);
                full_row[nc_col] = (float)n_tgt / 5.0f;
                int tgts[3] = {hit.r1, hit.r2, hit.r3};
                for (int q = 0; q < 3; q++) {
                    float* dst_c = full_row + bw + q * cw;
                    if (tgts[q] > 0 && tgts[q] <= cn) memcpy(dst_c, cards_base + (tgts[q] - 1) * cw, (size_t)cw * 4);
                    else memset(dst_c, 0, (size_t)cw * 4);
                }
                int k_id = (int)lrintf(full_row[key_col]);
                rk_dst[idx] = std::max(0, std::min(n_keys, k_id));
                if (copier_on()) {
                    const float* mj = obs.move_jokers + fi * MOVE_JOKERS_N * 15;
                    copier::Board board;
                    if (rk_dst[idx] == copier_table.blueprint || rk_dst[idx] == copier_table.brainstorm)
                        board = copier::read_board(mj, vf_dst[(size_t)hit.bi * d_vf_flat + n_jokers_col], copier_table);
                    copier::shop_facts(mj, board, base_row, rk_dst[idx], copier_table,
                                       (float*)b_cp_sh_feat.contents + (size_t)idx * copier::FEAT,
                                       (int32_t*)b_cp_sh_keys.contents + (size_t)idx * copier::JOKERS);
                }
                float* out = rn_dst + (size_t)idx * 107;
                memcpy(out, full_row, (size_t)key_col * 4);
                memcpy(out + key_col, full_row + key_col + 1, (size_t)(108 - key_col - 1) * 4);
                ++idx;
            }
        });

        h_mv_a.resize(m_tot);
        h_mv_phase.resize(m_tot);
        if (m_tot > 0) {
            float* mf_dst = (float*)b_mv_feat_all.contents;
            int32_t* mfk_dst = (int32_t*)b_mv_fk_all.contents;
            int32_t* mtk_dst = (int32_t*)b_mv_tk_all.contents;
            for (int idx = 0; idx < m_tot; idx++) {
                const MoveHit& mh = mhits[idx];
                h_mv_a[idx] = mh.a;
                h_mv_phase[idx] = mh.phase;
                int t = mh.bi % bs;
                int env = mh.bi / bs;
                size_t fi = (size_t)t * ne + env;
                const float* mj = obs.move_jokers + fi * MOVE_JOKERS_N * 15;
                float* dst = mf_dst + (size_t)idx * MOVE_BASE_W;
                memset(dst, 0, MOVE_BASE_W * sizeof(float));
                int kc = std::min(std::max(mh.kind - 1, 0), 2);
                dst[kc] = 1.0f;
                bool fr_ok = (mh.fr >= 1 && mh.fr <= MOVE_JOKERS_N);
                bool to_ok = (mh.to >= 1 && mh.to <= MOVE_JOKERS_N);
                int fk = 0, tk = 0;
                if (fr_ok) {
                    const float* frow = mj + (mh.fr - 1) * 15;
                    memcpy(dst + 3, frow, 15 * sizeof(float));
                    dst[18 + (mh.fr - 1)] = 1.0f;
                    fk = std::min(std::max((int)lrintf(frow[0] * (float)n_keys), 0), n_keys);
                }
                if (to_ok) {
                    const float* trow = mj + (mh.to - 1) * 15;
                    memcpy(dst + 34, trow, 15 * sizeof(float));
                    dst[49 + (mh.to - 1)] = 1.0f;
                    tk = std::min(std::max((int)lrintf(trow[0] * (float)n_keys), 0), n_keys);
                }
                dst[65] = (float)mh.is_undo;
                dst[66] = (mh.kind == 3 && fr_ok && to_ok) ? ((float)(mh.to - mh.fr) / (float)MOVE_JOKERS_N) : 0.0f;
                mfk_dst[idx] = fk;
                mtk_dst[idx] = tk;
                if (copier_on()) {
                    copier::Board board = copier::read_board(
                        mj, vf_dst[(size_t)mh.bi * d_vf_flat + n_jokers_col], copier_table);
                    copier::move_facts(mj, board, mh.kind, mh.fr, mh.to, copier_table,
                                       (float*)b_cp_mv_feat.contents + (size_t)idx * copier::FEAT,
                                       (int32_t*)b_cp_mv_keys.contents + (size_t)idx * copier::JOKERS);
                }
            }
        }

        h_hmv_a.resize(hm_tot);
        h_hmv_phase.resize(hm_tot);
        if (hm_tot > 0) {
            float* hmf_dst = (float*)b_hmv_feat_all.contents;
            for (int idx = 0; idx < hm_tot; idx++) {
                const MoveHit& mh = hmhits[idx];
                h_hmv_a[idx] = mh.a;
                h_hmv_phase[idx] = mh.phase;
                int t = mh.bi % bs;
                int env = mh.bi / bs;
                size_t fi = (size_t)t * ne + env;
                const float* sc = obs.shop_cards + fi * HMOVE_SLOTS_N * 15;
                float* dst = hmf_dst + (size_t)idx * HMOVE_IN_W;
                memset(dst, 0, HMOVE_IN_W * sizeof(float));
                int kc = std::min(std::max(mh.kind - 1, 0), 2);
                dst[kc] = 1.0f;
                bool fr_ok = (mh.fr >= 1 && mh.fr <= HMOVE_SLOTS_N);
                bool to_ok = (mh.to >= 1 && mh.to <= HMOVE_SLOTS_N);
                if (fr_ok) {
                    const float* frow = sc + (mh.fr - 1) * 15;
                    memcpy(dst + 3, frow, 15 * sizeof(float));
                    dst[18 + (mh.fr - 1)] = 1.0f;
                }
                if (to_ok) {
                    const float* trow = sc + (mh.to - 1) * 15;
                    memcpy(dst + 50, trow, 15 * sizeof(float));
                    dst[65 + (mh.to - 1)] = 1.0f;
                }
                dst[97] = (float)mh.is_undo;
                dst[98] = (mh.kind == 3 && fr_ok && to_ok) ? ((float)(mh.to - mh.fr) / (float)HMOVE_SLOTS_N) : 0.0f;
            }
        }
    }

    // Encode and run one or more minibatches. Returns number of minibatches actually executed.
    int run_minibatches(
        const int32_t* all_bi, int n_mb, int B,
        float clip_range, int use_clip_vf, float clip_range_vf, float ent_coef, float jm_move_scale, float vf_coef,
        float move_prior_coef, float jm_prior, float hm_prior, int move_prior_mode,
        float sell_prior_coef, float sell_prior,
        float max_grad_norm, int normalize_advantage, int check_kl_flag, float target_kl,
        MinibatchResult* out_results)
    {
        @autoreleasepool {
            if (poisoned) {
                prepped_valid = false;
                return -99;
            }
            if (!prepped_valid || prepped_n_mb != n_mb || prepped_B != B || prepped_bi_ptr != all_bi) {
                prep_minibatches(all_bi, n_mb, B);
            }
            // Always clear prepped_valid on exit so no stale index buffers ever persist across calls or errors!
            struct ClearPrepGuard {
                bool& flag;
                ~ClearPrepGuard() { flag = false; }
            } clear_prep_guard{prepped_valid};
            {
                // Clear the sticky non-finite grad flag: nothing is in flight between calls.
                float* cs = (float*)b_clip_scale.contents;
                cs[1] = 0.0f;
                cs[2] = -1.0f;
            }
            const bool check_kl = (check_kl_flag != 0);
            const float eff_clip_vf = use_clip_vf ? clip_range_vf : -1.0f;
            id<MTLCommandBuffer> inflight[RING] = {nil, nil, nil, nil};
            uint32_t queued_step[P_NUM_SLICES];
            memcpy(queued_step, param_step, sizeof(param_step));
            uint32_t slot_after_step[RING][P_NUM_SLICES];
            bool slot_has_grad[RING][P_NUM_SLICES];
            auto drain_on_error = [&]() {
                for (int r = 0; r < RING; r++) {
                    if (inflight[r] != nil) {
                        [inflight[r] waitUntilCompleted];
                        inflight[r] = nil;
                    }
                }
            };
            int ran = 0;

            for (int m = 0; m < n_mb; m++) {
                int slot = m % RING;
                if (inflight[slot] != nil) {
                    bool ok = wait_and_check(inflight[slot], "pipelined_ring");
                    inflight[slot] = nil;
                    if (!ok) {
                        drain_on_error();
                        return -12;
                    }
                    memcpy(param_step, slot_after_step[slot], sizeof(param_step));
                    memcpy(last_has_grad, slot_has_grad[slot], sizeof(last_has_grad));
                }

                const MBPrepped& mp = prepped_mbs[m];
                const int n_h = mp.n_h;
                const int n_nonshop = mp.n_nonshop;
                const int n_sh_dec = mp.n_sh_dec;
                const int n_s = mp.n_s;
                const int n_m = mp.n_m;
                const int n_hm = mp.n_hm;
                bool has_hand = (n_h > 0);
                bool has_shop_phase = (n_sh_dec > 0);
                bool has_shop_rows = (n_s > 0);
                bool has_move_rows = (has_move_head && n_m > 0);
                bool has_hmove_rows = (has_hmove_head && n_hm > 0);
                bool has_any_move_rows = (has_move_rows || has_hmove_rows);
                const bool unified_lg = (has_move_head != 0 || has_tarot_steps != 0 || has_hmove_head != 0);
                bool shop_params_active = has_tarot_steps ? has_shop_rows : has_shop_phase;
                // Prepare per-slice active flags & Adam bias corrections (matching PyTorch Adam double precision!)
                ParamInfo* pinfo = (ParamInfo*)b_mb_pinfo[slot].contents;
                for (int p = 0; p < P_NUM_SLICES; p++) {
                    bool act = true;
                    if (p >= P_SLOT_W1 && p <= P_SLOT_B2) act = has_hand;
                    else if (p == P_KEY_EMB) act = (shop_params_active || has_move_rows);
                    else if (p >= P_SHOP_ROW_W && p <= P_SHOP_OFFER_B) act = shop_params_active;
                    else if (p >= P_MOVE_ROW_W && p <= P_MOVE_OUT_B) act = has_move_rows;
                    else if (p >= P_HMOVE_ROW_W && p <= P_HMOVE_OUT_B) act = has_hmove_rows;
                    else if (p == P_COPY_SHOP_W) act = has_shop_rows;
                    else if (p == P_COPY_MOVE_W) act = has_move_rows;
                    else if (p == P_MOVE_PHASE_B) act = (has_move_phase_bias && mp.n_jm_ent > 0);
                    else if (p == P_HMOVE_PHASE_B) act = (has_move_phase_bias && mp.n_hm_ent > 0);
                    if (param_cnt[p] == 0) act = false;
                    pinfo[p].offset = param_off[p];
                    pinfo[p].count  = param_cnt[p];
                    pinfo[p].active = act ? 1u : 0u;
                    // If target_kl triggers early stop or a GPU fault occurs, we do not commit param_step.
                    uint32_t next_step = queued_step[p] + (act ? 1u : 0u);
                    if (act) {
                        double bc1 = 1.0 - pow(beta1, (double)next_step);
                        double bc2 = 1.0 - pow(beta2, (double)next_step);
                        pinfo[p].step_size  = (float)(lr / bc1);
                        pinfo[p].inv_bc2_rt = (float)(1.0 / sqrt(bc2));
                    } else {
                        pinfo[p].step_size  = 0.0f;
                        pinfo[p].inv_bc2_rt = 1.0f;
                    }
                }

                // Helper to encode forward + loss
                auto encode_forward_and_loss = [&](id<MTLCommandBuffer> cb) {
                    // 0. Zero grads
                    {
                        id<MTLBlitCommandEncoder> blit = [cb blitCommandEncoder];
                        [blit fillBuffer:b_grad range:NSMakeRange(0, (size_t)total_param_floats * 4) value:0];
                        [blit endEncoding];
                    }

                    const bool use_na = (na_mode == 1 && na_ready);
                    const bool na_fwd_f16 = (na_mode == 1);
                    const int na_fwd_kind = na_fwd_f16 ? 0 : 1; // 0=f16xf16, 1=b16xb16
                    const int na_bwd_kind = na_fwd_f16 ? 2 : 1; // 2=b16xf16, 1=b16xb16

                    // 1. Actor trunk forward: pre-fold LN into W_eff + sparse_ln_gather
                    if (use_na) {
                        {
                            id<MTLComputeCommandEncoder> enc = [cb computeCommandEncoder];
                            encode_cast16(enc, na_fwd_f16, b_param, (size_t)param_off[P_ACT_W]*4, b_na_act_w, (uint32_t)(A_DIM * trunk_w));
                            encode_cast16(enc, na_fwd_f16, b_param, (size_t)param_off[P_PI_LIN2_W]*4, b_na_pi_lin2_w, (uint32_t)(trunk_w * trunk_w));
                            encode_cast16(enc, na_fwd_f16, b_param, (size_t)param_off[P_VF_LIN2_W]*4, b_na_vf_lin2_w, (uint32_t)(trunk_w * trunk_w));
                            if (has_shop_rows) {
                                encode_cast16(enc, na_fwd_f16, b_param, (size_t)param_off[P_SHOP_CTX_W]*4, b_na_sh_ctx_w, (uint32_t)(head_w * shop_ctx_in));
                                encode_cast16(enc, na_fwd_f16, b_param, (size_t)param_off[P_SHOP_ROW_W]*4, b_na_sh_row_w, (uint32_t)(head_w * 115));
                                encode_cast16(enc, na_fwd_f16, b_param, (size_t)param_off[P_SHOP_MID_W]*4, b_na_sh_mid_w, (uint32_t)(head_w * head_w));
                                encode_cast16(enc, na_fwd_f16, b_param, (size_t)param_off[P_VF_SHOP_ROW_W]*4, b_na_vf_sh_row_w, (uint32_t)(head_w * 115));
                            }

                            if (compact_actor) {
                                [enc setComputePipelineState:(na_fwd_f16 ? p_na_critic_pre_f16 : p_na_critic_pre_b16)];
                                [enc setBuffer:b_param offset:(size_t)param_off[P_PI_LIN1_W_ACT]*4 atIndex:0];
                                [enc setBuffer:b_param offset:(size_t)param_off[P_PI_LN0_W]*4 atIndex:1];
                                [enc setBuffer:b_param offset:(size_t)param_off[P_PI_LN0_B]*4 atIndex:2];
                                [enc setBuffer:b_param offset:(size_t)param_off[P_PI_LIN1_B]*4 atIndex:3];
                                [enc setBuffer:b_na_pi_w_eff offset:0 atIndex:4];
                                [enc setBuffer:b_wz_beta_b offset:0 atIndex:5];
                                [enc setBytes:&d_pi length:4 atIndex:6];
                                [enc dispatchThreadgroups:MTLSizeMake(trunk_w, 1, 1) threadsPerThreadgroup:MTLSizeMake(256, 1, 1)];

                                [enc setComputePipelineState:(na_fwd_f16 ? p_na_compact_pi_ln_f16 : p_na_compact_pi_ln_b16)];
                                [enc setBuffer:b_vf_flat_all offset:0 atIndex:0];
                                [enc setBuffer:b_jk_all offset:0 atIndex:1];
                                [enc setBuffer:b_held_j_all offset:0 atIndex:2];
                                [enc setBuffer:b_param offset:(size_t)param_off[P_PI_KEY_EMB]*4 atIndex:3];
                                [enc setBuffer:mp.bi offset:0 atIndex:4];
                                [enc setBuffer:b_xhat offset:0 atIndex:5];
                                [enc setBuffer:b_zscale offset:0 atIndex:6];
                                [enc setBytes:&d_vf_flat length:4 atIndex:7];
                                [enc setBytes:&d_pi length:4 atIndex:8];
                                [enc setBytes:&pi_ln_eps length:4 atIndex:9];
                                [enc setBuffer:b_na_xhat offset:0 atIndex:10];
                                [enc dispatchThreadgroups:MTLSizeMake(B, 1, 1) threadsPerThreadgroup:MTLSizeMake(256, 1, 1)];
                            } else {
                                [enc setComputePipelineState:(na_fwd_f16 ? p_na_actor_wz_f16 : p_na_actor_wz_b16)];
                                [enc setBuffer:b_param offset:(size_t)param_off[P_PI_LIN1_W_ACT]*4 atIndex:0];
                                [enc setBuffer:b_param offset:(size_t)param_off[P_PI_LIN1_W_ZERO]*4 atIndex:1];
                                [enc setBuffer:b_param offset:(size_t)param_off[P_PI_LN0_W]*4 atIndex:2];
                                [enc setBuffer:b_param offset:(size_t)param_off[P_PI_LN0_B]*4 atIndex:3];
                                [enc setBuffer:b_param offset:(size_t)param_off[P_PI_LIN1_B]*4 atIndex:4];
                                [enc setBuffer:b_na_pi_w_eff offset:0 atIndex:5];
                                [enc setBuffer:b_wz_gamma offset:0 atIndex:6];
                                [enc setBuffer:b_wz_beta_b offset:0 atIndex:7];
                                [enc setBytes:&d_pi_act length:4 atIndex:8];
                                [enc setBytes:&d_pi_zero length:4 atIndex:9];
                                [enc dispatchThreadgroups:MTLSizeMake(trunk_w, 1, 1) threadsPerThreadgroup:MTLSizeMake(256, 1, 1)];

                                [enc setComputePipelineState:(na_fwd_f16 ? p_na_sparse_ln_f16 : p_na_sparse_ln_b16)];
                                [enc setBuffer:b_vf_flat_all offset:0 atIndex:0];
                                [enc setBuffer:b_menu_all offset:0 atIndex:1];
                                [enc setBuffer:mp.bi offset:0 atIndex:2];
                                [enc setBuffer:b_na_xhat offset:0 atIndex:3];
                                [enc setBuffer:b_zscale offset:0 atIndex:4];
                                [enc setBytes:&d_vf_flat length:4 atIndex:5];
                                [enc setBytes:&d_pi_act length:4 atIndex:6];
                                [enc setBytes:&d_pi length:4 atIndex:7];
                                [enc setBytes:&pi_ln_eps length:4 atIndex:8];
                                [enc dispatchThreadgroups:MTLSizeMake(B, 1, 1) threadsPerThreadgroup:MTLSizeMake(256, 1, 1)];
                            }
                            [enc endEncoding];
                        }
                        encode_na_gemm(cb, na_fwd_kind, false, true, B, trunk_w, d_pi_act, b_na_xhat, b_na_pi_w_eff, b_pi_z1, 0);
                        {
                            id<MTLComputeCommandEncoder> enc = [cb computeCommandEncoder];
                            [enc setComputePipelineState:(na_fwd_f16 ? p_na_bias_silu_f16 : p_na_bias_silu_b16)];
                            [enc setBuffer:b_pi_z1 offset:0 atIndex:0];
                            [enc setBuffer:b_pi_a1 offset:0 atIndex:1];
                            [enc setBuffer:b_na_pi_a1 offset:0 atIndex:2];
                            [enc setBuffer:b_wz_beta_b offset:0 atIndex:3];
                            [enc setBuffer:b_wz_gamma offset:0 atIndex:4];
                            [enc setBuffer:b_zscale offset:0 atIndex:5];
                            int H_tw = trunk_w, use_wz = compact_actor ? 0 : 1;
                            [enc setBytes:&B length:4 atIndex:6];
                            [enc setBytes:&H_tw length:4 atIndex:7];
                            [enc setBytes:&use_wz length:4 atIndex:8];
                            [enc dispatchThreads:MTLSizeMake(trunk_w, B, 1) threadsPerThreadgroup:MTLSizeMake(trunk_w, 1, 1)];
                            [enc endEncoding];
                        }
                        encode_na_gemm(cb, na_fwd_kind, false, true, B, trunk_w, trunk_w, b_na_pi_a1, b_na_pi_lin2_w, b_pi_z2, 0);
                        {
                            id<MTLComputeCommandEncoder> enc = [cb computeCommandEncoder];
                            [enc setComputePipelineState:(na_fwd_f16 ? p_na_bias_silu_f16 : p_na_bias_silu_b16)];
                            [enc setBuffer:b_pi_z2 offset:0 atIndex:0];
                            [enc setBuffer:b_latent_pi offset:0 atIndex:1];
                            [enc setBuffer:b_na_latent_pi offset:0 atIndex:2];
                            [enc setBuffer:b_param offset:(size_t)param_off[P_PI_LIN2_B]*4 atIndex:3];
                            [enc setBuffer:b_dummy offset:0 atIndex:4];
                            [enc setBuffer:b_dummy offset:0 atIndex:5];
                            int H_tw = trunk_w, use_wz = 0;
                            [enc setBytes:&B length:4 atIndex:6];
                            [enc setBytes:&H_tw length:4 atIndex:7];
                            [enc setBytes:&use_wz length:4 atIndex:8];
                            [enc dispatchThreads:MTLSizeMake(trunk_w, B, 1) threadsPerThreadgroup:MTLSizeMake(trunk_w, 1, 1)];
                            [enc endEncoding];
                        }
                        if (n_nonshop > 0) {
                            if (n_nonshop < B) {
                                id<MTLComputeCommandEncoder> enc = [cb computeCommandEncoder];
                                [enc setComputePipelineState:(na_fwd_f16 ? p_na_gather128_f16 : p_na_gather128_b16)];
                                [enc setBuffer:b_latent_pi offset:0 atIndex:0];
                                [enc setBuffer:mp.nonshop_b offset:0 atIndex:1];
                                [enc setBuffer:b_na_lat_ns offset:0 atIndex:2];
                                [enc setBytes:&n_nonshop length:4 atIndex:3];
                                [enc dispatchThreads:MTLSizeMake(trunk_w, n_nonshop, 1) threadsPerThreadgroup:MTLSizeMake(trunk_w, 1, 1)];
                                [enc endEncoding];
                                encode_na_gemm(cb, na_fwd_kind, false, true, n_nonshop, A_DIM, trunk_w, b_na_lat_ns, b_na_act_w, b_base_lg, 0);
                            } else {
                                encode_na_gemm(cb, na_fwd_kind, false, true, B, A_DIM, trunk_w, b_na_latent_pi, b_na_act_w, b_base_lg, 0);
                            }
                        }
                    } else {
                    {
                        id<MTLComputeCommandEncoder> enc = [cb computeCommandEncoder];
                        if (compact_actor) {
                            [enc setComputePipelineState:p_critic_pre];
                            [enc setBuffer:b_param offset:(size_t)param_off[P_PI_LIN1_W_ACT]*4 atIndex:0];
                            [enc setBuffer:b_param offset:(size_t)param_off[P_PI_LN0_W]*4 atIndex:1];
                            [enc setBuffer:b_param offset:(size_t)param_off[P_PI_LN0_B]*4 atIndex:2];
                            [enc setBuffer:b_param offset:(size_t)param_off[P_PI_LIN1_B]*4 atIndex:3];
                            [enc setBuffer:b_pi_w_eff offset:0 atIndex:4];
                            [enc setBuffer:b_wz_beta_b offset:0 atIndex:5];
                            [enc setBytes:&d_pi length:4 atIndex:6];
                            [enc dispatchThreadgroups:MTLSizeMake(trunk_w, 1, 1) threadsPerThreadgroup:MTLSizeMake(256, 1, 1)];

                            [enc setComputePipelineState:p_compact_pi_ln];
                            [enc setBuffer:b_vf_flat_all offset:0 atIndex:0];
                            [enc setBuffer:b_jk_all offset:0 atIndex:1];
                            [enc setBuffer:b_held_j_all offset:0 atIndex:2];
                            [enc setBuffer:b_param offset:(size_t)param_off[P_PI_KEY_EMB]*4 atIndex:3];
                            [enc setBuffer:mp.bi offset:0 atIndex:4];
                            [enc setBuffer:b_xhat offset:0 atIndex:5];
                            [enc setBuffer:b_zscale offset:0 atIndex:6];
                            [enc setBytes:&d_vf_flat length:4 atIndex:7];
                            [enc setBytes:&d_pi length:4 atIndex:8];
                            [enc setBytes:&pi_ln_eps length:4 atIndex:9];
                            [enc dispatchThreadgroups:MTLSizeMake(B, 1, 1) threadsPerThreadgroup:MTLSizeMake(256, 1, 1)];
                        } else {
                            [enc setComputePipelineState:p_actor_wz];
                            [enc setBuffer:b_param offset:(size_t)param_off[P_PI_LIN1_W_ACT]*4 atIndex:0];
                            [enc setBuffer:b_param offset:(size_t)param_off[P_PI_LIN1_W_ZERO]*4 atIndex:1];
                            [enc setBuffer:b_param offset:(size_t)param_off[P_PI_LN0_W]*4 atIndex:2];
                            [enc setBuffer:b_param offset:(size_t)param_off[P_PI_LN0_B]*4 atIndex:3];
                            [enc setBuffer:b_param offset:(size_t)param_off[P_PI_LIN1_B]*4 atIndex:4];
                            [enc setBuffer:b_pi_w_eff offset:0 atIndex:5];
                            [enc setBuffer:b_wz_gamma offset:0 atIndex:6];
                            [enc setBuffer:b_wz_beta_b offset:0 atIndex:7];
                            [enc setBytes:&d_pi_act length:4 atIndex:8];
                            [enc setBytes:&d_pi_zero length:4 atIndex:9];
                            [enc dispatchThreadgroups:MTLSizeMake(trunk_w, 1, 1) threadsPerThreadgroup:MTLSizeMake(256, 1, 1)];

                            [enc setComputePipelineState:p_sparse_ln];
                            [enc setBuffer:b_vf_flat_all offset:0 atIndex:0];
                            [enc setBuffer:b_menu_all offset:0 atIndex:1];
                            [enc setBuffer:mp.bi offset:0 atIndex:2];
                            [enc setBuffer:b_xhat offset:0 atIndex:3];
                            [enc setBuffer:b_zscale offset:0 atIndex:4];
                            [enc setBytes:&d_vf_flat length:4 atIndex:5];
                            [enc setBytes:&d_pi_act length:4 atIndex:6];
                            [enc setBytes:&d_pi length:4 atIndex:7];
                            [enc setBytes:&pi_ln_eps length:4 atIndex:8];
                            [enc dispatchThreadgroups:MTLSizeMake(B, 1, 1) threadsPerThreadgroup:MTLSizeMake(256, 1, 1)];
                        }
                        [enc endEncoding];
                    }
                    encode_gemm(cb, false, true, B, trunk_w, d_pi_act, b_xhat, 0, b_pi_w_eff, 0, b_pi_z1, 0);
                    {
                        id<MTLComputeCommandEncoder> enc = [cb computeCommandEncoder];
                        [enc setComputePipelineState:p_bias_wz_silu];
                        [enc setBuffer:b_pi_z1 offset:0 atIndex:0];
                        [enc setBuffer:b_pi_a1 offset:0 atIndex:1];
                        [enc setBuffer:b_wz_beta_b offset:0 atIndex:2];
                        [enc setBuffer:b_wz_gamma offset:0 atIndex:3];
                        [enc setBuffer:b_zscale offset:0 atIndex:4];
                        int H_tw = trunk_w, use_wz = compact_actor ? 0 : 1;
                        [enc setBytes:&B length:4 atIndex:5];
                        [enc setBytes:&H_tw length:4 atIndex:6];
                        [enc setBytes:&use_wz length:4 atIndex:7];
                        [enc dispatchThreads:MTLSizeMake(trunk_w, B, 1) threadsPerThreadgroup:MTLSizeMake(trunk_w, 1, 1)];
                        [enc endEncoding];
                    }
                    encode_gemm(cb, false, true, B, trunk_w, trunk_w,
                                b_pi_a1, 0, b_param, (size_t)param_off[P_PI_LIN2_W]*4, b_pi_z2, 0);
                    {
                        id<MTLComputeCommandEncoder> enc = [cb computeCommandEncoder];
                        [enc setComputePipelineState:p_bias_wz_silu];
                        [enc setBuffer:b_pi_z2 offset:0 atIndex:0];
                        [enc setBuffer:b_latent_pi offset:0 atIndex:1];
                        [enc setBuffer:b_param offset:(size_t)param_off[P_PI_LIN2_B]*4 atIndex:2];
                        [enc setBuffer:b_dummy offset:0 atIndex:3];
                        [enc setBuffer:b_dummy offset:0 atIndex:4];
                        int H_tw = trunk_w, use_wz = 0;
                        [enc setBytes:&B length:4 atIndex:5];
                        [enc setBytes:&H_tw length:4 atIndex:6];
                        [enc setBytes:&use_wz length:4 atIndex:7];
                        [enc dispatchThreads:MTLSizeMake(trunk_w, B, 1) threadsPerThreadgroup:MTLSizeMake(trunk_w, 1, 1)];
                        [enc endEncoding];
                    }
                    if (n_nonshop > 0) {
                        if (n_nonshop < B) {
                            id<MTLComputeCommandEncoder> enc = [cb computeCommandEncoder];
                            [enc setComputePipelineState:p_gather_128];
                            [enc setBuffer:b_latent_pi offset:0 atIndex:0];
                            [enc setBuffer:mp.nonshop_b offset:0 atIndex:1];
                            [enc setBuffer:b_lat_ns offset:0 atIndex:2];
                            [enc setBytes:&n_nonshop length:4 atIndex:3];
                            [enc dispatchThreads:MTLSizeMake(trunk_w, n_nonshop, 1) threadsPerThreadgroup:MTLSizeMake(trunk_w, 1, 1)];
                            [enc endEncoding];
                            encode_gemm(cb, false, true, n_nonshop, A_DIM, trunk_w,
                                        b_lat_ns, 0, b_param, (size_t)param_off[P_ACT_W]*4, b_base_lg, 0);
                        } else {
                            encode_gemm(cb, false, true, B, A_DIM, trunk_w,
                                        b_latent_pi, 0, b_param, (size_t)param_off[P_ACT_W]*4, b_base_lg, 0);
                        }
                    }
                    }

                    // 3. SlotHead forward (if n_h > 0)
                    if (has_hand) {
                        {
                            id<MTLComputeCommandEncoder> enc = [cb computeCommandEncoder];
                            [enc setComputePipelineState:p_prep_slot_w];
                            [enc setBuffer:b_param offset:(size_t)param_off[P_SLOT_W1]*4 atIndex:0];
                            [enc setBuffer:b_sw_sum offset:0 atIndex:1];
                            [enc setBuffer:b_sw_max offset:0 atIndex:2];
                            [enc setBuffer:b_sw_smk offset:0 atIndex:3];
                            [enc setBuffer:b_sw_kept offset:0 atIndex:4];
                            [enc setBuffer:b_sw_lay offset:0 atIndex:5];
                            [enc setBuffer:b_sw_menu offset:0 atIndex:6];
                            [enc setBuffer:b_sw_lat offset:0 atIndex:7];
                            [enc dispatchThreadgroups:MTLSizeMake(head_w, 1, 1) threadsPerThreadgroup:MTLSizeMake(64, 1, 1)];

                            [enc setComputePipelineState:p_slot_oh];
                            [enc setBuffer:b_vf_flat_all offset:0 atIndex:0];
                            [enc setBuffer:b_inh_all offset:0 atIndex:1];
                            [enc setBuffer:b_latent_pi offset:0 atIndex:2];
                            [enc setBuffer:mp.hand_bi offset:0 atIndex:3];
                            [enc setBuffer:mp.hand_b offset:0 atIndex:4];
                            [enc setBuffer:b_hc_h offset:0 atIndex:5];
                            [enc setBuffer:b_oh_h offset:0 atIndex:6];
                            [enc setBuffer:b_oh_sum offset:0 atIndex:7];
                            [enc setBuffer:b_lat_h offset:0 atIndex:8];
                            [enc setBytes:&d_vf_flat length:4 atIndex:9];
                            [enc setBytes:&hc_col_off length:4 atIndex:10];
                            [enc dispatchThreadgroups:MTLSizeMake(n_h, 1, 1) threadsPerThreadgroup:MTLSizeMake(32, 1, 1)];
                            [enc endEncoding];
                        }
                        encode_gemm(cb, false, true, n_h * 8, head_w, 15, b_hc_h, 0, b_sw_sum, 0, b_card_proj, 0, false);
                        encode_gemm(cb, false, true, n_h * 8, head_w, 17, b_oh_h, 0, b_sw_smk, 0, b_card_proj, 0, true);
                        encode_gemm(cb, false, true, n_h, head_w, trunk_w, b_lat_h, 0, b_sw_lat, 0, b_dec_proj, 0, false);
                        encode_gemm(cb, false, true, n_h, head_w, 17, b_oh_sum, 0, b_sw_kept, 0, b_dec_proj, 0, true);
                        {
                            id<MTLComputeCommandEncoder> enc = [cb computeCommandEncoder];
                            [enc setComputePipelineState:p_add_row_bias];
                            [enc setBuffer:b_dec_proj offset:0 atIndex:0];
                            [enc setBuffer:b_param offset:(size_t)param_off[P_SLOT_B1]*4 atIndex:1];
                            int C_hw = head_w;
                            [enc setBytes:&n_h length:4 atIndex:2];
                            [enc setBytes:&C_hw length:4 atIndex:3];
                            [enc dispatchThreads:MTLSizeMake(head_w, n_h, 1) threadsPerThreadgroup:MTLSizeMake(head_w, 1, 1)];

                            int chunks = 8;
                            id<MTLComputePipelineState> slot_fwd_pso = (slot_act == 0)
                                ? (fast_tanh ? p_slot_fwd_fast : p_slot_fwd)
                                : ((slot_act == 4 && fast_silu) ? p_slot_fwd_silu_fast : p_slot_fwd_act[slot_act]);
                            [enc setComputePipelineState:slot_fwd_pso];
                            [enc setBuffer:b_hc_h offset:0 atIndex:0];
                            [enc setBuffer:b_card_proj offset:0 atIndex:1];
                            [enc setBuffer:b_dec_proj offset:0 atIndex:2];
                            [enc setBuffer:b_menu_all offset:0 atIndex:3];
                            [enc setBuffer:b_card_idx offset:0 atIndex:4];
                            [enc setBuffer:b_card_cnt offset:0 atIndex:5];
                            [enc setBuffer:b_lay_all offset:0 atIndex:6];
                            [enc setBuffer:b_h_ncombos offset:0 atIndex:7];
                            [enc setBuffer:mp.hand_bi offset:0 atIndex:8];
                            [enc setBuffer:b_sw_max offset:0 atIndex:9];
                            [enc setBuffer:b_sw_menu offset:0 atIndex:10];
                            [enc setBuffer:b_sw_lay offset:0 atIndex:11];
                            [enc setBuffer:b_param offset:(size_t)param_off[P_SLOT_W2]*4 atIndex:12];
                            [enc setBuffer:b_param offset:(size_t)param_off[P_SLOT_B2]*4 atIndex:13];
                            [enc setBuffer:b_h_slot offset:0 atIndex:14];
                            [enc setBuffer:b_slot_out offset:0 atIndex:15];
                            [enc setBytes:&chunks length:4 atIndex:16];
                            [enc dispatchThreadgroups:MTLSizeMake(chunks, n_h, 1) threadsPerThreadgroup:MTLSizeMake(32, 1, 1)];
                            if (has_slot_center) {
                                [enc setComputePipelineState:p_slot_center];
                                [enc setBuffer:b_slot_out offset:0 atIndex:0];
                                [enc setBuffer:b_lay_all offset:0 atIndex:1];
                                [enc setBuffer:b_h_ncombos offset:0 atIndex:2];
                                [enc setBuffer:mp.hand_bi offset:0 atIndex:3];
                                [enc dispatchThreadgroups:MTLSizeMake(n_h, 1, 1) threadsPerThreadgroup:MTLSizeMake(256, 1, 1)];
                            }
                            [enc endEncoding];
                        }
                    }

                    // 4. Shop Head forward (ONLY on n_sh_dec shop decisions when has_shop_rows!)
                    if (has_shop_rows) {
                        {
                            id<MTLComputeCommandEncoder> enc = [cb computeCommandEncoder];
                            [enc setComputePipelineState:(use_na ? (na_fwd_f16 ? p_na_sh_ctx_prep_f16 : p_na_sh_ctx_prep_b16) : p_sh_ctx_fwd)];
                            [enc setBuffer:b_latent_pi offset:0 atIndex:0];
                            [enc setBuffer:b_vf_flat_all offset:0 atIndex:1];
                            [enc setBuffer:b_jk_all offset:0 atIndex:2];
                            [enc setBuffer:b_held_j_all offset:0 atIndex:3];
                            [enc setBuffer:b_it_key_all offset:0 atIndex:4];
                            [enc setBuffer:b_n_it_all offset:0 atIndex:5];
                            [enc setBuffer:mp.sh_dec_b offset:0 atIndex:6];
                            [enc setBuffer:mp.sh_dec_bi offset:0 atIndex:7];
                            [enc setBuffer:b_param offset:(size_t)param_off[P_KEY_EMB]*4 atIndex:8];
                            [enc setBuffer:b_param offset:(size_t)param_off[P_SHOP_OFFER_W]*4 atIndex:9];
                            [enc setBuffer:b_param offset:(size_t)param_off[P_SHOP_OFFER_B]*4 atIndex:10];
                            [enc setBuffer:b_sh_e_it offset:0 atIndex:11];
                            [enc setBuffer:b_sh_off_top offset:0 atIndex:12];
                            [enc setBuffer:(use_na ? b_na_sh_ctx_in : b_sh_ctx_in) offset:0 atIndex:13];
                            [enc setBytes:&d_vf_flat length:4 atIndex:14];
                            [enc setBuffer:b_sh_x_it offset:0 atIndex:15];
                            [enc dispatchThreadgroups:MTLSizeMake(n_sh_dec, 1, 1) threadsPerThreadgroup:MTLSizeMake(trunk_w, 1, 1)];

                            [enc setComputePipelineState:(use_na ? (na_fwd_f16 ? p_na_sh_gather_f16 : p_na_sh_gather_b16) : p_sh_gather)];
                            [enc setBuffer:b_sh_rows_nokey offset:0 atIndex:0];
                            [enc setBuffer:b_sh_key_all offset:0 atIndex:1];
                            [enc setBuffer:mp.sh_row_src offset:0 atIndex:2];
                            [enc setBuffer:b_param offset:(size_t)param_off[P_KEY_EMB]*4 atIndex:3];
                            [enc setBuffer:b_sh_x offset:0 atIndex:4];
                            [enc setBytes:&n_s length:4 atIndex:5];
                            if (use_na) [enc setBuffer:b_na_sh_x offset:0 atIndex:6];
                            [enc dispatchThreads:MTLSizeMake(115, n_s, 1) threadsPerThreadgroup:MTLSizeMake(115, 1, 1)];
                            [enc endEncoding];
                        }
                        if (use_na) {
                            encode_na_gemm(cb, na_fwd_kind, false, true, n_sh_dec, head_w, shop_ctx_in, b_na_sh_ctx_in, b_na_sh_ctx_w, b_sh_ctx_out, 0);
                            encode_na_gemm(cb, na_fwd_kind, false, true, n_s, head_w, 115, b_na_sh_x, b_na_sh_row_w, b_sh_a1, 0);
                        } else {
                            encode_gemm(cb, false, true, n_sh_dec, head_w, shop_ctx_in, b_sh_ctx_in, 0, b_param, (size_t)param_off[P_SHOP_CTX_W]*4, b_sh_ctx_out, 0);
                            encode_gemm(cb, false, true, n_s, head_w, 115, b_sh_x, 0, b_param, (size_t)param_off[P_SHOP_ROW_W]*4, b_sh_a1, 0);
                        }
                        if (copier_on()) {
                            encode_copier_gather(cb, b_cp_sh_feat, b_cp_sh_keys, mp.sh_row_src, P_KEY_EMB, b_cp_sh_x, n_s);
                            encode_gemm(cb, false, true, n_s, head_w, copier::IN, b_cp_sh_x, 0, b_param, (size_t)param_off[P_COPY_SHOP_W]*4, b_sh_a1, 0, true);
                        }
                        {
                            id<MTLComputeCommandEncoder> enc = [cb computeCommandEncoder];
                            [enc setComputePipelineState:(use_na ? (na_fwd_f16 ? p_na_sh_row_tanh_f16 : p_na_sh_row_tanh_b16) : p_sh_row_tanh)];
                            [enc setBuffer:b_sh_a1 offset:0 atIndex:0];
                            [enc setBuffer:b_param offset:(size_t)param_off[P_SHOP_ROW_B]*4 atIndex:1];
                            [enc setBuffer:b_sh_ctx_out offset:0 atIndex:2];
                            [enc setBuffer:mp.sh_b_loc offset:0 atIndex:3];
                            [enc setBytes:&n_s length:4 atIndex:4];
                            if (use_na) [enc setBuffer:b_na_sh_a1 offset:0 atIndex:5];
                            [enc dispatchThreads:MTLSizeMake(head_w, n_s, 1) threadsPerThreadgroup:MTLSizeMake(head_w, 1, 1)];
                            [enc endEncoding];
                        }
                        if (use_na) {
                            encode_na_gemm(cb, na_fwd_kind, false, true, n_s, head_w, head_w, b_na_sh_a1, b_na_sh_mid_w, b_sh_a2, 0);
                        } else {
                            encode_gemm(cb, false, true, n_s, head_w, head_w, b_sh_a1, 0, b_param, (size_t)param_off[P_SHOP_MID_W]*4, b_sh_a2, 0);
                        }
                        {
                            id<MTLComputeCommandEncoder> enc = [cb computeCommandEncoder];
                            [enc setComputePipelineState:p_sh_mid_out];
                            [enc setBuffer:b_sh_a2 offset:0 atIndex:0];
                            [enc setBuffer:b_param offset:(size_t)param_off[P_SHOP_MID_B]*4 atIndex:1];
                            [enc setBuffer:b_param offset:(size_t)param_off[P_SHOP_OUT_W]*4 atIndex:2];
                            [enc setBuffer:b_param offset:(size_t)param_off[P_SHOP_OUT_B]*4 atIndex:3];
                            [enc setBuffer:b_z_shop offset:0 atIndex:4];
                            [enc dispatchThreadgroups:MTLSizeMake(n_s, 1, 1) threadsPerThreadgroup:MTLSizeMake(32, 1, 1)];
                            [enc endEncoding];
                        }
                    }

                    // 4b. Move Head forward (ONLY when has_move_rows!)
                    if (has_move_rows) {
                        {
                            id<MTLComputeCommandEncoder> enc = [cb computeCommandEncoder];
                            [enc setComputePipelineState:p_mv_gather];
                            [enc setBuffer:b_mv_feat_all offset:0 atIndex:0];
                            [enc setBuffer:b_mv_fk_all offset:0 atIndex:1];
                            [enc setBuffer:b_mv_tk_all offset:0 atIndex:2];
                            [enc setBuffer:mp.mv_row_src offset:0 atIndex:3];
                            [enc setBuffer:b_param offset:(size_t)param_off[P_KEY_EMB]*4 atIndex:4];
                            [enc setBuffer:b_mv_x offset:0 atIndex:5];
                            [enc setBytes:&n_m length:4 atIndex:6];
                            [enc dispatchThreads:MTLSizeMake(MOVE_IN_W, n_m, 1) threadsPerThreadgroup:MTLSizeMake(MOVE_IN_W, 1, 1)];
                            [enc endEncoding];
                        }
                        encode_gemm(cb, false, true, B, head_w, trunk_w, b_latent_pi, 0, b_param, (size_t)param_off[P_MOVE_CTX_W]*4, b_mv_ctx_out, 0);
                        encode_gemm(cb, false, true, n_m, head_w, MOVE_IN_W, b_mv_x, 0, b_param, (size_t)param_off[P_MOVE_ROW_W]*4, b_mv_a1, 0);
                        if (copier_on()) {
                            encode_copier_gather(cb, b_cp_mv_feat, b_cp_mv_keys, mp.mv_row_src, P_KEY_EMB, b_cp_mv_x, n_m);
                            encode_gemm(cb, false, true, n_m, head_w, copier::IN, b_cp_mv_x, 0, b_param, (size_t)param_off[P_COPY_MOVE_W]*4, b_mv_a1, 0, true);
                        }
                        {
                            id<MTLComputeCommandEncoder> enc = [cb computeCommandEncoder];
                            [enc setComputePipelineState:p_sh_row_tanh];
                            [enc setBuffer:b_mv_a1 offset:0 atIndex:0];
                            [enc setBuffer:b_param offset:(size_t)param_off[P_MOVE_ROW_B]*4 atIndex:1];
                            [enc setBuffer:b_mv_ctx_out offset:0 atIndex:2];
                            [enc setBuffer:mp.mv_b offset:0 atIndex:3];
                            [enc setBytes:&n_m length:4 atIndex:4];
                            [enc dispatchThreads:MTLSizeMake(head_w, n_m, 1) threadsPerThreadgroup:MTLSizeMake(head_w, 1, 1)];
                            [enc endEncoding];
                        }
                        encode_gemm(cb, false, true, n_m, head_w, head_w, b_mv_a1, 0, b_param, (size_t)param_off[P_MOVE_MID_W]*4, b_mv_a2, 0);
                        {
                            id<MTLComputeCommandEncoder> enc = [cb computeCommandEncoder];
                            [enc setComputePipelineState:p_sh_mid_out];
                            [enc setBuffer:b_mv_a2 offset:0 atIndex:0];
                            [enc setBuffer:b_param offset:(size_t)param_off[P_MOVE_MID_B]*4 atIndex:1];
                            [enc setBuffer:b_param offset:(size_t)param_off[P_MOVE_OUT_W]*4 atIndex:2];
                            [enc setBuffer:b_param offset:(size_t)param_off[P_MOVE_OUT_B]*4 atIndex:3];
                            [enc setBuffer:b_z_move offset:0 atIndex:4];
                            [enc dispatchThreadgroups:MTLSizeMake(n_m, 1, 1) threadsPerThreadgroup:MTLSizeMake(32, 1, 1)];
                            if (has_move_phase_bias && mp.n_jm_ent > 0) {
                                [enc setComputePipelineState:p_add_phase_bias];
                                [enc setBuffer:b_z_move offset:0 atIndex:0];
                                [enc setBuffer:b_param offset:(size_t)param_off[P_MOVE_PHASE_B]*4 atIndex:1];
                                [enc setBuffer:mp.mv_row_phase offset:0 atIndex:2];
                                [enc setBytes:&n_m length:4 atIndex:3];
                                [enc dispatchThreads:MTLSizeMake(n_m, 1, 1) threadsPerThreadgroup:MTLSizeMake(std::min(n_m, 256), 1, 1)];
                            }
                            [enc endEncoding];
                        }
                    }

                    // 4c. Hand Move Head forward (ONLY when has_hmove_rows!)
                    if (has_hmove_rows) {
                        {
                            id<MTLComputeCommandEncoder> enc = [cb computeCommandEncoder];
                            [enc setComputePipelineState:p_hmv_gather];
                            [enc setBuffer:b_hmv_feat_all offset:0 atIndex:0];
                            [enc setBuffer:mp.hmv_row_src offset:0 atIndex:1];
                            [enc setBuffer:b_hmv_x offset:0 atIndex:2];
                            [enc setBytes:&n_hm length:4 atIndex:3];
                            [enc dispatchThreads:MTLSizeMake(HMOVE_IN_W, n_hm, 1) threadsPerThreadgroup:MTLSizeMake(HMOVE_IN_W, 1, 1)];
                            [enc endEncoding];
                        }
                        encode_gemm(cb, false, true, B, head_w, trunk_w, b_latent_pi, 0, b_param, (size_t)param_off[P_HMOVE_CTX_W]*4, b_hmv_ctx_out, 0);
                        encode_gemm(cb, false, true, n_hm, head_w, HMOVE_IN_W, b_hmv_x, 0, b_param, (size_t)param_off[P_HMOVE_ROW_W]*4, b_hmv_a1, 0);
                        {
                            id<MTLComputeCommandEncoder> enc = [cb computeCommandEncoder];
                            [enc setComputePipelineState:p_sh_row_tanh];
                            [enc setBuffer:b_hmv_a1 offset:0 atIndex:0];
                            [enc setBuffer:b_param offset:(size_t)param_off[P_HMOVE_ROW_B]*4 atIndex:1];
                            [enc setBuffer:b_hmv_ctx_out offset:0 atIndex:2];
                            [enc setBuffer:mp.hmv_b offset:0 atIndex:3];
                            [enc setBytes:&n_hm length:4 atIndex:4];
                            [enc dispatchThreads:MTLSizeMake(head_w, n_hm, 1) threadsPerThreadgroup:MTLSizeMake(head_w, 1, 1)];
                            [enc endEncoding];
                        }
                        encode_gemm(cb, false, true, n_hm, head_w, head_w, b_hmv_a1, 0, b_param, (size_t)param_off[P_HMOVE_MID_W]*4, b_hmv_a2, 0);
                        {
                            id<MTLComputeCommandEncoder> enc = [cb computeCommandEncoder];
                            [enc setComputePipelineState:p_sh_mid_out];
                            [enc setBuffer:b_hmv_a2 offset:0 atIndex:0];
                            [enc setBuffer:b_param offset:(size_t)param_off[P_HMOVE_MID_B]*4 atIndex:1];
                            [enc setBuffer:b_param offset:(size_t)param_off[P_HMOVE_OUT_W]*4 atIndex:2];
                            [enc setBuffer:b_param offset:(size_t)param_off[P_HMOVE_OUT_B]*4 atIndex:3];
                            [enc setBuffer:b_z_hmove offset:0 atIndex:4];
                            [enc dispatchThreadgroups:MTLSizeMake(n_hm, 1, 1) threadsPerThreadgroup:MTLSizeMake(32, 1, 1)];
                            if (has_move_phase_bias && mp.n_hm_ent > 0) {
                                [enc setComputePipelineState:p_add_phase_bias];
                                [enc setBuffer:b_z_hmove offset:0 atIndex:0];
                                [enc setBuffer:b_param offset:(size_t)param_off[P_HMOVE_PHASE_B]*4 atIndex:1];
                                [enc setBuffer:mp.hmv_row_phase offset:0 atIndex:2];
                                [enc setBytes:&n_hm length:4 atIndex:3];
                                [enc dispatchThreads:MTLSizeMake(n_hm, 1, 1) threadsPerThreadgroup:MTLSizeMake(std::min(n_hm, 256), 1, 1)];
                            }
                            [enc endEncoding];
                        }
                    }

                    // 4d. Merge move_head + hand_move_head logits into unified stream when has_hmove_head
                    if (has_hmove_head && has_any_move_rows) {
                        id<MTLComputeCommandEncoder> enc = [cb computeCommandEncoder];
                        [enc setComputePipelineState:p_scatter_f32];
                        if (has_move_rows) {
                            [enc setBuffer:b_z_move offset:0 atIndex:0];
                            [enc setBuffer:mp.mv_to_comb offset:0 atIndex:1];
                            [enc setBuffer:b_z_move_comb offset:0 atIndex:2];
                            [enc setBytes:&n_m length:4 atIndex:3];
                            [enc dispatchThreads:MTLSizeMake(n_m, 1, 1) threadsPerThreadgroup:MTLSizeMake(std::min(n_m, 256), 1, 1)];
                        }
                        if (has_hmove_rows) {
                            [enc setBuffer:b_z_hmove offset:0 atIndex:0];
                            [enc setBuffer:mp.hmv_to_comb offset:0 atIndex:1];
                            [enc setBuffer:b_z_move_comb offset:0 atIndex:2];
                            [enc setBytes:&n_hm length:4 atIndex:3];
                            [enc dispatchThreads:MTLSizeMake(n_hm, 1, 1) threadsPerThreadgroup:MTLSizeMake(std::min(n_hm, 256), 1, 1)];
                        }
                        [enc endEncoding];
                    }

                    // 5. Critic forward (shop row encode -> fused pool+LN -> Lin1 -> SiLU -> Lin2 -> fused SiLU+val+loss+bwd!)
                    if (has_shop_rows) {
                        {
                            id<MTLComputeCommandEncoder> enc = [cb computeCommandEncoder];
                            [enc setComputePipelineState:(use_na ? (na_fwd_f16 ? p_na_sh_gather_f16 : p_na_sh_gather_b16) : p_sh_gather)];
                            [enc setBuffer:b_sh_rows_nokey offset:0 atIndex:0];
                            [enc setBuffer:b_sh_key_all offset:0 atIndex:1];
                            [enc setBuffer:mp.sh_row_src offset:0 atIndex:2];
                            [enc setBuffer:b_param offset:(size_t)param_off[P_VF_KEY_EMB]*4 atIndex:3];
                            [enc setBuffer:b_vf_sh_x offset:0 atIndex:4];
                            [enc setBytes:&n_s length:4 atIndex:5];
                            if (use_na) [enc setBuffer:b_na_vf_sh_x offset:0 atIndex:6];
                            [enc dispatchThreads:MTLSizeMake(115, n_s, 1) threadsPerThreadgroup:MTLSizeMake(115, 1, 1)];
                            [enc endEncoding];
                        }
                        if (use_na) {
                            encode_na_gemm(cb, na_fwd_kind, false, true, n_s, head_w, 115, b_na_vf_sh_x, b_na_vf_sh_row_w, b_vf_sh_z, 0);
                        } else {
                            encode_gemm(cb, false, true, n_s, head_w, 115, b_vf_sh_x, 0, b_param, (size_t)param_off[P_VF_SHOP_ROW_W]*4, b_vf_sh_z, 0);
                        }
                        if (copier_on()) {
                            encode_copier_gather(cb, b_cp_sh_feat, b_cp_sh_keys, mp.sh_row_src, P_VF_KEY_EMB, b_cp_vf_x, n_s);
                            encode_gemm(cb, false, true, n_s, head_w, copier::IN, b_cp_vf_x, 0, b_param, (size_t)param_off[P_VF_COPY_W]*4, b_vf_sh_z, 0, true);
                        }
                        {
                            id<MTLComputeCommandEncoder> enc = [cb computeCommandEncoder];
                            [enc setComputePipelineState:p_bias_wz_silu];
                            [enc setBuffer:b_vf_sh_z offset:0 atIndex:0];
                            [enc setBuffer:b_vf_sh_h offset:0 atIndex:1];
                            [enc setBuffer:b_param offset:(size_t)param_off[P_VF_SHOP_ROW_B]*4 atIndex:2];
                            [enc setBuffer:b_dummy offset:0 atIndex:3];
                            [enc setBuffer:b_dummy offset:0 atIndex:4];
                            int H_hw = head_w, use_wz = 0;
                            [enc setBytes:&n_s length:4 atIndex:5];
                            [enc setBytes:&H_hw length:4 atIndex:6];
                            [enc setBytes:&use_wz length:4 atIndex:7];
                            [enc dispatchThreads:MTLSizeMake(head_w, n_s, 1) threadsPerThreadgroup:MTLSizeMake(head_w, 1, 1)];
                            [enc endEncoding];
                        }
                    }
                    {
                        id<MTLComputeCommandEncoder> enc = [cb computeCommandEncoder];
                        if (use_na) {
                            [enc setComputePipelineState:(na_fwd_f16 ? p_na_critic_pre_f16 : p_na_critic_pre_b16)];
                            [enc setBuffer:b_param offset:(size_t)param_off[P_VF_LIN1_W]*4 atIndex:0];
                            [enc setBuffer:b_param offset:(size_t)param_off[P_VF_LN0_W]*4 atIndex:1];
                            [enc setBuffer:b_param offset:(size_t)param_off[P_VF_LN0_B]*4 atIndex:2];
                            [enc setBuffer:b_param offset:(size_t)param_off[P_VF_LIN1_B]*4 atIndex:3];
                            [enc setBuffer:b_na_vf_w_eff offset:0 atIndex:4];
                            [enc setBuffer:b_vf_b_eff offset:0 atIndex:5];
                            [enc setBytes:&d_vf length:4 atIndex:6];
                            [enc dispatchThreadgroups:MTLSizeMake(trunk_w, 1, 1) threadsPerThreadgroup:MTLSizeMake(256, 1, 1)];
                        } else {
                            [enc setComputePipelineState:p_critic_pre];
                            [enc setBuffer:b_param offset:(size_t)param_off[P_VF_LIN1_W]*4 atIndex:0];
                            [enc setBuffer:b_param offset:(size_t)param_off[P_VF_LN0_W]*4 atIndex:1];
                            [enc setBuffer:b_param offset:(size_t)param_off[P_VF_LN0_B]*4 atIndex:2];
                            [enc setBuffer:b_param offset:(size_t)param_off[P_VF_LIN1_B]*4 atIndex:3];
                            [enc setBuffer:b_vf_w_eff offset:0 atIndex:4];
                            [enc setBuffer:b_vf_b_eff offset:0 atIndex:5];
                            [enc setBytes:&d_vf length:4 atIndex:6];
                            [enc dispatchThreadgroups:MTLSizeMake(trunk_w, 1, 1) threadsPerThreadgroup:MTLSizeMake(256, 1, 1)];
                        }

                        [enc setComputePipelineState:(use_na ? (na_fwd_f16 ? p_na_vf_pool_ln_f16 : p_na_vf_pool_ln_b16) : p_vf_pool_ln)];
                        [enc setBuffer:b_vf_flat_all offset:0 atIndex:0];
                        [enc setBuffer:(has_shop_rows ? b_vf_sh_h : b_dummy) offset:0 atIndex:1];
                        [enc setBuffer:mp.sh_offs offset:0 atIndex:2];
                        [enc setBuffer:b_jk_all offset:0 atIndex:3];
                        [enc setBuffer:b_held_j_all offset:0 atIndex:4];
                        [enc setBuffer:b_param offset:(size_t)param_off[P_VF_KEY_EMB]*4 atIndex:5];
                        [enc setBuffer:mp.bi offset:0 atIndex:6];
                        [enc setBuffer:b_vf_xhat offset:0 atIndex:7];
                        [enc setBuffer:b_vf_rstd offset:0 atIndex:8];
                        [enc setBuffer:b_sh_top offset:0 atIndex:9];
                        [enc setBytes:&d_vf_flat length:4 atIndex:10];
                        [enc setBytes:&d_vf length:4 atIndex:11];
                        [enc setBytes:&vf_ln_eps length:4 atIndex:12];
                        if (use_na) [enc setBuffer:b_na_vf_xhat offset:0 atIndex:13];
                        [enc dispatchThreadgroups:MTLSizeMake(B, 1, 1) threadsPerThreadgroup:MTLSizeMake(256, 1, 1)];
                        [enc endEncoding];
                    }
                    if (use_na) {
                        encode_na_gemm(cb, na_fwd_kind, false, true, B, trunk_w, d_vf, b_na_vf_xhat, b_na_vf_w_eff, b_vf_z1, 0);
                        {
                            id<MTLComputeCommandEncoder> enc = [cb computeCommandEncoder];
                            [enc setComputePipelineState:(na_fwd_f16 ? p_na_bias_silu_f16 : p_na_bias_silu_b16)];
                            [enc setBuffer:b_vf_z1 offset:0 atIndex:0];
                            [enc setBuffer:b_vf_a1 offset:0 atIndex:1];
                            [enc setBuffer:b_na_vf_a1 offset:0 atIndex:2];
                            [enc setBuffer:b_vf_b_eff offset:0 atIndex:3];
                            [enc setBuffer:b_dummy offset:0 atIndex:4];
                            [enc setBuffer:b_dummy offset:0 atIndex:5];
                            int H_tw = trunk_w, use_wz = 0;
                            [enc setBytes:&B length:4 atIndex:6];
                            [enc setBytes:&H_tw length:4 atIndex:7];
                            [enc setBytes:&use_wz length:4 atIndex:8];
                            [enc dispatchThreads:MTLSizeMake(trunk_w, B, 1) threadsPerThreadgroup:MTLSizeMake(trunk_w, 1, 1)];
                            [enc endEncoding];
                        }
                        encode_na_gemm(cb, na_fwd_kind, false, true, B, trunk_w, trunk_w, b_na_vf_a1, b_na_vf_lin2_w, b_vf_z2, 0);
                    } else {
                        encode_gemm(cb, false, true, B, trunk_w, d_vf, b_vf_xhat, 0, b_vf_w_eff, 0, b_vf_z1, 0);
                        {
                            id<MTLComputeCommandEncoder> enc = [cb computeCommandEncoder];
                            [enc setComputePipelineState:p_bias_wz_silu];
                            [enc setBuffer:b_vf_z1 offset:0 atIndex:0];
                            [enc setBuffer:b_vf_a1 offset:0 atIndex:1];
                            [enc setBuffer:b_vf_b_eff offset:0 atIndex:2];
                            [enc setBuffer:b_dummy offset:0 atIndex:3];
                            [enc setBuffer:b_dummy offset:0 atIndex:4];
                            int H_tw = trunk_w, use_wz = 0;
                            [enc setBytes:&B length:4 atIndex:5];
                            [enc setBytes:&H_tw length:4 atIndex:6];
                            [enc setBytes:&use_wz length:4 atIndex:7];
                            [enc dispatchThreads:MTLSizeMake(trunk_w, B, 1) threadsPerThreadgroup:MTLSizeMake(trunk_w, 1, 1)];
                            [enc endEncoding];
                        }
                        encode_gemm(cb, false, true, B, trunk_w, trunk_w, b_vf_a1, 0, b_param, (size_t)param_off[P_VF_LIN2_W]*4, b_vf_z2, 0);
                    }

                    // 6. Critic value+loss + Adv norm + Fused Logits+MaskedCat+PPO loss
                    size_t st_off = (size_t)m * 10 * 4;
                    float eff_prior_coef = unified_lg ? move_prior_coef : 0.0f;
                    float eff_sell_prior_coef = unified_lg ? sell_prior_coef : 0.0f;
                    {
                        id<MTLComputeCommandEncoder> enc = [cb computeCommandEncoder];
                        [enc setComputePipelineState:(use_na ? p_na_vf_val_loss_b16 : p_vf_val_loss)];
                        [enc setBuffer:b_vf_z2 offset:0 atIndex:0];
                        [enc setBuffer:b_vf_a2 offset:0 atIndex:1];
                        [enc setBuffer:b_param offset:(size_t)param_off[P_VF_LIN2_B]*4 atIndex:2];
                        [enc setBuffer:b_param offset:(size_t)param_off[P_VAL_W]*4 atIndex:3];
                        [enc setBuffer:b_param offset:(size_t)param_off[P_VAL_B]*4 atIndex:4];
                        [enc setBuffer:b_ret_all offset:0 atIndex:5];
                        [enc setBuffer:b_ov_all offset:0 atIndex:6];
                        [enc setBuffer:mp.bi offset:0 atIndex:7];
                        [enc setBuffer:b_g_vf_z2 offset:0 atIndex:8];
                        [enc setBuffer:b_g_val_b offset:0 atIndex:9];
                        [enc setBuffer:b_vf_sq offset:0 atIndex:10];
                        [enc setBytes:&B length:4 atIndex:11];
                        [enc setBytes:&vf_coef length:4 atIndex:12];
                        [enc setBytes:&eff_clip_vf length:4 atIndex:13];
                        if (use_na) [enc setBuffer:b_na_g_vf_z2 offset:0 atIndex:14];
                        [enc dispatchThreadgroups:MTLSizeMake(B, 1, 1) threadsPerThreadgroup:MTLSizeMake(trunk_w, 1, 1)];

                        [enc setComputePipelineState:p_vf_val_red_p1];
                        [enc setBuffer:b_vf_a2 offset:0 atIndex:0];
                        [enc setBuffer:b_g_val_b offset:0 atIndex:1];
                        [enc setBuffer:b_g_vf_z2 offset:0 atIndex:2];
                        [enc setBuffer:b_vf_sq offset:0 atIndex:3];
                        [enc setBuffer:b_col_part_b offset:0 atIndex:4];
                        [enc setBytes:&B length:4 atIndex:5];
                        [enc dispatchThreadgroups:MTLSizeMake(trunk_w / 32, 16, 1) threadsPerThreadgroup:MTLSizeMake(32, 1, 1)];

                        [enc setComputePipelineState:p_vf_val_red_p2];
                        [enc setBuffer:b_col_part_b offset:0 atIndex:0];
                        [enc setBuffer:b_grad offset:(size_t)param_off[P_VAL_W]*4 atIndex:1];
                        [enc setBuffer:b_grad offset:(size_t)param_off[P_VAL_B]*4 atIndex:2];
                        [enc setBuffer:b_grad offset:(size_t)param_off[P_VF_LIN2_B]*4 atIndex:3];
                        [enc setBuffer:b_mb_stats offset:st_off atIndex:4];
                        [enc setBytes:&B length:4 atIndex:5];
                        [enc dispatchThreads:MTLSizeMake(trunk_w, 1, 1) threadsPerThreadgroup:MTLSizeMake(trunk_w, 1, 1)];

                        [enc setComputePipelineState:p_adv_stats];
                        [enc setBuffer:b_adv_all offset:0 atIndex:0];
                        [enc setBuffer:mp.bi offset:0 atIndex:1];
                        [enc setBuffer:b_adv_stat offset:0 atIndex:2];
                        [enc setBytes:&B length:4 atIndex:3];
                        [enc setBytes:&normalize_advantage length:4 atIndex:4];
                        [enc dispatchThreadgroups:MTLSizeMake(1, 1, 1) threadsPerThreadgroup:MTLSizeMake(256, 1, 1)];

                        id<MTLComputePipelineState> p_lg = unified_lg
                            ? (check_kl ? p_logits_fwd_mv : p_logits_fused_mv)
                            : (check_kl ? p_logits_fwd : (use_na ? p_na_logits_fused : p_logits_fused));
                        [enc setComputePipelineState:p_lg];
                        [enc setBuffer:b_base_lg offset:0 atIndex:0];
                        [enc setBuffer:b_param offset:(size_t)param_off[P_ACT_B]*4 atIndex:1];
                        [enc setBuffer:b_menu_all offset:0 atIndex:2];
                        [enc setBuffer:b_param offset:(size_t)param_off[P_MENU_W]*4 atIndex:3];
                        [enc setBuffer:(has_hand ? b_slot_out : b_dummy) offset:0 atIndex:4];
                        [enc setBuffer:mp.hand_row offset:0 atIndex:5];
                        [enc setBuffer:b_shop_all offset:0 atIndex:6];
                        [enc setBuffer:mp.sh_offs offset:0 atIndex:7];
                        [enc setBuffer:(has_shop_rows ? mp.sh_a : b_dummy) offset:0 atIndex:8];
                        [enc setBuffer:(has_shop_rows ? b_z_shop : b_dummy) offset:0 atIndex:9];
                        [enc setBuffer:b_masks_all offset:0 atIndex:10];
                        [enc setBuffer:mp.bi offset:0 atIndex:11];
                        [enc setBuffer:b_act_all offset:0 atIndex:12];
                        [enc setBuffer:b_olp_all offset:0 atIndex:13];
                        [enc setBuffer:b_adv_all offset:0 atIndex:14];
                        [enc setBuffer:b_adv_stat offset:0 atIndex:15];
                        [enc setBuffer:b_eff_lg offset:0 atIndex:16];
                        if (check_kl) {
                            [enc setBuffer:b_lse offset:0 atIndex:17];
                            [enc setBuffer:b_ent offset:0 atIndex:18];
                            [enc setBuffer:b_glp offset:0 atIndex:19];
                            [enc setBuffer:b_mb_rows offset:0 atIndex:20];
                            if (unified_lg) {
                                struct HostLogitsPpoParams { int B; float clip_rng; float g_ent_val; float jm_move_scale; int has_hmove_anchor; int has_jmove_anchor; float move_prior_coef; float jm_prior; float hm_prior; int move_prior_mode; float sell_prior_coef; float sell_prior; };
                                HostLogitsPpoParams lprm = {B, clip_range, 0.0f, jm_move_scale, has_hmove_anchor, has_jmove_anchor, move_prior_coef, jm_prior, hm_prior, move_prior_mode, sell_prior_coef, sell_prior};
                                id<MTLBuffer> mv_offs_b = has_hmove_head ? mp.comb_mv_offs : mp.mv_offs;
                                id<MTLBuffer> mv_a_b    = has_any_move_rows ? (has_hmove_head ? mp.comb_mv_a : mp.mv_a) : b_dummy;
                                id<MTLBuffer> z_mv_b    = has_any_move_rows ? (has_hmove_head ? b_z_move_comb : b_z_move) : b_dummy;
                                [enc setBytes:&lprm length:sizeof(lprm) atIndex:21];
                                [enc setBuffer:b_sub_all offset:0 atIndex:22];
                                [enc setBuffer:mv_offs_b offset:0 atIndex:23];
                                [enc setBuffer:mv_a_b offset:0 atIndex:24];
                                [enc setBuffer:z_mv_b offset:0 atIndex:25];
                                [enc setBuffer:b_mv_meta_all offset:0 atIndex:26];
                                [enc setBuffer:b_prior_kl_rows offset:0 atIndex:27];
                                [enc setBuffer:(has_shop_rows ? mp.sh_sell : b_dummy) offset:0 atIndex:28];
                            } else {
                                [enc setBytes:&B length:4 atIndex:21];
                                [enc setBytes:&clip_range length:4 atIndex:22];
                                [enc setBuffer:mp.nonshop_row offset:0 atIndex:23];
                            }
                        } else {
                            float g_ent_val = -ent_coef / (float)B;
                            [enc setBuffer:b_mb_rows offset:0 atIndex:17];
                            [enc setBuffer:b_g_base_lg offset:0 atIndex:18];
                            [enc setBuffer:(has_hand ? b_g_slot_out : b_dummy) offset:0 atIndex:19];
                            [enc setBuffer:(has_shop_rows ? b_g_z_shop : b_dummy) offset:0 atIndex:20];
                            [enc setBuffer:b_part_gmw offset:0 atIndex:21];
                            if (unified_lg) {
                                struct HostLogitsPpoParams { int B; float clip_rng; float g_ent_val; float jm_move_scale; int has_hmove_anchor; int has_jmove_anchor; float move_prior_coef; float jm_prior; float hm_prior; int move_prior_mode; float sell_prior_coef; float sell_prior; };
                                HostLogitsPpoParams lprm = {B, clip_range, g_ent_val, jm_move_scale, has_hmove_anchor, has_jmove_anchor, move_prior_coef, jm_prior, hm_prior, move_prior_mode, sell_prior_coef, sell_prior};
                                id<MTLBuffer> mv_offs_b = has_hmove_head ? mp.comb_mv_offs : mp.mv_offs;
                                id<MTLBuffer> mv_a_b    = has_any_move_rows ? (has_hmove_head ? mp.comb_mv_a : mp.mv_a) : b_dummy;
                                id<MTLBuffer> z_mv_b    = has_any_move_rows ? (has_hmove_head ? b_z_move_comb : b_z_move) : b_dummy;
                                id<MTLBuffer> gz_mv_b   = has_any_move_rows ? (has_hmove_head ? b_g_z_move_comb : b_g_z_move) : b_dummy;
                                [enc setBytes:&lprm length:sizeof(lprm) atIndex:22];
                                [enc setBuffer:b_sub_all offset:0 atIndex:23];
                                [enc setBuffer:mv_offs_b offset:0 atIndex:24];
                                [enc setBuffer:mv_a_b offset:0 atIndex:25];
                                [enc setBuffer:z_mv_b offset:0 atIndex:26];
                                [enc setBuffer:gz_mv_b offset:0 atIndex:27];
                                [enc setBuffer:b_mv_meta_all offset:0 atIndex:28];
                                [enc setBuffer:b_prior_kl_rows offset:0 atIndex:29];
                                [enc setBuffer:(has_shop_rows ? mp.sh_sell : b_dummy) offset:0 atIndex:30];
                            } else {
                                [enc setBytes:&B length:4 atIndex:22];
                                [enc setBytes:&clip_range length:4 atIndex:23];
                                [enc setBytes:&g_ent_val length:4 atIndex:24];
                                [enc setBuffer:mp.nonshop_row offset:0 atIndex:25];
                                if (use_na) [enc setBuffer:b_na_g_base_lg offset:0 atIndex:26];
                            }
                        }
                        [enc dispatchThreadgroups:MTLSizeMake(B, 1, 1) threadsPerThreadgroup:MTLSizeMake(256, 1, 1)];

                        [enc setComputePipelineState:p_ppo_stats];
                        [enc setBuffer:b_mb_rows offset:0 atIndex:0];
                        [enc setBuffer:b_mb_stats offset:st_off atIndex:1];
                        [enc setBytes:&B length:4 atIndex:2];
                        [enc setBytes:&ent_coef length:4 atIndex:3];
                        [enc setBytes:&vf_coef length:4 atIndex:4];
                        [enc setBuffer:b_prior_kl_rows offset:0 atIndex:5];
                        [enc setBytes:&eff_prior_coef length:4 atIndex:6];
                        [enc setBytes:&eff_sell_prior_coef length:4 atIndex:7];
                        [enc dispatchThreadgroups:MTLSizeMake(1, 1, 1) threadsPerThreadgroup:MTLSizeMake(256, 1, 1)];
                        [enc endEncoding];
                    }
                };

                // Helper to encode backward + clip + Adam
                auto encode_backward_and_step = [&](id<MTLCommandBuffer> cb) {
                    // 7. Fused Logits + MaskedCat backward + compacted ActionNet backward (0.0 ULP identical for check_kl=0 & 1!)
                    const bool use_na = (na_mode == 1 && na_ready);
                    const bool na_fwd_f16 = (na_mode == 1);
                    const int na_bwd_kind = na_fwd_f16 ? 2 : 1; // 2=b16xf16, 1=b16xb16
                    if (check_kl) {
                        id<MTLComputeCommandEncoder> enc = [cb computeCommandEncoder];
                        float g_ent_val = -ent_coef / (float)B;
                        if (unified_lg) {
                            [enc setComputePipelineState:p_logits_bwd_mv];
                            [enc setBuffer:b_eff_lg offset:0 atIndex:0];
                            [enc setBuffer:b_menu_all offset:0 atIndex:1];
                            [enc setBuffer:mp.hand_row offset:0 atIndex:2];
                            [enc setBuffer:b_shop_all offset:0 atIndex:3];
                            [enc setBuffer:mp.sh_offs offset:0 atIndex:4];
                            [enc setBuffer:(has_shop_rows ? mp.sh_a : b_dummy) offset:0 atIndex:5];
                            [enc setBuffer:b_masks_all offset:0 atIndex:6];
                            [enc setBuffer:mp.bi offset:0 atIndex:7];
                            [enc setBuffer:b_act_all offset:0 atIndex:8];
                            [enc setBuffer:b_lse offset:0 atIndex:9];
                            [enc setBuffer:b_ent offset:0 atIndex:10];
                            [enc setBuffer:b_glp offset:0 atIndex:11];
                            [enc setBuffer:b_g_base_lg offset:0 atIndex:12];
                            [enc setBuffer:(has_hand ? b_g_slot_out : b_dummy) offset:0 atIndex:13];
                            [enc setBuffer:(has_shop_rows ? b_g_z_shop : b_dummy) offset:0 atIndex:14];
                            [enc setBuffer:b_part_gmw offset:0 atIndex:15];
                            struct HostLogitsPpoParams { int B; float clip_rng; float g_ent_val; float jm_move_scale; int has_hmove_anchor; int has_jmove_anchor; float move_prior_coef; float jm_prior; float hm_prior; int move_prior_mode; float sell_prior_coef; float sell_prior; };
                            HostLogitsPpoParams lprm = {B, clip_range, g_ent_val, jm_move_scale, has_hmove_anchor, has_jmove_anchor, move_prior_coef, jm_prior, hm_prior, move_prior_mode, sell_prior_coef, sell_prior};
                            [enc setBytes:&lprm length:sizeof(lprm) atIndex:16];
                            id<MTLBuffer> mv_offs_b = has_hmove_head ? mp.comb_mv_offs : mp.mv_offs;
                            id<MTLBuffer> mv_a_b    = has_any_move_rows ? (has_hmove_head ? mp.comb_mv_a : mp.mv_a) : b_dummy;
                            id<MTLBuffer> gz_mv_b   = has_any_move_rows ? (has_hmove_head ? b_g_z_move_comb : b_g_z_move) : b_dummy;
                            [enc setBuffer:b_sub_all offset:0 atIndex:17];
                            [enc setBuffer:mv_offs_b offset:0 atIndex:18];
                            [enc setBuffer:mv_a_b offset:0 atIndex:19];
                            [enc setBuffer:gz_mv_b offset:0 atIndex:20];
                            [enc setBuffer:b_mv_meta_all offset:0 atIndex:21];
                            [enc setBuffer:(has_shop_rows ? mp.sh_sell : b_dummy) offset:0 atIndex:22];
                        } else {
                            [enc setComputePipelineState:(use_na ? p_na_logits_bwd : p_logits_bwd)];
                            [enc setBuffer:b_eff_lg offset:0 atIndex:0];
                            [enc setBuffer:b_menu_all offset:0 atIndex:1];
                            [enc setBuffer:mp.hand_row offset:0 atIndex:2];
                            [enc setBuffer:b_shop_all offset:0 atIndex:3];
                            [enc setBuffer:mp.sh_offs offset:0 atIndex:4];
                            [enc setBuffer:(has_shop_rows ? mp.sh_a : b_dummy) offset:0 atIndex:5];
                            [enc setBuffer:b_masks_all offset:0 atIndex:6];
                            [enc setBuffer:mp.bi offset:0 atIndex:7];
                            [enc setBuffer:b_act_all offset:0 atIndex:8];
                            [enc setBuffer:b_lse offset:0 atIndex:9];
                            [enc setBuffer:b_ent offset:0 atIndex:10];
                            [enc setBuffer:b_glp offset:0 atIndex:11];
                            [enc setBuffer:b_g_base_lg offset:0 atIndex:12];
                            [enc setBuffer:(has_hand ? b_g_slot_out : b_dummy) offset:0 atIndex:13];
                            [enc setBuffer:(has_shop_rows ? b_g_z_shop : b_dummy) offset:0 atIndex:14];
                            [enc setBuffer:b_part_gmw offset:0 atIndex:15];
                            [enc setBytes:&g_ent_val length:4 atIndex:16];
                            [enc setBuffer:mp.nonshop_row offset:0 atIndex:17];
                            [enc setBuffer:(has_shop_rows ? b_z_shop : b_dummy) offset:0 atIndex:18];
                            if (use_na) [enc setBuffer:b_na_g_base_lg offset:0 atIndex:19];
                        }
                        [enc dispatchThreadgroups:MTLSizeMake(B, 1, 1) threadsPerThreadgroup:MTLSizeMake(256, 1, 1)];
                        [enc endEncoding];
                    }
                    if (n_nonshop > 0) {
                        {
                            id<MTLComputeCommandEncoder> enc = [cb computeCommandEncoder];
                            encode_col_sum(enc, b_part_gmw, n_nonshop, 5, P_MENU_W);
                            encode_col_sum(enc, b_g_base_lg, n_nonshop, A_DIM, P_ACT_B);
                            if (unified_lg && use_na) {
                                encode_cast16(enc, false, b_g_base_lg, 0, b_na_g_base_lg, (uint32_t)(n_nonshop * A_DIM));
                            }
                            [enc endEncoding];
                        }
                        if (n_nonshop < B) {
                            if (use_na) {
                                encode_na_gemm(cb, na_bwd_kind, false, false, n_nonshop, trunk_w, A_DIM, b_na_g_base_lg, b_na_act_w, b_g_lat_ns, 0);
                                encode_na_gemm(cb, na_bwd_kind, true, false, A_DIM, trunk_w, n_nonshop, b_na_g_base_lg, b_na_lat_ns, b_grad, (size_t)param_off[P_ACT_W]*4);
                            } else {
                                encode_gemm(cb, false, false, n_nonshop, trunk_w, A_DIM,
                                            b_g_base_lg, 0, b_param, (size_t)param_off[P_ACT_W]*4, b_g_lat_ns, 0);
                                encode_gemm(cb, true, false, A_DIM, trunk_w, n_nonshop,
                                            b_g_base_lg, 0, b_lat_ns, 0, b_grad, (size_t)param_off[P_ACT_W]*4);
                            }
                            id<MTLComputeCommandEncoder> enc = [cb computeCommandEncoder];
                            [enc setComputePipelineState:p_scatter_zero_128];
                            [enc setBuffer:b_g_lat_ns offset:0 atIndex:0];
                            [enc setBuffer:mp.nonshop_row offset:0 atIndex:1];
                            [enc setBuffer:b_g_latent_pi offset:0 atIndex:2];
                            [enc setBytes:&B length:4 atIndex:3];
                            [enc dispatchThreads:MTLSizeMake(trunk_w, B, 1) threadsPerThreadgroup:MTLSizeMake(trunk_w, 1, 1)];
                            [enc endEncoding];
                        } else {
                            if (use_na) {
                                encode_na_gemm(cb, na_bwd_kind, false, false, B, trunk_w, A_DIM, b_na_g_base_lg, b_na_act_w, b_g_latent_pi, 0);
                                encode_na_gemm(cb, na_bwd_kind, true, false, A_DIM, trunk_w, B, b_na_g_base_lg, b_na_latent_pi, b_grad, (size_t)param_off[P_ACT_W]*4);
                            } else {
                                encode_gemm(cb, false, false, B, trunk_w, A_DIM,
                                            b_g_base_lg, 0, b_param, (size_t)param_off[P_ACT_W]*4, b_g_latent_pi, 0);
                                encode_gemm(cb, true, false, A_DIM, trunk_w, B,
                                            b_g_base_lg, 0, b_latent_pi, 0, b_grad, (size_t)param_off[P_ACT_W]*4);
                            }
                        }
                    } else {
                        // All rows are shop rows: g_menu_w, g_act_b, g_act_w stay 0 (from step 0 fillBuffer);
                        // zero b_g_latent_pi so shop_ctx_bwd_prep += starts from 0!
                        id<MTLBlitCommandEncoder> blit = [cb blitCommandEncoder];
                        [blit fillBuffer:b_g_latent_pi range:NSMakeRange(0, (size_t)B * trunk_w * 4) value:0];
                        [blit endEncoding];
                    }

                    // 9. SlotHead backward (if n_h > 0)
                    if (has_hand) {
                        int n_buckets = n_h; // 1 TG per hand -> zero tail-wave imbalance!
                        {
                            id<MTLComputeCommandEncoder> enc = [cb computeCommandEncoder];
                            if (has_slot_center) {
                                [enc setComputePipelineState:p_slot_center];
                                [enc setBuffer:b_g_slot_out offset:0 atIndex:0];
                                [enc setBuffer:b_lay_all offset:0 atIndex:1];
                                [enc setBuffer:b_h_ncombos offset:0 atIndex:2];
                                [enc setBuffer:mp.hand_bi offset:0 atIndex:3];
                                [enc dispatchThreadgroups:MTLSizeMake(n_h, 1, 1) threadsPerThreadgroup:MTLSizeMake(256, 1, 1)];
                            }
                            [enc setComputePipelineState:(slot_act == 4 && fast_silu) ? p_slot_bwd_silu_fast
                                                                                       : p_slot_bwd_act[slot_act]];
                            [enc setBuffer:b_g_slot_out offset:0 atIndex:0];
                            [enc setBuffer:b_h_slot offset:0 atIndex:1];
                            [enc setBuffer:b_hc_h offset:0 atIndex:2];
                            [enc setBuffer:b_menu_all offset:0 atIndex:3];
                            [enc setBuffer:b_card_idx offset:0 atIndex:4];
                            [enc setBuffer:b_card_cnt offset:0 atIndex:5];
                            [enc setBuffer:b_lay_all offset:0 atIndex:6];
                            [enc setBuffer:b_h_ncombos offset:0 atIndex:7];
                            [enc setBuffer:mp.hand_bi offset:0 atIndex:8];
                            [enc setBuffer:b_param offset:(size_t)param_off[P_SLOT_W2]*4 atIndex:9];
                            [enc setBuffer:b_g_dec offset:0 atIndex:10];
                            [enc setBuffer:b_g_card offset:0 atIndex:11];
                            [enc setBuffer:b_part_gw offset:0 atIndex:12];
                            [enc setBuffer:b_part_gb2 offset:0 atIndex:13];
                            [enc setBytes:&n_h length:4 atIndex:14];
                            [enc setBytes:&n_buckets length:4 atIndex:15];
                            [enc dispatchThreadgroups:MTLSizeMake(n_buckets, 1, 1) threadsPerThreadgroup:MTLSizeMake(32, 1, 1)];
                            [enc endEncoding];
                        }
                        encode_gemm(cb, false, false, n_h, trunk_w, head_w, b_g_dec, 0, b_sw_lat, 0, b_g_lat_h, 0);
                        encode_gemm(cb, true, false, head_w, trunk_w, n_h, b_g_dec, 0, b_lat_h, 0, b_gw_lat, 0);
                        encode_gemm(cb, true, false, head_w, 15, n_h * 8, b_g_card, 0, b_hc_h, 0, b_gw_sum, 0);
                        encode_gemm(cb, true, false, head_w, 17, n_h * 8, b_g_card, 0, b_oh_h, 0, b_gw_sel, 0);
                        encode_gemm(cb, true, false, head_w, 17, n_h, b_g_dec, 0, b_oh_sum, 0, b_gw_kept_p, 0);
                        {
                            id<MTLComputeCommandEncoder> enc = [cb computeCommandEncoder];
                            [enc setComputePipelineState:p_slot_red_p1];
                            [enc setBuffer:b_part_gw offset:0 atIndex:0];
                            [enc setBuffer:b_col_part_b offset:0 atIndex:1];
                            [enc setBytes:&n_buckets length:4 atIndex:2];
                            [enc dispatchThreadgroups:MTLSizeMake(25, 8, 1) threadsPerThreadgroup:MTLSizeMake(head_w, 1, 1)];

                            [enc setComputePipelineState:p_slot_red];
                            [enc setBuffer:b_col_part_b offset:0 atIndex:0];
                            [enc setBuffer:b_part_gb2 offset:0 atIndex:1];
                            [enc setBuffer:b_gw_sum offset:0 atIndex:2];
                            [enc setBuffer:b_gw_sel offset:0 atIndex:3];
                            [enc setBuffer:b_gw_kept_p offset:0 atIndex:4];
                            [enc setBuffer:b_gw_lat offset:0 atIndex:5];
                            [enc setBuffer:b_grad offset:(size_t)param_off[P_SLOT_W1]*4 atIndex:6];
                            [enc setBuffer:b_grad offset:(size_t)param_off[P_SLOT_B1]*4 atIndex:7];
                            [enc setBuffer:b_grad offset:(size_t)param_off[P_SLOT_W2]*4 atIndex:8];
                            [enc setBuffer:b_grad offset:(size_t)param_off[P_SLOT_B2]*4 atIndex:9];
                            [enc setBytes:&n_buckets length:4 atIndex:10];
                            [enc dispatchThreadgroups:MTLSizeMake(26, 1, 1) threadsPerThreadgroup:MTLSizeMake(256, 1, 1)];

                            int D_tw = trunk_w;
                            [enc setComputePipelineState:p_scatter_add];
                            [enc setBuffer:b_g_lat_h offset:0 atIndex:0];
                            [enc setBuffer:mp.hand_b offset:0 atIndex:1];
                            [enc setBuffer:b_g_latent_pi offset:0 atIndex:2];
                            [enc setBytes:&n_h length:4 atIndex:3];
                            [enc setBytes:&D_tw length:4 atIndex:4];
                            [enc dispatchThreads:MTLSizeMake(trunk_w, n_h, 1) threadsPerThreadgroup:MTLSizeMake(trunk_w, 1, 1)];
                            [enc endEncoding];
                        }
                    }

                    // 10. ShopHead backward (if n_s > 0; if n_sh_dec > 0 && n_s == 0, grads stay 0 and Adam steps them!)
                    if (has_shop_rows) {
                        {
                            id<MTLComputeCommandEncoder> enc = [cb computeCommandEncoder];
                            [enc setComputePipelineState:(use_na ? p_na_sh_out_bwd_b16 : p_sh_out_bwd)];
                            [enc setBuffer:b_g_z_shop offset:0 atIndex:0];
                            [enc setBuffer:b_sh_a2 offset:0 atIndex:1];
                            [enc setBuffer:b_param offset:(size_t)param_off[P_SHOP_OUT_W]*4 atIndex:2];
                            [enc setBuffer:b_g_sh_h2 offset:0 atIndex:3];
                            [enc setBytes:&n_s length:4 atIndex:4];
                            if (use_na) [enc setBuffer:b_na_g_sh_h2 offset:0 atIndex:5];
                            [enc dispatchThreads:MTLSizeMake(head_w, n_s, 1) threadsPerThreadgroup:MTLSizeMake(head_w, 1, 1)];

                            [enc setComputePipelineState:p_sh_out_red_p1];
                            [enc setBuffer:b_g_z_shop offset:0 atIndex:0];
                            [enc setBuffer:b_sh_a2 offset:0 atIndex:1];
                            [enc setBuffer:b_g_sh_h2 offset:0 atIndex:2];
                            [enc setBuffer:b_col_part_b offset:0 atIndex:3];
                            [enc setBytes:&n_s length:4 atIndex:4];
                            [enc dispatchThreadgroups:MTLSizeMake(head_w / 32, 32, 1) threadsPerThreadgroup:MTLSizeMake(32, 1, 1)];

                            [enc setComputePipelineState:p_sh_out_red_p2];
                            [enc setBuffer:b_col_part_b offset:0 atIndex:0];
                            [enc setBuffer:b_grad offset:(size_t)param_off[P_SHOP_OUT_W]*4 atIndex:1];
                            [enc setBuffer:b_grad offset:(size_t)param_off[P_SHOP_OUT_B]*4 atIndex:2];
                            [enc setBuffer:b_grad offset:(size_t)param_off[P_SHOP_MID_B]*4 atIndex:3];
                            [enc dispatchThreads:MTLSizeMake(head_w, 1, 1) threadsPerThreadgroup:MTLSizeMake(head_w, 1, 1)];
                            [enc endEncoding];
                        }
                        if (use_na) {
                            encode_na_gemm(cb, na_bwd_kind, false, false, n_s, head_w, head_w, b_na_g_sh_h2, b_na_sh_mid_w, b_g_sh_a1, 0);
                        } else {
                            encode_gemm(cb, false, false, n_s, head_w, head_w, b_g_sh_h2, 0, b_param, (size_t)param_off[P_SHOP_MID_W]*4, b_g_sh_a1, 0);
                        }
                        // Keep skinny 10b_dw on MPS FP32 Split-K!
                        encode_gemm(cb, true, false, head_w, head_w, n_s, b_g_sh_h2, 0, b_sh_a1, 0, b_grad, (size_t)param_off[P_SHOP_MID_W]*4);
                        {
                            id<MTLComputeCommandEncoder> enc = [cb computeCommandEncoder];
                            int N_hw = n_s * head_w;
                            [enc setComputePipelineState:p_tanh_bwd];
                            [enc setBuffer:b_g_sh_a1 offset:0 atIndex:0];
                            [enc setBuffer:b_sh_a1 offset:0 atIndex:1];
                            [enc setBuffer:b_g_sh_h1 offset:0 atIndex:2];
                            [enc setBytes:&N_hw length:4 atIndex:3];
                            [enc dispatchThreads:MTLSizeMake(N_hw, 1, 1) threadsPerThreadgroup:MTLSizeMake(256, 1, 1)];

                            int H_hw = head_w;
                            encode_col_sum(enc, b_g_sh_h1, n_s, head_w, P_SHOP_ROW_B);

                            [enc setComputePipelineState:(use_na ? p_na_csr_sum_b16 : p_csr_sum)];
                            [enc setBuffer:b_g_sh_h1 offset:0 atIndex:0];
                            [enc setBuffer:mp.sh_dec_offs offset:0 atIndex:1];
                            [enc setBuffer:(use_na ? b_na_g_sh_ctx_out : b_g_sh_ctx_out) offset:0 atIndex:2];
                            [enc setBytes:&H_hw length:4 atIndex:3];
                            [enc dispatchThreads:MTLSizeMake(head_w, n_sh_dec, 1) threadsPerThreadgroup:MTLSizeMake(head_w, 1, 1)];

                            [enc setComputePipelineState:p_row_w_emb];
                            [enc setBuffer:b_g_sh_h1 offset:0 atIndex:0];
                            [enc setBuffer:b_param offset:(size_t)param_off[P_SHOP_ROW_W]*4 atIndex:1];
                            [enc setBuffer:b_g_sh_emb offset:0 atIndex:2];
                            [enc setBytes:&n_s length:4 atIndex:3];
                            [enc dispatchThreadgroups:MTLSizeMake((n_s + 31) / 32, 1, 1) threadsPerThreadgroup:MTLSizeMake(256, 1, 1)];
                            [enc endEncoding];
                        }
                        // Keep skinny 10d_dw on MPS FP32 Split-K!
                        encode_gemm(cb, true, false, head_w, 115, n_s, b_g_sh_h1, 0, b_sh_x, 0, b_grad, (size_t)param_off[P_SHOP_ROW_W]*4);
                        if (copier_on())
                            encode_gemm(cb, true, false, head_w, copier::IN, n_s, b_g_sh_h1, 0, b_cp_sh_x, 0, b_grad, (size_t)param_off[P_COPY_SHOP_W]*4);
                        if (use_na) {
                            encode_na_gemm(cb, na_bwd_kind, false, false, n_sh_dec, shop_ctx_in, head_w, b_na_g_sh_ctx_out, b_na_sh_ctx_w, b_g_sh_ctx_in, 0);
                            encode_na_gemm(cb, na_bwd_kind, true, false, head_w, shop_ctx_in, n_sh_dec, b_na_g_sh_ctx_out, b_na_sh_ctx_in, b_grad, (size_t)param_off[P_SHOP_CTX_W]*4);
                        } else {
                            encode_gemm(cb, false, false, n_sh_dec, shop_ctx_in, head_w, b_g_sh_ctx_out, 0, b_param, (size_t)param_off[P_SHOP_CTX_W]*4, b_g_sh_ctx_in, 0);
                            encode_gemm(cb, true, false, head_w, shop_ctx_in, n_sh_dec, b_g_sh_ctx_out, 0, b_sh_ctx_in, 0, b_grad, (size_t)param_off[P_SHOP_CTX_W]*4);
                        }
                        {
                            id<MTLComputeCommandEncoder> enc = [cb computeCommandEncoder];
                            [enc setComputePipelineState:p_sh_ctx_bwd];
                            [enc setBuffer:b_g_sh_ctx_in offset:0 atIndex:0];
                            [enc setBuffer:b_sh_e_it offset:0 atIndex:1];
                            [enc setBuffer:b_sh_off_top offset:0 atIndex:2];
                            [enc setBuffer:b_n_it_all offset:0 atIndex:3];
                            [enc setBuffer:mp.sh_dec_b offset:0 atIndex:4];
                            [enc setBuffer:mp.sh_dec_bi offset:0 atIndex:5];
                            [enc setBuffer:b_param offset:(size_t)param_off[P_SHOP_OFFER_W]*4 atIndex:6];
                            [enc setBuffer:b_g_latent_pi offset:0 atIndex:7];
                            [enc setBuffer:b_g_e_it_z offset:0 atIndex:8];
                            [enc setBuffer:b_g_it_emb offset:0 atIndex:9];
                            [enc dispatchThreadgroups:MTLSizeMake(n_sh_dec, 1, 1) threadsPerThreadgroup:MTLSizeMake(trunk_w, 1, 1)];

                            encode_col_sum(enc, b_g_e_it_z, n_sh_dec * 10, 16, P_SHOP_OFFER_B);
                            [enc endEncoding];
                        }
                        // Exact FP32 GEMM for g_shop_offer_w (16, 16) = g_e_it_z^T @ x_it (replaces 2.3-3.5 ms strided gather!)
                        encode_gemm(cb, true, false, 16, 16, n_sh_dec * 10,
                                    b_g_e_it_z, 0, b_sh_x_it, 0, b_grad, (size_t)param_off[P_SHOP_OFFER_W]*4);
                    }

                    // 10a2. Unpack unified move logit grads into move_head + hand_move_head when has_hmove_head
                    if (has_hmove_head && has_any_move_rows) {
                        id<MTLComputeCommandEncoder> enc = [cb computeCommandEncoder];
                        [enc setComputePipelineState:p_gather_f32];
                        if (has_move_rows) {
                            [enc setBuffer:b_g_z_move_comb offset:0 atIndex:0];
                            [enc setBuffer:mp.mv_to_comb offset:0 atIndex:1];
                            [enc setBuffer:b_g_z_move offset:0 atIndex:2];
                            [enc setBytes:&n_m length:4 atIndex:3];
                            [enc dispatchThreads:MTLSizeMake(n_m, 1, 1) threadsPerThreadgroup:MTLSizeMake(std::min(n_m, 256), 1, 1)];
                        }
                        if (has_hmove_rows) {
                            [enc setBuffer:b_g_z_move_comb offset:0 atIndex:0];
                            [enc setBuffer:mp.hmv_to_comb offset:0 atIndex:1];
                            [enc setBuffer:b_g_z_hmove offset:0 atIndex:2];
                            [enc setBytes:&n_hm length:4 atIndex:3];
                            [enc dispatchThreads:MTLSizeMake(n_hm, 1, 1) threadsPerThreadgroup:MTLSizeMake(std::min(n_hm, 256), 1, 1)];
                        }
                        [enc endEncoding];
                    }

                    // 10b. MoveHead backward (ONLY when has_move_rows!)
                    if (has_move_rows) {
                        {
                            id<MTLComputeCommandEncoder> enc = [cb computeCommandEncoder];
                            if (has_move_phase_bias && mp.n_jm_ent > 0) {
                                [enc setComputePipelineState:p_phase_bias_bwd];
                                [enc setBuffer:b_g_z_move offset:0 atIndex:0];
                                [enc setBuffer:mp.mv_row_phase offset:0 atIndex:1];
                                [enc setBuffer:b_grad offset:(size_t)param_off[P_MOVE_PHASE_B]*4 atIndex:2];
                                [enc setBytes:&n_m length:4 atIndex:3];
                                [enc dispatchThreadgroups:MTLSizeMake(1, 1, 1) threadsPerThreadgroup:MTLSizeMake(4, 1, 1)];
                            }
                            [enc setComputePipelineState:p_sh_out_bwd];
                            [enc setBuffer:b_g_z_move offset:0 atIndex:0];
                            [enc setBuffer:b_mv_a2 offset:0 atIndex:1];
                            [enc setBuffer:b_param offset:(size_t)param_off[P_MOVE_OUT_W]*4 atIndex:2];
                            [enc setBuffer:b_g_mv_h2 offset:0 atIndex:3];
                            [enc setBytes:&n_m length:4 atIndex:4];
                            [enc dispatchThreads:MTLSizeMake(head_w, n_m, 1) threadsPerThreadgroup:MTLSizeMake(head_w, 1, 1)];

                            [enc setComputePipelineState:p_sh_out_red_p1];
                            [enc setBuffer:b_g_z_move offset:0 atIndex:0];
                            [enc setBuffer:b_mv_a2 offset:0 atIndex:1];
                            [enc setBuffer:b_g_mv_h2 offset:0 atIndex:2];
                            [enc setBuffer:b_col_part_b offset:0 atIndex:3];
                            [enc setBytes:&n_m length:4 atIndex:4];
                            [enc dispatchThreadgroups:MTLSizeMake(head_w / 32, 32, 1) threadsPerThreadgroup:MTLSizeMake(32, 1, 1)];

                            [enc setComputePipelineState:p_sh_out_red_p2];
                            [enc setBuffer:b_col_part_b offset:0 atIndex:0];
                            [enc setBuffer:b_grad offset:(size_t)param_off[P_MOVE_OUT_W]*4 atIndex:1];
                            [enc setBuffer:b_grad offset:(size_t)param_off[P_MOVE_OUT_B]*4 atIndex:2];
                            [enc setBuffer:b_grad offset:(size_t)param_off[P_MOVE_MID_B]*4 atIndex:3];
                            [enc dispatchThreads:MTLSizeMake(head_w, 1, 1) threadsPerThreadgroup:MTLSizeMake(head_w, 1, 1)];
                            [enc endEncoding];
                        }
                        encode_gemm(cb, false, false, n_m, head_w, head_w, b_g_mv_h2, 0, b_param, (size_t)param_off[P_MOVE_MID_W]*4, b_g_mv_a1, 0);
                        encode_gemm(cb, true, false, head_w, head_w, n_m, b_g_mv_h2, 0, b_mv_a1, 0, b_grad, (size_t)param_off[P_MOVE_MID_W]*4);
                        {
                            id<MTLComputeCommandEncoder> enc = [cb computeCommandEncoder];
                            int N_hw = n_m * head_w;
                            [enc setComputePipelineState:p_tanh_bwd];
                            [enc setBuffer:b_g_mv_a1 offset:0 atIndex:0];
                            [enc setBuffer:b_mv_a1 offset:0 atIndex:1];
                            [enc setBuffer:b_g_mv_h1 offset:0 atIndex:2];
                            [enc setBytes:&N_hw length:4 atIndex:3];
                            [enc dispatchThreads:MTLSizeMake(N_hw, 1, 1) threadsPerThreadgroup:MTLSizeMake(256, 1, 1)];

                            encode_col_sum(enc, b_g_mv_h1, n_m, head_w, P_MOVE_ROW_B);

                            int H_hw = head_w;
                            [enc setComputePipelineState:p_csr_sum];
                            [enc setBuffer:b_g_mv_h1 offset:0 atIndex:0];
                            [enc setBuffer:mp.mv_offs offset:0 atIndex:1];
                            [enc setBuffer:b_g_mv_ctx_out offset:0 atIndex:2];
                            [enc setBytes:&H_hw length:4 atIndex:3];
                            [enc dispatchThreads:MTLSizeMake(head_w, B, 1) threadsPerThreadgroup:MTLSizeMake(head_w, 1, 1)];

                            [enc setComputePipelineState:p_mv_row_w_emb];
                            [enc setBuffer:b_g_mv_h1 offset:0 atIndex:0];
                            [enc setBuffer:b_param offset:(size_t)param_off[P_MOVE_ROW_W]*4 atIndex:1];
                            [enc setBuffer:b_g_mv_emb offset:0 atIndex:2];
                            [enc setBytes:&n_m length:4 atIndex:3];
                            [enc dispatchThreads:MTLSizeMake(16, n_m, 1) threadsPerThreadgroup:MTLSizeMake(16, 8, 1)];
                            [enc endEncoding];
                        }
                        encode_gemm(cb, true, false, head_w, MOVE_IN_W, n_m, b_g_mv_h1, 0, b_mv_x, 0, b_grad, (size_t)param_off[P_MOVE_ROW_W]*4);
                        if (copier_on())
                            encode_gemm(cb, true, false, head_w, copier::IN, n_m, b_g_mv_h1, 0, b_cp_mv_x, 0, b_grad, (size_t)param_off[P_COPY_MOVE_W]*4);
                        encode_gemm(cb, false, false, B, trunk_w, head_w, b_g_mv_ctx_out, 0, b_param, (size_t)param_off[P_MOVE_CTX_W]*4, b_g_latent_pi, 0, true);
                        encode_gemm(cb, true, false, head_w, trunk_w, B, b_g_mv_ctx_out, 0, b_latent_pi, 0, b_grad, (size_t)param_off[P_MOVE_CTX_W]*4);
                    }

                    // 10b2. HandMoveHead backward (ONLY when has_hmove_rows!)
                    if (has_hmove_rows) {
                        {
                            id<MTLComputeCommandEncoder> enc = [cb computeCommandEncoder];
                            if (has_move_phase_bias && mp.n_hm_ent > 0) {
                                [enc setComputePipelineState:p_phase_bias_bwd];
                                [enc setBuffer:b_g_z_hmove offset:0 atIndex:0];
                                [enc setBuffer:mp.hmv_row_phase offset:0 atIndex:1];
                                [enc setBuffer:b_grad offset:(size_t)param_off[P_HMOVE_PHASE_B]*4 atIndex:2];
                                [enc setBytes:&n_hm length:4 atIndex:3];
                                [enc dispatchThreadgroups:MTLSizeMake(1, 1, 1) threadsPerThreadgroup:MTLSizeMake(4, 1, 1)];
                            }
                            [enc setComputePipelineState:p_sh_out_bwd];
                            [enc setBuffer:b_g_z_hmove offset:0 atIndex:0];
                            [enc setBuffer:b_hmv_a2 offset:0 atIndex:1];
                            [enc setBuffer:b_param offset:(size_t)param_off[P_HMOVE_OUT_W]*4 atIndex:2];
                            [enc setBuffer:b_g_hmv_h2 offset:0 atIndex:3];
                            [enc setBytes:&n_hm length:4 atIndex:4];
                            [enc dispatchThreads:MTLSizeMake(head_w, n_hm, 1) threadsPerThreadgroup:MTLSizeMake(head_w, 1, 1)];

                            [enc setComputePipelineState:p_sh_out_red_p1];
                            [enc setBuffer:b_g_z_hmove offset:0 atIndex:0];
                            [enc setBuffer:b_hmv_a2 offset:0 atIndex:1];
                            [enc setBuffer:b_g_hmv_h2 offset:0 atIndex:2];
                            [enc setBuffer:b_col_part_b offset:0 atIndex:3];
                            [enc setBytes:&n_hm length:4 atIndex:4];
                            [enc dispatchThreadgroups:MTLSizeMake(head_w / 32, 32, 1) threadsPerThreadgroup:MTLSizeMake(32, 1, 1)];

                            [enc setComputePipelineState:p_sh_out_red_p2];
                            [enc setBuffer:b_col_part_b offset:0 atIndex:0];
                            [enc setBuffer:b_grad offset:(size_t)param_off[P_HMOVE_OUT_W]*4 atIndex:1];
                            [enc setBuffer:b_grad offset:(size_t)param_off[P_HMOVE_OUT_B]*4 atIndex:2];
                            [enc setBuffer:b_grad offset:(size_t)param_off[P_HMOVE_MID_B]*4 atIndex:3];
                            [enc dispatchThreads:MTLSizeMake(head_w, 1, 1) threadsPerThreadgroup:MTLSizeMake(head_w, 1, 1)];
                            [enc endEncoding];
                        }
                        encode_gemm(cb, false, false, n_hm, head_w, head_w, b_g_hmv_h2, 0, b_param, (size_t)param_off[P_HMOVE_MID_W]*4, b_g_hmv_a1, 0);
                        encode_gemm(cb, true, false, head_w, head_w, n_hm, b_g_hmv_h2, 0, b_hmv_a1, 0, b_grad, (size_t)param_off[P_HMOVE_MID_W]*4);
                        {
                            id<MTLComputeCommandEncoder> enc = [cb computeCommandEncoder];
                            int N_hw = n_hm * head_w;
                            [enc setComputePipelineState:p_tanh_bwd];
                            [enc setBuffer:b_g_hmv_a1 offset:0 atIndex:0];
                            [enc setBuffer:b_hmv_a1 offset:0 atIndex:1];
                            [enc setBuffer:b_g_hmv_h1 offset:0 atIndex:2];
                            [enc setBytes:&N_hw length:4 atIndex:3];
                            [enc dispatchThreads:MTLSizeMake(N_hw, 1, 1) threadsPerThreadgroup:MTLSizeMake(256, 1, 1)];

                            encode_col_sum(enc, b_g_hmv_h1, n_hm, head_w, P_HMOVE_ROW_B);

                            int H_hw = head_w;
                            [enc setComputePipelineState:p_csr_sum];
                            [enc setBuffer:b_g_hmv_h1 offset:0 atIndex:0];
                            [enc setBuffer:mp.hmv_offs offset:0 atIndex:1];
                            [enc setBuffer:b_g_hmv_ctx_out offset:0 atIndex:2];
                            [enc setBytes:&H_hw length:4 atIndex:3];
                            [enc dispatchThreads:MTLSizeMake(head_w, B, 1) threadsPerThreadgroup:MTLSizeMake(head_w, 1, 1)];
                            [enc endEncoding];
                        }
                        encode_gemm(cb, true, false, head_w, HMOVE_IN_W, n_hm, b_g_hmv_h1, 0, b_hmv_x, 0, b_grad, (size_t)param_off[P_HMOVE_ROW_W]*4);
                        encode_gemm(cb, false, false, B, trunk_w, head_w, b_g_hmv_ctx_out, 0, b_param, (size_t)param_off[P_HMOVE_CTX_W]*4, b_g_latent_pi, 0, true);
                        encode_gemm(cb, true, false, head_w, trunk_w, B, b_g_hmv_ctx_out, 0, b_latent_pi, 0, b_grad, (size_t)param_off[P_HMOVE_CTX_W]*4);
                    }

                    // 10c. Shared actor key_emb backward (shop rows/ctx/offers + move rows)
                    if (has_shop_rows || has_move_rows) {
                        id<MTLComputeCommandEncoder> enc = [cb computeCommandEncoder];
                        int V_cnt = n_keys + 1;
                        [enc setComputePipelineState:p_emb_shop_bwd];
                        [enc setBuffer:mp.sh_eoffs offset:0 atIndex:0];
                        [enc setBuffer:mp.sh_eent offset:0 atIndex:1];
                        [enc setBuffer:(has_shop_rows ? b_g_sh_emb : b_dummy) offset:0 atIndex:2];
                        [enc setBuffer:(has_shop_rows ? b_g_sh_ctx_in : b_dummy) offset:0 atIndex:3];
                        [enc setBuffer:(has_shop_rows ? b_g_it_emb : b_dummy) offset:0 atIndex:4];
                        [enc setBuffer:(has_move_rows ? b_g_mv_emb : b_dummy) offset:0 atIndex:5];
                        [enc setBuffer:b_grad offset:(size_t)param_off[P_KEY_EMB]*4 atIndex:6];
                        [enc dispatchThreadgroups:MTLSizeMake(V_cnt, 1, 1) threadsPerThreadgroup:MTLSizeMake(128, 1, 1)];
                        [enc endEncoding];
                    }

                    // 11. Actor Trunk backward
                    {
                        id<MTLComputeCommandEncoder> enc = [cb computeCommandEncoder];
                        int N_tw = B * trunk_w;
                        if (use_na) {
                            [enc setComputePipelineState:p_na_silu_bwd_b16];
                            [enc setBuffer:b_g_latent_pi offset:0 atIndex:0];
                            [enc setBuffer:b_pi_z2 offset:0 atIndex:1];
                            [enc setBuffer:b_g_pi_z2 offset:0 atIndex:2];
                            [enc setBuffer:b_na_g_pi_z2 offset:0 atIndex:3];
                            [enc setBytes:&N_tw length:4 atIndex:4];
                        } else {
                            [enc setComputePipelineState:p_silu_bwd];
                            [enc setBuffer:b_g_latent_pi offset:0 atIndex:0];
                            [enc setBuffer:b_pi_z2 offset:0 atIndex:1];
                            [enc setBuffer:b_g_pi_z2 offset:0 atIndex:2];
                            [enc setBytes:&N_tw length:4 atIndex:3];
                        }
                        [enc dispatchThreads:MTLSizeMake(N_tw, 1, 1) threadsPerThreadgroup:MTLSizeMake(256, 1, 1)];
                        encode_col_sum(enc, b_g_pi_z2, B, trunk_w, P_PI_LIN2_B);
                        [enc endEncoding];
                    }
                    if (use_na) {
                        encode_na_gemm(cb, na_bwd_kind, false, false, B, trunk_w, trunk_w, b_na_g_pi_z2, b_na_pi_lin2_w, b_g_pi_a1, 0);
                        encode_na_gemm(cb, na_bwd_kind, true, false, trunk_w, trunk_w, B, b_na_g_pi_z2, b_na_pi_a1, b_grad, (size_t)param_off[P_PI_LIN2_W]*4);
                    } else {
                        encode_gemm(cb, false, false, B, trunk_w, trunk_w, b_g_pi_z2, 0, b_param, (size_t)param_off[P_PI_LIN2_W]*4, b_g_pi_a1, 0);
                        encode_gemm(cb, true, false, trunk_w, trunk_w, B, b_g_pi_z2, 0, b_pi_a1, 0, b_grad, (size_t)param_off[P_PI_LIN2_W]*4);
                    }
                    {
                        id<MTLComputeCommandEncoder> enc = [cb computeCommandEncoder];
                        int N_tw = B * trunk_w;
                        if (use_na) {
                            [enc setComputePipelineState:p_na_silu_bwd_b16];
                            [enc setBuffer:b_g_pi_a1 offset:0 atIndex:0];
                            [enc setBuffer:b_pi_z1 offset:0 atIndex:1];
                            [enc setBuffer:b_g_pi_z1 offset:0 atIndex:2];
                            [enc setBuffer:b_na_g_pi_z1 offset:0 atIndex:3];
                            [enc setBytes:&N_tw length:4 atIndex:4];
                        } else {
                            [enc setComputePipelineState:p_silu_bwd];
                            [enc setBuffer:b_g_pi_a1 offset:0 atIndex:0];
                            [enc setBuffer:b_pi_z1 offset:0 atIndex:1];
                            [enc setBuffer:b_g_pi_z1 offset:0 atIndex:2];
                            [enc setBytes:&N_tw length:4 atIndex:3];
                        }
                        [enc dispatchThreads:MTLSizeMake(N_tw, 1, 1) threadsPerThreadgroup:MTLSizeMake(256, 1, 1)];
                        encode_col_sum(enc, b_g_pi_z1, B, trunk_w, P_PI_LIN1_B);
                        [enc endEncoding];
                    }
                    if (compact_actor) {
                        if (use_na) {
                            encode_na_gemm(cb, na_bwd_kind, false, false, B, d_pi, trunk_w, b_na_g_pi_z1, b_na_pi_w_eff, b_g_vf_dhat, 0);
                            encode_na_gemm(cb, na_bwd_kind, true, false, trunk_w, d_pi, B, b_na_g_pi_z1, b_na_xhat, b_M_pi, 0);
                        } else {
                            encode_gemm(cb, false, false, B, d_pi, trunk_w, b_g_pi_z1, 0, b_pi_w_eff, 0, b_g_vf_dhat, 0);
                            encode_gemm(cb, true, false, trunk_w, d_pi, B, b_g_pi_z1, 0, b_xhat, 0, b_M_pi, 0);
                        }
                        id<MTLComputeCommandEncoder> enc = [cb computeCommandEncoder];
                        [enc setComputePipelineState:p_vf_ln_dx];
                        [enc setBuffer:b_g_vf_dhat offset:0 atIndex:0];
                        [enc setBuffer:b_xhat offset:0 atIndex:1];
                        [enc setBuffer:b_zscale offset:0 atIndex:2];
                        [enc setBuffer:b_g_vf_tail offset:0 atIndex:3];
                        [enc setBytes:&d_vf_flat length:4 atIndex:4];
                        [enc setBytes:&d_pi length:4 atIndex:5];
                        [enc dispatchThreadgroups:MTLSizeMake(B, 1, 1) threadsPerThreadgroup:MTLSizeMake(256, 1, 1)];

                        [enc setComputePipelineState:p_vf_ln_bwd];
                        [enc setBuffer:b_M_pi offset:0 atIndex:0];
                        [enc setBuffer:b_grad offset:(size_t)param_off[P_PI_LIN1_B]*4 atIndex:1];
                        [enc setBuffer:b_param offset:(size_t)param_off[P_PI_LN0_W]*4 atIndex:2];
                        [enc setBuffer:b_param offset:(size_t)param_off[P_PI_LN0_B]*4 atIndex:3];
                        [enc setBuffer:b_param offset:(size_t)param_off[P_PI_LIN1_W_ACT]*4 atIndex:4];
                        [enc setBuffer:b_grad offset:(size_t)param_off[P_PI_LIN1_W_ACT]*4 atIndex:5];
                        [enc setBuffer:b_grad offset:(size_t)param_off[P_PI_LN0_W]*4 atIndex:6];
                        [enc setBuffer:b_grad offset:(size_t)param_off[P_PI_LN0_B]*4 atIndex:7];
                        [enc setBytes:&d_pi length:4 atIndex:8];
                        [enc dispatchThreadgroups:MTLSizeMake((d_pi + 255) / 256, 1, 1) threadsPerThreadgroup:MTLSizeMake(256, 1, 1)];

                        int V_cnt = n_keys + 1;
                        [enc setComputePipelineState:p_emb_pi_jk_bwd];
                        [enc setBuffer:mp.vf_eoffs offset:0 atIndex:0];
                        [enc setBuffer:mp.vf_eent offset:0 atIndex:1];
                        [enc setBuffer:b_g_vf_tail offset:0 atIndex:2];
                        [enc setBuffer:b_grad offset:(size_t)param_off[P_PI_KEY_EMB]*4 atIndex:3];
                        [enc dispatchThreadgroups:MTLSizeMake(V_cnt, 1, 1) threadsPerThreadgroup:MTLSizeMake(128, 1, 1)];
                        [enc endEncoding];
                    } else {
                        if (use_na) {
                            encode_na_gemm(cb, na_bwd_kind, true, false, trunk_w, d_pi_act, B, b_na_g_pi_z1, b_na_xhat, b_M_pi, 0);
                        } else {
                            encode_gemm(cb, true, false, trunk_w, d_pi_act, B, b_g_pi_z1, 0, b_xhat, 0, b_M_pi, 0);
                        }
                        id<MTLComputeCommandEncoder> enc = [cb computeCommandEncoder];
                        [enc setComputePipelineState:p_sparse_bwd];
                        [enc setBuffer:b_M_pi offset:0 atIndex:0];
                        [enc setBuffer:b_g_go_z offset:0 atIndex:1];
                        [enc setBuffer:b_grad offset:(size_t)param_off[P_PI_LIN1_B]*4 atIndex:2];
                        [enc setBuffer:b_param offset:(size_t)param_off[P_PI_LN0_W]*4 atIndex:3];
                        [enc setBuffer:b_param offset:(size_t)param_off[P_PI_LN0_B]*4 atIndex:4];
                        [enc setBuffer:b_param offset:(size_t)param_off[P_PI_LIN1_W_ACT]*4 atIndex:5];
                        [enc setBuffer:b_param offset:(size_t)param_off[P_PI_LIN1_W_ZERO]*4 atIndex:6];
                        [enc setBuffer:b_grad offset:(size_t)param_off[P_PI_LIN1_W_ACT]*4 atIndex:7];
                        [enc setBuffer:b_grad offset:(size_t)param_off[P_PI_LIN1_W_ZERO]*4 atIndex:8];
                        [enc setBuffer:b_grad offset:(size_t)param_off[P_PI_LN0_W]*4 atIndex:9];
                        [enc setBuffer:b_grad offset:(size_t)param_off[P_PI_LN0_B]*4 atIndex:10];
                        [enc setBytes:&d_pi_act length:4 atIndex:11];
                        [enc setBytes:&d_pi length:4 atIndex:12];
                        [enc dispatchThreadgroups:MTLSizeMake((d_pi + 255) / 256, 1, 1) threadsPerThreadgroup:MTLSizeMake(256, 1, 1)];
                        [enc endEncoding];
                    }

                    // 12. Critic Trunk & Pooling backward
                    if (use_na) {
                        encode_na_gemm(cb, na_bwd_kind, false, false, B, trunk_w, trunk_w, b_na_g_vf_z2, b_na_vf_lin2_w, b_g_vf_a1, 0);
                        encode_na_gemm(cb, na_bwd_kind, true, false, trunk_w, trunk_w, B, b_na_g_vf_z2, b_na_vf_a1, b_grad, (size_t)param_off[P_VF_LIN2_W]*4);
                    } else {
                        encode_gemm(cb, false, false, B, trunk_w, trunk_w, b_g_vf_z2, 0, b_param, (size_t)param_off[P_VF_LIN2_W]*4, b_g_vf_a1, 0);
                        encode_gemm(cb, true, false, trunk_w, trunk_w, B, b_g_vf_z2, 0, b_vf_a1, 0, b_grad, (size_t)param_off[P_VF_LIN2_W]*4);
                    }
                    {
                        id<MTLComputeCommandEncoder> enc = [cb computeCommandEncoder];
                        int N_tw = B * trunk_w;
                        if (use_na) {
                            [enc setComputePipelineState:p_na_silu_bwd_b16];
                            [enc setBuffer:b_g_vf_a1 offset:0 atIndex:0];
                            [enc setBuffer:b_vf_z1 offset:0 atIndex:1];
                            [enc setBuffer:b_g_vf_z1 offset:0 atIndex:2];
                            [enc setBuffer:b_na_g_vf_z1 offset:0 atIndex:3];
                            [enc setBytes:&N_tw length:4 atIndex:4];
                        } else {
                            [enc setComputePipelineState:p_silu_bwd];
                            [enc setBuffer:b_g_vf_a1 offset:0 atIndex:0];
                            [enc setBuffer:b_vf_z1 offset:0 atIndex:1];
                            [enc setBuffer:b_g_vf_z1 offset:0 atIndex:2];
                            [enc setBytes:&N_tw length:4 atIndex:3];
                        }
                        [enc dispatchThreads:MTLSizeMake(N_tw, 1, 1) threadsPerThreadgroup:MTLSizeMake(256, 1, 1)];
                        encode_col_sum(enc, b_g_vf_z1, B, trunk_w, P_VF_LIN1_B);
                        [enc endEncoding];
                    }
                    if (use_na) {
                        encode_na_gemm(cb, na_bwd_kind, false, false, B, d_vf, trunk_w, b_na_g_vf_z1, b_na_vf_w_eff, b_g_vf_dhat, 0);
                        encode_na_gemm(cb, na_bwd_kind, true, false, trunk_w, d_vf, B, b_na_g_vf_z1, b_na_vf_xhat, b_M_vf, 0);
                    } else {
                        encode_gemm(cb, false, false, B, d_vf, trunk_w, b_g_vf_z1, 0, b_vf_w_eff, 0, b_g_vf_dhat, 0);
                        encode_gemm(cb, true, false, trunk_w, d_vf, B, b_g_vf_z1, 0, b_vf_xhat, 0, b_M_vf, 0);
                    }
                    {
                        id<MTLComputeCommandEncoder> enc = [cb computeCommandEncoder];
                        [enc setComputePipelineState:p_vf_ln_dx];
                        [enc setBuffer:b_g_vf_dhat offset:0 atIndex:0];
                        [enc setBuffer:b_vf_xhat offset:0 atIndex:1];
                        [enc setBuffer:b_vf_rstd offset:0 atIndex:2];
                        [enc setBuffer:b_g_vf_tail offset:0 atIndex:3];
                        [enc setBytes:&d_vf_flat length:4 atIndex:4];
                        [enc setBytes:&d_vf length:4 atIndex:5];
                        [enc dispatchThreadgroups:MTLSizeMake(B, 1, 1) threadsPerThreadgroup:MTLSizeMake(256, 1, 1)];

                        [enc setComputePipelineState:p_vf_ln_bwd];
                        [enc setBuffer:b_M_vf offset:0 atIndex:0];
                        [enc setBuffer:b_grad offset:(size_t)param_off[P_VF_LIN1_B]*4 atIndex:1];
                        [enc setBuffer:b_param offset:(size_t)param_off[P_VF_LN0_W]*4 atIndex:2];
                        [enc setBuffer:b_param offset:(size_t)param_off[P_VF_LN0_B]*4 atIndex:3];
                        [enc setBuffer:b_param offset:(size_t)param_off[P_VF_LIN1_W]*4 atIndex:4];
                        [enc setBuffer:b_grad offset:(size_t)param_off[P_VF_LIN1_W]*4 atIndex:5];
                        [enc setBuffer:b_grad offset:(size_t)param_off[P_VF_LN0_W]*4 atIndex:6];
                        [enc setBuffer:b_grad offset:(size_t)param_off[P_VF_LN0_B]*4 atIndex:7];
                        [enc setBytes:&d_vf length:4 atIndex:8];
                        [enc dispatchThreadgroups:MTLSizeMake((d_vf + 255) / 256, 1, 1) threadsPerThreadgroup:MTLSizeMake(256, 1, 1)];

                        if (has_shop_rows) {
                            [enc setComputePipelineState:p_vf_csr_bwd];
                            [enc setBuffer:b_vf_sh_h offset:0 atIndex:0];
                            [enc setBuffer:mp.sh_dec_b offset:0 atIndex:1];
                            [enc setBuffer:mp.sh_dec_offs offset:0 atIndex:2];
                            [enc setBuffer:b_sh_top offset:0 atIndex:3];
                            [enc setBuffer:b_g_vf_tail offset:0 atIndex:4];
                            [enc setBuffer:b_g_vf_sh_h offset:0 atIndex:5];
                            [enc dispatchThreads:MTLSizeMake(head_w, n_sh_dec, 1) threadsPerThreadgroup:MTLSizeMake(head_w, 1, 1)];

                            int N_hw = n_s * head_w;
                            [enc setComputePipelineState:p_silu_bwd];
                            [enc setBuffer:b_g_vf_sh_h offset:0 atIndex:0];
                            [enc setBuffer:b_vf_sh_z offset:0 atIndex:1];
                            [enc setBuffer:b_g_vf_sh_z offset:0 atIndex:2];
                            [enc setBytes:&N_hw length:4 atIndex:3];
                            [enc dispatchThreads:MTLSizeMake(N_hw, 1, 1) threadsPerThreadgroup:MTLSizeMake(256, 1, 1)];

                            encode_col_sum(enc, b_g_vf_sh_z, n_s, head_w, P_VF_SHOP_ROW_B);

                            [enc setComputePipelineState:p_row_w_emb];
                            [enc setBuffer:b_g_vf_sh_z offset:0 atIndex:0];
                            [enc setBuffer:b_param offset:(size_t)param_off[P_VF_SHOP_ROW_W]*4 atIndex:1];
                            [enc setBuffer:b_g_vf_sh_emb offset:0 atIndex:2];
                            [enc setBytes:&n_s length:4 atIndex:3];
                            [enc dispatchThreadgroups:MTLSizeMake((n_s + 31) / 32, 1, 1) threadsPerThreadgroup:MTLSizeMake(256, 1, 1)];
                        }
                        [enc endEncoding];
                    }
                    if (has_shop_rows) {
                        encode_gemm(cb, true, false, head_w, 115, n_s, b_g_vf_sh_z, 0, b_vf_sh_x, 0, b_grad, (size_t)param_off[P_VF_SHOP_ROW_W]*4);
                        if (copier_on())
                            encode_gemm(cb, true, false, head_w, copier::IN, n_s, b_g_vf_sh_z, 0, b_cp_vf_x, 0, b_grad, (size_t)param_off[P_VF_COPY_W]*4);
                    }
                    {
                        id<MTLComputeCommandEncoder> enc = [cb computeCommandEncoder];
                        int V_cnt = n_keys + 1;
                        [enc setComputePipelineState:p_emb_vf_bwd];
                        [enc setBuffer:mp.vf_eoffs offset:0 atIndex:0];
                        [enc setBuffer:mp.vf_eent offset:0 atIndex:1];
                        [enc setBuffer:b_g_vf_tail offset:0 atIndex:2];
                        [enc setBuffer:(has_shop_rows ? b_g_vf_sh_emb : b_dummy) offset:0 atIndex:3];
                        [enc setBuffer:b_grad offset:(size_t)param_off[P_VF_KEY_EMB]*4 atIndex:4];
                        [enc dispatchThreadgroups:MTLSizeMake(V_cnt, 1, 1) threadsPerThreadgroup:MTLSizeMake(128, 1, 1)];

                        // 13. Fused Global L2 Grad Clip + Flat Adam Step!
                        int n_part = 256;
                        [enc setComputePipelineState:p_grad_norm];
                        [enc setBuffer:b_grad offset:0 atIndex:0];
                        [enc setBuffer:b_mb_pinfo[slot] offset:0 atIndex:1];
                        [enc setBuffer:b_tg_map offset:0 atIndex:2];
                        [enc setBuffer:b_part_sq offset:0 atIndex:3];
                        [enc setBytes:&n_adam_tgs length:4 atIndex:4];
                        [enc dispatchThreadgroups:MTLSizeMake(n_part, 1, 1) threadsPerThreadgroup:MTLSizeMake(256, 1, 1)];

                        [enc setComputePipelineState:p_clip_red];
                        [enc setBuffer:b_part_sq offset:0 atIndex:0];
                        [enc setBuffer:b_clip_scale offset:0 atIndex:1];
                        [enc setBytes:&n_part length:4 atIndex:2];
                        [enc setBytes:&max_grad_norm length:4 atIndex:3];
                        [enc setBytes:&m length:4 atIndex:4];
                        [enc dispatchThreadgroups:MTLSizeMake(1, 1, 1) threadsPerThreadgroup:MTLSizeMake(256, 1, 1)];

                        AdamHyper hp{(float)beta1, (float)beta2, (float)adam_eps, (float)weight_decay, n_adam_tgs};
                        [enc setComputePipelineState:p_adam];
                        [enc setBuffer:b_param offset:0 atIndex:0];
                        [enc setBuffer:b_grad offset:0 atIndex:1];
                        [enc setBuffer:b_exp_a offset:0 atIndex:2];
                        [enc setBuffer:b_exp_s offset:0 atIndex:3];
                        [enc setBuffer:b_clip_scale offset:0 atIndex:4];
                        [enc setBuffer:b_mb_pinfo[slot] offset:0 atIndex:5];
                        [enc setBuffer:b_tg_map offset:0 atIndex:6];
                        [enc setBytes:&hp length:sizeof(hp) atIndex:7];
                        [enc dispatchThreadgroups:MTLSizeMake(n_adam_tgs, 1, 1) threadsPerThreadgroup:MTLSizeMake(256, 1, 1)];
                        [enc endEncoding];
                    }
                };

                if (check_kl) {
                    id<MTLCommandBuffer> cb1 = [queue commandBuffer];
                    encode_forward_and_loss(cb1);
                    [cb1 commit];
                    if (!wait_and_check(cb1, "check_kl_fwd")) {
                        return -10;
                    }
                    const float* st = (const float*)b_mb_stats.contents + (size_t)m * 10;
                    out_results[m] = {st[0], st[1], st[2], st[3], st[4], st[5], st[6], st[7], st[8], st[9], 0};
                    if (st[4] > 1.5f * target_kl) {
                        out_results[m].stopped_early = 1;
                        for (int p = 0; p < P_NUM_SLICES; p++) last_has_grad[p] = false;
                        ran = m + 1;
                        break;
                    }
                    id<MTLCommandBuffer> cb2 = [queue commandBuffer];
                    encode_backward_and_step(cb2);
                    [cb2 commit];
                    if (!wait_and_check(cb2, "check_kl_bwd")) {
                        return -11;
                    }
                    for (int p = 0; p < P_NUM_SLICES; p++) {
                        bool act = (pinfo[p].active != 0);
                        if (act) {
                            param_step[p]++;
                            queued_step[p]++;
                        }
                        last_has_grad[p] = act;
                    }
                    ran = m + 1;
                } else {
                    for (int p = 0; p < P_NUM_SLICES; p++) {
                        bool act = (pinfo[p].active != 0);
                        if (act) queued_step[p]++;
                        slot_after_step[slot][p] = queued_step[p];
                        slot_has_grad[slot][p] = act;
                    }
                    id<MTLCommandBuffer> cb = [queue commandBuffer];
                    encode_forward_and_loss(cb);
                    encode_backward_and_step(cb);
                    [cb commit];
                    inflight[slot] = cb;
                    ran = m + 1;
                }
            }

            // Wait for all pipelined command buffers in submission order, committing Adam steps only on completion
            int first_r = (ran >= RING) ? (ran % RING) : 0;
            for (int k = 0; k < RING; k++) {
                int r = (first_r + k) % RING;
                if (inflight[r] != nil) {
                    bool ok = wait_and_check(inflight[r], "pipelined_drain");
                    inflight[r] = nil;
                    if (!ok) {
                        drain_on_error();
                        return -13;
                    }
                    memcpy(param_step, slot_after_step[r], sizeof(param_step));
                    memcpy(last_has_grad, slot_has_grad[r], sizeof(last_has_grad));
                }
            }
            if (!check_kl) {
                const float* st_all = (const float*)b_mb_stats.contents;
                for (int m = 0; m < ran; m++) {
                    const float* st = st_all + (size_t)m * 10;
                    out_results[m] = {st[0], st[1], st[2], st[3], st[4], st[5], st[6], st[7], st[8], st[9], 0};
                }
            }
            return ran;
        }
    }
};

// ---------------------------------------------------------------------------
// C ABI Exports
// ---------------------------------------------------------------------------
extern "C" {

void* metal_trainer_create(
    int d_pi, int d_pi_act, int d_vf_flat, int d_vf, int n_keys,
    int hc_col_off, int has_move_head, int has_tarot_steps, int has_hmove_head, int has_move_phase_bias, int compact_actor, int trunk_w, int head_w, float pi_eps, float vf_eps,
    const uint8_t* card_idx_9x218x5, const uint8_t* card_cnt_9x218, const int32_t* h_ncombos_9,
    const uint8_t* copier_compat, int copier_blueprint, int copier_brainstorm)  // copier_compat == nullptr: facts off
{
    @autoreleasepool {
        auto* eng = new MetalTrainerEngine();
        if (!eng->init(d_pi, d_pi_act, d_vf_flat, d_vf, n_keys, hc_col_off, has_move_head, has_tarot_steps, has_hmove_head, has_move_phase_bias, compact_actor, trunk_w, head_w, pi_eps, vf_eps,
                       card_idx_9x218x5, card_cnt_9x218, h_ncombos_9,
                       copier_compat, copier_blueprint, copier_brainstorm)) {
            delete eng;
            return nullptr;
        }
        return (void*)eng;
    }
}

void metal_trainer_destroy(void* handle) {
    if (!handle) return;
    @autoreleasepool {
        delete (MetalTrainerEngine*)handle;
    }
}

void metal_trainer_set_adam(void* handle, double lr, double beta1, double beta2, double eps, double weight_decay) {
    auto* eng = (MetalTrainerEngine*)handle;
    eng->lr = lr; eng->beta1 = beta1; eng->beta2 = beta2; eng->adam_eps = eps; eng->weight_decay = weight_decay;
}

void metal_trainer_set_lr(void* handle, double lr) {
    ((MetalTrainerEngine*)handle)->lr = lr;
}

void metal_trainer_set_fast_tanh(void* handle, int enabled) {
    ((MetalTrainerEngine*)handle)->fast_tanh = (enabled != 0);
}

void metal_trainer_set_fast_silu(void* handle, int enabled) {
    ((MetalTrainerEngine*)handle)->fast_silu = (enabled != 0);
}

void metal_trainer_set_hmove_anchor(void* handle, int enabled) {
    auto* eng = (MetalTrainerEngine*)handle;
    eng->has_hmove_anchor = (enabled != 0 && eng->has_hmove_head != 0) ? 1 : 0;
}

void metal_trainer_set_jmove_anchor(void* handle, int enabled) {
    auto* eng = (MetalTrainerEngine*)handle;
    eng->has_jmove_anchor = (enabled != 0 && eng->has_move_head != 0) ? 1 : 0;
}

void metal_trainer_set_slot_act(void* handle, int mode) {
    int m = (mode >= 0 && mode <= 4) ? mode : 0;
    ((MetalTrainerEngine*)handle)->slot_act = m;
}

void metal_trainer_set_slot_center(void* handle, int enabled) {
    ((MetalTrainerEngine*)handle)->has_slot_center = (enabled != 0) ? 1 : 0;
}

void metal_trainer_set_na_mode(void* handle, int mode) {
    auto* eng = (MetalTrainerEngine*)handle;
    if (mode == 1) {
        eng->init_na_pipelines();
        eng->na_mode = eng->na_ready ? 1 : 0;
    } else {
        eng->na_mode = 0;
    }
}

int metal_trainer_get_na_active(void* handle) {
    auto* eng = (MetalTrainerEngine*)handle;
    return (eng->na_mode == 1 && eng->na_ready) ? 1 : 0;
}

void metal_trainer_get_layout(void* handle, uint32_t* out_off, uint32_t* out_cnt,
                              void** out_param_ptr, void** out_grad_ptr, void** out_exp_a_ptr, void** out_exp_s_ptr) {
    auto* eng = (MetalTrainerEngine*)handle;
    memcpy(out_off, eng->param_off, P_NUM_SLICES * sizeof(uint32_t));
    memcpy(out_cnt, eng->param_cnt, P_NUM_SLICES * sizeof(uint32_t));
    *out_param_ptr = eng->b_param.contents;
    *out_grad_ptr  = eng->b_grad.contents;
    *out_exp_a_ptr = eng->b_exp_a.contents;
    *out_exp_s_ptr = eng->b_exp_s.contents;
}

void metal_trainer_set_steps(void* handle, const uint32_t* steps) {
    memcpy(((MetalTrainerEngine*)handle)->param_step, steps, P_NUM_SLICES * sizeof(uint32_t));
}

void metal_trainer_get_steps(void* handle, uint32_t* out_steps, uint8_t* out_has_grad) {
    auto* eng = (MetalTrainerEngine*)handle;
    memcpy(out_steps, eng->param_step, P_NUM_SLICES * sizeof(uint32_t));
    for (int p = 0; p < P_NUM_SLICES; p++) out_has_grad[p] = eng->last_has_grad[p] ? 1 : 0;
}

int metal_trainer_nonfinite_grads(void* handle, int* first_mb) {
    // Minibatches of the last run_minibatches call whose global grad norm was non-finite (their Adam step was skipped).
    const float* cs = (const float*)((MetalTrainerEngine*)handle)->b_clip_scale.contents;
    if (first_mb) *first_mb = (int)cs[2];
    return (int)cs[1];
}

int metal_trainer_is_poisoned(void* handle) {
    return ((MetalTrainerEngine*)handle)->poisoned ? 1 : 0;
}

void metal_trainer_stage_rollout(void* handle, const RolloutObsPtrs* obs) {
    @autoreleasepool {
        ((MetalTrainerEngine*)handle)->stage_rollout(*obs);
    }
}

void metal_trainer_prep_minibatches(void* handle, const int32_t* all_bi, int n_mb, int B) {
    ((MetalTrainerEngine*)handle)->prep_minibatches(all_bi, n_mb, B);
}

int metal_trainer_run_minibatches(
    void* handle, const int32_t* all_bi, int n_mb, int B,
    float clip_range, int use_clip_vf, float clip_range_vf, float ent_coef, float jm_move_scale, float vf_coef,
    float move_prior_coef, float jm_prior, float hm_prior, int move_prior_mode,
    float sell_prior_coef, float sell_prior,
    float max_grad_norm, int normalize_advantage, int check_kl_flag, float target_kl,
    MinibatchResult* out_results)
{
    return ((MetalTrainerEngine*)handle)->run_minibatches(
        all_bi, n_mb, B, clip_range, use_clip_vf, clip_range_vf, ent_coef, jm_move_scale, vf_coef,
        move_prior_coef, jm_prior, hm_prior, move_prior_mode,
        sell_prior_coef, sell_prior,
        max_grad_norm, normalize_advantage, check_kl_flag, target_kl, out_results);
}

// Fast C++ unpermute for pi_lin1.weight (128 x 12439) directly from shared Metal buffer -> CPU tensor (~0.3 ms!)
void metal_trainer_unpermute_rows(
    const float* src_act, const float* src_zero, float* dst,
    const int32_t* perm, int H, int d_act, int d_full)
{
    int d_zero = d_full - d_act;
    for (int h = 0; h < H; h++) {
        const float* sa = src_act  + (size_t)h * d_act;
        const float* sz = src_zero + (size_t)h * d_zero;
        float* drow = dst + (size_t)h * d_full;
        for (int i = 0; i < d_act; i++) drow[perm[i]] = sa[i];
        for (int i = 0; i < d_zero; i++) drow[perm[d_act + i]] = sz[i];
    }
}

} // extern "C"
