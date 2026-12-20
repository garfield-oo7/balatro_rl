# Gemini 4 Neon High Blocker Audit — `perf-jackdaw-fast-scorer`

- **Reviewer:** `neon-auditor` (Gemini 4 Neon High, fresh read-only review)
- **Branch / Worktree:** `/Users/garfield007/.t3/worktrees/balatro_rl/perf-jackdaw-fast-score-85687f79ff098754` (diff over `98edb120` + `notes/decisions/v3/perf_jackdaw/jackdaw_fast_scorer.patch` over `jackdaw-core` `02635fb9`)
- **Verdict:** **PASS — 0 BLOCKERS** (4 minor non-blocking nits noted separately below)

---

## 1. Executive Verdict

No blockers were found across:
1. All 9 modified files in `native/crates/balatro_native/src/` (`bounds.rs`, `combos.rs`, `discard.rs`, `lib.rs`, `menus.rs`, `native.rs`, `public.rs`, `py_vec.rs`, `vector.rs`) and new files (`fast_scorer.rs`, `tests/fast_scorer_parity.rs`, `scripts/fast_scorer_replay_parity.py`).
2. `notes/decisions/v3/perf_jackdaw/jackdaw_fast_scorer.patch` (971 lines; verified byte-identical to `git -C native/third_party/jackdaw diff`).
3. `notes/decisions/v3/perf_jackdaw/results.md` cross-checked cell-for-cell against `/tmp/perf_jackdaw_bench/phase3/SUMMARY.md` and board reports `#13`, `#18`, `#26`.

All 0.0 ULP floating-point operation orders, joker/boss/card semantics, fail-closed fallbacks, step-wide memoization keys, `PyRolloutBinding` dirty-span tracking, and benchmark claims hold up under line-by-line inspection.

---

## 2. Component-by-Component Verification

### 2.1 `jackdaw_fast_scorer.patch` (`action.rs`, `hand_eval.rs`, `joker/mod.rs`, `scoring.rs`)
- **B3+ stack undo buffer (`action.rs:477-646`, `joker/mod.rs:237-268`, `scoring.rs:150-248`):**
  - Cross-checked every key with `HOOK_BEFORE | HOOK_MUTATES_SCORE` in `joker/mod.rs::score_hooks_for` against `center_undo_kind`:
    - `Mult` (`j_ride_the_bus`, `j_green_joker`, `j_trousers`), `XMult` (`j_obelisk`, `j_lucky_cat`), `ExtraChips` (`j_square`, `j_runner`, `j_wee`), `Loyalty` (`j_loyalty_card`) are saved and restored with bit-exact `.to_bits()` read-only checks before `card_mut` (preventing spurious `Arc` COW).
    - `QueueOnly` (`j_ticket`, `j_rough_gem`, `j_todo_list`, `j_matador`, `j_superposition`, `j_seance`, `j_vagabond`) and `RollBoundOnly` (`j_misprint`, `j_bloodstone`, `j_business`, `j_reserved_parking`, `j_space`, `j_8_ball`) restore `dollar_buffer`, `consumeable_buffer`, and `rt.queue` (`can_score_only` already guarantees `rt.queue.is_empty()` on entry).
    - `j_space` and `The Arm` mutations to `gs.hand(text)` (`level`/`chips`/`mult`/`played`/`played_this_round`/`visible`) are restored by `evaluate_play_score_only_plan(plan, true)`.
    - `j_midas_mask`, `j_vampire`, `j_dna` (and unported jokers) map to `UndoKind::Irreversible`, setting `can_undo_base = false`.
    - `Blueprint`/`Brainstorm` (`UndoKind::Copy`) targets are co-located in `jokers()`, so their target's `UndoKind` is already recorded.
    - `PlayedPerma` (`j_hiker`) and played `Lucky Card` (`has_lucky` + `rng.bound().is_some()` guard) restore `perma_bonus` and `lucky_trigger` via bit-exact diff checks.
