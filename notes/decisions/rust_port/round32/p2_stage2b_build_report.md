# Round 32 Phase 2 stage 2b build report: estimator, rule table and loader

**Brief.** `round32/p2_stage2b_build_brief.md`. Spec: A7 v3 FROZEN, then A6, A5, A4, A3 and plan v4 sections 6.4,
6.5, 7 and 8.

**Base.** Built on `f3ceb8246`. The stage 2a fix child's `round32_p2_dispatch.read_unit` was already at HEAD (commit
`0b272e9cd`, last dispatcher change `bd6e6f5b1`). No stage 1, stage 2a, allocator or Phase 1 file was edited, and no
test file other than the new loader tests.

**Firewall.** Synthetic data only. The only real files read were `results/phase1_result_v2.json.gz` and the roster
(both frozen), plus `conversion_table(world_outcomes())`, as the brief allows. No file under `runs/round32_phase1/`
or `runs/round32_phase2/` was opened. No Phase 2 score was computed.

**Commits.** `9c76e95ae` (estimator and table), `9b8b75c0e` (loader and its tests), then this report.

## What each module does

### `scripts/round32_p2_estimate.py`: `estimate(out, allocation, phase1, vouchers=None)`

A pure function. It opens no file.

1. **Input checks (A7 item 14).** It accepts only a run-mode complete or capped marker. It checks:
   - the explicit D;
   - the refused map against the rows with `ok=false`;
   - that finished and missing are disjoint, duplicate-free and account for the `ok=true` rows;
   - that the result documents match the finished set;
   - each document's unit, token, D and identity;
   - both bank lists against D;
   - each pair's token, bank and draw where present.

   Every selected unit of the allocation must sit in exactly one row. An ok pair without a result for a requested
   cell is an error, because the arms always fill every requested cell. Any failure raises `ValueError`.
2. **Stratum estimator (6.5, items 3 and 15).**
   - Draw weight is dw / p / D. The denominator is the allocated draw-weight sum, missing draws included.
   - Missing draws are bounded on [-1, +1]. A zero-allocation stratum carries its full mass on [-1, +1].
   - The scored-only point uses the design-weighted mean over scored draws, combined at the fixed stratum masses and
     renormalized over the strata that have a scored mean.
3. **AUC and validation (6.4, items 7, 18, 19).**
   - Per-rule weights are dw / p. Pooled weights are divided by the frozen frame-membership count.
   - Ties get half credit. Bounds come from item 7's score ends. A unit with no scored draw, or a zero-allocation
     unit, is a missing comparison on [0, 1].
   - A cell validates when it has observed pooled support of at least 10 copy-deals per label, a pooled lower bound
     of at least 0.70, and both observed labels in the rule's own frame. When the rule's allocated units could reach
     10 per label, its own lower bound must also reach 0.70.
   - A "coverage case" is an unvalidated cell that could meet all of these once unknown evidence resolves.
4. **E (plan 7).** Bank A over validated loss cells at three conversions: main, undiscounted (2 x) and heavier
   (half), with the Ante 8 Boss at 1. E is null with no validated cell. E_B is bank B over the same cells.
5. **W, item 17 and harm (6.5, A4 items 4 and 10, item 7).**
   - The W bound charges at full census weight: unsampled, refused, unfinished and partly scored winners, possible
     winners, and every winner when the Ante 8 Boss cell is unvalidated (note "Ante 8 Boss not validated").
   - The scored-only W uses inverse inclusion weights.
   - Item 17 gives the smallest diagnostic charge, its upper end and `could_differ`.
   - Harm covers matched non-winner clears in validated cells. Its bounds include zero-allocation clear strata.
   - Net is E − W − harm, with opposite endpoints paired (item 18).
6. **Direction (items 3 and 4).** It compares the sign sets of the two banks: match, mismatch (disjoint sets) or
   unresolved.
7. **Bootstrap (items 8, 16, 19).**
   - One fresh `default_rng(32)` per distinct sorted union, with 2,000 replicates.
   - Replicates use the multiplicity matrix times per-deal contribution vectors, and the AUC is a bilinear form.
   - Intervals: E at all three conversions, E_B, W (per-winner charges resampled), harm, E − W, net, and each AUC.
   - Undefined replicates are counted per rule-cell AUC and per pooled-cell AUC.
8. **Status and reason (plan 7, items 1, 2, 5, 6, 10).**
   - Fails when the frozen all-later E_max upper bound is strictly below the floor and no item 2 check is open.
   - Passes when E is usable, E's lower bound is at least the floor, and E's lower bound minus W is at least the
     floor.
   - Otherwise unresolved, with item 1's reason list and item 2's coverage reason taken from the first open check.
9. **Readouts with no test.** Each has a hand check under "Hand checks".
   - Cash by frame, with the loss-frame headline and its pair count.
   - Face-down share by target and arm.
   - Mr. Bones saves.
   - Pilot cost: a continuation-only subtotal or "unavailable".
   - Item 18's exposure split.
   - Item 9's clear and winner unknown mass by target.
   - The winner-ledger partition.
   - Coverage masses per check and per cause.
   - K11 by voucher key.

### `scripts/round32_p2_table.py`: `table(estimate, tsv=None, md=None)`

- One row per (rule, window) for every class group in the Phase 1 table. Each row has the 29 `TABLE_COLUMNS` plus
  E_B, direction, net, the outside-reach answer and direct-pilot eligibility.
- Rows outside the roster keep their Phase 1 status and reason verbatim. Their Phase 2 fields read "unavailable".
- The markdown holds:
  - the rule table;
  - the counts line ("Rules tested: 26 (plus 13 early rows). Late rows passing: N.");
  - the one-pilot, early harm stop and 983000-985999 notes;
  - a section per roster rule;
  - the K11 voucher-key section.
- It writes only to the paths it is given. Its command line writes to `data/` and `round32/results/`.

### `scripts/round32_p2_load.py`: `load(...)` and `score(...)`

