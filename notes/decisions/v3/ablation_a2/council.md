# A2 council: scores, the coordinator's checks, and what changed

Council (owner, 14 Dec): GPT-6.3 Astra (codex, reasoning high), Claude Opus 5.5 (effort high), Gemini 4 Neon
(antigravity, thought level high). Read-only, one delegate per model per step. Answers in
`notes/decisions/advisor/v3_a2_<step>_<model>.md`. Every finding below was checked against the code or data by the
coordinator before it was acted on.

## Scores

| Step | Astra | Opus | Neon |
|---|---:|---:|---:|
| 1. Plan, hypothesis, launch scripts (commit 4d5ac20e) | 4 | 7 | 6 |
| 2. The `v3-a2` diff (8bf74223, 6d8e486b) | 9 | 8.5 | 9 |
| 3. Pre-launch check (421a47e1, job copy 122e562e) | 8.5 | 9 | 9 |
| 4-5. After the night and the readout (65e76a1b), one round: the run finished in one night | 8 | 9 | 9 |

One Astra step-2 delegate was first sent with an empty placeholder brief by mistake; it was cancelled within a
minute and relaunched with the real brief. Its answer is not used.

## Step 1: blockers, checked, and the fix

| Finding (who) | Check | Fix |
|---|---|---|
| Installer dies on `$DRY` unbound under `set -u` (Astra) | Confirmed: `env.sh` read `$DRY` with no default | `DRY=${DRY:-}` |
| No AC-power refusal; the wait for 23:00 can be slept through (Opus) | Confirmed: `pmset -g custom` battery profile `sleep 1`, Low Power Mode; the Mac was on battery at review | Installer refuses on battery; supervisor launches only on AC; supervisor runs inside `caffeinate -i` |
| Night date checked once; time-of-day window; evaluation has no deadline (Astra) | Confirmed | Absolute times for the approved night (`night_times`); evaluations in their own process group, SIGTERM at 07:50 |
| Supervisor exits if installed before 11:00 on the night's date; bootout async; `head` under `pipefail` (Neon) | Confirmed | Install accepted from 08:00 that day, checked by the installer too; bootout polled until gone; supervisor checked running after bootstrap |
| Guard stop can be undone: STOPPED read once per loop; a restarted guard overwrites it (Astra, Neon) | Confirmed | Sticky `logs/guard.STOPPED`, checked before every launch; guard refuses to start after it; supervisor stops what runs, then exits. Dry-run scenario 5 |
| Resume tries only the newest zip; a cut save strands the copy; a folder with no checkpoint never restarts (Astra, Neon, Opus) | Confirmed: `save_bundle` writes the zip non-atomically before the ledger lines | Newest checkpoint whose zip and `.resume.pkl` both match the ledger; no verified checkpoint: folder moved to `*_dead_<time>`, fresh start. Dry-run scenario 6 |
| `final.zip` existence counted as done (Astra) | Confirmed: `save_final` writes it, then the ledger line | Done = final.zip matches its ledger line and the copy has exited; a failed evaluation logs `EVALUATION INCOMPLETE` and skips the curves. Dry-run scenario 4 |
| Night-2 check of v3.0's finals with A2's evaluator cannot run (Neon) | Confirmed: `v3_eval.py:202-208` refuses a model whose `v2_digest` (4b7b1e0c) differs from the checkout's | Dropped. Step 2 showed the evaluator reproduces all 6,000 saved games' numbers and plays 20-30 real games identically |
| Dry run and smoke share the copies' name pattern; dry run can kill real copies (Astra, Opus, Neon) | Confirmed | Copies matched by `run-name v3_0_short_s[123]( |$)`; dry run uses `dry_short_sK`, starts no guard, refuses while a real copy runs; smoke named `v3a2_smoke` |
| `prelaunch_check.sh` exits 0 on FAIL (all three) | Confirmed | `exit $fail`; the dry run exits 1 on any failed check |

