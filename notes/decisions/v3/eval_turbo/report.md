# Eval-Turbo Technical Report (`scripts/v3_eval.py` & `scripts/v3_play.py`)

- **Date:** 2026-12-18 22:30 SGT
- **Branch / Worktree:** `eval-turbo` (base commit `692c49595c791b951c7dc7bbd4c2615f7d2baf81`)
- **Hardware:** Apple M5 Pro MacBook Pro (5 Super + 10 Performance cores, 15 physical cores, 24 GB unified memory, AC Power)
- **Independent Review:** GPT-6.3-Astra (`codex/gpt-6.3-astra`, high effort, blockers-only) — **Round 3 PASS** ([eval_turbo_astra.md](../../advisor/eval_turbo_astra.md))

---

## 1. Plain-Language Summary

Evaluating a trained Balatro agent (`scripts/v3_eval.py`) plays 1,000 fixed deals per model copy (3,000 games for a 3-copy `V3_DEV` panel; 9,000 games for `V3_CONF`) and records every blind, hand, shop visit, mechanic, and joker-order replay check.

Before changing any code, we profiled 40 real deals (`V3_SMOKE` 1400000–1400039) on the real trained A2 copy `v3_0_short_s1/final.zip` (mean 13.43 blinds beaten, 7/40 wins, 5,403 agent steps). The raw profile uncovered a surprise:

1. **Snapshot JSON decoding was the #1 bottleneck (38.3% of total wall time with `joker_order` on; 47.2% with it off).** Every snapshot serialized by Rust is **~47 KB** of JSON, and **85.3% of every snapshot (40.3 KB)** is `areas.deck` (all 52 deck cards), which no evaluation reader ever reads. On top of that, `native_eval.from_json()` made **7.7 million recursive Python calls** per 20 games checking for non-finite float markers (`{"$f": ...}`) that appeared **0 times** across 5,296 snapshots.
2. **PyTorch `model.predict()` overhead was 20.5%–27.9% of wall time.** Most of that was SB3 wrapper overhead (`obs_to_tensor`, `deepcopy`, `preprocess_obs`, `MaskableCategorical` `logsumexp` over 2,304 actions, computing `action_net` and `slot_head` even during shop phases where they are discarded, and dense `slot_head` over masked slots).
3. **The remaining ~45%–50% of baseline time (and ~80%+ after our Python/inference speedups) lives inside four Rust calls in `balatro_native` (`replay_play_orders`, `snapshot`, `step`, `state_hash`)**, which are owned by the sibling `rust-sim-turbo` thread.

We eliminated the Python, JSON, and inference bottlenecks while preserving **100% mathematically proven, bit-for-bit identical evaluation decisions and outputs** across every deal, weight matrix, batch size, and crash-resume boundary — with **zero edits** to any pinned or unowned file.

---

## 2. Raw Baseline Profile (`692c4959`)

Measured on AC Power, idle machine (`load averages: 2.89 2.67 2.22`, `84–91% idle`), 1 CPU thread (`worker_threads=1`), 40 real deals (`V3_SMOKE` 1400000–1400039, 5,403 steps, 5,296 snapshot decodes):

| Component (40 deals, 1w, steady-state) | `jo=True` (8.78s) | Share | `jo=False` (7.08s) | Share |
|---|---:|---:|---:|---:|
| `native_eval.from_json()` (recursive Python dict walk) | 0.95s | 10.8% | ~0.90s | 12.7% |
| `json.loads()` on 47 KB snapshots (85% unused `areas.deck`) | 0.97s | 11.0% | ~0.92s | 13.0% |
| Rust `NativeEnv.snapshot()` (5,296 calls × 47 KB) | 1.74s | 19.8% | ~1.52s | 21.5% |
| PyTorch `model.predict()` (`B=1` dense SB3 + `V3Policy`) | 1.80s | 20.5% | 1.98s | 27.9% |
| Rust `NativeEnv.step()` (5,403 steps) | 1.28s | 14.6% | 1.39s | 19.6% |
| Rust `NativeEnv.replay_play_orders()` (1,371 PlayHand steps) | 1.48s | 16.9% | 0.00s | 0.0% |
| `state_hash()` + `action_table` + Python wrappers | 0.56s | 6.4% | 0.37s | 5.2% |