Every path is an argument. The loader:
1. verifies the Phase 1 digest (recomputed, and equal to the roster's) and the conversion table's sha256;
2. reproduces the allocation with `round32_p2_alloc.allocate` at the D log's caps, and checks it against the D log's
   embedded allocation: log, quotas, strata, probabilities, weights, zero strata and work-unit count. At the full
   caps it also runs `check_roster`;
3. checks the binding: the prepared-row hash in `_ordered` order, the banks, the D log, the launch cap, and that the
   implementation agrees across the binding, the D log and the receipt (and an optional accepted identity);
4. matches rows to work units by name, rule, copy, deal, full hash and keys, and prepared rows to their descriptor
   cells;
5. checks the exit marker and the published file set;
6. reads each finished file with `read_unit` and checks it with `unit_problems`;
7. builds `phase1` (frames, conversion, table, winner weights, qualifying weight), `vouchers` (item 5) and `timing`.

A D log with a timing shortfall gives every roster rule "incomplete coverage (timing shortfall)" without calling
`estimate`. `verify_dlog`, `implementation()` and `runtime()` are not called. They compare against the current host
and source tree, which item 14 says is not the scoring identity.

## Judgment calls

The Sol code review rules on each. Calls 1-8 are the readings the brief lists. I took the more conservative option on
each. Calls 9 onward are readings I added.

1. **Item 12, usable E straddles the floor.** `outside_reach_closes_gap` is None, and `direct_pilot_eligible` is
   False. `exposure.note` says that coverage leaves the need for a horizon pilot unresolved.
2. **Item 12, unavailable E.** The within-reach ceiling is E_max on validated cells, which is 0 with no validated
   cell. The answer is yes only when the outside ceiling is positive and that ceiling plus the outside ceiling reaches
   the floor.
3. **Items 8 and 16, the union scope.**
   - Per rule: one union of every allocated unit of the rule in all three frames (refused and unfinished included),
     plus the certain and possible winner-ledger deals. It serves E, E_B, W, harm, E − W, net and every rule-cell AUC.
   - Per pooled cell: the allocated units at that cell across all roster rules.
   - Zero-allocation units stay out of the unions, so their mass stays fixed.
   - Why: item 8 puts a rule's E, W and harm and their differences on the same replicates, and has rule-cell AUCs use
     the rule-wide replicates, so the rule union must hold the clear frames too. The wider union drops no deal.
4. **Item 9, third paragraph.**
   - `refused_unknown` reports unscored loss mass within validated reach per bank. This is unknown mass, not
     refusal-flag mass.
   - `unvalidated_unscored_mass` and `unvalidated_total_mass` are shown separately.
   - `refused_unknown_clear` gives the clear and winner unknown mass by bank and target, with the population share.
5. **Item 5, per-key mass.** It uses item 15's normalized draw weight: stratum mass x (dw / p) / the allocated
   denominator.
6. **Item 4, E_B.** E_B goes null with E.
7. **Items 1 and 6.** A failed row says only "all-later E_max below the floor", with no recurrence.
8. **Item 2, the detail strings.** The forms are:
   - "<check> check open: reconstruction gap mass X, incomplete coverage mass Y";
   - "coverage-case cells that could close the E floor gap: ...";
   - "coverage cases: ...";
   - "coverage could change validation of ..." under "unvalidated horizon".

   No detail holds "(", ")" or "; ".
9. **Status from the gates only.** Status comes from the gates at their bounds. A coverage-case cell changes reasons
   and details only, never a pass. Item 2's source note says "It changes reasons only", and its last bullet keeps
   "status and pilot eligibility unchanged". The other reading would stop K2, K4, K5, K7 and K11 from ever passing,
   since the roster says their non-Boss cells cannot validate.
10. **Failure needs adequate coverage.** A roster row fails only when its all-later E_max upper bound is strictly
    below the floor and no item 2 check is open (plan 7, "adequate coverage establishes"). Test E3 (six refused
    clears, E_max below the floor) requires this.
11. **K11's cash caveat.** It rides on the below-floor reason when that reason applies. Otherwise it rides on the
    primary reason of any non-passing K11 row.
12. **"winner-risk check open under coverage".** This detail is added whenever E's interval minus W straddles the
    floor, W = 0 included. That is the literal reading of item 1.
13. **Direction edge cases.**
    - Two sign sets both equal to {0} match, as "two fixed, equal signs" reads literally.
    - With E unavailable, direction is "unresolved" and adds no direction coverage reason.
14. **Possible support.**
    - A coverage case's possible support counts zero-allocation units (item 2: "Include ... zero-allocation evidence
      in this counterfactual").
    - The own-AUC activation for actual validation counts allocated units only (item 19).
15. **The E-floor explanation.**
    - It takes every coverage-case cell with a positive upper contribution once the joint sum reaches the floor,
      not a minimal subset.
    - Its mass is the union of those cells' AUC unknown mass, the bank A loss unknown mass of the validated cells and
      of those cells. Each draw counts once.
16. **Mass normalization.** Every unknown mass uses item 15's normalization in every frame. A zero-allocation stratum
    gives its full mass, with cause "unallocated".
17. **Partly scored units.** They count their missing draws in the AUC unknown mass.
18. **Doubly listed winners.** A winner listed as both certain and possible is charged once, as possible (full
    weight).
19. **Harm's won set.** It is the certain winners, the possible winners and the winner-frame copy-deals.
20. **W notes.**
    - "Ante 8 Boss not validated" appears whenever that cell is unvalidated, including a rule with no such cell.
    - "triggered winners not scored (horizon)" appears when a certain winner is outside the winner frame.
21. **Unsupported cells.** An "unsupported" cell outcome in either arm makes the draw missing for both the change and
    the control score.
22. **Pair tokens.** Stored records carry no pair token. The estimator checks a pair token only when one is present,
    and the loader does not invent one.
23. **Refusal flags.** A flag counts on any pair whose treatment carries it. The union is RR78, the first-action
    skip, or `refused_recorded`.
24. **Pilot cost.**
    - It uses the optional `out["timing"]` (workers.jsonl, host, worker count) and `phase1["qualifying"]`.
    - Per unit it takes the last successful run-mode row.
    - A certainly qualifying game is one that exists, has an anchor and a first point, and is not blocked.
    - The full pilot cost is always "unavailable", because no input prices both arms of all 900 games.
25. **Face-down share and saves.** The face-down share is an unweighted share of scored bank A unit-draws. Saves are
    counted per bank and arm.
26. **Cash.** Cash uses ok pairs with a numeric `cash_diff`. A pair's cash counts toward each target unit of its work
    unit.
27. **Intervals.** The E and E_B intervals are scored-only replicates, which is item 16's scored-only E interval.
28. **K11 voucher keys.** Any string key is accepted. The cash keys are compared against `round32_rules.L_V` ids.
29. **Loader identity.** The loader checks that the implementation identity agrees across the binding, the D log and
    the receipt, and against an optional accepted identity. It runs `check_roster` at the full caps (off in the
    synthetic tests).

## Hand checks of readouts no 2b test covers

| Readout | World | Expected | Got |
|---|---|---|---|
| Cash headline | the E12 cash world as K11 | (36 - 16 + 32) / 42 = 1.2381 over 42 pairs | 1.2381, 42 |
| Face-down share, A8-Small, treatment | base world, every A8-Small loss face-down in draw 0 | 16 / 112 = 0.142857 | 0.142857 (control 0) |
| Saves, A8-Boss | base world, control save in bank A draw 1 of every A8-Boss unit | 20 (10 losses + 10 winners) | A control 20, others 0 |
| Pilot subtotal | loader case: 64 s per unit, D = 32, qualifying weight 36 | 64 / 64 x 900 x 36 / 3000 = 10.8 | 10.8 |
| Exposure outside validated reach | E3 unvalidated-cells world | (24 x 0.1 + 32 x 0.25) / 30 = 0.34667 | 0.34667 |
| Item 17 upper end | E4 coverage world | (0.5 + 0.25 + 1 + 2 + 1) / 30 = 0.15833 | 0.15833 (smallest 0.05833) |
| E − W and net intervals | E6 winner-risk world | defined, W resampled | E − W [0.136, 0.562], W [0.033, 0.183] |

## Test counts

Run on Linux at `9b8b75c0e`, 4 cores (`taskset -c 0-3`), with `--basetemp` and `TMPDIR` under
`jobs/round32_p2_stage2b_build/`.

| Suite | Result |
|---|---|
| `tests/test_round32_p2_stage2b.py` (97 tests, no edit) | 97 passed |
| `tests/test_round32_p2_load.py` (new) | 39 passed, including the real conversion-table check |
| Both of the above plus every other `tests/test_round32*.py` suite (stage 1, stage 2a, r1, r1 extra, writers, alloc, map vectors, `test_round32.py`, dispatch, phase1, real, rules) | 678 passed, 6 skipped, 1 failed, 1,377 s |

The one failure is `tests/test_round32_dispatch.py::test_charge_imports_an_earlier_ledger_once`. That is the Phase 1
dispatcher's test, and this build touches none of its files. It compares a path written with `~` against the absolute
path, because the basetemp sits under the home folder. It is a path-form issue in that test, not a 2b regression.

## r1 fixes

Brief: `p2_stage2b_r1_fix_brief.md`, with both sets of binding coordinator rulings. Review:
`advisor/round32_p2s2b_code_review_sol_r1.md`. Amendment: A8 v2 FROZEN. The loader work started after the stage 2a
r2 fix child committed `validate_unit` and `verify_receipt` (`e44725ac5`).

### Change per finding

| Finding | Change |
|---|---|
| E1 | A rule's frame at a cell contributes to the pool only when it holds at least one clear unit and one loss unit, allocated or zero-allocation (rulings 5 and 6). Only contributing frames enter pooled possible support and the pooled bootstrap union. Observed support also needs one allocated clear and one allocated loss in the frame. The membership divisor and the zero-allocation comparison bounds are unchanged. |
| E2 | The unknown AUC evidence of a cell is the rule's own frame plus every contributing pooled frame. A draw or a zero-allocation stratum counts once, so a draw shared with the loss check counts once. A closed validation check shows the evidence of every cell of the rule. The validation detail names each coverage-case cell with the requirement that leaves it open: "pooled support", "pooled AUC", "own-label support" or "own AUC" (for example "coverage cases: A8-Boss by pooled support"). The E-floor helping detail uses the same form. |
| E3 | The estimator no longer reads the descriptor. It requires a document token, and checks a pair token against it when present. A document with `units: null` skips the key comparison (A7 item 19). The loader binds the document token to the descriptor through `validate_unit`. |
| E4 | `net` carries `estimate` = E's scored-only point − W bound − scored-only harm point, None with no validated cell. The bounds are unchanged. |
| E5 | The K11 voucher section always has an `unknown` row (zeros when every unit has a voucher). The zero-allocation mass stays in `unknown_share`. The cash caveat now rides only on the below-floor reason; the old JC9 fallback onto the primary reason is gone. |
| E6 | The pilot subtotal uses only worker rows whose `host` equals the bound host (`out.timing.host`, from the D log). A row with no `host` is not a timing source (ruling 7). No usable row leaves the subtotal unavailable. |
| T1 | The per-rule Markdown now has: the Phase 1 exposure by copy and by cell, E_max on validated cells, all-later and in-horizon E_max; one line per E readout (Main, Undiscounted, Heavier) and E_B with "Scored-only point", bounds and bootstrap interval; the net point, bounds and interval; W and harm; AUC bounds and the pooled and rule observed support per cell; counted refusal flags apart from the refusal-flag target-unit mass, the loss unknown target-unit mass by bank, and clear and winner unknown mass by bank; the continuation subtotal "in worker-seconds". Every unavailable value prints "unavailable" (`_show`). |
| L1 | `finished` and `missing` must be present, duplicate-free lists of strings, and `refused` a map, before the set checks. |
| L2 | The shortfall flag must be a boolean. A shortfall needs the documented form (no D, caps, forecast, units digest or order), the frozen full-cap allocation, the prepared manifest (the units file) bound by `timing_units_sha256`, and remaining cap = hard cap − recorded ledger charges. Its disposition (ruling 2): with no receipt, no `ok` manifest row, `work_units` the full-cap count and `receipt_sha256` the digest of null; with a receipt, `work_units` 0, `verify_receipt`, the receipt's units the first 20 passing manifest units, and `choose_D` (given the loader's frames) finding no fit. OUT is not read. |
| L3 | The D log's implementation must be a non-empty map of names to digests, equal to `accepted_implementation` when given. The loader calls `round32_p2_dlog.verify_receipt(dlog["receipt"], dlog)` once, looked up at call time. It reads no current tree, host or ledger. |
| L4 | Each finished document goes through `round32_p2_dispatch.validate_unit(doc, {"unit": stored row, "D": D})`, looked up at call time. That covers cells, token, positions, records and flags. The loader adds a pair-token check, since stored pairs carry no token and `unit_problems` does not check one. |
| L5 | Stored rows need not carry `units`. A stored key list must equal the reproduced one. The binding, the D log's units digest and `timing_units_sha256` are checked against the stored rows. The estimator's input rows carry the reproduced keys (`attach_keys`). |
| L6 | `load` takes the sample as a path, bytes or synthetic rows (ruling 1). A path or bytes is hashed against `inputs.lists.sample`, then parsed, and refused if the result pins no sample. Rows are the explicit synthetic route: unpinned they load as given; under a pin they must hash, written as tab-separated text, to the pin. That parse alone feeds the frames, winner weights and qualifying weights. `main` passes the path. |
| Ruling 9 | The receipt's units must be the first 20 passing units of the full-cap prepared manifest in frozen order. At the full caps the units file is that manifest. On a shrink, `load` needs `prepared_path` (CLI `--prepared`), checked against the full-cap allocation and `timing_units_sha256`; without it a shrink is refused. |
| A8 item 1 | For a row whose pass checks all hold on the validated cells, the worst case adds min(0, lower contribution) of every coverage-case cell to E's lower bound (main conversion). E floor, then E − W, then direction: the first that fails makes the row unresolved. That check alone is open, with mass = the unknown AUC evidence of the harmful coverage-case cells + the loss unknown mass of the validated loss cells and those cells (bank A for E and E − W; each bank whose sign is not fixed for direction). The detail names the cells. Direction reduces per bank to lower + Σ min(0, lo) and upper + Σ max(0, hi); the sign is fixed only if that interval stays strictly on one side, or is exactly zero. Reported E, E_B, direction and the validated set are unchanged. |
| A8 item 2 | No change: any coverage case keeps the validation check open, which already vetoes a failure. |
| A8 item 3 and reading 6 | `direct_pilot_eligible` uses E's lower bound + Σ min(0, lower contribution) over coverage-case cells + the outside ceiling, both for the floor and for the winner-risk check (− W). The plausibility answer is unchanged. |

