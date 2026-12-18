# Upstream `jackdaw` 1.3.0 Performance Audit & Proposed Patches (Round 1 + Round 2)

**Date:** 2026-12-18 (SGT)
**Target upstream repo:** `https://github.com/TylerFlar/jackdaw-balatro`
**Pinned version / base commit:** `v1.3.0` (`8a26e59a9675eb4bb63a3ae94ca9cf43f1e6e975`, 5 Dec 2026)
**Worktree / branch:** `jackdaw-perf` (from `origin/main` `f1009eb2`)
**Local jackdaw patch branch:** `perf` (head `05b99a4`, 10 commits on top of `8a26e59a`: Round 1 Patches 1–5 + Round 2 Patches 6–10)
**Reviews:**
- Round 1 (Patches 1–5) audited by GPT-6.3-Astra (`notes/decisions/advisor/jackdaw_perf_astra_r1.md`); all 3 code blockers and all 4 report/methodology blockers fixed before Round 2.
- Round 2 (Patches 6–10) audited by GPT-6.3-Astra (`notes/decisions/advisor/jackdaw_perf_astra_r2.md`); all 7 code blockers and all 4 report/PR-draft discrepancies fixed, followed by a single-pass `canon::digest` fix in P2 (`e3d5407`) removing the earlier `+8.8%` isolated wall-time regression; full 10-commit stack (`273f78e`–`05b99a4`) re-verified in `bench_raw.txt`.

---

## 1. Upstream Status After v1.3.0

Checked via the GitHub API on 2026-12-18:
- `main` head: `8a26e59a9675eb4bb63a3ae94ca9cf43f1e6e975` (`v1.3.0`, 5 Dec 2026) — **0 commits after 1.3.0**.
- `dev` head: `8a26e59a9675eb4bb63a3ae94ca9cf43f1e6e975` — **0 commits after 1.3.0**.
- **Archive status:** `TylerFlar/jackdaw-balatro` was **archived (read-only) on 2026-12-16 03:45:16Z (`11:45 SGT`)**, alongside `TylerFlar/jackdaw-arena`. No replacement upstream repository exists, so `v1.3.0` (`8a26e59a`) is the final upstream release and GitHub rejects new PRs (`Repository was archived so is read-only`).
- All 4 clean thematic branches are pushed to the owner's fork `garfield-oo7/jackdaw-balatro`: `perf/snapshot-and-canon` (`75a338e`), `perf/debug-hand-and-rng-cow` (`7c79d16`), `perf/scoring-and-fast-paths` (`f77637f`), and `perf/cow-areas-and-boss-counts` (`f3db6f7`).

Nothing faster has landed upstream since our pinned 1.3.0 bundle. Per upstream `CONTRIBUTING.md`, PRs target `dev`, must pass `cargo fmt --all --check`, `cargo clippy --all-targets -- -D warnings`, and `cargo test`, and keep `#![forbid(unsafe_code)]`.

---

## 2. Where `balatro_native` Calls `jackdaw` (and Where Time Goes)

Auditing `native/crates/balatro_native/src/` (read-only; untouched here) shows five hot call patterns into `jackdaw`:

1. **V3 shop observation (`shop::shop_refs_v3`, `shop.rs:844-855`)**: called from `NativeEnv::augment_shop` on every step when `shop_actions` is enabled. On `Shop` and `PackOpening` steps (**33.2%** of steps in our 25,000-step heuristic V3 rollout), it calls `game.snapshot()`, serializing the entire `GameState` to a `serde_json::Value` tree and dropping it immediately after reading.
2. **Discard-menu rollouts (`discard::compute_discard_menu_v2`, `discard.rs:398-413`)**: runs on `SelectingHand` steps when discards remain and no cards are hidden (`g.allowed && open`). For each candidate discard action and simulated draw (`discard_draws=6`), it calls `game.clone()` → `game.debug_set_hand(&ids)` → `bounds::score_bounds_v2(...)`.
3. **Play-hand scoring bounds (`bounds::score_bounds_v2` / `Scorer::play`, `bounds.rs:194-204`)**: runs on `SelectingHand` steps and inside every discard-menu draw. For each candidate combo, it clones `board`, parses a JSON `Action::PlayHand(...)`, and runs `step_in_place(&action)`.
4. **Main stepping (`engine::step_in_place`, `engine::reset_game`)**: `Game::new_run`, `Game::step_in_place`, `ActionMask::compute`, `Encoder::encode`, `StateSummary::of`.
5. **Fixture/golden checks (`engine::state_hash`, `Game::from_snapshot`)**: calls `canon::digest(&game.snapshot())` and `Game::from_snapshot(&val)` during fixture replay, golden verification, and upstream `rollout --verify`.

