# ft01 pre-registration (DRAFT)

Draft of 29 Oct 2026 by the ft01 thread, from the advisor note that proposed the experiment
(`notes/decisions/advisor/gapw01_closeout.md` section 3) and the facts measured in `notes/decisions/ft01_facts.md`.
Under the owner's standing instruction (28 Oct, "ask the advisor and finish autonomously") a fresh Fable advisor, not
the one that proposed ft01, reviews this draft in place of the owner; the freeze is a log row with the sha256 and
commit of the final file (`notes/decisions/ft01_campaign.tsv`). Later changes are dated amendment rows written
before they take effect.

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
update, batch 1024, 10 epochs, ent_coef 0.01, gamma 0.99, clip 0.2, a fresh Adam. The critic starts fitted to the
teacher's discounted returns. RunWrapper reward as run07 to run10; no KL-to-clone term, no new loss, no DAgger.
`--seed K` must equal the clone's seed (it feeds the deal prefix `TRAIN<K>x<worker>`; the clone's zip carries seed K).
`--shop-pool 4` and running seeds side by side are infrastructure: seed 1's policy after 20k steps is bit-identical at
pool 0, 2 and 4 and alone or in two or three lanes (facts section 2).

**Budget: 1M steps, not the proposal's 2M.** The proposal estimated 50 to 90 steps/s and said that below 40 steps/s
the budget should drop to 1M with the go gate at 500k. Measured: 29 steps/s alone, 16 per run with three side by side
(box total 48). 2M steps for three seeds is 35 h of wall time; 1M is 17 h. run08's gain over run07's curve came early
(no panel difference at 2M, 3.35M, 5M). The 50k checkpoints keep the curve, so the 500k point is read as well.
Reviewer: if you judge 2M necessary for the question, say so; it is the one plan choice with a large cost.

**Schedule:** all three seeds start together as three lanes (one systemd unit per seed, logs `logs/ft01_sK.log`).
The seed-1 gates below stop every seed if they fire. Reason: wall time is the scarce resource; starting seeds 2 and 3
only after seed 1's 500k gate would cost about 5 h of wall time to save lane time that would otherwise sit idle.

