# shop02 pre-registration: PPO on the shop head, hand play frozen (FROZEN 7 Nov 2026)

Experiment: the cloned shop (shop01b) plays 0.6-0.8 blinds below shop C with the same hand player (`ft01_sK@1M + C`).
shop01c's sell rule closed about 0.13-0.27 of that gap. Its result review (`advisor/shop01c_result.md` section 6) found
that the remaining gap is decision quality, not sell count, and that more labels would not help: the learning curve is
flat. shop02 lets PPO train the shop head on game outcomes instead of on C's labels. Approved by the owner on 7 Nov
2026 (round 2, `notes/decisions/owner_questions.md`: "go with the recommendations"; all nine answers in force). Facts:
`notes/decisions/shop02_facts.md`. Plan: the advisor tool (campaign log row "plan by the advisor tool", 7 Nov). Campaign
log: `notes/decisions/shop01_campaign.tsv`. Simulator jackdaw 42404f6; comparisons only with `data/jackdaw_42404f6/`
rows. Frozen under the owner's standing instruction by the fresh Fable reviewer's conditions
(`advisor/shop02_preregistration_review.md`: FREEZE AFTER 5 CHANGES, all applied, no re-review needed since the
extension keeps the nearest checkpoint at or past 1.25M / 1.5M / 1.75M; optional suggestions 1-7 applied, 8 kept as is).
The sha256 and commit are in the campaign log's freeze row.

## Question and hypothesis
**Question:** does PPO on game outcomes improve a cloned shop head beyond its teacher's labels, with hand play held
exactly fixed?
**Hypothesis:** after 1M steps, shop02_sK's own-shop blinds exceed shop01b_sK's (same hand player, same panel seeds).
**Mechanism:** the clone copies C's decisions at 0.93 held-out agreement, but its errors are the costly ones: BuyCard
0.86 and the hard set 0.82-0.84. Agreement does not price what an error costs in blinds; PPO's advantage does. About 30% of
training steps are shop or pack decisions (smoke shares, facts section 4), so 1M steps give about 300,000 head decisions
in about 12,000 games.
**How it moves the win rate:** own-shop wins are one seed in 900 games (100281). An agent that wins needs a shop that
learns from outcomes (L2/L3); C is a ceiling only while the agent imitates it. shop02 tests whether that learning
works at this scale before the trunk is unfrozen or the reward changes. A gain closes part of the 0.6-0.8 blind gap to
C. A null or a loss is the evidence for an anchor (KL/BC term) or for a longer budget.

## The recipe (one change from a named baseline)
- **Baseline:** shop01b (`notes/decisions/shop01b_preregistration.md`, frozen), `runs/shop01b_sK/final.zip`, sell rule
  off. No rule in training: PPO rollouts sample from `forward`, which never calls the rule.
- **The change:** MaskablePPO continues training each zip for 1,000,000 steps, using the shop head as the head and
  playing its own shop (no scripted shop in the loop):
  `train_ppo_baseline.py --resume runs/shop01b_sK/final.zip --shop-actions --discard-menu --actions 640 --seed-in-prefix
  --subproc --freeze-trunk --resume-lr 1e-4 --resume-ent-coef 0.01 --n-envs 4 --torch-threads 4 --timesteps 1000000
  --seed K --run-name shop02_sK` (`scripts/shop02_lanes.sh`).
  - **Frozen** (`--freeze-trunk`, `freeze_trunk` in `train_ppo_baseline.py`): `menu_weights`,
    `mlp_extractor.policy_net`, `action_net` and `slot_head`, so every logit outside the shop and pack_opening phases
    stays ft01's bit for bit (hand play, blind choice, cash-out). **Trainable:** the shop head (38,769 parameters) and
    the value branch (`mlp_extractor.value_net`, `value_net`; 252,289). The features extractor has no parameters
    and the two branches are separate (facts section 1), so training the critic cannot move hand play. The optimizer is
    Adam over every tensor as built; torch's Adam skips tensors whose grad is None, so checkpoints keep the full
    optimizer state and resume like any other.
  - **The value branch trains: the approved design.** The recommendation the owner approved in round 2 ("go with the
    recommendations") is `advisor/shop01c_result.md` section 6, line 210: "**Trunk frozen for the first run** (shop
    head and value head trainable)"; the round-2 table's "only the shop head trains" is its one-line summary (freeze
    review change 5). Without it, PPO's advantages on shop states would come from ft01's critic. That critic never saw
    a shop state as an agent step (ft01 trained with C in the loop) and values everything else under C's shop. The
    reason the owner gave ("hand play stays ft01's, so any gain is the shop's") holds exactly. Round 3 confirms it as a
    refining question; it does not block.
  - **Hyperparameters:** lr 1e-4 (the zip carries 3e-4; `--resume-lr` reaches the schedule, verified in the smoke's
    TensorBoard `train/learning_rate` 0.0001); entropy 0.01; n_steps 512 x 4 envs = 2,048 per rollout, batch 1,024,
    10 epochs, clip 0.2, gamma 0.99, GAE 0.95, max grad norm 0.5 (all from the zip); run10's reward unchanged (+1 per
    blind, +1 per new ante, +10 for a win, -1 for a loss, 0 for truncation). The seed is the zip's (1/2/3, the run's
    `--seed K` sets the deal prefix `TRAIN<K>x<i>`).