Snapshot miss breakdown (5,296 misses in 5,403 steps):
- `2,347` — `v3_play.py` (`shop` and `pack_opening` event/visit recording)
- `1,371` — `joker_order_check.py:279` (post-PlayHand `last_score` self-check; pinned)
- `570` — `v3_eval.py:167` (`MechanicsWrapper._dagger_watch` on every `SelectBlind`)
- `570` — `blind_recorder.py:135` (`_enter` on entering each blind)
- `279` — `joker_order_check.py:266` (pre-PlayHand when not already memoized; pinned)
- `159` — `v3_eval.py:200` (`MechanicsWrapper._count` on `SkipBlind`)

---

## 3. Changes Implemented (Zero Pinned/Unowned Files Touched)

### A. Mathematically Proven Exact-Parity Greedy Inference (`scripts/v3_eval_amx.cpp`, `scripts/v3_eval_amx.py`)
- **On-demand native compilation:** Compiles `scripts/v3_eval_amx.cpp` once per SHA-256 content hash via Apple `clang++ -O3 -mcpu=native -framework Accelerate` into `~/.cache/balatro_rl/v3_eval_amx_<hash>.dylib` (atomic `os.replace`, safe across concurrent workers, zero repo pollution, zero venv edits, graceful fallback on non-macOS hosts).
- **0-ULP canonical actor trunk & shop head:**
  - `policy_net` (`LayerNorm(12439) -> Linear(128) -> SiLU -> Linear(128) -> SiLU`) runs on canonical `B=1` PyTorch CPU using a pre-zeroed `(1, 12439)` buffer after verifying all 5 `menu*[436:2304]` tails are zero (`check_menu_tails_zero`, strict-aliasing-safe float comparison that accepts `-0.0f` and catches `NaN`). This produces the **exact same 128 float32 bits (`0 ULP`)** as `model.predict` for **every possible weight matrix**, including adversarial catastrophic-cancellation matrices.
  - During `shop` / `pack_opening`, `_predict_shop_exact` skips `action_net`, `menu_weights`, and `slot_head` (which `V3Policy` overwrites with `-1e8`) and runs canonical `B=1` PyTorch `shop_context` + `score_rows` directly, with an exact SB3 pre-mask `logsumexp` tie guard that falls back to `model.predict` whenever double-normalization could tie the top two choices.
- **Higham Theorem 3.1 + SB3 pre-mask `logsumexp` guarded C++/AMX non-shop head (`eval_nonshop_exact_amx`):**
  - Runs at `B=1` (strictly batch-size invariant!) using `dot128` / `cblas_sgemv` on legal actions only, plus pre-projected legal-only `slot_head` with Apple Accelerate `vvtanhf` (summing the 64 dot products before adding `s_b2`, matching PyTorch `F.linear`).
  - Simultaneously computes a **weight-and-input-dependent Higham Theorem 3.1 upper bound** `err_bound` covering `action_net`, `menu_weights`, block-wise `slot_head` (including `s_b2` and final addition), and SB3's pre-mask `logsumexp` normalization over **all 2,304 actions (legal + masked)**.
  - Whenever `margin <= 2 * err_bound + 1e-5` (or any non-finite value, 0 legal actions, or near-`-1e8` shift), that single decision falls back to canonical `model.predict(..., deterministic=True)`. On real trained models (`v3_0_short_s1/s2/s3`), this proven-bound fallback fires on only **2.09%** of decisions (`565 / 27,026`).
- **Safe opt-out (`can_use_eval_amx`):** Automatically falls back to `model.predict` if `model.predict` is monkeypatched (preserving tests like `tests/test_v3_play.py`), if `policy` is not exact `V3Policy` (e.g., `V31Policy` falls back cleanly), or if `sell_rule` is present.

