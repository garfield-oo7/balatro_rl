# M5 Pro 4×–5× Training Performance Investigation & Metal 4 Hybrid Implementation (18 Dec 2026)

Target machine: single-user **Apple M5 Pro MacBook Pro (`Mac17,9`, macOS 27.0.1)** — 15 physical CPU cores (**5 Super cores** with 128 KiB L1d / 16 MiB L2 + **10 Performance cores** with 8 MiB L2), **16-core Apple GPU (Metal 4)**, **24 GiB unified memory**, `.venvs/py-j130` (`torch 2.14.1`, `sb3 2.9.0`, `sb3-contrib 2.9.0`, `balatro_native` on jackdaw 1.3.0 `8a26e59a`), AC power (`90%`, `pmset -g batt`).

Baseline: `origin/main` (`d89fea8e`, Package A + B) running the exact `NO_AO` recipe (`V3Policy`, obs v3, 2,304 actions, `n_envs=8`, `n_steps=1024`, `batch_size=2048`, `n_epochs=5`, `--torch-threads 2 --native-threads 3`).

---

## 1. Raw Profile & Amdahl / Roofline Breakdown (`d89fea8e`)

Instrumented 3 rollouts (`24,576` steps) in `23.09s` (`1,064 steps/s` raw; `956–1,028 steps/s` in full `train_ppo_baseline.py` with callbacks/checkpoints):

| Phase | Time / 3 rollouts | Time / rollout (8,192 steps) | Share | Primary limiter |
|---|---:|---:|---:|---|
| **`train()` (5 epochs × 4 × 2,048)** | **14.53s** | **4,843 ms** | **62.9%** | 2-thread CPU `tanh` (10.4%), `pm` 5-step gather (4.7%), 12,439-wide actor trunk where 9,340 cols are always 0, `(B, 2304, 5)` menu bias, double `logsumexp` in `MaskableCategorical` |
| **`collect_rollouts()` `policy.forward` (`B=8`)** | **5.00s** | **1,667 ms** | **21.7%** | Slow dense `(B_h, 436, 200)` `slot_term` (9.7%), 12,439-wide actor trunk, double `logsumexp` + `multinomial` over 2,304 actions |
| **`collect_rollouts()` Rust `NativeVecEnv.step`** | **2.72s** | **908 ms** | **11.8%** | Pure simulator (`9,022 steps/s` at `nt=3`); scales to `~14,000–20,000 steps/s` at `nt=8..12` |
| **Python glue + `buf.add` + `action_masks`** | **0.84s** | **280 ms** | **3.6%** | `V3RolloutBuffer.add` per-step scans + `step_wait` info dict conversion |

**Model & simulator ceiling facts:**
- `V3Policy` has `2,157,188` parameters (`8.23 MiB`): `1,592,192` (`74%`) live in `policy_net.1` (`Linear(12439, 128)`), where `5 × 1,868 = 9,340` inputs (`menu*[436:2304]`) are identically zero by jackdaw's action-table rule.
- Hand-play decisions are `70.5%` of steps (`~1,440–1,580` per `2,048` minibatch, mean `401.8` valid slots).
- Pure `NativeVecEnv` ceiling (`bench_env_ceiling.py`, argmax-mask stress): `5,773 st/s` (`n_envs=8, nt=3`) → `9,173 st/s` (`n_envs=8, nt=8`, `11,817` raw Rust) → `16,776 st/s` (`n_envs=32, nt=12`, `20,056` raw Rust). The 16-core M5 Pro GPU sat at **0% utilization** on `main`.

---

## 2. Empirical Prototype Frontier (All Levers Measured)

### 2.1 Exact Float32, Exact `NO_AO` Recipe (Zero Recipe / Precision / Digest Changes)

