# Stage 2a r2 tests-only brief: turn Sol r2 into red tests

**Input.**
- Sol code review r2: `notes/decisions/advisor/round32_p2s2a_code_review_sol_r2.md`. Its verdict is FIX on both
  stages.
- Probes: `notes/decisions/rust_port/round32/facts/p2s2a_cr_sol2/probe.py` and `probe.out`. 15 are red.
- Code head: `bd6e6f5b1`.

**Pre-declared route.** This is round 2 of 3. A tests-only child writes red tests first. A fix child then makes them
green without editing them. Round 3 is the last review.

## What to write

1. **`tests/test_round32_p2_stage2a_r2.py`**: one test per red probe, named after the probe.
   - Each test asserts the review's required behaviour as a property. Where it is cheap, add a second member that
     varies the example. Quote the review's required-behaviour sentence in each docstring.
   - The 15 probes, by finding:

     | Finding | Probes |
     |---|---|
     | A3 | `engine_legal_tuples`, `unknown_target_info` |
     | A4 | `ox_enabled_unknown_after_boss`, `boss_eval_engine_contract` |
     | A5 | `rr_route_binding` |
     | D1 | `m2_required_fields` |
     | D2 | `malformed_capture_part` |
     | D4 | `stale_timing_manifest`, `dlog_unbound_budget`, `dlog_forecast_change` |
     | D6 | `incomplete_gzip_unit` |
     | D7 | `spawn_after_serialization_deadline`, `first_worker_after_battery`, plus the review's `kill_error_charge` property: every worker gets cleanup, the charge is kept and the handlers are restored |
     | Isolation | `isolation_failure_then_resume` |
     | Disk | `disk_counted_across_outputs` |

   - A5 covers every route relationship the review lists, at both points: before stdin and at the production arm
     entry.
   - D1 covers all four gaps, plus the trade binding for every anchor that shares a firing.
2. **Tests-only edits that the review's call rulings ask for**, in existing files:
   - **Call 2.** Repair the two `tests/test_round32_p2_stage2a.py` checks that still look for `.json` unit files (the
     isolation-failure and forecast-stop tests), so they check the `.json.gz` paths with their original intent.
   - **Call 4.** Fix the synthetic worker record in `tests/test_round32_p2_writers.py` so that it includes its
     declared cells. The production contract does not change.
   - **Call 3.** The cached bound D log in `_cli` must come from a receipt and a forecast the real verifier could
     produce, once the D4 fix lands. Write that helper change now against the D4 contract you test, and name it in
     your report.

   Change nothing else in existing files, and weaken no assertion.
3. **Loader contract tests** in `tests/test_round32_p2_writers.py`, new tests only, on synthetic pinned artifacts. They
   cover the review's "Coordinator rulings and loader contract" bullets:
   - pinned hashes: a substituted file at the expected path is refused;
   - per-game evidence verified against accepted digests before the joint point is expanded, with invalid evidence
     becoming a refused row;
   - the same keys and pins kept after a shrink;
   - production deny roots that cover every actual source path, including a relocated root;
   - one locked ledger shared by timing and scoring;
   - the host output inventory carried through resume.

   Define the loader interface in the test header: `scripts/round32_p2_loaders.py`, with functions the writers take
   as `docs_of` and `units_of` plus a `pins` object.

## Rules

- Red now, and red for the right reason. Record each test's failure line at `bd6e6f5b1`'s code.
- Do not edit `scripts/`.
- If a required behaviour needs a reading the review and the frozen texts do not settle, list it as "reading needed",
  with options. Leave that case out.
- Synthetic and Round 24 development inputs only. Never open `runs/round32_phase1/` or `runs/round32_phase2/`.
- Linux, at most 4 cores. Do not use `/tmp`; use `--basetemp` under `jobs/round32_p2_stage2a_r2_tests/`. Python:
  `~/.cache/jdvenvs/py-rust023/bin/python`.
- Commit only your own files, with `git commit -- <paths>`. The worktree is shared: a stage 2b build child is working
  there too. Do not push.

**Report:**
- the commit;
- the test count per file;
- a map from each finding and bullet to its tests;
- each test's red reason;
- the edits to existing files;
- the "reading needed" list.
