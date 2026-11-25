# Round 32 A7 council review, Sol round 1

I read the frozen clauses, the roster, the stage 2b brief, the synthetic tests, and the dispatcher and allocator interfaces. This review used source reads and arithmetic examples. I ran no games and opened neither Phase 2 output nor Phase 1 run data.

## 1. Status reasons

**DISAGREE.** Section 7 supports a reason list and a stable order. Section 6.4 expressly gives “unvalidated horizon” when the validated ceiling misses the floor. Test E3 and header S4 make that reason primary in this case. The draft also omits the reason for a genuine all-later ceiling failure. A stricter primary reason has no effect on a status if the gates stay independent of the reasons. The winner-risk wording can hide a separate blocker when E straddles the floor but even its upper bound minus W misses.

> Determine the status before assigning reasons. A failed row says “all-later E_max below the floor”. An unscored row carries its Phase 1 status and reason. For an unresolved roster row, put “unvalidated horizon” first if its validated E_max is below the floor. Then list applicable reasons in this order, omitting any duplicate: reconstruction gap, incomplete coverage, direction mismatch, Phase 2 effect below the floor or the cash reason in item 5, and winner risk. Report an effect below the floor when the usable E upper bound is below the floor. Report winner risk when some allowed E meets the floor and subtracting the frozen W bound can take that E below the floor. A passing row has an empty reason. Reason order never decides status.

## 2. Which unknown mass gives each reason

**DISAGREE.** A6 item 12 supports the split by normalized dispatcher reason. Section 7 applies to the combined unknown mass. Two groups may each be too small to close a gap alone yet close it together. Testing each against a fixed baseline can then produce no reason. The equally supported conservative reading keeps both groups visible. The label does not change status, but treating the groups separately when deciding the gate can change it.

> Use all unknown mass together when deciding whether coverage can change a gate. For diagnostics, distinguish dispatcher refusals with normalized reason “reconstruction gap” from other missing, unsupported, refused, or zero-allocation mass. For each gate that coverage can change, report the cause of every group that can change the result for some allowed fixed assignment of the other groups. When the groups can change a gate only together, report both reasons. Use the same rule when missing validation evidence can change a gate. Keep the per-cause weights visible even where neither cause can change a gate.

## 3. Point estimates and gate bounds

**DISAGREE.** A scored-only readout is consistent with section 6.5 if it preserves the stratum and cell design. The draft's “bounds agree” could require equal numeric endpoints or two matched endpoint signs. Neither is the frozen test. A bank B interval with lower < 0 and upper > 0 does not establish direction even if bank A has those same endpoints. Requiring the passing condition throughout the allowed range is the conservative reading. This choice can change a status.

> Label the descriptive point “scored-only”. Within each stratum use the design-weighted mean over scored draws. Combine strata within a cell at their fixed Phase 1 masses, renormalizing over strata with a scored mean. A cell with no scored draw has an unavailable point. Form the E point with the fixed cell masses and conversions. If a validated loss cell with positive mass has no point, leave that bank's E point unavailable. Publish all frozen bounds regardless of point availability. Evaluate each gate across its full allowable range. For a threshold of at least the floor, the gate passes at equality on the lower bound and fails as a gate only when the upper bound is below the floor. An interval that crosses the threshold leaves the gate unresolved. Use the frozen conservative W bound for the winner-risk pass check. Evaluate direction over the sign sets of both banks, including zero when possible.

## 4. Unavailable E

**DISAGREE.** No validated cell means no E. A confirmed mismatch makes the gate value unusable. A4 item 10 mentions a zero B against a passing A. It does not define two zeros as different signs. A sign that missing draws could change is unresolved. Treating that E as unavailable for a pilot decision is conservative and leaves the bank readouts intact. The distinction can change a direction or pilot verdict and can block a pass.

