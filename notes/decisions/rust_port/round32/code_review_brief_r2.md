# Round 32 Phase 1 code review brief (round 2, fresh Sol)

**Goal.** Decide whether the fixed Phase 1 build on branch `t3/round32-fixes` (head
ad3b532b2ff8261e026a39bf0d124fe5c8f6fb86 = fix A `6dc2a5412` merged with fix B `066e53222`) now implements the frozen
plan and amendment A1 faithfully enough to run the identity batch and the Phase 1 capture. You did not write this
code. A worktree of the branch with the three shop13c models in `runs/` is at
`/home/lostcase/.t3/worktrees/balatro_rl/round32-fixes` (read only; do not modify it).

Read:
- Round 1: `notes/decisions/rust_port/advisor/round32_code_review_sol_r1.md` (your predecessor's FIX: B1-B8, the
  19 open-point rulings, should-fix items) and the fix briefs `round32/fix_brief_A.md`, `round32/fix_brief_B.md`
  (on branch `round32`, root `/home/lostcase/.t3/worktrees/balatro_rl/round32`).
- The frozen plan `notes/decisions/rust_port/round32_plan.md` (v4, sha256 3945a7c15515f20f...) and amendment
  `round32/amendment_A1.md` (v2, sha256 3c0efa45...).
- The fix reports: the "Fix A" section of `round32/build_report.md` (contract for fix B, item by item, smoke on real
  captures, open points 1-15) and `round32/fix_report_B.md` (open points 1-13), both on `t3/round32-fixes`.
- The diff: `git diff eabbfa947..ad3b532b2` (what the fixes changed) and `git diff round32...ad3b532b2` (the whole
  build).

Review, in order:
1. **Each r1 blocking item B1-B8 and each r1 FIX ruling (points 1, 5, 8, 10, 12, 13, 14) and should-fix item:**
   RESOLVED, or still open with file:line and the required change. Check the claims against the code and, where
   cheap, by running a test or probe; do not take the reports' word.
2. **Integration of the two halves.** Fix B was written against fix A's published contract (`read_prefix`,
   `accepted_games`, coverage field names, row fields) in a separate branch. Does the merged code agree on both
   sides (names, types, weights, blocked-field semantics)? Fix B open point 13 reported 21 of fix A's coverage tests
   failing in a scratch tree; they pass on the merged branch (198 passed), say whether that resolves it.
3. **Amendment A1 v2** as written in the resolver.
4. **New interpretation points.** Rule on each: ACCEPT (consistent with the frozen text), FIX (with the change), or
   AMENDMENT NEEDED (the frozen text is silent or ambiguous and the choice could change a gate, an exposure value or
   an admitted game; give the text you would freeze).
   - Fix A open points 2 (disk margin, heartbeat, settling rule), 3 (a crashed worker invalidates the run), 5
     (masks computed through loop-supplied functions inside the isolation assert, vs the plan's "masks the loop
     already holds"), 7 (coverage reported but not gating identity; the prefix file blocks the field), 12, 13
     (forecast refusal on the Mac too), 14, 15.
   - Fix B open points 3 (blocked non-arrival games past the prefix not added), 4 (bootstrap resamples prefix deals
     only), 5 (2.0236-style ratio below k = 500), 6 (K11 list share above 1), 7 (phase-specific weights and
     denominators), 8 (W_1 bounds and the roster test), 9 (the possible count is an upper bound), 10, 11.
5. **What is still missing before Phase 1 capture can start**, and separately **what is missing before the Phase 1
   gates can be computed**. Known: no Phase 1 driver yet (fix B open point 2: read the prefix and accepted games,
   build each rule's acceptance, call the table, estimates and readouts); the coordinator plans to build it while
   the identity batch runs and have it reviewed before any count is read. Say if that order is unsafe.

Verdict: `PASS` (run the identity batch at this head), or `FIX` with a numbered list of required changes (file:line,
reason), blocking separated from should-fix, plus any AMENDMENT NEEDED items with proposed verbatim text.

Limits: read-only for the repository; no commits; you may run the tests and small probes (at most 4 cores,
`nice -n 10`, Python `/home/lostcase/.cache/jdvenvs/py-rust023/bin/python`; the machine is loaded by other work, so
keep probes short). A capture of at most 2 games from `round32/lists/identity30.tsv` if you need one, written under
`/tmp/round32_cr_sol2/` and never into the shared ledger at `~/personal_projects/balatro_rl/runs/round32_phase1/`
(if the dispatcher insists on that ledger, do not run it; call the capture functions directly). No Mac access.
Scratch under `/tmp/round32_cr_sol2/`.

Output: `notes/decisions/rust_port/advisor/round32_code_review_sol_r2.md` under
`/home/lostcase/.t3/worktrees/balatro_rl/round32` (do not commit). First line exactly `PASS` or `FIX`.
