# Round 32 amendment A7 v1, council round 1: Opus seat

**Seat.** Opus (`claude-opus-5-5`, high). Read-only except this file. No games, no Phase 2 output opened, no score
computed. Synthetic reasoning only.

**Read.** `round32/amendment_A7.md` v1; plan v4 sections 4.1, 6.3-6.6, 7, 8; A4 v3 items 1-4, 9, 10; A6 v3 items 6,
7, 12, 20; `round32/phase2_roster.md`; `round32/lever_decision.md` items 9, 10, 12; `round32/p2_stage2b_brief.md`;
`tests/test_round32_p2_stage2b.py` (header S1-S4, the World fixture, and the E3, E4, E5, E6, E8, E9 and E10 test
bodies; E1, E2 and E7 only by grep). For facts I also read
`scripts/round32_p2_dispatch.py` (exit statuses, `prepare`, `_candidate`), `scripts/round32_p2_arms.py` (PAIR,
`exit_cash`), `scripts/round32_rules.py` (FLOOR, recurrence, Phase 1 reason order) and the frozen Phase 1 table
`round32/results/phase1_table_v2.tsv` (late rows).

**Facts that bear on the readings.**
- F1. Every late roster row in Phase 1 has status `phase1_pass` with an empty reason. Phase 1 lower and upper bounds
  are equal on every late row (E_max horizon = E_max all-later, W_1 = 0, blocked weight 0). Certain recurrence counts
  are 12 (K1), 427 (K2), 324 (K4), 439 (K5), 415 (K7), 28 (K9), 529 (K11), 7 (K12).
- F2. `round32_rules.py:33` sets FLOOR = 0.363029. Phase 1 already used it for its own failures (line 1010). No Phase
  1 E_max lies between 0.363 and 0.363029.
- F3. The dispatcher's `exit.json` status is one of complete, capped, interrupted (SIGTERM), failed (isolation, A6
  item 20), refused (binding), shortfall (`round32_p2_dispatch.py:23`).
- F4. The PAIR record holds `cash_diff` (treatment minus control exit cash, read in `_exit` just before NextRound at
  the qualifying exit) but no candidate. The unit row's descriptor holds the candidate as `{"type", "entity_sid"}`,
  with no voucher key. The voucher key is in the row's `public` anchor (`areas/shop_vouchers`, field `center`).
  Test header S1 says the estimator ignores `public` and `descriptor`, and
  `test_E10_hidden_state_changes_leave_output_unchanged` replaces every row's `public` and every trace and requires an
  identical output. `_exit` is called only from `_qualifying` (`round32_p2_arms.py:243-269`), so `exit_cash` is the
  qualifying exit's cash. The Phase 1 frames (`round32_p2_alloc.Unit`) and the Phase 1 readouts carry no voucher key
  per copy-deal.
- F5. Test header S2 says the reason is "one of REASONS, optionally followed by ' (<detail>)'". REASONS lacks
  "direction mismatch" and "P32 cannot value cash after the qualifying visit". The tests read the primary reason as
  the text before the first " (". S4 says a rule whose validated E_max falls below the floor gets "unvalidated
  horizon" "whatever else applies".
- F6. E's upper bound sets every missing change to +1, so it can never exceed E_max on validated cells. When validated
  E_max is below the floor, no unknown mass on E can lift E to the floor.

## Items

### 1. Status reasons when several apply: DISAGREE

Faithful in intent, but three gaps. (a) It ranks the coverage reasons above "unvalidated horizon". Plan 6.4 names
"unvalidated horizon" for a rule whose validated E_max falls below the floor, and 6.4 routes coverage that can change
validation into that same reason. Test header S4 binds it "whatever else applies". By F6, no coverage on E can change
the result in that case. (b) "E - W is below it" does not say which bound of E. (c) It gives no string format, and S2
allows only one reason plus a detail. None of this changes a status; it changes what the owner and the next lever
council read.

Replacement:

