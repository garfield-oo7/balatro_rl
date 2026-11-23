# Round 31 build fix round 2 brief

**Goal.** Make the Round 31 LD build pass the next fresh code review, so Stage F can run. Fix every blocking and
should-fix item of `notes/decisions/rust_port/advisor/round31_code_review_sol_r2.md`, on top of branch
`t3/round31-ld-fix1` (68308bc7e). Nothing else changes.

**Read first.** `round31/build_brief.md` (its rules still apply: pinned files unedited, no games, no Mac jobs, fixtures
only), `round31_plan.md` v3 FROZEN, `round31/amendment_A1.md`, `round31/fix_brief_r1.md`, the round 1 review
`advisor/round31_code_review_sol_r1.md`, `round31/build_report.md` on the fix branch, then the round 2 review in full.
The reviewer's reproduction logs are under `/tmp/round31_cr_sol2/` (repro.log, small_repro.log, fallback_guard.log,
f5_count.log, worker_recheck.log); turn each counterexample into a failing test first.

**Coordinator decisions for items 5 and 6** (take these; do not build the alternatives):
- **Item 5, Linux.** The Linux smoke and pilot **refuse to launch** in this build, with a clear message naming the plan
  section 4 Machine rule. A Linux launch path is built only if a later frozen amendment specifies it. Remove the
  "FROZEN file with a launch line" acceptance. The Linux shadow run (F6) and F5 are unaffected.
- **Item 6, the D = 8 / exclusion route.** An F5 change of D, or any F3 exclusion, requires a **fresh F6 shadow run at
  the amended head and LD config** before F8; F8 checks the shadow run at the current head and config exactly, as it
  does now. Make that rule explicit in the F8 preflight's refusal message and in the build report. Also make F5's
  D = 8 retime verify that `chosen` follows the frozen score and tie rule (plan section 2 action items 1-3).

**The other blocking items** (the review gives file:line and the fix): 1 bind every acted LD row (unique step,
supported plain decision, chosen target equals the executed discard, an execution record at that step with the action
index and target; route and trigger guards on post-cut rows; archive totals still scoped through the cut as A1 says);
2 count every LH row at the cut, `lhf_aside` included, exactly one matching decision; 3 the active deadline enforced
independently of power probes, record reads and checks (a probe timeout that fails closed for dispatch; pause and
resume during checks; active time for the commit and check cutoff; slow-probe and pause-during-check tests); 4
validate the timing that prices F8 (complete pause intervals, active time reconstructed from their overlap, the
accepted ledger reconciled with the manifest; at preflight both actual ledger hashes, a finite R at most 7.0 h, the
bound cap; the record platform against its manifest; the same validation in standalone readouts).

**Should-fix:** stop numbers preserved in the standalone report (ledger stops 5-7 not shown as 8; truncations from
rejected records counted; `ScoreGuardError` as stop 9; `engine_steps` required in the trace gate; complete smoke and
shadow inputs required for a standalone pilot verdict); `cap_torch_threads` in the persistent workers, fixed across
smoke and pilot; F5 records the actual launch power sample and its JSON pass flag includes correctness mismatches; the
stop-classification test waits for worker readiness instead of a fixed polling window.

**Rules.** Failing test first for each item, then the fix. New branch `t3/round31-ld-fix2` from
`origin/t3/round31-ld-fix1`; small verified commits; push it; never merge into round31, jackdaw-rust-upgrade or main.
At most 4 cores, `nice -n 10`, Python `/home/lostcase/.cache/jdvenvs/py-rust023/bin/python`. Keep the fix to these
items: no new features, and remove code rather than add layers where you can. If an item cannot be built as asked,
stop it, write why with evidence, continue. Append a "Fix round 2" section to `round31/build_report.md` mapping each
item to its commit and test. End with branch, head SHA and test results (run the full Round 31 suite twice in a row
to show the worker tests are not timing-flaky).
