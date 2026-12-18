# Draft Upstream Pull Requests for `TylerFlar/jackdaw-balatro`

Per upstream `CONTRIBUTING.md`, each PR targets the `dev` branch, passes `cargo fmt --all --check`, `cargo clippy --all-targets -- -D warnings`, and `cargo test`, keeps `#![forbid(unsafe_code)]`, and preserves exact game behavior, public struct APIs, and floating-point bit identity.

Each patch file in `patches/` corresponds to one PR below (`0001`–`0005` from Round 1; `0006`–`0010` from Round 2). All current cumulative and endpoint micro-benchmark numbers come from unprofiled pre-built release runs (`bench_raw.txt`, Apple Silicon MacBook); where an isolated Round 1 `base → P1` number is shown for PR 1, it cites commit `e3d079d1`'s `bench_raw.txt`. Allocation counts are from `alloc_stats` on an early `SelectingHand` state (`ALLOC01`, 0 jokers, no Lucky cards).

---

## PR 1: `perf(core): avoid re-serializing serde_json::Value subtrees in snapshot::export`
- **Patch file:** `patches/0001-perf-core-avoid-re-serializing-serde_json-Value-subt.patch`
- **Standalone?** Yes (applies cleanly on `v1.3.0` / `8a26e59a`).

### Draft PR Body
**Summary**
`Game::snapshot()` previously built nested JSON objects with `serde_json::json!({ ... })`. When a value passed to `json!` is already a `serde_json::Value`, `serde_json` serializes that `Value` back through `serde::Serialize` and reconstructs every child `Map` and `Vec`. Face-down areas also cloned each `Card` just to export `facing: "front"`.

This PR replaces those calls in `crates/jackdaw-core/src/snapshot.rs` with a local `obj!` macro that moves `Value` directly into `serde_json::Map::new()`, and adds `card_json_with(c, force_front)` so face-down areas set `"front"` directly without cloning `Card` or patching the map afterward.

**Benchmarks**
- Isolated `8a26e59a → PR 1` (Round 1 log at commit `e3d079d1`, `bench_raw.txt:159-162,198-201`): `Game::snapshot()` **2.76× faster** (`212.3 → 77.0 µs`), `canon::digest(&game.snapshot())` **1.71× faster**.
- Current log (`base → P5`, `bench_raw.txt` Section 10): `Game::snapshot()` **209.5 → 78.7 µs** (`8,893 → 3,548` allocs/op, `-60.1%`; `895 KB → 372 KB`, `-58.4%`).
- Interleaved 10k V3 rollout (`base → P1`, `bench_raw.txt` Section 6): **1.323×** paired median vs base.

**Verification**
- `cargo fmt --all --check`, `cargo clippy --all-targets -- -D warnings`, `cargo test --release`.
- Canonical digest and `rollout 10000 --deep --verify` hash (`9f6829b17cda0fff`) match `8a26e59a` identically.

---

## PR 2: `perf(core): cut allocations in snapshot::import, canon::digest, and Base::front_for`
- **Patch file:** `patches/0002-perf-core-cut-allocations-in-snapshot-import-canon-d.patch`
- **Standalone?** Applies cleanly on PR 1 (or standalone on `8a26e59a` with minor context around `snapshot.rs`).

### Draft PR Body
**Summary**
1. `snapshot.rs`: Build error paths lazily via a borrowed `Path<'a>` enum instead of eagerly formatting `String` paths on every field read in `Obj` (note: `modifiers` and `orbital_choices` still format error paths on import); track seen keys in a 48-slot inline array (spilling to `Vec` only above 48 distinct keys) with O(1) `done()` check; short-circuit empty `extra` objects in `extra_from`.
2. `card.rs`: Replace `format!("{suit}_{rank}")` + hash lookup in `Base::front_for` with a static `[[Option<CardId>; 13]; 4]` lookup table (`FRONT_BY_SUIT_RANK`).
3. `canon.rs`: Detect once per process via `OnceLock<bool>` (`map_is_sorted`) whether `serde_json::Map` is backed by `BTreeMap` (always UTF-8 sorted, default) or `IndexMap` (`preserve_order` enabled downstream), avoiding both temporary `Vec` sorting allocations and double map traversal; stream canonical bytes directly into `Sha256` through an L1-resident `1 KB` (16 SHA-256 blocks) `HashSink` with direct `write_str`/`write_num`/`write_tag_len` methods and a `#[cold]` flush path. Adds unit test `canon::tests::digest_matches_encode_and_unsorted_fallback`.

