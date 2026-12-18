# M5 Pro Native Metal 4 PPO Trainer (`mps-train-turbo-2`, 18 Dec 2026)

Target machine: single-user **Apple M5 Pro MacBook Pro (`Mac17,9`, macOS 27.0.1)** — 15 physical CPU cores (5 Super + 10 Performance), 16-core Apple M5 GPU with Metal 4 (6.03 TFLOP/s FP32, 24.36 TFLOP/s FP16/BF16 Neural Accelerators), 24 GiB unified memory, `.venvs/py-j130` (`torch 2.14.1`, `sb3 2.9.0`, `sb3-contrib 2.9.0`, `balatro_native` on jackdaw 1.3.0 `8a26e59a`), **AC Power** (`90%`, `pmset -g batt`), `Nominal` thermal.

Baseline: `origin/main` (`9c6f40b4`, which already includes `m5-train-turbo`, `rust-sim-turbo`, and `eval-turbo`) running the exact `NO_AO` recipe (`V3Policy`, obs v3, 2,304 actions, `n_envs=8`, `n_steps=1024`, `batch_size=2048`, `n_epochs=5` = 20 minibatches/rollout, no scripted play anywhere).

## Executive Summary (Plain Language)

In PPO training, each update has two halves:
1. **Rollout collection** (`collect_rollouts`): the agent plays 8,192 moves in the Rust simulator on the CPU.
2. **Policy update** (`mps.train_epochs`): the GPU runs 5 passes (20 minibatches of 2,048 moves each) to compute gradients and update the network's ~2.16M weights with Adam.

On `origin/main` (`9c6f40b4`), `mps.train_epochs` still took **`381.2 ms`/rollout** (median in 6 interleaved production pairs) even though the raw FP32 math is only ~24 ms on the M5 Pro GPU. Why? Because PyTorch's MPS backend was still spending over half its time in eager Python/MPSGraph dispatch, staging/gathering intermediate tensors, running `ShopHead` on all 2,048 rows (when only ~37 rows per minibatch are shop decisions), and maintaining a **`1.14 GiB` PyTorch MPS allocator (`mps_drv`)**.

We replaced PyTorch MPS eager autograd inside `V3MPSHybridTrainer` with a **native Objective-C++ / Metal 4 exact-float32 PPO trainer** (`scripts/v3_metal_train.mm` + `scripts/v3_metal_train.py`), while keeping **100% exact float32 math**, exact `NO_AO` recipe, zero scripted play, and bit-for-bit `--stop-at`/`--resume` reproducibility:

- **`mps.train_epochs` (6 interleaved pairs, 49,152 steps):** **`381.18 ms` → `137.80 ms`** (**`2.77×` faster**; post-fix final smoke **`133.04 ms`**), achieving **99.0% hardware GPU utilization** (`117.98 ms` GPU timestamps out of `119.20 ms` minibatch wall time).
- **Single-copy throughput (`nt=3, tt=2`):** steady **`7,918` → `10,057 st/s`** (**`+27.0%`**, peak `11,232 st/s`); full train **`6,702` → `8,954 st/s`** (**`+33.6%`**).
- **Peak unified memory (`ri_lifetime_max_phys_footprint`):** **`1.90 GiB` → `1.28 GiB`/copy (`-0.62 GiB` / `-32.6%`)** because lazy `mps_policy` never initializes PyTorch's `1.14 GiB` MPS allocator in production.
- **Multi-copy staggered scaling (`nt=2, tt=2`, 49,152 steps/copy, 0.4s stagger):**
  - **3 copies:** aggregate steady **`16,221` → `21,692 st/s` (`+33.7%`)**, footprint **`5.73` → `3.84 GiB`**, swap **`+46.4` → `+0.0 MiB`**.
  - **4 copies:** aggregate steady **`16,982` → `26,590 st/s` (`+56.6%`)**, footprint **`7.65` → `5.11 GiB`**, swap **`+300.1` → `+0.0 MiB`**. On `9c6f40b4`, 4 copies stalled behind a saturated GPU (`train_epochs = 517–628 ms`) and swapped; on `mps-train-turbo-2`, 4 copies scale nearly linearly (`147–209 ms` `train_epochs`, zero swap).
