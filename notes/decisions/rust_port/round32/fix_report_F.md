# Round 32 fix report F: card set from the pinned center table

Branch `t3/round32-p1fix` from `origin/round32` (`b7f60907a`). Brief: `round32/fix_brief_F.md`. Review it answers:
`advisor/round32_phase1_sol.md` (NOT SOUND: blank card set).

**Goal.** Repair the Phase 1 analysis so each captured card has its real set. Regenerate Phase 1 from the same accepted
snapshot and show what changed.

**Outcome in one paragraph.** The fix is in (`round32_rules.with_sets`, called by `load_game`). All 17 new tests fail
at the base head and pass at the fix. The full Round 32 suite passes (270 tests). The Phase 1 driver **refuses the
Linux copy** because the run's host ledger is on the Mac. I left that check alone, as the brief says, so
`phase1_table_v2.tsv` and `phase1_result_v2.json.gz` are **not written**. The coordinator must run the driver on the
Mac (commands below). To show the change in advance, a preview runs the driver's own computation on the Linux copy.
At the base code it reproduces v1 exactly. At the fix it changes only the three K13 rows, the K13 estimates and the
by-set readout keys. The roster does not change: K13 gets no roster slot.

## 1. The change

- `scripts/round32_rules.py`:
  - `center_sets()` reads the installed engine's `centers.json`. It refuses the file (ValueError) unless its sha256 is
    `round32_capture.CENTERS_SHA256`, the pin the capture checks.
  - `card_set(key)` gives the center's set. An empty key, a key not in the table, or a center with no set (`soul`,
    `undiscovered_joker`, `undiscovered_tarot`) gives `unknown`.
  - `with_sets(rec)` fills `set` in place on every card brief of a records part: each decision row's `board`,
    `consumables`, `shelf`, `pack.contents` and `pack.dealt_hand`; `shelves[*].offers`; and `offers[*]`. A captured
    non-empty set that differs from the table's is refused (ValueError, so the driver prints "refused").
  - `load_game` calls `with_sets`, so every consumer reads the derived set. These are K13's offer choice, the baseline
    Joker-purchase exclusion (`_buys_joker`) and the by-set readouts (`game_readout`: `offer:<area>:<set>:<fate>`,
    `pack:<kind>:content:<set>`, `pack:<kind>:pick:<set>`, `reroll_shelf:<who>:<set>`).
- Capture, dispatcher and checker files are unchanged (`git diff origin/round32 -- scripts/round32_capture.py
  scripts/round32_dispatch.py scripts/round32_check.py scripts/rust_scripted_shop.py scripts/rust_shop_panel.py` is
  empty). The driver `round32_phase1.py` is unchanged.

## 2. Tests (red at `b7f60907a`, then green)

`tests/test_round32_real.py` (new) builds each game the way the driver does: the accepted line from `ckpt/`, the
records and public parts through `load_game`, the sample.tsv label, and the coverage verdicts. Before reading a file
it checks the file against `runs/round32_phase1/phase1_mac.SHA256SUMS`. It skips with a reason where that file is
absent. Here it ran; it did not skip.

| Test | What it asserts |
|---|---|
| `test_k13_first_anchor_is_the_reviewed_one` (4 cases) | `unit("K13", window, game)["first"]` is Sol's anchor: s1 980003 early (24, 0, a), s1 980607 mid (70, 0, a), s1 980552 late (133, 0, a), s3 980430 late (134, 0, a) |
| `test_baseline_joker_purchase_is_recognised` | every executed BUY of a `j_` shelf card in the five reviewed games is a Joker buy to `_buys_joker` (and there is at least one) |
| `test_no_blank_set_on_a_real_game` (5 games) | no brief in the records has a blank set, and no by-set readout key has an empty segment |
| `test_set_is_the_center_table_s` (5 games) | every brief's set equals the center table's for its key |
| `test_card_set_comes_from_the_pinned_center_table` (synthetic) | table lookups; empty, unnamed and unknown keys give `unknown` |
| `test_with_sets_fills_every_brief_and_refuses_a_disagreeing_set` (synthetic) | all seven locations are filled; a disagreeing captured set and a set on an unknown key are refused |

