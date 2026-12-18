// Apple Silicon (M5 Pro) exact-float32 AMX + Accelerate + GCD rollout actor for V3Policy.
//
// Compiled on demand by scripts/v3_amx.py into ~/.cache/balatro_rl/v3_amx_<sha256>.dylib with:
//   clang++ -O3 -mcpu=native -ffp-contract=fast -shared -fPIC -DACCELERATE_NEW_LAPACK -framework Accelerate
//
// Exact float32 contract:
// - Actor trunk: sparse LayerNorm(d_pi) -> Linear(d_pi_act, 128) -> SiLU -> Linear(128, 128) -> SiLU.
// - Critic trunk: [vf_flat, sh_tot, sh_top, held_joker_emb] -> LayerNorm(d_vf) -> 128 -> SiLU -> 128 -> SiLU -> 1.
// - Action logits: action_net ([:436] fast path when !any_shop and no legal action >= 436, else 2304) + menu_436 @ menu_w.
// - Slot head: exact pre-projected Linear(200, 64) -> Tanh (Accelerate vvtanhf) -> Linear(64, 1) on hand-play rows,
//   optionally parallelized across disjoint hand rows via Grand Central Dispatch (0 shared writes -> bit-deterministic).
// - Masked sampling: exact legal-only softmax + CDF driven by caller-provided PyTorch CPU RNG uniforms `u_rand`.
// - Chunks any batch size B >= 1 into blocks of <= 16 so stack buffers can never overflow.

#include <Accelerate/Accelerate.h>
#include <dispatch/dispatch.h>
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>

struct ActorWeights {
    int d_pi;        // 12439
    int d_pi_act;    // 3099
    int d_vf;        // 1055
    int d_vf_flat;   // 895
    int n_actions;   // 2304
    int n_keys;      // 299 (NUM_CENTER_KEYS)
    float pi_ln_eps;
    float vf_ln_eps;

    // Actor trunk (pre-folded active/zero)
    const float* pi_ln_w_act;   // (d_pi_act,)
    const float* pi_ln_b_act;   // (d_pi_act,)
    const float* pi_lin1_w_act; // (128, d_pi_act) row-major
    const float* pi_lin1_b_eff; // (128,) = lin1.bias + W_zero @ ln_b_zero
    const float* pi_wz_gamma;   // (128,) = W_zero @ ln_w_zero
    const float* pi_lin2_w;     // (128, 128)
    const float* pi_lin2_b;     // (128,)

    // Critic trunk
    const float* vf_key_emb;    // (n_keys + 1, 8)
    const float* vf_ln_w;       // (d_vf,)
    const float* vf_ln_b;       // (d_vf,)
    const float* vf_lin1_w;     // (128, d_vf)
    const float* vf_lin1_b;     // (128,)
    const float* vf_lin2_w;     // (128, 128)
    const float* vf_lin2_b;     // (128,)
    const float* val_w;         // (128,)
    float        val_b;

    // Action net + menu
    const float* act_w;         // (2304, 128) row-major
    const float* act_b;         // (2304,)
    const float* menu_w;        // (5,)

    // Slot head (pre-sliced & transposed)
    const float* s_w_sum;       // (64, 15)
    const float* s_w_max_T;     // (15, 64)
    const float* s_w_smk;       // (64, 17) = w_sel - w_kept
    const float* s_w_kept;      // (64, 17)
    const float* s_w_menu_T;    // (5, 64)
    const float* s_w_lat;       // (64, 128)
    const float* s_lay_proj;    // (36, 436, 64)
    const float* s_w2;          // (64,)
    float        s_b2;

    // Static slot tables
    const uint8_t* card_idx;    // (36, 436, 5)
    const uint8_t* card_cnt;    // (36, 436)
    const int32_t* lay_nslots;  // (36,)
};

static constexpr int MAX_CHUNK = 16;
static constexpr int N_SLOTS = 436;
static constexpr int A_DIM = 2304;