## Gates on seed 1 (each stops all three seeds if it fires)
- **(a) Update health, first 500k:** approx_kl above 0.02 or clip fraction above 0.15, averaged over the last 12
  rollouts (about 49k steps), at any point in the first 500k (run09/run10's rule; smoke: 0.006-0.007 and 0.05-0.06).
  Fires: stop, keep folders as `ft01_sK_stopped_<step>`; boundary rule: one rerun of all seeds at lr 1e-4 (needs an
  `--lr` override on `--resume`, tooling written test-first only then).
- **(b) Forgetting gate at 500k:** `ft01_s1@500k + C` minus `gapw01_s1 + C` on the 300-seed panel, at or below -1.0
  -> stop and diagnose (the prior was destroyed). Panel at 2 workers beside training.
Each seed also has gate (a) on its own (a seed that fires it alone is stopped and reported, not replaced).

## Primary result and verdict rule
Per panel seed (300 seeds, offset 100000, greedy, paired), **ft01_sK + C minus gapw01_sK + C** for K = 1, 2, 3, with
95% CI 1.96 sd / sqrt(300); copies-mean the mean over K of the per-seed differences, its CI from the per-panel-seed
mean of the three differences.
- **IMPROVES:** every seed's mean above zero and the copies-mean CI above zero.
- **WORSE:** every seed's mean below zero and the copies-mean CI below zero.
- Otherwise **NO MEASURED DIFFERENCE**.
Reported beside it, paired, same form: minus run07_sK + C and minus run08_sK + C (the bar: a CI above zero there is
the first agent past run07 + C), minus the lookahead + C (13.09), and the @500k checkpoint against the clone.
Expected precision: per seed about +/- 0.50, copies-mean about +/- 0.29 to 0.34 (gapw01's).

**Prediction (stated before any panel):** per seed +0.4 (range -0.3 to +1.2) over the clone; copies-mean vs run07 + C
about -0.3 (range -0.9 to +0.4). Basis: the clone sits 0.7 below run07 + C; run10 from scratch reached 4.5-4.9 training
blinds at 1M and 6.5-7.0 at 5M, so 1M is early in a PPO curve; the smoke shows healthy first updates and a critic
already fitted (explained variance 0.6). Low confidence: no fine-tune of a clone has been measured in this project.

## Secondary readouts, predictions stated now
1. **Distance from the teacher** (batch 2, `runs/teacher01_data2`, 435 games never trained on; `agreement_readout.py
   --eval-data`): exact agreement and share of the value gap lost on the kind, at 0 / 500k / 1M per seed. Prediction:
   exact 0.50 -> 0.42 to 0.48 at 1M; share lost rises from 0.24-0.27 but stays under 0.35.
2. **Failure analysis of ft01_s1 + C** (`failure_analysis.py`, as gapw01 readout 2): deaths holding a discard on a
   blind the lookahead clears 70 (gapw01_s1) -> between 56 and 85; deaths by Ante 2 (blinds below 6) 48 -> fewer; the
   in-reach versus weak-board split (prediction: weak-board deaths rise from 92 toward 110-130 of 298, the economy
   becomes the main killer).
3. **Training diagnostics per rollout:** approx_kl, clip fraction, entropy, explained variance (prediction: explained
   variance stays above 0.4 throughout), training mean ante (starts 3.4-3.6).
4. **Agent actions outside hand play** (shop C acts in the shop): SellJoker and other non-hand shares per rollout, as
   run08 (prediction: under 1% of agent actions).
5. **Five-card discard share** on panel seeds 100000-100049 (`diagnose_hand_play.py`, as gapw01 readout 4): clone
   66 / 71 / 65%, lookahead 40%; prediction: no clear direction, reported.
Every readout is reported as measured or as not measured.

## Monitoring (not stop rules)
At 300k: training mean ante below 2.5 (the clone starts at 3.4-3.6), SellJoker above 2% of agent actions, explained
variance below 0.2. Each is logged and brought to an advisor round, not acted on alone.

## Tooling, test-first, before launch
1. Register ft01 in `scripted_shop.py` (training seeds 1-3, `RECIPE_FLAGS` as gapw01) and `reevaluate.py` (rows
   ft01_sK and ft01_sK@500k), and checkpoint tag `500k` -> `ckpt/ppo_500000_steps.zip`. Tests as gapw01's
   registration tests.
2. `agreement_readout.py --model PATH` to score a PPO checkpoint while `--run` still names the clone folder (its
   `bc_log.json` lists the games trained on, so the refusal check stays). Test: `--model` equal to the clone's
   `final.zip` reproduces the clone's recorded batch-2 numbers exactly.
3. `--lr` on `--resume` only if gate (a) fires.

## Expected cost on the Linux box (8 cores, 14.5 GB)
Training: about 17 h wall for three seeds side by side at 16 steps/s each (measured in the 20k smoke; training
episodes get longer as the agent improves, so it may slow). Memory: trainer peak 0.90-0.93 GB measured, workers about 0.19 GB
each, pool helpers not measured; the three-lane smoke ran to the end on this box. The 500k panel and each final panel: 300 games at 2 workers beside training, about 1.5 h each, and
they slow training; panels after training ends run at 6 workers (about 30 min each). Batch-2 readouts and the failure
analysis: about 2 h. Total about 20-22 h from launch to verdict.

## Risks stated now
- The prior is erased in the first updates (exact agreement below 0.35 at 500k and the panel at run07's level): the
  fine-tune becomes run08 with a different start. Gate (b) only catches the destructive case (-1.0); a quiet erasure
  shows in readout 1.
- The clone's entropy is lower than a PPO agent's (entropy loss -1.2 vs run10's -1.0 at 5M); ent_coef 0.01 may push
  it up and blur the prior.
- 1M steps may be too short to see a gain that run10 needed longer for; the 500k-to-1M slope of the training curve is
  reported so a reader can judge.
- The critic was fitted to the teacher's returns (higher than the student's); early advantages are biased negative.
  PPO normalizes advantages per batch, and explained variance 0.6 in the smoke says it is not far off.

## Exit (a recommendation, decided by the post-verdict advisor round)
- IMPROVES and at least one seed's CI above run07 + C: the first result past the bar at L1; write up, then L2 from
  ft01's weights.
- IMPROVES but no seed past run07 + C: L1 hand play is at this network's ceiling; move to L2 (learn the shop).
- NO MEASURED DIFFERENCE or WORSE: PPO at this budget does not add to the prior; diagnose forgetting versus
  under-training from readout 1 and move to L2 either way.
