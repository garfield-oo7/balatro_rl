# Round 30 code review, round 1: brief (fresh Sol reviewer)

You are a fresh code reviewer (GPT-6.2-Sol) for the balatro_rl Round 30 build. You did not write the code.

## Repository and limits
- Review the build branch `t3/round30-shop-build` at head f66ff31509dd3ecc8a9ddcd8e8f710d5d5547be2, checked out at
  `/home/lostcase/.t3/worktrees/balatro_rl/t3-2ea02a7f-fbf73408ad0ca5ba`. Diff base: `origin/round30` (merge base
  2a5dc7697 or later); the code changes start at 2e2fd8c61.
- Read-only: no edits other than your one output file, no git commits, no games on 983000-985999 or 953000-955999, no
  training. You may run the unit tests (`/home/lostcase/.cache/jdvenvs/py-rust023/bin/python -m pytest -q
  tests/test_round30.py tests/test_round30_check.py tests/test_ao_rule.py`) and small diagnostics on at most 2 cores;
  short real-game checks only on spent deals 980000-980999 or probe deal 988006.
- Write your review to `/home/lostcase/.t3/worktrees/balatro_rl/round30-notes/notes/decisions/rust_port/advisor/round30_code_review_sol_r1.md`.

## What the code must do
The frozen plan `notes/decisions/rust_port/round30_plan.md` v4 (sha256 8484b832...) as amended by
`notes/decisions/rust_port/round30/amendment_A1.md` (in effect, sha256 33b514f4...; A1 wins where they differ). The build
report `notes/decisions/rust_port/round30/build_report.md` maps each plan item to file:line and lists 11 deviations and
open points.

## Judge
1. Does the code implement the plan and A1 exactly: the DC rule (3.1-3.6, A1.1-A1.4), the Python reroll route and its
   pre-check, the hidden bit at the policy boundary, accounting and the row invariant, the routes, admission and
   permissions (section 10), the checker's gates, lists, sizing (7.6, exact M), readout and verdict (8.5-8.8), and the
   tests D1-D7b?
2. Any defect that would make a smoke, Stage A or Stage B result wrong: honesty (the rule reads only public
   information; never Retcon), identity (the control's decisions and states unchanged), prefix comparison, lists,
   accounting, permissions, sizing arithmetic, verdict order.
3. The 11 deviations and open points in the build report: accept, or say what must change. Item 5 (formats the checker
   defines that the plan does not spell out) and item 2 (control logging under a Round 30 admission) in particular.
4. Whether the baseline integrity claims hold (no diff since f6b0baa46 to native/, the listed files and V2_SOURCES;
   obs v2 digest 7d6e2895...).

## Output
Verdict line `CODE: PASS` or `CODE: NEEDS FIXES`; numbered blocking defects (file:line, the failure, the fix);
should-fix items; your answers on the 11 deviations; what you ran and what you could not check. At most three review
rounds; round 3 may block only on a defect that would make a smoke, Stage A or Stage B result wrong.
