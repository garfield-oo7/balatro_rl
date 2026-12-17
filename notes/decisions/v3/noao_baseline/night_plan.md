# No-AO baseline: launch scripts and the two-night plan (DRAFT, 17 Dec 2026)

Times are SGT. The Mac's clock is IST (SGT minus 2.5 h), and every script converts with `TZ=Asia/Singapore`.
Launch-log rows go in `launch_log.tsv` in this folder, with times in UTC. Each night needs the owner's approval
(AGENTS.md "Compute"). One approval covers the jobs that night's table lists.

## The scripts (this folder; `install_night.sh` copies them to `jobs/v3noao/`)

They are A2's (`../ablation_a2/`), which trained and evaluated A2 without a script fault. A2's guard stop came from
another project's memory use.

| File | What it does | Change from A2 |
|---|---|---|
| `env.sh` | Names, paths, pins, the night's absolute times, the copies' process pattern, the recipe (`recipe_args K`), the build identity (`ident`), and the ledger rule (`verified`, `newest_bundle`) | `NO_AO` recipe with no stop time and `--keep-ckpt-at 15000000`; run root `runs/jackdaw_1.3.0`; venv `py-v3noao`; the pins (wheel, `JACKDAW_SHA`, digest, golden); the ledger rule shared with `night2_check.sh` |
| `supervisor_v3noao.sh MODE YYYY-MM-DD` | The launchd job for one night, inside `caffeinate -i`. The mode (`night1` or `night2`) runs exactly that night's approved jobs (below) | Night modes. The smoke runs first on night 1. Night 1 ends at the backstop. `ao_check` after the evaluation and after each curve point; the panel gate after the evaluation |
| `smoke.sh`, `smoke_check.py` | The smoke (`notes/minimum_tests.md` item 2) and its pass predicate | New. A2's smoke was run by hand, by day. Now it runs at the start of night 1, so no training command starts from an agent's shell |
| `guard_v3noao.sh YYYY-MM-DD`, `rss_sampler.sh`, `hb.sh` | The stop rules and their samples | Names; the guard's own copy of the deadline; SIGKILL to a copy still alive 60 s after a rule stop's SIGTERM |
| `gate_a6.sh` | Gate A6, 10 minutes after the first launch | A comment only |
| `install_night.sh MODE YYYY-MM-DD` | Runs the mode's check and `prelaunch_check.sh`, copies the scripts, writes the plist, boots out the old job, bootstraps the new one | Refuses unless the prelaunch check passes. `night1` refuses if a copy's run folder exists. `night2` refuses unless `night2_check.sh` passes |
| `night2_check.sh` | The day check before night 2: per unfinished copy its newest verified bundle and any Traceback; the smoke PASS; no guard stop | New |
| `prelaunch_check.sh` | Every check before a night (below); exits 1 on any failure | Adds the engine, build, golden-record and resume checks |
| `paired_noao.py` | The readout against A2 (`hypothesis.md` "What the report gives") | New; reuses `../ablation_a2/paired.py` |
| `dryrun.sh`, `fake_*.sh` | The supervisor, `night2_check.sh` and the guard's deadline against a fake trainer, evaluator, smoke, `ao_check`, panel gate, clock, power source and build identity: 18 scenarios | Night modes; night 1 ends at the backstop. Output: `dryrun_2026-12-17_cp3.txt` (`dryrun_2026-12-17.txt` is the run before the checkpoint 3 fixes) |

`scripts/panel_valid.py` (in `scripts/`, not copied) is the panel gate. `ablation_a/export_rows.py` runs it before
it writes any row.

**The supervisor, every 60 s from 23:00.** All times are absolute for the approved night.

- **The smoke, night 1 only.** It runs unless `logs/smoke.PASS` names this job copy's head and module sha256.
  1. Train copy 1's recipe under a new run name to 65,536 steps.
  2. Resume from the 49,152-step checkpoint to 65,536.
  3. Run `v3_eval` on 10 `V3_SMOKE` deals (1400000-1400009), then `ao_check`.
  4. Run `smoke_check.py`.

  A failed smoke ends the night with nothing launched. Night 2 runs no smoke: it needs night 1's PASS for the same
  head and module, or it launches nothing.
