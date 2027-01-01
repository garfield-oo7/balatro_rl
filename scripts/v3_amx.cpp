// Apple Silicon (M5 Pro) exact-float32 AMX + NEON + Accelerate + GCD rollout actor & buffer helpers for V3Policy.
//
// Compiled on demand by scripts/v3_amx.py into ~/.cache/balatro_rl/v3_amx_<sha256>.dylib with:
//   clang++ -std=c++17 -O3 -mcpu=native -ffp-contract=fast -shared -fPIC -DACCELERATE_NEW_LAPACK -framework Accelerate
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
#include <mach/mach_time.h>
#include <pthread.h>
#include <pthread/qos.h>
#include <sched.h>
#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <memory>
#include <vector>

#include "v3_copier.h"

// Persistent low-latency spinning pthread pool for AMX/NEON rollout tasks (zero GCD wakeup overhead,
// bounded thread count for multi-copy scaling, parks on condvar after ~250 us idle so 0% CPU during GPU training).
namespace {

inline uint64_t monotonic_ns() {
    static mach_timebase_info_data_t tb = {0, 0};
    if (tb.denom == 0) mach_timebase_info(&tb);
    return mach_absolute_time() * tb.numer / tb.denom;
}

using TaskFn = void (*)(void*, int);

class AMXPool {
public:
    explicit AMXPool(int n_threads) : n_threads_(std::max(1, std::min(n_threads, 8))) {
        pthread_mutex_init(&submit_mu_, nullptr);
        pthread_mutex_init(&mu_, nullptr);
        pthread_cond_init(&cv_, nullptr);
        workers_.reserve((size_t)(n_threads_ - 1));
        pthread_attr_t attr;
        pthread_attr_init(&attr);
        pthread_attr_setstacksize(&attr, 2 * 1024 * 1024);
        for (int k = 1; k < n_threads_; ++k) {
            pthread_t th;
            auto* arg = new WorkerArg{this, k};
            if (pthread_create(&th, &attr, &AMXPool::worker_entry, arg) == 0) {
                workers_.push_back(th);
            } else {
                delete arg;
            }
        }
        pthread_attr_destroy(&attr);
        n_threads_ = (int)workers_.size() + 1;
    }

    ~AMXPool() {
        pthread_mutex_lock(&mu_);
        quit_.store(true, std::memory_order_release);
        pthread_cond_broadcast(&cv_);
        pthread_mutex_unlock(&mu_);
        for (pthread_t th : workers_) {
            pthread_join(th, nullptr);
        }
        pthread_cond_destroy(&cv_);
        pthread_mutex_destroy(&mu_);
        pthread_mutex_destroy(&submit_mu_);
    }

    int threads() const { return n_threads_; }

    void run(int n_tasks, TaskFn fn, void* ctx) {
        if (n_tasks <= 0) return;
        if (n_tasks == 1 || n_threads_ <= 1) {
            for (int i = 0; i < n_tasks; ++i) fn(ctx, i);
            return;
        }
        struct SubmitLock {
            pthread_mutex_t* m;
            explicit SubmitLock(pthread_mutex_t* mu) : m(mu) { pthread_mutex_lock(m); }
            ~SubmitLock() { pthread_mutex_unlock(m); }
        } guard(&submit_mu_);
        fn_ = fn;
        ctx_ = ctx;
        n_tasks_ = n_tasks;
        next_task_.store(0, std::memory_order_relaxed);
        uint64_t g = ++gen_;
        open_.store(g, std::memory_order_seq_cst);
        if (sleeping_.load(std::memory_order_seq_cst) > 0) {
            pthread_mutex_lock(&mu_);
            pthread_cond_broadcast(&cv_);
            pthread_mutex_unlock(&mu_);
        }
        // Caller participates as worker 0
        drain_tasks(fn, ctx, n_tasks);
        open_.store(0, std::memory_order_seq_cst);
        if (active_.load(std::memory_order_seq_cst) != 0) {
            uint64_t t0 = monotonic_ns();
            while (active_.load(std::memory_order_acquire) != 0) {
                for (int s = 0; s < 32; ++s) {
                    if (active_.load(std::memory_order_acquire) == 0) return;
                    asm volatile("yield" ::: "memory");
                }
                if (monotonic_ns() - t0 > 30000ULL) {
                    sched_yield();
                }
            }
        }
    }

private:
    struct WorkerArg { AMXPool* pool; int id; };

    inline void drain_tasks(TaskFn fn, void* ctx, int n_tasks) {
        for (;;) {
            int i = next_task_.fetch_add(1, std::memory_order_relaxed);
            if (i >= n_tasks) break;
            fn(ctx, i);
        }
    }

    static void* worker_entry(void* p) {
        auto* arg = static_cast<WorkerArg*>(p);
        AMXPool* self = arg->pool;
        delete arg;
        pthread_set_qos_class_self_np(QOS_CLASS_USER_INTERACTIVE, 0);
        self->worker_loop();
        return nullptr;
    }

    void worker_loop() {
        uint64_t seen = 0;
        for (;;) {
            uint64_t g = wait_for_job(seen);
            if (g == 0) return;
            seen = g;
            active_.fetch_add(1, std::memory_order_seq_cst);
            if (open_.load(std::memory_order_seq_cst) == g) {
                drain_tasks(fn_, ctx_, n_tasks_);
            }
            active_.fetch_sub(1, std::memory_order_release);
        }
    }

    uint64_t wait_for_job(uint64_t seen) {
        for (;;) {
            uint64_t g = open_.load(std::memory_order_acquire);
            if (g != 0 && g != seen) return g;
            if (quit_.load(std::memory_order_acquire)) return 0;

            uint64_t t0 = monotonic_ns();
            // Short busy spin (~15 us) then yield spin (~100 us) so workers stay hot across Ping-Pong
            // half-step turnarounds while parking quickly during GPU training.
            for (;;) {
                for (int s = 0; s < 64; ++s) {
                    g = open_.load(std::memory_order_acquire);
                    if (g != 0 && g != seen) return g;
                    if (quit_.load(std::memory_order_acquire)) return 0;
                    asm volatile("yield" ::: "memory");
                }
                uint64_t dt = monotonic_ns() - t0;
                if (dt >= 15000ULL) break;
            }
            while (monotonic_ns() - t0 < 100000ULL) {
                g = open_.load(std::memory_order_acquire);
                if (g != 0 && g != seen) return g;
                if (quit_.load(std::memory_order_acquire)) return 0;
                sched_yield();
            }
            // Park until signaled
            pthread_mutex_lock(&mu_);
            sleeping_.fetch_add(1, std::memory_order_seq_cst);
            for (;;) {
                g = open_.load(std::memory_order_seq_cst);
                if (g != 0 && g != seen) {
                    sleeping_.fetch_sub(1, std::memory_order_relaxed);
                    pthread_mutex_unlock(&mu_);
                    return g;
                }
                if (quit_.load(std::memory_order_acquire)) {
                    sleeping_.fetch_sub(1, std::memory_order_relaxed);
                    pthread_mutex_unlock(&mu_);
                    return 0;
                }
                pthread_cond_wait(&cv_, &mu_);
            }
        }
    }

    int n_threads_;
    std::vector<pthread_t> workers_;
    alignas(128) std::atomic<uint64_t> open_{0};
    alignas(128) std::atomic<int> active_{0};
    alignas(128) std::atomic<int> next_task_{0};
    alignas(128) std::atomic<int> sleeping_{0};
    std::atomic<bool> quit_{false};
    uint64_t gen_{0};
    TaskFn fn_{nullptr};
    void* ctx_{nullptr};
    int n_tasks_{0};
    pthread_mutex_t submit_mu_;
    pthread_mutex_t mu_;
    pthread_cond_t cv_;
};

AMXPool& global_amx_pool() {
    static int n_th = []() {
        const char* env = std::getenv("BALATRO_AMX_THREADS");
        if (env && env[0]) {
            int v = std::atoi(env);
            if (v >= 1 && v <= 8) return v;
        }
        return 2;
    }();
    static AMXPool pool(n_th);
    return pool;
}

template <typename F>
inline void pool_for(int n_tasks, int use_par, F&& body) {
    if (!use_par || n_tasks <= 1) {
        for (int i = 0; i < n_tasks; ++i) body(i);
        return;
    }
    auto thunk = [](void* ctx, int i) {
        (*static_cast<F*>(ctx))(i);
    };
    global_amx_pool().run(n_tasks, thunk, static_cast<void*>(&body));
}

} // namespace

struct ActorWeights {
    int d_pi;        // 12439
    int d_pi_act;    // 3099
    int d_vf;        // 1055 (or 1199 for hw=128 + jm)
    int d_vf_flat;   // 895 (or 935)
    int n_actions;   // 2304
    int n_keys;      // 299 (NUM_CENTER_KEYS)
    int trunk_w;     // 128 or 256
    int head_w;      // 64 or 128
    float pi_ln_eps;
    float vf_ln_eps;

    // Actor trunk (pre-folded active/zero, pre-transposed for fast AMX CblasNoTrans)
    const float* pi_ln_w_act;     // (d_pi_act,)
    const float* pi_ln_b_act;     // (d_pi_act,)
    const float* pi_lin1_w_act_T; // (d_pi_act, 128) row-major
    const float* pi_lin1_w_act_T0;// (d_pi_act, 64) row-major (cols 0..63 for balanced pool2)
    const float* pi_lin1_w_act_T1;// (d_pi_act, 64) row-major (cols 64..127 for balanced pool2)
    const float* pi_lin1_b_eff;   // (128,) = lin1.bias + W_zero @ ln_b_zero
    const float* pi_wz_gamma;     // (128,) = W_zero @ ln_w_zero
    const float* pi_lin2_w_T;     // (128, 128) row-major
    const float* pi_lin2_b;       // (128,)

    // Critic trunk (pre-transposed for fast AMX CblasNoTrans)
    const float* vf_key_emb;    // (n_keys + 1, 8)
    const float* vf_ln_w;       // (d_vf,)
    const float* vf_ln_b;       // (d_vf,)
    const float* vf_lin1_w_T;   // (d_vf, 128) row-major
    const float* vf_lin1_w_T0;  // (d_vf, 64) row-major
    const float* vf_lin1_w_T1;  // (d_vf, 64) row-major
    const float* vf_lin1_b;     // (128,)
    const float* vf_lin2_w_T;   // (128, 128) row-major
    const float* vf_lin2_b;     // (128,)
    const float* val_w;         // (128,)
    float        val_b;

    // Action net + menu (A-AMX1: compact 436-col Hand GEMM + row-major sparse dot for >=436 & Other)
    const float* act_w_T;       // (128, 2304) row-major (kept for compatibility)
    const float* act_w_436_T;   // (128, 436) row-major
    const float* act_w_row;     // (2304, 128) row-major
    const float* act_b;         // (2304,)
    const float* menu_w;        // (5,)

    // Slot head (pre-sliced & transposed)
    const float* s_w_sum;       // (64, 15)
    const float* s_w_pm_menu_T; // (20, 64) = [w_max.T (15, 64); w_menu.T (5, 64)]
    const float* s_w_smk;       // (64, 17) = w_sel - w_kept
    const float* s_w_kept;      // (64, 17)
    const float* s_w_lat;       // (64, 128)
    const float* s_lay_proj;    // (36, 436, 64)
    const float* s_lay_bias;    // (10, 64) L1-resident unique (kind, cnt) rows of s_lay_proj
    const float* s_w2;          // (64,)
    float        s_b2;

    // Static slot tables
    const uint8_t* card_idx;      // (36, 436, 5)
    const uint8_t* card_cnt;      // (36, 436)
    const uint8_t* slot_bias_idx; // (36, 436) values 0..9 indexing s_lay_bias
    const int32_t* lay_nslots;    // (36,)
    const int16_t* combo_parent;  // (9, 218) tree-DP parent index (-1 for cnt==1)
    const uint8_t* combo_added;   // (9, 218) added card index 0..7 for tree-DP
    int            fast_tanh;     // 0 = exact vvtanhf + stock slot_head; 1 = B2 NEON fast_tanhf + O-2 paired slot_head
    int            w_menu_nonfinite; // 1 if any element of slot_head[0].weight[:, 67:72] is non-finite (disables 0-skip)
    int            slot_act;      // 0 = tanh, 1 = softsign, 2 = leaky_relu(0.1), 3 = hardtanh, 4 = silu
    int            fast_silu;     // 1 = opt-in NEON fast_silu_vec in the fused slot head (slot_act == 4 only)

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
    const float* vf_shop_row_w;   // (64, 115)
    const float* vf_shop_row_w_T; // (115, 64) row-major (A-AMX4 CblasNoTrans)
    const float* vf_shop_row_b;   // (64,)
    const float* pi_key_emb;      // (n_keys + 1, 8)
    const float* shop_offer_w;    // (16, 16)
    const float* shop_offer_b;    // (16,)
    const float* shop_ctx_w;      // (64, 551)
    const float* shop_row_w;      // (64, 115)
    const float* shop_row_w_T;    // (115, 64) row-major (A-AMX4 CblasNoTrans)
    const float* shop_row_b;      // (64,)
    const float* shop_mid_w;      // (64, 64)
    const float* shop_mid_w_T;    // (64, 64) row-major (A-AMX4 CblasNoTrans)
    const float* shop_mid_b;      // (64,)
    const float* shop_out_w;      // (64,)
    float        shop_out_b;

    // Move head (--joker-moves, optional: has_move_head == 0 leaves everything as before)
    int          has_move_head;
    const float* move_row_w;    // (64, 83)
    const float* move_row_b;    // (64,)
    const float* move_ctx_w;    // (64, 128)
    const float* move_mid_w;    // (64, 64)
    const float* move_mid_b;    // (64,)
    const float* move_out_w;    // (64,)
    float        move_out_b;

    // Two-step tarot/spectral targeting (--tarot-steps)
    int          has_tarot_steps;

    // Hand move head (--hand-moves, optional: has_hmove_head == 0 leaves everything as before)
    int          has_hmove_head;
    const float* hmove_row_w;    // (hw, 99)
    const float* hmove_row_b;    // (hw,)
    const float* hmove_ctx_w;    // (hw, tw)
    const float* hmove_mid_w;    // (hw, hw)
    const float* hmove_mid_b;    // (hw,)
    const float* hmove_out_w;    // (hw,)
    float        hmove_out_b;
    int          hmove_anchor;
    int          jmove_anchor;
    int          slot_center;
    int          has_move_phase_bias;
    float        move_phase_b[4];
    float        hmove_phase_b[4];
    int          compact_actor;
    const float* actor_jk_emb;  // (n_keys + 1, 8) when compact_actor != 0

    // Copier facts (--copier-facts; copier_compat == nullptr leaves everything as before). Tables are (hw, 25).
    const uint8_t* copier_compat;
    int            copier_blueprint;
    int            copier_brainstorm;
    const float*   vf_copy_w;
    const float*   copy_shop_w;
    const float*   copy_move_w;

    copier::Table copier_table() const { return {copier_compat, n_keys, copier_blueprint, copier_brainstorm}; }
};

static constexpr int MAX_CHUNK = 16;
static constexpr int MAX_TRUNK_W = 256;
static constexpr int MAX_HEAD_W = 128;
static constexpr int N_SLOTS = 436;
static constexpr int A_DIM = 2304;
static constexpr int ROW_W = 108;
static constexpr int ROW_IN_W = 115;
static constexpr int MOVE_JOKERS_N = 16;
static constexpr int MOVE_REFS_N = 32;
static constexpr int MOVE_REFS_W = 5;
static constexpr int MOVE_ROW_IN_W = 83;
static constexpr int HMOVE_SLOTS_N = 32;
static constexpr int HMOVE_REFS_N = 32;
static constexpr int HMOVE_REFS_W = 5;
static constexpr int HMOVE_ROW_IN_W = 99;

static inline float32x4_t softsign_vec(float32x4_t x) {
    // Exact IEEE-754 float32 softsign: x / (1 + |x|). Propagates NaN -> NaN and +-Inf -> NaN.
    return vdivq_f32(x, vaddq_f32(vdupq_n_f32(1.0f), vabsq_f32(x)));
}

static inline float32x4_t leaky_relu_vec(float32x4_t x) {
    // Exact IEEE-754 LeakyReLU(0.1). NaN > 0 is false -> 0.1f * NaN = NaN.
    return vbslq_f32(vcgtq_f32(x, vdupq_n_f32(0.0f)), x, vmulq_f32(x, vdupq_n_f32(0.1f)));
}

static inline float32x4_t hardtanh_vec(float32x4_t x) {
    // Exact IEEE-754 Hardtanh(-1, 1) with explicit NaN preservation.
    float32x4_t c = vminq_f32(vmaxq_f32(x, vdupq_n_f32(-1.0f)), vdupq_n_f32(1.0f));
    return vbslq_f32(vceqq_f32(x, x), c, x);
}

static inline float32x4_t fast_silu_vec(float32x4_t x) {
    // Opt-in (BALATRO_AMX_FAST_SILU=1) SiLU: x / (1 + 2^y), y = -x log2(e), with 2^y from a degree-5 minimax
    // polynomial on the fractional part and the exponent bits. y is clamped to [-30, 126], so x > 20.8 gives x
    // within float rounding and x < -88 gives 0. NaN stays NaN, +Inf gives +Inf, -Inf gives 0.
    const float32x4_t v_nlog2e = vdupq_n_f32(-1.44269504088896341f);
    const float32x4_t v_ylo    = vdupq_n_f32(-30.0f);
    const float32x4_t v_yhi    = vdupq_n_f32(126.0f);
    const float32x4_t v_one    = vdupq_n_f32(1.0f);
    const float32x4_t v_zero   = vdupq_n_f32(0.0f);
    const float32x4_t v_xlo    = vdupq_n_f32(-88.0f);
    const float32x4_t c1 = vdupq_n_f32(0.6931471166f);
    const float32x4_t c2 = vdupq_n_f32(0.2402233684f);
    const float32x4_t c3 = vdupq_n_f32(0.05550512847f);
    const float32x4_t c4 = vdupq_n_f32(0.009666246926f);
    const float32x4_t c5 = vdupq_n_f32(0.001333200887f);
    float32x4_t yc = vminq_f32(vmaxq_f32(vmulq_f32(x, v_nlog2e), v_ylo), v_yhi);
    float32x4_t kf = vrndnq_f32(yc);
    float32x4_t r  = vsubq_f32(yc, kf);
    float32x4_t p  = vfmaq_f32(c4, c5, r);
    p = vfmaq_f32(c3, p, r);
    p = vfmaq_f32(c2, p, r);
    p = vfmaq_f32(c1, p, r);
    p = vfmaq_f32(v_one, p, r);
    float32x4_t sc = vreinterpretq_f32_s32(vshlq_n_s32(vaddq_s32(vcvtq_s32_f32(kf), vdupq_n_s32(127)), 23));
    return vbslq_f32(vcltq_f32(x, v_xlo), v_zero, vdivq_f32(x, vfmaq_f32(v_one, p, sc)));
}