### B. Fast Lazy Snapshot Decoder & Action Table (`scripts/v3_eval_amx.cpp`, `scripts/v3_eval_amx.py`)
- **`strip_snapshot_json` (C++):** RFC-8259 streaming byte scanner strips unread snapshot sections (`areas.deck`, `areas.discard`, `areas.hand`, `areas.play`, `rng`, `hands`, `sets`, etc.) in ~4 µs, shrinking JSON passed to `json.loads()` from **~47 KB to ~4 KB (~11× smaller)**, and checks for `'"$f"'` in the same pass.
- **`_LazySnapDict` / `_LazyAreasDict`:** Wraps the fast parsed dict; skips `native_eval.from_json()` whenever `'"$f"'` is absent (`0.95s -> 0.00s`), and transparently parses the full original JSON via `native_eval.from_json(json.loads(raw))` if any stripped key (`areas.deck`, `areas.hand`, `hands`, `rng`, etc.) or full iteration/equality is ever accessed.
- **`_FastFaceGame` + `FastRunFace` + `_LazyActionTable`:** Subclasses `native_eval.RunFace` inside `v3_eval_amx.py` (without touching `scripts/native_eval.py`!), adds a per-env 1-entry `cache.state` memo so multi-game stepping never thrashes `rust_shop_state._memo`, and constructs `FactoredAction` NamedTuples lazily only for the indexed action `a` instead of all ~350 entries per step.

### C. `MechanicsWrapper` Fast Dagger Guard & `v3_play` Integration (`scripts/v3_eval.py`, `scripts/v3_play.py`)
- **`MechanicsWrapper._dagger_watch`:** Before calling `snapshot_of(rw.cache)` on `SelectBlind`, inspects `self._obs["joker"]` and `entity_counts[1]`. When `< 2` jokers are held, or `< 8` face-up jokers contain no `j_ceremonial` (`center_key_id == 100`) and no face-down joker (`kid == 0`), returns `{}` with zero snapshot calls — eliminating **570 / 570 (`100%`)** `SelectBlind` snapshots on the 40-deal profile while falling back conservatively whenever Dagger, a face-down joker, or `>= 8` jokers are present.
- **Process-local model/actor cache (`_load_model_cached`)**: Reuses `(model, AMXEvalActor)` across chunks in the same worker when `MaskablePPO.load` is unpatched.
- **Batched stepping (`--batch-size`, default `1`)**: Supports both `batch_size=1` (default, minimal RAM, sequential checkpoint order) and `--batch-size K` with a single non-overlapping `last_ckpt_t` interval clock so crash-resumed `seconds` are strictly additive.

---

## 4. Verification & Parity Proof

1. **3-Copy 200-Deal Decision-by-Decision Parity (`v3_0_short_s1/s2/s3`, final Astra-PASS code):**
   - `v3_0_short_s1`: 100 deals, `13,908` decisions — `0` raw diffs, `0` guarded diffs (`315` proven-bound fallbacks, `2.26%`)
   - `v3_0_short_s2`: 50 deals, `6,477` decisions — `0` raw diffs, `0` guarded diffs (`116` fallbacks, `1.79%`)
   - `v3_0_short_s3`: 50 deals, `6,641` decisions — `0` raw diffs, `0` guarded diffs (`134` fallbacks, `2.02%`)
   - **Total: 200 real deals, 27,026 decisions, 0 mismatches (100.000% identical).**
   - `V31Policy` (`v3_1_s1/final.zip`): cleanly rejected by `can_use_eval_amx` (falls back to `model.predict` while still benefiting from `FastRunFace` and `_dagger_watch`).
2. **100-Deal End-to-End `results.json` & `summary.json` Parity:**
   - Full comparison of canonical `692c4959` (`ne.make_env` + `model.predict`, `B=1`) vs accelerated multi-worker `v3_eval.play` on 100 real deals (`13,908` steps, `13/100` wins, `13.89` mean blinds): **100% byte-for-byte identical JSON** across every row, event, hand_event, blind, hand, game_end, mech, joker_order, and summary field (excluding wall-clock `seconds`); `ao_check` PASS (0 firings, 0 reorders).
