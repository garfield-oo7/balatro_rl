# Stage 3 build, steps 1-3: notes (snapshot adapter and helpers, step 2 data minus 2.2, `_passives`)

9 Nov 2026, Opus 5.5 builder (brief `../helper_brief_build_123.md`). Nothing committed. Linux: core 4 only
(`taskset -c 4`, `OMP_NUM_THREADS=1`). Mac: one batch of 4 processes, then the gate on 4 shards. Game seeds are all in
the decision 9 sub-blocks. No panel or pilot seed was played. Nothing was written under `data/`.

## Result

- **Gate (Mac, `mac_gate.sh 4`, worktree at b0c8965 plus this build as delivered, `COMMIT` tag
  `b0c896505171-s3b123-final`, 17:00):** 460 passed, 0 failed, 0 errors, 0 skipped (442 + the 18 new tests), plus
  `check_convert` 7 passed (`out_123/mac_gate_SUMMARY.txt`). An earlier run at 16:52 gave the same totals. After it,
  only a `print` line was added to `test_passives_controls_fail`, and the 17:00 run covers that.
- **Step 1:** 12 tests in `tests/test_rs_shop_state.py`. All pass on the full step 2 data. Every control fails.
- **Step 3:** 6 tests in `tests/test_rs_shop_passives.py`. All pass: 3,637 / 3,637 Stage 0 (iii) cases and
  22,190 / 22,190 recorded `_passives` calls. Every control fails.
- **Mismatches:** none unexplained. The adapter differs from the 42404f6 object only in five fields the converter
  itself writes differently (section 4).

## 1. Files

| File | What |
|---|---|
| `scripts/rust_shop_state.py` (new) | `ShopSnapshot` (one `to_dict` per decision, the 42404f6-shaped `raw`), `snapshot_of(cache)` (the StateCache memo), `card` / `ability_of`, `find`, `renumbered`, `SeenJokers`, `HandLevels`, the helpers, `passives`, `size_of`, `FALLBACKS` |
| `scripts/rust_view.py` (additive; `scripts/rust_score.py` is not changed) | `RsCard` gains 11 defaulted fields (`cost`, `sell_cost`, `base_cost`, `extra_cost`, `edition`, `eternal`, `perishable`, `perish_tally`, `rental`, `pinned`, `added_to_deck`). `adapt` fills them from a snapshot dict, or from a CardView where it has them. The docstring says so. No existing field or behaviour changed. The gate stays green. |
| `tests/test_rs_shop_state.py`, `tests/test_rs_shop_passives.py` (new) | steps 1 and 3 |
| `stage3/regen/shop_visits_py.py` | 2.1: 42404f6 `play_seed` with read-only hooks, one gz file per game |
| `stage3/regen/c3_inject_py.py` | 2.4: C3 games with Fortune Teller, Steel Joker and Stone Joker held (O1-O3) |
| `stage3/regen/fixtures_py.py` | 2.4: the `_passives` case list on two step-2 states; the `_seen` identity games |
| `stage3/regen/tables_py.py` | game-independent 42404f6 answers (blind chips, HandType order, level_up, most_played cases, Tarot keys, booster configs, target info) |
| `stage3/regen/run_mac.sh` | the Mac batch (4 lanes) |
| `stage3/regen/manifest.py`, `MANIFEST.json` | counts, seed check (with `--control`), sha256 of all 467 data files |
| `stage3/regen/xcheck.py` | the Linux/Mac content check |
| `stage3/regen/mac_logs/`, `build/out_123/` | batch logs, red-run logs, test outputs, the gate summary |

`ShopSnapshot.raw` key list and the identity design are in the module docstring. Decision 3 asks that the read go
"through `StateCache`", but `balatro_wrappers.py` is outside this brief's file list. `snapshot_of` therefore memoises
on the identity of `cache.state`, which `StateCache.invalidate()` drops at every reset and step. A test covers this
(`test_snapshot_read_once_per_cache_state`).

## 2. Commands

