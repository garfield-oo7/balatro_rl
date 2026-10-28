# Advisor round: gapw01 close-out and the next experiment (29 Oct 2026)

Fresh advisor; no part in gapw01's proposal, review, pilot or seed rounds. Read: AGENTS.md, campaign_protocol.md,
the frozen pre-registration, gapw01_facts.md, the whole campaign log (26 rows, to the interim write-up row of
19:41Z), the four earlier advisor notes, failure_gapw01_s1.txt, README results table, handoff.md, run08's
pre-registration and log, `train_bc.py` and `train_ppo_baseline.py` (the resume path). Recomputed at 1 core under
`/tmp/gapw01_closeout/` (`recompute.py`, `readouts.py`, `failures.py`) from `per_seed.csv`,
`step0_lookahead_shopC/per_seed.csv`, the failure CSVs, `data/gapw01/*.json` and `runs/*/bc_log.json`. Nothing
edited under `data/`, `runs/` or `scripts/`; nothing trained; no panel tool run.

## 1. Verdict: confirmed, NO MEASURED DIFFERENCE

Every figure in the verdict row recomputes from `data/jackdaw_ca0c061/per_seed.csv` (300 panel seeds, greedy, paired
per panel seed, 95% CI = 1.96 sd / sqrt(300)):

| K | gapw01_sK + C | slot01_sK + C | difference | better / worse / tie | vs run07_sK + C | vs run08_sK + C |
|---|---|---|---|---|---|---|
| 1 | 10.97 | 10.53 | **+0.44 +/- 0.50** | 100 / 86 / 114 | -0.24 +/- 0.48 | -0.56 +/- 0.51 |
| 2 | 10.75 | 10.38 | **+0.37 +/- 0.52** | 99 / 81 / 120 | -0.99 +/- 0.54 | -0.53 +/- 0.53 |
| 3 | 10.49 | 10.81 | **-0.32 +/- 0.49** | 77 / 108 / 115 | -0.89 +/- 0.48 | -0.86 +/- 0.49 |
| copies-mean | 10.74 | 10.57 | **+0.16 +/- 0.29** (CI -0.13 to +0.46) | | **-0.70 +/- 0.34** (run07 11.44) | -0.65 +/- 0.35 |

Frozen rule: IMPROVES needs every seed's mean above zero (seed 3 is below) and the copies-mean CI above zero (it
includes zero); WORSE needs every seed below zero. Neither: no measured difference. Correct as logged.

Beside it, also as logged: copies-mean minus the lookahead + C (13.09) -2.35 +/- 0.44 (slot01 -2.51 +/- 0.48);
vs teacher01bca_sK + C +1.23 / +0.69 / +0.26. Zero-blind games 7 / 9 / 7 (slot01 7 / 7 / 6); games ending by Ante
2 (blinds below 6) 48 / 55 / 63 (slot01 63 / 69 / 58); wins 2 / 2 / 3 (slot01 3 / 2 / 3). Plain rows (own shop)
2.90 / 2.86 / 2.77.

**Every pre-registered prediction, outcome checked against the data:**

