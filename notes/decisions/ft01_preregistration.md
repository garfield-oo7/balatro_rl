# ft01 pre-registration

Draft of 29 Oct 2026 by the ft01 thread, from the advisor note that proposed the experiment
(`notes/decisions/advisor/gapw01_closeout.md` section 3) and the facts measured in `notes/decisions/ft01_facts.md`.
Revised the same day after the fresh advisor's review (`notes/decisions/advisor/ft01_draft_review.md`: eight required
changes, all applied; its numbers checked in the log). Revision check by the same reviewer: freeze after two wording
fixes (resume only from 50k checkpoints, never `final.zip`; name the weights L2 starts from), applied before the hash. Under the owner's standing instruction (28 Oct, "ask the
advisor and finish autonomously") a fresh Fable advisor, not the one that proposed ft01, reviews this file in place of
the owner; the freeze is a log row with the sha256 and commit of the final file (`notes/decisions/ft01_campaign.tsv`).
Later changes are dated amendment rows written before they take effect.

## Question and hypothesis
Three cloning recipes on the same 29k teacher decisions reached, copies-mean against run07_sK + C, -1.48
(teacher01bc), -0.87 (slot01) and -0.70 (gapw01). The best clone plays like the teacher where the teacher discards,
but cloning never sees the results of its own mistakes. PPO learns from exactly those results.

**Question:** does on-policy PPO training, with scripted shop C buying for the agent, add blinds to the gapw01
clones, and does the clone's prior survive the training or get erased?

**Hypothesis:** PPO from the gapw01 prior ends above the clone it started from on every seed, and the teacher's
discard habit survives in part (section "Secondary readouts").

## Recipe (one change from a named baseline)
**Baseline:** gapw01_sK, K = 1, 2, 3: the frozen clones `runs/gapw01_sK/final.zip` (sha256 ba3516f6... / b8265f37...
/ 99fc7e8b...), panel rows `gapw01_sK + shopC` 10.97 / 10.75 / 10.49 (`data/jackdaw_ca0c061/per_seed.csv`).

**The one change:** 1,000,000 PPO agent steps from those weights, in the run10 env with shop C making every shop and
pack decision (run08's arrangement):

    .balatro/bin/python scripts/train_ppo_baseline.py --resume runs/gapw01_sK/final.zip --timesteps 1000000 \
      --n-envs 8 --seed K --discard-menu --discard-draws 6 --actions 640 --seed-in-prefix --subproc \
      --shop C --shop-pool 4 --torch-threads 1 --run-name ft01_sK

PPO settings come from the clone's zip (facts section 1): lr 3e-4 constant, n_steps 512 x 8 envs = 4,096 steps per
update, batch 1024, 10 epochs, ent_coef 0.01, gamma 0.99, clip 0.2, a fresh Adam. On `--resume` the command-line
values of `--lr`, `--ent-coef`, `--n-steps`, `--batch-size`, `--gamma` and `--n-epochs` are ignored and the zip's are
used (`train_ppo_baseline.py:303-306`), so the manifest's `args` are not the effective hyperparameters; here they
coincide. The critic starts fitted to the teacher's discounted returns. RunWrapper reward as run07 to run10; no
KL-to-clone term, no new loss, no DAgger. `--seed K` must equal the clone's seed (it feeds the deal prefix
`TRAIN<K>x<worker>`; the clone's zip carries seed K). `--shop-pool 4` and running seeds side by side are
infrastructure: seed 1's policy after 20k steps is bit-identical at pool 0, 2 and 4 and alone or in two or three lanes
(facts section 2).

Honesty note for the write-up: the change is "PPO with shop C in the loop in run10's env", a combination never trained
from scratch. If ft01 beats run07 + C, the prior's share of the gain is not identified; run10_sK@2M + C (10.87 to
11.24) is the nearest from-scratch reference and is reported beside the result.

**Which model is which row.** SB3 trains whole 4,096-step rollouts, so the run ends at 1,003,520 steps (`final.zip`).
The panel rows use the 50k checkpoints, which land exactly: `ft01_sK@500k` = `runs/ft01_sK/ckpt/ppo_500000_steps.zip`,
`ft01_sK@1M` = `ckpt/ppo_1000000_steps.zip`, and, if the extension below runs, `ft01_sK@2M` = `ckpt/ppo_2000000_steps.zip`.
`final.zip` is neither evaluated (an extension would overwrite it) nor a resume source: `CheckpointCallback` counts
calls from 0 on every resume, so a resume from `final.zip` (1,003,520) would shift the grid off 50k multiples.