- **`clear_forced_selection()` skip (`action.rs:553, 739`):** Sound; `ScorePlan::can_score_only` checks `!self.playing_cards().any(|c| c.ability.forced_selection)`.
- **Bit-parallel `hand_eval.rs` (`get_poker_hand_summary_from_slice`):** Exact across all 12 hands, `Four Fingers` (including A-2-3-4 wheel + duplicate ranks in straight via `s_ranks = (s_ext & 0x7FFC) | ((s_ext & 2) << 13)`), `Shortcut` (including Ace-low and Ace-high), `Smeared`, debuffed `Wild`, and `Stone` (`eval_id == 0` masked out by `0x7FFC`).
- **`HandTypeReq` dispatch (`joker/mod.rs:273-330, 505-510`):** Exact semantic equivalent of `config("type")` + `HandType::from_name` (`Empty` / `Hand(h)` / `Invalid`).
- **Patch reproducibility:** Byte-identical to `git -C native/third_party/jackdaw diff` (and independently confirmed clean-clone apply + `74/74` `jackdaw-core --lib` pass in `#31`).

### 2.2 `fast_scorer.rs` (Pillar 1 `MiniCard` + Pillar 2 Compiled `FastScorer`)
- **All 150 jokers accounted for:** Programmatic cross-check against `jackdaw-data` confirmed 0 missing and 0 extra keys: 147 in `compile_checked_inner`'s `match`, 2 copy jokers (`j_blueprint`, `j_brainstorm`), `j_vampire` always failing closed, and `j_dna` failing closed on `hands_played_round == 0.0` (and compiling to `NoOp` on `hands_played_round > 0.0`). Every one of the 45 `NoOp` jokers was verified against `jackdaw-core/src/joker/batch_{a..e}.rs` to have zero chips/mult/xmult/dollar scoring effects.
- **Blueprint/Brainstorm chains & cycles (`fast_scorer.rs:1284-1314`, `2380-2470`):** `resolve_copy_target` caps at `jokers.len() + 1` hops matching `joker/mod.rs:456`, terminates cycles cleanly as `NoOp`, stops on debuffed targets, and routes copied scaling jokers (`GreenJoker`, `Runner`, `Square`, `SpareTrousers`, `RideTheBus`, `Obelisk`, `LuckyCat`, `Wee`) to read `dyn_val[target_idx]` while guarding `Before`/`IndPlay` mutations with `!j.is_copy`. Copy-permitted effects (`Hiker`, `SpaceJoker`, `ToDoList`, `Matador`, `Mime`, `Baseball`) intentionally omit `!j.is_copy`, matching `jackdaw-core`.
- **`f64` operation order (`fast_scorer.rs:2743-2876`):** Exact non-folded `lua::add`/`lua::mul` order: `Foil(+50) → Holo(+10) → JokerMain → OtherJoker(Baseball, incl. debuffed Uncommon jokers via is_uncommon) → Polychrome(×1.5)`.
- **Held-card order (`fast_scorer.rs:2673-2741`):** Exact `Steel ×1.5` before `Shoot the Moon`/`Baron`/`Raised Fist`/`Reserved Parking` per retrigger; `Raised Fist` scans held non-Stone cards including debuffed cards and keeps the last of equal ranks (`rf_id >= c.base_rank`); Red Seal and `Mime` retrigger iff `card_steel || any_joker_eff` (including debuffed-card `debuffed(id)` markers).
- **Chance rolls (`fast_scorer.rs:1316-1322`):** `bound_roll` uses `LOW_ROLL = 1.0 - f64::EPSILON` and `0.0` with `roll < prob_normal / odds`, matching `jackdaw-core/src/rng.rs:768-773` across `Oops! All 6s` probability scaling; `STAGE_NEEDS_ROLL_BOUND` and played `Lucky` checks fail closed when `roll_bound.is_none()`.
- **Stone `HighCard` tie-break & card modifiers (`fast_scorer.rs:120-262`):** Stores exact `f64` `card.get_nominal(false)` (preserving `-1000.0` Stone suit reversal, `suit_nominal_original`, `face_nominal`, and `sort_id`), exact `chip_bonus`, exact 4-mode `is_suit` (`Wild` + `Smeared` + debuffed `Wild`), exact `is_face` (`Pareidolia`), and `XFLAG_CUSTOM_ABILITY` fails closed on any non-default `ability`/`edition` float.
- **Boss blinds & `MidasMask` (`fast_scorer.rs:1387-1435, 2299-2377, 2457-2468`):** Covers all 30 blinds (active `The Hook` fails closed unless `scorer_mode`; `The Tooth` precharge truncates `self.dollars.trunc() + n` then loops `dollars += -1.0` matching `Event::Tooth` FIFO queue order before `EvaluatePlay`; `Crimson Heart` debuff is already reflected on `joker.debuff`; `Matador` matches `blind_triggered` on both debuffed hands and scoring hands with `Arm`/`Ox`/`Flint`/debuffed played cards); `MidasMask` fails closed on non-Base/non-Gold face cards (`Stone` + `Pareidolia`, `Bonus`, etc.) and updates `Base → Gold` so `Golden Ticket` sees it.
- **Fail-closed guards (`fast_scorer.rs:1334-1384`):** Properly rejects `Vampire`, `DNA` (hand 0), `Plasma`, `modifiers`, `Observatory`/edition/joker consumables, `trace.enabled`, `n_jokers > 16`, and custom joker editions.
- **Dynamic `Blue Joker`:** Reads live `drawn_deck_len = self.pool.total_cards() - hl` on every trial.

