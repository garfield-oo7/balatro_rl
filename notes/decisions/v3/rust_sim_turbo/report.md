# `rust-sim-turbo`: 8×–10× Faster Bit-Exact V3 Rust Simulation

**Date:** 18 Dec 2026 (SGT)
**Branch:** `rust-sim-turbo` (base `origin/main` `692c4959`)
**Hardware:** Apple M5 Pro MacBook Pro (5 Super + 10 Performance CPU cores, 16-core Metal 4 GPU, 24 GiB unified memory, macOS 27.0.1)
**Target Config (exact V3 `NO_AO`):** `honest_menu=True, discard_menu=True, discard_draws=6, shop_actions=True, obs_version="v3", actions=2304, reward_mode="v3", shop_visit_cap=30, hand_cap=8`

---

## 1. Executive Summary

Starting from unpatched upstream `jackdaw 1.3.0` (`8a26e59a`) + `balatro_native` on `origin/main`, applying the 10 audited `jackdaw-perf` patches (`P1–P10`) plus a new `jackdaw-core` score-only fast-path patch (`P11`, commit `8cd5424` on local branch `turbo-perf`, exported to `notes/decisions/v3/rust_sim_turbo/patches/`) and five levers of zero-allocation / zero-JSON / zero-copy optimization in `balatro_native` achieves:

- **9.98× faster single-thread Rust `NativeEnv`** (`4,358` → **`43,491 steps/s`** with `step_ref` + `mimalloc_v2`; `39,490 steps/s` = **9.06×** on the backward-compatible owned `step()` API).
- **8.01× faster 4-thread Rust `NativeVecEnv(8)`** (`10,116` → **`81,000 steps/s`** with `step_in_place` + `mimalloc_v2`; `72,691 steps/s` = **7.19×** on owned `step()`).
- **8.2×–9.6× faster Python `NativeVecEnv(8, threads=4)` crossing** (`7,617` → **`64,929 steps/s`** drop-in `step()`; **`69,031 steps/s`** with additive `step_compact()`).
- **+70% to +85% faster rollout collection** (`5,114–5,600` → **`9,464–9,540 steps/s`**) and **+18% to +30% faster end-to-end `train_ppo_baseline.py`** (`1,649–1,841` → **`2,144–2,168 steps/s`**) **on top of `perf-4x`** (Metal 4 MPS + C++ AMX), while cutting user CPU burn by **34%** (`16.32s` → `10.78s`) with **zero memory footprint regression** (`3.33 GiB` vs `3.33 GiB`).
- **Bit-for-bit seed identity preserved (0.0 ULP / 0 bit diffs)** across 25,000 real V3 steps (`VERIFY_FINAL = 35929885e4cf0f4fb8223093f23a8f7f3665ae2a8195205957e77c8634c4bafd`), 132/132 `jackdaw` tests, 65/65 `balatro_native` tests, 443/443 Python parity/trainer/eval tests, 8,000-step `step_compact` parity, and 60/60 `v3_eval.py` deals.

---

## 2. Raw Hardware Profile & Amdahl Budget

### Before Optimization (Unpatched `8a26e59a` + `balatro_native`)
Profiled on 5,000 real `NO_AO` V3 steps (`CountingAlloc` + per-callsite `Instant` + macOS `sample`):
- **Total `env.step()`:** `217.35 µs/step` (`4,473 st/s`), **`5,596.3 allocs/step` (`2,264 KB/step`)**.
- After applying the 10 `jackdaw-perf` patches (`P10`) + `-C target-cpu=native`: `103.28 µs/step` (`9,744 st/s`), `2,896.9 allocs/step` (`746 KB/step`), leaving four dominant bottlenecks in `balatro_native`:
  1. `discard_menu_v2` (~45%): cloned full `Game` + serialized JSON `Action::PlayHand` + ran full post-play discard/draw/sort/settle on ~150–200 candidate hands per `SelectingHand` step.
  2. `shop_refs_v3` (~28%): called `game.snapshot()` + `Raw::new(&snap)` (3,653 allocs / 456 KB JSON tree) on every shop/pack step (~33% of steps).
  3. `score_bounds_v2` (~12%): called `Scorer::new_dict` JSON snapshot round-trip whenever a hand card was face down, plus cloned `Game` per combo.
  4. `Obs` + `enumerate_v3` + PyO3 crossing (~15%): allocated/zeroed/freed ~105 KB of `Obs` `Vec<f32>`s per step (triggering macOS `madvise` kernel syscalls and multi-thread allocator contention), 223 `Vec<u32>` allocs/step in `table::enumerate`, and 4-byte-at-a-time `to_ne_bytes()` loops in `py_vec.rs`.

