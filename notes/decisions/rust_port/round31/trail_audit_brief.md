# Round 31 trail audit brief (show-me-your-work, close-out step 7)

**Goal.** Check that Round 31's decision trail is honest and complete before the fresh Sol trail review reads it: every
row's evidence resolves, every stated hash and number matches its source, and the write-up says what the record says.

**Where.** Worktree `/home/lostcase/.t3/worktrees/balatro_rl/round31-notes`, branch `round31` (read the head you find;
it is pushed). Trail: `notes/decisions/jackdaw_rust_upgrade_campaign.tsv` lines 1118-1160 (the Round 31 lever council
rows 1118-1122, then the Round 31 thread from its start row 1124, then the close-out rows from 1156). Lines 1120, 1123,
1126-1127 and 1145 belong to other threads (Round 30 close-out, shop26 Stage C): check them for evidence only.

**Read first.** `.claude/skills/show-me-your-work/SKILL.md` (in the project home `~/personal_projects/balatro_rl`);
`notes/campaign_protocol.md`; Round 30's audit `notes/decisions/rust_port/round30/trail_audit.md` (same format).

**Check.**
1. Every file and commit pointer in each row resolves (`git cat-file`, `git show`), at the commit the row names where
   one is named.
2. Every sha256 stated in a row or in `round31/facts/*.md`, `round31/build_report.md` and the plan matches the file
   (every git version where the file changed).
3. Result numbers in rows match `round31/facts/{stageF.md,stageP.md,pilot_check.json,go_rule.out,f6_check.json,
   f5_d16.json,f8_receipt.json}` and `round31/closeout/closeout_facts.json`.
4. Rerun `scripts/round31_closeout.py` with `--csv` and `--facts` pointed into a scratch folder (Linux Python
   `~/.cache/jdvenvs/py-rust023/bin/python`, `--pilot ~/balatro_backup/from_mac/round31/out/pilot`, run under `nice -n
   10`, about 20 s): its outputs must equal the committed `data/round31_ld_980000/pairs.csv` and
   `round31/closeout/closeout_facts.json`.
5. The write-up against the record: lab-notebook entry 71 (`site/lab_notebook.html`, id `round31-ld-pilot`), the
   Round 31 card text in `scripts/build_results_page.py` (`round31_table`), the README Round 31 row, and
   `data/round31_ld_980000/README.md`. Every number must trace to a committed file; say which.
6. Timing: rows 1154-1155 had wrong timestamps (corrected in row 1160). Check the other Round 31 rows' timestamps
   against their commits, and whether the verdict council's seats (brief committed 10:17 SGT, Sol note 10:20, Opus
   10:24) could have done the work their notes describe in that time, or were launched earlier. Report what the files
   show; do not guess.
7. The Mac files a row cites (`jobs/round31/out/...`) can be checked on Linux from the second copy
   `~/balatro_backup/from_mac/round31/` (same relative paths under `out/`).

**Limits.** Read-only except your report. No commits, no games, no Mac jobs, no edits to any other file. At most 2
cores. Do not ssh to the Mac.

**Output.** Write `notes/decisions/rust_port/round31/trail_audit.md` (do not commit it): method, a table of rows checked
(rows, claim, evidence, result), then **Wrong claims** (each with the superseding text a correction row should carry),
**Write-up disagreements** (file, current text, proposed text), **Gaps** (claims with no file evidence), and **Not
checked**. Final line: `AUDIT: CLEAN` or `AUDIT: N corrections`.
