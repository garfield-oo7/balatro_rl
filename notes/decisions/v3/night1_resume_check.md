# v3 night 1: exact-resume check (resume at 06:13 SGT, 13 Dec 2026)

All three copies were stopped at 06:12:11 SGT on the post-gate 5 GB RSS rule (s3 5.5 GB), then resumed at 06:13 SGT on the build thread's GO (a) from `ckpt/ppo_12828672_steps.zip` with `--stop-at 10:40` (TZ=Asia/Singapore) via `jobs/v3/resume_to_1040.sh` (zip sha256 checked against `artifacts.jsonl`, `.resume.pkl` present). New pids 19649 / 19665 / 19681; logs `logs/v3_0_sK.resume1.log`.

| Check | Result |
|---|---|
| Step counter continues from 12,828,672 | yes: "resuming from ... at 12828672 steps; 17171328 to go"; first dump total_timesteps 12,836,864 (+1 rollout of 8,192) |
| LR and entropy match the schedule at that step | yes: linear 3e-4 -> 3e-5 and 0.03 -> 0.005 over 30M give 1.84542e-4 and 0.0193094 at 12,828,672 (fraction 0.4276224); logged lr 0.000184541952, ent 0.01930944 |
| Deal names continue, no repeat | yes, after the rewind: each env first replays its in-progress deal ("resume" row, its moves replayed), then plays exactly the same deals in the same order as the segment the stop discarded (checkpoint to kill), then new ones. Every duplicate deal name is explained by that rewound segment: s1 315 / 315, s2 302 / 302, s3 745 / 745 (s3 ran 41k steps past the checkpoint before the kill, s1 25k). |
| VecNormalize stats loaded, not reset | yes: `v3_train.restore` assigns `ret_rms` and `returns` from the bundle, and refuses to start (SystemExit) unless the replayed observations and masks match the bundle's sha256 digests; all three started |

Bundle contents and resume lines:
```
s1: bundle num_timesteps 12828672, lr 0.000184541952, ent 0.019309439999999997, vecnorm ret_rms count 12828672 var 24.86
s2: bundle num_timesteps 12828672, lr 0.000184541952, ent 0.019309439999999997, vecnorm ret_rms count 12828672 var 25.9
s3: bundle num_timesteps 12828672, lr 0.000184541952, ent 0.019309439999999997, vecnorm ret_rms count 12828672 var 24.7
resuming from runs/jackdaw_0.2.3/v3_0_s1/ckpt/ppo_12828672_steps.zip at 12828672 steps; 17171328 to go; lr 0.000184541952, ent 0.019309439999999997, frozen trunk False
resuming from runs/jackdaw_0.2.3/v3_0_s2/ckpt/ppo_12828672_steps.zip at 12828672 steps; 17171328 to go; lr 0.000184541952, ent 0.019309439999999997, frozen trunk False
resuming from runs/jackdaw_0.2.3/v3_0_s3/ckpt/ppo_12828672_steps.zip at 12828672 steps; 17171328 to go; lr 0.000184541952, ent 0.019309439999999997, frozen trunk False
```
Cost of the stop: the steps between the checkpoint (12,828,672) and the kill (12.845-12.870M) were discarded and replayed, about 1 minute of training per copy.
