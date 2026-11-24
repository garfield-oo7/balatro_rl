# Round 32 fix report B (rules, Phase 1 gates and readouts) after code review r1

Branch `t3/round32-fix-b`, from `origin/t3/round32-build` at `eabbfa947`. Brief: `round32/fix_brief_B.md` (on
`round32` at `a6655ed84`). Spec: the Sol code review r1 (`advisor/round32_code_review_sol_r1.md`), amendment A1 **v2**
(`round32/amendment_A1.md` on `round32` at `3143aa562`, which the coordinator said supersedes v1), and plan v4.
Files changed: `scripts/round32_rules.py` and `tests/test_round32_rules.py`, plus this report. The capture, checker,
dispatcher, panel and shop scripts are fix A's and are unchanged here. No games were run and nothing ran on the Mac.
Everything used Linux, `nice -n 10`, cores 0-3 and `py-rust023`. The only game data read was the three saved smoke
captures in the build worktree.

| Commit | Item |
|---|---|
| `ec8792fc6` | A1 v2 (Suit Tarots, The Hanged Man); review point 5 (Death) |
| `e8b33ad84` | B7, rules side (separate mask facts) |
| `f7f8a97d9` | B6 (admissible first anchors, bounds, acceptance, statuses) |
| `751a5efdb` | B8 (readouts, estimates, sensitivity, bootstrap) |
| `aa87e4d71` | fix A's contract (`cb47e6a11` on `t3/round32-fix-a`); readouts and bootstrap follow the accepted prefix; unchecked weights withhold the gates |
| `a07165db3` | tests: behavioural assertion first where a new name hid it |

## Items

### A1 v2: Suit Tarots and The Hanged Man (`resolve`)
- **Suit Tarot.** Available only when its output suit is the preferred suit. Every selected card must be ranked
  (non-Stone) with a base suit other than the preferred suit; a Wild Card counts as its base suit. The tuple with the
  most cards wins, ties going to the smallest position tuple.
- **The Hanged Man.** Every selected card must be ranked with a base rank other than the preferred rank. The most
  cards win, then the smallest ascending list of base ranks (Ace high), then the smallest position tuple. With no
  preferred rank it is unavailable.
- **Tests.** `test_a1_suit_tarot_ranked_base_suit_cards_only` covers the coordinator's case: hand Stone, 5♠, 9♥, K♦
  with Hearts preferred gives (1, 3), which is 5♠ and K♦. It also covers a Wild Card counted by its base suit, and a
  hand whose only off-suit card is a Stone Card (unavailable). `test_a1_hanged_man_ranked_cards_most_then_lowest_base_ranks`
  covers the Stone case from the Opus note, and the Ace-high ordering with the position tie break.
- **These tests pass at `eabbfa947` as well.** A1 v2 writes down what the resolver already did, as the amendment's own
  "Effect" says. They pin the behaviour; they are not red-first tests.

### Review point 5: Death
The rightmost selected card is the engine's donor, and any ranked receiver is eligible, including one of the
preferred rank. The rightmost donor is taken, then the lowest-rank receiver. `test_death_allows_a_receiver_of_the_preferred_rank`
covers [K, K], which was unavailable before and is now (0, 1), and a hand where the card mask leaves only two Kings.
It fails at `eabbfa947`.

### B7, rules side: separate mask facts
- **`action_facts(row, t, e, cards, firings)`** returns the plan 3.3 facts as separate fields:
  - legality from the type mask, the entity mask, and, for a targeted tuple, the resolver's independent check;
  - the table index;
  - membership in each mask layer: base, wrapper and network, with the network `"n/a"` at a kind b or c point,
    where no network mask exists;
  - the scripted decision: RR78's firing, its step k and next step (`reroll`, `trade` or `stop:<reason>`), the
    firing's stop, and R's outcome and ineligible-pair counts by class. A kind c point is marked as the
    post-scripted exit.
