// Apple Silicon (M5 Pro) exact-parity AMX non-shop greedy head + RFC-8259 JSON snapshot stripper for V3Policy.
//
// Compiled on demand by scripts/v3_eval_amx.py into ~/.cache/balatro_rl/v3_eval_amx_<sha256>.dylib with:
//   clang++ -O3 -mcpu=native -shared -fPIC -DACCELERATE_NEW_LAPACK -framework Accelerate
//
// Mathematical parity contract (zero weight-dependent drift, zero batch-size dependence):
// - Actor trunk (`policy_net`) and `shop_head` run on canonical 0-ULP B=1 PyTorch CPU (exact bit-for-bit `latent_pi`).
// - Non-shop head (`action_net` + `menu_weights` + pre-projected `slot_head` with Accelerate `vvtanhf`) runs at B=1
//   and simultaneously computes a mathematically proven Higham Theorem 3.1 forward-error upper bound `out_err_bound`
//   from the actual weight norms and actual input norms.
// - Whenever `top1 - top2 <= 2 * out_err_bound + 1e-5` (or `top1 - out_err_bound <= -1e7f`, non-finite value, or 0
//   legal actions), the Python caller falls back to canonical CPU `model.predict(..., deterministic=True)`.
// - Zero strict-aliasing violations (`has_nonzero_tail` compares float values directly).
// - `strip_snapshot_json`: RFC-8259 streaming stripper that drops unread snapshot sections (`areas.deck/discard/hand/
//   play`, `rng`, `hands`, `sets`, etc.) in ~4 us while checking for `'"$f"'` non-finite float markers.

#include <Accelerate/Accelerate.h>
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>

struct NonShopWeights {
    int n_actions;   // 2304

    // Action net + menu
    const float* act_w;         // (2304, 128) row-major
    const float* act_b;         // (2304,)
    const float* menu_w;        // (5,)

    // Precomputed double-precision norms for Higham Theorem 3.1 + SB3 pre-mask logsumexp bounds
    const float* act_w_l2;      // (2304,) ||act_w[a]||_2
    const float* act_b_abs;     // (2304,) |act_b[a]|
    float        max_act_w_l2;  // max_{0..2303} ||act_w[a]||_2 (covers masked actions in SB3 logsumexp!)
    float        max_act_b_abs; // max_{0..2303} |act_b[a]|
    float        menu_w_abs[5]; // |menu_w[0..4]|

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

    // Precomputed slot_head block-wise Cauchy-Schwarz norms weighted by |s_w2|:
    // slot_c_block = sum_j |s_w2[j]| * ||W_block[j]||_2 (computed in fp64 at load)
    float slot_c_sum;    // cols 0..14 (pooled_sum)
    float slot_c_max;    // cols 15..29 (pooled_max)
    float slot_c_sel;    // cols 30..46 (|w_sel| + |w_kept| for pre-projected rewrite)
    float slot_c_kept;   // cols 47..63 (w_kept on oh_sum)
    float slot_c_lay;    // cols 64..66 (cnt, kind_oh)
    float slot_c_menu;   // cols 67..71 (menu 5 channels)
    float slot_c_lat;    // cols 72..199 (latent_pi)
    float slot_c_b1;     // sum_j |s_w2[j] * b1[j]|
    float slot_w2_l1;    // sum_j |s_w2[j]|
    float slot_b2_abs;   // |s_b2|

    // Static slot tables
    const uint8_t* card_idx;    // (36, 436, 5)
    const uint8_t* card_cnt;    // (36, 436)
    const int32_t* lay_nslots;  // (36,)
};

static constexpr int N_SLOTS = 436;
static constexpr int A_DIM = 2304;
static constexpr double U32 = 5.960464477539063e-8; // 2^-24

static inline double gamma_n(int n) {
    double nu = (double)n * U32;
    return nu / (1.0 - nu);
}

