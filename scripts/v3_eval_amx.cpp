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
#include <vector>

struct FastTrunkWeights {
    int d_pi;             // 12439 (full actor obs width)
    int d_act;            // 3095 (active columns; tails verified zero)
    int trunk_w;          // 128 or 256
    float ln_eps;         // LayerNorm eps (1e-5)
    const float* ln_w;    // (d_act,) LayerNorm gamma on active indices
    const float* ln_b;    // (d_act,) LayerNorm beta on active indices
    const float* w1_act;  // (trunk_w, d_act) row-major
    const float* u_tail;  // (trunk_w,) W1[:, tail] @ gamma[tail]
    const float* b1_eff;  // (trunk_w,) b1 + W1[:, tail] @ beta[tail]
    const float* w2;      // (trunk_w, trunk_w) row-major
    const float* b2;      // (trunk_w,)
};

struct FastShopWeights {
    int n_keys;           // NUM_CENTER_KEYS
    int key_col;          // shop_view.KEY (58)
    int ncards_col;       // shop_view.NCARDS (60)
    int ctx_dim;          // trunk_w + 423 (551 or 679)
    int row_in_dim;       // 115 (108 - 1 + 8)
    int trunk_w;          // 128 or 256
    int head_w;           // 64 or 128
    const float* key_emb; // (n_keys + 1, 8)
    const float* w_off;   // (16, 16)
    const float* b_off;   // (16,)
    const float* w_ctx;   // (head_w, ctx_dim)
    const float* w_row;   // (head_w, row_in_dim)
    const float* b_row;   // (head_w,)
    const float* w_mid;   // (head_w, head_w)
    const float* b_mid;   // (head_w,)
    const float* w_out;   // (head_w,)
    float        b_out;
};

struct NonShopWeights {
    int n_actions;   // 2304
    int trunk_w;     // 128 or 256
    int head_w;      // 64 or 128

    // Action net + menu
    const float* act_w;         // (2304, trunk_w) row-major
    const float* act_b;         // (2304,)
    const float* menu_w;        // (5,)

    // Precomputed double-precision norms for Higham Theorem 3.1 + SB3 pre-mask logsumexp bounds
    const float* act_w_l2;      // (2304,) ||act_w[a]||_2
    const float* act_b_abs;     // (2304,) |act_b[a]|
    float        max_act_w_l2;  // max_{0..2303} ||act_w[a]||_2 (covers masked actions in SB3 logsumexp!)
    float        max_act_b_abs; // max_{0..2303} |act_b[a]|
    float        menu_w_abs[5]; // |menu_w[0..4]|

    // Slot head (pre-sliced & transposed)
    const float* s_w_sum;       // (head_w, 15)
    const float* s_w_max_T;     // (15, head_w)
    const float* s_w_smk;       // (head_w, 17) = w_sel - w_kept
    const float* s_w_kept;      // (head_w, 17)
    const float* s_w_menu_T;    // (5, head_w)
    const float* s_w_lat;       // (head_w, trunk_w)
    const float* s_lay_proj;    // (36, 436, head_w)
    const float* s_w2;          // (head_w,)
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
    int            slot_act;    // 0 = tanh, 1 = softsign, 2 = leaky_relu(0.1), 3 = hardtanh, 4 = silu
    int            slot_center; // 1 = zero-mean center slot_head across all valid slots [0..n_valid)
};

static constexpr int N_SLOTS = 436;
static constexpr int A_DIM = 2304;
static constexpr int MAX_TRUNK_W = 256;
static constexpr int MAX_HEAD_W = 128;
static constexpr double U32 = 5.960464477539063e-8; // 2^-24

static inline double gamma_n(int n) {
    double nu = (double)n * U32;
    return nu / (1.0 - nu);
}