**Benchmarks (`base → P5` endpoint, `bench_raw.txt` Section A7)**
- `Game::from_snapshot(&val)`: **306.3 µs → 84.4 µs** (**3.63× faster**); allocs (`ALLOC01`): **7,145 → 47 allocs/op** (-99.3%), **373 KB → 54 KB** (-85.4%).
- `canon::digest(&snap)` [isolated]: **130.8 µs → 119.3 µs** (**1.10× faster**); allocs (`ALLOC01`): **335 → 1 alloc/op** (`158 KB → 64 B`, `-99.96%` heap bytes, `1 KB` stack).
- `canon::digest(&hand_game.snapshot())`: **370.1 µs → 203.5 µs** (**1.82× faster** at P5; **1.90× faster** at P10).

---

## PR 3: `perf(core): move cards in place in Game::debug_set_hand`
- **Patch file:** `patches/0003-perf-core-move-cards-in-place-in-Game-debug_set_hand.patch`
- **Standalone?** Yes (applies cleanly on `v1.3.0` / `8a26e59a`).

### Draft PR Body
**Summary**
`Game::debug_set_hand` previously removed every card from `hand` and `deck` into temporary `Vec<Card>` buffers and re-inserted them, allocating ~66 KB and rebuilding arena slots on every call. This PR adds `Areas::set_hand_from_deck(&mut self, ids: &[u32])` to validate all IDs up front (transactional on error) and move cards between `hand` and `deck` slot lists in place.

**Benchmarks (`base → P5` endpoint, `bench_raw.txt` Section 10)**
- `clone_from + debug_set_hand(8)`: **2,482.0 ns → 519.3 ns** (**4.78× faster**)
- `clone + debug_set_hand(8)`: **2,804.2 ns → 578.4 ns** (**4.85× faster**)
- `debug_set_hand(8)` [isolated allocs, `ALLOC01`]: **8.0 allocs / 66,240 B → 0.0 allocs / 0 B**

---

## PR 4: `perf(core): share Rng seed cache and stream map CoW and avoid redundant BTreeMap clones`
- **Patch file:** `patches/0004-perf-core-share-Rng-seed-cache-and-stream-map-CoW-an.patch`
- **Standalone?** Yes (applies cleanly on `v1.3.0` / `8a26e59a`).

### Draft PR Body
**Summary**
1. Store `Rng`'s immutable seed+tail cache in `Arc<SeedCache>` and its stream map in `Arc<StreamMap>` with `Arc::make_mut` copy-on-write on mutation. `PartialEq for Rng` compares `*self.streams == *other.streams` by value (no `Arc::ptr_eq` shortcut) so `NaN` streams keep exact `PartialEq` semantics.
2. In `GameState::clone_from`, `Sets::clone_from`, and `ConsumeableUsage::clone_from`, skip cloning unchanged `BTreeMap`/`BTreeSet` fields, using bit-exact `f64::to_bits()` equality for float-bearing maps so `-0.0` vs `+0.0` sign bits are preserved.
3. Adds unit tests `rng::tests::cloned_nan_stream_remains_unequal` and `state::tests::clone_from_preserves_signed_zero_bits_in_maps`.

**Benchmarks (`base → P5` endpoint, `bench_raw.txt` Section 10)**
- `size_of::<Rng>()`: **352 B → 56 B** (-84.1%); `size_of::<Game>()`: **3,288 B → 2,992 B**.
- `Game::clone` (fresh, 35 RNG streams): **474.2 ns → 384.8 ns** (allocs: 9 → 7); `Game::clone_from`: **350.5 ns → 254.4 ns** (allocs: 2 → 0).

