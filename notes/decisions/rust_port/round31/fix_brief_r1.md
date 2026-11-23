# Round 31 build fix round 1 brief

**Goal.** Make the Round 31 LD build pass a fresh code review, so Stage F can run. Fix every blocking item and every
should-fix item in the Sol code review `notes/decisions/rust_port/advisor/round31_code_review_sol_r1.md`, on top of
branch `t3/round31-ld-build` (f53c8c9f2). Nothing else changes.

**Read first.** The original build brief `round31/build_brief.md` (its rules all still apply: pinned files unedited,
no games, no Mac jobs, fixtures only); the frozen plan `round31_plan.md` v3 and `round31/amendment_A1.md`; the
builder's report `round31/build_report.md` on the build branch; then the Sol review in full.

**What to fix** (the review's numbering; the review gives file:line and the fix for each):
1. The comparator must not pass incomplete or changed pre-cut evidence: all played-LHF fields and streams required,
   steps on both sides where the archive has them, exactly one cut row, fills normalised only for absent or zero-only
   LHF summaries with zero F activity through the cut; fixtures for a missing stream, a changed summary, a malformed
   prefix.
2. F3(c) coverage: a one-to-one join of LD rows to archived candidates through and including the cut (or the whole
   zero-action replay), bound to the archive's candidate fields, baseline play and paired control hand; live class and
   route rules applied by the checker, not trusted from the replay; finite U on supported plain rows; preview equality
   on static boards in the shadow; named decline reason and control action on no-bound rows; coverage enforced in the
   per-game gate for shadow, smoke and pilot; `live_ld_failures` rejects actions on an excluded board; actions bound to
   execution evidence; the archive LHF markers validated in `round31_lists.py` before the screen uses them.
3. Stops 8 and 9: read the terminal record directly (catch "truncated by a step cap"); reject missing or inconsistent
   termination records; keep stop 8 and stop 9 distinct in the ledger and reports; a live invariant check on LD's
   scorer inputs with a failing fixture.
4. The deadline: bound each wait by remaining active time, check it before every dispatch, record commit and
   checker-pass times so a late record cannot complete the run, terminate workers at expiry even mid-check; the
   accepted ledger and its record hashes are authoritative for rechecks and merge (raw `ckpt/` files from terminated
   jobs are diagnostics only).
5. Power: one gating sample per cell opening applied before dispatch; stop and continue signals timestamped on the
   game clock; F5's timed invocations under the same supervision with overlap-only pause correction; tests for a
   cell-opening transition and an in-progress F5 transition.
6. F5's D = 8 fallback checks correctness and reproducibility at D = 8 (not equality with the D = 16 capture); a
   checked, bound F8 receipt (R and r computed by a tool from the checked 36-game smoke set and complete timing,
   the plan's formula, f = 1.42, S = 155,686 s, the 7.0 h start gate) that the pilot launcher requires, together with
   the F6 shadow set, the smoke's head and LD config, W = 12 and the 8.0 h cap on the Mac, and a frozen launch
   amendment for any Linux smoke or pilot; trace presence and completeness required before the repeat check.
7. F3(a-b) fixtures that activate the claimed effect: The Tooth's charge and The Ox's reset feeding a money-sensitive
   joker, a non-Hook play that triggers Matador, Bootstraps with each money-roll source as well as Bull; assert the
   money changes the intended score component.
Should-fix: complete readouts (distinct deals, per-game discards, truncations, failed or missing records by cell and
copy; validated pause-corrected timings; refuse decision inputs from incomplete timing; reuse
`round30_check.py:1225-1248` for the matched denominators); bind each record's identity to the launched host pin, list
and baseline thresholds; per-game AO stream checks plus the aggregate changed-reorder gate; record hashes verified on
read and merge; real engine steps on scripted RR and AO trace entries and a contiguous-trace check in the production
gate, with a driver fixture through a scripted shop action and a regular NextRound before a cut; the remaining
baseline decision fields in `ld_log` or an explicit join.

**Rules.** Failing test first for each item, then the fix. Small verified commits on a new branch
`t3/round31-ld-fix1` started from `origin/t3/round31-ld-build`; push it; never merge into round31,
jackdaw-rust-upgrade or main. Run tests with at most 4 cores, `nice -n 10`, Python
`/home/lostcase/.cache/jdvenvs/py-rust023/bin/python`. If a fix cannot be built as the review asks, stop that item,
write why with evidence, and continue. Append a "Fix round 1" section to `round31/build_report.md` mapping each review
item to its commit and test. End with branch, head SHA and test results.
