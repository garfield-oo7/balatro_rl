# Round 32 amendment A7 v2 DRAFT (25 Nov 2026): stage 2b readings (estimator, statuses, rule table)

**Status.** DRAFT v2 for council round 2. Round 1 had Sol DISAGREE on items 1-5, 7, 9, 11, 12, 14 and 15
(`advisor/round32_A7_sol_r1.md`) and Opus DISAGREE on items 1-3, 5-7, 9, 11-14 (`advisor/round32_A7_opus_r1.md`).
v2 takes each seat's replacement text. Where the two differ, it takes the more conservative one, or joins them where
they are compatible. The source is named under each item.

A7 settles the 15 "reading needed" items raised by the stage 2b tests-only child (`tests/test_round32_p2_stage2b.py`,
`eed86852a`, 51 tests, red), plus the choices the seats added. It touches no stage 1 or 2a behaviour. No Phase 2 run
has started and no Phase 2 outcome has been read.

**Precedence.** A7 sits below A6, A5, A4 and A3, and above plan v4. Where a reading repeats frozen text, the frozen
text governs.

## Items

### 1. Status reasons
*Source: Sol r1 (status first; failed reason; reason order never decides status) joined with Opus r1 (bounds, the
winner-risk split, the string format).*

> Determine the status before assigning reasons. Reason order never decides status. A passing row has an empty reason.
> A failed row says "all-later E_max below the floor". A row outside the scoring roster carries its Phase 1 status and
> reason.
>
> For an unresolved roster row:
> - Read reasons from the bounds (item 3).
> - If E_max on validated cells is below the floor (6.4), "unvalidated horizon" is the primary reason, whatever else
>   applies. When coverage made a cell unvalidated, the detail names the cell.
> - Otherwise list every applicable reason in this order, with no duplicates: reconstruction gap, incomplete coverage
>   (item 2), direction mismatch (item 4), "Phase 2 effect below the floor" or the cash reason of item 5, winner risk,
>   recurrence (item 6). The first listed reason is the primary reason.
> - "Phase 2 effect below the floor" applies when the usable E's upper bound is below the floor.
> - "Winner risk" applies when W is above 0, E's upper bound is at least the floor, and E's upper bound minus the frozen
>   W bound is below the floor. When E's upper bound minus W is at least the floor but E's lower bound minus W is below
>   it, the open check is a coverage reason, with the detail "winner-risk check open under coverage".
> - The reason string is the primary reason. If anything else applies, it is followed by " (", the other reasons and
>   the details separated by "; ", and ")". Example: "incomplete coverage (winner risk; unknown mass 0.41)".

### 2. Which unknown mass gives each coverage reason
*Source: Sol r1 (combined mass for the gate; per-cause weights) joined with Opus r1 (naming and primary by mass).*

> Use all unknown mass together when deciding whether coverage can change a gate. Test it on E, E - W, the direction
> and validation, with every unknown draw at -1 and at +1 (plan 7).
>
> If coverage can change a gate, name each kind present with nonzero mass in the bounds of the first open gate. The
> gates are taken in this order: E's floor and E - W (bank A loss mass), then the direction (bank B loss mass), then
> winner risk (winner mass in W).
> - "Reconstruction gap" covers units refused with exactly that normalized reason (dispatcher `prepare` and the
>   checker, A6 item 12).
> - "Incomplete coverage" covers every other unknown mass: unsupported, private history, control refusal, outside
>   horizon, unfinished and unallocated.
>
> When both kinds are present, the kind with the larger mass in census-weight units is primary, and a tie goes to
> "reconstruction gap". The detail gives each kind's mass. Per-cause weights stay visible even where no cause can
> change a gate.

### 3. Point estimates and gate bounds
*Source: Sol r1 (the scored-only point and the full-range gate test). Opus r1's "same side of the threshold" is the
same test.*

> Label the descriptive point "scored-only".
> - Within each stratum, use the design-weighted mean over scored draws.
> - Combine strata within a cell at their fixed Phase 1 masses, renormalizing over the strata that have a scored mean.
> - A cell with no scored draw has an unavailable point.
> - Form the E point with the fixed cell masses and conversions. If a validated loss cell with positive mass has no
>   point, that bank's E point is unavailable.
> - Publish all frozen bounds whether or not a point is available.
>
> Evaluate each gate across its full allowed range.
> - For a threshold of "at least the floor", the gate passes when the lower bound is at least the floor, and fails as
>   a gate only when the upper bound is below the floor. An interval that crosses the threshold leaves the gate
>   unresolved.
> - Use the frozen conservative W bound for the winner-risk pass check.
> - Evaluate direction over the allowed sign sets of both banks, including zero where it is possible.

