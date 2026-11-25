# Code review brief r3 (the last): Round 32 Phase 2 build stage 2a (fresh Sol)

Round 3 keeps the goal, spec, verdict format and limits of rounds 1 and 2 (`round32/p2_stage2a_review_brief.md`,
`p2_stage2a_review_brief_r2.md`).

**Round 2.** The verdict was FIX on both stages (`notes/decisions/advisor/round32_p2s2a_code_review_sol_r2.md`). The
open findings were A3, A4, A5, D1, D2, D4, D6, D7, the isolation stop and the cumulative disk cap. The probes are in
`facts/p2s2a_cr_sol2/`.

**What changed since round 2.**
- **Red tests from your round 2 review.** A tests-only child wrote them (`9e0495970`, `b009b659d`; report
  `round32/p2_stage2a_r2_tests_report.md`):
  - `tests/test_round32_p2_stage2a_r2.py` (17);
  - 6 loader tests in `tests/test_round32_p2_writers.py`.
- **Coordinator rulings** on six readings, in `round32/p2_stage2a_r2_fix_brief.md`:
  - (1) setup-only switch to genuine D logs;
  - (2) refuse a D below the largest that fits;
  - (3) an isolation failure bars further launches on the host ledger;
  - (4) the disk cap is held at the first launch;
  - (5) an out-of-scope exit that carries RR78 facts is refused;
  - (6) one pinned ledger path.
- **The fix.** A fix child made the tests green at code head `b50b576b5` (report `11c91e2cc`, section "r2 fixes" of
  `round32/p2_stage2a_build_report.md`):
  - stage 2a r2: 17;
  - writers: 15;
  - stage 2a: 40;
  - r1: 26;
  - r1 extra: 9.

  It added the portable validators `round32_p2_dispatch.validate_unit` and `round32_p2_dlog.verify_receipt`, and
  `scripts/round32_p2_loaders.py` (`Pins`, `PinError`, `docs_of`, `units_of`).
- **Failures in the other Round 32 suites.** These came from the shared worktree, not from this fix:
  - 14 replay-gate tests refused to run because another agent had uncommitted stage 2b edits in the worktree. All 14
    passed in a clean checkout of `b50b576b5`.
  - One Phase 1 dispatcher test fails on a `~` path. It also fails at the base.

**Rule on these.**
1. **The round 2 findings.** Is each one closed as a property? Try new members. Rerun your round 2 probes unchanged and
   report each result.
2. **The three test edits outside ruling 1.** Each one changes an expected value. ACCEPT or CHANGE each:
   - the writers D-log test's ledger values: rows 3 → 4, charged seconds 6 → 26, remaining 994 → 974;
   - the r1 `_evaluated` Boss evaluation at ante + 1;
   - the r1 `test_d3_descriptor_leak` clean unit now carries `rr78=STOP`.
3. **The 9 new judgment calls.** Rule on each.
4. **The open items the fix child named:**
   - The dispatcher does not refuse an uncovered source root itself; the launcher passes `Pins.deny_roots()`.
   - `verify_dlog` cannot confirm that a shrink cap is the largest that fits.
   - Rulings 2, 4, 5 and 6, and half of ruling 3, are built but no test runs them.

   For each, say whether it blocks the freeze. If it blocks, name a probe for it.
5. **Is the head fit to freeze?** If it is, the coordinator next:
   - writes the stage 2a freeze row;
   - runs the loaders on the real Phase 1 inputs (pinned result, sample, accepted captures);
   - writes UNITS and runs `prepare` on every full-cap anchor;
   - runs the timing batch on the Mac with the pmset line and a mac-claim row;
   - writes the D log.
6. **AMENDMENT NEEDED.** Name anything the frozen texts do not settle.

**Out of scope.** Stage 2b (`round32_p2_estimate.py`, `round32_p2_table.py`, `round32_p2_load.py`, A7 and A8) is in
its own fix round. Its files may show uncommitted edits in the shared worktree. Review stage 2a at the commit
`b50b576b5`, using `git show` or a temporary worktree of your own under `jobs/`.

**Pre-declared route (last round).** If the verdict is FIX, the coordinator applies only fixes whose acceptance is a
named probe you supply; each probe becomes a test. Anything that needs judgment goes to the Sol + Opus council as an
amendment.

**Limits.** These are as in rounds 1 and 2, plus:
- Linux only, at most 2 cores;
- no `/tmp`; put `--basetemp` under `jobs/p2s2a_cr_sol3/`, never under `notes/`;
- never open `runs/round32_phase1/` or `runs/round32_phase2/`.

**Output.** Write `notes/decisions/advisor/round32_p2s2a_code_review_sol_r3.md`. Put probes under
`notes/decisions/rust_port/round32/facts/p2s2a_cr_sol3/`, as scripts and outputs only. Give one verdict line per stage.
