# Code review brief r2: Round 32 Phase 2 build stage 2b, with the 2a-2b integration (fresh Sol)

The goal, verdict format and limits are unchanged from round 1 (`round32/p2_stage2b_review_brief.md`). Round 1 found
FIX on all three stages: `notes/decisions/advisor/round32_p2s2b_code_review_sol_r1.md`, probes in
`facts/p2s2b_cr_sol1/probes.py`.

## What changed since round 1

- **Amendment A8 v2 is FROZEN** (`round32/amendment_A8.md`). It answers your two AMENDMENT NEEDED items:
  - item 1: the pass rule over coverage-case cells;
  - item 2: any open coverage case vetoes a failure;
  - item 3: freeze clarifications, and direct-pilot eligibility on the same worst case. This was added at the freeze as
    the more conservative reading. Check it.
- **Red tests.** Tests-only children wrote them first:
  - `tests/test_round32_p2_stage2b_r1.py`: 24 tests;
  - `tests/test_round32_p2_stage2b_a8.py`: 10 tests.
- **Coordinator rulings:** `round32/p2_stage2b_r1_fix_brief.md`, with 10 r1 readings and the A8 test readings.
- **The fix.** A fix child made the tests green at `e76e126d7` and added `tests/test_round32_p2_stage2b_r1_extra.py`.
  Its report is the section "r1 fixes" of `round32/p2_stage2b_build_report.md`, with calls 30-39.
- **Stage 2a is FROZEN** at code commit `cbbffa198`. See the campaign-log freeze row of 25 Nov 2026 and the section "r3
  fixes" of `round32/p2_stage2a_build_report.md`.
  - The portable validators `round32_p2_dispatch.validate_unit` and `round32_p2_dlog.verify_receipt` are now strict
    about receipt provenance.
  - The loader fixtures were updated to carry it: setup-only edits under stage 2a rulings, listed in that report.
  - Every stage 2b and loader test passes at `cbbffa198`, 175 of 175.

Review head: `d5362f978` (2b code `e76e126d7`, with the 2a fixture edits on top).

## Rule on these

1. **Each round 1 finding (E1-E6, T1, L1-L6), closed as a property.** Try new members. Rerun your round 1 probes
   unchanged, and report each result. That includes `validation_drop_pass` under A8.
2. **A8 as implemented.** Check items 1-3: the worst case, the reason masses, the veto and pilot eligibility.
3. **The 10 new judgment calls, 30-39.** Rule on each.
4. **The 2a-2b integration.** Can the loader validate the artifacts that the frozen stage 2a produces? This covers the
   gzip units, the binding, the D log with its receipt, charge and cap-search record, the exit marker and the
   inventory. Check that the loader validates them offline, on another machine, with no current-host or live-ledger
   reads.
5. **Stage 2a residual calls the loader should cover:**
   - 2a call 1: the largest-cap proof rides in the D log. Should the loader recheck maximality with `choose_D` against
     the frozen Phase 1 frames and the receipt? If yes, name a probe.
   - 2a call 2: the portable check does not check the manifest and settings binding. Should the loader check it? If
     yes, name a probe.
6. **The two open items from the 2b fix:**
   - the second sentence of stage 2b ruling 3, the ledger snapshot recheck. Stage 2a ruling 3 now adds a charge-row
     and ledger-total check; is it enough?
   - the untested shrink route through `prepared_path`.
7. **Freeze.** Is stage 2b fit to freeze before any Phase 2 outcome is read?

**Pre-declared route.** This is round 2 of 3. A FIX goes to a tests-only child, then a fix child. After round 3, only
fixes with a named probe are applied. Judgment goes to the Sol + Opus council.

**Limits.** As in round 1. Put `--basetemp` under `jobs/p2s2b_cr_sol2/`, never under `notes/`.

**Output.** Write `notes/decisions/advisor/round32_p2s2b_code_review_sol_r2.md`. Put probes, as scripts and outputs
only, under `notes/decisions/rust_port/round32/facts/p2s2b_cr_sol2/`. End with one verdict line per stage.
