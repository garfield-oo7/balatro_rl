# Ready-to-Submit Pull Requests for `jackdaw-balatro` (Fork `garfield-oo7/jackdaw-balatro`)

> **Upstream archive notice (checked 2026-12-18 20:25 SGT):** `TylerFlar/jackdaw-balatro` was **archived (read-only) on 2026-12-16 03:45:16Z (`11:45 SGT`)**, so GitHub rejects new PRs against `TylerFlar/jackdaw-balatro`. All 4 verified branches are already pushed to `garfield-oo7/jackdaw-balatro` (`perf/snapshot-and-canon`, `perf/debug-hand-and-rng-cow`, `perf/scoring-and-fast-paths`, `perf/cow-areas-and-boss-counts`) and can be opened against `garfield-oo7/jackdaw-balatro:dev` to run the full CI matrix and maintain a community performance fork.

Per upstream `CONTRIBUTING.md`, every PR targets the **`dev`** branch, includes an `"Unreleased"` bullet in `CHANGELOG.md`, keeps `#![forbid(unsafe_code)]`, preserves all public APIs, field types, struct-update syntax, error messages, and floating-point bit identity, and was independently verified on its own (`cargo fmt --all --check`, `cargo clippy --all-targets -- -D warnings`, `cargo test --release`, `balatro_native` `cargo test --release`, 1,330/1,330 golden rows, and `rollout 10000 --deep --verify` hash `9f6829b17cda0fff`).

All 4 single-PR `.patch` files live in `upstream_prs/` (while the granular 10-commit audit trail remains in `patches/`). All per-PR isolated and cumulative benchmarks come from pre-built fat-LTO release binaries logged in `bench_4prs.txt` (with calm-load end-to-end 25k A/B and 100k `rollout` numbers also logged in `bench_raw.txt`).

## Submission Order Summary

| PR | Branch / Patch | Base | Combines | Rust Files | Net Diff (code) | Standalone Gain |
| --- | --- | --- | --- | ---: | ---: | --- |
| **PR 1** | `upstream_prs/01-pr1-snapshot-canon.patch` | `dev` (`8a26e59a`) | `P1 + P2 + P7` | 3 | `+781 / -411` | `snapshot()` **3.28×**, `from_snapshot()` **3.82×**, `canon::digest` **1.11×** (`335 → 1` alloc), `rollout --verify` **1.45×**, V3 **1.35×** |
| **PR 2** | `upstream_prs/02-pr2-debug-hand-rng-cow.patch` | `dev` (`8a26e59a`) | `P3 + P4` | 4 | `+409 / -155` | `debug_set_hand` **5.16×** (`0` allocs), `Game::clone` **1.29×**, `Rng` **352 → 56 B**, V3 **1.12×** (**1.61×** with PR 1) |
| **PR 3** | `upstream_prs/03-pr3-scoring-fast-paths.patch` | `PR 1 + PR 2` | `P5 + P6 + P9 + P10` | 13 | `+1,932 / -289` | `rollout 100k --deep` **+14.9%**, `PlayHand` **2.03×–2.36×**, `score_bounds_v2` **1.53×**, V3 **1.96×** cumulative |
| **PR 4** | `upstream_prs/04-pr4-cow-areas-boss-counts.patch` | `PR 3` | `P8` | 7 | `+1,407 / -220` | `Game::clone` **2.39×** (**3.10×** vs base, `-98.6%` B), `clone_from` **4.32×** (**5.07×** vs base), `score_bounds_v2` **1.56×**, V3 **2.12×–2.16×** cumulative |

*PR 1 and PR 2 touch zero shared Rust files and can be opened against `dev` in parallel on Day 1.*

---

