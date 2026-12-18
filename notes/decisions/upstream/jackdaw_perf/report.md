# Upstream `jackdaw` 1.3.0 Performance Audit & Proposed Patches

**Date:** 2026-12-18 (SGT)
**Target upstream repo:** `https://github.com/TylerFlar/jackdaw-balatro`
**Pinned version / base commit:** `v1.3.0` (`8a26e59a9675eb4bb63a3ae94ca9cf43f1e6e975`, 5 Dec 2026)
**Worktree / branch:** `jackdaw-perf` (from `origin/main` `f1009eb2`)
**Local jackdaw patch branch:** `perf` (head `34476d3`, 5 commits on top of `8a26e59a`)
**Review:** Audited by GPT-6.3-Astra (`notes/decisions/advisor/jackdaw_perf_astra_r1.md`); all 3 code blockers and all 4 report/benchmark blockers resolved below.

---

## 1. Upstream Status After v1.3.0

Checked via the GitHub API on 2026-12-18:
- `main` head: `8a26e59a9675eb4bb63a3ae94ca9cf43f1e6e975` (`v1.3.0`, 5 Dec 2026) — **0 commits after 1.3.0**.
- `dev` head: `8a26e59a9675eb4bb63a3ae94ca9cf43f1e6e975` — **0 commits after 1.3.0**.
- Open PRs: **0**. Open issues: **0**.
- Releases: `v1.3.0` is the latest release.

Nothing faster has landed upstream since our pinned 1.3.0 bundle. Per upstream `CONTRIBUTING.md`, PRs target `dev`, must pass `cargo fmt --all --check`, `cargo clippy --all-targets -- -D warnings`, and `cargo test`, and keep `#![forbid(unsafe_code)]`.

---

## 2. Where `balatro_native` Calls `jackdaw` (and Where Time Actually Goes)

Auditing `native/crates/balatro_native/src/` (read-only; untouched here) shows five hot call patterns into `jackdaw`:

1. **V3 shop observation (`shop::shop_refs_v3`, `shop.rs:844-855`)**: called from `NativeEnv::augment_shop` on every step when `shop_actions` is enabled. On non-shop phases (`SelectingHand`, `BlindSelect`, `RoundEval`), it allocates its output vectors and returns early **without** snapshotting. On `Shop` and `PackOpening` steps (**33.2%** of steps in our 25,000-step heuristic V3 rollout), it calls `game.snapshot()`, serializing the entire `GameState` to a `serde_json::Value` tree and dropping it right after reading.
2. **Discard-menu rollouts (`discard::compute_discard_menu_v2`, `discard.rs:398-413`)**: runs on `SelectingHand` steps when discards remain and no cards are hidden (`g.allowed && open`; skipped on hidden hands and when `discards_left == 0`). For each candidate discard action and simulated draw (`discard_draws=6`), it calls `game.clone()` → `game.debug_set_hand(&ids)` → `bounds::score_bounds_v2(...)`.
3. **Play-hand scoring bounds (`bounds::score_bounds_v2` / `Scorer::play`, `bounds.rs:194-204`)**: runs on `SelectingHand` steps (and inside every discard-menu draw). For each candidate hand combo, it clones `board`, parses a JSON `Action::PlayHand(...)`, and runs `step_in_place(&action)`.
4. **Main stepping (`engine::step_in_place`, `engine::reset_game`)**: `Game::new_run`, `Game::step_in_place` (PlayHand, Discard, Shop buy/sell/reroll/pack), `ActionMask::compute`, `Encoder::encode`, `StateSummary::of`.
5. **Fixture/golden checks (`engine::state_hash`, `Game::from_snapshot`)**: calls `canon::digest(&game.snapshot())` and `Game::from_snapshot(&val)` during fixture replay, golden verification, and upstream `rollout --verify`.

### CPU Sample Profile of a Realistic V3 Rollout (macOS `sample` at 1 ms)

Using our deterministic heuristic V3 driver (`harness/src/bin/profile_v3.rs`, untouched `balatro_native`, V3 config: `honest_menu=true`, `discard_menu=true`, `discard_draws=6`, `shop_actions=true`, `obs_version=V3`, `shop_visit_cap=20`, `hand_cap=32`), we took 1 ms stack profiles on baseline (`8a26e59a`, 3,089 samples) and after all 5 patches (2,247 samples):