static inline float32x4_t fast_tanhf_vec(float32x4_t x) {
    // Exact Gauss continued-fraction Pade [13/12] (all strictly positive coefficients -> zero cancellation),
    // Estrin-evaluated in NEON FMA with vrecpeq_f32 + 2 Newton-Raphson refinement steps.
    // Clamps |x| >= 9.011f (and +-Inf) to exact +-1.0f, preserves +-0.0f, and preserves NaN -> NaN via vceqq_f32.
    const float32x4_t v_one = vdupq_n_f32(1.0f);
    const float32x4_t v_sat = vdupq_n_f32(9.011f);
    const float32x4_t p0 = vdupq_n_f32(1.000000000e+00f);
    const float32x4_t p1 = vdupq_n_f32(1.466666667e-01f);
    const float32x4_t p2 = vdupq_n_f32(5.217391304e-03f);
    const float32x4_t p3 = vdupq_n_f32(6.625258799e-05f);
    const float32x4_t p4 = vdupq_n_f32(3.228683625e-07f);
    const float32x4_t p5 = vdupq_n_f32(5.179706351e-10f);
    const float32x4_t p6 = vdupq_n_f32(1.264885556e-13f);
    const float32x4_t q0 = vdupq_n_f32(1.000000000e+00f);
    const float32x4_t q1 = vdupq_n_f32(4.800000000e-01f);
    const float32x4_t q2 = vdupq_n_f32(3.188405797e-02f);
    const float32x4_t q3 = vdupq_n_f32(6.625258799e-04f);
    const float32x4_t q4 = vdupq_n_f32(5.230467473e-06f);
    const float32x4_t q5 = vdupq_n_f32(1.519380530e-08f);
    const float32x4_t q6 = vdupq_n_f32(1.151045856e-11f);

    float32x4_t ax = vabsq_f32(x);
    float32x4_t xc = vminnmq_f32(ax, v_sat);
    float32x4_t u  = vmulq_f32(xc, xc);
    float32x4_t u2 = vmulq_f32(u, u);
    float32x4_t p01 = vfmaq_f32(p0, p1, u);
    float32x4_t p23 = vfmaq_f32(p2, p3, u);
    float32x4_t p45 = vfmaq_f32(p4, p5, u);
    float32x4_t p = vfmaq_f32(p01, vfmaq_f32(p23, vfmaq_f32(p45, p6, u2), u2), u2);
    float32x4_t q01 = vfmaq_f32(q0, q1, u);
    float32x4_t q23 = vfmaq_f32(q2, q3, u);
    float32x4_t q45 = vfmaq_f32(q4, q5, u);
    float32x4_t q = vfmaq_f32(q01, vfmaq_f32(q23, vfmaq_f32(q45, q6, u2), u2), u2);
    float32x4_t inv = vrecpeq_f32(q);
    inv = vmulq_f32(inv, vrecpsq_f32(q, inv));
    inv = vmulq_f32(inv, vrecpsq_f32(q, inv));
    float32x4_t y = vbslq_f32(vcgeq_f32(ax, v_sat), v_one, vmulq_f32(vmulq_f32(xc, p), inv));
    uint32x4_t sign_bit = vandq_u32(vreinterpretq_u32_f32(x), vdupq_n_u32(0x80000000u));
    float32x4_t y_signed = vreinterpretq_f32_u32(vorrq_u32(vreinterpretq_u32_f32(y), sign_bit));
    uint32x4_t not_nan = vceqq_f32(x, x);
    return vbslq_f32(not_nan, y_signed, x);
}

static inline void fast_tanhf_inplace(float* x, int n) {
    int i = 0;
    for (; i + 16 <= n; i += 16) {
        vst1q_f32(x + i +  0, fast_tanhf_vec(vld1q_f32(x + i +  0)));
        vst1q_f32(x + i +  4, fast_tanhf_vec(vld1q_f32(x + i +  4)));
        vst1q_f32(x + i +  8, fast_tanhf_vec(vld1q_f32(x + i +  8)));
        vst1q_f32(x + i + 12, fast_tanhf_vec(vld1q_f32(x + i + 12)));
    }
    for (; i + 4 <= n; i += 4) {
        vst1q_f32(x + i, fast_tanhf_vec(vld1q_f32(x + i)));
    }
    if (i < n) {
        float tmp[4] = {0.0f, 0.0f, 0.0f, 0.0f};
        int rem = n - i;
        for (int k = 0; k < rem; ++k) tmp[k] = x[i + k];
        vst1q_f32(tmp, fast_tanhf_vec(vld1q_f32(tmp)));
        for (int k = 0; k < rem; ++k) x[i + k] = tmp[k];
    }
}

static inline float fast_tanh_dot_w(const float* __restrict__ h, const float* __restrict__ w2, int hw) {
    float32x4_t acc0 = vmulq_f32(fast_tanhf_vec(vld1q_f32(h +  0)), vld1q_f32(w2 +  0));
    float32x4_t acc1 = vmulq_f32(fast_tanhf_vec(vld1q_f32(h +  4)), vld1q_f32(w2 +  4));
    float32x4_t acc2 = vmulq_f32(fast_tanhf_vec(vld1q_f32(h +  8)), vld1q_f32(w2 +  8));
    float32x4_t acc3 = vmulq_f32(fast_tanhf_vec(vld1q_f32(h + 12)), vld1q_f32(w2 + 12));
    for (int j = 16; j < hw; j += 16) {
        acc0 = vfmaq_f32(acc0, fast_tanhf_vec(vld1q_f32(h + j +  0)), vld1q_f32(w2 + j +  0));
        acc1 = vfmaq_f32(acc1, fast_tanhf_vec(vld1q_f32(h + j +  4)), vld1q_f32(w2 + j +  4));
        acc2 = vfmaq_f32(acc2, fast_tanhf_vec(vld1q_f32(h + j +  8)), vld1q_f32(w2 + j +  8));
        acc3 = vfmaq_f32(acc3, fast_tanhf_vec(vld1q_f32(h + j + 12)), vld1q_f32(w2 + j + 12));
    }
    return vaddvq_f32(vaddq_f32(vaddq_f32(acc0, acc1), vaddq_f32(acc2, acc3)));
}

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

static inline float neon_dot_w(const float* __restrict__ a, const float* __restrict__ b, int n) {
    float32x4_t acc0 = vmulq_f32(vld1q_f32(a +  0), vld1q_f32(b +  0));
    float32x4_t acc1 = vmulq_f32(vld1q_f32(a +  4), vld1q_f32(b +  4));
    float32x4_t acc2 = vmulq_f32(vld1q_f32(a +  8), vld1q_f32(b +  8));
    float32x4_t acc3 = vmulq_f32(vld1q_f32(a + 12), vld1q_f32(b + 12));
    for (int j = 16; j < n; j += 16) {
        acc0 = vfmaq_f32(acc0, vld1q_f32(a + j +  0), vld1q_f32(b + j +  0));
        acc1 = vfmaq_f32(acc1, vld1q_f32(a + j +  4), vld1q_f32(b + j +  4));
        acc2 = vfmaq_f32(acc2, vld1q_f32(a + j +  8), vld1q_f32(b + j +  8));
        acc3 = vfmaq_f32(acc3, vld1q_f32(a + j + 12), vld1q_f32(b + j + 12));
    }
    return vaddvq_f32(vaddq_f32(vaddq_f32(acc0, acc1), vaddq_f32(acc2, acc3)));
}

// A-AMX3: Single-pass NEON fp64-accum LayerNorm (eliminates separate variance pass!).
// - When d_act < d_total (sparse actor LN: 3099/12439 <= 0.25), Cauchy-Schwarz guarantees E[x^2] >= 4*mean^2,
//   so E[x^2] - mean^2 in fp64 has zero catastrophic cancellation.
// - When d_act == d_total (dense critic LN: 1055), shifts by anchor c = x[0] so even huge-offset inputs have zero cancellation.
// - Preserves NaN/Inf propagation faithfully.
static inline void neon_ln_normalize(
    const float* x,
    const float* __restrict__ lw,
    const float* __restrict__ lb,
    float* y,
    int d_act, float mean, float rstd
) {
    float32x4_t vmean = vdupq_n_f32(mean);
    float32x4_t vrstd = vdupq_n_f32(rstd);
    int i = 0;
    for (; i + 16 <= d_act; i += 16) {
        float32x4_t x0 = vmulq_f32(vsubq_f32(vld1q_f32(x + i +  0), vmean), vrstd);
        float32x4_t x1 = vmulq_f32(vsubq_f32(vld1q_f32(x + i +  4), vmean), vrstd);
        float32x4_t x2 = vmulq_f32(vsubq_f32(vld1q_f32(x + i +  8), vmean), vrstd);
        float32x4_t x3 = vmulq_f32(vsubq_f32(vld1q_f32(x + i + 12), vmean), vrstd);
        vst1q_f32(y + i +  0, vfmaq_f32(vld1q_f32(lb + i +  0), x0, vld1q_f32(lw + i +  0)));
        vst1q_f32(y + i +  4, vfmaq_f32(vld1q_f32(lb + i +  4), x1, vld1q_f32(lw + i +  4)));
        vst1q_f32(y + i +  8, vfmaq_f32(vld1q_f32(lb + i +  8), x2, vld1q_f32(lw + i +  8)));
        vst1q_f32(y + i + 12, vfmaq_f32(vld1q_f32(lb + i + 12), x3, vld1q_f32(lw + i + 12)));
    }
    for (; i + 4 <= d_act; i += 4) {
        float32x4_t xh = vmulq_f32(vsubq_f32(vld1q_f32(x + i), vmean), vrstd);
        vst1q_f32(y + i, vfmaq_f32(vld1q_f32(lb + i), xh, vld1q_f32(lw + i)));
    }
    for (; i < d_act; ++i) {
        y[i] = (x[i] - mean) * rstd * lw[i] + lb[i];
    }
}

static inline void neon_copy_accum_f64(
    const float* __restrict__ src,
    float* __restrict__ dst,
    int n,
    double& sum_out,
    double& sum2_out
) {
    float64x2_t s0 = vdupq_n_f64(0.0), s1 = vdupq_n_f64(0.0);
    float64x2_t s2 = vdupq_n_f64(0.0), s3 = vdupq_n_f64(0.0);
    float64x2_t q0 = vdupq_n_f64(0.0), q1 = vdupq_n_f64(0.0);
    float64x2_t q2 = vdupq_n_f64(0.0), q3 = vdupq_n_f64(0.0);
    int i = 0;
    for (; i + 8 <= n; i += 8) {
        float32x4_t v0 = vld1q_f32(src + i);
        float32x4_t v1 = vld1q_f32(src + i + 4);
        vst1q_f32(dst + i, v0);
        vst1q_f32(dst + i + 4, v1);
        float64x2_t d0 = vcvt_f64_f32(vget_low_f32(v0));
        float64x2_t d1 = vcvt_high_f64_f32(v0);
        float64x2_t d2 = vcvt_f64_f32(vget_low_f32(v1));
        float64x2_t d3 = vcvt_high_f64_f32(v1);
        s0 = vaddq_f64(s0, d0); q0 = vfmaq_f64(q0, d0, d0);
        s1 = vaddq_f64(s1, d1); q1 = vfmaq_f64(q1, d1, d1);
        s2 = vaddq_f64(s2, d2); q2 = vfmaq_f64(q2, d2, d2);
        s3 = vaddq_f64(s3, d3); q3 = vfmaq_f64(q3, d3, d3);
    }
    double sum = vaddvq_f64(vaddq_f64(vaddq_f64(s0, s1), vaddq_f64(s2, s3)));
    double sq  = vaddvq_f64(vaddq_f64(vaddq_f64(q0, q1), vaddq_f64(q2, q3)));
    for (; i < n; ++i) {
        float f = src[i];
        dst[i] = f;
        double d = (double)f;
        sum += d;
        sq += d * d;
    }
    sum_out += sum;
    sum2_out += sq;
}

static inline void neon_sparse_ln_row(
    const float* x,
    const float* __restrict__ lw,
    const float* __restrict__ lb,
    float* y,
    int d_act, int d_total, float eps,
    float* __restrict__ out_zscale
) {
    const double inv_D = 1.0 / (double)d_total;
    if (d_act == d_total && d_act > 0) {
        // Dense shifted single-pass fp64 (zero catastrophic cancellation even for huge constant offset).
        const double c = (double)x[0];
        const float64x2_t vc = vdupq_n_f64(c);
        float64x2_t s0 = vdupq_n_f64(0.0), s1 = vdupq_n_f64(0.0);
        float64x2_t s2 = vdupq_n_f64(0.0), s3 = vdupq_n_f64(0.0);
        float64x2_t q0 = vdupq_n_f64(0.0), q1 = vdupq_n_f64(0.0);
        float64x2_t q2 = vdupq_n_f64(0.0), q3 = vdupq_n_f64(0.0);
        int i = 0;
        for (; i + 8 <= d_act; i += 8) {
            float32x4_t v0 = vld1q_f32(x + i);
            float32x4_t v1 = vld1q_f32(x + i + 4);
            float64x2_t d0 = vsubq_f64(vcvt_f64_f32(vget_low_f32(v0)), vc);
            float64x2_t d1 = vsubq_f64(vcvt_high_f64_f32(v0), vc);
            float64x2_t d2 = vsubq_f64(vcvt_f64_f32(vget_low_f32(v1)), vc);
            float64x2_t d3 = vsubq_f64(vcvt_high_f64_f32(v1), vc);
            s0 = vaddq_f64(s0, d0); q0 = vfmaq_f64(q0, d0, d0);
            s1 = vaddq_f64(s1, d1); q1 = vfmaq_f64(q1, d1, d1);
            s2 = vaddq_f64(s2, d2); q2 = vfmaq_f64(q2, d2, d2);
            s3 = vaddq_f64(s3, d3); q3 = vfmaq_f64(q3, d3, d3);
        }
        double s1_tot = vaddvq_f64(vaddq_f64(vaddq_f64(s0, s1), vaddq_f64(s2, s3)));
        double s2_tot = vaddvq_f64(vaddq_f64(vaddq_f64(q0, q1), vaddq_f64(q2, q3)));
        for (; i < d_act; ++i) {
            double d = (double)x[i] - c;
            s1_tot += d;
            s2_tot += d * d;
        }
        double dm = s1_tot * inv_D;
        double var_d = s2_tot * inv_D - dm * dm;
        if (var_d < 0.0 && std::isfinite(var_d)) var_d = 0.0;
        float mean = (float)(c + dm);
        float rstd = 1.0f / std::sqrt((float)var_d + eps);
        if (out_zscale) *out_zscale = -mean * rstd;
        neon_ln_normalize(x, lw, lb, y, d_act, mean, rstd);
        return;
    }

    float64x2_t s0 = vdupq_n_f64(0.0), s1 = vdupq_n_f64(0.0);
    float64x2_t s2 = vdupq_n_f64(0.0), s3 = vdupq_n_f64(0.0);
    float64x2_t q0 = vdupq_n_f64(0.0), q1 = vdupq_n_f64(0.0);
    float64x2_t q2 = vdupq_n_f64(0.0), q3 = vdupq_n_f64(0.0);
    int i = 0;
    for (; i + 8 <= d_act; i += 8) {
        float32x4_t v0 = vld1q_f32(x + i);
        float32x4_t v1 = vld1q_f32(x + i + 4);
        float64x2_t d0 = vcvt_f64_f32(vget_low_f32(v0));
        float64x2_t d1 = vcvt_high_f64_f32(v0);
        float64x2_t d2 = vcvt_f64_f32(vget_low_f32(v1));
        float64x2_t d3 = vcvt_high_f64_f32(v1);
        s0 = vaddq_f64(s0, d0); q0 = vfmaq_f64(q0, d0, d0);
        s1 = vaddq_f64(s1, d1); q1 = vfmaq_f64(q1, d1, d1);
        s2 = vaddq_f64(s2, d2); q2 = vfmaq_f64(q2, d2, d2);
        s3 = vaddq_f64(s3, d3); q3 = vfmaq_f64(q3, d3, d3);
    }
    double sum = vaddvq_f64(vaddq_f64(vaddq_f64(s0, s1), vaddq_f64(s2, s3)));
    double sq  = vaddvq_f64(vaddq_f64(vaddq_f64(q0, q1), vaddq_f64(q2, q3)));
    for (; i < d_act; ++i) {
        double d = (double)x[i];
        sum += d;
        sq += d * d;
    }
    double mean_d = sum * inv_D;
    double var_d = sq * inv_D - mean_d * mean_d;
    if (var_d < 0.0 && std::isfinite(var_d)) var_d = 0.0;
    float mean = (float)mean_d;
    float rstd = 1.0f / std::sqrt((float)var_d + eps);
    if (out_zscale) *out_zscale = -mean * rstd;
    neon_ln_normalize(x, lw, lb, y, d_act, mean, rstd);
}

// Both passes use these rows in action order. The caller owns the storage across
// pool calls, even when different workers process the same env on the two passes.
struct ShopEnvRows {
    int count;
    int act_idx[A_DIM];
    int key_ids[A_DIM];
    // Copier facts, one per shop_base entry: every row of an entry has the same ones.
    int8_t copier_fact[A_DIM];    // this row's entry, or -1 when it has none
    float copier_feat[64][copier::FEAT];
    int32_t copier_keys[64][copier::JOKERS];
    alignas(16) float x[A_DIM * ROW_IN_W];
    alignas(16) float h1[A_DIM * MAX_HEAD_W];
    alignas(16) float h2[A_DIM * MAX_HEAD_W];
    alignas(16) float z[A_DIM];
};

