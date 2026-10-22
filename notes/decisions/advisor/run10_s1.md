# Advisor note: run10 seed 1 (read 21 Oct 2026)

Evidence: `data/jackdaw_ca0c061/eval_summary.csv` (run10_s1 rows), `logs/shop_panel_run10_s1.log`, per-game
rows in `runs/run10_s1_shopC_panel/ckpt/run10_s1_C.jsonl`, `data/jackdaw_ca0c061/shop_baseline/run07_s1+shopC/runs.csv`
and `runs/step0_lookahead_shopC/ckpt/lookahead_C.jsonl` (paired by panel seed, 300 games), `data/training_curves.csv`
(run10_s1, to 3.1M; final weights read from `runs/run10_s1/final.zip`), and one new pass: both final models on 40 panel
seeds, greedy, own shop, the discard feature computed at every hand decision for both (`/tmp/advisor_s1/decisions.py`,
2 processes, 14 minutes).

## 1. The feature was used, and it changed which cards get discarded

**Weights.** `w_discard_p` / `w_discard_ratio` rose from 0 to 0.28 / 0.31 at 500k, 0.62 / 0.72 at 2M, 1.12 / 1.32 at
5M, still climbing; the play weights ended at 6.24 / 6.09 (run07_s1: 6.33 / 6.22). Readout 5 reads as "used".

**Matched decisions** (40 panel games each; 763 and 710 states where the feature fires, that is no play clears and a
discard is left):

| at a firing state | run10_s1 | run07_s1 |
|---|---|---|
| discards rather than plays | 58% | 57% |
| discard lands on a keep-set the feature rated (a lookahead candidate) | 75% | 30% |
| discard is the feature's top-rated slot | 31% | 12% |
| clear chance of the chosen discard (`p`), top on offer | 0.19 (0.31) | 0.07 (0.27) |
| plays a non-clearing hand while a discard with p >= 0.5 was on offer | 102 of 320 | 95 of 308 |

The feature moved the *card choice*: run10 discards toward keep-sets a lookahead would consider two and a half
times as often, and by the feature's own estimate its kept hand is far likelier to clear. It did not move the
*play-or-discard* choice: the same 57 to 58% discard rate when nothing clears, and both models play through a
non-clearing hand a third of the time while a strong discard was on offer.

**Score.** Plain 7.70 against run07's 7.87 / 7.63 / 7.77; with C 11.38, +0.17 +/- 0.44 against run07_s1 + C. Deaths shift one blind later (boss deaths 188 against 166), inside noise. The lookahead with C leads both by the same margin (+1.70 and +1.88).

**What "used but flat" implies.** The feature carries the lookahead's depth-one estimate; the policy follows it and the score does not move. So that estimate is
not what separates the lookahead from the networks. The edge is in play-versus-discard timing and depth (the
lookahead's exact discard set matched run10's on 2 of 16 sampled decisions), or in the boards and blinds reached,
which no hand feature closes. Another per-slot hand feature is not the next lever; a teacher that supplies whole
decisions is.

## 2. Should seeds 3, 4, 5 and 6 finish?

Yes, and expect "no measured difference". Every paired difference on this architecture under C sits within
+/- 0.4 of zero (run08 three seeds, run09m five, run10 seed 1 at +0.17), CIs are 0.44, and IMPROVES needs all five
above zero, which needs a true effect near +0.5. My expected verdict: no measured difference, less robust than run07
(one stop against 0 of 8 run07-recipe seeds).

That is still worth about 30 hours: (a) the pre-registration judges the recipe on five completed seeds, and a run cut
after one favourable seed is the result this project promised not to produce; (b) seeds 4 and 6 decide whether seed
2's collapse is a run10 risk (1 of 2) or a 1-in-6 event; (c) the
teacher route needs tooling first, which is written beside the lanes without CPU. Cutting seed 6 by amendment would give up the power amendment 4 restored; I do not recommend it.

## 3. The next experiment

**Teacher route (first).** Hypothesis: the networks sit at 11.2 to 11.7 with C because PPO's exploration never finds
the lookahead's decisions, not because the head cannot express them. A student cloned from the lookahead, then
fine-tuned with PPO, beats run07 + C by +1.0 per panel seed; lookahead + C (13.09) is the ceiling.