| Call-tree bucket (sampled, 1 ms) | Baseline (`8a26e59a`) | Post-patches | Notes |
| --- | ---: | ---: | --- |
| `NativeEnv::augment` total (menu/bounds/discard) | **59.9%** (1,849/3,089) | **72.1%** (1,621/2,247) | `compute_discard_menu_v2` is 52.6% → 64.0% (1,626 → 1,439 samples); `Scorer::bounds` is 1.7% → 2.6% |
| `NativeEnv::augment_shop` total (`shop_refs_v3`) | **35.9%** (1,108/3,089) | **21.6%** (485/2,247) | Snapshotting runs only on `Shop`/`PackOpening` steps (33.2% of steps) |
| &nbsp;&nbsp;↳ `snapshot::export` (building `Value` tree) | 32.3% (997/3,089) | 16.0% (359/2,247) | Cut by Patch 1 (`2.76×` faster export) |
| &nbsp;&nbsp;↳ Dropping `serde_json::Value` tree | 3.0% (92/3,089) | 4.7% (106/2,247) | Combined snapshot build+drop = 35.3% baseline → **20.7%** post |
| &nbsp;&nbsp;↳ Shop feature encoding & output buffer allocs | 0.6% (19/3,089) | 0.9% (20/2,247) | Remains even if `balatro_native` reads `GameState` directly |
| Main step / masks / encode / other | **4.2%** (132/3,089) | **6.3%** (141/2,247) | `ActionMask::compute` (22 ns), `Encoder::encode` (177 ns), `StateSummary::of` (2.1 ns) are already 0-alloc |

*Note on sampling vs timing:* Stack profiles (`sample`) are used only to locate hotspots; all speed numbers below come from separate **unprofiled**, pre-built, repeated/interleaved release runs (`bench_raw.txt`).

---

## 3. Summary of the 5 Proposed Upstream Patches

All 5 patches live in `notes/decisions/upstream/jackdaw_perf/patches/` (`git format-patch 8a26e59a..perf`), keep `#![forbid(unsafe_code)]`, and preserve all public APIs, field types, error semantics, and bit-exact float behavior.

### End-to-End V3 `NativeEnv` Rollout Throughput (Untouched `balatro_native`)

Measured with pre-built release binaries (no compilation between runs, 1 timing core, `< 2 GB` RAM; raw log in `bench_raw.txt`, `uptime` load averages `1.45–1.69`).

#### A. 6-way interleaved commit sweep (10,000 steps × 5 interleaved rounds, `base → P1 → P2 → P3 → P4 → P5`)
Every commit ran once per round in the same load window (319 episodes, 868 blinds, max ante 3, 3,338 post-step `Shop`/`PackOpening` snapshots = 33.4%, identical reward checksum `f280e4b3dab22b1a`):

| Revision | Commit | Summary | Median steps/s | [Min, Max] | Step Δ (vs prev) | Cumulative (vs base) |
| --- | --- | --- | ---: | --- | ---: | ---: |
| `base` | `8a26e59a` | Upstream `v1.3.0` | **4,982.4** | [4,876.0, 5,024.2] | baseline | 1.00× |
| `P1` | `273f78e` | Direct `Map` build in `snapshot::export` | **6,490.3** | [6,248.5, 6,559.1] | **+30.3%** | **1.30×** (+30.3%) |
| `P2` | `f03ddd9` | `snapshot::import` / `canon::digest` / `Base::front_for` | **6,483.4** | [6,323.2, 6,584.8] | -0.1% *(unused in V3 step)* | **1.30×** (+30.1%) |
| `P3` | `32efe00` | In-place `Areas::set_hand_from_deck` for `debug_set_hand` | **7,304.2** | [7,181.2, 7,524.4] | **+12.7%** | **1.47×** (+46.6%) |
| `P4` | `4158542` | CoW `Arc` in `Rng` + bit-exact skip in `GameState::clone_from` | **7,792.1** | [7,524.9, 7,836.6] | **+6.7%** | **1.56×** (+56.4%) |
| `P5` | `34476d3` | `PlayHand` scoring hooks, `hand_eval`, `draw_cards_flipped`, `sort_hand` | **8,444.1** | [8,318.4, 8,461.2] | **+8.4%** | **1.69×** (+69.5%) |

