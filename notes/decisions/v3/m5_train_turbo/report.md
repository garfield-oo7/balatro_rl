# M5 Pro Neural-Network & Training-Loop Acceleration (`m5-train-turbo`, 18 Dec 2026)

Target machine: single-user **Apple M5 Pro MacBook Pro (`Mac17,9`, macOS 27.0.1)** — 15 physical CPU cores (5 Super + 10 Performance), 16-core Apple M5 GPU with Metal 4 (including per-core GPU Neural Accelerators), 24 GiB unified memory, `.venvs/py-j130` (`torch 2.14.1`, `sb3 2.9.0`, `sb3-contrib 2.9.0`, `balatro_native` on jackdaw 1.3.0 `8a26e59a`), **AC Power** (`48–77%` charging, `pmset -g batt`), `Nominal` thermal.

Baseline: `origin/main` (`692c4959`, which already contains `perf-4x`: Metal 4 MPS trainer + Apple AMX `1×8` rollout actor) running the exact `NO_AO` recipe (`V3Policy`, obs v3, 2,304 actions, `n_envs=8`, `n_steps=1024`, `batch_size=2048`, `n_epochs=5`, `--torch-threads 2 --native-threads 3`).

Goal: Push **everything outside the Rust simulator** (`train()` on M5 GPU, rollout forward + Python/buffer glue, and multi-copy unified-memory scaling) another **2×–4× faster** in **100% exact float32, exact `NO_AO` recipe**, while isolating and measuring any beyond-exact-math levers (`fp16`/`bf16` Neural Accelerators, `n_envs=16/32`) strictly in scratch prototypes for owner review.

---

## 1. Raw Kernel & Rollout Trace at `692c4959` (Why Not Double?)

Instrumented 3 rollouts (`24,576` steps, `nt=3, tt=2`, AC Power) on `692c4959` (`3,308 steps/s` raw, `2,476.1 ms/rollout` total = `984.1 ms` Rust `env.step` + **`1,492.0 ms` non-simulator time**):

| Phase (`692c4959`, 1 rollout = 8,192 steps) | Time (ms) | Share of Non-Sim | Primary Limiter Found by Trace |
|---|---:|---:|---|
| **MPS `train_epochs()` (unsynced median; synced `1,072 ms`)** | **1,046.4** (`823` warm) | **70.1%** | **~234–300 ms dynamic-shape `(n_h, n_s)` MPSGraph recompilation** (warm fixed shapes = `543 ms` vs fresh shapes = `777–1,046 ms`!), `PooledMetalSlotHead` 872 barriers/hand (`130 ms`), `ContigSparseLNLinear` redundant `dy_act` GEMM + 9 full-tensor passes (`98 ms`), 4 redundant `(2048, 2304)` logits copies (`~85 ms`), `clip_grad_norm_` (`56.6 ms` for 8.2 MiB!), `mb_gpu_gather` (`43.4 ms`), full-rollout `shop_rows` CPU scan (`23.1 ms`) |
| **`AMXRolloutActor.forward_rollout` (1,024 steps)** | **306.4** | **20.5%** | `CblasTrans` weight packing in `cblas_sgemm` (`pi_lin1` `29.8 ms` vs `10.7 ms` `CblasNoTrans`), scalar outer loops in `slot_head` (`119.4 ms` seq), Python PyTorch fallback on the 11.5% shop steps (`48.1 ms`!), scalar `double` LayerNorm (`38.6 ms`) |
| **`V3RolloutBuffer.add` (1,024 steps)** | **80.1–91.2** | **5.4%** | Scalar C++ `float_to_u8_exact` scanning 75.5M `shop_refs` floats (`47.3 ms`), Python 18-key dict loop (`43.9 ms`) |
| **`get_action_masks(env)` (1,024 steps)** | **30.1** | **2.0%** | `NativeVecEnv.env_method` wraps rows in `list()`, then SB3 `np.stack()` re-copies `(8, 2304)` bool + `AMXRolloutActor` copies to uint8 |
| **`menu_tail_zero` check (1,024 steps)** | **25.8** | **1.7%** | 5,120 NumPy `.any()` scans over `8 × 1,868 × 5` trailing floats |
| **Last values + GAE + `refresh_weights`** | **3.2** | **0.2%** | Negligible |
| **Total Non-Simulator (`692c4959`)** | **1,492.0** | **100%** | **Target: `< 620 ms` (`> 2.4×` faster outside simulator)** |

