# Stage 2a r3 tests-only brief: turn Sol r3's named probes into red tests

**Input.**
- Review: Sol code review r3, the last round, at `notes/decisions/advisor/round32_p2s2a_code_review_sol_r3.md`. The
  verdict is FIX on both stages.
- Probes: `notes/decisions/rust_port/round32/facts/p2s2a_cr_sol3/probe_r3.py`, with its outputs `r3_final.out`,
  `r3_disk.out`, `r3_extra.out` and `r3_no_charge.out`.
- Code head under test: `b50b576b5`.

**Route after round 3** (pre-declared). The coordinator applies only fixes whose acceptance is a named probe, and each
probe becomes a test. A tests-only child writes those tests red. A fix child then makes them green without editing
them. No fourth review follows. Freeze happens when the probes pass.

## What to write

1. **`tests/test_round32_p2_stage2a_r3.py`.** Write one test per probe that is red at `b50b576b5`, named after the
   probe:

   | Finding | Probes |
   |---|---|
   | A5 | `route_outside_scope` (the kind (b) out-of-scope member) |
   | D1 | `m2_shop_phase` |
   | D2 loader | `capture_schema` |
   | D3 | `uncovered_capture_root` |
   | D4 | `receipt_changed_after_timing`, `scoring_changed_after_timing`, `portable_missing_provenance`, `launcher_pin_boundary` |
   | D5 | `nonmaximal_shrink` |
   | D6 | `unit_inconsistent_pair`, `timing_incomplete_pairs` |
   | D7 | `deadline_during_power_probe` |
   | Isolation | `isolation_after_other_worker_failure` |
   | Storage | `timing_disk_cap`, `disk_replacement_peak`, `disk_untracked_attempt` |

   Also write one test for the K4 and K5 `engine_legal_tuples_rank_id` member. It passes now; keep it as a guard.

   For each test:
   - assert the review's required behaviour, quoted in the docstring;
   - keep the probe's synthetic setup;
   - check the passing probe members as guards, inside the same test.
2. **Fixture changes the call rulings require.** These are tests-only edits to existing files:
   - **Call 2.** The exact-wall process doubles return valid synthetic draw records, not empty ones. Make the change
     where the doubles are defined.
   - **D4.** The compatibility fixtures carry the production receipt fields.

   Change no assertion. List every edit.

## Rules

- Do not edit `scripts/`.
- If a required behaviour needs a reading that the review and the frozen texts do not settle, list it as "reading
  needed", with the options, and leave it out.
- Synthetic and Round 24 development inputs only. Never open `runs/round32_phase1/` or `runs/round32_phase2/`.
- Linux, at most 4 cores. Do not use `/tmp`. Point both `--basetemp` and `TMPDIR` under
  `jobs/round32_p2_stage2a_r3_tests/`. Python: `~/.cache/jdvenvs/py-rust023/bin/python`.
- Commit only your own files, with `git commit -- <paths>`. The worktree is shared: a stage 2b fix child is working
  there. Do not push.

**Report:**
- the commit;
- the test count;
- the map from each probe to its test;
- each test's red reason;
- every fixture edit;
- the "reading needed" list.