> With no validated cell, E is unavailable and its numeric fields are null. Retain the calculated bank readouts when a cell validates. For the direction gate, two equal, fixed signs match. Disjoint allowed sign sets mismatch. All other sign combinations leave direction unresolved. Exactly zero in bank B cannot match a positive bank A sign. A mismatch makes E unusable, with reason “direction mismatch”. An unresolved direction makes E unusable for a status or pilot decision, with the applicable coverage reason. For unavailable or unusable E publish the ceiling, W bound, and item 12's outside-reach answer.

## 5. Cash reasons and K11 voucher keys

**DISAGREE.** The upper-bound condition is conservative and follows sections 6.3 and 7. The dispatcher pair has no voucher key. The candidate descriptor carries an entity sort ID. The loader can join that ID to the public voucher metadata and pass the key as a narrow readout field. Splitting K11 into voucher-level gates would change the frozen roster and could change a status. Treating the keys as descriptive preserves the rule's status.

> When usable E is wholly below the floor, use “P32 cannot value cash after the qualifying visit” for K12. Keep one K11 gate and status for the frozen rule. In K11's below-floor explanation, attach the cash reason to the Seed Money, Reroll Surplus, Clearance Sale, and Overstock readouts. Use the ordinary effect reason for the rest. Report voucher-key readouts with the mechanism P32 measures and the mechanisms it leaves unmeasured. Obtain the key from the Phase 1 qualifying offer or the prepared candidate's entity sort ID joined to its public voucher entry at load time. Leave an unknown key explicitly unknown. Keep weights and denominators from the frozen K11 allocation. The voucher readouts do not enter a gate.

## 6. Recurrence

**AGREE.** Section 4.1 freezes the first actionable decision. Section 7 permits a recurrence explanation. The roster gives Phase 2 no recurrence test. No equally supported conservative reading adds one after the freeze. Carrying a Phase 1 reason cannot change a Phase 2 status.

## 7. Partly missing units

**DISAGREE.** The scored-only score works as an AUC point. Section 6.4 also requires bounds when missing comparisons can change validation. A clear with one success in four allocated draws and three missing has a control rate in [0.25, 1]. A fully scored loss at 0.5 can beat it. A scored-only comparison would give the clear certain credit. Bounding that comparison is equally supported and more conservative. The draft's W and harm readings are faithful if W charges the whole unusable winner and harm applies the positive part after averaging. The AUC and W choices can change a status. Harm cannot.

> For the AUC point, compare each unit's control clear rate over its scored bank A pairs. For validation, bound each unit's control clear rate over all allocated bank A draws. Assign 0 and 1 to missing control results at the two endpoints. Use the least and greatest attainable concordance over the two score ranges, with half credit for equality. A comparison with a wholly missing unit has concordance in [0, 1]. Retain the frozen pair weights and the scored support counts. Treat both arms' results as missing when A6 item 7 marks the pair unsupported.
>
> For W, require every allocated bank A pair at a certain winner's Ante 8 Boss to be scored and that cell to validate. Otherwise charge the winner at full census weight. Charge possibly triggered winners at full census weight and count each winner once. The separate scored-only W uses the scored bank A draws and inverse inclusion weights without requiring cell validation. For each scored-only W or harm contribution, take the positive part of minus the unit's scored-only paired mean. For harm bounds apply the same function to the allocated-denominator endpoints in reverse order, including zero-allocation mass as in A4 item 10.

## 8. Bootstrap union

**AGREE.** A4 item 10 supports a rule-wide union for E, W and harm and a cell union across the rule frames used for pooled AUC. A global roster union is also a possible reading. Neither uniformly widens intervals. Neither can change status. Use the same rule-wide replicates for E, W, harm, and their differences. Keep a deal's multiplicity shared across all its appearances in each replicate. An individual rule-cell AUC can use the rule-wide replicates.

## 9. Refusals and unknown weight

**DISAGREE.** A4 item 1 and A6 item 6 support counting both kinds in both banks. The inclusion probability in the allocator belongs to a selected target unit. A work unit can serve several targets with different probabilities. The proposed formula therefore lacks a weight. The E unknown-weight column should reconcile to the E bounds, whose stratum masses are fixed. Summing expansion weights without normalization need not do that. Separate diagnostics and bounds. The counts alone cannot change status. Using the wrong weights in the bounds can.

