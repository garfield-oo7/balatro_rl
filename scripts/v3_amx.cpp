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

    // Move head (--joker-moves, optional: has_move_head == 0 leaves everything as before)
    int          has_move_head;
    const float* move_row_w;    // (64, 83)
    const float* move_row_b;    // (64,)
    const float* move_ctx_w;    // (64, 128)
    const float* move_mid_w;    // (64, 64)
    const float* move_mid_b;    // (64,)
    const float* move_out_w;    // (64,)
    float        move_out_b;
};

static constexpr int MAX_CHUNK = 16;
static constexpr int N_SLOTS = 436;
static constexpr int A_DIM = 2304;
static constexpr int ROW_W = 108;
static constexpr int ROW_IN_W = 115;
static constexpr int MOVE_JOKERS_N = 16;
static constexpr int MOVE_REFS_N = 32;
static constexpr int MOVE_REFS_W = 5;
static constexpr int MOVE_ROW_IN_W = 83;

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

static inline float fast_tanh_dot64(const float* __restrict__ h, const float* __restrict__ w2) {
    float32x4_t acc0 = vmulq_f32(fast_tanhf_vec(vld1q_f32(h +  0)), vld1q_f32(w2 +  0));
    float32x4_t acc1 = vmulq_f32(fast_tanhf_vec(vld1q_f32(h +  4)), vld1q_f32(w2 +  4));
    float32x4_t acc2 = vmulq_f32(fast_tanhf_vec(vld1q_f32(h +  8)), vld1q_f32(w2 +  8));
    float32x4_t acc3 = vmulq_f32(fast_tanhf_vec(vld1q_f32(h + 12)), vld1q_f32(w2 + 12));
    for (int j = 16; j < 64; j += 16) {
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

// Both passes use these rows in action order. The caller owns the storage across
// pool calls, even when different workers process the same env on the two passes.
struct ShopEnvRows {
    int count;
    int act_idx[A_DIM];
    int key_ids[A_DIM];
    alignas(16) float x[A_DIM * ROW_IN_W];
    alignas(16) float h1[A_DIM * 64];
    alignas(16) float h2[A_DIM * 64];
    alignas(16) float z[A_DIM];
};

static void extract_shop_rows_env(
    const ActorWeights* W, const float* refs, const uint8_t* refs_u8,
    const float* bases, const float* cards, ShopEnvRows& out
) {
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

static void shop_critic(const ActorWeights* W, ShopEnvRows& rows, float* tail) {
    const int nr = rows.count;
    if (!nr) {
        std::memset(tail, 0, 128 * sizeof(float));
        return;
    }
    cblas_sgemm(CblasRowMajor, CblasNoTrans, CblasTrans, nr, 64, ROW_IN_W, 1.0f,
                rows.x, ROW_IN_W, W->vf_shop_row_w, ROW_IN_W, 0.0f, rows.h1, 64);
    for (int r = 0; r < nr; ++r) {
        float* h = rows.h1 + r * 64;
        for (int j = 0; j < 64; j += 4)
            vst1q_f32(h + j, vaddq_f32(vld1q_f32(h + j), vld1q_f32(W->vf_shop_row_b + j)));
    }
    silu_inplace(rows.h1, nr * 64);
    float* tot = tail;
    float* top = tail + 64;
    std::memcpy(tot, rows.h1, 64 * sizeof(float));
    std::memcpy(top, rows.h1, 64 * sizeof(float));
    for (int r = 1; r < nr; ++r) {
        const float* h = rows.h1 + r * 64;
        for (int j = 0; j < 64; j += 4) {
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
};

// Returns 0, or AMX_NONFINITE when a legal logit, a value or the softmax normaliser is not finite (the actions of such
// rows are -1 and their log-probs NaN). MaskableCategorical raises ValueError on the same input; the Python wrapper does
// too, instead of the old silent pick of the last legal action.
static constexpr int AMX_NONFINITE = 1;

// Four-row ping-pong batches otherwise make Accelerate allocate packing space
// for each trunk. Interleave the inputs once and leave weight and FMA order intact.
static inline void trunk_gemm(int rows, int cols, int width, const float* x, const float* w, float* y, int stride) {
    if (rows != 4 || width > 4096) {
        cblas_sgemm(CblasRowMajor, CblasNoTrans, CblasNoTrans,
                    rows, cols, width, 1.0f, x, width, w, stride, 0.0f, y, stride);
        return;
    }
    alignas(64) static thread_local float packed[4096 * 4];
    int k = 0;
    for (; k + 4 <= width; k += 4) {
        float32x4x4_t tile;
        for (int i = 0; i < 4; ++i) tile.val[i] = vld1q_f32(x + i * width + k);
        vst4q_f32(packed + k * 4, tile);
    }
    for (; k < width; ++k) {
        for (int i = 0; i < 4; ++i) packed[k * 4 + i] = x[i * width + k];
    }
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
    const uint8_t* __restrict__ masks,     // (B, 2304)
    const float* __restrict__ u_rand,      // (B,)
    int use_gcd,
    float* __restrict__ out_values,        // (B,)
    float* __restrict__ out_latent_pi,     // (B, 128)
    float* __restrict__ out_logits,        // (B, 2304)
    int64_t* __restrict__ out_actions,     // (B,)
    float* __restrict__ out_log_probs      // (B,)
) {
    // Detect substep & shop phase per env
    uint8_t substep_mask[MAX_CHUNK];
    uint8_t shop_mask[MAX_CHUNK];
    int env_order[MAX_CHUNK];
    int n_shop = 0, tail = B;
    for (int b = 0; b < B; ++b) {
        uint8_t is_sub = (W->has_move_head && pending_obs != nullptr && pending_obs[(size_t)b * 16] <= 0.5f) ? 1 : 0;
        substep_mask[b] = is_sub;
        const float* g = global_obs + (size_t)b * 235;
        uint8_t is_sh = (!is_sub && (g[3] > 0.5f || g[4] > 0.5f)) ? 1 : 0;
        shop_mask[b] = is_sh;
        if (is_sh) env_order[n_shop++] = b;
        else env_order[--tail] = b;
    }
    ShopEnvRows* shop_rows_b = nullptr;
    if (n_shop) {
        // Reserve once per calling thread. Unused action rows stay untouched.
        static thread_local std::unique_ptr<ShopEnvRows[]> cache(new ShopEnvRows[MAX_CHUNK]);
        shop_rows_b = cache.get();
    }

    // 1+2. Actor + Critic input prep & LayerNorm in parallel across B envs, then Actor & Critic GEMMs in parallel!
    const int D = W->d_pi;
    const int D_act = W->d_pi_act;
    const int d_vf = W->d_vf;
    const int d_vff = W->d_vf_flat;

    alignas(64) float y_act_stack[MAX_CHUNK * 4096];
    float* y_act = (D_act <= 4096) ? y_act_stack : new float[(size_t)B * (size_t)D_act];
    alignas(64) float z_scale[MAX_CHUNK];
    alignas(64) float h_pi[MAX_CHUNK * 128];

    alignas(64) float vf_in_stack[MAX_CHUNK * 2048];
    float* vf_in = (d_vf <= 2048) ? vf_in_stack : new float[(size_t)B * (size_t)d_vf];
    alignas(64) float h_vf1[MAX_CHUNK * 128];
    alignas(64) float h_vf2[MAX_CHUNK * 128];

    // Check if any non-shop non-substep env has a legal action >= 436 (cheap NEON scan)
    int need_full_act = 0;
    for (int b = 0; b < B && !need_full_act; ++b) {
        if (shop_mask[b] || substep_mask[b]) continue;
        const uint8_t* mk = masks + (size_t)b * A_DIM;
        int a = N_SLOTS;
        uint8x16_t acc = vdupq_n_u8(0);
        for (; a + 16 <= A_DIM; a += 16) acc = vorrq_u8(acc, vld1q_u8(mk + a));
        if (vmaxvq_u8(acc) != 0) { need_full_act = 1; break; }
        for (; a < A_DIM; ++a) if (mk[a]) { need_full_act = 1; break; }
    }
    const int act_cols = need_full_act ? A_DIM : N_SLOTS;

    // Start the longer shop jobs first so the other worker can pack the shorter rows.
    pool_for(B, use_gcd, [&](int task) {
        const int b = env_order[task];
        float* y_row = y_act + (size_t)b * D_act;
        float* dst = vf_in + (size_t)b * d_vf;
        if (S != nullptr) {
            const int gb = slab_env_start + b;
            for (int s = 0; s < S->n_pi_slices; ++s) {
                const float* sp = reinterpret_cast<const float*>(S->pi_base_ptrs[s] + (uint64_t)(slab_pos * S->pi_step_bytes[s]));
                std::memcpy(
                    y_row + S->pi_dst_offs[s],
                    sp + (size_t)gb * S->pi_src_strides[s],
                    (size_t)S->pi_copy_ws[s] * sizeof(float)
                );
            }
            for (int s = 0; s < S->n_vf_slices; ++s) {
                int pi_match = -1;
                const uint64_t vp = S->vf_base_ptrs[s];
                const int vw = S->vf_copy_ws[s];
                for (int p = 0; p < S->n_pi_slices; ++p) {
                    if (S->pi_base_ptrs[p] == vp && S->pi_step_bytes[p] == S->vf_step_bytes[s]
                        && S->pi_src_strides[p] == S->vf_src_strides[s] && S->pi_copy_ws[p] == vw) {
                        pi_match = p;
                        break;
                    }
                }
                if (pi_match >= 0) {
                    std::memcpy(dst + S->vf_dst_offs[s], y_row + S->pi_dst_offs[pi_match], (size_t)vw * sizeof(float));
                } else {
                    const float* sp = reinterpret_cast<const float*>(vp + (uint64_t)(slab_pos * S->vf_step_bytes[s]));
                    std::memcpy(
                        dst + S->vf_dst_offs[s],
                        sp + (size_t)gb * S->vf_src_strides[s],
                        (size_t)vw * sizeof(float)
                    );
                }
            }
            neon_sparse_ln_row(y_row, W->pi_ln_w_act, W->pi_ln_b_act, y_row, D_act, D, W->pi_ln_eps, &z_scale[b]);
        } else {
            neon_sparse_ln_row(
                x_pi_act + (size_t)b * D_act,
                W->pi_ln_w_act, W->pi_ln_b_act,
                y_row,
                D_act, D, W->pi_ln_eps, &z_scale[b]
            );
            std::memcpy(dst, vf_flat + (size_t)b * d_vff, (size_t)d_vff * sizeof(float));
        }
        if (shop_mask[b]) {
            ShopEnvRows& rows = shop_rows_b[b];
            const size_t off = (size_t)b * A_DIM * 4;
            extract_shop_rows_env(W, shop_refs ? shop_refs + off : nullptr,
                                  shop_refs_u8 ? shop_refs_u8 + off : nullptr,
                                  shop_base + (size_t)b * W->shop_base_n * W->shop_base_w,
                                  shop_cards + (size_t)b * W->shop_cards_n * W->shop_cards_w, rows);
            shop_critic(W, rows, dst + d_vff);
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
    });

    // Run Actor trunk + Action net GEMM (task 0) and Critic trunk + value dot (task 1) in parallel!
    pool_for(2, use_gcd, [&](int branch) {
        if (branch == 0) {
            trunk_gemm(B, 128, D_act, y_act, W->pi_lin1_w_act_T, h_pi, 128);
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
            trunk_gemm(B, act_cols, 128, out_latent_pi, W->act_w_T, out_logits, A_DIM);
        } else {
            trunk_gemm(B, 128, d_vf, vf_in, W->vf_lin1_w_T, h_vf1, 128);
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
        }
    });
    if (y_act != y_act_stack) delete[] y_act;
    if (vf_in != vf_in_stack) delete[] vf_in;

    // 3. Action bias + menu linear term
    const float32x4_t vmw0 = vdupq_n_f32(W->menu_w[0]);
    const float32x4_t vmw1 = vdupq_n_f32(W->menu_w[1]);
    const float32x4_t vmw2 = vdupq_n_f32(W->menu_w[2]);
    const float32x4_t vmw3 = vdupq_n_f32(W->menu_w[3]);
    const float32x4_t vmw4 = vdupq_n_f32(W->menu_w[4]);

    for (int b = 0; b < B; ++b) {
        if (shop_mask[b] || substep_mask[b]) continue;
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

    // One independent shop or pack per task. Reuse the critic's packed inputs.
    auto shop_head = [&](int i_shop) {
        const int b = env_order[i_shop];
        ShopEnvRows& rows = shop_rows_b[b];
        float* lg = out_logits + (size_t)b * A_DIM;
        const float32x4_t vneg = vdupq_n_f32(-1e8f);
        for (int a = 0; a < A_DIM; a += 4) vst1q_f32(lg + a, vneg);

        const int nr = rows.count;
        if (nr == 0) return;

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

        alignas(64) float ctx_proj[64];
        cblas_sgemv(CblasRowMajor, CblasNoTrans, 64, W->shop_ctx_dim, 1.0f,
                    W->shop_ctx_w, W->shop_ctx_dim, ctx_in, 1, 0.0f, ctx_proj, 1);

        for (int r = 0; r < nr; ++r) {
            float* dst = rows.x + (size_t)r * ROW_IN_W + ROW_W - 1;
            std::memcpy(dst, W->pi_key_emb + (size_t)rows.key_ids[r] * 8, 8 * sizeof(float));
        }
        cblas_sgemm(CblasRowMajor, CblasNoTrans, CblasTrans, nr, 64, ROW_IN_W, 1.0f,
                    rows.x, ROW_IN_W, W->shop_row_w, ROW_IN_W, 0.0f, rows.h1, 64);
        for (int r = 0; r < nr; ++r) {
            float* hr = rows.h1 + (size_t)r * 64;
            for (int j = 0; j < 64; j += 4) {
                float32x4_t v = vaddq_f32(vld1q_f32(hr + j), vaddq_f32(vld1q_f32(W->shop_row_b + j), vld1q_f32(ctx_proj + j)));
                vst1q_f32(hr + j, v);
            }
        }
        int n64 = nr * 64;
        if (W->fast_tanh) fast_tanhf_inplace(rows.h1, n64);
        else vvtanhf(rows.h1, rows.h1, &n64);

        cblas_sgemm(CblasRowMajor, CblasNoTrans, CblasTrans, nr, 64, 64, 1.0f,
                    rows.h1, 64, W->shop_mid_w, 64, 0.0f, rows.h2, 64);
        for (int r = 0; r < nr; ++r) {
            float* hr = rows.h2 + (size_t)r * 64;
            for (int j = 0; j < 64; j += 4) {
                vst1q_f32(hr + j, vaddq_f32(vld1q_f32(hr + j), vld1q_f32(W->shop_mid_b + j)));
            }
        }
        if (W->fast_tanh) fast_tanhf_inplace(rows.h2, n64);
        else vvtanhf(rows.h2, rows.h2, &n64);

        cblas_sgemv(CblasRowMajor, CblasNoTrans, nr, 64, 1.0f, rows.h2, 64, W->shop_out_w, 1, 0.0f, rows.z, 1);
        const float ob = W->shop_out_b;
        for (int r = 0; r < nr; ++r) {
            lg[rows.act_idx[r]] = rows.z[r] + ob;
        }
    };

    // 4. Slot head for hand-play decisions: L1-resident lay_bias + deduplicated pm + chunked AMXPool
    int hand_b[MAX_CHUNK];
    int hand_lay[MAX_CHUNK];
    int n_hand = 0;
    for (int b = 0; b < B; ++b) {
        if (shop_mask[b] || substep_mask[b]) continue;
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
        struct alignas(64) HandPrep {
            int b;
            int lay;
            int n_valid;
            int half; // > 0 when both Play and Discard active (pm deduplicated across 0..half and half..2*half)
            alignas(64) float cp_b[8 * 64];
            alignas(64) float dp_lp[10 * 64];
            alignas(64) float pm_half[218 * 16]; // padded to 16 floats for fast aligned NEON load/store
        };
        static thread_local std::unique_ptr<HandPrep[]> prep_cache(new HandPrep[MAX_CHUNK]);
        HandPrep* preps = prep_cache.get();

        // Phase 4a: per-hand prep + deduplicated pm in parallel across hands (no card_sum bloat blocking shops!)
        pool_for(n_hand, use_gcd, [&](int hi) {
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

            cblas_sgemm(CblasRowMajor, CblasNoTrans, CblasTrans, 8, 64, 15, 1.0f, hc_b, 15, W->s_w_sum, 15, 0.0f, hp.cp_b, 64);
            cblas_sgemm(CblasRowMajor, CblasNoTrans, CblasTrans, 8, 64, 17, 1.0f, oh, 17, W->s_w_smk, 17, 1.0f, hp.cp_b, 64);

            alignas(64) float dp_b[64];
            const float* lpi = out_latent_pi + b * 128;
            cblas_sgemv(CblasRowMajor, CblasNoTrans, 64, 128, 1.0f, W->s_w_lat, 128, lpi, 1, 0.0f, dp_b, 1);
            cblas_sgemv(CblasRowMajor, CblasNoTrans, 64, 17, 1.0f, W->s_w_kept, 17, oh_sum, 1, 1.0f, dp_b, 1);

            // Pre-add dp_b + s_lay_bias[k] for all 10 (kind, cnt) pairs (0.0 ULP exact match to dp_b + s_lay_proj[s])
            for (int k = 0; k < 10; ++k) {
                const float* lb = W->s_lay_bias + k * 64;
                float* dst = hp.dp_lp + k * 64;
                for (int j = 0; j < 64; j += 4) {
                    vst1q_f32(dst + j, vaddq_f32(vld1q_f32(dp_b + j), vld1q_f32(lb + j)));
                }
            }

            // Deduplicated NEON 5-card max over unique card subsets [0..half)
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
        });

        // Build balanced L1-resident chunks
        static constexpr int MAX_SLOT_CHUNK = 220;
        struct SlotChunk { int hi; int s0; int len; };
        SlotChunk chunks[MAX_CHUNK * 4];
        int n_chunks = 0;
        if (W->fast_tanh) {
            // Paired O-2 path: 1 whole-hand chunk (enables in-place tree-DP in base_buf with 0 extra memory!)
            // Split only when a single hand is alone (n_hand == 1 && n_shop == 0) so both AMX threads work.
            const bool split_solo = (n_hand == 1 && n_shop == 0);
            for (int hi = 0; hi < n_hand; ++hi) {
                int half = preps[hi].half;
                if (half <= 0) continue;
                if (split_solo && half >= 64) {
                    int mid = half / 2;
                    chunks[n_chunks++] = {hi, 0, mid};
                    chunks[n_chunks++] = {hi, mid, half - mid};
                } else {
                    chunks[n_chunks++] = {hi, 0, half};
                }
            }
        } else {
            for (int hi = 0; hi < n_hand; ++hi) {
                int nv = preps[hi].n_valid;
                if (nv <= 0) continue;
                int half = preps[hi].half;
                if (half < nv) {
                    chunks[n_chunks++] = {hi, 0, half};
                    chunks[n_chunks++] = {hi, half, nv - half};
                } else {
                    chunks[n_chunks++] = {hi, 0, nv};
                }
            }
        }

        // The hands and shops own disjoint output rows. Schedule them together.
        pool_for(n_chunks + n_shop, use_gcd, [&](int ci_idx) {
            if (ci_idx >= n_chunks) {
                shop_head(ci_idx - n_chunks);
                return;
            }
            const SlotChunk& ch = chunks[ci_idx];
            const HandPrep& hp = preps[ch.hi];
            const int b = hp.b;
            const int lay = hp.lay;
            const int s0 = ch.s0;
            const int len = ch.len;
            const int half = hp.half;

            const uint8_t* bidx_l = W->slot_bias_idx + (size_t)lay * N_SLOTS;
            const float* p0 = m0 + (size_t)b * menu_stride;
            const float* p1 = m1 + (size_t)b * menu_stride;
            const float* p2 = m2 + (size_t)b * menu_stride;
            const float* p3 = m3 + (size_t)b * menu_stride;
            const float* p4 = m4 + (size_t)b * menu_stride;

            if (W->fast_tanh) {
                // B2 + O-2: in-place tree-DP card_sum (whole-hand) + single pm @ W_max GEMM + sparse menu + fused Pade [13/12] + dot(w2)
                const bool both = (half < hp.n_valid);
                alignas(64) float base_buf[MAX_SLOT_CHUNK * 64];
                if (s0 == 0 && len == half) {
                    // Whole hand: tree-DP computes all `half` card sums with 1 vector add each (210 vs 1,498!)
                    const int h = lay >> 2;
                    const int16_t* par = W->combo_parent + (size_t)h * 218;
                    const uint8_t* add = W->combo_added + (size_t)h * 218;
                    for (int s = 0; s < half; ++s) {
                        const float* cpa = hp.cp_b + (size_t)add[s] * 64;
                        float* dst = base_buf + (size_t)s * 64;
                        int p = par[s];
                        if (p < 0) {
                            std::memcpy(dst, cpa, 64 * sizeof(float));
                        } else {
                            const float* ps = base_buf + (size_t)p * 64;
                            for (int j = 0; j < 64; j += 16) {
                                vst1q_f32(dst + j +  0, vaddq_f32(vld1q_f32(ps + j +  0), vld1q_f32(cpa + j +  0)));
                                vst1q_f32(dst + j +  4, vaddq_f32(vld1q_f32(ps + j +  4), vld1q_f32(cpa + j +  4)));
                                vst1q_f32(dst + j +  8, vaddq_f32(vld1q_f32(ps + j +  8), vld1q_f32(cpa + j +  8)));
                                vst1q_f32(dst + j + 12, vaddq_f32(vld1q_f32(ps + j + 12), vld1q_f32(cpa + j + 12)));
                            }
                        }
                    }
                    for (int s = 0; s < half; ++s) {
                        const float* dp = hp.dp_lp + (size_t)bidx_l[s] * 64;
                        float* dst = base_buf + (size_t)s * 64;
                        for (int j = 0; j < 64; j += 16) {
                            vst1q_f32(dst + j +  0, vaddq_f32(vld1q_f32(dst + j +  0), vld1q_f32(dp + j +  0)));
                            vst1q_f32(dst + j +  4, vaddq_f32(vld1q_f32(dst + j +  4), vld1q_f32(dp + j +  4)));
                            vst1q_f32(dst + j +  8, vaddq_f32(vld1q_f32(dst + j +  8), vld1q_f32(dp + j +  8)));
                            vst1q_f32(dst + j + 12, vaddq_f32(vld1q_f32(dst + j + 12), vld1q_f32(dp + j + 12)));
                        }
                    }
                } else {
                    // Split solo hand fallback: direct card sum over [s0..s0+len)
                    const uint8_t* cidx_l = W->card_idx + (size_t)lay * N_SLOTS * 5;
                    const uint8_t* ccnt_l = W->card_cnt + (size_t)lay * N_SLOTS;
                    for (int k = 0; k < len; ++k) {
                        const int s = s0 + k;
                        const int cnt = ccnt_l[s];
                        const uint8_t* ci = cidx_l + s * 5;
                        const float* dp = hp.dp_lp + (size_t)bidx_l[s] * 64;
                        const float* cp0 = hp.cp_b + (size_t)ci[0] * 64;
                        float* dst = base_buf + (size_t)k * 64;
                        for (int j = 0; j < 64; j += 16) {
                            float32x4_t a0 = vaddq_f32(vld1q_f32(dp + j +  0), vld1q_f32(cp0 + j +  0));
                            float32x4_t a1 = vaddq_f32(vld1q_f32(dp + j +  4), vld1q_f32(cp0 + j +  4));
                            float32x4_t a2 = vaddq_f32(vld1q_f32(dp + j +  8), vld1q_f32(cp0 + j +  8));
                            float32x4_t a3 = vaddq_f32(vld1q_f32(dp + j + 12), vld1q_f32(cp0 + j + 12));
                            for (int m = 1; m < cnt; ++m) {
                                const float* cpm = hp.cp_b + (size_t)ci[m] * 64;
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
                cblas_sgemm(CblasRowMajor, CblasNoTrans, CblasNoTrans,
                            len, 64, 15, 1.0f, hp.pm_half + (size_t)s0 * 16, 16,
                            W->s_w_pm_menu_T, 64, 1.0f, base_buf, 64);

                const float* w_menu = W->s_w_pm_menu_T + 15 * 64; // (5, 64)
                const float* w2 = W->s_w2;
                alignas(64) float delta_dp[64];
                if (both) {
                    for (int j = 0; j < 64; j += 4) {
                        vst1q_f32(delta_dp + j, vsubq_f32(vld1q_f32(hp.dp_lp + 5 * 64 + j), vld1q_f32(hp.dp_lp + j)));
                    }
                }
                const float sb2 = W->s_b2;
                float* lg = out_logits + (size_t)b * A_DIM;
                alignas(64) float tmp_h[64];

                const bool w_menu_nf = (W->w_menu_nonfinite != 0);
                auto eval_with_menu = [&](const float* src, int slot_idx) -> float {
                    const float mv0 = p0[slot_idx], mv1 = p1[slot_idx], mv2 = p2[slot_idx], mv3 = p3[slot_idx], mv4 = p4[slot_idx];
                    if (!w_menu_nf && mv0 == 0.0f && mv1 == 0.0f && mv2 == 0.0f && mv3 == 0.0f && mv4 == 0.0f) {
                        return fast_tanh_dot64(src, w2) + sb2;
                    }
                    float32x4_t acc0 = vdupq_n_f32(0.0f), acc1 = vdupq_n_f32(0.0f);
                    float32x4_t acc2 = vdupq_n_f32(0.0f), acc3 = vdupq_n_f32(0.0f);
                    const float32x4_t vm0 = vdupq_n_f32(mv0), vm1 = vdupq_n_f32(mv1), vm2 = vdupq_n_f32(mv2),
                                      vm3 = vdupq_n_f32(mv3), vm4 = vdupq_n_f32(mv4);
                    const bool do0 = w_menu_nf || (mv0 != 0.0f);
                    const bool do1 = w_menu_nf || (mv1 != 0.0f);
                    const bool do2 = w_menu_nf || (mv2 != 0.0f);
                    const bool do3 = w_menu_nf || (mv3 != 0.0f);
                    const bool do4 = w_menu_nf || (mv4 != 0.0f);
                    for (int j = 0; j < 64; j += 16) {
                        float32x4_t r0 = vld1q_f32(src + j +  0);
                        float32x4_t r1 = vld1q_f32(src + j +  4);
                        float32x4_t r2 = vld1q_f32(src + j +  8);
                        float32x4_t r3 = vld1q_f32(src + j + 12);
                        if (do0) {
                            r0 = vfmaq_f32(r0, vm0, vld1q_f32(w_menu + 0 * 64 + j +  0));
                            r1 = vfmaq_f32(r1, vm0, vld1q_f32(w_menu + 0 * 64 + j +  4));
                            r2 = vfmaq_f32(r2, vm0, vld1q_f32(w_menu + 0 * 64 + j +  8));
                            r3 = vfmaq_f32(r3, vm0, vld1q_f32(w_menu + 0 * 64 + j + 12));
                        }
                        if (do1) {
                            r0 = vfmaq_f32(r0, vm1, vld1q_f32(w_menu + 1 * 64 + j +  0));
                            r1 = vfmaq_f32(r1, vm1, vld1q_f32(w_menu + 1 * 64 + j +  4));
                            r2 = vfmaq_f32(r2, vm1, vld1q_f32(w_menu + 1 * 64 + j +  8));
                            r3 = vfmaq_f32(r3, vm1, vld1q_f32(w_menu + 1 * 64 + j + 12));
                        }
                        if (do2) {
                            r0 = vfmaq_f32(r0, vm2, vld1q_f32(w_menu + 2 * 64 + j +  0));
                            r1 = vfmaq_f32(r1, vm2, vld1q_f32(w_menu + 2 * 64 + j +  4));
                            r2 = vfmaq_f32(r2, vm2, vld1q_f32(w_menu + 2 * 64 + j +  8));
                            r3 = vfmaq_f32(r3, vm2, vld1q_f32(w_menu + 2 * 64 + j + 12));
                        }
                        if (do3) {
                            r0 = vfmaq_f32(r0, vm3, vld1q_f32(w_menu + 3 * 64 + j +  0));
                            r1 = vfmaq_f32(r1, vm3, vld1q_f32(w_menu + 3 * 64 + j +  4));
                            r2 = vfmaq_f32(r2, vm3, vld1q_f32(w_menu + 3 * 64 + j +  8));
                            r3 = vfmaq_f32(r3, vm3, vld1q_f32(w_menu + 3 * 64 + j + 12));
                        }
                        if (do4) {
                            r0 = vfmaq_f32(r0, vm4, vld1q_f32(w_menu + 4 * 64 + j +  0));
                            r1 = vfmaq_f32(r1, vm4, vld1q_f32(w_menu + 4 * 64 + j +  4));
                            r2 = vfmaq_f32(r2, vm4, vld1q_f32(w_menu + 4 * 64 + j +  8));
                            r3 = vfmaq_f32(r3, vm4, vld1q_f32(w_menu + 4 * 64 + j + 12));
                        }
                        acc0 = vfmaq_f32(acc0, fast_tanhf_vec(r0), vld1q_f32(w2 + j +  0));
                        acc1 = vfmaq_f32(acc1, fast_tanhf_vec(r1), vld1q_f32(w2 + j +  4));
                        acc2 = vfmaq_f32(acc2, fast_tanhf_vec(r2), vld1q_f32(w2 + j +  8));
                        acc3 = vfmaq_f32(acc3, fast_tanhf_vec(r3), vld1q_f32(w2 + j + 12));
                    }
                    return vaddvq_f32(vaddq_f32(vaddq_f32(acc0, acc1), vaddq_f32(acc2, acc3))) + sb2;
                };

                for (int k = 0; k < len; ++k) {
                    const int s = s0 + k;
                    const float* br = base_buf + (size_t)k * 64;
                    lg[s] += eval_with_menu(br, s);
                    if (both) {
                        const int sd = s + half;
                        for (int j = 0; j < 64; j += 16) {
                            vst1q_f32(tmp_h + j +  0, vaddq_f32(vld1q_f32(br + j +  0), vld1q_f32(delta_dp + j +  0)));
                            vst1q_f32(tmp_h + j +  4, vaddq_f32(vld1q_f32(br + j +  4), vld1q_f32(delta_dp + j +  4)));
                            vst1q_f32(tmp_h + j +  8, vaddq_f32(vld1q_f32(br + j +  8), vld1q_f32(delta_dp + j +  8)));
                            vst1q_f32(tmp_h + j + 12, vaddq_f32(vld1q_f32(br + j + 12), vld1q_f32(delta_dp + j + 12)));
                        }
                        lg[sd] += eval_with_menu(tmp_h, sd);
                    }
                }
                return;
            }

            alignas(64) float h_buf[MAX_SLOT_CHUNK * 64];
            alignas(64) float pm_menu[MAX_SLOT_CHUNK * 20];
            const uint8_t* cidx_l = W->card_idx + (size_t)lay * N_SLOTS * 5;
            const uint8_t* ccnt_l = W->card_cnt + (size_t)lay * N_SLOTS;

            for (int k = 0; k < len; ++k) {
                const int s = s0 + k;
                const int pm_idx = (s >= half) ? (s - half) : s;
                const float* pm_src = hp.pm_half + pm_idx * 16;
                float* pmm = pm_menu + k * 20;
                vst1q_f32(pmm +  0, vld1q_f32(pm_src +  0));
                vst1q_f32(pmm +  4, vld1q_f32(pm_src +  4));
                vst1q_f32(pmm +  8, vld1q_f32(pm_src +  8));
                vst1q_f32(pmm + 12, vld1q_f32(pm_src + 12));
                pmm[15] = p0[s]; pmm[16] = p1[s]; pmm[17] = p2[s]; pmm[18] = p3[s]; pmm[19] = p4[s];

                const int cnt = ccnt_l[s];
                const uint8_t* ci = cidx_l + s * 5;
                const float* base = hp.dp_lp + (size_t)bidx_l[s] * 64;
                const float* cp0 = hp.cp_b + (size_t)ci[0] * 64;

                float32x4_t a00 = vaddq_f32(vld1q_f32(base +  0), vld1q_f32(cp0 +  0));
                float32x4_t a01 = vaddq_f32(vld1q_f32(base +  4), vld1q_f32(cp0 +  4));
                float32x4_t a02 = vaddq_f32(vld1q_f32(base +  8), vld1q_f32(cp0 +  8));
                float32x4_t a03 = vaddq_f32(vld1q_f32(base + 12), vld1q_f32(cp0 + 12));
                float32x4_t a04 = vaddq_f32(vld1q_f32(base + 16), vld1q_f32(cp0 + 16));
                float32x4_t a05 = vaddq_f32(vld1q_f32(base + 20), vld1q_f32(cp0 + 20));
                float32x4_t a06 = vaddq_f32(vld1q_f32(base + 24), vld1q_f32(cp0 + 24));
                float32x4_t a07 = vaddq_f32(vld1q_f32(base + 28), vld1q_f32(cp0 + 28));
                float32x4_t a08 = vaddq_f32(vld1q_f32(base + 32), vld1q_f32(cp0 + 32));
                float32x4_t a09 = vaddq_f32(vld1q_f32(base + 36), vld1q_f32(cp0 + 36));
                float32x4_t a10 = vaddq_f32(vld1q_f32(base + 40), vld1q_f32(cp0 + 40));
                float32x4_t a11 = vaddq_f32(vld1q_f32(base + 44), vld1q_f32(cp0 + 44));
                float32x4_t a12 = vaddq_f32(vld1q_f32(base + 48), vld1q_f32(cp0 + 48));
                float32x4_t a13 = vaddq_f32(vld1q_f32(base + 52), vld1q_f32(cp0 + 52));
                float32x4_t a14 = vaddq_f32(vld1q_f32(base + 56), vld1q_f32(cp0 + 56));
                float32x4_t a15 = vaddq_f32(vld1q_f32(base + 60), vld1q_f32(cp0 + 60));

                for (int m = 1; m < cnt; ++m) {
                    const float* cpm = hp.cp_b + (size_t)ci[m] * 64;
                    a00 = vaddq_f32(a00, vld1q_f32(cpm +  0)); a01 = vaddq_f32(a01, vld1q_f32(cpm +  4));
                    a02 = vaddq_f32(a02, vld1q_f32(cpm +  8)); a03 = vaddq_f32(a03, vld1q_f32(cpm + 12));
                    a04 = vaddq_f32(a04, vld1q_f32(cpm + 16)); a05 = vaddq_f32(a05, vld1q_f32(cpm + 20));
                    a06 = vaddq_f32(a06, vld1q_f32(cpm + 24)); a07 = vaddq_f32(a07, vld1q_f32(cpm + 28));
                    a08 = vaddq_f32(a08, vld1q_f32(cpm + 32)); a09 = vaddq_f32(a09, vld1q_f32(cpm + 36));
                    a10 = vaddq_f32(a10, vld1q_f32(cpm + 40)); a11 = vaddq_f32(a11, vld1q_f32(cpm + 44));
                    a12 = vaddq_f32(a12, vld1q_f32(cpm + 48)); a13 = vaddq_f32(a13, vld1q_f32(cpm + 52));
                    a14 = vaddq_f32(a14, vld1q_f32(cpm + 56)); a15 = vaddq_f32(a15, vld1q_f32(cpm + 60));
                }
                float* hs = h_buf + k * 64;
                vst1q_f32(hs +  0, a00); vst1q_f32(hs +  4, a01); vst1q_f32(hs +  8, a02); vst1q_f32(hs + 12, a03);
                vst1q_f32(hs + 16, a04); vst1q_f32(hs + 20, a05); vst1q_f32(hs + 24, a06); vst1q_f32(hs + 28, a07);
                vst1q_f32(hs + 32, a08); vst1q_f32(hs + 36, a09); vst1q_f32(hs + 40, a10); vst1q_f32(hs + 44, a11);
                vst1q_f32(hs + 48, a12); vst1q_f32(hs + 52, a13); vst1q_f32(hs + 56, a14); vst1q_f32(hs + 60, a15);
            }

            cblas_sgemm(CblasRowMajor, CblasNoTrans, CblasNoTrans,
                        len, 64, 20, 1.0f, pm_menu, 20, W->s_w_pm_menu_T, 64, 1.0f, h_buf, 64);

            int total_elems = len * 64;
            vvtanhf(h_buf, h_buf, &total_elems);

            alignas(64) float slot_out[MAX_SLOT_CHUNK];
            cblas_sgemv(CblasRowMajor, CblasNoTrans, len, 64, 1.0f, h_buf, 64, W->s_w2, 1, 0.0f, slot_out, 1);
            float* lg = out_logits + (size_t)b * A_DIM + s0;
            const float sb2 = W->s_b2;
            const float32x4_t vsb2 = vdupq_n_f32(sb2);
            int k = 0;
            for (; k + 4 <= len; k += 4) {
                vst1q_f32(lg + k, vaddq_f32(vld1q_f32(lg + k), vaddq_f32(vld1q_f32(slot_out + k), vsb2)));
            }
            for (; k < len; ++k) lg[k] += slot_out[k] + sb2;
        });
    } else {
        pool_for(n_shop, use_gcd, [&](int i) { shop_head(i); });
    }

    // 5b. Move head (--joker-moves): runs after shop_head / -1e8 fill, overwrites move_refs action indices.
    if (W->has_move_head && move_jokers != nullptr && move_refs != nullptr) {
        alignas(64) float xm[MOVE_REFS_N * MOVE_ROW_IN_W];
        alignas(64) float ctx_m[64];
        alignas(64) float h1_m[MOVE_REFS_N * 64];
        alignas(64) float h2_m[MOVE_REFS_N * 64];
        alignas(64) float z_m[MOVE_REFS_N];
        int act_m[MOVE_REFS_N];
        for (int b = 0; b < B; ++b) {
            float* lg = out_logits + (size_t)b * A_DIM;
            if (substep_mask[b]) {
                float32x4_t vneg = vdupq_n_f32(-1e8f);
                for (int a = 0; a < A_DIM; a += 4) vst1q_f32(lg + a, vneg);
            }
            const float* refs = move_refs + (size_t)b * MOVE_REFS_N * MOVE_REFS_W;
            const float* mj = move_jokers + (size_t)b * MOVE_JOKERS_N * 15;
            int nm = 0;
            for (int r = 0; r < MOVE_REFS_N; ++r) {
                const float* rr = refs + r * MOVE_REFS_W;
                if (rr[0] <= 0.5f) continue;
                int kind = (int)std::lrintf(rr[0]);
                int a_idx = (int)std::lrintf(rr[1]);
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
                act_m[nm] = a_idx;
                ++nm;
            }
            if (nm == 0) continue;
            cblas_sgemv(CblasRowMajor, CblasNoTrans, 64, 128, 1.0f,
                        W->move_ctx_w, 128, out_latent_pi + b * 128, 1, 0.0f, ctx_m, 1);
            cblas_sgemm(CblasRowMajor, CblasNoTrans, CblasTrans, nm, 64, MOVE_ROW_IN_W, 1.0f,
                        xm, MOVE_ROW_IN_W, W->move_row_w, MOVE_ROW_IN_W, 0.0f, h1_m, 64);
            for (int r = 0; r < nm; ++r) {
                float* hr = h1_m + r * 64;
                for (int j = 0; j < 64; j += 4) {
                    float32x4_t v = vaddq_f32(vld1q_f32(hr + j), vaddq_f32(vld1q_f32(W->move_row_b + j), vld1q_f32(ctx_m + j)));
                    vst1q_f32(hr + j, v);
                }
            }
            int n64 = nm * 64;
            vvtanhf(h1_m, h1_m, &n64);
            cblas_sgemm(CblasRowMajor, CblasNoTrans, CblasTrans, nm, 64, 64, 1.0f,
                        h1_m, 64, W->move_mid_w, 64, 0.0f, h2_m, 64);
            for (int r = 0; r < nm; ++r) {
                float* hr = h2_m + r * 64;
                for (int j = 0; j < 64; j += 4) {
                    vst1q_f32(hr + j, vaddq_f32(vld1q_f32(hr + j), vld1q_f32(W->move_mid_b + j)));
                }
            }
            vvtanhf(h2_m, h2_m, &n64);
            cblas_sgemv(CblasRowMajor, CblasNoTrans, nm, 64, 1.0f, h2_m, 64, W->move_out_w, 1, 0.0f, z_m, 1);
            const float mob = W->move_out_b;
            for (int r = 0; r < nm; ++r) {
                lg[act_m[r]] = z_m[r] + mob;
            }
        }
    }

    // 6. Masked sampling across B envs (serial when B <= 4 to avoid barrier overhead)
    std::atomic<int> status{0};
    pool_for(B, (B > 4) ? use_gcd : 0, [&](int b) {
        int legal_idx[A_DIM];
        float legal_val[A_DIM];
        float legal_exp[A_DIM];
        int scan_lim = (shop_mask[b] || substep_mask[b] || need_full_act) ? A_DIM : N_SLOTS;
        const float* lg = out_logits + (size_t)b * A_DIM;
        const uint8_t* mk = masks + (size_t)b * A_DIM;
        int n_leg = 0;
        float max_l = -1e30f;
        int a = 0;
        for (; a + 16 <= scan_lim; a += 16) {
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
        for (; a < scan_lim; ++a) {
            if (mk[a]) {
                float val = lg[a];
                legal_idx[n_leg] = a;
                legal_val[n_leg] = val;
                if (val > max_l) max_l = val;
                ++n_leg;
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
    if (env_count <= 0) return 0;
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
            mk + (size_t)goff * A_DIM,
            u_rand + off,
            use_gcd,
            out_values + off,
            out_latent_pi + (size_t)off * 128,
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