> 1. **Status reasons when several apply** (plan 7 "Report the specific reason").
>    - Reasons are read from the bounds (item 3).
>    - "Unvalidated horizon" applies when E_max on validated cells is below the floor (6.4). It is then the primary
>      reason whatever else applies (test header S4). No coverage reason applies on E's account, because E's upper
>      bound cannot exceed that E_max. When coverage made a cell unvalidated (6.4), the detail names the cell.
>    - Otherwise list every applicable reason in this order: reconstruction gap, incomplete coverage (item 2),
>      direction mismatch (item 4), Phase 2 effect below the floor or "P32 cannot value cash after the qualifying
>      visit" (item 5), winner risk, recurrence (item 6). The first listed reason is the primary reason.
>    - "Phase 2 effect below the floor" applies when E's upper bound is below the floor.
>    - "Winner risk" applies when W is above 0 and E's upper bound minus W is below the floor. When E's upper bound is
>      itself below the floor, winner risk is listed after the effect reason, never before it. When only E's lower
>      bound minus W is below the floor, the open check is a coverage reason (6.5), not winner risk.
>    - The reason string is the primary reason, then, if anything else applies, " (" followed by the other reasons
>      and the details, separated by "; ", then ")". Example: "incomplete coverage (winner risk; unknown mass 0.41)".

### 2. Which word for missing mass: DISAGREE

"Alone" is not defined: it does not say where the other unknown mass sits while the reconstruction-gap mass is
tested. It also leaves a hole. When neither kind alone can change a gate but both together can, the rule is
unresolved with no reason. Status cannot change; the reason can go missing.

Replacement:

> 2. **Which word for missing mass** (plan 7 "incomplete coverage" or "reconstruction gap").
>    - First test the total unknown mass on E, the direction and the winner-risk check, with every unknown draw at -1
>      and at +1 (plan 7). If it can change a gate, the rule is unresolved for coverage.
>    - Then name each kind present with nonzero mass: "reconstruction gap" for units refused with exactly that reason
>      (dispatcher `prepare` and the checker, A6 item 12); "incomplete coverage" for every other unknown mass
>      (unsupported, private history, control refusal, control lacks RR78, outside horizon, unfinished, unallocated).
>    - The mass compared is the mass that enters the bounds of the first open gate, in this order: E's floor and
>      E - W (bank A loss mass, item 9), then the direction (bank B loss mass), then winner risk (winner mass in W).
>      When both kinds are present, the kind with the larger such mass in census-weight units is primary; a tie goes
>      to "reconstruction gap". The detail gives each kind's mass.

### 3. The point estimate while mass is missing: DISAGREE