| Tier / Architecture | 1-Copy steps/s (vs `main`) | 3-Copy Aggregate steps/s (vs `main` ~2,140) | Wall time for 3 × 30M steps | 3-Copy Peak RSS | Thermal | Needs C++ compile? |
|---|---:|---:|---:|---:|---|---|
| **Baseline (`main` `d89fea8e`, CPU Package A+B)** | **956–1,028** (`1.00×`) | **~2,140** (`714–750`/copy, `1.00×`) | ~11.7 h (2 nights) | 3.4–3.6 GiB | Nominal | No |
| **Tier 1 (Built & Verified): Zero-C++ Metal 4 + Hybrid MPS (`scripts/v3_mps.py`)** | **2,528** (`nt=3`, `2.64×`) / **2,714** (`nt=8`, **`2.84×`**, steady `2,753`) | **6,279** train / **6,454** steady (`nt=3`, `2,151`/copy, **`3.0×`**) | **~3.9 h** (<½ of 1 night) | **3.76 GiB** | Nominal | **No** (uses PyTorch `torch.mps.compile_shader` + macOS `Accelerate` `vvtanhf`) |
| **Tier 2a (Prototyped): Tier 1 + C++ AMX Rollout (`std1x8`)** | **3,597** (`nt=8`, `3.50×`) | **8,846** (`nt=4` staggered, `2,949`/copy, **`4.13×`**) | **~2.8 h** (<⅓ of 1 night) | 5.45 GiB | Nominal | Yes (`clang++ -O3 -mcpu=native`) |
| **Tier 2b (Prototyped): Tier 1 + C++ AMX Rollout + `2×4` Pipelining (`pipe2x4`)** | **4,033** (`nt=8`, `3.92×`; ~4,250 w/ `Adam(fused=True)`, **`4.1×`**) | **9,398** (`nt=4` staggered, `3,133`/copy, **`4.39×`**; **6,678** unstaggered sustained 81s) | **~2.5–2.7 h** (<⅓ of 1 night) | 3.62–5.24 GiB | Nominal → Fair (sustained 81s) | Yes (`clang++ -O3 -mcpu=native`) |

**Key kernel measurements:**
- **Fused Metal 4 `slot_head` (`PooledMetalSlotHead`, fwd + bwd):** `67.6 ms/rollout` on synthetic all-layout batch (`34.7×` faster than CPU `2,349 ms`; `128.6 ms/rollout` on real 91%-8-card hands, `18.3×` faster than CPU). Fixed-capacity scratch pool eliminated `~388 ms/rollout` of `MPSAllocator` variable-`N` misses.
- **Fused Metal 4 masked categorical (`MetalMaskedCat`, fwd + bwd):** `12.5 ms/rollout` vs `57.7 ms` PyTorch `log_softmax` and `169.2 ms` `MaskableCategorical` (`13.5×` faster; `grad_logits max_diff = 5.82e-11`).
- **Deterministic zero-alloc Metal 4 embedding backward (`det_emb8_bwd`) + CSR segment sum (`csr_seg_sum_fwd`):** `3.6 ms/rollout` vs `87.8 ms` `F.one_hot` (`24.5×` faster), making the entire MPS GPU update **100% bit-for-bit deterministic** across `--stop-at` + `--resume`.
- **MPS `Adam(fused=True)`:** Supported natively on M5 Pro PyTorch 2.14.1 (`62.6 ms` vs `90.1 ms` `foreach=True`), bringing full 5-epoch exact float32 `train()` down to **`829 ms/rollout` (`5.84×` faster than CPU `4,843 ms`)**.
- **Apple Accelerate `vForce vvtanhf` (1 CPU thread):** `2.72 ms` vs `10.22 ms` single-thread `torch.tanh_` (`3.75×` faster, `5.96e-8` = 1 ULP).
- **1-copy sequential vs 3-copy concurrent (settled by experiment):** Staggered 3-copy concurrent (`0.6s` offset so CPU `collect` and GPU `train` overlap across copies) delivers **`2.3×–2.5×` higher total campaign throughput** than running 3 copies back-to-back (`6,454` vs `2,753` on Tier 1; `9,398` vs `4,033` on Tier 2b), while using only `3.8–5.2 GiB` of `24 GiB` RAM.

### 2.2 Beyond-Exact-Math Frontier (Prototyped & Measured Only — NOT Built into Production)