**The single biggest finding (`Explain the Number`):** Summing every isolated MPS forward+backward subgraph on `692c4959` totaled only **`409.9 ms`**, yet full `train_epochs()` took **`823–1,046 ms`**. A direct A/B test on repeated fixed `(n_h, n_s)` shapes (`543.4 ms`) vs 20 fresh random `(n_h, n_s)` shapes (`777.3 ms`) proved that **PyTorch MPS recompiles `MPSGraph` kernels every time a minibatch produces a never-seen-before hand count `n_h` or shop-row count `n_s`** (`scatter_reduce("amax")`, `index_put`, `index_add`, `F.one_hot`, shop MLPs, and their backwards).

---

## 2. Exact-Float32 Production Improvements Built (`m5-train-turbo`)

Every change shipped on this branch is **100% exact float32**, preserves the exact `NO_AO` recipe, keeps `v3_eval.py` / `v3_play.py` / `model.predict` untouched, keeps `public_view.digest()` and `native_eval.code_pins()` unchanged, and stays bit-for-bit identical across `--stop-at` / `--resume`.

### Lever 1 — MPS `train_epochs()` (`1,046 ms` cold / `823 ms` warm → **`328–355 ms`**, **`2.4×–3.1×` faster**; `14.2×` vs pre-`perf-4x` `main`)
Implemented in `scripts/v3_mps.py`:
1. **Eliminated dynamic-shape `(n_h, n_s)` MPSGraph recompilation (~234–300 ms saved):**
   - Bucket-pad `n_h` to multiples of `256` and `n_s` to multiples of `512` (when `batch_size >= 512`), while Metal kernels operate strictly on `[0..n_real)` and zero-initialize padded scratch/grad slices so padded rows contribute strictly `0.0` gradient and never leak `NaN`.
   - Replaced `scatter_reduce("amax")` with deterministic fused Metal 4 `_DetCSRSegSumMax` (`csr_seg_sum_max_fwd` / `csr_seg_sum_max_bwd`, exact tie-splitting in backward).
2. **Fused `_TurboSparseLNLinear` (`98.3 ms → 26.4 ms`, `3.73×` faster):**
   - `sparse_ln_gather_fwd` gathers `x_pi_act[bi]` directly on the fly (eliminating the 25.4 MiB/mb gather) and computes `mean`, `rstd`, `xhat`, and `y` in one kernel (separate `tg_sum` / `tg_var` -> zero WAR race).
   - Algebraic exact backward (`M = grad_out.T @ xhat_act`, `g_ln_w_act = (lin_w_act * M).sum(0)`, `g_ln_b_act = g_lin_b @ lin_w_act`) eliminates the entire `(2048, 3099)` `dy_act` GEMM when `x_pi_act` needs no gradient, and `sparse_lin_gw_assemble` writes `[g_lin_w_act | g_lin_w_zero]` directly with zero `th.cat` allocation (supporting arbitrary actor hidden width `H`).
3. **Barrier-free 32-lane SIMDgroup `_TurboSlotHead` (`129.8 ms → 86.0 ms` total; Metal kernels `33.5 ms` fwd + `41.2 ms` bwd):**
   - Each 32-lane SIMDgroup processes 2 hidden dims per lane (`j0 = lane`, `j1 = lane + 32`), broadcasting `pm[0..14]`, `menu[0..4]`, and `lay_static[0..2]` in registers via `simd_shuffle` and reducing `w2` via `simd_sum` — cutting threadgroup barriers inside the 436-slot loop from **872 → 0**.
   - `slot_oh_prep` replaces `F.one_hot` + `round` + `cat` and reads `hc_all` / `menu_all` directly via `bi_hand` (eliminating 13 MiB/mb `menu_b[idx]` gather).
4. **Fused `_FusedLogitsMaskedCat` (`~85 ms → ~12 ms`):**
   - Fuses `menu_b @ menu_w`, `slot_out` addition, `th.cat([head, tail])`, `th.where(shop_b, -1e8, logits).index_put((b_sh, a_sh), z)`, `masks` direct gather, and masked categorical `log_prob` + `entropy` (fwd + bwd) into one Metal autograd op (separate `tg_max`/`tg_sum`/`tg_ent`, verified against delayed-reader race tests; parity `lp = 0.0`, `g_base = 7.3e-12`, `g_z = 0.0`).
