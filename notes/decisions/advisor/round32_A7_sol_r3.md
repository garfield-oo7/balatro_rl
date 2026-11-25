# Round 32 A7 v3 council review, Sol round 3

I checked all 18 readings against the frozen clauses, the roster, both earlier council rounds, and the stage 2b brief and tests. I used source reads and synthetic checks. I ran no games, opened neither run directory, and computed no Phase 2 score. The draft incorporates the Sol round 2 replacements. Two gaps remain in the joined text.

## 1. Status reasons

**AGREE.** Sections 6.4 and 7 support deciding status first and keeping “unvalidated horizon” primary when its ceiling misses the floor. Item 2 supplies the order for coverage reasons. No equally supported alternative is more conservative for a gate. Reason wording cannot change status.

## 2. Which unknown mass gives each coverage reason

**DISAGREE.** The combined missing-mass test and the two-bank direction check follow sections 6.4, 6.5 and 7. The final bullet tests validation cases one cell at a time. With a current E upper bound of 0.30 and two coverage cases that can each add 0.04, neither cell can reach the floor alone. Together they can. Both causes can disappear from the effect explanation as written. The joint reading keeps more unknown mass visible. It changes the reason only.

Replace the final bullet with:

> - For the coverage explanation, a cell is a coverage case when resolving unknown AUC evidence could make it meet the pooled support, own-label and applicable AUC requirements together. Include missing, refused, unsupported and zero-allocation evidence in this counterfactual. A frame with no eligible unit for a required label cannot gain that label through coverage. Zero-allocation units supply no observed support in the actual validation.
> - For the E floor explanation, test the positive upper E contributions of coverage-case cells jointly. If the current E upper bound is below the floor and adding these contributions can reach it, include the unknown AUC mass of the cells that can contribute to closing the gap, including cells needed together. Name those cells. Combine their causes with the applicable bank A loss causes using the same weighting and tie rule. Count a draw only once within the same mass total. This is a coverage explanation. Keep actual validation, E, status and pilot eligibility unchanged.

## 3. Point estimates and gate bounds

**AGREE.** Section 6.5 supports fixing allocated denominators for bounds and keeping the scored-only point descriptive. Requiring identical numeric endpoints is stricter than the text supports. Testing the full range can change status compared with testing the point.

## 4. Unavailable or unusable E

**AGREE.** Section 7 and A4 item 10 support comparing both sign sets. Two fixed zeros can match while the positive effect floor still blocks a pass. A stricter zero convention would change only that direction readout. Treating an open direction as a match could give a pass.

## 5. K12 and the cash vouchers of K11

**AGREE.** Section 6.3 supports a K12 cash reason and voucher-level reporting for K11. The checked allocation and the public sort-ID join preserve the denominators and the unknown share. Splitting K11 into separate gates would change the frozen roster. These readouts cannot change status.

## 6. Recurrence

**AGREE.** Sections 4.1 and 7 support reporting certain recurrence as exposure beyond the first-decision comparison. Item 1 governs failed and non-roster rows. The frozen text defines no recurrence gate. This choice changes reasons only.

## 7. Partly missing units

**AGREE.** Sections 6.4 and 6.5 support bounding partial control scores and keeping observed support separate from possible support. Only missing allocated units can activate the own-AUC check under the actual allocation. Zero-allocation frames keep their population weight in the pooled bounds. Treating every partly missing comparison as [0, 1] would keep more mass unknown, but the selected endpoints retain the known draws and bound the remainder. Requiring every draw to score before counting a copy-deal goes beyond the observed-support clause. Validation and the full-loss charge for a partly scored winner can change status. Harm is a readout.

## 8. Bootstrap deal union

**AGREE.** A4 item 10 supports sharing deal multiplicities across a rule's readouts and drawing from the contributing frames for pooled AUC. A roster-wide union does not uniformly widen the intervals. The union cannot change status.

## 9. Refusal counts and unknown weight

**AGREE.** A4 item 1 and A6 item 6 support a draw count and allocation-adjusted target-unit mass. Section 6.5 supports reconciling the unknown loss mass to E's bounds. Per-bank readouts retain coverage the bank A aggregate omits. No equally supported reading makes a gate more conservative. The columns cannot change status.

## 10. The floor