```bash
# Linux, core 4: smoke tests, tables, fixtures, the 5+5-seed cross-check, the C3 injection
taskset -c 4 env OMP_NUM_THREADS=1 ~/.cache/jdvenvs/py-42404f6/bin/python stage3/regen/shop_visits_py.py C 790302 1 /tmp/jru/stage3_smoke
taskset -c 4 ... py-42404f6 stage3/regen/tables_py.py /tmp/jru/stage3_tables/tables_py.json
taskset -c 4 ... py-42404f6 stage3/regen/fixtures_py.py passives 794001 1 /tmp/jru/stage3_fixtures/passives_794001_v1.jsonl.gz
taskset -c 4 ... py-42404f6 stage3/regen/fixtures_py.py passives 794009 4 /tmp/jru/stage3_fixtures/passives_794009_v4.jsonl.gz
taskset -c 4 ... py-42404f6 stage3/regen/fixtures_py.py identity 794101 1 /tmp/jru/stage3_fixtures/identity_794101.jsonl.gz   # and 794102
taskset -c 4 ... py-42404f6 stage3/regen/shop_visits_py.py C 790301 5 /tmp/jru/stage3_xcheck     # and C2 790601 5
taskset -c 4 ... py-42404f6 stage3/regen/c3_inject_py.py 794201 12 /tmp/jru/stage3_visits
# Mac: the batch (2.1, 2.3), then the same tables and fixtures for the cross-check
rsync -a --delete --exclude=.git --exclude=__pycache__ --exclude=runs/ ./ mac:jru/wt/
rsync -a ~/personal_projects/balatro_rl/runs/ft01_s1/ckpt/ppo_1000000_steps.zip mac:jru/runs_ro/ft01_s1/ckpt/
ssh mac 'nohup bash ~/jru/wt/notes/decisions/rust_port/stage3/regen/run_mac.sh > ~/jru/stage3_regen/run.log 2>&1 &'
rsync -a mac:jru/tmpdata/stage3_visits/ /tmp/jru/stage3_visits/ ; rsync -a mac:jru/tmpdata/stage3_teach/ /tmp/jru/stage3_teach/
python3 stage3/regen/manifest.py stage3/regen/MANIFEST.json /tmp/jru ; python3 stage3/regen/manifest.py /dev/null /tmp/jru --control
python3 stage3/regen/xcheck.py /tmp/jru/stage3_xcheck /tmp/jru/stage3_visits C C2
# tests, then the gate
JRU_GATE=1 py-rust023 -m pytest -q -s tests/test_rs_shop_state.py tests/test_rs_shop_passives.py   # on the Mac, 2 processes
ssh mac 'bash ~/jru/wt/notes/decisions/rust_port/mac_gate.sh 4'
```

`ft01_s1`'s 1M checkpoint was copied to the Mac scratch area (`~/jru/runs_ro/`), not into the Mac's own checkout. The
Mac had only `run07_s1`.

## 3. Step 2: counts against the targets

2.1, the greedy driver unless marked. Games, shop visits, shop decisions recorded and cash-out records:

| Tag | Seeds | Games | Visits | Decisions | Target | `_passives` calls | Boards | `BoardSequence` records |
|---|---|---|---|---|---|---|---|---|
| C | 790301-790360 | 60 | 334 | 836 | >= 200 visits: met | 3,353 | 2,060 | - |
| D | 790401-790430 | 30 | 118 | 248 | >= 100: met | 907 | 591 | - |
| C2 | 790601-790630 | 30 | 200 | 504 | >= 100: met | 2,451 | 1,332 | 511,488 |
| C2s | 790701-790730 | 30 | 194 | 475 | >= 100: met | 2,509 | 1,347 | 517,248 |
| D2 | 790801-790830 | 30 | 130 | 281 | >= 100: met | 1,125 | 674 | 258,816 |
| E2 | 790901-790930 | 30 | 159 | 363 | >= 100: met | 1,747 | 983 | 377,472 |
| C3 | 791001-791050 | 50 | 383 | 978 | >= 100: met | 4,702 | 2,693 | - |
| C3_inject (2.4) | 794201-794212 | 12 | 72 | 197 | O1-O3 coverage | 1,284 | 650 | - |
| run07_s1 + C | 790501-790525 | 25 | 328 | 802 | the recorded shop-C data's policy | 4,112 | 2,241 | - |
| B (run07_s1) | 790551-790575 | 25 | 89 | 288 (`restrict`) | arm B | - | - | - |

- **Cash-out records** (round_eval state + `round_earnings.interest`): 1,935 natural + 72 injected = 2,007.
- **Swap sales** (`_pending` cases): 118 natural + 13 injected = 131. Other rules per arm: `MANIFEST.json` `counts.rules`.
- **C3 Tarot valuations** (`apply_tarot` + `DeckValuation.value`): 11,097 natural + 2,771 injected. The target was at
  least 50.
