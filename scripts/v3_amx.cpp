// Apple Silicon (M5 Pro) exact-float32 AMX + NEON + Accelerate + GCD rollout actor & buffer helpers for V3Policy.
//
// Compiled on demand by scripts/v3_amx.py into ~/.cache/balatro_rl/v3_amx_<sha256>.dylib with:
//   clang++ -O3 -mcpu=native -ffp-contract=fast -shared -fPIC -DACCELERATE_NEW_LAPACK -framework Accelerate
//
// Exact float32 contract:
// - Actor trunk: NEON fp64-accum sparse LayerNorm(d_pi) -> AMX Linear(d_pi_act, 128) -> SiLU -> Linear(128, 128) -> SiLU.
// - Critic trunk: [vf_flat, sh_tot, sh_top, held_joker_emb] -> NEON LayerNorm(d_vf) -> 128 -> SiLU -> 128 -> SiLU -> 1.
// - Action logits: action_net ([:436] fast path when !any_shop and no legal action >= 436, else 2304) + menu_436 @ menu_w.
// - Slot head: NEON pm/card accumulation + AMX cblas_sgemm([pm(15), menu(5)], W_pm_menu_T(20, 64)) -> vvtanhf -> cblas_sgemv(w2),
//   parallelized across disjoint hand rows via Grand Central Dispatch (0 shared writes -> bit-deterministic).
// - Shop critic + Shop head: full C++/AMX implementation for shop & pack_opening phases (zero PyTorch fallback!).
// - Masked sampling: exact legal-only softmax + CDF driven by caller-provided PyTorch CPU RNG uniforms `u_rand`.
// - NEON 16-wide `float_to_u8_exact`, `check_menu_tails_zero`, `pack_obs_slices`, and `buf_add_obs_fast`.

#include <Accelerate/Accelerate.h>
#include <arm_neon.h>
#include <dispatch/dispatch.h>
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <vector>

struct ActorWeights {
    int d_pi;        // 12439
    int d_pi_act;    // 3099
    int d_vf;        // 1055
    int d_vf_flat;   // 895
    int n_actions;   // 2304
    int n_keys;      // 299 (NUM_CENTER_KEYS)
    float pi_ln_eps;
    float vf_ln_eps;

    // Actor trunk (pre-folded active/zero, pre-transposed for fast AMX CblasNoTrans)
    const float* pi_ln_w_act;   // (d_pi_act,)
    const float* pi_ln_b_act;   // (d_pi_act,)
    const float* pi_lin1_w_act_T; // (d_pi_act, 128) row-major
    const float* pi_lin1_b_eff; // (128,) = lin1.bias + W_zero @ ln_b_zero
    const float* pi_wz_gamma;   // (128,) = W_zero @ ln_w_zero
    const float* pi_lin2_w_T;   // (128, 128) row-major
    const float* pi_lin2_b;     // (128,)

    // Critic trunk (pre-transposed for fast AMX CblasNoTrans)
    const float* vf_key_emb;    // (n_keys + 1, 8)
    const float* vf_ln_w;       // (d_vf,)
    const float* vf_ln_b;       // (d_vf,)
    const float* vf_lin1_w_T;   // (d_vf, 128) row-major
    const float* vf_lin1_b;     // (128,)
    const float* vf_lin2_w_T;   // (128, 128) row-major
    const float* vf_lin2_b;     // (128,)
    const float* val_w;         // (128,)
    float        val_b;

    // Action net + menu (act_w_T is (128, 2304) row-major so [:436] is contiguous prefix of each row!)
    const float* act_w_T;       // (128, 2304) row-major
    const float* act_b;         // (2304,)
    const float* menu_w;        // (5,)

    // Slot head (pre-sliced & transposed)
    const float* s_w_sum;       // (64, 15)
    const float* s_w_pm_menu_T; // (20, 64) = [w_max.T (15, 64); w_menu.T (5, 64)]
    const float* s_w_smk;       // (64, 17) = w_sel - w_kept
    const float* s_w_kept;      // (64, 17)
    const float* s_w_lat;       // (64, 128)
    const float* s_lay_proj;    // (36, 436, 64)
    const float* s_w2;          // (64,)
    float        s_b2;

    // Static slot tables
    const uint8_t* card_idx;    // (36, 436, 5)
    const uint8_t* card_cnt;    // (36, 436)
    const int32_t* lay_nslots;  // (36,)

    // Shop critic + Shop head (exact float32, obs_version=v3)
    int shop_key_col;           // 58
    int shop_ncards_col;        // 60
    int shop_base_n;            // 64
    int shop_base_w;            // 63
    int shop_cards_n;           // 32
    int shop_cards_w;           // 15
    int shop_item_n;            // 10
    int shop_item_w;            // 9
    int consumable_dim;         // 28
    int shop_ctx_dim;           // 551
    const float* vf_shop_row_w; // (64, 115)
    const float* vf_shop_row_b; // (64,)
    const float* pi_key_emb;    // (n_keys + 1, 8)
    const float* shop_offer_w;  // (16, 16)
    const float* shop_offer_b;  // (16,)
    const float* shop_ctx_w;    // (64, 551)
    const float* shop_row_w;    // (64, 115)
    const float* shop_row_b;    // (64,)
    const float* shop_mid_w;    // (64, 64)
    const float* shop_mid_b;    // (64,)
    const float* shop_out_w;    // (64,)
    float        shop_out_b;
};

static constexpr int MAX_CHUNK = 16;
static constexpr int N_SLOTS = 436;
static constexpr int A_DIM = 2304;
static constexpr int ROW_W = 108;
static constexpr int ROW_IN_W = 115;

static inline void silu_inplace(float* x, int n) {
    alignas(64) float neg[2048];
    for (int off = 0; off < n; off += 2048) {
        int c = std::min(2048, n - off);
        float* px = x + off;
        int i = 0;
        for (; i + 4 <= c; i += 4) {
            vst1q_f32(neg + i, vnegq_f32(vld1q_f32(px + i)));
        }
        for (; i < c; ++i) neg[i] = -px[i];
        vvexpf(neg, neg, &c);
        const float32x4_t vone = vdupq_n_f32(1.0f);
        i = 0;
        for (; i + 4 <= c; i += 4) {
            float32x4_t vx = vld1q_f32(px + i);
            float32x4_t ve = vld1q_f32(neg + i);
            vst1q_f32(px + i, vdivq_f32(vx, vaddq_f32(vone, ve)));
        }
        for (; i < c; ++i) px[i] = px[i] / (1.0f + neg[i]);
    }
}

