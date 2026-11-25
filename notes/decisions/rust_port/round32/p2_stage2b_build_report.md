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
