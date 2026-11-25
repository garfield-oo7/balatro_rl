# Round 32 amendment A7 v3 FROZEN (25 Nov 2026): stage 2b readings (estimator, statuses, rule table)

**Status.** FROZEN 25 Nov 2026 after council round 3, the last: Opus AGREE (`advisor/round32_A7_opus_r3.md`); Sol DISAGREE on items 2 and 14 only, with replacement text (`advisor/round32_A7_sol_r3.md`). By the route, the more conservative text is adopted: Sol r3's text for items 2 and 14 (stricter: it names more unknown mass, and rejects an inconsistent exit marker). Item 19 records Sol r3's and Opus r3's further clarifications, none of which can change a status. Rounds 1 and 2: `advisor/round32_A7_{sol,opus}_r{1,2}.md`. Later changes need a new reviewed amendment.

A7 settles the 15 "reading needed" items raised by the stage 2b tests-only child (`tests/test_round32_p2_stage2b.py`,
`eed86852a`, 51 tests, red), plus the choices the seats added. It touches no stage 1 or 2a behaviour. No Phase 2 run
has started and no Phase 2 outcome has been read.

**Precedence.** A7 sits below A6, A5, A4 and A3, and above plan v4. Where a reading repeats frozen text, the frozen
text governs.

## Items

### 1. Status reasons
*Source: Sol r2 (the full reason list kept when unvalidated horizon is primary; coverage order from item 2). Opus r2 AGREE on v2's substance.*

> Determine status before assigning reasons. A passing row has an empty reason. A failed roster row says "all-later E_max below the floor". A row outside the scoring roster keeps its Phase 1 status and reason.
>
> For an unresolved roster row, list each applicable reason once. Put "unvalidated horizon" first when E_max on validated cells is below the floor. If coverage could change a cell's validation, name the cell in the detail. Then list the applicable coverage reasons in item 2's order, direction mismatch, the below-floor effect reason in item 5, winner risk, and recurrence. If unvalidated horizon is absent, use the first applicable reason as primary.
>
> The below-floor effect reason applies when usable E's upper bound is below the floor. "Winner risk" applies when E is usable, W is positive, E's upper bound reaches the floor, and E's upper bound minus the frozen W bound is below the floor. When E's upper bound minus W reaches the floor but its lower bound minus W does not, give the applicable coverage reason with detail "winner-risk check open under coverage".
>
> Start with the primary reason. If there are other reasons or details, put them in one pair of parentheses, separated by the literal separator `"; "`.

### 2. Which unknown mass gives each coverage reason
*Source: Sol r2 (both banks for direction; validation in the diagnostic). Final text: Sol r3's two bullets for coverage cases (joint test across cells), which replace Opus r2's single-cell bullet; Sol's is the more conservative (it names more unknown mass). It changes reasons only.*

> Use all unknown mass together to test whether coverage can change a gate. For E and E minus the frozen W bound, use bank A loss changes at their prescribed endpoints. For direction, use the sign sets of both banks. For validation, use bank A's support and AUC bounds in item 7. Keep the item 17 winner coverage readout separate from these gates.
>
> For the reason, take the first open check in this order: the E floor, E minus the frozen W bound, direction, then validation. For direction, include unknown loss mass from each bank with an open sign. For validation, identify the affected cell and the support or AUC check, and include its unknown clear and loss mass. Use the prescribed unit weights for the check. When a check is open only because the causes act together, report both.
>
> "Reconstruction gap" covers units refused with exactly that normalized reason. "Incomplete coverage" covers every other unknown cause, including unsupported, private history, control refusal, control lacks RR78, outside horizon, unfinished, and unallocated. When both kinds appear in the first open check, list the larger mass in census-weight units first. A tie goes to "reconstruction gap". Give both masses in the detail. Keep weights per cause visible for all checks, including checks whose result is fixed.
>
> - For the coverage explanation, a cell is a coverage case when resolving unknown AUC evidence could make it meet the pooled support, own-label and applicable AUC requirements together. Include missing, refused, unsupported and zero-allocation evidence in this counterfactual. A frame with no eligible unit for a required label cannot gain that label through coverage. Zero-allocation units supply no observed support in the actual validation.
> - For the E floor explanation, test the positive upper E contributions of coverage-case cells jointly. If the current E upper bound is below the floor and adding these contributions can reach it, include the unknown AUC mass of the cells that can contribute to closing the gap, including cells needed together. Name those cells. Combine their causes with the applicable bank A loss causes using the same weighting and tie rule. Count a draw only once within the same mass total. This is a coverage explanation. Keep actual validation, E, status and pilot eligibility unchanged.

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
*Source: Sol r2 (denominators, unknown share, engine ids), which keeps the Opus r1 input design.*

