# Round 31 fresh Sol trail review brief (close-out, protocol step 7)

**Goal.** An independent check, by a reviewer who did none of the work, that Round 31's record and write-up are honest,
complete and ready to close, before the owner reads it. Look for anything that overstates, hides or misreports.

**Where.** Worktree `/home/lostcase/.t3/worktrees/balatro_rl/round31-notes`, branch `round31` (commit a889ef168 or
later, pushed).

**Read.**
- The frozen plan `notes/decisions/rust_port/round31_plan.md` (v3, sha256 9999c71a...), `round31/amendment_A1.md`,
  `round31/lever_decision.md`.
- Results: `round31/facts/stageF.md`, `stageP.md`, `pilot_check.json`, `go_rule.py`/`.out`; the verdict notes
  `advisor/round31_verdict_{sol,opus}_r1.md`.
- Close-out: `scripts/round31_closeout.py`, `round31/closeout/closeout_facts.json`, `round31/closeout/pilot_check_linux.json`,
  `data/round31_ld_980000/{pairs.csv,README.md}`, `round31/retention.md`, `round31/trail_audit.md` (the show-me-your-work
  audit; its fixes are applied in a889ef168).
- Write-up: lab-notebook entry 71 (`site/lab_notebook.html`, id `round31-ld-pilot`), the Round 31 card
  (`scripts/build_results_page.py` `round31_table`), the README Round 31 row.
- The campaign log `notes/decisions/jackdaw_rust_upgrade_campaign.tsv` rows 1118 to the end.
- Raw records on Linux: `/home/lostcase/balatro_backup/from_mac/round31/out/` (second copy of the Mac outs); the
  Round 29 world `/home/lostcase/personal_projects/balatro_rl/archive/round29/out/`.

**Questions.**
1. Does the verdict (adopt nothing) follow from the frozen go rule and the record? Any validity stop or gate misread?
2. Does entry 71 (and the card and README row) say only what the data supports? In particular the claims that LD
   "cannot cost a blind or a win", the failure analysis ("the gap is in the deck the shop builds, not in the last
   hand"), the U/need readings (U is an upper bound) and the next-step hypothesis.
3. Is the storage step sound: merge and finalize on the panels only, raw records unchanged, archive and second copies
   checked, and is the removal request in `retention.md` safe (no last copy removed, every worktree clean and on
   origin)?
4. Are the audit's corrections right and complete? Anything it missed?

**Limits.** Read-only: no edits, no commits, no games, no Mac access. At most 2 cores of small diagnostics
(`/home/lostcase/.cache/jdvenvs/py-rust023/bin/python`, `nice -n 10`); scratch only under `/tmp/round31_trail_sol/`.

**Output.** `notes/decisions/rust_port/advisor/round31_trail_review_sol.md` (do not commit): first line `TRAIL: PASS` or
`TRAIL: NEEDS FIXES`; sections Blocking (each with the exact replacement text), Should-fix, **Attention** (what the
owner should look at first, in plain language), What I verified, Not checked.
