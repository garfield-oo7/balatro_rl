# Round 32 amendment A9 v3 FROZEN (25 Nov 2026): outside credit for direct-pilot eligibility

**Status.** FROZEN 25 Nov 2026 after council round 3: Sol AGREE and Opus AGREE (`advisor/round32_A9_{sol,opus}_r3.md`).
- Round 1: both seats DISAGREE (`advisor/round32_A9_{sol,opus}_r1.md`). Both found two further refusal routes (a
  direction mismatch that resolves, and an E that stops straddling the floor). v2 took Opus r1's replacement.
- Round 2: Opus AGREE (`advisor/round32_A9_opus_r2.md`). Sol DISAGREE (`advisor/round32_A9_sol_r2.md`) with a fourth
  route: an unallocated stratum activates the own-rule AUC check in A7's coverage counterfactual while the same check
  is inactive at the frozen allocation. Refusing one clear of another rule can then turn a validated harmful cell into
  an unvalidated cell that is not a coverage case, and v2 drops its negative contribution. v3 adopts Sol r2's
  replacement text verbatim: the checks run over "pilot coverage cells", the A7 coverage cases plus unvalidated cells
  that could validate at the frozen allocation. It is stricter than v2 at every point.
- Round 3: both seats reran every world, before and after one refusal. v3 blocks all six refusal routes, and the
  positive controls stay eligible (0.608). Opus also replaced the refusal with an unfinished unit; v3 blocks that too.

**Freeze clarifications (coordinator, the more conservative reading where Opus r3 named two):**
- "Apply this check at every E level" means both readings: the direction check applies whatever E's value (whether or
  not the rule clears the floor), and at every conversion at which E is reported.
- For the additional pilot coverage cells, the own-rule AUC activation test uses allocated support at the frozen
  allocation (A7 item 7, as the estimator's validation does), not possible support.

A9 answers the AMENDMENT NEEDED item of the Sol stage 2b code review r2 (`advisor/round32_p2s2b_code_review_sol_r2.md`).
It sits below A8 and amends A8 item 3's last bullet, for direct-pilot eligibility only. It changes no status, and no
Phase 2 outcome has been read.

## The case

Probe `pilot_refusal_flip`:
- **Full coverage.** E is 0.275 and the outside-reach ceiling is 0.060. Their sum is 0.335, below the floor, so the
  rule is not eligible.
- **One Small clear refused.** Small becomes a coverage case. A8 item 3 restores Small's negative contribution
  (-0.075) in E's lower endpoint. Because Small has left validated reach, its E_max (0.100) also enters the outside
  ceiling. The augmented lower endpoint is 0.435, and the rule becomes eligible with no favourable evidence.

A8 item 3 states that intent: "A refusal that removes a harmful cell then cannot make a pilot eligible". Its arithmetic
does not achieve it.

## Item

*Source: Sol r2's replacement text, verbatim (`advisor/round32_A9_sol_r2.md`, lines 35-44).*

1. **Direct-pilot eligibility over pilot coverage cells** (amends A8 item 3's last bullet).

   - Keep A7 item 12's conditions. Direct eligibility requires usable E, a yes plausibility answer, and an augmented lower endpoint that reaches the floor both before and after subtracting the frozen W bound.
   - Pilot coverage cells include every A7 item 2 coverage-case cell. Also include any unvalidated cell whose possible pooled support and pooled AUC upper bound meet the pooled gates, and whose allocated own frame contains both labels. For this additional case, apply the own-rule AUC activation test to the frozen allocation under A7 item 7. If it is active, require the own-rule AUC upper bound to reach its gate.
   - Test the validated cells and every set formed by adding any subset of the pilot coverage cells. Use each added cell's E contribution bounds in each bank at the main conversion. Use the same outside credit and the same frozen W bound for every subset. The three checks below are required.
   - **Lower endpoint.** Add E's validated-cell lower bound, the sum of min(0, lower contribution) over the pilot coverage cells, and the outside credit. Use bank A for the contribution. Require this endpoint to reach the floor both before and after subtracting the frozen W bound. The outside credit is the published A7 outside ceiling less the sum of E_max over all pilot coverage cells. Subtract after the published ceiling's zero clamp. Keep a negative result. Compute each cell's E_max as 100 × (weighted N / 3,000) × the main conversion.
   - **Upper endpoint.** E's bank A upper bound plus the sum of max(0, upper contribution) over the pilot coverage cells must be strictly below the floor. Otherwise coverage can leave the need for a horizon pilot unresolved.
   - **Direction.** For each bank, add the sum of min(0, lower contribution) over the pilot coverage cells to that bank's validated-cell lower bound. Add the sum of max(0, upper contribution) over those cells to that bank's validated-cell upper bound. Each range must have a fixed sign under A7 item 4. The two signs must match. Apply this check at every E level.
   - With no pilot coverage cells, use the A7 item 12 test.
   - Keep reported E, W, the published outside-reach ceiling, the published plausibility answer, and status as frozen. When plausibility is yes and an added check fails, name the check and the pilot coverage cells in the row's note.
   - This makes eligibility harder and never easier. It changes no status.
