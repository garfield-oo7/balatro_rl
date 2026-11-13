# shop10 lane smoke (plan section 4.2): PASS

Ran 2026-11-13T16:57:03Z to 17:00:24Z UTC (00:57 to 01:00 SGT, 14 Nov), 3 min 21 s wall clock including the
recovery. Sub-agent A of the shop10 build thread ran it.

## Setup

- Smoke clone: `~/jru/shop10_work/smoke/wt`, a clean clone of the pushed commit `5f9e462` (made from a git bundle).
  `git status --porcelain` was empty before and after the smoke.
- The run folder `runs/jackdaw_0.2.3+scoreapi.597d581/` is a real directory. Each `shop04c_sK/` is a real directory
  that holds one symlink, `final.zip`, pointing to `~/jru/wt_launch`'s file. The drift states are symlinks at
  `runs/jackdaw_0.2.3/drift_states/sK.npz`, because that is where `shop05/start_models.sha256` and the lane look for
  them. The brief put them in the `+scoreapi` folder; this record follows the code instead (deviation). All six links
  verified OK against `notes/decisions/rust_port/shop05/start_models.sha256`.
- Interpreter `~/jru/shop10_work/module/venv/bin/python`, module `a6471310...` (preflight).
- `scripts/machine.py` before the launch: `Darwin arm64, 15 physical cores (15 threads), 24.0 GB total, 6.8 GB
  available -> 7 workers`. Load average 2.86 / 3.48 / 3.18. No `train_ppo_baseline` process was running.
- `~/jru/wt_launch`: `4bbcc87`, clean, with 0 `shop10v*` entries in its runs folder, both before and after the smoke.

## Commands

```bash
cd ~/jru/shop10_work/smoke/wt
DRY=1 bash notes/decisions/rust_port/shop10/build/smoke_lanes.sh start   # preflight OK, 3 commands printed, no child
nohup ../kill_watch.sh > ../kill_watch.out 2>&1 &                        # armed before the lanes started (below)
bash notes/decisions/rust_port/shop10/build/smoke_lanes.sh start         # 16:57:03Z, three lanes side by side
bash notes/decisions/rust_port/shop10/build/smoke_lanes.sh recover 2     # 16:59:14Z, after lane 2 exited
bash notes/decisions/rust_port/shop10/build/smoke_lanes.sh check K       # K = 1 2 3
bash notes/decisions/rust_port/shop10/build/smoke_lanes.sh recover 2     # second attempt: refused
RECOVER=1 PY=... MODULE_SHA256=a6471310... LANE_STEPS=102400 GATE_EVERY=50000 scripts/shop10_mac_lanes.sh shop10v 2   # lane-level refusal
```

The smoke profile is bound in `smoke_lanes.sh`: `LANE_STEPS=102400 GATE_EVERY=50000 NENVS=5 TORCH_THREADS=2
NATIVE_THREADS=4`. The trainer command for each lane:
`--init-from .../shop04c_sK/final.zip --shop-actions --discard-menu --actions 640 --seed-in-prefix --native
--native-threads 4 --obs-version v2 --resume-lr 1e-4 --resume-ent-coef 0.01 --n-envs 5 --torch-threads 2
--timesteps START+102400 --seed K`.

The interruption: `~/jru/shop10_work/smoke/kill_watch.sh` (outside the clone) waited for
`shop10v_s2/ckpt/ppo_3052992_steps.json` (START + 50,000), found the trainer by its command line, and sent
`kill -KILL -- -<pgid>` to its process group. The trainer runs in its own process group because the lane uses `set -m`.

## Timeline (UTC)