#### B. Alternating A/B headline check (25,000 steps × 5 alternating pairs `base` vs `P5`)
800 episodes, 2,181 blinds, max ante 3, 8,292 post-step `Shop`/`PackOpening` snapshots (33.2%), identical reward checksum `75111d90732dfbfc`:
- `base (8a26e59a)`: median **4,897.0 steps/s** [4,735.7, 4,909.7]
- `P5 (34476d3)`: median **8,281.8 steps/s** [8,190.6, 8,315.5]
- **Speedup: 1.69× (+69.1%)**; paired ratios across all 5 pairs: `1.672×, 1.690×, 1.691×, 1.697×, 1.756×` (median **1.691×**).
- `--verify` mode (300 steps, hashing full obs, masks, rewards, and `state_hash` every 20 steps): `base` and `P5` produce identical checksum `ebd4fc0efe325fab`.

### Upstream `jackdaw-env` `rollout` Example (No `balatro_native` Wrapper)

#### A. Normal rollout (`rollout 100000 --deep`, 5 interleaved rounds across `base, P3, P4, P5`)
6,113 episodes, best ante 7, identical checksum `96532` (note: `rollout.rs:116` drops cut reasons and sums reward + `obs[0]` + `mask[0]`, so this checksum is a smoke check, not full-state parity):
- `base (8a26e59a)`: median **264,876 steps/s** [251,476, 268,115]
- `P3 (32efe00)`: median **266,859 steps/s** [254,039, 269,131] (paired `base → P3`: +0.58% [+0.38%, +1.65%])
- `P4 (4158542)`: median **269,899 steps/s** [259,728, 270,611] (paired `P3 → P4`: **+1.15%** [+0.55%, +2.24%])
- `P5 (34476d3)`: median **282,861 steps/s** [267,362, 284,414] (paired `P4 → P5`: **+4.53%** [+2.94%, +5.41%]; paired `base → P5`: **+6.32%** [+5.50%, +7.84%])

#### B. Verification stress check (`rollout 10000 --deep --verify`, 3 alternating pairs `base` vs `P5`)
Upstream marks `--verify` as a correctness check that round-trips `snapshot -> from_snapshot -> canon::digest` on non-terminal steps (628 episodes, best ante 5, identical verify hash `9f6829b17cda0fff`, checksum `9603`):
- `base (8a26e59a)`: median **40,350 steps/s** [39,884, 40,542]
- `P5 (34476d3)`: median **53,612 steps/s** [53,339, 53,622] (paired median **+32.9%** [+32.2%, +33.7%])

---

## 4. Detailed Patch Breakdown (Per-Commit Timing & Allocations)

All micro-benchmarks below use `harness/src/bin/micro_bench.rs --repeats 5` on a single harvested mid-game `SelectingHand` state (`ante=2, jokers=4, hand=8, deck=44, rng_streams=35`; median [min, max] in ns/op). All heap allocation counts use `harness/src/bin/alloc_stats.rs` on an early `SelectingHand` state (`seed="ALLOC01"`, 0 jokers, no Lucky cards; `[isolated]` counts strictly inside the target operation after setup).

**Allocation scope caveat:** `alloc_stats` measures a clean early-blind hand with 0 jokers and no Lucky cards. On a fresh `Game::clone()`, area vectors are always allocated; on the first `PlayHand` of a fresh `Game`, `Runtime::queue` reserves capacity once; a triggering joker allocates into `joker_effects`; and a Lucky Card (or any RNG-advancing effect) detaches the CoW `Arc<StreamMap>` on first mutation.

### Patch 1 — `0001-perf-core-avoid-re-serializing-serde_json-Value-subt.patch` (`8a26e59a → 273f78e`)
- **What changed (`crates/jackdaw-core/src/snapshot.rs`)**:
  - Replaced `serde_json::json!({ ... })` (which serialized every nested `Value` back through `serde::Serialize` and rebuilt every `Map`/`Vec`) with a local `obj! { "k" => v, ... }` macro that moves `Value` directly into `serde_json::Map::new()`.
  - Added `card_json_with(c, force_front)` so face-down areas export `facing: "front"` directly without cloning a `Card` and patching its JSON map afterward.
- **Measured impact (`base 8a26e59a → P1 273f78e`)**:
  - `Game::snapshot()`: **212.3 µs** [212.0, 215.4] → **77.0 µs** [76.7, 77.6] (**2.76× faster**, -63.7%)
  - `Game::snapshot()` allocs (`ALLOC01`): **8,893 → 3,548 allocs/op** (-60.1%), **895,175 → 372,231 bytes/op** (-58.4%)
  - `canon::digest(&hand_game.snapshot())`: **334.4 µs → 195.3 µs** (**1.71× faster**)
  - V3 10k interleaved rollout: **4,982.4 → 6,490.3 steps/s (+30.3%)**

