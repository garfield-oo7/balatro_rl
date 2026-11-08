# Stage 2 build, steps 1-2: converter, tape-aware exporter, Stage 2 test data

9 Nov 2026, Opus 5.5 helper (brief `../helper_brief_build_12.md`). No commits, no installs, no sub-agents, no existing
file changed (`git status`: only new files). Linux: one core (`taskset -c 6`, `OMP_NUM_THREADS=1`). Mac: at most 8
processes. Seeds: Stage 2 block 751001-751608 used, plus the reused inputs (Stage 0 walks 700101-700143, Stage 1
tapes 710001-710090, the discard fixture's random part 11-40). No panel or pilot seed anywhere (seed check below).

## Result

| Acceptance check | Result |
|---|---|
| Every record loads on Rust and re-exports unchanged | **19,203 / 19,203** snapshots (every `snap`, `off` and `nohist` variant), 0 failed, 0 re-export differences (`out_12/load_*.json`) |
| Seed check (record seeds, every snapshot's `rng.seed` and `run.seed`) | 771 files, 19,203 snapshots, 444 distinct seeds, **0 violations**; negative control (seed 100005) exits 1 (`test_seed_check_and_its_negative_control`) |
| Converter no-drift | Stage 0 walks 763 rows and Stage 1 tapes 10,465 + 85 rows: the converter with every mapping off equals the stored prototype snapshot on **every row, 0 drift** (sort ids by rank) |
| Linux re-export of 5 seeds of 2.1 against the Mac | **14 / 14 files byte-identical** (legacy and honest `s751001`-`s751005`, the four SWAP states `s751201`-`s751204`) |
| Golden minimums (decision 6) | scored states **1,158** (legacy, >= 800); bounds differ **305** (>= 50); `menu_hidden` **4** (>= 4) |
| Rust test suite, `JRU_P1_STRICT=1`, `tests/test_rs_*.py` | **173 passed, 0 skipped** (113 existing + 60 new), 256 s on one core |
| 42404f6 checks, `tests/parity/check_convert.py` | **7 passed** |

## Files built

`tests/parity/` (42404f6 side; not `test_*.py`, so `pytest -q` never collects them; run with `py-42404f6`):

| File | What |
|---|---|
| `convert.py` | The Stage 2 converter. Lines up to "42404f6 adaptations" are the pinned prototype unchanged; `convert(gs, hist, off)` applies the mappings after it. `off=ALL_MAPPINGS` returns exactly the prototype's output (tested). Also `History`, `in_round`, `rust_most_played`, `coupons_fired`, `history_parts`, `MAPPING_PATHS` (the paths each mapping may write), and the field audit: `AUDIT_TOP`, `AUDIT_CURRENT_ROUND`, `AUDIT_ROUND_RESETS`, `AUDIT_BLIND`, `AUDIT_CARD` (each key: mapped / derived / unread, with a citation) and `unaudited(gs)`. `convert` raises `UnauditedField` on any unlisted key |
| `exporter.py` | The tape-aware exporter: `Tracker` (`observe`, `before`, `after`, `step`: fills the history for A, M, F, SF), `hook_wrapper_step` (an observe-only wrap of `HandSummaryWrapper.step`), `Replay` (`stage0(seed)`, `p1(head)`: a tape replayed from reset by 42404f6's engine step), and per-record helpers `snap`, `memo` (top-level `discards_left`, None when absent), `last_total`, `table`, `score_json` (all 12 `ScoreResult` fields, cards as hand / joker positions), `Guard` (live-state fingerprint plus a restore of the process-wide sort_id counter), `gz_writer` (mtime 0) |
| `partb_specs.py` | The 20 Part B board specs (pure data, both venvs) |
| `check_convert.py` | 42404f6-side tests (below) |

`tests/` (Rust side, `py-rust023`): `test_rs_convert.py`, `test_rs_convert_g12.py`, `test_rs_convert_partb.py`,
`test_rs_convert_data.py`. Data from `JRU_S2DATA` (default `/tmp/jru/stage2_testdata`); they skip when the data is absent.

`notes/decisions/rust_port/stage2/build/`: `gen_classes.py` (class data and the Stage 1 re-export), `partb_py.py`,
`golden_py.py` (2.1), `copy_diff.py`, `discard_py.py` (2.2), `discard_fixture_check.py`, `fixtures_py.py` (2.3),
`load_rs.py`, `check_seeds.py`, `manifest.py`, `mac_batch.sh`; `out_12/` holds the Mac logs, load reports, the seed
check, `manifest.tsv` (779 files), `copy_diff.txt` and the code hashes the Mac batch ran (`COMMIT_mac_batch.txt`, HEAD
`b3b187f` plus this helper's untracked files with sha256). `manifest.py`, `discard_fixture_check.py` and the two
`prepped_check_*.py` scripts were written after that batch and are not in its hash list. They read files only and
ran on Linux.

### The mappings

| Id | Mapping | Source |
|---|---|---|
| B (closes Z) | empty blind when no blind state is "Current" | analyze.py `mapped()` |
| C | `game.chips` 0 in shop, blind select, pack outside a round | same |
| D | `blind_on_deck` back one slot at round_eval; in the shop back when that slot is Defeated, Select -> Upcoming | same |
| H | hands / discards = Rust's cash-out refill outside a round | same |
| T | at round_eval, 42404f6's own `reset_round_targets` on a deep copy (counter restored) | targets_check_py.py, replaces the tape look-ahead |
| A | at round_eval after a boss, blinds, tags, `bosses_used` and boss streams from the last selecting_hand state (history) | analyze.py, history instead of look-back |
| L, I, U, R, P | as analyze.py `mapped()` (I: `pending_cashout += 25` per Investment Tag after a boss) | same |
| M | `most_played_poker_hand` frozen at each boss defeat by Rust's rule (`PAIRS_ORDER`, `>=`, round.rs:43-54) (history) | field_audit |
| F | `added_to_deck` true on playing cards that came in by purchase, Standard pick, DNA or Cryptid (history, by sort_id) | field_audit |
| SF | `sim.shop_free` set at a cash out where a Coupon Tag fired, kept until the next cash out (history) | classify G42 |
| E (new) | a bare 42404f6 edition dict gets the schema's `type`; no value key is added (finding 1) | this build |
| SORT | sort_id = rank + 1 over all cards, `pack.dealt` remapped, `next_sort_id` = n + 1 | conv_classes b347a14 check 1 |
| CHIPS | `float(game.chips)` | same, check 2 |

Kept as 42404f6 writes them (audited, no reader): A6 and K (playing-card costs, including pack cards), S `pack_size`,
J `jokers_purchased`, BT `blind.triggered`, A4 Orbital. K has no value mapping: the audit row says "extend A6", and A6
is "kept". Its test checks that the costs are the only residual (`test_full_transfer_residual_is_named`).

## Tests

Red first: `check_convert.py` was written before `convert.py`'s mappings and `exporter.py` existed and failed at
collection (`ModuleNotFoundError: exporter`). The Rust tests were written after the code. Each class test carries
its own failing control (the mapping off), and those controls are the "fails without the mapping" evidence. Two
tests failed on their first run and led to real fixes (findings 2 and 3), not test edits.

42404f6 side (`check_convert.py`, 7 passed):

| Test | Checks |
|---|---|
| `test_field_audit_lists_every_key_on_the_43_walks` | `unaudited(gs) == []` on every state of the 43 Stage 0 walks (763) |
| `test_an_unlisted_key_fails` | control: an unlisted top-level, current_round, card or blind key makes `convert` raise |
| `test_convert_never_changes_the_game` | fingerprint and sort_id counter unchanged by `convert` on 10 walks |
| `test_sort_ids_are_ranks_and_chips_a_float` | ids 1..n in 42404f6's order, `next_sort_id` n + 1, float chips; control: the prototype's absolute ids |
| `test_all_mappings_off_is_the_pinned_prototype` | `off=ALL_MAPPINGS` equals the pinned prototype (sha256 `9674e4de...`) |
| `test_each_mapping_switch_changes_only_its_own_fields` | each mapping off changes only its `MAPPING_PATHS`; each non-rare mapping changes something |
| `test_bare_edition_gets_its_type_and_keeps_no_value` | E, with an E-off control |

Rust side (60 new, all passed):

| Test | Checks |
|---|---|
| `test_rs_convert::test_every_converted_state_loads_and_round_trips` | `from_dict(convert(gs)).to_dict() == convert(gs)` on 3,521 class-data snapshots and variants |
| `::test_state_hash_stable_across_a_no_op_edit` | stable across to_dict/from_dict and a same-phase `replace_state`; control: +1 dollar changes it |
| `::test_mapping_class[B,C,D,H,T,A,L,I,U,R,P,M,F,SF]` (14) | Stage 0's transfer-step protocol. With the mapping off on both states the class shows (B 46, C 92, D 54, H 46, T 92, A 16, L 36, I 2, U 46, R 63, P 49, M 8, F 3, SF 1 steps); with every mapping on, none of those paths differs at any of those steps |
| `::test_history_negative_control[A,M,F,SF]` (4) | history cleared: the class returns (A 16, M 8, F 3, SF 1 steps); with history: gone |
| `::test_shop_free_from_tape_memory` | G42 `SF_coupon` (710020 b218_a500 t=17): Rust's own CashOut sets `shop_free`; the converted next state has it from memory, kept past NextRound; control: history-cleared false |
| `::test_full_transfer_residual_is_named` | every residual transfer difference is a Stage 0 ignore or rule-fix class (A4, J, S, P on playing cards, A6/K, BT, N, O, X, Q, W, G) |
| `::test_sort_ids_ranks_and_chips` | on every class-data state |
| `test_rs_convert_g12` (5) | G12-obs with no test-local normalisation: conv(S_21) from the re-export equals native Rust at t=21 (`matched_diff == {}`, residual only A6, A4, rng streams; no blind, chips, hands or discards path); Luchador sold: blind select, empty blind, [123] 0; controls: the prototype snapshot ends the round, B off keeps and disables the stale Hook |
| `test_rs_convert_partb` (21) | 20 matched boards equal field by field (only A6 playing-card costs and A4 Orbital differ; every rng stream equal); control: B02 against B01 differs |
| `test_rs_convert_data` (11) | load and round-trip per family; golden minimums; every golden record holds the answers; the memo is absent before the first play (menu zero) and stale after; the 2.3 list is complete; the seed check and its negative control; bare editions load without a value (control: no `type` is refused) |

## Counts

- 2.1 golden walks (`golden_py.py`, seeds 751001-751120, SWAP 751201-751204): legacy **2,147** states, honest
  **2,151** (2,147 + 4). Run 2 (exporting, hooked) observations are bit-equal to run 1 (the copied `collect_*`) for
  every key. `counter_moved_in_export` 0. Textual diff of the copies against the frozen functions
  (`out_12/copy_diff.txt`): only the `seed_offset` / `swap_seeds` parameters and their uses, plus the removed line
  `from test_pure_score import golden_walk` in `collect_honest_obs`, which would import the frozen panel-seed walk.
- 2.2 discard walks (`discard_py.py`): 640 and 500 tables give the same counts. Fixture part (seeds 11-40): 194
  hand-play states, 133 `fixture_pick`, 117 non-zero menus, 55 with the memo absent, 49 stale. Stage 2 part
  (751301-751330, whole episodes): 202 states, 133 non-zero, 41 absent, 71 stale. Instrumented arrays are bit-equal to
  the observation on every state. Control: the regenerated fixture part equals the committed
  `tests/fixtures/discard_menu.pkl` random part (frozen checkout, recorded at 6cf8a0b) on **133 / 133** states, arrays
  and every draw (`discard_fixture_check.py`).
- 2.3 fixtures (`fixtures_py.py`, seeds 751501-751608): **107** records (57 specs; each spec outside the discard family
  is also recorded as a `+dm` discard-menu state), 47 with a non-zero discard menu. Crimson Heart: engine-chosen
  debuffs: `ch_stencil_swashbuckler` j_joker, `+dm` j_stencil; `ch_after_play_prepped` j_stencil (after a play);
  `ch_stencil_debuffed` j_stencil (first of up to 40 seeds giving a Stencil). Face-down by the engine: Wheel 2 / 1
  cards, House 8, Mark 2 / 1, Fish 1 after a play. `blind.prepped` is False on every Fish and Crimson Heart state
  (42404f6 has the attribute, unlike field_audit A3's note). See finding 6 for the comparison with Rust.
- Class data (`gen_classes.py`): 43 Stage 0 walks (763 rows) plus 2 Stage 1 sidecars (85 rows), 3,521 snapshots with
  variants. The Stage 1 re-export (`p1plain`): 360 sidecars, 10,465 rows (tapes 3,342, deep 3,770, tapes3 3,353).
- Data: `/tmp/jru/stage2_testdata/` (89 MB, Linux copy of the Mac's `~/jru/stage2_testdata/`), `manifest.tsv` there
  and in `out_12/`.

## Commands

```bash
W=~/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade; B=$W/notes/decisions/rust_port/stage2/build
P="taskset -c 6 env OMP_NUM_THREADS=1 $HOME/.cache/jdvenvs/py-42404f6/bin/python"
R="taskset -c 6 env OMP_NUM_THREADS=1 $HOME/.cache/jdvenvs/py-rust023/bin/python"
$P -m pytest -q tests/parity/check_convert.py                      # 42404f6 side (needs /tmp/jru/wb)
# Mac batch: rsync scripts/ tests/ notes/decisions/rust_port/ to mac:jru/port/, the frozen tests/*.py to
# mac:jru/pre-rust-port/tests/, /tmp/jru/stage1_testdata/tapes3 to mac:jru/stage2_inputs/; then on the Mac
nohup bash notes/decisions/rust_port/stage2/build/mac_batch.sh > ~/jru/stage2_build/batch.log 2>&1 &
rsync -a mac:jru/stage2_testdata/ /tmp/jru/stage2_testdata/
for m in legacy honest; do $P -I $B/golden_py.py /tmp/jru/stage2_build/xcheck_linux $m 5; done   # then cmp per file
$P -I $B/discard_fixture_check.py /tmp/jru/stage2_testdata/discard
python3 $B/manifest.py /tmp/jru/stage2_testdata; python3 $B/check_seeds.py /tmp/jru/stage2_testdata
cd $W && JRU_P1_STRICT=1 $R -m pytest -q tests/test_rs_*.py
```

## Findings (each became a converter change or a test fact, not a patch over a mismatch)

1. **Bare editions in 42404f6 (new; scoring-relevant rule-fix candidate).** Wheel of Fortune, Aura and Ectoplasm set
   `target.edition = edition` with the bare `{"polychrome": True}` (py:engine/game.py:2707) instead of
   `set_edition`'s table (py:engine/card.py:376-400). `get_edition` reads only chips / mult / x_mult
   (py:engine/card.py:684-701), so in 42404f6 such a card scores **no edition bonus**. The prototype's output failed
   Rust's import (`missing key "type"`, 32 golden states, seed 751035). Rust scores the stored values
   (scoring.rs:164-166), so mapping E adds only `type`, and the transferred state scores as 42404f6 does. Rust's own
   Aura / Wheel give the full value (Lua's rule), so native play differs from 42404f6 there. It is a rule-fix candidate
   for step 9 and an owner item: run07 / run10 trained on the no-bonus rule. 16 card instances in the honest golden walk.
2. **`shop_free` lasts until the next cash out.** The first version cleared it on leaving the shop. Rust keeps it to
   `cash_out_body` (shop.rs:54), as the residual at 710020 t=29 (NextRound) showed. Fixed in the tracker.
3. **G12-obs columns [13], [14].** With mapping H the transferred state carries Rust's refilled hands and discards, so on
   the installed (pass-through) state columns [13], [14] are Rust's values too. The new test asserts
   `[13, 14, 18, 19, 20, 122, 123, 124]` against 42404f6's observation (the Stage 1 test had the H columns at 42404f6's
   value because its normalisation touched only B and C). Native play still differs in [123] only.
4. **New audited keys from the Stage 1 tapes and golden walks:** `blind.hands` (The Eye's table, unread),
   `boss_blind_rerolls` / `boss_blind_reroll_cost` (Director's Cut / Retcon, unread; 42404f6 has no reroll action,
   G45), `most_played_hand` (Telescope scratch), card `vampired` (Vampire scratch). Each has a citation in `AUDIT_*`.
5. **The stale memo:** 55 of 194 fixture-part states and 41 of 202 Stage 2-part states have no top-level
   `discards_left` (first hand of the episode, menu all zero); 49 and 71 more hold a stale value. This matches the
   coordinator's finding in `stage2.md`.

6. **A3 `blind.prepped`, checked on Fish and Crimson Heart (`prepped_check_py.py` / `prepped_check_rs.py`).** Rust's
   native value at the deal is False for both bosses (GameBuilder, ante 8 for Crimson Heart). The converted
   `fish_prepped_at_deal` and `ch_stencil_swashbuckler` states carry False as well. Same state, same action
   (blind raised, `PlayHand((0,))`) on both engines:
   - The Fish: 42404f6 turns `C_2` face down, and so does Rust;
   - Crimson Heart: both re-pick `j_swashbuckler`;
   - `prepped` stays False on both.
   On the Fish state, writing `prepped` True gives the same flip on Rust. A3 is closed for the first play after the
   deal. Later plays and the case where `prepped` is True mid-round are not covered.

## Open issues (none blocks steps 1-2)

- **Two boss-forcing routes:** `fixtures_py.Fx.boss()` also sets Small and Big to Defeated (a real Boss-on-deck state).
  `partb_py.py` follows Rust's `force_boss` exactly (choices and on-deck only, debug.rs:316-319), so the Part B
  comparison uses Rust's route on both engines.

- **A1 on debuffed jokers:** the prototype writes `added_to_deck: true` on every owned joker. The schema says false while
  a joker is debuffed (its passives are off). This matters for the Crimson Heart and debuffed-joker fixtures in step 9.
- **F's DNA and Cryptid routes** are coded but no tape exercised them. The 3 F steps are Standard picks, and no
  purchased playing card was seen.
- **`History.complete`** is set (False for an empty history) but nothing reads it yet. For hand-built fixtures the
  history starts at the fixture's own reset, so M is "High Card" unless a boss was beaten in that run.
- **Discard menu on 10 / 12-card hands** (`boss_bell_10/12+dm`, `hd_oversized_12+dm`) is zero: no Discard slot
  matches a keep-set complement there. This is recorded as 42404f6 gives it.
- **Plan step 1's Mac batch** ("convert and load every Stage 0 and Stage 1 tape") is done (`s1plain`, 360 sidecars),
  except the Stage 0 (vi) case files and the Stage 1 case and fixture files, which hold injected states without a tape.
- `tests/test_rs_g12_obs.py` and the other Stage 1 tests still use the pinned prototype. The coordinator re-points them
  in step 10.