| Time | Event |
|---|---|
| 16:57:03 | three lanes start |
| 16:58:12 | s2 sidecar `ppo_3052992_steps.json` seen (`num_timesteps` 3052992); `kill -KILL -- -32212`; group gone at 16:58:14 |
| 16:59:06-08 | the +50k gates pass on all three copies (untrunk, health, stop S2 control) |
| 16:59:08 | lane 2: "no checkpoint at required milestone 3102992"; `LANE_EXIT 1`, status `exit 1` |
| 16:59:14 | `recover 2`: expected final written to `logs/shop10/smoke_expected_s2.txt` before the spawn |
| 16:59:15 | lane 2 writes `shop10v_s2.recovery_attempt` (noclobber) and spawns `--resume ... --obs-version v2` |
| 16:59:20 | manifest.recoveries gains its entry; `shop10v_s2.recovery_reconciled` written |
| 17:00:09-13 (lane-log times, 60 s poll) | s1 and s3: +100k gates pass, untrunk final passes, `done`; `LANE_EXIT 0` |
| 17:00:21-24 | s2: +100k gates pass, train done, untrunk final passes, `done`; `LANE_EXIT 0` |

## Checks (`smoke_lanes.sh check K`, all three exit 0)

| Check | s1 | s2 (recovered) | s3 |
|---|---|---|---|
| obs_version v2 (args and engine) | PASS | PASS | PASS |
| v2 digest `7d6e289596972040c4f5ca082a0321488bdee785b700c3f759ca685051e50357` | PASS | PASS | PASS |
| module a6471310..., native tree b41afca8, not dirty, repo 5f9e462 | PASS | PASS | PASS |
| init_from = the frozen shop04c_sK hash | PASS (4ef81db9) | PASS (a7967a0a) | PASS (1da68d9e) |
| effective lr 1e-4, entropy 0.01; recipe (5 envs, n_steps 512, threads 2/4, seed K, no swaps) | PASS | PASS | PASS |
| milestone_anchor = START | 3003392 | 3002992 | 3003392 |
| every sidecar's anchor = START | PASS (2 sidecars) | PASS (2, one after the recovery) | PASS (2) |
| loaded n_steps x n_envs = 2560 on every zip | PASS (2 ckpt + final) | PASS (2 ckpt + final) | PASS (2 ckpt + final) |
| gate pass records (untrunk/health/stop at +50k and +100k, untrunk final) and lane_done | PASS | PASS | PASS |
| final counter | 3105792 = START + 102,400 (rule, no recovery) | 3106752 (see below) | 3105792 = START + 102,400 |

`logs/shop10/checks.err` is empty and all nine drift readouts were written. `checks.jsonl` holds 9 stop records:
- the 6 milestone gates;
- the 3 mandatory final S1-S3 readouts at step = TOTAL (s1 3105792, s2 3105392, s3 3105792), none fired.

Training blinds at the final readout were 12.82 / 12.77 / 13.18, and mean agent steps per episode 101.6 / 100.3 /
102.0.

## Recovery evidence (copy 2)

- **Written before the recovery** (16:59:14Z): `copy 2 START 3002992 T_smoke 3105392 checkpoint ppo_3052992_steps
  C 3052992 B 2560 expected_final 3106752`. C comes from the sidecar's `num_timesteps`. The save landed on the
  milestone, mid-rollout, so the recovered run ends 1,360 steps past T_smoke: 3052992 + 2560 x ceil(52400 / 2560) =
  3052992 + 21 x 2560.
- **Got:** `final.zip` `num_timesteps` 3106752. Expected equals got.
- **Attempt file** `shop10v_s2.recovery_attempt`: `attempt 2026-11-13T16:59:15Z lane_pid 33153 checkpoint
  .../ppo_3052992_steps.zip milestone 3052992 num_timesteps 3052992 sha256 287f4e9b... target 3105392 start 3002992
  recoveries_before 0`.
- **Reconciliation** `shop10v_s2.recovery_reconciled`: manifest_recovery_index 0, the same checkpoint path, counter and
  sha256, milestone_anchor 3002992, obs_version v2.
- **Anchor restored:** the post-recovery sidecar `ppo_3102992_steps.json` has anchor 3002992 = START.
- **Gates still required:** the +50k pass records from before the crash stood. The +100k gates (untrunk, health, stop)
  and the final untrunk ran after the recovery and passed.