// Vectorized NEON LayerNorm with fp64 sum & variance accumulation (supports in-place y == x with no aliasing UB).
static inline void neon_sparse_ln_row(
    const float* x,
    const float* __restrict__ lw,
    const float* __restrict__ lb,
    float* y,
    int d_act, int d_total, float eps,
    float* __restrict__ out_zscale
) {
    float64x2_t s0 = vdupq_n_f64(0.0);
    float64x2_t s1 = vdupq_n_f64(0.0);
    int i = 0;
    for (; i + 4 <= d_act; i += 4) {
        float32x4_t v = vld1q_f32(x + i);
        s0 = vaddq_f64(s0, vcvt_f64_f32(vget_low_f32(v)));
        s1 = vaddq_f64(s1, vcvt_high_f64_f32(v));
    }
    double sum = vaddvq_f64(vaddq_f64(s0, s1));
    for (; i < d_act; ++i) sum += (double)x[i];

    const double inv_D = 1.0 / (double)d_total;
    float mean = (float)(sum * inv_D);
    double mean_d = (double)mean;
    float64x2_t vmean_d = vdupq_n_f64(mean_d);

    float64x2_t v0 = vdupq_n_f64(0.0);
    float64x2_t v1 = vdupq_n_f64(0.0);
    i = 0;
    for (; i + 4 <= d_act; i += 4) {
        float32x4_t v = vld1q_f32(x + i);
        float64x2_t d0 = vsubq_f64(vcvt_f64_f32(vget_low_f32(v)), vmean_d);
        float64x2_t d1 = vsubq_f64(vcvt_high_f64_f32(v), vmean_d);
        v0 = vfmaq_f64(v0, d0, d0);
        v1 = vfmaq_f64(v1, d1, d1);
    }
    double var_acc = (double)(d_total - d_act) * mean_d * mean_d + vaddvq_f64(vaddq_f64(v0, v1));
    for (; i < d_act; ++i) {
        double d = (double)x[i] - mean_d;
        var_acc += d * d;
    }

    float rstd = 1.0f / std::sqrt((float)(var_acc * inv_D) + eps);
    if (out_zscale) *out_zscale = -mean * rstd;

    float32x4_t vmean = vdupq_n_f32(mean);
    float32x4_t vrstd = vdupq_n_f32(rstd);
    i = 0;
    for (; i + 4 <= d_act; i += 4) {
        float32x4_t vx = vld1q_f32(x + i);
        float32x4_t vlw = vld1q_f32(lw + i);
        float32x4_t vlb = vld1q_f32(lb + i);
        float32x4_t xh = vmulq_f32(vsubq_f32(vx, vmean), vrstd);
        vst1q_f32(y + i, vfmaq_f32(vlb, xh, vlw));
    }
    for (; i < d_act; ++i) {
        y[i] = (x[i] - mean) * rstd * lw[i] + lb[i];
    }
}

struct ShopEnvRows {
    std::vector<int> act_idx;
    std::vector<float> base_107; // (n_rows, 107) = row without KEY col
    std::vector<int> key_ids;    // (n_rows,)
};

static void extract_shop_rows_env(
    const ActorWeights* __restrict__ W,
    const float* __restrict__ shop_refs_b,  // (2304, 4)
    const float* __restrict__ shop_base_b,  // (64, 63)
    const float* __restrict__ shop_cards_b, // (32, 15)
    ShopEnvRows& out
) {
    out.act_idx.clear();
    out.base_107.clear();
    out.key_ids.clear();
    const int bw = W->shop_base_w;   // 63
    const int cw = W->shop_cards_w;  // 15
    const int key_col = W->shop_key_col;       // 58
    const int nc_col = W->shop_ncards_col;     // 60
    const int max_base = W->shop_base_n;       // 64
    const int max_cards = W->shop_cards_n;     // 32

    alignas(64) float row[ROW_W];
    for (int a = 0; a < A_DIM; ++a) {
        const float* rf = shop_refs_b + a * 4;
        if (rf[0] > 0.5f) {
            int r0 = (int)std::lrintf(rf[0]);
            int r1 = (int)std::lrintf(rf[1]);
            int r2 = (int)std::lrintf(rf[2]);
            int r3 = (int)std::lrintf(rf[3]);
            int bidx = std::min(std::max(r0 - 1, 0), max_base - 1);
            std::memcpy(row, shop_base_b + (size_t)bidx * bw, (size_t)bw * sizeof(float));
            int n_tgt = (r1 > 0 ? 1 : 0) + (r2 > 0 ? 1 : 0) + (r3 > 0 ? 1 : 0);
            row[nc_col] = (float)n_tgt * 0.2f;
            int tgts[3] = {r1, r2, r3};
            for (int t = 0; t < 3; ++t) {
                float* dst_c = row + bw + t * cw;
                int tidx = tgts[t];
                if (tidx > 0 && tidx <= max_cards) {
                    std::memcpy(dst_c, shop_cards_b + (size_t)(tidx - 1) * cw, (size_t)cw * sizeof(float));
                } else {
                    std::memset(dst_c, 0, (size_t)cw * sizeof(float));
                }
            }
            int kid = (int)std::lrintf(row[key_col]);
            if (kid < 0) kid = 0;
            if (kid > W->n_keys) kid = W->n_keys;
            out.act_idx.push_back(a);
            out.key_ids.push_back(kid);
            size_t prev = out.base_107.size();
            out.base_107.resize(prev + (ROW_W - 1));
            float* dst = out.base_107.data() + prev;
            std::memcpy(dst, row, (size_t)key_col * sizeof(float));
            std::memcpy(dst + key_col, row + key_col + 1, (size_t)(ROW_W - 1 - key_col) * sizeof(float));
        }
    }
}

