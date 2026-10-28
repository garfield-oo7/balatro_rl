# Advisor review of the ft01 draft pre-registration (29 Oct 2026)

Reviewer: a fresh Claude Fable advisor that had no part in proposing ft01 (the proposal is
`notes/decisions/advisor/gapw01_closeout.md` section 3). Reviewed: `notes/decisions/ft01_preregistration_DRAFT.md`
against `notes/decisions/ft01_facts.md`, `notes/decisions/ft01_campaign.tsv`, the code
(`scripts/train_ppo_baseline.py`, `scripts/scripted_shop.py`, `scripts/reevaluate.py`,
`scripts/agreement_readout.py`, `scripts/train_bc.py`, SB3's `base_class.py` and `on_policy_algorithm.py`),
the smoke logs (`logs/ft01_smoke_pool{0,4}.log`, `logs/ft01_smoke_lane3a.log`, `logs/ft01_smoke*.sh`),
`data/jackdaw_ca0c061/per_seed.csv`, `data/training_curves.csv`, the run08 / run10 / gapw01 pre-registrations
and `notes/decisions/run09_campaign.tsv`. Limits kept: no code edits, no edits to existing files, no runs;
diagnostics were a few CSV reads and `free -m`.

Plain-language note for the owner: a "fine-tune" means starting PPO from weights that already play
(here the gapw01 clone, which copies the lookahead teacher) instead of from random weights. The risk the
draft is built around is "forgetting": the first noisy PPO updates can wipe out what the clone knew.

## Verdict: freeze after the listed changes

The experiment is worth running and the command is right. The draft's reason for cutting the budget to 1M
is false on the project's own data (run08 and run10 both kept gaining on the panel after 2M), so the
budget section has to be rewritten honestly and a pre-registered extension rule added; two tooling
and infrastructure gaps could make a reported number wrong (name collisions on a rerun; the 500k gate
panel has no owner and no memory headroom check). Eight required changes, none of which changes the
recipe. Optional suggestions follow separately.

## Required changes

1. **Rewrite the budget justification; it rests on a false claim.** The draft says "run08's gain over
   run07's curve came early (no panel difference at 2M, 3.35M, 5M)". From `per_seed.csv` (greedy, paired per
   panel seed): run08_sK final (5M) + C minus run08_sK@2M + C is +0.47 +/- 0.47, +0.31 +/- 0.47, +0.33 +/- 0.42;
   copies-mean +0.37 +/- 0.27, which is IMPROVES by the project's own rule. 3.35M minus 2M: +0.24, +0.18,
   +0.06. run10_s1 + C: 10.29 at 1M (run10diag1M), 10.87 at 2M, 11.38 at 5M. In this project PPO on the
   panel keeps rising by roughly +0.4 to +0.6 per doubling of steps past 1M. State instead: 1M is a
   cost-bounded first look (17 h for three lanes at the measured 16 steps/s), and a NO MEASURED DIFFERENCE
   at 1M cannot separate "PPO adds nothing to the prior" from "PPO needs longer". The draft's exit rule
   already sends both cases to L2, so the decision is the same either way; say that this is why 1M is
   acceptable, not that the gain comes early.

2. **Pre-register the 2M extension, so it is not invented after the result.** Concrete rule: if at 1M the
   verdict is NO MEASURED DIFFERENCE, the copies-mean versus the clone is above zero, and the copies-mean
   of (@1M minus @500k, paired) is above zero, then every seed is continued to 2M with
   `--resume runs/ft01_sK/final.zip --timesteps 2000000 --run-name ft01_sK` (same folder; the code keeps
   `num_timesteps`, the checkpoint grid and the TensorBoard stream, and `final.zip` carries the Adam state),
   and the primary verdict is taken at 2M only, with the 1M reading reported as interim. Otherwise 1M is
   final. If the thread prefers no extension, write "1M is final; no extension" explicitly. Either way the
   verdict budget must be fixed before launch.