- **Launches.** Copies launch on AC power only. A copy that is gone without a verified `final.zip` resumes from its
  newest checkpoint whose zip and `.resume.pkl` both match their `artifacts.jsonl` lines. A copy whose newest log
  has a Traceback is not restarted. A copy gets at most 4 launches a night.
  - **Night 1** starts each copy fresh. It refuses the night if any copy's run folder already exists. A copy that
    dies before its first checkpoint has its folder (made that night) renamed `*_dead_<time>` and starts fresh
    again.
  - **Night 2** never starts a copy fresh. A copy with no run folder, or with no verified bundle, is logged with
    `REPORT` and stays stopped. Its folder is left as it is.
- **The deadline.** Nothing starts from 07:30. From 07:50, every copy and evaluation still running gets SIGTERM by
  process group, and SIGKILL from 07:55. This is how night 1 ends, because the recipe has no stop time
  (owner, 14 Dec). The guard holds its own copy of this deadline for the copies, so they stop at 07:50 even if the
  supervisor is gone (dry-run scenario 15). The evaluation and the smoke have only the supervisor's deadline.
  - The trainer has no SIGTERM handler: the copy stops at once.
  - A v3 run saves a checkpoint and its resume bundle at every 6th update, which is every 49,152 steps, or about 70 s
    at 700 steps/s. So a copy loses at most 49,152 steps, about 70 s of training.
  - If the kill cuts a save, the zip or the bundle has no ledger line. The supervisor then resumes from the checkpoint
    before it (dry-run scenario 7).
- **Guards.** The guard and the sampler run while a copy runs. A guard stop writes `logs/guard.STOPPED`. The supervisor
  stops what still runs and exits.
- **When all three `final.zip` are verified**, on night 2 only (night 1 exits and leaves them for night 2):
  1. The V3_DEV evaluation: 1,000 deals per copy, arm V3 from the manifests, joker-order check on, 12 workers,
     12 chunks.
  2. `ao_check.py` on its output. A failure means the evaluation is not a result, and nothing more runs.
  3. The panel gate, `scripts/panel_valid.py --run v3_noao` (`hypothesis.md` "Usable as the reference"). A failure
     means the evaluation is not a result, and no curve runs.
  4. A2's curve points: the first checkpoint at or past 5, 10, 15, 20 and 25M, and the finals, on 200 deals each.
     `ao_check.py` runs on each point. A point that fails it is not a result.

  `finalize_panel.py` is not run here. It removes files, so it belongs to the close-out (campaign protocol step 7).
- **A torn evaluation line.** If the backstop kills the evaluation, a later night resumes it from the same `--out`.
  But if the kill cut a line of `eval/v3_noao_30M_dev/ckpt/*.jsonl`, the evaluation (`v3_play.py`, since the AO cut) refuses to resume
  ("is not a whole JSON line"), and the supervisor logs `EVALUATION INCOMPLETE`. Recovery, by day, with the owner's
  approval: rename the output aside (`mv eval/v3_noao_30M_dev eval/v3_noao_30M_dev_torn_<date>`, never delete it),
  so the next approved night starts the evaluation again in a new `eval/v3_noao_30M_dev`. Record the rename in the
  launch log.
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
   commits. One fresh round each, blockers first, notes under `notes/decisions/advisor/`. Done; the fixes are in the
   commit "No-AO baseline: checkpoint 3 fixes".
2. **The owner approves the pre-registration** (`hypothesis.md`, then frozen with sha256 and commit in a launch-log
   row), and **approves pushing** the branch.
3. **Job copy and `py-v3noao`**, by day: `make_job_copy.md`, then its checks. `prelaunch_check.sh` passes in the copy.
4. **The owner approves night 1's jobs** (the list below). The request includes the `pmset -g batt` line. Then run
   `install_night.sh night1 <date>` from the job copy's `notes/decisions/v3/noao_baseline/`, between 08:00 that day
   and 07:30 the next morning. Add a launch-log row with the scripts' sha256 and the prelaunch output.