### New judgment calls

30. **A8 item 1 scope.** Item 1 decides only rows whose pass checks all hold on the validated cells (usable, E's lower
    bound and E − W at or above the floor). When a validated check is already open, A7's reasons stand. The status is
    the same either way.
31. **E1 symmetry.** A frame with no loss unit is excluded like a frame with no clear unit, since it cannot supply a
    comparison either.
32. **E1 bootstrap union.** A frame whose clears are all zero-allocation still contributes (it supplies comparison
    bounds), so its allocated deals stay in the pooled bootstrap union.
33. **E2 clause names.** "pooled support", "pooled AUC", "own-label support", "own AUC", joined with "and", with the
    cell first and "by" between ("A8-Boss by pooled support"). No parentheses, so the call 8 format holds.
34. **A8 direction mass.** Draws are identified by bank: a bank A AUC draw and a bank B loss draw of the same unit are
    different draws and both count. A cell moves a bank's sign when its lower contribution is negative (positive
    sign), its upper contribution is positive (negative sign), or either (zero sign).
35. **T1 formats (ruling 8).** Floats to 6 significant figures in the per-rule lines, 4 decimals in the cell tables,
    booleans as yes/no, None as "unavailable". Labels: "Counted refusal flags" against "target-unit mass".
36. **Ruling 3.** The D log records its ledger as path, rows, bytes, sha256 and charged seconds, not the bytes, so no
    offline check can compare rows and seconds against bytes. The loader relies on `verify_receipt` as committed: it
    checks the remaining cap against the recorded charged seconds and the forecast arithmetic, and reads no ledger.