- **Isolated Lever 4 scratch prototype (NOT shipped):** Metal 4.0 `mpp::tensor_ops::matmul2d` (`MTLLanguageVersion4_0`, `<MetalPerformancePrimitives/MetalPerformancePrimitives.h>`) genuinely fires the M5 Pro Neural Accelerators at **`25.72 TFLOP/s`** (`4.53×` FP32 on `2048³`), but because `SlotHead` + memory-bound elementwise ops now dominate the `124 ms` GPU budget, replacing all large GEMMs with `fp16`/`bf16` + FP32 accumulation saved only **`7.2–8.1 ms`/rollout** (`123.98 ms → 115.87–116.74 ms`, `+6–7%` on `train_epochs`, theoretical ceiling `~105–107 ms` with fused casts) while adding `3.3e-3–4.4e-3` relative weight drift over 10 updates. **Recommendation: keep 100% exact FP32.**

---

## 1. Where the `356–381 ms` Went on `9c6f40b4` vs Hardware GPU Timestamps Now

### 1.1 Baseline Breakdown on `9c6f40b4` (Real `NO_AO` 8,192-step Rollout, 20 Minibatches)

Unsynced `V3MPSHybridTrainer.train_epochs` median on the standalone rollout was `343.21 ms` (range `337.38–361.76 ms`; `381.18 ms` median inside full `train_ppo_baseline.py` under interleaved CPU/GPU activity). Synchronized per-op breakdown (`365.94 ms` synced sum):

| Component (`9c6f40b4` PyTorch MPS, 20 minibatches) | Time (ms) | Main Limiter Found by Profiling |
|---|---:|---|
| `_precompute_rollout_gpu` (`x_pi_act` 101.5 MiB + shop scan) | 24.51 | CPU→GPU copies + redundant `x_pi_act` buffer |
| CPU index prep + shop gather + GPU batch gather | 33.65 | 20 CPU scans + 20 H2D transfers + eager `index_select` |
| Actor sparse LN + Lin1 (fwd `20.84` + bwd `16.34`) + tail (`4.98`) | 42.16 | Writes `y_ln` (25.4 MB/mb) + separate `ln_bwd` reduction |
| Critic (fwd `15.74` + bwd `32.08`) | 47.82 | Writes `vf_y` + separate pool/LN/GEMM/scatter ops |
| `ActionNet` (`2048×128×2304`, fwd `8.39` + bwd `16.03`) | 24.42 | Eager MPSGraph dispatch + bias write |
| `_TurboSlotHead` (fwd `40.54–49.71` + bwd `52.47`) | 93–102 | Evaluates 436 slots separately even when Play+Discard share identical card combos; reads 4 MB `lay_proj` table |
| `ShopHead` (fwd `18.35` + bwd `~25`) | ~43 | Ran `shop_offer` + `shop_ctx` on **all 2,048 rows** instead of only the ~37 shop decisions per minibatch! |
| `_FusedLogitsMaskedCat` (fwd `9.47` + bwd `13.88`) | 23.35 | Separate `act_b` addition + PyTorch autograd PPO loss |
| `_clip_grad_norm_metal` (`6.84`) + `adam_step_mps` (`19.84`) | 26.68 | 34 separate per-parameter Adam dispatches + PyTorch overhead |
| `sync_weights_to_cpu` | 5.55 | PyTorch MPS→CPU copies + `pi_lin1` unpermute |

### 1.2 Native Metal 4 Exact-FP32 Hardware GPU Timestamps (`v3_metal_train.mm`)