### Patch 2 — `0002-perf-core-cut-allocations-in-snapshot-import-canon-d.patch` (`273f78e → f03ddd9`)
- **What changed (`snapshot.rs`, `card.rs`, `canon.rs`)**:
  - `snapshot.rs`: Replaced eager `format!("{path}.{key}")` allocations in `Obj` readers with a zero-alloc linked `Path<'a>` enum formatted lazily on error (note: `modifiers` and `orbital_choices` still format error paths during import). Replaced `Obj::seen: Vec<&'static str>` + linear `done()` scan with a 48-slot inline array + `seen_count` O(1) unknown-key check (spilling to `Vec` only if an object has >48 distinct keys). Added early return in `extra_from` when the `extra` object is empty.
  - `card.rs`: Replaced `format!("{suit}_{rank}")` + hash lookup in `Base::front_for` with a static `[[Option<CardId>; 13]; 4]` lookup table (`FRONT_BY_SUIT_RANK`).
  - `canon.rs`: Added a sorted-key fast path (`is_sorted`) skipping `Vec` allocation/sort on already-sorted `BTreeMap`-backed `serde_json::Map`s, and a stack-buffered streaming `HashSink` for `canon::digest`.
- **Measured impact (`P1 273f78e → P2 f03ddd9`)**:
  - `Game::from_snapshot(&val)`: **278.8 µs** [277.6, 279.9] → **75.2 µs** [75.0, 76.1] (**3.71× faster**, -73.0%)
  - `Game::from_snapshot(&val)` allocs (`ALLOC01`): **7,145 → 45 allocs/op** (-99.4%), **372,973 → 54,060 bytes/op** (-85.5%)
  - `canon::digest(&snap)` [isolated on pre-built snapshot]: allocs **335 → 1 alloc/op** (-99.7%), heap **158,192 → 64 bytes/op** (-99.96%), with an isolated wall-time trade-off of **117.6 µs** [116.4, 118.6] → **130.3 µs** [130.0, 130.7] (+10.8% / +12.7 µs) because streaming small chunks into SHA-256 trades ~13 µs for eliminating 158 KB of temporary serialization buffers. Combined `canon::digest(&hand_game.snapshot())` from `base → P2` still drops **334.4 → 208.7 µs (1.60× faster)**, and `rollout --verify` improves **+32.9%** across the stack.

### Patch 3 — `0003-perf-core-move-cards-in-place-in-Game-debug_set_hand.patch` (`f03ddd9 → 32efe00`)
- **What changed (`area.rs`, `debug.rs`)**:
  - Previously `Game::debug_set_hand` removed every hand and deck card one by one into temporary `Vec<Card>`s and pushed them back, allocating ~66 KB and rebuilding `Areas`'s arena/index maps.
  - Added `Areas::set_hand_from_deck(&mut self, ids: &[u32])` which validates every ID first (zero state mutation on error) and then updates `hand`/`deck` slot lists and card area/facing flags directly in place, keeping existing arena slots and sort IDs intact.
- **Measured impact (`P2 f03ddd9 → P3 32efe00`)**:
  - `clone_from + debug_set_hand(8)` (warmed): **2,543.5 ns** [2,507.9, 2,553.9] → **557.5 ns** [540.1, 577.8] (**4.56× faster**)
  - `clone + debug_set_hand(8)` (fresh): **2,861.0 ns** [2,829.7, 2,878.2] → **691.4 ns** [684.0, 700.8] (**4.14× faster**)
  - `debug_set_hand(8)` [isolated allocs, `ALLOC01`]: **8.0 allocs / 66,240 B → 0.0 allocs / 0 B**
  - `balatro_native::discard::compute_discard_menu_v2 (draws=6)`: **396.9 µs** [392.5, 400.3] → **335.0 µs** [328.6, 343.6] (**1.18× faster**, -15.6%)
  - V3 10k interleaved rollout: **6,483.4 → 7,304.2 steps/s (+12.7%)**