---

## PR 5: `perf(core): optimize PlayHand scoring dispatch, hand_eval, draw_cards_flipped, and sort_hand`
- **Patch file:** `patches/0005-perf-core-optimize-PlayHand-scoring-dispatch-hand_ev.patch`
- **Standalone?** Yes (applies cleanly on `v1.3.0` / `8a26e59a`).

### Draft PR Body
**Summary**
1. `joker/mod.rs` & `scoring.rs`: Precompute a 10-bit `score_hooks` bitmask per joker center inside `DISPATCH` so `evaluate_play` skips scoring hook phases no held joker implements, while scanning both `areas.jokers` and `areas.consumables` for the four passive flags (`Four Fingers`, `Shortcut`, `Smeared Joker`, `Splash`) so accepted snapshots with passive jokers in `consumables` match `Game::has_joker_center`. Lazily allocate `joker_effects`.
2. `hand_eval.rs`: Compact `get_x_same_all` rank bitmask and `get_straight`/`get_flush` fast paths.
3. `area.rs` & `flow.rs`: Stack-allocated `taken` mask in `draw_cards_flipped` and `sort_hand` inline fast paths.
4. Adds unit tests `joker::tests::score_hooks_match_all_joker_keys` and `scoring::tests::passive_joker_in_consumables_area_still_applies`.

**Benchmarks (`base → P5` endpoint, `bench_raw.txt` Sections 8 & 10)**
- `clone + step_in_place(PlayHand 5)`: **1,827.6 ns → 1,170.6 ns** (**1.56× faster**); isolated allocs `2 → 0`.
- Upstream `rollout 100000 --deep` (5 interleaved rounds): **+8.0%** paired median (`269,756 → 291,605 steps/s`, identical checksum `96532`).

---

## PR 6: `perf(core): add direct PlayHand fast path, inline sort_hand, and u64 draw/permute masks`
- **Patch file:** `patches/0006-perf-core-add-direct-PlayHand-fast-path-inline-sort_.patch`
- **Standalone?** Builds on PR 5.

### Draft PR Body
**Summary**
In normal `SelectingHand` steps on standard blinds (no pending events, modifiers, tags, or play/draw-affecting bosses, and `hand_limit() >= 1.0`), `Action::PlayHand` previously highlighted cards into `rt.highlighted`, queued ~12 individual `Event`s into `rt.queue`, and settled them one by one.

This PR adds:
1. `Game::play_hand_fast` + `can_fast_play_hand` + `select_positions` + `evaluate_play_inner(defer_set_chips)`: refreshes `deck_limit` before drawing even when no tally-bearing card is held, moves played cards `Hand → Play`, scores them, moves `Play → Discard`, draws `Deck → Hand`, and sorts `Hand` directly without allocating `rt.highlighted` or `rt.queue`. Whenever any joker queues an event or a card shatters/is destroyed, it falls back seamlessly with the exact queue order `[AfterPlay, StateIncomplete, <queued events>]`.
2. `Areas::sort_hand_small` (2–16 cards) matching `flow::sort_hand`'s finite-nominal panic check and exact 1-card-prefix `partition_point` tie rule, `u64` visited bitmasks in `permute` and `draw_cards_flipped`, and a stack `sells` buffer + `has_update_cards` pre-scoring guard in `cards.rs`.
3. Adds unit tests for `sort_hand_small` prefix tie behavior (`1e30` equal nominals) and `NaN` nominal panic.

**Benchmarks (`P5 → P6`, `bench_raw.txt` Section 6)**
- Interleaved 10k V3 rollout (5 rounds): paired median ratio vs base **1.671× → 1.787×**.

---

## PR 7: `perf(core): hybrid sorted Map building in snapshot::export`
- **Patch file:** `patches/0007-perf-core-hybrid-sorted-Map-building-in-snapshot-exp.patch`
- **Standalone?** Builds on PR 1 (1-file patch touching only `snapshot.rs`).