Measured via `MTLCommandBuffer.GPUStartTime/GPUEndTime` across all 20 minibatches on the exact same 8,192-step `NO_AO` rollout (**`117.98 ms` GPU time out of `119.20 ms` `run_minibatches` wall time = 99.0% GPU utilization!**):

| Stage (20 minibatches, Native Metal 4 Exact FP32) | Hardware GPU Time (ms) | Share |
|---|---:|---:|
| `00_zero_grad` (`MTLBlitCommandEncoder fillBuffer`) | 0.41 | 0.3% |
| `01_actor_trunk_fwd` (pre-folded LN→Lin1 + Lin2 + SiLU) | 12.20 | 10.3% |
| `02_action_net_fwd` (`MPSMatrixMultiplication`) | 4.14 | 3.5% |
| `03_slot_head_fwd` (paired Play+Discard `float2` SIMDgroup) | 17.40 | 14.7% |
| `04_shop_head_fwd` (shop-decision-only `~37` rows/mb) | 1.19 | 1.0% |
| `05_critic_fwd` (pooled CSR + pre-folded LN→Lin1 + Lin2) | 5.12 | 4.3% |
| `06_val_and_logits_ppo_fwd` (fused logits + `act_b` + MaskedCat + PPO/VF loss) | 6.47 | 5.5% |
| `07_logits_ppo_bwd` (fused MaskedCat + menu/slot/shop scatter) | 6.50 | 5.5% |
| `08_action_net_bwd` (`MPSMatrixMultiplication`) | 9.23 | 7.8% |
| `09_slot_head_bwd` (paired Play+Discard `float2` + bucket reduction) | 25.28 | 21.4% |
| `10_shop_head_bwd` (shop-decision-only + inverted-CSR emb8) | 4.64 | 3.9% |
| `11_actor_trunk_bwd` (algebraic pre-folded LN+Lin1 assembly) | 9.95 | 8.4% |
| `12_critic_bwd` (algebraic LN+Lin1 + CSR seg + inverted-CSR emb8) | 11.03 | 9.3% |
| `13_clip_and_adam` (flat global L2 norm + single-dispatch multi-tensor Adam) | 4.43 | 3.8% |
| **Total GPU (20 minibatches)** | **117.98** | **100%** |

On live `train_ppo_baseline.py` (`49,152` steps, rollouts 2–6 steady state), the wall split is:
- **`_stage_rollout` (unified-memory zero-copy staging):** **`3.32 ms`** median (`2.79–5.89 ms`) — down from `47.5 ms` (`14×` faster).
- **`20mb_gpu` (all 20 minibatches, 4-slot pipelined command buffers):** **`133.92 ms`** median (`131.1–138.5 ms`) — down from `308.4 ms` (`2.3×` faster).
- **`sync_weights_to_cpu` (shared `MTLBuffer` + C++ unpermute):** **`0.54 ms`** median (`0.52–0.59 ms`) — down from `9.0 ms` (`16.7×` faster).

---

## 2. Exact-Float32 Production Architecture (`scripts/v3_metal_train.mm` + `scripts/v3_metal_train.py`)

Every optimization shipped is **100% exact float32** and algebraically identical to canonical CPU `V3Policy` + `th.optim.Adam`:

1. **Zero PyTorch Autograd / Zero `MPSAllocator` in Production:**
   - All 34 trainable parameters (`2,157,188` floats packed into 35 16-byte-aligned slices), gradients, and Adam `exp_avg`/`exp_avg_sq` moments live in persistent `MTLResourceStorageModeShared` buffers.
   - `V3MPSHybridTrainer` constructs `mps_policy` lazily (`_mps_policy_obj = None` until explicitly accessed or hooks are attached), eliminating PyTorch's `1.14 GiB` `mps_drv` allocator and cutting per-copy unified memory from **`1.90 GiB → 1.28 GiB`**.
   - Compiles on demand via Apple `clang++ -O3 -ObjC++ -fobjc-arc` into content-hashed `~/.cache/balatro_rl/v3_metal_train_<sha12>.dylib` using atomic temp+rename so simultaneous 3–4 copy startups never race.