static void rollout_forward_amx_chunk(
    const ActorWeights* __restrict__ W,
    int B,
    const float* __restrict__ x_pi_act,    // (B, d_pi_act)
    const float* __restrict__ vf_flat,     // (B, d_vf_flat)
    const float* __restrict__ joker,       // (B, 8, 15)
    const float* __restrict__ entity_cnt,  // (B, 5)
    const float* __restrict__ hand_card,   // (B, 8, 15)
    const float* __restrict__ m0, const float* __restrict__ m1, const float* __restrict__ m2,
    const float* __restrict__ m3, const float* __restrict__ m4, int menu_stride,
    const float* __restrict__ global_obs,  // (B, 235)
    const float* __restrict__ v3_obs,      // (B, 185)
    const float* __restrict__ shop_base,   // (B, 64, 63) or nullptr if !any_shop
    const float* __restrict__ shop_cards,  // (B, 32, 15) or nullptr if !any_shop
    const float* __restrict__ shop_refs,   // (B, 2304, 4) or nullptr if !any_shop
    const float* __restrict__ shop_item,   // (B, 10, 9) or nullptr if !any_shop
    const float* __restrict__ consumable,  // (B, 4, 7) or nullptr if !any_shop
    const uint8_t* __restrict__ masks,     // (B, 2304)
    const float* __restrict__ u_rand,      // (B,)
    int use_gcd,
    float* __restrict__ out_values,        // (B,)
    float* __restrict__ out_latent_pi,     // (B, 128)
    float* __restrict__ out_logits,        // (B, 2304)
    int64_t* __restrict__ out_actions,     // (B,)
    float* __restrict__ out_log_probs      // (B,)
) {
    // Detect shop phase per env
    uint8_t shop_mask[MAX_CHUNK];
    int any_shop = 0;
    for (int b = 0; b < B; ++b) {
        const float* g = global_obs + (size_t)b * 235;
        uint8_t is_sh = (g[3] > 0.5f || g[4] > 0.5f) ? 1 : 0;
        shop_mask[b] = is_sh;
        any_shop |= is_sh;
    }

    // Extract shop rows & compute critic shop pools (sh_tot, sh_top) directly in C++ if any_shop!
    alignas(64) float sh_tot_buf[MAX_CHUNK * 64];
    alignas(64) float sh_top_buf[MAX_CHUNK * 64];
    ShopEnvRows shop_rows_b[MAX_CHUNK];
    if (any_shop) {
        std::memset(sh_tot_buf, 0, (size_t)B * 64 * sizeof(float));
        std::memset(sh_top_buf, 0, (size_t)B * 64 * sizeof(float));
        std::vector<float> x_vf_row;
        std::vector<float> h_sh;
        for (int b = 0; b < B; ++b) {
            if (!shop_mask[b]) continue;
            extract_shop_rows_env(
                W,
                shop_refs + (size_t)b * A_DIM * 4,
                shop_base + (size_t)b * W->shop_base_n * W->shop_base_w,
                shop_cards + (size_t)b * W->shop_cards_n * W->shop_cards_w,
                shop_rows_b[b]
            );
            int nr = (int)shop_rows_b[b].act_idx.size();
            if (nr == 0) continue;
            x_vf_row.resize((size_t)nr * ROW_IN_W);
            for (int r = 0; r < nr; ++r) {
                float* dst = x_vf_row.data() + (size_t)r * ROW_IN_W;
                std::memcpy(dst, shop_rows_b[b].base_107.data() + (size_t)r * (ROW_W - 1), (ROW_W - 1) * sizeof(float));
                std::memcpy(dst + (ROW_W - 1), W->vf_key_emb + (size_t)shop_rows_b[b].key_ids[r] * 8, 8 * sizeof(float));
            }
            h_sh.resize((size_t)nr * 64);
            cblas_sgemm(CblasRowMajor, CblasNoTrans, CblasTrans, nr, 64, ROW_IN_W, 1.0f,
                        x_vf_row.data(), ROW_IN_W, W->vf_shop_row_w, ROW_IN_W, 0.0f, h_sh.data(), 64);
            for (int r = 0; r < nr; ++r) {
                float* hr = h_sh.data() + (size_t)r * 64;
                for (int j = 0; j < 64; j += 4) {
                    vst1q_f32(hr + j, vaddq_f32(vld1q_f32(hr + j), vld1q_f32(W->vf_shop_row_b + j)));
                }
            }
            silu_inplace(h_sh.data(), nr * 64);
            float* tot = sh_tot_buf + b * 64;
            float* top = sh_top_buf + b * 64;
            std::memcpy(tot, h_sh.data(), 64 * sizeof(float));
            std::memcpy(top, h_sh.data(), 64 * sizeof(float));
            for (int r = 1; r < nr; ++r) {
                const float* hr = h_sh.data() + (size_t)r * 64;
                for (int j = 0; j < 64; j += 4) {
                    float32x4_t v = vld1q_f32(hr + j);
                    vst1q_f32(tot + j, vaddq_f32(vld1q_f32(tot + j), v));
                    vst1q_f32(top + j, vmaxq_f32(vld1q_f32(top + j), v));
                }
            }
        }
    }

    // 1. Actor trunk: NEON exact sparse LayerNorm(d_pi) -> Linear(d_pi_act, 128) -> SiLU -> Linear(128, 128) -> SiLU
    const int D = W->d_pi;
    const int D_act = W->d_pi_act;

    alignas(64) float y_act_stack[MAX_CHUNK * 4096];
    float* y_act = (D_act <= 4096) ? y_act_stack : new float[(size_t)B * (size_t)D_act];
    alignas(64) float z_scale[MAX_CHUNK];
    alignas(64) float h_pi[MAX_CHUNK * 128];

    for (int b = 0; b < B; ++b) {
        neon_sparse_ln_row(
            x_pi_act + (size_t)b * D_act,
            W->pi_ln_w_act, W->pi_ln_b_act,
            y_act + (size_t)b * D_act,
            D_act, D, W->pi_ln_eps, &z_scale[b]
        );
    }

    cblas_sgemm(CblasRowMajor, CblasNoTrans, CblasNoTrans,
                B, 128, D_act, 1.0f, y_act, D_act, W->pi_lin1_w_act_T, 128, 0.0f, h_pi, 128);
    if (y_act != y_act_stack) delete[] y_act;

    for (int b = 0; b < B; ++b) {
        float32x4_t vzs = vdupq_n_f32(z_scale[b]);
        float* h = h_pi + b * 128;
        for (int j = 0; j < 128; j += 4) {
            float32x4_t vh = vld1q_f32(h + j);
            float32x4_t vb = vld1q_f32(W->pi_lin1_b_eff + j);
            float32x4_t vg = vld1q_f32(W->pi_wz_gamma + j);
            vst1q_f32(h + j, vfmaq_f32(vaddq_f32(vh, vb), vzs, vg));
        }
    }
    silu_inplace(h_pi, B * 128);

    cblas_sgemm(CblasRowMajor, CblasNoTrans, CblasNoTrans,
                B, 128, 128, 1.0f, h_pi, 128, W->pi_lin2_w_T, 128, 0.0f, out_latent_pi, 128);
    for (int b = 0; b < B; ++b) {
        float* lp = out_latent_pi + b * 128;
        for (int j = 0; j < 128; j += 4) {
            vst1q_f32(lp + j, vaddq_f32(vld1q_f32(lp + j), vld1q_f32(W->pi_lin2_b + j)));
        }
    }
    silu_inplace(out_latent_pi, B * 128);

    // 2. Critic trunk: [vf_flat, sh_tot(64), sh_top(64), held_joker_emb(8)] -> NEON LN -> 128 -> SiLU -> 128 -> SiLU -> 1
    const int d_vf = W->d_vf;
    const int d_vff = W->d_vf_flat;
    alignas(64) float vf_in_stack[MAX_CHUNK * 2048];
    float* vf_in = (d_vf <= 2048) ? vf_in_stack : new float[(size_t)B * (size_t)d_vf];
    alignas(64) float h_vf1[MAX_CHUNK * 128];
    alignas(64) float h_vf2[MAX_CHUNK * 128];

    for (int b = 0; b < B; ++b) {
        float* dst = vf_in + (size_t)b * d_vf;
        std::memcpy(dst, vf_flat + (size_t)b * d_vff, (size_t)d_vff * sizeof(float));
        if (any_shop && shop_mask[b]) {
            std::memcpy(dst + d_vff, sh_tot_buf + b * 64, 64 * sizeof(float));
            std::memcpy(dst + d_vff + 64, sh_top_buf + b * 64, 64 * sizeof(float));
        } else {
            std::memset(dst + d_vff, 0, 128 * sizeof(float));
        }
        float jemb[8] = {0, 0, 0, 0, 0, 0, 0, 0};
        int n_j = std::min(std::max((int)std::lrintf(entity_cnt[b * 5 + 1]), 0), 8);
        const float* jk_b = joker + b * 120;
        for (int c = 0; c < n_j; ++c) {
            int kid = std::min(std::max((int)std::lrintf(jk_b[c * 15] * (float)W->n_keys), 0), W->n_keys);
            const float* e = W->vf_key_emb + kid * 8;
            for (int k = 0; k < 8; ++k) jemb[k] += e[k];
        }
        std::memcpy(dst + d_vff + 128, jemb, 8 * sizeof(float));
        neon_sparse_ln_row(dst, W->vf_ln_w, W->vf_ln_b, dst, d_vf, d_vf, W->vf_ln_eps, nullptr);
    }

    cblas_sgemm(CblasRowMajor, CblasNoTrans, CblasNoTrans,
                B, 128, d_vf, 1.0f, vf_in, d_vf, W->vf_lin1_w_T, 128, 0.0f, h_vf1, 128);
    if (vf_in != vf_in_stack) delete[] vf_in;

    for (int b = 0; b < B; ++b) {
        float* h = h_vf1 + b * 128;
        for (int j = 0; j < 128; j += 4) vst1q_f32(h + j, vaddq_f32(vld1q_f32(h + j), vld1q_f32(W->vf_lin1_b + j)));
    }
    silu_inplace(h_vf1, B * 128);

    cblas_sgemm(CblasRowMajor, CblasNoTrans, CblasNoTrans,
                B, 128, 128, 1.0f, h_vf1, 128, W->vf_lin2_w_T, 128, 0.0f, h_vf2, 128);
    for (int b = 0; b < B; ++b) {
        float* h = h_vf2 + b * 128;
        for (int j = 0; j < 128; j += 4) vst1q_f32(h + j, vaddq_f32(vld1q_f32(h + j), vld1q_f32(W->vf_lin2_b + j)));
    }
    silu_inplace(h_vf2, B * 128);

    for (int b = 0; b < B; ++b) {
        const float* h = h_vf2 + b * 128;
        float32x4_t acc = vdupq_n_f32(0.0f);
        for (int j = 0; j < 128; j += 4) acc = vfmaq_f32(acc, vld1q_f32(h + j), vld1q_f32(W->val_w + j));
        out_values[b] = W->val_b + vaddvq_f32(acc);
    }

    // 3. Action net: score [:436] only when !any_shop and no non-shop env has a legal action >= 436
    int need_full_act = 0;
    for (int b = 0; b < B && !need_full_act; ++b) {
        if (shop_mask[b]) continue;
        const uint8_t* mk = masks + (size_t)b * A_DIM;
        // NEON scan of masks[436..2304]
        int a = N_SLOTS;
        uint8x16_t acc = vdupq_n_u8(0);
        for (; a + 16 <= A_DIM; a += 16) acc = vorrq_u8(acc, vld1q_u8(mk + a));
        if (vmaxvq_u8(acc) != 0) { need_full_act = 1; break; }
        for (; a < A_DIM; ++a) if (mk[a]) { need_full_act = 1; break; }
    }
    int act_cols = need_full_act ? A_DIM : N_SLOTS;
    cblas_sgemm(CblasRowMajor, CblasNoTrans, CblasNoTrans,
                B, act_cols, 128, 1.0f, out_latent_pi, 128, W->act_w_T, A_DIM, 0.0f, out_logits, A_DIM);

    const float32x4_t vmw0 = vdupq_n_f32(W->menu_w[0]);
    const float32x4_t vmw1 = vdupq_n_f32(W->menu_w[1]);
    const float32x4_t vmw2 = vdupq_n_f32(W->menu_w[2]);
    const float32x4_t vmw3 = vdupq_n_f32(W->menu_w[3]);
    const float32x4_t vmw4 = vdupq_n_f32(W->menu_w[4]);

    for (int b = 0; b < B; ++b) {
        if (shop_mask[b]) continue; // Shop rows get overwritten with -1e8 + z_shop below
        float* lg = out_logits + (size_t)b * A_DIM;
        const float* p0 = m0 + (size_t)b * menu_stride;
        const float* p1 = m1 + (size_t)b * menu_stride;
        const float* p2 = m2 + (size_t)b * menu_stride;
        const float* p3 = m3 + (size_t)b * menu_stride;
        const float* p4 = m4 + (size_t)b * menu_stride;
        for (int s = 0; s < N_SLOTS; s += 4) {
            float32x4_t v = vaddq_f32(vld1q_f32(lg + s), vld1q_f32(W->act_b + s));
            v = vfmaq_f32(v, vmw0, vld1q_f32(p0 + s));
            v = vfmaq_f32(v, vmw1, vld1q_f32(p1 + s));
            v = vfmaq_f32(v, vmw2, vld1q_f32(p2 + s));
            v = vfmaq_f32(v, vmw3, vld1q_f32(p3 + s));
            v = vfmaq_f32(v, vmw4, vld1q_f32(p4 + s));
            vst1q_f32(lg + s, v);
        }
        for (int a = N_SLOTS; a < act_cols; a += 4) {
            vst1q_f32(lg + a, vaddq_f32(vld1q_f32(lg + a), vld1q_f32(W->act_b + a)));
        }
    }

    // 4. Slot head for hand-play decisions: NEON + AMX cblas_sgemm(pm_menu) + vvtanhf + cblas_sgemv(w2)
    int hand_b[MAX_CHUNK];
    int hand_lay[MAX_CHUNK];
    int n_hand = 0;
    for (int b = 0; b < B; ++b) {
        if (shop_mask[b]) continue;
        const float* g = global_obs + (size_t)b * 235;
        int h = std::min(std::max((int)std::lrintf(entity_cnt[b * 5 + 0]), 0), 8);
        int on = (g[1] > 0.5f)
            && (std::lrintf(g[15] * 15.0f) <= 8)
            && (h > 0)
            && (std::lrintf(v3_obs[(size_t)b * 185 + 184] * 16.0f) <= 8);
        if (on) {
            hand_b[n_hand] = b;
            hand_lay[n_hand] = h * 4 + (g[13] > 0.0f ? 2 : 0) + (g[14] > 0.0f ? 1 : 0);
            ++n_hand;
        }
    }

    if (n_hand > 0) {
        auto do_hand = [&](int hi) {
            int b = hand_b[hi];
            int lay = hand_lay[hi];
            int n_valid = std::min(W->lay_nslots[lay], N_SLOTS);
            if (n_valid <= 0) return;

            const float* hc_b = hand_card + (size_t)b * 120;
            int n_cards = std::min(std::max((int)std::lrintf(entity_cnt[b * 5 + 0]), 0), 8);

            // Pad hc_b to 9 rows x 16 floats (16th float = 0) so NEON 4x float32x4_t max runs branch-free!
            alignas(64) float hc_p16[9 * 16];
            for (int c = 0; c < 8; ++c) {
                std::memcpy(hc_p16 + c * 16, hc_b + c * 15, 15 * sizeof(float));
                hc_p16[c * 16 + 15] = 0.0f;
            }
            std::memset(hc_p16 + 8 * 16, 0, 16 * sizeof(float));

            alignas(64) float oh[8 * 17];
            alignas(64) float oh_sum[17];
            std::memset(oh, 0, sizeof(oh));
            std::memset(oh_sum, 0, sizeof(oh_sum));
            for (int c = 0; c < n_cards; ++c) {
                const float* row = hc_b + c * 15;
                int rank = (int)std::lrintf(row[0] * 14.0f);
                if (rank >= 2 && row[7] < 0.5f) {
                    int r_idx = std::min(std::max(rank - 2, 0), 12);
                    int s_idx = std::min(std::max((int)std::lrintf(row[1] * 3.0f), 0), 3);
                    oh[c * 17 + r_idx] = 1.0f;
                    oh[c * 17 + 13 + s_idx] = 1.0f;
                    oh_sum[r_idx] += 1.0f;
                    oh_sum[13 + s_idx] += 1.0f;
                }
            }

            alignas(64) float cp_b[8 * 64];
            cblas_sgemm(CblasRowMajor, CblasNoTrans, CblasTrans, 8, 64, 15, 1.0f, hc_b, 15, W->s_w_sum, 15, 0.0f, cp_b, 64);
            cblas_sgemm(CblasRowMajor, CblasNoTrans, CblasTrans, 8, 64, 17, 1.0f, oh, 17, W->s_w_smk, 17, 1.0f, cp_b, 64);

            alignas(64) float dp_b[64];
            const float* lpi = out_latent_pi + b * 128;
            cblas_sgemv(CblasRowMajor, CblasNoTrans, 64, 128, 1.0f, W->s_w_lat, 128, lpi, 1, 0.0f, dp_b, 1);
            cblas_sgemv(CblasRowMajor, CblasNoTrans, 64, 17, 1.0f, W->s_w_kept, 17, oh_sum, 1, 1.0f, dp_b, 1);

            alignas(64) float h_buf[N_SLOTS * 64];
            alignas(64) float pm_menu[N_SLOTS * 20];
            const float* lp_l = W->s_lay_proj + (size_t)lay * N_SLOTS * 64;
            const uint8_t* cidx_l = W->card_idx + (size_t)lay * N_SLOTS * 5;
            const uint8_t* ccnt_l = W->card_cnt + (size_t)lay * N_SLOTS;
            const float* p0 = m0 + (size_t)b * menu_stride;
            const float* p1 = m1 + (size_t)b * menu_stride;
            const float* p2 = m2 + (size_t)b * menu_stride;
            const float* p3 = m3 + (size_t)b * menu_stride;
            const float* p4 = m4 + (size_t)b * menu_stride;

            // Load dp_b (64 floats) into 16 NEON registers once!
            const float32x4_t dp00 = vld1q_f32(dp_b +  0), dp01 = vld1q_f32(dp_b +  4);
            const float32x4_t dp02 = vld1q_f32(dp_b +  8), dp03 = vld1q_f32(dp_b + 12);
            const float32x4_t dp04 = vld1q_f32(dp_b + 16), dp05 = vld1q_f32(dp_b + 20);
            const float32x4_t dp06 = vld1q_f32(dp_b + 24), dp07 = vld1q_f32(dp_b + 28);
            const float32x4_t dp08 = vld1q_f32(dp_b + 32), dp09 = vld1q_f32(dp_b + 36);
            const float32x4_t dp10 = vld1q_f32(dp_b + 40), dp11 = vld1q_f32(dp_b + 44);
            const float32x4_t dp12 = vld1q_f32(dp_b + 48), dp13 = vld1q_f32(dp_b + 52);
            const float32x4_t dp14 = vld1q_f32(dp_b + 56), dp15 = vld1q_f32(dp_b + 60);

            for (int s = 0; s < n_valid; ++s) {
                const int cnt = ccnt_l[s];
                const uint8_t* ci = cidx_l + s * 5;
                const int c0 = ci[0], c1 = ci[1], c2 = ci[2], c3 = ci[3], c4 = ci[4];

                // NEON branch-free max over all 5 indices (index 8 is zero-padded row -> matches slot_head exactly!)
                const float* r0 = hc_p16 + c0 * 16;
                const float* r1 = hc_p16 + c1 * 16;
                const float* r2 = hc_p16 + c2 * 16;
                const float* r3 = hc_p16 + c3 * 16;
                const float* r4 = hc_p16 + c4 * 16;
                float32x4_t m_a = vmaxq_f32(vmaxq_f32(vmaxq_f32(vld1q_f32(r0 + 0), vld1q_f32(r1 + 0)), vmaxq_f32(vld1q_f32(r2 + 0), vld1q_f32(r3 + 0))), vld1q_f32(r4 + 0));
                float32x4_t m_b = vmaxq_f32(vmaxq_f32(vmaxq_f32(vld1q_f32(r0 + 4), vld1q_f32(r1 + 4)), vmaxq_f32(vld1q_f32(r2 + 4), vld1q_f32(r3 + 4))), vld1q_f32(r4 + 4));
                float32x4_t m_c = vmaxq_f32(vmaxq_f32(vmaxq_f32(vld1q_f32(r0 + 8), vld1q_f32(r1 + 8)), vmaxq_f32(vld1q_f32(r2 + 8), vld1q_f32(r3 + 8))), vld1q_f32(r4 + 8));
                float32x4_t m_d = vmaxq_f32(vmaxq_f32(vmaxq_f32(vld1q_f32(r0 +12), vld1q_f32(r1 +12)), vmaxq_f32(vld1q_f32(r2 +12), vld1q_f32(r3 +12))), vld1q_f32(r4 +12));

                float* pmm = pm_menu + s * 20;
                vst1q_f32(pmm + 0, m_a);
                vst1q_f32(pmm + 4, m_b);
                vst1q_f32(pmm + 8, m_c);
                vst1q_f32(pmm + 12, m_d); // writes lane 15 too, immediately overwritten by p0[s] below
                pmm[15] = p0[s]; pmm[16] = p1[s]; pmm[17] = p2[s]; pmm[18] = p3[s]; pmm[19] = p4[s];

                // Accumulate dp_b + lay_proj[s] + sum_{m=0..cnt-1} cp_b[ci[m]] in 16 NEON regs (1 write to h_buf!)
                const float* lps = lp_l + s * 64;
                const float* cp0 = cp_b + c0 * 64;
                float32x4_t a00 = vaddq_f32(vaddq_f32(dp00, vld1q_f32(lps +  0)), vld1q_f32(cp0 +  0));
                float32x4_t a01 = vaddq_f32(vaddq_f32(dp01, vld1q_f32(lps +  4)), vld1q_f32(cp0 +  4));
                float32x4_t a02 = vaddq_f32(vaddq_f32(dp02, vld1q_f32(lps +  8)), vld1q_f32(cp0 +  8));
                float32x4_t a03 = vaddq_f32(vaddq_f32(dp03, vld1q_f32(lps + 12)), vld1q_f32(cp0 + 12));
                float32x4_t a04 = vaddq_f32(vaddq_f32(dp04, vld1q_f32(lps + 16)), vld1q_f32(cp0 + 16));
                float32x4_t a05 = vaddq_f32(vaddq_f32(dp05, vld1q_f32(lps + 20)), vld1q_f32(cp0 + 20));
                float32x4_t a06 = vaddq_f32(vaddq_f32(dp06, vld1q_f32(lps + 24)), vld1q_f32(cp0 + 24));
                float32x4_t a07 = vaddq_f32(vaddq_f32(dp07, vld1q_f32(lps + 28)), vld1q_f32(cp0 + 28));
                float32x4_t a08 = vaddq_f32(vaddq_f32(dp08, vld1q_f32(lps + 32)), vld1q_f32(cp0 + 32));
                float32x4_t a09 = vaddq_f32(vaddq_f32(dp09, vld1q_f32(lps + 36)), vld1q_f32(cp0 + 36));
                float32x4_t a10 = vaddq_f32(vaddq_f32(dp10, vld1q_f32(lps + 40)), vld1q_f32(cp0 + 40));
                float32x4_t a11 = vaddq_f32(vaddq_f32(dp11, vld1q_f32(lps + 44)), vld1q_f32(cp0 + 44));
                float32x4_t a12 = vaddq_f32(vaddq_f32(dp12, vld1q_f32(lps + 48)), vld1q_f32(cp0 + 48));
                float32x4_t a13 = vaddq_f32(vaddq_f32(dp13, vld1q_f32(lps + 52)), vld1q_f32(cp0 + 52));
                float32x4_t a14 = vaddq_f32(vaddq_f32(dp14, vld1q_f32(lps + 56)), vld1q_f32(cp0 + 56));
                float32x4_t a15 = vaddq_f32(vaddq_f32(dp15, vld1q_f32(lps + 60)), vld1q_f32(cp0 + 60));

                for (int m = 1; m < cnt; ++m) {
                    const float* cpm = cp_b + ci[m] * 64;
                    a00 = vaddq_f32(a00, vld1q_f32(cpm +  0)); a01 = vaddq_f32(a01, vld1q_f32(cpm +  4));
                    a02 = vaddq_f32(a02, vld1q_f32(cpm +  8)); a03 = vaddq_f32(a03, vld1q_f32(cpm + 12));
                    a04 = vaddq_f32(a04, vld1q_f32(cpm + 16)); a05 = vaddq_f32(a05, vld1q_f32(cpm + 20));
                    a06 = vaddq_f32(a06, vld1q_f32(cpm + 24)); a07 = vaddq_f32(a07, vld1q_f32(cpm + 28));
                    a08 = vaddq_f32(a08, vld1q_f32(cpm + 32)); a09 = vaddq_f32(a09, vld1q_f32(cpm + 36));
                    a10 = vaddq_f32(a10, vld1q_f32(cpm + 40)); a11 = vaddq_f32(a11, vld1q_f32(cpm + 44));
                    a12 = vaddq_f32(a12, vld1q_f32(cpm + 48)); a13 = vaddq_f32(a13, vld1q_f32(cpm + 52));
                    a14 = vaddq_f32(a14, vld1q_f32(cpm + 56)); a15 = vaddq_f32(a15, vld1q_f32(cpm + 60));
                }
                float* hs = h_buf + s * 64;
                vst1q_f32(hs +  0, a00); vst1q_f32(hs +  4, a01); vst1q_f32(hs +  8, a02); vst1q_f32(hs + 12, a03);
                vst1q_f32(hs + 16, a04); vst1q_f32(hs + 20, a05); vst1q_f32(hs + 24, a06); vst1q_f32(hs + 28, a07);
                vst1q_f32(hs + 32, a08); vst1q_f32(hs + 36, a09); vst1q_f32(hs + 40, a10); vst1q_f32(hs + 44, a11);
                vst1q_f32(hs + 48, a12); vst1q_f32(hs + 52, a13); vst1q_f32(hs + 56, a14); vst1q_f32(hs + 60, a15);
            }

            // ONE Apple AMX GEMM adds pm(15) @ w_max.T + menu(5) @ w_menu.T directly into h_buf!
            cblas_sgemm(CblasRowMajor, CblasNoTrans, CblasNoTrans,
                        n_valid, 64, 20, 1.0f, pm_menu, 20, W->s_w_pm_menu_T, 64, 1.0f, h_buf, 64);

            int total_elems = n_valid * 64;
            vvtanhf(h_buf, h_buf, &total_elems);

            alignas(64) float slot_out[N_SLOTS];
            cblas_sgemv(CblasRowMajor, CblasNoTrans, n_valid, 64, 1.0f, h_buf, 64, W->s_w2, 1, 0.0f, slot_out, 1);
            float* lg = out_logits + (size_t)b * A_DIM;
            const float sb2 = W->s_b2;
            const float32x4_t vsb2 = vdupq_n_f32(sb2);
            int s = 0;
            for (; s + 4 <= n_valid; s += 4) {
                vst1q_f32(lg + s, vaddq_f32(vld1q_f32(lg + s), vaddq_f32(vld1q_f32(slot_out + s), vsb2)));
            }
            for (; s < n_valid; ++s) lg[s] += slot_out[s] + sb2;
        };

        if (use_gcd && n_hand > 1) {
            dispatch_apply((size_t)n_hand, dispatch_get_global_queue(QOS_CLASS_USER_INTERACTIVE, 0), ^(size_t idx) {
                do_hand((int)idx);
            });
        } else {
            for (int hi = 0; hi < n_hand; ++hi) do_hand(hi);
        }
    }

    // 5. Shop head directly in C++ for any env in shop/pack_opening phase!
    if (any_shop) {
        std::vector<float> x_pi_row;
        std::vector<float> h1_sh;
        std::vector<float> h2_sh;
        std::vector<float> z_sh;
        for (int b = 0; b < B; ++b) {
            if (!shop_mask[b]) continue;
            float* lg = out_logits + (size_t)b * A_DIM;
            const float32x4_t vneg = vdupq_n_f32(-1e8f);
            for (int a = 0; a < A_DIM; a += 4) vst1q_f32(lg + a, vneg);

            int nr = (int)shop_rows_b[b].act_idx.size();
            if (nr == 0) continue;

            // Build shop_context(b): [latent_pi(128), global(235), joker(120), consumable(28), pooled_joker(8), off_tot(16), off_top(16)]
            alignas(64) float ctx_in[640];
            int off = 0;
            std::memcpy(ctx_in + off, out_latent_pi + b * 128, 128 * sizeof(float)); off += 128;
            std::memcpy(ctx_in + off, global_obs + (size_t)b * 235, 235 * sizeof(float)); off += 235;
            std::memcpy(ctx_in + off, joker + (size_t)b * 120, 120 * sizeof(float)); off += 120;
            std::memcpy(ctx_in + off, consumable + (size_t)b * W->consumable_dim, (size_t)W->consumable_dim * sizeof(float)); off += W->consumable_dim;

            float pj[8] = {0, 0, 0, 0, 0, 0, 0, 0};
            int n_j = std::min(std::max((int)std::lrintf(entity_cnt[b * 5 + 1]), 0), 8);
            const float* jk_b = joker + (size_t)b * 120;
            for (int c = 0; c < n_j; ++c) {
                int kid = std::min(std::max((int)std::lrintf(jk_b[c * 15] * (float)W->n_keys), 0), W->n_keys);
                const float* e = W->pi_key_emb + kid * 8;
                for (int k = 0; k < 8; ++k) pj[k] += e[k];
            }
            std::memcpy(ctx_in + off, pj, 8 * sizeof(float)); off += 8;

            // offer_pool: up to shop_item_n valid offers
            float off_tot[16] = {0};
            float off_top[16] = {0};
            int n_it = std::min(std::max((int)std::lrintf(entity_cnt[b * 5 + 3]), 0), W->shop_item_n);
            if (n_it > 0) {
                const int it_w = W->shop_item_w;
                const int offer_in_w = 8 + (it_w - 1);
                alignas(64) float o_in[16 * 32];
                alignas(64) float o_out[16 * 16];
                const float* it_b = shop_item + (size_t)b * W->shop_item_n * it_w;
                for (int i = 0; i < n_it; ++i) {
                    const float* row_it = it_b + i * it_w;
                    int kid = std::min(std::max((int)std::lrintf(row_it[0] * (float)W->n_keys), 0), W->n_keys);
                    std::memcpy(o_in + i * offer_in_w, W->pi_key_emb + kid * 8, 8 * sizeof(float));
                    std::memcpy(o_in + i * offer_in_w + 8, row_it + 1, (size_t)(it_w - 1) * sizeof(float));
                }
                cblas_sgemm(CblasRowMajor, CblasNoTrans, CblasTrans, n_it, 16, offer_in_w, 1.0f,
                            o_in, offer_in_w, W->shop_offer_w, offer_in_w, 0.0f, o_out, 16);
                for (int i = 0; i < n_it; ++i) {
                    for (int j = 0; j < 16; ++j) o_out[i * 16 + j] += W->shop_offer_b[j];
                }
                int n_oe = n_it * 16;
                vvtanhf(o_out, o_out, &n_oe);
                std::memcpy(off_tot, o_out, 16 * sizeof(float));
                std::memcpy(off_top, o_out, 16 * sizeof(float));
                for (int i = 1; i < n_it; ++i) {
                    for (int j = 0; j < 16; ++j) {
                        float v = o_out[i * 16 + j];
                        off_tot[j] += v;
                        if (v > off_top[j]) off_top[j] = v;
                    }
                }
            }
            std::memcpy(ctx_in + off, off_tot, 16 * sizeof(float)); off += 16;
            std::memcpy(ctx_in + off, off_top, 16 * sizeof(float)); off += 16;

            alignas(64) float ctx_proj[64];
            cblas_sgemv(CblasRowMajor, CblasNoTrans, 64, W->shop_ctx_dim, 1.0f,
                        W->shop_ctx_w, W->shop_ctx_dim, ctx_in, 1, 0.0f, ctx_proj, 1);

            x_pi_row.resize((size_t)nr * ROW_IN_W);
            for (int r = 0; r < nr; ++r) {
                float* dst = x_pi_row.data() + (size_t)r * ROW_IN_W;
                std::memcpy(dst, shop_rows_b[b].base_107.data() + (size_t)r * (ROW_W - 1), (ROW_W - 1) * sizeof(float));
                std::memcpy(dst + (ROW_W - 1), W->pi_key_emb + (size_t)shop_rows_b[b].key_ids[r] * 8, 8 * sizeof(float));
            }
            h1_sh.resize((size_t)nr * 64);
            cblas_sgemm(CblasRowMajor, CblasNoTrans, CblasTrans, nr, 64, ROW_IN_W, 1.0f,
                        x_pi_row.data(), ROW_IN_W, W->shop_row_w, ROW_IN_W, 0.0f, h1_sh.data(), 64);
            for (int r = 0; r < nr; ++r) {
                float* hr = h1_sh.data() + (size_t)r * 64;
                for (int j = 0; j < 64; j += 4) {
                    float32x4_t v = vaddq_f32(vld1q_f32(hr + j), vaddq_f32(vld1q_f32(W->shop_row_b + j), vld1q_f32(ctx_proj + j)));
                    vst1q_f32(hr + j, v);
                }
            }
            int n64 = nr * 64;
            vvtanhf(h1_sh.data(), h1_sh.data(), &n64);

            h2_sh.resize((size_t)nr * 64);
            cblas_sgemm(CblasRowMajor, CblasNoTrans, CblasTrans, nr, 64, 64, 1.0f,
                        h1_sh.data(), 64, W->shop_mid_w, 64, 0.0f, h2_sh.data(), 64);
            for (int r = 0; r < nr; ++r) {
                float* hr = h2_sh.data() + (size_t)r * 64;
                for (int j = 0; j < 64; j += 4) {
                    vst1q_f32(hr + j, vaddq_f32(vld1q_f32(hr + j), vld1q_f32(W->shop_mid_b + j)));
                }
            }
            vvtanhf(h2_sh.data(), h2_sh.data(), &n64);

            z_sh.resize((size_t)nr);
            cblas_sgemv(CblasRowMajor, CblasNoTrans, nr, 64, 1.0f, h2_sh.data(), 64, W->shop_out_w, 1, 0.0f, z_sh.data(), 1);
            const float ob = W->shop_out_b;
            for (int r = 0; r < nr; ++r) {
                lg[shop_rows_b[b].act_idx[r]] = z_sh[r] + ob;
            }
        }
    }

    // 6. Always sample directly inside C++ using caller-provided PyTorch RNG uniforms u_rand[0..B-1]
    {
        int legal_idx[A_DIM];
        float legal_val[A_DIM];
        float legal_exp[A_DIM];
        for (int b = 0; b < B; ++b) {
            int scan_lim = (shop_mask[b] || need_full_act) ? A_DIM : N_SLOTS;
            const float* lg = out_logits + (size_t)b * A_DIM;
            const uint8_t* mk = masks + (size_t)b * A_DIM;
            int n_leg = 0;
            float max_l = -1e30f;
            for (int a = 0; a < scan_lim; ++a) {
                if (mk[a]) {
                    float v = lg[a];
                    legal_idx[n_leg] = a;
                    legal_val[n_leg] = v;
                    if (v > max_l) max_l = v;
                    ++n_leg;
                }
            }
            if (n_leg <= 1) {
                out_actions[b] = n_leg == 1 ? (int64_t)legal_idx[0] : 0;
                out_log_probs[b] = n_leg == 1 ? 0.0f : -std::log((float)A_DIM);
                continue;
            }
            for (int i = 0; i < n_leg; ++i) legal_val[i] -= max_l;
            vvexpf(legal_exp, legal_val, &n_leg);
            double sum_e = 0.0;
            for (int i = 0; i < n_leg; ++i) sum_e += (double)legal_exp[i];
            double target = (double)u_rand[b] * sum_e;
            double cdf = 0.0;
            int chosen = n_leg - 1;
            for (int i = 0; i < n_leg; ++i) {
                cdf += (double)legal_exp[i];
                if (cdf > target) { chosen = i; break; }
            }
            out_actions[b] = (int64_t)legal_idx[chosen];
            out_log_probs[b] = legal_val[chosen] - (float)std::log(sum_e);
        }
    }
}

