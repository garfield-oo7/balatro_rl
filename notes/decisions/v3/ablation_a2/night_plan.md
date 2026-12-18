# Ablation A2: launch infrastructure and the two-night plan (14 Dec 2026)

Times in SGT. The Mac's clock is IST (SGT minus 2.5 h); every script converts with `TZ=Asia/Singapore`.
Launch-log rows go in `launch_log.tsv` in this folder (times in UTC, as night 2's log).

## The scripts (this folder; `install_night.sh` copies them to `jobs/v3a2/`)

Adapted from Ablation A's (`../ablation_a/`), which ran night 2 without a fault after the launchd relaunch.

| File | What it does | Change from Ablation A |
|---|---|---|
| `env.sh` | Names, paths, the night's absolute times (`night_times`), the copies' process pattern, and the recipe as one function (`recipe_args K`) | New: one place instead of the command copied into three scripts |
| `supervisor_v3a2.sh YYYY-MM-DD` | The launchd job for one night (below), inside `caffeinate -i` | Waits for 23:00 itself; absolute times for the approved night only; launches on AC power only; resumes from the newest *verified* checkpoint; evaluations in their own process group under the same deadline |
| `guard_v3a2.sh`, `rss_sampler.sh`, `hb.sh` | The stop rules and their samples (memory, swap, disk, battery, overflow totals) | Names; disk limit 10 GB (A ended at 6.8 GB); a stop writes the sticky `logs/guard.STOPPED` before the kill, and the guard refuses to restart after it |
| `gate_a6.sh` | Gate A6, 10 minutes after the first launch, written by the supervisor to `run/logs/gate_a6.*.txt` | Prints `GATE A6 PASS/FAIL` (450 steps/s, overflow 0) and `TWO-NIGHT OK/AT RISK` (500 steps/s); report only |
| `install_night.sh YYYY-MM-DD` | Copies the scripts, writes the plist with absolute paths, boots out the old job (waits until it is gone), bootstraps the new one, checks the supervisor runs | New. Refuses outside 08:00 that day to 07:30 next day, on battery, while a supervisor or copy runs, or after a guard stop |
| `prelaunch_check.sh` | Recipe = `ABLATION_A2` + `--keep-ckpt-at 500000`; no night-2 names or times left; `bash -n`; the dry run. Exits 1 on any failure | New |
| `dryrun.sh`, `fake_train.sh`, `fake_eval.sh` | The supervisor against a fake trainer, evaluator, clock and power source, with its own run names (`dry_short_sK`): eight scenarios, 21 checks; refuses while a real A2 copy runs | New. Output: `dryrun_2026-12-14.txt` |

**The supervisor, every 60 s from 23:00 SGT** (all times absolute for the approved night):
- Launches only on AC power. A copy with no run folder starts fresh. A copy that is gone without a verified
  `final.zip` resumes from its newest checkpoint whose zip and `.resume.pkl` both match their `artifacts.jsonl` lines
  (an older one if a save was cut by a kill); a run folder with no verified checkpoint is moved to `*_dead_<time>` and
  the copy starts fresh. A copy whose newest log has a Traceback is never restarted (a human reads it). At most 4
  launches per copy per night.
- No start, resume or evaluation from 07:30. From 07:50 every copy and evaluation still running gets SIGTERM by
  process group, and SIGKILL 5 minutes later. Each copy's own `--stop-at 07:40` should end it first, at an update
  boundary, with a resume bundle.
- Its own guard and sampler run while any copy runs. A guard stop writes `logs/guard.STOPPED`; the supervisor checks
  it before every launch, stops what still runs, and exits; `install_night.sh` refuses the next night until a human
  has read `run/logs/guard.log` and moved the file aside.
- When all three copies have a verified `final.zip` (night 2): the V3_DEV evaluation (1,000 deals per copy, 12
  workers, 12 chunks), then the A2 curve points (first checkpoint at or past 5, 10, 15, 20 and 25M, and the finals;
  200 deals). A failed evaluation stops there and logs `EVALUATION INCOMPLETE` (it resumes from its `--out`).
- launchd settings from night 2: `ProcessType` Interactive (Standard ran the copies at about 500 steps/s instead of
  700-800), `KeepAlive` false, `AbandonProcessGroup` true; each copy in its own process group under `caffeinate -i`.
  New: the supervisor itself runs inside `caffeinate -i`, so the Mac cannot idle-sleep through the wait for 23:00.
- **Power:** on battery the Mac sleeps after 1 minute idle and runs in Low Power Mode (`pmset -g custom`), and the
  guard stops the run below 20%. The Mac stays on AC with the lid open from install to 08:00.

## Budget, measured on Ablation A (night 2)

- Throughput: 754 steps/s per copy over A's last 646.6-minute segment, 3 copies x (2 torch + 3 native threads).
- Night 1, 23:00 to 07:40 (520 min): about 23.5M steps per copy at 754 steps/s; 21.8M at 700.
- Night 2, from 23:00: the remaining 6.5-8.2M steps take 2.4-3.3 h, so the copies finish about 01:30-02:20. The
  evaluation took A 14 min and its curve points 15 min. Done by about 03:00.
- Two nights hold the 30,007,296 steps (the last rollout boundary) at about 485 steps/s per copy (520 + 510 minutes),
  or about 500 steps/s with 30 minutes left for the evaluation. Gate A6 prints `TWO-NIGHT AT RISK` below 500; the
  owner then decides on a third night.
- Disk: A's job folder ended at 6.8 GB (with a 646 MB `.git`); A2 adds the native build (0.2 GB): about 7.5 GB. The
  guard stops at 10 GB. Free: 478 GB.
- Memory: A's copies peaked at 3.7 GB RSS each, on 24 GB.

## Before night 1

1. **Step 1 council** (this plan, `hypothesis.md`, the scripts): `notes/decisions/advisor/v3_a2_plan_<model>.md`.
   Done; fixes in this version.
2. **Step 2 council** on the `v3-a2` diff (evaluator fields, `ABLATION_A2`): `v3_a2_eval_diff_<model>.md`. Then
   merge it into this branch and push.
3. **Job copy** `jobs/v3a2/run` at the pushed head. The home checkout stays on its branch, so the copy is made from
   this worktree's files and a clone of the home's `.git`:
   `cp -cR` each tracked file from this worktree; `cp -cR` each entry of `~/personal_projects/balatro_rl/.git`
   except `worktrees/`; in the copy, `git update-ref --no-deref HEAD <sha>` and `git reset -q`;
   `git rev-parse HEAD` prints the pushed sha and `git status --porcelain | wc -l` prints 0; `.venvs` is a symlink
   to the home's `.venvs`.
4. **Native build** into `.venvs/py-v3a2` only (never `py-v3`):
   `native/fetch_jackdaw.sh ~/personal_projects/balatro_rl/archive/jru/native_obs/jd_cb107f4.bundle`, then
   `maturin develop --release --uv` with `VIRTUAL_ENV` set to `py-v3a2`. Record the new `_native.abi3.so` sha256.
   Check that `py-v3`'s module still has v3.0's sha256 (d8ebfb0f...).
5. **Minimum tests**: `pytest tests/test_v3_*.py tests/test_ao_rule.py` with `py-v3a2` in the job copy;
   `prelaunch_check.sh` passes.
6. **Golden-record check: not needed.** `native/` last changed at bd5fff26 (softlock-as-loss), where `golden_v12`
   was identical (`decisions.md`, 13 Dec). Needed only if `git diff bd5fff26..HEAD -- native/` is not empty.
7. **Smoke** (training and evaluation, so it runs when the owner approves it): one copy,
   `recipe_args 1` with `--timesteps 32768 --run-name v3a2_smoke` (about 1 min; the name matches no copy), then
   `v3_eval.py --n 10` on its `final.zip`. Pass: exit 0; the manifest shows reward v3, gamma 0.99, gae_lambda 0.95,
   the new module sha256, the head, run root `runs/jackdaw_0.2.3`; the evaluation shows the new fields (skip tags,
   vouchers, distinct blinds; no "unknown" slot or tag).
8. **Step 3 council** on the pre-launch evidence (tests, smoke, job copy, module).
9. **Owner approval** of night 1's job list, with the `pmset -g batt` line. Then `install_night.sh 2026-12-14` and a
   launch-log row with the scripts' sha256. Arm the heartbeat (T3 scheduled task bound to this thread) at 23:15
   (gate A6), then every 2 h to 07:55.

## Night 1 job list (for the approval request)

| Job | Runs | Ends |
|---|---|---|
| A2 training, 3 copies x 30M schedule, seeds 1-3, `ABLATION_A2` | 23:00, fresh start | 07:40 (`--stop-at`, resume bundle); backstop kill 07:50 |
| Guard, RSS sampler, heartbeat lines | with the copies | when no copy is left |
| Gate A6 | 23:10 | 2 min |

## Night 2 job list

| Job | Runs | Ends |
|---|---|---|
| A2 training, 3 copies resumed from the 07:40 bundles | 23:00 | about 01:30-02:20 (30M); backstop 07:50 |
| V3_DEV evaluation, 1,000 deals per copy | after the three finals | about 15 min |
| A2 curve points, 6 x 200 deals | after the evaluation | about 15 min; none started after 07:30 |

Before night 2: read night 1's logs, gate and guard; step 4 council; a launch-log row; the owner's approval;
`install_night.sh 2026-12-15`.

## After night 2

`export_rows.py` (recipe `v3.0-short`) into `data/v3/v3_dev_eval.csv`; the readout against `hypothesis.md` with the
step 5 council; lab-notebook entry 77 (draft); README row; the chart in `~/scratch/visuals/balatro_rl/`.