**Budget: 1M steps, a cost-bounded first look, with a pre-registered extension to 2M.** Measured: 29 steps/s alone,
16 per run with three side by side (box total 48), against the proposal's 50-90 estimate. 2M for three seeds is 35 h
of wall time; 1M is 17 h. PPO in this project kept gaining on the panel past 1M: run08 final (5M) minus @2M +0.47 /
+0.31 / +0.33 (copies-mean +0.37 +/- 0.27), run10_s1 + C 10.29 at 1M, 10.87 at 2M, 11.38 at 5M. So NO MEASURED
DIFFERENCE at 1M cannot separate "PPO adds nothing to the prior" from "PPO needs longer". 1M is acceptable because
the exit rule sends both cases to the same next step (L2), not because the gain comes early.

**Extension rule (fixed now):** if at 1M the verdict is NO MEASURED DIFFERENCE, the copies-mean of ft01_sK@1M + C minus
gapw01_sK + C is above zero, and the copies-mean of (ft01_sK@1M + C minus ft01_sK@500k + C, paired) is above zero, then
every seed continues to 2M (`scripts/ft01_lanes.sh 2000000 K`, resuming from `runs/ft01_sK/ckpt/ppo_1000000_steps.zip`,
same run folder; the 3,520 steps in `final.zip` past 1M are dropped so the grid stays on 50k multiples and
`ppo_2000000_steps.zip` exists) and the
primary verdict is taken at 2M only, with the 1M reading reported as interim. Otherwise 1M is final. Caveat: an
extension decided on the 1M reading slightly raises the chance of a false IMPROVES; the three-way rule at the final
budget keeps it small, and the 1M reading is reported either way.

**Schedule and launch.** All three seeds start together as three lanes: one systemd unit per seed
(`ft01-s1`, `ft01-s2`, `ft01-s3`) running `scripts/ft01_lanes.sh 1000000 K`, log `logs/ft01_sK.log`. The lane script
follows `scripts/run10_lanes.sh`: skip a seed whose `ckpt/ppo_<TOTAL>_steps.zip` exists, `mkdir` lock
`runs/ft01_sK.lock`, and resume from the newest `ckpt/ppo_<step>_steps.zip` whose step is a multiple of 50,000 (never
from `final.zip`), or from the clone when the run folder has none. After a reboot (protocol step 5) the same command resumes each seed from its last 50k
checkpoint (`--resume runs/ft01_sK/ckpt/ppo_<step>_steps.zip --timesteps 1000000 --run-name ft01_sK`, log
`logs/ft01_sK.resume.log`; the checkpoint grid stays on 50k multiples), after removing the stale lock. Seed-1 gates
stop every seed. Reason for lanes: three lanes give the most steps per hour measured (48 vs 29 alone); seeds 2 and 3
after seed 1's gate would cost about 5 h of wall time.

**Memory check.** Three lanes are 3 trainers (0.9 GB each), 24 env workers and 96 pool helpers (not measured), plus a
2-worker panel at the 500k gate; 10.9 GB is available. `free -m` is logged 10 minutes after launch and again before the
gate panel starts. If available memory is under 2.5 GB before the panel, the panel runs at 1 worker. If it is under
1.5 GB at the 10-minute reading, the lanes are restarted at `--shop-pool 2` (bit-identical, so an infrastructure
amendment, logged before it takes effect).

