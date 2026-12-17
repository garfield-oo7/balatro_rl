# No-AO baseline: launch scripts and the two-night plan (DRAFT, 17 Dec 2026)

Times are SGT. The Mac's clock is IST (SGT minus 2.5 h), and every script converts with `TZ=Asia/Singapore`.
Launch-log rows go in `launch_log.tsv` in this folder, with times in UTC. Each night needs the owner's approval
(AGENTS.md "Compute"). One approval covers the jobs that night's table lists.

## The scripts (this folder; `install_night.sh` copies them to `jobs/v3noao/`)

They are A2's (`../ablation_a2/`), which trained and evaluated A2 without a script fault. A2's guard stop came from
another project's memory use.

| File | What it does | Change from A2 |
|---|---|---|
| `env.sh` | Names, paths, pins, the night's absolute times, the copies' process pattern, the recipe (`recipe_args K`), and the build identity (`ident`) | `NO_AO` recipe with no stop time and `--keep-ckpt-at 15000000`; run root `runs/jackdaw_1.3.0`; venv `py-v3noao`; the pins (wheel, `JACKDAW_SHA`, digest, golden) |
| `supervisor_v3noao.sh YYYY-MM-DD` | The launchd job for one night, inside `caffeinate -i` | The smoke runs first. Night 1 ends at the backstop. `ao_check` runs after the evaluation. Curves are unchanged |
| `smoke.sh`, `smoke_check.py` | The smoke (`notes/minimum_tests.md` item 2) and its pass predicate | New. A2's smoke was run by hand, by day. Now it runs at the start of the night, so no training command starts from an agent's shell |
| `guard_v3noao.sh`, `rss_sampler.sh`, `hb.sh` | The stop rules and their samples | Names only |
| `gate_a6.sh` | Gate A6, 10 minutes after the first launch | A comment only |
| `install_night.sh YYYY-MM-DD` | Runs `prelaunch_check.sh`, copies the scripts, writes the plist, boots out the old job, bootstraps the new one | Refuses unless the prelaunch check passes; copies the smoke scripts |
| `prelaunch_check.sh` | Every check before a night (below); exits 1 on any failure | Adds the engine, build, golden-record and resume checks |
| `dryrun.sh`, `fake_*.sh` | The supervisor against a fake trainer, evaluator, smoke, `ao_check`, clock, power source and build identity: 12 scenarios, 43 checks | Night 1 ends at the backstop. New scenarios: smoke fails, smoke not rerun on night 2, a stale smoke PASS, `ao_check` fails. Output: `dryrun_2026-12-17.txt` |

**The supervisor, every 60 s from 23:00.** All times are absolute for the approved night.

- **The smoke first.** It runs unless `logs/smoke.PASS` names this job copy's head and module sha256.
  1. Train copy 1's recipe under a new run name to 65,536 steps.
  2. Resume from the 49,152-step checkpoint to 65,536.
  3. Run `v3_eval` on 10 `V3_SMOKE` deals (1400000-1400009), then `ao_check`.
  4. Run `smoke_check.py`.

  A failed smoke ends the night with nothing launched. Night 2 finds night 1's PASS and skips the smoke.
- **Launches.** Copies launch on AC power only. A copy with no run folder starts fresh. A copy that is gone without a
  verified `final.zip` resumes from its newest checkpoint whose zip and `.resume.pkl` both match their
  `artifacts.jsonl` lines. A copy whose newest log has a Traceback is not restarted. A copy gets at most 4 launches a
  night.
- **The deadline.** Nothing starts from 07:30. From 07:50, every copy and evaluation still running gets SIGTERM by
  process group, and SIGKILL 5 minutes later. This is how night 1 ends, because the recipe has no stop time
  (owner, 14 Dec).
  - The trainer has no SIGTERM handler: the copy stops at once.
  - A v3 run saves a checkpoint and its resume bundle at every 6th update, which is every 49,152 steps, or about 70 s
    at 700 steps/s. So a copy loses at most 49,152 steps, about 70 s of training.
  - If the kill cuts a save, the zip or the bundle has no ledger line. The supervisor then resumes from the checkpoint
    before it (dry-run scenario 7).
- **Guards.** The guard and the sampler run while a copy runs. A guard stop writes `logs/guard.STOPPED`. The supervisor
  stops what still runs and exits.
- **When all three `final.zip` are verified** (night 2):
  1. The V3_DEV evaluation: 1,000 deals per copy, arm V3 from the manifests, joker-order check on, 12 workers,
     12 chunks.
  2. `ao_check.py` on its output. A failure means the evaluation is not a result, and no curve runs.
  3. A2's curve points: the first checkpoint at or past 5, 10, 15, 20 and 25M, and the finals, on 200 deals each.

  `finalize_panel.py` is not run here. It removes files, so it belongs to the close-out (campaign protocol step 7).
- **Power.** On battery, the Mac sleeps after 1 minute idle, and the guard stops the run below 20%. Keep the Mac on
  AC with the lid open from install to 08:00. Keep other heavy jobs off it. A2's guard stop came from another
  project's Whisper job.

## `prelaunch_check.sh` (in the job copy, every night; `install_night.sh` runs it)