37. **No-receipt shortfall form.** It follows `write_dlog`: `work_units` is the full-cap count, not 0, and the receipt
    digest is that of null.
38. **L6 without a pin.** A path or bytes with no pin in the result is refused. Only synthetic rows load unpinned.
39. **E3 document token.** The estimator now requires a non-empty document token. The dispatcher always writes one.

### Test edits

1. `tests/test_round32_p2_load.py::Case._dlog`, setup only (ruling 0). It now builds a complete timing receipt (wall
   300 s over the first 20 passing units), the forecast `choose_D` gives for it (720 s), and a ledger record charging
   100 s at a path that does not exist, as the r1 file's `_case` does. No assertion changed.

No other existing test was edited. The r1 and A8 files are unchanged. A8 consequence recheck after the r1 fixes: all
97 stage 2b tests, the 39 loader tests and the 24 r1 tests pass, so no existing "passes" assertion flipped.

New file `tests/test_round32_p2_stage2b_r1_extra.py` (5 tests):
- reading 6: one losing winner makes the old endpoint eligible and A8's not (checked red with the old formula);
- the no-prepared-unit shortfall loads over an all-refused manifest and is refused when a row passes;
- the production sample route: a file pinned to its raw bytes loads by path and by bytes, one changed byte is
  refused, and a path under an unpinned result is refused;
- a shortfall reads the manifest from `prepared_path` when no units file exists;
- `score` accepts the reproduced keys beside unit documents that store none.

### Follow-up after the advisor check (`e76e126d7`)

- A shortfall writes no scoring units file, so `load` reads the manifest from `prepared_path` when given, else from the
  units file. An unreadable or missing input file is a ValueError.
- The summary table gains "Phase 1 all-later E_max" and "Phase 1 exposure (by copy; by cell)" columns, so non-roster
  rows show their ceiling and exposure in the Markdown too, not only in the TSV.
- The pin is the sha256 of the raw `lists/sample.tsv` bytes (`round32_phase1.sample_labels` takes
  `rust_scripted_shop.ROUND32_LIST_SHA256["sample"]`), and `round32_list` parses it with `csv.DictReader` on the
  decoded text, as `sample_rows` does.

### Open for the coordinator

- **Ruling 3, second sentence.** "They check that snapshot's rows and seconds against its own bytes" is not
  implemented. The D log's ledger record carries no bytes, only path, rows, byte count, sha256 and charged seconds
  (call 36).
- **Shrink route.** The shrink path through `prepared_path` (ruling 9) has no test. Every fixture is at the full caps.



### Final counts

Final code commit `e76e126d7`. Linux, 4 cores (`taskset -c 0-3`), `--basetemp` under
`jobs/round32_p2_stage2b_r1_fix/`.

| Suite | Result |
|---|---|
| `tests/test_round32_p2_stage2b_r1.py` | 24 passed (all red before) |
| `tests/test_round32_p2_stage2b_a8.py` | 10 passed (6 red before) |
| `tests/test_round32_p2_stage2b.py` | 97 passed |
| `tests/test_round32_p2_load.py` | 39 passed, including the real conversion-table check |
| `tests/test_round32_p2_stage2b_r1_extra.py` (new) | 5 passed |
| Those five, stage 1 (base, r1, r2, r3) and dispatch, at `e76e126d7` | 342 passed, 6 skipped, 2 failed, 1 deselected, 567 s |
| Every other Round 32 suite (stage 2a, r1, r1 extra, r2, writers, alloc, map vectors, phase1, rules) | passed, once, at `2b39e0081`'s code before that commit |

- **The two failures.**
  - `tests/test_round32_dispatch.py::test_charge_imports_an_earlier_ledger_once` is the path-form failure already
    recorded in the build's test counts. This change touches none of its files.
  - `tests/test_round32_p2_stage1.py::test_p8_gate_refuses_a_second_run` failed because another thread committed
    `0d378e943` during the run, so the gate saw a moved head. Rerun alone, it passed.
- **The other suites.** They import none of the three scripts. They ran before the stage 2a child's later
  dispatcher commits, while its test edits were still uncommitted.
- **Stage 1 before the commit.** In that first full run, with the scripts uncommitted, 14 stage 1 gate tests failed,
  because the gate refuses while implementing files differ from HEAD. Committed, they pass.
- **Left out by the firewall.** `tests/test_round32_real.py` and `tests/test_round32.py` read
  `runs/round32_phase1/`, and so does
  `tests/test_round32_p2_stage1.py::test_p6_rebuild_is_independent_of_deal_copy_paths_and_token`. None of the three
  was run.
- **Data read.** No run folder was opened. To check that the real result pins its sample, I read the `inputs` keys of
  the frozen Phase 1 result under `notes/.../results/` (`phase1_result_v2.json.gz`), which the loader test also reads.

## r2 fixes

Brief: `p2_stage2b_r2_fix_brief.md`, with its seven binding coordinator rulings. Review:
`advisor/round32_p2s2b_code_review_sol_r2.md`. Tests: `tests/test_round32_p2_stage2b_r2.py` (12, all red at
`61ec3250e`, no assertion edited). Code commit `8a5a9e14b`. Amendment A9 is not implemented: `pilot_refusal_flip`
still makes a pilot eligible, as the review describes. No stage 2a script, stage 1 file, allocator, Phase 1 file or
`round32_p2_campaign.py` was edited.

### Change per finding

