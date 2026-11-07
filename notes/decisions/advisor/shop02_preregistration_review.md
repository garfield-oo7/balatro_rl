# shop02 pre-registration: independent review (fresh Fable advisor, 7 Nov 2026)

**Verdict: FREEZE AFTER 5 CHANGES.** The question, the recipe, the primary rule and its pairing, the frozen-trunk
build, the vs-C reuse argument and the cost figures hold against the code and the data. The five changes are all in
the stop-rule machinery and the lane, not in the design: two of them make a pre-registered stop rule unable to execute
on the 2M extension (the watcher waits for a checkpoint filename that never appears; S3's counters reset on every
resume), one closes a silent restart path that would retrain a seed from scratch while the watcher checks stale
checkpoints, one makes the extension decision's marker file atomic, and one is a one-line citation that turns the
value-branch reading of owner Q3 from an interpretation into the approved design. All are mechanical. Apply them,
re-run `tests/test_shop02.py`, then freeze (sha256 and commit in the log row). No second review is needed if the
watcher fix keeps "stop rules at 1.25M / 1.5M / 1.75M" as the checkpoints nearest those steps; ask for one only if the
extension is reworded to resume from `ckpt/ppo_1000000_steps.zip` instead of `final.zip`.

Reviewed at commit a9cfba6, draft sha256 `67e83c7e...4307f7`, read-only. Diagnostics (1 core): `bash -n` and
`DRY=1 bash scripts/shop02_lanes.sh` (`data/shop02/` already existed, nothing written); `shop02_checks.py stop` on
`runs/shop02_smoke2a` at 30720; the TensorBoard scalars of the smoke; three synthetic tests of `tests/test_shop02.py`;
a reload of `runs/shop02_smoke2a/final.zip`; a pandas-free recomputation of the detectability numbers from
`data/jackdaw_42404f6/per_seed.csv`. No panel seed was played, nothing under `data/` or `runs/` changed.
The full test suite (`shop02-suite`, pid 836049) was still running during the review; **the unit launches only after
`logs/shop02/full_suite.log` ends green**, since the suite uses the cores the 5-worker budget counts.

## Required changes

### 1. The 2M watcher waits for checkpoints that never appear (`scripts/shop02_lanes.sh` `train`, `at_checkpoint`)