### Draft PR Body
**Summary**
In `snapshot.rs`, replaces `obj!` on fixed-schema export objects with `obj_sorted!` (keys in strictly ascending order, verified by `debug_assert!`):
- Objects with `<= 11` keys fit in a single `BTreeMap` leaf node (`B = 6`, `CAPACITY = 11`), so direct `Map::insert` avoids node splits and extra staging buffers.
- Objects with `>= 12` keys use `Map::from_iter`'s dense bulk builder, packing 11 keys per leaf for fewer node allocations and faster `BTreeMap::drop`.
- Adds a `num(0.0)` fast path avoiding `Number::from_f64` for common zero fields.

**Benchmarks (`bench_raw.txt` Sections 6 & A7)**
- Interleaved 10k V3 rollout (`P6 → P7`, isolated commit delta): paired median ratio vs base **1.787× → 1.839×**.
- Combined `P5 → P10` endpoint for `Game::snapshot()`: **83.8 µs → 72.5 µs** (-13.5%, **3.25× faster than base**; Section 10 calm-load run: `78.7 → 70.8 µs`, `2.96×`).
- Trade-off (`P5 → P10` `alloc_stats` endpoint): `Game::snapshot()` net heap allocations rise by `+105` (`3,548 → 3,653` allocs, `372 KB → 456 KB` transient bytes) while reducing total export wall time.

---

## PR 8: `perf(core): copy-on-write Areas card arena, inline AreaList/HomeVec, and compact BossCounts`
- **Patch file:** `patches/0008-perf-core-copy-on-write-Areas-card-arena-inline-Area.patch`
- **Standalone?** Builds on PR 3 + PR 4 + PR 6.

### Draft PR Body
**Summary**
Cloning `Game` (inside transactional `Game::step` rollback or search/lookahead rollouts) previously deep-copied the entire `Areas::cards` arena (`52+ × 360 B ≈ 19–22 KB`) and cloned `Vec<u32>` for every non-empty area, even when a cloned board only mutates a handful of played/drawn cards before being dropped.

This PR makes `Areas` copy-on-write and allocation-light while keeping `#![forbid(unsafe_code)]` and all public APIs unchanged:
1. `Areas::cards: Arc<Vec<Card>>` with a cache-line-packed structure-of-arrays sparse overlay (`ov_mask: u64`, `ov_slots: [u16; 20]`, `ov: Vec<Card>`, `OV_HIGH` bit 63 for slots `>= 63`). Unshared games (`Arc::strong_count == 1`, `ov_mask == 0`) mutate `&mut [Card]` directly with zero overlay overhead. Shared clones store up to `OV_LIMIT = 20` card mutations in `ov` and materialize automatically above 20 or in `set_hand_from_deck`. Transactional `Game::step` calls `flush_if_unique()` after dropping the rollback copy so live games return to `ov_mask == 0`.
2. `AreaList` stores up to 8 card slots inline (covering Hand, Play, Jokers, Consumables, Shop, Pack, and small Discard with zero heap allocs) and larger areas (`Deck`) as `Arc<Vec<u32>> + len` so popping from the top of `Deck` during `PlayHand` never triggers CoW.
3. `HomeVec` stores up to 64 slot tags inline; `by_sort` is `Arc<Vec<u32>>`; `maybe_forced` avoids scanning all 56 cards in `clear_forced_selection` when no playing area has been mutably borrowed or received a forced card (marked on both playing-area mutable borrows and bulk `draw_cards_flipped` moves from non-playing into playing areas).
4. Read-only pre-checks in `eval_played_card` (non-Lucky cards), `lucky_trigger` clear, `settle_juice`, `end_round_body`, `end_round_final`, `set_debuff_at`, `update_cards`, and `load_card_passes` avoid materializing shared clones when nothing changes.
5. `BossCounts { present: u64, vals: [f64; BLINDS.len()] }` shrinks `BossCounts` from 480 B to 248 B (-232 B) while preserving every `f64` bit pattern (including `-0.0` and all NaN payloads, including signaling NaNs) and exact `PartialEq`.
6. Adds unit tests `area::tests::cow_overlay_high_slots_overflow_and_forced_selection` (including `PackCards → Hand` forced-selection tracking) and `state::tests::boss_counts_preserves_signed_zero_and_nan_eq` (including `-0.0`, qNaN, and sNaN `0x7FF4_0000_0000_0001`).

