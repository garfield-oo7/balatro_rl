# Handoff (written 23 Oct 2026, 23:55 SGT, by the run09/run10 campaign thread)

Follow `notes/campaign_protocol.md`. Campaign log: `notes/decisions/run09_campaign.tsv` (read its last 30 rows).

## Experiment in flight: run10
Pre-registration `notes/decisions/run10_preregistration.md` (frozen), with amendments 3 to 5 in the log:
two seeds side by side (3); seed 2 stopped at 1M and reported, seed 6 added, verdict over seeds 1, 3, 4, 5, 6 (4);
seeds 5 and 6 resumed from checkpoints after the 22 Oct 18:39 SGT reboot (5).

**Running (systemd user units):**
| unit | job | state at handoff | expected end (SGT) |
|---|---|---|---|
| run10-resume-s5 | run10_s5 training, resumed at 3.15M | 3.18M steps, ~110 steps/s | ~05:00 24 Oct |
| run10-resume-s6 | run10_s6 training, resumed at 3.50M | 3.53M steps, ~104 steps/s | ~04:00 24 Oct |
| run10-eval-queue | plain rows + shop C panel for seeds 5 and 6 as each finishes | waiting | ~1.5 h after each seed |
| balatro-site | results pages on the tailnet, http://lostcase.taile462c1.ts.net:8080/ | running | |

**Finished, per seed, shop C panel minus the paired run07 + C** (data/jackdaw_ca0c061/eval_summary.csv):
seed 1 +0.17 +/- 0.44 (11.38), seed 4 -0.07 +/- 0.41 (11.14), seed 3 +0.38 +/- 0.43 (11.76). Plain rows 7.70,
7.59, 7.76. Seed 2 stopped at 1M (pack-opening and joker-selling habit; notes/decisions/advisor/run10_s2_stop.md).
Advisor's expected verdict: no measured difference, and less robust than run07 if another seed stops.

## Next steps, in order
1. When the queue has evaluated seeds 5 and 6: advisor round on each (owner's standing rule), then the run10
   verdict under amendment 4 (`scripted_shop.py --run run10 --arms A C --versus run07` prints it over the five
   recorded seeds once all are recorded; check the seed list is 1, 3, 4, 5, 6).
2. Close run09 and run10 per AGENTS.md "After every training run": notebook entries (entry 31 run09 arms A and B;
   entry 32 run10; recorded rows already cite those numbers), README rows, results page rebuild, curve export.
   Not yet written: no notebook entry or README row exists for run09 or run10.
3. Run09 arm B's board-matched readout is incomplete: `logs/armB_readouts.sh` was paused, then killed by the
   reboot. It resumes from `runs/board_matched_run09m/` (230 chunks done): rerun only its last command
   (`board_matched.py --fatal run07 --players run09m run07 --out data/jackdaw_ca0c061/board_matched_run09m
   --ckpt runs/board_matched_run09m`), 3 workers, after run10's training ends. Failure analysis is done
   (data/jackdaw_ca0c061/failure_analysis/run09m_s*+shopC.csv).
4. Show-me-your-work close for the campaign: audit the log against the transcript, independent trail review,
   "Attention" section to the owner.
5. Next experiment: teacher01. Draft `notes/decisions/teacher01_preregistration_DRAFT.md`; tooling built and
   tested (`scripts/record_teacher.py`, `scripts/train_bc.py`, tests/test_teacher_route.py). Its own thread.

## Open decisions waiting on the owner
- teacher01: number of student seeds (advisor: three, on ~30,000 decisions); PPO fine-tune now or as a follow-up
  (advisor: follow-up); one shared dataset or one per seed; record on the MacBook in parallel or after run10.
- Optional: continue two finished run10 seeds from 5M to 10M to test whether more steps alone break the
  11.1 to 11.8 band every PPO recipe reaches with shop C.

## Standing owner instructions
- After every finished training run and every finished evaluation, an advisor round (protocol step 6).
- Times to the owner in SGT. Push to GitHub only when asked (last push: d961630 on 20 Oct; everything since is
  local).
- Experiment decisions go to the owner; the crash contingency is pre-approved.

## Unusual on the box
- Background jobs do not survive a reboot (22 Oct). Make the remaining units restartable or check `uptime -s`
  after any silence.
- Balatro.exe processes (not started by the campaign) appeared on 21 Oct and took 1 to 2.4 cores; check `top`
  before reading a throughput number.
- Branch `run10-speedup` holds the merged speed-up commit; `runs/run10diag1M_s1`, `_s2` are symlinks used by a
  diagnostic, safe to keep.