**What is wrong.** 1,000,000 is not a multiple of the 2,048-step rollout (488 x 2048 = 999,424). SB3's learn loop is
`while self.num_timesteps < total_timesteps: collect_rollouts()` (`sb3_contrib/ppo_mask/ppo_mask.py:452`), so the 1M
run ends at **1,001,472** steps and `final.zip` carries that count (the smoke shows `final.zip` carries the count:
`shop02_smoke2a`'s reads `num_timesteps 34816`; there was no overshoot there only because 34,816 is 17 x 2048). The extension
resumes `final.zip` with a fresh `CheckpointCallback`, whose `n_calls` restarts at 0 and whose filenames use
`self.num_timesteps` (`stable_baselines3/common/callbacks.py:298`), so its checkpoints are `ppo_1051472_steps.zip`,
`ppo_1101472_steps.zip`, ..., never `ppo_1250000_steps.zip`. The watcher polls for the exact names 1250000 / 1500000 /
1750000, none appears, the loop falls through to `elif ! kill -0` when the trainer exits, `fired` stays empty, and the
2M run finishes with **no stop checks and no trunk gate at any checkpoint**, silently. The pre-registration promises
"the same stop rules at 1.25M / 1.5M / 1.75M". The 1M run is unaffected: with `num_timesteps` 0 at the start,
`n_calls` 12,500 lands on exactly 50,000, so 250k / 500k / 750k / 1,000,000 exist and the registry rows
`shop02_sK@250k..@750k` resolve.

**Change.** In `train`, wait for the first `ckpt/ppo_N_steps.zip` with `N >= target` (a glob and a numeric compare)
and pass that real `N` to `at_checkpoint`, which passes it to `shop02_checks.py stop`, to the drift readout's `--out`
name and to the `_stopped_<step>` folder name. `stop`'s windows are relative to the step it is given, so nothing else
moves. State in the draft's Extension section that the 1M `final.zip` holds 1,001,472 steps and the extension's checks
run at the checkpoints nearest 1.25M / 1.5M / 1.75M (1,251,472 and so on). The alternative, resuming from
`ckpt/ppo_1000000_steps.zip`, keeps the grid but means the extension does not continue from the evaluated model
(1,472 steps apart); if that route is taken, reword the Extension section and ask for a second look.

Also fix the `extend` rule's late window to match: `window_mean(bl, 750_000, 1_000_000)` drops the final record at
1,001,472 (harmless, one record of about 490) but the draft says "(750k, 1M]"; either is fine, say which.

### 2. S3 cannot fire at the first check after any resume (`scripts/shop02_checks.py` `stop`)

**What is wrong.** `balatro/episodes` and `balatro/truncations` are per-process counters
(`train_ppo_baseline.py:121-123`, `BalatroStatsCallback.__init__`), so they restart at 0 whenever the trainer process
restarts. The smoke shows it: `runs/shop02_smoke2a/tb` has `balatro/episodes` 390 at step 30,720 and **25 at 32,768**
(the resume). `stop` computes `d_ep = ep(step) - ep(prev)` and `d_tr` the same way, then tests
`d_ep > 0 and d_tr / d_ep > 0.01`. At the extension's first check (`prev` = 1,000,000, from the 1M run's counters;
`step` about 1.25M, from the 2M process's counters) `d_ep` is about 3,000 - 12,000 < 0 and S3 is skipped without a
word. The same happens at the first check after a crash recovery resume.

**Change.** In `stop`, compute `d_tr` and `d_ep` from consecutive records in `(prev, step]`: add `cur - prev_val` when
`cur >= prev_val`, else add `cur` (a drop is a reset). Add a synthetic test: a curve whose two counters reset at 1M,
5% truncations after it, assert S3 fires at 1.25M (the existing `_curve` fixture never drops a counter, so the current
tests cannot see this). Note in the draft that the first records after a resume come from a 200-episode deque holding
about 25 episodes, so window means right after a resume are noisier than elsewhere (verified on the smoke: the six
pre-resume base records average 9.531, the campaign log's 9.53; the resume appended two records at 32,768 and 34,816
of 9.32 and 9.18 into the 20k-50k base, which brings `stop`'s reference to 9.461).

The watcher fix in change 1 is bash that `DRY=1` cannot exercise; before freezing, run the glob-and-compare against a
scratch directory of empty files named `ppo_1051472_steps.zip` ... `ppo_1251472_steps.zip` (not a freeze condition).

### 3. A restarted unit retrains a half-trained seed from scratch and checks stale checkpoints (`scripts/shop02_lanes.sh` `train`)

**What is wrong.** `train` skips only when `final.zip` exists. If the trainer dies before 1M (a crash, a reboot, a
broken check's `exit 1` leaving the trainer to be killed by systemd's control group, or `RuntimeMaxSec`) and the unit
is restarted, `train` launches `--resume runs/shop01b_sK/final.zip --run-name shop02_sK` again: training restarts at
step 0 into a folder that still holds `ckpt/ppo_250000_steps.zip` and the rest. The watcher sees the stale 250k file
at once, runs the trunk gate, drift readout and stop check on it (they pass), moves to 500k, then 750k, and within
minutes has consumed all three targets; the real 250k / 500k / 750k of the new training are never checked. Nothing is
logged as wrong. The header's "an interrupted training needs the crash recovery ... by hand" is the right procedure, but
the lane does not enforce it, and protocol step 5's first instruction is "restart the queues".

**Change.** At the top of `train`: if `runs/$run/ckpt/*.zip` exists and `final.zip` does not, `say` "train $run: partial
run present, needs crash recovery by hand (protocol step 5)" and `exit 1`. (An auto-resume from the latest checkpoint
with the watcher's targets filtered to those above it would be better, but the guard is enough to freeze.) Add to the
draft's Stop rules or Schedule that a manual recovery run has no watcher, so its checks at the remaining checkpoints are
run by hand with `shop02_checks.py trunk` and `stop` and logged. Optional but in the spirit of "never replaced quietly":
refuse to train when `runs/${run}_stopped_*` exists unless an explicit environment override is set, so removing a
`.fired` file alone cannot start a replacement copy.

### 4. `extend.json` is created before the decision is computed (`scripts/shop02_lanes.sh`, `run extend`)

**What is wrong.** `bash -c "... extend ... > $DATA/extend.json && cat ..."`: the shell opens the output file before
Python runs. If `shop02_checks.py extend` fails (a missing record, an import error), the file exists and is empty,
`set -e` ends the unit, and on restart `run extend` skips (the marker exists) and the final branch reads
`grep -q '"extend": true'` as false: "extension rule: no extension ()". A pre-registered decision flipped by a
tooling failure, silently.

**Change.** Write to `$DATA/extend.json.tmp` and `mv` on success, or give `shop02_checks.py extend` an `--out` that
writes only after the JSON is built. Same for any other `run` step whose marker is a redirected output file (none
other today).

### 5. Cite the approved design for the value branch (`notes/decisions/shop02_preregistration.md`, "Reading of round 2 Q3")

**What is wrong.** The draft presents training the value branch as its reading of the owner's "only the shop head
trains" and defers the question to round 3. It need not: the recommendation the owner approved with "go with the
recommendations" is `advisor/shop01c_result.md` section 6, line 210, "**Trunk frozen for the first run** (shop head and
value head trainable)". The round-2 table's option A is the one-line summary of that recommendation.

**Change.** One sentence citing section 6 and that parenthetical, so the reader sees that the value branch training was
in the approved recommendation, not added afterwards. Keep the round-3 question as a confirmation. The technical
argument in the draft (the extractor has no parameters, the branches are separate, the critic cannot move any logit)
is correct and verified below.

## Optional suggestions (not blocking)

1. **"shop01c changed 15-20% of games"** reads, from `per_seed.csv`, 10-13% for the mass arm (29 / 30 / 40 of 300) and
   18-23% for ln 3 (53 / 61 / 70). Write "10-23%" or name the arms.
2. **Detectability's sd may be wider than C's case.** The nearest measured case had 111-140 unchanged games; shop02
   will have far fewer, so the per-seed sd may be 4-5 rather than 3.5 and the copies-mean half-width 0.26-0.33 rather
   than 0.29. The "below about 0.3" statement survives; say the sd is a lower bound from the C case.
3. **The 2M rows have no primary script.** `shop01c_primary.py` builds agent names as `{arm}_s{k}`, so `shop02_sK@2M`
   cannot be passed; add a `--suffix @2M` (one line) or state "computed by hand with the same statistic" in the draft.
4. **Stale records after a crash recovery.** Resume steps (checkpoint step + 2048n) do not coincide with the abandoned
   run's steps, so `scalars`' "later record wins" dedup leaves the abandoned stretch's records in the window mean.
   Truncate each earlier event file's records at the first step of the next file.
5. **Every resume replays the training deals from the start.** The env's `_episode_count` restarts at 0, so the 2M run
   and any crash recovery see `TRAIN<K>x<i>`'s deals from game 0 again (the policy differs, so the games diverge; no
   panel seed is involved). One sentence under Known limits.
6. **The learner's four torch threads.** During the PPO update the learner uses 4 threads while the 4 env workers idle,
   during rollout the inference batch is 4 observations and the threads barely matter, so the measured 113 steps/s
   is within the 5-worker budget in practice; the Cost section's "4 env workers plus the learner's turn (5)" could say
   this in one clause.
7. **Broken-check exit.** `check`'s `exit 1` on a non-0, non-3 exit code is reached from inside `at_checkpoint` while the
   trainer runs in the background; the unit exits and systemd kills the trainer (control-group kill), which is the
   restart path change 3 guards. A `kill "$pid"` before `exit 1` would make the log say so.
8. **Primary CI companion.** As in the shop01c review: with the paired differences no longer mostly 0, the normal CI is
   fine, but the better / worse / same counts the script prints remain the right companion.

## What was checked and holds

- **Primary and pairing.** `logs/shop01c_primary.py --arm shop02 --base shop01b` pairs `shop02_sK` with `shop01b_sK`
  greedy rows per panel seed, asserts the same 300 seeds, HELPS needs all three seeds and the copies-mean CI above 0,
  HURTS the CI below 0 over the seeds present; matches the draft word for word. `shop01b_sK` greedy rows: 300 each in
  `per_seed.csv`. The 1M registry rows `shop02_sK` -> `runs/shop02_sK/final.zip` exist in `reevaluate.py:93-101`.
- **Detectability numbers reproduce exactly.** `shop01b_sK+shopC` minus `shop01b_sK`: means +0.790 / +0.800 / +0.683,
  sd 3.52 / 3.53 / 3.64, half-width 0.399 / 0.400 / 0.412, unchanged 140 / 122 / 111, copies-mean +0.758 +/- 0.291. Gap
  to C "+0.68 to +0.80" holds. shop01b's only own-shop win is seed 100281 by s2. The prediction (+0.0 to +0.6) is
  bounded by the gap and stated as low confidence; "NO MEASURED READING is then reported as the interval" is the house
  standard.
- **Frozen trunk is bit-for-bit for hand play.** `freeze_trunk` (`train_ppo_baseline.py:247-260`) sets `requires_grad`
  False on every parameter not in `ShopHeadPolicy.head_parameters()` or `VALUE_BRANCH`. The 27 tensors: 11 frozen
  (`menu_weights` 1, `mlp_extractor.policy_net` 4, `action_net` 2, `slot_head` 4), 6 value branch, 10 head; the trunk
  gate's assert that every non-trainable key starts with a `FROZEN` prefix would make any other tensor or buffer a
  "broken" check, and the smoke passed it, so there are none. `ShopFreeExtractor` is a `CombinedExtractor` of flattens
  (no parameters); SB3's `MlpExtractor` keeps `policy_net` and `value_net` separate; the head reads `latent_pi` (frozen)
  as context and overwrites logits only for rows in the shop and pack phases (`shop_head.py` `_logits_from_latent`),
  so outside those phases the logits are a pure function of frozen weights and the observation. torch 2.14.1:
  `optimizer.zero_grad()` sets grads to None, Adam skips them, `clip_grad_norm_` skips them; the tests assert
  `th.equal` on every frozen tensor after real updates, and the trunk gate at every checkpoint is the belt.
- **Overrides reach the schedule.** `MaskablePPO.load(..., learning_rate=1e-4, ent_coef=0.01)` applies before
  `_setup_model`; the smoke's TensorBoard shows `train/learning_rate 0.0001`; `test_resume_overrides...` covers it.
- **Optimizer state resumes.** The optimizer is built over all 27 tensors in `ShopHeadPolicy.__init__` (before
  `set_parameters` loads the saved state), so a frozen checkpoint's Adam state matches in size; the resume smoke
  (`smoke2c_resume.log`) ran and the trunk gate passed after it.
- **vs-C reuse.** `shop01b_sK+shopC` equals `ft01_sK@1M+shopC` on 300 / 300 / 300 games per seed (recomputed), which
  shows arm C never consults the head (shop or pack phase), so with the trunk gate passing on `final.zip`,
  `shop02_sK+shopC` would reproduce those rows game for game; no C panel is needed. `logs/shop01_primary.py --run
  shop02` pairs `shop02_sK` with `ft01_sK@1M+shopC` and skips the absent identity line cleanly.
- **Stop rules S1-S3 as rules.** Reference 20k-50k is about 15 records over about 370 episodes; the 50k window about
  620 episodes; with per-episode sd about 4, the difference's standard error is about 0.25, so S1's 1.5 is about six
  standard errors (not trigger-happy) and still catches a 16% collapse from 9.5 (not toothless). S2 at 1.5x (about 120
  steps per game) catches a loop, not a modest reroll increase, which is right for a compute guard. The 1M run's
  checkpoints land on the grid (`n_calls` 12,500 x 4 envs = 50,000 from `num_timesteps` 0). `stop` on the smoke returns
  exit 0 with a sane record. The synthetic tests (healthy / S1 / S2 / S3, extension 2 of 3) pass (3 passed, 1.7 s).
- **Extension rule and lane order.** `run extend` sits after the three `train` calls and before `plain_s1`; its input
  is TensorBoard only; the panels cannot inform it. 250k steps is about 3,086 episodes; difference SE about 0.09, so
  0.2 is about two SE as stated. The verdict stays the 1M one. (Change 4 is about the marker, not the order.)
- **Lane.** `set -euo pipefail`; `[ -e ] && return 0` is safe under `set -e`; `check` returns 3 on a fire and
  `at_checkpoint`'s `|| return 3` propagates it; `fire` writes the gate file before the kill; the fired seed is renamed
  after `wait`; the gate-file scan at the top stops any restart; the `mkdir` lock with an EXIT trap; `DRY=1` prints
  `next train shop02_s1`. `reevaluate.py --agents` merges by (agent, mode), replacing rows, so a rerun after a lost
  `.done` marker is safe. `scripted_shop.py` without `--record` writes nothing under `data/`; its arm A check raises
  `SystemExit` on DIFFERS (`scripted_shop.py:1190-1191`), so the lane stops. `reevaluate` and `scripted_shop` never run
  at once (sequential lane). Panels 5 workers x 1 thread via `machine.cap_torch_threads` as the pool initializer; the
  20-seed replay reproduced 60 / 60 rows.
- **Protocol step 2 contents.** Question, hypothesis, recipe from a named baseline, primary rule with pairing,
  secondary readouts with predictions, stop rules, monitoring (early warnings), cost measured on this box, known
  limits, disclosure of the 20-seed replay. The freeze row (sha256, commit) follows the changes.

## Claims to check

| claim | how to verify |
|---|---|
| 1M run ends at 1,001,472; checkpoints named by `num_timesteps` | `grep -n "while self.num_timesteps < total_timesteps" .balatro/lib/python3.13/site-packages/sb3_contrib/ppo_mask/ppo_mask.py` (line 452); `callbacks.py:298` `_checkpoint_path`; `python3 -c "print(488*2048, 489*2048)"` |
| `balatro/episodes` resets on resume (390 -> 25) | read `runs/shop02_smoke2a/tb` with `shop02_checks.scalars`; `train_ppo_baseline.py:121-123` |
| `train` skips only on `final.zip` | `scripts/shop02_lanes.sh` `train`: `[ -e "$RUNS/$run/final.zip" ] && return 0` |
| `extend.json` opened before Python runs | `run extend ... bash -c "... > $DATA/extend.json && cat ..."` |
| Section 6 names the value head trainable | `grep -n "value head trainable" notes/decisions/advisor/shop01c_result.md` (line 210) |
| sd 3.52-3.64, hw 0.40, unchanged 111-140, copies-mean 0.291; identity 300/300/300; shop01c changed 10-23% | recompute from `data/jackdaw_42404f6/per_seed.csv` (greedy rows) |
| 27 tensors, 11 frozen | `logs/shop02/facts_zip.log`; `shop02_checks.py trunk` output in the campaign log row |
| arm A DIFFERS raises | `scripts/scripted_shop.py:1182-1191` |
| reevaluate merges by (agent, mode) | `scripts/reevaluate.py:115`, `:229` |
| torch 2.14.1 | `.balatro/bin/python -c "import torch; print(torch.__version__)"` |
| three synthetic tests pass | `OMP_NUM_THREADS=1 .balatro/bin/python -m pytest -q tests/test_shop02.py -k "stop_rules or extension_rule or needs_resume"` |
| `DRY=1` prints `next train shop02_s1` | `DRY=1 bash scripts/shop02_lanes.sh` |