### 2.3 `bounds.rs`, `discard.rs`, `menus.rs`, `public.rs` (Pillar 3 Algorithmic Discard & Memoization)
- **`DiscardMemoTable` & `HeldMemoMode` (`fast_scorer.rs:2882-3240`, `bounds.rs:795-845, 1323-1458`):**
  - Keyed by `(ordered played_sids[5], len, held_sig)` with O(1) epoch reset (`epoch == 0` wrap clears all slots safely).
  - `held_sig` has non-overlapping bitfields: bits `0..16` = `drawn_deck_len` (when `has_blue_joker`), bit `16` = `all_black` (when `has_blackboard`), bits `24..64` = trigger count (`1 + red_seal + mime_reps`) for pure `Steel` / `ShootTheMoonOnly` / `BaronOnly`, or `(rf_nom << 24) | (rf_red << 32)` for `RaisedFistOnly`. Mixed additive+multiplicative held modes (e.g. `Steel` + held-joker, or two distinct held-joker types) and `ReservedParking` return `None` (fail-closed).
  - `bl_tooth` (`The Tooth`): `score_bounds_v2_direct_mut` skips seeding `sc.memo` (`can_seed_memo = board.boss != BossRule::Tooth`), so Honest-view scores never poison Discard-view precharged scores.
- **`KeepPrefixBuckets` & `gen_combos_unsorted` (`fast_scorer.rs:3245-3442`):** Preserves keep slots untouched while appending drawn cards; rank buckets stay ascending in hand index (identical `base_nominal` within a rank); `top` incrementally inserts drawn cards preserving exact stable descending `base_nominal` order; skips `sort_unstable()` safely because `best_low_v2_from_keep` computes `max` only.
- **`keep_sets_v2_mini_into` (`fast_scorer.rs:3447-3576`):** Exact match with `combos::keep_sets_v2` / `discard::keep_sets` (non-Stones by descending nominal then Stones in visible order; exact lexicographic tuple sort and dedup).
- **`PublicKey` packed ordering & `fast_public_key_repr_into` (`public.rs:301-460`):** Verified non-overlapping bitfield layout (`rank_u8 << 40 | suit_u8 << 32 | center_lex << 16 | ed_u8 << 8 | seal_u8 << 4 | debuff`) with exact ASCII lexicographic order for suits (`Clubs < Diamonds < Hearts < Spades`), centers (`CENTER_LEX_RANK`), editions (`foil < holo < negative < polychrome`), and seals (`Blue < Gold < Purple < Red`), plus `f64` `bonus` tie-break and stable sort. `fast_public_key_repr_into` matches `PublicKey::repr_into` including `0.0` / `-0.0` / integer vs non-integer float formatting.
- **`compute_honest_menus_dirty` (`menus.rs:52-189`):** Early-exit when `!any_hidden && remaining == 0` accurately tracks `max_written` across both `hidden` and `low`/`high` writes.

