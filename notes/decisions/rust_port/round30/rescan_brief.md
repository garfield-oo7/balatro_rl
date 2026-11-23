# Round 30 freeze-time rescan brief: 983000-985999 (plan section 8.1)

Goal: the frozen Round 30 plan (`notes/decisions/rust_port/round30_plan.md` v4, sha256 8484b832...) section 8.1 asks
for "a dated freeze-time rescan with the Track D method", logged before any Round 30 game. Rerun Track D's step 1
block check for **983000-985999** exactly as Track D did, on both machines, and report whether the block is still
unplayed and unreserved by anything other than Round 30 itself.

## Method (reuse, do not reinvent)
- Track D's readout: `notes/decisions/rust_port/round30/facts/trackD.md` "Step 1" and `facts/block_check.{out,json}`,
  `trackD_log.tsv` row 3. Scripts: `scripts/round30_block_scan.py` (one machine; stdlib, runs on the Mac by
  `ssh mac python3 - ... < file`) and `scripts/round30_block_check.py` (refs scan, classes, verdict).
- Roots, as in `block_check.json` `scans`: Linux `/home/lostcase/personal_projects/balatro_rl`,
  `/home/lostcase/balatro_backup`, `/home/lostcase/.config/systemd/user`, and the untracked, ignored and modified files
  of every T3 worktree (rebuild the list the way Track D built
  `~/.t3/worktrees/balatro_rl/round30-trackD/jobs/round30_trackD/block_scan/linux_worktree_untracked.lst`; read that
  file and the trackD worktree's history to see how). Mac `/Users/garfield007/personal_projects/balatro_rl`,
  `/Users/garfield007/balatro_backup`, `/Users/garfield007/jru`.
- Run the scans with `nice -n 10` (Linux) and as a read over ssh (Mac; not a training or evaluation job, so no power
  check is needed). Long scans: run them so your turn is not tied to them (a systemd user unit or background job), and
  wait on the output.

## Classifying hits
New hits since Track D (22 Nov 23:05Z) are expected from today's Round 30 files: the frozen plan and its council
reviews, the power check, lab notebook entry 69, the handoff, the campaign log, the shop26 Stage C draft naming the
block as Round 30's. Explain each new hit by its file and why it is not a play or a reservation by another round.
Do not widen `CLASSES` silently: either add a named class with a reason in your readout, or list the hit by hand.
Any hit that shows a game played on, or another round reserving, a deal in 983000-985999 is a FAIL: stop and report.

## Output
- `notes/decisions/rust_port/round30/facts/block_rescan_freeze.{out,json}` and a short
  `facts/block_rescan_freeze.md` (date and time in UTC and SGT, the roots and counts, new hits by class, verdict).
- Commit and push your branch only (the thread merges). Final reply: branch, head SHA, verdict, new-hit counts by class.

## Rules
Read-only on everything except your outputs and your own scratch folder. No games, no training, nothing deleted.
