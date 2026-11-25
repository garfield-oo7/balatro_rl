# Stage 2a r3 fix brief (final): make the r3 probe tests green

**Goal.** Close Sol's stage 2a review r3, the last round (`advisor/round32_p2s2a_code_review_sol_r3.md`). Stage 2a
freezes when every named probe passes. The fix is done when all of these pass with no assertion edited:
- `tests/test_round32_p2_stage2a_r3.py`: 17 tests, of which 16 are red at `f67564494`;
- every stage 2a, r1, r1 extra, r2 and writers test;
- the stage 2b suites, which use your portable validators: `test_round32_p2_stage2b*.py` and `test_round32_p2_load.py`;
- every other Round 32 suite.

No fourth review follows. Sol's 2b review r2 then checks the 2a-2b integration.

**Read first:**
- the review;
- the tests report `round32/p2_stage2a_r3_tests_report.md`;
- the r1 and r2 fix briefs' rulings;
- the frozen texts: A6, A5, A4, A3, and plan v4 sections 6.2-6.6, 9 and 10.

## Coordinator rulings on the tests child's readings (binding)

1. **Valid worker records in shared fixtures.** Setup-only edits are allowed to r1's `_worker_out` and r2's `_genuine`
   worker records. Make them valid under D6, as the probe's `complete_worker` is:
   - a save only on a cleared cell;
   - `refused_recorded` consistent with `refused_first_action`;
   - finite cash.
2. **Campaign pin at launch.** In timing and run modes, `main` requires a campaign record argument (`--campaign PATH`).
   This is the pinned record that `round32_p2_loaders.Pins` reads. From it, `main` derives the ledger pin, the deny
   roots and the input pins, and it refuses without the record.
   - `_exact_timing`, `_genuine` and the other launch fixtures pass a synthetic campaign record. This is a setup-only
     edit.
   - Add a positive control (a pinned launch that runs) in your own extra file, `tests/test_round32_p2_stage2a_r3_extra.py`.
3. **Ledger totals in the portable check.** The portable check requires the embedded timing charge row's seconds to be
   at most the D log's recorded ledger total charge. Its rows must also agree with the recorded snapshot. Fix the loader
   fixtures so their totals agree (100 s against 300 s today). This is a setup-only edit. It also closes the open
   second sentence of stage 2b ruling 3, as far as the D log carries the snapshot.
4. **A shortfall D log that carries a receipt** must give that receipt full production provenance.
5. **A5 in `prepare`.** Implement the out-of-scope kind (b) refusal in `prepare` as well as at worker admission and at
   arm entry, as Sol requires. Add a test in your extra file.

**Also.** The probe's `_timer` passes an `args` object without `disk_cap_bytes` or `host_output`. The timing disk-cap
check reads both with defaults.

## Rules

- Edit tests only where the rulings above, and the earlier rulings, allow. List every edit.
- Do not edit stage 1, the allocator, Phase 1 files, or the stage 2b scripts (`round32_p2_estimate.py`,
  `round32_p2_table.py`, `round32_p2_load.py`).
- If a stage 2b test breaks because a validator changed, and the break is not covered by ruling 3, stop and report.
- Synthetic and Round 24 development inputs only. Never open `runs/round32_phase1/` or `runs/round32_phase2/`.
- Linux, at most 4 cores. No `/tmp`: put `--basetemp` and `TMPDIR` under `jobs/round32_p2_stage2a_r3_fix/`.
- Commit only your own files, with `git commit -- <paths>`. Do not push.
- Python: `~/.cache/jdvenvs/py-rust023/bin/python`.

**Report.** Add a section "r3 fixes" to `round32/p2_stage2a_build_report.md`. It covers:
- the change for each probe;
- every test edit;
- the new judgment calls;
- the final counts for every Round 32 suite. Run them in one go after your last commit, with no other agent active.
  Name any environment-only failure.
