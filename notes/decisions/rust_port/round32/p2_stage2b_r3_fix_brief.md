# Stage 2b r3 fix brief (final): make the r3 probe tests green

**Goal.** Close Sol's stage 2b review r3, the last round (`advisor/round32_p2s2b_code_review_sol_r3.md`: loader FIX).
Stage 2b freezes when these pass, with no assertion edited and no further review round:
- `tests/test_round32_p2_stage2b_r3.py` (14 tests: 11 red, 3 guards, `cb247e611`);
- every other Round 32 Phase 2 suite (`tests/test_round32_p2_*.py`) and `tests/test_round32_dispatch.py`.

**Required behaviour** (Sol r3, L9 and call 45; and the named estimator edge):
1. The loader compares the indexed archived ledger row and the D log's embedded charge row type-sensitively: canonical
   JSON (sorted keys) or an equally type-sensitive structural equality. Keep the existing length, digest, row-index
   and charge-replay checks.
2. `_pilot` treats a timing that cannot be represented as a finite float (for example `10**400` or `-10**400`) as not
   usable, like false, NaN and infinity, and the estimate completes.

**Coordinator ruling on the tests child's reading:** option A. Keep every member, including `1.0` for `1`, `32.0` for
`32` and `20` for `20.0`: a type-sensitive comparison must refuse them.

## Rules

- Edit only `scripts/round32_p2_load.py` and `scripts/round32_p2_estimate.py`. Do not edit stage 2a scripts, stage 1,
  the allocator, Phase 1 files, the launch driver, or any test.
- Synthetic data only. Never open `runs/round32_phase1/` or `runs/round32_phase2/`. Do not run `tests/test_round32.py`
  or `tests/test_round32_real.py`.
- Linux, at most 4 cores (`taskset -c 0-3`). No `/tmp`: `--basetemp` and `TMPDIR` under
  `jobs/round32_p2_stage2b_r3_fix/`. Python `~/.cache/jdvenvs/py-rust023/bin/python`.
- Commit only your own files, with `git commit -- <paths>`. Do not push.

**Report.** Add a section "r3 fixes" to `round32/p2_stage2b_build_report.md`: the change for each probe, any judgment
call (numbered from 56), and the final counts of every Round 32 Phase 2 suite plus `test_round32_dispatch.py`, run in
one go after your last commit. Name any environment-only failure.
