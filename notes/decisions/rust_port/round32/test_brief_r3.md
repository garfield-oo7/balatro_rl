# Round 32 r3 acceptance-test brief (tests only; fix nothing)

Read /home/lostcase/.claude/plugins/cache/cursor-plugins/pstack/0.15.44/skills/poteto-mode/worker.md before anything else.
pstack poteto-mode: /home/lostcase/.claude/plugins/cache/cursor-plugins/pstack/0.15.44/skills/poteto-mode/SKILL.md
(read the Claude Code adapter `docs/harness/claude-code.md` in the same plugin first). Use the `tdd` skill's red step.

**Goal.** Turn the fresh Sol code review r3 into executable acceptance tests before anyone fixes anything. A separate
fix child will make your tests pass and **may not edit their assertions**. So each test must check the *property*
Sol names, not only Sol's single example, and must fail at the current code for the reason Sol gives.

**Where.** Work in the existing worktree `/home/lostcase/.t3/worktrees/balatro_rl/round32-r3`. Do not create another
worktree; each one is a 4 GB copy, and the owner is short of disk. Make a new branch `t3/round32-r3tests` from
`add9def31`, the current `t3/round32-r3` head.

**Read.**
- The review: `git show origin/round32:notes/decisions/rust_port/advisor/round32_code_review_sol_r3.md`. It has 11
  blocking items, each naming a test, plus the open points and should-fix items.
- Sol's probe scripts: `round32/facts/cr_sol3/{probe.py,probe_dispatch.py,probe_r2.py}` on `origin/round32`.
- The process note `round32/process_note_review_rounds.md`.
- The frozen plan, amendment A1 v2 and amendment A2 v4. They are the specification wherever a test needs one.

## Deliverables

1. **The named tests**, in the matching test files: `tests/test_round32.py`, `tests/test_round32_dispatch.py`,
   `tests/test_round32_rules.py` and `tests/test_round32_phase1.py`.
   - **Items 1-11 of the review, one test or more each**, under exactly the names Sol gives. Where Sol lists several
     mutations or cases for one test, give each its own assertion or parameter, so a fix cannot pass by handling only
     one.
   - **Fix C point 5 (Mac):** `test_mac_dead_dispatcher_cannot_leave_surviving_worker`, plus enforceable active-time
     and aggregate-disk limits on the Mac launcher path. Simulate the Mac route on Linux where you can. Mark anything
     that needs real macOS with a marker `mac_only`; the coordinator runs those on the Mac.
   - **Fix D point 2:** production analysis runs the coverage recheck by default, records the setting and the checker
     head in the output provenance, and the second snapshot read verifies bindings and disposition without rebuilding
     coverage.
   - **Should-fix:** the readout scope carries explicit sample-partial and omitted-game counts.
   - **One state, every reader.** Add a test that gives the same ledger and manifest states to certification, the
     snapshot, `read_prefix` and the driver's `adapt`, and asserts they all reach the same disposition. Use the states
     from items 1, 5, 7 and 8: a latest attempt after an old termination, a settled attempt then a resume, a
     cap-blocked final state, and a foreign host or a sibling ledger.
2. **Saved captures.** Five tests in `tests/test_round32.py` skip unless fix A's smoke output is in `runs/`. Point
   them, and any new test that needs a saved pair, at the durable copy
   `~/personal_projects/balatro_rl/runs/round32_phase1/saved_smokes/`: `round32_fixa_smoke/` and
   `round32_fixc_smoke/`, with checksums in `SHA256SUMS`. Use an environment variable with that default. A test that
   needs a saved pair fails, rather than skips, when the folder is missing, so a skip cannot hide a regression.
   Read-only.
3. **Show red.** Run the new tests at `add9def31`, at most 4 cores with `nice -n 10`, Python
   `/home/lostcase/.cache/jdvenvs/py-rust023/bin/python`. Every new test must fail, and its failure message must
   name the defect, not an import error or a missing fixture. The existing tests must still pass. Record the red run
   in `round32/test_report_r3.md`: each test name, the review item, the failure line, and a pass count for the
   existing tests.
4. **Commit and push** the tests and the report on `t3/round32-r3tests`.

## Rules

- **Change no code under `scripts/`.** You may add test helpers and fixtures under `tests/`.
- Play no games. Do not write to `~/personal_projects/balatro_rl/runs/round32_phase1/` except to read
  `saved_smokes/`.
- Never print rule counts, exposure values or gate outcomes from saved games.
- Keep scratch small and under your scratchpad, not `/tmp` at large.
- Remove nothing outside your own scratch.

**Final message:** branch, head SHA, the list of new tests with the item each covers, the red-run evidence, and
anything in the review you could not turn into a test (with the reason).
