# Round 32 A7 council review, Sol round 2

I reviewed the 17 readings against both round-one replies, the frozen clauses, the roster, and the stage 2b tests. I checked four cases with synthetic arithmetic. This review used no game runs or run outputs.

## 1. Status reasons

**DISAGREE.** Status before reasons and the winner-risk split preserve my round-one objections. The word "otherwise" drops the rest of the reason list when unvalidated horizon is primary. Item 1 also puts reconstruction gap first even when item 2 makes incomplete coverage primary. Section 6.4 supports the horizon override, and section 7 supports keeping the other applicable reasons. Keeping them makes neither a pass nor a failure easier. This changes reasons only.

Replace the item with:

> Determine status before assigning reasons. A passing row has an empty reason. A failed roster row says "all-later E_max below the floor". A row outside the scoring roster keeps its Phase 1 status and reason.
>
> For an unresolved roster row, list each applicable reason once. Put "unvalidated horizon" first when E_max on validated cells is below the floor. If coverage could change a cell's validation, name the cell in the detail. Then list the applicable coverage reasons in item 2's order, direction mismatch, the below-floor effect reason in item 5, winner risk, and recurrence. If unvalidated horizon is absent, use the first applicable reason as primary.
>
> The below-floor effect reason applies when usable E's upper bound is below the floor. "Winner risk" applies when E is usable, W is positive, E's upper bound reaches the floor, and E's upper bound minus the frozen W bound is below the floor. When E's upper bound minus W reaches the floor but its lower bound minus W does not, give the applicable coverage reason with detail "winner-risk check open under coverage".
>
> Start with the primary reason. If there are other reasons or details, put them in one pair of parentheses, separated by the literal separator `"; "`.

## 2. Which unknown mass gives each coverage reason

**DISAGREE.** The joint coverage gate preserves the round-one objection. The proposed diagnostics then use only bank B for direction. If A's interval contains both signs and B's is positive and complete, coverage can change direction and the draft names neither cause. Validation appears in the first paragraph but has no place in the diagnostic rule. Testing the correct bounds can change status if an implementation uses the diagnostic list to resolve a gate. The replacement leaves gate decisions with items 3, 4 and 7.

Replace the item with:

> Use all unknown mass together to test whether coverage can change a gate. For E and E minus the frozen W bound, use bank A loss changes at their prescribed endpoints. For direction, use the sign sets of both banks. For validation, use bank A's support and AUC bounds in item 7. Keep the item 17 winner coverage readout separate from these gates.
>
> For the reason, take the first open check in this order: the E floor, E minus the frozen W bound, direction, then validation. For direction, include unknown loss mass from each bank with an open sign. For validation, identify the affected cell and the support or AUC check, and include its unknown clear and loss mass. Use the prescribed unit weights for the check. When a check is open only because the causes act together, report both.
>
> "Reconstruction gap" covers units refused with exactly that normalized reason. "Incomplete coverage" covers every other unknown cause, including unsupported, private history, control refusal, control lacks RR78, outside horizon, unfinished, and unallocated. When both kinds appear in the first open check, list the larger mass in census-weight units first. A tie goes to "reconstruction gap". Give both masses in the detail. Keep weights per cause visible for all checks, including checks whose result is fixed.

## 3. Point estimates and gate bounds

**AGREE.** This keeps the scored-only estimate separate from the full range in sections 6.5 and 7. The frozen text supports the floor at equality. An equally conservative point convention would leave more descriptive values null, with the same gate bounds. Using either point or interval equality for a gate could change status. This draft preserves the round-one gate rule.

## 4. Unavailable or unusable E

**AGREE.** Section 7 and A4 item 10 support the sign-set test. Disjoint sign sets establish mismatch even if one bank has missing draws. Any overlap that permits both a match and a mismatch leaves direction unresolved. A stricter rule for two fixed zero signs would have no effect on a status because the floor is positive. Treating open direction as a match could give a pass.

## 5. K12 and the cash vouchers of K11

**DISAGREE.** The join preserves one gate and the explicit public input. The K11 percentage and contribution still lack a denominator. Using raw expansion weights for some keys and fixed stratum masses for others could misstate the amount of E to which the cash caveat applies. Section 6.3 supports reporting unknown-key mass alongside measured keys. This changes only readouts and reasons. Using usable E for the reason also aligns the item with item 1.

Replace the item with:

