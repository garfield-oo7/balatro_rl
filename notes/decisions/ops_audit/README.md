# Ops audit, 25-26 Nov 2026: storage, time, testing

Asked by the owner on 25 Nov 2026 at about 23:20 SGT, from the shop26 Stage C run thread. The audit only read
and measured. Nothing was deleted, moved, compressed or finalized.

| File | What it holds |
|---|---|
| `storage_facts.md` | Disk use on both machines, what is and is not compressed, compression ratios, savings estimates |
| `time_audit.md` | Wall-clock for Round 31, Round 32 and shop26 Stages B and C, written by an Opus 5.5 sub-agent: games vs build, tests, reviews and idle time, plus every smoke and rerun |
| `sol_plan_r1.md` | GPT-6.2-Sol advisor plan (high effort, read-only): storage plan per machine, a reading of the time audit, ranked process changes, owner decisions |

## Findings in brief

- **Compression is partial; the big items are still plain.** Round 31's merged panels were finalized, and shop26
  C2-O's 180 recorder CSVs were gzipped at about 23:19 SGT on 25 Nov. Still plain: the tracked `data/` CSVs (the
  `data-csv-gz` branch, built 24 Nov, waits for Round 33) and the finished shop26 panels on the Mac, plus their
  11 GB copy on Linux (compressing that copy is a pending question in the shop26 Stage C close-out thread).
- **Linux:** 13 full copies of the 4 GB git-tracked `data/` folder (about 52 GB). ext4 cannot share identical
  files between copies, so each copy costs the full 4 GB. Six worktrees look finished and fully pushed (about
  25 GB). The backups hold 23 GB of plain text that gzip shrinks about 30 times.
- **Mac:** 574 GiB free, so it has no space problem. Job copies are APFS clones, so `du` overstates their real
  cost. The real bulk is about 21 GB of plain raw results. C1 is stored twice: the inadmissible first run (wrong
  Python setup, already on the close-out removal list; Mac-only, so it is the only copy) and the official rerun.
- **Time:** games took about half of Round 31 and shop26 Stages B and C. Round 32 took much longer to build: its
  Phase 2 spent 17 h with no counted game. The Mac sat idle up to about 18 h of 46 while code was built and reviewed
  (an upper bound: it assumes the Mac was available whenever no log row says otherwise).
  Smokes are cheap (each 7.5 min or less). Review loops, setup failures found at launch and a 68 h wait for the
  owner cost more.

## Who owns which clean-up

- **shop26 (Stage B and C) paths** belong to the shop26 Stage C close-out thread:
  `notes/decisions/rust_port/shop26/stageC/retention.md` on `origin/shop26-stageC-build`. That covers Mac `jobs/shop26c`,
  `jobs/shop26/build`, Linux `jobs/shop26`, `~/balatro_backup/shop26c_c2o_linux`, the C2-O compression (F1, F2) and the
  worktrees `shop26-run-…`, `shop26-stageC-…` and `shop26-stageC-build-…`. This audit proposes no removal of those paths.
  On 26 Nov this thread sent that one five possible last copies its lists did not name: Mac `jobs/shop26c/build/logs/shop26c/`
  and `build/runs/`, the git-ignored probe logs in `shop26c-run`, a sha256 check for `kk_out/`, and the cloned run07/08
  logs, which are not unique.
- **Round 32 worktrees** (`round32-r3`, `t3-7b5c…` round32-fix-c, `t3-f495…` round32-analysis) and `jobs/round32/gate` are
  for Round 32's close-out.
- What is left for an ops housekeeping round: older backup trees (`~/balatro_backup/from_mac/jru`, 20 GB), unfinalized
  older panels in the main checkout (`jobs/` aside), `.cache/jru_score_api`, and the Round 33 CSV conversion.

## Corrections after the Sol review (26 Nov)

Sol re-read `time_audit.md` and corrected these figures, which the first status reply to the owner had quoted:
- Round 32 Phase 1: counted production was about 5.1 of 19.1 h (27%). The 30% included identity runs.
- Round 32 Phase 2 scoring: forecast to finish about 02:50 SGT on 26 Nov (Round 32 log row 1296). 06:00 SGT is the end
  of the Mac hold window, not the forecast.
- shop26 Stage B: 14 council rounds plus one advisor call (not 15 council rounds).
- The 68 h wait on the owner: only about 24 h had the owner's question as the sole named blocker, and it was a question
  the owner had reserved for Stage C (planning-only approval, main:1004, 1009), not only a clash between two rules.
- The 18 h of idle Mac time is an upper bound, as above.

## Owner decisions (asked 26 Nov 2026; answers recorded below when given)

1. What did "zipping everything on Linux" refer to: the `data-csv-gz` branch, or a command you ran yourself?
2. Who approves plans and amendments: the council (Autonomy rule), or the owner at every freeze? Recommended: the
   council, with the owner's reserved decisions listed.
3. Machine policy for future stages: Mac first, with a Linux fallback only when the plan qualifies it beforehand?
   Or Mac only? Recommended: Mac first.
4. Try for the next two passes: the three-round review cap, one final smoke per changed launch path, a pre-launch
   check script and a ready Mac job queue? Recommended: yes, and measure the result.
5. Mac storage: compress finished panels at each close-out, starting with shop26, and leave old files for later?
   Or a bulk pass now? Recommended: at close-outs.
6. One housekeeping approval round with exact path lists (finished worktrees, finalizing C2-O and C1, and a
   decision on the inadmissible C1 run, which is the only copy)? Or only the Round 33 CSV conversion? Recommended:
   one round.
7. Land `data-csv-gz` at the start of Round 33 as planned, or earlier? Recommended: as planned.