- **Fortune Teller held during a Tarot valuation:** 0 natural, 1,387 injected. Target met by the 2.4 injection only.
- **The Chariot or The Tower valued with Steel Joker or Stone Joker held:** 0 natural, 115 injected. Target met by the
  injection only.
- **Arcana estimates:** 241. **Tarot picks:** 45.

Two notes on 2.1:
- The greedy driver loses its first blind on many seeds (for example 790301: 0 blinds, 5 steps). That is 42404f6's own
  behaviour, checked with the unhooked `play_game`.
- The `BoardSequence` records are per play and per round end: winner fields, dollars, removed jokers, and the jokers
  exported at each round end. Full card states per hand were not recorded, to keep the size bounded (C2: about 7.7 MB
  per game uncompressed). Step 5 may need more; see open point 3.

2.3, the frozen recorders unedited. Seeds 792001+:

| Set | Seeds | Games | Note |
|---|---|---|---|
| `record_teacher --teacher greedy` | 792001-792020 | 20 | |
| `record_teacher --teacher lookahead` | 792101-792108 | 8 | 456 decisions, 537 s |
| `record_shop_labels`, ft01_s1 at 1M, beta 1 | 792201-792220 | 20 | 288 shop decisions, 0 illegal labels |
| `record_shop_labels`, ft01_s1 at 1M, beta 0.5 | 792301-792320 | 20 | |

The plan sets no count for 2.3.

2.4, fixtures for steps 1 and 3:
- `_passives` cases: 1,816 on seed 794001 at visit 1 (no joker held) and 1,821 on seed 794009 at visit 4 (Abstract,
  Splash, Business Card, To Do List, Lusty Joker held). The crowded board there has 10 jokers, so 10 removals.
  Seeds 794002-794008 ended before visit 4.
- Identity games: 794101, 794102. Seed 794103 ended before its first shop.
- C3 injection: above.

Seeds and machines:
- **Seed check:** `manifest.py` checks every record seed, every snapshot's `run.seed` and `rng.seed`, and every
  teacher or label game seed. 0 bad. Control: a planted 100001 fails (`out_123/seedcheck_control.txt`).
- **Cross-machine check:**
  - C 790301-790305 and C2 790601-790605, run on Linux and on the Mac: 10 of 10 files have equal content once the
    wall-clock fields (`seconds`, `valuation_seconds`, `decision_seconds`) are stripped. The gz bytes differ only
    because of those fields (`out_123/xcheck_linux_mac.txt`).
  - The tables and all four fixture files, generated on both machines: equal sha256.
- **Loads on Rust:** every decision state re-exports unchanged through `from_dict` / `to_dict` (4,972 states: 4,775
  natural 2.1 + 197 `C3_inject`), and every cash-out state loads (2,007: 1,935 + 72). The fixtures load in the step 1 and step 3 tests.

Not produced (open point 1): 2.2 (excluded by the brief), and the 2.4 fixtures for later steps. Those are the O6/O8/O9
`BoardSequence` list, owner decision 3's Stone 18 / size 19 board and its Steel analogue, the Card Sharp / Supernova
played-only pairs (O7), Crimson Heart with Chaos (O13), and Aura in shop and packs (O10).

## 4. Tests and their controls

"Red" means the test was run before the code existed:
- `out_123/red_shop_state.txt`: collection error, `ModuleNotFoundError: rust_shop_state`.
- `out_123/red_passives.txt`: 2 failed, 4 errors, `AttributeError: ... no attribute 'passives' / 'FALLBACKS'`.

Final numbers: `out_123/mac_tests_123.txt` (Mac, `JRU_GATE=1`) and `out_123/linux_passives_controls.txt`.

### `tests/test_rs_shop_state.py` (step 1)

Counts below cover the whole step 2 visit set: 2.1 plus the 2.4 `C3_inject` games. Decisions are 4,972 (4,775
natural + 197 injected); cash-outs are 2,007 (1,935 + 72).

**`test_every_21_record_loads_and_reexports`.** All 4,972 decision states re-export equal.

