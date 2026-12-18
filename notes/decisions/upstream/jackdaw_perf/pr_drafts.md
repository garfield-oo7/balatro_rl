# Draft Upstream Pull Requests for `TylerFlar/jackdaw-balatro`

Per upstream `CONTRIBUTING.md`, each PR targets the `dev` branch, passes `cargo fmt --all --check`, `cargo clippy --all-targets -- -D warnings`, and `cargo test`, keeps `#![forbid(unsafe_code)]`, and preserves exact game behavior and floating-point bit identity.

Each patch file in `patches/` corresponds to one independent (or sequentially stacked) PR below. All timing numbers come from 5-repeat unprofiled release runs (`bench_raw.txt`, median [min, max], Apple Silicon MacBook) on the exact base→commit pair for each PR; allocation counts are from `alloc_stats` on an early `SelectingHand` state (`ALLOC01`, 0 jokers, no Lucky cards).

---

## PR 1: `perf(core): avoid re-serializing serde_json::Value subtrees in snapshot::export`
- **Patch file:** `patches/0001-perf-core-avoid-re-serializing-serde_json-Value-subt.patch`
- **Standalone?** Yes (applies cleanly on `v1.3.0` / `8a26e59a`).

### Draft PR Body
**Summary**
`Game::snapshot()` previously built nested JSON objects with `serde_json::json!({ ... })`. When a value passed to `json!` is already a `serde_json::Value`, `serde_json` serializes that `Value` back through `serde::Serialize` and reconstructs every child `Map` and `Vec`. Face-down areas also cloned each `Card` just to export `facing: "front"`.

This PR replaces those calls in `crates/jackdaw-core/src/snapshot.rs` with a local `obj!` macro that moves `Value` directly into `serde_json::Map::new()`, and adds `card_json_with(c, force_front)` so face-down areas set `"front"` directly without cloning `Card` or mutating the map afterward.

**Why**
Downstream RL wrappers and verification harnesses call `Game::snapshot()` heavily (for example during shop-state inspection and `--verify` round-trips). Eliminating the redundant re-serialization removes ~60% of allocations in snapshot export with zero change to the emitted JSON.

**Benchmarks (`8a26e59a → PR 1`, 5 repeats, median [min, max])**
- `Game::snapshot()` (ante-2, 4-joker `SelectingHand` state): **212.3 µs** [212.0, 215.4] → **77.0 µs** [76.7, 77.6] (**2.76× faster**, -63.7%)
- `Game::snapshot()` heap allocations (`ALLOC01`): **8,893 → 3,548 allocs/op** (-60.1%), **895 KB → 372 KB** (-58.4%)
- `canon::digest(&game.snapshot())`: **334.4 µs → 195.3 µs** (**1.71× faster**)

**Verification**
- `cargo fmt --all --check`, `cargo clippy --all-targets -- -D warnings`, `cargo test --release` (all 183 upstream tests pass, 1 ignored `perf` test).
- Canonical digest and `rollout --deep --verify` hash match `8a26e59a` identically.

---

## PR 2: `perf(core): cut allocations in snapshot::import, canon::digest, and Base::front_for`
- **Patch file:** `patches/0002-perf-core-cut-allocations-in-snapshot-import-canon-d.patch`
- **Standalone?** Applies cleanly on PR 1 (or standalone on `8a26e59a` with minor context around `snapshot.rs`).

### Draft PR Body
**Summary**
Three small allocation cleanups in snapshot import, card front lookup, and canonical hashing:
1. `snapshot.rs`: Build error paths lazily via a borrowed `Path<'a>` enum instead of eagerly formatting `String` paths on every field read in `Obj` (note: `modifiers` and `orbital_choices` still format error paths on import); track seen keys in a 48-slot inline array (spilling to `Vec` only above 48 distinct keys) with O(1) `done()` check; short-circuit empty `extra` objects in `extra_from`.
2. `card.rs`: Replace `format!("{suit}_{rank}")` + hash lookup in `Base::front_for` with a static `[[Option<CardId>; 13]; 4]` lookup table (`FRONT_BY_SUIT_RANK`).
3. `canon.rs`: Skip sorting keys into a `Vec` when a `serde_json::Map`'s keys are already sorted (always true for the default `BTreeMap` backing), and stream canonical bytes directly into SHA-256 through a stack-buffered `HashSink`.

**Benchmarks (`PR 1 → PR 2`, 5 repeats, median [min, max])**
- `Game::from_snapshot(&val)` (ante-2, 4-joker state): **278.8 µs** [277.6, 279.9] → **75.2 µs** [75.0, 76.1] (**3.71× faster**, -73.0%)
- `Game::from_snapshot(&val)` heap allocations (`ALLOC01`): **7,145 → 45 allocs/op** (-99.4%), **373 KB → 54 KB** (-85.5%)
- `canon::digest(&snap)` [isolated on pre-built snapshot]: **335 → 1 alloc/op** (-99.7%), **158 KB → 64 B** (-99.96%), with an isolated wall-time trade-off of **117.6 µs** [116.4, 118.6] → **130.3 µs** [130.0, 130.7] (+10.8% / +12.7 µs) from streaming small chunks into SHA-256 rather than serializing into a single heap `Vec<u8>`. *(Happy to drop the `HashSink` part if maintainers prefer optimizing `canon::digest` for wall time over peak heap!)*

