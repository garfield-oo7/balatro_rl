# `--resume-new-schedule`: continue a v3/v31 run under a new learning-rate or entropy schedule

Owner, 16 December 2026: "get the thing fixed in which we can change the learning rate and start the training later
using that, dont use this now, but will be nice to have". Built on `v3.1-build`. **Not used on any run.**

## What it does

`scripts/train_ppo_baseline.py --resume ... --resume-new-schedule` continues a `--policy v3` or `--policy v31` run
from a checkpoint under this command's schedule flags instead of the first launch's: `--lr`, `--lr-schedule`,
`--lr-final`, `--ent-coef`, `--ent-schedule`, `--ent-final` and `--schedule-steps`. Those seven flags are what
`scripts/v3_train.py:schedules_of` reads, and they are the only ones the flag relaxes
(`train_ppo_baseline.V3_SCHEDULE_FLAGS`).

From the resume on, the trainer applies the new schedule the way it applies any other: `v3_train.apply_schedules`
writes `model.lr_schedule` and `model.ent_coef` before `learn()` and again at every rollout end, and SB3's `train()`
copies the learning rate into the optimizer's parameter groups at each update. Nothing in the resume bundle restores
the old values. `restore` touches the live games, `VecNormalize`, the joker layer and `_last_obs` only, and
`check_effective_v3` compares the model against the new schedule, so a mismatch would stop the run.

## Why it is off by default

A v3 resume is an exact continuation of one recipe (`notes/decisions/v3/build_plan.md`, "Exact nightly resume"). The
run is interrupted every morning and continued every night, and the only honest reading of the result needs every
night to have trained the same recipe. Two gates enforce that, and both still fire without the flag:

1. `check_resume_v3` compares this command's flags against the first launch's manifest.
2. `main` compares the checkpoint bundle's `schedules` against this command's.

## How the new schedule is anchored

**At the run's absolute `num_timesteps`, exactly as the original schedule.** The new schedule replaces the old
function; it does not restart at the resume step. So `--schedule-steps` stays the planned total of the run, and a
`linear` or `cosine` schedule resumed at step T starts at the fraction `T / schedule_steps` of its path, not at its
start value.

A moving schedule therefore needs arithmetic, because `--lr` is the value at step 0, not the value at the resume
step. For a `linear` schedule that must hold V at step T and reach F at step T+N, pass `--schedule-steps T+N`,
`--lr-final F`, and

    --lr = V + (V - F) * T / N

Example, measured with `v3_train.Schedules(...).lr_at`: a run at 5,000,000 steps that should sit at lr 1e-4 now and
fall to 1e-5 over the next 10,000,000 steps takes `--lr 1.45e-4 --lr-schedule linear --lr-final 1e-5
--schedule-steps 15000000`, which gives 1e-4 at 5M, 5.5e-5 at 10M and 1e-5 at 15M. Passing `--lr 1e-4` with the same
`--schedule-steps` would start the next update at 7e-5, a third of the way down the new line. The same arithmetic
applies to `--ent-coef` with `--ent-schedule linear`.

Check the numbers before a launch rather than trusting the formula:

```bash
.venvs/py-v31run/bin/python -c "import sys; sys.path.insert(0, 'scripts'); import v3_train as v3t; \
  s = v3t.Schedules(lr=1.45e-4, lr_kind='linear', lr_final=1e-5, ent=0.005, ent_kind='constant', ent_final=None, \
  steps=15_000_000); print(s.lr_at(5_000_000), s.lr_at(15_000_000))"
```

For `cosine` there is no such closed form worth writing down. Read the value off `lr_at` at the resume step and
adjust `--lr` until it is what you want.

A constant schedule needs none of this: `--lr V --ent-coef E` with no `--lr-schedule` or `--ent-schedule` trains at V
and E from the resume on. A `--schedule-steps` below the current step pins a moving schedule at its final value from
the first update, because `v3_train._value` clamps the fraction at 1.0.

A resume-relative anchor was considered and rejected. It needs an offset inside `Schedules`, which changes
`Schedules.config()`, which breaks dict equality with every bundle already on disk, the running job's included, and
breaks `Schedules(**bundle["schedules"])` in the probes under `notes/decisions/v3/v31/`. A constant schedule, the
common case for "train the rest at a lower lr", is the same under either anchor.