static void extract_shop_rows_env(
    const ActorWeights* W, const float* refs, const uint8_t* refs_u8,
    const float* bases, const float* cards, const float* move_jokers, float n_jokers, ShopEnvRows& out
) {
    const bool facts = W->copier_compat != nullptr;
    const copier::Table table = W->copier_table();
    copier::Board board;
    if (facts) board = copier::read_board(move_jokers, n_jokers, table);
    const int bw = W->shop_base_w;
    const int cw = W->shop_cards_w;
    const int key = W->shop_key_col;
    const int nc = W->shop_ncards_col - (key < W->shop_ncards_col);
    out.count = 0;

    auto append = [&](int a, int r0, int r1, int r2, int r3) {
        int r = out.count++;
        int bidx = std::min(std::max(r0, 1), W->shop_base_n) - 1;
        const float* base = bases + (size_t)bidx * bw;
        int kid = std::min(std::max((int)std::lrintf(base[key]), 0), W->n_keys);
        out.act_idx[r] = a;
        out.key_ids[r] = kid;
        out.copier_fact[r] = -1;
        if (facts && (kid == table.blueprint || kid == table.brainstorm) &&
            copier::shop_facts(move_jokers, board, base, kid, table, out.copier_feat[bidx], out.copier_keys[bidx]))
            out.copier_fact[r] = (int8_t)bidx;
        float* dst = out.x + (size_t)r * ROW_IN_W;
        std::memcpy(dst, base, key * sizeof(float));
        std::memcpy(dst + key, base + key + 1, (bw - key - 1) * sizeof(float));
        int count = (r1 > 0) + (r2 > 0) + (r3 > 0);
        dst[nc] = (float)count * 0.2f;
        const int target[3] = {r1, r2, r3};
        for (int t = 0; t < 3; ++t) {
            float* card = dst + bw - 1 + t * cw;
            if (target[t] > 0 && target[t] <= W->shop_cards_n)
                std::memcpy(card, cards + (target[t] - 1) * cw, cw * sizeof(float));
            else
                std::memset(card, 0, cw * sizeof(float));
        }
        std::memcpy(dst + ROW_W - 1, W->vf_key_emb + kid * 8, 8 * sizeof(float));
    };

    if (refs_u8) {
        static_assert(A_DIM % 16 == 0, "shop refs must fill whole SIMD groups");
        for (int a = 0; a < A_DIM; a += 16) {
            if (!vmaxvq_u8(vld4q_u8(refs_u8 + a * 4).val[0])) continue;
            for (int j = a; j < a + 16; ++j) {
                const uint8_t* ref = refs_u8 + j * 4;
                if (ref[0]) append(j, ref[0], ref[1], ref[2], ref[3]);
            }
        }
    } else {
        for (int a = 0; a < A_DIM; ++a) {
            const float* ref = refs + a * 4;
            if (ref[0] > 0.5f)
                append(a, (int)std::lrintf(ref[0]), (int)std::lrintf(ref[1]),
                       (int)std::lrintf(ref[2]), (int)std::lrintf(ref[3]));
        }
    }
}

// rows.h1 += table `w` (hw, 25) on each row's copier facts, read through key embedding `emb`.
static void add_copier_facts(const ActorWeights* W, ShopEnvRows& rows, const float* w, const float* emb) {
    if (W->copier_compat == nullptr) return;
    for (int r = 0; r < rows.count; ++r) {
        const int f = rows.copier_fact[r];
        if (f < 0) continue;
        float in[copier::IN];
        copier::input(rows.copier_feat[f], rows.copier_keys[f], emb, in);
        copier::add(w, in, W->head_w, rows.h1 + (size_t)r * (size_t)W->head_w);
    }
}

static void shop_critic(const ActorWeights* W, ShopEnvRows& rows, float* tail) {
    const int nr = rows.count;
    const int hw = W->head_w;
    if (!nr) {
        std::memset(tail, 0, (size_t)(2 * hw) * sizeof(float));
        return;
    }
    cblas_sgemm(CblasRowMajor, CblasNoTrans, CblasNoTrans, nr, hw, ROW_IN_W, 1.0f,
                rows.x, ROW_IN_W, W->vf_shop_row_w_T, hw, 0.0f, rows.h1, hw);
    for (int r = 0; r < nr; ++r) {
        float* h = rows.h1 + (size_t)r * (size_t)hw;
        for (int j = 0; j < hw; j += 4)
            vst1q_f32(h + j, vaddq_f32(vld1q_f32(h + j), vld1q_f32(W->vf_shop_row_b + j)));
    }
    add_copier_facts(W, rows, W->vf_copy_w, W->vf_key_emb);
    silu_inplace(rows.h1, nr * hw);
    float* tot = tail;
    float* top = tail + hw;
    std::memcpy(tot, rows.h1, (size_t)hw * sizeof(float));
    std::memcpy(top, rows.h1, (size_t)hw * sizeof(float));
    for (int r = 1; r < nr; ++r) {
        const float* h = rows.h1 + (size_t)r * (size_t)hw;
        for (int j = 0; j < hw; j += 4) {
            float32x4_t v = vld1q_f32(h + j);
            vst1q_f32(tot + j, vaddq_f32(vld1q_f32(tot + j), v));
            vst1q_f32(top + j, vmaxq_f32(vld1q_f32(top + j), v));
        }
    }
}

// Pre-bound V3RolloutBuffer slab descriptors for zero-Python-overhead per-step AMX rollout forward.
struct BufferSlabsC {
    int n_pi_slices;
    int n_vf_slices;
    const uint64_t* pi_base_ptrs;
    const int64_t*  pi_step_bytes;
    const int*      pi_src_strides;
    const int*      pi_dst_offs;
    const int*      pi_copy_ws;
    const uint64_t* vf_base_ptrs;
    const int64_t*  vf_step_bytes;
    const int*      vf_src_strides;
    const int*      vf_dst_offs;
    const int*      vf_copy_ws;
    const int*      vf_to_pi_idx; // precomputed matching pi_slice index or -1 (A-AMX3)

    uint64_t joker_base;       int64_t joker_step;
    uint64_t ec_base;          int64_t ec_step;
    uint64_t hc_base;          int64_t hc_step;
    uint64_t m0_base;          int64_t m0_step;
    uint64_t m1_base;          int64_t m1_step;
    uint64_t m2_base;          int64_t m2_step;
    uint64_t m3_base;          int64_t m3_step;
    uint64_t m4_base;          int64_t m4_step;
    int      menu_stride;
    uint64_t global_base;      int64_t global_step;
    uint64_t v3_base;          int64_t v3_step;
    uint64_t shop_base_base;   int64_t shop_base_step;
    uint64_t shop_cards_base;  int64_t shop_cards_step;
    uint64_t shop_refs_base;   int64_t shop_refs_step; // uint8
    uint64_t shop_item_base;   int64_t shop_item_step;
    uint64_t consumable_base;  int64_t consumable_step;
    uint64_t masks_base;       int64_t masks_step;
    uint64_t pending_base;     int64_t pending_step;
    uint64_t move_jokers_base; int64_t move_jokers_step;
    uint64_t move_refs_base;   int64_t move_refs_step;
    uint64_t tarot_pending_base; int64_t tarot_pending_step;
    uint64_t hand_pending_base; int64_t hand_pending_step;
    uint64_t hmove_refs_base;  int64_t hmove_refs_step;
};

// Returns 0, or AMX_NONFINITE when a legal logit, a value or the softmax normaliser is not finite (the actions of such
// rows are -1 and their log-probs NaN). MaskableCategorical raises ValueError on the same input; the Python wrapper does
// too, instead of the old silent pick of the last legal action.
static constexpr int AMX_NONFINITE = 1;

// Four-row ping-pong batches otherwise make Accelerate allocate packing space
// for each trunk. Interleave the inputs once and leave weight and FMA order intact.
static inline void interleave4(int width, const float* __restrict__ x, float* __restrict__ packed) {
    int k = 0;
    for (; k + 4 <= width; k += 4) {
        float32x4x4_t tile;
        for (int i = 0; i < 4; ++i) tile.val[i] = vld1q_f32(x + i * width + k);
        vst4q_f32(packed + k * 4, tile);
    }
    for (; k < width; ++k) {
        for (int i = 0; i < 4; ++i) packed[k * 4 + i] = x[i * width + k];
    }
}

static inline void trunk_gemm(int rows, int cols, int width, const float* x, const float* w, float* y, int stride) {
    if (rows != 4 || width > 4096) {
        cblas_sgemm(CblasRowMajor, CblasNoTrans, CblasNoTrans,
                    rows, cols, width, 1.0f, x, width, w, stride, 0.0f, y, stride);
        return;
    }
    alignas(64) static thread_local float packed[4096 * 4];
    interleave4(width, x, packed);
    cblas_sgemm(CblasRowMajor, CblasTrans, CblasNoTrans,
                4, cols, width, 1.0f, packed, 4, w, stride, 0.0f, y, stride);
}