> Count treatment refusal flags once per work unit, bank, and draw. Report each kind, their union, and the breakdown by bank. For allocation-adjusted refusal weights, report by bank and selected target frame. For a flagged pair, add each selected target unit's Phase 1 design weight divided by its inclusion probability and by D to its own frame. Label the weights as target-unit mass. Keep a supported skip scored. Keep a later unsupported pair missing even when it carries a refusal flag.
>
> For the E unknown-weight column, report by bank the census-weight mass of unscored selected loss draws and of zero-allocation loss strata within validated reach. Use the same normalized draw weights as the E bounds before conversion and scaling. Divide by the total Phase 1 loss mass in that reach for the share. Give the unvalidated-cell loss mass and the validation and winner coverage separately. Report an unavailable share when its denominator is zero.

## 10. Floor

**AGREE.** Section 7 and lever item 9 give the rounded and exact figures together. The exact figure is the stricter pass threshold and is already in the frozen Phase 1 implementation. Apply it consistently to pass, risk, and strict all-later ceiling failure. The exact figure can change status between the two printed thresholds. Formally it also makes a ceiling failure slightly easier in that range. The unchanged Phase 1 rows and roster remain authoritative.

## 11. Table columns

**DISAGREE.** The Phase 1 rows and per-arm disclosure follow section 8, A4, and the roster. The cost of public continuations from selected states prices only those continuations. A 900-game paired pilot also plays to the qualifying visit and plays the games that never qualify. Calling the continuation estimate the full pilot cost can understate it. Reporting no full estimate until the workload is priced is more conservative and can affect pilot selection, though neither choice changes Phase 2 status. The cash average also needs a rule for work units shared across targets.

> Report bank A scored cash differences at the qualifying exit. Compute the design and inclusion weighted mean over target units within each loss, ordinary-clear, and winner frame, with each pair taking its unit's weight divided by D. Keep a separate frame readout if a work unit contributes to more than one target. Label any combined mean as target-unit weighted. Report face-down share by rule, target, and arm among scored bank A pairs. Label it as the share with a face-down decision anywhere in the simulated horizon and state that the denominator includes scored draws ending before the target. Report each target's Mr. Bones save count using its per-cell save flag.
>
> Report pilot cost as an inferred active Mac wall-time estimate only when its inputs cover both arms of the full 900-game paired pilot, including games that never qualify. State the planned worker count, workload, rate source, and assumptions. If only Phase 2 continuation timings are available, label a continuation-only subtotal or leave pilot cost unavailable. Cost enters no gate. Publish all class groups with their late, mid, and early rows. Preserve Phase 1 status and reason for every row outside the scoring roster. Mark Phase 2 fields on those rows unavailable. Preserve the one-pilot limit, early harm stop, and fresh reservation recheck.

## 12. Exposure outside validated reach

**DISAGREE.** Section 7 requires outside exposure to close a gap. The draft can answer yes with a zero outside ceiling when E straddles the floor. For unavailable E it can answer yes when the validated ceiling alone exceeds the floor, even if no later loss sits outside it. Using established E for eligibility is more conservative than using the upper endpoint of an unresolved E. This changes pilot eligibility, a separate decision from Phase 2 status.

> Compute the outside-reach ceiling directly from the frozen later-loss exposure outside the validated cells, using the main conversion. Use an upper ceiling for the plausibility readout and publish its coverage. A zero outside ceiling cannot close a gap. With usable E, an upper bound below the floor and an upper bound plus the outside ceiling at or above the floor give a positive horizon plausibility answer. If E alone straddles the floor, report that coverage leaves the need for a horizon pilot unresolved. For direct eligibility on horizon grounds require usable E, a positive horizon plausibility answer, and E's lower bound plus the outside ceiling at or above the floor. Apply the frozen W bound to that same augmented lower endpoint in the separate winner-risk check before calling the pilot eligible.
>
> With unavailable or unusable E, report whether a positive outside ceiling could lift the within-validated-reach ceiling to the floor. Say when the within-reach ceiling alone already reaches the floor so the outside exposure is unnecessary to explain a gap. Publish W and say that the winner-risk check has not been cleared by Phase 2. This plausibility answer alone confers no direct-pilot eligibility. Keep outside-reach effects out of reported E.