Other step-1 changes: reading rule as exact win counts (318 / 279 of 3,000), the 12.6% row dropped, a collapse
condition (under 33 of 1,000), paired reporting against A, labelled directional; gamma's effect on `VecNormalize`
and the restart counts listed as confounds; budget corrected to about 485-500 steps/s (gate A6 prints
`TWO-NIGHT AT RISK` below 500); job copy excludes `.git/worktrees`; SIGKILL 5 minutes after the backstop; own PGID
excluded from kills; launch logs numbered per launch.

Not taken: Opus's suggestion to run the v3.0 reproduce check on night 1 (the digest guard refuses v3.0's models; see
above). Neon's "drop the smoke-folder rename" (done by naming the smoke `v3a2_smoke`).

## Step 2: findings, checked, and what changed

No blockers from any member. Changes made at the merge:
- `mean_blinds_distinct` counts Antes 1-8 only (Neon, Opus: an Ante 1 Hieroglyph sends the game to Ante 0, and 73 of
  A's 3,000 games beat Ante 0 blinds). Checked on `jobs/v3a/run/eval/v3_0_myopic_30M_dev`: 73 games (22, 29, 22 per
  copy); with the filter A's distinct blinds are 17.54, 18.05 and 17.94 per copy (maximum 24), against 17.58, 18.10
  and 17.97 in `ablation_a/readout_draft.md` and `paired.py`, which counted the Ante 0 blinds.
- `win_rate_by_skips` is described as descriptive (Neon, Opus: a longer game has more blinds to skip).
- Test: a game with 4 skips in the `3+` bucket and a non-beaten blind row (Astra, Neon).
Not taken now: exact tag and voucher identity in the real-games test (Neon and Opus checked identity against the
engine's own history outside the test; no A2 number depends on it).

## Step 3: findings, checked, and what changed

Answers: `notes/decisions/advisor/v3_a2_prelaunch_<model>.md`. Fixed in 6c81c290, before the launch at 17:27 SGT:
- Evaluations and curve points start only on AC power and with no guard stop; `launch()` checks the window, power
  and guard stop again after the checkpoint is verified (Astra's blocker; Neon's finding 3). Confirmed by reading.
- Curve models verified against the ledger; `CURVES INCOMPLETE` logged on a missing model or a failed point (Astra,
  Neon).
- launchd runs `/bin/bash supervisor` as Ablation A did; the supervisor keeps the Mac awake with `caffeinate -i -w $$`
  (Opus finding 3: whether `ProcessType` reaches the copies through a `caffeinate` layer was unverified).
- The smoke replaced the run name (`v3a2_smoke`) and met every listed check (launch_log B3; manifest
  `scripts_dirty` and `native_dirty` False).
After the launch: the guard excludes its own process group (Neon finding 1), swapped into `jobs/v3a2/` with
write-then-`mv` (the running guard keeps the old file; the new one applies if the supervisor restarts it).
Owner, 14 Dec about 17:20 SGT: launch now rather than at 23:00 (launch_log B4); the scripts take an
owner-approved opening time.

## Steps 4-5: the readout (one round, 15 Dec)

No blockers to the verdict or the result. Findings, each checked against the raw files and applied in `readout.md`:

| Finding (who) | Check | Fix |
|---|---|---|
| Skip tags "same order in every copy" is false (all three) | Confirmed: only the top three agree | Reworded |
| A's own gain is 2.3 paired standard errors, not 1.4; "at least all of it" too strong (Astra) | Confirmed: t 2.32 | Reworded: "A2 reproduced A's gain", ratio imprecise |
| A's distinct blinds 17.84, not 17.85 (Astra) | Confirmed: 17.8447 | Fixed |
| Copy memory during the stop was peak, not sustained (Astra) | Confirmed: peaks 3.5-3.7 GB, medians 1.5-1.7 GB | Both given |
| Speed bands omit half the readings (Astra, Opus) | Confirmed: median 736 of 435 readings | Median and spread given |
| A2 vs A deal-clustered interval missing (Opus) | Confirmed in `readout.json`: +0.2 to +3.9, sign p 0.011 | Added, with the six-models caveat |

