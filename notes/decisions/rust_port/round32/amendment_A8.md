# Round 32 amendment A8 v1 DRAFT (25 Nov 2026): coverage-case cells in the pass rule, and the failure veto

**Status.** DRAFT for the Sol + Opus council. There are at most 3 rounds; if the seats still disagree after that, the
more conservative text is adopted. A8 answers the two AMENDMENT NEEDED items from the Sol code review of stage 2b
(`advisor/round32_p2s2b_code_review_sol_r1.md`). It sits below A7 and amends A7 items 2 and 18 and stage 2b build call
9. No Phase 2 run has started, and no Phase 2 outcome has been read.

## The two cases

**Case 1, probe `validation_drop_pass`.** With full coverage both cells of K1 validate:
- the Ante 8 Boss contributes +0.400;
- Ante 8 Small contributes -0.075.

E = 0.325, so K1 is unresolved. Now one Small clear unit is refused. Pooled clear support falls from 10 to 9, Small
becomes unvalidated, and its negative contribution leaves E. Both banks now give 0.400, and K1 passes.

The refusal added no favourable outcome. It removed a harmful cell. A7 item 18 holds the validated set fixed, and build
call 9 lets a cell that coverage could validate change only the reason. Together they allow this. That conflicts with
plan 7: "A rule stays unresolved ... when that unknown mass can change a gate".

**Case 2, the failure veto.** A rule's all-later E_max upper bound is below the floor, so it would fail. But an
unvalidated cell is a coverage case (A7 item 2) only through units in a zero-allocation stratum, which this Phase 2
can never score. The build uses the coverage-case flag to veto the failure, and that keeps the rule unresolved. A7
item 2 says the coverage-case counterfactual "changes reasons only". Opus r3 read it as an explanation only.

## Items

1. **Pass rule over coverage cases** (amends A7 items 2 and 18, and build call 9 for the pass check only).
   - A coverage-case cell is defined as in A7 item 2.
   - A rule passes only if every pass check holds for the validated cells and also for every set formed by adding any
     subset of its coverage-case cells. Each added cell enters with its own E contribution bounds, and W is unchanged.
     The checks are E at least the floor, E minus W at least the floor, and direction.
   - For E and E minus W this reduces to a single worst case: the lower bound over the validated cells, plus the sum
     of min(0, lower contribution) over the coverage-case cells.
   - For direction, every such set must give a fixed and matching sign in both banks under A7 item 4.
   - If a check fails only through coverage-case cells, the rule is unresolved, with the coverage reason of A7 item 2.
     The detail names the cells.
   - This makes a pass harder and never easier. Reasons and readouts otherwise stay as A7 says.
2. **Failure veto** (clarifies A7 items 1 and 2, and build call 10).
   - Sol accepted build call 10 for genuine open checks. When allocated units are refused, unsupported or unfinished
     and a coverage check is open, a below-ceiling row stays unresolved, not failed. The stage 2b E3 fixture with six
     refused clears encodes this, and it stands.
   - The question is a coverage case that only units from a zero-allocation stratum could resolve. This Phase 2 can
     never score those units under the frozen allocation. Reading: such a case does not veto a failure. "Adequate
     coverage" (plan 7) is coverage the frozen allocation can supply, and A7 item 2 says the counterfactual changes
     reasons only. The detail still names the cell.

   **Alternative for the council (more conservative):** any open coverage case, including one that only zero-allocation
   units could resolve, vetoes a failure, and the row stays unresolved with the coverage reason.