The rule is right, but "a gate resolves when the lower and upper bounds agree" can be read as numeric equality. Read
that way, any missing draw blocks a pass, against 6.5 ("unresolved when coverage can change the direction, the E
floor or the winner-risk check"). That reading could change a status. The scored-only value also needs a rule for
strata with no scored draw.

Replacement:

> 3. **The point estimate while mass is missing** (6.5 "allocated sample as the denominator").
>    - Gates use the bounds only. A gate resolves when its lower and upper bounds fall on the same side of its
>      threshold (the floor for E and E - W; zero for the direction sign). Otherwise it is unresolved.
>    - The point estimate reported beside the bounds is labelled "scored-only". Within each allocated stratum it is the
>      weighted mean over scored draws only. A stratum with no scored draw, and a stratum with zero allocation,
>      contributes nothing to it, and the label says how much weight that leaves out. It decides nothing.

### 4. E unavailable: AGREE

Faithful to plan 7 ("else E is not usable") and A4 item 10 (bank B at exactly 0). The outside-reach answer for the
direction case is settled in item 12.

### 5. K12 and the cash vouchers of K11: DISAGREE

Two problems. (a) E, status and reason are per rule. K11's E pools every voucher, so "K11 at a Seed Money ... first
action" has no rule-level E to test. The text does not say what K11's single reason is when its mix holds cash and
non-cash vouchers. (b) By F4, the pair record holds no candidate and the descriptor's candidate holds a sort id, not
the voucher key. The key is in the unit row's `public` anchor, which S1 bars and E10 mutates; no Phase 1 input holds
it. So the key needs a named new input. (c) S3 fixes one row per (rule, window) and E9 unpacks a single late row, so
voucher sub-rows cannot sit in `rows`. No status changes either way.

Replacement:

> 5. **K12 and the cash vouchers of K11** (plan 6.3).
>    - K12: when E's upper bound is below the floor, the reason is "P32 cannot value cash after the qualifying visit"
>      in place of "Phase 2 effect below the floor".
>    - K11 keeps one E, one status and one reason. When its E's upper bound is below the floor, the reason is "Phase 2
>      effect below the floor", and the detail adds "P32 cannot value cash after the qualifying visit (Seed Money,
>      Reroll Surplus, Clearance Sale, Overstock: x% of K11's loss mass)" whenever those four keys hold any of its
>      allocated loss mass.
>    - K11 is also reported per voucher key, in a separate K11 section of the markdown and the estimate (not in
>      `rows`), that decides nothing: allocated and scored loss units, their design-weighted mass, the scored-only E
>      contribution, the cash difference and the mechanism P32 estimates (6.3).
>    - The voucher key is a named new input, `vouchers` ({unit name: key}), built by the loader, not by `estimate`:
>      the `center` of the `areas/shop_vouchers` entry in the unit row's public anchor whose sort id equals the
>      descriptor candidate's `entity_sid`. That field is public, not hidden. `estimate` takes `vouchers` as an
>      optional fourth argument and still ignores `public` and `descriptor` (S1, E10). A unit refused before it had a
>      public anchor has key "unknown".
>    - For other rules the reason is "Phase 2 effect below the floor".

### 6. Recurrence: DISAGREE

Plan 7 and lever item 9 name "recurrence" among the reasons. By F1 no Phase 1 late row carries it as a reason, so
A7's reading makes the word dead text in Phase 2. Yet recurrence is exactly the Phase 2 limit: Phase 2 scores only
the first actionable decision, and Phase 1 counts the games where the rule qualifies again (427 for K2, 529 for K11).
For a non-passing rule, that unmeasured part is a specific reason the rule is unresolved rather than failed, and it
matters to the next lever council's pilot pick. It never changes a status. This reading is inferred: no frozen text
defines the reason beyond naming it. By F1 every roster rule has certain recurrence above 0, so the tag lands on every
non-passing late row; the count in the detail is what tells them apart.

Replacement:

> 6. **Recurrence** (plan 4.1, 7). Phase 2 scores only the first actionable decision. A non-passing rule whose Phase 1
>    row records certain recurrence (games with at least two qualifying points in the window) lists "recurrence"
>    last, with the certain count in the detail: the effect of later firings is unmeasured and stays out of E (plan 7
>    "Keep unmeasured effects ... out of the reported E"). It never changes a status. A passing rule does not list it.
>    A row whose Phase 1 status already gave "recurrence" keeps that reason unchanged.

### 7. Partly missing units: DISAGREE (AUC part only)

The W part is the most conservative reading the text allows (a partly scored winner is a full loss); AGREE. The harm
part repeats A4 item 10; AGREE. The AUC part is not conservative. It treats a unit's control score from its scored
draws as exact, though its missing draws could move the score and flip comparisons. Plan 6.5 keeps every missing draw
at its weight with bounds, and 6.4 says "If coverage can change validation, mark the cell unvalidated". The A7 reading
can validate a cell that the bounds would not, so it can change a status. My replacement keeps S4's definition for
fully scored units, so no current test changes.

Replacement for the first bullet (the W and harm bullets stand):

> - In AUC, a unit's control score is the share of its bank A control draws that clear the target, over the D
>   allocated draws. With k clears among s scored draws, the score lies in [k / D, (k + D - s) / D]; the reported
>   point is k / s. Each comparison's concordance is bounded by evaluating it at the score ends that minimise and
>   maximise it (the clear unit's low end against the loss unit's high end, and the reverse). A unit with no scored
>   bank A draw is a missing comparison, with concordance in [0, 1]. A unit counts toward the 10 distinct scored
>   copy-deals when at least one of its bank A draws is scored.

### 8. The bootstrap deal union: AGREE

Faithful to A4 item 10 ("relevant winner ledgers"; one multiplicity per deal within the statistic). The intervals
enter no gate, so it cannot change a status.

### 9. `refused_recorded` and the refused and unknown weight: DISAGREE

Mostly faithful. Gaps: a work unit serves several unit keys, so a pair count per unit key would count one refusal
several times; the weight of a multi-key work unit is undefined; "outside horizon" cells are not named though the
test (E8) counts them as unknown; and clear-unit unknown mass (which bears on validation, W and harm) is not shown
anywhere. No status changes.

Replacement:

> 9. **`refused_recorded` and the refused and unknown weight** (A4 item 1, A6 item 6).
>    - The count is per rule, in work-unit pairs (one per work unit, bank and draw, however many unit keys the work
>      unit serves), reported per bank and in total. The two kinds are shown separately: the A4 item 1 skip, and the
>      treatment's refusal of a recorded RR78 decision.
>    - The "allocation-adjusted weight" of a counted pair is 1 / D times the design weight over inclusion
>      probability of the work unit's loss unit, or of its clear units summed when it serves no loss unit.
>    - "Refused and unknown weight" is the design-weighted mass, in census-weight units, that enters E's bounds as
>      unknown: missing, unsupported, refused, outside horizon and unallocated. It is reported beside its share of the
>      rule's total loss mass. Beside it, a second number gives the same mass for the rule's clear and winner units.

### 10. The floor: AGREE

0.363029 with `>=` matches `round32_rules.FLOOR` and Phase 1. Note: it is the more conservative number for a pass
only; for a failure the lower 0.363 would be harder. This cannot change a status: by F2 no Phase 1 E_max lies between
the two, and Phase 2 takes the failed status from Phase 1's all-later E_max.

### 11. Table columns: DISAGREE (cash difference weight and pilot cost)

"Design-weighted mean" does not say whether the inclusion probability enters, nor which units of a multi-target work
unit carry it. The pilot cost multiplies active seconds per work unit by the qualifying-game rate. A work unit covers
2 banks x D draws x 2 arms, from the qualifying point only, so per paired game the figure is 2D times too large. No
frozen text says what span a "spent-deal paired pilot" plays (plan 1, 7, 8 and lever items 9 and 12 name it only), so
whether the play before the qualifying point belongs in the cost is a question for the coordinator. It enters no gate,
but it would mislead the pilot pick.

Replacement for the first and third bullets (the other bullets stand):

> - The cash difference is the mean over the rule's scored loss units of each unit's mean PAIR `cash_diff` over its
>   scored bank A draws, each unit weighted by its design weight over its inclusion probability. The scored pair
>   count is shown beside it.
> - "Pilot cost" is an inferred estimate, labelled as one, of the active Mac hours for a 900-game spent-deal paired
>   pilot of that rule. One paired continuation costs the rule's measured active seconds per work unit (from the run's
>   `workers.jsonl`) divided by 2 x D. Multiply by the rule's certain qualifying games per 900 (Phase 1 certain
>   exposures x 900 / 1,500). The label states that this covers play from the qualifying point only. The formula and
>   its inputs are printed beside the number. It enters no gate.

