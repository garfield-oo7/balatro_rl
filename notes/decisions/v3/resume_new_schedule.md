# `--resume-new-schedule`: continue a v3/v31 run under a new learning-rate or entropy schedule

Owner, 16 December 2026: "get the thing fixed in which we can change the learning rate and start the training later
using that, dont use this now, but will be nice to have". Built on `v3.1-build`. **Not used on any run.**

## What it does

`scripts/train_ppo_baseline.py --resume ... --resume-new-schedule` continues a `--policy v3` or `--policy v31` run
from a checkpoint under this command's schedule flags instead of the first launch's: `--lr`, `--lr-schedule`,
`--lr-final`, `--ent-coef`, `--ent-schedule`, `--ent-final` and `--schedule-steps`. Those seven flags are what
`scripts/v3_train.py:schedules_of` reads, and they are the only ones the flag relaxes
(`train_ppo_baseline.V3_SCHEDULE_FLAGS`).

**Restate all seven on the resume command, including the ones that are not changing.** The relaxed flags are no
longer compared against the first launch, so one left off falls back to its own argparse default (`--lr` 3e-4,
`--ent-coef` 0.01, both kinds `constant`) and that default becomes part of the change. Nothing refuses it, because
`--lr` and `--ent-coef` have real defaults and an omitted flag cannot be told from an explicit one. The launch prints
the keys that change, `lr 0.0003 -> 0.0001, ent 0.03 -> 0.005`, and the manifest entry holds the same pair. Read that
line before leaving the run alone.

From the resume on, the trainer applies the new schedule the way it applies any other: `v3_train.apply_schedules`
writes `model.lr_schedule` and `model.ent_coef` before `learn()` and again at every rollout end, and SB3's `train()`
copies the learning rate into the optimizer's parameter groups at each update. Nothing in the resume bundle restores
the old values. `restore` touches the live games, `VecNormalize`, the joker layer and `_last_obs` only, and
`check_effective_v3` compares the model against the new schedule, so a mismatch would stop the run.

## Why it is off by default

A v3 resume is an exact continuation of one recipe (`notes/decisions/v3/build_plan.md`, "Exact nightly resume"). The
run is interrupted every morning and continued every night, and the only honest reading of the result needs every
night to have trained the same recipe. Three gates enforce that, and each still fires without the flag:

1. `check_resume_v3` compares this command's flags against the first launch's manifest.
2. `main` compares the checkpoint bundle's `schedules` against this command's.
3. `main` compares the last recorded change's `to` against this command's, once a run has one.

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
- A command whose schedules already equal the checkpoint's, on a run that has never recorded a change. The flag
  states an intent to change something, so a no-op is a mistake and would write an empty provenance row. On a run
  that has recorded one, the same command is a restart rather than a no-op, and it continues (see "The night after a
  change").
- A plain `--resume` whose schedules are neither the checkpoint's nor the run's recorded schedule. The second half of
  that is what stops a run from rewinding to an older checkpoint's schedule while `schedule_changes` claims the new
  one.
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

`from` is the schedule this launch changes the run away from. That is the checkpoint's bundle, not the first
manifest, so it is right after a second change too. On a rewind, where the checkpoint's bundle already holds this
command's schedule and the manifest records a different one, `from` is the recorded schedule instead. So `from` and
`to` always differ, and every entry records a change the run really made.

**`schedule_changes[-1]["to"]` is the schedule the run is training, and the gates keep it that way.** An accepted
launch either matches that entry or appends its own. Read the list top to bottom for the run's schedule history, with
`manifest["args"]` as the schedule before the first entry. An entry whose `at_step` is below an earlier entry's, or
equal to one with a different `to`, is a rewind: the run went back to a checkpoint at that step, so the entries
between the two describe training that was then overwritten.

The recovery entry under `recoveries` still holds the full argument list and `effective.v3`, whose `learning_rate` and
`ent_coef` are the values the first post-resume update used. The top-level `effective.learning_rate` of a recovery is
the loaded zip's value, read before the schedules are applied; that predates this feature and is left alone so a plain
resume still writes a byte-identical manifest. Read `effective.v3` for what the run trained with.

`scripts/v3_eval.py` is unaffected: it reads `args` and `engine` from each manifest entry and compares `ENV_ARGS`
only, none of which are schedule flags. Models load as before.

## The night after a change

The checkpoints written after the change carry the new schedules in their bundles, but `manifest["args"]` still holds
the first launch's. So a run whose manifest records a schedule change drops the seven schedule flags from the
first-launch comparison on every later resume, and `main` compares the command against the checkpoint's bundle and
against the recorded schedule instead. The next night's plain `--resume` with the new flags continues and records no
second entry.

A resume with the old flags is refused. From a checkpoint written after the change the bundle gate catches it; from a
checkpoint written before it the recorded schedule does, with `--resume: the run's schedule changed at step T to
{...}, which is not this command's {...}, and this checkpoint is from before that change`. Without that second gate
such a launch trained the old schedule while `schedule_changes` claimed the new one from step T on.

For the supervisor, put the new seven flags and `--resume-new-schedule` in `recipe_args` and leave them there
(`notes/decisions/v3/v31/env.sh`, `supervisor_v31.sh`). The first launch records the change. Every later restart
finds the checkpoint and the record already carrying this schedule, prints `--resume-new-schedule: {...} is already
the run's schedule, recorded at step T; continuing unchanged`, and trains on. The one path that still refuses is the
fresh start after a `*_dead_*` rename, where the flag has no run to change; a run that must start over needs a human
anyway.

One case appends a second entry at the same step: a launch that changed the schedule and then died before writing its
first checkpoint. Its last checkpoint still carries the old schedules, so the next attempt needs the flag again and
records the change again. Two entries with the same `at_step` and the same `to` mean a crashed attempt, not two
changes.

To undo a change, resume a checkpoint from before it with the old flags and the flag, which appends an entry from the
recorded schedule back to the old one. Without the flag that launch is refused, so an undo is always on the record.
Checkpoints after the rewind step are overwritten as training passes them again, which is how any `--resume` from an
older checkpoint has always behaved.

## Checks

`tests/test_v3_trainer.py` covers the flag:

- `test_resume_new_schedule_trains_with_the_new_lr_and_records_it`: a 512-step run at lr 3e-4 and ent_coef 0.03,
  resumed with the flag at lr 1e-4 and ent_coef 0.005, trains the next update at the new values (read from the saved
  optimizer's parameter group and the saved `ent_coef`), prints `lr 0.0003 -> 0.0001, ent 0.03 -> 0.005`, records one
  `schedule_changes` entry, and continues the night after on a plain `--resume` without a second entry.
- `test_resume_new_schedule_refusals_happen_before_any_write`: a changed lr without the flag is still refused, a
  no-op with the flag on a run that recorded no change is refused, and neither writes a byte.
- `test_resume_new_schedule_refuses_a_silent_rewind_to_the_old_schedule`: after a change at step 512, a plain
  `--resume` of the step-512 checkpoint with the first launch's flags is refused and writes no byte, and the same
  command with the flag is accepted and appends a second entry from the recorded schedule back to the old one.
- `test_resume_new_schedule_restarts_the_changed_run_without_a_second_entry`: the launch's whole argument list, the
  flag included, restarts the changed run from a post-change checkpoint, prints the "already the run's schedule" line
  and appends nothing.
- `test_resume_new_schedule_still_refuses_a_changed_gamma`: with the flag, a changed `gamma` still stops the resume.
- `test_v3_refusals` and `test_flag_dependencies`: the flag needs `--resume`, and it needs `--policy v3`.

The golden observation check (`notes/decisions/v3/v31/golden_v123.py`) was not run. No observation, environment or
policy code changed in this pass; the diff is the trainer's argument handling, its resume gates and its manifest.