2. **Zero-Copy Staging + Column-Permuted Actor Input:**
   - `_metal_pi_permutation` permutes `pi_ln0` and `pi_lin1` columns once into `[vf_flat(919) | menu_stack(436×5) | zero(9340)]`, allowing `sparse_ln_gather_fwd_split` to read `vf_flat_all` and `menu_all` directly with zero `101.5 MiB` `x_pi_act` buffer.
   - Staging uses 4 GCD parallel chunks directly into shared `MTLBuffer`s (`3.32 ms`/rollout).
3. **Pre-Folded LayerNorm→Linear1 (`W_eff = W * gamma`, `b_eff = b + W @ beta`) for Actor & Critic:**
   - Eliminates writing `y_ln` (`25.4 MB/mb`) and `vf_y` (`8.6 MB/mb`), and computes `g_w`, `g_ln_w`, `g_ln_b` in one coalesced `dispatchThreadgroups` pass (`sparse_ln_lin_bwd_assemble`, `critic_ln_lin_bwd_assemble`), verified by `float64` `gradcheck` (`< 1e-12`).
4. **Paired Play+Discard `float2` SIMDgroup SlotHead (`102 ms → 42.7 ms`, `2.4×` faster):**
   - When both Play and Discard are legal (`hp=1 && hd=1`), slots `s` and `s + nc` share the exact same 5-card selection, card count, and max-pooled card projection; `slot_fwd_paired_f2` and `slot_bwd_paired_f2` compute both in one loop iteration, replacing the 4 MB `lay_proj` table with 3 registers (`w_cnt, w_play, w_disc`), using 9-row padded `tg_cp`/`tg_gcard` for branchless 5-card pooling/scattering, and coalesced `float2` hidden I/O.
   - *Rejected alternatives measured:* hand-written `simdgroup_float8x8` (`31.9 ms` fwd / `48.3 ms` bwd), 64-thread 1-dim/lane (`26.2 ms` / `39.9 ms`), and `h_out` recomputation (`36.1 ms` bwd) all lost to 32-lane barrier-free `float2` (`16.6 ms` / `20.6 ms` standalone).
5. **Shop-Decision-Only `ShopHead` (`~43 ms → 5.83 ms`, `7.4×` faster):**
   - Runs `shop_offer` and `shop_ctx` strictly on the `n_sh_dec` (~37) shop decisions per minibatch instead of all 2,048 rows.
6. **Deterministic `O(nnz)` Inverted-CSR Embedding Backward (`det_emb8_bwd_vf_csr`, `det_emb8_bwd_shop_csr`):**
   - CPU builds a compact CSR per minibatch; GPU dispatches 128 threads (`16 stripes × 8 dims`) per active vocabulary key with zero atomics and bit-exact determinism.
7. **Fused Logits Assembly + `act_b` + MaskedCat + Exact PPO Subgradient + Single-Dispatch Multi-Tensor Adam (`4.43 ms`/20 steps):**
   - Matches PyTorch `th.min(adv * ratio, adv * th.clamp(ratio, lo, hi))` exact 50/50 subgradient at clip boundaries, IEEE-754 `NaN` propagation in global L2 clip, and double-precision bias corrections (`1 - beta^t`) matching PyTorch Adam.
   - Checks `MTLCommandBuffer.status == MTLCommandBufferStatusCompleted` on every wait, defers `param_step` commits until completion, and poisons/invalidates the trainer on any GPU fault so corrupted state can never be exported.

---

## 3. Production Interleaved A/B & Multi-Copy Scaling (`scripts/train_ppo_baseline.py`)