### Patch 4 — `0004-perf-core-share-Rng-seed-cache-and-stream-map-CoW-an.patch` (`32efe00 → 4158542`)
- **What changed (`rng.rs`, `state.rs`)**:
  - Wrapped `Rng`'s immutable seed+tail cache in `Arc<SeedCache>` and its `HashMap<String, f64>` stream map in `Arc<StreamMap>` with `Arc::make_mut` copy-on-write on stream mutation. `PartialEq for Rng` compares `*self.streams == *other.streams` by value (no pointer shortcut) so `NaN` stream states preserve Rust `PartialEq` semantics (`r != r.clone()`), verified by new unit test `rng::tests::cloned_nan_stream_remains_unequal`.
  - In `GameState::clone_from`, `Sets::clone_from`, and `ConsumeableUsage::clone_from`: skip `BTreeMap`/`BTreeSet` `clone_from` when source and destination are already equal — using exact equality for float-free maps (`orbital_choices`, `banned_keys`) and **bit-exact** `f64::to_bits()` comparison (`btree_eq_by` / `LuaValue::bits_eq`) for float-bearing maps (`by_key`, `totals`, `pool_flags`, `modifiers`), so `-0.0` vs `+0.0` sign bits are never lost, verified by new unit test `state::tests::clone_from_preserves_signed_zero_bits_in_maps`.
- **Measured impact (`P3 32efe00 → P4 4158542`)**:
  - Struct sizes: `size_of::<Rng>()` **352 B → 56 B** (-84.1%); `size_of::<Game>()` **3,288 B → 2,992 B** (-9.0%)
  - `Game::clone` (fresh): **493.1 ns** [470.3, 524.8] → **378.7 ns** [373.9, 411.1] (**1.30× faster**, -23.2%); allocs (`ALLOC01`): **9 → 7** (22,144 → 19,505 B)
  - `Game::clone_from` (warmed): **359.1 ns** [353.4, 363.1] → **293.4 ns** [279.1, 296.3] (**1.22× faster**, -18.3%); allocs (`ALLOC01`): **2 → 0** (313 → 0 B)
  - `clone + Game::step(PlayHand 5)` (transactional): **2,428.1 ns → 2,135.2 ns** (-12.1%)
  - `clone + step_in_place(Discard 3)`: **1,102.3 ns → 959.9 ns** (-12.9%)
  - `score_bounds_v2`: **15.73 µs → 14.62 µs** (-7.1%); `compute_discard_menu_v2`: **335.0 µs → 312.7 µs** (-6.6%)
  - V3 10k interleaved rollout: **7,304.2 → 7,792.1 steps/s (+6.7%)**
  - Upstream `rollout 100000 --deep` (5 interleaved rounds, paired `P3 → P4`): **+1.15%** [+0.55%, +2.24%] (**266,859 → 269,899 steps/s**)
  - Trade-off: `Game::new_run` adds 2 `Arc` allocations (`11 → 13` allocs, 23,848 → 24,192 B; timing unchanged at 2,634 → 2,652 ns).
- **Rejected experiment (not included)**: We also tested replacing `Vec` inside `Areas` (`SlotList` / `HomeVec` inline enum wrappers + `Arc<Vec<u32>>` `by_sort`). That cut `Game::clone` from 7 to 4 allocs, but enum dispatch on every `card(id)` lookup slowed `step_in_place(PlayHand 5)` by ~160 ns and regressed both V3 rollout and upstream `rollout`. Reverted.