extern "C" void rollout_forward_amx(
    const ActorWeights* __restrict__ W,
    int B,
    const float* __restrict__ x_pi_act,
    const float* __restrict__ vf_flat,
    const float* __restrict__ joker,
    const float* __restrict__ entity_cnt,
    const float* __restrict__ hand_card,
    const float* __restrict__ m0, const float* __restrict__ m1, const float* __restrict__ m2,
    const float* __restrict__ m3, const float* __restrict__ m4, int menu_stride,
    const float* __restrict__ global_obs,
    const float* __restrict__ v3_obs,
    const float* __restrict__ shop_base,
    const float* __restrict__ shop_cards,
    const float* __restrict__ shop_refs,
    const float* __restrict__ shop_item,
    const float* __restrict__ consumable,
    const uint8_t* __restrict__ masks,
    const float* __restrict__ u_rand,
    int use_gcd,
    float* __restrict__ out_values,
    float* __restrict__ out_latent_pi,
    float* __restrict__ out_logits,
    int64_t* __restrict__ out_actions,
    float* __restrict__ out_log_probs
) {
    if (B <= 0) return;
    for (int off = 0; off < B; off += MAX_CHUNK) {
        int cb = std::min(MAX_CHUNK, B - off);
        rollout_forward_amx_chunk(
            W, cb,
            x_pi_act + (size_t)off * W->d_pi_act,
            vf_flat + (size_t)off * W->d_vf_flat,
            joker + (size_t)off * 120,
            entity_cnt + (size_t)off * 5,
            hand_card + (size_t)off * 120,
            m0 + (size_t)off * menu_stride,
            m1 + (size_t)off * menu_stride,
            m2 + (size_t)off * menu_stride,
            m3 + (size_t)off * menu_stride,
            m4 + (size_t)off * menu_stride,
            menu_stride,
            global_obs + (size_t)off * 235,
            v3_obs + (size_t)off * 185,
            shop_base ? (shop_base + (size_t)off * W->shop_base_n * W->shop_base_w) : nullptr,
            shop_cards ? (shop_cards + (size_t)off * W->shop_cards_n * W->shop_cards_w) : nullptr,
            shop_refs ? (shop_refs + (size_t)off * A_DIM * 4) : nullptr,
            shop_item ? (shop_item + (size_t)off * W->shop_item_n * W->shop_item_w) : nullptr,
            consumable ? (consumable + (size_t)off * W->consumable_dim) : nullptr,
            masks + (size_t)off * A_DIM,
            u_rand + off,
            use_gcd,
            out_values + off,
            out_latent_pi + (size_t)off * 128,
            out_logits + (size_t)off * A_DIM,
            out_actions + off,
            out_log_probs + off
        );
    }
}

