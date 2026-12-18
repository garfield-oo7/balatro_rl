# `rollout-turbo` Performance Engineering Report

**Branch:** `rollout-turbo` (base `origin/main` @ `9c6f40b4`)  
**Machine:** MacBook Pro (Apple M5 Pro, 15 cores, 24 GiB unified memory, AC Power)  
**Target Recipe:** Exact `NO_AO` v3 recipe (`--policy v3 --native --discard-menu --shop-actions --obs-version v3 --actions 2304 --n-envs 8 --n-steps 1024 --batch-size 2048 --n-epochs 5 --norm-reward --torch-threads 2 --native-threads 3`, no scripted play anywhere)  
**Pinned `jackdaw-core` SHA:** `02635fb9654c23359ad422b77a8da5937c4f622d` (**unchanged — no repin needed**)

---

## Executive Summary (Plain Language)

Every training update runs two phases back to back:
1. **Rollout collection (`collect_rollouts`)** — play 8 games in parallel for 1,024 steps each (`8,192` steps total) using the current neural network (`AMXRolloutActor`) and the Rust game simulator (`balatro_native`), recording everything into `V3RolloutBuffer`.
2. **Policy learning (`train_epochs`)** — update the neural network weights on the GPU (MPS), owned by sibling thread `mps-train-turbo-2`.

On `origin/main` (`9c6f40b4`), rollout collection took **`592–698 ms/rollout`** (62% of total training time), while GPU learning took **`~355 ms/rollout`**.

`rollout-turbo` cuts rollout collection by **~2.9×–3.0× (`592.5 → 201.5 ms` on cold Pair 1; `652.1 → 224.0 ms` median across 5 interleaved pairs; `194.6 ms` steady-state on clean single-copy)** while preserving **0.0 ULP bit-for-bit identical** trajectories, buffer tensors, reward-normalization statistics, `deals.jsonl`, and `--stop-at`/`--resume` weights across 32,768+ real steps:

| Metric (`NO_AO`, 8 envs × 1,024 steps = 8,192 steps/rollout) | `origin/main` (`9c6f40b4`) | `rollout-turbo` | Speedup / Delta |
| --- | ---: | ---: | ---: |
| Single-copy `collect_rollouts` (5-pair A/B median, `nt=3, tt=2`) | `652.1 ms` | **`224.0 ms`** | **`2.91×`** (mean pair ratio **`2.89×`**) |
| Single-copy `collect_rollouts` (Pair 1 / clean low-load, `nt=3, tt=2`) | `592.5 ms` | **`194.6–201.5 ms`** | **`2.94×–3.07×`** (`-391 ms/rollout`) |
| Longer-survival rollout (`menu_w_init=12.0`, 6,063 shop/pack steps) | `524.8 ms` | **`186.6 ms`** | **`2.81×`** (`0.0 ULP` exact) |
| Single-copy steady-state `st/s` (unmodified MPS `train_epochs`) | `7,935` (Pair 1: `8,608`) | **`13,612`** (Pair 1: **`14,707`**) | **`1.72×`** (`+6,099 st/s` on Pair 1) |
| 3-copy concurrent (`nt=2, tt=2`) aggregate steady-state `st/s` | `15,004` (`1,020.7 ms` collect) | **`24,409`** (`349.2 ms` collect) | **`1.63×`** total / **`2.92×`** rollout |
| 4-copy concurrent (`nt=2, tt=2`) aggregate steady-state `st/s` | `18,074` (`1,088.0 ms` collect) | **`26,630`** (`463.6 ms` collect) | **`1.47×`** total / **`2.35×`** rollout |
| Peak unified memory per copy (`ri_lifetime_max_phys_footprint`) | `1,947 MiB` (single) / `1,966 MiB` (3-copy) | **`1,941 MiB`** / **`1,965 MiB`** | **`-6 MiB`** (`1.90–1.92 GiB`, lower than baseline) |
| Swap delta (`3-copy` / `4-copy` turbo run) | `0 MiB` / `+860 MiB` (base) | **`0 MiB`** / **`-24 MiB`** | Zero additional swap |