### Patch 5 — `0005-perf-core-optimize-PlayHand-scoring-dispatch-hand_ev.patch` (`4158542 → 34476d3`)
- **What changed (`joker/mod.rs`, `scoring.rs`, `hand_eval.rs`, `action.rs`, `area.rs`, `flow.rs`)**:
  - `joker/mod.rs`: Added a static `u16` scoring-hook bitmask (`HOOK_*`) to every `DISPATCH` table entry (`center_score_hooks(center)`), checked for all 150 joker keys by `joker::tests::score_hooks_match_all_joker_keys`.
  - `scoring.rs`:
    - Combined joker passive flags (`Four Fingers`, `Shortcut`, `Smeared Joker`, `Splash`) and `hooks` into a single pass over `areas.jokers()`, plus a pass over `areas.consumables()` for the 4 passive flags only so accepted snapshots with jokers in `areas.consumables` still match `Game::has_joker_center` (verified by new unit test `scoring::tests::passive_joker_in_consumables_area_still_applies`).
    - Gate empty scoring hook phases (`Before`, `Repetition` play/hand, `Individual` play/hand, `DestroyingCard`, `OtherJoker`, `RemovePlayingCards`, `After`, `DebuffedHand`) on `hooks & HOOK_* != 0`.
    - Keep each card's own `Effect` on the stack and allocate `joker_effects: Vec<Effect>` lazily (0 allocs when no joker triggers).
    - Use a stack `[bool; 16]` for `card_effects` (spilling to `Vec` only when `hand.len() > 16`) and skip held-card loops when neither the card nor any joker hook can trigger on held cards.
  - `action.rs`: Validate `PlayHand`/`Discard` indices into stack `Ids` first (leaving `rt.highlighted` untouched on error) and reuse `rt.highlighted`'s buffer.
  - `hand_eval.rs`: Bitwise-AND flush check, bitmask straight early-rejection (checked by Astra across all 34,272 five-card rank multisets including rankless cards across both `Four Fingers` and `Shortcut` flags with 0 false rejections), and rank-mask `get_x_same_all`.
  - `area.rs`: Slice/truncate fast path in `draw_cards_flipped` for `Draw::Next`.
  - `flow.rs`: 16-card stack fast path in `sort_hand` (stable sort matching exact tie order; falls back to `Vec` when `hand.len() > 16`).
- **Measured impact (`P4 4158542 → P5 34476d3`)**:
  - `clone_from + step_in_place(PlayHand 5)` (warmed): **1,584.4 ns** [1,572.6, 1,627.4] → **1,013.4 ns** [995.6, 1,063.0] (**1.56× faster**, -36.0%; cumulative vs `base` 1,656.7 ns: **1.63×**)
  - `clone + step_in_place(PlayHand 5)` (fresh): **1,728.9 ns** [1,706.1, 1,753.3] → **1,173.5 ns** [1,141.7, 1,176.3] (**1.47× faster**, -32.1%; cumulative vs `base` 1,829.8 ns: **1.56×**)
  - `clone + Game::step(PlayHand 5)` (tx): **2,135.2 ns → 1,590.8 ns** (**1.34× faster**, -25.5%; cumulative vs `base` 2,450.4 ns: **1.54×**)
  - Isolated allocs (`ALLOC01`, early hand, 0 jokers, no Lucky cards): `step_in_place(PlayHand 5)` **2 → 0 allocs** (332 → 0 B); `step_in_place(Discard 3)` **1 → 0 allocs** (12 → 0 B); `clone_from + step_in_place(PlayHand 5)` **2 → 0 allocs** (vs `base` **4 → 0**). Fresh `clone + step_in_place(PlayHand 5)` is **12 → 11 allocs** (vs `base` **14 → 11**).
  - `balatro_native::bounds::score_bounds_v2`: **14.62 µs → 10.28 µs** (**1.42× faster** from P4; **1.55×** from `base` 15.90 µs)
  - `balatro_native::discard::compute_discard_menu_v2`: **312.7 µs → 228.5 µs** (**1.37× faster** from P4; **1.73×** from `base` 396.0 µs)
  - V3 10k interleaved rollout: **7,792.1 → 8,444.1 steps/s (+8.4%)**
  - Upstream `rollout 100000 --deep` (5 interleaved rounds, paired `P4 → P5`): **+4.53%** [+2.94%, +5.41%] (**269,899 → 282,861 steps/s**; cumulative `base → P5` paired **+6.32%** [+5.50%, +7.84%])

---

## 5. Verification & Parity Evidence