## Gates on seed 1 (each stops all three seeds if it fires)
- **(a) Update health, first 500k:** approx_kl above 0.02 or clip fraction above 0.15, averaged over the last 12
  rollouts (about 49k steps), at any point in the first 500k (run09/run10's rule; smoke: 0.006-0.007 and 0.05-0.06).
  Fires: stop, keep folders as `ft01_sK_stopped_<step>`; boundary rule: one rerun of all seeds at lr 1e-4 under the
  run name `ft01lr_sK` (own registration in `RECIPE_FLAGS` / `ROWS`, own panel `--out` folders), so no panel resume or
  recorded row mixes the two models. The `--lr` override on `--resume` is written test-first only then.
- **(b) Forgetting gate at 500k:** `ft01_s1@500k + C` minus `gapw01_s1 + C` on the 300-seed panel at or below -1.0
  (two per-seed half-widths) -> stop all seeds and hold an advisor round, which decides between resume (from the 50k
  checkpoints) and abandon using: batch-2 exact agreement of ft01_s1@500k (below 0.35: the prior was erased), the
  training-blinds slope from 300k to 500k, and the 500k panel by ante band. **Prediction for the 500k panel:** -0.3 to
  +0.4 versus the clone.
- The gate panel runs from a systemd queue unit (`ft01-gate`, pattern `logs/run10_eval_queue.sh`) that waits for
  `runs/ft01_s1/ckpt/ppo_500000_steps.zip`, so it does not depend on an agent being awake:
  `reevaluate.py --agents ft01_s1@500k --workers 2` (plain rows first: `--record` needs arm A), then
  `scripted_shop.py --run ft01@500k --models ft01_s1@500k --arms A C --versus gapw01 --record --workers 2
  --out runs/ft01_s1_500k_shopC_panel`. Never beside another `--record` or `reevaluate.py` (both rewrite
  `data/jackdaw_ca0c061/*.csv`).
Each seed also has gate (a) on its own. A seed stopped by it is reported and not replaced.

## Primary result and verdict rule
Per panel seed (300 seeds, offset 100000, greedy, paired), **ft01_sK@1M + C minus gapw01_sK + C** for K = 1, 2, 3
(at 2M if the extension runs), with 95% CI 1.96 sd / sqrt(300); copies-mean the mean over K of the per-seed
differences, its CI from the per-panel-seed mean of the three differences.
- **IMPROVES:** every seed's mean above zero and the copies-mean CI above zero.
- **WORSE:** every seed's mean below zero and the copies-mean CI below zero.
- Otherwise **NO MEASURED DIFFERENCE**.
A stopped seed counts as not above zero: IMPROVES is then impossible, and the verdict is reported over the seeds that
finished with the stop named.
Reported beside it, paired, same form: minus run07_sK + C and minus run08_sK + C (the bar: a CI above zero there is
the first agent past run07 + C), minus run10_sK@2M + C (K = 1, 3: the seeds with both), minus the lookahead + C
(13.09; read from `runs/step0_lookahead_shopC/per_seed.csv`, arm C, since `--versus` takes one recorded base), and
the @500k checkpoint against the clone. Expected precision: per seed about +/- 0.50, copies-mean about +/- 0.29 to
0.34 (gapw01's); the CI against the clone may come out tighter, because a fine-tuned copy stays correlated with its
own starting weights.

**Prediction (stated before any panel):** per seed +0.4 (range -0.3 to +1.2) over the clone; copies-mean vs run07 + C
about -0.3 (range -0.9 to +0.4). Basis: the clone sits 0.7 below run07 + C; run10 from scratch reached 4.2-4.9 training
blinds near 1M and 6.5-7.0 at 5M, so 1M is early in a PPO curve; the smoke shows healthy first updates and a critic
already fitted (explained variance 0.6). Low confidence: no fine-tune of a clone has been measured in this project.

## Secondary readouts, predictions stated now
1. **Distance from the teacher** (batch 2, `runs/teacher01_data2`, 435 games never trained on; `agreement_readout.py
   --eval-data --model`): exact agreement and share of the value gap lost on the kind, at 0 / 500k / 1M per seed.
   Prediction: exact 0.50 -> 0.42 to 0.48 at 1M; share lost rises from 0.24-0.27 but stays under 0.35.
2. **Failure analysis of ft01_s1@1M + C** (`failure_analysis.py`, as gapw01 readout 2): deaths holding a discard on a
   blind the lookahead clears 70 (gapw01_s1) -> between 56 and 85; deaths by Ante 2 (blinds below 6) 48 -> fewer; the
   in-reach versus weak-board split (prediction: weak-board deaths rise from 92 toward 110-130 of 298, the economy
   becomes the main killer).
3. **Training diagnostics per rollout:** approx_kl, clip fraction, entropy, explained variance (prediction: explained
   variance stays above 0.4 throughout), training mean ante (starts 3.4-3.6).
4. **Agent actions outside hand play** (shop C acts in the shop): SellJoker and other non-hand shares per rollout, as
   run08 (prediction: under 1% of agent actions).
5. **Five-card discard share** on panel seeds 100000-100049 (`diagnose_hand_play.py`, as gapw01 readout 4): clone
   66 / 71 / 65%, lookahead 40%; prediction: no clear direction, reported.
6. **Plain rows (own shop)** of ft01_sK@500k and @1M, which come with the arm-A check: whether PPO with shop C in the
   loop changed the agent's own shop play (clone 2.90 / 2.86 / 2.77). Prediction: within +/- 0.5 of the clone.
Every readout is reported as measured or as not measured.

## Monitoring (not stop rules)
- At launch: each lane's log shows its own deal prefix (`TRAIN1x`, `TRAIN2x`, `TRAIN3x` in the manifest's
  `seed_in_prefix` and `seed`), logged as a one-line harness check.
- At 300k: training mean ante below 2.5 (the clone starts at 3.4-3.6), SellJoker above 2% of agent actions, explained
  variance below 0.2.
- Throughout: `balatro/truncations` or `dead_ends` above zero; window steps/s under 12 per lane (re-estimate the end
  time and log it).
Each is logged and brought to an advisor round, not acted on alone.

## Tooling, test-first, before launch
1. Register ft01 in `scripted_shop.py` (`RECIPE_FLAGS["ft01"]` as gapw01; training seeds default 1-3; checkpoint tags
   `500k` and `1M`) and `reevaluate.py` (rows `ft01_sK@500k`, `ft01_sK@1M`, `ft01_sK@2M` with honest_menu,
   discard_menu, actions 640). Tests as gapw01's registration test.
2. `agreement_readout.py --model PATH` to score a PPO checkpoint while `--run` still names the clone folder (its
   `bc_log.json` lists the games trained on, so the refusal check stays). Test: `--model` equal to the clone's
   `final.zip` reproduces the default path's numbers exactly.
3. `scripts/ft01_lanes.sh TOTAL K...` (target steps, seeds): the resume-source choice above, a dry-run mode that
   prints the command and the expected last checkpoint, tested on a temporary runs folder (a resume from
   `ppo_1000000_steps.zip` with TOTAL 2,000,000 ends at 2,003,520 with last checkpoint `ppo_2000000_steps.zip`).
4. `--lr` on `--resume` and the `ft01lr` registration only if gate (a) fires.

## Expected cost on the Linux box (8 cores, 14.5 GB)
Training: about 17 h wall for three seeds side by side at 16 steps/s each (measured in the 20k smoke; episodes get
longer as the agent improves, so it may slow). The 500k gate panel beside three saturated lanes: 2 to 3 h, and it
slows training. Panels after training ends run at 6 workers (about 30 min each). Batch-2 readouts and the failure
analysis: about 2 h. Total about 20-22 h from launch to verdict; an extension to 2M adds about 17 h.

## Risks stated now
- The prior is erased in the first updates (exact agreement below 0.35 at 500k and the panel at run07's level): the
  fine-tune becomes run08 with a different start. Gate (b) only catches the destructive case (-1.0); a quiet erasure
  shows in readout 1.
- The clone's entropy is lower than a PPO agent's (entropy loss -1.2 vs run10's -1.0 at 5M); ent_coef 0.01 may push
  it up and blur the prior.
- 1M steps may be too short to see a gain (run08 and run10 kept gaining past 2M); the extension rule and the
  500k-to-1M slope address it.
- The critic was fitted to the teacher's returns (higher than the student's); early advantages are biased negative.
  PPO normalizes advantages per batch, and explained variance 0.6 in the smoke says it is not far off.
- Memory with 96 pool helpers was never measured; the memory check above handles it.

## Exit (a recommendation, decided by the post-verdict advisor round)
- IMPROVES and at least one seed's CI above run07 + C: the first result past the bar at L1; write up, then L2 from
  ft01's weights (`ft01_sK@1M`, or `ft01_sK@2M` after an extension).
- IMPROVES but no seed past run07 + C: L1 hand play is at this network's ceiling; move to L2 (learn the shop).
- NO MEASURED DIFFERENCE or WORSE (at the final budget): PPO at this budget does not add to the prior; diagnose
  forgetting versus under-training from readout 1 and move to L2 either way.