Red at the base head (rules from `b7f60907a`, new tests): **17 failed**. The four anchors failed on
`assert u["exists"]` (no K13 point at all). The baseline test failed because `_buys_joker` was False on every real
Joker buy. Each game's blank-set test listed blank sets on every brief (for example `('decisions.shelf',
'j_crazy')`). The table and `with_sets` tests failed with AttributeError.

Green at the fix (`d5efa505c`): **17 passed**. Full run of `test_round32_real.py`, `test_round32_rules.py`,
`test_round32_phase1.py`, `test_round32.py` and `test_ao_rule.py`: **270 passed in 217 s**, none skipped.

## 3. Regenerating Phase 1: refused on Linux (not weakened)

```
$ round32_phase1.py ~/personal_projects/balatro_rl/runs/round32_phase1/phase1_mac --json …   # at b7f60907a and at d5efa505c
refused: …/phase1_mac: the run is unlaunched, not finalized: no launch of this OUT in
…/runs/round32_phase1/host_ledger.jsonl
```

The run binds `~/personal_projects/balatro_rl/runs/round32_phase1/host_ledger.jsonl`. On Linux that path is the Linux
host ledger, which holds no launch of the Mac OUT. `main()` has no host-ledger override, and adding one would weaken
the check. Both refusals were with the default coverage recheck at the fix head and with `--no-recheck-coverage` at
the base head.

**For the coordinator, on the Mac analysis copy** (check out `t3/round32-p1fix`; the driver needs committed code):

```
python scripts/round32_phase1.py ~/personal_projects/balatro_rl/runs/round32_phase1/phase1_mac --json RESULT_v2.json
F=notes/decisions/rust_port/round32
python $F/fix_F/result_tools.py tsv RESULT_v2.json > $F/results/phase1_table_v2.tsv
gzip -9n -c RESULT_v2.json > $F/results/phase1_result_v2.json.gz
python $F/fix_F/result_tools.py diff $F/results/phase1_result.json.gz RESULT_v2.json > DIFF.json
cmp $F/results/phase1_table_v2.tsv $F/fix_F/preview_table.tsv     # expected: identical
```

Expected `DIFF.json`:
- `table` lists the 36 K13 cells of section 4.
- `leaves_outside_readouts` holds only `table/12/…` (K13) and `estimates/K13/…`.
- `readouts.by_set` shows 3,226 keys removed and 6,784 added, with 0 changed and 0 conservation failures.
- `readouts.other` is empty.
- `readouts_outside_by_ante` is empty (r_exits, checked, deals, excluded, omitted, partial, games).
- `inputs` differ only in `code.head` and `snapshot.checker_head`.

## 4. The diff (preview, pending the Mac run)

**How the preview was made.** `fix_F/preview.py` reads the accepted games from the Linux copy. It checks every file
against the sums, and each line and receipt against its acceptance record. It then runs the driver's steps 2-4 with
the driver's own functions: the pinned labels, documents and conversion table, `rule_acceptance`, `load_game`,
`phase1_table`, `phase1_estimates`, `readouts` and `rule_summary`. It skips only the snapshot adapter, the coverage
recheck and the digest bindings.

**Fidelity check.** Run on the base code (`origin/round32` scripts), the preview gives `rules`, `table` and `readouts`
canonical-JSON identical to the published v1. In the estimates, 100 of 722 leaves (bootstrap interval endpoints)
differ by at most 7.8e-16 relative, which is Mac vs Linux float rounding. `result_tools.py tsv` reproduces v1's
`phase1_table.tsv` byte for byte from v1's JSON.

**Table: every changed cell** (v1 → preview at the fix). Nothing changes outside K13.

| Window | Field | v1 | Fix |
|---|---|---|---|
| mid | status / reason | failed / all-later E_max below the floor | **unresolved / unvalidated horizon** |
| mid | gate / roster | False / – | False / – (unchanged) |
| mid | E_max horizon (lower = upper) | 0 | **0.2035** |
| mid | E_max all-later (lower = upper) | 0 | **1.1864** |
| mid | deals / copies | 0 / 0 | **135 / 3** |
| mid | W_1 / certain recurrence | 0 / 0 | **0.1667 / 108** |
| late | status / reason | failed / all-later below floor | failed / all-later below floor (unchanged) |
| late | E_max horizon = all-later | 0 | **0.2293** |
| late | deals / copies | 0 / 0 | **14 / 3** |
| late | W_1 / certain recurrence | 0 / 0 | 0 / **9** |
| early | status / reason | failed / all-later below floor | **unresolved / unvalidated horizon** |
| early | gate | False | **– (None)** |
| early | E_max horizon | 0 | **0.1338** |
| early | E_max all-later | 0 | **8.9863** |
| early | deals / copies | 0 / 0 | **520 / 3** |
| early | W_1 / certain recurrence | 0 / 0 | **2.2667 / 740** |

New K13 rows as `phase1_table_v2.tsv` will print them (`fix_F/preview_table.tsv`):

```
K13 mid   unresolved unvalidated horizon             False  0.2035 0.2035 1.1864 1.1864 135 135 3 3 0.1667 0.1667 108 500 0.0 True
K13 late  failed     all-later E_max below the floor False  0.2293 0.2293 0.2293 0.2293  14  14 3 3 0.0    0.0      9 500 0.0 True
K13 early unresolved unvalidated horizon                    0.1338 0.1338 8.9863 8.9863 520 520 3 3 2.2667 2.2667 740 500 0.0 True
```

Every bound is settled (lower = upper), with zero blocked weight and zero unknown weight. Per-copy exposed deals:
mid 89 / 48 / 37, late 3 / 5 / 6, early 377 / 396 / 415. Certain winners exposed: mid 5, late 0, early 68.

Why each status follows from the frozen rules (`_compose`, plan section 7):
- **Late fails.** The all-later ceiling of 0.2293 is below the 0.363029 floor. Its bootstrap interval is
  0.191-0.277 and the 2.0236 ratio sensitivity is 0.230, all below the floor as well. This is consistent with Sol's
  note that the archive's 95.7-99.5% board-full rate from Ante 4 on is compatible with scarce opportunities. Sol
  judged the hand-checked sample too small to give K13 a status; this full-snapshot count supplies one.
- **Mid is unresolved, not failed.** The all-later ceiling (1.1864, interval 1.085-1.296) clears the floor, so the row
  cannot fail. The horizon ceiling (0.2035, interval 0.152-0.260) is below the floor, so the gate is False and the
  reason is "unvalidated horizon".
- **Early is unresolved.** Early rows are exposure only. The all-later ceiling is 8.99 (interval 8.75-9.24).
- **Roster.** K13 has no passing row, so the Phase 2 roster stays the eight late passes of v1 (K1, K2, K4, K5, K7, K9,
  K11, K12). Sol's provisional allocation on that roster is not affected.

**Unchanged:**
- every other rule-window cell;
- all `rules` summaries (coverage fields, census, prefix, denominators, coverage ledger);
- the K11 voucher-list share (all windows);
- every estimate outside K13 (`estimates/K13` has 48 changed leaves; nothing else);
- every readout key outside the by-set families;
- every readout leaf outside the `by_ante` tables: all 277,115 are identical, covering `r_exits`, `checked`, `deals`,
  `excluded`, `omitted`, `partial`, `census_complete` and the `games` blocks.

**Readouts.**
- **Keys.** 3,226 blank-set keys removed and 6,784 set-named keys added across both scopes, every group and every
  ante. No set-named key that existed in v1 changed value. No readout outside the by-set families changed.
- **Conservation.** For each of the 3,226 removed keys, the new keys that replace it sum to its old total. Zero
  failures.
- **Example** (sample, group all, ante 4): `offer:shop_jokers::left_at_exit` was 6,771. It splits into Joker 4,831,
  Tarot 1,001 and Planet 939. `pack:Buffoon:pick:` (65) becomes `pack:Buffoon:pick:Joker` (65).
  `reroll_shelf:rr78:` (9,358) becomes Joker 6,818, Tarot 1,295 and Planet 1,245.
- **No unknown sets.** No readout key carries `unknown`, and no brief in any of the 1,655 games has an unknown set.

Machine-readable summary: `fix_F/preview_diff.json` (table cells, K13 estimate leaves, readout counts and the base
fidelity check).

## 5. Other fields the Rust snapshot might not carry

`fix_F/field_audit.py` (output `fix_F/field_audit.json`) tallies the distinct values of every field the rules or
driver read, over all 1,655 games: 104,004 decision rows, 479,441 shelf briefs and 5.4 M public pool cards. A field
the snapshot lacks would show as one constant (blank, None or the capture's `.get(k, 0)` default).

**`set` is the only absent field.** The public card JSON has `ability`, `added_to_deck`, `base`, `center`, `costs`,
`debuff`, `edition`, `facing`, `front`, `seal`, `sort_id` and `stickers`, but no `set`. `card_brief` reads `center`,
`costs`, `edition`, `stickers`, `seal` and `base.value`/`base.suit`, and all of those are present. After the fix, sets
take 8 values on offers and none is blank or unknown.

Constants I checked and found to be real:
- **`rank` and `suit` absent on board, consumable and shelf briefs.** Only playing cards have a `base`. In pack
  contents, rank is present on exactly the 258 playing cards (155 Default + 103 Enhanced).
- **`seal` None on board, consumable, shelf and dealt-hand briefs.** Jokers and consumables have no seal. Seals exist
  where they can: Blue, Red, Gold and Purple appear in pack contents (52) and in the public pool (464).
- **`edition` None on consumables (6,621).** Editions are carried: 64,087 board and 4,810 shelf briefs have one.
- **`consumable_slots` always 2, `interest_cap` always 25.** Both differ from the capture's default of 0, so the
  snapshot carries them. Cap 25 is expected because the arm never redeems a voucher: no REDEEM action is executed in
  any game, although REDEEM is often legal.
- **`resolved.card_sids` always None.** No executed action carries cards: 0 of 82,414. In the 40 Arcana and Spectral
  pack decisions the baseline skipped 30 times, picked a card with no targets 7 times, and sold a Joker 3 times. So the pack
  rules' "same pick" test has no card tuple to compare, which is correct.
- **`targeting.forced_card` None, `min_select` 1, `max_select` 5.** No forced card exists outside hand play. The rules
  read each consumable's own min and max, which vary (0-3).
- **`pack.return_phase` always `shop`.** The arm skips no blind, so it never opens a tag pack.
- **`row.blind_on_deck` is only Small or Big, never Boss.** The ratio is about 2:1 (69,099 to 34,905), which fits a
  field that names the blind just played and resets to Small after the Boss. Neither the rules nor the driver read
  it (`grep blind_on_deck` finds nothing in `round32_rules.py` or `round32_phase1.py`); they key on `next_cell`, which
  the coverage field `values` checks against the archive.

## 6. Production copy read only

`sha256sum -c phase1_mac.SHA256SUMS` passed before and after (8,285 files). `host_ledger.jsonl` sha256 `4ac23fc4…` is
unchanged, and no file under `runs/round32_phase1` is newer than the sums file. All jobs ran with
`taskset -c 0-3 nice -n 10`. Scratch space was the session scratchpad: the previews (18 MB each) and a 12 MB base
scripts extract.

## 7. Open points

0. **Scope notes.**
   - The preview goes beyond the brief's "stop and report" for item 3. It is labelled as a preview, binds no digest,
     and the coordinator can set it aside. Its purpose is to make the Mac run checkable cell by cell.
   - "Each rule's first anchor" was read as the four K13 anchors Sol lists. Sol's K2, K5 and K7 anchors on 980003
     already hold at the base head, so they cannot be red tests, and they were not added.
   - The work went red then green, but the `tdd` skill file was not loaded.

1. **The v2 files need the Mac run** (section 3). They are not written here. The coordinator should check that
   `phase1_table_v2.tsv` matches `fix_F/preview_table.tsv` byte for byte and that the diff is as section 3 expects.
2. **K13 mid is unresolved on "unvalidated horizon".** It is not on the roster and does not block it. The frozen rules
   send it nowhere further in Phase 2. That reading is mine; the roster freeze should confirm it.
3. **The checker has the same blind spot.** The coverage checker rebuilds briefs with the same serializer, so a blank
   or unknown set still passes coverage. The analysis now refuses a set that disagrees with the table, and the tests
   catch blank sets on real games. The checker was out of scope and is unchanged. A future capture change should add
   a set check there.