| Prediction (pre-registration section) | Stated | Measured | Outcome |
|---|---|---|---|
| Mechanism gate: batch-2 share lost <= 0.26 (s1) | <= 0.26 | 0.236 | met |
| Panel gate: s1 diff >= +0.2 go | >= +0.2 | +0.44 | go, as logged |
| Readout 1: batch-2 share lost <= 0.24 per seed | <= 0.24 | 0.236 / 0.268 / 0.255 | met s1 only (log: correct) |
| Readout 1: head-on part <= 0.19 | <= 0.19 | 0.186 / 0.207 / 0.197 | met s1 only |
| Readout 1: kind error, gap >= 0.4 bin, held-out <= 0.25 | <= 0.25 | 0.275 / 0.381 / 0.372 (n 40 / 42 / 43; slot01 0.47 / 0.36 / 0.37) | **missed on all three; not logged**; s2 and s3 unchanged in this bin; see note below |
| Readout 1: non-tie agreement > 0.40 | > 0.40 | 0.366 / 0.367 / 0.364 (batch 2) | missed on all three |
| Readout 1: zero-menu play agreement 1-3%, unchanged | 1-3% | 0.7% / 1.4% / 2.0% (slot01 1.9 / 3.0 / 1.8%) | s1 below the band; small n |
| Readout 1: discard share 0.29-0.34 | band | 0.313 / 0.296 / 0.302 | met |
| Readout 1 watch: exact within +/- 0.03 | watch | -0.022 / -0.008 / -0.008 | inside, all down |
| Readout 1: kept vs minimum share lost > 0.03 -> kind-aware keep-best is a candidate | > 0.03 | 0.058 / 0.105 / 0.080 (held-out; final copies) | triggered on all three; but see section 2 |
| Readout 2: deaths holding discards 53% -> <= 40% | <= 40% | 35% (104/298) | met |
| Readout 2: lookahead clears about 70% of those | about 70% | 67% | met |
| Readout 2: unused discards per death 1.54 -> <= 1.0 | <= 1.0 | 0.94 | met |
| Readout 2: games ending by Ante 2 below 63 | < 63 | 48 | met |
| Readout 3: copies-mean vs slot01 +0.3 to +0.8 | band | +0.16 | missed |
| Readout 3: vs run07 -0.5 to +0.1 | band | -0.70 | missed |
| Readout 3: zero-blind games <= 12 per copy | <= 12 | 7 / 9 / 7 | met |
| Readout 4: five-card discards 66% -> toward 40% | direction | **not run** (no gapw01 hand_play file in notes/decisions/) | open; owner's call whether to run (about 10 min) or log as not measured |
| Watches: held-out hand agreement >= 0.45, kept epoch 4-40 | watch | s3 0.460, epoch 31; l135 epoch 50 (pilot, reported) | inside |
| Panels: arm A identical, 0 unexplained score checks | | 0 differ, 0 unexplained | met |

Two corrections for the write-up, neither changing the verdict:
- The kind-error-by-gap prediction (0.4+ bin <= 0.25) was pre-registered on the **held-out** games and never logged;
  the log quotes only the batch-2 bin for the pilot. Read here from `agreement_gapw01_*.json`: 0.275 / 0.381 / 0.372
  against slot01's 0.47 / 0.36 / 0.37. Missed on all three. On held-out (n 42 / 43) seeds 2 and 3 look unmoved in
  this bin, but that is the small set's noise: on batch 2 (n 337) the bin moved on every seed, by a third as much on
  seeds 2 and 3 as on seed 1 (0.404 -> 0.273; 0.374 -> 0.344; 0.409 -> 0.341). The term's largest effect on seeds 2
  and 3 is in the 0.2-0.4 bin (teacher-discards error 0.25 / 0.24 -> 0.17 / 0.16), where the weight is smaller but
  the decisions are three times as many. Log it as a missed prediction.
- Readout 4 (five-card discard share on panel seeds 100000-100049, own shop) has no output file. Pre-registered readouts
  are reported as measured or as not measured; it should not be left silent.

One semantic note for anyone recomputing: `clear_missed` in the failure CSVs is a per-game count of hands, not a
flag; "deaths with a clearing combo offered and not played" is `clear_missed > 0`: 33 / 33 / 25 for gapw01_s1 /
slot01_s1 / run07_s1, as logged.

## 2. What the experiment shows and does not show

For the owner, in plain terms. The hypothesis had three links: (a) the new loss term makes the student choose
play-or-discard like the teacher more often; (b) the student then dies less often with a discard unused on a blind
it could have cleared; (c) that buys blinds on the panel. The data say: (a) yes, on every seed; (b) yes, on the one
seed measured; (c) not measurably.

**Link (a) worked, by a quarter.** On batch 2 (435 teacher games never used for training, 5,774 non-tie decisions)
the share of the teacher's value gap lost on the kind fell from 0.311 / 0.308 / 0.312 to 0.236 / 0.268 / 0.255. The
pilot's dose-response is monotone (L 5 / 15 / 45: 0.285 / 0.263 / 0.236) and flat after (L 135: 0.244). So the
term does what it says, and 45 is near what this loss buys. The gain per seed is 0.075 / 0.040 / 0.057 of the gap,
about a quarter of what slot01 was losing, not the third the proposal hoped for.