3. **Crash-Resume & Regression Tests (`tests/test_v3_eval_perf.py`):**
   - Verified out-of-order mid-batch checkpoint resume produces byte-for-byte identical `results.json` with zero duplicate lines and non-overlapping `seconds`.
   - Verified all Astra Round 1 & Round 2 adversarial fixtures (policy_net catastrophic cancellation, slot_head cancellation, large `s_b2=16` bias absorption, masked action logit `512` pre-mask `logsumexp` tie, synthetic shop double-normalization tie, `-0.0f` and `NaN` menu tails, zero-legal mask).
   - Full required test suite: **`113 passed, 1 skipped`** (`test_v3_eval.py`, `test_v3_play.py`, `test_v3_eval_perf.py`, `test_ao_rule.py`, `test_jackdaw_pin.py`, `test_native_eval.py`).
   - Note on pre-existing worktree base behavior: `tests/test_noao_smoke_check.py::test_a_smoke_shaped_run_passes` fails in this T3 worktree because `.venvs/py-j130` lives under `~/personal_projects/balatro_rl`, not under the worktree cwd.
4. **Sacred Pins & Cleanliness:**
   - `scripts/gzip_data_csv.py check`: PASS.
   - `native_eval.code_pins()`: unchanged (`native_eval.py`: `bfd5239ab130...`, `joker_order_check.py`: `6ccb82b557da...`).
   - `public_view.digest()`: unchanged (`ba50e1b769a7...`).
   - `git diff 692c4959` on all pinned/unowned files (`native/`, `data/`, `scripts/native_eval.py`, `scripts/joker_order_check.py`, `scripts/public_view.py`, `scripts/ao_check.py`, `scripts/v3_mps.py`, `scripts/v3_amx.*`, `scripts/v3_buffer.py`, `scripts/train_ppo_baseline.py`): **empty**.
5. **Independent Review (GPT-6.3-Astra, high effort, blockers-only):**
   - Round 1 caught 3 real blockers (batch-dependent AMX cancellation, strict-aliasing UB, overlapping resume `seconds`).
   - Round 2 caught 2 subtle numerical corner cases (`slot_head` output bias accumulation order and SB3 pre-mask `logsumexp` over all 2,304 actions).
   - **Round 3 verdict: PASS (0 blockers).**

---

## 5. Benchmarks & Scaling Analysis (M5 Pro, <= 4 Cores Measured)

### Measured Throughput (AC Power, capped <= 4 CPU cores)

| Configuration | Deals | Workers / Chunks | `joker_order` | Wall (s) | E2E (games/s) | Steady-state (games/s) | Notes |
|---|---:|---:|:---:|---:|---:|---:|---|
| Baseline `692c4959` (`1w`) | 40 | 1 / 1 | True | 10.37s | 3.86 | 4.56 | Load 2.9 (`84% idle`) |
| Baseline `692c4959` (`1w`) | 40 | 1 / 1 | False | 7.73s | 5.18 | 5.65 | Load 2.9 (`84% idle`) |
| Baseline `692c4959` (`4w`) | 80 | 4 / 4 | True | 7.24s | 11.05 | ~13.0 | Load 2.9 (`84% idle`) |
| Baseline `692c4959` (`4w`) | 80 | 4 / 4 | False | 5.71s | 14.01 | ~18.0 | Load 2.9 (`84% idle`) |
| **Eval-Turbo (Full-AMX R1)** (`1w`) | 40 | 1 / 1 | True | 6.91s | 5.79 | 6.93 | Load 2.5 (`84% idle`); `predict=0.20s` |
| **Eval-Turbo (Full-AMX R1)** (`1w`) | 40 | 1 / 1 | False | 4.65s | 8.60 | 11.42 | Load 2.5 (`84% idle`) |
| **Eval-Turbo (Full-AMX R1)** (`4w`) | 200 | 4 / 4 | True | 10.40s | 19.23 | 24.63 | Load 2.5 (`84% idle`) |
| **Eval-Turbo (Full-AMX R1)** (`4w`) | 200 | 4 / 4 | False | 6.95s | 28.77 | ~38.0 | Load 2.5 (`84% idle`) |
| **Eval-Turbo (Proven Zero-Drift, shipped)** (`1w`) | 40 | 1 / 1 | True | 9.10s | 4.39 | 5.26 | Load 3.7 (`77% idle`); `predict=1.01s` |
| **Eval-Turbo (Proven Zero-Drift, shipped)** (`1w`) | 40 | 1 / 1 | False | 5.77s | 6.93 | 8.63 | Load 3.7 (`77% idle`) |
| **Eval-Turbo (Proven Zero-Drift, shipped)** (`4w`) | 200 | 4 / 4 | True | 15.05s | 13.29 | 16.19 | Load 3.7 (`77% idle`) |
| **Eval-Turbo (Proven Zero-Drift, shipped)** (`4w`) | 200 | 4 / 4 | False | 10.26s | 19.50 | 25.22 | Load 3.7 (`77% idle`) |