### Step-by-Step Progression (Exact `NO_AO` V3 Config)

| Milestone | 1t `NativeEnv` | vs Base | 4t `NativeVecEnv(8)` | vs Base | `env.step()` µs | Allocs/step | 25k Bit-Exact |
|---|---:|---:|---:|---:|---:|---:|---|
| **Base (`8a26e59a`)** | 4,358 st/s | 1.00× | 10,116 st/s | 1.00× | 217.35 µs | 5,596.3 (2,264 KB) | Reference |
| **+ P10 (`jackdaw-perf` + `target-cpu=native`)** | 9,202 st/s | 2.11× | 19,088 st/s | 1.89× | 103.28 µs | 2,896.9 (746 KB) | EXACT MATCH |
| **+ Lever A** (direct `&game.gs` in `shop.rs`) | 13,177 st/s | 2.95× | 24,033 st/s | 2.20× | 75.79 µs | 1,574.2 (583 KB) | EXACT MATCH |
| **+ Lever B** (`score_play_only`, readonly, `DiscardBatchScorer`) | 22,836 st/s | 5.10× | 41,983 st/s | 3.85× | 43.27 µs | 870.6 (213 KB) | EXACT MATCH |
| **+ Lever B+/C1** (`score_play_with_undo`, `HOOK_MUTATES_SCORE`, `restore_hand_deck_from`) | 32,839 st/s | 7.34× | 58,985 st/s | 5.41× | 30.45 µs | 386.5 (167 KB) | EXACT MATCH |
| **+ Lever C2–C4** (`ScorePlan`, 8B `SmallCombo`, `table_pool`, non-Joker `DISPATCH` fix, `u16` `poker_hands_mask`, `debug_drop_face_down_hand`, cached scorers, inline played-card scoring, `obs_buf` reuse) + **Lever D (`mimalloc_v2`)** | **39,490 st/s** (`step`) / **43,491 st/s** (`step_ref`) | **9.06×** / **9.98×** | **72,691 st/s** (`step`) / **81,000 st/s** (`step_in_place`) | **7.19×** / **8.01×** | **26.14 µs** (owned) / **~22.9 µs** (`step_ref`) | **115.4** (owned) | **EXACT MATCH** |

*(Milestone rows A–C1 from single-session checkpoints; Base, P10, and Final rows from the 3-round interleaved A/B benchmark in Section 4 below.)*

---

## 3. Summary of Implemented Levers

### Lever A — Eliminate `shop_refs_v3` JSON Snapshot (`shop.rs`)
- Read `&game.gs` directly via `fill_row_gs`, `encode_joker_gs`, `encode_consumable_gs`, `encode_playing_card_gs`, and `encode_shop_item_gs`, completely bypassing `game.snapshot()` + `Raw::new(&snap)`.
- Preserves exact `-0.0` normalization (`snap_num`), exact `serde_json::Map` (`BTreeMap`) lexicographic summation order for `ability.extra` tables (via a 16-slot stack sort), and exact `scrub_shop_card` rules.
- Added `shop_refs_v3_into` with exact dirty-prefix clearing (`dirty_base`, `dirty_cards`, `dirty_refs`), reducing non-shop steps (67% of all steps) to zero allocations and zero memsets.
- **Result:** `shop_refs_v3` dropped from ~28% of runtime to `< 0.7%`.