- **`classify` derives the class from those facts.** The classes are `engine_illegal`, `unknown`, `legal_absent`,
  `base_masked`, `wrapper_masked`, `rule_excluded`, `scripted` and `available`:
  - `wrapper_masked` means base on and network off, as plan 3.3 defines it, whether RunWrapper's mask or the
    policy's took the action out (the facts say which). A network-masked action is no longer called rule-excluded.
  - `rule_excluded` is an alternative at a scripted point, with the reason in the facts.
  - `scripted` is the action the script took there.
- **The tuple check runs even when the table holds the tuple.** A tuple the facts cannot resolve is `unknown`, never
  `available`. A missing entity mask is also `unknown` (on the smoke game 980607, every entity action in a table has
  its mask).
- **The mask field names live in one accessor, `mask_layers`.** It reads fix A's `masks` = {base, wrapper,
  network} (network `"not_applicable"` at kinds b and c) and its `scripted_exclusions`, or else the eabbfa947 keys
  `base_mask` (the table prefix), `wrapper_mask` (RunWrapper's mask, None at kinds b and c) and `net_mask`.
- **Kind b and c rows need fix A's capture.** On the eabbfa947 smoke captures every table action at a kind b or c
  row classes `unknown` (110 and 22 in 980254, 93 and 18 in 980607), because those rows carry no wrapper layer.
  Fix A's capture records it (`masks.wrapper`) there. The hand-made tests use fix A's documented row shape, and one
  test pins that an eabbfa947-shaped kind b row stays `unknown`.
- **Readouts include RR78 stops by reason and R's ineligible classes** (per evaluation; `r_pairs` holds scored pairs
  only, with status `fail` throughout the smoke).
- **Tests:**
  - `test_mask_facts_are_separate_and_the_network_is_not_a_rule` covers the base/network distinction, an RR78 stop,
    R's classes, and the post-scripted exit.
  - `test_pack_pick_facts_on_the_engine` puts a real Arcana pack in the engine with The Magician as pack card 0, which
    makes this an actual PickPackCard with targets (review open point 14). The resolver's tuple (0,) is legal, in the
    table and available, and K6 selects it. The engine's `Game.check` accepts it, and stepping it makes that Ace
    `m_lucky`. A tuple of three cards is `engine_illegal` and the engine refuses it. With the target facts made
    unresolvable, the same tuple is still in the table but classed `unknown`.
  - One assertion in an older test changes: in `test_mask_classes_from_reads`, base and wrapper on with the network
    off is now `wrapper_masked` (it was `rule_excluded`). That row gains the `base_mask` real rows carry and the entity
    masks for types 22 and 15.

### B6: admissible first decisions and coverage bounds
- **Coalescing.** Rows with the same step, public-state hash and resolved action are one logical decision, and the
  first in engine order is kept. On the smoke games this takes 48 rows to 34, 66 to 51 and 110 to 91: a kind c exit
  with no scripted step repeats its kind a proposal. Row ids are kept, and K13's exit label reads the raw kind c rows.
- **Next blind.** A row whose next blind is not established spans the cells between the nearest established rows
  before and after it, capped at the archived terminal cell (`spans`). It is never dropped.
- **Per offer and fate.** A purchase rule's point for an offer can be the last certainly legal selection, or any
  unresolved row after it that could select the offer. An unresolved row can select any offer of the rule's area on
  its shelf that is not taken later. A point certainly exists when that last certain selection exists and the fate is
  certainly unbought. Each pack and K12 point is its own candidate.
- **First anchors as a set.** `Walk.anchors` is the set F of cells the first actionable decision could key to. A loss
  counts in a lower bound only when a point certainly exists and every member of F reaches the loss. It counts in an
  upper bound when any member does. The horizon, all-later, recurrence, winner and W_1 bounds all use F. Recurrence
  counts candidates, so alternative rows for one offer are one point.
- **Next blind.** `next_blind` reads fix A's checked `next_cell` when the row has it, else the blinds beaten and the
  ante, as before.