- **Not in the recipe:** a KL/BC anchor (round 2 Q4), the sell rule, an unfrozen trunk, a reward change, shop C in
  the loop.

## Evidence before the run
- Tests: `tests/test_shop02.py` (9 passed): only the head and the value branch train; overrides reach the lr schedule;
  an update moves the value branch and leaves the trunk `torch.equal`; a checkpoint resumes with Adam state; on
  `shop01b_s1` a 512-step update moves the head and keeps hand play bit for bit; the stop rules and the extension rule
  fire on synthetic curves; S3 counts truncations across a counter reset at a resume and stale records of an
  abandoned stretch are dropped; the trunk gate passes a frozen update and fires on an unfrozen one. Related modules
  (`test_run09_flags`, `test_machine_and_launch`, `test_shop_head`, `test_shop01b`, `test_shop01c`, `test_train_bc_shop`)
  36 passed. Full suite: 220 passed (`logs/shop02/full_suite.log`, 13 min).
- Second smoke (`logs/shop02/smoke2*.log`, frozen trunk, lr 1e-4): 30,720 steps each; 4 envs x 4 learner threads 113 steps/s (4.5 min), 5 envs x 4 threads 108 steps/s (4.7 min, no gain, so 4 envs); a frozen resume from smoke a's own final.zip (Adam state, 30,720 steps) ran 4,096 more steps at 117 steps/s with lr 1e-4, and the trunk gate still passes after it. First smoke, every parameter trainable, lr 3e-4, 1 thread: 75 steps/s. Trunk gate on `shop02_smoke2a` vs
  `shop01b_s1`: 11 frozen tensors equal; head and value branch moved. The smoke models are never evaluated.
- Drift readout (`logs/shop02/drift_readout.py`) on `shop01b_s1/final.zip` reproduces the BC log's held-out numbers
  exactly (accuracy 0.92635, NLL 0.20308; `logs/shop02/drift_check_shop01b_s1.json`).
- **Thread cap (round 2 Q7):** `--worker-threads 1` (new; `machine.cap_torch_threads` as the pool initializer in
  `reevaluate.py` and `scripted_shop.py`). shop01b_s1 replayed on panel seeds 100000-100019 through the plain-row path
  and scripted_shop arms A and C: all 60 rows identical to the recorded ones (`logs/shop02/threadcap_replay.log`).
  **Disclosure:** those 20 panel seeds were played again for this check. Their shop01b_s1 rows were already recorded
  and public (and played in shop01c), and no shop02 model existed, so the replay showed nothing new.

## Primary verdict (at 1M steps)
Per seed K, `shop02_sK` own shop (reevaluate greedy row, 300 panel seeds, offset 100000) minus `shop01b_sK` own shop
(its recorded greedy row), paired per panel seed; mean and 95% CI 1.96 sd (ddof 1) / sqrt(300). Copies-mean: the
per-panel-seed mean of the three differences, with its CI (`logs/shop01c_primary.py --arm shop02 --base shop01b`):
- **HELPS:** all three seeds present and the copies-mean CI entirely above 0.
- **HURTS:** the copies-mean CI entirely below 0 (over the seeds present).
- Otherwise **NO MEASURED READING**.

A seed stopped by a stop rule has no row: it is reported, counts against robustness, and HELPS then cannot be reached.

**Detectability.** shop01c changed 10-13% of games (mass arm) and 18-23% (ln 3). shop02 will change most of them. The nearest measured case is shop C
against the same heads (`shop01b_sK + C` minus `shop01b_sK`): per-seed sd 3.5-3.6, CI half-width 0.40 per seed and
0.29 for the copies-mean, with 111-140 of 300 games unchanged. shop02 will leave fewer games unchanged, so that sd is a lower bound: a per-seed
sd of 4-5 would give a copies-mean half-width of about 0.26-0.33 (freeze review suggestion 2). A copies-mean gain below about 0.3 will most likely read
NO MEASURED READING. That outcome is then reported as the interval, not as "no effect".