## 13. Interface

**AGREE.** The test header supports explicit output paths, the status string “passes”, and immutable Phase 1 decisions. The production loader checks the frozen inputs. Use item 7 for the distinction between an AUC point and its validation bounds. No equally supported stricter interface changes status. Re-evaluating Phase 1 inside the estimator could change which rows are scored and would break the frozen inputs.

## 14. Input checks

**DISAGREE.** The digest split and the cap-stop reading are faithful. A dispatcher timing exit also has a marker. A failed run may leave valid-looking files, and a refused resume may list old files after a binding mismatch. A6 item 20 makes refusing those inputs the supported conservative reading. Accepting them could produce a status from an invalid run.

> The loader verifies the Phase 1 result's recomputed digest against the roster and checks the scoring output binding against the frozen allocation, work units, D, and banks. It checks agreement between the exit marker and the result files and supplies only complete, matching pair lists to the estimator. The pure estimator requires a run-mode marker with status “complete” or “capped”. An accepted capped run keeps every unfinished allocation missing. A timing marker, absent marker, refused binding, or failed run cannot produce a Phase 2 verdict. Report timing shortfall as unresolved without scoring. Resume an interrupted run under its original binding or obtain a reviewed close-out before accepting its partial output.

## 15. Estimator denominator

**DISAGREE.** Section 6.5 says weighted sample mean at fixed stratum mass. A count is the denominator when all sampled draw weights are equal. The E1 fixtures use constant weights inside each stratum and cannot settle the general case. With design weights 1 and 2, changes 0 and 1 give 2/3 for the weighted mean. Dividing the raw weighted sum by the allocated count gives 1. Normalizing the weights keeps the contribution inside the fixed census mass. This can change status when a stratum has unequal weights.

> For each non-empty allocated loss stratum give each selected unit's bank draw weight equal to its design weight divided by its inclusion probability and D. Divide the weighted sum of paired changes by the sum of these weights over all allocated draws, including missing ones. Multiply the result by the fixed Phase 1 stratum mass. Equivalently, normalize the draw weights to average one and divide by the allocated draw count. Use the same denominator for both missing-data bounds and both banks. A stratum with zero allocation contributes its full Phase 1 mass on [-1, +1]. Reuse the original denominators for bootstrap replicates.

## Additional choices to freeze

- **AUC support near the per-rule threshold.** A rule with nine scored clears and one missing clear might cross the threshold that activates its own AUC test. Section 6.4 says to withhold validation when coverage can change it. Require observed pooled support and both observed labels in the rule's own frame. When completing missing allocated units could activate the own-rule test, require its lower bound to pass before validating the cell. Keep the fixed population weight of zero-allocation frames in pooled comparison bounds.
- **Winner-risk coverage diagnosis.** Use the frozen full-loss W bound to decide whether a rule may pass. Track separately whether unscored in-horizon winners could change that check if their draws were known. A winner outside the horizon stays fully at risk under the frozen rule, so scoring coverage inside the horizon cannot remove that charge.
- **Count undefined bootstrap results for each AUC.** The per-rule and pooled AUC can lose different labels in a replicate. Give each readout its own undefined count and compute its percentiles over defined replicates. Use sorted deal IDs and fix the percentile convention before loading outcomes.
- **Update the tests-only contract before implementation.** S2 has one reason field and one AUC undefined count. S4 binds a primary horizon reason. E8 currently accepts only aggregate, unweighted refusal counts. Keep the aggregate fields required by E8 and give the bank and weight details their own fields. Add synthetic checks for partial AUC support, joint missing causes, zero outside ceiling, unequal draw weights, and an invalid exit marker.

A7: DISAGREE (items 1, 2, 3, 4, 5, 7, 9, 11, 12, 14, 15)