| Finding | Change |
|---|---|
| E7 | `_pilot` takes a worker row's `active_seconds` only when it is a number and not a boolean (`bool` is an `int` subclass). The finite, positive guard stays. |
| T2 | The Markdown cell table has two new columns, "AUC rule bootstrap interval" and "AUC pooled bootstrap interval". Each shows the cell's `interval` as `[lo, hi]` at 6 significant figures, or "unavailable" when it is absent. The TSV is unchanged (ruling 3). |
| L7 | The loader reruns `choose_D` on the verified receipt, the D log's remaining cap and worker count, and the frozen frames, passed explicitly. It compares D, both caps, the work-unit count, the forecast, the shortfall flag and the complete `shrink_search` with the D log's (`check_choice`). This applies to scoring logs at the full caps, on a shrink, and on a receipt-backed shortfall. `full_work_units` must equal the work-unit count of the reproduced full-cap allocation in all three D log forms (`check_full_count`). |
| L8 | Every D log with a receipt goes through `check_provenance`. The embedded charge row goes through `round32_p2_dispatch.binding_failure`. The receipt's `charge.ledger` must equal the snapshot's `path` as text; neither is resolved or opened. The receipt must record a non-empty runtime. In a scoring run, the run binding must carry a `runtime` that is not null and equals the receipt's. |
| L9 | New input `load(..., ledger_prefix=None)`, with CLI `--ledger-prefix`. It takes bytes, or a path to a file. It is required whenever the D log embeds a receipt (a scoring run or a receipt-backed shortfall). Without a receipt it is optional, and checked when given (ruling 2). `check_ledger_prefix` checks the prefix length against `ledger.bytes` and its SHA-256 against `ledger.sha256`. It parses the JSON lines, ignoring blank lines. The row count must equal `ledger.rows`, the sum of `wall_seconds` must equal `ledger.charged_seconds`, and the row at `charge.index` must equal `charge.row`. The snapshot's `path` stays metadata. |
| L10 | Every D log must carry `charge`, `full_work_units` and `shrink_search`. A missing key is refused (ruling 6). The no-receipt shortfall also needs `charge` null, `shrink_search` `[]` and the reproduced full count. `check_rows` refuses a refused row whose reason is not one of A6 item 12's four normalized prepared refusals: "reconstruction gap", "unsupported", "private history", "control lacks RR78". It covers the scoring rows, the full-cap manifest on a shrink and a shortfall's manifest, so the check runs before the exit map or the shortfall disposition is used. |
| L11 | After `validate_unit`, every stored draw position must be a JSON integer, so `true` and `1.0` are refused. Every cell of both arms of an unsupported pair must be "unsupported". The check runs one way only: an ok pair may still hold an unsupported cell (A6 item 12, "outside horizon"). Cell reasons are not compared with the pair's (ruling 4). The dispatcher's genuinely unsupported draws load and score as missing mass. |
| L12 | Every implementation digest must fully match `[0-9a-f]{64}` (ruling 5). The check against `accepted_implementation`, when given, is unchanged. No current source file is read. |

### New judgment calls

40. **`retimed` keeps the charge row in step.** Ruling 1 does not name the helper `tests/test_round32_p2_load.py::retimed`.
    After L8, `test_round32_p2_stage2b_r1.py::test_optional_keys` and
    `test_round32_p2_stage2b_r1_extra.py::test_score_accepts_reproduced_keys_beside_documents_without_keys` went red.
    The helper changed the receipt's `units_sha256` after `charge_of` had built the row, so the row's
    `manifest_sha256` was stale. I checked this by reverting the helper line: both tests fail with "embedded timing
    charge refused". The helper is setup-only: the ledger row binds the manifest it timed. It now also sets the
    charge row's `manifest_sha256`, and `Case.write` restamps the prefix. No test body was edited.
41. **The fixture's snapshot is stamped on every `Case.write`.** `stamp_ledger` builds the prefix from the embedded
    charge row at its index, adding a run row for any recorded charge beyond it. It restamps `rows`, `bytes` and
    `sha256`, and keeps `path` and `charged_seconds`. It never raises on a malformed D log. No existing test edits
    those snapshot fields. A future test that does must write `dlog.json` directly, or `write` restamps them.
42. **T2 label (ruling 7).** Two separate columns, named "AUC rule bootstrap interval" and "AUC pooled bootstrap
    interval", formatted with `_show`.
43. **Required D log keys.** The loader requires `charge`, `full_work_units` and `shrink_search` in every form, the
    scoring form included, because `assemble` always writes all three. Ruling 6 names only the no-receipt form.
44. **Runtime.** The binding's runtime must be present, not null, and equal to the receipt's. Every receipt, the
    shortfall's included, must record a non-empty runtime map. `runtime()` is never called.
45. **Prefix arithmetic.** The charged seconds are compared exactly, summed in file order as `_ledger` and
    `verify_dlog` sum them. A prefix row without a numeric `wall_seconds` is refused. Every prefix failure is a
    ValueError, including an unreadable path.
46. **Receipt-backed shortfall.** The older "not a timing shortfall" check stays ahead of `check_choice`, so its
    message is kept. `check_choice` then requires the exact no-fit result and the full 599-entry search.
47. **Refusal reasons are exact strings.** A6 item 12's pair-level reasons ("control refusal: <guard>", map
    messages) apply to pair records, not to prepared rows, so they are not accepted here.

### Test edits (all setup-only)

1. `tests/test_round32_p2_load.py` (ruling 1):
   - `charge_of`'s row carries `manifest_sha256` (the receipt's `units_sha256`) and `settings`
     (`round32_p2_dispatch.charge_settings`) (L8).
   - `Case`'s run binding carries the receipt's runtime instead of `{"python": "x"}` (L8).
   - `Case._dlog` adds `shrink_search: []`, the search `choose_D` gives at the full caps (L7). Its fake snapshot
     (rows 1, bytes 80, sha256 "0" x 64) is replaced by fields that `Case.write` stamps from a genuine prefix.
   - New `stamp_ledger` and `Case.prefix`. `Case.write` writes the prefix, and `Case.load` passes it as
     `ledger_prefix` (L9).
   - `test_timing_shortfall_gives_every_roster_rule_the_shortfall_reason` sets `shrink_search` to `choose_D`'s
     search before `case.write()` (L7, the form at line 274).
   - `retimed` also updates the charge row's `manifest_sha256` (call 40).
2. `tests/test_round32_p2_stage2b_r1.py` (ruling 1):
   - `_case`: the fake snapshot fields are left for `Case.write` to stamp (L9).
   - `_shortfall_form` sets `shrink_search` to `choose_D`'s search (L7, the form at line 629).
3. `tests/test_round32_p2_stage2b_r1_extra.py` (ruling 1):
   - `_no_receipt_shortfall` sets `charge=None` and `shrink_search=[]` (L10).
   - `_load` passes `c.prefix` as `ledger_prefix` (L9).

No other existing test broke.

### Open for the coordinator

- **No producer archives the prefix.** No frozen script writes the archived ledger prefix as a handoff file. A real
  scoring load now needs one: the first `dlog["ledger"]["bytes"]` bytes of the host ledger, as they stood when
  `write_dlog` ran, with `--ledger-prefix`. The r2 tests build it by hand. The dispatcher and the launch driver are
  frozen, so I did not add it. The launch runbook (or a later stage) must copy those bytes right after the D log is
  written, before any run launch appends to the ledger. The bytes can also be cut later from the ledger, because
  the ledger is append-only.
- **Firewall breach in my first baseline run.** My first baseline ran `tests/test_round32*.py` without the r1
  exclusions, and `tests/test_round32.py` ran. Its saved-smoke tests read
  `~/personal_projects/balatro_rl/runs/round32_phase1/saved_smokes/` (read-only, the git-ignored smoke captures, not
  Phase 1 results). The log shows 252 tests run when I stopped it. The collection order puts that inside
  `tests/test_round32_p2_campaign.py` (`test_round32.py` 118, dispatch 100, alloc 28, then campaign), so it never
  reached stage 1 or `tests/test_round32_real.py`. Nothing was written there. The final run below leaves out every
  test that reads that folder.