| Candidate Lever | Measured Effect | Numerical / RL Tradeoff | Recommendation |
|---|---|---|---|
| **Fast Padé `[3/2]` `tanh` in Metal** | Saves `9.8 ms/rollout` (`< 0.5%` end-to-end) | `h max_diff = 3.08e-2`, `out max_diff = 5.27e-2` | **Reject** (negligible speedup, large error) |
| **AMP `bf16` / `fp16` on MPS trunk+critic** (slot head & cat stay fp32) | `~504–519 ms` vs `~780 ms` GPU fwd+bwd (`~10–13%` end-to-end) | `fp16`: `v_diff=2.6e-3`, `lp_diff=6.2e-4`, `grad_cos=0.999865`; `bf16`: `v_diff=2.5e-2`, `grad_cos=0.999671` | **Skip for now** (small gain vs exact fp32; revisit only if >5× needed) |
| **`n_envs=16 × n_steps=512` (same 8,192 rollout)** | 1-copy jumps `3,129 → 4,001 st/s` (`+28%`, exact fp32) | Shorter per-env rollout horizon (`512` vs `1024`), slightly changes GAE bootstrap frequency | Optional future recipe experiment (needs owner approval + parity check) |
| **`n_envs=32 × n_steps=256` (same 8,192 rollout)** | 1-copy jumps `3,129 → 4,307 st/s` (`+38%`, exact fp32) | Shorter per-env horizon (`256` vs `1024`) | Optional future recipe experiment |
| **`n_epochs=4` or `3` / `batch_size=4096`** | GPU `train()` drops `968 → 728 / 608 / 508 ms/rollout` (`+12%–25%` end-to-end) | Directly changes PPO update count per sample | **Keep `NO_AO` fixed** (`batch=2048, epochs=5`) for clean baseline comparability |

---

## 3. Production Interleaved A/B Results (Tier 1 — Zero-C++ Metal 4 Hybrid, `scripts/train_ppo_baseline.py`)

Measured 18 Dec 2026 (17:02 SGT, AC Power `90%`, `thermal=Nominal`) in 3 alternating triples (`Base CPU nt=3`, `After MPS nt=3`, `After MPS nt=8`) at `32,768` steps (4 rollouts, exact `NO_AO` recipe), plus 3-copy side-by-side at `49,152` steps/copy (6 rollouts, staggered `0.6s`). Peak RSS from `/usr/bin/time -l` (`ru_maxrss / 1024^2`).

| Configuration | Run 0 (`train` / `steady`) | Run 1 (`train` / `steady`) | Run 2 (`train` / `steady`) | Median `train` (vs Base) | Median `steady` (vs Base) | Peak RSS (median) |
|---|---|---|---|---:|---:|---:|
| **Base (`main` `d89fea8e`, CPU `nt=3`)** | 972 / 971 | 956 / 965 | 896 / 896 | **956 st/s** (`1.00×`) | **965 st/s** (`1.00×`) | **1,100.8 MiB (1.07 GiB)** |
| **After (Tier 1 MPS Hybrid, `nt=3`, exact `NO_AO` CLI)** | 2,519 / 2,573 | 2,528 / 2,553 | 2,556 / 2,583 | **2,528 st/s** (**`2.64×`**) | **2,573 st/s** (**`2.67×`**) | **1,702.2 MiB (1.66 GiB)** |
| **After (Tier 1 MPS Hybrid, `nt=8`)** | 2,418 / 2,600 | 2,714 / 2,753 | 2,864 / 2,933 | **2,714 st/s** (**`2.84×`**) | **2,753 st/s** (**`2.85×`**) | **1,706.6 MiB (1.67 GiB)** |

**3-Copy Side-by-Side (`scripts/train_ppo_baseline.py`, 49,152 steps/copy, staggered `0.6s`):**
- **`nt=3` (exact `NO_AO` CLI):** `s1=2,214`, `s2=2,047`, `s3=2,018` → **Aggregate `6,279 st/s` train / `6,454 st/s` steady (`2,151`/copy, `~3.0×` vs `main` `2,140`)**, Total Peak RSS **`3.76 GiB`** (`1,237–1,323 MiB`/copy), `Nominal` thermal.
- **`nt=4`:** `s1=2,075`, `s2=2,053`, `s3=2,056` → **Aggregate `6,184 st/s` train / `6,190 st/s` steady (`2,063`/copy)**, Total Peak RSS **`4.01 GiB`**, `Nominal` thermal.