extern "C" void masked_sample_only(
    int B,
    const float* __restrict__ logits,
    const uint8_t* __restrict__ masks,
    const float* __restrict__ u_rand,
    int64_t* __restrict__ out_actions,
    float* __restrict__ out_log_probs
) {
    if (B <= 0) return;
    int legal_idx[A_DIM];
    float legal_val[A_DIM];
    float legal_exp[A_DIM];
    for (int b = 0; b < B; ++b) {
        const float* lg = logits + (size_t)b * A_DIM;
        const uint8_t* mk = masks + (size_t)b * A_DIM;
        int n_leg = 0;
        float max_l = -1e30f;
        for (int a = 0; a < A_DIM; ++a) {
            if (mk[a]) {
                float v = lg[a];
                legal_idx[n_leg] = a;
                legal_val[n_leg] = v;
                if (v > max_l) max_l = v;
                ++n_leg;
            }
        }
        if (n_leg <= 1) {
            out_actions[b] = n_leg == 1 ? (int64_t)legal_idx[0] : 0;
            out_log_probs[b] = n_leg == 1 ? 0.0f : -std::log((float)A_DIM);
            continue;
        }
        for (int i = 0; i < n_leg; ++i) legal_val[i] -= max_l;
        vvexpf(legal_exp, legal_val, &n_leg);
        double sum_e = 0.0;
        for (int i = 0; i < n_leg; ++i) sum_e += (double)legal_exp[i];
        double target = (double)u_rand[b] * sum_e;
        double cdf = 0.0;
        int chosen = n_leg - 1;
        for (int i = 0; i < n_leg; ++i) {
            cdf += (double)legal_exp[i];
            if (cdf > target) { chosen = i; break; }
        }
        out_actions[b] = (int64_t)legal_idx[chosen];
        out_log_probs[b] = legal_val[chosen] - (float)std::log(sum_e);
    }
}