**Verification**
- `cargo fmt --all --check`, `cargo clippy --all-targets -- -D warnings`, `cargo test --release` (all 183 upstream tests pass).
- All 52 suit/rank pairs map identically to the generated card table; `rollout --deep --verify` hash matches `8a26e59a` identically.

---

## PR 3: `perf(core): move cards in place in Game::debug_set_hand`
- **Patch file:** `patches/0003-perf-core-move-cards-in-place-in-Game-debug_set_hand.patch`
- **Standalone?** Yes (applies cleanly on `v1.3.0` / `8a26e59a`).

### Draft PR Body
**Summary**
`Game::debug_set_hand` previously removed every card from `hand` and `deck` into temporary `Vec<Card>` buffers and re-inserted them, allocating ~66 KB and rebuilding arena slots and indices on every call.

This PR adds `Areas::set_hand_from_deck(&mut self, ids: &[u32])` to validate all IDs up front (leaving state untouched on any error) and move cards between `hand` and `deck` slot lists in place without removing them from the arena, preserving sort IDs, remaining-deck-then-displaced-hand order, facing, wheel, view epoch, and forced-highlight behavior.

**Benchmarks (`PR 2 → PR 3`, 5 repeats, median [min, max])**
- `clone_from + debug_set_hand(8)` (warmed reuse): **2,543.5 ns** [2,507.9, 2,553.9] → **557.5 ns** [540.1, 577.8] (**4.56× faster**)
- `clone + debug_set_hand(8)` (fresh clone): **2,861.0 ns** [2,829.7, 2,878.2] → **691.4 ns** [684.0, 700.8] (**4.14× faster**)
- `debug_set_hand(8)` [isolated allocs, `ALLOC01`]: **8.0 allocs / 66,240 B → 0.0 allocs / 0 B**

**Verification**
- `cargo fmt --all --check`, `cargo clippy --all-targets -- -D warnings`, `cargo test --release` (all 183 upstream tests pass, including `debug::tests::set_hand_is_the_snapshot_edit` and `debug::tests::set_hand_refuses_and_leaves_the_game`).

---

## PR 4: `perf(core): share Rng seed cache and stream map CoW and avoid redundant BTreeMap clones`
- **Patch file:** `patches/0004-perf-core-share-Rng-seed-cache-and-stream-map-CoW-an.patch`
- **Standalone?** Yes (applies cleanly on `v1.3.0` / `8a26e59a`).

### Draft PR Body
**Summary**
When cloning `Game` (inside transactional `Game::step` rollback, search/lookahead rollouts, or `clone_from`), `Rng` previously copied 352 bytes including its immutable seed tail cache (`[f64; 32]`) and cloned its entire `HashMap<String, f64>` of RNG streams even when the cloned game never touched RNG (for example evaluating a plain hand play). `GameState::clone_from` also re-cloned empty or unchanged `BTreeMap`/`BTreeSet` fields.

This PR:
1. Stores `Rng`'s immutable seed+tail cache in `Arc<SeedCache>` and its stream map in `Arc<StreamMap>` with `Arc::make_mut` copy-on-write on stream mutation. `PartialEq for Rng` still compares `*self.streams == *other.streams` by value (no pointer shortcut) so `NaN` stream states keep exact `PartialEq` semantics (`r != r.clone()`).
2. In `GameState::clone_from`, `Sets::clone_from`, and `ConsumeableUsage::clone_from`, skips cloning unchanged `BTreeMap`/`BTreeSet` fields — using standard equality for float-free maps (`orbital_choices`, `banned_keys`) and bit-exact `f64::to_bits()` equality for float-bearing maps (`by_key`, `totals`, `pool_flags`, `modifiers`) so `-0.0` vs `+0.0` sign bits are never lost.
3. Adds two regression unit tests: `rng::tests::cloned_nan_stream_remains_unequal` and `state::tests::clone_from_preserves_signed_zero_bits_in_maps`.