**Link (b) worked on seed 1.** Deaths holding a discard on a blind the lookahead clears: 110 (slot01_s1) -> 70
(gapw01_s1); run07_s1 56. Deaths by Ante 2: 63 -> 48. Discards left unused per death 1.54 -> 0.94 (run07_s1 0.69).

**Link (c) did not show.** +0.16 +/- 0.29 across three copies; the per-seed means do not even agree in sign. Four
reasons, in the order I weight them:

1. **Power, by design.** The pre-registration said a true +0.3 gives "no measured difference" more often than not.
   The pilot advisor's central estimate before any panel read was +0.25, scaled from the quarter recovered. A true
   effect of +0.2 to +0.3 is the outcome the data are most consistent with, and the rule was never going to resolve
   it. This is not a null; it is "too small to see with three copies".
2. **The trade on teacher-play decisions.** The term moves probability mass toward discarding. Where the teacher
   discards, the kind error fell in every gap bin on every seed; where the teacher plays, it rose in every bin on
   every seed (s1 0.4+ bin 0.17 -> 0.20; 0.2-0.4 bin 0.22 -> 0.30). Scored-play agreement fell on all three seeds
   (0.810 -> 0.764, 0.799 -> 0.780, 0.783 -> 0.754), exact agreement fell on all three. On the seed-1 panel this cost
   did not appear in the failure analysis (best combo in the fatal blind 55% vs 56%; clearing combo missed 33 vs
   33), but the readout only looks at the fatal blind, not at the blinds before it.
3. **The discard was right in time, not in cards.** Non-tie agreement is unchanged (0.366 / 0.367 / 0.364 vs
   0.363 / 0.355 / 0.353; prediction above 0.40 missed on all three). The student discards when the teacher does
   more often, but which cards it throws is no closer to the teacher's choice. The teacher's value gap assumed the
   teacher's keep-set; a discard of the wrong cards is worth less than the gap said.
4. **Deaths were deferred, not removed.** gapw01_s1 dies by ante 16 / 32 / 44 / 76 / 74 / 44 / 9 / 3 against
   slot01_s1's 25 / 38 / 29 / 86 / 77 / 34 / 6 / 2: fewer at Antes 1-2, more at Ante 3 and at Ante 6+. In-reach
   deaths (the lookahead clears the fatal blind) are 177 for gapw01_s1 and 176 for run07_s1: the same count. The runs
   the term saved early ran into the same wall later.

**Seed 3.** Its difference, -0.32, sits 0.48 below the three-seed mean, about 1.9 sampling sd (per-seed sd 0.255); a
dispersion test on the three per-seed means gives p near 0.07. So seed 3 might be a genuinely worse copy or just the
noisy draw; the data cannot say. What is visible: gapw01_s3 has the lowest exact agreement of the six copies (batch 2
0.496, held-out 0.460, the watch line is 0.45) and the lowest scored-play agreement (0.754). Note also that the
batch-2 kind gain does not order the panel gain (s2 had the smallest gain, 0.040, and +0.37; s3 0.057 and -0.32):
at this effect size the mechanism readout does not predict the panel. The pre-stated per-seed expectations (+0.15,
+0.25) were each within one CI of what came.

**The keep-best readout.** The kept-vs-minimum gap exceeded 0.03 on all three final copies (0.058 / 0.105 / 0.080
on held-out). The pilot advisor's reproduction showed why that is not a lead: the per-epoch held-out figure has an
epoch-to-epoch sd near 0.03, so the minimum of 70 values sits 2.4 sd below the mean by chance, and where the
minimum is partly real (L=45 epoch 1) it belongs to a model that discards on 46% of decisions. I agree: a kind-aware
keep-best on raw share lost selects over-discarders, and the larger selection set it needs (batch 2) is spent.