Measured 18 Dec 2026 (`22:14–22:17 IST`, AC Power `90%`, `pmset -g batt`: `Now drawing from 'AC Power'`, `uptime` load `4.19/2.91/2.30 → 8.30/5.06/3.26`, `Nominal` thermal), exact `NO_AO` CLI (`49,152` steps = 6 rollouts, `n_envs=8, n_steps=1024, batch_size=2048, n_epochs=5`), strictly `<= 4` CPU cores per run.

### 3.1 Single-Copy Interleaved A/B (6 Counterbalanced ABBA Pairs = 12 Runs, `nt=3, tt=2`)

| Metric (`train_ppo_baseline.py`, 49,152 steps, `nt=3, tt=2`) | `9c6f40b4` PyTorch MPS (`BALATRO_METAL_TRAIN=0`) | **`mps-train-turbo-2` Native Metal 4 (`BALATRO_METAL_TRAIN=1`)** | Change |
|---|---:|---:|---:|
| **`mps.train_epochs` median [min, max]** | `381.18 ms` `[351.8, 432.7]` | **`137.80 ms`** `[134.7, 164.3]` *(post-fix smoke: `133.04 ms`)* | **`2.77×` faster (`-63.8%`)** |
| `collect_rollouts` median | `634.10 ms` | `662.95 ms` | unchanged (CPU-bound; `rollout-turbo` target) |
| **Steady `steps/s` median [min, max]** | `7,918` `[5,395, 8,394]` | **`10,057`** `[9,038, 11,091]` *(post-fix smoke: `11,232`)* | **`+27.0%` (`1.27×`)** |
| **Full `train` `steps/s` median [min, max]** | `6,702` `[4,662, 7,270]` | **`8,954`** `[7,715, 9,772]` *(post-fix smoke: `9,865`)* | **`+33.6%` (`1.34×`)** |
| **Peak unified footprint (`ri_lifetime_max_phys_footprint`)** | `1.90 GiB` | **`1.28 GiB`** | **`-0.62 GiB` (`-32.6%`)** |
| Swap delta | `-24 to 0 MiB` | **`+0.0 MiB`** | zero swap |

*Combined projection with sibling `rollout-turbo` (`collect_rollouts`: `~600 ms → < 200 ms`):* total rollout time drops from `~957 ms` to `~333 ms` (**`~24,600 st/s` single-copy** and **`~40,000+ st/s`** across 3–4 copies!).

### 3.2 Multi-Copy Staggered Scaling (`49,152` steps/copy, `nt=2, tt=2`, `0.4s` stagger, AC Power)

| Wave (`nt=2, tt=2`, 49,152 steps/copy) | Aggregate `steady` st/s | Aggregate `train` st/s | Per-Copy `train_epochs` (ms) | Sum Peak Unified Footprint | Swap Delta |
|---|---:|---:|---|---:|---:|
| 3 copies — `9c6f40b4` PyTorch MPS | `16,221` (`5,177 / 5,551 / 5,493`) | `14,315` | `529.4 / 460.2 / 502.6` | `5.73 GiB` (`1.91`/copy) | `+46.4 MiB` |
| **3 copies — `mps-train-turbo-2` Metal 4** | **`21,692`** (`7,374 / 6,781 / 7,537`, **`+33.7%`**) | **`17,445`** | **`197.8 / 255.9 / 238.3`** | **`3.84 GiB`** (`1.28`/copy) | **`+0.0 MiB`** |
| 4 copies — `9c6f40b4` PyTorch MPS | `16,982` (`4,103 / 4,205 / 4,367 / 4,307`) | `15,463` | `628.2 / 562.1 / 516.7 / 611.3` | `7.65 GiB` (`1.91`/copy) | `+300.1 MiB` |
| **4 copies — `mps-train-turbo-2` Metal 4** | **`26,590`** (`6,585 / 6,536 / 6,618 / 6,850`, **`+56.6%`**) | **`22,323`** | **`157.6 / 155.6 / 147.2 / 209.2`** | **`5.11 GiB`** (`1.28`/copy) | **`+0.0 MiB`** |

