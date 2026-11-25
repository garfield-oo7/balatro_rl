# Round 32 amendment A9, council round 1, Sol seat

## Item 1. DISAGREE

A9 correctly removes the extra outside credit in the recorded probe. I reproduced the A8 flip. With A9, the refused row gets 0.350 − 0.075 + (0.160 − 0.100) = 0.335. That is below the 0.363029 floor. [Probe](/home/lostcase/.t3/worktrees/balatro_rl/round32/notes/decisions/rust_port/round32/facts/p2s2b_cr_sol2/probes.py:275)

A9 still lets the same refusal create eligibility through other A7 checks. I ran two synthetic variants with the estimator, then applied A9's arithmetic to its output. Both refuse one Small clear. Small moves from validated to a coverage case. All loss draws and W stay fixed.

| Variant | Before refusal | After refusal under A9 |
|---|---|---|
| Direction | Bank A is 0.050 and bank B is −0.100. E is unusable. | Both banks are 0.100. The adjusted lower endpoint is 0.380. Eligible. |
| E straddles the floor | E spans [0.325, 0.375]. A7 leaves plausibility unresolved. | E is 0.350. The adjusted lower endpoint is 0.385. Eligible. |

The direction variant uses 12 Boss losses with a +1/4 change in both banks. It uses 12 Small losses of weight two with changes of −1/4 and −1 in banks A and B. The outside ceiling starts at 0.330. The straddle variant keeps the original Boss and replaces Small's losses with 11 neutral losses of weight one and one unfinished loss of weight three. Its outside ceiling starts at 0.060.

**Frozen intent.** Plan 7 and lever item 9 require usable E for direct eligibility. A7 item 12 also requires a plausible horizon gap. A8 item 3 says a refusal that removes a harmful cell cannot create eligibility. Check usability and the gap over the same subsets that A8 item 1 uses. Adding Small back exposes the original blocker in each variant. [Plan 7](/home/lostcase/.t3/worktrees/balatro_rl/round32/notes/decisions/rust_port/round32_plan.md:505) · [Lever items 9 and 12](/home/lostcase/.t3/worktrees/balatro_rl/round32/notes/decisions/rust_port/round32/lever_decision.md:75) · [A7 item 12](/home/lostcase/.t3/worktrees/balatro_rl/round32/notes/decisions/rust_port/round32/amendment_A7.md:172) · [A8](/home/lostcase/.t3/worktrees/balatro_rl/round32/notes/decisions/rust_port/round32/amendment_A8.md:24)

**More conservative reading.** The subset check follows A8's refusal rule. Excluding coverage-case E_max from published plausibility has weaker support. A7 defines that answer using the full outside ceiling and gives it no authority to spend a pilot by itself. The reduced ceiling would also leave both variants plausible after refusal. [A7 item 12](/home/lostcase/.t3/worktrees/balatro_rl/round32/notes/decisions/rust_port/round32/amendment_A7.md:172) · [One-pilot limit](/home/lostcase/.t3/worktrees/balatro_rl/round32/notes/decisions/rust_port/round32/lever_decision.md:106)

**Status.** Neither wording changes passes, failed, or unresolved. Both variants remain unresolved. The change can remove direct-pilot eligibility. I checked the status branch and verified the replacement against all three synthetic cases. [Estimator status branch](/home/lostcase/.t3/worktrees/balatro_rl/round32/scripts/round32_p2_estimate.py:932)

## Replacement text

> 1. **Direct-pilot eligibility under incomplete coverage** (amends A8 item 3's last bullet).
>    - Keep the A7 item 12 eligibility requirements. For direct eligibility, also check every set formed by adding any subset of the coverage-case cells to the validated cells. Include the empty subset. Use each added cell's E contribution bounds at the main conversion. Each set must have usable E under A7 item 4, and its bank A E upper bound must be below the floor.
>    - Use the same outside credit for all these sets. It is the published outside-reach ceiling less the sum of the coverage-case cells' E_max at the main conversion.
>    - The augmented lower endpoint is E's validated-cell lower bound plus the sum of min(0, lower contribution) over the coverage-case cells, plus that outside credit. Require this endpoint to reach the floor. Apply A7 item 12's frozen W test to the same endpoint.
>    - Keep reported E, the published outside-reach ceiling, the published plausibility answer, and the status as already frozen.

A9: DISAGREE (items 1)