- **manifest.recoveries** has 1 entry with the same recipe, `--timesteps` 3105392, module a6471310 and digest 7d6e2895.
- **Second attempt refused:** `smoke_lanes.sh recover 2` exited 1 with "refuse: copy 2: a recovery was already
  attempted (...); one recovery per copy, so the copy stops and the thread goes to the owner (plan section 6)". The
  lane itself, called directly with `RECOVER=1`, exited 1 with the same message and did not start a trainer, even
  though the copy is finished (the refusal comes before the `lane_done` branch).

## Steps/s under three-lane contention: a second, uninterrupted smoke

The first smoke's 772 / 775 (s1, s3) are **not** a three-lane number. Copy 2 was killed at 16:58:12Z, and its resumed
trainer only loaded at 16:59:20Z, so s1 and s3 ran the second half of their training with two trainers, not three.
Their SB3 fps fell to 771 by the kill and rose afterwards. The resumed s2 segment (1017 steps/s) ran almost alone.
None of these numbers is used for the comparison.

The comparison uses a **second smoke with no interruption**, in a separate clone (`~/jru/shop10_work/smoke2/wt`, the
same commit 5f9e462, links and preflight as above). It ran 2026-11-13T17:04:49Z to 17:08:00Z (01:04 to 01:08 SGT).
No trainer was running before the launch. The load average was 1.62 / 3.45 / 3.61 before the launch and 5.33 at the
end (including the three lanes). Every `smoke_check.py` check passed for all three copies, with finals at START +
102,400. `checks.err` was empty, and `checks.jsonl` holds 9 stop records (6 gates + 3 final readouts).

| Copy | shop10v (v2), uninterrupted smoke | shop08c A6 (v1) |
|---|---|---|
| s1 | 747 | 790 |
| s2 | 745 | 786 |
| s3 | 745 | 786 |

All figures are from the trainers' `done:` lines (102,400 steps in 2.3 min each). That is the same measure, budget,
recipe and three-lane setup as shop08's A6.

**Verdict (benchmark checklist): about 5% slower on v2 (745-747 against 786-790); one run per side, not a precise
figure.**
- **Reproducibility (question 5):** one run per side, on different days, so no range can be given.
- **Shared machine:** another agent (sub-agent B) may have been running jobs on the Mac.
- **Limiter (question 1):** not profiled. Candidates are the v2 observation work in the native step and the S9 reseed
  at every reset.
- **Errors (question 4):** no errors and no broken checks.
- **Did the work happen (question 7):** yes. The final counters equal the rule, all gates ran, and the sidecars show
  updates.
- **Threshold:** the gap is far below the plan's 2x reporting threshold.
- **Production projection:** about 22-23 min for three copies (1,000,960 steps at about 745 steps/s is 22.4 min). This
  is a projection from one smoke.

Timeline note: the lane-log times above are quantised by the lane's 60 s poll. The trainers' own `done:` lines give
2.2 min of training per copy in the first smoke and 2.3 min in the second.

## What surprised me

- The recovered final overshoots T_smoke by 1,360 steps, because milestone saves land mid-rollout. That is the frozen
  rule working as designed (C = T is not the only edge case). Production should expect the same shape:
  a recovery from C = START + 50,000 x m gives a final counter above START + 1,000,960 whenever (T - C) is not a
  multiple of 2,560.
- The trainer's `done:` line prints `remaining = T - C` (52400) as the step count, not the 53,760 steps actually run,
  so it overstates steps/s by about 2.5% on a recovered segment.

## Kept for later use

`~/jru/shop10_work/smoke/wt/...` and `~/jru/shop10_work/smoke2/wt/runs/jackdaw_0.2.3+scoreapi.597d581/shop10v_s{1,2,3}/` (checkpoints at +50k and +100k,
final.zip, manifests), with `.gates`, the attempt and reconciliation files, and `logs/shop10/`. The 10-deal identity
smoke can use any of these checkpoints, for example `shop10v_s1/ckpt/ppo_3103392_steps.zip`.