> When usable E's upper bound is below the floor, use "P32 cannot value cash after the qualifying visit" for K12. Use "Phase 2 effect below the floor" for K11 and all other rules. Keep one E, one status, and one reason for K11.
>
> For K11, add the cash caveat to that reason's detail when Seed Money, Reroll Surplus, Clearance Sale, or Overstock holds any allocated loss mass. Show their combined share of all K11's in-horizon Phase 1 loss mass. Weight their allocated loss units by item 15's fixed-stratum normalization, including those with unscored draws. Show the unknown share separately. Include zero-allocation strata in the unknown share.
>
> Report K11 by voucher key in a separate section of the markdown and the estimate. Keep the existing rule-window rows. For each key, show allocated and scored loss-unit counts and mass. A unit with a scored draw counts as a scored unit. Count only its scored draw weights in scored mass. Report each key's contribution to scored-only E using the same cell and stratum weights and scored denominators as the K11 point. Include the unknown key so the contributions sum to the K11 point when that point is available. Report cash difference using item 11's loss-frame draw weights. Name the mechanism P32 measures and any mechanism it leaves unmeasured. These readouts enter no gate.
>
> The loader supplies an optional fourth argument to `estimate`, `vouchers`, keyed by work-unit name. Get the key from `center` in the public `areas/shop_vouchers` entry whose `sort_id` equals the candidate's `entity_sid`. Use "unknown" for an absent or ambiguous join, including a refused unit with no public anchor. The estimator still ignores `public` and `descriptor`. Compare the cash keys using the engine IDs in `round32_rules.L_V`, including `v_overstock_norm` for Overstock.

## 6. Recurrence

**AGREE.** Sections 4.1 and 7 support the Opus inference. The note describes later effects the first-decision comparison cannot measure. No equally supported conservative reading puts recurrence into E or adds a gate. It cannot change status. Item 1 governs the fixed reason for a genuine failure and the preserved Phase 1 rows.

## 7. Partly missing units

**AGREE.** The score interval and pair concordance retain the supported information while bounding missing draws. Plan 6.4 permits a coarse [0, 1] for every partly observed pair, but both seats asked to use its known outcomes. The exact endpoints still make validation harder than the scored-only point. The own-AUC clause preserves my near-threshold objection. Count only selected units when asking if more results could activate the own check. A zero-allocation frame contributes to bounds and cannot supply observed support under the frozen allocation. AUC validation and full-loss W can change status. Harm cannot.

## 8. Bootstrap deal union

**AGREE.** A4 item 10 supports a common rule-wide draw for E, W and harm, plus a pooled-cell draw from its contributing rule frames. A global roster union is another possible reading. It does not uniformly widen intervals. This choice changes intervals only. Item 16 needs to specify how the draws are reproduced.

## 9. Refusal counts and unknown weight

**DISAGREE.** The count unit and target-frame weights preserve my round-one objections. "The same mass for the rule's clear and winner units" could apply the loss denominator or limit the clear and winner readout to validated cells. That would hide missing validation evidence or the reason W is fully charged when the Boss is unvalidated. Section 6.4 supports showing this missing mass where validation fails. The diagnostics cannot change status if E and W use their own frozen weights.

Replace the item with:

> Count each treatment refusal flag once per rule, work unit, bank and draw. Report the A4 item 1 skip, refusal of a recorded RR78 decision, and their union. Keep the aggregate and bank details. For each flagged pair, add each selected target unit's design weight divided by its inclusion probability and D to that unit's own frame. Label this number target-unit mass. A supported skip stays scored. A later unsupported pair stays missing even if it carries a flag.
>
> For "refused and unknown weight", report each bank's unscored loss draw mass within validated reach, including zero-allocation loss strata. Use the same census-weight normalization as E, before conversion and scaling. Divide by total loss mass in that reach for the share. A zero denominator gives an unavailable share. Keep the existing bank A aggregate field, and report unvalidated-cell loss mass separately.
>
> Report ordinary-clear and reserved-winner target-unit mass by bank and target, including unvalidated cells. Use the same draw-weight normalization within each frame, with its own fixed population mass as denominator for the share. Keep zero-allocation frames fully unknown. Report validation support and the separate winner-ledger coverage beside these figures. The ledger partitions winners by usability and counts each winner once.

## 10. The floor

