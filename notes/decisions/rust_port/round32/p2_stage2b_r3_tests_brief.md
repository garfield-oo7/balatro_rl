# Stage 2b r3 tests brief: red tests for Sol's last-round probes

**Goal.** Sol's stage 2b review r3, the last round (`advisor/round32_p2s2b_code_review_sol_r3.md`), found estimator
PASS, table PASS, loader FIX. By the pre-declared route only fixes with a named failing probe are applied: a
tests-only child (you), then a fix child, with no further review round. Write red tests for these two probes, in
`tests/test_round32_p2_stage2b_r3.py`:

1. **`embedded_charge_type`** (L9, calls 45 and 55; the FIX). The loader accepts an embedded timing charge row whose
   `settings.workers` is JSON `true` when the archived ledger row has integer `1`. Required: the indexed archived row
   and the embedded row compare as canonical JSON, or by equally type-sensitive structural equality. Members: at least
   `true` for `1`, `1.0` for `1`, and one nested type change elsewhere in the row. Guard: the genuine archive loads.
2. **`unrepresentable_timing_integer`** (pre-existing estimator edge, named with a failing probe). A JSON timing
   integer of `10**400` raises `OverflowError` in `_pilot`'s finiteness test. Required: such a value is not a usable
   timing (as false, NaN and infinity already are), and the estimate completes. Guard: a valid integer timing still
   prices the pilot.

Base each test on Sol's probe (`facts/p2s2b_cr_sol3/probes.py`; outputs `embedded_charge_type.txt`,
`unrepresentable_timing_integer_early.txt`) and the r2 tests' genuine dispatcher fixture
(`tests/test_round32_p2_stage2b_r2.py`). Import nothing from `notes/` or `jobs/`; copy what you need.

## Rules

- Write only that test file and a short report `round32/p2_stage2b_r3_tests_report.md`. Edit no script or existing test.
- Synthetic data only. Never open `runs/round32_phase1/` or `runs/round32_phase2/`. Do not run `tests/test_round32.py`
  or `tests/test_round32_real.py`.
- Linux, at most 2 cores (`taskset -c 4,5`). No `/tmp`: `--basetemp` and `TMPDIR` under
  `jobs/round32_p2_stage2b_r3_tests/`. Python `~/.cache/jdvenvs/py-rust023/bin/python`.
- Commit only your own files, with `git commit -- <paths>`. Do not push.