**AGREE.** Section 7 and lever item 9 give the exact floor used by `round32_rules.FLOOR`. A lower threshold would make a ceiling failure harder and a pass easier. The exact threshold is the frozen reading. An effect or winner-risk endpoint between the rounded and exact thresholds can change status. An all-later upper bound exactly at the floor cannot establish failure.

## 11. Table columns

**AGREE.** Section 8 and A4 items 2 and 3 support the cash, face-down, save and window readouts. The subtotal prices continuations in worker seconds. The full pilot cost requires both arms of the full workload. Leaving even the subtotal unavailable adds no gate protection. Costs can affect pilot selection. These columns cannot change status.

## 12. The outside-reach check

**AGREE.** Section 7 and lever items 9 and 12 support separating plausibility from eligibility. The lower endpoint and frozen W charge make direct eligibility stricter than an upper-endpoint test. When direction is unusable, the diagnostic gives no credit to the within-reach effect. These choices affect pilot eligibility only.

## 13. Interface choices

**AGREE.** The changes preserve S1–S4 and E7–E10 in substance. The plausibility field keeps its E6 meaning. Rechecking the Phase 1 gate would violate the roster and could change status. The agreed interface cannot change status.

## 14. Input checks

**DISAGREE.** The digest, allocation, binding and D checks follow A6 item 20. The exit paragraph requires a partition but does not explicitly bind dispositions and refusal reasons to the prepared rows. In `round32_p2_dispatch._exit`, every row with `ok=false` contributes its exact normalized reason to `refused`. A complete marker could omit a prepared unit and call it refused while satisfying the partition and file-set checks. A synthetic example with a lower E bound of 0.39 after retaining the omitted unit as missing can still pass. The stricter reading rejects the inconsistent output before assigning any status.

Replace the paragraph beginning “Check that the exit marker” with:

> Require the exit marker's refused map to equal the map of bound prepared rows with `ok=false`, including each normalized reason. Require finished and missing to be disjoint, duplicate-free lists that together account for exactly the bound rows with `ok=true`. Require the result files to match the finished set. Check each finished document and pair against the bound unit and token. Check the bank keys and each ordered bank list against scheduled D. Reject discrepancies. A complete marker permits prepared refusals and requires an empty missing list. A capped marker retains unfinished allocations as missing.

## 15. Stratum denominator

**AGREE.** Section 6.5 supports normalization by all allocated draw weights, including missing draws. An unnormalized count denominator can move a mean in either direction and can change status. No equally supported alternative keeps the fixed stratum mass while making a gate more conservative.

## 16. Bootstrap readout details

**AGREE.** A4 item 10 supports the fixed denominators, per-statistic undefined counts and common deal multiplicities. Sorting and seeding each union also support the E10 order check. No alternative interval convention is uniformly more conservative. Intervals cannot change status.

## 17. Winner-risk coverage readout

**AGREE.** Section 6.5 and A4 item 4 support using the frozen full-loss charge for the gate and keeping validation fixed for this diagnostic. The smaller charge retains observed harm. Giving missing winners zero harm outright could overstate the gain from coverage. The diagnostic cannot change status.

## 18. Further readouts

**AGREE.** Section 6.4 supports a null AUC point when there is no scored comparison and a missing comparison range when there is positive prespecified weight. A zero pair denominator supplies no validation evidence under item 7. Section 7 supports reporting exposure outside reach separately and subtracting the harm bounds in reverse order. No equally supported alternative changes a gate. The readouts cannot change status.

## Other open choices

- S1 and the synthetic fixture still infer D from pair length. Apply item 14 by adding explicit D to the fixture's in-memory output and documenting the optional `vouchers` argument in S1. Keep the pair-length assertion against that explicit D. E7 can check the rule-cell undefined count by name.
- The current dispatcher `build_units` includes selected `units` keys. If the bound file has them, compare them with the reproduced keys before attaching the checked list. Pair records carry a token but no bank or draw ID. In the current format the bank key and list position identify the draw.
- Item 7 should also retain zero-allocation population mass in the reported own-rule AUC bounds when it gives positive pair weight. That mass supplies no observed support and does not activate the own-AUC check.
- For the bootstrap intervals on differences in item 8, resample the per-winner charges used in the frozen W bound with the same deal multiplicities as E and harm. Keep each charge's usability and census weight fixed. Keep the unresampled W bound in the gate and in item 18's point and missing-data bounds.

A7: DISAGREE (items 2, 14)