**DISAGREE.** The exact value is faithful to the frozen code. "The comparisons are `>=`" can be read as applying that operator to the ceiling failure. A lower floor would make failures harder but would change the frozen threshold. The synthetic E6 fixtures require failure below the ceiling threshold and unresolved when its upper bound reaches the floor. A literal reading could change status in a direction neither seat asked for.

Replace the item with:

> Use `round32_rules.FLOOR` of 0.363029. The Phase 2 effect and winner-risk checks pass when their lower endpoints are at least that floor. A roster row can fail only when its frozen all-later E_max upper bound is strictly below that floor. At equality the ceiling does not establish a failure. Keep Phase 1 rows and the roster authoritative.

## 11. Table columns

**DISAGREE.** The cash, face-down, save and row readings are supported by section 8 and A4. The pilot subtotal is faithful to the paired workload only if the table labels worker seconds and states which timings and exposure weights it uses. Dispatcher worker seconds are not wall seconds at the planned worker count. A raw exposure count also mixes the fully counted Boss arrivals with sampled games from section 3.1. The more conservative reading leaves full wall cost unavailable until the full game workload is priced. Status cannot change. Pilot cost can affect the council's selection.

Replace only the Pilot cost paragraph and its bullets with:

> **Pilot cost.** Report inferred active Mac wall time only when the inputs price both arms of all 900 paired pilot games, including games that never qualify. State the planned workers, workload, rate source, and assumptions.
>
> If only Mac continuation timings are available, report a continuation-only worker-seconds subtotal. Average the successful run-mode active worker seconds over distinct completed work units for the rule. Divide by 2 times D, then multiply by the estimated number of certain qualifying games per 900. Compute that count as 900 times the sum of the Phase 1 design weights of certainly qualifying games, divided by 3,000. Count each qualifying game once. Print the formula, host, worker count, and inputs. Report the subtotal unavailable if there is no usable timing source or exposure denominator. Cost enters no gate.

## 12. Outside-reach check

**AGREE.** The join keeps my zero-ceiling and lower-endpoint requirements. Opus's outside-only rule for unusable E is stricter and supported by section 7. With no validated cell, its ceiling is zero, so the no-cell readings give the same answer. Report coverage-open plausibility while E straddles the floor. Keep that diagnostic distinct from direct-pilot eligibility. These choices can change eligibility but do not change status.

## 13. Interface choices

**AGREE.** The tests-only update preserves the earlier status, reason, and purity checks. Keep the E8 aggregates alongside the new fields. The two AUC readouts can have different undefined counts, so the old E7 assertion needs an explicit field for the statistic it checks. This is a contract clarification. Changing the frozen Phase 1 decision in `estimate` could change status, and this item forbids it.

## 14. Input checks

**DISAGREE.** The intended binding and exit checks are faithful to A6 item 20. The current dispatcher binding hashes the prepared rows and carries the D log. It does not store allocation weights. Its `build_units` output also does not retain the synthetic fixture's `units` list. Merely comparing the work-unit count or reading D back from the pair lengths can accept an inconsistent allocation or a truncated pair list. The conservative reading checks against available frozen inputs before scoring. A wrong weight or a mismatched pair can change status.

Replace the item with:

> The loader verifies the recomputed Phase 1 result digest against the roster. Reproduce the allocation from the frozen Phase 1 frames and the logged caps using the frozen allocator. Verify the quotas, selected target keys, and inclusion weights against the scoring allocation supplied to the loader. Verify that the logged work-unit count matches the reproduced allocation.
>
> Check the binding's canonical prepared-row hash, banks, D log and launch cap against the scoring inputs. Use the accepted launch implementation identity where it is checked. The estimator's current source tree is not the scoring identity. Match prepared rows to the frozen work units by name, rule, copy, deal, and full hash. For prepared rows also match the descriptor target cells. Attach each work unit's selected keys from the reproduced allocation for the pure estimator.
>
> Check that the exit marker accounts for every work unit once as finished, refused, or missing. Require the result files to match the finished set. Check finished documents and pairs against their bound unit, token, banks, and scheduled D. Reject discrepancies. A complete marker permits refusals but no unfinished units. A capped marker retains unfinished allocations as missing.
>
> Supply D explicitly with the checked inputs. The pure estimator requires a run-mode complete or capped marker and verifies both pair-list lengths against that D. The synthetic fixture supplies its own D. Reject interrupted output until it resumes to an allowed stop. Reject failed, refused, timing-mode, or markerless output. Handle a documented timing shortfall outside `estimate` as "incomplete coverage (timing shortfall)" for every roster rule.