**Why 4 copies jumped `+56.6%`:** On `9c6f40b4`, 3 copies already saturated the GPU (`train_epochs` inflated to `~500 ms`), so adding a 4th copy added only `+4.7%` throughput while pushing footprint to `7.65 GiB` and causing `+300.1 MiB` swap. Cutting `train_epochs` to `137.8 ms` (~18% GPU duty cycle) and footprint to `1.28 GiB` eliminates both GPU queuing and swap, letting 4 concurrent copies run cleanly at **`26,590 st/s`**.

---

## 4. Isolated Scratch Prototype: Metal 4.0 Neural Accelerator GEMMs (NOT Shipped)

Kept strictly in scratch (`proto_lever4_regcast.mm`, `proto_lever4_mpp.mm`, `proto_lever4_full_drift.py`) — **zero changes to shipped code**:

1. **Key hardware finding:** Hand-written `simdgroup_half8x8` / `simdgroup_bfloat8x8` kernels only hit **`1.9–2.5 TFLOP/s`** on M5 Pro (legacy ALU matrix path — 3× slower than FP32 `MPSMatrixMultiplication` at `5.9 TFLOP/s`). To fire the M5 Pro **Neural Accelerators**, kernels must compile with `MTLLanguageVersion4_0` and call `<MetalPerformancePrimitives/MetalPerformancePrimitives.h>` `mpp::tensor_ops::matmul2d` (`25.72 TFLOP/s` measured on `2048³`, **`4.53×` FP32**; `4.08×–4.69×` on `Actor Lin1`, `ActionNet`, `Critic Lin1`).
2. **Full 5-epoch (20-minibatch) speed + 1-update / 10-update (200-step) numerical drift on real `NO_AO` rollouts:**

| Mode (Real `NO_AO` Rollouts, Median of 5 Runs) | 20-mb Wall Time | Speedup vs FP32 | 1-Epoch `vf_loss` Diff | 1-mb `grad_cos` | 10-Update (200-step) `kl` / `vf` Delta | 10-Update Rel. Weight Drift |
|---|---:|---:|---:|---:|---|---:|
| **Exact FP32 (shipped)** | **`123.98 ms`** `[123.6, 126.5]` | `1.00×` | `0` (vs CPU: `3.4e-7`) | `1.000000` | `0 / 0` | `0` |
| Scratch MPP4 `fp16 → fp32` (with cast kernels) | `115.87 ms` | `+7.0%` (`-8.1 ms`) | `2.95e-4` | `1.0000` | `+0.00124 / -0.00009` | `4.44e-3` |
| Scratch MPP4 `bf16 → fp32` (with cast kernels) | `116.74 ms` | `+6.2%` (`-7.2 ms`) | `3.20e-3` | `1.0000` | `-0.00009 / -0.00009` | `3.32e-3` |
| *Theoretical ceiling (producer-fused casts)* | *`~105–107 ms`* | *`~+15–17%` (`-17 ms`)* | *same* | *same* | *same* | *same* |

**Why we recommend staying 100% exact FP32:** After `mps-train-turbo-2` cut `train_epochs` to `124–138 ms`, large dense GEMMs account for only `~29 ms` of the `118 ms` GPU time (the rest is `SlotHead` `42.7 ms`, logits/PPO `13.0 ms`, LayerNorm/pool/CSR/Adam `33 ms`). Even fusing every `fp32→bf16` cast into producer kernels would save at most `~17 ms`/rollout (`~2–5%` end-to-end even after `rollout-turbo` lands), which is not worth giving up exact CPU FP32 parity and introducing `3e-3` weight drift.

---

## 5. Independent Verification & GPT-6.3-Astra Review