*(Note: during the final Round 3 parity run, sibling threads drove host load to `14.5`, so clean timing comparison should use the idle `load 2.5–3.7` rows above. Under identical idle conditions, the shipped Proven Zero-Drift Hybrid is ~0.6–0.8s slower per 40 deals on `1w` than Full-AMX R1 because `policy_net` and `shop_head` run on 0-ULP canonical PyTorch CPU instead of C++ AMX.)*

### Why Single-Core Speedup Hits the Rust Ceiling (~83% in `balatro_native`)
In our `cProfile` after optimizations (40 deals, `jo=True`):
- **`5.00s` (83.2%)** is inside four Rust methods of `balatro_native` (`replay_play_orders` 1.58s, `snapshot` 1.57s, `step` 1.33s, `state_hash` 0.51s) — owned by `rust-sim-turbo`.
- **`~0.45s` (7.5%)** is JSON decode (`json.loads` 0.13s + C++ stripper) + Python wrappers.
- **`~0.20s` (Full-AMX) / `~0.85–1.0s` (Proven Zero-Drift)** is neural-network inference (down from `1.80–2.06s` baseline).

### Projected Overnight Scaling on M5 Pro (12–15 Cores) + Multiplier with `rust-sim-turbo`
For a 3-copy `V3_DEV` panel (3,000 games) launched with `--workers 12 --chunks 4` (12 parallel workers across the 5 Super + 10 Performance cores, ~10.5–11.5 Super-core equivalents):
- **Baseline `4w` (`10.24–11.05 games/s`):** 3,000 games in **~4.5–4.9 min** (`V3_CONF` 9,000 games in **~14–15 min**).
- **Shipped Proven Zero-Drift (`12w`, before `rust-sim-turbo`):** projected **~55–65 games/s** (`jo=True`) -> 3,000 games in **~46–55 seconds** (**~5.5× faster** than baseline `4w`, **~15× faster** than baseline `1w`), and **~85–100 games/s** with `--no-joker-order` (~30–35 seconds).
- **Once `rust-sim-turbo` lands** (e.g., 5× faster Rust `step`/`snapshot`/`replay_play_orders`), the Python+JSON layer is no longer the bottleneck:
  - Proven Zero-Drift (`12w`) projects to **~170–210 games/s** (~15–18 seconds for 3,000 games).
  - With the opt-in `--fast-amx` flag (implemented below per owner approval on 2026-12-18 22:50 SGT), `12w` after `rust-sim-turbo` projects to **~300–400 games/s** (~8–10 seconds for 3,000 games).

---

## 6. Opt-In `--fast-amx` Full C++ AMX Path (Owner Decision, 2026-12-18 22:59 SGT)

Per the owner's decision ("let's go with this approach and then see what happens"), we kept the Astra Round 3 PASS **Proven Zero-Drift Hybrid** as the default (`fast_amx=False`) and added the explicit opt-in `--fast-amx` flag on `scripts/v3_eval.py` (`fast_amx: bool = False` in `v3_eval.play`, `v3_play.run_job`, and `AMXEvalActor`).