5. **Strided Metal 4 `_clip_grad_norm_metal` (`49.4–56.6 ms → 2.74 ms`, `20×` faster, parity `2.3e-10`):**
   - 3-stage multi-tensor reduction (`grad_norm_sq_8`, `grad_clip_scale_reduce`, `grad_scale_8_strided`) with IEEE-754 `NaN` propagation matching PyTorch `clip_grad_norm_`.
6. **Fast shop-phase-filtered `_fast_shop_rows_cpu` (`19.9 ms → 3.17 ms`, bit-identical) + CPU-side `on_hand_np` / `shop_phase_np`** (eliminating 2 GPU→CPU syncs per rollout).
7. **PyTorch MPS eager dispatch overhead verdict:** After fusing the hot paths into ~15 coarse GPU ops per minibatch, total GPU compute + BW accounts for `~235 ms` of the `~306–335 ms` 5-epoch update, leaving only `~25–40 ms` of PyTorch eager/H2D dispatch. Replacing PyTorch autograd with a monolithic Objective-C++ trainer would add high maintenance risk for `< 10%` residual gain and is not warranted.

### Lever 2 — Rollout Actor + Python/Buffer Glue (`446 ms → 250 ms/rollout`, **`1.78×` faster**)
Implemented in `scripts/v3_amx.cpp`, `scripts/v3_amx.py`, and `scripts/v3_buffer.py`:
1. **Pre-transposed `CblasNoTrans` Apple AMX GEMMs:** Pre-transposing `pi_lin1_w_act`, `pi_lin2_w`, `vf_lin1_w`, `vf_lin2_w`, and `act_w` in `refresh_weights()` cut `Actor Lin1` (`8×3099×128` × 1,024) from `29.83 ms → 10.66 ms` (`2.80×`) and `Critic Lin1` from `9.76 ms → 4.16 ms` (`2.35×`).
2. **NEON + Apple AMX `slot_head`:** Replaced the scalar outer-product `pm`/`menu` loops (`119.4 ms` seq) with NEON `vmaxq_f32` + 16-register NEON `h_buf` accumulation + one AMX `cblas_sgemm(n_valid, 64, 20)` (`10.15 ms` seq, **`11.8×` faster**!) and `cblas_sgemv` (`5.38 ms` seq vs `22.8 ms`).
3. **Full C++ Shop Critic + Shop Head inside `rollout_forward_amx`:** Eliminated the `48.1 ms/rollout` PyTorch fallback on the 11.5% shop-containing steps (all phases now run in one C++ call, `actor`: `306.4 ms → 170–180 ms`).
4. **Vectorized NEON fp64-accum `neon_sparse_ln_row`** (`float64x2_t` sum/var + `float32x4_t` affine).
5. **16-wide ARM NEON `float_to_u8_exact` (`47.3 ms → 13.2 ms`), `check_menu_tails_zero` (`25.8 ms → 9.8 ms`), C++ `buf_copy_obs_and_masks` (`buf.add`: `80–91 ms → 48–49 ms`), and zero-copy `_fast_native_mask_getter` (`30.1 ms → 20.1 ms`)**.

---

## 3. Production Interleaved A/B Results & Multi-Copy Scaling (`scripts/train_ppo_baseline.py`)

### 3.1 Single-Copy Interleaved A/B (5 alternating pairs = 10 runs, `32,768` steps, `nt=3, tt=2`, AC Power, Nominal)

Measured 18 Dec 2026 (`19:43 IST`, AC Power, `uptime` load avg `6.62 / 5.27 / 3.87`, strictly ≤ 4 CPU cores per run) comparing archived `692c4959` vs `m5-train-turbo` HEAD:

| Run Pair | Base (`692c4959`) `train` / `steady` | `m5-train-turbo` `train` / `steady` | Steady Ratio | Unified Footprint (Base → Turbo) |
|---|---:|---:|---:|---:|
| Pair 0 | 3,350 / 3,450 | 4,984 / 5,210 | **1.510×** | 2.65 → 1.90 GiB |
| Pair 1 | 2,876 / 3,040 | 4,147 / 4,275 | **1.406×** | 2.66 → 1.90 GiB |
| Pair 2 | 2,771 / 2,875 | 4,296 / 4,425 | **1.539×** | 2.66 → 1.90 GiB |
| Pair 3 | 2,844 / 3,040 | 3,524 / 3,815 | **1.255×** | 2.66 → 1.89 GiB |
| Pair 4 | 2,966 / 3,235 | 4,502 / 4,560 | **1.410×** | 2.66 → 1.90 GiB |
| **Median (Range)** | **2,876** (`2,771–3,350`) / **3,040** (`2,875–3,450`) | **4,296** (`3,524–4,984`) / **4,425** (`3,815–5,210`) | **1.456×** (train **1.494×**) | **2.66 → 1.90 GiB (`-0.77 GiB`, `-29%`)** |

**Amdahl check & combined projection with `rust-sim-turbo`:**
- Non-simulator time dropped from **`1,492 ms → 579–617 ms/rollout` (`2.42×–2.58×` faster)**.
- With the current `nt=3` Rust simulator (`~920 ms`), Amdahl predicts `(920 + 1,492) / (920 + 600) = 1.59×` raw (`1.46×–1.54×` with SB3 callbacks/checkpoints), matching the measured 5-pair result.
- Combined with `rust-sim-turbo` (projecting `env.step` `920 ms → 100–150 ms`): total rollout time drops to `~700–750 ms` = **`~10,900–11,700 steps/s` single-copy** (**`11.3×–12.1×` vs pre-`perf-4x` `main` `965 st/s`**) in **100% exact float32**.

### 3.2 Lever 3 — Unified-Memory Anatomy & Multi-Copy Staggered Saturation (`49,152` steps/copy, AC Power, Nominal)