**Prediction (low confidence):** copies-mean +0.0 to +0.6 blinds. PPO at lr 1e-4 on 300k head decisions moves a 0.93
clone a little; the gap to C (+0.68 to +0.80 per seed) bounds what it can reach without exceeding its teacher.

**Wins readout beside it:** panel seeds won per copy, paired with shop01b_sK's (new, lost); shop01b's only own-shop
win is seed 100281 by s2.

## Secondary readouts (`logs/shop02/readouts.py`, `logs/shop01_primary.py --run shop02`; predictions)
1. **vs C** (the campaign's non-inferiority rule at -1.0): shop02_sK own shop minus `ft01_sK@1M + C`. With the trunk
   frozen, `shop02_sK + C` would equal `shop01b_sK + C`, which equals `ft01_sK@1M + C` (recorded: 11.06 / 11.24 /
   11.29). So no C panel is played; the trunk gate (below) is what makes the reuse valid. Prediction: REACHES C (copies-mean
   -0.7 to -0.2).
2. **Own-shop decisions per game** (arm A events; shop and pack phases): SellJoker, BuyCard, Reroll, OpenBooster,
   PickPackCard, UseConsumable, against shop01b's arm A and + C's. Deaths by ante 1-8 beside them. Dead ends and
   masked actions taken: 0.
3. **Drift** at 250k / 500k / 750k / 1M per seed (no panel): held-out agreement with C's labels on the seed's own
   597 BC held-out games (accuracy, NLL, hard set, BuyCard, SellJoker, full-slot sell AUC), and the training curve over
   the last 50k steps (training blinds, agent steps per game, action shares, SB3 approx_kl). Prediction: agreement falls
   from 0.93 to 0.85-0.92. A fall while training blinds rise is the expected result, not a failure: the head moves
   away from C where C is wrong.
4. **Critic:** `train/explained_variance` over 0-50k, 200-250k, 950k-1M (smoke start about 0.7-0.8).
5. **Sell-rule rows** (round 2 Q2): `shop02c_sK` (mass) and `shop02c3_sK` (ln 3), derived from each final with
   `derive_sell_rule.py`, minus shop02_sK, paired; copies-mean with CI, no verdict. Prediction: inside +/- 0.3;
   smaller than shop01c's +0.13 / +0.27 if PPO has already raised the sell rate.
6. **Checkpoint rows after the verdict only** (optional, not in the lane): `shop02_sK@250k/@500k/@750k` greedy rows
   for a panel learning curve, played only after the 1M primary is written.
7. **SB3's approx_kl and clip_fraction** are averaged over every sample. Hand-play samples (about 70%) have a ratio
   of exactly 1, so the shop-step values are about 3x the logged ones. Monitoring only; no rule reads them.

## Stop rules (per seed, `scripts/shop02_checks.py stop`, at 250k, 500k, 750k; a watcher in the lane runs them)
Reference: the seed's own records over steps 20k-50k (the start policy under sampling; seeds differ). Window: the
records over the last 50k steps before the checkpoint.
- **S1 collapse:** training blinds (`balatro/mean_rounds_beaten`) more than 1.5 below the reference. The smoke's window
  noise was about 0.4 (9.17 vs 9.53 within 30k steps), so 1.5 is well outside noise.
- **S2 runaway:** agent steps per game (`run/agent_steps`) above 1.5x the reference (about 80): a reroll or pack loop.
- **S3 truncations:** more than 1% of the episodes since the previous check end at the step cap.
- **Trunk gate** at every checkpoint and on final.zip (`shop02_checks.py trunk`): every frozen tensor `torch.equal`
  to shop01b_sK's. If it fires, the run has a bug: the run stops and is never evaluated.
When a rule fires, the lane stops the trainer, renames the folder `runs/shop02_sK_stopped_<step>`, writes
`runs/shop02_gate_<name>.fired` and stops. Then diagnosis, an advisor round and the owner. The seed is never replaced
quietly.
Early warnings at 250k (monitoring only, reported): SellJoker share above 4% of actions (start about 1%), OpenBooster
above 8% (start about 2%), Reroll above 30% or below 1% (start about 7%), held-out agreement below 0.80.

## Extension to 2M (pre-registered, owner round 2 Q5)
Decided mechanically by `shop02_checks.py extend` from the training curves alone, after all three seeds reach 1M and
**before** any panel row of shop02 is played (the lane writes `data/shop02/extend.json` first). Rule: extend all
three seeds if at least two seeds' training blinds, mean over (750k, 1M], exceed the mean over (500k, 750k] by 0.2 or
more. Each 250k window holds about 3,000 episodes, so 0.2 is about two standard errors of the difference. An extension
resumes `runs/shop02_sK/final.zip` into `runs/shop02_sK_2M` (the 1M model stays as it is) with the same flags. The 1M
run ends at 1,001,472 steps (489 rollouts of 2,048; SB3 runs whole rollouts), so the extension's checkpoints fall at
1,051,472 + 50k multiples; the stop rules and the trunk gate run at the first checkpoint at or past 1.25M, 1.5M and
1.75M (1,251,472 / 1,501,472 / 1,751,472; freeze review change 1), and the extension ends at 2,000,000 or the first
rollout past it. The 2M rows (`shop02_sK@2M`) are a pre-registered continuation, reported with the primary statistic
(`logs/shop01c_primary.py --arm shop02 --suffix @2M --base shop01b`, written to `data/shop02/primary_2M.txt`). The
verdict stays the 1M one.

## Gates and order (`scripts/shop02_lanes.sh`, one systemd unit)
Per seed: train with the watcher; the trunk gate on final.zip; the drift readout at 1M. Then the extension decision.
Then per seed: the plain greedy row (`reevaluate.py --agents shop02_sK --workers 1 --worker-threads 1`); the arm A panel
(`scripted_shop.py --run shop02 --models shop02_sK --arms A --chunks 5 --workers 5 --worker-threads 1`, its built-in
check that arm A equals the plain rows); derive and plain rows for shop02c / shop02c3. Then primary, vs C, readouts.
Then the extension if the rule says so. A fired gate stops the unit (see the stop rules). `extend.json` is written to
a temporary file and moved on success, so a failed check leaves no decision behind.
**Restarts (freeze review change 3):** the unit refuses a seed whose folder has checkpoints but no final.zip (an
interrupted run). Recovery is by hand (protocol step 5: `--resume` from the last checkpoint with the same flags and
`--freeze-trunk`). A hand-run resume has no watcher, so the trunk gate and the stop rules for its remaining checkpoints
run by hand and go in the log. The unit also refuses a seed with a `runs/shop02_sK_stopped_*` folder unless
`SHOP02_ALLOW_RESTART=1` is set under an amendment row. If a check breaks (exit code other than 0 or 3), the unit stops
and its exit trap kills the trainer.

## Cost (measured on this box)
Training: 1M steps at 113 steps/s is about 2.5 h per seed, 7.4 h for three seeds one after another. The watcher's checks take seconds (the drift readout 5 s). Panels: plain rows about 4 min
per agent at 1 worker; arm A 300 games at 5 workers about 5-10 min; about 25 min per seed. **About 9 h** for the 1M
pipeline; the extension adds about 7 h. Budget: training is 4 env workers plus the learner's turn (5): the learner's 4 threads
run while the env workers wait for the update, and during rollouts inference is a batch of 4 observations; panels 5;
nothing else from this thread runs beside them. The unit runs with `RuntimeMaxSec=86400`.

## Schedule
Heartbeat armed (T3 schedule_task, every 2 h, bound to this thread) before the unit starts; then
`systemd-run --user --unit=shop02-lanes --same-dir -p RuntimeMaxSec=86400 bash scripts/shop02_lanes.sh`. After each
seed's training, an advisor round (protocol step 6). After the verdict: an advisor round (fresh Fable), notebook
entry 42, README row, results page, then round 3 for the owner.

## Known limits, stated now
- Every resume (the extension, a crash recovery) replays the training deals `TRAIN<K>x<i>` from game 0: the
  env's episode counter starts again. The policy differs, so the games diverge; no panel seed is involved.
- Training blinds are sampled-policy numbers on training deals. The stop rules use them only against the seed's own
  start, never as a result.
- With the trunk frozen, hand play cannot adapt to a different shop. Whatever is gained is the shop's alone, and part of
  the possible gain is out of reach by design.
- The critic starts from ft01's, trained under C's shop. Early advantages on shop states are noisy, so the first
  250k may move the head little or randomly. The explained-variance readout shows it.
- A held-out agreement fall does not by itself say the head got worse; only blinds do.