5. **Arm the heartbeat**: a T3 scheduled task bound to the run's thread, at 23:25 (smoke result and gate A6: the
   copies start about 23:08, the gate runs 10 minutes later and samples for 2 minutes), then every 2 h to 07:55.

## Night 1 job list (for the approval request)

Mode `night1`. Nothing else runs.

| Job | Runs | Ends |
|---|---|---|
| Smoke: copy 1's recipe to 65,536 steps under a new run name, a resume to 65,536, `v3_eval` on 10 V3_SMOKE deals, `ao_check`, `smoke_check.py` | 23:00 (skipped if `logs/smoke.PASS` names this head and module) | about 23:08; on FAIL the night ends with nothing launched |
| No-AO baseline training, 3 copies × 30M schedule, seeds 1-3, `NO_AO`, fresh starts | after the smoke passes | 07:50 backstop (SIGTERM; SIGKILL from 07:55) |
| Conditional: a copy that dies without a Traceback resumes from its newest verified checkpoint; one that dies before its first checkpoint starts fresh again (its folder renamed `*_dead_<time>`) | at once, before 07:30 | at most 4 launches per copy |
| Guard (with its own 07:50 deadline), RSS sampler, heartbeat lines | with the copies | when no copy is left |
| Gate A6 | 10 min after the first launch | 2 min |

No evaluation on night 1, even if all three copies finish.

## Night 2 job list

Mode `night2`. Nothing else runs. The same list serves a later night if one is needed (`TWO-NIGHT AT RISK`).

| Job | Runs | Ends |
|---|---|---|
| Training, each unfinished copy resumed from its newest verified checkpoint (the one `night2_check.sh` printed, or an older one if that save is cut) | 23:00 | about 01:40-02:30 (30M); backstop 07:50 |
| Conditional: a copy that dies without a Traceback resumes again from its newest verified checkpoint | at once, before 07:30 | at most 4 launches per copy |
| Guard (with its own 07:50 deadline), RSS sampler, heartbeat lines | with the copies | when no copy is left |
| Gate A6 | 10 min after the first launch | 2 min |
| Conditional on all three `final.zip` verified: V3_DEV evaluation, 1,000 deals per copy, arm V3, joker-order check on, then `ao_check` and the panel gate | after the three finals | about 15-20 min |
| Conditional on the evaluation passing both checks: A2's curve points, 6 × 200 deals, each followed by `ao_check` | after the evaluation | about 15 min; none started after 07:30 |

Night 2 runs no smoke and never starts a copy fresh. A copy with no verified bundle or a Traceback is reported and
stays stopped; the owner decides what follows.

**Before night 2**, by day:
1. Read night 1's logs, the smoke log, the gate and the guard.
2. Run `night2_check.sh` in the job copy. Its output goes in the approval request: per unfinished copy the step it
   resumes from with both sha256, any cut save, any Traceback, and the smoke PASS. A FAIL goes to the owner with the
   output; `install_night.sh night2` refuses while it fails.
3. The advisor, a launch-log row, the owner's approval, then `install_night.sh night2 <date>` (it runs the check
   again).

## After night 2

1. From `jobs/v3noao/run`: `.venvs/py-v3noao/bin/python -I notes/decisions/v3/ablation_a/export_rows.py
   eval/v3_noao_30M_dev v3.0-noao 30000000 <head> --append data/jackdaw_1.3.0/v3_dev_eval.csv`.
   It runs `scripts/panel_valid.py` first and refuses an invalid panel. The rows go to the 1.3.0 file, and the
   exporter refuses another engine's file.
2. The readout, from `jobs/v3noao/run`: `.venvs/py-v3noao/bin/python notes/decisions/v3/noao_baseline/paired_noao.py
   eval/v3_noao_30M_dev v3_noao_s --runs runs/jackdaw_1.3.0 --ref ../../v3a2/run/eval/v3_0_short_30M_dev
   v3_0_short_s > eval/v3_noao_readout.json`, read against `hypothesis.md`. Then
   the advisor round (campaign protocol step 6), the lab-notebook entry, the README row, and the results page (its v3
   card labels each row's engine).
3. Close-out (protocol step 7): `finalize_panel.py` on the evaluation and the curves, the retention note, and
   `disk_report.py`.