**The ceiling of this cloning route, as measured.** Three recipes on the same 29k decisions: teacher01 -1.48,
slot01 -0.87, gapw01 -0.70 vs run07 + C (copies-mean). Each step moved by about what its lever predicted and the
best clone is still 0.7 below a PPO agent with no teacher and 2.35 below its own teacher. The two levers the earlier
advisor bounded are what remain inside cloning: exact play choice (+0.1 to +0.4 plausible) and the discard slot
within the kind (unmeasured; the student matches the teacher's slot on 41% of correct-kind discards). Neither can
plausibly reach run07 + C, let alone the lookahead's 13.09. The clone is a good prior; it is not a good agent.

**A note on the metric for the owner.** "Deaths holding discards" is not bad in itself: the lookahead dies holding a
discard in 44% of its deaths (131/298) and scores 13.09, because 201 of its 298 deaths are on boards the hand
cannot carry. The figure that matters is "holding a discard on a blind the search would clear": lookahead 7,
run07_s1 56, gapw01_s1 70, slot01_s1 110.

## 3. The next experiment: ft01, PPO fine-tuning of the gapw01 copies with shop C in the loop

The exit section recommended this when "the mechanism works on three seeds (<= 0.24 on batch 2) and the gain CI
includes zero". The 0.24 line was met on seed 1 only; but the mechanism did move on all three seeds (0.075 / 0.040 /
0.057 of the gap, 3 to 5 bootstrap sd each) and the gain CI includes zero. The spirit of the exit holds: the kind
term is proven to change the policy and not proven to change the game, and the cloning route has no lever left that
could reach the bar. I recommend the fine-tune, with the other options rejected for these reasons:

- **More copies to resolve +0.16.** Averaging m copies shrinks the copies-mean half-width to about 0.50 / sqrt(m)
  (observed 0.29 at m = 3, consistent with copies independent given the panel seed). Resolving a true +0.16 at 80%
  power needs a half-width near 0.11, about 20 copies per recipe, roughly 35 h of box time. And a resolved +0.16 is
  still 0.5 below run07 + C: it would not change the route. Not worth it.
- **Kind-aware keep-best.** Selects over-discarders unless constrained, needs a selection set that is spent, and at
  best reaches seed 1's level of kind gain, which bought +0.4 at most. Not worth it.
- **full01 (exact play).** Bounded +0.1 to +0.4 by the earlier advisor, a day of tooling plus re-encoding the recorded
  data, and the gapw01 lesson is that cloning gains arrive at about half the readout's promise. Not now.
- **Hybrid (network plays, lookahead decides the kind).** 6 h per copy for a ceiling measurement, not an agent.
  Not now.
- **Skip to L2 (learn the shop).** The right move if ft01 fails; see the exit rule. Not before the one L1 experiment
  with zero new tooling has run.

**Question.** Does on-policy experience (PPO, with the scripted shop C buying for it) add blinds to a clone that
already plays like the teacher where the teacher discards, and does the clone's prior survive the training or get
erased back to run07's plateau?

