# v3.0 night 1 (the night of 12-13 Dec 2026, until 08:00 SGT on 13 Dec; launch as soon as the gates pass)

Owner approval: job list (a), 13 Dec 2026 ("approved"), on condition of an Astra 6.3 blockers-only review of fix round 1
and this plan (`notes/decisions/advisor/v3_build_review_astra_r2.md`). Machine: the MacBook only (`ssh mac`), on AC power.
Executed by a separate run thread (Opus 5.5, high), per `notes/campaign_protocol.md`.

Code: `v3-build` at the head named in the run thread's brief (after fix round 1 and the logging fix below). Mac home
`~/personal_projects/balatro_rl`; setup `.venvs/py-v3` (Python 3.13, requirements-rust, maturin 1.16.0, official jackdaw
0.2.3 wheel from `.venvs/wheels`, torch 2.14.1); jackdaw source bundle `archive/jru/native_obs/jd_cb107f4.bundle`.

## Jobs, in order

| # | Job | Command (from the job copy `jobs/v3/run`) | Pass |
|---|---|---|---|
| 0 | Preflight | `pmset -g batt`; `python scripts/machine.py`; `git rev-parse HEAD` = brief's head; `df -h ~` | AC power; head matches; > 50 GB free |
| 1 | Job copy + native build | job copy recipe in `notes/decisions/disk/move_home.md` (APFS clone of the pushed head into `jobs/v3/run`); `native/fetch_jackdaw.sh ~/personal_projects/balatro_rl/archive/jru/native_obs/jd_cb107f4.bundle`; `cd native && VIRTUAL_ENV=$H PATH=$H/bin:$HOME/.cargo/bin:/opt/homebrew/bin:$PATH maturin develop --release --uv` (H = `<home>/.venvs/py-v3`, a uv venv without pip) | module imports; sha256 of the built `.so` recorded in the launch log |
| 2 | A10 Mac unit tests | `pytest -q -p no:cacheprovider tests/test_v3_*.py tests/test_ao_rule.py` plus `notes/minimum_tests.md` | all pass (skips listed) |
| 3 | S1 completeness | `nice python notes/decisions/v3/s1/completeness.py --n 500 --out notes/decisions/v3/s1/completeness_500.json` | 0 missing legal actions; 0 overflow |
| 4 | Train 3 copies of v3.0 | the `RECIPE` in `tests/test_v3_trainer.py` with `--seed K --run-name v3_0_sK` (K = 1, 2, 3) plus `--keep-ckpt-at 500000`; each under `nohup perl -e 'setpgrp(0,0); exec @ARGV' caffeinate -i env TZ=Asia/Singapore python ...` (the Mac's clock is IST; `--stop-at` reads local time, so without TZ 07:40 would mean 10:10 SGT), log to `jobs/v3/run/logs/v3_0_sK.log` | gate A6 below |
| 5 | Trial eval of copy 1 at 500k | `python scripts/v3_eval.py --models runs/<engine>/v3_0_s1/ckpt/ppo_<first >= 500000>_steps.zip --block V3_DEV --n 10 --out eval/trial_500k --workers 1` (from the job root; load the zip only after its sha256 line is in the run's `artifacts.jsonl`, since SB3 writes the zip in place after the bundle) | 10 games finish; the AO1 readout shows firings; marked as a trial, not a result |
| 6 | Train to 07:40 | `--stop-at 07:40` stops each copy at the next update boundary with a resume bundle | all three exit 0 before 08:00 SGT with a `.resume.pkl`; the run thread stops any copy still running at 07:50 SGT |

Threads: 3 copies x (`--native-threads 3` + `--torch-threads 2`) = 15, the Mac's 15 cores. Jobs 2 and 3 run before job 4;
job 5 (1 worker, 10 games) overlaps training briefly after the A6 gate.

## Gate A6 (first 10 minutes of job 4; stop all three copies on any failure)

- `time/steps_per_second_window` >= 450 per copy (TensorBoard / progress log).
- RSS <= 4 GB per copy (`ps -o rss`, sampled during an update, not only during the rollout: observations and masks alone are about 0.93 GB per copy); swap use does not grow (`sysctl vm.swapusage` twice, 5 minutes apart).
- `balatro/ref_overflow_total` = 0 and `balatro/subsampled_total` = 0 (per-process totals, Astra r2 B3; the per-episode
  means `shop/ref_overflow`, `table/subsampled` over the last 200 episodes can hide one event), no NaN in `train/*`
  losses, `balatro/dead_ends` = 0.
- Disk: the projection in "Disk cap" below stays under the cap.

If throughput fails (S5's known risk: the 2,304-action slot head and menus dominate the minibatch), stop, record the
measured steps/s and the profile in the launch log, and report; do not change the recipe at night.

## Disk cap (owner question, 13 Dec)

Checkpoints are written every 6 updates (49,152 steps) and pruned to the newest 2 plus one per 1M steps plus the 500k
one, so most checkpoint writes are deleted again: project what is *kept*, not what is written (Astra r2 B4). A
checkpoint with Adam state is about 26 MB (Astra's in-memory measurement; the tiny run's 9.4 MB had no optimizer
moments). Per copy at 07:40: about 10 retained zips + bundles (~0.3 GB) plus the growing logs (AO log about 260 B per
shop exit, deal log about 75 B per episode, TensorBoard), estimated at up to ~0.25 GB. Three copies: about 1.6 GB.

**Cap for the v3 experiment on the Mac: 5 GB under `jobs/v3/`.** Projection at the gate and at each heartbeat:
`du -sk jobs/v3` measured once after the build and tests (the baseline), plus, per copy, the growing logs
(`joker_layer.jsonl`, `deals.jsonl`, `tb/`, the log file) extrapolated by step rate to 07:40, plus the measured size of
one checkpoint zip + bundle times (retained count + 2, for a save in progress and the stop save). If the projection
passes the cap, stop the copies (kill the process group; the newest checkpoint and its resume bundle stay, so the copy
resumes exactly).

## Not tonight

No V3_DEV evaluation beyond the 10-deal trial; no ablation A run; no change to the recipe.

## Wake signal and stop

The run thread watches each job with a Monitor until-loop on its log over `ssh mac` and stops before 08:00 SGT. It
records each launch in `notes/decisions/v3/launch_log.tsv` (time in UTC, the `pmset` line, the head, module sha256).

## After gate A6 (13 Dec, build thread)
A6 passed for all three copies (run thread, `night1_gate_a6.txt` on `v3-night1-run`): 473-492 steps/s at 10 minutes, then
630-710 once Firefox on the Mac was closed; overflow and subsample totals 0; RSS max 3.5-3.8 GB; checkpoint 28.6 MB.
The disk projection (about 4.35 GB including the 1.5 GB job baseline) and RSS sit close to their limits, so the
running rules after the gate are: past 5 GB projected, report but keep going; hard stop at 8 GB under `jobs/v3/`.
Memory: stop only if swap grows across 3 heartbeats in a row, memory_pressure free falls below 15%, or a copy passes
5 GB RSS.

Owner, 13 Dec morning: the disk rule above is approved (5 GB is the planning cap, 8 GB under `jobs/v3/` the hard stop).
Owner, in the run thread about 05:00 SGT: training extended to 11:00 SGT (resume at 07:40 with `--stop-at 10:40`,
backstop 10:50; run thread launch log 6542aaad).

06:12 SGT: all three copies stopped on the 5 GB RSS rule (copy 3 reached 5.5 GB once; swap flat, 73% free) at about
12.85M steps; newest checkpoint 12,828,672 with resume bundles. RSS peaks crept up over 5 hours (3.8 -> 5.5 GB), which
may be a slow leak or update-cycle swings; to investigate. Build thread GO about 06:20 SGT: resume from 12,828,672 to
10:40 SGT; memory stop: above 6.5 GB for 2 heartbeats in a row, or above 8 GB once, plus the swap and free-memory rules.