### Implementation (`scripts/v3_eval_amx.cpp`, `scripts/v3_eval_amx.py`)
- **`eval_trunk_fast_amx` (strictly `B=1`, batch-size invariant):** Exploits the zero-tail identity of `LayerNorm(12439) -> Linear(12439, 128) -> SiLU -> Linear(128, 128) -> SiLU` after `check_menu_tails_zero`. Uses a two-pass fp64 mean/variance over the 3,099 active inputs + 9,340 zero tail slots, multiplies only the `128 × 3,099` active matrix via Apple Accelerate `cblas_sgemv` (4× fewer FLOPs than dense `12,439`), adds precomputed `u_tail` / `b1_eff`, and vectorizes `SiLU` via `vvexpf`.
- **`eval_shop_fast_amx` (strictly `B=1`, batch-size invariant):** Runs `key_emb` pooling, `shop_offer` (`cblas_sgemm` + `vvtanhf`), `shop_ctx` (`cblas_sgemv`), and packed `shop_row -> tanh -> shop_mid -> tanh -> shop_out` directly in C++ AMX, with finiteness checks, unpopulated-legal fallback, and SB3 pre-mask `logsumexp` guard across all populated rows.
- **Safety net:** Falls back to canonical CPU `model.predict(..., deterministic=True)` whenever `margin <= max(1e-3, proven_guard)` (preserving the Higham non-shop bound and SB3 pre-mask `logsumexp` guards on top of the `1e-3` trunk/shop margin guard).

### Verification & Head-to-Head Results
- **3-Copy 200-Deal Decision-by-Decision Parity (`v3_0_short_s1/s2/s3`):** `25,843` decisions, **`0` mismatches (`100.000%` identical)**, `563` guarded fallbacks (`2.18%`).
- **200-Deal End-to-End Parity (`Default` vs `--fast-amx`, `v3_0_short_s1`, `4w`, `jo=True`):** `results.json` and `summary.json` are **100% byte-for-byte identical** (excluding `seconds`), `ao_check` PASS.
- **Pure Inference Speedup (`5,403` steps, 40 real deals, 1 core, head-to-head):**
  - Canonical `model.predict()`: `2.415s`
  - Default Proven Zero-Drift Hybrid: `0.755s` (**`3.20×` faster** than canonical)
  - Opt-in `--fast-amx`: `0.364s` (**`6.63×` faster** than canonical, **`2.07×` faster** than Default Hybrid)
- **End-to-End Head-to-Head (`v3_0_short_s1`, host load `5.8–8.3` during sibling runs, `ao_check` PASS on all):**
  - `4w jo=True` (`n=200`): Default `8.17 g/s e2e` (`10.10` steady) vs `--fast-amx` **`10.56 g/s e2e` (`13.27` steady, `+31%` steady-state even before `rust-sim-turbo`)**.
  - `4w jo=False` (`n=200`): Default `12.09 g/s e2e` (`15.59` steady) vs `--fast-amx` **`13.51 g/s e2e` (`17.30` steady)**.
- **Test suite & pins:** `115 passed, 1 skipped` (`test_v3_eval_perf.py`, `test_v3_eval.py`, `test_v3_play.py`, `test_ao_rule.py`, `test_jackdaw_pin.py`, `test_native_eval.py`); `gzip_data_csv.py check` PASS; `native_eval.code_pins()` and `public_view.digest()` unchanged.

---

## 7. Combined Results After `rust-sim-turbo` Merged to `main` (`23de550f`, 2026-12-18 23:16 SGT)

Merged `main` (`23de550f`, containing both `m5-train-turbo` and `rust-sim-turbo` on jackdaw `02635fb9`) into `eval-turbo` with zero conflicts. Post-merge profiling also surfaced and eliminated 1,140 redundant 47 KB JSON expansions per 40 deals caused by `bool(d.get("areas"))` in `blind_recorder.board` falling through to `_LazyAreasDict.__len__()` (fixed via `__bool__` on `_LazyAreasDict` and `_LazySnapDict`).

