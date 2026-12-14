# A2 council step 1 (plan, hypothesis, launch scripts): Claude Opus 5.5, effort high, 14 Dec 2026

Saved by the coordinator from the delegate's final message; local paths shortened. Reviewed commit 4d5ac20e.
Coordinator's checks and the fixes: `notes/decisions/v3/ablation_a2/council.md`.

Reviewed at commit 4d5ac20e. I only read files, used `bash -n`, ran `git log` and `git diff`, and ran `pmset -g` read-only.

## Verdicts

1. **Supervisor across two nights.** Yes on AC power. Night 1 starts fresh at 23:00. `--stop-at 07:40` writes a resume bundle and no `final.zip` (`train_ppo_baseline.py` handles `StopAtBoundary` and returns). Nothing starts from 07:30. Night 2 resumes from those bundles, then runs the evaluation, the curves and the check. On battery, night 1 is likely lost (Blocker 1). Two gaps in recovery are in Finding 4.
2. **Hypothesis and reading rule.** The one change is clean. `ABLATION_A2` on `origin/v3-a2` differs from `RECIPE` only in gamma, lambda and run name, and `env.sh` matches it. The bands are narrower than the noise, though, so most outcomes would get a confident reading from noise (Finding 2). The evaluator check that guards against an engine or evaluator confound runs too late (Finding 1).
3. **Plan.** Disk, memory and the golden-record answer are sound. `git diff bd5fff26..origin/v3-a2 -- native/` is empty. Three problems: the budget figure is wrong (Finding 3), the smoke's timing is undecided, and the dry run can hit real jobs (Finding 5).

## Blockers

### B1. Nothing refuses a battery launch, and the wait for 23:00 is not protected from sleep
- **Where:** `install_night.sh:36`, `supervisor_v3a2.sh:24-26` and `:34` only log the `pmset` line. `guard_v3a2.sh:20` stops the run below 20% battery.
- **Evidence:** `pmset -g custom` shows the battery profile with `sleep 1` and `powermode 1` (Low Power Mode). The AC profile has `sleep 0`. The Mac was on battery when `launch_log.tsv` row B0 was written, and again during this review (89%, discharging). `night2_launch_log.tsv` shows night 2 ran on AC from start to finish, so this was never tested.
- **What goes wrong on battery:** the Mac idle-sleeps a minute after install, so the supervisor's `sleep $SLEEP` loop (line 26) is frozen and no copy starts at 23:00. If the Mac is awake, Low Power Mode cuts throughput. 15 busy cores drain the battery to 20% within a few hours; the guard then writes STOPPED partway through the night, and `install_night.sh:13` refuses night 2 until a human clears it.
- **Fix (three lines):** `install_night.sh` exits unless `pmset -g batt | head -1` contains `AC Power`; the supervisor runs the same test at 23:00 before the first launch, and logs and exits on battery; the plist's `ProgramArguments` starts with `/usr/bin/caffeinate -i` so the wait cannot be slept through. Add to the approval request: "on AC, lid open, until 08:00". Closing the lid puts the Mac to sleep even with `caffeinate -i`.

## Other findings, ranked

### 1. The evaluator and engine check runs after both nights, with no rule for a failure (`supervisor_v3a2.sh:97-101`)
This check plays v3.0's finals on 200 deals with A2's job. It is the only evidence that `py-v3a2` (new native build, new `v3_eval.py`) plays the same as the setup that scored v3.0 and A. As written, it runs only after 30M steps. Run it on night 1, right after the smoke and before the copies start (about 2 minutes at 12 workers). Pre-register in `hypothesis.md` what happens on a mismatch: re-evaluate v3.0's and A's finals on 1,000 deals with A2's job, and compare against those numbers. This also gives direct evidence for the "golden-record check not needed" answer.

### 2. The bands are 1.0-1.3 points apart; the noise on a difference is about 2.5 points (`hypothesis.md`, table)
- **The noise:** v3.0's copies scored 6.6, 11.8 and 6.5 (sd about 3.0); A's scored 9.4, 12.9 and 12.4 (sd about 1.9). The standard error of a 3-copy mean is about 1.5 points, so a difference of two such means has an error of about 2.2-2.5 points.
- **Rows 1 and 2:** "12.6% or more" vs "10.6% or more" cannot be told apart. The claim "the legacy package costs wins" rests on 1 point above A. Merge the two rows.
- **The 2-of-3 rule is weak:** v3.0's s1 and s3 twins are at 6.5-6.6%, so almost any recipe near 9% clears 2 of 3. Only the s2 pairing (11.8%) carries information.
- **The baseline itself is uncertain:** A's own gain over v3.0 (+3.3; paired +2.8, +1.1, +5.9) is about 1.4 standard errors.
- **Suggested wording:** keep the rule, label it directional, and widen the inconclusive band to about ±1.5 points around the midpoint between v3.0 and A. Report the per-copy paired differences and (A2 − v3.0)/(A − v3.0). Say in advance that a v3.1 change of horizon based on this result needs a confirmation run.