### 4. Unavailable or unusable E
*Source: Sol r1.*

> With no validated cell, E is unavailable and its numeric fields are null. When a cell validates, keep the computed
> bank readouts.
>
> For the direction gate:
> - Two fixed, equal signs match.
> - Disjoint allowed sign sets mismatch.
> - Every other combination leaves direction unresolved.
> - Bank B at exactly zero cannot match a positive bank A sign.
>
> A mismatch makes E unusable, with reason "direction mismatch". An unresolved direction makes E unusable for a status
> or pilot decision, with the applicable coverage reason. For unavailable or unusable E, publish the ceiling, the W
> bound and item 12's outside-reach answer.

### 5. K12 and the cash vouchers of K11
*Source: Opus r1 (the `vouchers` input and the separate K11 section), with Sol r1's unknown-key clause.*

> **K12.** When E's upper bound is below the floor, the reason is "P32 cannot value cash after the qualifying visit" in
> place of "Phase 2 effect below the floor".
>
> **K11 keeps one E, one status and one reason.** When its E's upper bound is below the floor, the reason is "Phase 2
> effect below the floor". The detail adds "P32 cannot value cash after the qualifying visit (Seed Money, Reroll
> Surplus, Clearance Sale, Overstock: x% of K11's loss mass)" whenever those four keys hold any of its allocated loss
> mass.
>
> **K11 per voucher key.** K11 is also reported per voucher key, in a separate section of the markdown and the
> estimate, not in `rows`. This section decides nothing. It shows:
> - the allocated and scored loss units;
> - their design-weighted mass;
> - the scored-only E contribution;
> - the cash difference;
> - the mechanism P32 estimates, and the mechanisms it leaves unmeasured (6.3).
>
> **The voucher key** is a named new input, `vouchers` ({unit name: key}). The loader builds it, not `estimate`.
> - The key is the `center` of the `areas/shop_vouchers` entry in the unit row's public anchor whose sort id equals the
>   descriptor candidate's `entity_sid`. That field is public.
> - `estimate` takes `vouchers` as an optional fourth argument, and still ignores `public` and `descriptor` (S1, E10).
> - A unit without a resolvable key, including one refused before it had a public anchor, has key "unknown".
>
> Weights and denominators come from the frozen K11 allocation. For other rules the reason is "Phase 2 effect below
> the floor".

### 6. Recurrence
*Source: Opus r1 (inferred; it never changes a status). Sol r1 agreed that Phase 2 adds no recurrence test.*

> Phase 2 scores only the first actionable decision. A non-passing rule whose Phase 1 row records certain recurrence
> (games with at least two qualifying points in the window) lists "recurrence" last, with the certain count in the
> detail. The effect of later firings is unmeasured and stays out of E (plan 7, "Keep unmeasured effects ... out of
> the reported E"). It never changes a status. A passing rule does not list it. A row whose Phase 1 status already gave
> "recurrence" keeps that reason unchanged.

### 7. Partly missing units
*Source: Opus r1 (score bounds over D, support counting) and Sol r1 (the own-AUC activation clause; W and harm).*

> **AUC.**
> - A unit's control score is the share of its bank A control draws that clear the target, over the D allocated
>   draws. With k clears among s scored draws, the score lies in [k / D, (k + D - s) / D], and the reported point is
>   k / s.
> - Each comparison's concordance is bounded by evaluating it at the score ends that minimize and maximize it, with
>   half credit for equality. A unit with no scored bank A draw is a missing comparison, with concordance in [0, 1].
> - Keep the frozen pair weights and the scored support counts. When A6 item 7 marks a pair unsupported, both arms'
>   results are missing.
> - A unit counts toward the 10 distinct scored copy-deals when at least one of its bank A draws is scored.
> - Validation needs observed pooled support and both observed labels in the rule's own frame. When completing
>   missing allocated units could bring a rule to the 10-per-label support that activates its own AUC test, the own
>   AUC's lower bound must also reach 0.70 before the cell validates.
> - Zero-allocation frames keep their fixed population weight in the pooled comparison bounds.
>
> **W.**
> - A certain winner has a usable estimate only when every allocated bank A pair at its Ante 8 Boss is scored and
>   that cell validates (A4 item 4). Otherwise the winner is charged at its full census weight.
> - Possibly triggered winners are charged at full census weight.
> - Each winner counts once.
> - The separate scored-only W uses the scored bank A draws and inverse inclusion weights, without requiring
>   validation.
>
> **Harm.**
> - For each scored-only W or harm contribution, take the positive part of minus the unit's scored-only paired mean.
> - For harm bounds, apply the same function to the allocated-denominator endpoints in reverse order, including
>   zero-allocation mass as A4 item 10 writes it.

### 8. The bootstrap deal union
*Source: v1, AGREED by both, with Sol r1's notes.*

> For each statistic, the union of distinct deals is taken over the units and winner ledgers that statistic uses:
> - per rule for that rule's E, W and harm, and the same replicates for their differences;
> - across the contributing rule frames for a pooled cell AUC.
>
> An individual rule-cell AUC uses the rule-wide replicates. A deal's multiplicity is shared across all its
> appearances in a replicate.

### 9. Refusal counts and the unknown weight
*Source: Opus r1 (the count unit) and Sol r1 (target-frame weights; the unknown-weight column), with Opus r1's
clear-and-winner number.*

> **Counts.** Count treatment refusal flags once per work unit, bank and draw, however many unit keys the work unit
> serves. Report each kind (the A4 item 1 skip, and the treatment's refusal of a recorded RR78 decision), their union,
> and a breakdown by bank.
>
> **Allocation-adjusted refusal weights** are reported by bank and selected target frame. For a flagged pair, add each
> selected target unit's Phase 1 design weight, divided by its inclusion probability and by D, to that unit's own
> frame. Label the weights as target-unit mass. A supported skip stays scored. A later unsupported pair stays missing
> even when it carries a refusal flag.
>
> **"Refused and unknown weight"** (the table column) is reported by bank. It is the census-weight mass of unscored
> selected loss draws (missing, unsupported, refused, outside horizon) plus zero-allocation loss strata within
> validated reach.
> - It uses the same normalized draw weights as the E bounds, before conversion and scaling.
> - Its share is that mass divided by the total Phase 1 loss mass in that reach. A zero denominator gives an
>   unavailable share.
> - The unvalidated-cell loss mass, the validation coverage and the winner coverage are reported separately.
> - Beside it, a second number gives the same mass for the rule's clear and winner units.

### 10. The floor
*Source: v1, AGREED by both, wording corrected per Opus r1.*

> The floor is `round32_rules.FLOOR` = 0.363029, the exact value plan 7 writes in brackets. It is the stricter
> threshold for a pass. It is applied the same way to the pass check, the winner-risk check and the all-later ceiling
> failure, and the comparisons are `>=`. The Phase 1 rows and roster stay authoritative.

### 11. Table columns
*Source: Sol r1 (cash per frame; face-down and saves; the pilot cost only when fully priced), with Opus r1's formula as
the labelled continuation-only subtotal.*

> **Cash difference.** Report bank A scored cash differences at the qualifying exit.
> - Compute the design- and inclusion-weighted mean over target units within each of the loss, ordinary-clear and
>   winner frames. Each pair takes its unit's weight divided by D.
> - The loss-frame mean is the headline, shown with its scored pair count. A combined mean is labelled "target-unit
>   weighted".
>
> **Face-down share.** Report it by rule, target and arm among scored bank A pairs. Label it as the share with a
> face-down decision anywhere in the simulated horizon, and state that the denominator includes scored draws that end
> before the target.
>
> **Mr. Bones saves.** Report each target's save count from its per-cell save flag.
>
> **Pilot cost.** Report it as an inferred active Mac wall-time estimate only when its inputs cover both arms of the
> full 900-game paired pilot, including games that never qualify. State the planned worker count, workload, rate source
> and assumptions.
> - If only Phase 2 continuation timings are available, report a labelled continuation-only subtotal instead. It is
>   the rule's measured active seconds per work unit (from the run's `workers.jsonl`), divided by 2 x D, times the
>   rule's certain qualifying games per 900 from Phase 1. Its label says it covers play from the qualifying point only.
>   The formula and its inputs are printed beside it.
> - Cost enters no gate.
>
> **Rows.** Publish all class groups with their late, mid and early rows. Rows outside the scoring roster keep their
> Phase 1 status and reason, and their Phase 2 fields are marked unavailable. The notes beside the table keep the
> one-pilot limit, the early harm stop and the fresh-deal reservation recheck.

### 12. The outside-reach check
*Source: Sol r1 (stricter eligibility), with Opus r1's ceiling definition and direction-mismatch clause.*

> **The outside-reach ceiling** is the rule's all-later E_max upper bound minus its E_max on validated cells, at the
> main conversion. Its coverage is published. A zero outside ceiling cannot close a gap.
>
> **With usable E:**
> - The horizon plausibility answer is yes when E's upper bound is below the floor and E's upper bound plus the
>   outside ceiling is at least the floor.
> - If E alone straddles the floor, report that coverage leaves the need for a horizon pilot unresolved.
> - Direct eligibility on horizon grounds needs usable E, a yes plausibility answer, and E's lower bound plus the
>   outside ceiling at least the floor.
> - The separate winner-risk check applies the frozen W bound to that same augmented lower endpoint before the pilot
>   is called eligible.
>
> **With unavailable E (no validated cell),** report whether a positive outside ceiling could lift the within-reach
> ceiling to the floor. Say when the within-reach ceiling alone already reaches it.
>
> **With validated cells but unusable E** (direction mismatch or unresolved direction), the answer is yes only when
> the outside ceiling alone is at least the floor.
>
> **In both cases without usable E,** publish W and say that the winner-risk check has not been cleared by Phase 2.
> The plausibility answer alone confers no direct-pilot eligibility.
>
> Outside-reach effects stay out of the reported E.

### 13. Interface choices
*Source: v1, which Sol agreed, plus Opus r1's REASONS change and Sol r1's test-contract update.*

> - `table()` writes files only when it is given paths.
> - The status word is "passes".
> - The AUC point and its validation bounds follow item 7.
> - `estimate` takes the Phase 1 rows as given and does not re-check the Phase 1 gate.
>
> **Tests-only edit before the build.** The tests child edits the S2 header and the REASONS constant:
> - REASONS gains "all-later E_max below the floor", "direction mismatch" and "P32 cannot value cash after the
>   qualifying visit".
> - The reason format is item 1's.
> - Each AUC readout gets its own undefined count.
> - The E8 aggregate fields stay, and the bank and weight details get their own fields.
> - Synthetic checks are added for: partial AUC support, joint missing causes, a zero outside ceiling, unequal draw
>   weights, an invalid exit marker, and the `vouchers` input.
>
> No existing assertion is weakened.

### 14. Input checks
*Source: Opus r1, which agrees with Sol r1.*

> **The loader** checks three things before anything reaches `estimate`:
> - the Phase 1 result's recomputed digest against the roster;
> - the output's binding (A6 item 20) against the frozen allocation, work units, D and banks passed in, refusing a
>   mismatch;
> - that the exit marker agrees with the result files. It supplies only complete, matching pair lists to `estimate`.
>
> **`estimate`** refuses a unit whose bank pair lists are not both of length D.
> - It accepts only a run-mode exit marker with status "complete" or "capped". A cap stop keeps the unfinished units
>   missing (6.5).
> - It refuses an interrupted status (resume first, A6 item 20), a failed one (an isolation failure is a run failure,
>   A6 item 20), a refused one, a timing-mode marker, and an output with no exit marker.
>
> **A timing shortfall** (6.5, A6 items 3 and 18) is reported outside `estimate`: every roster rule is unresolved,
> with reason "incomplete coverage (timing shortfall)".

### 15. The stratum denominator
*Source: Sol r1. The weighted mean of 6.5 differs from a count denominator when weights differ.*

> For each non-empty allocated loss stratum:
> - Give each selected unit's bank draw a weight equal to its design weight divided by its inclusion probability and
>   by D.
> - Divide the weighted sum of paired changes by the sum of these weights over all allocated draws, including the
>   missing ones. Equivalently, normalize the draw weights to average one and divide by the allocated draw count.
> - Multiply the result by the fixed Phase 1 stratum mass.
>
> Both missing-data bounds and both banks use the same denominator. A stratum with zero allocation contributes its
> full Phase 1 mass on [-1, +1]. Bootstrap replicates reuse the original denominators.

### 16. Bootstrap readout details
*New in v2. Source: Sol r1, "Additional choices".*

> Each AUC readout (per rule, and pooled per cell) has its own count of undefined replicates. Its percentiles are taken
> over its defined replicates only. Deals are drawn from the sorted list of deal ids with `numpy.random.default_rng(32)`.
> Percentiles use `numpy.percentile` with its default linear method. All of this is fixed before any outcome is
> loaded.

### 17. Winner-risk coverage readout
*New in v2. Source: Sol r1, "Additional choices".*

> The frozen full-loss W bound decides whether a rule may pass. Separately, a readout tracks whether unscored
> in-horizon winners could change that check if their draws were known. A winner outside the horizon stays fully at
> risk under the frozen rule, and scoring inside the horizon cannot remove that charge. The readout enters no gate.