**`test_adapter_fields_equal_42404f6_state_on_every_21_decision`.** Checks 12 scalars, `probabilities`,
`round_resets`, `current_round`, `modifiers`, `starting_params`, every hand level, and every card in all ten areas (in
list order; sort_id through the rank map). Each card is checked for `center_key`, `card_key`, the four costs, `seal`,
`debuff`, the stickers, `perish_tally`, edition kinds, `base`, `facing` and every ability key. Result: 0 unexplained.
The named classes are all converter rewrites:

| Class | Count |
|---|---|
| mapping C (chips reset out of round) | 4,972 |
| mapping H (hands and discards refilled out of round) | 5,468 |
| mapping P (`hands_played_at_create` on non-joker shop cards) | 14,283 |
| converter `_per_frame` for Swashbuckler `mult` | 425 |
| converter `_per_frame` for Joker Stencil `x_mult` | 94 |

**`test_adapter_controls_fail`.** Stage 2's `rust_view.adapt` alone (no `set` / `consumeable` restored) fails on
4,948 states. A reversed deck fails on 4,972 of 4,972.

**`test_snapshot_read_once_per_cache_state`.** One `to_dict` per cache state, and a new one after `invalidate()`.

**`test_blind_chips_every_key_ante_scaling`.** 2,160 / 2,160 rows (30 blinds x antes 1-8 x scaling 1-3 x
ante_scaling 1, 1.5, 2). Control: with the stake's scaling ignored, it fails.

**`test_hand_type_order_and_most_played_cases`.** `hands.json` `order` gives 42404f6's HandType order. The worktree's
`hand_features.HAND_TYPES` equals the frozen one. 85 / 85 `most_played` cases pass. Two controls fail: the snapshot's
alphabetical order, and ties going to the last (`>=`).

**`test_level_up_every_hand_type_levels_1_to_10`.** 120 / 120. Control: chips from `level` instead of `level - 1`
fails.

**`test_tarot_keys_boosters_targets`.** 22 Tarot keys equal. All 32 booster configs equal. Target size equal for all 22
Tarots. Two controls fail: `choose` / `extra` swapped, and the minimum target count used as the size.

**`test_helpers_equal_42404f6_on_every_21_decision`.** On every decision state, all equal: boss target, Small Blind
chips and `most_played` (4,972 each); `spendable` (4,972); `can_afford` (22,848); booster config (9,151); target size
(196). Controls fail:
- the boss target at the Small Blind's mult: 4,795;
- `can_afford` with a strict `<`: 1,362;
- `spendable` without Credit Card's floor: 18 of 18. These 18 are the states with `bankrupt_at` != 0; the data reached
  Credit Card naturally.

**`test_round_interest_equals_42404f6_round_earnings`.** 2,007 / 2,007. Control: interest on the money after the
payout fails on 1,811.

**`test_seen_joker_carries_its_scaled_fields_after_sale`.** Decision 3's required check.
- Both identity games were transferred once at the shop where Egg and Ice Cream are offered, then stepped natively on
  Rust through buy, round, cash out and sale. Card arguments were found again by sort_id.
- After the sale, `SeenJokers` holds the scaled fields, equal to 42404f6's live objects: Egg `sell_cost` 2 -> 5, Ice
  Cream `chips` 100 -> 95 and 100 -> 90.
- Both sold jokers are in the seen list with the held jokers excluded.
- Control: the copy taken when first offered differs.
- In 42404f6, the object after the sale equals its state just before the sale, so "the last state a refresh saw" is
  exact here.

**`test_pending_card_found_by_sort_id_after_the_sale`.**
- 131 swap sales. On Rust, stepped natively through the sale, `find(sort_id)` gives the index 42404f6's `c is obj`
  finds in its next state.
- On the 130 sales whose plan was carried out, that is the index 42404f6 then bought or picked.
- The one sale not carried out is C/s790323 step 21: selling Credit Card left $1, so the pending buy was not legal.
  The index still matched.
- Control: the pre-sale sort_id looked up in a renumbered (converter-style) post-sale snapshot misses on 130.

### `tests/test_rs_shop_passives.py` (step 3)

**`test_stage0_case_list_on_two_step2_states`.** 3,637 / 3,637 equal:

| Kind | Cases |
|---|---|
| add | 1,504 |
| remove | 1,506 |
| add_debuffed | 300 |
| add_crowded | 300 |
| remove_crowded | 15 |
| add_flagged | 12 |

The fallback never fired.