Question for the coordinator (not amendment text): does a spent-deal paired pilot replay from the qualifying point, as
Phase 2 does, or play full games? If full games, the cost of play before the qualifying point must be added from a
named measured source.

### 12. The outside-reach check: DISAGREE

Two choices are less conservative than the text allows. (a) With a usable E it adds the ceiling to E's upper bound,
the side where every missing change is +1, and it allows the check while E straddles the floor, where the open
question is coverage, not horizon. (b) With E not usable by direction mismatch but validated cells present, "E_max
within validated reach plus the outside ceiling" is the all-later E_max, which is at least the floor for every roster
rule; the answer is always yes for a rule whose problem is direction, not horizon. Both readings are supported
equally by "could close the remaining gap"; mine makes eligibility harder. That is conservative in spirit only: the
brief defines conservative by passes, failures and unknown mass, and pilot eligibility is none of those. The three tests that assert the flag
(E6 effect below floor, unvalidated horizon, unavailable E) keep their expected values.

Replacement:

> 12. **The outside-reach check** (plan 7, the direct-pilot eligibility).
>     - The outside-reach ceiling is the rule's all-later E_max upper bound minus its E_max on validated cells.
>     - With a usable E, a pilot on horizon grounds is eligible only when E's upper bound is below the floor and E's
>       lower bound plus the outside-reach ceiling is at least the floor. The winner-risk check still applies,
>       reported separately.
>     - With no validated cell, "could plausibly close the gap" is yes when the outside-reach ceiling is at least the
>       floor.
>     - With validated cells but E not usable (direction mismatch, item 4), it is yes only when the outside-reach
>       ceiling alone is at least the floor. The within-reach effect has no usable sign, so it gets no credit.

