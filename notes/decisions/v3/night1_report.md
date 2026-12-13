# v3.0 night 1: run report (night of 12-13 Dec 2026)

The run thread's report for night 1 of the v3.0 reset. It ran on the MacBook (`ssh mac`, on AC power all night), job
copy `~/personal_projects/balatro_rl/jobs/v3/run` at `v3-build` e89087c3. Every launch, stop and resume is in
`launch_log.tsv`, the heartbeats in `night1_heartbeats.tsv`, the gate readout in `night1_gate_a6.txt`, and the
resume check in `night1_resume_check.md`. All times are SGT (UTC+8).

## What ran

| Job | Result |
|---|---|
| 0 Preflight | AC power; 536 GiB free; 15 cores, 24 GB |
| 1 Job copy + native build | `maturin develop --release --uv` from `native/` (the plan's `-m native/pyproject.toml` failed, and py-v3 is a uv venv without pip); `_native.abi3.so` sha256 d8ebfb0f...0cb40280; jackdaw 0.2.3 official |
| 2 A10 unit tests | 298 passed, 1 skipped at 32dc5a51; 37 passed, 1 skipped for the two re-run files at e89087c3 |
| 3 S1 completeness N=500 | PASS: subsampled 0, ref_overflow 0, no legal shop move without a ref, no table at the cap. RerollBoss (21) was never legal in these games, so this check does not cover it |
| 4 Train 3 copies | launched 01:02:46; gate A6 PASS at 01:18; stopped 06:12 (5 GB RSS rule); resumed 06:13 (GO a); stopped by `--stop-at 10:40` at 10:40:34 |
| 5 Trial eval, copy 1 at 540,672 steps | a trial, not a result: 10 V3_DEV deals, 0 wins, mean blinds 6.7, AO1 67 firings / 1 change, ao_check PASS |

The Mac's local time zone is Asia/Kolkata, so every copy ran under `env TZ=Asia/Singapore` to make `--stop-at` mean SGT.
The owner extended the window from 08:00 to 11:00 SGT at about 04:55.

## Final state

| Copy | Steps | Last checkpoint (sha256, matches artifacts.jsonl) | steps/s (last window) | approx_kl | clip | entropy loss | explained var |
|---|---|---|---|---|---|---|---|
| v3_0_s1 | 25,190,400 | ppo_25190400 (b6928953...) + .resume.pkl | 824 | 0.0064 | 0.039 | -1.34 | 0.79 |
| v3_0_s2 | 25,346,048 | ppo_25346048 (c1e71edf...) + .resume.pkl | 812 | 0.0054 | 0.033 | -1.33 | 0.77 |
| v3_0_s3 | 25,288,704 | ppo_25288704 (ddccd682...) + .resume.pkl | 808 | 0.0066 | 0.040 | -1.35 | 0.79 |

For comparison, at 10 minutes: entropy loss -3.4 to -3.5, explained variance 0.20, approx_kl 0.010-0.014.

Training episodes, over the last 200 finished episodes (`train_ppo_baseline.py` episode callback). These are
training deals with sampled actions, not a panel. On this native route `balatro/mean_rounds_beaten` is
`run/blinds_beaten` (honest blinds beaten), `balatro/*_ante_reached` is `run/ante` at episode end, and
`balatro/win_rate` is `run/won`.

| Copy | end of first segment (12.8M): mean ante / max ante / mean blinds beaten / win rate | end of night (25.2M) |
|---|---|---|
| s1 | 3.91 / 7 / 6.46 / 0 | 5.30 / 9 / 10.9 / 0.010 |
| s2 | 3.75 / 8 / 6.96 / 0 | 5.57 / 9 / 12.8 / 0.045 |
| s3 | 3.38 / 8 / 4.75 / 0 | 5.38 / 9 / 11.5 / 0.010 |

Every copy now wins some training games: 2 to 9 of its last 200. That is a training signal on training deals with
sampled actions. The V3_DEV evaluation measures it properly.

**Budget left.** `--timesteps 30000000` and the LR and entropy schedules end at 30M. The copies are at 25.19-25.35M,
so about 4.7M steps remain each: about 1 h 40 min at 800 steps/s. Disk would pass the 5 GB planning cap in that
stretch (about 4.53 GB now, plus about 0.1 GB per million steps over three copies, plus the final saves). Whether
night 2 finishes the 30M or extends the schedule is a decision for the build thread and the owner before the next
launch.

**Duplicate rows after the resume.** `deals.jsonl` and `joker_layer.jsonl` hold the discarded segment (from
12,828,672 to the 06:12 kill) twice: once before the `resume` rows and once replayed after them. Episode counts from
these files must drop the pre-resume tail (s1 315, s2 302, s3 745 deals).

Kept checkpoints per copy (`--keep-ckpt 2` + 1M milestones + `--keep-ckpt-at 500000`, plus the resume source):
540,672; one per million to 25,018,368; 12,828,672; and the last three. Disk under `jobs/v3`: 4,530,872 KB (4.53 GB),
against a 5 GB planning cap and an 8 GB hard stop. The baseline was 1.58 GB (job copy clones and native build).

## Counters (whole night, both segments)

`balatro/ref_overflow_total` 0, `balatro/subsampled_total` 0, `run/forced_exits` 0 for all three copies. No Traceback,
no NaN or inf. **One dead end** in s3 at step 25,005,480 (`dead_ends.jsonl`):
`phase pack_opening, ante 7, blind_on_deck Small, table_len 0, action 632, dollars 106, hand 0 of hand_size 7,
jokers [], consumables [], seed_prefix TRAIN3x1, episode_count 40293, step_count 140`. The env offered no legal action
inside a pack, at about 10:34 SGT (the file's mtime of 08:04 is Mac local time, IST). I do not know whether
`jokers: []` at Ante 7 is a real empty board or a field the dead-end record does not fill. The wrapper ended the
episode as truncated and recorded it, and training went on. That is one in
about 40,000 episodes, but gate A6 required 0 dead ends, so it needs a diagnosis (replay deal TRAIN3x1 at episode
40,293).

## Memory (the 06:12 stop)

At 06:09 the watcher saw s3 at 5.5 GB RSS, over the post-gate 5 GB rule. All three copies were stopped (resumer
disarmed first) and resumed at 06:13 from the verified 12,828,672 checkpoints. The resume was exact: step counter,
schedules, deal stream rewound and replayed in order, VecNormalize restored. The rules after that were: stop if a
copy's point RSS is over 6.5 GB at two heartbeats in a row, its 5 s peak is over 8 GB once, swap grows across 3
heartbeats, or memory_pressure free is under 15%. None fired.

A 5 s sampler (`logs/rss_samples.tsv`, 9,475 rows) gave the peak RSS per copy in 30-minute bins after the resume, in MB:

| Bin from 06:14 | s1 | s2 | s3 |
|---|---|---|---|
| 0-30 min | 5,666 | 6,243 | 6,777 |
| 30-60 | 7,245 | 4,742 | 6,141 |
| 60-90 | 5,427 | 6,048 | 5,125 |
| 90-120 | 5,498 | 5,372 | 3,913 |
| 120-150 | 5,920 | 5,899 | 4,561 |
| 150-180 | 5,763 | 4,583 | 3,420 |
| 180-210 | 5,354 | 5,210 | 4,586 |
| 210-240 | 6,154 | 4,853 | 3,806 |
| 240-266 | 4,297 | 4,950 | 3,667 |

The peaks swing between 4 and 7.2 GB from the first minutes of a fresh process, and they do not rise over 4.5 hours.
That is the update cycle, not a leak. The point RSS at heartbeats stayed at 2.6-5.1 GB. Swap held at 1.47-1.50 GB
from 04:40 on, and memory_pressure free stayed at 58-75%. Sizing fact for later nights: three copies peak at 6-7 GB
each on a 24 GB Mac.

## Throughput

`time/steps_per_second_window` per copy: about 250-350 in the first 8 minutes, while Firefox used about 6.9 GB and 1.5
cores. The owner closed tabs at about 01:10. After that the rate was 630-710 by 01:18, 500-750 overnight, and 760-825
from 06:45 to the stop. The load average was only about 6.5-7 on 15 cores (each copy about 1.4 cores), so CPU headroom
remains.

## Incidents

1. **The Linux /tmp quota** (about 00:58-01:15). Claude Code's temp dir on Linux filled, so every shell call failed. The
   build thread freed 2.6 GB of old pytest folders.
2. **A one-sided Tailscale drop** (02:38:56-04:40:06). The Mac app showed Connected, but the tailnet had the Mac
   offline: derp "does not know about peer", disco key changed at 04:40:06 when the Mac's Tailscale restarted. Training
   never paused, and the Mac never slept. The run thread reached the Mac over the LAN (192.168.68.104, same host key).
   The owner then updated Tailscale. The watcher now tries the LAN first and Tailscale second.
3. **The 06:12 stop on the 5 GB RSS rule.** See Memory.

## Where things are

- Mac: `jobs/v3/run/runs/jackdaw_0.2.3/v3_0_s{1,2,3}/` (ckpt, tb, deals.jsonl, joker_layer.jsonl, artifacts.jsonl,
  manifest.json; s3 also has dead_ends.jsonl); logs `jobs/v3/run/logs/v3_0_sK.log` and `v3_0_sK.resume1.log`;
  trial eval `jobs/v3/run/eval/trial_500k`; helper scripts in `jobs/v3/` (launch_job4.sh, gate_a6.sh, hb.sh,
  job5_trial.sh, resume_to_1040.sh, rss_sampler.sh, rss_peak.sh, poll.sh).
- Git, branch `v3-night1-run`: this report, launch_log.tsv, night1_heartbeats.tsv, night1_gate_a6.txt,
  night1_resume_check.md, night1_trial_500k_summary.json, s1/completeness_500.json.
- Next night continues each copy with `--resume runs/.../ppo_<last>_steps.zip` and the same RECIPE.
