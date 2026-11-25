# Round 32 amendment A9, council round 2, Sol seat

## Item 1. DISAGREE

A9 v2 closes the three round-one refusal cases. A fourth case still lets refusal remove a harmful cell and create eligibility. It occurs when an unallocated stratum activates the own-rule AUC check in A7's coverage counterfactual, while the same check is inactive at the frozen allocation. [A7 items 2 and 7](../rust_port/round32/amendment_A7.md:26) · [Estimator validation](../../../scripts/round32_p2_estimate.py:498)

## Frozen intent

Plan 7 and lever item 9 permit using less than the published outside ceiling. Lever item 12 allows one pilot. A8 item 3 says a refusal that removes a harmful cell cannot create eligibility. A9 v2 enforces that intent for cells that enter A7's coverage-case set. The pilot check also needs to account for cells that can validate at the frozen allocation. [Plan 7](../rust_port/round32_plan.md:505) · [Lever items 9 and 12](../rust_port/round32/lever_decision.md:75) · [A8 item 3](../rust_port/round32/amendment_A8.md:53)

I reran the original probe and both Sol round-one variants in the estimator. I applied A9 v2 to the returned cell bounds with a floor of 0.363029 win-rate points. The original A8 probe reproduced the eligibility flip. A9 v2 blocked all three flips. The positive control with all-later E_max of 0.900 stayed eligible before and after refusal. [Original probe](../rust_port/round32/facts/p2s2b_cr_sol2/probes.py:276) · [Round-one worlds](round32_A9_sol_r1.md)

| Case | A9 v2 result after refusal |
|---|---|
| Original probe | Ineligible. The adjusted lower endpoint is 0.335. |
| Direction | Ineligible. The adjusted lower endpoint is 0.380. Bank B can range from −0.100 to 0.100 across the subsets. |
| Straddle | Ineligible. The adjusted lower endpoint is 0.385. Bank A's largest upper endpoint is 0.375. |
| Positive control | Eligible. The adjusted lower endpoint is 0.608. |
| Pooled refusal with zero allocation | Eligible. The adjusted lower endpoint rises from 0.335 to 0.510. |

In the fourth world, K1's Small has two allocated clears and eight clears in a zero-allocation stratum. K2 supplies eight pooled Small clears. K1's observed Small support is enough to use the pooled AUC, which has a lower bound of 0.837 before refusal. The own-rule AUC check is inactive at the frozen allocation. Small validates and contributes −0.075. Refusing one K2 clear drops the pooled observed count from ten to nine. Small loses validation. The coverage counterfactual counts ten possible own clears and activates the own-rule AUC check. Its upper bound is 0.308, so Small also misses the coverage-case set. K1 gets Small's full outside credit and loses its negative contribution.

To reproduce, use the original probe's losses and ceiling for K1. Put K1's ten Boss clears in its winner reserve. Use 9, 9, and 8 unit-weight K1 Small clears across copies 1, 2, and 3, with control and treatment clearing two of four draws. Give K2 eight Small clears of weight two with all draws clearing in both arms, and 100 unit-weight Small losses with no draws clearing in either arm. Use a clear cap of 20 and refuse the first K2 Small clear. Keep both loss banks fixed. In this world, the replacement includes Small and restores the 0.335 endpoint. I checked the replacement against all five worlds. The fourth world is synthetic. Its allocation is distinct from the five saturated winner reserves described in the frozen roster. [Fixture builder](../../../tests/test_round32_p2_stage2b.py:274) · [Phase 2 roster](../rust_port/round32/phase2_roster.md:39)

## More conservative reading

Apply the subset checks to the union of A7 coverage cases and unvalidated cells that could validate at the frozen allocation. This preserves A7's reporting rule and covers the loss of previously validated cells in the fourth world. Removing coverage-case E_max from published plausibility has weaker support. A7 defines the published answer using the full outside ceiling. The stricter ceiling alone would leave the fourth world eligible because Small never entered the coverage-case set. With the widened set, the lower endpoint test already implies that the reduced ceiling can close the published upper-endpoint gap. [A7 item 12](../rust_port/round32/amendment_A7.md:172)

## Status

Every synthetic row stayed unresolved. The status branch reads the pass and failure checks independently of direct eligibility. The replacement changes only direct eligibility and its note. [Status branch](../../../scripts/round32_p2_estimate.py:932)

## Replacement text

> 1. **Direct-pilot eligibility over pilot coverage cells** (amends A8 item 3's last bullet).
>
>    - Keep A7 item 12's conditions. Direct eligibility requires usable E, a yes plausibility answer, and an augmented lower endpoint that reaches the floor both before and after subtracting the frozen W bound.
>    - Pilot coverage cells include every A7 item 2 coverage-case cell. Also include any unvalidated cell whose possible pooled support and pooled AUC upper bound meet the pooled gates, and whose allocated own frame contains both labels. For this additional case, apply the own-rule AUC activation test to the frozen allocation under A7 item 7. If it is active, require the own-rule AUC upper bound to reach its gate.
>    - Test the validated cells and every set formed by adding any subset of the pilot coverage cells. Use each added cell's E contribution bounds in each bank at the main conversion. Use the same outside credit and the same frozen W bound for every subset. The three checks below are required.
>    - **Lower endpoint.** Add E's validated-cell lower bound, the sum of min(0, lower contribution) over the pilot coverage cells, and the outside credit. Use bank A for the contribution. Require this endpoint to reach the floor both before and after subtracting the frozen W bound. The outside credit is the published A7 outside ceiling less the sum of E_max over all pilot coverage cells. Subtract after the published ceiling's zero clamp. Keep a negative result. Compute each cell's E_max as 100 × (weighted N / 3,000) × the main conversion.
>    - **Upper endpoint.** E's bank A upper bound plus the sum of max(0, upper contribution) over the pilot coverage cells must be strictly below the floor. Otherwise coverage can leave the need for a horizon pilot unresolved.
>    - **Direction.** For each bank, add the sum of min(0, lower contribution) over the pilot coverage cells to that bank's validated-cell lower bound. Add the sum of max(0, upper contribution) over those cells to that bank's validated-cell upper bound. Each range must have a fixed sign under A7 item 4. The two signs must match. Apply this check at every E level.
>    - With no pilot coverage cells, use the A7 item 12 test.
>    - Keep reported E, W, the published outside-reach ceiling, the published plausibility answer, and status as frozen. When plausibility is yes and an added check fails, name the check and the pilot coverage cells in the row's note.

A9: DISAGREE (items 1)