static int rollout_forward_amx_chunk(
    const ActorWeights* __restrict__ W,
    int B,
    const float* __restrict__ x_pi_act,    // (B, d_pi_act) or nullptr when S != nullptr
    const float* __restrict__ vf_flat,     // (B, d_vf_flat) or nullptr when S != nullptr
    const BufferSlabsC* __restrict__ S,    // optional slab descriptor for fused pack + LN
    int slab_env_start,
    int64_t slab_pos,
    const float* __restrict__ joker,       // (B, 8, 15)
    const float* __restrict__ entity_cnt,  // (B, 5)
    const float* __restrict__ hand_card,   // (B, 8, 15)
    const float* __restrict__ m0, const float* __restrict__ m1, const float* __restrict__ m2,
    const float* __restrict__ m3, const float* __restrict__ m4, int menu_stride,
    const float* __restrict__ global_obs,  // (B, 235)
    const float* __restrict__ v3_obs,      // (B, 185)
    const float* __restrict__ shop_base,   // (B, 64, 63) or nullptr if !any_shop
    const float* __restrict__ shop_cards,  // (B, 32, 15) or nullptr if !any_shop
    const float* __restrict__ shop_refs,   // (B, 2304, 4) float32 or nullptr if shop_refs_u8 != nullptr
    const uint8_t* __restrict__ shop_refs_u8, // (B, 2304, 4) uint8 or nullptr if float32 shop_refs
    const float* __restrict__ shop_item,   // (B, 10, 9) or nullptr if !any_shop
    const float* __restrict__ consumable,  // (B, 4, 7) or nullptr if !any_shop
    const float* __restrict__ pending_obs, // (B, 16) or nullptr if !has_move_head
    const float* __restrict__ move_jokers, // (B, 16, 15) or nullptr if !has_move_head
    const float* __restrict__ move_refs,   // (B, 32, 5) or nullptr if !has_move_head
    const float* __restrict__ tarot_pending, // (B, 8) or nullptr if !has_tarot_steps
    const float* __restrict__ hand_pending,  // (B, 16) or nullptr if !has_hmove_head
    const float* __restrict__ hmove_refs,    // (B, 32, 5) or nullptr if !has_hmove_head
    const uint8_t* __restrict__ masks,     // (B, 2304)
    const float* __restrict__ u_rand,      // (B,)
    int use_gcd,
    float* __restrict__ out_values,        // (B,)
    float* __restrict__ out_latent_pi,     // (B, 128)
    float* __restrict__ out_logits,        // (B, 2304)
    int64_t* __restrict__ out_actions,     // (B,)
    float* __restrict__ out_log_probs      // (B,)
) {
    // Detect substep, shop/tarot-replace, hand, and other phases per env up front.
    uint8_t substep_mask[MAX_CHUNK];
    uint8_t shop_mask[MAX_CHUNK];
    uint8_t scan_shop_mask[MAX_CHUNK];
    uint8_t hand_mask[MAX_CHUNK];
    uint8_t tarot_sub_mask[MAX_CHUNK];
    int env_order[MAX_CHUNK];
    int hand_b[MAX_CHUNK];
    int hand_lay[MAX_CHUNK];
    int n_shop = 0, tail = B, n_hand = 0;
    const bool tarot_on = (W->has_tarot_steps != 0);
    for (int b = 0; b < B; ++b) {
        uint8_t is_tarot_sub = (tarot_on && tarot_pending != nullptr && tarot_pending[(size_t)b * 8] > 0.5f) ? 1 : 0;
        tarot_sub_mask[b] = is_tarot_sub;
        uint8_t is_jm_sub = (W->has_move_head && pending_obs != nullptr && pending_obs[(size_t)b * 16] <= 0.5f) ? 1 : 0;
        uint8_t is_hm_sub = (W->has_hmove_head && hand_pending != nullptr && hand_pending[(size_t)b * 16] <= 0.5f) ? 1 : 0;
        uint8_t is_mv_sub = (!is_tarot_sub && (is_jm_sub || is_hm_sub)) ? 1 : 0;
        substep_mask[b] = is_mv_sub;
        const float* g = global_obs + (size_t)b * 235;
        uint8_t is_sh = (is_tarot_sub || (!is_mv_sub && (g[3] > 0.5f || g[4] > 0.5f))) ? 1 : 0;
        shop_mask[b] = is_sh;
        scan_shop_mask[b] = tarot_on ? (uint8_t)(!is_mv_sub) : is_sh;
        if (is_sh) {
            env_order[n_shop++] = b;
            hand_mask[b] = 0;
        } else {
            env_order[--tail] = b;
            int on = 0;
            if (!is_mv_sub) {
                int h = std::min(std::max((int)std::lrintf(entity_cnt[b * 5 + 0]), 0), 8);
                on = (g[1] > 0.5f)
                    && (std::lrintf(g[15] * 15.0f) <= 8)
                    && (h > 0)
                    && (std::lrintf(v3_obs[(size_t)b * 185 + 184] * 16.0f) <= 8);
                if (on) {
                    hand_b[n_hand] = b;
                    hand_lay[n_hand] = h * 4 + (g[13] > 0.0f ? 2 : 0) + (g[14] > 0.0f ? 1 : 0);
                    ++n_hand;
                }
            }
            hand_mask[b] = (uint8_t)on;
        }
    }
    ShopEnvRows* shop_rows_b = nullptr;
    if (n_shop || tarot_on) {
        // Reserve once per calling thread. Unused action rows stay untouched.
        static thread_local std::unique_ptr<ShopEnvRows[]> cache(new ShopEnvRows[MAX_CHUNK]);
        shop_rows_b = cache.get();
    }

    // 1. A-AMX3: Fused single-pass pack + fp64 LayerNorm + shop_critic in parallel across B envs
    const int D = W->d_pi;
    const int D_act = W->d_pi_act;
    const int d_vf = W->d_vf;
    const int d_vff = W->d_vf_flat;
    const int tw = W->trunk_w;
    const int tw_half = tw / 2;
    const int hw = W->head_w;
    if (tw <= 0 || tw > MAX_TRUNK_W || (tw & 31) != 0 || hw <= 0 || hw > MAX_HEAD_W || (hw & 15) != 0) {
        return AMX_NONFINITE;
    }
    const double inv_D = 1.0 / (double)D;

    alignas(64) float y_act_stack[MAX_CHUNK * 4096];
    std::vector<float> y_act_heap;
    float* y_act = (D_act <= 4096) ? y_act_stack : (y_act_heap.resize((size_t)B * (size_t)D_act), y_act_heap.data());
    alignas(64) float z_scale[MAX_CHUNK];
    alignas(64) float h_pi[MAX_CHUNK * MAX_TRUNK_W];

    alignas(64) float vf_in_stack[MAX_CHUNK * 2048];
    std::vector<float> vf_in_heap;
    float* vf_in = (d_vf <= 2048) ? vf_in_stack : (vf_in_heap.resize((size_t)B * (size_t)d_vf), vf_in_heap.data());
    alignas(64) float h_vf1[MAX_CHUNK * MAX_TRUNK_W];
    alignas(64) float h_vf2[MAX_CHUNK * MAX_TRUNK_W];

    // Start the longer shop jobs first so the other worker can pack the shorter rows.
    pool_for(B, use_gcd, [&](int task) {
        const int b = env_order[task];
        float* y_row = y_act + (size_t)b * D_act;
        float* dst = vf_in + (size_t)b * d_vf;
        int n_j = std::min(std::max((int)std::lrintf(entity_cnt[b * 5 + 1]), 0), 8);
        const float* jk_b = joker + b * 120;
        if (S != nullptr) {
            const int gb = slab_env_start + b;
            double pi_sum = 0.0, pi_sq = 0.0;
            for (int s = 0; s < S->n_pi_slices; ++s) {
                const float* sp = reinterpret_cast<const float*>(S->pi_base_ptrs[s] + (uint64_t)(slab_pos * S->pi_step_bytes[s]));
                neon_copy_accum_f64(
                    sp + (size_t)gb * S->pi_src_strides[s],
                    y_row + S->pi_dst_offs[s],
                    S->pi_copy_ws[s],
                    pi_sum, pi_sq
                );
            }
            for (int s = 0; s < S->n_vf_slices; ++s) {
                int pi_match = S->vf_to_pi_idx ? S->vf_to_pi_idx[s] : -1;
                const int vw = S->vf_copy_ws[s];
                if (pi_match >= 0) {
                    std::memcpy(dst + S->vf_dst_offs[s], y_row + S->pi_dst_offs[pi_match], (size_t)vw * sizeof(float));
                } else {
                    const float* sp = reinterpret_cast<const float*>(S->vf_base_ptrs[s] + (uint64_t)(slab_pos * S->vf_step_bytes[s]));
                    std::memcpy(
                        dst + S->vf_dst_offs[s],
                        sp + (size_t)gb * S->vf_src_strides[s],
                        (size_t)vw * sizeof(float)
                    );
                }
            }
            if (W->compact_actor != 0) {
                float* pi_jk_dst = y_row + d_vff;
                std::memset(pi_jk_dst, 0, 64 * sizeof(float));
                for (int c = 0; c < n_j; ++c) {
                    int kid = std::min(std::max((int)std::lrintf(jk_b[c * 15] * (float)W->n_keys), 0), W->n_keys);
                    std::memcpy(pi_jk_dst + c * 8, W->actor_jk_emb + kid * 8, 8 * sizeof(float));
                }
                neon_sparse_ln_row(y_row, W->pi_ln_w_act, W->pi_ln_b_act, y_row, D_act, D, W->pi_ln_eps, &z_scale[b]);
            } else if (D_act < D) {
                double mean_d = pi_sum * inv_D;
                double var_d = pi_sq * inv_D - mean_d * mean_d;
                if (var_d < 0.0 && std::isfinite(var_d)) var_d = 0.0;
                float mean = (float)mean_d;
                float rstd = 1.0f / std::sqrt((float)var_d + W->pi_ln_eps);
                z_scale[b] = -mean * rstd;
                neon_ln_normalize(y_row, W->pi_ln_w_act, W->pi_ln_b_act, y_row, D_act, mean, rstd);
            } else {
                neon_sparse_ln_row(y_row, W->pi_ln_w_act, W->pi_ln_b_act, y_row, D_act, D, W->pi_ln_eps, &z_scale[b]);
            }
        } else {
            if (W->compact_actor != 0) {
                std::memcpy(y_row, x_pi_act + (size_t)b * D_act, (size_t)d_vff * sizeof(float));
                float* pi_jk_dst = y_row + d_vff;
                std::memset(pi_jk_dst, 0, 64 * sizeof(float));
                for (int c = 0; c < n_j; ++c) {
                    int kid = std::min(std::max((int)std::lrintf(jk_b[c * 15] * (float)W->n_keys), 0), W->n_keys);
                    std::memcpy(pi_jk_dst + c * 8, W->actor_jk_emb + kid * 8, 8 * sizeof(float));
                }
                neon_sparse_ln_row(y_row, W->pi_ln_w_act, W->pi_ln_b_act, y_row, D_act, D, W->pi_ln_eps, &z_scale[b]);
            } else {
                neon_sparse_ln_row(
                    x_pi_act + (size_t)b * D_act,
                    W->pi_ln_w_act, W->pi_ln_b_act,
                    y_row,
                    D_act, D, W->pi_ln_eps, &z_scale[b]
                );
            }
            std::memcpy(dst, vf_flat + (size_t)b * d_vff, (size_t)d_vff * sizeof(float));
        }
        if (scan_shop_mask[b]) {
            ShopEnvRows& rows = shop_rows_b[b];
            const size_t off = (size_t)b * A_DIM * 4;
            extract_shop_rows_env(W, shop_refs ? shop_refs + off : nullptr,
                                  shop_refs_u8 ? shop_refs_u8 + off : nullptr,
                                  shop_base + (size_t)b * W->shop_base_n * W->shop_base_w,
                                  shop_cards + (size_t)b * W->shop_cards_n * W->shop_cards_w,
                                  move_jokers ? move_jokers + (size_t)b * MOVE_JOKERS_N * 15 : nullptr,
                                  entity_cnt[b * 5 + 1], rows);
            shop_critic(W, rows, dst + d_vff);
        } else {
            std::memset(dst + d_vff, 0, (size_t)(2 * hw) * sizeof(float));
        }
        if (W->compact_actor != 0) {
            float* vf_jk_dst = dst + d_vff + 2 * hw;
            std::memset(vf_jk_dst, 0, 64 * sizeof(float));
            for (int c = 0; c < n_j; ++c) {
                int kid = std::min(std::max((int)std::lrintf(jk_b[c * 15] * (float)W->n_keys), 0), W->n_keys);
                std::memcpy(vf_jk_dst + c * 8, W->vf_key_emb + kid * 8, 8 * sizeof(float));
            }
        } else {
            float jemb[8] = {0, 0, 0, 0, 0, 0, 0, 0};
            for (int c = 0; c < n_j; ++c) {
                int kid = std::min(std::max((int)std::lrintf(jk_b[c * 15] * (float)W->n_keys), 0), W->n_keys);
                const float* e = W->vf_key_emb + kid * 8;
                for (int k = 0; k < 8; ++k) jemb[k] += e[k];
            }
            std::memcpy(dst + d_vff + 2 * hw, jemb, 8 * sizeof(float));
        }
        neon_sparse_ln_row(dst, W->vf_ln_w, W->vf_ln_b, dst, d_vf, d_vf, W->vf_ln_eps, nullptr);
    });

    // 2. A-AMX2: Balanced 4-task trunk Layer 1 (pi_lin1 split tw/2+tw/2, vf_lin1 split tw/2+tw/2) -> eliminates worker idle!
    alignas(64) static thread_local float packed_pi4_buf[4096 * 4];
    alignas(64) static thread_local float packed_vf4_buf[2048 * 4];
    const float* p_pi4 = packed_pi4_buf;
    const float* p_vf4 = packed_vf4_buf;
    const bool use_pack_pi4 = (B == 4 && D_act <= 4096);
    const bool use_pack_vf4 = (B == 4 && d_vf <= 2048);
    if (use_pack_pi4) interleave4(D_act, y_act, packed_pi4_buf);
    if (use_pack_vf4) interleave4(d_vf, vf_in, packed_vf4_buf);

    pool_for(4, use_gcd, [&](int task) {
        if (task < 2) {
            const int col_off = task * tw_half;
            const float* w_half = (task == 0) ? W->pi_lin1_w_act_T0 : W->pi_lin1_w_act_T1;
            if (use_pack_pi4) {
                cblas_sgemm(CblasRowMajor, CblasTrans, CblasNoTrans,
                            4, tw_half, D_act, 1.0f, p_pi4, 4, w_half, tw_half, 0.0f, h_pi + col_off, tw);
            } else {
                cblas_sgemm(CblasRowMajor, CblasNoTrans, CblasNoTrans,
                            B, tw_half, D_act, 1.0f, y_act, D_act, w_half, tw_half, 0.0f, h_pi + col_off, tw);
            }
            for (int b = 0; b < B; ++b) {
                float32x4_t vzs = vdupq_n_f32(z_scale[b]);
                float* h = h_pi + (size_t)b * (size_t)tw + col_off;
                for (int j = 0; j < tw_half; j += 4) {
                    float32x4_t vh = vld1q_f32(h + j);
                    float32x4_t vb = vld1q_f32(W->pi_lin1_b_eff + col_off + j);
                    float32x4_t vg = vld1q_f32(W->pi_wz_gamma + col_off + j);
                    vst1q_f32(h + j, vfmaq_f32(vaddq_f32(vh, vb), vzs, vg));
                }
                silu_inplace(h, tw_half);
            }
        } else {
            const int half_i = task - 2;
            const int col_off = half_i * tw_half;
            const float* w_half = (half_i == 0) ? W->vf_lin1_w_T0 : W->vf_lin1_w_T1;
            if (use_pack_vf4) {
                cblas_sgemm(CblasRowMajor, CblasTrans, CblasNoTrans,
                            4, tw_half, d_vf, 1.0f, p_vf4, 4, w_half, tw_half, 0.0f, h_vf1 + col_off, tw);
            } else {
                cblas_sgemm(CblasRowMajor, CblasNoTrans, CblasNoTrans,
                            B, tw_half, d_vf, 1.0f, vf_in, d_vf, w_half, tw_half, 0.0f, h_vf1 + col_off, tw);
            }
            for (int b = 0; b < B; ++b) {
                float* h = h_vf1 + (size_t)b * (size_t)tw + col_off;
                for (int j = 0; j < tw_half; j += 4) {
                    vst1q_f32(h + j, vaddq_f32(vld1q_f32(h + j), vld1q_f32(W->vf_lin1_b + col_off + j)));
                }
                silu_inplace(h, tw_half);
            }
        }
    });

    // 2b + 3. Trunk Layer 2 + A-AMX1 Sparse / Hand-only act_net & fused act_bias_menu (branch 0) vs Critic Layer 2 + val (branch 1)
    pool_for(2, use_gcd, [&](int branch) {
        if (branch == 0) {
            cblas_sgemm(CblasRowMajor, CblasNoTrans, CblasNoTrans,
                        B, tw, tw, 1.0f, h_pi, tw, W->pi_lin2_w_T, tw, 0.0f, out_latent_pi, tw);
            for (int b = 0; b < B; ++b) {
                float* lp = out_latent_pi + (size_t)b * (size_t)tw;
                for (int j = 0; j < tw; j += 4) {
                    vst1q_f32(lp + j, vaddq_f32(vld1q_f32(lp + j), vld1q_f32(W->pi_lin2_b + j)));
                }
            }
            silu_inplace(out_latent_pi, B * tw);

            // A-AMX1: Hand envs get compact (n_hand, 436) GEMM + fused act_bias_menu + sparse dot_tw for legal >= 436.
            // Other (Blind/CashOut) envs get sparse dot_tw for legal actions only. Shop envs skip act_net completely!
            if (n_hand > 0) {
                alignas(64) float hand_lat[MAX_CHUNK * MAX_TRUNK_W];
                alignas(64) float hand_lg436[MAX_CHUNK * N_SLOTS];
                for (int hi = 0; hi < n_hand; ++hi) {
                    std::memcpy(hand_lat + (size_t)hi * (size_t)tw, out_latent_pi + (size_t)hand_b[hi] * (size_t)tw, (size_t)tw * sizeof(float));
                }
                int m_gemm = n_hand;
                if (m_gemm == 1) {
                    // Pad M=1 -> M=2 so Accelerate always selects the identical AMX sgemm kernel across B=4 and B=8.
                    std::memset(hand_lat + tw, 0, (size_t)tw * sizeof(float));
                    m_gemm = 2;
                }
                trunk_gemm(m_gemm, N_SLOTS, tw, hand_lat, W->act_w_436_T, hand_lg436, N_SLOTS);

                const float32x4_t vmw0 = vdupq_n_f32(W->menu_w[0]);
                const float32x4_t vmw1 = vdupq_n_f32(W->menu_w[1]);
                const float32x4_t vmw2 = vdupq_n_f32(W->menu_w[2]);
                const float32x4_t vmw3 = vdupq_n_f32(W->menu_w[3]);
                const float32x4_t vmw4 = vdupq_n_f32(W->menu_w[4]);
                for (int hi = 0; hi < n_hand; ++hi) {
                    const int b = hand_b[hi];
                    float* lg = out_logits + (size_t)b * A_DIM;
                    const float* src = hand_lg436 + (size_t)hi * N_SLOTS;
                    const float* p0 = m0 + (size_t)b * menu_stride;
                    const float* p1 = m1 + (size_t)b * menu_stride;
                    const float* p2 = m2 + (size_t)b * menu_stride;
                    const float* p3 = m3 + (size_t)b * menu_stride;
                    const float* p4 = m4 + (size_t)b * menu_stride;
                    for (int s = 0; s < N_SLOTS; s += 4) {
                        float32x4_t v = vaddq_f32(vld1q_f32(src + s), vld1q_f32(W->act_b + s));
                        v = vfmaq_f32(v, vmw0, vld1q_f32(p0 + s));
                        v = vfmaq_f32(v, vmw1, vld1q_f32(p1 + s));
                        v = vfmaq_f32(v, vmw2, vld1q_f32(p2 + s));
                        v = vfmaq_f32(v, vmw3, vld1q_f32(p3 + s));
                        v = vfmaq_f32(v, vmw4, vld1q_f32(p4 + s));
                        vst1q_f32(lg + s, v);
                    }
                    // Sparse exact dot for any legal action >= 436
                    const uint8_t* mk = masks + (size_t)b * A_DIM;
                    const float* lpi = out_latent_pi + (size_t)b * (size_t)tw;
                    int a = N_SLOTS;
                    for (; a + 16 <= A_DIM; a += 16) {
                        if (vmaxvq_u8(vld1q_u8(mk + a)) == 0) continue;
                        for (int k = 0; k < 16; ++k) {
                            int idx = a + k;
                            if (mk[idx]) {
                                lg[idx] = neon_dot_w(lpi, W->act_w_row + (size_t)idx * (size_t)tw, tw) + W->act_b[idx];
                            }
                        }
                    }
                    for (; a < A_DIM; ++a) {
                        if (mk[a]) {
                            lg[a] = neon_dot_w(lpi, W->act_w_row + (size_t)a * (size_t)tw, tw) + W->act_b[a];
                        }
                    }
                }
            }

            // Sparse exact dot for Other (Blind/CashOut) envs
            const float mw0 = W->menu_w[0], mw1 = W->menu_w[1], mw2 = W->menu_w[2], mw3 = W->menu_w[3], mw4 = W->menu_w[4];
            for (int b = 0; b < B; ++b) {
                if (shop_mask[b] || hand_mask[b] || substep_mask[b]) continue;
                float* lg = out_logits + (size_t)b * A_DIM;
                const uint8_t* mk = masks + (size_t)b * A_DIM;
                const float* lpi = out_latent_pi + (size_t)b * (size_t)tw;
                const float* p0 = m0 + (size_t)b * menu_stride;
                const float* p1 = m1 + (size_t)b * menu_stride;
                const float* p2 = m2 + (size_t)b * menu_stride;
                const float* p3 = m3 + (size_t)b * menu_stride;
                const float* p4 = m4 + (size_t)b * menu_stride;
                for (int a = 0; a < A_DIM; a += 16) {
                    if (vmaxvq_u8(vld1q_u8(mk + a)) == 0) continue;
                    for (int k = 0; k < 16; ++k) {
                        int idx = a + k;
                        if (mk[idx]) {
                            float v = neon_dot_w(lpi, W->act_w_row + (size_t)idx * (size_t)tw, tw) + W->act_b[idx];
                            if (idx < N_SLOTS) {
                                v += mw0 * p0[idx] + mw1 * p1[idx] + mw2 * p2[idx] + mw3 * p3[idx] + mw4 * p4[idx];
                            }
                            lg[idx] = v;
                        }
                    }
                }
            }
        } else {
            cblas_sgemm(CblasRowMajor, CblasNoTrans, CblasNoTrans,
                        B, tw, tw, 1.0f, h_vf1, tw, W->vf_lin2_w_T, tw, 0.0f, h_vf2, tw);
            for (int b = 0; b < B; ++b) {
                float* h = h_vf2 + (size_t)b * (size_t)tw;
                for (int j = 0; j < tw; j += 4) vst1q_f32(h + j, vaddq_f32(vld1q_f32(h + j), vld1q_f32(W->vf_lin2_b + j)));
            }
            silu_inplace(h_vf2, B * tw);
            for (int b = 0; b < B; ++b) {
                out_values[b] = W->val_b + neon_dot_w(h_vf2 + (size_t)b * (size_t)tw, W->val_w, tw);
            }
        }
    });

    // One independent shop/pack/tarot-substep or held-consumable env per task.
    auto shop_head_env = [&](int b, bool replace_mode) {
        ShopEnvRows& rows = shop_rows_b[b];
        float* lg = out_logits + (size_t)b * A_DIM;
        const uint8_t* mk = masks + (size_t)b * A_DIM;
        if (replace_mode) {
            // Initialize ONLY legal mask entries to -1e8f (preserves exact -1e8f on nr==0 or unreferenced legal actions without 9.2 KB fill!)
            for (int a = 0; a < A_DIM; a += 16) {
                if (vmaxvq_u8(vld1q_u8(mk + a)) == 0) continue;
                for (int k = 0; k < 16; ++k) {
                    if (mk[a + k]) lg[a + k] = -1e8f;
                }
            }
        }

        const int nr = rows.count;
        if (nr == 0) return;

        // Build shop_context(b): [latent_pi(tw), global(235), joker(120), consumable(28), pooled_joker(8), off_tot(16), off_top(16)]
        alignas(64) float ctx_in[768];
        int off = 0;
        std::memcpy(ctx_in + off, out_latent_pi + (size_t)b * (size_t)tw, (size_t)tw * sizeof(float)); off += tw;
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

        // offer_pool: inline NEON FMA for small (n_it x 16 x offer_in_w) avoiding BLAS dispatch overhead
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
            if (offer_in_w == 16) {
                for (int i = 0; i < n_it; ++i) {
                    const float* oi = o_in + i * 16;
                    float32x4_t x0 = vld1q_f32(oi + 0), x1 = vld1q_f32(oi + 4),
                                x2 = vld1q_f32(oi + 8), x3 = vld1q_f32(oi + 12);
                    for (int j = 0; j < 16; ++j) {
                        const float* wj = W->shop_offer_w + j * 16;
                        float32x4_t acc = vmulq_f32(x0, vld1q_f32(wj + 0));
                        acc = vfmaq_f32(acc, x1, vld1q_f32(wj + 4));
                        acc = vfmaq_f32(acc, x2, vld1q_f32(wj + 8));
                        acc = vfmaq_f32(acc, x3, vld1q_f32(wj + 12));
                        o_out[i * 16 + j] = vaddvq_f32(acc) + W->shop_offer_b[j];
                    }
                }
            } else {
                cblas_sgemm(CblasRowMajor, CblasNoTrans, CblasTrans, n_it, 16, offer_in_w, 1.0f,
                            o_in, offer_in_w, W->shop_offer_w, offer_in_w, 0.0f, o_out, 16);
                for (int i = 0; i < n_it; ++i) {
                    for (int j = 0; j < 16; ++j) o_out[i * 16 + j] += W->shop_offer_b[j];
                }
            }
            int n_oe = n_it * 16;
            if (W->fast_tanh) fast_tanhf_inplace(o_out, n_oe);
            else vvtanhf(o_out, o_out, &n_oe);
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

        alignas(64) float ctx_proj[MAX_HEAD_W];
        cblas_sgemv(CblasRowMajor, CblasNoTrans, hw, W->shop_ctx_dim, 1.0f,
                    W->shop_ctx_w, W->shop_ctx_dim, ctx_in, 1, 0.0f, ctx_proj, 1);

        for (int r = 0; r < nr; ++r) {
            float* dst = rows.x + (size_t)r * ROW_IN_W + ROW_W - 1;
            std::memcpy(dst, W->pi_key_emb + (size_t)rows.key_ids[r] * 8, 8 * sizeof(float));
        }
        cblas_sgemm(CblasRowMajor, CblasNoTrans, CblasNoTrans, nr, hw, ROW_IN_W, 1.0f,
                    rows.x, ROW_IN_W, W->shop_row_w_T, hw, 0.0f, rows.h1, hw);
        alignas(64) float row_b_ctx[MAX_HEAD_W];
        for (int j = 0; j < hw; j += 4) {
            vst1q_f32(row_b_ctx + j, vaddq_f32(vld1q_f32(W->shop_row_b + j), vld1q_f32(ctx_proj + j)));
        }
        for (int r = 0; r < nr; ++r) {
            float* hr = rows.h1 + (size_t)r * (size_t)hw;
            for (int j = 0; j < hw; j += 4) {
                vst1q_f32(hr + j, vaddq_f32(vld1q_f32(hr + j), vld1q_f32(row_b_ctx + j)));
            }
        }
        add_copier_facts(W, rows, W->copy_shop_w, W->pi_key_emb);
        int nhw = nr * hw;
        if (W->fast_tanh) fast_tanhf_inplace(rows.h1, nhw);
        else vvtanhf(rows.h1, rows.h1, &nhw);

        cblas_sgemm(CblasRowMajor, CblasNoTrans, CblasNoTrans, nr, hw, hw, 1.0f,
                    rows.h1, hw, W->shop_mid_w_T, hw, 0.0f, rows.h2, hw);
        for (int r = 0; r < nr; ++r) {
            float* hr = rows.h2 + (size_t)r * (size_t)hw;
            for (int j = 0; j < hw; j += 4) {
                vst1q_f32(hr + j, vaddq_f32(vld1q_f32(hr + j), vld1q_f32(W->shop_mid_b + j)));
            }
        }
        if (W->fast_tanh) {
            const float ob = W->shop_out_b;
            for (int r = 0; r < nr; ++r) {
                lg[rows.act_idx[r]] = fast_tanh_dot_w(rows.h2 + (size_t)r * (size_t)hw, W->shop_out_w, hw) + ob;
            }
        } else {
            vvtanhf(rows.h2, rows.h2, &nhw);
            const float ob = W->shop_out_b;
            for (int r = 0; r < nr; ++r) {
                lg[rows.act_idx[r]] = neon_dot_w(rows.h2 + (size_t)r * (size_t)hw, W->shop_out_w, hw) + ob;
            }
        }
    };

    // 4. A-AMX5 (Merged HandPrep + SlotHead + ShopHead in ONE pool_for!) & A-AMX6 (Exact unbiased Tree-DP + single pm@W_max + L1 vvtanhf strips!)
    if (n_hand > 0) {
        struct alignas(64) HandPrep {
            int b;
            int lay;
            int n_valid;
            int half; // > 0 when both Play and Discard active (pm deduplicated across 0..half and half..2*half)
            alignas(64) float cp_b[8 * MAX_HEAD_W];
            alignas(64) float dp_lp[10 * MAX_HEAD_W];
            alignas(64) float pm_half[218 * 16]; // padded to 16 floats for fast aligned NEON load/store
            alignas(64) float slot_buf[N_SLOTS]; // used only when W->slot_center != 0
        };
        static thread_local std::unique_ptr<HandPrep[]> prep_cache(new HandPrep[MAX_CHUNK]);
        HandPrep* preps = prep_cache.get();

        auto prep_hand = [&](int hi) {
            HandPrep& hp = preps[hi];
            int b = hand_b[hi];
            int lay = hand_lay[hi];
            hp.b = b;
            hp.lay = lay;
            int n_valid = std::min(W->lay_nslots[lay], N_SLOTS);
            hp.n_valid = n_valid;
            if (n_valid <= 0) { hp.half = 0; return; }
            int both = ((lay & 3) == 3) ? 1 : 0;
            int half = both ? (n_valid / 2) : n_valid;
            hp.half = half;

            const float* hc_b = hand_card + (size_t)b * 120;
            int n_cards = std::min(std::max((int)std::lrintf(entity_cnt[b * 5 + 0]), 0), 8);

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

            cblas_sgemm(CblasRowMajor, CblasNoTrans, CblasTrans, 8, hw, 15, 1.0f, hc_b, 15, W->s_w_sum, 15, 0.0f, hp.cp_b, hw);
            cblas_sgemm(CblasRowMajor, CblasNoTrans, CblasTrans, 8, hw, 17, 1.0f, oh, 17, W->s_w_smk, 17, 1.0f, hp.cp_b, hw);

            alignas(64) float dp_b[MAX_HEAD_W];
            const float* lpi = out_latent_pi + (size_t)b * (size_t)tw;
            cblas_sgemv(CblasRowMajor, CblasNoTrans, hw, tw, 1.0f, W->s_w_lat, tw, lpi, 1, 0.0f, dp_b, 1);
            cblas_sgemv(CblasRowMajor, CblasNoTrans, hw, 17, 1.0f, W->s_w_kept, 17, oh_sum, 1, 1.0f, dp_b, 1);

            for (int k = 0; k < 10; ++k) {
                const float* lb = W->s_lay_bias + (size_t)k * (size_t)hw;
                float* dst = hp.dp_lp + (size_t)k * (size_t)hw;
                for (int j = 0; j < hw; j += 4) {
                    vst1q_f32(dst + j, vaddq_f32(vld1q_f32(dp_b + j), vld1q_f32(lb + j)));
                }
            }

            const uint8_t* cidx_l = W->card_idx + (size_t)lay * N_SLOTS * 5;
            for (int s = 0; s < half; ++s) {
                const uint8_t* ci = cidx_l + s * 5;
                const float* r0 = hc_p16 + ci[0] * 16;
                const float* r1 = hc_p16 + ci[1] * 16;
                const float* r2 = hc_p16 + ci[2] * 16;
                const float* r3 = hc_p16 + ci[3] * 16;
                const float* r4 = hc_p16 + ci[4] * 16;
                float* dst = hp.pm_half + s * 16;
                vst1q_f32(dst +  0, vmaxq_f32(vmaxq_f32(vmaxq_f32(vld1q_f32(r0 +  0), vld1q_f32(r1 +  0)), vmaxq_f32(vld1q_f32(r2 +  0), vld1q_f32(r3 +  0))), vld1q_f32(r4 +  0)));
                vst1q_f32(dst +  4, vmaxq_f32(vmaxq_f32(vmaxq_f32(vld1q_f32(r0 +  4), vld1q_f32(r1 +  4)), vmaxq_f32(vld1q_f32(r2 +  4), vld1q_f32(r3 +  4))), vld1q_f32(r4 +  4)));
                vst1q_f32(dst +  8, vmaxq_f32(vmaxq_f32(vmaxq_f32(vld1q_f32(r0 +  8), vld1q_f32(r1 +  8)), vmaxq_f32(vld1q_f32(r2 +  8), vld1q_f32(r3 +  8))), vld1q_f32(r4 +  8)));
                vst1q_f32(dst + 12, vmaxq_f32(vmaxq_f32(vmaxq_f32(vld1q_f32(r0 + 12), vld1q_f32(r1 + 12)), vmaxq_f32(vld1q_f32(r2 + 12), vld1q_f32(r3 + 12))), vld1q_f32(r4 + 12)));
            }
        };

        static constexpr int MAX_SLOT_CHUNK = 220;
        auto run_slot_chunk = [&](int hi, int s0, int len) {
            const HandPrep& hp = preps[hi];
            if (len <= 0 || hp.n_valid <= 0) return;
            const int b = hp.b;
            const int lay = hp.lay;
            const int half = hp.half;
            const bool both = (half < hp.n_valid);

            const uint8_t* bidx_l = W->slot_bias_idx + (size_t)lay * N_SLOTS;
            const float* p0 = m0 + (size_t)b * menu_stride;
            const float* p1 = m1 + (size_t)b * menu_stride;
            const float* p2 = m2 + (size_t)b * menu_stride;
            const float* p3 = m3 + (size_t)b * menu_stride;
            const float* p4 = m4 + (size_t)b * menu_stride;

            // Unbiased Tree-DP card_sum (whole hand) or direct unbiased card_sum (split solo), shared by both Exact & B2!
            alignas(64) float base_buf[MAX_SLOT_CHUNK * MAX_HEAD_W];
            if (s0 == 0 && len == half) {
                const int h = lay >> 2;
                const int16_t* par = W->combo_parent + (size_t)h * 218;
                const uint8_t* add = W->combo_added + (size_t)h * 218;
                for (int s = 0; s < half; ++s) {
                    const float* cpa = hp.cp_b + (size_t)add[s] * (size_t)hw;
                    float* dst = base_buf + (size_t)s * (size_t)hw;
                    int p = par[s];
                    if (p < 0) {
                        std::memcpy(dst, cpa, (size_t)hw * sizeof(float));
                    } else {
                        const float* ps = base_buf + (size_t)p * (size_t)hw;
                        for (int j = 0; j < hw; j += 16) {
                            vst1q_f32(dst + j +  0, vaddq_f32(vld1q_f32(ps + j +  0), vld1q_f32(cpa + j +  0)));
                            vst1q_f32(dst + j +  4, vaddq_f32(vld1q_f32(ps + j +  4), vld1q_f32(cpa + j +  4)));
                            vst1q_f32(dst + j +  8, vaddq_f32(vld1q_f32(ps + j +  8), vld1q_f32(cpa + j +  8)));
                            vst1q_f32(dst + j + 12, vaddq_f32(vld1q_f32(ps + j + 12), vld1q_f32(cpa + j + 12)));
                        }
                    }
                }
            } else {
                const uint8_t* cidx_l = W->card_idx + (size_t)lay * N_SLOTS * 5;
                const uint8_t* ccnt_l = W->card_cnt + (size_t)lay * N_SLOTS;
                for (int k = 0; k < len; ++k) {
                    const int s = s0 + k;
                    const int cnt = ccnt_l[s];
                    const uint8_t* ci = cidx_l + s * 5;
                    const float* cp0 = hp.cp_b + (size_t)ci[0] * (size_t)hw;
                    float* dst = base_buf + (size_t)k * (size_t)hw;
                    for (int j = 0; j < hw; j += 16) {
                        float32x4_t a0 = vld1q_f32(cp0 + j +  0);
                        float32x4_t a1 = vld1q_f32(cp0 + j +  4);
                        float32x4_t a2 = vld1q_f32(cp0 + j +  8);
                        float32x4_t a3 = vld1q_f32(cp0 + j + 12);
                        for (int m = 1; m < cnt; ++m) {
                            const float* cpm = hp.cp_b + (size_t)ci[m] * (size_t)hw;
                            a0 = vaddq_f32(a0, vld1q_f32(cpm + j +  0));
                            a1 = vaddq_f32(a1, vld1q_f32(cpm + j +  4));
                            a2 = vaddq_f32(a2, vld1q_f32(cpm + j +  8));
                            a3 = vaddq_f32(a3, vld1q_f32(cpm + j + 12));
                        }
                        vst1q_f32(dst + j +  0, a0);
                        vst1q_f32(dst + j +  4, a1);
                        vst1q_f32(dst + j +  8, a2);
                        vst1q_f32(dst + j + 12, a3);
                    }
                }
            }

            // Single shared pm @ W_max GEMM for Play & Discard!
            cblas_sgemm(CblasRowMajor, CblasNoTrans, CblasNoTrans,
                        len, hw, 15, 1.0f, hp.pm_half + (size_t)s0 * 16, 16,
                        W->s_w_pm_menu_T, hw, 1.0f, base_buf, hw);

            const float* w_menu = W->s_w_pm_menu_T + 15 * hw; // (5, hw)
            const float* w2 = W->s_w2;
            const float sb2 = W->s_b2;
            const bool sc_on = (W->slot_center != 0);
            float* lg = out_logits + (size_t)b * A_DIM;
            float* dst_slot = sc_on ? preps[hi].slot_buf : lg;
            const bool w_menu_nf = (W->w_menu_nonfinite != 0);

            if (W->slot_act == 1 || W->slot_act == 2 || W->slot_act == 3 || (W->slot_act == 0 && W->fast_tanh) ||
                (W->slot_act == 4 && W->fast_silu)) {
                auto run_fused = [&](auto act_fn) {
                    auto eval_fused = [&](const float* br, const float* dp, int slot_idx) -> float {
                        const float mv0 = p0[slot_idx], mv1 = p1[slot_idx], mv2 = p2[slot_idx], mv3 = p3[slot_idx], mv4 = p4[slot_idx];
                        const bool any_m = w_menu_nf || (mv0 != 0.0f) || (mv1 != 0.0f) || (mv2 != 0.0f) || (mv3 != 0.0f) || (mv4 != 0.0f);
                        float32x4_t acc0 = vdupq_n_f32(0.0f), acc1 = vdupq_n_f32(0.0f);
                        float32x4_t acc2 = vdupq_n_f32(0.0f), acc3 = vdupq_n_f32(0.0f);
                        if (!any_m) {
                            for (int j = 0; j < hw; j += 16) {
                                float32x4_t r0 = vaddq_f32(vld1q_f32(br + j +  0), vld1q_f32(dp + j +  0));
                                float32x4_t r1 = vaddq_f32(vld1q_f32(br + j +  4), vld1q_f32(dp + j +  4));
                                float32x4_t r2 = vaddq_f32(vld1q_f32(br + j +  8), vld1q_f32(dp + j +  8));
                                float32x4_t r3 = vaddq_f32(vld1q_f32(br + j + 12), vld1q_f32(dp + j + 12));
                                acc0 = vfmaq_f32(acc0, act_fn(r0), vld1q_f32(w2 + j +  0));
                                acc1 = vfmaq_f32(acc1, act_fn(r1), vld1q_f32(w2 + j +  4));
                                acc2 = vfmaq_f32(acc2, act_fn(r2), vld1q_f32(w2 + j +  8));
                                acc3 = vfmaq_f32(acc3, act_fn(r3), vld1q_f32(w2 + j + 12));
                            }
                            return vaddvq_f32(vaddq_f32(vaddq_f32(acc0, acc1), vaddq_f32(acc2, acc3))) + sb2;
                        }
                        const float32x4_t vm0 = vdupq_n_f32(mv0), vm1 = vdupq_n_f32(mv1), vm2 = vdupq_n_f32(mv2),
                                          vm3 = vdupq_n_f32(mv3), vm4 = vdupq_n_f32(mv4);
                        const bool do0 = w_menu_nf || (mv0 != 0.0f);
                        const bool do1 = w_menu_nf || (mv1 != 0.0f);
                        const bool do2 = w_menu_nf || (mv2 != 0.0f);
                        const bool do3 = w_menu_nf || (mv3 != 0.0f);
                        const bool do4 = w_menu_nf || (mv4 != 0.0f);
                        for (int j = 0; j < hw; j += 16) {
                            float32x4_t r0 = vaddq_f32(vld1q_f32(br + j +  0), vld1q_f32(dp + j +  0));
                            float32x4_t r1 = vaddq_f32(vld1q_f32(br + j +  4), vld1q_f32(dp + j +  4));
                            float32x4_t r2 = vaddq_f32(vld1q_f32(br + j +  8), vld1q_f32(dp + j +  8));
                            float32x4_t r3 = vaddq_f32(vld1q_f32(br + j + 12), vld1q_f32(dp + j + 12));
                            if (do0) {
                                r0 = vfmaq_f32(r0, vm0, vld1q_f32(w_menu + 0 * hw + j +  0));
                                r1 = vfmaq_f32(r1, vm0, vld1q_f32(w_menu + 0 * hw + j +  4));
                                r2 = vfmaq_f32(r2, vm0, vld1q_f32(w_menu + 0 * hw + j +  8));
                                r3 = vfmaq_f32(r3, vm0, vld1q_f32(w_menu + 0 * hw + j + 12));
                            }
                            if (do1) {
                                r0 = vfmaq_f32(r0, vm1, vld1q_f32(w_menu + 1 * hw + j +  0));
                                r1 = vfmaq_f32(r1, vm1, vld1q_f32(w_menu + 1 * hw + j +  4));
                                r2 = vfmaq_f32(r2, vm1, vld1q_f32(w_menu + 1 * hw + j +  8));
                                r3 = vfmaq_f32(r3, vm1, vld1q_f32(w_menu + 1 * hw + j + 12));
                            }
                            if (do2) {
                                r0 = vfmaq_f32(r0, vm2, vld1q_f32(w_menu + 2 * hw + j +  0));
                                r1 = vfmaq_f32(r1, vm2, vld1q_f32(w_menu + 2 * hw + j +  4));
                                r2 = vfmaq_f32(r2, vm2, vld1q_f32(w_menu + 2 * hw + j +  8));
                                r3 = vfmaq_f32(r3, vm2, vld1q_f32(w_menu + 2 * hw + j + 12));
                            }
                            if (do3) {
                                r0 = vfmaq_f32(r0, vm3, vld1q_f32(w_menu + 3 * hw + j +  0));
                                r1 = vfmaq_f32(r1, vm3, vld1q_f32(w_menu + 3 * hw + j +  4));
                                r2 = vfmaq_f32(r2, vm3, vld1q_f32(w_menu + 3 * hw + j +  8));
                                r3 = vfmaq_f32(r3, vm3, vld1q_f32(w_menu + 3 * hw + j + 12));
                            }
                            if (do4) {
                                r0 = vfmaq_f32(r0, vm4, vld1q_f32(w_menu + 4 * hw + j +  0));
                                r1 = vfmaq_f32(r1, vm4, vld1q_f32(w_menu + 4 * hw + j +  4));
                                r2 = vfmaq_f32(r2, vm4, vld1q_f32(w_menu + 4 * hw + j +  8));
                                r3 = vfmaq_f32(r3, vm4, vld1q_f32(w_menu + 4 * hw + j + 12));
                            }
                            acc0 = vfmaq_f32(acc0, act_fn(r0), vld1q_f32(w2 + j +  0));
                            acc1 = vfmaq_f32(acc1, act_fn(r1), vld1q_f32(w2 + j +  4));
                            acc2 = vfmaq_f32(acc2, act_fn(r2), vld1q_f32(w2 + j +  8));
                            acc3 = vfmaq_f32(acc3, act_fn(r3), vld1q_f32(w2 + j + 12));
                        }
                        return vaddvq_f32(vaddq_f32(vaddq_f32(acc0, acc1), vaddq_f32(acc2, acc3))) + sb2;
                    };
                    for (int k = 0; k < len; ++k) {
                        const int s = s0 + k;
                        const float* br = base_buf + (size_t)k * (size_t)hw;
                        float sv = eval_fused(br, hp.dp_lp + (size_t)bidx_l[s] * (size_t)hw, s);
                        if (sc_on) dst_slot[s] = sv; else lg[s] += sv;
                        if (both) {
                            const int sd = s + half;
                            float svd = eval_fused(br, hp.dp_lp + (size_t)bidx_l[sd] * (size_t)hw, sd);
                            if (sc_on) dst_slot[sd] = svd; else lg[sd] += svd;
                        }
                    }
                };
                if (W->slot_act == 1) {
                    run_fused([](float32x4_t v) { return softsign_vec(v); });
                } else if (W->slot_act == 2) {
                    run_fused([](float32x4_t v) { return leaky_relu_vec(v); });
                } else if (W->slot_act == 3) {
                    run_fused([](float32x4_t v) { return hardtanh_vec(v); });
                } else if (W->slot_act == 4) {
                    run_fused([](float32x4_t v) { return fast_silu_vec(v); });
                } else {
                    run_fused([](float32x4_t v) { return fast_tanhf_vec(v); });
                }
                return;
            }

            // A-AMX6: Exact vvtanhf / silu over L1-resident 32-slot strips, separate exact dp_lp + sparse menu (Blocker 2 safe!)
            static constexpr int STRIP = 32;
            alignas(64) float h_strip[STRIP * MAX_HEAD_W];
            auto eval_exact_side = [&](int slot_offset) {
                for (int st = 0; st < len; st += STRIP) {
                    const int sl = std::min(STRIP, len - st);
                    for (int i = 0; i < sl; ++i) {
                        const int k = st + i;
                        const int slot_idx = s0 + k + slot_offset;
                        const float* br = base_buf + (size_t)k * (size_t)hw;
                        const float* dp = hp.dp_lp + (size_t)bidx_l[slot_idx] * (size_t)hw;
                        float* dst = h_strip + (size_t)i * (size_t)hw;
                        const float mv0 = p0[slot_idx], mv1 = p1[slot_idx], mv2 = p2[slot_idx], mv3 = p3[slot_idx], mv4 = p4[slot_idx];
                        const bool any_m = w_menu_nf || (mv0 != 0.0f) || (mv1 != 0.0f) || (mv2 != 0.0f) || (mv3 != 0.0f) || (mv4 != 0.0f);
                        if (!any_m) {
                            for (int j = 0; j < hw; j += 16) {
                                vst1q_f32(dst + j +  0, vaddq_f32(vld1q_f32(br + j +  0), vld1q_f32(dp + j +  0)));
                                vst1q_f32(dst + j +  4, vaddq_f32(vld1q_f32(br + j +  4), vld1q_f32(dp + j +  4)));
                                vst1q_f32(dst + j +  8, vaddq_f32(vld1q_f32(br + j +  8), vld1q_f32(dp + j +  8)));
                                vst1q_f32(dst + j + 12, vaddq_f32(vld1q_f32(br + j + 12), vld1q_f32(dp + j + 12)));
                            }
                        } else {
                            const float32x4_t vm0 = vdupq_n_f32(mv0), vm1 = vdupq_n_f32(mv1), vm2 = vdupq_n_f32(mv2),
                                              vm3 = vdupq_n_f32(mv3), vm4 = vdupq_n_f32(mv4);
                            const bool do0 = w_menu_nf || (mv0 != 0.0f);
                            const bool do1 = w_menu_nf || (mv1 != 0.0f);
                            const bool do2 = w_menu_nf || (mv2 != 0.0f);
                            const bool do3 = w_menu_nf || (mv3 != 0.0f);
                            const bool do4 = w_menu_nf || (mv4 != 0.0f);
                            for (int j = 0; j < hw; j += 16) {
                                float32x4_t r0 = vaddq_f32(vld1q_f32(br + j +  0), vld1q_f32(dp + j +  0));
                                float32x4_t r1 = vaddq_f32(vld1q_f32(br + j +  4), vld1q_f32(dp + j +  4));
                                float32x4_t r2 = vaddq_f32(vld1q_f32(br + j +  8), vld1q_f32(dp + j +  8));
                                float32x4_t r3 = vaddq_f32(vld1q_f32(br + j + 12), vld1q_f32(dp + j + 12));
                                if (do0) {
                                    r0 = vfmaq_f32(r0, vm0, vld1q_f32(w_menu + 0 * hw + j +  0));
                                    r1 = vfmaq_f32(r1, vm0, vld1q_f32(w_menu + 0 * hw + j +  4));
                                    r2 = vfmaq_f32(r2, vm0, vld1q_f32(w_menu + 0 * hw + j +  8));
                                    r3 = vfmaq_f32(r3, vm0, vld1q_f32(w_menu + 0 * hw + j + 12));
                                }
                                if (do1) {
                                    r0 = vfmaq_f32(r0, vm1, vld1q_f32(w_menu + 1 * hw + j +  0));
                                    r1 = vfmaq_f32(r1, vm1, vld1q_f32(w_menu + 1 * hw + j +  4));
                                    r2 = vfmaq_f32(r2, vm1, vld1q_f32(w_menu + 1 * hw + j +  8));
                                    r3 = vfmaq_f32(r3, vm1, vld1q_f32(w_menu + 1 * hw + j + 12));
                                }
                                if (do2) {
                                    r0 = vfmaq_f32(r0, vm2, vld1q_f32(w_menu + 2 * hw + j +  0));
                                    r1 = vfmaq_f32(r1, vm2, vld1q_f32(w_menu + 2 * hw + j +  4));
                                    r2 = vfmaq_f32(r2, vm2, vld1q_f32(w_menu + 2 * hw + j +  8));
                                    r3 = vfmaq_f32(r3, vm2, vld1q_f32(w_menu + 2 * hw + j + 12));
                                }
                                if (do3) {
                                    r0 = vfmaq_f32(r0, vm3, vld1q_f32(w_menu + 3 * hw + j +  0));
                                    r1 = vfmaq_f32(r1, vm3, vld1q_f32(w_menu + 3 * hw + j +  4));
                                    r2 = vfmaq_f32(r2, vm3, vld1q_f32(w_menu + 3 * hw + j +  8));
                                    r3 = vfmaq_f32(r3, vm3, vld1q_f32(w_menu + 3 * hw + j + 12));
                                }
                                if (do4) {
                                    r0 = vfmaq_f32(r0, vm4, vld1q_f32(w_menu + 4 * hw + j +  0));
                                    r1 = vfmaq_f32(r1, vm4, vld1q_f32(w_menu + 4 * hw + j +  4));
                                    r2 = vfmaq_f32(r2, vm4, vld1q_f32(w_menu + 4 * hw + j +  8));
                                    r3 = vfmaq_f32(r3, vm4, vld1q_f32(w_menu + 4 * hw + j + 12));
                                }
                                vst1q_f32(dst + j +  0, r0);
                                vst1q_f32(dst + j +  4, r1);
                                vst1q_f32(dst + j +  8, r2);
                                vst1q_f32(dst + j + 12, r3);
                            }
                        }
                    }
                    int n_el = sl * hw;
                    if (W->slot_act == 4) silu_inplace(h_strip, n_el);
                    else vvtanhf(h_strip, h_strip, &n_el);
                    for (int i = 0; i < sl; ++i) {
                        const int slot_idx = s0 + st + i + slot_offset;
                        float sv = neon_dot_w(h_strip + (size_t)i * (size_t)hw, w2, hw) + sb2;
                        if (sc_on) dst_slot[slot_idx] = sv; else lg[slot_idx] += sv;
                    }
                }
            };
            eval_exact_side(0);
            if (both) eval_exact_side(half);
        };

        // A-AMX5: Zero pool3 barrier! Only split a solo hand (n_hand==1 && n_shop==0) when parallel.
        auto apply_centered_slot = [&](int hi) {
            if (W->slot_center == 0) return;
            const HandPrep& hp = preps[hi];
            const int nv = hp.n_valid;
            if (nv <= 0) return;
            double acc = 0.0;
            for (int s = 0; s < nv; ++s) acc += (double)hp.slot_buf[s];
            const float mean = (float)(acc / (double)nv);
            float* lg = out_logits + (size_t)hp.b * A_DIM;
            for (int s = 0; s < nv; ++s) lg[s] += hp.slot_buf[s] - mean;
        };
        if (n_hand == 1 && n_shop == 0 && use_gcd && global_amx_pool().threads() > 1) {
            prep_hand(0);
            int half = preps[0].half;
            if (half >= 64) {
                int mid = half / 2;
                pool_for(2, use_gcd, [&](int ci) {
                    if (ci == 0) run_slot_chunk(0, 0, mid);
                    else run_slot_chunk(0, mid, half - mid);
                });
            } else {
                run_slot_chunk(0, 0, half);
            }
            apply_centered_slot(0);
        } else {
            // Merged single pool_for across all hands (prep + slot) and all shops!
            pool_for(n_hand + n_shop, use_gcd, [&](int ti) {
                if (ti < n_hand) {
                    prep_hand(ti);
                    run_slot_chunk(ti, 0, preps[ti].half);
                    apply_centered_slot(ti);
                } else {
                    shop_head_env(env_order[ti - n_hand], true);
                }
            });
        }
    } else if (n_shop > 0) {
        pool_for(n_shop, use_gcd, [&](int i) { shop_head_env(env_order[i], true); });
    }

    // 5a. Held consumables in non-shop phases (--tarot-steps): overwrite ONLY shop_refs action indices after slot_head.
    if (tarot_on) {
        for (int b = 0; b < B; ++b) {
            if (!shop_mask[b] && !substep_mask[b] && shop_rows_b[b].count > 0) {
                shop_head_env(b, false);
            }
        }
    }

    // 5b. Move heads (--joker-moves / --hand-moves): fill -1e8 on move sub-steps, then overwrite move/hmove indices.
    if (W->has_move_head || W->has_hmove_head) {
        for (int b = 0; b < B; ++b) {
            if (substep_mask[b]) {
                float* lg = out_logits + (size_t)b * A_DIM;
                float32x4_t vneg = vdupq_n_f32(-1e8f);
                for (int a = 0; a < A_DIM; a += 4) vst1q_f32(lg + a, vneg);
            }
        }
    }
    int jm_entry_a[MAX_CHUNK];
    int hm_entry_a[MAX_CHUNK];
    for (int b = 0; b < B; ++b) { jm_entry_a[b] = -1; hm_entry_a[b] = -1; }
    if (W->has_move_head && move_jokers != nullptr && move_refs != nullptr) {
        alignas(64) float xm[MOVE_REFS_N * MOVE_ROW_IN_W];
        alignas(64) float ctx_m[MAX_HEAD_W];
        alignas(64) float h1_m[MOVE_REFS_N * MAX_HEAD_W];
        alignas(64) float h2_m[MOVE_REFS_N * MAX_HEAD_W];
        alignas(64) float z_m[MOVE_REFS_N];
        int act_m[MOVE_REFS_N];
        const bool facts = W->copier_compat != nullptr;
        const copier::Table table = W->copier_table();
        bool has_fact[MOVE_REFS_N];
        float copier_in[MOVE_REFS_N][copier::IN];
        for (int b = 0; b < B; ++b) {
            float* lg = out_logits + (size_t)b * A_DIM;
            const float* refs = move_refs + (size_t)b * MOVE_REFS_N * MOVE_REFS_W;
            const float* mj = move_jokers + (size_t)b * MOVE_JOKERS_N * 15;
            copier::Board board;
            if (facts) board = copier::read_board(mj, entity_cnt[b * 5 + 1], table);
            int nm = 0;
            for (int r = 0; r < MOVE_REFS_N; ++r) {
                const float* rr = refs + r * MOVE_REFS_W;
                if (rr[0] <= 0.5f) continue;
                int kind = (int)std::lrintf(rr[0]);
                int a_idx = (int)std::lrintf(rr[1]);
                if (kind == 1) jm_entry_a[b] = a_idx;
                int fr = (int)std::lrintf(rr[2]);
                int to = (int)std::lrintf(rr[3]);
                float is_undo = (float)std::lrintf(rr[4]);
                float* dst = xm + nm * MOVE_ROW_IN_W;
                std::memset(dst, 0, MOVE_ROW_IN_W * sizeof(float));
                int kc = std::min(std::max(kind - 1, 0), 2);
                dst[kc] = 1.0f;
                int fr_ok = (fr >= 1 && fr <= MOVE_JOKERS_N) ? 1 : 0;
                int to_ok = (to >= 1 && to <= MOVE_JOKERS_N) ? 1 : 0;
                int fk = 0, tk = 0;
                if (fr_ok) {
                    const float* frow = mj + (fr - 1) * 15;
                    std::memcpy(dst + 3, frow, 15 * sizeof(float));
                    dst[18 + (fr - 1)] = 1.0f;
                    fk = std::min(std::max((int)std::lrintf(frow[0] * (float)W->n_keys), 0), W->n_keys);
                }
                if (to_ok) {
                    const float* trow = mj + (to - 1) * 15;
                    std::memcpy(dst + 34, trow, 15 * sizeof(float));
                    dst[49 + (to - 1)] = 1.0f;
                    tk = std::min(std::max((int)std::lrintf(trow[0] * (float)W->n_keys), 0), W->n_keys);
                }
                dst[65] = is_undo;
                dst[66] = (kind == 3 && fr_ok && to_ok) ? ((float)(to - fr) / (float)MOVE_JOKERS_N) : 0.0f;
                std::memcpy(dst + 67, W->pi_key_emb + (size_t)fk * 8, 8 * sizeof(float));
                std::memcpy(dst + 75, W->pi_key_emb + (size_t)tk * 8, 8 * sizeof(float));
                has_fact[nm] = false;
                if (facts) {
                    float feat[copier::FEAT];
                    int32_t keys[copier::JOKERS];
                    has_fact[nm] = copier::move_facts(mj, board, kind, fr, to, table, feat, keys);
                    if (has_fact[nm]) copier::input(feat, keys, W->pi_key_emb, copier_in[nm]);
                }
                act_m[nm] = a_idx;
                ++nm;
            }
            if (nm == 0) continue;
            cblas_sgemv(CblasRowMajor, CblasNoTrans, hw, tw, 1.0f,
                        W->move_ctx_w, tw, out_latent_pi + (size_t)b * (size_t)tw, 1, 0.0f, ctx_m, 1);
            cblas_sgemm(CblasRowMajor, CblasNoTrans, CblasTrans, nm, hw, MOVE_ROW_IN_W, 1.0f,
                        xm, MOVE_ROW_IN_W, W->move_row_w, MOVE_ROW_IN_W, 0.0f, h1_m, hw);
            for (int r = 0; r < nm; ++r) {
                float* hr = h1_m + (size_t)r * (size_t)hw;
                for (int j = 0; j < hw; j += 4) {
                    float32x4_t v = vaddq_f32(vld1q_f32(hr + j), vaddq_f32(vld1q_f32(W->move_row_b + j), vld1q_f32(ctx_m + j)));
                    vst1q_f32(hr + j, v);
                }
                if (has_fact[r]) copier::add(W->copy_move_w, copier_in[r], hw, hr);
            }
            int nhw = nm * hw;
            vvtanhf(h1_m, h1_m, &nhw);
            cblas_sgemm(CblasRowMajor, CblasNoTrans, CblasTrans, nm, hw, hw, 1.0f,
                        h1_m, hw, W->move_mid_w, hw, 0.0f, h2_m, hw);
            for (int r = 0; r < nm; ++r) {
                float* hr = h2_m + (size_t)r * (size_t)hw;
                for (int j = 0; j < hw; j += 4) {
                    vst1q_f32(hr + j, vaddq_f32(vld1q_f32(hr + j), vld1q_f32(W->move_mid_b + j)));
                }
            }
            vvtanhf(h2_m, h2_m, &nhw);
            cblas_sgemv(CblasRowMajor, CblasNoTrans, nm, hw, 1.0f, h2_m, hw, W->move_out_w, 1, 0.0f, z_m, 1);
            const float mob = W->move_out_b;
            float pb_add = 0.0f;
            if (W->has_move_phase_bias && !substep_mask[b] && !tarot_sub_mask[b]) {
                const float* gb = global_obs + (size_t)b * 235;
                int ph = -1;
                if (gb[0] > 0.5f) ph = 0;
                if (gb[1] > 0.5f) ph = 1;
                if (gb[3] > 0.5f) ph = 2;
                if (gb[4] > 0.5f) ph = 3;
                if (ph >= 0) pb_add = W->move_phase_b[ph];
            }
            for (int r = 0; r < nm; ++r) {
                float zv = z_m[r] + mob;
                if (pb_add != 0.0f && act_m[r] == jm_entry_a[b]) zv += pb_add;
                lg[act_m[r]] = zv;
            }
        }
    }
    if (W->has_hmove_head && shop_cards != nullptr && hmove_refs != nullptr) {
        alignas(64) float xhm[HMOVE_REFS_N * HMOVE_ROW_IN_W];
        alignas(64) float ctx_hm[MAX_HEAD_W];
        alignas(64) float h1_hm[HMOVE_REFS_N * MAX_HEAD_W];
        alignas(64) float h2_hm[HMOVE_REFS_N * MAX_HEAD_W];
        alignas(64) float z_hm[HMOVE_REFS_N];
        int act_hm[HMOVE_REFS_N];
        for (int b = 0; b < B; ++b) {
            float* lg = out_logits + (size_t)b * A_DIM;
            const float* refs = hmove_refs + (size_t)b * HMOVE_REFS_N * HMOVE_REFS_W;
            const float* sc = shop_cards + (size_t)b * HMOVE_SLOTS_N * 15;
            int nhm = 0;
            for (int r = 0; r < HMOVE_REFS_N; ++r) {
                const float* rr = refs + r * HMOVE_REFS_W;
                if (rr[0] <= 0.5f) continue;
                int kind = (int)std::lrintf(rr[0]);
                int a_idx = (int)std::lrintf(rr[1]);
                if (kind == 1) hm_entry_a[b] = a_idx;
                int fr = (int)std::lrintf(rr[2]);
                int to = (int)std::lrintf(rr[3]);
                float is_undo = (float)std::lrintf(rr[4]);
                float* dst = xhm + nhm * HMOVE_ROW_IN_W;
                std::memset(dst, 0, HMOVE_ROW_IN_W * sizeof(float));
                int kc = std::min(std::max(kind - 1, 0), 2);
                dst[kc] = 1.0f;
                int fr_ok = (fr >= 1 && fr <= HMOVE_SLOTS_N) ? 1 : 0;
                int to_ok = (to >= 1 && to <= HMOVE_SLOTS_N) ? 1 : 0;
                if (fr_ok) {
                    const float* frow = sc + (fr - 1) * 15;
                    std::memcpy(dst + 3, frow, 15 * sizeof(float));
                    dst[18 + (fr - 1)] = 1.0f;
                }
                if (to_ok) {
                    const float* trow = sc + (to - 1) * 15;
                    std::memcpy(dst + 50, trow, 15 * sizeof(float));
                    dst[65 + (to - 1)] = 1.0f;
                }
                dst[97] = is_undo;
                dst[98] = (kind == 3 && fr_ok && to_ok) ? ((float)(to - fr) / (float)HMOVE_SLOTS_N) : 0.0f;
                act_hm[nhm] = a_idx;
                ++nhm;
            }
            if (nhm == 0) continue;
            cblas_sgemv(CblasRowMajor, CblasNoTrans, hw, tw, 1.0f,
                        W->hmove_ctx_w, tw, out_latent_pi + (size_t)b * (size_t)tw, 1, 0.0f, ctx_hm, 1);
            cblas_sgemm(CblasRowMajor, CblasNoTrans, CblasTrans, nhm, hw, HMOVE_ROW_IN_W, 1.0f,
                        xhm, HMOVE_ROW_IN_W, W->hmove_row_w, HMOVE_ROW_IN_W, 0.0f, h1_hm, hw);
            for (int r = 0; r < nhm; ++r) {
                float* hr = h1_hm + (size_t)r * (size_t)hw;
                for (int j = 0; j < hw; j += 4) {
                    float32x4_t v = vaddq_f32(vld1q_f32(hr + j), vaddq_f32(vld1q_f32(W->hmove_row_b + j), vld1q_f32(ctx_hm + j)));
                    vst1q_f32(hr + j, v);
                }
            }
            int nhw = nhm * hw;
            vvtanhf(h1_hm, h1_hm, &nhw);
            cblas_sgemm(CblasRowMajor, CblasNoTrans, CblasTrans, nhm, hw, hw, 1.0f,
                        h1_hm, hw, W->hmove_mid_w, hw, 0.0f, h2_hm, hw);
            for (int r = 0; r < nhm; ++r) {
                float* hr = h2_hm + (size_t)r * (size_t)hw;
                for (int j = 0; j < hw; j += 4) {
                    vst1q_f32(hr + j, vaddq_f32(vld1q_f32(hr + j), vld1q_f32(W->hmove_mid_b + j)));
                }
            }
            vvtanhf(h2_hm, h2_hm, &nhw);
            cblas_sgemv(CblasRowMajor, CblasNoTrans, nhm, hw, 1.0f, h2_hm, hw, W->hmove_out_w, 1, 0.0f, z_hm, 1);
            const float hmob = W->hmove_out_b;
            float hpb_add = 0.0f;
            if (W->has_move_phase_bias && !substep_mask[b] && !tarot_sub_mask[b]) {
                const float* gb = global_obs + (size_t)b * 235;
                int ph = -1;
                if (gb[0] > 0.5f) ph = 0;
                if (gb[1] > 0.5f) ph = 1;
                if (gb[3] > 0.5f) ph = 2;
                if (gb[4] > 0.5f) ph = 3;
                if (ph >= 0) hpb_add = W->hmove_phase_b[ph];
            }
            for (int r = 0; r < nhm; ++r) {
                float zv = z_hm[r] + hmob;
                if (hpb_add != 0.0f && act_hm[r] == hm_entry_a[b]) zv += hpb_add;
                lg[act_hm[r]] = zv;
            }
        }
    }
    if (W->jmove_anchor || W->hmove_anchor) {
        for (int b = 0; b < B; ++b) {
            if (substep_mask[b] || tarot_sub_mask[b]) continue;
            const int ja = W->jmove_anchor ? jm_entry_a[b] : -1;
            const int ha = W->hmove_anchor ? hm_entry_a[b] : -1;
            if (ja < 0 && ha < 0) continue;
            float* lg = out_logits + (size_t)b * A_DIM;
            const uint8_t* mk = masks + (size_t)b * A_DIM;
            int excl[64];
            int n_excl = 0;
            if (W->has_move_head && move_refs != nullptr) {
                const float* mrefs = move_refs + (size_t)b * MOVE_REFS_N * MOVE_REFS_W;
                for (int r = 0; r < MOVE_REFS_N && n_excl < 64; ++r) {
                    if (mrefs[r * MOVE_REFS_W] > 0.5f) {
                        excl[n_excl++] = (int)std::lrintf(mrefs[r * MOVE_REFS_W + 1]);
                    }
                }
            }
            if (W->has_hmove_head && hmove_refs != nullptr) {
                const float* hrefs = hmove_refs + (size_t)b * HMOVE_REFS_N * HMOVE_REFS_W;
                for (int r = 0; r < HMOVE_REFS_N && n_excl < 64; ++r) {
                    if (hrefs[r * HMOVE_REFS_W] > 0.5f) {
                        excl[n_excl++] = (int)std::lrintf(hrefs[r * HMOVE_REFS_W + 1]);
                    }
                }
            }
            float max_r = -INFINITY;
            int any_r = 0;
            for (int a = 0; a < A_DIM; ++a) {
                if (!mk[a]) continue;
                bool is_ex = false;
                for (int k = 0; k < n_excl; ++k) if (excl[k] == a) { is_ex = true; break; }
                if (is_ex) continue;
                float v = lg[a];
                if (!any_r || v > max_r) max_r = v;
                any_r = 1;
            }
            if (any_r) {
                float sum_e = 0.0f;
                for (int a = 0; a < A_DIM; ++a) {
                    if (!mk[a]) continue;
                    bool is_ex = false;
                    for (int k = 0; k < n_excl; ++k) if (excl[k] == a) { is_ex = true; break; }
                    if (is_ex) continue;
                    sum_e += std::exp(lg[a] - max_r);
                }
                const float lse_r = max_r + std::log(sum_e);
                if (ja >= 0) lg[ja] += lse_r;
                if (ha >= 0) lg[ha] += lse_r;
            }
        }
    }

    // 6. Masked sampling across B envs (serial when B <= 4 to avoid barrier overhead)
    std::atomic<int> status{0};
    pool_for(B, (B > 4) ? use_gcd : 0, [&](int b) {
        int legal_idx[A_DIM];
        float legal_val[A_DIM];
        float legal_exp[A_DIM];
        const float* lg = out_logits + (size_t)b * A_DIM;
        const uint8_t* mk = masks + (size_t)b * A_DIM;
        int n_leg = 0;
        float max_l = -1e30f;
        for (int a = 0; a < A_DIM; a += 16) {
            uint8x16_t v = vld1q_u8(mk + a);
            if (vmaxvq_u8(v) == 0) continue;
            for (int k = 0; k < 16; ++k) {
                int idx = a + k;
                if (mk[idx]) {
                    float val = lg[idx];
                    legal_idx[n_leg] = idx;
                    legal_val[n_leg] = val;
                    if (val > max_l) max_l = val;
                    ++n_leg;
                }
            }
        }
        bool finite = std::isfinite(out_values[b]);
        for (int i = 0; i < n_leg; ++i) finite = finite && std::isfinite(legal_val[i]);
        if (!finite) {
            out_actions[b] = -1;
            out_log_probs[b] = NAN;
            status.store(AMX_NONFINITE, std::memory_order_relaxed);
            return;
        }
        if (n_leg <= 1) {
            out_actions[b] = n_leg == 1 ? (int64_t)legal_idx[0] : 0;
            out_log_probs[b] = n_leg == 1 ? 0.0f : -std::log((float)A_DIM);
            return;
        }
        for (int i = 0; i < n_leg; ++i) legal_val[i] -= max_l;
        vvexpf(legal_exp, legal_val, &n_leg);
        double sum_e = 0.0;
        for (int i = 0; i < n_leg; ++i) sum_e += (double)legal_exp[i];
        if (!(std::isfinite(sum_e) && sum_e > 0.0)) {
            out_actions[b] = -1;
            out_log_probs[b] = NAN;
            status.store(AMX_NONFINITE, std::memory_order_relaxed);
            return;
        }
        double target = (double)u_rand[b] * sum_e;
        double cdf = 0.0;
        int chosen = n_leg - 1;
        for (int i = 0; i < n_leg; ++i) {
            cdf += (double)legal_exp[i];
            if (cdf > target) { chosen = i; break; }
        }
        out_actions[b] = (int64_t)legal_idx[chosen];
        out_log_probs[b] = legal_val[chosen] - (float)std::log(sum_e);
    });
    return status.load(std::memory_order_relaxed);
}