- Tooling first: a decision recorder. Lookahead (8 draws, depth 2) as hand player with shop C on training-prefix
  deals, never the panel; store at every hand decision the observation as `make_env(honest_menu, discard_menu,
  actions=640)` gives it, the mask, and the teacher's action as a 640-table index (audit item 1). Cost 6.5 s per
  decision alone (16 s beside the lanes): 20k decisions, about 450 games, is 4.5 hours on 8 idle cores, so it waits
  for the lanes or goes to the Mac. Plan one DAgger round after (the student's own states, labelled by the teacher), which fixes the drift plain cloning suffers.
- Training: cross-entropy on `ScoredMenuPolicy.get_distribution(obs, mask).log_prob(label)`, minutes of CPU; then
  run07's PPO recipe from the cloned weights with C in the loop (as run08, 127 steps/s alone), 2M steps, about 5
  hours per seed, three seeds.
- What it tells us: a student at 12.5 or more before fine-tuning means the policy class can hold the teacher and
  PPO was the limit; stuck at 11.5 means the 64-unit head cannot express the choice, and the per-slot action head
  (audit item 6) is next; fine-tuning that slides back to 11.5 means reward or exploration pulls it off the teacher.
- Pre-register: judged with C against run07_sK + C and lookahead + C; jokers at episode end and sales outside the
  shop as readouts (seed 2's failure).

**run11 (run10 plus shop C in training).** Hypothesis: with the shop out of the loop, the feature pays. The evidence is against it: run08 did this for run07 and gained nothing (+0.33 / -0.46 /
-0.03), and the feature's effect on choice already shows without it. About 15 to 20 hours for three seeds. Run it
only as a control if the student stalls at 11.5 and the per-slot head is not ready.

**Order:** finish run10's seeds; write the recorder and the cloning script now; label
20k decisions on the Mac or after the lanes; pre-register and run the student, three seeds; run11 only as a control.

## Addendum, 22 Oct 2026 (seed 4 evaluated)

Evidence: `logs/shop_panel_run10_s4.log`, `eval_summary.csv` rows run10_s4 (7.59, 6.88 at 2M, 11.14 + C, -0.07 +/- 0.41
against run07_s1 + C, Ante 5+ 43%), final weights from `runs/run10_s4/final.zip`, and the same per-decision pass on
20 panel games (no teacher calls, 33 s).

**1. Nothing in the note changes; "card choice, not timing" holds, weaker.** Seed 4's discard weights ended at
1.01 / 1.03 (seed 1: 1.12 / 1.32; 0.42 / 0.49 at 2M against 0.61 / 0.71). At firing states it discards 59% of the
time (seed 1 58%, run07 57%), plays through a non-clearing hand with a p >= 0.5 discard on offer 46 of 142 times
(a third, as both others), and its discard lands on a rated keep-set 50% of the time (seed 1 75%, run07 30%), on the
top slot 20% (31%, 12%). Seed 4 follows the feature about half as far as seed 1 and scores 0.24 lower with C; two
seeds are not a trend, but the direction is the one the note predicts: following the feature more does not buy
blinds. Verdict path unchanged: two of five seeds inside +/- 0.2 with CIs 0.4, "no measured difference" is now the
likely reading on three seeds already.

**2. Plan unchanged:** finish seeds 3, 5, 6, verdict, then teacher01. Comments on the draft:
- Fix the pairing: student seeds against run07_sJ by K is fine, but also report against run10_sJ + C, the recipe
  the student's encoding comes from.
- Record `discards_left`, `hands_left` and the teacher's option values (not just the argmax) per decision; a
  value-weighted loss or a later "timing" analysis needs them, and they cost nothing to store.
- Three student seeds on one dataset is enough for the cloning verdict; the dataset, not the init, is the
  variance that matters. Spend the saved hours on a larger dataset (30k) rather than more seeds.
- Put the PPO fine-tune in a follow-up pre-registration: its stop rule (forgetting) is untested and its result
  reads differently from the cloning verdict.
- Add one gate: the student replayed on 50 recorded TEACH games must reproduce the held-out accuracy the trainer
  reports (catches an encoding mismatch between recorder and `make_env`).
- Record on the MacBook now; it does not touch the Linux lanes and removes the 4 to 8 hour wait.

## Addendum 2, 22 Oct 2026 (seed 3 evaluated)

Evidence: `logs/shop_panel_run10_s3.log` (plain 7.76, 6.79 at 2M; + C 11.76 +/- 0.49, +0.38 +/- 0.43 against
run07_s3 + C, Ante 5+ 48%, gates pass); seed 5 and 6 early-warning signs from `data/training_curves.csv`. No new compute.

**1. Seed 3 is the best run10 copy so far, and still inside noise.** +0.38 with a CI of 0.43 touches zero from
above, and part of it is the partner: run07_s3 + C (11.38) sits between s1 (11.21) and s2 (11.74), and run09m's
five models were +0.11 to +0.22 against it with no change in recipe. Read against the recipe's band, 11.76 is the
top of the 11.1 to 11.8 every PPO model has landed in under C, not outside it. Three completed seeds now read
+0.17 / -0.07 / +0.38; the pooled mean is about +0.16, and IMPROVES needs seeds 5 and 6 both above zero and this
seed's interval to hold, which no earlier recipe has managed. Expected verdict unchanged: no measured difference,
one stopped seed.

**2. No case for changing the plan.** Seeds 5 and 6 are healthy on all four signs at 300k, seed 6 is at run10_s1's
level at 0.9M (4.4), and 13 hours buys the five-seed verdict the amendment restored. Finish them, read the verdict,
then teacher01. If the owner wants the hours used, the recorder for teacher01 can run on the MacBook now.
