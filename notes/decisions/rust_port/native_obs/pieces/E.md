# Piece E: the action table and RunWrapper's mask

10 Nov 2026, Opus 5.5 sub-agent, branch `worktree-agent-a067f200fdc390b0b` (from `rust-native-obs` 16c23f3). Brief:
`BRIEF_common.md`, piece E brief (coordinator message). Spec: `../scratch/wrappers.md` section 3; the Python source is
the authority.

## Result in one paragraph

`table::enumerate` and `table::wrapper_mask` reproduce the Python table, the table RNG and both masks on every
recorded point: **G1-E** 3,688 fixture records (3,588 enumerations and 100 episode ends), **0 differences** in the
table (820,192 entries), the PCG64 state after the enumeration (including the buffered u32), the base prefix mask and
RunWrapper's mask. The records include 154 hands of 9 or more cards (284 per-type draws) and 7 whole-table overflows
(all in run07_ckpt, A = 500; none at 640).
Eight **injected** states that the fixtures lack are also equal: Aura with and without editions, Cerulean Bell, Bell
with a 10-card hand and a whole-table overflow, an 11-card hand with The Star (all four draws of the RNG order in one
table) at A = 500 and at A = 640, and the idle-only fallback with and without Bell. A **live** side-by-side
run of `NativeEnv` and the Python stack is equal at 1,561 points, with 52 live RNG draws. Cerulean Bell's forced
card survives the snapshot. A median `enumerate` call takes 4.9 µs on an 8-card hand (452 entries).

## 1. What was built

