# Stage 2b r2 fix brief: make the r2 probe tests green

**Goal.** Close Sol's stage 2b review r2 (`advisor/round32_p2s2b_code_review_sol_r2.md`, FIX) on findings E7, T2 and
L7-L12. The work is done when these pass, with no assertion edited:
- `tests/test_round32_p2_stage2b_r2.py` (12 tests, all red at `61ec3250e`);
- every other stage 2b and loader suite (`test_round32_p2_stage2b*.py`, `test_round32_p2_load.py`), apart from the
  setup-only edits ruling 1 allows;
- every other Round 32 suite, including the launch driver's `tests/test_round32_p2_campaign.py`.

Amendment A9 (direct-pilot eligibility) is still in council and is NOT part of this fix. A separate tests-only child
and fix follow once it freezes. Do not implement A9.

**Read first:**
- the review;
- the tests report `round32/p2_stage2b_r2_tests_report.md`;
- the r1 fix brief's rulings (`round32/p2_stage2b_r1_fix_brief.md`) and the stage 2b build report;
- A7 v3 and A8 v2, both FROZEN.

## Coordinator rulings on the tests child's readings (binding)

1. **Fixtures the fix breaks.** You make the setup-only edits, and only these, listing each in your report:
   - a genuine ledger snapshot and prefix for `Case` (`test_round32_p2_load.py`) and `_case`
     (`test_round32_p2_stage2b_r1.py`), passed through `Case.load` and `_load`
     (`test_round32_p2_stage2b_r1_extra.py`) (L9);
   - `manifest_sha256` and `settings` on the `charge_of` row, and a `Case` binding runtime equal to its receipt's (L8);
   - a `shrink_search` record on the `Case` D log and the shortfall forms at `test_round32_p2_load.py:274` and
     `test_round32_p2_stage2b_r1.py:629` (L7);
   - `_no_receipt_shortfall` without a charge row and with an empty search (L10).
   If any other existing test breaks, stop and report. Do not edit it.
2. **Prefix for the shortfall without a receipt:** optional; when given, it is checked.
3. **AUC intervals:** in the Markdown table only, not the TSV.
4. **Unsupported pair:** every cell must be "unsupported"; cell reasons need not equal the pair's.
5. **Implementation digest:** 64 lowercase hex digits only.
6. **Shortfall without a receipt:** a missing `charge` or `shrink_search` key is refused.
7. **T2 label:** no pinned wording beyond the word "interval"; list your choice as a judgment call.

## Rules

- Do not edit stage 2a scripts (`round32_p2_arms`, `_policy`, `_dispatch`, `_units`, `_dlog`, `_loaders`), stage 1,
  the allocator, Phase 1 files, or the launch driver `round32_p2_campaign.py`. If a fix needs one of them, stop and
  report.
- Synthetic data only. Never open `runs/round32_phase1/` or `runs/round32_phase2/`.
- Linux, at most 4 cores (`taskset -c 0-3`). Do not use `/tmp`; put `--basetemp` and `TMPDIR` under
  `jobs/round32_p2_stage2b_r2_fix/`. Python: `~/.cache/jdvenvs/py-rust023/bin/python`.
- Commit only your own files, with `git commit -- <paths>`. The worktree is shared. Do not push.

**Report.** Add a section "r2 fixes" to `round32/p2_stage2b_build_report.md`: the change for each finding, every test
edit, each new judgment call (numbered from 40), and the final counts of every Round 32 suite, run in one go after
your last commit. Name any environment-only failure.