static inline float dot_tw(const float* __restrict__ a, const float* __restrict__ b, int tw) {
    float s0 = 0.0f, s1 = 0.0f, s2 = 0.0f, s3 = 0.0f;
    for (int j = 0; j < tw; j += 4) {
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
    int override_a,                        // -1 if unused, else action index overwritten by move_head
    float override_z,                      // exact PyTorch move_head logit for override_a
    int override_a2,                       // -1 if unused, else second action index overwritten by hand_move_head
    float override_z2,                     // exact PyTorch hand_move_head logit for override_a2
    int jmove_anchor_flag,                 // 1 when override_a is anchored to lse_real across legal non-move actions
    int hmove_anchor_flag,                 // 1 when override_a2 is anchored to lse_real across legal non-move actions
    int n_shop_ov,                         // held-consumable shop_head overrides in non-shop phases (--tarot-steps)
    const int32_t* __restrict__ shop_ov_a, // (n_shop_ov,) action indices or nullptr
    const float* __restrict__ shop_ov_z,   // (n_shop_ov,) exact PyTorch shop_head logits or nullptr
    int64_t* __restrict__ out_action,
    float* __restrict__ out_margin,
    float* __restrict__ out_err_bound
) {
    const int tw = W->trunk_w;
    const int hw = W->head_w;
    if (tw <= 0 || tw > MAX_TRUNK_W || (tw & 3) != 0 || hw <= 0 || hw > MAX_HEAD_W) {
        *out_action = 0; *out_margin = -1.0f; *out_err_bound = 1e30f; return;
    }

    // Check finiteness of latent_pi and control scalars
    double lat_sq = 0.0;
    for (int j = 0; j < tw; ++j) {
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
    const double g_act = 2.0 * gamma_n(tw + 8);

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
                float v = dot_tw(W->act_w + (size_t)s * (size_t)tw, latent_pi, tw) + W->act_b[s];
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
            cblas_sgemv(CblasRowMajor, CblasNoTrans, N_SLOTS, tw, 1.0f, W->act_w, tw, latent_pi, 1, 0.0f, lg_lt, 1);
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

    // 2. Slot head (ONLY on legal slots s < n_valid, or all 0..n_valid when slot_center != 0) + Higham bound
    double max_slot_err = 0.0;
    const bool slot_unbounded = (W->slot_act == 2 || W->slot_act == 4);
    const bool do_slot_center = (W->slot_center != 0);
    double max_slot_raw_ub = slot_on ? ((do_slot_center ? 2.0 : 1.0) * ((double)W->slot_w2_l1 + (double)W->slot_b2_abs)) : 0.0;
    if (slot_on) {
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

        // For unbounded activations (leaky_relu, silu) or slot_center, bound ||menu[s]||_2 over 0..n_valid.
        double max_menu_l2_all = max_menu_l2;
        if (slot_unbounded || do_slot_center) {
            double ms_all = 0.0;
            for (int s = 0; s < n_valid; ++s) {
                float v0 = m0[s], v1 = m1[s], v2 = m2[s], v3 = m3[s], v4 = m4[s];
                if (!std::isfinite(v0) || !std::isfinite(v1) || !std::isfinite(v2) || !std::isfinite(v3) || !std::isfinite(v4)) {
                    *out_action = 0; *out_margin = -1.0f; *out_err_bound = 1e30f; return;
                }
                double ms = (double)v0*v0 + (double)v1*v1 + (double)v2*v2 + (double)v3*v3 + (double)v4*v4;
                if (ms > ms_all) ms_all = ms;
            }
            max_menu_l2_all = std::sqrt(ms_all);
        }
        int eval_idx[N_SLOTS];
        int n_eval_slots = 0;
        if (do_slot_center) {
            if (n_leg_slots > 0 && n_valid > 0) {
                for (int s = 0; s < n_valid; ++s) eval_idx[s] = s;
                n_eval_slots = n_valid;
            }
        } else {
            for (int li = 0; li < n_leg_slots; ++li) eval_idx[li] = slot_idx[li];
            n_eval_slots = n_leg_slots;
        }

        if (n_eval_slots > 0 || (slot_unbounded && n_valid > 0)) {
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

            double base_inner = top5_hc_l2 * (double)W->slot_c_sum
                              + max_hc_l2  * (double)W->slot_c_max
                              + sel_oh_ub  * (double)W->slot_c_sel
                              + oh_sum_l2  * (double)W->slot_c_kept
                              + lay_l2_ub  * (double)W->slot_c_lay
                              + lat_l2     * (double)W->slot_c_lat
                              + (double)W->slot_c_b1;
            if (slot_unbounded) {
                // Both leaky_relu(0.1) and silu satisfy |h(x)| <= |x| for all real x, so Cauchy-Schwarz
                // bounds |w2 . h(s) + b2| across EVERY valid slot (legal AND masked) in O(1)!
                double inner_mag_all = base_inner + max_menu_l2_all * (double)W->slot_c_menu;
                max_slot_raw_ub = (do_slot_center ? 2.0 : 1.0) * (inner_mag_all + (double)W->slot_b2_abs);
            }
            if (n_eval_slots > 0) {
                // Proven Higham Theorem 3.1 upper bound on |fl_AMX(slot[s]) - fl_PyTorch(slot[s])|
                double g_s1 = 3.0 * gamma_n(84 + tw);
                double inner_mag = base_inner + (do_slot_center ? max_menu_l2_all : max_menu_l2) * (double)W->slot_c_menu;
                max_slot_err = g_s1 * inner_mag
                             + (8.0 * U32 + 2.0 * gamma_n(hw + 4)) * ((double)W->slot_w2_l1 + (double)W->slot_b2_abs);

            alignas(64) float cp_b[8 * MAX_HEAD_W];
            cblas_sgemm(CblasRowMajor, CblasNoTrans, CblasTrans, 8, hw, 15, 1.0f, hand_card, 15, W->s_w_sum, 15, 0.0f, cp_b, hw);
            cblas_sgemm(CblasRowMajor, CblasNoTrans, CblasTrans, 8, hw, 17, 1.0f, oh, 17, W->s_w_smk, 17, 1.0f, cp_b, hw);

            alignas(64) float dp_b[MAX_HEAD_W];
            cblas_sgemv(CblasRowMajor, CblasNoTrans, hw, tw, 1.0f, W->s_w_lat, tw, latent_pi, 1, 0.0f, dp_b, 1);
            cblas_sgemv(CblasRowMajor, CblasNoTrans, hw, 17, 1.0f, W->s_w_kept, 17, oh_sum, 1, 1.0f, dp_b, 1);

            alignas(64) float h_buf[N_SLOTS * MAX_HEAD_W];
            alignas(64) float pm[15];
            const float* lp_l = W->s_lay_proj + (size_t)lay * N_SLOTS * (size_t)hw;
            const uint8_t* cidx_l = W->card_idx + (size_t)lay * N_SLOTS * 5;
            const uint8_t* ccnt_l = W->card_cnt + (size_t)lay * N_SLOTS;

            for (int li = 0; li < n_eval_slots; ++li) {
                int s = eval_idx[li];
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

                float* hs = h_buf + (size_t)li * (size_t)hw;
                const float* lps = lp_l + (size_t)s * (size_t)hw;
                const float* cp0 = cp_b + (size_t)c0 * (size_t)hw;
                for (int j = 0; j < hw; ++j) hs[j] = dp_b[j] + lps[j] + cp0[j];
                for (int m = 1; m < cnt; ++m) {
                    const float* cpm = cp_b + (size_t)ci[m] * (size_t)hw;
                    for (int j = 0; j < hw; ++j) hs[j] += cpm[j];
                }
                for (int k = 0; k < 15; ++k) {
                    float v = pm[k];
                    if (v != 0.0f) {
                        const float* wk = W->s_w_max_T + (size_t)k * (size_t)hw;
                        for (int j = 0; j < hw; ++j) hs[j] += v * wk[j];
                    }
                }
                float mv[5] = {m0[s], m1[s], m2[s], m3[s], m4[s]};
                for (int k = 0; k < 5; ++k) {
                    float v = mv[k];
                    if (v != 0.0f) {
                        const float* wk = W->s_w_menu_T + (size_t)k * (size_t)hw;
                        for (int j = 0; j < hw; ++j) hs[j] += v * wk[j];
                    }
                }
            }

            int total_elems = n_eval_slots * hw;
            double max_abs_h = 1.0;
            double lip = 1.0;
            if (W->slot_act == 0) {
                vvtanhf(h_buf, h_buf, &total_elems);
            } else if (W->slot_act == 1) {
                for (int i = 0; i < total_elems; ++i) {
                    float v = h_buf[i];
                    h_buf[i] = v / (1.0f + std::fabs(v));
                }
            } else if (W->slot_act == 2) {
                for (int i = 0; i < total_elems; ++i) {
                    float v = h_buf[i];
                    float h = (v > 0.0f) ? v : (0.1f * v);
                    h_buf[i] = h;
                    double ah = std::fabs((double)h);
                    if (ah > max_abs_h) max_abs_h = ah;
                }
            } else if (W->slot_act == 3) {
                for (int i = 0; i < total_elems; ++i) {
                    float v = h_buf[i];
                    h_buf[i] = std::isnan(v) ? v : (v < -1.0f ? -1.0f : (v > 1.0f ? 1.0f : v));
                }
            } else {
                // slot_act == 4: SiLU(x) = x / (1 + exp(-x)), Lipschitz <= 1.09984 < 1.11
                lip = 1.11;
                alignas(64) float neg_buf[2048];
                for (int off = 0; off < total_elems; off += 2048) {
                    int c = std::min(2048, total_elems - off);
                    for (int i = 0; i < c; ++i) neg_buf[i] = -h_buf[off + i];
                    vvexpf(neg_buf, neg_buf, &c);
                    for (int i = 0; i < c; ++i) {
                        float h = h_buf[off + i] / (1.0f + neg_buf[i]);
                        h_buf[off + i] = h;
                        double ah = std::fabs((double)h);
                        if (ah > max_abs_h) max_abs_h = ah;
                    }
                }
            }

            if (do_slot_center) {
                alignas(64) float s_vals[N_SLOTS];
                double sum_sv = 0.0;
                for (int li = 0; li < n_eval_slots; ++li) {
                    const float* hs = h_buf + (size_t)li * (size_t)hw;
                    float dot = 0.0f;
                    for (int j = 0; j < hw; ++j) dot += hs[j] * W->s_w2[j];
                    float sv = dot + W->s_b2;
                    s_vals[li] = sv;
                    sum_sv += (double)sv;
                }
                float mean_sv = (float)(sum_sv / (double)n_eval_slots);
                for (int li = 0; li < n_leg_slots; ++li) {
                    int s = slot_idx[li];
                    lg_lt[s] += s_vals[s] - mean_sv;
                }
            } else {
                for (int li = 0; li < n_leg_slots; ++li) {
                    int s = slot_idx[li];
                    const float* hs = h_buf + (size_t)li * (size_t)hw;
                    // Accumulate hw-term dot product first, add s_b2 at the end (matches PyTorch F.linear!)
                    float dot = 0.0f;
                    for (int j = 0; j < hw; ++j) dot += hs[j] * W->s_w2[j];
                    lg_lt[s] += dot + W->s_b2;
                }
            }
            // Higham Theorem 3.1 upper bound scaled by activation Lipschitz constant & actual ||h||_inf
            double max_base_ub = (double)W->max_act_w_l2 * lat_l2 + (double)W->max_act_b_abs + max_menu_bias_all;
            double max_slot_ub = max_abs_h * (double)W->slot_w2_l1 + (double)W->slot_b2_abs;
            double per_slot_err = lip * g_s1 * inner_mag
                                + (8.0 * U32 + 2.0 * gamma_n(hw + 4)) * max_slot_ub;
            if (do_slot_center) {
                max_slot_err = 2.0 * per_slot_err
                             + (2.0 * gamma_n(n_valid + 4) + 4.0 * U32) * max_slot_ub
                             + 2.0 * U32 * (max_base_ub + 2.0 * max_slot_ub);
            } else {
                max_slot_err = per_slot_err
                             + 2.0 * U32 * (max_base_ub + max_slot_ub);
            }
            }
        }
    }

    // 3. Apply held-consumable shop_head overrides (--tarot-steps), evaluate legal actions >= N_SLOTS,
    //    optionally anchor override_a / override_a2 to lse_real, then argmax.
    bool bad = false;
    double max_shop_ov_ub = 0.0;
    if (n_shop_ov > 0) {
        if (shop_ov_a == nullptr || shop_ov_z == nullptr) {
            bad = true;
        } else {
            for (int k = 0; k < n_shop_ov; ++k) {
                int a = shop_ov_a[k];
                float z = shop_ov_z[k];
                if (a < 0 || a >= A_DIM || !std::isfinite(z)) { bad = true; break; }
                double az = std::fabs((double)z);
                if (az > max_shop_ov_ub) max_shop_ov_ub = az;
                if (a < N_SLOTS && mask[a]) lg_lt[a] = z;
            }
        }
    }

    alignas(64) float val_ge[A_DIM];
    if (!bad) {
        for (int i = 0; i < n_leg_ge; ++i) {
            int a = leg_ge[i];
            float v;
            if (a == override_a) {
                v = override_z;
            } else if (a == override_a2) {
                v = override_z2;
            } else {
                int found_sh = -1;
                for (int k = 0; k < n_shop_ov; ++k) {
                    if (shop_ov_a[k] == a) { found_sh = k; break; }
                }
                if (found_sh >= 0) {
                    v = shop_ov_z[found_sh];
                } else {
                    v = dot_tw(W->act_w + (size_t)a * (size_t)tw, latent_pi, tw) + W->act_b[a];
                    double ea = g_act * ((double)W->act_w_l2[a] * lat_l2 + (double)W->act_b_abs[a]);
                    if (ea > max_act_err) max_act_err = ea;
                }
            }
            if (!std::isfinite(v)) { bad = true; break; }
            val_ge[i] = v;
        }
    }

    double anchor_err = 0.0;
    const bool do_jm_anc = (jmove_anchor_flag != 0 && override_a >= 0);
    const bool do_hm_anc = (hmove_anchor_flag != 0 && override_a2 >= 0);
    if (!bad && (do_jm_anc || do_hm_anc)) {
        float max_r = -INFINITY;
        int any_r = 0;
        for (int i = 0; i < n_leg_lt; ++i) {
            int a = leg_lt[i];
            if (a == override_a || a == override_a2) continue;
            float v = lg_lt[a];
            if (!std::isfinite(v)) { bad = true; break; }
            if (!any_r || v > max_r) max_r = v;
            any_r = 1;
        }
        if (!bad) {
            for (int i = 0; i < n_leg_ge; ++i) {
                int a = leg_ge[i];
                if (a == override_a || a == override_a2) continue;
                float v = val_ge[i];
                if (!any_r || v > max_r) max_r = v;
                any_r = 1;
            }
        }
        if (!bad && any_r) {
            float sum_e = 0.0f;
            for (int i = 0; i < n_leg_lt; ++i) {
                int a = leg_lt[i];
                if (a == override_a || a == override_a2) continue;
                sum_e += std::exp(lg_lt[a] - max_r);
            }
            for (int i = 0; i < n_leg_ge; ++i) {
                int a = leg_ge[i];
                if (a == override_a || a == override_a2) continue;
                sum_e += std::exp(val_ge[i] - max_r);
            }
            float lse_r = max_r + std::log(sum_e);
            if (!std::isfinite(lse_r)) {
                bad = true;
            } else {
                if (do_jm_anc) {
                    override_z += lse_r;
                    for (int i = 0; i < n_leg_ge; ++i) {
                        if (leg_ge[i] == override_a) val_ge[i] = override_z;
                    }
                }
                if (do_hm_anc) {
                    override_z2 += lse_r;
                    for (int i = 0; i < n_leg_ge; ++i) {
                        if (leg_ge[i] == override_a2) val_ge[i] = override_z2;
                    }
                }
                anchor_err = max_act_err + max_slot_err + 8.0 * U32 * (std::fabs((double)lse_r) + 8.0);
            }
        }
    }

    int best_a = -1;
    float top1 = -1e30f;
    float top2 = -1e30f;
    int seen = 0;

    if (!bad) {
        for (int i = 0; i < n_leg_lt; ++i) {
            int a = leg_lt[i];
            float v = (a == override_a) ? override_z : ((a == override_a2) ? override_z2 : lg_lt[a]);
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
    }
    if (!bad) {
        for (int i = 0; i < n_leg_ge; ++i) {
            int a = leg_ge[i];
            float v = val_ge[i];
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
    }

    // Account for SB3 MaskableCategorical pre-mask logsumexp normalization over ALL 2304 logits (legal + masked):
    // Any masked action with large raw logit inflates L = logsumexp(raw_logits), coarsening float32 ULP of (z - L).
    double max_raw_all_ub = (double)W->max_act_w_l2 * lat_l2
                          + (double)W->max_act_b_abs
                          + max_menu_bias_all
                          + max_slot_raw_ub;
    if (max_shop_ov_ub > max_raw_all_ub) max_raw_all_ub = max_shop_ov_ub;
    if (override_a >= 0) {
        if (!std::isfinite(override_z)) bad = true;
        double oz = std::fabs((double)override_z);
        if (oz > max_raw_all_ub) max_raw_all_ub = oz;
    }
    if (override_a2 >= 0) {
        if (!std::isfinite(override_z2)) bad = true;
        double oz2 = std::fabs((double)override_z2);
        if (oz2 > max_raw_all_ub) max_raw_all_ub = oz2;
    }
    double logsumexp_ub = max_raw_all_ub + 7.75; // log(2304) < 7.7425
    double norm_err = 4.0 * U32 * (max_raw_all_ub + logsumexp_ub + 1.0);
    double err_bound = max_act_err + max_slot_err + norm_err + anchor_err;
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
// Opt-in --fast-amx B=1 actor trunk (sparse LayerNorm(12439) -> Linear(128) -> SiLU -> Linear(128)
// -> SiLU) and shop/pack head in C++ Apple Accelerate AMX. Strictly batch-size invariant (B=1).
// ------------------------------------------------------------------------------------------------
extern "C" int eval_trunk_fast_amx(
    const FastTrunkWeights* __restrict__ T,
    const float* __restrict__ x_act,       // (d_act,) active columns (tails verified zero)
    float* __restrict__ out_latent         // (trunk_w,) output latent_pi
) {
    const int d_pi = T->d_pi;
    const int d_act = T->d_act;
    const int tw = T->trunk_w;
    if (d_act <= 0 || d_act > d_pi || d_act > 8192 || tw <= 0 || tw > MAX_TRUNK_W) return 0;

    // Two-pass fp64 mean & variance over active entries + (d_pi - d_act) zero tail entries
    double sum = 0.0;
    for (int i = 0; i < d_act; ++i) {
        float v = x_act[i];
        if (!std::isfinite(v)) return 0;
        sum += (double)v;
    }
    const double mean = sum / (double)d_pi;
    const int n_tail = d_pi - d_act;
    double var_sum = (double)n_tail * mean * mean;
    for (int i = 0; i < d_act; ++i) {
        double d = (double)x_act[i] - mean;
        var_sum += d * d;
    }
    const double inv_std = 1.0 / std::sqrt(var_sum / (double)d_pi + (double)T->ln_eps);
    const float mean_f = (float)mean;
    const float inv_std_f = (float)inv_std;
    const float c_tail = (float)(-mean * inv_std);

    alignas(64) float ln_buf[8192];
    const float* ln_w = T->ln_w;
    const float* ln_b = T->ln_b;
    for (int i = 0; i < d_act; ++i) {
        ln_buf[i] = ((x_act[i] - mean_f) * inv_std_f) * ln_w[i] + ln_b[i];
    }

    alignas(64) float h1[MAX_TRUNK_W];
    alignas(64) float neg_z[MAX_TRUNK_W];
    alignas(64) float exp_nz[MAX_TRUNK_W];
    cblas_sgemv(CblasRowMajor, CblasNoTrans, tw, d_act, 1.0f, T->w1_act, d_act, ln_buf, 1, 0.0f, h1, 1);
    for (int j = 0; j < tw; ++j) {
        float z = h1[j] + T->b1_eff[j] + c_tail * T->u_tail[j];
        h1[j] = z;
        neg_z[j] = -z;
    }
    int n_tw = tw;
    vvexpf(exp_nz, neg_z, &n_tw);
    for (int j = 0; j < tw; ++j) {
        h1[j] = h1[j] / (1.0f + exp_nz[j]);
    }

    cblas_sgemv(CblasRowMajor, CblasNoTrans, tw, tw, 1.0f, T->w2, tw, h1, 1, 0.0f, out_latent, 1);
    for (int j = 0; j < tw; ++j) {
        float z = out_latent[j] + T->b2[j];
        out_latent[j] = z;
        neg_z[j] = -z;
    }
    vvexpf(exp_nz, neg_z, &n_tw);
    for (int j = 0; j < tw; ++j) {
        float v = out_latent[j] / (1.0f + exp_nz[j]);
        if (!std::isfinite(v)) return 0;
        out_latent[j] = v;
    }
    return 1;
}

extern "C" void eval_shop_fast_amx(
    const FastShopWeights* __restrict__ S,
    const float* __restrict__ latent_pi,   // (128,)
    const float* __restrict__ global_obs,  // (235,)
    const float* __restrict__ joker,       // (8, 15)
    const float* __restrict__ consumable,  // (4, 7)
    const float* __restrict__ entity_cnt,  // (5,)
    const float* __restrict__ shop_item,   // (10, 9)
    const float* __restrict__ shop_base,   // (64, 63)
    const float* __restrict__ shop_cards,  // (32, 15)
    const float* __restrict__ shop_refs,   // (2304, 4)
    const uint8_t* __restrict__ mask,      // (2304,)
    int64_t* __restrict__ out_action,
    float* __restrict__ out_margin,
    float* __restrict__ out_guard
) {
    // 1. Collect populated shop actions & verify every legal action is populated
    int pop_a[A_DIM];
    int n_rows = 0;
    int n_leg_pop = 0;
    int n_leg_tot = 0;
    for (int a = 0; a < A_DIM; ++a) {
        float r0f = shop_refs[a * 4 + 0];
        if (!std::isfinite(r0f)) {
            *out_action = 0; *out_margin = -1.0f; *out_guard = 1e30f; return;
        }
        bool pop = (r0f > 0.5f);
        if (pop) {
            pop_a[n_rows++] = a;
            if (mask[a]) ++n_leg_pop;
        }
        if (mask[a]) ++n_leg_tot;
    }
    if (n_rows == 0 || n_leg_pop == 0 || n_leg_pop != n_leg_tot) {
        *out_action = 0; *out_margin = -1.0f; *out_guard = 1e30f; return;
    }

    if (!std::isfinite(entity_cnt[1]) || !std::isfinite(entity_cnt[3])) {
        *out_action = 0; *out_margin = -1.0f; *out_guard = 1e30f; return;
    }

    const int n_keys = S->n_keys;
    const float* key_emb = S->key_emb;

    // 2. Pooled held-joker key embedding (8 floats)
    alignas(64) float pooled[8];
    std::memset(pooled, 0, sizeof(pooled));
    int n_jk = (int)std::lrintf(entity_cnt[1]);
    if (n_jk < 0) n_jk = 0;
    if (n_jk > 8) n_jk = 8;
    for (int i = 0; i < n_jk; ++i) {
        float kf = joker[i * 15 + 0];
        if (!std::isfinite(kf)) { *out_action = 0; *out_margin = -1.0f; *out_guard = 1e30f; return; }
        int k = (int)std::lrintf(kf * (float)n_keys);
        if (k < 0) k = 0;
        if (k > n_keys) k = n_keys;
        const float* ek = key_emb + (size_t)k * 8;
        for (int j = 0; j < 8; ++j) pooled[j] += ek[j];
    }

    // 3. Offer pool: sum and max over valid shop_item rows (16 + 16 floats)
    alignas(64) float off_tot[16];
    alignas(64) float off_top[16];
    std::memset(off_tot, 0, sizeof(off_tot));
    std::memset(off_top, 0, sizeof(off_top));
    int n_it = (int)std::lrintf(entity_cnt[3]);
    if (n_it < 0) n_it = 0;
    if (n_it > 10) n_it = 10;
    if (n_it > 0) {
        alignas(64) float off_in[10 * 16];
        alignas(64) float off_h[10 * 16];
        for (int i = 0; i < n_it; ++i) {
            const float* row = shop_item + i * 9;
            if (!std::isfinite(row[0])) { *out_action = 0; *out_margin = -1.0f; *out_guard = 1e30f; return; }
            int k = (int)std::lrintf(row[0] * (float)n_keys);
            if (k < 0) k = 0;
            if (k > n_keys) k = n_keys;
            float* dst = off_in + i * 16;
            std::memcpy(dst, key_emb + (size_t)k * 8, 8 * sizeof(float));
            std::memcpy(dst + 8, row + 1, 8 * sizeof(float));
        }
        cblas_sgemm(CblasRowMajor, CblasNoTrans, CblasTrans, n_it, 16, 16, 1.0f, off_in, 16, S->w_off, 16, 0.0f, off_h, 16);
        for (int i = 0; i < n_it; ++i) {
            float* h = off_h + i * 16;
            for (int j = 0; j < 16; ++j) h[j] += S->b_off[j];
        }
        int n_off_el = n_it * 16;
        vvtanhf(off_h, off_h, &n_off_el);
        for (int j = 0; j < 16; ++j) off_top[j] = off_h[j];
        for (int i = 0; i < n_it; ++i) {
            const float* h = off_h + i * 16;
            for (int j = 0; j < 16; ++j) {
                off_tot[j] += h[j];
                if (h[j] > off_top[j]) off_top[j] = h[j];
            }
        }
    }

    // 4. Context projection: shop_ctx(ctx_in) -> (head_w,)
    const int tw = S->trunk_w;
    const int hw = S->head_w;
    if (tw <= 0 || tw > MAX_TRUNK_W || hw <= 0 || hw > MAX_HEAD_W || S->ctx_dim != tw + 423) {
        *out_action = 0; *out_margin = -1.0f; *out_guard = 1e30f; return;
    }
    alignas(64) float ctx_in[MAX_TRUNK_W + 423];
    std::memcpy(ctx_in + 0,        latent_pi,  (size_t)tw * sizeof(float));
    std::memcpy(ctx_in + tw,       global_obs, 235 * sizeof(float));
    std::memcpy(ctx_in + tw + 235, joker,      120 * sizeof(float));
    std::memcpy(ctx_in + tw + 355, consumable,  28 * sizeof(float));
    std::memcpy(ctx_in + tw + 383, pooled,       8 * sizeof(float));
    std::memcpy(ctx_in + tw + 391, off_tot,     16 * sizeof(float));
    std::memcpy(ctx_in + tw + 407, off_top,     16 * sizeof(float));
    alignas(64) float ctx[MAX_HEAD_W];
    cblas_sgemv(CblasRowMajor, CblasNoTrans, hw, S->ctx_dim, 1.0f, S->w_ctx, S->ctx_dim, ctx_in, 1, 0.0f, ctx, 1);

    // 5. Build packed row inputs X (n_rows, 115) and score via shop_row -> tanh -> shop_mid -> tanh -> shop_out
    const int row_in_dim = S->row_in_dim; // 115
    const int key_col = S->key_col;
    const int ncards_col = S->ncards_col;
    alignas(64) float x_stack[128 * 115];
    alignas(64) float h1_stack[128 * MAX_HEAD_W];
    alignas(64) float h2_stack[128 * MAX_HEAD_W];
    std::vector<float> x_vec, h1_vec, h2_vec;
    float* X = x_stack;
    float* H1 = h1_stack;
    float* H2 = h2_stack;
    if (n_rows > 128) {
        x_vec.resize((size_t)n_rows * (size_t)row_in_dim);
        h1_vec.resize((size_t)n_rows * (size_t)hw);
        h2_vec.resize((size_t)n_rows * (size_t)hw);
        X = x_vec.data();
        H1 = h1_vec.data();
        H2 = h2_vec.data();
    }

    alignas(64) float row108[108];
    for (int ri = 0; ri < n_rows; ++ri) {
        int a = pop_a[ri];
        const float* rf = shop_refs + a * 4;
        if (!std::isfinite(rf[1]) || !std::isfinite(rf[2]) || !std::isfinite(rf[3])) {
            *out_action = 0; *out_margin = -1.0f; *out_guard = 1e30f; return;
        }
        int r0 = (int)std::lrintf(rf[0]);
        int r1 = (int)std::lrintf(rf[1]);
        int r2 = (int)std::lrintf(rf[2]);
        int r3 = (int)std::lrintf(rf[3]);
        if (r0 < 1 || r0 > 64 || r1 < 0 || r1 > 32 || r2 < 0 || r2 > 32 || r3 < 0 || r3 > 32) {
            *out_action = 0; *out_margin = -1.0f; *out_guard = 1e30f; return;
        }
        std::memcpy(row108, shop_base + (size_t)(r0 - 1) * 63, 63 * sizeof(float));
        int nc = (r1 > 0) + (r2 > 0) + (r3 > 0);
        row108[ncards_col] = (float)nc / 5.0f;
        int rcs[3] = {r1, r2, r3};
        for (int c = 0; c < 3; ++c) {
            float* cdst = row108 + 63 + c * 15;
            if (rcs[c] > 0) {
                std::memcpy(cdst, shop_cards + (size_t)(rcs[c] - 1) * 15, 15 * sizeof(float));
            } else {
                std::memset(cdst, 0, 15 * sizeof(float));
            }
        }
        float rk_f = row108[key_col];
        if (!std::isfinite(rk_f)) { *out_action = 0; *out_margin = -1.0f; *out_guard = 1e30f; return; }
        int rk = (int)std::lrintf(rk_f);
        if (rk < 0) rk = 0;
        if (rk > n_keys) rk = n_keys;

        float* xd = X + (size_t)ri * (size_t)row_in_dim;
        std::memcpy(xd, row108, (size_t)key_col * sizeof(float));
        std::memcpy(xd + key_col, row108 + key_col + 1, (size_t)(107 - key_col) * sizeof(float));
        std::memcpy(xd + 107, key_emb + (size_t)rk * 8, 8 * sizeof(float));
    }

    cblas_sgemm(CblasRowMajor, CblasNoTrans, CblasTrans, n_rows, hw, row_in_dim, 1.0f, X, row_in_dim, S->w_row, row_in_dim, 0.0f, H1, hw);
    alignas(64) float bias_ctx[MAX_HEAD_W];
    for (int j = 0; j < hw; ++j) bias_ctx[j] = S->b_row[j] + ctx[j];
    for (int ri = 0; ri < n_rows; ++ri) {
        float* h = H1 + (size_t)ri * (size_t)hw;
        for (int j = 0; j < hw; ++j) h[j] += bias_ctx[j];
    }
    int n_h_el = n_rows * hw;
    vvtanhf(H1, H1, &n_h_el);

    cblas_sgemm(CblasRowMajor, CblasNoTrans, CblasTrans, n_rows, hw, hw, 1.0f, H1, hw, S->w_mid, hw, 0.0f, H2, hw);
    for (int ri = 0; ri < n_rows; ++ri) {
        float* h = H2 + (size_t)ri * (size_t)hw;
        for (int j = 0; j < hw; ++j) h[j] += S->b_mid[j];
    }
    vvtanhf(H2, H2, &n_h_el);

    // 6. Linear output + argmax + SB3 pre-mask logsumexp guard across ALL populated rows
    int best_a = -1;
    float top1 = -1e30f;
    float top2 = -1e30f;
    float max_all_z = -1e30f;
    int seen = 0;
    for (int ri = 0; ri < n_rows; ++ri) {
        const float* h = H2 + (size_t)ri * (size_t)hw;
        float dot = 0.0f;
        for (int j = 0; j < hw; ++j) dot += h[j] * S->w_out[j];
        float z = dot + S->b_out;
        if (!std::isfinite(z)) {
            *out_action = 0; *out_margin = -1.0f; *out_guard = 1e30f; return;
        }
        if (z > max_all_z) max_all_z = z;
        int a = pop_a[ri];
        if (mask[a]) {
            if (seen == 0 || z > top1) {
                if (seen > 0) top2 = top1;
                top1 = z;
                best_a = a;
            } else if (z > top2) {
                top2 = z;
            }
            ++seen;
        }
    }
    double lse_ub = std::fabs((double)max_all_z) + 7.75;
    double norm_guard = 8.0 * U32 * (std::fabs((double)top1) + lse_ub + 1.0);
    if (seen == 0 || !std::isfinite(top1) || !std::isfinite(max_all_z) || ((double)top1 - lse_ub) <= -1e7) {
        *out_action = 0; *out_margin = -1.0f; *out_guard = 1e30f;
    } else {
        *out_action = (int64_t)best_a;
        *out_margin = (seen == 1) ? 1e9f : (top1 - top2);
        *out_guard = (float)norm_guard;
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