**Benchmarks (`PR 3 → PR 4`, 5 repeats, median [min, max])**
- `size_of::<Rng>()`: **352 B → 56 B** (-84.1%); `size_of::<Game>()`: **3,288 B → 2,992 B** (-9.0%)
- `Game::clone` (fresh, ante-2 state with 35 RNG streams): **493.1 ns** [470.3, 524.8] → **378.7 ns** [373.9, 411.1] (**1.30× faster**, -23.2%); allocs (`ALLOC01`): **9 → 7** (22.1 KB → 19.5 KB)
- `Game::clone_from` (warmed reuse): **359.1 ns** [353.4, 363.1] → **293.4 ns** [279.1, 296.3] (**1.22× faster**, -18.3%); allocs (`ALLOC01`): **2 → 0** (313 B → 0 B)
- `clone + Game::step(PlayHand 5)` (transactional): **2,428.1 ns → 2,135.2 ns** (-12.1%)
- Upstream `rollout 100000 --deep` (5 interleaved rounds, paired `PR 3 → PR 4`): **+1.15%** [+0.55%, +2.24%] (**266,859 → 269,899 steps/s**, checksum `96532` identical)
- Trade-off: `Game::new_run` adds 2 `Arc` allocations (`11 → 13` allocs, 23.8 KB → 24.2 KB; timing flat at 2,634 → 2,652 ns), and an RNG-mutating step on a shared clone detaches `Arc<StreamMap>` once via CoW.

**Verification**
- `cargo fmt --all --check`, `cargo clippy --all-targets -- -D warnings`, `cargo test --release` (185 passed, 0 failed, 1 ignored).
- Preserves `Send + Sync` and `#![forbid(unsafe_code)]`.

---

## PR 5: `perf(core): optimize PlayHand scoring dispatch, hand_eval, draw_cards_flipped, and sort_hand`
- **Patch file:** `patches/0005-perf-core-optimize-PlayHand-scoring-dispatch-hand_ev.patch`
- **Standalone?** Yes (applies cleanly on `v1.3.0` / `8a26e59a` or on top of PR 1–4).

### Draft PR Body
**Summary**
Targeted hot-path speedups for `PlayHand` evaluation and stepping, preserving exact evaluation order and floating-point bit identity:
1. **Static scoring-hook bitmask (`joker/mod.rs`, `scoring.rs`)**: Tag each `DISPATCH` entry with a `u16` bitmask of the scoring hooks it implements (`HOOK_*`), verified across all 150 joker keys by `joker::tests::score_hooks_match_all_joker_keys`. `evaluate_play` scans `areas.jokers()` once for both hooks and passive flags (`Four Fingers`, `Shortcut`, `Smeared Joker`, `Splash`), plus `areas.consumables()` for the 4 passive flags only so accepted snapshots with passive jokers in `areas.consumables` still match `Game::has_joker_center` (verified by `scoring::tests::passive_joker_in_consumables_area_still_applies`). Empty hook phases are skipped in O(1), card own-effects stay on the stack (lazy `joker_effects` allocation), `card_effects` uses a stack `[bool; 16]` (spilling to `Vec` for >16 cards), and inert held cards are skipped when no held-card joker hook is active.
2. **Action highlight validation (`action.rs`)**: Validate indices into a stack `Ids` first (leaving `rt.highlighted` unchanged on error) and reuse `rt.highlighted`'s buffer.
3. **Poker hand evaluation (`hand_eval.rs`)**: Bitwise-AND flush detection, bitmask straight early-rejection (verified across all 34,272 five-card rank multisets including rankless cards under all `Four Fingers` / `Shortcut` combinations), and rank-mask `get_x_same_all`.
4. **Drawing and sorting (`area.rs`, `flow.rs`)**: Slice/truncate fast path in `draw_cards_flipped` for `Draw::Next`, and a 16-card stack fast path in `sort_hand` (stable tie order, `Vec` fallback for >16 cards).

**Benchmarks (`PR 4 → PR 5`, 5 repeats, median [min, max])**
- `clone_from + step_in_place(PlayHand 5)` (warmed, ante-2 4-joker state): **1,584.4 ns** [1,572.6, 1,627.4] → **1,013.4 ns** [995.6, 1,063.0] (**1.56× faster**, -36.0%)
- `clone + step_in_place(PlayHand 5)` (fresh clone): **1,728.9 ns** [1,706.1, 1,753.3] → **1,173.5 ns** [1,141.7, 1,176.3] (**1.47× faster**, -32.1%)
- `clone + Game::step(PlayHand 5)` (transactional): **2,135.2 ns → 1,590.8 ns** (**1.34× faster**, -25.5%)
- Isolated heap allocations (`ALLOC01`, early hand, 0 jokers, no Lucky cards): `step_in_place(PlayHand 5)` **2 → 0 allocs** (332 B → 0 B); `step_in_place(Discard 3)` **1 → 0 allocs** (12 B → 0 B). *(Fresh clones, first-play event queue reserve, triggering jokers, and RNG-mutating cards still allocate as needed.)*
- Upstream `rollout 100000 --deep` (5 interleaved rounds, paired `PR 4 → PR 5`): **+4.53%** [+2.94%, +5.41%] (**269,899 → 282,861 steps/s**, checksum `96532` identical).

**Verification**
- `cargo fmt --all --check`, `cargo clippy --all-targets -- -D warnings`, `cargo test --release` (187 passed, 0 failed, 1 ignored).
- Exact match on `rollout 10000 --deep --verify` (`9f6829b17cda0fff`), all 65 enabled `balatro_native` fixture tests, and all 1,330 `nat v1/v2/v3` golden records (0 mismatches).