**Benchmarks (`bench_raw.txt` Sections 6 & 10)**
- Interleaved 10k V3 rollout (`P7 → P8`, isolated commit delta): paired median ratio vs base **1.839× → 1.965×**.
- Combined `P5 → P10` endpoint measurements:
  - `Game::clone` (fresh): **384.8 ns → 153.2 ns** (**3.10× vs base**); allocs (`ALLOC01`): **7 → 2** (`19,505 B → 313 B`, **-98.4%**).
  - `Game::clone_from` (warmed): **254.4 ns → 69.1 ns** (**5.07× vs base**, 0 allocs).
  - `clone + step_in_place(PlayHand 5)`: **1,170.6 ns → 661.3 ns** (**2.76× vs base**); allocs: **11 → 3** (`20,077 B → 3,913 B`).
  - `clone + Game::step(PlayHand 5)` (transactional): **1,615.7 ns → 854.1 ns** (**2.83× vs base**).
  - Trade-offs (`P5 → P10` endpoint): `ActionMask::compute (hand)` `21.9 → 26.7 ns` (`+4.8 ns`), `Encoder::encode (hand)` `176.8 → 183.4 ns` (`+6.6 ns`), `clone + debug_set_hand(8)` `578.4 → 687.9 ns` (still `4.08×` faster than `base` due to eager materialization for downstream clones).

---

## PR 9: `perf(core): add direct Discard fast path, HOOK_DISCARD, and PlayHand update_cards guard`
- **Patch file:** `patches/0009-perf-core-add-direct-Discard-fast-path-HOOK_DISCARD-.patch`
- **Standalone?** Builds on PR 6 + PR 8.

### Draft PR Body
**Summary**
1. Adds `HOOK_DISCARD` to `joker/mod.rs` (all 9 discard-reactive jokers: Green Joker, Burnt Joker, Faceless Joker, Mail-In Rebate, Trading Card, Castle, Hit the Road, Ramen, Yorick, plus Blueprint/Brainstorm).
2. Adds `Areas::discard_from_hand_positions`, `Game::can_fast_discard` (rejects active non-Small/Big blinds by `BlindId`, discard jokers, Purple Seals, cards with `base.is_none()`, `hand_limit() < 1.0` / `NaN`, `NaN`/negative counters, and `discard().len() + n > 500`), and `Game::discard_fast` (calling `update_deck_limit()` before drawing).
3. In `play_hand_fast`, calls `update_deck_limit()` pre-draw when `!had_update`, tracks `had_update`, `next_sort_id`, and joker+consumable counts so the post-play step refreshes only `deck_limit` when no tally-bearing card was held or created, and adds the `discard().len() + 5 <= 500` capacity guard.
4. Adds parity test `action::tests::fast_play_and_discard_match_queued_path_and_edited_boss_snapshot` covering fast-vs-queued parity, `bl_eye` + `boss: false`, `replace_state` deck-limit refresh, fractional `hand_size = 0.5`, and missing `base`.

**Benchmarks (`bench_raw.txt` Sections 6 & 10)**
- Interleaved 10k V3 rollout (`P8 → P9`, isolated commit delta): paired median ratio vs base **1.965× → 2.069×**.
- Combined `base → P10` endpoint for `clone + step_in_place(Discard 3)`: **1,079.4 ns → 775.0 ns** (**1.39× faster**).

---

## PR 10: `perf(core,env): compact HandSummary, single-pass round picks, 64-bit truncate13, and tight ActionTable::actions`
- **Patch file:** `patches/0010-perf-core-env-compact-HandSummary-single-pass-round-.patch`
- **Standalone?** Largely standalone (minor context with PR 5/PR 8/PR 9 in `scoring.rs`, `round.rs`, `joker/mod.rs`).

