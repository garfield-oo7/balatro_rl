# Round 32 amendment A9 v1 DRAFT (25 Nov 2026): outside credit for direct-pilot eligibility

**Status.** DRAFT for the Sol + Opus council. At most 3 rounds; after that, the more conservative text is adopted. A9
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

1. **Outside credit for direct eligibility** (amends A8 item 3's last bullet).
   - The outside credit used for direct-pilot eligibility excludes the E_max of every coverage-case cell. A
     coverage-case cell enters eligibility only through its own lower contribution, as A8 item 3 already says.
   - The eligibility test is: E's lower bound, plus the sum of min(0, lower contribution) over the coverage-case
     cells, plus the outside ceiling less the coverage-case cells' E_max, is at least the floor.
   - The same augmented endpoint takes the frozen W test (A7 item 12).
   - The published outside-reach ceiling and the plausibility answer are unchanged. They keep A7 item 12 and A8 item 3
     as written.
   - This makes eligibility harder and never easier. It changes no status.