### 3. The budget arithmetic is wrong, and gate A6 can pass while two nights fall short (`night_plan.md` Budget; `gate_a6.sh:12`)
30M steps over 520 + 510 minutes needs about **485 steps/s**, not 556. If night 2 leaves about 25 minutes for the evaluation, the bar is about 497 steps/s. Gate A6 passes at 450 steps/s, which gives about 27.8M steps over two nights. Fix: correct the figure, and add a "two-night" line to the gate at about 500 steps/s, so a third night is flagged at 23:10 on night 1 rather than discovered on night 2.

### 4. Resume gives up instead of falling back (`supervisor_v3a2.sh:38-45`, `:39`)
- **Only the newest checkpoint is tried.** A backstop or guard kill during a save can leave a zip with no ledger line or a different sha256. The copy then gets `n=99` for the night, and again next night, even though `--keep-ckpt 2` keeps an older, verified checkpoint.
- **A copy that dies before its first checkpoint is never restarted.** It has a run folder with no checkpoint, so line 39 skips it on every night, and `run_dir` refuses a fresh start into that folder.
- **Fix:** walk the checkpoints newest first and take the first one whose zip sha256 matches its ledger line and that has a `.resume.pkl`. For a folder with no checkpoint and no Traceback, rename it to `*_dead_<HHMM>` and launch fresh. This renames and deletes nothing. A replay `SystemExit` prints no Traceback, so the same file is retried 4 times. That is harmless.

### 5. The dry run and the smoke share the real copies' name pattern (`prelaunch_check.sh:13`, `env.sh:5`, `night_plan.md` step 7)
- **The dry run can kill real jobs.** Scenario 1 moves the fake clock to 07:50, and the backstop then runs `kill -TERM` on every process group matching `run-name v3_0_short_[s]`, including real copies.
- **The dry run can block the real guard.** A dry-run guard satisfies the real supervisor's `pgrep -f "bash guard_v3a2.sh"`, so the real guard would never start. Fix: `prelaunch_check.sh` refuses if any copy or supervisor matches.
- **The smoke matches too.** Its run name `v3_0_short_smoke` matches `v3_0_short_[s]`. Name it `v3a2_smoke`.
- **Smoke timing is undecided.** The smoke is training, so it needs the night window and approval. Decide it now: for example, smoke and the Finding 1 check at 22:45-23:00 under that night's approval. Otherwise steps 7-9 eat into night 1.

## What I checked
Read every script in `ablation_a2/` and night 2's `supervisor_v3a.sh` and plist. Ran `/bin/bash -n` on all scripts (macOS has bash 3.2 only; the array idioms work in it). Read the dry-run output. In the trainer: `stop_deadline`, `boundary_callback` (a passed deadline at launch exits without rewriting), `save_bundle` (bundle, then zip, then ledger), `ckpt_to_prune` (1M thresholds plus 500k, so the curve checkpoints exist), and `V3_RESUME_VARYING` (allows `--stop-at` and `--keep-ckpt-at`). The ledger's JSON format matches the supervisor's grep and sed. `ABLATION_A2` on `origin/v3-a2` matches `recipe_args`. `native/` has no diff from bd5fff26 to `origin/v3-a2`. Disk: `jobs/v3a` is 6.8 GB including a 646 MB `.git`; the home `.git` is 728 MB; A2 should end near 7.5 GB, under the 10 GB guard. v3.0's three `final.zip` files exist under `jobs/v3/run`. The power settings, with `pmset -g`.

## What I could not check
A real `--stop-at` exit followed by `--resume` on this build; whether `launchctl bootout` followed at once by `bootstrap` succeeds on night 2; gate A6's parsing (the dry run skips it under `DRY`); where `maturin develop` installs the module (editable or copied); the `v3-a2` evaluator (step 2); lid and clamshell behaviour.

## Scope
Cut row 1 of the table (Finding 2). The curve points and gate A6 earn their place. No new infrastructure is needed beyond the fixes above.

## Score: 7/10
For "ready to launch once steps 2 and 3 pass". To raise it to 9: the AC-power refusal and the `caffeinate`-wrapped supervisor (B1); the resume fallback (Finding 4); the prelaunch refusal and the smoke rename (Finding 5); the evaluator check moved to night 1, with a pre-registered rule for a mismatch (Finding 1); the merged band row and the corrected budget figure (Findings 2 and 3).