### Qualitative Hotspot Split at P10 (1 ms macOS `sample`)

Using 1 ms macOS `sample` profiles on our V3 rollout driver (`harness/src/bin/profile_v3.rs`, untouched `balatro_native`, V3 config: `honest_menu=true`, `discard_menu=true`, `discard_draws=6`, `shop_actions=true`, `obs_version=V3`, `shop_visit_cap=20`, `hand_cap=32`), the remaining wall time at P10 (~99.6 µs/step in the 25k A/B run) sits in three buckets:
- **Untouched `balatro_native` + rollout driver**: `structural_combos_v2`, `compute_discard_menu_v2` `HashMap`/RNG, `compute_honest_menus`, `NativeEnv::enumerate`, and loop driver.
- **`serde_json::Value` construction and drop during `augment_shop`**: `Game::snapshot()` must build and return a `serde_json::Value` (`BTreeMap<String, Value>`) on every `Shop`/`PackOpening` step because `balatro_native::shop::shop_refs_v3` reads JSON rather than `GameState` directly.
- **Remaining `jackdaw` simulation work**: `Scorer::play` (`PlayHand` evaluation, hand sorting, sparse CoW card copies, end-of-round settle) and `Scorer::new` (`debug_set_hand` materialization).

Because `balatro_native` is untouched here, further large end-to-end gains (e.g. `3×+` overall) are easiest to unlock by combining these upstream `jackdaw` patches with `balatro_native`-side changes (the other Neon thread's area: reading `GameState` directly in `shop_refs_v3` instead of calling `game.snapshot()`, and reusing a single `Game` via `clone_from` in `Scorer::play`).

*Note on sampling vs timing:* Stack profiles (`sample`) were used only to locate hotspots; all speed numbers below come from separate **unprofiled**, pre-built, interleaved release runs built from the same committed harness (`notes/decisions/upstream/jackdaw_perf/harness`, `lto = "fat"`, `codegen-units = 1`, logged in `bench_raw.txt`).

---

## 3. Summary of All 10 Proposed Upstream Patches

All 10 patches live in `notes/decisions/upstream/jackdaw_perf/patches/` (`git format-patch 8a26e59a..05b99a4`), keep `#![forbid(unsafe_code)]`, and preserve all public APIs, struct construction/update syntax, field types, error semantics, and bit-exact float behavior.

### End-to-End V3 `NativeEnv` Rollout Throughput (Untouched `balatro_native`)

Measured with pre-built release binaries from `notes/decisions/upstream/jackdaw_perf/harness` (no compilation between runs, 1 timing core, `< 2 GB` RAM; full raw log in `bench_raw.txt`, `2026-12-18 17:02:43–17:09:24 SGT`, host 1-minute `uptime` load averages `2.31–6.52`).

#### A. 11-way interleaved commit sweep (10,000 steps × 5 interleaved rounds, `base → P1..P10`)
Every commit ran once per round (`--repeats 1` after a 200-step warmup) in the same load window (319 episodes, 868 blinds, max ante 3, 3,338 post-step `Shop`/`PackOpening` snapshots = 33.4%, identical reward checksum `f280e4b3dab22b1a`):

| Revision | Commit | Summary | Median steps/s | [Min, Max] | Paired ratio vs `base` |
| --- | --- | --- | ---: | --- | ---: |
| `base` | `8a26e59a` | Upstream `v1.3.0` | **4,520.8** | [3,572.5, 4,742.8] | 1.000× |
| `P1` | `273f78e` | Direct `Map` build in `snapshot::export` | **5,404.5** | [5,217.1, 6,303.0] | **1.323×** [1.195, 1.460] |
| `P2` | `e3d5407` | `snapshot::import` / single-pass `canon::digest` / `Base::front_for` | **5,390.0** | [4,525.6, 6,036.9] | **1.241×** *(unused in V3 step)* |
| `P3` | `3472daf` | In-place `Areas::set_hand_from_deck` for `debug_set_hand` | **6,253.8** | [4,870.6, 7,034.7] | **1.483×** [1.216, 1.675] |
| `P4` | `68dc207` | CoW `Arc` in `Rng` + bit-exact `GameState::clone_from` | **6,282.0** | [6,035.5, 7,384.3] | **1.543×** [1.325, 1.689] |
| `P5` | `d7b83d7` | `PlayHand` scoring hooks, `hand_eval`, `draw_cards_flipped`, `sort_hand` | **7,021.9** | [6,437.0, 7,895.7] | **1.671×** [1.538, 1.802] |
| `P6` | `6d20c7e` | Direct `play_hand_fast`, inline `sort_hand_small`, `u64` masks | **7,581.9** | [5,883.2, 8,712.8] | **1.787×** [1.647, 1.926] |
| `P7` | `020439e` | Hybrid `obj_sorted!` (`<=11` insert / `>=12` bulk) in `snapshot::export` | **7,759.0** | [6,282.5, 9,131.1] | **1.839×** [1.716, 2.019] |
| `P8` | `c61134f` | CoW `Areas` (`Arc<Vec<Card>>` + SoA overlay, `AreaList`, `HomeVec`) + `BossCounts` | **8,259.0** | [7,620.2, 9,741.3] | **1.965×** [1.809, 2.312] |
| `P9` | `76cbbd9` | Direct `discard_fast`, `HOOK_DISCARD`, `play_hand_fast` `needs_update` guard | **9,055.8** | [7,227.0, 9,814.6] | **2.069×** [1.714, 2.535] |
| `P10` | `05b99a4` | Compact `HandSummary`, single-pass round picks, 64-bit `truncate13`, `ActionTable::actions` | **9,781.3** | [7,657.1, 10,153.5] | **2.141×** [1.808, 2.738] |

*(Note: the 11-way sweep and 25k A/B runs do not invoke `canon::digest` and were timed on the identical simulation code at `f03ddd9`–`1e5b245`; `canon::digest`, `rollout --verify`, `profile_v3 --verify`, and all test suites were re-run at `05b99a4` in the addendum of `bench_raw.txt`.)*

#### B. Alternating A/B headline check (25,000 steps × 5 alternating pairs `base` vs `P10`)
800 episodes, 2,181 blinds, max ante 3, 8,292 post-step `Shop`/`PackOpening` snapshots (33.2%), identical reward checksum `75111d90732dfbfc`:
- `base (8a26e59a)`: median **4,676.9 steps/s** [4,094.3, 4,754.7]
- `P10 (1e5b245)`: median **10,038.1 steps/s** [9,746.3, 10,105.9]
- **Headline speedup: 2.156× paired median (+115.6%)**; paired ratios across all 5 pairs: `[2.077×, 2.452×]` (ratio of raw medians: `2.146×`).
- `--verify` mode (300 steps, `--repeats 1`, logged in `bench_raw.txt` Section A5 at `05b99a4`): `base` (`3,840.9 steps/s`) and `P10` (`7,594.4 steps/s`) produce identical checksum `ebd4fc0efe325fab`.

### Upstream `jackdaw-env` `rollout` Example (No `balatro_native` Wrapper)

#### A. Normal rollout (`rollout 100000 --deep`, 5 interleaved rounds across `base, P5, P10`)
6,113 episodes, best ante 7, identical checksum `96532`:
- `base (8a26e59a)`: median **269,756 steps/s** [264,818, 272,900]
- `P5 (34476d3)`: median **291,605 steps/s** [283,285, 292,214] (paired median **+8.0%** [+3.8%, +10.1%])
- `P10 (1e5b245)`: median **306,273 steps/s** [304,253, 307,062] (paired median **+12.8%** [+12.3%, +15.5%])

*(Note: `examples/rollout.rs`'s `heuristic()` itself calls `ActionTable::actions`, which P10 optimizes alongside `jackdaw-core`, so this measures the full `rollout --deep` binary end-to-end.)*

#### B. Verification stress check (`rollout 10000 --deep --verify`, 3 alternating pairs `base` vs `P10` at `05b99a4`)
628 episodes, best ante 5, identical `verify hash 9f6829b17cda0fff`, checksum `9603` (`bench_raw.txt` Section A6):
- `base (8a26e59a)`: median **35,704 steps/s** [35,621, 36,195]
- `P10 (05b99a4)`: median **54,016 steps/s** [53,764, 54,154] (**1.51× faster** paired median, `[1.49×, 1.52×]`)

---

## 4. Micro-Benchmark & Allocation Comparison (`base` → `P5` → `P10`)

All micro-benchmarks come from `harness/src/bin/micro_bench.rs --repeats 5` on the same harvested mid-game `SelectingHand` state (`ante=2, jokers=4, hand=8, deck=44, rng_streams=35`; median in ns/op, full `[min, max]` in `bench_raw.txt` Section 10). All allocation counts come from `harness/src/bin/alloc_stats.rs` on an early `SelectingHand` state (`ALLOC01`, 0 jokers, no Lucky cards). Because `micro_bench` and `alloc_stats` are measured at the three endpoints (`base`, `P5`, `P10`), differences between `P5` and `P10` reflect the combined Round 2 stack (`P6`–`P10`).

| Operation | `base` (`8a26e59a`) | `P5` (`34476d3`) | `P10` (`1e5b245`) | Total speedup (`base → P10`) |
| --- | ---: | ---: | ---: | ---: |
| `Game::clone` (fresh) | 474.2 ns (9 allocs, 22,144 B) | 384.8 ns (7 allocs, 19,505 B) | **153.2 ns** (2 allocs, 313 B) | **3.10×** (-98.6% B) |
| `Game::clone_from` (warmed) | 350.5 ns (2 allocs, 313 B) | 254.4 ns (0 allocs) | **69.1 ns** (0 allocs) | **5.07×** |
| `clone + step_in_place(PlayHand 5)` | 1,827.6 ns (14 allocs, 23,028 B) | 1,170.6 ns (11 allocs, 20,077 B) | **661.3 ns** (3 allocs, 3,913 B) | **2.76×** (-83.0% B) |
| `clone_from + step_in_place(PlayHand 5)` | 1,655.0 ns (4 allocs, 645 B) | 1,022.8 ns (0 allocs) | **545.9 ns** (0 allocs) | **3.03×** |
| `clone + Game::step(PlayHand 5)` (tx) | 2,413.9 ns | 1,615.7 ns | **854.1 ns** | **2.83×** |
| `clone + step_in_place(Discard 3)` | 1,079.4 ns | 962.0 ns | **775.0 ns** | **1.39×** |
| `clone + debug_set_hand(8)` | 2,804.2 ns (22 allocs, 88,880 B) | 578.4 ns (7 allocs, 19,505 B) | **687.9 ns** (6 allocs, 19,321 B) | **4.08×** *(see trade-off below)* |
| `clone_from + debug_set_hand(8)` | 2,482.0 ns (10 allocs, 66,553 B) | 519.3 ns (0 allocs) | **600.7 ns** (4 allocs, 19,008 B) | **4.13×** *(see trade-off below)* |
| `Game::snapshot()` | 209.5 µs (8,893 allocs, 895 KB) | 78.7 µs (3,548 allocs, 372 KB) | **70.8 µs** (3,653 allocs, 456 KB) | **2.96×** *(see trade-off below)* |
| `Game::from_snapshot(&val)` | 275.6 µs (7,145 allocs, 373 KB) | 74.7 µs (47 allocs, 54 KB) | **73.6 µs** (48 allocs, 54 KB) | **3.74×** |
| `canon::digest(&hand_game.snapshot())` *(Section A7 at `05b99a4`)* | 370.1 µs (9,228 allocs) | 203.5 µs (3,549 allocs) | **195.2 µs** (3,654 allocs) | **1.90×** |
| `canon::digest(&snap)` [isolated] *(Section A7 at `05b99a4`)* | 130.8 µs (335 allocs, 158 KB) | 119.3 µs (1 alloc, 64 B) | **119.4 µs** (1 alloc, 64 B) | **1.10×** (-99.96% B) |
| `score_bounds_v2` (full) | 15.56 µs | 10.29 µs | **6.10 µs** | **2.55×** |
| `compute_discard_menu_v2` (draws=6) | 390.0 µs | 234.5 µs | **159.7 µs** | **2.44×** |
| `ActionMask::compute` (hand) | 21.1 ns (0 allocs) | 21.9 ns (0 allocs) | **26.7 ns** (0 allocs) | 0.79× (+5.6 ns) |
| `Encoder::encode` (hand) | 180.0 ns (0 allocs) | 176.8 ns (0 allocs) | **183.4 ns** (0 allocs) | 0.98× (+3.4 ns) |
| `Game::new_run` | 2,576.9 ns (11 allocs, 23.8 KB) | 2,661.4 ns (13 allocs, 24.2 KB) | **2,731.0 ns** (17 allocs, 24.3 KB) | 0.94× (+154.1 ns) |
| `size_of::<Game>()` | 3,288 B | 2,992 B | **3,040 B** | **-248 B** (-7.5%) |

### Explicit Trade-Offs (Reported Honestly)
1. **Patch 2 (`canon::digest` single-pass 1 KB `HashSink`)**: Eliminating the double `BTreeMap` walk via a one-time `map_is_sorted()` probe and writing fields directly into a `1 KB` (16 SHA-256 blocks) L1-resident stack buffer turned the earlier `+8.8%` isolated wall-time regression into a **1.10× speedup** (`130.8 → 119.4 µs`) while still cutting allocations `335 → 1` (`158 KB → 64 B`, `-99.96%` heap bytes) and pushing combined `canon::digest(&game.snapshot())` to **1.90×** (`370.1 → 195.2 µs`) and `rollout 10k --deep --verify` to **1.51×**. *(Note: ~95 µs of the remaining ~119 µs is `sha2 0.10.9`'s pure-software SHA-256 backend on `aarch64`, which only enables hardware SHA2 with `sha2`'s `asm` feature; keeping `Cargo.toml`/`Cargo.lock` dependency-free places our 1 KB `HashSink` within ~1.5 µs of the pure-software encode+SHA floor.)*
2. **Patch 7 (hybrid `obj_sorted!`)**: between `P5` and `P10`, `Game::snapshot()` net heap allocations rise by `+105` (`3,548 → 3,653` allocs, `372 KB → 456 KB` transient bytes in `alloc_stats`) while wall time drops **-10.1%** (`78.7 → 70.8 µs`, **2.96× faster than `base`**) and dense `BTreeMap` leaves reduce drop cost.
3. **Patch 8 (CoW `Areas`)**:
   - `set_hand_from_deck` intentionally materializes `self.cards` once (`clone + debug_set_hand(8)` is `687.9 ns` at P10 vs `578.4 ns` at P5, still **4.08×** faster than `base`) so that every downstream `Scorer::play` clone starts with `ov_mask == 0`.
   - `Cards<'a>` carries `ov_mask` / `ov_slots` / `ov`, adding `+5.6 ns` to `ActionMask::compute (hand)` (`21.1 → 26.7 ns`) and `+3.4 ns` to `Encoder::encode (hand)` (`180.0 → 183.4 ns`), while contributing to **3.10×** faster `Game::clone`, **2.55×** faster `score_bounds_v2`, and **2.44×** faster `compute_discard_menu_v2`.
   - `Areas` grows `336 → 616 B` (`+280 B` for inline `AreaList`, `HomeVec`, `ov_slots`), offset by `Rng` (`352 → 56 B`, `-296 B`) and `BossCounts` (`Option<f64>` array → `u64` presence bitmap + `[f64; 30]`, `-232 B`), leaving `Game` **-248 B smaller** overall (`3,288 → 3,040 B`).

---

## 5. Patch-by-Patch Summary (Round 1: Patches 1–5; Round 2: Patches 6–10)

### Round 1 (Patches 1–5)
1. **`0001-perf-core-avoid-re-serializing-serde_json-Value-subt.patch`** (`273f78e`): Direct `obj!` `Map` construction + `card_json_with(c, force_front)` in `snapshot::export`.
2. **`0002-perf-core-cut-allocations-in-snapshot-import-canon-d.patch`** (`e3d5407`): Lazy `Path<'a>`, 48-slot inline `Obj::seen`, `FRONT_BY_SUIT_RANK`, single-pass `map_is_sorted()` (`OnceLock<bool>`) + direct 1 KB L1-resident `HashSink` in `canon::digest` (with unit test `canon::tests::digest_matches_encode_and_unsorted_fallback`).
3. **`0003-perf-core-move-cards-in-place-in-Game-debug_set_hand.patch`** (`3472daf`): In-place `Areas::set_hand_from_deck`.
4. **`0004-perf-core-share-Rng-seed-cache-and-stream-map-CoW-an.patch`** (`68dc207`): CoW `Arc<SeedCache>` + `Arc<StreamMap>` (`NaN`-safe `PartialEq`), bit-exact `GameState::clone_from` (`-0.0` preserved).
5. **`0005-perf-core-optimize-PlayHand-scoring-dispatch-hand_ev.patch`** (`d7b83d7`): `DISPATCH` `score_hooks` bitmask, single-pass joker+consumable passive-flag scan, `hand_eval` bitmasks, `draw_cards_flipped` stack/bitmask, `sort_hand` inline fast paths.

### Round 2 (Patches 6–10, including all 7 Astra R2 blocker fixes)
6. **`0006-perf-core-add-direct-PlayHand-fast-path-inline-sort_.patch`** (`6d20c7e`):
   - Direct `play_hand_fast` for non-boss/standard blinds with no pending events, modifiers, or tags, and `hand_limit() >= 1.0`: refreshes `deck_limit` before drawing even without tally-bearing cards, executes `Hand -> Play`, `evaluate_play_inner(defer_set_chips = true)`, `Play -> Discard`, `Deck -> Hand`, and `sort_hand` directly without populating `rt.highlighted` or `rt.queue` (falling back cleanly with exact queue order `[AfterPlay, StateIncomplete, ...]` whenever any event is queued or a card shatters/is destroyed).
   - Stack `sort_hand_small` (2–16 cards) with finite-nominal panic check (`assert!(!key.is_nan(), "nominals are finite")`) and the original 1-card-prefix `partition_point` tie rule, `u64` visited bitmasks in `permute` and `draw_cards_flipped`, stack `sells` buffer and `has_update_cards` pre-check in `cards.rs`.
   - Adds unit tests for `sort_hand_small` prefix tie ordering and `NaN` panic.
7. **`0007-perf-core-hybrid-sorted-Map-building-in-snapshot-exp.patch`** (`020439e`):
   - Hybrid `obj_sorted!` macro in `snapshot.rs` (`debug_assert!` verified key order): direct `Map::insert` for `<= 11` keys and `Map::from_iter` bulk builder for `>= 12` keys; `num(0.0)` fast path. (Clean 1-file patch touching only `snapshot.rs`.)
8. **`0008-perf-core-copy-on-write-Areas-card-arena-inline-Area.patch`** (`c61134f`):
   - Copy-on-write `Areas`: `cards: Arc<Vec<Card>>` with cache-line-packed SoA sparse overlay (`ov_mask: u64`, `ov_slots: [u16; 20]`, `ov: Vec<Card>`, `OV_HIGH` bit 63 for slots `>= 63`, automatic materialization above `OV_LIMIT = 20` and in `set_hand_from_deck`), `flush_if_unique()` after transactional `Game::step`, inline-8 / CoW `AreaList`, inline-64 `HomeVec`, `by_sort: Arc<Vec<u32>>`, and sound `maybe_forced` flag (marked on any `PLAYING` mutable borrow AND on bulk `draw_cards_flipped` moves crossing from non-playing into playing areas).
   - Read-only pre-checks in `eval_played_card` (non-Lucky cards), `lucky_trigger` clear, `settle_juice`, `end_round_body`, `end_round_final`, `set_debuff_at`, `update_cards`, and `load_card_passes`.
   - Compact `BossCounts { present: u64, vals: [f64; BLINDS.len()] }` (248 B vs 480 B; preserves every `f64` bit pattern including `-0.0` and all NaN payloads including sNaN `0x7FF4_0000_0000_0001`, with exact `PartialEq`).
   - Adds unit tests `area::tests::cow_overlay_high_slots_overflow_and_forced_selection` (covering `PackCards -> Hand` forced selection and `sort_hand_small` `1e30` ties) and `state::tests::boss_counts_preserves_signed_zero_and_nan_eq` (covering `-0.0`, qNaN, and sNaN).
9. **`0009-perf-core-add-direct-Discard-fast-path-HOOK_DISCARD-.patch`** (`76cbbd9`):
   - `HOOK_DISCARD` bit in `joker/mod.rs` (all 9 discard-reactive jokers + Blueprint/Brainstorm), `Areas::discard_from_hand_positions`, `can_fast_discard` (rejects non-Small/Big active blinds by `BlindId`, discard jokers, Purple Seals, cards with `base.is_none()`, `hand_limit() < 1.0` / `NaN`, `NaN`/negative counters, and `discard().len() + n > 500`), and `discard_fast` (calling `update_deck_limit()` before drawing).
   - `play_hand_fast` `needs_update` guard (calls `update_deck_limit()` pre-draw when `!had_update`, and checks `had_update`, `next_sort_id`, and joker+consumable count before skipping the second `NOT_PLAYING` tally scan) + `discard().len() + 5 <= 500` guard.
   - Adds unit test `action::tests::fast_play_and_discard_match_queued_path_and_edited_boss_snapshot` covering fast-vs-queued parity, `bl_eye` + `boss: false`, `replace_state` deck-limit refresh, fractional `hand_size = 0.5`, and missing `base`.
10. **`0010-perf-core-env-compact-HandSummary-single-pass-round-.patch`** (`05b99a4`):
    - Compact `HandSummary` (`get_poker_hand_summary_from_cards`, avoiding `EvalCards` and `PokerHands` stack construction in `evaluate_play_inner` while still checking `c.base.as_ref().expect("get_nominal on a playing card")` on every card so accepted missing-base snapshots match original panic behavior), `HOOK_USES_HANDS` bit in `DISPATCH` so `Scoring` builds `Option<PokerHands>` only when a held joker inspects `ctx.poker_hands` (keeping `pub struct Ctx<'a>` fields 100% unchanged and public), `blind_debuff_hand` fast path for `BL_SMALL | BL_BIG | None`, and branchless `Card::flush_suits`.
    - Single-pass `reset_round_picks` (builds the non-stone sort-id bitmap once for `idol`, `mail`, `ancient`, and `castle` in exact RNG order).
    - Bit-exact 64-bit fast path in `lua::truncate13` for `shift <= 63`.
    - Tight bit-loop in `jackdaw-env::ActionTable::actions`.
    - Adds sampled parity tests `hand_eval::tests::summary_from_cards_matches_get_poker_hand_info`, `hand_eval::tests::summary_from_cards_panics_on_missing_base_even_with_pair`, and `lua::tests::truncate13_fast_path_is_bit_exact`.

### Astra R2 Blockers Resolved
All 7 code blockers raised in `notes/decisions/advisor/jackdaw_perf_astra_r2.md` were fixed inside their owning commits (`P6`, `P8`, `P9`, `P10`) with dedicated regression tests:
1. `deck_limit` refreshed before drawing on both `play_hand_fast` (`P6`/`P9`) and `discard_fast` (`P9`).
2. `sort_hand_small` (`P6`) checks `!key.is_nan()` and preserves the exact 1-card prefix `partition_point` tie rule.
3. Fractional `hand_limit() < 1.0` (and `NaN`) routed through the original queued path on both `can_fast_play_hand` (`P6`) and `can_fast_discard` (`P9`).
4. `draw_cards_flipped` (`P8`) raises `maybe_forced` when moving any `forced_selection` card from a non-playing area into a playing area.
5. `BossCounts` (`P8`) uses `{ present: u64, vals: [f64; BLINDS.len()] }` so every `f64` bit pattern (including sNaN `0x7FF4_0000_0000_0001`) is preserved.
6. `pub struct Ctx<'a>` (`P10`) keeps its original all-public fields (`HOOK_USES_HANDS` + `Option<PokerHands>` in `Scoring` instead of a private field on `Ctx`).
7. Missing-`base` cards bypass `can_fast_discard` (`P9`) and trigger the original `"get_nominal on a playing card"` panic in `get_poker_hand_summary_from_cards` (`P10`).

---

## 6. Verification & Exact Parity Proof

All checks run at final patch `P10` (`05b99a4`), `CARGO_BUILD_JOBS=2`, `--test-threads=2`, and logged verbatim in `bench_raw.txt` (Sections A1–A7):

1. **Formatting & lint** (`bench_raw.txt` Section A1):
   - `cargo fmt --all --check` in `native/third_party/jackdaw`: **PASS**
   - `cargo clippy --all-targets -- -D warnings` in `native/third_party/jackdaw`: **PASS** (0 warnings)
2. **Upstream `jackdaw` test suite (`cargo test --release -- --test-threads=2`)** (`bench_raw.txt` Section A2):
   - **195 passed, 0 failed, 1 ignored**:
     - `jackdaw-core`: 71 unit + 30 integration (11 `rebuild`, 9 `rng_luajit`, 6 `score_events`, 2 `hand_eval_luajit`, 1 `rng_luajit_bulk`, 1 `replace_views`; plus 1 ignored `perf` test)
     - `jackdaw-bot`: 22 unit + 8 integration (`session`)
     - `jackdaw-data`: 5 unit
     - `jackdaw-env`: 53 unit
     - `xtask`: 6 unit
   - Includes **12** new unit/regression/sampled-parity tests added across Patches 2, 4, 5, 6, 8, 9, and 10.
3. **`balatro_native` test suite (`cargo test --manifest-path native/Cargo.toml --release -- --test-threads=2`)** (`bench_raw.txt` Section A3):
   - **65 passed, 0 failed, 1 ignored** (38 unit + 27 integration + 1 ignored `F_speed_rust_only`) — built against patched `jackdaw` (`05b99a4`), with `native/crates/balatro_native` completely untouched.
4. **Golden record check (`verify_golden` against `notes/decisions/upstream/jackdaw_130/g2/golden_130.jsonl`)** (`bench_raw.txt` Section A4):
   - **1,330 / 1,330 records checked (72 resets, 1,258 steps), 0 mismatches**.
5. **Upstream `rollout --deep --verify` (10,000 steps, 628 episodes, best ante 5)** (`bench_raw.txt` Section A6):
   - Hashes rewards, observations, action masks, chosen actions, and `canon::digest(&env.game().snapshot())` on active episodes whenever `step % 16 == 0` (does not call `from_snapshot`).
   - `base` and `P10`: identical `verify hash 9f6829b17cda0fff`, `checksum 9603`.
6. **`profile_v3 --verify` (300 steps, `--repeats 1`)** (`bench_raw.txt` Section A5):
   - Hashes `reward`, `terminated`, `truncated`, `obs.base.global`, `obs.hand_summary`, `obs.menu`, `obs.menu_discard`, `obs.v3`, `mask`, and `balatro_native::engine::state_hash(g)` every 20 steps (does not hash `obs.base` entity arrays/counts, high/hidden menus, discard ratios, or shop references).
   - `base` (`3,840.9 steps/s`) and `P10` (`7,594.4 steps/s`): identical checksum `ebd4fc0efe325fab`.
7. **25,000-step V3 rollout reward checksum** (`bench_raw.txt` Section 7):
   - `base` and `P10`: identical `episodes=800 blinds=2181 max_ante=3 checksum=75111d90732dfbfc`.

---

## 7. Upstream 4-PR Packaging & Recommendations

Following upstream `CONTRIBUTING.md` and precedent (`#39` `perf/engine-speedups`), the 10 granular commits in `patches/` have been consolidated into **4 clean, independently verified upstream PR patches** under `notes/decisions/upstream/jackdaw_perf/upstream_prs/` (with `CHANGELOG.md` `"Unreleased"` bullets, exact per-PR benchmarks in `bench_4prs.txt`, and ready-to-paste GitHub PR bodies in `pr_drafts.md`). Combining `P1 + P2 + P7` removes 262 lines of throwaway `snapshot.rs` churn, and decoupling `PR 3` (`P5 + P6 + P9 + P10`) from `PR 4` (`P8`) isolates CoW `Areas`'s trade-off cleanly:

| Upstream PR | Patch (`upstream_prs/`) | Combines | Base | Tests (`jackdaw` / native / golden) | Standalone Gain (`bench_4prs.txt`) |
| --- | --- | --- | --- | --- | --- |
| **PR 1: Snapshot & Canon** | `01-pr1-snapshot-canon.patch` | `P1 + P2 + P7` | `dev` (`8a26e59a`) | 184 / 65 / 1,330 | `snapshot()` **3.28×**, `from_snapshot()` **3.82×**, `canon::digest` **1.11×** (1 alloc), `rollout --verify` **1.45×**, V3 **1.35×** |
| **PR 2: `debug_set_hand` & `Rng` CoW** | `02-pr2-debug-hand-rng-cow.patch` | `P3 + P4` | `dev` (`8a26e59a`) | 185 / 65 / 1,330 | `debug_set_hand` **5.16×** (`0` allocs), `clone` **1.29×**, `Rng` **352 → 56 B**, V3 **1.12×** (**1.61×** with PR 1) |
| **PR 3: Scoring, HandSummary & Fast Paths** | `03-pr3-scoring-fast-paths.patch` | `P5 + P6 + P9 + P10` | `PR 1 + PR 2` | 194 / 65 / 1,330 | `rollout 100k --deep` **+14.9%**, `PlayHand` **2.03×–2.36×**, `score_bounds_v2` **1.53×**, V3 **1.96×** cumulative |
| **PR 4: CoW `Areas` & `BossCounts`** | `04-pr4-cow-areas-boss-counts.patch` | `P8` | `PR 3` | 195 / 65 / 1,330 | `clone` **2.39×** (**3.10×** vs base, `-98.6%` B), `clone_from` **4.32×**, `score_bounds_v2` **1.56×**, V3 **2.12×–2.16×** cumulative |

1. **Fork release (`garfield-oo7/jackdaw-balatro`, since `TylerFlar/jackdaw-balatro` is archived):**
   - All 4 verified branches are pushed to `garfield-oo7/jackdaw-balatro`: `perf/snapshot-and-canon` (PR 1), `perf/debug-hand-and-rng-cow` (PR 2), `perf/scoring-and-fast-paths` (PR 3, standalone on `dev`), and `perf/cow-areas-and-boss-counts` (PR 4, stacked on PR 2 + PR 3).
   - Opening PRs against `garfield-oo7/jackdaw-balatro:dev` runs the full upstream GitHub Actions CI matrix (Linux/Windows Rust + Python 3.12–3.14) and can cut a clean community fork release (`v1.3.1-perf` / `v1.3.0+perf`).
2. **Adopting in `balatro_rl` training:**
   - Because upstream `TylerFlar/jackdaw-balatro` is archived and will not release a `v1.3.1`, adopting these speedups in `balatro_rl` requires building from `garfield-oo7/jackdaw-balatro` (decided explicitly by the owner after or alongside the No-AO baseline, with an approved new venv).