Combined with sibling `mps-train-turbo-2` (`356 ms → <160 ms`), projected single-copy throughput reaches **`~22,700 st/s`** (`8,192 / (0.201 + 0.160)`), a **`~2.6×`** end-to-end training speedup.

---

## 1. Raw Baseline Profile (Where Time Actually Went on `9c6f40b4`)

Profiling real `train_ppo_baseline.py` `NO_AO` trajectories (`nt=3, tt=2`, ~860–925 resets/rollout) with live wall-clock hooks, Rust `Instant`, and macOS `sample` revealed:

| Phase (`origin/main` `9c6f40b4`, `nt=3, tt=2`) | ms/rollout | Share | Root Cause |
| --- | ---: | ---: | --- |
| `rust._vec.step` (legacy `step()`) | `255.5 ms` | `43.2%` | ~102 ms serial PyO3 `PyByteArray` (~1.2 GB/rollout) + ~153 ms parallel Rust |
| `AMXRolloutActor.forward_rollout_np` | `160.4 ms` | `27.1%` | 36.6 ms Python obs packing/checks/`th.rand` + 124.7 ms C++ (`slot_head` `vvtanhf` + GCD) |
| `V3RolloutBuffer.add` + `check_menu_tails_zero` | `72.9 ms` | `12.3%` | Copying full 2,304-wide obs into compact 436-wide / uint8 buffer slabs + tail scan |
| `NativeVecEnv` Python glue + `RecordingNativeVecEnv` | `39.3 ms` | `6.7%` | Unpacking 17 dict bytearrays, per-step `deals.jsonl` writes |
| `FastVecNormalize` | `17.8 ms` | `3.0%` | Per-step Python NumPy reward normalization + `RunningMeanStd` update |
| `crash_capture.native_pre` | `16.6 ms` | `2.8%` | 8,192 JSON wrapper-state serializations per rollout on the happy path |
| Masks, callbacks, loop, terminal value | `28.6 ms` | `4.8%` | Per-step mask queries and Python loop bookkeeping |
| **Total `collect_rollouts`** | **`591.1 ms`** | **`100%`** | |

### Two Critical Hardware-Profile Discoveries (Why Guessing Would Have Failed)
1. **Why we did NOT need a `jackdaw-core` P12 `reset()` repin:** Direct `Instant` timing inside `NativeEnv` showed all **925 episode `reset()` calls took only `6.98 ms` single-threaded (`7.5 µs/reset`, `~2.3 ms` at `nt=3`)**. Over **99.7%** of Rust step time was inside `SelectingHand` (`340.2 ms`) and `BlindSelect` (`59.8 ms`). Template-cloning `Game` on `reset()` would have saved `< 2 ms` at the cost of a `jackdaw-core` fork repin, so we deliberately left `JACKDAW_SHA` untouched.
2. **Two hidden slow paths found by macOS `sample` inside `balatro_native`:**
   - **Shared `Arc<Vec<Card>>` card-overlay trap (`card_at_slow` / `card_slot_mut_slow`):** `NativeEnv`'s cached `Scorer` and `DiscardScratch` retained cloned `Game` instances holding references to the live game's `Arc<Vec<Card>>`. Because `Arc::strong_count > 1`, `jackdaw-core` could not flush its card-overlay buffer and hit `card_at_slow` / `card_slot_mut_slow` on every live step. Releasing those `Arc`s at the end of `augment_v2_in_place` immediately cut single-thread Rust time by ~16%.
   - **Held skip tags (`gs.tags`) disabling `score_play_with_plan` (>2× Rust speedup!):** Early PPO skips blinds on ~11.6% of steps, leaving a skip tag in `game.gs.tags`. Because `jackdaw-core`'s `score_plan()` checks `self.gs.tags.is_empty()`, every single discard-menu trial (`DiscardBatchScorer::best_low_v2`, ~1,000+ calls/step) fell back to full `Game::step_in_place` + `settle` + `draw_card_event` (506/1,379 samples = 37% of all Rust CPU time!). Auditing every `.tags` reference in `jackdaw-core` confirmed no tag ever affects `PlayHand` `LastScore`. Clearing `gs.tags` on scoring-only scratch boards (and temporarily swapping/restoring `game.gs.tags` via `std::mem::take` in `score_bounds_v2_direct_mut`) cut pure `step_compact_into` in **half** (`329.0 → 159.6 ms` at `nt=1`; `160.8 → 74.2 ms` at `nt=3`) with **zero `jackdaw-core` changes** and **0.0 ULP exactness**.