## 15. Stratum denominator

**AGREE.** Section 6.5's weighted mean requires the sum of the allocated draw weights, with every missing draw still in that sum. It gives the same result as a count denominator when weights are equal. An unnormalized count denominator can change status and can make a cell exceed its frozen mass. The join preserves my round-one replacement.

## 16. Bootstrap readout details

**DISAGREE.** A4 item 10 supports per-statistic undefined counts and fixed denominators. The proposed seed and sorting still leave the generator's reset scope open. A shared generator consumed in input order can fail E10. The text also leaves partial-data E intervals open to replicate-specific renormalization. The fixed weights and denominators support a stricter reading of what the bootstrap can change. Neither can affect status.

Replace the item with:

> Use the item 8 unions. Include all allocated deals used by each statistic, including refused and unfinished units, and its relevant winner-ledger deals. Sort each union by numeric deal ID. Initialize `numpy.random.default_rng(32)` anew for each distinct sorted union. For a nonempty union of n deals, draw a 2,000 by n array of uniform integer indices in [0, n), with replacement. Reuse that array for statistics with the same union.
>
> Use each replicate's shared deal multiplicities on the original contributions. Keep E's allocated denominators fixed. For the scored-only E interval, also hold the original scored denominators and stratum weights fixed. Keep the original validation and zero-allocation mass fixed. For each AUC point, recompute the scored pair-weight denominator using the replicate multiplicities. Count undefined replicates separately for each rule-cell and pooled-cell AUC. An AUC replicate with no scored eligible pair is undefined. Use the 2.5th and 97.5th percentiles over defined replicates, with `numpy.percentile` and its default linear method. Report an unavailable interval when the point is unavailable, the union is empty, or there are no defined replicates. Intervals enter no gate.

## 17. Winner-risk coverage readout

**DISAGREE.** The frozen W gate and the permanent outside-horizon charge preserve my round-one point. The new readout does not say whether to preserve observed harm or whether resolving missing winner draws also grants validation. For example, a winner with three known losses of a clear and one missing paired change has harm in [0.5, 1], even before census scaling. Setting all its harm to zero can overstate what coverage could change. A4 item 4 supports holding validation fixed for this readout. The readout cannot change status if the frozen W bound still decides the gate.

Replace the item with:

> The frozen full-loss W bound decides the winner-risk gate. For the separate coverage readout, hold the validated cells fixed. Charge every possible winner and every winner whose Ante 8 Boss lies beyond the horizon or does not validate at full census weight in both ends of this readout.
>
> For a certain in-horizon winner at a validated Ante 8 Boss, leave its known bank A changes fixed. Bound missing changes over the allocated denominator on [-1, +1]. An unsampled winner's paired mean ranges over [-1, +1]. Take the positive part of minus the upper mean to obtain the smallest possible harm. Count each winner once at its census weight. Sum and scale those charges as in section 7.
>
> Compare E minus this smaller diagnostic charge with E minus the frozen W charge over the same allowed E range. Report whether the result of the floor check could differ for some fixed E in that range. When E is unusable, report the diagnostic check as unavailable. State that the diagnostic holds validation fixed and enters no gate.

## Other choices to settle before the build

- **AUC with no scored comparison.** S2 allows null for an unavailable AUC. Keep the point null, and retain [0, 1] when the prespecified missing comparisons have positive weight. If the full denominator is zero, the bounds are unavailable and the cell cannot validate through that frame alone. Keep known pooled support distinct from possible support.
- **Unmeasured exposure within a target name.** Hold the set of validated cells fixed when computing E's missing-draw bounds. Report loss exposure outside validated reach separately, including exposure whose qualifying point put the loss outside its playable horizon. The same archived target name can contain both reachable and unreachable games. Item 12's subtraction is a ceiling readout, so keep the known and possible Phase 1 exposure distinction visible.
- **Net harm readout.** Section 7 asks for E minus W minus matched non-winner clear harm. Use the frozen W charge for that readout. With interval endpoints, subtract the harm upper bound from E's lower bound and the harm lower bound from E's upper bound. Keep this readout out of the pass check.

A7: DISAGREE (items 1, 2, 5, 9, 10, 11, 14, 16, 17)