### Lever B & B+ — Score-Only Play Fast Paths in `jackdaw-core` Fork (`P11`) & `bounds.rs`
Packaged as commit `8cd5424` on local `jackdaw` branch `turbo-perf` (on top of the 10 `jackdaw-perf` patches) and exported to `notes/decisions/v3/rust_sim_turbo/patches/0011-perf-core-score-only-play-scoring-ScorePlan-zero-clo.patch`. `#![forbid(unsafe_code)]` is preserved throughout `jackdaw-core` and `jackdaw-env`.
- **`Game::score_play_only` / `evaluate_play_score_only_plan`:** Computes exact `LastScore` (`hand_type`, `chips`, `mult`, `total`, `dollars`, `debuffed`) directly on `&mut Game` without post-play discard, deck draw, hand sort, Glass shatter/destruction, `HOOK_AFTER`, `PermaDebuff`, or `SetChips` queue work. Excludes `The Hook`, `Crimson Heart`, and `The Tooth` (which reduces `gs.dollars` via `Event::Tooth` before scoring), falling back cleanly to `step_in_place`.
- **`ScorePlan` & `Game::score_plan_prepared`:** Precomputes joker/consumable hooks, passive flags (`Four Fingers`, `Shortcut`, `Smeared`, `Splash`), boss flags, and one-time `update_cards()` tally pre-warming once per board across all candidate combos and discard draws.
- **Zero-clone read-only & in-place-undo paths (`score_play_readonly_unchecked`, `score_play_with_plan`, `score_play_with_undo`):**
  - Read-only path scores directly from `&Game` with zero mutations when no jokers, score-affecting consumables, active non-standard bosses, modifiers, Plasma Deck, or Lucky cards are present.
  - Undo path scores in-place with `HOOK_MUTATES_SCORE = 1 << 12` (audited across all `joker/batch_{a..e}.rs`, `mod.rs`, `api.rs`; `Blueprint`/`Brainstorm`/`Unported` receive `HOOK_ALL`) and restores the 5 touched scalar/list fields (`hands_left`, `blind.triggered`, `dollar_buffer`, `rt.state`, `AreaList` hand/play).
  - **Key profile discovery:** Fixed `DISPATCH` in `joker/mod.rs` so non-Joker centers (`Tarot`/`Planet`/`Spectral`) report hook mask `0` instead of `HOOK_ALL` (preventing held consumables from disabling `can_undo_base`), replaced the ~500-byte `Option<PokerHands>` inside `Scoring`/`Ctx` with a 2-byte `u16` bitmask, and inlined played-card scoring when `HOOK_IND_PLAY == 0 && !is_lucky` (eliminating 280-byte `Effect` struct construction and `_platform_memmove`).
- **Fast hand-edit helpers (`debug_set_hand_for_scoring`, `restore_hand_deck_from`, `debug_drop_face_down_hand`):**
  - `debug_set_hand_for_scoring` + `restore_hand_deck_from` swap `Hand`/`Deck` indices across discard rollout draws without materializing the shared CoW card arena.
  - `debug_drop_face_down_hand` eliminates the 456 KB `game.snapshot()` + `edit_dict` + `replace_state` JSON round-trip in `Scorer::new_dict` during face-down boss blinds (`The Wheel`, `The House`, `The Mark`, `The Fish`), cutting `score_bounds_v2` by ~65%.