// 16-wide ARM NEON exact float32 -> uint8 conversion (rejects <0, >255, non-integer, NaN, Inf).
extern "C" int float_to_u8_exact(const float* __restrict__ src, uint8_t* __restrict__ dst, int64_t n) {
    const float32x4_t vzero = vdupq_n_f32(0.0f);
    const float32x4_t v255 = vdupq_n_f32(255.0f);
    int64_t i = 0;
    for (; i + 16 <= n; i += 16) {
        float32x4_t f0 = vld1q_f32(src + i + 0);
        float32x4_t f1 = vld1q_f32(src + i + 4);
        float32x4_t f2 = vld1q_f32(src + i + 8);
        float32x4_t f3 = vld1q_f32(src + i + 12);

        uint32x4_t u0 = vcvtq_u32_f32(f0);
        uint32x4_t u1 = vcvtq_u32_f32(f1);
        uint32x4_t u2 = vcvtq_u32_f32(f2);
        uint32x4_t u3 = vcvtq_u32_f32(f3);

        uint32x4_t ok0 = vandq_u32(vandq_u32(vcgeq_f32(f0, vzero), vcleq_f32(f0, v255)), vceqq_f32(vcvtq_f32_u32(u0), f0));
        uint32x4_t ok1 = vandq_u32(vandq_u32(vcgeq_f32(f1, vzero), vcleq_f32(f1, v255)), vceqq_f32(vcvtq_f32_u32(u1), f1));
        uint32x4_t ok2 = vandq_u32(vandq_u32(vcgeq_f32(f2, vzero), vcleq_f32(f2, v255)), vceqq_f32(vcvtq_f32_u32(u2), f2));
        uint32x4_t ok3 = vandq_u32(vandq_u32(vcgeq_f32(f3, vzero), vcleq_f32(f3, v255)), vceqq_f32(vcvtq_f32_u32(u3), f3));

        uint32x4_t ok_all = vandq_u32(vandq_u32(ok0, ok1), vandq_u32(ok2, ok3));
        if (vminvq_u32(ok_all) != 0xFFFFFFFFu) return 0;

        uint16x8_t q01 = vcombine_u16(vqmovn_u32(u0), vqmovn_u32(u1));
        uint16x8_t q23 = vcombine_u16(vqmovn_u32(u2), vqmovn_u32(u3));
        vst1q_u8(dst + i, vcombine_u8(vqmovn_u16(q01), vqmovn_u16(q23)));
    }
    for (; i < n; ++i) {
        float v = src[i];
        if (!(v >= 0.0f && v <= 255.0f)) return 0;
        uint8_t u = (uint8_t)v;
        if ((float)u != v) return 0;
        dst[i] = u;
    }
    return 1;
}

