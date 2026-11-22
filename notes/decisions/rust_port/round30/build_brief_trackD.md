# Round 30 Stage F build brief: Track D (F1, F2, F4)

Goal: run the frozen Round 30 Stage F plan's Track D and report its go-forward gates, so the thread can decide
whether Director's Cut (DC) goes to a Stage A plan. The plan is
`notes/decisions/rust_port/round30/facts_plan.md` (frozen; sha256 in the campaign-log freeze row). Follow it exactly.
Any deviation is a stop and a report to the thread, never a quiet change.

## Setup
- Make your own worktree: `git -C /home/lostcase/personal_projects/balatro_rl worktree add -b round30-trackD
  /home/lostcase/.t3/worktrees/balatro_rl/round30-trackD origin/round30`. Work, commit and push there only (branch
  `round30-trackD`). The thread merges. Never touch the home checkout except to read `archive/`.
- Python: `/home/lostcase/.cache/jdvenvs/py-rust023/bin/python` (or `.venvs/py-rust023` if present in the worktree).
  jackdaw source: `/home/lostcase/personal_projects/jackdaw-wt/score-api-023`. Run CPU jobs with `nice -n 10`, at most
  6 cores. Linux only: no Mac games. Reading the shop19 probe records on the Mac by ssh (`ssh mac`, read-only) or
  copying its 36 files to the worktree's job folder by explicit list with sha256 is allowed.

## Work, in order (each step ends in a check)
1. **Pre-read block check** (plan F1 "Blocks"): confirm 983000-985999 is unplayed and unreserved on both machines
   (data folders, run folders, archives, campaign log; the `round29/facts/data_facts.py` scan method). Apply the
   fallback rule if needed. Commit the result before generating any list.
2. **F1 lists**: engine method and replica method (model prerequisites and the in-shop exclusion,
   `pools.rs:238-244`), for 932000-932299, 980000-980999 and the candidate block; record engine provenance. Tests for
   both methods (agreement on a few deals; a known probe cell). Then validity checks 1-3 exactly as written, each
   PASS/FAIL with counts; cells checked per ante; the candidate-block share.
3. **F2**: the engine-level probe, items 1-5 (each a PASS/FAIL with the Lua line citations), on one deal outside every
   verdict and reserved block (name it and check it is unused). Items 6-7 as a written build-item list for the DC
   plan. Item 8 (owned-voucher bit) is descriptive: do it only if the shop13c finals are on Linux (find them through
   `notes/decisions/disk/backup/` lists and `archive/`; check sha256); otherwise record it as deferred to the DC plan.
4. **F4**: the exact definition in the plan (LHF world from `data/round29_lhf_980000/pairs.csv` plus the archived
   checkpoints in `archive/round29/out/`; purchase at the first qualifying shop entry with `dollars_in` >= $35; reroll
   needs `entry_dollars` >= $20 at the Ante 8 Boss; loss rates; equal-weighted replacements; (a) in-sample and (b) the
   Round 27 LH2RR78AOa4 cross-block sensitivity from `data/round27_rr78_966000/`; gate = the smaller, unrounded).
   Report every count the plan names, including per-copy predicted rerolls.
5. **Readout**: `notes/decisions/rust_port/round30/facts/trackD.md` (plain language, every number with its file and
   command) and a machine-readable `trackD.json` with each gate's value and PASS/FAIL. Scripts under
   `scripts/round30_*.py`; outputs under `notes/decisions/rust_port/round30/facts/`.

## Rules
- No agent game under any DC rule, no game on the candidate block, no training, no change to `native/` or to any
  frozen route, existing arm or baseline file. Joker reorder rule and AO2 rule untouched.
- Do not delete anything outside your own scratch and job folders.
- Run `notes/minimum_tests.md` items that your change touches, plus your new tests.
- Commit and push the branch when done. Final reply: branch, head SHA, each gate PASS/FAIL with its value, and any
  deviation or stop.