### Lever C — `balatro_native` Allocation & Hot-Loop Elimination
- **8-byte `SmallCombo(u64)` (`combos.rs`):** Natural `u64` integer ordering equals exact Python lexicographic tuple order (zero `memcmp`), with compact `[u8; 16]` stack buckets (~300 B).
- **Zero-HashMap `menus.rs` & `discard.rs`:** Packed `u64` combo/discard keys replace per-step `HashMap` construction; `NpRng::choice_into` uses stack Floyd sampling for `k <= 16`.
- **Cached scorers & scratchpads inside `NativeEnv` (`native.rs`, `bounds.rs`, `discard.rs`):** Reuses `honest_scorer`, `discard_scratch` (`DiscardBatchScorer` + `keyed_buf`/`deck_buf`/`seed_buf`), `table_pool` (eliminating ~220 `Vec<u32>` allocs/step in `table::enumerate_into`), `ws.scored` `Vec` capacity, and zero-alloc `public::v3_key_into` / `scrub_card_rows_area`.
- **Reusable `obs_buf` (`NativeEnv::step_ref`, `NativeEnv::reset_ref`, `NativeVecEnv::step_in_place`, `NativeVecEnv::reset_in_place`):** Eliminates ~105 KB/step of `Obs` `malloc`/`memset`/`free`/`madvise` churn (especially the 36.9 KB `shop_refs.refs` buffer above macOS's large-malloc threshold) with exact dirty-prefix clearing. All existing `NativeEnv::step()` / `NativeVecEnv::step()` Rust APIs remain 100% backward-compatible.

### Lever D — Hardware / Allocator / PGO Evaluation on M5 Pro
- **`-C target-cpu=native` + `lto="fat"` + `codegen-units=1`:** Enables Apple M5 Pro `aarch64` codegen and hardware ARMv8 SHA-256 intrinsics (`sha2 0.10.9` uses `cpufeatures` + `sha2` target feature automatically).
- **`mimalloc_v2` (`--features python,mimalloc_v2`):** Interleaved A/B measured **+8.1% to +15.6%** higher 4-thread `NativeVecEnv(8)` throughput over macOS `libsystem_malloc`, and passed mixed-process verification alongside `jackdaw._core` (which uses its own allocator).
- **PGO (`-C profile-generate` / `xcrun llvm-profdata merge` / `-C profile-use`):** Built and verified 25k bit-exact, but 3-round interleaved A/B showed **0% to +2% single-thread and −3% to +5% 4-thread (within noise)** because `lto="fat"`, `codegen-units=1`, and explicit fast paths already separate hot/cold code cleanly. **Recommendation: do not add PGO to the build pipeline.**

### Lever E — Zero-Overhead PyO3 Crossing (`py.rs`, `py_vec.rs`)
- Replaced 4-byte-at-a-time `to_ne_bytes()` loops in `py.rs::f32_bytes` and `py_vec.rs::stacked` with bulk native-endian slice `copy_from_slice` (`f32_as_ne_bytes`), and eliminated intermediate `Vec<u8>`/`Vec<bool>` allocations in `bool_bytes` and `action_masks_all`.
- Wired `PyNativeEnv` and `PyNativeVecEnv` `step()` / `reset()` to `step_ref` / `step_in_place` while still returning freshly allocated Python-owned `PyByteArray`s (100% backward-compatible with plan amendment 1).
- Added opt-in **`PyNativeVecEnv::step_compact(actions, menu_len=436)`** and **`reset_compact(seeds, menu_len=436)`**, which export `menu*[:436]` (skipping 81% trailing zeros), pack `shop_refs` as `uint8` (75% smaller), and bundle `action_masks` in the same call.

---

## 4. Honest Interleaved A/B Benchmarks

**Environment check before timing:** `2026-12-18 22:45:18 +08` (SGT), **AC Power** (84–85%, charging), load average `2.91–4.38`, CPU `87.0–87.8% idle`. All builds and benchmarks capped to `≤ 4` CPU cores (`CARGO_BUILD_JOBS=4`, `--native-threads 4`).

### 4.1 Rust Simulator (`25,000` steps × 3 interleaved rounds, exact `NO_AO` V3 config)

| Benchmark | Base (`8a26e59a`) Median [min–max] | P10 (`jackdaw-perf`) Median [min–max] | `rust-sim-turbo` (`step()`) Median [min–max] | `rust-sim-turbo` (`step_ref` + `mimalloc_v2`) Median [min–max] | Speedup vs Base (vs P10) |
|---|---:|---:|---:|---:|---:|
| **`NativeEnv` (1t)** | 4,357.9 [4,186–4,380] st/s | 9,202.3 [9,190–9,210] st/s | 39,489.8 [39,347–39,585] st/s | **43,490.6** [43,422–43,995] st/s | **9.98×** (**4.73×**) |
| **`NativeVecEnv(8, 4t)`** | 10,116.4 [9,985–10,312] st/s | 19,088.2 [18,698–19,163] st/s | 72,691.2 [71,767–74,925] st/s | **80,999.9** [80,419–82,582] st/s | **8.01×** (**4.24×**) |

### 4.2 Python `NativeVecEnv(8, threads=4)` Crossing (`16,000` steps, interleaved)

| Workload | Unpatched `8a26e59a` (`std`) | `rust-sim-turbo` (`std` drop-in) | `rust-sim-turbo` (`step_compact`) |
|---|---:|---:|---:|
| **Pure `NativeVecEnv` crossing (2 rounds, action 0)** | 7,617 st/s (6,989 / 8,244) | **64,929 st/s** (**8.52×**) | **69,031 st/s** (**9.06×**) |
| **Python random-legal loop (3 rounds, incl. `np.flatnonzero` in Python)** | 9,575 st/s [9,408–9,943] | **31,776 st/s** (**3.32×**) | **33,255 st/s** (**3.47×**) |

### 4.3 End-to-End `scripts/train_ppo_baseline.py` (On Top of `perf-4x` Metal 4 MPS + C++ AMX)
Exact V3 `NO_AO` config (`--n-envs 8 --native-threads 4 --torch-threads 2 --n-steps 1024 --batch-size 256 --n-epochs 4 --timesteps 24576`), 2 interleaved rounds wrapped in `/usr/bin/time -l`:

| Metric | Base `8a26e59a` (R1 / R2) | `rust-sim-turbo` (R1 / R2) | Change |
|---|---:|---:|---:|
| **Rollout 1 collection FPS** | 5,114 / 5,600 st/s | **9,464 / 9,540 st/s** | **+70% to +85%** |
| **Rollout 3 steady-state `fps`** | 2,029 / 2,341 st/s | **2,839 / 2,863 st/s** | **+22% to +40%** |
| **Rollout 3 `steps_per_second_window`** | 1,670 / 1,880 st/s | **2,150 / 2,230 st/s** | **+19% to +29%** |
| **Total wall-clock (`done:`, incl. training & save)** | 1,649 / 1,841 st/s (16.86s / 14.97s) | **2,144 / 2,168 st/s** (13.10s / 12.97s) | **+18% to +30%** |
| **User CPU time** | 16.30s / 16.34s | **10.84s / 10.72s** | **−34% CPU burn** |
| **Max RSS (`/usr/bin/time -l`)** | 2.27 / 1.95 GiB | 2.38 / 1.87 GiB | Unchanged |
| **Peak memory footprint (`ri_phys_footprint`)** | 3.33 / 3.32 GiB (`3,576 / 3,569 MB`) | **3.33 / 3.33 GiB** (`3,577 / 3,576 MB`) | **+0.1% (< 4 MB)** |

---

## 5. Verification & Bit-for-Bit Proof

1. **25,000-step paired differential verifier (`verify_base_25k.txt` vs `verify_dedup_25k.txt`):**
   - 542 episodes, 2,552 blinds beaten, max ante 6, phases `[BlindSelect: 3095, SelectingHand: 11454, RoundEval: 2580, Shop: 6252, PackOpening: 1619]`.
   - SHA-256 over **every** obs v3 float32 tensor key (raw IEEE-754 bits), action mask, legal action table, reward bits, done/truncation flags, plus `canon::digest` state hash every 10 steps and at every episode boundary.
   - **Result:** `diff -q` empty, `VERIFY_FINAL = 35929885e4cf0f4fb8223093f23a8f7f3665ae2a8195205957e77c8634c4bafd` (**0 bit diffs across all 25,000 steps**).
2. **`jackdaw-core` + `jackdaw-env` lint & tests:**
   - `cargo fmt --all --check`: PASS.
   - `cargo clippy -p jackdaw-core -p jackdaw-env --all-targets -- -D warnings`: PASS (0 warnings).
   - `cargo test -p jackdaw-core -p jackdaw-env --release`: **132 passed, 0 failed** (73 unit + 6 integration in `jackdaw-core`, 53 in `jackdaw-env`), including new exhaustive parity tests covering `score_play_only`, `score_play_readonly_direct`, `score_play_with_undo`, `score_play_with_plan`, `score_play_only_with_plan`, and `debug_drop_face_down_hand` across 10 diverse joker sets, 17 boss blinds, Plasma Deck, Glass/Stone/Lucky/Gold/Steel cards, Red/Gold seals, Foil/Holo/Polychrome editions, held Tarots/Planets with and without Observatory, and face-down hands.
3. **`balatro_native` Rust tests:** `cargo test --manifest-path native/Cargo.toml --release`: **65 passed, 0 failed** (38 unit + 27 integration/fixture tests).
4. **Python parity, trainer, and eval pytest suite (`PYTHONPATH=<worktree>/native/python`):** **443 passed, 31 skipped, 0 failed** (`test_native_*.py`, `test_v3_trainer.py`, `test_v3_eval.py`, `test_v3_parity.py`, `test_shop09_native.py`, `test_v31_hand_cap.py`), plus mixed `jackdaw._core` + `balatro_native(mimalloc_v2)` safety check PASS.
5. **`step_compact` / `reset_compact` 8,000-step bit-exact parity:** PASS (0 diffs vs `step` / `reset`).
6. **60-deal `v3_eval.py` parity (`V3_SMOKE` deals `1400000..1400059`):** **100% identical** across all 60 game rows in `ckpt/parity_run_s1_V3.jsonl` and `summary.json` (only `module_sha256` and wall-clock `seconds` differed; 0 joker-order self-check mismatches).

---

## 6. Independent Blockers-Only Review (GPT-6.3-Astra)

Full review saved at `notes/decisions/advisor/rust_sim_turbo_astra.md` (`codex/gpt-6.3-astra`, `reasoningEffort: high`, read-only, blockers only). Astra found **3 blockers**, all resolved and covered by new regression tests:

1. **Stale shop buffers after mid-encoding error (`shop.rs::shop_refs_v3_into`):** Marked all three shop buffers (`dirty_base`, `dirty_cards`, `dirty_refs`) dirty before the first fallible write and narrowed to exact written spans only on `Ok(())`. Verified by `tests/V2_public.rs::failed_shop_encode_leaves_no_stale_obs_after_reset` (reproducing Astra's exact corrupt perishable shop joker + `reset(1)` check).
2. **Forced selection in deck (`jackdaw-core` `action.rs`/`scoring.rs` + `bounds.rs`):** Widened forced-card guards in `can_score_play_only` and `score_plan` from `areas.hand()` to all playing areas (`playing_cards()`), and routed `DiscardBatchScorer` through the validated per-draw `Scorer` whenever any playing card carries `forced_selection`. Verified by `jackdaw-core::scoring::tests::forced_selection_in_deck_disables_undo_and_preserves_flag` and `tests/V2_public.rs::forced_selection_in_deck_enforces_bell_validation_in_discard_menu` (reproducing Astra's exact `bl_flint` + `deck[0].forced_selection` check).
3. **Standard stock `8a26e59a` build compatibility (`Cargo.toml`, `bounds.rs`, `py.rs`):** Gated all P11 fork-dependent fast paths behind the opt-in Cargo feature `jackdaw_turbo` (and exposed `JACKDAW_TURBO: bool` in `_native`). Default builds compile cleanly and pass `V2_public` (5/5) and `tests/test_jackdaw_pin.py` (3/3) against stock unpatched `8a26e59a`; turbo builds pass `--features python,pyo3/extension-module,mimalloc_v2,jackdaw_turbo` against the patched fork (`P1–P11`).

Post-fix verification: **133/133 `jackdaw-core`/`jackdaw-env` tests** (`clippy -D warnings`, `fmt --check`), **67/67 `balatro_native` tests** (`--features jackdaw_turbo`), **5/5 `V2_public` + 3/3 `test_jackdaw_pin.py` on stock `8a26e59a`**, and **25,000-step bit-exact match** (`VERIFY_FINAL = 35929885e4cf0f4fb8223093f23a8f7f3665ae2a8195205957e77c8634c4bafd`).

---

## 7. Files & Fork Artifacts

- **Modified `balatro_native` files:** `native/crates/balatro_native/Cargo.toml`, `native/crates/balatro_native/tests/V2_public.rs`, and `native/crates/balatro_native/src/{bounds,combos,discard,honest,menus,native,nprng,public,py,py_vec,shop,table,vector}.rs`.
- **Unchanged (strict boundaries respected):** `scripts/*`, `public_view.py`, `data/*`, `.venvs/*`, `native/fetch_jackdaw.sh` (`JACKDAW_SHA` pin), `native/crates/balatro_native/src/py.rs::JACKDAW_SHA`.
- **`jackdaw` fork patches:**
  - `P1–P10`: already in `notes/decisions/upstream/jackdaw_perf/patches/` (commits `dc8c73a..4eb17fe`).
  - `P11`: `notes/decisions/v3/rust_sim_turbo/patches/0011-perf-core-score-only-play-scoring-ScorePlan-zero-clo.patch` (commit on local `native/third_party/jackdaw` branch `turbo-perf`).
