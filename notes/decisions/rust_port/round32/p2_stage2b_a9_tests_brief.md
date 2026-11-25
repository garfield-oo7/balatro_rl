# Stage 2b A9 tests brief: red tests first for amendment A9 v3 FROZEN

**Goal.** Write failing tests that state amendment A9 v3 (`round32/amendment_A9.md`, FROZEN, with its two freeze
clarifications) as properties of `scripts/round32_p2_estimate.py`'s direct-pilot eligibility. A later fix child makes
them green. You write tests only.

**Read first:**
- A9 v3 and its council reviews `advisor/round32_A9_{sol,opus}_r{1,2,3}.md`. The worlds the seats built are your
  fixtures: Sol's original probe `pilot_refusal_flip` (`facts/p2s2b_cr_sol2/probes.py`), the two direction worlds, the
  two straddle worlds, Sol's fourth world (r2 and r3 give the exact construction), the unfinished-unit variant (Opus
  r3), and the positive controls. Scratch rebuilds are under `jobs/a9_sol_r2/`, `jobs/a9_sol_r3/`, `jobs/a9_opus_r2/`
  and `jobs/a9_opus_r3/`; read them, do not import from `jobs/`.
- A8 v2 and A7 v3, FROZEN; the existing A8 tests `tests/test_round32_p2_stage2b_a8.py` for style and helpers.

## Tests to write, in `tests/test_round32_p2_stage2b_a9.py`

1. **Each refusal route is blocked.** For every world above: eligible-or-not before one refusal, and not eligible after
   it (unless it was eligible before and stays so with the refused cell's worst case). Name the deciding check (lower,
   upper or direction) and assert the row's note names it and the pilot coverage cells.
2. **Positive controls stay eligible** before and after refusal (about 0.608 adjusted lower endpoint).
3. **Pilot coverage cells.** The fourth world's Small enters the set; a cell whose allocated own frame lacks a label
   does not; the own-rule AUC activation for an added cell uses allocated support (freeze clarification 2).
4. **Outside credit.** Published ceiling, clamped at zero, less the sum of E_max over all pilot coverage cells, not
   clamped again (a negative credit is kept).
5. **Direction at every E level.** The direction check applies whether or not the rule clears the floor, and at every
   conversion at which E is reported (freeze clarification 1).
6. **Nothing else moves.** Reported E, W, the published outside ceiling, the plausibility answer and every status are
   unchanged by A9 across all worlds (a guard; it should pass now).

A test is red when the current code gives the v2-or-earlier answer. Guards (item 6, and any no-change case) pass now.
If a property cannot be stated without choosing between readings, encode the more conservative one and list it under
"Reading needed" in your report, with options and a recommendation.

## Rules

- Edit no script and no existing test. Only `tests/test_round32_p2_stage2b_a9.py` and your report.
- Another child (stage 2b r2 fix) is editing `round32_p2_estimate.py`, `round32_p2_table.py` and `round32_p2_load.py`
  in this worktree now. Write against the estimator's public interface; run your tests against the committed head and
  note the head you ran at.
- Synthetic data only. Never open `runs/round32_phase1/` or `runs/round32_phase2/`.
- Linux, at most 2 cores (`taskset -c 4,5`). No `/tmp`: `--basetemp` and `TMPDIR` under
  `jobs/round32_p2_stage2b_a9_tests/`. Python `~/.cache/jdvenvs/py-rust023/bin/python`.
- Commit only your own files, with `git commit -- <paths>`. Do not push.

**Report.** `round32/p2_stage2b_a9_tests_report.md`: each test, its world, why it is red (or that it is a guard), and
"Reading needed" items.
