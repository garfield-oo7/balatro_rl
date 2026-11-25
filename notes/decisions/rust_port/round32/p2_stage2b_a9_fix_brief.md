# Stage 2b A9 fix brief: implement amendment A9 v3 FROZEN

**Goal.** Implement A9 v3 (`round32/amendment_A9.md`, FROZEN, with its two freeze clarifications) in
`scripts/round32_p2_estimate.py`'s direct-pilot eligibility, and show the note in the rule table where the table
already prints the outside-reach note. Done when these pass with no assertion edited:
- `tests/test_round32_p2_stage2b_a9.py` (57 tests: 14 red, 43 guards; `c6b1316c1`, `4aa4f85f5`);
- every stage 2b, loader, r1, r2, A8 and launch-driver suite, and every other Round 32 suite.

**Read first:** A9 v3 and its council reviews `advisor/round32_A9_{sol,opus}_r{1,2,3}.md`; the tests report
`round32/p2_stage2b_a9_tests_report.md`; A7 v3 items 2, 4, 7 and 12 and A8 v2 item 3; the stage 2b build report,
including the section "r2 fixes".

## Coordinator rulings on the tests child's readings (binding)

1. **The row's note** is `exposure["note"]`, the outside-reach note the rule table prints beside "direct pilot
   eligible". `reason` and status are untouched.
2. **Bank B at every conversion:** recompute bank B at each conversion at which E is reported, from the cells; compare
   both banks at the same conversion (freeze clarification 1).
3. **Naming checks in the note:** the tokens "lower", "upper" and "direction", plus each pilot coverage cell's name.
   No pinned wording; list yours as a judgment call.
4. **The credit half that eligibility cannot show** (clamp order, a kept negative credit): left untested; record the
   argument in your report. Do not add new published fields for it.
5. **A range end at exactly zero:** follow A7 item 4 as frozen, which A9 names ("fixed sign under A7 item 4"): use the
   allowed sign sets including zero; two fixed, equal signs match (so two ranges at exactly zero match); bank B at
   exactly zero cannot match a positive bank A sign. A coordinator ruling cannot amend A7. State this in a code comment
   at the check.

## Rules

- Do not edit stage 2a scripts (`round32_p2_arms`, `_policy`, `_dispatch`, `_units`, `_dlog`, `_loaders`), stage 1,
  the allocator, Phase 1 files or the launch driver. Edit no existing assertion. If a guard or an older test breaks,
  stop and report.
- Synthetic data only. Never open `runs/round32_phase1/` or `runs/round32_phase2/`.
- Linux, at most 4 cores (`taskset -c 0-3`). No `/tmp`: `--basetemp` and `TMPDIR` under
  `jobs/round32_p2_stage2b_a9_fix/`. Python `~/.cache/jdvenvs/py-rust023/bin/python`.
- Commit only your own files, with `git commit -- <paths>`. Do not push.

**Report.** Add a section "A9 fix" to `round32/p2_stage2b_build_report.md`: the change, each judgment call (numbered
after the r2 fixes' last), and the final counts of every Round 32 suite, run in one go after your last commit. Name any
environment-only failure.

## Added after the r2 fix (coordinator, 25 Nov 2026)

6. **L9 duplicate-row gap** (r2 fix report, decision 2). A ledger prefix whose rows include a second row carrying the
   receipt's launch id still loads. First add a red test for it in your own file
   `tests/test_round32_p2_stage2b_a9_extra.py`, then add the check in `check_ledger_prefix` (`charge_failure` over the
   prefix rows, or equivalent). Commit the red test before the fix.
7. **Start head.** The r2 fix is in at `8a5a9e14b` (report `0ff863ff1`, `193cbeb84`). Read its section "r2 fixes".
8. **Test runs.** Deselect `tests/test_round32.py` and `tests/test_round32_real.py`: they read
   `runs/round32_phase1/saved_smokes`. Do not run them.