extern "C" int rollout_forward_amx(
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
    const float* __restrict__ pending_obs,
    const float* __restrict__ move_jokers,
    const float* __restrict__ move_refs,
    const float* __restrict__ tarot_pending,
    const float* __restrict__ hand_pending,
    const float* __restrict__ hmove_refs,
    const uint8_t* __restrict__ masks,
    const float* __restrict__ u_rand,
    int use_gcd,
    float* __restrict__ out_values,
    float* __restrict__ out_latent_pi,
    float* __restrict__ out_logits,
    int64_t* __restrict__ out_actions,
    float* __restrict__ out_log_probs
) {
    if (B <= 0) return 0;
    int status = 0;
    for (int off = 0; off < B; off += MAX_CHUNK) {
        int cb = std::min(MAX_CHUNK, B - off);
        status |= rollout_forward_amx_chunk(
            W, cb,
            x_pi_act + (size_t)off * W->d_pi_act,
            vf_flat + (size_t)off * W->d_vf_flat,
            nullptr, 0, 0,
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
            nullptr,
            shop_item ? (shop_item + (size_t)off * W->shop_item_n * W->shop_item_w) : nullptr,
            consumable ? (consumable + (size_t)off * W->consumable_dim) : nullptr,
            pending_obs ? (pending_obs + (size_t)off * 16) : nullptr,
            move_jokers ? (move_jokers + (size_t)off * MOVE_JOKERS_N * 15) : nullptr,
            move_refs ? (move_refs + (size_t)off * MOVE_REFS_N * MOVE_REFS_W) : nullptr,
            tarot_pending ? (tarot_pending + (size_t)off * 8) : nullptr,
            hand_pending ? (hand_pending + (size_t)off * 16) : nullptr,
            hmove_refs ? (hmove_refs + (size_t)off * HMOVE_REFS_N * HMOVE_REFS_W) : nullptr,
            masks + (size_t)off * A_DIM,
            u_rand + off,
            use_gcd,
            out_values + off,
            out_latent_pi + (size_t)off * (size_t)W->trunk_w,
            out_logits + (size_t)off * A_DIM,
            out_actions + off,
            out_log_probs + off
        );
    }
    return status;
}

