# Round 32 amendment A9, council round 3, Sol seat

## Item 1. AGREE

A9 v3 blocks every reproduced refusal flip and preserves eligibility in the positive control. In the fourth world, Small loses validation and still falls outside A7's coverage cases. The new fixed-allocation test includes Small as a pilot coverage cell, so eligibility accounts for both its negative contribution and its share of the outside ceiling. [A9 item 1](../rust_port/round32/amendment_A9.md#item) · [Round 2 finding](round32_A9_sol_r2.md)

## Synthetic reruns

I ran the round 1 and 2 worlds through the estimator at `cb7d4c15d` and evaluated the draft against the returned bounds. I also enumerated the subsets in each fixture to check the endpoint formulas. The standalone probe reproduced its expected failure under the current A8 code. The floor was 0.363029 win-rate points and the frozen W bound was zero in each row. [Standalone probe](../rust_port/round32/facts/p2s2b_cr_sol2/probes.py#L275) · [Rerun script](../../../jobs/a9_sol_r3/check.py) · [Rerun output](../../../jobs/a9_sol_r3/check.txt)

| World | v3 before refusal | v3 after refusal | Deciding value after refusal |
|---|---|---|---|
| Original probe | Ineligible | Ineligible | Adjusted lower endpoint 0.335 |
| Positive control | Eligible | Eligible | Adjusted lower endpoint 0.608 |
| Opus direction | Ineligible | Ineligible | Bank B range [−0.042, 0.058] |
| Sol direction | Ineligible | Ineligible | Bank B range [−0.100, 0.100] |
| Opus straddle | Ineligible | Ineligible | Largest bank A upper endpoint 0.375 |
| Sol straddle, both ceiling inputs | Ineligible | Ineligible | Largest bank A upper endpoint 0.375 |
| Pooled refusal with zero allocation | Ineligible | Ineligible | Adjusted lower endpoint 0.335 |

The original probe still counts the refused clear in possible support. Observed Small clears fall from ten to nine, while possible support stays at ten. In the fourth world, observed pooled clears also fall from ten to nine. Small's own allocated clear count stays at two, so its own AUC gate is inactive at the frozen allocation. A7's coverage counterfactual counts ten possible own clears, activating the own gate. The own upper bound is 0.308 and Small misses A7's case test. Under v2 the adjusted lower endpoint therefore rises from 0.335 to 0.510. Under v3, Small meets the additional test and its E_max of 0.100 leaves the outside credit. Its contribution of −0.075 returns to the lower endpoint, which stays at 0.335. [Estimator validation](../../../scripts/round32_p2_estimate.py#L498) · [A7 items 2 and 7](../rust_port/round32/amendment_A7.md#2-which-unknown-mass-gives-each-coverage-reason)

The two Sol straddle runs use the ceiling inputs from the previous seats' fixtures. Their adjusted lower endpoints are 0.385 and 0.368. Both clear the lower check and both fail the upper check, which isolates the straddle condition. [Sol round 1](round32_A9_sol_r1.md) · [Opus round 2](round32_A9_opus_r2.md)

## Frozen intent

Plan 7 and lever item 9 allow credit up to the published outside ceiling and keep the winner-risk check. Lever item 12 allows one pilot. A8 item 3 says a refusal that removes a harmful cell cannot create eligibility. v3 accounts for the cells that can lose validation at the frozen allocation, including Small in the fourth world. The subset checks also preserve the A7 rules for a straddling E and for bank direction. [Plan 7](../rust_port/round32_plan.md#7-gates-and-statuses-item-9) · [Lever items 9 and 12](../rust_port/round32/lever_decision.md) · [A8 item 3](../rust_port/round32/amendment_A8.md#items) · [A7 item 12](../rust_port/round32/amendment_A7.md#12-the-outside-reach-check)

At fixed allocation, a refusal can only lower observed support and widen the AUC bounds. The contributing frames and pair weights stay fixed. Any previously validated cell that loses validation still has both allocated labels, possible pooled support, and sufficient AUC upper bounds for the gates active before refusal. It therefore enters the pilot coverage set. Cells already in that set still meet its possible-support and upper-bound tests. The lower endpoint can only fall, the upper endpoint can only rise, and each bank's direction range contains its old range. The outside credit can only fall or stay fixed because each lost validated cell adds its fixed E_max to the subtraction, while the ceiling's zero clamp allows at most that much increase. W can only rise or stay fixed because loss of a usable winner estimate incurs the full charge. [AUC bounds and validation](../../../scripts/round32_p2_estimate.py#L338) · [Validated ceiling and direction](../../../scripts/round32_p2_estimate.py#L601) · [Winner charges](../../../scripts/round32_p2_estimate.py#L623) · [Outside ceiling](../../../scripts/round32_p2_estimate.py#L840)

## Published plausibility

Removing pilot coverage cells' E_max from the published plausibility answer would change the report without further restricting eligibility. A7 defines that answer using the full published ceiling. Whenever v3's lower test passes, the validated E upper bound plus the reduced outside credit already reaches the floor. It is at least as large as the adjusted lower endpoint, which includes only nonpositive coverage contributions. The upper check also requires the validated E upper bound to be below the floor. I found no equally supported stricter reading that further restricts eligibility. [A7 item 12](../rust_port/round32/amendment_A7.md#12-the-outside-reach-check) · [A9 item 1](../rust_port/round32/amendment_A9.md#item)

## Status

Every synthetic K1 row retained `unresolved`. The estimator's status branch uses the existing pass and failure checks independently of direct eligibility. v3 adds its cell set and checks to the pilot decision and its note only. [Estimator status branch](../../../scripts/round32_p2_estimate.py#L932)

A9: AGREE
