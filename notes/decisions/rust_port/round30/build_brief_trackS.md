# Round 30 Stage F build brief: Track S (the bounded Ante 7-8 trace)

Goal: run the frozen Round 30 Stage F plan's Track S: one joined readout and one mechanism brief on the Round 29
Stage B Ante 7-8 losses, and apply the plan's mechanical candidate rule. The plan is
`notes/decisions/rust_port/round30/facts_plan.md` (frozen; sha256 in the campaign-log freeze row), section 3. Follow
it exactly. Cap: about one working day of Linux time.

## Setup
- Make your own worktree: `git -C /home/lostcase/personal_projects/balatro_rl worktree add -b round30-trackS
  /home/lostcase/.t3/worktrees/balatro_rl/round30-trackS origin/round30`. Work, commit and push there only (branch
  `round30-trackS`). The thread merges. Never touch the home checkout except to read `archive/`.
- Data: `archive/round29/out/` in `/home/lostcase/personal_projects/balatro_rl` (per-game checkpoints: blinds, hands,
  events, visits, rr_log, ao_log, lh_log; layout in `notes/decisions/rust_port/round29/retention.md`) and
  `data/round29_lhf_980000/pairs.csv` (the LHF world: the played LHF game where present, else the control fill).
  Name the world (LHF or control) beside every number. Python: `/home/lostcase/.cache/jdvenvs/py-rust023/bin/python`
  or system `python3`; `nice -n 10`, at most 2 cores.

## Work
1. The readout: Ante 7 Big Blind and Ante 8 losses with clears in the denominator; entry hands, discards, cash, board
   and its changes, the highest hand score against the target; the preceding Ante 6-7 shop decisions with their
   recorded RR evaluations. Count unknowns (no offer menu, no pre-action snapshot); do not guess.
2. The mechanism brief: what the records show and do not show. A description, not a cause.
3. The candidate rule (plan section 3, items 1-4), applied mechanically. If a trigger qualifies, write it with f_save
   and f_risk and their basis for a council to judge; do not advance it yourself. If none qualifies, say so.
4. Outputs: `notes/decisions/rust_port/round30/facts/trackS.md` and `trackS.json`; scripts `scripts/round30_tracks*.py`.
   Every number with its file and command.

## Rules
- No games, no training, no code changes outside your new scripts. Do not delete anything outside your scratch.
- Commit and push the branch when done. Final reply: branch, head SHA, the candidate-rule result, and any deviation.