## PR 1: `perf(core): speed up snapshot export/import and canonical digest`
- **Target branch:** `dev`
- **Patch file:** `upstream_prs/01-pr1-snapshot-canon.patch` (applies cleanly on `8a26e59a`)
- **Can open immediately on `dev`?** Yes (zero overlap with PR 2's Rust files).

### Draft PR Body

**Summary**
Speeds up `Game::snapshot()`, `Game::from_snapshot()`, and `canon::digest()` with zero game-rule changes, keeping snapshots, error paths, and SHA-256 digests bit-identical:

1. **Snapshot export (`crates/jackdaw-core/src/snapshot.rs`):**
   - Replaces `serde_json::json!({ ... })` on already-constructed `Value` subtrees (which re-serialized every nested `Map`/`Vec`) with a hybrid `obj_sorted!` macro whose key order is checked by `debug_assert!`: direct `Map::insert` for `<= 11` keys (fits in one `BTreeMap` leaf node) and `Map::from_iter`'s dense bulk builder for `>= 12` keys, plus a `num(0.0)` fast path.
   - Adds `card_json_with(c, force_front)` so face-down areas export `"front"` directly without cloning `Card` or patching the map afterward.
2. **Snapshot import (`snapshot.rs`, `card.rs`):**
   - Builds error paths lazily via a borrowed `Path<'a>` enum instead of eagerly formatting `String` paths on every field read in `Obj` (`modifiers` and `orbital_choices` retain their existing error formatting), tracks seen keys in a 48-slot inline array (spilling to `Vec` only above 48 keys) with O(1) `done()`, and short-circuits empty `extra` objects.
   - Replaces `format!("{suit}_{rank}")` + hash lookup in `Base::front_for` with a static `[[Option<CardId>; 13]; 4]` lookup table (`FRONT_BY_SUIT_RANK`).
3. **Canonical digest (`crates/jackdaw-core/src/canon.rs`):**
   - Detects once per process (`OnceLock<bool>` `map_is_sorted()`) whether `serde_json::Map` iterates keys in UTF-8 byte order (`BTreeMap`, default) or insertion order (`IndexMap`, if `serde_json/preserve_order` is enabled downstream), avoiding both per-map `Vec` sorting allocations and double tree walks.
   - Streams canonical bytes into `Sha256` through an L1-resident `1 KB` (`16 × 64 B` SHA-256 blocks) `HashSink` with direct `write_str`/`write_num`/`write_tag_len` methods and a `#[cold]` flush path.
   - Adds unit test `canon::tests::digest_matches_encode_and_unsorted_fallback` covering special floats (`-0.0`, `NaN`, `±inf`), strings larger than the `1 KB` buffer, a real `Game::new_run` snapshot, and both sorted and unsorted paths.

**Benchmarks (isolated `v1.3.0 8a26e59a → PR 1`, pre-built fat-LTO release binaries, `bench_4prs.txt`)**
- `Game::snapshot()`: **3.28× faster**; heap allocs (`ALLOC01`): **8,893 → 3,653 allocs/op** (`895 KB → 456 KB`).
- `Game::from_snapshot(&val)`: **3.82× faster**; heap allocs (`ALLOC01`): **7,145 → 45 allocs/op** (`373 KB → 54 KB`).
- `canon::digest(&snap)` [isolated]: **1.11× faster**; heap allocs (`ALLOC01`): **335 → 1 alloc/op** (`158 KB → 64 B`, `1 KB` stack).
- `canon::digest(&game.snapshot())`: **1.97× faster**.
- Upstream `rollout 10000 --deep --verify` (3 rounds): **1.45× faster** (`verify hash 9f6829b17cda0fff` identical).

**Verification**
- `cargo fmt --all --check`, `cargo clippy --all-targets -- -D warnings`: **PASS**
- `cargo test --release`: **184 passed, 0 failed, 1 ignored**
- `rollout 10000 --deep --verify`: identical `verify hash 9f6829b17cda0fff`, `checksum 9603`
- Downstream `balatro_native` tests (`65 passed`) and golden replay (`1,330/1,330`, `0` mismatches): **PASS**

---

## PR 2: `perf(core): move cards in place in debug_set_hand and share Rng CoW on clone`
- **Target branch:** `dev`
- **Patch file:** `upstream_prs/02-pr2-debug-hand-rng-cow.patch` (applies cleanly on `8a26e59a`)
- **Can open immediately on `dev`?** Yes (zero overlap with PR 1's Rust files; only `CHANGELOG.md` line 9 overlaps if opened simultaneously).

### Draft PR Body

**Summary**
Cuts allocations and copy overhead in `Game::debug_set_hand`, `Game::clone`, and `Game::clone_from` while preserving all public APIs, error semantics, and floating-point bit identity:

1. **In-place `Game::debug_set_hand` (`area.rs`, `debug.rs`):**
   - `Game::debug_set_hand` previously removed every card from `hand` and `deck` into temporary `Vec<Card>` buffers and re-inserted them (~66 KB allocated per call). Adds `Areas::set_hand_from_deck(&mut self, ids: &[u32])` to validate all IDs up front (transactional on error) and move cards between `hand` and `deck` slot lists in place.
2. **Copy-on-write `Rng` & bit-exact `GameState::clone_from` (`rng.rs`, `state.rs`):**
   - Stores `Rng`'s immutable seed+tail cache in `Arc<SeedCache>` and its stream map in `Arc<StreamMap>` with `Arc::make_mut` copy-on-write on mutation. `PartialEq for Rng` compares `*self.streams == *other.streams` by value (no `Arc::ptr_eq` shortcut) so `NaN` streams preserve exact `PartialEq` semantics.
   - In `GameState::clone_from`, `Sets::clone_from`, and `ConsumeableUsage::clone_from`, skips cloning unchanged `BTreeMap`/`BTreeSet` fields, using bit-exact `f64::to_bits()` equality for float-bearing maps so `-0.0` vs `+0.0` sign bits are preserved.
   - Adds unit tests `rng::tests::cloned_nan_stream_remains_unequal` and `state::tests::clone_from_preserves_signed_zero_bits_in_maps`.

**Benchmarks (isolated `v1.3.0 8a26e59a → PR 2`, pre-built fat-LTO release binaries, `bench_4prs.txt`)**
- `clone_from + debug_set_hand(8)`: **5.16× faster**; allocs (`ALLOC01`): **10 → 0 allocs/op** (`66.6 KB → 0 B`).
- `clone + debug_set_hand(8)`: **4.74× faster**; allocs (`ALLOC01`): **22 → 7 allocs/op** (`88.9 KB → 19.5 KB`).
- `Game::clone` (fresh, 35 RNG streams): **1.29× faster** (allocs `9 → 7`); `Game::clone_from` (warmed): **1.23× faster** (allocs `2 → 0`).
- `size_of::<Rng>()`: **352 B → 56 B** (`-84.1%`); `size_of::<Game>()`: **3,288 B → 2,992 B** (`-296 B`).

**Verification**
- `cargo fmt --all --check`, `cargo clippy --all-targets -- -D warnings`: **PASS**
- `cargo test --release`: **185 passed, 0 failed, 1 ignored**
- `rollout 10000 --deep --verify`: identical `verify hash 9f6829b17cda0fff`, `checksum 9603`
- Downstream `balatro_native` tests (`65 passed`) and golden replay (`1,330/1,330`, `0` mismatches): **PASS**

---

## PR 3: `perf(core,env): speed up scoring dispatch, PlayHand/Discard fast paths, HandSummary, and truncate13`
- **Target branch:** `dev` (rebased after PR 1 & PR 2 merge; completely decoupled from PR 4)
- **Patch file:** `upstream_prs/03-pr3-scoring-fast-paths.patch` (applies cleanly on `PR 1 + PR 2`)

### Draft PR Body

**Summary**
Speeds up the core stepping, hand-evaluation, scoring, and Gym action-table hot paths with **zero trade-offs** on non-cloning workloads (`+14.9%` on `rollout 100000 --deep` and `>2×` faster `PlayHand` steps), preserving all public struct fields (`pub struct joker::Ctx<'a>` unchanged) and exact game behavior:

1. **Scoring hook dispatch & passive-flag scan (`joker/mod.rs`, `scoring.rs`):**
   - Precomputes `score_hooks` (including `HOOK_DISCARD` and `HOOK_USES_HANDS`) per joker center in `DISPATCH` so `evaluate_play` skips scoring hook phases no held joker implements and only constructs `Option<PokerHands>` in `Scoring` when a held joker inspects `ctx.poker_hands`.
   - Scans both `areas.jokers` and `areas.consumables` for the four passive flags (`Four Fingers`, `Shortcut`, `Smeared Joker`, `Splash`) so accepted snapshots with passive jokers in `consumables` match `Game::has_joker_center`. Lazily allocates `joker_effects`.
2. **Compact `HandSummary` & `hand_eval` (`hand_eval.rs`, `blind.rs`, `card.rs`, `scoring.rs`):**
   - Evaluates played hands directly from `Cards<'_>` into a compact `HandSummary` without building `EvalCards` or full `PokerHands` tables, skipping `get_nominal` divisions on Pair+ hands and `flush_suits` when `len < need` while checking `c.base.as_ref().expect("get_nominal on a playing card")` on every card to preserve original panic behavior on missing-base cards.
   - Adds a `BL_SMALL | BL_BIG | None` fast path in `blind_debuff_hand` and branchless `Card::flush_suits`.
3. **Direct `PlayHand` & `Discard` fast paths (`action.rs`, `area.rs`, `cards.rs`, `flow.rs`):**
   - On standard blinds (no pending events, modifiers, tags, play/draw/discard-affecting bosses or jokers, Purple Seals, missing-base cards, fractional `hand_limit() < 1.0`, or `discard().len() > 500`), executes `PlayHand` and `Discard` directly without populating `rt.highlighted` or queuing ~12 `Event`s, refreshing `deck_limit` pre-draw (`update_deck_limit`) and falling back seamlessly with exact queue order whenever an event is queued or a card shatters/is destroyed.
   - Adds `Areas::sort_hand_small` (2–16 cards, matching `flow::sort_hand`'s finite-nominal panic check and exact 1-card-prefix `partition_point` tie rule), `u64` visited bitmasks in `permute` and `draw_cards_flipped`, and a stack `sells` buffer + `has_update_cards` guard in `cards.rs`.
4. **Round picks, 64-bit `lua::truncate13`, and `ActionTable::actions` (`round.rs`, `run.rs`, `lua.rs`, `jackdaw-env/src/gym.rs`):**
   - Builds the non-stone sort-id bitmap once per round/new-run in `reset_round_picks` for `idol`, `mail`, `ancient`, and `castle` in exact RNG order.
   - Adds a bit-exact 64-bit fast path in `lua::truncate13` for `shift <= 63` (~99.95% of uniform `[0, 1)` RNG draws).
   - Tightens `ActionTable::actions` with a direct `trailing_zeros` / `bits &= bits - 1` bit-loop.
5. **Regression & sampled parity tests added (9 new tests):** `joker::tests::score_hooks_match_all_joker_keys`, `scoring::tests::passive_joker_in_consumables_area_still_applies`, `area::tests::sort_hand_small_preserves_prefix_tie_rule`, `area::tests::sort_hand_small_panics_on_nan_nominal`, `action::tests::fast_play_and_discard_match_queued_path_and_edited_boss_snapshot` (covering `bl_eye` + `boss: false`, `replace_state` deck-limit refresh, fractional `hand_size = 0.5`, and missing `base`), `hand_eval::tests::summary_from_cards_matches_get_poker_hand_info`, `hand_eval::tests::summary_from_cards_panics_on_missing_base_even_with_pair`, and `lua::tests::truncate13_fast_path_is_bit_exact`.

**Benchmarks (isolated `PR 1+2 → PR 3`, pre-built fat-LTO release binaries, `bench_4prs.txt`)**
- Upstream `rollout 100000 --deep` (5 interleaved rounds vs `base`): **+14.9% paired median** (`[+14.1%, +16.3%]`, identical checksum `96532`).
- `clone_from + step_in_place(PlayHand 5)`: **2.36× faster** (allocs `2 → 0`).
- `clone + step_in_place(PlayHand 5)`: **2.03× faster**; `clone + Game::step(PlayHand 5)` (tx): **1.76× faster**.
- `clone + step_in_place(Discard 3)`: **1.09× faster** (isolated discard allocs `1 → 0`).
- Downstream `score_bounds_v2`: **1.53× faster**; `compute_discard_menu_v2`: **1.63× faster**; V3 rollout: **1.23× on top of PR 1+2** (**1.96× cumulative vs `base`**).

**Verification**
- `cargo fmt --all --check`, `cargo clippy --all-targets -- -D warnings`: **PASS**
- `cargo test --release`: **194 passed, 0 failed, 1 ignored**
- `rollout 10000 --deep --verify`: identical `verify hash 9f6829b17cda0fff`, `checksum 9603` (**1.51×** vs `base`)
- Downstream `balatro_native` tests (`65 passed`) and golden replay (`1,330/1,330`, `0` mismatches): **PASS**

---

## PR 4: `perf(core): copy-on-write Areas card arena, inline AreaList/HomeVec, and compact BossCounts`
- **Target branch:** `dev` (rebased after PR 3 merges; cleanly isolated so its trade-off can be weighed independently)
- **Patch file:** `upstream_prs/04-pr4-cow-areas-boss-counts.patch` (applies cleanly on `PR 3`)

### Draft PR Body

**Summary**
Makes `Areas` copy-on-write and shrinks `BossCounts` so cloning `Game` (inside transactional `Game::step` rollback or search/lookahead rollouts) avoids deep-copying the ~20 KB card arena when only a few cards are mutated before drop, while keeping `#![forbid(unsafe_code)]` and all public APIs unchanged:

1. **Copy-on-write `Areas` (`area.rs`, `cards.rs`, `game.rs`, `round.rs`, `scoring.rs`, `action.rs`):**
   - Stores `Areas::cards` as `Arc<Vec<Card>>` with a cache-line-packed SoA sparse overlay (`ov_mask: u64`, `ov_slots: [u16; 20]`, `ov: Vec<Card>`, `OV_HIGH` bit 63 for slots `>= 63`, automatic materialization above `OV_LIMIT = 20` and in `set_hand_from_deck`). Unshared games (`Arc::strong_count == 1`, `ov_mask == 0`) mutate `&mut [Card]` directly. Transactional `Game::step` calls `flush_if_unique()` after dropping the rollback copy so live games return to `ov_mask == 0`.
   - `AreaList` stores up to 8 card slots inline and larger areas (`Deck`) as `Arc<Vec<u32>> + len` so popping from `Deck` during `PlayHand` never triggers CoW. `HomeVec` stores up to 64 slot tags inline; `by_sort` is `Arc<Vec<u32>>`.
   - Tracks `maybe_forced` conservatively across both playing-area mutable borrows and bulk `draw_cards_flipped` moves from non-playing into playing areas.
   - Adds read-only pre-checks in `eval_played_card` (non-Lucky cards), `lucky_trigger` clear, `settle_juice`, `end_round_body`, `end_round_final`, `set_debuff_at`, `update_cards`, and `load_card_passes` so shared clones avoid unnecessary copies.
2. **Compact `BossCounts` (`state.rs`):**
   - Replaces `[Option<f64>; 30]` (480 B) with `{ present: u64, vals: [f64; BLINDS.len()] }` (248 B, `-232 B`), preserving every `f64` bit pattern (including `-0.0` and all NaN payloads including signaling NaN `0x7FF4_0000_0000_0001`) and exact `PartialEq`.
3. **Tests added:** `area::tests::cow_overlay_high_slots_overflow_and_forced_selection` (high slots `> 63`, overlay overflow, `PackCards → Hand` forced selection, and `sort_hand_small` `1e30` ties) and `state::tests::boss_counts_preserves_signed_zero_and_nan_eq` (`-0.0`, qNaN, and sNaN).

**Benchmarks (isolated `PR 3 → PR 4`, pre-built fat-LTO release binaries, `bench_4prs.txt`)**
- `Game::clone` (fresh): **2.39× faster on top of PR 3** (**3.10× vs `base`**); allocs (`ALLOC01`): **7 → 2** (`19,505 B → 313 B`, **-98.4%**).
- `Game::clone_from` (warmed): **4.32× faster on top of PR 3** (**5.07× vs `base`**, `0` allocs).
- `clone + Game::step(PlayHand 5)` (transactional): **1.41× faster on top of PR 3** (**2.83× vs `base`**).
- `clone + step_in_place(PlayHand 5)`: **1.27× faster on top of PR 3** (**2.76× vs `base`**); allocs `8 → 3` (`19.5 KB → 3.9 KB`).
- Downstream `score_bounds_v2`: **1.56× faster on top of PR 3** (**2.55× vs `base`**); `compute_discard_menu_v2`: **1.24× faster on top of PR 3** (**2.44× vs `base`**); V3 rollout: **1.065× on top of PR 3** (**2.12×–2.16× cumulative vs `base`**).
- **Explicit trade-off:** `Cards<'a>` carries the sparse-overlay fields, adding ~`+5 ns` to `ActionMask::compute (hand)` and trimming non-cloning `rollout 100000 --deep` from `+14.9%` (PR 3) to `+11.0%`–`+12.8%` vs `base`, and `clone + debug_set_hand(8)` is ~`12%` slower than PR 3 (still `4.08×` faster than `base`) due to eager materialization for downstream clones. `Areas` grows `336 → 616 B`, offset by `Rng` (`-296 B`) and `BossCounts` (`-232 B`), leaving `Game` `3,040 B` (`-248 B` smaller than `base`).

**Verification**
- `cargo fmt --all --check`, `cargo clippy --all-targets -- -D warnings`: **PASS**
- `cargo test --release`: **195 passed, 0 failed, 1 ignored**
- `rollout 10000 --deep --verify`: identical `verify hash 9f6829b17cda0fff`, `checksum 9603` (**1.51×** vs `base`)
- Downstream `balatro_native` tests (`65 passed`) and golden replay (`1,330/1,330`, `0` mismatches): **PASS**
