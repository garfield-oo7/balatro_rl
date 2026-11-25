# Stage 2b A8 tests-only brief

**Input.** Amendment A8 v2 FROZEN (`round32/amendment_A8.md`, items 1-3), the probe `validation_drop_pass` in
`facts/p2s2b_cr_sol1/probes.py`, and the Opus r2 build notes in `advisor/round32_A8_opus_r2.md`. Code head for the
red check: the current `scripts/round32_p2_estimate.py`, unchanged since `6bba67463`.

## What to write

Add a new file, `tests/test_round32_p2_stage2b_a8.py`:

1. **`test_validation_drop_pass`** (item 1): the probe's world. With full coverage K1 is unresolved. With one Small
   clear refused, K1 stays unresolved: the worst case is 0.400 - 0.075 = 0.325, with the coverage reason. The detail
   names A8-Small. Add a member where the coverage-case cell's lower contribution is positive. That member must still
   pass, which guards against refusing too much.
2. **Item 1 checks.**
   - E minus W uses the same worst case.
   - Direction: a coverage-case cell that could flip a bank's sign blocks a pass.
   - The reason mass follows item 1's rule, including the item 3 reading "each bank whose sign is not fixed".
3. **Item 2 check:** the only coverage case comes from a zero-allocation stratum, and the all-later E_max upper bound
   is below the floor. The row is unresolved, not failed.
4. **Item 3 check:** direct-pilot eligibility uses E's lower bound plus the sum of min(0, lower contribution) over the
   coverage-case cells. Build a world where a refusal that removes a harmful cell would flip eligibility from no to
   yes under the old rule. Opus r2's hand example is a guide: the Boss is about 0.30, so full-coverage E is 0.225.
   Under A8 it stays no.
5. **Existing "passes" assertions.** Check every "passes" assertion in `tests/test_round32_p2_stage2b.py`,
   `test_round32_p2_stage2b_r1.py` and `test_round32_p2_load.py` against item 1, for example `base_world`. Do not
   edit them. List each one A8 flips, with the reason, as "A8 consequence". The coordinator rules on those edits.

## Rules

- **Red now.** The new tests fail now, for the right reason. Guards pass.
- **Expected values.** Derive them by hand in exact fractions, in a scratch script under `jobs/`.
- **What you may edit.** Do not edit `scripts/` or any existing test.
- **Data.** Synthetic data only. Never open `runs/round32_phase1/` or `runs/round32_phase2/`.
- **Machine.** Linux, at most 4 cores. Do not use `/tmp`. Point `--basetemp` under `jobs/round32_p2_stage2b_a8_tests/`.
  Python: `~/.cache/jdvenvs/py-rust023/bin/python`.
- **Git.** Commit only your file, with `git commit -- <paths>`. The worktree is shared. Do not push.

**Report:** the commit, the test count, each test's red reason, the "A8 consequence" list, and anything A8 leaves
ambiguous ("reading needed").