| Check | Pin or rule |
|---|---|
| `pmset -g batt` line and head | printed for the launch log |
| Recipe | `recipe_args 1` = `NO_AO` minus `--stop-at 07:40`, plus `--keep-ckpt-at 15000000`; the `NO_AO` tests pass |
| Wheel | `engine_provenance()`: 1.3.0, `official: True`, sha256 `8c0598e5...` |
| Module | the loaded `balatro_native` lives under the job copy's `native/python`; its sha256 is printed |
| Engine commit | `JACKDAW_SHA` = `git -C native/third_party/jackdaw rev-parse HEAD` (clean) = `8a26e59a...` |
| Digest | `public_view.digest()` = `ba50e1b7...` |
| Clean tree | `native/` has no change or untracked file, and no tracked file differs from the head |
| Golden record | `golden_v123.py` with `BALATRO_SCORE_ROUTE=dict` gives sha256 `6a502b05...` (2,361 records, about 8 s) |
| On resume | every manifest entry's `engine` block: native route, `jackdaw_source_commit` and `v2_digest` at their pins, `native_dirty: False`, and a module sha256 (printed). The native manifest has no `official` key (checkpoint 1 review, Neon), so the wheel is checked live above |
| Tests | `test_jackdaw_pin`, `test_ao_rule`, `test_noao_smoke_check` (minimum tests items 1 and 5) |
| Leftovers, syntax, dry run | no A2 name, run root, joker layer or stop time in this folder's scripts; `bash -n`; `dryrun.sh` passes |

Proof on 17 Dec, on this worktree (`J` pointed at a scratch folder whose `run` is this checkout, `PY=py-j130`): PASS
in about 4.8 minutes, most of it the dry run. With `PY=py-v3a2` (0.2.3), it FAILs on the wheel, the module, the
engine commit, the golden record and the tests, as it must. The resume check was run on A2's smoke manifest (FAIL: jackdaw
cb107f4d, digest 72f24886) and on that manifest with the 1.3.0 pins written in (PASS).

## Budget

The speed is A2's, measured on 0.2.3 (`ablation_a2/launch_log.tsv` row B9, `readout.md`). A2 averaged 688 steps/s
per copy over 30,007,296 steps (about 12.1 h of training). Its 5-minute windows had a median of 736 steps/s. Speed
on 1.3.0 is not measured. Gate A6 reports it 10 minutes in.

| | Night 1 | Night 2 |
|---|---|---|
| Starts | 23:00 smoke (about 5-10 min), then 3 fresh copies at about 23:08 | 23:00, 3 copies resume (smoke skipped) |
| Training | until the 07:50 backstop: about 522 min, 21.5M steps per copy at 688 steps/s (23.0M at 736) | the remaining 7.0-8.5M steps: 2.6-3.4 h, done about 01:40-02:30 |
| After | nothing (no evaluation before 3 finals) | V3_DEV evaluation (A2: 13 min; the joker-order check adds about 12% at up to 6 jokers), `ao_check`, 6 curve points (A2: 15 min); done about 03:00 |

Two nights hold 30M at about 485 steps/s per copy, or about 500 with 30 minutes left for the evaluation. Gate A6
prints `TWO-NIGHT AT RISK` below 500. The owner then decides on a third night.

The whole card-order programme's night count, the baseline plus four versions paired or one at a time, is in
`notes/decisions/upstream/jackdaw_130/plan.md` section 8. That is 8 nights (10 if worse), or 10 one at a time.

## Before night 1

1. **Checkpoint 3 reviews** (owner, 17 Dec): Gemini Neon and Astra 6.3 review this folder and the unit 7 and 8
   commits. One fresh round each, blockers first, notes under `notes/decisions/advisor/`.
2. **The owner approves the pre-registration** (`hypothesis.md`, then frozen with sha256 and commit in a launch-log
   row), and **approves pushing** the branch.
3. **Job copy and `py-v3noao`**, by day: `make_job_copy.md`, then its checks. `prelaunch_check.sh` passes in the copy.
4. **The owner approves night 1's jobs.** The request includes the `pmset -g batt` line. Then run
   `install_night.sh <date>` from the job copy's `notes/decisions/v3/noao_baseline/`, between 08:00 that day and
   07:30 the next morning. Add a launch-log row with the scripts' sha256 and the prelaunch output.
5. **Arm the heartbeat**: a T3 scheduled task bound to the run's thread, at 23:15 (smoke result, gate A6) and then
   every 2 h to 07:55.

## Night 1 job list (for the approval request)

| Job | Runs | Ends |
|---|---|---|
| Smoke: copy 1's recipe to 65,536 steps, a resume, `v3_eval` on 10 V3_SMOKE deals, `ao_check`, `smoke_check.py` | 23:00 | about 23:08; on FAIL the night ends with nothing launched |
| No-AO baseline training, 3 copies × 30M schedule, seeds 1-3, `NO_AO` | after the smoke passes, fresh start | 07:50 backstop (SIGTERM; SIGKILL 07:55) |
| Guard, RSS sampler, heartbeat lines | with the copies | when no copy is left |
| Gate A6 | 10 min after the first launch | 2 min |

## Night 2 job list

| Job | Runs | Ends |
|---|---|---|
| Training, 3 copies resumed from their newest verified checkpoints | 23:00 | about 01:40-02:30 (30M); backstop 07:50 |
| V3_DEV evaluation, 1,000 deals per copy, arm V3, joker-order check on, then `ao_check` | after the three finals | about 15-20 min |
| A2's curve points, 6 × 200 deals | after the evaluation | about 15 min; none started after 07:30 |

Before night 2: read night 1's logs, the smoke log, the gate and the guard, then the advisor. Add a launch-log row,
get the owner's approval, and run `install_night.sh <date>`.

## After night 2

1. `ablation_a/export_rows.py eval/v3_noao_30M_dev v3.0-noao 30000000 <head> --append data/jackdaw_1.3.0/v3_dev_eval.csv`.
   The rows go to the 1.3.0 file, and the exporter refuses another engine's file.
2. The readout against `hypothesis.md`, then the advisor round (campaign protocol step 6), the lab-notebook entry,
   the README row, and the results page (its v3 card labels each row's engine).
3. Close-out (protocol step 7): `finalize_panel.py` on the evaluation and the curves, the retention note, and
   `disk_report.py`.
