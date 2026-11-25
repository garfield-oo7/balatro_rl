# Code review brief r3 (the last): Round 32 Phase 2 build stage 2b (fresh Sol)

The goal, verdict format and limits are unchanged from rounds 1 and 2 (`round32/p2_stage2b_review_brief.md`,
`round32/p2_stage2b_review_brief_r2.md`). Round 2 found FIX: `notes/decisions/advisor/round32_p2s2b_code_review_sol_r2.md`,
probes in `facts/p2s2b_cr_sol2/`. Your verdict decides whether stage 2b freezes before any Phase 2 outcome is read.
No Phase 2 outcome has been read. The Phase 2 units are prepared on both hosts; no timing or scoring game has run.

## What changed since round 2

- **r2 fixes.** Red tests first (`tests/test_round32_p2_stage2b_r2.py`, 12 tests, `40c8fcc76`, `61ec3250e`), rulings in
  `round32/p2_stage2b_r2_fix_brief.md`, fix at `8a5a9e14b`. Report: section "r2 fixes" of
  `round32/p2_stage2b_build_report.md`, calls 40-47.
- **Amendment A9 v3 FROZEN** (`round32/amendment_A9.md`): your AMENDMENT NEEDED item from round 2, after three council
  rounds (`advisor/round32_A9_{sol,opus}_r{1,2,3}.md`), with two freeze clarifications. Red tests
  `tests/test_round32_p2_stage2b_a9.py` (57: 14 red, 43 guards; `c6b1316c1`, `4aa4f85f5`), rulings in
  `round32/p2_stage2b_a9_fix_brief.md`, fix at `1d87a3ef8`. Report: section "A9 fix", calls 48-55.
- **L9 duplicate-row check** (found by the r2 fix child): red test `tests/test_round32_p2_stage2b_a9_extra.py`
  (`8fe3a1d6d`), loader check `f64cc97cb`.
- **A9-consequence setup edits** (coordinator ruling, campaign log 25 Nov 2026, `8ec094beb`): two pre-A9 pilot guards
  raise their all-later E_max by 0.1 so they keep testing what they name. Check that ruling.
- **Launch driver** (`scripts/round32_p2_campaign.py`, not frozen code): `dlog` now saves `ledger_prefix.bin`, the
  host-ledger bytes the D log's snapshot records, and `run` refuses a missing or altered one (`48089ea08`,
  `c62062b72`). This is the input the loader's `--ledger-prefix` reads.

Review head: `8ec094beb`.

## Rule on these

1. **Each round 2 finding (E7, T2, L7-L12), closed as a property.** Rerun your round 2 probes unchanged and report each
   result. Try new members.
2. **A9 as implemented.** Rerun the council worlds (yours and Opus's), including the fourth world, the unfinished-unit
   variant and the positive controls. Check calls 48-55, especially call 51 (with pilot coverage cells, A9 replaces
   the A8 item 3 test) and call 52 (worst-case sums instead of a subset search).
3. **Calls 40-47.** Rule on each.
4. **The end-to-end path.** Can the loader validate what the frozen stage 2a plus the driver produce, offline, with the
   saved ledger prefix? Name a probe if not.
5. **Freeze.** Is stage 2b fit to freeze before any Phase 2 outcome is read?

**Pre-declared route.** This is round 3 of 3. After it, only fixes with a named, failing probe are applied (a
tests-only child, then a fix child), with no further review round. Judgment goes to the Sol + Opus council; an
interpretation the frozen texts do not settle is AMENDMENT NEEDED.

**Limits.** Read-only except your output and probes. At most 2 cores (`taskset -c 4,5`). Synthetic data only; never
open `runs/round32_phase1/` or `runs/round32_phase2/`; do not run `tests/test_round32.py` or
`tests/test_round32_real.py` (they read saved smokes under `runs/round32_phase1/`). No `/tmp`: `--basetemp` and
`TMPDIR` under `jobs/p2s2b_cr_sol3/`, never under `notes/`. No commits.

**Output.** `notes/decisions/advisor/round32_p2s2b_code_review_sol_r3.md`. Probes, as scripts and outputs only, under
`notes/decisions/rust_port/round32/facts/p2s2b_cr_sol3/`. End with one verdict line per stage: (a) estimator and
statuses, (b) table, (c) loader.