> When usable E's upper bound is below the floor, use "P32 cannot value cash after the qualifying visit" for K12. Use "Phase 2 effect below the floor" for K11 and all other rules. Keep one E, one status, and one reason for K11.
>
> For K11, add the cash caveat to that reason's detail when Seed Money, Reroll Surplus, Clearance Sale, or Overstock holds any allocated loss mass. Show their combined share of all K11's in-horizon Phase 1 loss mass. Weight their allocated loss units by item 15's fixed-stratum normalization, including those with unscored draws. Show the unknown share separately. Include zero-allocation strata in the unknown share.
>
> Report K11 by voucher key in a separate section of the markdown and the estimate. Keep the existing rule-window rows. For each key, show allocated and scored loss-unit counts and mass. A unit with a scored draw counts as a scored unit. Count only its scored draw weights in scored mass. Report each key's contribution to scored-only E using the same cell and stratum weights and scored denominators as the K11 point. Include the unknown key so the contributions sum to the K11 point when that point is available. Report cash difference using item 11's loss-frame draw weights. Name the mechanism P32 measures and any mechanism it leaves unmeasured. These readouts enter no gate.
>
> The loader supplies an optional fourth argument to `estimate`, `vouchers`, keyed by work-unit name. Get the key from `center` in the public `areas/shop_vouchers` entry whose `sort_id` equals the candidate's `entity_sid`. Use "unknown" for an absent or ambiguous join, including a refused unit with no public anchor. The estimator still ignores `public` and `descriptor`. Compare the cash keys using the engine IDs in `round32_rules.L_V`, including `v_overstock_norm` for Overstock.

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
*Source: Sol r2. Opus r2 gap B: the single `refused_unknown_weight` field is bank A's mass, and `refused_recorded.total` is the union over both banks.*

> Count each treatment refusal flag once per rule, work unit, bank and draw. Report the A4 item 1 skip, refusal of a recorded RR78 decision, and their union. Keep the aggregate and bank details. For each flagged pair, add each selected target unit's design weight divided by its inclusion probability and D to that unit's own frame. Label this number target-unit mass. A supported skip stays scored. A later unsupported pair stays missing even if it carries a flag.
>
> For "refused and unknown weight", report each bank's unscored loss draw mass within validated reach, including zero-allocation loss strata. Use the same census-weight normalization as E, before conversion and scaling. Divide by total loss mass in that reach for the share. A zero denominator gives an unavailable share. Keep the existing bank A aggregate field, and report unvalidated-cell loss mass separately.
>
> Report ordinary-clear and reserved-winner target-unit mass by bank and target, including unvalidated cells. Use the same draw-weight normalization within each frame, with its own fixed population mass as denominator for the share. Keep zero-allocation frames fully unknown. Report validation support and the separate winner-ledger coverage beside these figures. The ledger partitions winners by usability and counts each winner once.
>
> The single `refused_unknown_weight` field holds bank A's mass. `refused_recorded.total` holds the union over both banks.

### 10. The floor
*Source: Sol r2 (strict inequality for the ceiling failure).*

> Use `round32_rules.FLOOR` of 0.363029. The Phase 2 effect and winner-risk checks pass when their lower endpoints are at least that floor. A roster row can fail only when its frozen all-later E_max upper bound is strictly below that floor. At equality the ceiling does not establish a failure. Keep Phase 1 rows and the roster authoritative.

### 11. Table columns
*Source: pilot cost from Sol r2 (worker seconds, weighted exposure, unavailable without a source); the rest Sol r1 (cash per frame; face-down and saves; the pilot cost only when fully priced), with Opus r1's formula as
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
> **Pilot cost.** Report inferred active Mac wall time only when the inputs price both arms of all 900 paired pilot games, including games that never qualify. State the planned workers, workload, rate source, and assumptions.
>
> If only Mac continuation timings are available, report a continuation-only worker-seconds subtotal. Average the successful run-mode active worker seconds over distinct completed work units for the rule. Divide by 2 times D, then multiply by the estimated number of certain qualifying games per 900. Compute that count as 900 times the sum of the Phase 1 design weights of certainly qualifying games, divided by 3,000. Count each qualifying game once. Print the formula, host, worker count, and inputs. Report the subtotal unavailable if there is no usable timing source or exposure denominator. Cost enters no gate.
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
> - `outside_reach_closes_gap` holds item 12's plausibility answer. Direct-pilot eligibility gets its own field,
>   `direct_pilot_eligible`. The E7 undefined-count assertion names the statistic it checks.
>
> - The in-memory output carries D explicitly as `out["D"]`, and S1 documents the optional `vouchers` argument. The
>   pair-length assertion checks against that explicit D. E7 checks the rule-cell undefined count by name.
>
> No existing assertion is weakened.

### 14. Input checks
*Source: Sol r2 (reproduce the allocation; account for every unit; explicit D). Final text: the exit paragraph is Sol r3's (refusals bound to the prepared rows), the stricter reading.*