### 5.1 Mathematical Parity & Invariants
- **`float64` `gradcheck` (`< 1e-12`):** `test_paired_slot_and_prefold_ln_algebra_float64_gradcheck` verifies pre-folded LN+Linear1 and paired Play+Discard SlotHead algebra.
- **CPU `V3Policy` + `th.optim.Adam` exact parity:** 1-epoch `max_param_diff = 3.41e-7`, 3-epoch (`clip_range_vf=0.2`) `2.62e-6`, full 20-mb MPS vs Metal `5.47e-7`, `grad_cos >= 0.999999` (`test_native_metal_trainer_full_parity_and_grad_cos` across 1-mb, 20-mb with `clip_range_vf=0.2`, and non-divisible tail minibatches).
- **Edge cases & concurrency safety:** all 36 hand layouts + tied `shop_offer`/critic `amax` including exact `0.0` maximum (`test_native_metal_trainer_all_36_layouts_and_offer_tie_splitting`, `test_critic_csr_seg_bwd_zero_max_matches_cpu_pytorch`), bit-exact determinism + IEEE-754 `NaN` propagation (`test_native_metal_trainer_bit_deterministic_and_nan_grad_propagation`), delayed-reader barrier-race stress test on `fused_logits_cat_ppo_fwd` & `sparse_ln_gather_fwd_split` + poisoned-NaN padding immunity (`test_native_metal_delayed_reader_barrier_race_and_poisoned_padding`), and bit-for-bit `--stop-at`/`--resume` (`test_mps_hybrid_stop_and_resume_equals_straight`).
- **Full suite:** `143 passed, 3 skipped` across `tests/test_v3_mps.py`, `tests/test_v3_perf.py`, `tests/test_v3_trainer.py`, `tests/test_ao_rule.py`, `tests/test_jackdaw_pin.py`, `tests/test_data_csv_gz.py`; `scripts/gzip_data_csv.py check` clean; `public_view.digest()` (`d1512ce971b2b19582cc87a89229fc97ffdf876f1395f65a3bbd488408e7b980`) and `native_eval.code_pins()` byte-identical to `9c6f40b4`.

### 5.2 GPT-6.3-Astra Blockers-Only Review (`notes/decisions/advisor/mps_train_turbo2_astra.md`)
Fresh read-only review on `codex/gpt-6.3-astra` (`reasoningEffort: high`) found **4 real blockers**, all verified and fixed with dedicated regression tests:
1. **Resume could silently switch between Native Metal and PyTorch MPS (breaking bitwise recovery):** Recorded `manifest["v3"]["metal_train"]` in `scripts/train_ppo_baseline.py` (+34/-9 lines, minimal manifest/resume enforcement following `mps_hybrid`/`amx_actor`), defaulted pre-change hybrid manifests lacking `metal_train` to PyTorch MPS, refused resume if `BALATRO_METAL_TRAIN=0` on a `metal_train=True` run, and removed silent exception fallback in `scripts/v3_mps.py` (`test_metal_train_manifest_and_resume_enforcement`).
2. **Failed `MTLCommandBuffer` could advance Adam counters without updating weights:** Added `wait_and_check` verifying `cb.status == MTLCommandBufferStatusCompleted` at every wait, deferred `param_step` commit until completion, drained & poisoned the engine on error, and checked return codes at all 3 Python call sites including the tail path (`test_native_metal_command_buffer_error_invalidates_trainer`).
3. **Critic backward disagreed with CPU PyTorch when pooled max == `0.0`:** Added `int n_ties = (mx == 0.0f) ? 1 : 0;` in both `critic_csr_seg_bwd` (`v3_metal_train.mm`) and `csr_seg_sum_max_bwd` (`v3_mps.py`) to match PyTorch's `zero.scatter_reduce(..., "amax", include_self=False)` backward (`test_critic_csr_seg_bwd_zero_max_matches_cpu_pytorch`).
4. **Slot backward left padded `tg_gcard` row 8 uninitialized:** Initialized all 9 rows (`for (int c = 0; c < 9; c++)`) in `slot_bwd_paired_f2` (`test_slot_bwd_initializes_padded_tg_gcard_row8`).
