# Round 32 amendment A8, council round 1: Opus seat

Seat: Opus 5.5 (high). Read-only. I ran one synthetic probe on 2 cores. I opened neither `runs/round32_phase1/` nor
`runs/round32_phase2/`, and computed no Phase 2 score.

**Read:** `round32/amendment_A8.md` (v1 draft); the Sol stage 2b review
(`advisor/round32_p2s2b_code_review_sol_r1.md`), its two AMENDMENT NEEDED items and its rulings on calls 9, 10 and 14;
the probe `validation_drop_pass`; A7 items 1, 2, 4, 7, 10, 12, 18 and 19; `advisor/round32_A7_{sol,opus}_r{2,3}.md`
(round 1 was superseded by them); plan v4
sections 6.4, 6.5 and 7; build report calls 9, 10 and 14; the E3 and E6 tests in `tests/test_round32_p2_stage2b.py`;
the roster (`round32/phase2_roster.md`) and the Phase 1 table (`round32/results/phase1_table_v2.tsv`).

## Facts checked

1. **The probe reproduces.** `probes.py validation_drop_pass` fails on the current code. With full coverage, E is
   0.325 (lower = upper = 0.325), and K1 is unresolved. With one Small clear refused, E is 0.400 and K1 passes. Under
   item 1 the worst case is 0.400 + (-0.075) = 0.325, below the floor, so K1 stays unresolved. Item 1 fixes the case.
2. **No roster row can fail.** The late rows of K1, K2, K4, K5, K7, K9, K11 and K12 have `emax_all_upper` from 0.4011
   (K12) to 9.84. The floor is 0.363029. A7 item 10 needs an upper bound strictly below the floor for a failure. So
   item 2 cannot change any real status in this Phase 2. It governs the code and the synthetic fixtures only.
3. **E cannot exceed all-later E_max.** E sums over validated cells within reach, with each change at most +1 and
   zero-allocation strata at +1. All-later E_max sums the same cells and more, at an effect of 1, with the same main
   conversion. So when all-later E_max's upper bound is below the floor, no completion of any kind can make the rule
   pass. Item 2 moves a row only between failed and unresolved. It never touches a pass.
4. **Five roster rules have zero-allocation coverage cases.** K2, K4, K5, K7 and K11 have no ordinary clear slots
   (roster). Their non-Boss cells have clear frames with zero allocation. A7 item 2 includes zero-allocation evidence
   in the coverage-case counterfactual, and Sol accepted that as build call 14. So those cells can be coverage cases.
   I did not check each cell's labels and possible support. At the full caps their loss strata are all allocated (Sol,
   Phase 1 r2), so their lower contributions come from scored draws, with missing draws at -1.
5. **W held fixed is the conservative choice.** By A7 item 7 a winner is charged at its full census weight unless its
   Ante 8 Boss cell validates and its pairs are scored. A usable charge is weight times max(0, -change), which is at
   most the full weight. Validating more cells can only lower W. Keeping the frozen W in the worst case cannot make a
   pass easier.

## Item 1. Pass rule over coverage cases: DISAGREE (one bullet)

- **Faithful.** Yes. Plan 7 says refused, unsupported, missing and unallocated mass "is never dropped", and a rule
  "stays unresolved ... when that unknown mass can change a gate". In the probe, completing the refused clear
  validates Small and drops E to 0.325, so that unknown mass changes the E floor gate. Plan 6.4 still fixes E on the
  validated cells, and item 1 keeps that. It adds a pass condition and leaves E's reported bounds alone. The reduction
  is correct. Each cell adds its contribution to E. So the worst subset is the one that adds every negative lower
  contribution. For direction, a pass already needs a positive bank A sign. The check then reduces to the worst-case
  lower bound in each bank being strictly above zero. A currently validated cell cannot lose validation when
  allocated units complete, because A7 item 7 already requires the own-AUC and pooled lower bounds to hold. So the
  subsets cover every completion of allocated units.
- **More conservative reading.** Build call 9's other reading: any coverage-case cell blocks a pass, whatever its sign.
  Plan 7 does not support it equally. A cell whose lower contribution is at least zero cannot move any pass check, so
  its unknown mass "can change a gate" in no way. That reading would also stop K2, K4, K5, K7 and K11 from ever
  passing.

  A second candidate: zero-allocation units could, counterfactually, bring a validated cell to the 10-per-label
  support that activates its own AUC, and so un-validate it. Removing such a cell could lower E. The frozen text does
  not support this equally. A7 item 7 limits activation to "missing allocated units", and A7 item 19 and Sol A7 r2 and
  r3 say zero-allocation mass "does not activate the own-AUC check". Item 1 as drafted is the tightest reading the text
  supports.