## What is still refused

- The flag without `--resume`, and the flag without `--policy v3|v31`.
- A command whose schedules already equal the checkpoint's. The flag states an intent to change something, so a
  no-op is a mistake and would write an empty provenance row.
- Every other fixed flag: `gamma`, `gae_lambda`, `n_steps`, `batch_size`, `n_epochs`, `n_envs`, the policy, the
  observation version, the reward mode, the caps, the v3.1 arm flags, the deal prefix, the joker layer, and the rest
  of `vars(args)` outside `V3_RESUME_VARYING`.
- `--resume-lr` and `--resume-ent-coef`, which were already refused for v3 and stay refused. They set the loaded
  model's values once, and `apply_schedules` would overwrite them at the first rollout.

Every refusal happens before the environment is built and before anything is written to the run folder.

## The provenance it writes

Once the run starts, the manifest gains a `schedule_changes` list, one entry per change:

```json
{"at_step": 5000000,
 "checkpoint": "runs/jackdaw_0.2.3/v3_1_s1/ckpt/ppo_5000000_steps.zip",
 "from": {"lr": 0.0003, "lr_kind": "linear", "lr_final": 3e-05, "ent": 0.03, "ent_kind": "linear",
          "ent_final": 0.005, "steps": 30000000},
 "to": {"lr": 0.0001, "lr_kind": "constant", "lr_final": null, "ent": 0.005, "ent_kind": "constant",
        "ent_final": null, "steps": 30000000},
 "command": "scripts/train_ppo_baseline.py --policy v31 ... --resume-new-schedule",
 "utc": "2026-12-17T15:04:05Z"}
```

`from` comes from the checkpoint's bundle, not from the first manifest, so it is right after a second change too. The
recovery entry under `recoveries` still holds the full argument list and `effective.v3`, whose `learning_rate` and
`ent_coef` are the values the first post-resume update used. The top-level `effective.learning_rate` of a recovery is
the loaded zip's value, read before the schedules are applied; that predates this feature and is left alone so a plain
resume still writes a byte-identical manifest. Read `effective.v3` for what the run trained with.

`scripts/v3_eval.py` is unaffected: it reads `args` and `engine` from each manifest entry and compares `ENV_ARGS`
only, none of which are schedule flags. Models load as before.

## The night after a change

The checkpoints written after the change carry the new schedules in their bundles, but `manifest["args"]` still holds
the first launch's. So a run whose manifest records a schedule change drops the seven schedule flags from the
first-launch comparison on every later resume, and lets the bundle gate decide. The next night's plain `--resume`
with the new flags then continues, and records no second entry. A later resume with the old flags is refused by the
bundle gate, as it should be.

One case appends a second entry at the same step: a launch that changed the schedule and then died before writing its
first checkpoint. Its last checkpoint still carries the old schedules, so the next attempt needs the flag again and
records the change again. Two entries with the same `at_step` mean a crashed attempt, not two changes.

## Checks

`tests/test_v3_trainer.py` covers the flag:

- `test_resume_new_schedule_trains_with_the_new_lr_and_records_it`: a 512-step run at lr 3e-4 and ent_coef 0.03,
  resumed with the flag at lr 1e-4 and ent_coef 0.005, trains the next update at the new values (read from the saved
  optimizer's parameter group and the saved `ent_coef`), records one `schedule_changes` entry, and continues the
  night after on a plain `--resume` without a second entry.
- `test_resume_new_schedule_refusals_happen_before_any_write`: a changed lr without the flag is still refused, a
  no-op with the flag is refused, and neither writes a byte.
- `test_resume_new_schedule_still_refuses_a_changed_gamma`: with the flag, a changed `gamma` still stops the resume.
- `test_v3_refusals` and `test_flag_dependencies`: the flag needs `--resume`, and it needs `--policy v3`.

The golden observation check (`notes/decisions/v3/v31/golden_v123.py`) was not run. No observation, environment or
policy code changed in this pass; the diff is the trainer's argument handling, its resume gates and its manifest.