---

## 4. Verification Gates & Independent Review (Final Code)

- **Unit & regression suite (`tests/test_v3_mps.py`, `test_v3_perf.py`, `test_v3_trainer.py`, `test_ao_rule.py`, `test_jackdaw_pin.py`, `test_data_csv_gz.py`, `test_v3_eval.py`, `test_v3_play.py`):** **205 passed, 3 skipped, 0 failed** (`tests/test_v3_mps.py`: 16/16 passed in 6.60s, including `float64 ≤ 1e-12` + `gradcheck == True` for `ContigSparseLNLinear`, all-36-layout `PooledMetalSlotHead` parity, `MetalMaskedCat` fwd+bwd parity, real-state `FastCPURolloutActor` parity, full PPO minibatch parity, bit-for-bit identical `--stop-at` + `--resume` weights and `deals.jsonl`, pre-perf-4x CPU resume compatibility, and all 6 Astra Round 1 + Round 2 regression tests).
- **Full `pytest`:** `1,141 passed, 18 pre-existing failures` on `d89fea8e` (`0` new failures).
- **Evaluation byte-identity & AO gate:** 10-game `V3_SMOKE` evaluation via `scripts/v3_eval.py` with `BALATRO_MPS_HYBRID=0` vs `1` produced **100% identical** game outcomes across every field (only wall-clock `seconds` differed); `scripts/ao_check.py` returned **PASS** (`V3: firings 0, reorder events 0, scripted games 0`).
- **Post-fix speed sanity (`nt=3`, 24,576 steps):** `2,622 st/s` overall / `2,530 st/s` steady (zero regression from review fixes).
- **Supervisor dry-run (`notes/decisions/v3/noao_baseline/dryrun.sh`):** **DRYRUN PASS** (all 17 scenarios).
- **Hard invariants:**
  - `public_view.digest()` = `ba50e1b769a765ba650aa894289d0a41ed4853210969e2133f03d46a11f625cd` (unchanged).
  - `native_eval.code_pins()` = `native_eval.py: bfd5239a...`, `joker_order_check.py: 6ccb82b5...` (unchanged).
  - `scripts/gzip_data_csv.py check`: PASS.
  - Zero edits to `.venvs/`, `native/`, `data/`, `public_view.V2_SOURCES`, `scripts/native_eval.py`, `scripts/v3_eval.py`, `scripts/joker_order_check.py`.
- **Independent review (`codex/gpt-6.3-astra`, `reasoningEffort: high`, read-only, blockers only):**
  - Round 1 (`notes/decisions/advisor/perf_4x_diff_astra.md`): 4 blockers found (Metal `tg_red` WAR race, menu-widening mirror retirement, arbitrary actor depth, hybrid resume CPU fallback) → all 4 fixed.
  - Round 2 (`notes/decisions/advisor/perf_4x_diff_astra_r2.md`): 2 recovery edge-case blockers found (reload reactivating retired MPS mirror; ineligible `--net-arch` recording `mps_hybrid=True` in manifest) → both fixed.
  - Round 3 (`notes/decisions/advisor/perf_4x_diff_astra_r3.md`): **NO BLOCKERS.**

---

## 5. Tier 2 Production Build (C++ Apple Accelerate AMX 1×8) & Unified-Memory Anatomy

Following owner approval (18 Dec 2026), Tier 2 was implemented in `scripts/v3_amx.cpp`, `scripts/v3_amx.py`, `scripts/v3_buffer.py`, `scripts/train_ppo_baseline.py`, and `tests/test_v3_amx.py`.

### 5.1 Why Production Tier 2 Uses `1×8` AMX (and Dropped `2×4` Pipelining)
Head-to-head production benchmarks on `scripts/train_ppo_baseline.py` (18 Dec 2026, Battery Power `46–49%`, exact `NO_AO` recipe) showed `1×8` AMX (`v3_amx.AMXRolloutActor` + zero-allocation C++ `float_to_u8_exact` in `V3RolloutBuffer.add`) **strictly beat `2×4` pipelining in every single configuration** while using up to `1.04 GiB` less unified memory and zero extra env-splitting complexity:

| Production Configuration (`scripts/train_ppo_baseline.py`, Battery 46–49%) | 1-Copy steady (vs Base) | 3-Copy Agg steady (vs Base 3c) | 1-Copy RSS / Footprint | 3-Copy RSS / Footprint |
|---|---:|---:|---:|---:|
| **Baseline (`main` `d89fea8e`, CPU `nt=3`)** | 735 st/s (`1.00×`) | 1,534 st/s (`1.00×`) | 1.03 / 0.96 GiB | 3.30 / 3.20 GiB |
| **Tier 1 (Zero-C++ Metal 4 MPS, `nt=3`)** | 2,060 st/s (`2.80×`) | 4,720 st/s (`3.08×`) | 1.64 / 2.64 GiB | 3.92 / 7.87 GiB |
| **Tier 2 Winner (Metal 4 + C++ AMX `1×8`, `nt=3`)** | **2,700 st/s (`3.67×`)** | **5,100 st/s (`3.32×`)** | **1.64 / 2.63 GiB** | **3.77 / 8.83 GiB** |
| **Tier 2 Winner (Metal 4 + C++ AMX `1×8`, `nt=8` / `nt=4`)** | **2,930 st/s (`3.99×`)** | **5,410 st/s (`3.53×`)** | **1.65 / 2.65 GiB** | **4.06 / 9.83 GiB** |
| *Discarded:* Tier 2b (`pipe2x4`, `nt=8` / `nt=4`) | 2,670 st/s (`3.63×`) | 4,990 st/s (`3.25×`) | 1.65 / 2.64 GiB | 4.13 / 9.86 GiB |

### 5.2 Exact Unified-Memory Breakdown (Per Copy on 24 GiB M5 Pro)
Measured live via macOS `proc_pid_rusage` (`ri_phys_footprint`), `/usr/bin/time -l`, and `torch.mps.{current,driver}_allocated_memory()`:
- **CPU baseline (`~0.96 GiB`):** Python + PyTorch + 8 Rust envs (`163 MiB`), `V3RolloutBuffer` (`328 MiB`: `shop_base` 126, `shop_refs` 72, `shop_cards` 15, 5×`menu*` 68, `global` 7.3, `v3` 5.8, masks+scalars 18.3), `V3Policy` weights + CPU Adam (`25 MiB`), plus temporary activation buffers.
- **Tier 1 GPU additions (`+1.67 GiB` true unified footprint → `2.63 GiB`/copy):** MPS policy + fused Adam mirror (`25 MiB`), fixed Metal `_SlotScratch` (`227 MiB`), transient per-rollout GPU cache (`237 MiB`, freed after each `train()`), and PyTorch's reusable MPS Metal driver heap (`~1,143 MiB`). Steady across rollouts with zero memory leak (`mps_alloc = 264 MiB` after both rollout 1 and rollout 2).
- **Tier 2 C++ AMX addition:** only **`+7.7 MiB`** (pre-packed contiguous weights + small scratch buffers). Total 3-copy concurrent unified footprint is **`8.83–9.83 GiB` out of `24 GiB`** (`14–15 GiB` free headroom).

### 5.3 Tier 2 Verification & Independent Review
- **Tests:** `tests/test_v3_amx.py` (**12/12 passed**, incl. nonzero randomized `slot_head`/`shop_out`/`menu_weights` parity `max_v=9.54e-7, max_lp=1.43e-6`, `B=24` chunking, negative card features, `float_to_u8_exact` shape-mismatch & OOB guards, architecture fallbacks, bit-for-bit `--stop-at`/`--resume`, Tier 1 backward compat). Full v3 + invariant suite: **216 passed, 3 skipped, 0 failed**.
- **Pins:** `public_view.digest()` = `ba50e1b769a765ba650aa894289d0a41ed4853210969e2133f03d46a11f625cd` (unchanged); `native_eval.code_pins()` unchanged; `gzip_data_csv.py check` PASS.
- **Independent review (`codex/gpt-6.3-astra`, `reasoningEffort: high`, read-only, blockers only):** `notes/decisions/advisor/perf_4x_tier2_astra.md` — **NO BLOCKERS.**