static inline void silu_inplace(float* x, int n) {
    // Exact SiLU using Accelerate vvexpf: x / (1 + exp(-x)); n <= MAX_CHUNK * 128 = 2048.
    alignas(64) float neg[MAX_CHUNK * 128];
    for (int i = 0; i < n; ++i) neg[i] = -x[i];
    vvexpf(neg, neg, &n);
    for (int i = 0; i < n; ++i) x[i] = x[i] / (1.0f + neg[i]);
}

static void rollout_forward_amx_chunk(
    const ActorWeights* __restrict__ W,
    int B,
    const float* __restrict__ x_pi_act,    // (B, d_pi_act)
    const float* __restrict__ vf_flat,     // (B, d_vf_flat)
    const float* __restrict__ sh_tot,      // (B, 64) or nullptr (zeros)
    const float* __restrict__ sh_top,      // (B, 64) or nullptr (zeros)
    const float* __restrict__ joker,       // (B, 8, 15)
    const float* __restrict__ entity_cnt,  // (B, 5)
    const float* __restrict__ hand_card,   // (B, 8, 15)
    const float* __restrict__ m0, const float* __restrict__ m1, const float* __restrict__ m2,
    const float* __restrict__ m3, const float* __restrict__ m4, int menu_stride,
    const float* __restrict__ global_obs,  // (B, 235)
    const float* __restrict__ v3_obs,      // (B, 185)
    const uint8_t* __restrict__ masks,     // (B, 2304)
    const float* __restrict__ u_rand,      // (B,)
    int any_shop,
    int use_gcd,
    float* __restrict__ out_values,        // (B,)
    float* __restrict__ out_latent_pi,     // (B, 128)
    float* __restrict__ out_logits,        // (B, 2304)
    int64_t* __restrict__ out_actions,     // (B,)
    float* __restrict__ out_log_probs      // (B,)
) {
    // 1. Actor trunk: Exact sparse LayerNorm(d_pi) -> Linear(d_pi_act, 128) -> SiLU -> Linear(128, 128) -> SiLU
    const int D = W->d_pi;
    const int D_act = W->d_pi_act;
    const int D_zero = D - D_act;
    const float inv_D = 1.0f / (float)D;

    alignas(64) float y_act_stack[MAX_CHUNK * 4096];
    float* y_act = (D_act <= 4096) ? y_act_stack : new float[(size_t)B * (size_t)D_act];
    alignas(64) float z_scale[MAX_CHUNK];
    alignas(64) float h_pi[MAX_CHUNK * 128];

    for (int b = 0; b < B; ++b) {
        const float* x = x_pi_act + (size_t)b * D_act;
        double sum = 0.0;
        for (int i = 0; i < D_act; ++i) sum += (double)x[i];
        float mean = (float)(sum * inv_D);
        double var_acc = (double)D_zero * (double)mean * (double)mean;
        for (int i = 0; i < D_act; ++i) {
            double d = (double)x[i] - (double)mean;
            var_acc += d * d;
        }
        float rstd = 1.0f / std::sqrt((float)(var_acc * inv_D) + W->pi_ln_eps);
        z_scale[b] = -mean * rstd;
        float* y = y_act + (size_t)b * D_act;
        const float* lw = W->pi_ln_w_act;
        const float* lb = W->pi_ln_b_act;
        for (int i = 0; i < D_act; ++i) {
            y[i] = (x[i] - mean) * rstd * lw[i] + lb[i];
        }
    }

    cblas_sgemm(CblasRowMajor, CblasNoTrans, CblasTrans,
                B, 128, D_act, 1.0f, y_act, D_act, W->pi_lin1_w_act, D_act, 0.0f, h_pi, 128);
    if (y_act != y_act_stack) delete[] y_act;

    for (int b = 0; b < B; ++b) {
        float zs = z_scale[b];
        float* h = h_pi + b * 128;
        for (int j = 0; j < 128; ++j) h[j] += W->pi_lin1_b_eff[j] + zs * W->pi_wz_gamma[j];
    }
    silu_inplace(h_pi, B * 128);

    cblas_sgemm(CblasRowMajor, CblasNoTrans, CblasTrans,
                B, 128, 128, 1.0f, h_pi, 128, W->pi_lin2_w, 128, 0.0f, out_latent_pi, 128);
    for (int b = 0; b < B; ++b) {
        float* lp = out_latent_pi + b * 128;
        for (int j = 0; j < 128; ++j) lp[j] += W->pi_lin2_b[j];
    }
    silu_inplace(out_latent_pi, B * 128);

    // 2. Critic trunk: [vf_flat, sh_tot(64), sh_top(64), held_joker_emb(8)] -> LN -> 128 -> SiLU -> 128 -> SiLU -> 1
    const int d_vf = W->d_vf;
    const int d_vff = W->d_vf_flat;
    const float inv_dvf = 1.0f / (float)d_vf;

    alignas(64) float vf_in_stack[MAX_CHUNK * 2048];
    float* vf_in = (d_vf <= 2048) ? vf_in_stack : new float[(size_t)B * (size_t)d_vf];
    alignas(64) float h_vf1[MAX_CHUNK * 128];
    alignas(64) float h_vf2[MAX_CHUNK * 128];

    for (int b = 0; b < B; ++b) {
        float* dst = vf_in + (size_t)b * d_vf;
        std::memcpy(dst, vf_flat + (size_t)b * d_vff, (size_t)d_vff * sizeof(float));
        if (sh_tot && sh_top) {
            std::memcpy(dst + d_vff, sh_tot + b * 64, 64 * sizeof(float));
            std::memcpy(dst + d_vff + 64, sh_top + b * 64, 64 * sizeof(float));
        } else {
            std::memset(dst + d_vff, 0, 128 * sizeof(float));
        }
        float jemb[8] = {0, 0, 0, 0, 0, 0, 0, 0};
        int n_j = (int)std::lrintf(entity_cnt[b * 5 + 1]);
        if (n_j < 0) n_j = 0;
        if (n_j > 8) n_j = 8;
        const float* jk_b = joker + b * 120;
        for (int c = 0; c < n_j; ++c) {
            int kid = (int)std::lrintf(jk_b[c * 15] * (float)W->n_keys);
            if (kid < 0) kid = 0;
            if (kid > W->n_keys) kid = W->n_keys;
            const float* e = W->vf_key_emb + kid * 8;
            for (int k = 0; k < 8; ++k) jemb[k] += e[k];
        }
        std::memcpy(dst + d_vff + 128, jemb, 8 * sizeof(float));

        double sum = 0.0;
        for (int i = 0; i < d_vf; ++i) sum += (double)dst[i];
        float mean = (float)(sum * inv_dvf);
        double va = 0.0;
        for (int i = 0; i < d_vf; ++i) {
            double d = (double)dst[i] - (double)mean;
            va += d * d;
        }
        float rstd = 1.0f / std::sqrt((float)(va * inv_dvf) + W->vf_ln_eps);
        for (int i = 0; i < d_vf; ++i) {
            dst[i] = (dst[i] - mean) * rstd * W->vf_ln_w[i] + W->vf_ln_b[i];
        }
    }

    cblas_sgemm(CblasRowMajor, CblasNoTrans, CblasTrans,
                B, 128, d_vf, 1.0f, vf_in, d_vf, W->vf_lin1_w, d_vf, 0.0f, h_vf1, 128);
    if (vf_in != vf_in_stack) delete[] vf_in;

    for (int b = 0; b < B; ++b) {
        float* h = h_vf1 + b * 128;
        for (int j = 0; j < 128; ++j) h[j] += W->vf_lin1_b[j];
    }
    silu_inplace(h_vf1, B * 128);

    cblas_sgemm(CblasRowMajor, CblasNoTrans, CblasTrans,
                B, 128, 128, 1.0f, h_vf1, 128, W->vf_lin2_w, 128, 0.0f, h_vf2, 128);
    for (int b = 0; b < B; ++b) {
        float* h = h_vf2 + b * 128;
        for (int j = 0; j < 128; ++j) h[j] += W->vf_lin2_b[j];
    }
    silu_inplace(h_vf2, B * 128);

    for (int b = 0; b < B; ++b) {
        const float* h = h_vf2 + b * 128;
        float acc = W->val_b;
        for (int j = 0; j < 128; ++j) acc += h[j] * W->val_w[j];
        out_values[b] = acc;
    }

    // 3. Action net: score [:436] only when !any_shop and no legal action >= 436; else full 2304
    int need_full_act = any_shop;
    if (!need_full_act) {
        for (int b = 0; b < B && !need_full_act; ++b) {
            const uint8_t* mk = masks + (size_t)b * A_DIM;
            for (int a = N_SLOTS; a < A_DIM; ++a) {
                if (mk[a]) { need_full_act = 1; break; }
            }
        }
    }
    int act_cols = need_full_act ? A_DIM : N_SLOTS;
    cblas_sgemm(CblasRowMajor, CblasNoTrans, CblasTrans,
                B, act_cols, 128, 1.0f, out_latent_pi, 128, W->act_w, 128, 0.0f, out_logits, A_DIM);
    for (int b = 0; b < B; ++b) {
        float* lg = out_logits + (size_t)b * A_DIM;
        for (int a = 0; a < act_cols; ++a) lg[a] += W->act_b[a];
    }

    // Add menu_436 @ menu_w to out_logits[:, :436]
    const float mw0 = W->menu_w[0], mw1 = W->menu_w[1], mw2 = W->menu_w[2], mw3 = W->menu_w[3], mw4 = W->menu_w[4];
    for (int b = 0; b < B; ++b) {
        float* lg = out_logits + (size_t)b * A_DIM;
        const float* p0 = m0 + (size_t)b * menu_stride;
        const float* p1 = m1 + (size_t)b * menu_stride;
        const float* p2 = m2 + (size_t)b * menu_stride;
        const float* p3 = m3 + (size_t)b * menu_stride;
        const float* p4 = m4 + (size_t)b * menu_stride;
        for (int s = 0; s < N_SLOTS; ++s) {
            lg[s] += mw0 * p0[s] + mw1 * p1[s] + mw2 * p2[s] + mw3 * p3[s] + mw4 * p4[s];
        }
    }

    // 4. Slot head for hand-play decisions (matches slot_head._slot_layout_idx exactly)
    int hand_b[MAX_CHUNK];
    int hand_lay[MAX_CHUNK];
    int n_hand = 0;
    for (int b = 0; b < B; ++b) {
        const float* g = global_obs + (size_t)b * 235;
        int h = (int)std::lrintf(entity_cnt[b * 5 + 0]);
        if (h < 0) h = 0;
        if (h > 8) h = 8;
        int on = (g[1] > 0.5f)
            && (std::lrintf(g[15] * 15.0f) <= 8)
            && (h > 0)
            && (std::lrintf(v3_obs[(size_t)b * 185 + 184] * 16.0f) <= 8);
        if (on) {
            int lay = h * 4 + (g[13] > 0.0f ? 2 : 0) + (g[14] > 0.0f ? 1 : 0);
            hand_b[n_hand] = b;
            hand_lay[n_hand] = lay;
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
            int n_cards = (int)std::lrintf(entity_cnt[b * 5 + 0]);
            if (n_cards < 0) n_cards = 0;
            if (n_cards > 8) n_cards = 8;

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
            alignas(64) float pm[15];
            const float* lp_l = W->s_lay_proj + (size_t)lay * N_SLOTS * 64;
            const uint8_t* cidx_l = W->card_idx + (size_t)lay * N_SLOTS * 5;
            const uint8_t* ccnt_l = W->card_cnt + (size_t)lay * N_SLOTS;
            const float* p0 = m0 + (size_t)b * menu_stride;
            const float* p1 = m1 + (size_t)b * menu_stride;
            const float* p2 = m2 + (size_t)b * menu_stride;
            const float* p3 = m3 + (size_t)b * menu_stride;
            const float* p4 = m4 + (size_t)b * menu_stride;

            for (int s = 0; s < n_valid; ++s) {
                const int cnt = ccnt_l[s];
                const uint8_t* ci = cidx_l + s * 5;
                const int c0 = ci[0];
                const float* r0 = hc_b + c0 * 15;
                if (cnt < 5) {
                    // Match slot_head._slot_features_fast zero-padded 9th row when fewer than 5 cards selected.
                    for (int k = 0; k < 15; ++k) pm[k] = r0[k] > 0.0f ? r0[k] : 0.0f;
                } else {
                    for (int k = 0; k < 15; ++k) pm[k] = r0[k];
                }
                for (int m = 1; m < cnt; ++m) {
                    const float* rm = hc_b + ci[m] * 15;
                    for (int k = 0; k < 15; ++k) pm[k] = rm[k] > pm[k] ? rm[k] : pm[k];
                }

                float* hs = h_buf + s * 64;
                const float* lps = lp_l + s * 64;
                const float* cp0 = cp_b + c0 * 64;
                for (int j = 0; j < 64; ++j) hs[j] = dp_b[j] + lps[j] + cp0[j];
                for (int m = 1; m < cnt; ++m) {
                    const float* cpm = cp_b + ci[m] * 64;
                    for (int j = 0; j < 64; ++j) hs[j] += cpm[j];
                }
                for (int k = 0; k < 15; ++k) {
                    float v = pm[k];
                    if (v != 0.0f) {
                        const float* wk = W->s_w_max_T + k * 64;
                        for (int j = 0; j < 64; ++j) hs[j] += v * wk[j];
                    }
                }
                float mv[5] = {p0[s], p1[s], p2[s], p3[s], p4[s]};
                for (int k = 0; k < 5; ++k) {
                    float v = mv[k];
                    if (v != 0.0f) {
                        const float* wk = W->s_w_menu_T + k * 64;
                        for (int j = 0; j < 64; ++j) hs[j] += v * wk[j];
                    }
                }
            }
            int total_elems = n_valid * 64;
            vvtanhf(h_buf, h_buf, &total_elems);

            float* lg = out_logits + (size_t)b * A_DIM;
            for (int s = 0; s < n_valid; ++s) {
                const float* hs = h_buf + s * 64;
                float acc = W->s_b2;
                for (int j = 0; j < 64; ++j) acc += hs[j] * W->s_w2[j];
                lg[s] += acc;
            }
        };

        if (use_gcd && n_hand > 1) {
            dispatch_apply((size_t)n_hand, dispatch_get_global_queue(QOS_CLASS_USER_INTERACTIVE, 0), ^(size_t idx) {
                do_hand((int)idx);
            });
        } else {
            for (int hi = 0; hi < n_hand; ++hi) do_hand(hi);
        }
    }

    // 5. If !any_shop, sample directly inside C++ using caller-provided PyTorch RNG uniforms u_rand[0..B-1]
    if (!any_shop) {
        int legal_idx[A_DIM];
        float legal_val[A_DIM];
        float legal_exp[A_DIM];
        int scan_lim = need_full_act ? A_DIM : N_SLOTS;
        for (int b = 0; b < B; ++b) {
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
    const float* __restrict__ sh_tot,
    const float* __restrict__ sh_top,
    const float* __restrict__ joker,
    const float* __restrict__ entity_cnt,
    const float* __restrict__ hand_card,
    const float* __restrict__ m0, const float* __restrict__ m1, const float* __restrict__ m2,
    const float* __restrict__ m3, const float* __restrict__ m4, int menu_stride,
    const float* __restrict__ global_obs,
    const float* __restrict__ v3_obs,
    const uint8_t* __restrict__ masks,
    const float* __restrict__ u_rand,
    int any_shop,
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
            sh_tot ? (sh_tot + (size_t)off * 64) : nullptr,
            sh_top ? (sh_top + (size_t)off * 64) : nullptr,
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
            masks + (size_t)off * A_DIM,
            u_rand + off,
            any_shop, use_gcd,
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

extern "C" int float_to_u8_exact(const float* __restrict__ src, uint8_t* __restrict__ dst, int64_t n) {
    for (int64_t i = 0; i < n; ++i) {
        float v = src[i];
        if (!(v >= 0.0f && v <= 255.0f)) return 0;
        uint8_t u = (uint8_t)v;
        if ((float)u != v) return 0;
        dst[i] = u;
    }
    return 1;
}