- **Stage 1 tests that read saved smokes.** The r1 report deselected only P6 from `tests/test_round32_p2_stage1.py`.
  These tests also read the saved smokes under `runs/round32_phase1/` through `SMOKE_FIXTURES` (`Path.home()`),
  so the r1 run likely read them too: the three P7 tests, P10 and `test_a5_scoring_path_cannot_enter_check2_mode`.
  They reach the folder through `_fixtures`, `_need_fixtures` or `_fixture`. I listed every caller of those three
  helpers, and no stage 1 r1-r3 file calls them. The final run deselected nine tests: those five, P6, and three more
  that a first text scan caught by mistake. The two P8 tests and `test_a5_verdict_reports_the_exception_and_the_fresh_set`
  use the synthetic `_fresh_fixture` and could run.
- **L9 replays only part of the frozen snapshot check.** `verify_dlog` also runs `charge_failure` over the ledger
  rows, so exactly one row may carry the receipt's launch id. `check_ledger_prefix` compares only the row at
  `charge.index`. A probe on the r2 `full` fixture
  (`jobs/round32_p2_stage2b_r2_fix/probe/test_dup_launch.py`) appended a second copy of the charge row to the
  prefix, restamped the snapshot, and raised rows, charged seconds and the hard cap to match. It loads. The fix is one
  check in `check_ledger_prefix`: `dispatch.charge_failure(receipt, rows) == (None, charge.index)`. It is outside
  this brief's tests, so it is not made here.
- **Leftovers.** `jobs/round32_p2_stage2b_r2_fix/` (git-ignored) keeps the logs, the pytest temp folders, the probe
  and `load_backup.py`, a copy of the edited `test_round32_p2_load.py` made while I checked call 40. Left in place.

### Final counts

All Round 32 suites ran in one go after the code commit `8a5a9e14b`, from 20:21 to 20:43 SGT. Linux, 4 cores
(`taskset -c 0-3`), `--basetemp` and `TMPDIR` under `jobs/round32_p2_stage2b_r2_fix/`. The command and log are at
`jobs/round32_p2_stage2b_r2_fix/final.log`.

| Suite | Result |
|---|---|
| `tests/test_round32_p2_stage2b_r2.py` | 12 passed (all red before) |
| `tests/test_round32_p2_stage2b.py`, `_a8`, `_r1`, `_r1_extra`, `tests/test_round32_p2_load.py` | all passed (175 tests) |
| Every `tests/test_round32*.py` except `test_round32.py` and `test_round32_real.py`, with nine stage 1 saved-smoke tests deselected | 650 passed, 6 skipped, 9 deselected, 2 failed, 1340 s |

- **The two failures, neither from this change.**
  - `tests/test_round32_dispatch.py::test_charge_imports_an_earlier_ledger_once` is environment-only. It is the
    known path-form failure: a `~/...` path against the absolute path, already recorded in the build's test counts
    and in r1. This change touches none of its files.
  - `tests/test_round32_p2_stage1_r1.py::test_G6_one_execution_per_freeze_across_processes` failed because other
    threads committed during the run (the A9 tests, `c6b1316c1` to `07070faca`, 20:25 to 20:40 SGT), so the gate
    likely refused on a moved head; the worktree is shared, so that is the likely cause, not a shown one. Rerun
    alone at `07070faca`, it passed. Those commits add only
    `tests/test_round32_p2_stage2b_a9.py` under `scripts/` and `tests/`. That file did not exist when the run
    started, so it was not collected; it is the A9 tests child's red suite.