### 13. Interface choices: DISAGREE (one bullet missing)

The four bullets are fine. A7 adds two reasons that S2's REASONS lacks (F5) and a multi-reason format that S2 does
not describe. The header should be brought in line by a tests-only edit, so a build child does not face a conflict.

Replacement: add a fifth bullet.

> - S2's REASONS gains "direction mismatch" and "P32 cannot value cash after the qualifying visit", and S2's reason
>   format is item 1's. The tests' REASONS constant and header change in a tests-only edit; no assertion changes.

### 14. Input checks: DISAGREE (other exit statuses and the binding)

Only the cap stop is covered. By F3 the exit marker can also say interrupted, failed, refused or shortfall, and A7
says nothing about them. It also does not check that the `allocation` passed in is the one the output was bound to
(A6 item 20). A wrong allocation would give wrong inclusion probabilities and could change a status.

Replacement:

> 14. **Input checks.**
>     - The loader, not `estimate`, checks the Phase 1 result digest against the roster.
>     - The loader checks the output's binding (A6 item 20) against the allocation and D passed in, and refuses a
>       mismatch. `estimate` refuses a unit whose bank pair lists are not both of length D.
>     - `estimate` accepts only a run-mode exit marker with status complete or capped. A cap stop keeps the unfinished
>       units missing (6.5).
>     - It refuses status interrupted (a resume comes first, A6 item 20), failed (an isolation failure is a run
>       failure, A6 item 20), refused, a timing-mode marker, and an output with no exit marker.
>     - A timing shortfall (6.5, A6 items 3 and 18) is reported outside `estimate`: every roster rule is unresolved
>       with reason "incomplete coverage (timing shortfall)".

### 15. The denominator: AGREE

Faithful to 6.5. Within one stratum (rule, label, copy x cell) a work unit serves at most one unit, so the allocated
work-unit draws equal the stratum's n x D. A clearer wording, if the coordinator wants it: "the stratum's allocated
units times D".

## Other open choices the list misses

Folded into the replacements above:
- the exit statuses other than capped, and the binding check (item 14);
- the multi-reason string format and the REASONS extension (items 1, 13);
- the K11 voucher key's real source, a named new input, and K11 sub-rows outside `rows` (item 5);
- "outside horizon" cells as unknown mass, and multi-key work units in counts and weights (items 9, 11);
- the pilot's span of play (item 11, posed as a question);
- the 10 distinct scored copy-deals for partly scored units (item 7).

Not folded, for the coordinator to settle in v2 or reject:
- **E_A's own sign.** Plan 7 compares bank B's sign with bank A's. When E_A's bounds straddle zero, the bank A sign is
  open. Proposed: direction is then unresolved. It cannot change a status (E_A near zero is far below the floor).
- **Bank B's unknown mass.** Item 2 should say bank B's missing mass counts toward the coverage reason when it can
  change the direction. My item 2 replacement covers it by testing the direction, but the refused-and-unknown column
  shows bank A only; a bank B figure beside it would help.

## Status changes, summary

Checked and not an issue: `exit_cash` is read at the qualifying exit only (F4), so the cash difference is at the
qualifying exit as plan 6.3 asks. E9 checks only that every TABLE_COLUMNS key is present, so the extra columns in
items 9 and 11 break no test.

Readings that could change a status as A7 v1 writes them: item 3 (if "agree" is read as equality), item 7 (partly
missing AUC units), item 14 (a mismatched allocation). The others change reasons, readouts or pilot eligibility only.

A7: DISAGREE (items 1, 2, 3, 5, 6, 7, 9, 11, 12, 13, 14)
