# Deep Scoring & Discard Engine Redesign (`perf-jackdaw-fast-scorer`)

This experiment accelerates the Rust simulator (`balatro_native`) and its `jackdaw-core` scoring engine on the M5 Pro while preserving **0.0 ULP bit-exact gameplay, observation, mask, and same-mode training-loss parity** against `main` (`77565a0b`) and the `perf-detour-astra-blitz` base (`98edb120`, referred to as `r0`). Specifically, the default exact tier (`p3_exact`) matches both `main` and `r0_exact` bit-for-bit (`336/336` identical `train/loss` floats for `main == r0_exact` and `336/336` for `r0_exact == p3_exact`), while the opt-in B1+B2 tier (`p3_b1b2`) matches the same-mode `r0_b1b2` control bit-for-bit (`336/336` identical `train/loss` floats; B1+B2's bounded-ULP `tanh` intentionally differs from FP32 `main`, matching `8/336` floats against `main`, as documented in `notes/decisions/v3/perf_detour/results.md`). It makes no claim about win rate and adds no scripted play anywhere.

## Executive Summary & Headline Numbers

After the Metal/AMX waves on `perf-detour-astra-blitz` (`r0`), 100M-policy rollout collection was bottlenecked by the Rust simulator (`175.5 ms` Rust vs `118.1 ms` AMX actor on 3 copies; `Rust_wait = 52–59 ms/rollout`), with **70–75% of all Rust CPU time** spent scoring hypothetical plays for the discard menu and honest score bounds.

A three-pillar redesign (`MiniCard` + `u16` bitmask hand evaluation, a per-step compiled zero-mutation `FastScorer` covering **148/150** Balatro jokers, and an algorithmic discard engine with step-wide memoization, boxed done events, and dirty-span slab copies) cut pure Rust 100M 3-thread replay by **2.99×** (`87.71 ms → 29.37 ms`, **`278,970 st/s`**, 0.0 ULP bit-exact across 18/18 slabs). On 3-copy 100M end-to-end training:
- **Batch A exact (`p3_exact`, bit-exact `train/loss` vs `main` and `r0_exact`):** `50,927 st/s` (`main`) / `64,011 st/s` (`r0_exact`) → **`75,397 st/s`** (`+48.34%` vs `main`, `+17.84%` vs `r0_exact`).
- **Opt-in Batch A+B1+B2 (`p3_b1b2`, bit-exact `train/loss` vs `r0_b1b2`):** `66,977 st/s` (`r0_b1b2`) → **`77,805 st/s`** at default threads (`nt=3, amx=2`, `+16.11%` vs `r0_b1b2`, `+53.01%` vs `main`) and **`79,686 st/s`** at `nt=2, amx=2`—freeing one native CPU thread per copy.

| Milestone | Pure Rust 100M 3t (ms / st/s) | 100M 1-Copy Exact (st/s) | 100M 1-Copy B1+B2 (st/s) | 100M 3-Copy Exact (st/s) | 100M 3-Copy B1+B2 (st/s) | Step-0 3-Copy B1+B2 (st/s) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `main` (`77565a0b`) | 87.71 ms / 93.4k | 22,321 | — | 50,927 | — | 50,731* |
| `r0` (`98edb120`, same-compiler) | 87.64 ms / 93.5k | 27,002 | 28,273 | 64,011 | 66,977 | 69,964 |
| Pillar 1 (`MiniCard` + bitmask + B3+ undo) | 81.36 ms / 100.7k | 27,749 | — | 66,634 | — | — |
| Pillar 2 (+ Compiled `FastScorer`, 148/150 jokers) | 36.59 ms / 223.9k | 31,791 | — | 75,670 | 80,275† | — |
| **Pillar 3 (+ Memo, Box, Dirty-Span, Keep-Prefix)** | **29.37 ms / 279.0k (`2.99×`)** | **32,105** | **34,240 (`+53.4%`)** | **75,397 (`+48.3%`)** | **77,805 (`+53.0%`)** | **70,934 (`+40.4%`)** |
| **Pillar 3 (`nt=2, amx=2` thread check)** | — | — | — | — | **79,686 (`+1.09%` vs `nt=3,amx=2`)** | — |

*\*`main` (`77565a0b`) has no B1/B2 flags; Step-0 3-copy `main` baseline is `50,731 st/s`.*
*†Pillar 2 3-copy B1+B2 ran in a standalone 2-arm screen (`r0_b1b2` `67,347` vs `p2_b1b2` `80,275`, `+19.20%`); Pillar 3's `77,805` (`+16.11%` vs `r0_b1b2` `66,977`) is from the full 40-block 5-arm matrix, and `78,829` (`nt=3,amx=2`) / `79,686` (`nt=2,amx=2`) is from the dedicated 3-copy thread-split check.*

![Before and after performance comparison across Pillars 1–3](perf_comparison.png)

---

## 1. Phase 1 Empirical 100M Forensics & Pillar 2 Post-Redesign Profile

### 1.1 Real 100M Workload Forensics (81,920 Steps)

Before touching any Rust code, we collected **10 full rollouts (`81,920` steps, `622` episodes, `201` wins = `32.3%`)** from the real 100M checkpoint (`v3_noao100m_s1/final.zip`) and profiled every trial play evaluation (`score_bounds_v2` + `compute_discard_menu_v2_cached`):

- **Trial volume:** `2,031,652` total trial plays (`24.8/step`, `71.7/SelectingHand`): **`92.93%` (`1,887,948`)** came from `compute_discard_menu_v2_cached` (`16,725` drawn steps; mean `3.80` matched keep sets × `6` draws = `22.81` draws/step × `4.95` combos/draw = **`112.9` trials/drawn step**, p95=`186`, max=`276`), and **`7.07%` (`143,704`)** from `score_bounds_v2`.
- **Why raw top-K joker compilation fails—and how generic opcodes solve it:**
  - `137` distinct jokers appeared, and **`69.2%` of trials held `5–9` jokers simultaneously** (`5`: `49.8%`, `6`: `16.4%`, `7`: `2.6%`, `8–9`: `0.43%` via Negative editions—forcing inline buffers of **16**, never 5 or 8). Because a fast scorer must cover *every* active joker on the board, compiling an arbitrary top-50 list covers only **`50.4%`** of trials.
  - Auditing all `137` jokers showed **`92` collapse into 5 trivial generic opcodes**: `41` pure scoring `NOOP`s (edition only), `31` constant-per-step `CONST_MAIN` bonuses (`+C / +M / *X`, including `#1 j_banner` `23.2%`, `#3 j_blue_joker` `21.3%`, `#4 j_abstract` `20.8%`, `#5 j_green_joker` `19.1%`, `#6 j_swashbuckler` `18.5%`, `#8 j_misprint` `14.1%`, `#11 j_throwback` `10.7%`, `#14 j_ramen` `8.6%`), `15` `HANDTYPE` shared rules (`j_jolly..j_tribe`), and `5` `EVAL_FLAG` booleans (`Four Fingers`, `Shortcut`, `Smeared`, `Splash`, `Pareidolia`).
  - Only **`45` custom + copy jokers** remained in the entire 81,920-step trace (`j_supernova` `21.6%`, `j_raised_fist` `16.6%`, `j_card_sharp` `11.6%`, `j_smiley` `7.2%`, `j_odd_todd` `7.1%`, `j_even_steven` `6.3%`, `j_shoot_the_moon` `5.8%`, `j_seeing_double` `5.7%`, `j_half` `5.0%`, `j_hanging_chad` `4.6%`, etc.), and `17` of those (`IND_PLAY`) collapse into 3 parameterized opcodes (`SuitBonus`, `RankMaskBonus`, `FaceBonus`). Compiling the generic base + top 32 custom jokers reaches **`95.06%`** all-active-joker trial coverage; compiling all 45 reaches **`100.00%`**.
- **Modifiers & fallback triggers:**
  - Playing cards were `>98.5%` plain `c_base` (`m_stone` `0.98%`, `m_gold` `0.37%`, `m_lucky` `0.17%`, `m_mult` `0.08%`, `m_glass` `0.02%`, `m_steel` `0.01%` [`0.11%` w/ deck], `m_wild` `0.01%`; card editions `0.06%`; Red seal `0.14%`), while **debuffed hand cards occurred in `13.45%`** of trials and **joker editions were pervasive** (`holo` `34.5%`, `polychrome` `31.6%`, `foil` `26.9%`, `negative` `23.0%`). Hand size was `<=8` in `99.73%` (max `11`). `Blueprint` (`0.51%`, max depth 1) and `Brainstorm` (`1.10%`) never co-occurred; `Observatory`/scoring consumables were `0.00%`.
  - On stock `02635fb9`, **`54.0%` of trials fell out of `score_play_with_plan`**: `45.67%` cloned on reversible scaling jokers/bosses (`j_green_joker`, `j_misprint`, `j_runner`, `j_square`, `j_trousers`, `j_ride_the_bus`, `bl_mouth`, `bl_arm`, `bl_eye`), `4.72%` cloned on mostly no-op card generators (`j_superposition`, `j_8_ball`, `j_seance`, `j_vagabond`, `j_dna`), and `3.64%` (`73,954` trials, ~7% of all Rust CPU) hit full `Game::step_in_place` solely from `bl_tooth` (`32.5k`), `bl_final_heart` (`25.7k`), and `bl_final_bell` (`15.7k`).
- **Discard overlap:** Keying a per-step cache by `(ordered_played_sort_ids, held_hand_sig)` (packing `Raised Fist`, `Shoot the Moon`, `Baron`, `Blackboard`, `Mime`, and `Steel` into a 64-bit signature) and seeding from `score_bounds_v2` proved eligible on **`97.08%`** of discard trials and eliminated **`37.16%`** of all 1.89M discard trial plays at **0.0 ULP**. (`s >= 3 * need` saturation early-exit only fired on `1.20%` of draws / `0.91%` of trials and was not needed.)

### 1.2 Pillar 2 Post-Redesign Profile (Why Pillar 3 Targeted Exact Bottlenecks)

Sampling Pillar 2 (`36.6 ms` 3t, `67.7 ms` 1t) on `inputs_100m.json` showed scoring+discard had shrunk **4.8×** (`61.5 ms → 12.8 ms` 3t), flipping 100M collection from Rust-bound (`Rust_wait = 52–59 ms`) to AMX-bound (`Rust_wait = 4.3 ms` 1c / `7.3 ms` 3c) and surfacing two major non-scoring hotspots inside `balatro_native`:

1. **`FastDoneEvent` by-value `memmove` (`~8.7%` of 1t Rust, `176` `_platform_memmove` samples):** `Option<FastDoneEvent>` embedded `Option<Obs>` (`~4.5 KB` by value), forcing `step_one_compact_into` and `NativeVecEnv::map` to copy **36 KB/step** across 8 envs just to return `None`.
2. **`write_env_into_binding` (`12.1%` of 3t Rust):** unconditionally copied `5 × 436 × 4 B = 8.7 KB/env` of all-zero `menu*` slabs on `65.4%` non-`SelectingHand` steps.
3. **Remaining discard-menu overhead (`34.8%` of 3t Rust):** `score_trial_prechecked` (`~16%`), `structural_combos_mini_plain_into` (`6.7%`), duplicate `CompiledBoard` compile between `score_bounds_v2` and discard (`2.8%`), `public_pool_sort_ids_into` (`2.7%`), `keep_sets` heap allocs (`2.3%`), `state_seed_v2_area` (`2.2%`), and `compute_honest_menus` scanning ~220 Discard rows (`2.5%`).

Sampling Pillar 3 (`29.4 ms` 3t) confirmed the exact impact: **Scoring+Discard** fell from `61.5 ms` (`r0`) → `12.8 ms` (P2) → **`9.8 ms`** (P3, **6.3× reduction**), and **Binding + `FastDoneEvent` copy** fell from `7.2 ms` (P2) → **`2.1 ms`** (P3, **3.4× reduction**), leaving live `Game::step_in_place` (`8.0 ms`, `27.1%`) and `enumerate`/`encode`/`v3`/misc (`9.5 ms`, `32.3%`) intact.

---

## 2. Three-Pillar Architecture Summary

All hot-path code lives in `native/crates/balatro_native/src/fast_scorer.rs` (plus wiring in `bounds.rs`, `discard.rs`, `menus.rs`, `public.rs`, `native.rs`, `py_vec.rs`, `vector.rs`) and a clean, minimal `jackdaw-core` patch saved at `notes/decisions/v3/perf_jackdaw/jackdaw_fast_scorer.patch` (`971` lines over `02635fb9`):

- **Pillar 1 — Zero-Mutation `MiniCard` & `u16` Bitmask Hand Evaluation:**
  - 32-byte `Copy` `MiniCard` (`MAX_INLINE_HAND = 16`, `MAX_INLINE_JOKERS = 16`, zero heap) storing rank, suit, precomputed plain/smeared `flush_suits_pair`, enhancement, edition/seal, flags (debuff/stone/wild/chance/held), exact `f64` `get_nominal(false)` (preserving Stone `-1000.0` suit reversal and `sort_id` tie-breaks), and exact 4-mode `is_suit` / `is_face`.
  - Branchless register-only `u16` bit-parallel rank/suit evaluator (`eval_hand_mini`) matching `jackdaw-core` across all 12 hands, `Four Fingers`, `Shortcut`, `Smeared`, debuffed `Wild`, `Stone`, and `Splash`—also plugged into `jackdaw-core::hand_eval::get_poker_hand_summary_from_slice`.
  - B3+ reversible stack undo buffer in `jackdaw-core` (`score_play_with_plan`, including `j_superposition`/`j_seance`/`j_vagabond`/`j_8_ball`) and removal of redundant `clear_forced_selection()` when `plan.can_score_only` holds.
- **Pillar 2 — Per-Step Compiled `FastScorer` (`148/150` Balatro Jokers, Zero `Areas` Mutation):**
  - `CompiledBoard` + `[CompiledJoker; 16]` compiled once per `SelectingHand` step, handling **148/150** Balatro jokers (`NoOp`/edition-only, precomputed `CONST_MAIN` incl. read-only `update_cards()` tallies, branchless `HANDTYPE` masks, parameterized `IND_PLAY` suit/rank/face opcodes, compile-time `Blueprint`/`Brainstorm` target chain + cycle resolution, dynamic `drawn_deck_len` for `Blue Joker`, exact non-folded `Foil → Holo → JokerMain → OtherJoker(Baseball, incl. debuffed Uncommon) → Polychrome` `f64` mul order, exact `Oops! All 6s` + `RollBound::Low/High`, exact held-card order `Steel ×1.5` before `Shoot the Moon`/`Raised Fist`, and all 30 blinds including `Tooth` precharge and `Crimson Heart`).
  - **Empirical fast-path hit rate on real 100M (`inputs_100m.json`):** **`95.43%`** of all `SelectingHand` steps (`2,632 / 2,758`; the `126` skips are face-down hand cards) and **`100.00%`** of all non-face-down (`Discard`-eligible) steps (`0` joker/boss/pool rejects!).
  - Strict fail-closed fallback to exact `jackdaw-core` for `Vampire`, `DNA` on hand 0, non-Base/Gold `Midas Mask` face cards, `Plasma`, `modifiers`, `Observatory`/scoring consumables, or unbound RNG with chance jokers/Lucky cards.
  - Precomputed `HandTypeReq` in `jackdaw-core`'s `joker::DISPATCH` (kills linear `config("type")` + `HandType::from_name` `memcmp` on live steps and fallbacks).
- **Pillar 3 — Algorithmic Discard Engine & Zero-Copy Slab Binding (`P3-A`..`P3-F`):**
  - **P3-A:** 512-slot epoch-reset `DiscardMemoTable` keyed by `(ordered_played_sids[5], len, held_sig)` (with `drawn_deck_len` for `j_blue_joker`, `all_black` for `j_blackboard`, `1+red_seal+mime_reps` sums for `Steel`/`Shoot the Moon`/`Baron`, `(rf_nom, rf_red)` for `Raised Fist`; fail-closed on mixed additive+multiplicative held effects or `j_reserved_parking`), seeded from `score_bounds_v2_direct_mut` (skipped on `bl_tooth`).
  - **P3-B:** Boxed `Option<Box<FastDoneEvent>>` and `VecStepMeta::terminal_obs: Option<Box<Obs>>` (`~4.5 KB → 8 B` per non-terminal step).
  - **P3-C:** Per-slot `menu_slot_dirty` & `discard_slot_dirty` (`AtomicU16`) in `BindingInner`, copying/clearing only touched spans `0..dirty_len` instead of 8.7 KB every step.
  - **P3-D:** `KeepPrefixBuckets` precomputing keep-set rank/suit buckets once across all 6 draws + unsorted `gen_combos_unsorted` for `max`-only `best_low_v2`.
  - **P3-E:** Shared `StepCompiledCache` handed from `score_bounds_v2_direct_mut` straight into `DiscardBatchScorer::reinit_shared`; stack-allocated `keep_sets_v2_mini_into`; packed `(u64, f64, u32)` `PublicKey` sort; static byte-slice `state_seed_v2_area`.
  - **P3-F:** `compute_honest_menus_dirty` early-exit once all `m` PlayHand combos match (`!any_hidden`), returning exact `max_written_slot_plus_1`.

---

## 3. Phase 3 Serialized Interleaved Benchmarks

All reported timings ran on the MacBook M5 Pro under **391/391 AC Power readings** (`90%; AC attached; not charging`) and **0 thermal warnings**, using same-compiler controls (`rustc 1.98.1`, `maturin 1.16.0`, `RUSTFLAGS="-C target-cpu=native"`, `python,mimalloc_v2,jackdaw_turbo`):
- `main`: `git archive 77565a0b` (`_native.abi3.so` SHA-256 `13d7991536c4...`)
- `r0_exact` / `r0_b1b2`: `git archive 98edb120` (SHA-256 `fd983c47d926...`)
- `p3_exact` / `p3_b1b2`: Pillar 3 candidate (SHA-256 `1fc26176ba2c89aaf6ec6976f75a4ce2baf73624fec262a213992c4243b7ee7f`)

### 3.1 Pure Rust Replay (`8,192` Transitions/Rep, 3 Alternating Blocks × 3 Inner Reps)

All 54 runs verified **18/18 observation/mask slabs + `raw_{0,100m,stress}.sha256` bit-exact**.

| Workload | Threads | `main` p50 (p95) ms | `r0_exact` p50 (p95) ms | `p3_exact` p50 (p95) ms | `p3` st/s | Gain vs `main` [95% CI] | Gain vs `r0` [95% CI] | Wins |
| --- | ---: | ---: | ---: | ---: | ---: | --- | --- | ---: |
| Step-0 | 1 | 144.75 (153.79) | 144.53 (146.58) | **85.81** (87.59) | 95,466 | **+68.30%** [+64.9..+71.7%] | **+68.24%** [+65.3..+71.3%] | 3/3 |
| Step-0 | 3 | 70.95 (71.17) | 70.87 (71.79) | **43.00** (43.18) | 190,533 | **+64.87%** [+62.2..+67.5%] | **+65.14%** [+61.6..+68.7%] | 3/3 |
| **100M** | **1** | 138.07 (146.01) | 138.40 (181.11) | **56.29** (59.96) | 145,524 | **+145.22%** [+134.6..+156.4%] | **+166.28%** [+93.0..+267.4%] | **3/3** |
| **100M** | **3** | 87.71 (88.49) | 87.64 (88.19) | **29.37** (29.62) | **278,970** | **+199.23% (`2.99×`)** [+191.9..+206.7%] | **+198.47% (`2.98×`)** [+195.2..+201.8%] | **3/3** |
| Stress | 1 | 117.40 (117.71) | 116.96 (118.13) | **67.73** (68.45) | 120,957 | **+72.84%** [+70.5..+75.2%] | **+72.66%** [+69.1..+76.3%] | 3/3 |
| Stress | 3 | 60.45 (61.84) | 60.43 (60.70) | **33.98** (34.13) | 241,108 | **+78.56%** [+74.8..+82.4%] | **+78.13%** [+77.4..+78.9%] | 3/3 |

### 3.2 End-to-End 5-Arm Interleaved Training Matrix (`nt=3, amx=2`, 2 Alternating Reps, Warm=5, Measured=10, Tail=6)

| Weights | Copies | Arm | Collect ms | Train ms | IO ms | Total ms | p95 ms | Steps/s / copy | Steps/s total | RSS / Foot / Max Foot MiB |
| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Step-0 | 1 | `main` | 196.9 | 140.8 | 13.5 | 351.2 | 393.4 | 23,323 | 23,323 | 962 / 1,324 / 1,354 |
| Step-0 | 1 | `r0_exact` | 178.2 | 133.4 | 6.9 | 318.6 | 353.5 | 25,714 | 25,714 | 904 / 1,296 / 1,296 |
| Step-0 | 1 | `r0_b1b2` | 148.7 | 125.5 | 7.1 | 281.2 | 318.7 | 29,134 | 29,134 | 905 / 1,296 / 1,296 |
| Step-0 | 1 | `p3_exact` | 176.8 | 133.3 | 7.1 | 317.2 | 352.7 | 25,825 | 25,825 | 905 / 1,299 / 1,299 |
| Step-0 | 1 | `p3_b1b2` | 145.5 | 125.7 | 6.8 | 278.0 | 311.8 | 29,470 | **29,470** | 904 / 1,298 / 1,298 |
| Step-0 | 3 | `main` | 262.9 | 209.4 | 17.3 | 489.7 | 651.4 | 16,880 | 50,731 | 967 / 1,335 / 1,366 |
| Step-0 | 3 | `r0_exact` | 238.5 | 149.0 | 9.7 | 397.2 | 492.9 | 20,684 | 62,061 | 914 / 1,308 / 1,316 |
| Step-0 | 3 | `r0_b1b2` | 190.7 | 151.1 | 9.4 | 351.3 | 377.5 | 23,321 | 69,964 | 915 / 1,302 / 1,308 |
| Step-0 | 3 | `p3_exact` | 218.7 | 148.4 | 9.3 | 376.4 | 409.3 | 21,762 | 65,287 | 915 / 1,304 / 1,309 |
| Step-0 | 3 | `p3_b1b2` | 176.9 | 160.4 | 9.2 | 346.5 | 351.2 | 23,645 | **70,934** | 911 / 1,300 / 1,305 |
| 100M | 1 | `main` | 199.6 | 153.3 | 14.1 | 367.0 | 415.3 | 22,321 | 22,321 | 958 / 1,363 / 1,369 |
| 100M | 1 | `r0_exact` | 177.5 | 118.5 | 7.3 | 303.4 | 352.5 | 27,002 | 27,002 | 923 / 1,333 / 1,334 |
| 100M | 1 | `r0_b1b2` | 170.3 | 112.1 | 7.4 | 289.8 | 340.0 | 28,273 | 28,273 | 924 / 1,333 / 1,335 |
| 100M | 1 | `p3_exact` | 131.5 | 116.2 | 7.5 | 255.2 | 300.9 | 32,105 | 32,105 | 922 / 1,334 / 1,335 |
| 100M | 1 | `p3_b1b2` | **119.2** | 112.9 | 7.1 | **239.3** | **277.8** | **34,240** | **34,240** | 923 / 1,335 / 1,336 |
| 100M | 3 | `main` | 266.7 | 201.7 | 16.9 | 485.3 | 598.4 | 16,948 | 50,927 | 988 / 1,384 / 1,399 |
| 100M | 3 | `r0_exact` | 251.7 | 122.7 | 9.9 | 384.3 | 430.4 | 21,337 | 64,011 | 950 / 1,356 / 1,361 |
| 100M | 3 | `r0_b1b2` | 238.7 | 119.1 | 9.2 | 366.9 | 427.9 | 22,325 | 66,977 | 935 / 1,344 / 1,345 |
| 100M | 3 | `p3_exact` | 170.5 | 145.8 | 9.6 | 326.0 | **339.1** | 25,132 | **75,397** | 947 / 1,357 / 1,360 |
| 100M | 3 | `p3_b1b2` | **160.0** | 146.7 | 9.4 | **316.2** | 351.0 | **25,935** | **77,805** | 944 / 1,354 / 1,357 |

**Paired Geometric-Mean Speedups (All Complete Blocks Retained):**
- `main → p3_exact`: Step-0 1c `+10.73%` (2/2), Step-0 3c `+29.25%` (2/2), **100M 1c `+43.83%`** (2/2), **100M 3c `+48.34%`** (2/2); **Pooled 3-copy `+38.47%` (4/4)**.
- `main → p3_b1b2`: Step-0 1c `+26.35%` (2/2), Step-0 3c `+40.43%` (2/2), **100M 1c `+53.40%`** (2/2), **100M 3c `+53.01%`** (2/2); **Pooled 3-copy `+46.59%` (4/4)**.
- Pure Rust redesign delta (`r0_exact → p3_exact`): Step-0 3c `+5.35%`, **100M 1c `+18.89%`**, **100M 3c `+17.84%`**; **Pooled 3-copy `+11.42%` (4/4)**.
- Pure Rust redesign delta on B1+B2 (`r0_b1b2 → p3_b1b2`): Step-0 3c `+1.39%`, **100M 1c `+21.11%`**, **100M 3c `+16.11%`**; **Pooled 3-copy `+8.50%` (4/4)**.

### 3.3 3-Copy 100M Thread-Split Check (`p3_b1b2`, 2 Alternating Reps)

Because Pillar 3 cut Rust time by `2.99×`, freeing one native simulator thread per copy (`nt=2, amx=2`) reduces CPU/Metal contention and cuts `train_ms` by `-5.5 ms`:

| Config | Collect ms | Train ms | IO ms | Total ms | p95 ms | Steps/s total | Gain vs `nt=3,amx=2` (Wins) | Max Foot MiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: |
| `nt=3, amx=2` (default) | 159.3 | 142.7 | 9.8 | 311.8 | 337.0 | 78,829 | — | 1,361 |
| `nt=3, amx=3` | **151.9** | 147.4 | 9.6 | 309.0 | 326.9 | 79,546 | **+0.91%** (2/2; `[+0.6, +1.2]%`) | 1,359 |
| **`nt=2, amx=2`** | 162.1 | **137.2** | 9.1 | **308.4** | **325.8** | **79,686** | **+1.09%** (2/2; `[+0.7, +1.4]%`) | 1,359 |

### 3.4 Complete `V3_SMOKE` (1,000 Games) & `V3_DEV` (3,000 Games) Evaluation Parity (`v3_noao100m_s1/final.zip` & `s1–s3`, `--workers 10 --chunks 10`, AC Power)

All four remaining evaluation suites plus a final-binary (`21509e3db1e4`) pure Rust 100M 3t sanity check completed cleanly on **46/46 AC Power** (`0` thermal warnings, `scripts/machine.py`: 15 cores, 24.0 GB):

- **Final Astra-approved binary (`21509e3db1e4`) 100M 3t pure Rust sanity check (2 alternating blocks × 3 reps):** `r0_exact` `89.03 ms` (`92,017 st/s`) → `p3_exact` **`29.50 ms` (`277,730 st/s`, `+201.80%` / `3.02×`, 2/2 wins, 18/18 slabs + `raw_100m.sha256` bit-exact)** — zero regression from the final Astra blocker fixes.

| Block | Games (Copies) | Mode | Arm | Wall s | Worker Sum s | Games/s | Wins | Mean Blinds | `ao_check` | Parity (`r0` vs `p3`) |
| --- | ---: | --- | --- | ---: | ---: | ---: | --- | ---: | --- | --- |
| `V3_SMOKE` | 1,000 (s1) | `--fast-amx` (JO on) | `r0_exact` / `p3_exact` | 25.86 / 25.87 | — | 38.67 / 38.65 | 221/1000 (0.221) | 13.684 | PASS | **0 / 1,000 diffs** (12/12 files) |
| `V3_SMOKE` | 1,000 (s1) | `default` (CPU, JO on) | `r0_exact` / `p3_exact` | 26.75 / 28.87 | 171.06 / 185.87 | 37.38 / 34.64 | 221/1000 (0.221) | 13.684 | PASS | **0 / 1,000 diffs** (12/12 files) |
| `V3_SMOKE` | 1,000 (s1) | `--fast-amx --no-joker-order` | `r0_exact` / `p3_exact` | 9.48 / 10.58 | 64.74 / 69.61 | 105.53 / 94.51 | 221/1000 (0.221) | 13.684 | PASS | **0 / 1,000 diffs** (12/12 files) |
| **`V3_DEV`** | **3,000 (s1–s3)** | `--fast-amx` (JO on) | `r0_exact` / `p3_exact` | 57.78 / **53.38** | 471.25 / **432.80** | 51.92 / **56.20** | **663/3000 (0.221)** | **13.858** | PASS | **0 / 3,000 diffs** (32/32 files) |
| **`V3_DEV`** | **3,000 (s1–s3)** | `--fast-amx --no-joker-order` | `r0_exact` / `p3_exact` | 24.05 / 24.70 | 197.99 / 200.68 | 124.73 / 121.43 | **663/3000 (0.221)** | **13.858** | PASS | **0 / 3,000 diffs** (32/32 files) |

- **Total evaluation parity:** **0 / 9,000 gameplay diffs** across all five suites (`0` forced exits, truncations, dead ends, masked actions, or `ao1_firings`), matching committed Entry 79 `V3_DEV` bit-for-bit (`s1: 214/1000 [13.425]`, `s2: 215/1000 [14.090]`, `s3: 234/1000 [14.059]`, pooled `663/3000 = 22.10% ± 1.13% sd`, `13.858 ± 0.375 sd`).
- **Honest eval timing takeaway:** Turning off `joker_order_check` (`--no-joker-order`) speeds `v3_eval.py` up **2.2–2.7×** (`53.4s → 24.7s` on 3,000 `V3_DEV` games). Even without `joker_order_check`, single-env `v3_eval.py` is dominated by Python wrapper overhead (`RunFace`, `MechanicsWrapper`, `BlindRecorder`, per-step Python dict/NumPy obs allocation, and batch-1 inference), so Rust scoring is only ~5–10% of `v3_eval.py` wall time (single-rep deltas of `-7.6%` to `+11.6%` sit within macOS background variance), whereas vectorized `NativeVecEnv` training gets the full **3.02× Rust speedup → +48–56% end-to-end training throughput**.

---

## 4. Complete 0.0 ULP Verification Summary & Reproducibility

| Check | Scope | Result |
| --- | --- | --- |
| **Oracle B — All 150 Jokers Individual** (`fast_scorer_parity`) | 150/150 joker centers + scaled abilities, editions, BP/BS, `RollBound::Low/High` (`900` trials) | **0 / 900 diffs** (0.0 ULP `to_bits()`) |
| **Oracle B — Curated ULP Traps** (`fast_scorer_parity`) | `106` edge cases (Stone `-1000` tie-breaks, `FourFingers`+`Shortcut`+`Smeared`+debuffed `Wild`, `Midas`↔`Vampire`, `Hiker`, `Oops` 1–4×, `Steel`→`STM`/`RF`, `Baseball`+`Polychrome`, 30 blinds) | **0 / 106 diffs** |
| **Oracle B — Multi-Joker Fuzzer** (`fast_scorer_parity`) | `50,000` SplitMix64 trials (`5,000` boards × `10` combos, 0..6 jokers, 1..10 hand cards, all 150 jokers, 30 blinds, 9 centers, 4 editions, 4 seals) | **0 / 50,000 diffs** |
| **Oracle B — Pillar 3 Memo, Bounds & Dirty-Span Traps** | 10 memo traps (`Blue Joker` short-deck, `RF`/`Baron`/`STM`/`Blackboard`/`Steel`/`Mime`/`ReservedParking`/`Tooth`/`Hook`), 10 discard boards, 2,000-step / 227-reset dirty-span & NaN-poisoned `PyRolloutBinding` check | **PASS (0 diffs)** |
| **Oracle A — Real 24,576-Step Replay (Rust & Python)** | `8 × 1,024 × {0, 100m, stress}` (`scripts/fast_scorer_replay_parity.py`) | **24,576 / 24,576 transitions, 18/18 slabs + `raw_*.sha256` bit-exact** |
| **Training Loss Parity (5-Arm Matrix)** | All 4 workloads × 2 reps (`main == r0_exact`: `336/336`, `r0_exact == p3_exact`: `336/336`, `r0_b1b2 == p3_b1b2`: `336/336`; note opt-in B1+B2 intentionally differs from FP32 `main`: `8/336` matches) | **1,008 / 1,008 bit-identical same-mode `train/loss` floats** |
| **`V3_SMOKE` & `V3_DEV` Evaluation Parity (9,000 Games)** | `V3_SMOKE` (`default`, `--fast-amx`, `--fast-amx --no-joker-order`) + full `V3_DEV` 3,000 games (`s1–s3`, `--fast-amx` & `--no-joker-order`) | **0 / 9,000 game diffs**, **100% `ao_check.py` PASS**, exact Entry 79 match (`663/3000 = 22.10%`, `13.858` blinds) |
| **Full Rust Suites & Mixed Import** | `balatro_native` (43 lib + 17 integration) + `jackdaw-core` (74 lib) + forward/reverse `import jackdaw, balatro_native` (`mimalloc_v2`, `JACKDAW_TURBO=True`) | **PASS** (`.venvs/py-j130` stock wheel untouched) |

### Reproducing the Isolated Wheel & `jackdaw-core` Patch

```bash
# 1. Hydrate jackdaw-core 02635fb9 and apply the saved patch
git -C native/third_party/jackdaw apply --check ../../../notes/decisions/v3/perf_jackdaw/jackdaw_fast_scorer.patch
git -C native/third_party/jackdaw apply ../../../notes/decisions/v3/perf_jackdaw/jackdaw_fast_scorer.patch

# 2. Run the Two-Oracle 0.0 ULP parity suite (51,011 Oracle B + 24,576 Oracle A + Astra regressions)
PATH="$HOME/.cargo/bin:$PATH" cargo test --release --manifest-path native/crates/balatro_native/Cargo.toml --test fast_scorer_parity -- --nocapture

# 3. Build isolated release wheel (without modifying .venvs/py-j130)
PATH="$HOME/.cargo/bin:$PATH" RUSTFLAGS="-C target-cpu=native" \
  .venvs/py-j130/bin/maturin build --manifest-path native/crates/balatro_native/Cargo.toml \
  --release --interpreter .venvs/py-j130/bin/python -o native/dist
```

---

## 5. Phase 3 Full Pytest, Patch Verification & Dual Blocker Reviews

- **Full Python pytest suite (`PYTHONPATH="$PWD/native/python" .venvs/py-j130/bin/python -m pytest -q`):** **`1,232 passed, 131 skipped, 20 failed` (0 regressions)** — 19 pre-existing failures reproduce identically on stock `.venvs/py-j130` (the same 19 archive failures documented in `notes/decisions/v3/perf_detour/STATE.md`), plus 1 expected worktree-pin check (`tests/test_jackdaw_pin.py::test_the_clone_is_at_jackdaw_sha_and_clean`) because the 4-file `jackdaw_fast_scorer.patch` is applied atop `02635fb9`. Stock `.venvs/py-j130` `_native.abi3.so` remains untouched (`sha256: f54126f2b97a...`), and forward/reverse mixed `import jackdaw, balatro_native` passes cleanly.
- **Clean-clone `jackdaw_fast_scorer.patch` verification:** Cloned `02635fb9` cleanly from `archive/upstream_jackdaw/jackdaw_v1.3.0_turbo_02635fb9.bundle` into `/tmp/perf_jackdaw_patch_verify`, verified `git apply --check` + `git apply` produces a byte-identical diff to `native/third_party/jackdaw`, and ran `cargo test --release -p jackdaw-core --lib` → **`74 passed; 0 failed; 0 ignored`**.
- **Dual Read-Only Blocker Reviews:**
  - **Gemini 4 Neon High** (`notes/decisions/advisor/perf_jackdaw_neon_audit.md`): **PASS — 0 blockers** (4 minor non-blocking nits; `StepCompiledCache` invalidation, `menu_dirty` error-path hygiene, `j_erosion` pending-deck count, and Section 5 completion addressed alongside Astra's fixes).
  - **GPT-6.3-Astra High** (`notes/decisions/advisor/perf_jackdaw_astra_review.md`): initial review identified **5 blockers** — 3 code blockers (synthetic custom-ability `Midas Mask`/`Hiker`/`j_joker` + lone copy-joker `ability.x_mult` checks, `j_erosion` `pending_deck_bottom` count, and standalone public `DiscardScratch` single-use cache isolation) + 2 doc blockers (exact vs B1+B2 headline loss-parity boundary and `../../../notes/...` patch path). All 5 blockers were structurally fixed with dedicated regression tests (`oracle_b_astra_blocker_regressions`, cases 1, 2, 3, 3b, 4, 5a, 5b, 5d; `9/9` `fast_scorer_parity` PASS, `0 / 51,011` Oracle B diffs, rebuilt `.so` SHA-256 `21509e3db1e4...`, `24,576/24,576` Python Oracle A PASS), and **GPT-6.3-Astra's Final Re-Check returned `PASS — 0 blockers`**.