### 2.4 `py_vec.rs` & `vector.rs` (Boxed Done Events & Dirty-Span Slab Binding)
- **`Option<Box<FastDoneEvent>>` & `Option<Box<Obs>>` (`py_vec.rs:588-680`, `vector.rs:27, 147`):** Clean drop-in boxing eliminating per-step 4.5 KB value copies on non-terminal steps with zero lifetime/FFI changes.
- **`menu_slot_dirty` / `discard_slot_dirty` (`py_vec.rs:204-270, 456-525, 1063-1099`):**
  - Initialized to `full_menu = menu_len.min(u16::MAX as usize) as u16` (with `u16::MAX` sentinel mapped back to full `menu_len`), ensuring NaN-poisoned or uninitialized buffers are unconditionally overwritten/zeroed on first write.
  - `mark_all_dirty()` resets `shop_slot_dirty`, `menu_slot_dirty`, and `discard_slot_dirty` together before any legacy fallback write in `scripts/v3_buffer.py:672, 1109`.
  - Exclusive access to each `(pos, env_i)` slot is guaranteed by `BindingWriteGuard` (`writer_active` Acquire/Release CAS) and thread-pool dispatch barriers in `NativeVecEnv::map`, so `Ordering::Relaxed` on per-slot dirty counters is race-free.
  - Zero-tail invariant (`menu_tail_all_zero(436)`) remains intact: `NativeEnv::menu_dirty` and `discard_dirty` strictly bound all non-zero indices in `obs_buf`, and `write_env_into_binding` copies `0..cur` and zeroes `cur..prev` whenever `prev > cur`.

### 2.5 `notes/decisions/v3/perf_jackdaw/results.md` Benchmark & Parity Audit
- Verified every table cell in Sections Executive Summary, 3.1, 3.2, 3.3, and 3.4 against `/tmp/perf_jackdaw_bench/phase3/SUMMARY.md`, `#13`, `#18`, and `#26`: **100% exact match**.
- Verified Oracle B counts against `tests/fast_scorer_parity.rs` (`900` individual 150-joker trials, `106` curated ULP trap trials, `50,000` fuzzer trials) and `1,008 / 1,008` training-loss float matches (`336 × 3` pairs in `SUMMARY.md`).
- AC Power (`391/391`, `0` thermal warnings), same-compiler controls (`rustc 1.98.1`, `maturin 1.16.0`), standalone vs 5-arm Pillar 2 footnote (`†`), `main` Step-0 B1+B2 footnote (`*`), and clean battery-abort disclosure for `V3_SMOKE` CPU/`V3_DEV` are all honestly and accurately reported with no overclaims.

---

## 3. Non-Blocking Nits (Optional Follow-Up Hardening)

1. **Public API `StepCompiledCache::valid` lifecycle (`native/crates/balatro_native/src/discard.rs:511` & `bounds.rs:735-755`):**
   `DiscardBatchScorer::reinit_shared` calls `step_cache.board.take()` without clearing `step_cache.valid = false`. Inside `NativeEnv::augment_v2_in_place` (`native.rs:723-788`), this is safe because `score_bounds_v2_direct_mut` always runs first and resets `sc.valid = false` on entry; `compute_discard_menu_v2` allocates a fresh `DiscardScratch`. However, if an external Rust caller reuses one `DiscardScratch` to call `compute_discard_menu_v2_cached` twice in a row on two different games with the same hand length `n` without calling `score_bounds_v2_direct_mut` in between, `discard.rs:511` would skip rebuilding `live_hand`. **Fix (1 line):** clear `scratch.step_cache.valid = false;` before returning from `compute_discard_menu_v2_cached` (or right after reading `live_hand` in `reinit_shared`).
2. **`NativeEnv::menu_dirty` on mid-call `Err` (`native/crates/balatro_native/src/native.rs:744-760`):**
   `self.discard_dirty` is conservatively set to `menu_span` before `compute_discard_menu_v2_cached(...)?`, whereas `self.menu_dirty` is cleared to `0` before `compute_honest_menus_dirty(...)?`. Setting `self.menu_dirty = menu_span;` prior to the `?` matches `discard_dirty` on the error path.
3. **Synthetic snapshot edge cases (unreachable in live Balatro runs):**
   - `fast_scorer.rs:1508` counts `game.playing_cards()` for `j_erosion` without adding `game.gs.sim.pending_deck_bottom.len()` (always `0` in live gameplay; only populated by custom JSON snapshots).
   - `jackdaw_fast_scorer.patch` (`hand_eval.rs:845`) computes `1u16 << i` in `get_poker_hand_summary_from_cards`, which assumes `play.len() <= 16` (always `<= 5` in Balatro).
   - `menus.rs:135` early-exit (`!any_hidden && remaining == 0`) assumes unique `PLAY_HAND` tuples in `table` (always true for `table::enumerate_into`).
4. **Update `results.md` Section 5 placeholders (`notes/decisions/v3/perf_jackdaw/results.md:179-183`):**
   Replace the three `*Pending ...*` bullets with `#31`'s pytest/patch verification numbers and both read-only blocker review verdicts before committing.