- **Status change.** Yes, from passes to unresolved only. It acts in two ways:
  - Refused, unsupported or unfinished allocated units, as in the probe.
  - The zero-allocation coverage cases of fact 4. For K2, K4, K5, K7 and K11, any negative lower contribution in a
    non-Boss cell now counts against a pass. Before A8 those rules could pass on the Ante 8 Boss alone. This is what
    plan 7's "unallocated mass is never dropped" asks for. I do not size the effect, since that needs a Phase 2 score.
  The draft does not state this second effect. The amendment should state it, so the owner is not surprised later.
- **The gap.** "with the coverage reason of A7 item 2" does not say which unknown mass picks "reconstruction gap" or
  "incomplete coverage" here. A7 item 2's E floor bullet covers only positive contributions closing a gap from below.
  This case runs the other way. Without a rule, the builder makes another judgment call. In the probe the answer is
  "reconstruction gap". For the five rules it would be "incomplete coverage". The fix changes reasons and details
  only, and adds no field.

**Replacement text** for the bullet "If a check fails only through coverage-case cells, the rule is unresolved, with
the coverage reason of A7 item 2. The detail names the cells.":

> - If a check fails only through coverage-case cells, the rule is unresolved. Take the first such check in A7 item
>   2's order (the E floor, E minus the frozen W bound, then direction). Its mass is the unknown AUC mass of the
>   coverage-case cells whose lower contribution is negative in that check, plus the unknown loss mass of every cell
>   in that worst case: bank A for E and E minus W, and the bank whose sign is not fixed for direction. Zero-allocation
>   units count as "incomplete coverage". Use A7 item 2's weighting, larger-mass-first order and tie rule, and count
>   each draw once. The detail names those cells. This mass rule changes reasons and details only.

Add one sentence after the last bullet:

> - On the frozen roster this can apply to the non-Boss cells of K2, K4, K5, K7 and K11, which can be coverage cases
>   through their zero-allocation clear frames (A7 item 2, build call 14). Item 1 counts zero-allocation coverage cases
>   whatever item 2 decides.

## Item 2. Failure veto: DISAGREE (adopt the alternative)

- **Faithful.** The draft's first bullet (genuine open checks veto, E3 six-refusal fixture stands) is faithful. Its
  reading for zero-allocation cases rests on "adequate coverage is coverage the frozen allocation can supply". That is
  a defensible reading. Its best support is fact 3: when the ceiling is below the floor, no completion, allocated or
  not, can lift the row to a pass, so the unknown mass cannot change that outcome. The same fact also applies to
  refused allocated units, which Sol's accepted call 10 and the E3 fixture still let veto a failure. Plan 7 also says
  "unallocated mass is never dropped". So both readings are supported, and neither is forced.
- **More conservative reading.** Yes, the alternative. Both readings are supported, and on a split the route adopts
  the more conservative text anyway. Three further reasons favour it:
  - **Consistency with item 1.** Item 1 counts zero-allocation coverage cases as unknown mass that can change a gate.
    The draft's ground for item 2, carried over, would exempt them from item 1 too, and so weaken the pass rule for
    five roster rules. One rule for both items avoids that.
  - **No code change.** The A8 draft says the build already vetoes on the coverage-case flag (call 10). The
    alternative keeps that. The draft needs new logic to tell allocated from zero-allocation causes, and new tests.
  - **No real status at stake.** By fact 2, no roster row can fail, so the choice costs nothing on this Phase 2.
- **Status change.** Only on synthetic rows, and only from failed to unresolved. By fact 3 neither reading touches a
  pass.

**Replacement text** for item 2's second bullet and the alternative paragraph:

> - The question is a coverage case that only units from a zero-allocation stratum could resolve. Reading: any open
>   coverage case vetoes a failure, including one that only zero-allocation units could resolve. The row stays
>   unresolved with the coverage reason of A7 item 2, and the detail names the cell. Plan 7 never drops unallocated
>   mass, and item 1 counts the same cases, so both items use one definition. On the frozen roster no row can fail,
>   since every all-later E_max upper bound is at least 0.4011, above the floor. The reading governs the code and the
>   synthetic fixtures only.

## Notes for the build (not blocking)

- An existing "passes" fixture, such as `base_world` in `tests/test_round32_p2_stage2b.py`, would flip to unresolved
  under item 1 if it has a coverage-case cell with a negative lower contribution. Check each "passes" assertion
  against item 1 before editing, and record any flip as an item 1 consequence rather than weakening the assertion.
- Item 12's pilot eligibility is unchanged. A rule blocked only by item 1 has E's upper bound at or above the floor,
  so its horizon plausibility answer is already no.

A8: DISAGREE (items 1, 2)