// 16-wide ARM NEON zero check across trailing menu columns [prefix..stride) for all 5 menu arrays.
extern "C" int check_menu_tails_zero(
    int B, int prefix, int stride,
    const float* __restrict__ m0, const float* __restrict__ m1, const float* __restrict__ m2,
    const float* __restrict__ m3, const float* __restrict__ m4
) {
    if (stride <= prefix) return 1;
    const float* ptrs[5] = {m0, m1, m2, m3, m4};
    const uint32x4_t vabs_mask = vdupq_n_u32(0x7FFFFFFFu);
    const int tail = stride - prefix;
    for (int k = 0; k < 5; ++k) {
        const float* base = ptrs[k];
        for (int b = 0; b < B; ++b) {
            const float* fp = base + (size_t)b * stride + prefix;
            uint32x4_t acc0 = vdupq_n_u32(0);
            uint32x4_t acc1 = vdupq_n_u32(0);
            int i = 0;
            for (; i + 8 <= tail; i += 8) {
                uint32x4_t u0 = vreinterpretq_u32_f32(vld1q_f32(fp + i));
                uint32x4_t u1 = vreinterpretq_u32_f32(vld1q_f32(fp + i + 4));
                acc0 = vorrq_u32(acc0, vandq_u32(u0, vabs_mask));
                acc1 = vorrq_u32(acc1, vandq_u32(u1, vabs_mask));
            }
            if (vmaxvq_u32(vorrq_u32(acc0, acc1)) != 0u) return 0;
            for (; i < tail; ++i) {
                uint32_t bits = 0;
                std::memcpy(&bits, fp + i, sizeof(bits));
                if ((bits & 0x7FFFFFFFu) != 0u) return 0;
            }
        }
    }
    return 1;
}