> The loader verifies the recomputed Phase 1 result digest against the roster. Reproduce the allocation from the frozen Phase 1 frames and the logged caps using the frozen allocator. Verify the quotas, selected target keys, and inclusion weights against the scoring allocation supplied to the loader. Verify that the logged work-unit count matches the reproduced allocation.
>
> Check the binding's canonical prepared-row hash, banks, D log and launch cap against the scoring inputs. Use the accepted launch implementation identity where it is checked. The estimator's current source tree is not the scoring identity. Match prepared rows to the frozen work units by name, rule, copy, deal, and full hash. For prepared rows also match the descriptor target cells. Attach each work unit's selected keys from the reproduced allocation for the pure estimator.
>
> Require the exit marker's refused map to equal the map of bound prepared rows with `ok=false`, including each normalized reason. Require finished and missing to be disjoint, duplicate-free lists that together account for exactly the bound rows with `ok=true`. Require the result files to match the finished set. Check each finished document and pair against the bound unit and token. Check the bank keys and each ordered bank list against scheduled D. Reject discrepancies. A complete marker permits prepared refusals and requires an empty missing list. A capped marker retains unfinished allocations as missing.
>
> Supply D explicitly with the checked inputs. The pure estimator requires a run-mode complete or capped marker and verifies both pair-list lengths against that D. The synthetic fixture supplies its own D. Reject interrupted output until it resumes to an allowed stop. Reject failed, refused, timing-mode, or markerless output. Handle a documented timing shortfall outside `estimate` as "incomplete coverage (timing shortfall)" for every roster rule.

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
*Source: Sol r2 (fresh generator per union, as Opus r2 gap C also proposed).*

> Use the item 8 unions. Include all allocated deals used by each statistic, including refused and unfinished units, and its relevant winner-ledger deals. Sort each union by numeric deal ID. Initialize `numpy.random.default_rng(32)` anew for each distinct sorted union. For a nonempty union of n deals, draw a 2,000 by n array of uniform integer indices in [0, n), with replacement. Reuse that array for statistics with the same union.
>
> Use each replicate's shared deal multiplicities on the original contributions. Keep E's allocated denominators fixed. For the scored-only E interval, also hold the original scored denominators and stratum weights fixed. Keep the original validation and zero-allocation mass fixed. For each AUC point, recompute the scored pair-weight denominator using the replicate multiplicities. Count undefined replicates separately for each rule-cell and pooled-cell AUC. An AUC replicate with no scored eligible pair is undefined. Use the 2.5th and 97.5th percentiles over defined replicates, with `numpy.percentile` and its default linear method. Report an unavailable interval when the point is unavailable, the union is empty, or there are no defined replicates. Intervals enter no gate.

### 17. Winner-risk coverage readout
*Source: Sol r2 (Opus r2 AGREE on v2's item; Sol's text is the stricter).*

> The frozen full-loss W bound decides the winner-risk gate. For the separate coverage readout, hold the validated cells fixed. Charge every possible winner and every winner whose Ante 8 Boss lies beyond the horizon or does not validate at full census weight in both ends of this readout.
>
> For a certain in-horizon winner at a validated Ante 8 Boss, leave its known bank A changes fixed. Bound missing changes over the allocated denominator on [-1, +1]. An unsampled winner's paired mean ranges over [-1, +1]. Take the positive part of minus the upper mean to obtain the smallest possible harm. Count each winner once at its census weight. Sum and scale those charges as in section 7.
>
> Compare E minus this smaller diagnostic charge with E minus the frozen W charge over the same allowed E range. Report whether the result of the floor check could differ for some fixed E in that range. When E is unusable, report the diagnostic check as unavailable. State that the diagnostic holds validation fixed and enters no gate.


### 18. Further readouts
*New in v3. Source: Sol r2, "Other choices to settle before the build". The first two bullets act on validation and on E's bounds in the direction plan 6.4 fixes; the third is a readout (Opus r3 correction).*

> - **AUC with no scored comparison.** The point is null. Keep [0, 1] bounds when the prespecified missing
>   comparisons have positive weight. If the full denominator is zero, the bounds are unavailable and the cell cannot
>   validate through that frame alone. Keep known pooled support distinct from possible support.
> - **Unmeasured exposure within a target name.** Hold the set of validated cells fixed when computing E's
>   missing-draw bounds. Report loss exposure outside validated reach separately, including exposure whose qualifying
>   point put the loss outside its playable horizon. Keep the known and possible Phase 1 exposure visible in item 12's
>   ceiling readout.
> - **Net harm readout.** Section 7's E minus W minus matched non-winner clear harm uses the frozen W charge. With
>   interval endpoints, subtract the harm upper bound from E's lower bound, and the harm lower bound from E's upper
>   bound. It stays out of the pass check.

### 19. Readout clarifications at the freeze
*Source: Sol r3 "Other open choices" (Opus r3 AGREE on v3). None can change a status.*

> - If the bound units file carries selected `units` keys, compare them with the reproduced keys before attaching the
>   checked list. In the current format, the bank key and list position identify the draw.
> - Item 7's reported own-rule AUC bounds keep zero-allocation population mass when it gives positive pair weight.
>   That mass supplies no observed support and does not activate the own-AUC check.
> - For bootstrap intervals on differences (item 8), resample the per-winner charges of the frozen W bound with the
>   same deal multiplicities as E and harm. Each charge's usability and census weight stay fixed. The unresampled W
>   bound stays in the gate and in item 18's bounds.
