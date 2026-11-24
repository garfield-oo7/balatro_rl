# Round 32 fix report D (analysis checkout) after code review r2 and amendment A2 v4

Branch `t3/round32-analysis`, from `origin/t3/round32-fixes` at `ad3b532b2`. Brief: `round32/fix_brief_D.md` (on
`round32`). Specification: code review r2 (`advisor/round32_code_review_sol_r2.md`), amendment A2 v4 FROZEN (sha256
39659fdaf4ad...), plan v4 (3945a7c15515...) and A1 v2 (3c0efa458b2d...). Files changed: `scripts/round32_rules.py`,
the new `scripts/round32_phase1.py`, `tests/test_round32_rules.py`, the new `tests/test_round32_phase1.py`, and this
report. The capture head (fix C's files) is untouched. Everything ran on Linux with `nice -n 10`, cores 0-3 and
`py-rust023`.

**No game was played.** The unit tests use hand-made rows, small synthetic labels and fixture snapshots.

**One new read of saved captures (add it to A2's disclosure).** After the advisor asked for a check on real records,
the fix A smoke captures were read, read only: the capture-on cells of `round32_fixa_smoke/walk1_13` and `walk4`.
These are copy 1 of deals 980607, 980052 and 980254, all three already listed in A2's disclosure. Each receipt's
verdicts were attached as coverage. Then `game_readout`, `phase1_table` (one-game acceptance) and `phase1_estimates`
ran on them, through the scratch script `smoke_counts.py`. Only match counts and timings were printed:
- all 3 games pass the mask fields, and 0 of 224 decision rows are unchecked;
- 30 of 30 exits reconcile with their pair rows;
- each estimate equals its table cell, 156 of 156 per game;
- per game, the readout takes at most 0.01 s, the table 0.02-0.06 s and the estimates 0.04-0.10 s (Linux, `nice -n
  10`, one game each; scenarios not exercised, since a one-game acceptance has no archive prefix).

No rule count, exposure value, mask-class count or gate outcome was printed or read.

| Commit | Item |
|---|---|
| `7065b4789` | B6: feasible first anchors, unknown weight per quantity, recurrence upper bound |
| `2ed0a866b` | B7 (rules side) and B8 |
| `a0874365e` | A2 items 4, 5 and 6 |
| `94b94186a` | A2 item 3 |
| `dae68b54c` | The Phase 1 driver |

## How each fix closes a family

The process note asks for properties, not examples. Each fix below has one construction that makes the probe family
fail by design:
- **B6.** First rows come from an exclusive-assignment feasibility test (a bipartite matching). A seeded property test
  compares it with brute-force enumeration of every assignment on 600 random walks, not only r2's example.
- **B7.** A class is computed only from facts that exist. The tuple requirement is read from the entity's target
  facts, the wrapper layer never decides a class, the scripted decision is its own fact, and the readout classifies
  nothing unless the game's mask fields pass.
- **B8.** Each scope computes its observations from its own members. The scope list is the acceptance, so a blocked
  game cannot reach a checked scope by any path.
- **A2 item 3.** Every rule's census, prefix, archive prefix and ledger come from one function of the per-game
  coverage verdicts (`rule_acceptance`). Every decision goes through one three-valued function (`decisions`), and
  `status` runs the two-scenario test on each one.
- **Driver.** One adapter is the only reader of the snapshot's shape. The result is a pure function of the adapted
  snapshot and the pinned inputs, and it carries its own digest.

## Items

### 1. B6: feasible first anchors

- **Exclusivity.** `Walk.first_rows` admits row x only when some candidate c lists x and every other certain
  candidate whose head (its certain selection) lies before x can claim a distinct row after x (Kuhn's augmenting
  paths over rows > x, with x itself taken by c). A non-certain candidate may not exist (an unknown fate, or no
  certain selection). The r2 probe (`Walk` with A at rows 1 and 4, B at rows 2 and 4, C at row 3) gives `[1, 2]`.
  Row 3 is no longer admitted.
- **Feasible set everywhere.** `anchors`, `first`, and every bound in `unit` (horizon, all-later, appearance, winner,
  W_1) read `first_rows`, so all of them now use the feasible set.
- **Recurrence.** Certain recurrence counts distinct certain candidates. Two certain offers are two points even while
  their rows are unresolved, because a row selects one offer. The possible count is published as
  `possible_upper_bound`.
- **Unknown weight per quantity.** `unknown_weight` is now `{quantity: {"bounds_differ", "unresolved_agree"}}` for
  appearance, recurrence, horizon, all-later, winner and W_1:
  - `bounds_differ` is the weight of non-blocked games whose lower and upper bits differ;
  - `unresolved_agree` is the weight where the bits agree but the game's first point is unresolved (not a single
    certain row keyed to one cell).

  Each quantity counts only the games it applies to: the loss ceilings count lost games, and the winner ledger and
  W_1 count won games. Blocked weight stays in `blocked_weight`.
- **Tests** (each fails at `ad3b532b2`):
  - `test_r2_probe_one_unresolved_row_cannot_supersede_two_certain_selections` (r2's probe, verbatim);
  - `test_first_rows_equal_the_enumerated_definition_on_random_walks` (the property test);
  - `test_recurrence_counts_distinct_certain_candidates_and_labels_the_upper_bound`;
  - `test_unknown_weight_per_quantity_includes_unresolved_points_whose_bounds_agree` (an uncertain winner, and a
    horizon bit that agrees while the first row is open).
- **Changed assertions in older tests:** `unknown_weight` is a dict (`test_unknown_next_blind_...`), and the
  recurrence key is `possible_upper_bound` (`test_alternatives_for_one_offer_...`).

### 2. B7, rules side

- **A targeted type needs its tuple.** `_tuple_fact` reads the entity's target facts (`targeting.consumables` or
  `pack_cards`). A use or pick that needs targets (or is Aura) and has no cards in the query is `unknown`, and so is
  an entity with no target facts or an engine error. A pick that needs no targets (a Planet, a playing card, a joker:
  checked on the engine with Standard, Buffoon, Celestial and Spectral packs, all report `needs` False) is decided by
  the entity masks.
- **Wrapper layer.** `mask_layers` maps a wrapper of `"not_applicable"` (anywhere) or None (at kinds b and c) to
  `"n/a"`, following A2 item 2 and fix C `337c0f9fe` (wrapper None at kind b). `classify` never reads the wrapper
  layer. Plan 3.3's `wrapper_masked` means base on and network off, and `available` means base and network on. The
  wrapper bit stays in the facts.
- **Scripted exclusions from the recorded decision.** `action_facts` returns `scripted_decision` for the queried
  action:
  - `taken` or `excluded`, from the row's resolved action;
  - `"n/a"` at a point where no script decides;
  - None when the decision was not recorded.

  At kinds b and c the class is `scripted` or `rule_excluded` from that fact. At a kind a exit where RR78 fired, the
  class follows the network and the script's decision is the separate fact. A kind b row without firing facts is
  still an RR78 point.
- **Absent cases queried.** `absent_legal(row)` lists RerollBoss (type 21), each legal BuyAndUse (22) entity, and
  sells at `round_eval`, legal by the captured masks and absent from the table. The readout classifies each one
  (`mask:<kind>:legal_absent`) and counts it by type (`absent:<kind>:<type>`).
- **Classify only after coverage.** `MASK_FIELDS = (decisions, masks, packs, firings)`. `game_readout` classifies a
  game's actions only when its coverage verdict passes all four. Otherwise each row counts once as
  `mask:<kind>:unchecked`. A game with no verdict is unchecked.
- **`COVERAGE_FIELDS` in the rules** equals `round32_check.COVERAGE_FIELDS` (a test pins the equality).
- **Tests** (each fails at `ad3b532b2`):
  - `test_a_targeted_type_without_its_selected_tuple_stays_unknown`;
  - `test_the_wrapper_layer_not_applicable_never_makes_an_action_unknown`;
  - `test_scripted_exclusion_comes_from_the_recorded_decision_apart_from_the_policy_mask`;
  - `test_readouts_query_the_legal_but_absent_actions_and_need_the_mask_coverage`;
  - `test_the_rules_coverage_fields_are_the_checkers`.
- **Changed assertion in an older test:** a legacy kind b row's wrapper is `"n/a"` (`test_mask_facts_are_separate...`).

### 3. B8: readouts

- **Original rows.** `game_readout` reads every raw decision row for metrics by point kind. Only the qualifying walk
  coalesces.
- **Scopes are checked populations.** `scopes` gives `sample` (the accepted prefix deals' games) and `census` (the
  accepted arrivals, with `partial` True while an arrival is missing or blocked). Each holds only games the
  acceptance weighs. `readouts` computes each scope's observations and `r_exits` from its own members. No unscoped
  exit list remains.
- **The `all` scope.** It is never labelled checked. A game it cannot read is counted as `unreadable` and stops no
  other scope. A checked scope re-raises, because an accepted game that cannot be read is a defect. The driver does
  not publish `all`.
- **Per-exit R records reconciled.** `exit_record` checks each exit's summary against its pair rows:
  - the pair count against the evaluation's `pairs`;
  - `passing` against the number of passing pairs;
  - `best_passes`, `sell_key` and `buy_key` against R's own best pair.

  R's best pair is the best passing pair, else the best scored pair, by `replacement_rule.py`'s rank (highest mean
  score, then lower bound, joker index, slot), not by the highest `r`. An unreconciled exit is listed with its
  mismatches and kept out of the `r:*` metrics (`r:exits_unreconciled`). The `firings` coverage field (fix C)
  reconciles the evaluation payload with `rr_log`, so the per-exit check is made against reconciled R data.
- **Tests** (each fails at `ad3b532b2`):
  - `test_readout_metrics_by_point_kind_come_from_the_original_rows`;
  - `test_per_exit_trade_readouts_are_checked_against_the_r_pairs`;
  - `test_each_scope_is_its_checked_population_and_a_blocked_game_cannot_crash_it`.
- **Changed older test** `test_readouts_scopes_groups_and_executed_reroll_spending`:
  - its pair fixture now carries `mean_new`, and its evaluation's `best_passes` is 0, since that fixture's pairs all
    fail (the old fixture was inconsistent with R);
  - the exit list is read from `out["sample"]["r_exits"]`.

### 4. A2 item 3: prefix, ledger and the two-scenario test

- **Prefix from per-game coverage.** `rule_acceptance(rule, coverage, labels)` replaces the per-field form. Its inputs
  are `coverage`, {(copy, deal): {field: passes}} for the accepted games, and the sample.tsv labels. A game is usable
  for a rule when it is accepted and passes every field in `RULE_FIELDS[rule]`. From that it builds:
  - **the census:** complete when every arrival is usable; a missing or blocked arrival is carried at weight 1 by its
    label and the gate is withheld;
  - **k:** the longest complete-deal prefix of usable games, in the 500 deals' hash order;
  - **the weights:** 1 for each arrival, 1,000 / k for each prefix non-arrival;
  - **the archive prefix (`ArchivePrefix`):** k' is the longest prefix of deals whose games are all accepted,
    whatever their coverage. It carries its weights (census at 1, usable non-arrivals at 1,000 / k') and its blocked
    non-arrivals;
  - **the coverage ledger:** every accepted non-arrival failing a rule field, with its design weight and the failed
    fields. It is never added to the prefix weights.

  The driver publishes the census, k, its deals, k', its deals, the archive-blocked games, the blocked fields per game
  and the ledger for every rule.
- **Three decisions, each tested.** `decisions(row)` gives `failed` (upper all-later E_max below the floor), `gate`
  (True, False, or None when the bounds leave it open) and `roster` (W_1's bounds against the upper E_max; None
  between). Early rows carry `failed` only.

  `status(row, withheld, scenarios)` recomputes the decisions in two scenarios on the archive prefix:
  - **lower:** blocked non-arrivals unexposed;
  - **upper:** blocked non-arrivals possibly exposed (`unit(None)`): an appearance for their copy and deal, and their
    archived loss in each ceiling any window anchor could reach, once per ceiling.

  A decision that is determinate on the rule's prefix and changes or becomes None in either scenario is withheld, with
  reason "incomplete coverage" (never "unvalidated horizon"). The early row is included. `coverage_test` publishes
  base, lower, upper and withheld for each decision. `phase1_table` adds the scenario rows, the prefix used
  (`{"k", "archive_k"}`) and the ledger.
- **Tests** (each fails at `ad3b532b2`):
  - `test_rule_acceptance_from_per_game_coverage_with_the_archive_prefix_and_ledger`;
  - `test_decisions_are_three_valued`;
  - `test_a_decision_coverage_could_change_is_withheld_as_incomplete_coverage`;
  - `test_phase1_table_runs_the_coverage_test_on_the_archive_prefix`.
- **Migrated older tests:** `test_rule_acceptance_takes_the_shortest_prefix_of_the_rule_fields` and
  `test_scopes_follow_the_accepted_prefix_and_census` now pass per-game coverage, since the per-field form is deleted.

### 5. A2 items 4, 5 and 6

- **Item 4, the bootstrap.** In `phase1_estimates`, every census arrival is fixed at its observed contribution, on
  any deal. Each draw resamples the k prefix deals with replacement and carries each drawn deal's non-arrivals; a
  deal with zero non-arrivals is still drawn. `bootstrap_counts(k)` is one set of 2,000 draws per k, from a generator
  seeded 32 for that k, read-only and cached, so every rule with the same k uses the same draws whichever asks first.
- **Item 5, the ratio sensitivity.** It is 2,659 / 1,314 per non-arrival at k = 500 (`RATIO_NON_ARRIVAL`) and
  `"unavailable"` below. The gate keeps 1,000 / k.
- **Item 6, K11's list share.** `k11_share` walks the unrestricted voucher rule (`K11_any`, K11's affordability,
  reserve and legality tests) once. Its first-anchor exposure per game, at the design weights for each ceiling, is
  attributed to the voucher selected at that first point. Shelves are read in displayed slot order, so a tie at a
  point goes to the first slot. Exposure goes to L_V, to another voucher, or to "unresolved" when the feasible first
  rows name both kinds of voucher. The share is published as bounds (formula in interpretation 7), never above 1. The
  frozen K11 row and `K11_any`'s own E_max are reported beside it.
- **Tests:**
  - `test_bootstrap_holds_the_census_fixed_and_resamples_the_prefix_deals`;
  - `test_ratio_sensitivity_only_at_the_full_prefix`;
  - `test_k11_list_share_is_a_subset_of_one_unrestricted_voucher_walk`.

  All three fail at `ad3b532b2`. In the older `test_phase1_estimates_...`, `ratio_weights(acc)` now takes the
  acceptance alone, and the share is read as bounds.

### 6. The Phase 1 driver (`scripts/round32_phase1.py`)

- **Flow (`run`).**
  1. `adapt(snapshot)`.
  2. Load the sample.tsv labels, refused unless pinned. Refuse any accepted game outside the list.
  3. Verify the plan, A1 and A2 by sha256 against `PINS`.
  4. Build the conversion table from the Round 29 archive (`world_outcomes`).
  5. Build `rule_acceptance` for the 13 rules and the readouts, from the snapshot's per-game verdicts.
  6. Load only the games usable for some rule (records and public parts through `load_game`; never the hidden part,
     never a raw folder), each tagged with its label and coverage.
  7. Run `phase1_table`, `phase1_estimates` and `readouts`. The `all` scope is dropped.
  8. Call `rebuild()` and refuse if the snapshot's digest changed.
  9. Return the JSON with its own digest.
- **Output.** `schema`; `inputs` (the snapshot's digest, OUT, disposition, ledger digest, capture head and game
  count; the sample list sha256; the three document sha256s; the conversion table's digest; the analysis head and
  whether the driver's code is uncommitted); `rules` (per rule and the readouts: fields, census with the missing
  arrivals, prefix k with its deals and non-arrival weight, archive k' with its deals and blocked games,
  denominators, the withheld reason, blocked fields per game, the coverage ledger); `table` (every window row with
  its first-anchor keys per game, unknown weights, scenario rows, coverage test, status and reason); `estimates`;
  `readouts`; `digest`. `verify_result` checks the digest.
- **CLI.** `round32_phase1.py OUT --json RESULT [--recheck-coverage] [--allow-dirty]` calls
  `round32_check.accepted_snapshot(OUT)`. It exits with a message when that function is absent (before fix C is
  merged) and refuses uncommitted driver or rules code unless `--allow-dirty`.
- **Tests** (`tests/test_round32_phase1.py`, on fixture snapshots in fix C's shape):
  - `test_a_complete_census_with_a_truncated_prefix`: the purchase rules stop at k = 2 of 4 (a `shelves` failure)
    while K3 uses 4; the JSON shows the prefixes, the archive prefix, the blocked fields and the ledger; the digest
    verifies, and a changed result fails verification;
  - `test_a_blocked_arrival_withholds_every_gate_and_is_carried_by_label`: every gate is withheld, the census readout
    is partial, and the blocked game is never loaded;
  - `test_a_blocked_non_arrival_flips_a_decision_in_one_scenario`: K3's `failed` is withheld by the upper scenario
    only;
  - `test_a_stale_or_invalidated_snapshot_is_refused`, in seven cases: an incomplete run, an invalid run, an identity
    run, a doc altered after its digest, verdicts that are not the receipt's, a line that is not its acceptance
    record's, and a doc naming a game with no accepted line;
  - `test_a_run_that_changes_before_publication_is_refused`;
  - `test_documents_must_hash_to_their_frozen_pins`;
  - `test_the_driver_hashes_like_the_checker`;
  - `test_the_real_sample_list_gives_the_plans_design`: the pinned sample.tsv with every game passing gives 341
    arrivals, k = k' = 500, weights summing to 341 + 2 x 1,314 = 2,969 and an empty ledger for every rule and the
    readouts; one failing non-arrival stops K1's prefix just before its deal and enters the ledger at weight 2.
- **Against fix C's real function.** In a scratch copy of fix C's tree (see "Tests" for the head) with this branch's two
  scripts, fix C's own test helpers built a capped production OUT of 3 sample games (no game played, archive and
  coverage stubbed as in fix C's tests). `adapt(round32_check.accepted_snapshot(OUT))` read it, its digest matched,
  and the same OUT refused once its manifest said incomplete. The scratch copy is outside the repository.

### The adapter's interface

`adapt(snap) -> Snapshot` is the only code that reads the snapshot. The coordinator wires it at merge by passing
`round32_check.accepted_snapshot(OUT)` (as `main` already does) and `rebuild=lambda:
round32_check.accepted_snapshot(OUT)`.

- **Input `snap`:** `{"doc": {"schema": "round32-accepted-snapshot-v1", "mode": "production", "disposition":
  "complete" | "capped", "out", "head", "ledger_sha256", "cells": {"production": {"copy:deal": {"line_sha256",
  "coverage": {field: bool}}}}, "digest"}, "games": {"production": {(copy, deal): {"line", "capture_dir", "ledger":
  {"sha256", "copy", "deal"}, "coverage": {"record_sha256", "copy", "deal", "fields": {field: [failures]}}}}}}`.
- **Refusals:**
  - another schema or mode;
  - a disposition other than complete or capped (incomplete or invalid);
  - a digest that does not recompute;
  - doc and games that name different games;
  - a line, acceptance record and receipt that disagree, or a receipt for another game;
  - verdicts that are not the receipt's over exactly the coverage fields;
  - a production game without a receipt.
- **Output `Snapshot`:** `digest`, `out`, `disposition`, `ledger_sha256`, `head`, and `games` = {(copy, deal):
  `AcceptedGame(key, line, capture_dir, coverage {field: bool}, line_sha256)`}.

## New constants and interpretations

1. **Feasibility (B6).** A certain candidate's head is its own row: a certain selection names exactly one offer, so
   it is never another candidate's alternative. A non-certain candidate may be absent. The first point is the
   earliest point among existing candidates.
2. **"Settled" for unknown weight (B6).** A game is settled when no point can exist, or one certainly exists at one
   feasible row keyed to one cell. Otherwise its agreeing bits count in `unresolved_agree`.
3. **`MASK_FIELDS` = decisions, masks, packs, firings (B7).** These are the fields a mask class reads: the table and
   resolved action, the mask layers and targeting facts, the dealt hand, and RR78's recorded decision.
4. **Absent-legal set (B7).** RerollBoss (21), BuyAndUse (22) per legal entity, and SellJoker and SellConsumable at
   `round_eval`, each only when legal by the captured masks and absent from the table (plan 3.3, `phase0_code.md` G3).
5. **R's best pair (B8)** is the rank in `replacement_rule.evaluate` (line 543), which `fire_rr` calls; `_rank` at line 1030 is the same key. Passing first, then mean score, lower bound, index, slot,
   not the highest `r` as before. The exit check compares the pair count, the passing count, `best_passes` and the
   best pair's keys.
6. **Bootstrap seeding (A2 item 4).** "Seed 32, the same draws within each accepted prefix" is read as a generator
   seeded 32 for each k, so a rule's draws do not depend on evaluation order.
7. **K11 share bounds (A2 item 6).** With x, y and u the L_V, other and unresolved exposure (each with lower and upper
   bounds), the share lies in [x_lo / (x_lo + y_hi + u_hi), (x_hi + u_hi) / (x_hi + u_hi + y_lo)]. It is None
   (unavailable) when a denominator is 0. A game blocked by label is unresolved.
8. **"First anchor tie" (A2 item 6).** The selected voucher at a point is the first eligible one in displayed slot
   order. `_shelf` now sorts every area by slot. This is a no-op when shelves are already recorded in slot order.
9. **Reason precedence (A2 item 3).** A `failed` that is True stays failed only if no scenario changes it. Any
   decision withheld by the test gives "incomplete coverage", which replaces "unvalidated horizon" and the gate-False
   reasons; a withheld roster replaces "incomplete coverage (W_1)". A base `failed` of False that a scenario makes True
   is recorded as withheld, but declares nothing, since only `failed` True is ever declared.
10. **Scenario weights (A2 item 3).** Both scenarios use 1,000 / k' for every non-arrival in the archive prefix and 1
    for the census. Accepted games of the archive prefix that pass the rule's fields keep their own certain and
    possible bounds.
11. **The coverage ledger (A2 item 3)** lists every accepted non-arrival that fails a rule field. Such a game always
    lies outside the rule's prefix, since its deal ends the prefix. Its weight is its sample.tsv design weight.
12. **The driver loads every game usable for some rule.** A rule reads only the games in its own acceptance, so a game
    loaded for K1 never enters a rule that blocks it.
13. **Unchecked call shapes kept.** `phase1_table(games, {key: w}, conv)` and `readouts(games)` still work for
    `tests/test_round32.py` (fix A's file). They are marked unchecked and every gate is withheld. The driver never
    uses them.

## Tests

- **At this branch's head:** `tests/test_round32_rules.py`, `tests/test_round32_phase1.py`, `tests/test_round32.py`,
  `tests/test_round32_dispatch.py` and `tests/test_ao_rule.py`. The result is in the table below.
- **Red-first.** This branch's `tests/test_round32_rules.py` run against the `ad3b532b2` rules module (a scratch copy
  imported first) gives the failure count in the table below. Every new B6, B7, B8 and A2 test above is among the
  failures. The driver tests cannot run at `ad3b532b2`, which has no driver.

| Run | Result |
|---|---|
| Full set at `bbeddaabc` (before the real-list test) | 227 passed, 3 skipped, 0 failed (180 s). The skips are `test_round32_dispatch.py:102`, `:520` and `:542`, which need the three shop13c finals in `runs/`, not present in this worktree |
| Merged tree: fix C `4764528e9` with this branch's two scripts and two test files, plus a scratch adapter test on fix C's real `accepted_snapshot` | 269 passed, 4 skipped, 0 failed (215 s). The tree was a scratch copy outside the repository |
| Rules tests against `ad3b532b2` | 26 failed, 56 passed: the 19 new tests and the 7 older tests whose assertions changed (listed under each item) |

## Open points

1. **Fix C drift.** The adapter was written against `accepted_snapshot` at `73f328f67`. It was checked against fix C's head
   `4764528e9` (the merged-tree run above). `fix_report_C.md` was not yet on `origin/t3/round32-fix-c`. If fix C changes
   the snapshot shape, only `adapt` changes.
2. **Coverage re-check cost.** `--recheck-coverage` re-runs every coverage check through `accepted_snapshot(...,
   recheck_coverage=True)`. It is off by default because the receipts are re-verified byte for byte. The coordinator
   should decide whether the production analysis turns it on.
3. **Merging `tests/test_round32.py`.** It calls `phase1_table(games, {key: w}, conv)` and `readouts([game])`. Both
   still work (unchecked). If fix C rewrites that test, it should keep those shapes or move to the driver.
4. **The `firings` field gates the per-exit records.** The readouts acceptance requires it, and a game failing it
   leaves the scopes. An exit is also kept out of the `r:*` metrics when its own summary disagrees with its pairs.
5. **`all` is not published.** The plan names the sample and the census. The unchecked `all` scope is only computed
   inside `readouts`, for one-off diagnostics.
6. **The ratio sensitivity at k = 500** uses the frozen 2,659 / 1,314. It assumes all 1,314 non-arrivals are
   accepted, which k = 500 with a complete census implies.
7. **Review r3.** This branch stays off the capture head. A review of the analysis checkout can run on
   `t3/round32-analysis` without a new identity batch.