| Check | Scope & what it verifies | Result on `perf` (`34476d3`) |
| --- | --- | --- |
| `jackdaw` formatting & lint | `cargo fmt --all --check` and `cargo clippy --all-targets -- -D warnings` (default workspace members, `#![forbid(unsafe_code)]`) | **PASS** (0 warnings) |
| `jackdaw` test suite | `cargo test --release -- --test-threads=2` across `jackdaw-core`, `jackdaw-data`, `jackdaw-env`, `jackdaw-bot`, `xtask` (183 upstream tests + 2 new tests in P4 + 2 new tests in P5) | **187 passed, 0 failed, 1 ignored** (`jackdaw-core/tests/perf.rs`) |
| `balatro_native` test suite | `cd native && cargo test --release -- --test-threads=2` across 17 test binaries + 1 empty doctest runner (all fixture replays, injected branches, vector parity, combos, discard, shop, pyint, nprng) | **65 passed, 0 failed, 1 ignored** (`F_speed_rust_only`) |
| Golden record replay (`golden_130.jsonl`, sha256 `6a502b05`) | `harness/src/bin/verify_golden.rs` replays all **1,330** `nat v1/v2/v3` rows (**72 resets + 1,258 steps**), checking every observation tensor's 24-hex SHA-256 hash, action mask 24-hex SHA-256 hash, full canonical state hash `sh`, bit-exact `f64::to_bits` reward, `te/tr`, `seed`, `ep` | **1,330 / 1,330 matched, 0 mismatches** |
| Upstream `rollout 10000 --deep --verify` | Snapshot → `from_snapshot` → canonical digest roundtrip across non-terminal steps of 628 episodes (best ante 5) | Verify hash `9f6829b17cda0fff` & checksum `9603` **identical** to `8a26e59a` |
| `profile_v3 300 --verify` & `25000` | 300-step full obs/mask/reward/`state_hash` hash + 25,000-step (800-episode) reward-bits hash | Checksums `ebd4fc0efe325fab` & `75111d90732dfbfc` **identical** to `8a26e59a` |
| Targeted edge-case unit tests + Astra static audit | Signed-zero `-0.0` vs `+0.0` `clone_from`, `NaN` `Rng::eq`, passive jokers in `areas.consumables`, all 150 joker hook keys, plus Astra's 34,272-case enumeration of 5-card rank multisets for `hand_eval` | **All pass**; 0 remaining code blockers |

**Scope limits (honest accounting):** Automated replay covers 1,330 golden records, 65 `balatro_native` fixture tests, 187 `jackdaw` tests, and 10,000 `--verify` steps — it does not exhaustively simulate every possible joker/boss/edition combination in Balatro. Confidence on uncovered edge cases rests on preserving exact floating-point operation order in `scoring.rs`, static verification of all 150 joker dispatches and 34,272 hand-eval rank multisets, and targeted regression tests for the edge cases Astra identified.

---

## 6. Observations for the `balatro_native` Performance Thread (Informational Only)

We did **not** edit `native/crates/balatro_native`. Two caller-side opportunities remain visible in our post-patch profile:
1. **`shop::shop_refs_v3`** (`shop.rs:854`): on `Shop` and `PackOpening` steps (33.2% of steps in our V3 rollout), `snapshot::export` + `Value` drop still accounts for **20.7%** of post-patch CPU samples even after Patch 1 sped export up 2.76×. Reading `GameState` fields directly instead of building/dropping a JSON `Value` tree would avoid that work (the remaining ~0.9% feature encoding and output-buffer allocation stays).
2. **`bounds::Scorer::play`** (`bounds.rs:194-204`): clones and drops `board` per candidate hand (`11` allocs on a fresh `clone + PlayHand 5` even after Patch 5, plus JSON `Action::from_json` and owned result construction). Reusing a scratch `Game` via `clone_from` (0 allocs on warmed reuse after Patch 4) and passing a typed `Action::PlayHand` directly avoids fresh-clone allocations and JSON parsing.

---

## 7. Reproducing Every Measurement

All standalone benchmark and verification drivers are committed under `notes/decisions/upstream/jackdaw_perf/harness/` (`Cargo.toml`, `src/bin/{alloc_stats,micro_bench,profile_v3,verify_golden}.rs`), and the full raw output log is committed at `notes/decisions/upstream/jackdaw_perf/bench_raw.txt`. Example commands (2 build cores, separate `CARGO_TARGET_DIR` so the repo stays clean):

```bash
export PATH="$HOME/.cargo/bin:$PATH"
CARGO_TARGET_DIR=/tmp/jd_perf_target CARGO_BUILD_JOBS=2 cargo run --release \
  --manifest-path notes/decisions/upstream/jackdaw_perf/harness/Cargo.toml \
  --bin verify_golden -- notes/decisions/upstream/jackdaw_130/g2/golden_130.jsonl

CARGO_TARGET_DIR=/tmp/jd_perf_target CARGO_BUILD_JOBS=2 cargo run --release \
  --manifest-path notes/decisions/upstream/jackdaw_perf/harness/Cargo.toml \
  --bin micro_bench -- --repeats 5

CARGO_TARGET_DIR=/tmp/jd_perf_target CARGO_BUILD_JOBS=2 cargo run --release \
  --manifest-path notes/decisions/upstream/jackdaw_perf/harness/Cargo.toml \
  --bin profile_v3 -- 25000 --repeats 5
```