// Pack multiple observation slices (each (B, src_stride) -> dst[:, dst_off : dst_off + copy_w]) in one C++ call.
extern "C" void pack_obs_slices(
    int B,
    int n_slices,
    const uint64_t* __restrict__ src_ptrs,
    const int* __restrict__ src_strides,
    const int* __restrict__ dst_offs,
    const int* __restrict__ copy_ws,
    float* __restrict__ dst,
    int dst_stride
) {
    for (int s = 0; s < n_slices; ++s) {
        const float* sp = reinterpret_cast<const float*>(src_ptrs[s]);
        int ss = src_strides[s];
        int doff = dst_offs[s];
        int cw = copy_ws[s];
        size_t nbytes = (size_t)cw * sizeof(float);
        for (int b = 0; b < B; ++b) {
            std::memcpy(dst + (size_t)b * dst_stride + doff, sp + (size_t)b * ss, nbytes);
        }
    }
}

// Copy plain obs keys + menu prefix keys + action_masks (normalized to 0/1 bool) into V3RolloutBuffer in one C++ call.
extern "C" void buf_copy_obs_and_masks(
    int B,
    int n_plain,
    const uint64_t* __restrict__ plain_srcs,
    const uint64_t* __restrict__ plain_dsts,
    const int64_t* __restrict__ plain_bytes,
    int n_menu,
    const uint64_t* __restrict__ menu_srcs,
    const uint64_t* __restrict__ menu_dsts,
    int menu_prefix,
    int menu_src_stride,
    const uint8_t* __restrict__ masks_src,
    uint8_t* __restrict__ masks_dst,
    int64_t masks_len
) {
    for (int k = 0; k < n_plain; ++k) {
        std::memcpy(reinterpret_cast<void*>(plain_dsts[k]), reinterpret_cast<const void*>(plain_srcs[k]), (size_t)plain_bytes[k]);
    }
    size_t mbytes = (size_t)menu_prefix * sizeof(float);
    for (int k = 0; k < n_menu; ++k) {
        const float* sp = reinterpret_cast<const float*>(menu_srcs[k]);
        float* dp = reinterpret_cast<float*>(menu_dsts[k]);
        for (int b = 0; b < B; ++b) {
            std::memcpy(dp + (size_t)b * menu_prefix, sp + (size_t)b * menu_src_stride, mbytes);
        }
    }
    if (masks_src && masks_dst && masks_len > 0) {
        const uint8x16_t vone = vdupq_n_u8(1);
        int64_t i = 0;
        for (; i + 16 <= masks_len; i += 16) {
            uint8x16_t v = vld1q_u8(masks_src + i);
            vst1q_u8(masks_dst + i, vandq_u8(vtstq_u8(v, v), vone));
        }
        for (; i < masks_len; ++i) masks_dst[i] = masks_src[i] ? 1 : 0;
    }
}