### Draft PR Body
**Summary**
Four self-contained engine and Gym env optimizations that speed up both search/lookahead scoring and upstream `rollout --deep`:
1. **`HandSummary` (`hand_eval.rs`, `scoring.rs`, `joker/mod.rs`, `blind.rs`, `card.rs`)**: `evaluate_play_inner` previously materialized `EvalCards` and a full `HandInfo` (`PokerHands`) on every hand, even though scoring and most jokers do not inspect `ctx.poker_hands`. Adds a compact `HandSummary` evaluated directly from `Cards<'_>` (validating `c.base.as_ref().expect("get_nominal on a playing card")` on every card to preserve original panic behavior on missing-base cards, while skipping `get_nominal` divisions on Pair+ hands and `flush_suits` when `len < need`), a `HOOK_USES_HANDS` bit in `DISPATCH` so `Scoring` builds `Option<PokerHands>` only when a held joker queries `ctx.poker_hands` (leaving `pub struct Ctx<'a>`'s public fields completely unchanged), a `BL_SMALL | BL_BIG | None` fast path in `blind_debuff_hand`, and a branchless `Card::flush_suits`.
2. **Single-pass `reset_round_picks` (`round.rs`, `run.rs`)**: Builds the non-stone playing-card sort-id bitmap once per round/new-run instead of 3 times for `idol`, `mail`, and `castle` (preserving exact RNG call order `"idol"`, `"mail"`, `"anc"`, `"cas"`).
3. **64-bit `lua::truncate13` fast path (`lua.rs`)**: For `shift <= 63` (~99.95% of uniform `[0, 1)` RNG draws), computes `q`, `rem`, and `half` with 64-bit shifts/masks instead of 128-bit variable shifts and subtracts — bit-identical.
4. **Tight bit-loop in `ActionTable::actions` (`jackdaw-env/src/gym.rs`)**: Iterates set bits directly with `trailing_zeros` / `bits &= bits - 1` without closure iterator indirection.
5. Adds sampled parity tests `hand_eval::tests::summary_from_cards_matches_get_poker_hand_info`, `hand_eval::tests::summary_from_cards_panics_on_missing_base_even_with_pair`, and `lua::tests::truncate13_fast_path_is_bit_exact`.

**Benchmarks (`bench_raw.txt` Sections 6–9)**
- Interleaved 10k V3 rollout (`P9 → P10`, isolated commit delta): paired median ratio vs base **2.069× → 2.141×**; 25k A/B paired median **2.156×** (`4,676.9 → 10,038.1 steps/s`).
- Upstream `rollout 100000 --deep` (5 interleaved rounds): **+12.8% paired median** (`269,756 → 306,273 steps/s`, up from `+8.0%` at P5; identical checksum `96532`).
- Upstream `rollout 10000 --deep --verify` (3 alternating pairs, Section A6 at `05b99a4`): **35,704 → 54,016 steps/s** (**1.51× faster**; identical `verify hash 9f6829b17cda0fff`, checksum `9603`).

**Verification (full stack P1–P10 at `05b99a4`, logged in `bench_raw.txt` Sections A1–A7)**
- `cargo fmt --all --check`, `cargo clippy --all-targets -- -D warnings`: **PASS**
- `jackdaw` `cargo test --release -- --test-threads=2`: **195 passed, 0 failed, 1 ignored**
- `balatro_native` `cargo test --release -- --test-threads=2`: **65 passed, 0 failed, 1 ignored**
- Golden records (`notes/decisions/upstream/jackdaw_130/g2/golden_130.jsonl`): **1,330 / 1,330 checked, 0 mismatches**
- `rollout 10000 --deep --verify`: identical `verify hash 9f6829b17cda0fff` (checksum `9603`)
- `profile_v3 300 --repeats 1 --verify`: identical checksum `ebd4fc0efe325fab`