static inline float dot128(const float* __restrict__ a, const float* __restrict__ b) {
    float s0 = 0.0f, s1 = 0.0f, s2 = 0.0f, s3 = 0.0f;
    for (int j = 0; j < 128; j += 4) {
        s0 += a[j + 0] * b[j + 0];
        s1 += a[j + 1] * b[j + 1];
        s2 += a[j + 2] * b[j + 2];
        s3 += a[j + 3] * b[j + 3];
    }
    return (s0 + s1) + (s2 + s3);
}

extern "C" int check_menu_tails_zero(
    const float* __restrict__ m0,
    const float* __restrict__ m1,
    const float* __restrict__ m2,
    const float* __restrict__ m3,
    const float* __restrict__ m4,
    int menu_stride
) {
    if (menu_stride <= N_SLOTS) return 1;
    const float* ptrs[5] = {m0, m1, m2, m3, m4};
    for (int k = 0; k < 5; ++k) {
        const float* p = ptrs[k];
        if (!p) continue;
        for (int i = N_SLOTS; i < menu_stride; ++i) {
            // Strict-aliasing-safe check: catches nonzero floats AND NaN (NaN == 0.0f is false).
            if (!(p[i] == 0.0f)) return 0;
        }
    }
    return 1;
}

extern "C" void eval_nonshop_exact_amx(
    const NonShopWeights* __restrict__ W,
    const float* __restrict__ latent_pi,   // (128,) 0-ULP exact from PyTorch policy_net
    const float* __restrict__ hand_card,   // (8, 15)
    const float* __restrict__ entity_cnt,  // (5,)
    const float* __restrict__ global_obs,  // (235,)
    const float* __restrict__ v3_obs,      // (185,)
    const float* __restrict__ m0, const float* __restrict__ m1, const float* __restrict__ m2,
    const float* __restrict__ m3, const float* __restrict__ m4,
    const uint8_t* __restrict__ mask,      // (2304,)
    int64_t* __restrict__ out_action,
    float* __restrict__ out_margin,
    float* __restrict__ out_err_bound
) {
    // Check finiteness of latent_pi and control scalars
    double lat_sq = 0.0;
    for (int j = 0; j < 128; ++j) {
        if (!std::isfinite(latent_pi[j])) {
            *out_action = 0; *out_margin = -1.0f; *out_err_bound = 1e30f; return;
        }
        lat_sq += (double)latent_pi[j] * (double)latent_pi[j];
    }
    double lat_l2 = std::sqrt(lat_sq);

    if (!std::isfinite(global_obs[1]) || !std::isfinite(global_obs[13]) || !std::isfinite(global_obs[14])
        || !std::isfinite(global_obs[15]) || !std::isfinite(entity_cnt[0]) || !std::isfinite(v3_obs[184])) {
        *out_action = 0; *out_margin = -1.0f; *out_err_bound = 1e30f; return;
    }

    int h_cnt = (int)std::lrintf(entity_cnt[0]);
    if (h_cnt < 0) h_cnt = 0;
    if (h_cnt > 8) h_cnt = 8;
    int slot_on = (global_obs[1] > 0.5f)
        && (std::lrintf(global_obs[15] * 15.0f) <= 8)
        && (h_cnt > 0)
        && (std::lrintf(v3_obs[184] * 16.0f) <= 8);

    // Collect legal actions
    int leg_lt[N_SLOTS], n_leg_lt = 0;
    int leg_ge[A_DIM - N_SLOTS], n_leg_ge = 0;
    for (int a = 0; a < N_SLOTS; ++a) {
        if (mask[a]) leg_lt[n_leg_lt++] = a;
    }
    for (int a = N_SLOTS; a < A_DIM; ++a) {
        if (mask[a]) leg_ge[n_leg_ge++] = a;
    }
    int n_leg = n_leg_lt + n_leg_ge;
    if (n_leg == 0) {
        *out_action = 0; *out_margin = -1.0f; *out_err_bound = 1e30f; return;
    }

    const float mw0 = W->menu_w[0], mw1 = W->menu_w[1], mw2 = W->menu_w[2], mw3 = W->menu_w[3], mw4 = W->menu_w[4];
    const double g_act = 2.0 * gamma_n(136);

    // Upper bound on |menu_bias[s]| over ALL s in [0, 436) (including masked slots, for SB3 pre-mask logsumexp!)
    double max_menu_bias_all = 0.0;
    for (int s = 0; s < N_SLOTS; ++s) {
        if (!std::isfinite(m0[s]) || !std::isfinite(m1[s]) || !std::isfinite(m2[s])
            || !std::isfinite(m3[s]) || !std::isfinite(m4[s])) {
            *out_action = 0; *out_margin = -1.0f; *out_err_bound = 1e30f; return;
        }
        double mb = (double)std::fabs(m0[s]) * W->menu_w_abs[0]
                  + (double)std::fabs(m1[s]) * W->menu_w_abs[1]
                  + (double)std::fabs(m2[s]) * W->menu_w_abs[2]
                  + (double)std::fabs(m3[s]) * W->menu_w_abs[3]
                  + (double)std::fabs(m4[s]) * W->menu_w_abs[4];
        if (mb > max_menu_bias_all) max_menu_bias_all = mb;
    }

    alignas(64) float lg_lt[N_SLOTS];
    double max_act_err = 0.0;

    // 1. Action net + menu bias for legal actions < 436
    if (n_leg_lt > 0) {
        if (n_leg_lt <= 24) {
            for (int i = 0; i < n_leg_lt; ++i) {
                int s = leg_lt[i];
                float v = dot128(W->act_w + (size_t)s * 128, latent_pi) + W->act_b[s];
                float mv = mw0 * m0[s] + mw1 * m1[s] + mw2 * m2[s] + mw3 * m3[s] + mw4 * m4[s];
                lg_lt[s] = v + mv;
                double m_abs = (double)std::fabs(m0[s]) * W->menu_w_abs[0]
                             + (double)std::fabs(m1[s]) * W->menu_w_abs[1]
                             + (double)std::fabs(m2[s]) * W->menu_w_abs[2]
                             + (double)std::fabs(m3[s]) * W->menu_w_abs[3]
                             + (double)std::fabs(m4[s]) * W->menu_w_abs[4];
                double ea = g_act * ((double)W->act_w_l2[s] * lat_l2 + (double)W->act_b_abs[s] + m_abs);
                if (ea > max_act_err) max_act_err = ea;
            }
        } else {
            // B=1 cblas_sgemv (zero batch-size dependence!)
            cblas_sgemv(CblasRowMajor, CblasNoTrans, N_SLOTS, 128, 1.0f, W->act_w, 128, latent_pi, 1, 0.0f, lg_lt, 1);
            for (int i = 0; i < n_leg_lt; ++i) {
                int s = leg_lt[i];
                lg_lt[s] += W->act_b[s] + mw0 * m0[s] + mw1 * m1[s] + mw2 * m2[s] + mw3 * m3[s] + mw4 * m4[s];
                double m_abs = (double)std::fabs(m0[s]) * W->menu_w_abs[0]
                             + (double)std::fabs(m1[s]) * W->menu_w_abs[1]
                             + (double)std::fabs(m2[s]) * W->menu_w_abs[2]
                             + (double)std::fabs(m3[s]) * W->menu_w_abs[3]
                             + (double)std::fabs(m4[s]) * W->menu_w_abs[4];
                double ea = g_act * ((double)W->act_w_l2[s] * lat_l2 + (double)W->act_b_abs[s] + m_abs);
                if (ea > max_act_err) max_act_err = ea;
            }
        }
    }

    // 2. Slot head (ONLY on legal slots s < n_valid) + exact block-wise Higham error bound
    double max_slot_err = 0.0;
    if (slot_on && n_leg_lt > 0) {
        int lay = h_cnt * 4 + (global_obs[13] > 0.0f ? 2 : 0) + (global_obs[14] > 0.0f ? 1 : 0);
        int n_valid = std::min(W->lay_nslots[lay], N_SLOTS);
        int slot_idx[N_SLOTS], n_leg_slots = 0;
        double max_menu_l2 = 0.0;
        for (int i = 0; i < n_leg_lt; ++i) {
            int s = leg_lt[i];
            if (s < n_valid) {
                slot_idx[n_leg_slots++] = s;
                double ms = (double)m0[s]*m0[s] + (double)m1[s]*m1[s] + (double)m2[s]*m2[s]
                          + (double)m3[s]*m3[s] + (double)m4[s]*m4[s];
                if (ms > max_menu_l2) max_menu_l2 = ms;
            }
        }
        max_menu_l2 = std::sqrt(max_menu_l2);

        if (n_leg_slots > 0) {
            alignas(64) float oh[8 * 17];
            alignas(64) float oh_sum[17];
            std::memset(oh, 0, sizeof(oh));
            std::memset(oh_sum, 0, sizeof(oh_sum));

            double card_l2[8];
            double max_card_col[15];
            std::memset(max_card_col, 0, sizeof(max_card_col));
            for (int c = 0; c < 8; ++c) {
                const float* row = hand_card + c * 15;
                double sq = 0.0;
                for (int k = 0; k < 15; ++k) {
                    if (!std::isfinite(row[k])) {
                        *out_action = 0; *out_margin = -1.0f; *out_err_bound = 1e30f; return;
                    }
                    double av = std::fabs((double)row[k]);
                    sq += av * av;
                    if (av > max_card_col[k]) max_card_col[k] = av;
                }
                card_l2[c] = std::sqrt(sq);
            }
            for (int c = 0; c < h_cnt; ++c) {
                const float* row = hand_card + c * 15;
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

            // Tight exact upper bounds on block L2 norms over any valid slot s
            std::sort(card_l2, card_l2 + 8, [](double a, double b) { return a > b; });
            double top5_hc_l2 = 0.0;
            for (int c = 0; c < std::min(5, h_cnt); ++c) top5_hc_l2 += card_l2[c];
            double max_hc_l2 = 0.0;
            for (int k = 0; k < 15; ++k) max_hc_l2 += max_card_col[k] * max_card_col[k];
            max_hc_l2 = std::sqrt(max_hc_l2);
            double oh_sum_l2 = 0.0;
            for (int k = 0; k < 17; ++k) oh_sum_l2 += (double)oh_sum[k] * (double)oh_sum[k];
            oh_sum_l2 = std::sqrt(oh_sum_l2);
            double sel_oh_ub = std::min(oh_sum_l2, std::sqrt(50.0)); // <= 5 cards, 2 hot bits each
            double lay_l2_ub = std::sqrt(26.0); // cnt <= 5, kind_oh = 1

            // Proven Higham Theorem 3.1 upper bound on |fl_AMX(slot[s]) - fl_PyTorch(slot[s])|
            double g_s1 = 3.0 * gamma_n(212);
            double inner_mag = top5_hc_l2 * (double)W->slot_c_sum
                             + max_hc_l2  * (double)W->slot_c_max
                             + sel_oh_ub  * (double)W->slot_c_sel
                             + oh_sum_l2  * (double)W->slot_c_kept
                             + lay_l2_ub  * (double)W->slot_c_lay
                             + max_menu_l2 * (double)W->slot_c_menu
                             + lat_l2     * (double)W->slot_c_lat
                             + (double)W->slot_c_b1;
            max_slot_err = g_s1 * inner_mag
                         + (8.0 * U32 + 2.0 * gamma_n(68)) * ((double)W->slot_w2_l1 + (double)W->slot_b2_abs);

            alignas(64) float cp_b[8 * 64];
            cblas_sgemm(CblasRowMajor, CblasNoTrans, CblasTrans, 8, 64, 15, 1.0f, hand_card, 15, W->s_w_sum, 15, 0.0f, cp_b, 64);
            cblas_sgemm(CblasRowMajor, CblasNoTrans, CblasTrans, 8, 64, 17, 1.0f, oh, 17, W->s_w_smk, 17, 1.0f, cp_b, 64);

            alignas(64) float dp_b[64];
            cblas_sgemv(CblasRowMajor, CblasNoTrans, 64, 128, 1.0f, W->s_w_lat, 128, latent_pi, 1, 0.0f, dp_b, 1);
            cblas_sgemv(CblasRowMajor, CblasNoTrans, 64, 17, 1.0f, W->s_w_kept, 17, oh_sum, 1, 1.0f, dp_b, 1);

            alignas(64) float h_buf[N_SLOTS * 64];
            alignas(64) float pm[15];
            const float* lp_l = W->s_lay_proj + (size_t)lay * N_SLOTS * 64;
            const uint8_t* cidx_l = W->card_idx + (size_t)lay * N_SLOTS * 5;
            const uint8_t* ccnt_l = W->card_cnt + (size_t)lay * N_SLOTS;

            for (int li = 0; li < n_leg_slots; ++li) {
                int s = slot_idx[li];
                const int cnt = ccnt_l[s];
                const uint8_t* ci = cidx_l + s * 5;
                const int c0 = ci[0];
                const float* r0 = hand_card + c0 * 15;
                if (cnt < 5) {
                    for (int k = 0; k < 15; ++k) pm[k] = r0[k] > 0.0f ? r0[k] : 0.0f;
                } else {
                    for (int k = 0; k < 15; ++k) pm[k] = r0[k];
                }
                for (int m = 1; m < cnt; ++m) {
                    const float* rm = hand_card + ci[m] * 15;
                    for (int k = 0; k < 15; ++k) pm[k] = rm[k] > pm[k] ? rm[k] : pm[k];
                }

                float* hs = h_buf + li * 64;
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
                float mv[5] = {m0[s], m1[s], m2[s], m3[s], m4[s]};
                for (int k = 0; k < 5; ++k) {
                    float v = mv[k];
                    if (v != 0.0f) {
                        const float* wk = W->s_w_menu_T + k * 64;
                        for (int j = 0; j < 64; ++j) hs[j] += v * wk[j];
                    }
                }
            }

            int total_elems = n_leg_slots * 64;
            vvtanhf(h_buf, h_buf, &total_elems);

            for (int li = 0; li < n_leg_slots; ++li) {
                int s = slot_idx[li];
                const float* hs = h_buf + li * 64;
                // Accumulate 64-term dot product first, add s_b2 at the end (matches PyTorch F.linear!)
                float dot = 0.0f;
                for (int j = 0; j < 64; ++j) dot += hs[j] * W->s_w2[j];
                lg_lt[s] += dot + W->s_b2;
            }
            // Account for final addition rounding (lg_lt[s] += acc) across all slots
            double max_base_ub = (double)W->max_act_w_l2 * lat_l2 + (double)W->max_act_b_abs + max_menu_bias_all;
            double max_slot_ub = (double)W->slot_w2_l1 + (double)W->slot_b2_abs;
            max_slot_err += 2.0 * U32 * (max_base_ub + max_slot_ub);
        }
    }

    // 3. Argmax over all legal actions
    int best_a = -1;
    float top1 = -1e30f;
    float top2 = -1e30f;
    int seen = 0;
    bool bad = false;

    for (int i = 0; i < n_leg_lt; ++i) {
        int a = leg_lt[i];
        float v = lg_lt[a];
        if (!std::isfinite(v)) { bad = true; break; }
        if (seen == 0 || v > top1) {
            if (seen > 0) top2 = top1;
            top1 = v;
            best_a = a;
        } else if (v > top2) {
            top2 = v;
        }
        ++seen;
    }
    if (!bad) {
        for (int i = 0; i < n_leg_ge; ++i) {
            int a = leg_ge[i];
            float v = dot128(W->act_w + (size_t)a * 128, latent_pi) + W->act_b[a];
            if (!std::isfinite(v)) { bad = true; break; }
            double ea = g_act * ((double)W->act_w_l2[a] * lat_l2 + (double)W->act_b_abs[a]);
            if (ea > max_act_err) max_act_err = ea;
            if (seen == 0 || v > top1) {
                if (seen > 0) top2 = top1;
                top1 = v;
                best_a = a;
            } else if (v > top2) {
                top2 = v;
            }
            ++seen;
        }
    }

    // Account for SB3 MaskableCategorical pre-mask logsumexp normalization over ALL 2304 logits (legal + masked):
    // Any masked action with large raw logit inflates L = logsumexp(raw_logits), coarsening float32 ULP of (z - L).
    double max_raw_all_ub = (double)W->max_act_w_l2 * lat_l2
                          + (double)W->max_act_b_abs
                          + max_menu_bias_all
                          + (slot_on ? ((double)W->slot_w2_l1 + (double)W->slot_b2_abs) : 0.0);
    double logsumexp_ub = max_raw_all_ub + 7.75; // log(2304) < 7.7425
    double norm_err = 4.0 * U32 * (max_raw_all_ub + logsumexp_ub + 1.0);
    double err_bound = max_act_err + max_slot_err + norm_err;
    if (bad || seen == 0 || !std::isfinite(err_bound) || !std::isfinite(max_raw_all_ub)
        || max_raw_all_ub > 1e6
        || ((double)top1 - err_bound - logsumexp_ub) <= -1e7) {
        *out_action = 0;
        *out_margin = -1.0f;
        *out_err_bound = 1e30f;
    } else {
        *out_action = (int64_t)best_a;
        *out_margin = (seen == 1) ? 1e9f : (top1 - top2);
        *out_err_bound = (float)err_bound;
    }
}

// ------------------------------------------------------------------------------------------------
// Fast RFC-8259 JSON snapshot stripper: drops unread sections (areas.deck/discard/hand/play, rng,
// hands, sets, etc.) in a single ~4 us byte scan while checking for '"$f"' non-finite markers.
// Returns output length (>0 on success, -1 on syntax/buffer error -> caller falls back to full json.loads).
// ------------------------------------------------------------------------------------------------
static inline void skip_ws(const char* s, size_t n, size_t& i) {
    while (i < n && (s[i] == ' ' || s[i] == '\t' || s[i] == '\n' || s[i] == '\r')) ++i;
}

static inline bool skip_string(const char* s, size_t n, size_t& i) {
    if (i >= n || s[i] != '"') return false;
    ++i;
    while (i < n) {
        char c = s[i++];
        if (c == '"') return true;
        if (c == '\\') {
            if (i >= n) return false;
            ++i;
        }
    }
    return false;
}

static inline bool skip_value(const char* s, size_t n, size_t& i) {
    skip_ws(s, n, i);
    if (i >= n) return false;
    char c = s[i];
    if (c == '"') return skip_string(s, n, i);
    if (c == '{' || c == '[') {
        int depth = 1;
        ++i;
        while (i < n && depth > 0) {
            char ch = s[i];
            if (ch == '"') {
                if (!skip_string(s, n, i)) return false;
            } else if (ch == '{' || ch == '[') {
                ++depth;
                ++i;
            } else if (ch == '}' || ch == ']') {
                --depth;
                ++i;
            } else {
                ++i;
            }
        }
        return depth == 0;
    }
    while (i < n) {
        char ch = s[i];
        if (ch == ',' || ch == '}' || ch == ']' || ch == ' ' || ch == '\t' || ch == '\n' || ch == '\r') break;
        ++i;
    }
    return true;
}

static inline bool key_eq(const char* k, size_t klen, const char* lit, size_t llen) {
    return klen == llen && std::memcmp(k, lit, llen) == 0;
}

static inline bool keep_top_key(const char* k, size_t len) {
    switch (len) {
        case 3: return key_eq(k, 3, "sim", 3);
        case 4: return key_eq(k, 4, "game", 4) || key_eq(k, 4, "pack", 4);
        case 5: return key_eq(k, 5, "blind", 5) || key_eq(k, 5, "phase", 5);
        case 9: return key_eq(k, 9, "modifiers", 9);
        case 12: return key_eq(k, 12, "round_resets", 12);
        case 13: return key_eq(k, 13, "current_round", 13);
        default: return false;
    }
}

static inline bool keep_area_key(const char* k, size_t len) {
    switch (len) {
        case 6: return key_eq(k, 6, "jokers", 6);
        case 10: return key_eq(k, 10, "pack_cards", 10);
        case 11: return key_eq(k, 11, "consumables", 11) || key_eq(k, 11, "shop_jokers", 11);
        case 12: return key_eq(k, 12, "shop_booster", 12);
        case 13: return key_eq(k, 13, "shop_vouchers", 13);
        default: return false;
    }
}

static inline bool append_bytes(char* dst, size_t cap, size_t& out_len, const char* src, size_t cnt) {
    if (out_len + cnt > cap) return false;
    std::memcpy(dst + out_len, src, cnt);
    out_len += cnt;
    return true;
}

static inline bool append_char(char* dst, size_t cap, size_t& out_len, char ch) {
    if (out_len + 1 > cap) return false;
    dst[out_len++] = ch;
    return true;
}

static bool filter_object(
    const char* s, size_t n, size_t& i,
    char* dst, size_t cap, size_t& out_len,
    bool is_areas
) {
    skip_ws(s, n, i);
    if (i >= n || s[i] != '{') return false;
    ++i;
    if (!append_char(dst, cap, out_len, '{')) return false;
    bool first_out = true;
    while (true) {
        skip_ws(s, n, i);
        if (i >= n) return false;
        if (s[i] == '}') {
            ++i;
            return append_char(dst, cap, out_len, '}');
        }
        size_t ks = i;
        if (!skip_string(s, n, i)) return false;
        size_t ke = i;
        const char* kptr = s + ks + 1;
        size_t klen = (ke - ks) - 2;

        skip_ws(s, n, i);
        if (i >= n || s[i] != ':') return false;
        ++i;
        skip_ws(s, n, i);

        if (!is_areas && key_eq(kptr, klen, "areas", 5)) {
            if (!first_out && !append_char(dst, cap, out_len, ',')) return false;
            first_out = false;
            if (!append_bytes(dst, cap, out_len, "\"areas\":", 8)) return false;
            if (!filter_object(s, n, i, dst, cap, out_len, true)) return false;
        } else {
            bool keep = is_areas ? keep_area_key(kptr, klen) : keep_top_key(kptr, klen);
            size_t vs = i;
            if (!skip_value(s, n, i)) return false;
            size_t ve = i;
            if (keep) {
                if (!first_out && !append_char(dst, cap, out_len, ',')) return false;
                first_out = false;
                if (!append_bytes(dst, cap, out_len, s + ks, ke - ks)) return false;
                if (!append_char(dst, cap, out_len, ':')) return false;
                if (!append_bytes(dst, cap, out_len, s + vs, ve - vs)) return false;
            }
        }
        skip_ws(s, n, i);
        if (i >= n) return false;
        if (s[i] == ',') {
            ++i;
        } else if (s[i] == '}') {
            ++i;
            return append_char(dst, cap, out_len, '}');
        } else {
            return false;
        }
    }
}

extern "C" int64_t strip_snapshot_json(
    const char* __restrict__ src,
    int64_t src_len,
    char* __restrict__ dst,
    int64_t dst_cap,
    int32_t* __restrict__ out_has_dollar_f
) {
    if (src_len <= 0 || dst_cap <= 0) return -1;
    size_t i = 0;
    size_t out_len = 0;
    if (!filter_object(src, (size_t)src_len, i, dst, (size_t)dst_cap, out_len, false)) {
        return -1;
    }
    skip_ws(src, (size_t)src_len, i);
    if (i != (size_t)src_len) {
        return -1;
    }
    int32_t has_f = 0;
    if (out_len >= 4) {
        const char* p = dst + 1;
        const char* end = dst + out_len - 2;
        while (p < end) {
            const char* q = (const char*)std::memchr(p, '$', (size_t)(end - p));
            if (!q) break;
            if (q[-1] == '"' && q[1] == 'f' && q[2] == '"') {
                has_f = 1;
                break;
            }
            p = q + 1;
        }
    }
    *out_has_dollar_f = has_f;
    return (int64_t)out_len;
}
