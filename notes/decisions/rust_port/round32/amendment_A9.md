# Round 32 amendment A9 v2 DRAFT (25 Nov 2026): outside credit for direct-pilot eligibility

**Status.** DRAFT v2 for council round 2. In round 1 both seats returned DISAGREE (`advisor/round32_A9_{sol,opus}_r1.md`). Each found the same two further refusal routes: a direction mismatch that resolves, and an E that stops straddling the floor. Each gave a replacement text, and the two are compatible. For the Sol + Opus council. At most 3 rounds; after that, the more conservative text is adopted. A9
answers the AMENDMENT NEEDED item of the Sol stage 2b code review r2 (`advisor/round32_p2s2b_code_review_sol_r2.md`).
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

*Source: Opus r1's replacement. It states Sol r1's replacement in full: every subset has usable E, a bank A upper bound below the floor, and one outside credit, and it adds the clamp order and the E_max formula. Where the two differ, the Opus text is the stricter, since its lower check counts a positive lower contribution as zero.*

1. **Direct-pilot eligibility over coverage cases** (amends A8 item 3's last bullet).
   - A7 item 12's direct test keeps all its conditions: usable E, a yes plausibility answer, and the augmented lower
     endpoint at least the floor, also after the frozen W bound is subtracted. This item adds conditions and removes
     none.
   - The test must hold for the validated cells and for every set formed by adding any subset of the coverage-case
     cells. Each added cell enters with its own E contribution bounds in each bank, at the main conversion, and its
     E_max leaves the outside credit. W is unchanged. This gives three checks, all required.
   - **Lower endpoint.** E's lower bound, plus the sum of min(0, lower contribution) over the coverage-case cells,
     plus the outside ceiling, minus the sum of the coverage-case cells' E_max, is at least the floor. The same
     endpoint minus the frozen W bound is also at least the floor (A7 item 12). The outside ceiling is A7 item 12's,
     clamped at zero as published. The subtraction comes after that clamp and is not clamped again. A cell's E_max is
     computed as the validated E_max terms are: 100 x (weighted N / 3,000) x the main conversion. This check is
     stricter than the subset worst case, because it counts a positive lower contribution as zero.
   - **Upper endpoint.** E's upper bound, plus the sum of max(0, upper contribution) over the coverage-case cells, is
     below the floor. Otherwise E could reach the floor once coverage resolves, and A7 item 12's straddle line
     applies: coverage leaves the need for a horizon pilot unresolved.
   - **Direction.** In each bank, the range runs from E's lower bound plus the sum of min(0, lower contribution) over
     the coverage-case cells, to E's upper bound plus the sum of max(0, upper contribution) over them. Each bank's
     range has a fixed sign, and the two banks' signs are equal (A7 item 4). This is A8 item 1's direction check. It
     applies whether or not the rule clears the E floor.
   - With no coverage-case cells, these checks equal A7 item 12's test.
   - The published outside-reach ceiling and the plausibility answer are unchanged. They keep A7 item 12 and A8 item 3
     as written. When the plausibility answer is yes but one of these checks fails, the row's note names the check
     and the coverage-case cells.
   - This makes eligibility harder and never easier. It changes no status.