**Hypothesis.** PPO from the gapw01 prior ends above the clone it started from on every seed (the first link), and
above run07 + C on at least one seed with its CI (the bar). Mechanism prediction: the teacher's discard habit
survives in part (deaths holding a discard on a blind the lookahead clears stays between 56 and 85, between
run07_s1 and the clone, rather than snapping to run07's 56); batch-2 exact agreement with the teacher drifts down
from 0.50 but stays above 0.40 at 2M steps.

**Why it might work (for the owner).** Behaviour cloning copies decisions the teacher took on the states the teacher
reached; it never sees the consequences of its own mistakes, which is why its errors compound (the clone dies early).
RL fixes exactly that: it learns from its own outcomes. Starting RL from a cloned policy is the AlphaGo-style
recipe; the risk is that the first noisy updates destroy the prior ("catastrophic forgetting"), which is why the
first 500k steps are watched and gated.

**Baseline, named.** gapw01_sK, K = 1, 2, 3 (frozen weights, panel rows `gapw01_sK+shopC`, 10.97 / 10.75 / 10.49).

**The one change.** N PPO steps from those weights with shop C in the loop:
`train_ppo_baseline.py --resume runs/gapw01_sK/final.zip --shop C --shop-pool P --subproc --discard-menu --actions 640
--honest-menu --timesteps N --seed K --run-name ft01_sK` with run08's PPO hyperparameters, which `train_bc.py` already
wrote into the saved model (lr 3e-4, n_steps 512, batch 1024, ent_coef 0.01, gamma 0.99; `train_bc.py` line 120),
and the critic already fitted to the teacher's recorded discounted returns (lines 7-8, 193-195). The RunWrapper
reward as run07/run08. No DAgger, no KL penalty, no new loss: those are later experiments if forgetting shows.

**Budget.** N = 2M, checkpoints every 250k (gates at 500k and 1M). run08's gain over run07's own curve came early
(no difference at 2M vs 3.35M vs 5M on the panel), and 5M of run10's env is 19 h per seed on this box; 2M is the
cost I would pay to answer the question.

**Primary rule.** Per panel seed (300, greedy), ft01_sK + C minus gapw01_sK + C, K = 1, 2, 3. IMPROVES if every
seed's mean is above zero and the copies-mean CI is above zero; WORSE if every seed below and the CI below; otherwise
no measured difference. Reported beside it, paired per seed: minus run07_sK + C and minus run08_sK + C (the bar: every
CI above zero is the first agent past run07 + C), and minus the lookahead + C.

**Secondary readouts, predictions to state in the pre-registration.** (1) Batch-2 agreement at 0 / 500k / 1M / 2M
per seed: exact and share of gap lost, to measure how far PPO walks from the teacher (prediction: exact 0.50 -> 0.40
to 0.46; share lost rises toward slot01's 0.31 but stays under 0.35). (2) Failure analysis of ft01_s1 + C: deaths
holding a discard on a lookahead-clearable blind 70 -> 56 to 85; in-reach share; by-ante bands; weak-board share
(prediction: toward 35 to 40%, i.e. the economy becomes the dominant death). (3) Training diagnostics: approx_kl,
clip fraction, entropy, explained variance per rollout (the critic starts fitted, so explained variance should start
above 0.3 and not collapse). (4) Shop-related action shares as in run08 (jokers at episode end, sales outside the
shop), since shop C is in the loop.

**Gates and stop rules on seed 1.** (a) KL health: approx_kl above 0.02 or clip fraction above 0.15 averaged over the
last 12 rollouts at any point in the first 500k -> stop, keep the folder as `ft01_s1_stopped_<step>`, and the
boundary rule is one rerun at lr 1e-4 (a tooling change: `--resume` currently keeps the saved learning rate, so a
`--lr` override through SB3's `custom_objects` must be added, test-first). (b) Forgetting gate at 500k: the 500k
checkpoint + C on the panel (2 workers beside training) minus gapw01_s1 + C at or below -1.0 -> stop and diagnose
(the prior was destroyed). (c) Go gate at 1M: 1M checkpoint + C minus gapw01_s1 + C at or above -0.3 -> seeds 2 and
3 launch; below -0.3 -> stop and advisor round. Seeds are never dropped or replaced.

**Cost on this box (8 cores, 14.5 GB; `machine.py` says 8 workers).** Not yet measured for this combination
(slot head + discard menu + shop C), so the pre-registration must start with a 20k-step smoke that reports
steps/s and memory. Bounds from what is measured: run10's env ran 72 to 117 steps/s alone and lockstep-bound (about
2 of 8 cores), run08's shop-in-loop ran 127 steps/s alone on the Mac and 76 with three concurrent, and the slot head
costs about 7.5x per update. My estimate is 50 to 90 steps/s per run, so 2M steps is 6 to 11 h per seed; two lanes
side by side (run10's amendment 3 pattern, lockstep-bound runs leave cores idle) put three seeds at about 14 to 22 h
of box time, plus 3 x 40 min of panels and 1 h of failure analysis. Memory: run08-style runs peak at 2 GB each; two
lanes plus a 2-worker panel fit in 10.7 GB available. Tooling: zero for the base recipe (`--resume`, `--shop C`,
`--discard-menu` exist; `runs/bc_finetune_smoke` shows the path ran on a BC model, though at commit 85ff7df, before the
slot head, so the smoke must be redone on a slot clone); the `--lr` override is only needed if gate (a) fires.

**Exit rule (a recommendation, decided by the post-verdict advisor round).**
- IMPROVES over the clone and at least one seed's CI above run07 + C: the first result past the bar at L1; write it
  up, then L2 from ft01's weights.
- IMPROVES over the clone but no seed past run07 + C (ft01 lands on the 11.3 to 11.6 plateau run07, run08, run09m
  and run10 all share): the prior was erased or was worth nothing extra; L1 hand play is at this network's ceiling
  with 2M to 5M steps, and the project moves to L2 (the shop), which AGENTS.md already names as the limiter.
- No measured difference or WORSE vs the clone: PPO at this budget does not add to the prior; diagnose forgetting
  versus under-training from readout (1), and move to L2 either way. Do not spend more L1 box time on cloning.

**What would make me wrong.**
- If the 500k panel already sits at run07's level and batch-2 exact agreement has dropped to 0.35 or lower, the
  prior was erased in the first updates: the fine-tune became run08 with a slower start and my "prior survives"
  prediction fails. The fix would be a KL-to-clone term or a lower lr, which is a different experiment.
- If ft01 ends below the clone on two or more seeds with healthy KL, the shaped reward and shop C in the loop teach
  something the clone's hand play is worse off for (run08 showed shop C in the loop did not change hand play from
  scratch; from a prior it might). Then the L1 ceiling for this network is the clone's own level and L2 is the
  only route.
- If the smoke measures under 40 steps/s, 2M steps is over 14 h per seed and the budget should drop to 1M with the
  go gate at 500k, or the slot head's forward pass should be sped up first (handoff: a same-function speed-up is
  possible but touches code the frozen slot01 recipe used).
- If more copies of gapw01 and slot01 were run anyway and showed IMPROVES at +0.4, I would still not change the
  route: +0.4 leaves the clone below run07 + C on every seed.

## Claims to check

Panel (per_seed.csv, greedy, paired): 10.97 vs 10.53 +0.44 +/- 0.50 (100 / 86 / 114); 10.75 vs 10.38 +0.37 +/- 0.52
(99 / 81 / 120); 10.49 vs 10.81 -0.32 +/- 0.49 (77 / 108 / 115); copies-mean 10.74 vs 10.57 +0.16 +/- 0.29, CI
-0.13 to +0.46, paired sd 2.57; vs run07 -0.24 +/- 0.48, -0.99 +/- 0.54, -0.89 +/- 0.48, copies-mean -0.70 +/- 0.34
(run07 11.44); vs run08 -0.56 +/- 0.51, -0.53 +/- 0.53, -0.86 +/- 0.49, copies-mean -0.65 +/- 0.35 (11.39); vs
teacher01bca +1.23 +/- 0.54, +0.69 +/- 0.59, +0.26 +/- 0.47; slot01 copies-mean vs run07 -0.87 +/- 0.38; lookahead + C
13.09 +/- 0.49, gapw01 copies-mean minus it -2.35 +/- 0.44, slot01 -2.51 +/- 0.48; per-seed paired sd 4.39 / 4.61 /
4.31; sd of the three per-seed means 0.42, sampling sd 0.255, dispersion p about 0.07; zero-blind 7 / 9 / 7 (slot01
7 / 7 / 6); blinds below 6: 48 / 55 / 63 (63 / 69 / 58); wins 2 / 2 / 3 (3 / 2 / 3); plain 2.90 / 2.86 / 2.77;
blind bands K=1 gapw01 / slot01: 0-5 48 / 63, 6-8 44 / 29, 9-11 76 / 86, 12-14 74 / 77, 15-17 44 / 34, 18+ 14 / 11.
Power: half-width 0.50 / sqrt(m); 20 copies for +0.16 at 80% power.
Batch 2 (data/gapw01/batch2_*.json; 17,307 hand decisions, 5,774 non-ties, 435 games): share lost slot01 0.311 /
0.308 / 0.312, gapw01 0.236 / 0.268 / 0.255; head-on 0.271 / 0.274 / 0.249 vs 0.186 / 0.207 / 0.197; head-off
0.040 / 0.033 / 0.063 vs 0.050 / 0.061 / 0.058; pilot L 5 / 15 / 45 / 135: 0.285 / 0.263 / 0.236 / 0.244; exact
0.521 / 0.517 / 0.504 vs 0.499 / 0.509 / 0.496; non-tie 0.363 / 0.355 / 0.353 vs 0.366 / 0.367 / 0.364; kind right
0.832 / 0.829 / 0.820 vs 0.812 / 0.817 / 0.822; scored-play 0.810 / 0.799 / 0.783 vs 0.764 / 0.780 / 0.754; zero-menu
play 0.019 / 0.030 / 0.018 vs 0.007 / 0.014 / 0.020; discard share 0.251 / 0.257 / 0.260 vs 0.313 / 0.296 / 0.302,
teacher 0.247; s1 teacher-plays error by bin 0.29 / 0.22 / 0.22 / 0.17 -> 0.35 / 0.29 / 0.30 / 0.20; teacher-discards
0.38 / 0.27 / 0.25 / 0.44 -> 0.31 / 0.19 / 0.16 / 0.28.
Batch-2 0.4+ bin (n 337): slot01 0.404 / 0.374 / 0.409 (D 0.436 / 0.405 / 0.432, P 0.171 / 0.146 / 0.244),
gapw01 0.273 / 0.344 / 0.341 (D 0.284 / 0.358 / 0.358, P 0.195 / 0.244 / 0.220); share lost in that bin 0.118 /
0.110 / 0.118 -> 0.080 / 0.100 / 0.102.
Held-out (agreement_gapw01_*.json): share lost l5 / l15 / l45 / l135 0.320 / 0.273 / 0.252 / 0.246; s2 0.288, s3
0.310; exact s3 0.460, s2 0.519; 0.4+ bin kind error l5 / l15 / l45 / l135 0.425 / 0.325 / 0.275 / 0.275 (n 40),
s2 0.381 (n 42), s3 0.372 (n 43); no gapw01 hand_play readout file exists under notes/decisions/.
bc_log: kept epochs slot01 16 / 16 / 7; gapw01 l5 16, l15 16, l45 13, l135 50, s2 20, s3 31; seconds 2,849 /
2,822 / 2,588 / 2,338 / 3,015 / 3,312; kept vs min held-out share lost l45 0.252 vs 0.194 (0.058), s2 0.288 vs 0.183
(0.105), s3 0.310 vs 0.229 (0.080); epoch-10+ sd 0.027 to 0.036; kind_term l45 0.0134 -> 0.0014.
Failure CSVs (won = 0): gapw01_s1 298 deaths, slot01_s1 297, run07_s1 297, lookahead 298; holding 104 (35%) /
156 (53%) / 79 (27%) / 131 (44%); lookahead clears those 70 / 110 / 56 / 7; lookahead clears fatal 177 (59%) /
191 (64%) / 176 (59%) / 72 (24%), of which no discard left 107 / 81 / 120 / 65; clear_missed > 0: 33 / 33 / 25 / 0,
holding 12 / 22 / 9; zero discards left 65 / 47 / 73 / 56%; discards used 2.94 / 2.30 / 3.19 / 2.67, left 0.94 /
1.54 / 0.69 / 1.14; best combo 0.55 / 0.56 / 0.41 / 1.00; labels in-reach 196 / 208 / 194 / 77, weak board 92 / 74 /
93 / 201; frac >= 0.9: 62 / 75 / 62 / 45; by ante gapw01 16 / 32 / 44 / 76 / 74 / 44 / 9 / 3, slot01 25 / 38 / 29 /
86 / 77 / 34 / 6 / 2, run07_s1 17 / 23 / 36 / 80 / 96 / 34 / 9 / 2; run07_s2 / s3 holding 63 (21%) / 31 (10%).
Code and cost: train_bc.py line 120 (ppo_lr 3e-4, n_steps 512, batch 1024, ent_coef 0.01, gamma 0.99), lines 7-8 and
193-195 (critic on recorded discounted returns); train_ppo_baseline.py lines 304-306 (`--resume` loads the saved
model; no lr override), flags `--shop C`, `--shop-pool`, `--discard-menu`, `--actions 640`; runs/bc_finetune_smoke
manifest at commit 85ff7df (discard_menu true, actions 640, shop none); run10 72-117 steps/s alone, 1,155 min for
5M; run08 127 steps/s alone (Mac), 76 with three concurrent, log window 68-70; slot head 7.5x update cost; run08
panels 11.54 / 11.28 / 11.35, no difference at 2M / 3.35M / 5M; run08-style peak memory 2.0 GB; machine.py 8 cores,
14.5 GB, 10.7 GB available.
