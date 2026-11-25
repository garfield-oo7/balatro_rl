# Round 32 amendment A7 v1 DRAFT (25 Nov 2026): stage 2b readings (estimator, statuses, rule table)

**Status.** DRAFT for the Sol + Opus council (at most 3 rounds; otherwise the more conservative text). It settles the
15 "reading needed" items that the stage 2b tests-only child raised while writing `tests/test_round32_p2_stage2b.py`
(`eed86852a`, 51 tests, red). It touches no stage 1 or 2a behaviour and reads no Phase 2 outcome. No Phase 2 run has
started.

**Precedence.** A7 sits below A6, A5, A4 and A3, and above plan v4. Where a reading below repeats frozen text, the
frozen text governs.

**Inputs the readings assume.** Per allocated work unit, the dispatcher stores each bank and draw's pair record: the
per-cell reach-and-clear for each arm, the disposition with reason, the flags, and the exit cash. Phase 1 supplies the
frames, the conversion table (`round32_rules.conversion_table`), the census weights and the winner ledger.

## Items

1. **Status reasons when several apply** (plan 7 "Report the specific reason").
   - List every applicable reason in this fixed order: reconstruction gap, incomplete coverage, unvalidated horizon,
     direction mismatch, Phase 2 effect below the floor, P32 cannot value cash after the qualifying visit, winner
     risk, recurrence.
   - The first listed reason is the primary reason.
   - "Winner risk" applies only when E's lower bound is at least the floor and E - W is below it. When E itself is
     below the floor, the reason is the effect reason, not winner risk.
2. **Which word for missing mass** (plan 7 "incomplete coverage" or "reconstruction gap").
   - "Reconstruction gap" applies when the mass from reconstruction-gap refusals alone (dispatcher `prepare` and the
     checker) can change a gate.
   - "Incomplete coverage" applies when the remaining missing, unsupported, refused or unallocated mass can change a
     gate.
   - When both can, list both.
3. **The point estimate while mass is missing** (6.5 "allocated sample as the denominator").
   - Gates use the bounds only. A gate resolves when the lower and upper bounds agree; otherwise it is unresolved.
   - The point estimate reported beside the bounds is the weighted mean over scored draws only, labelled
     "scored-only". It decides nothing.
4. **E unavailable.**
   - E is unavailable when the rule has no validated cell.
   - A direction mismatch (bank B's sign differs from bank A's, including bank B at exactly 0, per A4 item 10) makes E
     "not usable". It is treated as unavailable for the status, with reason "direction mismatch".
   - Where E is unavailable, the row publishes the ceiling, the W bound and the outside-reach answer (item 12).
5. **K12 and the cash vouchers of K11** (plan 6.3).
   - When E's upper bound is below the floor, the reason is "P32 cannot value cash after the qualifying visit". This
     applies to K12, and to K11 at a Seed Money, Reroll Surplus, Clearance Sale or Overstock first action.
   - K11 is reported per voucher key. The voucher key comes from the qualifying point's candidate in the pair record.
   - For other rules the reason is "Phase 2 effect below the floor".
6. **Recurrence** (plan 4.1, 7). Phase 2 scores only the first actionable decision, so recurrence is never a Phase 2
   reason. A row carries "recurrence" only where its Phase 1 status already gave that reason, and the reason is
   copied unchanged.
7. **Partly missing units.**
   - In AUC, a unit's control score is the share of its scored bank A control draws that clear the target. A unit with
     no scored bank A control draw is a missing comparison, with concordance in [0, 1].
   - In W, a winner has a usable estimate only when all of its bank A draws at the Ante 8 Boss are scored and that
     cell is validated (A4 item 4). Any other winner counts as a full loss in the bound. The scored-only W uses
     whatever draws were scored.
   - The harm point value uses scored draws, with bounds as A4 item 10 writes them.
8. **The bootstrap deal union** (A4 item 10). For each statistic, the union of distinct deals is taken over the units
   and winner ledgers that statistic uses:
   - per rule for that rule's E, W and harm;
   - across the contributing rule frames for a pooled cell AUC.
9. **`refused_recorded` and the refused and unknown weight** (A4 item 1, A6 item 6).
   - The count is per rule, in pairs, over both banks, and reported per bank. The two kinds are shown separately: the
     A4 item 1 skip, and the treatment's refusal of a recorded RR78 decision.
   - The "allocation-adjusted weight" of a count is its draw weight times the unit's design weight over its inclusion
     probability, summed.
   - "Refused and unknown weight" in the table is the design-weighted mass, in census-weight units, that enters E's
     bounds as unknown: missing, unsupported, refused and unallocated. It is reported beside the share of the rule's
     total mass.
10. **The floor.** `round32_rules.FLOOR` = 0.363029, the value plan 7 writes in brackets. It is the more conservative
    of the two numbers, and the comparisons are `>=`.
11. **Table columns** (plan 8).
    - The cash difference is the design-weighted mean over scored bank A pairs of the treatment's exit cash minus the
      control's, at the qualifying exit.
    - The face-down share (A4 item 2) and the Mr. Bones save count (A4 item 3) are columns, per arm.
    - "Pilot cost" is an inferred estimate, labelled as one, of the active Mac hours for a 900-game spent-deal paired
      pilot of that rule. It is built from Round 32's measured active seconds per work unit for the rule (from the
      run ledger) and the rule's qualifying-game rate per 900 games from Phase 1. It enters no gate.
    - The five non-roster classes (K3, K6, K8, K10, K13) and the mid and early rows get rows that carry their Phase 1
      status and reason unchanged.
12. **The outside-reach check** (plan 7, the direct-pilot eligibility).
    - With a usable E, a pilot on horizon grounds is eligible only when E's upper bound plus the E_max ceiling from
      outside validated reach is at least the floor, while E's lower bound is below it. The winner-risk check still
      applies, reported separately.
    - With E unavailable, "could plausibly close the gap" is yes when E_max within validated reach plus the
      outside-reach ceiling is at least the floor.
13. **Interface choices** (the test header binds them):
    - `table()` writes files only when it is given paths;
    - the status word is "passes";
    - the AUC control score is defined as in item 7;
    - `estimate` takes the Phase 1 rows as given and does not re-check the Phase 1 gate.
14. **Input checks.**
    - The loader, not `estimate`, checks the Phase 1 result digest against the roster.
    - `estimate` refuses an output that has no exit marker.
    - An exit marker recording a cap stop is accepted, with the unfinished units missing (6.5).
15. **The denominator.** The stratum denominator is the allocated count of work-unit draws (6.5 "the allocated
    sample"). Missing draws stay in it at their prespecified weight.