| Path | What |
|---|---|
| `native/crates/balatro_native/src/table.rs` | `enumerate(game, mask, phase, rng, max_actions)`, `wrapper_mask(table, forced_card, max_actions)` (frozen signatures), plus `CARD_COMBO_BUDGET = 218` and `is_idle` (public, additive). 3 unit tests (combinations against itertools' order and counts, k = 0, subsample draws only over budget, wrapper-mask rules) |
| `native/crates/balatro_native/tests/E_fixtures.rs` | G1-E over the fixture files, and the speed measurement |
| `native/crates/balatro_native/tests/E_inject.rs` + `tests/data/E_inject.json` | the injected branches, replayed from the Python reference |
| `tests/test_native_E_inject.py` | writes `E_inject.json` from the Python stack (script mode). As a pytest it rebuilds the cases, checks that each one exercises its branch, and checks that the committed reference is current |
| `tests/test_native_E_live.py` | `NativeEnv` against `evaluate.make_env` (run07, run10), stepped side by side from live resets: random driver and checkpoint driver |

## 2. The Python replaced (file:line)

- `scripts/compat_env.py` `CompatGymEnv._enumerate_actions` (:263-325) with edits (a) types 21 and 22 skipped, (b)
  idle types 15-20 from `py_idle_entries` (:166-177) with the type mask ignored, (c) the Aura expansion
  (`_is_aura` :336-340, one `(t, e, (i,))` per editionless hand card), (d) the numpy subsampler, (e) no SellJoker or
  SellConsumable at round eval.
- `_card_actions` → `_unfiltered_card_actions` → `_orig_card_actions` (:97-118; `install_full_card_table` drops the
  forced filter), `_card_combos` / `_cached_card_actions` (:76-94; the cache does not change the output), `_subsample`
  (:67-73, `rng.choice(n, budget, replace=False)` then sorted), `CARD_COMBO_BUDGET = 218` (`set_combo_budget(True)`,
  `balatro_wrappers.make_base_env` :92-98).
- The whole-table subsample to `_jw.MAX_ACTIONS` (500 or 640, the `max_actions` argument).
- Upstream `_selection_sizes` (`jd:env/gymnasium_wrapper.py:100-104`), `_target_action` (:176-178), the type sets
  (:70-92 from `jd:env/balatro_spec.py`). These are checked against the spec: SIMPLE {2-7, 19, 20, 21}, ENTITY_ONLY
  {8, 9, 10, 12, 13, 15-18, 22}, CARD_ONLY {0, 1}, TARGETED {11: consumables, 14: pack_cards}.
- TARGETED: `game._g.consumable_target_info(area, e)` is `jackdaw-py/src/lib.rs:321-330`. It calls the public
  `jackdaw_env::action::consumable_target_info(card)` on `gs.areas.get(area).get(e)`, and a missing card gives a
  ValueError, which `_enumerate_actions` catches. The port makes the same call and skips the entity when the card is
  missing.
- The mask: `env_view("vanilla", True)` → `_rust_view` → `action_mask_from_parts` → `_action_mask_to_game`
  (`jd:env/balatro_env.py:177-178, 273-282`, `jd:env/rust_env.py:34-44`). The mask data is
  `jackdaw-py/src/env.rs:48-88` `mask_to_py` over `ActionMask::compute(game, Legality::Vanilla)`, and
  `forbid_free_moves` is never applied (`max_free_moves=None`). Python's `t in mask.entity_masks` is therefore
  exactly `ActionMask::entity_mask(t).is_some()`, `card_mask` has the hand's length and is all True, and
  `forced_card` is `ActionMask::forced_card`.
- `RunWrapper.action_masks` (`scripts/balatro_wrappers.py:214-230`, mask_idle=True). It starts from the base prefix
  mask `_MASK_TABLE[min(len, A)]` (`jd:env/gymnasium_wrapper.py:391-394`). It clears types 15-20, restores the base
  mask if nothing is left, and then applies the Cerulean Bell filter on types 0 and 1 with
  `cache.forced_card = last_mask.forced_card`.
- RNG order: t=0's draw, t=1's draw, each targeting entity in order, then the whole table. All draws use the one
  `NpRng` passed in.

## 3. Tests and numbers (Mac, release, 10 Nov)

### G1-E, fixtures (`tests/E_fixtures.rs`)

For each record, the test takes the RNG before the enumeration (`default_rng(seed)` at a seeded reset, otherwise the
previous record's `fx.np_rng`, which also covers the 40 unseeded chain resets). It loads the game from `fx.snap` and
computes `ActionMask::of(game, Vanilla)`. It then compares the output of `enumerate` with `fx.table` entry by entry,
the RNG after with `fx.np_rng`, `prefix_mask` with `fx.base_mask`, and `wrapper_mask(table, fx.forced_card)` with
`raw_mask`. The test also checks `mask.forced_card == fx.forced_card`, the wrapper mask with the snapshot's forced
card, and that the RNG moved exactly when `flags.subsample` is non-empty. At episode ends Python builds no table, so
the test checks for an empty `fx.table`, an unchanged RNG and a zero `raw_mask`.

| File | Records compared (A) |
|---|---|
| run07_ckpt | 1,568 (500) |
| run07_rand_chain | 254 (500) |
| run10_ckpt | 1,512 (640) |
| run10_rand_chain | 254 (640) |
| episode ends | 100 |
| **total** | **3,688 records, 0 differences** (snap_err 0) |

| Branch | Records |
|---|---|
| per-type subsample (hand of 9+ cards; 284 draws of 218) | 154 (hands of 9+: 154) |
| whole-table subsample (overflow over A) | 7 (all run07_ckpt, A = 500; 0 at A = 640) |
| records whose RNG moved | 156 (= records with `flags.subsample`) |
| targeting consumables / pack cards (`needs` true) | 101 records, 5,159 entries |
| Cerulean Bell | 0 (forced card None on all 3,588, agreeing with the snapshot) |
| Aura | 0 |
| idle-only fallback | 0 |
| empty selection (k = 0) | 0 |
| seeded resets / chain resets | 60 / 40 |

Entries by type: 0: 407,677; 1: 352,170; 9: 8,742; 17/18: 13,351/13,350; 15/16: 5,406 each; 11: 2,699; 14: 2,816;
19/20: 1,889 each; the rest under 1,100.

### Injected branches (`tests/E_inject.rs`, reference from `tests/test_native_E_inject.py`)

Each case starts from a seeded reset (seeds 785201-785208) and selects the blind with a real step. It then edits the
live Python game with jackdaw's debug setters: `apply_setup` force_boss `bl_final_bell` (Cerulean Bell's key),
`debug_add`, `debug_set`, `debug_set_hand`. The real `_enumerate_actions` then runs from `default_rng(rng_seed)`, and
the real `RunWrapper.action_masks()` builds the mask. The Rust side loads the snapshot. All eight cases are equal in
table, RNG state, forced card and wrapper mask:

| Case | A | Table | Forced | RNG drew | What it covers |
|---|---|---|---|---|---|
| aura_hand | 500 | 465 | - | yes | Aura in consumables, hand of 10 with foil and holo cards (8 Aura entries), per-type draws |
| aura_tarot_10cards | 640 | 523 | - | yes | Aura + The Magician (targeting, 55 combos: no draw) with a 10-card hand: draws for t=0 and t=1 before the targeting and Aura entries |
| bell | 500 | 452 | 3 | no | Bell filter on PlayHand/Discard |
| bell_10cards_overflow | 500 | 500 | 4 | yes | Bell + 10 cards + two targeting Tarots (55 and 10 combos): per-type draws, then the whole-table draw |
| star_11cards_all_draws | 500 | 500 | - | yes | The Star (1-3 cards) with an 11-card hand: draws 1023→218 (t=0), 1023→218 (t=1), 231→218 (the targeting entity), 677→500 (whole table), in that order |
| star_11cards_640 | 640 | 640 | - | yes | the same at A = 640: 1023→218, 1023→218, 231→218, 677→640 (the only whole-table overflow at 640) |
| idle_only_fallback | 500 | 16 | - | no | no hands or discards left: only idle entries, base mask restored |
| idle_only_bell | 640 | 16 | 5 | no | fallback, then the Bell filter (types 0 and 1 absent, nothing more cleared) |

Running the generator twice gives byte-identical output, and the pytest checks that the committed reference is
current.

### Live path (`tests/test_native_E_live.py`)

`NativeEnv` (with pieces B, C, D and O still stubs, whose outputs are not compared) and the Python stack run side by
side from live resets. The sequence is training's: seeded resets, unseeded resets that keep the RNG, then reseeds.
After every reset and step the test compares the table, RunWrapper's mask, the full RNG state, the state hash and
term/trunc.

- Random driver: run07 132 points, run10 132 points, all equal (no draws).
- Checkpoint driver (`run07_s1_final.zip` / `run10_s1_final.zip`, acting on the Python observation; set
  `NOBS_E_CKPT_DIR`): run07 662 points with 15 live RNG draws, run10 635 points with 37 live RNG draws, all equal.

Pytest result: `test_native_E_live.py` 4 passed, `test_native_E_inject.py` 1 passed. `cargo test --release` passes in
full: unit 5, E_fixtures 2, E_inject 1, base_fixtures 3, base_g0 2, nprng_vectors 1.

### Speed

On run07_ckpt k=0 t=1 (an 8-card hand, 452 entries, no draw), one `enumerate` call takes a median of **4.92 µs**
(p10 4.88, p90 5.08) over 5,000 calls. `ActionMask::of` on the same state takes 125 ns. Machine: the Mac, release
build, system allocator, one thread.

## 4. Branches not exercised

- **A natural targeting draw**: `max_highlighted` is at most 3 in jackdaw's data, so a targeting entity draws only
  with a hand of 11 or more cards (11 + 55 + 165 = 231). There is none in the fixtures; the injected Star case covers it.
- **Aura in a pack (`pack_cards`, type 14)**: no natural case, not injected. It uses the same code path as type 11
  with the area switched.
- **Empty selection (k = 0)**: `_selection_sizes` gives k = 0 only when the hand is empty or `max` is 0. A
  targeting consumable is masked unusable without a hand, so this case looks unreachable. The port reproduces
  itertools (`combinations(x, 0)` = `[()]`, recorded as `[]`) and has a unit test for it.
- **The ValueError path of `consumable_target_info`**: unreachable, because the entity mask's length is the area's
  length.
- **Natural whole-table overflow at A = 640**: 0 in the fixtures and 0 in the live run10 run. The injected
  `star_11cards_640` case covers it.
- **Natural Cerulean Bell and Aura**: 0 in the fixtures. These are covered by the injected cases only. A G9 scan
  should find natural instances.

## 5. Requested shared-file changes (coordinator)

1. `scripts/native_env.py`: remove `"E"` from `STUB_PIECES` and the line "E table + RunWrapper mask -> reset/step
   raise UnsupportedError" from the module docstring. Until then `tests/test_native_base.py::test_native_env_full_stack_status`
   fails on this branch (`DID NOT RAISE UnsupportedError`): the test expects the stub's refusal while `"E"` is
   listed, and the stub is gone. With `"E"` removed, that test's `if` branch is skipped and the test passes. No other
   shared file needs a change: `native.rs` already calls `table::enumerate(game, mask, game.gs.phase, rng, A)` and
   `table::wrapper_mask(&table, base.mask().forced_card, A)` exactly as built.
2. One new data file under `native/crates/balatro_native/tests/data/`: `E_inject.json` (the injected reference, E's
   own). No existing file in that directory is touched.

## 6. Provenance

- Tested `_native.abi3.so` (default features, system allocator, `~/jru/native_obs/agents/E/venv`): sha256
  `56b0d1bf9a728db6fcdf2d8a3b0c25a04eebea4e62e45b2a1c5a6372cef2da6a`. Wheel `balatro_native-0.1.0-cp312-abi3-macosx_11_0_arm64.whl`
  sha256 `94094245d9c57efbc61d8d98fbf5a643a31c469bc5288d94c44b48845696f030`.
- Rust tests: `~/jru/native_obs/agents/E/target/release/deps/E_fixtures-f21f6f8745a2b282`, `E_inject-34454fea7addab0c`.
  jackdaw cb107f4 (fetched with `fetch_jackdaw.sh` from `~/jru/native_obs/jackdaw-src`). Python reference venv
  `~/jru/native_obs/venv` (jackdaw 0.2.3+scoreapi.597d581, numpy 2.5.4), the same venv that recorded fx1.
- Run commands (from `~/jru/native_obs`, `CARGO_TARGET_DIR=agents/E/target`, all through `q.sh E`):
  `cargo test --release --test E_fixtures -- --nocapture --test-threads 1` with `NOBS_FX_DIR=~/jru/native_obs/data/fx1`;
  `cargo test --release --test E_inject -- --nocapture`;
  `../venv/bin/python -m pytest -q -s tests/test_native_E_live.py tests/test_native_E_inject.py` with
  `NOBS_E_CKPT_DIR=~/jru/stage2_1113/ckpt`.