3. **Name the model behind each panel row.** SB3 trains whole rollouts of 4,096 steps, so `--timesteps
   1000000` ends at 1,003,520 steps: `final.zip` (1,003,520) and `ckpt/ppo_1000000_steps.zip` (1,000,000)
   are different models. State that the row `ft01_sK` is `final.zip` (as every earlier run) and `ft01_sK@500k`
   is `ckpt/ppo_500000_steps.zip` (the callback saves every 6,250 calls x 8 envs = 50,000 steps, so that file
   exists exactly). Also note in the recipe that on `--resume` the CLI values of `--lr`, `--ent-coef`,
   `--n-steps`, `--batch-size`, `--gamma` and `--n-epochs` are ignored and the zip's values are used
   (`train_ppo_baseline.py` lines 303-306; the manifest's `args` are therefore not the effective
   hyperparameters, they merely coincide here).

4. **Distinct run names for any rerun, or numbers get silently mixed.** The gate (a) boundary rule is "one
   rerun of all seeds at lr 1e-4". If that rerun reuses `ft01_sK`: `scripted_shop.py --out
   runs/ft01_sK_shopC_panel` resumes per game from `ckpt/<agent>_<arm>.jsonl` keyed by agent name and
   thresholds only (`run_job`, lines 737-747), so a panel of the new model would reuse games played by the old
   one; and `--record` and `reevaluate.py` replace rows by agent name, so the stopped model's rows vanish.
   Pre-register the rerun's name now (e.g. `ft01lr_sK`), its registration in `RECIPE_FLAGS` / `ROWS`, and
   its own `--out` folder. The stopped folders `ft01_sK_stopped_<step>` already avoid the training-side clash.

5. **Say what a stopped seed does to the verdict.** The draft says a seed that fires gate (a) alone is
   "stopped and reported, not replaced", but the primary rule needs three means. Write it down as the protocol
   does: a stopped seed counts as not above zero, so IMPROVES is impossible with a stopped seed, and the
   verdict is reported over the seeds that finished with the stop named.

6. **Give the 500k gate panel an owner, exact commands, and a memory check.** Gate (b) needs, beside three
   training lanes: plain rows first (`--record` refuses without arm A, `scripted_shop.py` lines 1057-1065),
   then the + C panel. Pre-register the commands and run them from a systemd queue unit that waits for
   `runs/ft01_s1/ckpt/ppo_500000_steps.zip` (pattern `logs/run10_eval_queue.sh`), so the gate does not depend
   on an agent being awake:
   `reevaluate.py --agents ft01_s1@500k --workers 2 --note ...` then
   `scripted_shop.py --run ft01@500k --models ft01_s1@500k --arms A C --versus gapw01 --record --workers 2
   --out runs/ft01_s1_500k_shopC_panel`. Memory: three lanes are 3 trainers at 0.9 GB plus 24 env workers at
   about 0.19 GB plus 96 pool helpers (4 per worker; about 50 MB each by the comment in
   `train_ppo_baseline.py`), roughly 9 to 10 GB, plus 2 panel workers at 0.75 GB; `free -m` now shows 10.9 GB
   available. The three-lane smoke ran without a panel beside it and helper memory was not measured. Require
   a `free -m` reading logged 10 minutes after launch and again before the gate panel starts, with the
   fallback written now (panel at 1 worker if available memory is under 2.5 GB). The 19 Oct swap incident
   is the precedent.

7. **Make gate (b) a stop-and-advisor-round, not an automatic abandonment, and add its evidence.** At
   -1.0 (two per-seed CI half-widths below the clone) the reading is real, not noise; the problem is that a
   fine-tune often dips first and recovers, and -1.0 at 500k cannot tell a transient dip from a destroyed
   prior. Keep -1.0 as the trigger, keep "stop all seeds" (nothing wasted: the 50k checkpoints allow a
   resume), and state that the advisor round decides between resume and abandon using three things the
   draft already collects: the batch-2 exact agreement at 500k (below 0.35 = erased, per the proposal's own
   line), the training-blinds slope from 300k to 500k, and the 500k panel by ante band. Also state a
   prediction for the 500k panel itself (I would write -0.3 to +0.4 versus the clone) so a dip is recognised
   as predicted or not.

8. **Add a lane script with the crash-recovery conventions.** The protocol's launch pattern
   (`scripts/run10_lanes.sh`: skip if `final.zip` exists, `mkdir` lock per seed, one systemd unit per lane,
   log to `logs/ft01_sK.log`) is not named in the draft. Pre-register it, with the resume command for a
   reboot: `--resume runs/ft01_sK/ckpt/ppo_<step>_steps.zip --timesteps 1000000 --run-name ft01_sK`
   (the checkpoint grid stays on 50k multiples because `n_calls` restarts at the resumed step).

## Answers to the questions asked

**Is the recipe one change, and is the command right?** Yes, with the caveats in changes 3 and 4. Checked
against the code: `MaskablePPO.load` (`base_class.py` lines 718-740) sets `_last_obs` to `None` (fresh env
reset), updates `n_envs` from the passed env (8, so a 4,096-step rollout buffer) and calls `_setup_model`,
which rebuilds the lr schedule from the saved constant 3e-4 and calls `set_random_seed(seed)` with the
clone's seed (`on_policy_algorithm.py` lines 115-117). `--seed K` on resume only feeds the deal prefix
`TRAIN<K>x<worker>`, as the facts say; `--seed-in-prefix` is in the command, so the three seeds play
different games. `reset_num_timesteps=False` is harmless at `num_timesteps` 0. The clone's zip carries
run10's PPO settings from `train_bc.build_model` (line 120) and an optimizer with no Adam moments, so PPO
starts with fresh Adam at 3e-4 over every weight including the slot head. `runs/ft01_s[123]` do not exist,
so there is no folder clash. One honesty point to state in the write-up, not a change: the "one change" is
really "PPO with shop C in the loop in run10's env", a combination never trained from scratch, so if ft01
beats run07 + C the prior's share of the gain is not identified (run10_sK@2M + C, 10.87 to 11.24, is the
nearest from-scratch reference and should be reported beside the result).

**Budget.** 1M versus 2M: the measured speeds are verified in the logs (29 steps/s alone in
`ft01_smoke_pool4.log`, 16 per lane in `ft01_smoke_lane3a.log`; 1M at 16 steps/s is 17.4 h). 1M is
acceptable only on the decision argument of change 1 and with the extension rule of change 2. Better use of
the same box time: none. Three lanes give 48 steps/s box total against 29 alone, the best throughput
measured; seed 1 alone then seeds 2 and 3 together would take about 23 h for the same 3M steps; two seeds
to 2M (26 h) loses the three-copy rule; a faster shop C must stay bit-identical to the panel's arm C and is a
tooling project (facts section 6, 79% of time in the shop). Expect steps/s to fall as episodes reach later
antes (more jokers per scored hand); the draft says so, and a monitoring line "window steps/s under 12 per
lane: re-estimate the end time" would keep the ETA honest.

**Schedule.** Three lanes with seed-1 gates stopping all is sound: the facts show seed 1's policy is
bit-identical alone or in lanes, so lanes are infrastructure. The 500k gate on seed 1 arrives at about 8.7 h;
the panel beside the lanes takes 2 to 3 h (slower than the draft's 1.5 h because the box is saturated), so
a stop would land at about 650k on every seed, costing roughly 1.9M lane-steps against the 5 h the lanes
save. Reasonable.

**Verdict rule, gates, predictions, readouts.** The primary rule matches gapw01's and the code's pairing
(`vs_recorded`, `pair_seed`: K pairs with K; `gapw01_sK+shopC` rows exist with 300 seeds each). The CI
against the clone may come out tighter than +/- 0.50 because a fine-tuned copy stays correlated with its
own starting weights (gapw01 copies correlate 0.62 to 0.65 with each other); that is fine, state it so a
narrower CI is not read as an error. Changes 5 and 7 cover the gaps. The prediction +0.4 per seed with range
-0.3 to +1.2 and low confidence is acceptable. The secondary readouts are testable; readout 1 needs the
`--model` override (facts section 4) and its test is well chosen (the clone's own `final.zip` must reproduce
`data/gapw01/batch2_*.json` exactly). Readout 2's 70 (deaths holding a discard the lookahead clears) is the
gapw01 log's number; the closeout's 177 / 176 in-reach counts were not reproduced, so do not quote those.

**Tooling list.** Complete once changes 4, 6 and 8 are added. The registrations are small:
`CHECKPOINTS["500k"] = 500_000`, `RECIPE_FLAGS["ft01"] = dict(discard_menu=True, actions=640)`
(`recipe_flags` strips `@tag` and `_sK`, so `ft01_s1@500k` resolves to `ft01`), `TRAINING_SEEDS` default
(1, 2, 3) already applies, and `reevaluate.ROWS` entries for `ft01_sK` and `ft01_sK@500k` with
`honest_menu, discard_menu, actions 640`. The lookahead + C comparison reads
`runs/step0_lookahead_shopC/per_seed.csv` (columns player, arm, seed, blinds; 1,200 rows, arms A to D),
not `data/`; say so, since `--versus` takes one base and the lookahead is not a recorded agent.

## Checks that passed (so the thread does not redo them)

- Baseline rows: gapw01_sK + C 10.97 / 10.75 / 10.49, n = 300 each; run07 + C 11.21 / 11.74 / 11.38
  (copies-mean 11.44); run08 + C 11.54 / 11.28 / 11.35. Paired: gapw01 minus run07 -0.24 +/- 0.48, -0.99 +/- 0.54,
  -0.89 +/- 0.48, copies-mean -0.70 +/- 0.34; minus slot01 +0.44 / +0.37 / -0.32, copies-mean +0.16 +/- 0.29.
  All as the draft and the gapw01 log state.
- Smoke: approx_kl 0.0064 / 0.0069 / 0.0068 / 0.0063, clip 0.061 / 0.053 / 0.059 / 0.046, explained variance
  0.63 / 0.65 / 0.64 / 0.59, entropy loss -1.20 to -1.27, identical lines in the pool-0, pool-4 and lane-3a
  logs (the determinism claim holds at the log level too). `runs/ft01_smoke_src/final.zip` has the same
  sha256 as `runs/gapw01_s1/final.zip` (ba3516f6...), so the smoke ran on the real clone.
- Cost: 29 steps/s alone, 16 per lane; 1M at 16 is 17.4 h, at 29 is 9.6 h (draft 9.4, a rounding).
- run10_s1 training blinds 4.15 to 4.6 near 1M and 6.85 to 6.98 near 5M (`training_curves.csv`), matching
  the draft's "4.5-4.9 at 1M, 6.5-7.0 at 5M" basis for the prediction.
- `scripts/failure_analysis.py` and `scripts/diagnose_hand_play.py` exist; the checkpoint folder for 1M is
  20 files of about 6.5 MB (run10's 100 checkpoints are 653 MB), no disk concern.
- Working tree clean at HEAD 949d0a4; nothing training; box idle.

## Optional suggestions

- Report the plain rows (own shop) of `ft01_sK` and `ft01_sK@500k` as a readout; they come free from the
  arm-A check and show whether PPO changed anything outside hand play.
- Add `balatro/truncations` and `dead_ends` above zero to the monitoring list (both were 0 in the smoke;
  with shop C the agent-step cap is 600 and a deep run could approach it).
- Log at launch, from each lane's first log lines, that the three seeds deal different prefixes
  (`TRAIN1x`, `TRAIN2x`, `TRAIN3x`) as a one-line harness check.
- Consider `--shop-pool 8` for a single lane only if a lane ever runs alone (pool 0 -> 2 -> 4 gave 16 -> 23 -> 29
  steps/s); with three lanes the cores are already full, so it buys nothing now.
- State the sequential-test caveat for change 2 in one line: an optional extension decided on the 1M
  reading slightly raises the chance of a false IMPROVES; the three-way rule and the CI at the final budget
  keep it small, and the 1M reading is reported either way.

## Claims to check

per_seed.csv (greedy): run08 final minus @2M +0.47 +/- 0.47 / +0.31 +/- 0.47 / +0.33 +/- 0.42, copies-mean
+0.37 +/- 0.27; @3.35M minus @2M +0.24 / +0.18 / +0.06; run10 + C s1 11.38 (2M 10.87), s3 11.76 (11.17), s4
11.14 (11.24), s5 11.71 (10.91), s6 11.56 (10.93); run10_s1@1M + C 10.29 (run09_campaign.tsv row 53);
gapw01 inter-copy correlations 0.62 / 0.64 / 0.65; per-seed sd 4.79 / 4.97 / 5.04. Code: train_ppo_baseline.py
303-306 (resume ignores CLI hyperparameters), 311-313 (CheckpointCallback 50_000 // n_envs), 317 (learn with
reset_num_timesteps=not resume); scripted_shop.py 728-765 (per-game resume keyed by agent and thresholds),
800-829 (CHECKPOINTS, RECIPE_FLAGS, model_set), 885-922 (pair_seed, vs_recorded), 1057-1065 (arm A required
for --record); reevaluate.py 31-78 (ROWS), 89-96 (merge by agent, mode); agreement_readout.py 124-137
(bc_log refusal check; model path fixed to run/final.zip); base_class.py 718-740 (load: _last_obs None,
n_envs from env, _setup_model); on_policy_algorithm.py 115-117 (set_random_seed(self.seed)). Memory:
free -m total 14,819 MB, available 10,937 MB at review time; trainer max RSS 903-906 MB in the lane logs.

## Revision check (29 Oct 2026, same advisor; `notes/decisions/ft01_preregistration.md` at commit fcf9bdd)

All eight required changes read correctly: the budget reason is rewritten on the checked run08 / run10
numbers; the extension rule is fixed with its three conditions and the caveat; the rows are named per
checkpoint; the rerun name `ft01lr_sK` has its own registration and `--out`; the stopped-seed rule is in the
verdict section; the gate panel has a unit, commands and the memory check with both fallbacks; gate (b) is
stop-all plus advisor round with the three pieces of evidence and a 500k prediction; the lane script and
reboot resume are specified. The optional suggestions (plain rows, truncations, prefix check, steps/s line,
sequential caveat) were taken too.

**The thread's own change (primary row `ft01_sK@1M` = `ckpt/ppo_1000000_steps.zip`) is sound, and better than
`final.zip`: the evaluated model is a file nothing overwrites, and it is exactly 1M steps. One consequence is
not yet carried through, and it would break the extension's row:**

1. **The extension must resume from `ckpt/ppo_1000000_steps.zip`, not `final.zip`.** SB3's
   `CheckpointCallback` saves when `n_calls % 6250 == 0` and names the file by `num_timesteps`
   (`callbacks.py` lines 299-302 in the installed copy); `n_calls` restarts at 0 on every resume. Resuming
   from `final.zip` (1,003,520) puts the grid at 1,053,520, 1,103,520, ... 1,953,520, and the run ends at
   2,002,944 (244 rollouts of 4,096 from 996,480 remaining), so `ckpt/ppo_2000000_steps.zip` is never written
   and the pre-registered `ft01_sK@2M` row has no model. Resuming from the 1M checkpoint keeps the grid on 50k
   multiples (run10_s6, resumed from its 3.50M checkpoint, has `ppo_5000000_steps.zip`; the checkpoints carry
   the Adam state like `final.zip`, both are `model.save`), discards only the 3,520 steps past 1M, and makes
   the continued model the evaluated one. Wording fixes, each concrete:
   - Extension rule: replace "resuming from `final.zip`, same run folder" with "resuming from
     `runs/ft01_sK/ckpt/ppo_1000000_steps.zip`, same run folder (the 3,520 steps in `final.zip` past 1M are
     dropped so the checkpoint grid stays on 50k multiples and `ppo_2000000_steps.zip` exists)".
   - Schedule and launch, lane script: replace "resume from the newest of `final.zip` and
     `ckpt/ppo_<step>_steps.zip`" with "resume from the newest `ckpt/ppo_<step>_steps.zip` whose step is a
     multiple of 50,000, never from `final.zip`", and "skip a seed whose `final.zip` already holds the target
     steps" with "skip a seed whose `ckpt/ppo_<TOTAL>_steps.zip` exists".
   - Tooling item 3: add the test "a resume from `ppo_1000000_steps.zip` with TOTAL 2,000,000 names its last
     checkpoint `ppo_2000000_steps.zip`" (a dry run that prints the command and the expected grid is enough).
   - "Which model is which row": add one sentence that `final.zip` is also never used as a resume source.

2. **Exit section, first bullet:** "then L2 from ft01's weights" should name the file, `ft01_sK@1M` (or `@2M`
   after an extension), for the same reason.

Everything else is consistent across the file: readouts 1, 2 and 6 and the tooling registrations name the
`@500k`, `@1M` and `@2M` rows and no plain `ft01_sK` row; the reboot resume from a 50k checkpoint stays on
the grid; the lr-rerun names cannot collide. Verdict: **freeze after the two wording fixes above** (both
are text; no code or recipe change).