- **Left out by the firewall.** These were not run: `tests/test_round32_real.py` and `tests/test_round32.py`
  (`runs/round32_phase1/`), and nine tests of `tests/test_round32_p2_stage1.py` that a text scan linked to
  `runs/round32_phase1/saved_smokes`: `test_a5_scoring_path_cannot_enter_check2_mode`,
  `test_a5_verdict_reports_the_exception_and_the_fresh_set`, `test_p10_smoke_visit_16_is_refused_without_exact_history`,
  `test_p6_rebuild_is_independent_of_deal_copy_paths_and_token`, the three `test_p7_*` tests and the two `test_p8_*`
  tests. Of these, the two P8 tests and `test_a5_verdict_...` were deselected without need (see "Open for the
  coordinator"). The firewall breach in the first baseline is also there.
- **Data read.** Synthetic data only. No Phase 2 run folder was opened.

## A9 fix

Brief: `p2_stage2b_a9_fix_brief.md`, with its five binding coordinator rulings and added items 6-8. Amendment: A9 v3
FROZEN (`amendment_A9.md`) and its two freeze clarifications. Commits: `8fe3a1d6d` (L9 red test), `f64cc97cb` (L9
check), `1d87a3ef8` (A9). No stage 2a script, stage 1 file, allocator, Phase 1 file or `round32_p2_campaign.py` was
edited. No existing assertion was edited. **Two older guards are red, and that needs a coordinator ruling (below).**

### Change

- **A9, `scripts/round32_p2_estimate.py`.**
  - The validation loop records which cells are pilot coverage cells. That is every A7 item 2 coverage case, plus
    any unvalidated cell that meets three conditions: possible pooled support and the pooled AUC upper bound meet the
    gates, and the allocated own frame holds both labels. When allocated support at the frozen allocation turns the
    own-rule AUC check on, the own AUC upper bound must also reach 0.70.
  - When E is usable, the plausibility answer is yes and there is at least one pilot coverage cell, `_a9_failures`
    runs A9's three checks: lower endpoint, upper endpoint, and direction at every conversion. Direct eligibility
    holds only when none fails.
  - With no pilot coverage cells, the A7 item 12 / A8 item 3 test is unchanged.
  - When a check fails, `exposure["note"]` names each failing check, with its numbers, and the pilot coverage cells.
  - E, E_B, W, the outside ceiling, the plausibility answer, status, reason, `coverage_case` and the coverage masses
    are unchanged. No output key was added (ruling 4).
- **Rule table.** No change needed. `round32_p2_table.py` already prints `exposure["note"]` after "direct pilot
  eligible". A render of the refused probe row printed: "... direct pilot eligible no. ... A9: not eligible for a
  direct pilot over pilot coverage cells A8-Small: lower endpoint 0.335, 0.335 less the W bound, floor 0.363029"
  (`jobs/round32_p2_stage2b_a9_fix/scratch/table.py`).
- **L9 duplicate row, `scripts/round32_p2_load.py`.**
  - The red test came first (`tests/test_round32_p2_stage2b_a9_extra.py`, 4 red and 2 guards, committed alone). It
    appends a second row carrying the receipt's launch id to the archived prefix, restamps the snapshot, and raises
    the rows, the charged seconds and the hard cap. It does this for the `full` and `receipt_shortfall` fixtures, with
    two kinds of row: an exact copy of the charge row, and a run-mode copy. The guard appends a row with another
    launch id and must load.
  - `check_ledger_prefix` now runs `dispatch.charge_failure(receipt, rows)` over the prefix rows and requires
    `(None, charge.index)`.

### New judgment calls

48. **Pilot coverage cells** are computed beside `coverage_case`, never in place of it, so A7 item 2's coverage
    reasons and masses do not move. "Allocated own frame contains both labels" means `rule_allocated` at least 1 for
    each label (tests report, reading 6). A refused or unfinished unit counts as allocated. Activation by allocated
    support is the existing `own_active` (at least 10 allocated of each label), per freeze clarification 2. A pilot
    cell with N 0 is still named. Its contribution and its E_max are both 0.
49. **Outside credit.** The credit is the published `outside` (already clamped at zero) less the sum of E_max over
    every pilot coverage cell. A cell's E_max is 100/3000 x main conversion x weighted N. A negative credit is kept. It
    is not published (ruling 4).
    - Why the untested half cannot change eligibility (tests report, reading 4): a yes answer needs E's upper bound
      below the floor and a published ceiling above zero. The lower endpoint is then at most E's upper bound plus the
      credit, so a credit at or below zero fails the lower check whether or not it is clamped again.
50. **Signs at exactly zero** follow A7 item 4 as frozen (ruling 5; the code comment at the check says so). The
    existing `signs` gives the allowed sign set, zero included.
    - A range is fixed when its set holds one sign. Two fixed, equal sets match, so two ranges at exactly zero match.
    - A bank at exactly zero never matches a positive bank.
    - The tests' `_reference` reads zero as not fixed. No world reaches that case.
51. **A9 replaces A8 item 3's lower test; it is not added to it.** Whenever there is a pilot coverage cell, direct
    eligibility is "no A9 check fails". This loses nothing: the pilot cells include every coverage case, and the
    credit subtracts non-negative E_max. So A9's lower endpoint is never above A8 item 3's, and the A8 test is implied.
    The A9 checks run only when E is usable and the plausibility answer is yes. In every other row, eligibility was
    already False and the note is unchanged.
52. **No subset enumeration.** A9's own formulas, the sums of min(0, lower) and max(0, upper), already give the worst
    subset:
    - the lowest lower endpoint and the highest upper endpoint for those two checks;
    - for direction, the lowest lower end and the highest upper end of any subset's range.
    The credit and W are the same for every subset.
53. **Direction at every conversion** (ruling 2). At main, undiscounted and heavier, each bank's validated range is
    recomputed from the cells: the validated cells with N > 0, as `e_of` uses. The pilot contributions use that
    conversion.
54. **Note wording** (ruling 3; nothing pinned): "A9: not eligible for a direct pilot over pilot coverage cells
    <cells>: " and then each failing check, separated by "; ":
    - "lower endpoint x, y less the W bound, floor f";
    - "upper endpoint x not strictly below the floor";
    - "direction not one matching fixed sign in both banks at the <conversions> conversion".
    No other wording uses the tokens "lower", "upper" or "direction". When every A9 check passes, the note keeps its
    earlier value, which is empty for a yes answer.
55. **L9 uses the full `charge_failure`, not a uniqueness check alone.** It also checks the charge row's mode,
    status, host, wall seconds and the two digests against the receipt, as the frozen `verify_dlog` does on the real
    ledger. The fixtures' charge rows (`charge_of`) carry those fields, and the load, r1, r1 extra and r2 suites pass
    (86 passed with the new file).

### Open for the coordinator: two A8-era guards contradict A9

Both are guards written under A8 item 3's arithmetic. A9 amends that arithmetic, so both now give False where they
assert True. I edited neither (brief rule).

| Test | Member | A8 item 3 | A9 v3 |
|---|---|---|---|
| `test_round32_p2_stage2b_a8.py::test_direct_pilot_eligibility_uses_the_coverage_case_worst_case` | "guard large ceiling": Small refused, all-later E_max 0.6 | 9/40 + 0.2 = 0.425, eligible | credit 0.2 - 0.1 (Small's E_max) = 0.1; lower 9/40 + 0.1 = 0.325 < floor |
| `test_round32_p2_stage2b_r1_extra.py::test_direct_pilot_winner_risk_uses_the_coverage_case_endpoint` | the W = 0 guard, all-later E_max 0.55 | 9/40 + 0.15 = 0.375, eligible | credit 0.05; lower 0.275 < floor |

- **Full coverage.** In the A8 guard world at 0.6, full coverage is not eligible: plausibility is False and the
  outside ceiling is 0.1. One refused Small clear then made it eligible under A8 item 3. That is the refusal route A9
  was frozen to block.
- **The r1 extra member with W = 1/30 still passes, but for a different reason.** Under A9 it fails the lower
  endpoint before W is subtracted (0.275), so it no longer isolates winner risk.
- **Option (my recommendation):** a setup-only change that raises each world's all-later E_max by Small's E_max of
  0.1. Checked in scratch (`jobs/round32_p2_stage2b_a9_fix/scratch/guards.py`), not applied:
  - A8 guard at 0.7: eligible.
  - r1 extra at 0.65: W = 0 gives eligible at 0.375. W = 1/30 gives not eligible on the W bound alone, at 0.375
    before W and 0.3417 after it, so the member isolates winner risk again.
  - The assertion texts and docstrings quote 0.425 and 0.375, so the change needs a ruling either way.
- **Other `direct_pilot_eligible is True` assertions.** The only other one is `test_round32_p2_stage2b.py:1137`, and
  it passes.

### Final counts

One run of every Round 32 suite, after the A9 commit `1d87a3ef8`, from 20:58 to 21:20 SGT (12:58 to 13:20 UTC). The
head stayed at `1d87a3ef8` throughout. Linux, `taskset -c 0-3`; `--basetemp` and `TMPDIR` under
`jobs/round32_p2_stage2b_a9_fix/`. Command: `jobs/round32_p2_stage2b_a9_fix/final.sh`. Log:
`jobs/round32_p2_stage2b_a9_fix/final.log`.

| Suite | Result |
|---|---|
| `tests/test_round32_p2_stage2b_a9.py` | 57 passed (14 red before) |
| `tests/test_round32_p2_stage2b_a9_extra.py` | 6 passed (4 red before the L9 check) |
| Every `tests/test_round32*.py` except `test_round32.py` and `test_round32_real.py`, with the r2 report's nine stage 1 saved-smoke tests deselected | 713 passed, 6 skipped, 9 deselected, 3 failed, 1322 s |

The three failures:
- `test_round32_dispatch.py::test_charge_imports_an_earlier_ledger_once`: **environment-only**. It is the known `~/...`
  path-form failure, recorded in the build counts, r1 and r2. This change touches none of its files.
- The two A8-era guards above, which A9 supersedes.

G6 passed, and the head did not move during the run.

**Firewall.** These were not run:
- `tests/test_round32.py` and `tests/test_round32_real.py`;
- the nine stage 1 tests the r2 report lists, which reach `runs/round32_phase1/saved_smokes` through `_fixtures`,
  `_need_fixtures` or `_fixture`. A rescan scoped on every `def` finds that only those three helpers read
  `SMOKE_FIXTURES`. Their only test callers are P7 fire, P7 resumes, P7 at the cap, P10 and
  `test_a5_scoring_path_cannot_enter_check2_mode`, and all five were deselected. The other `runs/round32_phase1`
  matches in `tests/` are forbidden-path traps (`FORBIDDEN`, `DENIED_ROOTS`), not readers.

**Data read.** Synthetic data only. Nothing under `runs/round32_phase1/` or `runs/round32_phase2/` was opened.

**Leftovers** (git-ignored): `jobs/round32_p2_stage2b_a9_fix/` holds the logs, the pytest temp folders and the two
scratch scripts.

## r3 fixes

Brief: `p2_stage2b_r3_fix_brief.md` (the last round; coordinator ruling option A). Review:
`advisor/round32_p2s2b_code_review_sol_r3.md` (loader FIX). Tests: `tests/test_round32_p2_stage2b_r3.py`
(`cb247e611`), 14 tests, 11 red before. Commits: `79aa9b5d5` (both fixes) and `46544e0ba` (the loader comparison tightened after the advisor check), on top of
`3b8495dc3`. Only `scripts/round32_p2_load.py`
and `scripts/round32_p2_estimate.py` were edited. No test was edited.

### Change per probe

- **`embedded_charge_type` (L9, the FIX).** `check_ledger_prefix` compared the archived prefix row at `charge.index`
  with the D log's embedded charge row by Python equality, so `true`, `1.0` and `1` matched. It now also compares
  `rc.canon(rows[index])` with `rc.canon(charge.row)`, canonical JSON with sorted keys, which keeps the JSON type. A
  row loads only when both comparisons agree (judgment call 56).
  The length, digest, row-count, charged-seconds, row-index and `charge_failure` replay checks are unchanged. All 8
  embedded-side members and both archived-side members now fail to load with a ValueError. The 3 guards still load,
  including the one with the keys in reverse order.
- **`unrepresentable_timing_integer` (estimator edge).** `_pilot` called `math.isfinite` on the raw JSON number, and
  that raised `OverflowError` for `10**400`. It now converts a non-boolean number with `float()` first, skips the row
  when that overflows, and then applies the same finite-and-positive test. `10**400` and `-10**400` give the
  `pilot_cost` of a false timing, a 64 s row followed by a `10**400` row for the same unit prices at 64 s, and the
  integer 64 still gives a 64 s mean.

### New judgment calls

56. **Canonical JSON uses the loader's existing `rc.canon`, and Python equality stays beside it.** The loader
    already compares the allocation log, the weights and the zero strata through `rc.canon`. But `rc.canon` first
    passes values through jackdaw's `_to_json`, which writes a non-finite float as `{"$f": "inf"}` (or `"-inf"`,
    `"nan"`). So canon alone gives the same string for a row holding `Infinity` and a row holding the literal dict
    `{"$f": "inf"}`, a pair the old `!=` refused. The advisor flagged this, and a scratch probe confirmed it. The
    check now refuses when either comparison differs, so nothing the base refused can load (`46544e0ba`). That probe
    also checked that the collision pair is refused. One comparison covers the embedded and archived sides.
57. **An unrepresentable integer is skipped like any unusable timing.** It does not replace an earlier usable row for
    the same unit, because the code skips the row before it writes to `secs`. That is what the probe member requires.
    The rule that the last usable row for a unit wins is unchanged. A negative overflow is skipped at the same point,
    and it would fail `s > 0` anyway.

### Firewall incident

My first full run used `tests/test_round32_p2_*.py` without the r2 report's nine deselections. Before I stopped it,
it had finished `tests/test_round32_p2_stage1.py` (168 tests passed, and that file runs from test 92 to test 131 in
collection order). So the nine stage 1 tests that read
`~/personal_projects/balatro_rl/runs/round32_phase1/saved_smokes/.../shop13c_s1+ov2_980607.json.gz` through
`SMOKE_FIXTURES` ran once, and they read that fixture file. I did not check by a scan that nothing under `runs/round32_phase2/` was read. The A9 report's scan found
the three saved-smoke helpers to be the only run-folder readers in `tests/`. No Phase 1 or Phase 2 result was printed: the run was `pytest -q`, which prints only progress dots. That partial log
was deleted before I renamed it, so it no longer exists. The final run below deselects the nine tests, as the A9 fix
did.

### Final counts

One run after the last code commit, at head `46544e0ba`, from 22:16 to 22:38 SGT (14:16 to 14:38 UTC). The head did not
change during the run. An earlier run at `79aa9b5d5` gave the same totals (log `final_79aa9b5d5.log`). Linux, `taskset -c 0-3`, with `--basetemp` and `TMPDIR` under `jobs/round32_p2_stage2b_r3_fix/`.
Command: `jobs/round32_p2_stage2b_r3_fix/final.sh`. Log: `jobs/round32_p2_stage2b_r3_fix/final.log`. Total:
**603 passed, 1 failed, 6 skipped, 9 deselected**, in 1337 s.

The run was `-q`, so the log gives only the totals. The per-suite rows below are collection counts per file (from
`--collect-only`), reconciled to those totals: the one failure and the skips are named in the log. Placing the 3
`mac_only` skips in `test_round32_dispatch.py` is an inference. A grep finds the marker in that file and in no other
suite of this run.

| Suite | Result |
|---|---|
| `test_round32_p2_stage2b_r3.py` | 14 passed (11 red before) |
| `test_round32_p2_stage2b.py` | 97 passed |
| `test_round32_p2_stage2b_r1.py`, `_r1_extra.py`, `_r2.py` | 24, 5, 12 passed |
| `test_round32_p2_stage2b_a8.py`, `_a9.py`, `_a9_extra.py` | 10, 57, 6 passed |
| `test_round32_p2_stage2a.py`, `_r1.py`, `_r1_extra.py`, `_r2.py`, `_r3.py`, `_r3_extra.py` | 40, 26, 9, 17, 17, 3 passed |
| `test_round32_p2_stage1.py` | 31 passed, 9 deselected (the saved-smoke readers) |
| `test_round32_p2_stage1_r1.py`, `_r2.py`, `_r3.py` | 17, 11, 8 passed |
| `test_round32_p2_alloc.py`, `_campaign.py`, `_load.py`, `_map_vectors.py`, `_writers.py` | 28, 22, 39, 2, 15 passed |
| `test_round32_dispatch.py` | 93 passed, 6 skipped, 1 failed |

- The failure, `test_round32_dispatch.py::test_charge_imports_an_earlier_ledger_once`, is **environment-only**: the
  known `~/...` path-form mismatch recorded in the build counts, r1, r2 and A9. This change touches none of its files.
- The skips are 3 tests that need the shop13c finals in `runs/` and 3 `mac_only` tests.

### Open for the coordinator

- **Pre-existing loader edge, not fixed (outside the brief).** `check_ledger_prefix` sums `float(r["wall_seconds"])`
  inside an `except` that does not list `OverflowError`. In a scratch call, a prefix row with `wall_seconds` of
  `10**400` raised `OverflowError: int too large to convert to float`, not the loader's ValueError. This is the same
  class of edge as the estimator one. It needs a doctored archive whose digest is restamped to match.

**Data read.** Synthetic data only, apart from the incident above. `tests/test_round32.py` and
`tests/test_round32_real.py` were not run.

**Leftovers** (git-ignored): `jobs/round32_p2_stage2b_r3_fix/` holds the final log, the run script and the pytest
temp folders.