extern "C" int masked_sample_only(
    int B,
    const float* __restrict__ logits,
    const uint8_t* __restrict__ masks,
    const float* __restrict__ u_rand,
    int64_t* __restrict__ out_actions,
    float* __restrict__ out_log_probs
) {
    if (B <= 0) return 0;
    int status = 0;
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
        bool finite = true;
        for (int i = 0; i < n_leg; ++i) finite = finite && std::isfinite(legal_val[i]);
        if (!finite) {
            out_actions[b] = -1;
            out_log_probs[b] = NAN;
            status = AMX_NONFINITE;
            continue;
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
        if (!(std::isfinite(sum_e) && sum_e > 0.0)) {
            out_actions[b] = -1;
            out_log_probs[b] = NAN;
            status = AMX_NONFINITE;
            continue;
        }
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
    return status;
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

extern "C" int rollout_forward_amx_from_slabs_range(
    const ActorWeights* __restrict__ W,
    const BufferSlabsC* __restrict__ S,
    int env_start,
    int env_count,
    int pos,
    float* __restrict__ /*x_pi_buf*/,
    float* __restrict__ /*vf_flat_buf*/,
    const float* __restrict__ u_rand,
    int use_gcd,
    float* __restrict__ out_values,
    float* __restrict__ out_latent_pi,
    float* __restrict__ out_logits,
    int64_t* __restrict__ out_actions,
    float* __restrict__ out_log_probs
) {
    if (W == nullptr || S == nullptr || pos < 0 || env_start < 0 || env_count < 0) return AMX_NONFINITE;
    if (env_count == 0) return 0;
    int status = 0;
    const int64_t p = (int64_t)pos;

    const float* jk = reinterpret_cast<const float*>(S->joker_base + (uint64_t)(p * S->joker_step));
    const float* ec = reinterpret_cast<const float*>(S->ec_base + (uint64_t)(p * S->ec_step));
    const float* hc = reinterpret_cast<const float*>(S->hc_base + (uint64_t)(p * S->hc_step));
    const float* m0 = reinterpret_cast<const float*>(S->m0_base + (uint64_t)(p * S->m0_step));
    const float* m1 = reinterpret_cast<const float*>(S->m1_base + (uint64_t)(p * S->m1_step));
    const float* m2 = reinterpret_cast<const float*>(S->m2_base + (uint64_t)(p * S->m2_step));
    const float* m3 = reinterpret_cast<const float*>(S->m3_base + (uint64_t)(p * S->m3_step));
    const float* m4 = reinterpret_cast<const float*>(S->m4_base + (uint64_t)(p * S->m4_step));
    const float* gl = reinterpret_cast<const float*>(S->global_base + (uint64_t)(p * S->global_step));
    const float* v3 = reinterpret_cast<const float*>(S->v3_base + (uint64_t)(p * S->v3_step));
    const float* sb = reinterpret_cast<const float*>(S->shop_base_base + (uint64_t)(p * S->shop_base_step));
    const float* sc = reinterpret_cast<const float*>(S->shop_cards_base + (uint64_t)(p * S->shop_cards_step));
    const uint8_t* sr_u8 = reinterpret_cast<const uint8_t*>(S->shop_refs_base + (uint64_t)(p * S->shop_refs_step));
    const float* si = reinterpret_cast<const float*>(S->shop_item_base + (uint64_t)(p * S->shop_item_step));
    const float* co = reinterpret_cast<const float*>(S->consumable_base + (uint64_t)(p * S->consumable_step));
    const uint8_t* mk = reinterpret_cast<const uint8_t*>(S->masks_base + (uint64_t)(p * S->masks_step));
    const float* pe = S->pending_base ? reinterpret_cast<const float*>(S->pending_base + (uint64_t)(p * S->pending_step)) : nullptr;
    const float* mj = S->move_jokers_base ? reinterpret_cast<const float*>(S->move_jokers_base + (uint64_t)(p * S->move_jokers_step)) : nullptr;
    const float* mr = S->move_refs_base ? reinterpret_cast<const float*>(S->move_refs_base + (uint64_t)(p * S->move_refs_step)) : nullptr;
    const float* tp = S->tarot_pending_base ? reinterpret_cast<const float*>(S->tarot_pending_base + (uint64_t)(p * S->tarot_pending_step)) : nullptr;
    const float* hp = S->hand_pending_base ? reinterpret_cast<const float*>(S->hand_pending_base + (uint64_t)(p * S->hand_pending_step)) : nullptr;
    const float* hmr = S->hmove_refs_base ? reinterpret_cast<const float*>(S->hmove_refs_base + (uint64_t)(p * S->hmove_refs_step)) : nullptr;

    for (int off = 0; off < env_count; off += MAX_CHUNK) {
        int cb = std::min(MAX_CHUNK, env_count - off);
        int goff = env_start + off;
        status |= rollout_forward_amx_chunk(
            W, cb,
            nullptr,
            nullptr,
            S, goff, p,
            jk + (size_t)goff * 120,
            ec + (size_t)goff * 5,
            hc + (size_t)goff * 120,
            m0 + (size_t)goff * S->menu_stride,
            m1 + (size_t)goff * S->menu_stride,
            m2 + (size_t)goff * S->menu_stride,
            m3 + (size_t)goff * S->menu_stride,
            m4 + (size_t)goff * S->menu_stride,
            S->menu_stride,
            gl + (size_t)goff * 235,
            v3 + (size_t)goff * 185,
            sb + (size_t)goff * W->shop_base_n * W->shop_base_w,
            sc + (size_t)goff * W->shop_cards_n * W->shop_cards_w,
            nullptr,
            sr_u8 + (size_t)goff * A_DIM * 4,
            si + (size_t)goff * W->shop_item_n * W->shop_item_w,
            co + (size_t)goff * W->consumable_dim,
            pe ? (pe + (size_t)goff * 16) : nullptr,
            mj ? (mj + (size_t)goff * MOVE_JOKERS_N * 15) : nullptr,
            mr ? (mr + (size_t)goff * MOVE_REFS_N * MOVE_REFS_W) : nullptr,
            tp ? (tp + (size_t)goff * 8) : nullptr,
            hp ? (hp + (size_t)goff * 16) : nullptr,
            hmr ? (hmr + (size_t)goff * HMOVE_REFS_N * HMOVE_REFS_W) : nullptr,
            mk + (size_t)goff * A_DIM,
            u_rand + off,
            use_gcd,
            out_values + off,
            out_latent_pi + (size_t)off * (size_t)W->trunk_w,
            out_logits + (size_t)off * A_DIM,
            out_actions + off,
            out_log_probs + off
        );
    }
    return status;
}

extern "C" int rollout_forward_amx_from_slabs(
    const ActorWeights* __restrict__ W,
    const BufferSlabsC* __restrict__ S,
    int B,
    int pos,
    float* __restrict__ x_pi_buf,
    float* __restrict__ vf_flat_buf,
    const float* __restrict__ u_rand,
    int use_gcd,
    float* __restrict__ out_values,
    float* __restrict__ out_latent_pi,
    float* __restrict__ out_logits,
    int64_t* __restrict__ out_actions,
    float* __restrict__ out_log_probs
) {
    return rollout_forward_amx_from_slabs_range(
        W, S, 0, B, pos, x_pi_buf, vf_flat_buf, u_rand, use_gcd,
        out_values, out_latent_pi, out_logits, out_actions, out_log_probs
    );
}

// Exact float64 SB3 VecNormalize reward update + clip (0.0 ULP match to NumPy pairwise RunningMeanStd.update).
static double pairwise_sum_f64(const double* x, int n) {
#pragma clang fp contract(off)
    if (n <= 0) return 0.0;
    if (n == 1) return x[0];
    if (n == 2) return x[0] + x[1];
    if (n == 16) {
        // Matches NumPy's 8-element SIMD block accumulator + pairwise fold to 0.0 ULP.
        double tmp[8];
        for (int i = 0; i < 8; ++i) tmp[i] = x[i] + x[i + 8];
        return pairwise_sum_f64(tmp, 8);
    }
    if (n <= 8) {
        double tmp[8];
        for (int i = 0; i < n; ++i) tmp[i] = x[i];
        int m = n;
        while (m > 1) {
            int k = 0;
            for (int i = 0; i + 1 < m; i += 2) tmp[k++] = tmp[i] + tmp[i + 1];
            if (m & 1) tmp[k++] = tmp[m - 1];
            m = k;
        }
        return tmp[0];
    }
    int mid = n / 2;
    return pairwise_sum_f64(x, mid) + pairwise_sum_f64(x + mid, n - mid);
}

// Prevent Apple Clang -ffp-contract=fast from fusing a*b+c into fmadd where NumPy does separate mul+add.
template <typename T>
static inline T no_fma_mul(T a, T b) {
    T r = a * b;
    asm volatile("" : "+w"(r));
    return r;
}

static inline double no_fma_div(double a, double b) {
    double r = a / b;
    asm volatile("" : "+w"(r));
    return r;
}

extern "C" void vecnorm_step_reward(
    int B,
    const float* __restrict__ raw_rewards,
    const uint8_t* __restrict__ dones,
    double* __restrict__ returns_buf,
    double* __restrict__ rms_mean,
    double* __restrict__ rms_var,
    double* __restrict__ rms_count,
    double gamma,
    double clip_reward,
    double epsilon,
    int training,
    int norm_reward,
    float* __restrict__ out_norm_rewards
) {
    if (training) {
        double sq_stack[64];
        std::vector<double> sq_heap;
        double* sq_ptr = (B <= 64) ? sq_stack : (sq_heap.resize((size_t)B), sq_heap.data());
        for (int i = 0; i < B; ++i) {
            returns_buf[i] = no_fma_mul(returns_buf[i], gamma) + (double)raw_rewards[i];
        }
        double batch_mean = pairwise_sum_f64(returns_buf, B) / (double)B;
        for (int i = 0; i < B; ++i) {
            double d = returns_buf[i] - batch_mean;
            sq_ptr[i] = d * d;
        }
        double batch_var = pairwise_sum_f64(sq_ptr, B) / (double)B;
        double mean = *rms_mean;
        double var = *rms_var;
        double count = *rms_count;
        double batch_count = (double)B;
        double delta = batch_mean - mean;
        double tot_count = count + batch_count;
        double new_mean = mean + no_fma_div(no_fma_mul(delta, batch_count), tot_count);
        double m_a = no_fma_mul(var, count);
        double m_b = no_fma_mul(batch_var, batch_count);
        double d2 = no_fma_mul(delta, delta);
        double m_2 = (m_a + m_b) + no_fma_div(no_fma_mul(no_fma_mul(d2, count), batch_count), tot_count);
        double new_var = m_2 / tot_count;
        *rms_mean = new_mean;
        *rms_var = new_var;
        *rms_count = batch_count + count;
    }
    if (norm_reward) {
        double denom = std::sqrt(*rms_var + epsilon);
        for (int i = 0; i < B; ++i) {
            double v = (double)raw_rewards[i] / denom;
            if (v < -clip_reward) v = -clip_reward;
            else if (v > clip_reward) v = clip_reward;
            out_norm_rewards[i] = (float)v;
        }
    } else {
        for (int i = 0; i < B; ++i) {
            out_norm_rewards[i] = raw_rewards[i];
        }
    }
    for (int i = 0; i < B; ++i) {
        if (dones[i]) returns_buf[i] = 0.0;
    }
}

// Rewards are consumed after collection. Replay the same fp64 running statistics in
// time order, resetting each environment immediately after its terminal reward.
extern "C" void vecnorm_rollout_reward(
    int steps, int n_envs, const float* raw, const uint8_t* dones,
    double* returns_buf, double* mean, double* var, double* count,
    double gamma, double clip, double eps, int training, int normalize, float* out
) {
    for (int t = 0; t < steps; ++t) {
        size_t off = (size_t)t * n_envs;
        vecnorm_step_reward(n_envs, raw + off, dones + off, returns_buf, mean, var, count,
                            gamma, clip, eps, training, normalize, out + off);
    }
}

extern "C" void amx_fast_silu_test(const float* in, float* out, int n) {
    int i = 0;
    for (; i + 4 <= n; i += 4) vst1q_f32(out + i, fast_silu_vec(vld1q_f32(in + i)));
    if (i < n) {
        alignas(16) float tmp[4] = {0.0f, 0.0f, 0.0f, 0.0f};
        for (int j = 0; i + j < n; ++j) tmp[j] = in[i + j];
        vst1q_f32(tmp, fast_silu_vec(vld1q_f32(tmp)));
        for (int j = 0; i + j < n; ++j) out[i + j] = tmp[j];
    }
}

extern "C" void amx_fast_tanh_test(const float* in, float* out, int n) {
    if (in != out) std::memcpy(out, in, (size_t)n * sizeof(float));
    fast_tanhf_inplace(out, n);
}

extern "C" void cpp_gae_f32(
    int steps, int n_envs, const float* rewards, const float* values,
    const float* starts, const float* last, const uint8_t* dones,
    float gamma, float gamma_lambda, float* advantages, float* returns_buf
) {
    // NumPy rounds after each multiply. Fusing the multiply with the following
    // add here changes later advantages, even when every input is identical.
    for (int t = steps - 1; t >= 0; --t) {
        bool final = t == steps - 1;
        for (int e = 0; e < n_envs; ++e) {
            size_t i = (size_t)t * n_envs + e;
            float live = 1.0f - (final ? (float)dones[e] : starts[i + n_envs]);
            float next_value = final ? last[e] : values[i + n_envs];
            float next_gae = final ? 0.0f : advantages[i + n_envs];
            float delta = rewards[i] + no_fma_mul(gamma * next_value, live) - values[i];
            advantages[i] = delta + no_fma_mul(gamma_lambda * live, next_gae);
            returns_buf[i] = advantages[i] + values[i];
        }
    }
}

// A-PY1: C++ AMX critic-only forward pass for end-of-rollout predict_values(self._last_obs) (replaces PyTorch CPU fallback).
extern "C" int predict_values_amx(
    const ActorWeights* __restrict__ W,
    int B,
    const float* __restrict__ vf_flat,
    const float* __restrict__ joker,
    const float* __restrict__ entity_cnt,
    const float* __restrict__ global_obs,
    const float* __restrict__ shop_base,
    const float* __restrict__ shop_cards,
    const float* __restrict__ shop_refs,
    const float* __restrict__ pending_obs,
    const float* __restrict__ tarot_pending,
    const float* __restrict__ hand_pending,
    const float* __restrict__ move_jokers, // (B, 16, 15), read only when copier facts are on
    int use_gcd,
    float* __restrict__ out_values
) {
    if (B <= 0) return 0;
    if (W == nullptr || vf_flat == nullptr || joker == nullptr || entity_cnt == nullptr ||
        global_obs == nullptr || shop_base == nullptr || shop_cards == nullptr ||
        shop_refs == nullptr || out_values == nullptr ||
        (W->copier_compat != nullptr && move_jokers == nullptr)) {
        return AMX_NONFINITE;
    }
    const int d_vf = W->d_vf;
    const int d_vff = W->d_vf_flat;
    const int tw = W->trunk_w;
    const int tw_half = tw / 2;
    const int hw = W->head_w;
    if (tw <= 0 || tw > MAX_TRUNK_W || (tw & 31) != 0 || hw <= 0 || hw > MAX_HEAD_W || (hw & 15) != 0) {
        return AMX_NONFINITE;
    }
    for (int off = 0; off < B; off += MAX_CHUNK) {
        int cb = std::min(MAX_CHUNK, B - off);
        alignas(64) float vf_in_stack[MAX_CHUNK * 2048];
        std::vector<float> vf_in_heap;
        float* vf_in = (d_vf <= 2048) ? vf_in_stack : (vf_in_heap.resize((size_t)cb * (size_t)d_vf), vf_in_heap.data());
        alignas(64) float h_vf1[MAX_CHUNK * MAX_TRUNK_W];
        alignas(64) float h_vf2[MAX_CHUNK * MAX_TRUNK_W];

        uint8_t shop_mask[MAX_CHUNK];
        int n_shop = 0;
        const bool tarot_on = (W->has_tarot_steps != 0);
        for (int b = 0; b < cb; ++b) {
            const int gb = off + b;
            const float* g = global_obs + (size_t)gb * 235;
            uint8_t is_tarot_sub = (tarot_on && tarot_pending != nullptr && tarot_pending[(size_t)gb * 8] > 0.5f) ? 1 : 0;
            uint8_t is_jm_sub = (W->has_move_head && pending_obs != nullptr && pending_obs[(size_t)gb * 16] <= 0.5f) ? 1 : 0;
            uint8_t is_hm_sub = (W->has_hmove_head && hand_pending != nullptr && hand_pending[(size_t)gb * 16] <= 0.5f) ? 1 : 0;
            uint8_t is_mv_sub = (!is_tarot_sub && (is_jm_sub || is_hm_sub)) ? 1 : 0;
            uint8_t is_sh = (is_tarot_sub || (!is_mv_sub && (g[3] > 0.5f || g[4] > 0.5f))) ? 1 : 0;
            shop_mask[b] = tarot_on ? (uint8_t)(!is_mv_sub) : is_sh;
            if (shop_mask[b]) ++n_shop;
        }
        ShopEnvRows* shop_rows_b = nullptr;
        if (n_shop) {
            static thread_local std::unique_ptr<ShopEnvRows[]> pv_cache(new ShopEnvRows[MAX_CHUNK]);
            shop_rows_b = pv_cache.get();
        }
        pool_for(cb, use_gcd, [&](int b) {
            const int gb = off + b;
            float* dst = vf_in + (size_t)b * d_vf;
            std::memcpy(dst, vf_flat + (size_t)gb * d_vff, (size_t)d_vff * sizeof(float));
            if (shop_mask[b]) {
                ShopEnvRows& rows = shop_rows_b[b];
                extract_shop_rows_env(
                    W, shop_refs + (size_t)gb * A_DIM * 4, nullptr,
                    shop_base + (size_t)gb * W->shop_base_n * W->shop_base_w,
                    shop_cards + (size_t)gb * W->shop_cards_n * W->shop_cards_w,
                    move_jokers ? move_jokers + (size_t)gb * MOVE_JOKERS_N * 15 : nullptr,
                    entity_cnt[gb * 5 + 1], rows
                );
                shop_critic(W, rows, dst + d_vff);
            } else {
                std::memset(dst + d_vff, 0, (size_t)(2 * hw) * sizeof(float));
            }
            int n_j = std::min(std::max((int)std::lrintf(entity_cnt[gb * 5 + 1]), 0), 8);
            const float* jk_b = joker + (size_t)gb * 120;
            if (W->compact_actor != 0) {
                float* vf_jk_dst = dst + d_vff + 2 * hw;
                std::memset(vf_jk_dst, 0, 64 * sizeof(float));
                for (int c = 0; c < n_j; ++c) {
                    int kid = std::min(std::max((int)std::lrintf(jk_b[c * 15] * (float)W->n_keys), 0), W->n_keys);
                    std::memcpy(vf_jk_dst + c * 8, W->vf_key_emb + kid * 8, 8 * sizeof(float));
                }
            } else {
                float jemb[8] = {0, 0, 0, 0, 0, 0, 0, 0};
                for (int c = 0; c < n_j; ++c) {
                    int kid = std::min(std::max((int)std::lrintf(jk_b[c * 15] * (float)W->n_keys), 0), W->n_keys);
                    const float* e = W->vf_key_emb + kid * 8;
                    for (int k = 0; k < 8; ++k) jemb[k] += e[k];
                }
                std::memcpy(dst + d_vff + 2 * hw, jemb, 8 * sizeof(float));
            }
            neon_sparse_ln_row(dst, W->vf_ln_w, W->vf_ln_b, dst, d_vf, d_vf, W->vf_ln_eps, nullptr);
        });

        alignas(64) static thread_local float pv_packed_vf4[2048 * 4];
        const float* p_vf4 = pv_packed_vf4;
        const bool use_pack4 = (cb == 4 && d_vf <= 2048);
        if (use_pack4) interleave4(d_vf, vf_in, pv_packed_vf4);
        pool_for(2, use_gcd, [&](int half_i) {
            const int col_off = half_i * tw_half;
            const float* w_half = (half_i == 0) ? W->vf_lin1_w_T0 : W->vf_lin1_w_T1;
            if (use_pack4) {
                cblas_sgemm(CblasRowMajor, CblasTrans, CblasNoTrans,
                            4, tw_half, d_vf, 1.0f, p_vf4, 4, w_half, tw_half, 0.0f, h_vf1 + col_off, tw);
            } else {
                cblas_sgemm(CblasRowMajor, CblasNoTrans, CblasNoTrans,
                            cb, tw_half, d_vf, 1.0f, vf_in, d_vf, w_half, tw_half, 0.0f, h_vf1 + col_off, tw);
            }
            for (int b = 0; b < cb; ++b) {
                float* h = h_vf1 + (size_t)b * (size_t)tw + col_off;
                for (int j = 0; j < tw_half; j += 4) vst1q_f32(h + j, vaddq_f32(vld1q_f32(h + j), vld1q_f32(W->vf_lin1_b + col_off + j)));
                silu_inplace(h, tw_half);
            }
        });
        cblas_sgemm(CblasRowMajor, CblasNoTrans, CblasNoTrans,
                    cb, tw, tw, 1.0f, h_vf1, tw, W->vf_lin2_w_T, tw, 0.0f, h_vf2, tw);
        for (int b = 0; b < cb; ++b) {
            float* h = h_vf2 + (size_t)b * (size_t)tw;
            for (int j = 0; j < tw; j += 4) vst1q_f32(h + j, vaddq_f32(vld1q_f32(h + j), vld1q_f32(W->vf_lin2_b + j)));
        }
        silu_inplace(h_vf2, cb * tw);
        int status = 0;
        for (int b = 0; b < cb; ++b) {
            float v = W->val_b + neon_dot_w(h_vf2 + (size_t)b * (size_t)tw, W->val_w, tw);
            out_values[off + b] = v;
            if (!std::isfinite(v)) status = AMX_NONFINITE;
        }
        if (status != 0) return status;
    }
    return 0;
}

// A-PY1: Optional zero-overhead Python C-API METH_FASTCALL wrapper compiled into the same dylib when
// -DBALATRO_PY_EXT is defined (keeps standalone clang++ -fsyntax-only clean without Python.h!).
#ifdef BALATRO_PY_EXT
#define PY_SSIZE_T_CLEAN
#include <Python.h>

static PyObject* py_forward_range(PyObject* /*self*/, PyObject* const* args, Py_ssize_t nargs) {
    if (nargs != 14) {
        PyErr_SetString(PyExc_TypeError, "forward_range expects 14 arguments");
        return nullptr;
    }
    const auto* W = reinterpret_cast<const ActorWeights*>(PyLong_AsVoidPtr(args[0]));
    const auto* S = reinterpret_cast<const BufferSlabsC*>(PyLong_AsVoidPtr(args[1]));
    int env_start = (int)PyLong_AsLong(args[2]);
    int env_count = (int)PyLong_AsLong(args[3]);
    int pos = (int)PyLong_AsLong(args[4]);
    auto* x_pi = reinterpret_cast<float*>(PyLong_AsVoidPtr(args[5]));
    auto* vf_f = reinterpret_cast<float*>(PyLong_AsVoidPtr(args[6]));
    const auto* u_rand = reinterpret_cast<const float*>(PyLong_AsVoidPtr(args[7]));
    int use_gcd = (int)PyLong_AsLong(args[8]);
    auto* out_v = reinterpret_cast<float*>(PyLong_AsVoidPtr(args[9]));
    auto* out_lat = reinterpret_cast<float*>(PyLong_AsVoidPtr(args[10]));
    auto* out_lg = reinterpret_cast<float*>(PyLong_AsVoidPtr(args[11]));
    auto* out_a = reinterpret_cast<int64_t*>(PyLong_AsVoidPtr(args[12]));
    auto* out_lp = reinterpret_cast<float*>(PyLong_AsVoidPtr(args[13]));
    if (PyErr_Occurred()) return nullptr;
    if (W == nullptr || S == nullptr || u_rand == nullptr || out_v == nullptr ||
        out_lat == nullptr || out_lg == nullptr || out_a == nullptr || out_lp == nullptr) {
        PyErr_SetString(PyExc_TypeError, "null pointer passed to v3_amx_ext.forward_range");
        return nullptr;
    }
    int rc = rollout_forward_amx_from_slabs_range(
        W, S, env_start, env_count, pos, x_pi, vf_f, u_rand, use_gcd, out_v, out_lat, out_lg, out_a, out_lp
    );
    return PyLong_FromLong(rc);
}

static PyObject* py_forward_row(PyObject* /*self*/, PyObject* const* args, Py_ssize_t nargs) {
    if (nargs != 13) {
        PyErr_SetString(PyExc_TypeError, "forward_row expects 13 arguments");
        return nullptr;
    }
    const auto* W = reinterpret_cast<const ActorWeights*>(PyLong_AsVoidPtr(args[0]));
    const auto* S = reinterpret_cast<const BufferSlabsC*>(PyLong_AsVoidPtr(args[1]));
    int B = (int)PyLong_AsLong(args[2]);
    int pos = (int)PyLong_AsLong(args[3]);
    auto* x_pi = reinterpret_cast<float*>(PyLong_AsVoidPtr(args[4]));
    auto* vf_f = reinterpret_cast<float*>(PyLong_AsVoidPtr(args[5]));
    const auto* u_rand = reinterpret_cast<const float*>(PyLong_AsVoidPtr(args[6]));
    int use_gcd = (int)PyLong_AsLong(args[7]);
    auto* out_v = reinterpret_cast<float*>(PyLong_AsVoidPtr(args[8]));
    auto* out_lat = reinterpret_cast<float*>(PyLong_AsVoidPtr(args[9]));
    auto* out_lg = reinterpret_cast<float*>(PyLong_AsVoidPtr(args[10]));
    auto* out_a = reinterpret_cast<int64_t*>(PyLong_AsVoidPtr(args[11]));
    auto* out_lp = reinterpret_cast<float*>(PyLong_AsVoidPtr(args[12]));
    if (PyErr_Occurred()) return nullptr;
    if (W == nullptr || S == nullptr || u_rand == nullptr || out_v == nullptr ||
        out_lat == nullptr || out_lg == nullptr || out_a == nullptr || out_lp == nullptr) {
        PyErr_SetString(PyExc_TypeError, "null pointer passed to v3_amx_ext.forward_row");
        return nullptr;
    }
    int rc = rollout_forward_amx_from_slabs_range(
        W, S, 0, B, pos, x_pi, vf_f, u_rand, use_gcd, out_v, out_lat, out_lg, out_a, out_lp
    );
    return PyLong_FromLong(rc);
}

static PyMethodDef g_v3_amx_ext_methods[] = {
    {"forward_range", (PyCFunction)py_forward_range, METH_FASTCALL, "Zero-ctypes AMX forward_range"},
    {"forward_row", (PyCFunction)py_forward_row, METH_FASTCALL, "Zero-ctypes AMX forward_row"},
    {nullptr, nullptr, 0, nullptr},
};

static struct PyModuleDef g_v3_amx_ext_module = {
    PyModuleDef_HEAD_INIT,
    "v3_amx_ext",
    nullptr,
    -1,
    g_v3_amx_ext_methods,
};

PyMODINIT_FUNC PyInit_v3_amx_ext(void) {
    return PyModule_Create(&g_v3_amx_ext_module);
}
#endif