### Apples-to-Apples Throughput (`v3_0_short_s1`, AC Power, idle load `2.4–2.9`, capped `<= 4` cores)

| Mode | Original Baseline `692c4959` | `main` (`rust-sim-turbo` only) | `rust-sim-turbo` + `eval-turbo` Default | `rust-sim-turbo` + `eval-turbo --fast-amx` | Total Speedup vs. `692c4959` |
|---|---:|---:|---:|---:|---:|
| **`1w`, `jo=True` (`n=40`, steady / e2e)** | 4.56 / 3.86 g/s | 5.72 / 4.96 g/s | **9.50 / 7.47 g/s** (`1.66×` over `main`) | **13.12 / 9.70 g/s** (`2.29×` over `main`) | **2.88×** steady / **2.51×** e2e |
| **`1w`, `jo=False` (`n=40`, steady / e2e)** | 5.65 / 5.18 g/s | 8.02 / 6.64 g/s | **18.08 / 12.19 g/s** (`2.25×` over `main`) | **23.95 / 14.54 g/s** (`2.99×` over `main`) | **4.24×** steady / **2.81×** e2e |
| **`4w`, `jo=True` (`n=200`, steady / e2e)** | ~13.0 / 11.05 g/s | 19.73 / 16.38 g/s | **34.59 / 25.81 g/s** (`1.75×` over `main`) | **44.17 / 31.09 g/s** (`2.24×` over `main`) | **3.40×** steady / **2.81×** e2e |
| **`4w`, `jo=False` (`n=200`, steady / e2e)** | ~18.0 / 14.01 g/s | 25.33 / 20.37 g/s | **52.29 / 37.23 g/s** (`2.06×` over `main`) | **81.31 / 50.12 g/s** (`3.21×` over `main`) | **4.52×** steady / **3.58×** e2e |

### 3-Way 200-Deal Parity & Post-Combined Profile (`40` deals, `1w`, `--fast-amx`, `jo=True`)
- **200-deal 3-way parity (`main` vs `eval-turbo Default` vs `eval-turbo --fast-amx`):** `results.json` and `summary.json` are **100% byte-for-byte identical** across all three (`ao_check` PASS on every run).
- **Where the remaining `3.363s` / 40 deals goes (`jo=True`, down from `8.78s` at `692c4959`):**
  - Rust `replay_play_orders`: `1.029s` (**30.6%**) — joker-order check only (`0.00s` when `--no-joker-order`)
  - Rust `snapshot` (4,726 calls): `0.696s` (**20.7%**)
  - `--fast-amx` neural inference (5,403 steps): `0.359s` (**10.7%**, down from `1.80s` baseline)
  - Rust `state_hash` (1,371 calls): `0.254s` (**7.6%**)
  - Rust `step` (5,403 steps): `0.185s` (**5.5%**, **6.9× faster** than baseline `1.28s`!)
  - Python `json.raw_decode` (4,728 calls): `0.106s` (**3.2%**, down from `1.92s` `json.loads` + `from_json` — **18× faster**!)
- **Projected M5 Pro 12-worker overnight panel times (`--workers 12 --chunks 4`):**
  - **Baseline `4w` (`10.24–11.05 g/s`):** 3,000-game `V3_DEV` in **~4.5–4.9 min** (`V3_CONF` 9,000 games in **~14–15 min**).
  - **`rust-sim-turbo` + `eval-turbo` Default (`12w`):** ~90–95 g/s (`jo=True`) → `V3_DEV` in **~32 s** (**~8.8× faster** than baseline `4w`); ~135–145 g/s (`jo=False`) → **~21 s**.
  - **`rust-sim-turbo` + `eval-turbo --fast-amx` (`12w`):** ~115–120 g/s (`jo=True`) → `V3_DEV` in **~25 s** (**~11× faster** than baseline `4w`, `V3_CONF` 9,000 games in **~75 s**!); ~210–225 g/s (`jo=False`) → **~14 s** (**~20× faster** than baseline `4w`!).