**`test_passives_controls_fail`.**
- Keeping `added_to_deck` on the flagged candidate fails 12 of 12.
- Keeping Eternal on the in-place sale fails 2 of 2: the Rust step is refused, which raises without the fallback.

**`test_sale_is_in_place_by_sort_id`.** The held joker's sort_id leaves the throwaway (15 crowded removals). Control:
selling an appended copy leaves the held sort_id in place.

**`test_every_recorded_21_passives_call`.**
- 22,190 calls checked equal: 5,641 add and 16,549 remove, each with its hand-size override. Another 7,803 were
  repeats within a decision.
- 42404f6's fallback fired 0 times; Rust's fired 0 times.

**`test_size_of_on_every_held_subboard`.** 7,436 / 7,436 boards of held jokers: `size_of` equals the hand size
42404f6 scored them at.

**`test_live_game_and_snapshot_unchanged`.** The `score_guard` state hash is unchanged after every route. The caller's
snapshot dict is unchanged too (38 cases).

`passives` builds its throwaway from shallow copies of `game`, `areas` and `sim`, and deep-copies only the candidate
card. It does not deep-copy the whole dict, as the prototype did.

## 5. Mismatches

| Item | Class |
|---|---|
| Adapter vs the 42404f6 object: mappings C, H, P and the `_per_frame` values | compat measure: the converter's own rewrites of the state it exports. Native Rust play has no converter, so these do not occur there. Not a port difference |
| Aura's target spec: 42404f6 `get_consumable_target_info` gives (0, 0, no targets); 0.2.3 `get_consumable_target_spec` gives (1, 1, targets) | the Aura expansion (the allowed difference). Not on a gated path here: `deck_value.target_size` is only called on Tarots, and all 22 are equal. It matters for step 9 (`consumable_block_reason`, O10) |
| None else | **0 unexplained** |

## 6. Open points

1. **2.4 fixtures for later steps are not built.** These are the O6/O8/O9 `BoardSequence` list, the decision-3 Stone
   18 / size 19 board and its Steel analogue, the O7 Card Sharp / Supernova `played`-only pairs, Crimson Heart with
   Chaos (O13), and Aura in shop and packs (O10). 2.2 (lookahead nodes) was excluded by the brief.
2. **`round_interest` and rentals.**
   - 42404f6 subtracts non-debuffed rentals inside the earnings.
   - Rust charges rentals at the round end (`round.rs:30, 158-162`, with no debuff test) and computes interest on
     `dollars` (`round.rs:349-351`).
   - The helper therefore takes `rental_paid`: False for a transferred 42404f6 state, True for native Rust.
   - White Stake data has no rental joker (0 in 2,007 cash-outs), so the `rental_paid=True` path and the debuff
     difference are untested. A Gold-stake or hand-built fixture is needed if any later stage reaches rentals.
3. **`BoardSequence` record depth.** 2.1 logs each play's winner, total, chips, mult, hand type, dollars and removed
   jokers, and each round end's payout, state and jokers (exported). It does not log per-hand card or RNG states (the
   Stage 0 (x) `seq_py.py` form). If step 5's per-hand RNG and mutation checks need them, the stage-2 arms need a
   rerun with deeper hooks on the Mac (about 25 min).
4. **`SeenJokers` refresh cadence.**
   - The store refreshes on each decision's snapshot.
   - A seen joker that leaves the game between two decisions (destroyed in play) keeps its state from the last
     decision. 42404f6's live object keeps its mutations up to the removal.
   - Not reached in the identity games. In 2.1 it would need a bought joker destroyed in play and then valued by a pack
     estimate.
   - Step 6 should either refresh on hand-play steps too or show the case does not occur.
5. **Top-level scratch keys.** The view leaves out 42404f6's play-time scratch `hands_left` / `discards_left` and
   `round_earnings`, on purpose (module docstring). Step 6 callers must use `current_round`, `DiscardsLeftMemo` or
   `round_interest`.
6. **Blind chips for ante 9 and above.** These come from the 0.2.3 table (Lua's rounded values). 42404f6 computes them
   by formula. Not checked: a White Stake win ends at Ante 8.
7. **Gate folder name on the Mac.** I wrote a two-line `COMMIT` file, so `mac_gate.sh` made a folder with a newline in
   its name. It is renamed to `~/jru/gate/b0c896505171_s3build123`, and `COMMIT` is one line again. The script was not
   changed.