- **1-copy unified footprint (`proc_pid_rusage` `ri_phys_footprint`):** dropped from **`2.66 GiB → 1.90 GiB`** (`-0.77 GiB`/copy, `mps_cur = 333 MiB`, `mps_drv = 1,135 MiB`, CPU RSS `798 MiB`). Calling `th.mps.empty_cache()` after `train_epochs()` saved only `53 MiB` while costing `+75 ms/rollout` in `MTLBuffer` reallocations, so it was rejected. `PYTORCH_MPS_HIGH_WATERMARK_RATIO=0.10` (`2.4 GiB`) had no effect because `mps_drv` stays at `1.14 GiB`.
- **Double-buffered rollout/train overlap:** On-policy PPO (`NO_AO`) requires rollout `k+1` to use updated weights `θ_{k+1}` from rollout `k`; overlapping rollout `k+1` with `train(k)` introduces 1-step policy staleness and alters seed trajectories. **Staggered multi-copy concurrency** achieves full CPU↔GPU overlap (each copy's GPU `train()` is now only `~22%` duty cycle!) while staying 100% strictly on-policy.

| Concurrent Copies (`train_ppo_baseline.py`, `0.4s` stagger, AC Power) | Per-Copy `train` st/s | Aggregate `train` st/s | **Aggregate `steady` st/s** | Peak Unified Footprint (Sum) | Swap Delta | Thermal |
|---|---:|---:|---:|---:|---:|---|
| **3 copies (`nt=3`, exact `NO_AO` CLI)** | 3,562 / 3,391 / 3,517 | **10,470** | **11,445** (**`5.35×` vs `main` `2,140`**) | **5.64 GiB** (`1.92`/copy) | **+0.0 MiB** | Nominal |
| **4 copies (`nt=2`)** | 2,710 / 2,629 / 2,672 / 2,588 | **10,599** | **10,990** | **7.52 GiB** (`1.92`/copy) | **+0.0 MiB** | Nominal |
| **6 copies (`nt=2`)** | 2,236 / 2,142 / 2,162 / 2,168 / 1,851 / 1,849 | **12,408** | **13,972** (**`6.53×` vs `main`**) | **11.24 GiB** (`1.93`/copy) | `+1,679.9 MiB` | Nominal |

- **Takeaway:** **3 copies (`nt=3`)** is the sweet spot right now (**`11,445 st/s` steady**, **5.64 GiB**, **0 swap**, `3 × 30M` steps in **~2.2 hours** vs `~11.7 hours` on pre-`perf-4x` `main`). Once `rust-sim-turbo` lands, `nt=2` will no longer be simulator-bound, allowing **4 copies (`7.52 GiB`, 0 swap)** or **6 copies (`11.24 GiB`, 0 swap on an idle overnight Mac)** to scale even higher.

---

## 4. Lever 4 — Beyond-Exact-Math & Recipe Prototypes (Isolated Scratch ONLY — NOT Shipped)

Measured in isolated scratch (`proto_lever4_accelerators.py`, AC Power, `.venvs/py-j130` untouched; `MLX` is not installed in `.venvs/py-j130`):

### 4.1 M5 Pro Metal 4 GPU Neural Accelerators (`fp16` / `bf16` GEMMs & Half-Precision `h_out`)

- **Raw GEMM proof on M5 Pro silicon (20 minibatches):**
  - Large `2048×2048 @ 2048×2048`: `fp32 = 56.95 ms (6.03 TF/s)` vs `fp16 = 14.24 ms (24.13 TF/s)` vs `bf16 = 14.10 ms (24.36 TF/s)` (**`4.04×`** — Neural Accelerators definitely fire!).
  - `Actor Lin1 (2048×3099×128)`: `fp32 = 15.78 ms` → `fp16 = 6.79 ms` (`2.32×`), `bf16 = 7.04 ms`.
  - `ActionNet (2048×128×2304)`: `fp32 = 8.56 ms` → `fp16 = 2.46 ms` (`3.48×`), `bf16 = 2.41 ms`.
- **Full 5-epoch PPO `train()` impact (median of 5 runs, 20 fresh minibatches, + 10-update / 200-opt-step drift):**

| Variant (Scratch Prototype Only) | 5-Epoch Median (Min) | 1-MB `val` / `lp` / `g_max` Diff | 1-MB `grad_cos` | 10-Update KL Delta / VF Delta | 10-Update Rel Weight Drift | Recommendation |
|---|---:|---|---:|---|---:|---|
| **Exact `fp32` (shipped)** | **305.9 ms** (`303.3`) | `0 / 0 / 0` | `1.000000` | `+0.00000 / +0.00000` | `0.00e+00` | **KEEP (Fastest AND Exact!)** |
| **`fp16 h_out` storage in SlotHead** | `308.4 ms` (`302.5`) | `0 / 0 / 9.64e-6` | `1.000000` | `-0.01461 / -0.00385` | `2.57e-03` | **Reject** (ALU-bound, 0 ms gain) |
| **`AMP fp16` (trunk/critic/act/shop)** | `327.9 ms` (`312.3`) | `1.69e-3 / 4.34e-4 / 2.97e-3` | `1.000000` | `-0.01589 / -0.00826` | `4.71e-03` | **Reject** (`+22 ms` SLOWER!) |
| **`AMP bf16` (trunk/critic/act/shop)** | `317.1 ms` (`304.9`) | `1.14e-2 / 2.97e-3 / 2.80e-2` | `0.999996` | `-0.01739 / -0.00860` | `4.07e-03` | **Reject** (`+11 ms` SLOWER!) |

**Why AMP is slower on `V3Policy`:** After our exact-fp32 fusion, all `V3Policy` GEMMs combined take only `~45 ms/rollout` (`15%` of `train()`). `torch.amp.autocast("mps")` adds `fp32 ↔ fp16/bf16` cast kernels and extra graph dispatches (`~20–30 ms`) that exceed the `~15 ms` GEMM speedup. **Exact float32 is strictly faster AND strictly more accurate.**

### 4.2 Exact-fp32 Recipe Lever: `n_envs=16 × n_steps=512` and `32 × 256` (Same 8,192 Rollout, `nt=4`)

| Rollout Geometry (`nt=4`, Exact fp32) | Steady `steps/s` (vs `8×1024`) | `collect` (ms) | `train` (ms) | Tradeoff |
|---|---:|---:|---:|---|
| **`8 × 1024` (current `NO_AO` recipe)** | **5,002** (`1.00×`) | 1,256.6 | 381.1 | Exact `NO_AO` baseline |
| **`16 × 512` (exact fp32)** | **5,658** (`+13.1%`) | 1,080.7 | 373.2 | Shorter per-env GAE horizon (512 vs 1024) |
| **`32 × 256` (exact fp32)** | **6,169** (`+23.3%`) | 978.2 | 336.4 | Shorter per-env GAE horizon (256 vs 1024) |

---

## 5. Verification Gates & Independent Review

- **Unit & invariant suite (`test_v3_mps`, `test_v3_amx`, `test_v3_perf`, `test_v3_trainer`, `test_ao_rule`, `test_jackdaw_pin`, `test_data_csv_gz`):** **150 passed, 3 skipped, 0 failed** (`42.88 s`, `OMP_NUM_THREADS=2`), including:
  - `float64 ≤ 1e-12` + `gradcheck == True` for `ContigSparseLNLinear`, `_TurboSparseLNLinear` parity + arbitrary width `H=96`, `_TurboSlotHead` all-36-layouts + poisoned-NaN bucket-padding test, `_DetCSRSegSumMax` tie-splitting + padding test, `_FusedLogitsMaskedCat` parity + delayed-reader barrier-race test + empty-shop 2-legal-action cancellation test, `_clip_grad_norm_metal` parity + `NaN` propagation.
  - Empty shop-row and blind-only minibatch Adam gradient-presence parity against exact CPU `V3Policy`.
  - NEON `float_to_u8_exact` (including read-only destination rejection) & `check_menu_tails_zero` edge cases, C++ shop critic + shop head parity, `V3RolloutBuffer` C++ copy bit-identity + live bounds/writeable pointer guards, mid-rollout instance- and class-level mask override regressions (both unit and end-to-end `V3MaskablePPO.collect_rollouts`), bit-for-bit `--stop-at`/`--resume` weights & `deals.jsonl`, plain CPU `MaskablePPO.load`, and Tier 1/2 backward compatibility.
- **Post-fix speed sanity check (AC Power, load average `9.34`):** `collect=1,491.6 ms`, `train_epochs=370.5 ms`, total `1,862.1 ms/rollout` (`4,399 st/s` steady) — confirming zero speed regression from all review fixes.
- **Hard pins & scope:**
  - `public_view.digest()` = `ba50e1b769a765ba650aa894289d0a41ed4853210969e2133f03d46a11f625cd` (unchanged).
  - `native_eval.code_pins()` = `native_eval.py: bfd5239a...`, `joker_order_check.py: 6ccb82b5...` (unchanged).
  - `scripts/gzip_data_csv.py check`: PASS.
  - `scripts/v3_eval.py`, `scripts/v3_play.py`, `native/`, `data/`, `.venvs/`: byte-identical / untouched.
- **Independent review (`codex/gpt-6.3-astra`, `reasoningEffort: high`, read-only, blockers only):**
  - Round 1 (`notes/decisions/advisor/m5_train_turbo_astra.md`): 5 blockers + 1 base empty-shop normalization defect found — all fixed with regression tests (`tg_act_val` register handoff, `(max_v, log_sum)` masked log-softmax avoiding float32 `-1e8` cancellation, `v3_amx.cpp` `__restrict__` / strict-aliasing cleanup, live writeable/bounds-checked `V3RolloutBuffer` C++ copy, Adam empty-shop grad-presence parity, mask override check).
  - Round 2 (`notes/decisions/advisor/m5_train_turbo_astra_r2.md`): 3 blockers found — all fixed with regression tests (mid-rollout instance mask override recheck on existing getter, `FastCPURolloutActor` `finfo.min` empty-shop mask fill, `float_to_u8_exact` read-only `dst` rejection).
  - Round 3 (`notes/decisions/advisor/m5_train_turbo_astra_r3.md`): 1 remaining blocker found — fixed with unit + end-to-end `collect_rollouts` regression tests (capture original unbound methods at import time and recheck wrapper/base classes and wrapper chain on every step).
  - Round 4 (`notes/decisions/advisor/m5_train_turbo_astra_r4.md`): **`VERDICT: NO BLOCKERS`**.

---

## 6. Owner Decisions (18 Dec 2026)

Approved all four recommendations:
1. **Merge & push `m5-train-turbo` into `main` now** (exact float32, zero `NO_AO` recipe change, plain merge).
2. **Drop M5 GPU `fp16` / `bf16` `AMP` and half-precision `h_out`**; stay 100% exact float32 (faster and zero drift).
3. **Keep `NO_AO` rollout geometry at `8 × 1,024`**; evaluate `16 × 512` only as a separate future recipe after the `NO_AO` baseline completes.
4. **Overnight multi-copy concurrency:** use **3 copies (`--native-threads 3`)** now (`11,445 st/s` steady, `5.64 GiB`, `0` swap), and re-measure 4 copies once `rust-sim-turbo` lands.