- **Acceptance.** `Acceptance` is the documented interface: accepted weights, blocked games with their weights and
  labels, the census flag, k and the prefix deals. `rule_acceptance(rule, read_prefix(path)["fields"], labels)` builds
  it from fix A's reader output (`round32_check.read_prefix`, keys as tuples; the older "copy:deal" strings are also
  read). A plain weights map counts as unchecked and withholds every gate. Each rule reads only its own coverage
  fields (`RULE_FIELDS`, including fix A's new `masks` and `values`):
  - its prefix is the shortest of those fields' prefixes;
  - its census misses are their union;
  - a blocked game keeps its design weight in the upper bounds.
- **Statuses.**
  - A withheld gate (census incomplete, zero-length prefix, no accepted game, or empty input) is `unresolved`, with
    reason "incomplete coverage (...)", and is never `failed`.
  - `failed` needs the accepted design's upper all-later E_max below the floor.
  - Early rows are exposure only.
  - A rule excluded by the roster test is `unresolved`, with reason "winner risk (outside the horizon)".
  - When W_1's bounds straddle the roster test, the reason is "incomplete coverage (W_1)".
- **Published per row:** per-copy game counts, losses within the horizon by cell (lower and upper), blocked weight,
  unknown weight, the recurrence counts, and each game's first-anchor key (`[step, order, kind]` when settled), its
  possible first keys and F.
- **Tests** (all fail at `eabbfa947`; see "Tests" below):
  - `test_unknown_next_blind_is_bounded_by_the_terminal_cell_not_dropped` is the review's probe: the upper bound is
    now positive.
  - `test_empty_or_withheld_input_never_fails` covers the probe's empty input, which used to give `failed`.
  - `test_first_anchors_are_a_set_not_an_interval`: anchors at A4 Small and A6 Boss with an A6 Big loss give an
    upper horizon bound of 0.
  - `test_alternatives_for_one_offer_are_not_recurrence_and_duplicates_coalesce`
  - `test_an_unresolved_row_can_select_any_untaken_offer_on_its_shelf`
  - `test_blocked_games_keep_their_weight_and_publish_the_anchor_keys`
  - `test_rule_acceptance_takes_the_shortest_prefix_of_the_rule_fields`
- **Changed assertions in older tests, all from B6:**
  - `test_walk_unknown_state_supersedes`: a certain later legal selection settles the offer's point, which the review
    calls "the last legal selection after uncertain rows". With the terminal cell outside the window, all three rows
    stay possible and the point still certainly exists.
  - `test_exposure_bounds_appearance_status_and_w1`: W_1 is now `{lower, upper}`.
  - `test_status_rules`: the roster-excluded row is now `unresolved`, and statuses carry `gate` and `roster`.
- **Smoke captures.** The certain points per window on the three smoke games equal the build report's table exactly,
  with no possible-only points.

### B8: Phase 1 readouts and estimates
- **`readouts(games, acceptance)`** reports three scopes, each with its own denominator:
  - `sample`: every copy of the accepted complete-deal prefix (the 1,500 games at the full prefix), as rates per
    sample game;
  - `census`: the accepted Ante 8 Boss arrivals, as exact counts;
  - `all`: every game read.

  The acceptance is `rule_acceptance("readouts", ...)`. Each scope reports how many games it left out. Without an
  acceptance (a one-off read) the scopes follow the labels and are marked unchecked.

  Within each scope the groups are all, copy, won, and "lost at" or "cleared" for each named cell (A5 Big and Boss,
  A6 Big and Boss, A7 Big and Boss, A8 Boss). Each group gives its game count and, by next-blind ante, each metric's
  total and its rate per game. The metrics are:
  - offers seen and their fates, by set and pack kind;
  - voucher offers by key;
  - cash, displayed interest, and interest actually accrued at the next CashOut, at each point kind ("unavailable"
    is counted, never summed);
  - interest accrued per CashOut;
  - reroll spending, one observation per executed reroll step (from `records["executed"]`), and what each new shelf
    held;
  - pack contents, picks and skips;
  - mask classes;
  - RR78 stops;
  - R's exit evaluation: pairs, passing pairs, best passes and ineligible classes.

  `r_exits` lists each exit's headroom with the best-scored pair.
- **Reroll spending reconciles.** On the smoke games, RR78's reroll spending from executed steps equals
  `rr_firings[].spend`: 0, 90 and 164.
- **`phase1_estimates(games, acceptance, conv, labels)`** reports, per rule and window, E_max (within the horizon and
  over all later cells, lower and upper) in three forms:
  - at the design weights;
  - at the ratio-calibrated weights (2,659 / 1,314 = 2.0236 at the full prefix; `ratio_weights`);
  - as a deal-cluster bootstrap interval (2,000 draws, `numpy` generator seeded 32, 2.5 and 97.5 percentiles) over
    the accepted prefix deals.

  On the smoke games every estimate equals the matching `phase1_table` E_max (156 cells, 0 mismatches).

  It also reports K11's voucher-list share: K11 against `K11_any`, a readout-only rule that is not in `RULES`. A
  withheld gate is reported as withheld, not estimated. No Phase 2 estimator was built.
- **Tests:** `test_readouts_scopes_groups_and_executed_reroll_spending`,
  `test_phase1_estimates_ratio_sensitivity_bootstrap_and_k11_share`, `test_scopes_follow_the_accepted_prefix_and_census`,
  `test_plain_weights_are_unchecked_and_census_deals_stay_fixed` and `test_next_blind_prefers_the_checked_next_cell`
  (all fail at `eabbfa947`).

## Tests

At the final code (`a07165db3`), `tests/test_round32_rules.py`, `tests/test_round32.py`,
`tests/test_round32_dispatch.py` and `tests/test_ao_rule.py`: **126 passed, 2 skipped, 0 failed** (16 s).
- The skips are `test_round32_dispatch.py:125` and `:142`. They need the shop13c finals in `runs/`, which this
  worktree does not carry. Those tests are fix A's file and are unchanged here.
- `test_round32.py::test_rules_read_the_captured_fixture_game` runs the rule module on the captured fixture game and
  passes.
- `test_conversion_table_reproduces_phase0_d2_from_the_archive` ran against the archive.
- **Red-first evidence.** `tests/test_round32_rules.py` at the final head, run against the `eabbfa947` rules module,
  gives 19 failed and 44 passed. The 3 A1 tests pass there, as stated above.
  - **Behavioural failures (10):**
    - `test_walk_unknown_state_supersedes`: row 2 was possible-only.
    - `test_exposure_bounds_appearance_status_and_w1`: W_1 was one number.
    - `test_status_rules`: the roster-excluded row passed the gate.
    - `test_mask_classes_from_reads`: `rule_excluded` where plan 3.3 says `wrapper_masked`.
    - `test_death_allows_a_receiver_of_the_preferred_rank`: [K, K] was unavailable.
    - `test_unknown_next_blind_is_bounded_by_the_terminal_cell_not_dropped`: the upper bound was 0.
    - `test_empty_or_withheld_input_never_fails`: the empty input gave `failed`.
    - `test_first_anchors_are_a_set_not_an_interval`: the interval counted the A6 Big loss, 0.0037.
    - `test_alternatives_for_one_offer_are_not_recurrence_and_duplicates_coalesce`: possible recurrence was 1.
    - `test_plain_weights_are_unchecked_and_census_deals_stay_fixed`: one unchecked game gave `failed`.
  - **Failures on a name that did not exist at `eabbfa947` (9):** `action_facts`, `Acceptance`, `RULE_FIELDS`,
    `Walk.candidates`, the readout scopes and `next_cell`. Their behaviour has no older counterpart.
- **Integration with fix A** (`origin/t3/round32-fix-a` at `5315cfbbf`):
  - `git merge-tree` merges this branch into fix A's with no conflict.
  - In a scratch tree with fix A's scripts and tests and this rules module, fix A's
    `test_rules_read_the_captured_fixture_game` passes on fix A's capture rows.
  - 21 of fix A's coverage tests fail in that scratch tree. Neither `round32_check.py` nor `round32_capture.py`
    imports the rules module, so these are fix A's own, and are reported to the coordinator, not fixed here.

## Open points

1. **The wiring for Phase 1.** Read `round32_check.read_prefix(OUT/prefix.json)["fields"]`, then build each rule's
   acceptance with `rule_acceptance(rule, fields, labels)`, and the readouts' with `rule_acceptance("readouts", ...)`.
   Load the accepted games with `round32_check.accepted_games(OUT)` and `load_game(line, capture_dir, label)`. Pass
   them to `phase1_table`, `phase1_estimates` and `readouts`. That driver is not written; it needs fix A's reader
   merged first.
2. **Fix A's `blocked` games beyond the prefix are not added.** Fix A's prefix file lists, per field, the accepted
   games failing it at their full-design weight (1 or 2). A failing non-arrival ends the prefix at its deal, so it is
   never among the 1,000 / k games. Adding it at weight 2 would count its deal twice beside the 1,000 / k weights. The
   rules therefore add blocked census arrivals only (weight 1, from `census_missing`). A council should confirm this
   reading of plan 3.1 and 5(c).
3. **What the bootstrap resamples.** It resamples the accepted prefix deals with all their copies. Deals outside the
   500 hold only census arrivals, carry no sampling error, and stay fixed. The literal alternative resamples every
   deal; a council should confirm which one.
4. **The ratio sensitivity below k = 500.** Plan 3.1 states 2.0236 only for the full prefix. Below it, the code uses
   the same ratio, (3,000 - arrivals) / (accepted non-arrivals).
5. **K11's voucher-list share can exceed 1.** An off-list voucher can move `K11_any`'s first anchor earlier and so
   shrink its horizon. On the smoke games the mid-window horizon ratio is 2.9, while the all-later ratio is 1.0. Both
   E_max values are published beside the ratio. A bounded share would need per-anchor attribution by voucher key,
   which is not built.
6. **The meaning of "phase-specific weights and denominators" (B8).** Read here as the sample's rates per sample game,
   the census's exact counts, and design weights only in E_max and its sensitivity. Confirm the reading.
7. **W_1 bounds and the roster test.**
   - The lower bound counts certainly triggered winners whose every possible first anchor's horizon excludes the
     Ante 8 Boss.
   - The upper bound counts possibly triggered winners with some anchor's horizon excluding it.
   - The roster test passes on the upper bound and excludes on the lower bound; between them the rule stays open.
8. **Recurrence and the window.** Recurrence counts candidates in the whole window, not only within the first
   anchor's horizon. The possible count can over-count when two offers depend on the same unresolved row; it is an
   upper bound.
9. **Death's receiver.** It must still be ranked: a Stone Card is never a receiver, because "lowest rank" orders
   ranked cards. The review asked only to remove the same-rank ban.
10. **Coalescing key.** Duplicates are matched by (step, public-state hash, resolved action). A row without
    `public_sha256` is never coalesced.
11. **`test_round32.py` call shape.** It calls `phase1_table(games, {key: weight}, conv)` and `readouts(games)`, and
    fix A also edits that file, so both forms are kept. A plain weights map reads as unchecked input: exposure is
    reported and every gate is withheld, so one unchecked game can no longer give `failed`. The coordinator may
    migrate the calls when merging.
12. **Fix A's coverage tests in the merged tree.** In a scratch tree built from fix A's scripts and tests, 21 of fix
    A's coverage tests fail: `test_coverage_catches_each_planted_defect` (15 cases),
    `test_malformed_or_missing_capture_data_is_a_coverage_failure_not_a_crash` (5) and
    `test_an_unreadable_capture_fails_every_coverage_field`. Neither the checker nor the capture imports the rules
    module. Fix A should confirm that these pass on its own branch.
