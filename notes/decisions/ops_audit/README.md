# Ops audit, 25-26 Nov 2026: storage, time, testing

Asked by the owner on 25 Nov 2026 at about 23:20 SGT, from the shop26 Stage C run thread. The audit only read
and measured. Nothing was deleted, moved, compressed or finalized.

| File | What it holds |
|---|---|
| `storage_facts.md` | Disk use on both machines, what is and is not compressed, compression ratios, savings estimates |
| `time_audit.md` | Wall-clock for Round 31, Round 32 and shop26 Stages B and C, written by an Opus 5.5 sub-agent: games vs build, tests, reviews and idle time, plus every smoke and rerun |
| `sol_plan_r1.md` | GPT-6.2-Sol advisor plan (high effort, read-only): storage plan per machine, a reading of the time audit, ranked process changes, owner decisions |

## Findings in brief

- **Nothing is compressed yet.** The `data-csv-gz` branch (24 Nov) is built but waits for Round 33. The finished
  shop26 panels are still plain JSON on the Mac, and an 11 GB plain copy of them was rsynced to Linux.
- **Linux:** 13 full copies of the 4 GB git-tracked `data/` folder (about 52 GB). ext4 cannot share identical
  files between copies, so each copy costs the full 4 GB. Six worktrees look finished and fully pushed (about
  25 GB). The backups hold 23 GB of plain text that gzip shrinks about 30 times.
- **Mac:** 574 GiB free, so it has no space problem. Job copies are APFS clones, so `du` overstates their real
  cost. The real bulk is about 21 GB of plain raw results. C1 is stored twice: the rejected first run and the
  official rerun.
- **Time:** games took about half of Round 31 and shop26 Stages B and C. Round 32 took much longer to build: its
  Phase 2 spent 17 h with no counted game. The Mac sat idle about 18 h of 46 while code was built and reviewed.
  Smokes are cheap (each 7.5 min or less). Review loops, setup failures found at launch and a 68 h wait for the
  owner cost more.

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
6. One housekeeping approval round with exact path lists (finished worktrees, finalizing C2-O and C1, the
   rejected C1 run)? Or only the Round 33 CSV conversion? Recommended: one round.
7. Land `data-csv-gz` at the start of Round 33 as planned, or earlier? Recommended: as planned.