---

## 2. Engineering Levers Built & Per-Lever Speedup

### Lever 1 — Zero-Copy `step_compact_into` + Direct-Slab AMX + C++ `vecnorm_step_reward`
- **Rust (`py_vec.rs`, `native.rs`, `env.rs`, `table.rs`, `obscompat.rs`):** Added `RolloutBufferBinding` (`bind_rollout_buffer`, `copy_current_into`, `step_compact_into`) that validates writable C-contiguous NumPy buffers once and writes compact 436-wide `menu*`, exact `uint8` `shop_refs`, `action_masks`, entity/global tensors, `rewards`, and `dones` directly into `V3RolloutBuffer` row `pos` with the GIL released. Tracks per-slot `shop_slot_dirty` atomics to skip ~223 MB/rollout of redundant zero-fills on non-shop steps. Allocates Python `info` dicts only on terminal/truncation/non-empty steps.
- **C++ (`v3_amx.cpp`, `v3_amx.py`):** Added `rollout_forward_amx_from_slabs` reading directly from `V3RolloutBuffer` slabs and exact float64 `vecnorm_step_reward` (using NumPy's exact binary pairwise summation `pairwise_sum_f64` and `no_fma_mul`/`no_fma_div` so Apple Clang `-ffp-contract=fast` matches SB3 `RunningMeanStd` to 0.0 ULP).
- **Python (`v3_buffer.py`):** Wired the zero-copy rollout loop with per-step `_is_unmodified()` mid-rollout mask-override guards, batched `th.rand((n_rollout_steps, n_envs))` with exact RNG restore on fallback/early stop, buffered `deals.jsonl` writes, and on-error `crash_capture`.
- **Result:** `collect_rollouts` dropped **`580.0 → 392.5 ms/rollout`** (`-187.5 ms`).

### Lever 2 — Persistent `AMXPool` + L1-Resident `slot_head` + Fused Pack/LayerNorm
- **C++ (`v3_amx.cpp`):** Replaced per-step Grand Central Dispatch overhead with a persistent spinning `AMXPool` (2 MB worker stacks, defaults to 2 threads via `BALATRO_AMX_THREADS`, parks cleanly on condvar during GPU training). Compressed `s_lay_proj` (`36×436×64` = 4 MB) to L1-resident `10×64` `s_lay_bias` (2.5 KB), deduplicated 5-card `pm` max across Play and Discard halves, fused slab packing into the LayerNorm `pool_for` barrier (removing `vf_flat_buf` double-copy), and kept small-batch (`B <= 4`) masked sampling serial to avoid barrier overhead.
- **Result:** `AMX` forward dropped from `160.4 ms` (with Python glue) to **`112–138 ms`** pure C++.

### Lever 3 — Rust Step & Scoring Turbo (No `jackdaw-core` Repin)
- **3a (`bounds.rs`, `discard.rs`, `engine.rs`, `env.rs`, `native.rs`):** Released cached `Arc<Vec<Card>>` handles via `empty_areas()` after each step and added `step_live_in_place` so live steps run on the zero-overlay fast path.
- **3b (`types.rs`, `table.rs`, `bounds.rs`, `native.rs`):** Replaced heap-allocated `Vec<u32>` action card lists with inline `TableCards::Inline([u32; 5], u8)` + static precomputed hand-combo tables, added zero-clone `score_bounds_v2_direct_mut` via `score_play_with_plan`, and cleared `gs.tags` on scoring-only scratch boards (`Scorer`, `DiscardBatchScorer`) + temporary `std::mem::take` swap/restore on `score_bounds_v2_direct_mut`.
- **Result on pure `step_compact_into` (1,024 steps × 8 envs):**

| Rust `threads` (`nt`) | Lever 1 | + Lever 3a (`Arc` release) | + Lever 3b (`TableCards` + direct score + `gs.tags` fix) | Total Rust Reduction |
| ---: | ---: | ---: | ---: | ---: |
| `nt = 1` | `410.9 ms` | `344.7 ms` | **`159.6 ms`** | **`2.57×`** |
| `nt = 2` | `253.7 ms` | `209.5 ms` | **`96.1 ms`** | **`2.64×`** |
| `nt = 3` | `210.0 ms` | `171.0 ms` | **`74.2 ms`** | **`2.83×`** |
| `nt = 4` | `196.6 ms` | `169.0 ms` | **`67.3 ms`** | **`2.92×`** |

### Lever 4 — Half-Batch Ping-Pong Pipeline (`A = envs 0..4`, `B = envs 4..8`)
- **Why:** Even with `Rust = 74 ms` and `AMX = 140 ms`, running them sequentially hits a `~242 ms` floor. Because `B = 4 + 4` is **0.0 ULP bit-exact** to `B = 8` on Apple Accelerate, we overlap **AMX on one disjoint half** with **asynchronous Rust stepping on the other disjoint half**:
  - **Rust (`pool.rs`, `vector.rs`, `py_vec.rs`):** Added `Pool::start_bg` / `Pool::finish_bg` reusing `NativeVecEnv`'s **existing** `nt - 1` background worker threads (**zero extra threads spawned**!), plus `start_step_compact_range` / `finish_step_compact_range` with `Py<PyRolloutBinding>` keepalive and strict in-flight guards. If AMX finishes before Rust, the main thread helps drain any remaining envs inside `finish_bg()`.
  - **Python (`v3_buffer.py`):** Step `t` overlaps `Rust(t, 0..4)` with `AMX(t, 4..8)`, then overlaps `Rust(t, 4..8)` with read-only speculative inference `AMX(t+1, 0..4)` into tiny 64-byte scratch arrays — **zero speculative Rust steps and zero speculative buffer writes** if `callback.on_step()` returns `False` (`--stop-at`) or `stack_unmodified()` becomes `False`.
  - **Core budget:** `nt=3, amx=2` uses **2 Rust workers + 2 AMX threads = 4 cores total (`≤ 4` cores/run)**; `nt=2, amx=2` uses **1 Rust worker + 2 AMX threads = 3 cores/copy** (`3 × 4 = 12 ≤ 15` cores across 4 concurrent copies).
- **Result:** Micro-profiling confirmed ~85% of Rust step latency is hidden (`finish_step_compact_range` wait totals only `14.4 ms` across all 1,024 steps), bringing clean `collect_rollouts` down to **`194.6 ms`** (median `224.0 ms` across 5 warm back-to-back A/B pairs; `201.5 ms` on Pair 1).

---

## 3. Independent Verification & Parity Gates

### Bit-Exact (`0.0 ULP`) Parity vs `origin/main` (`9c6f40b4`)
All three 32,768-step (4-rollout) paired verifiers passed with **identical SHA-256 hashes (0.0 ULP)** on all 17 `V3RolloutBuffer` observation tensors, `actions`, `rewards`, `episode_starts`, `values`, `log_probs`, `advantages`, `returns`, `action_masks`, `FastVecNormalize` running stats (`mean`, `var`, `count`), `deals.jsonl`, and `final.zip` weights:
1. **Standard `NO_AO` (32,768 steps, 4 PPO updates, 3,500 deals):** `PASS [0.0 ULP]`
2. **`--stop-at` / `--resume` split at 16,384 steps vs uninterrupted `9c6f40b4` (32,768 steps):** `PASS [0.0 ULP]`
3. **Longer-survival `menu_w_init=12.0` (32,768 steps, 2,011 episodes, 6,063 shop/pack steps):** `PASS [0.0 ULP]` (`collect_rollouts`: `524.8 → 186.6 ms`, `2.81×` faster)

### Automated Test Suites
- `cargo test --manifest-path native/Cargo.toml --features jackdaw_turbo`: **all passed** (63 tests, 1 ignored)
- `cargo test --manifest-path native/Cargo.toml` (default features): **all passed** (63 tests, 1 ignored)
- `pytest`: `tests/test_v3_amx.py` (19 passed, including 3 new `rollout-turbo` unit/regression tests), `tests/test_v3_perf.py`, `tests/test_v3_trainer.py`, `tests/test_native_*.py`, `tests/test_jackdaw_pin.py`: **all passed**
- `scripts/gzip_data_csv.py check`: **passed**
- `tests/test_noao_smoke_check.py`: expected pin-mismatch failure only on `PIN_DIGEST` because editing `native/crates/balatro_native/src/*.rs` changes `public_view.digest()` from `ba50e1b7...` to **`64cabfd48d1777cd4f3517ca5464fc3ed852110324bbe5b90d292d6ffa8eda06`** (flagging for owner decision).

---

## 4. Interleaved A/B & Concurrent Scaling Benchmarks

Measured on AC Power (`90%; AC attached`), `train_ppo_baseline.py` exact `NO_AO` CLI, `49,152` steps (6 rollouts; steady-state = rollouts 2–6), raw JSON saved at `notes/decisions/v3/rollout_turbo/bench_results.json`.

### 5-Pair Interleaved Single-Copy A/B (`nt=3, tt=2`, `≤ 4` cores/run)

| Pair (Order) | Base `collect` | Turbo `collect` | Rollout Speedup | Base `train` | Turbo `train` | Base `ss st/s` | Turbo `ss st/s` | Peak `ri_phys_footprint` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Pair 1 (`base→turbo`) | `592.5 ms` | **`201.5 ms`** | **`2.94×`** | `354.5 ms` | `355.5 ms` | `8,608` | **`14,707`** (`1.71×`) | `1,947 → 1,939 MiB` |
| Pair 2 (`turbo→base`) | `652.1 ms` | **`218.0 ms`** | **`2.99×`** | `393.3 ms` | `359.8 ms` | `7,935` | **`14,157`** (`1.78×`) | `1,948 → 1,942 MiB` |
| Pair 3 (`base→turbo`) | `671.0 ms` | **`232.2 ms`** | **`2.89×`** | `371.6 ms` | `378.3 ms` | `7,871` | **`13,612`** (`1.73×`) | `1,952 → 1,942 MiB` |
| Pair 4 (`turbo→base`) | `612.4 ms` | **`224.0 ms`** | **`2.73×`** | `371.3 ms` | `398.0 ms` | `8,328` | **`13,102`** (`1.57×`) | `1,947 → 1,941 MiB` |
| Pair 5 (`base→turbo`) | `697.6 ms` | **`239.2 ms`** | **`2.92×`** | `401.9 ms` | `421.5 ms` | `7,265` | **`12,124`** (`1.67×`) | `1,945 → 1,942 MiB` |
| **Median** | **`652.1 ms`** | **`224.0 ms`** | **`2.91×`** | `371.6 ms` | `378.3 ms` | **`7,935`** | **`13,612`** (**`1.72×`**) | **`1,947 → 1,941 MiB`** |

*(Note: Both `base` and `turbo` warmed gradually across the 10 back-to-back runs, keeping the paired rollout ratio steady at `2.73×–2.99×`.)*

### 3-Copy & 4-Copy Concurrent Scaling (`nt=2, tt=2`, 49,152 steps/copy)

| Config | Variant | Agg. Steady-State `st/s` | Agg. Wall `st/s` | Median Copy `collect` | Median Copy `train` | Max Copy `ri_phys_footprint` | Swap Delta |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **3-copy (`nt=2`)** | `origin/main` | `15,004` | `11,538` | `1,020.7 ms` | `641.9 ms` | `1,965.7 MiB` | `0 MiB` (`3,126 → 3,126 M`) |
| **3-copy (`nt=2`)** | **`rollout-turbo`** | **`24,409`** (**`1.63×`**) | **`17,073`** (**`1.48×`**) | **`349.2 ms`** (**`2.92×`**) | `657.4 ms` | **`1,964.5 MiB`** | **`0 MiB`** (`3,126 → 3,126 M`) |
| **4-copy (`nt=2`)** | `origin/main` | `18,074` | `13,462` | `1,088.0 ms` | `734.9 ms` | `1,971.9 MiB` | `+860 MiB` (`3,126 → 3,986 M`) |
| **4-copy (`nt=2`)** | **`rollout-turbo`** | **`26,630`** (**`1.47×`**) | **`16,488`** (**`1.22×`**) | **`463.6 ms`** (**`2.35×`**) | `794.9 ms` | **`1,976.6 MiB`** | **`-24 MiB`** (`3,986 → 3,962 M`) |

*Recommendation for 24 GiB MacBook:* Run **3 concurrent copies (`nt=2`)** (`0 MiB` swap growth, highest wall throughput at `17,073 st/s` before `mps-train-turbo-2` lands; 4 copies triggers OS swap pressure on 24 GiB unified memory).

---

## 5. Independent Review (GPT-6.3-Astra, High Effort, Blockers-Only)

Full review report: `notes/decisions/advisor/rollout_turbo_astra.md`.

GPT-6.3-Astra performed a read-only, high-effort blockers-only audit of the full diff (confirming zero edits to forbidden files) and flagged **8 concrete blockers** covering buffer lifetime, concurrency, interrupt cleanup, shop-dirty invalidation, numerical parity, and crash attribution. **All 8 were fixed and locked down with regression tests (`tests/test_v3_amx.py::test_astra_blocker_regressions`):**

1. **Dangling slab pointers (`py_vec.rs`)**: `PyRolloutBinding` now pins the live `PyBuffer`/`PyUntypedBuffer` exports (`HeldBuffer`) until drop so resizable buffers (`bytearray`, `ndarray.resize`) cannot reallocate while bound (`BufferError` enforced).
2. **Concurrent/overlapping writes to one binding (`py_vec.rs`)**: `bind_rollout_buffer` rejects overlapping destination buffers across all 20 slabs (`ValueError`), and `BindingWriteGuard` (`AtomicBool` RAII) enforces single-writer exclusivity across `copy_current_into`, `step_compact_into`, and `start_step_compact_range`..`finish_step_compact_range` (including unwind).
3. **Concurrent `AMXPool` submissions (`v3_amx.cpp`)**: Added `submit_mu_` (RAII `SubmitLock`) around `AMXPool::run` so concurrent Python threads calling separate `AMXRolloutActor` instances cannot race while the GIL is released.
4. **`KeyboardInterrupt` racing Rust writers (`v3_buffer.py`)**: Upgraded inner overlapped-AMX cleanup blocks to `except BaseException:` plus an outer `range_in_flight` guard in `finally` so interrupts always join Rust workers before touching shared buffers.
5. **Stale shop rows after temporary mask override / legacy rollout (`v3_buffer.py`)**: Called `binding.mark_all_dirty()` before every legacy rollout or fallback path so `shop_slot_dirty` is never stale when a cached binding is reused.
6. **Truncation reward rounding (`v3_buffer.py`)**: Matched legacy `rollout_buffer.rewards[t, ei] += self.gamma * terminal_value` directly (exact float32 tensor arithmetic instead of Python `float(terminal_value)`).
7. **`VecNormalize` reduction order outside `n_envs=8` (`v3_buffer.py`)**: Restricted C++ `vecnorm_step_reward` to verified exact NumPy pairwise batch sizes (`n_envs in (1, 2, 8)`), falling back to SB3's exact Python update for any other `n_envs` (verified 0.0 ULP on `n_envs=5`).
8. **Crash capture culprit misidentification (`py_vec.rs`, `v3_buffer.py`)**: Captured pre-step `(episode_count, step_count, phase)` in Rust before each env step (zero happy-path allocation) and exposed `vec.last_step_pre()` restricted to the attempted range on failure.

**Post-fix verification:**
- Warning-free release build + `cargo test` (`jackdaw_turbo`): all passed.
- `pytest tests/test_v3_amx.py` (20 passed, including all 8 Astra blocker regressions) + `tests/test_v3_perf.py`, `tests/test_v3_trainer.py`, `tests/test_native_*.py`, `tests/test_jackdaw_pin.py`, `scripts/gzip_data_csv.py check`: all passed.
- Final 32,768-step paired verifier vs `origin/main` (`9c6f40b4`): **0.0 ULP exact match** across all 4 rollouts, `deals.jsonl`, and trained weights, with **`605.4 → 195.0 ms/rollout` (`3.10×` faster)** steady-state rollout time.

