# Stage 2b build brief: estimator, statuses, rule table and loader

**Goal.** Make `tests/test_round32_p2_stage2b.py` pass, with no test edited. It has 97 tests, red at `99594c862`. To do
that, build:
- `scripts/round32_p2_estimate.py` (`estimate`);
- `scripts/round32_p2_table.py` (`table`);
- a loader, `scripts/round32_p2_load.py`, that builds `estimate`'s inputs from real files.

Then the coordinator can score Phase 2 once the runs finish.

**Spec, in precedence:** amendment A7 v3 FROZEN (`round32/amendment_A7.md`, 19 items), A6, A5, A4 (items 1-4, 10), A3,
plan v4 sections 6.4, 6.5, 7 and 8. The test file's header (S1-S4) binds the interface. Also read the stage 2b brief
`round32/p2_stage2b_brief.md` and the roster `round32/phase2_roster.md`.

## Deliverables

1. `estimate(out, allocation, phase1, vouchers=None)` and `table(estimate, ...)`, as the test header binds them. Also
   implement the A7 parts the tests do not cover:
   - item 11's cash headline, face-down share, Mr. Bones saves and pilot cost (continuation-only subtotal or
     unavailable);
   - item 18's exposure readout;
   - item 19;
   - item 6's last sentence;
   - item 17's "both ends" charge.
2. `scripts/round32_p2_load.py` covers A7 item 14's loader paragraphs. It:
   - checks the Phase 1 result digest against the roster;
   - reproduces the allocation from the frozen Phase 1 frames and logged caps with `round32_p2_alloc`, and checks
     quotas, keys and inclusion weights;
   - checks the output binding (prepared-row hash, banks, D log, caps);
   - matches prepared rows to work units;
   - reads unit files with `round32_p2_dispatch.read_unit`, which the stage 2a fix child is adding now;
   - builds `vouchers` from public anchors (item 5);
   - builds the conversion table with `round32_rules.conversion_table`.

   Write your own tests for the loader in `tests/test_round32_p2_load.py`, on synthetic files. Build the loader last,
   after the stage 2a fix child has committed `read_unit`. Check `git log` for the r1 fix commits.

## Readings the tests child left open (build calls)

Take the more conservative option and list each one as a numbered judgment call in your report. The Sol code review
will rule on them.
- Item 12: when usable E straddles the floor, `outside_reach_closes_gap` is None.
- Item 12: when E is unavailable, the "within-reach ceiling" is E_max on validated cells, which is 0 with no
  validated cell.
- Items 8 and 16: the bootstrap union scope. Choose and justify.
- Item 9, third paragraph: report unknown mass, not refusal-flag mass, and unscored mass, not total mass, with the
  total outside validated reach shown separately.
- Item 5: per-key mass uses item 15's normalized draw weights.
- Item 4: E_B goes null with E.
- Items 1 and 6: a failed row says only "all-later E_max below the floor", with no recurrence.
- Item 2: the form of the detail strings.

## Rules

- Do not edit any test file other than your new loader tests.
- Do not edit `scripts/round32_p2_dispatch.py`, `round32_p2_arms.py` or `round32_p2_policy.py`: the stage 2a fix
  child owns them. Do not edit stage 1, the allocator or Phase 1 files.
- Synthetic data only. You may read `notes/decisions/rust_port/round32/results/phase1_*_v2.*`, which are frozen, and
  call `round32_rules.conversion_table(world_outcomes())` to check the loader on the real conversion table. Never open
  `runs/round32_phase1/` or `runs/round32_phase2/`. Compute no Phase 2 score.
- Linux, at most 4 cores. Do not use `/tmp`; use `--basetemp` under `jobs/round32_p2_stage2b_build/`.
- Commit only your own files, with `git commit -- <paths>`. The worktree is shared. Do not push.
- Python: `~/.cache/jdvenvs/py-rust023/bin/python`.

**Report:** write `round32/p2_stage2b_build_report.md`. It covers:
- what each module does;
- the judgment calls;
- the test counts: the 97 2b tests, your loader tests, and the other Round 32 suites, unchanged.

Reply with the final commit.
