# Advisor decision: slot01 seed-1 gate (28 Oct 2026)

Delegated by the owner. Read: the `SEED-1 GATE` row (10:12:47Z) of `slot01_campaign.tsv`,
`data/jackdaw_ca0c061/per_seed.csv` (paired differences recomputed here), `eval_summary.csv`,
`logs/shop_panel_slot01_s1.log`, and `advisor/slot01_s1_clone.md`. No code, runs or units touched.

## Decision: continue to seeds 2 and 3

**The gate figure is confirmed.** slot01_s1 + C minus run07_s1 + C: -0.68 +/- 0.52 over 300 paired seeds (10.53 vs
11.21; better 82, equal 91, worse 127), CI -1.20 to -0.16. Against the same-seed baseline clone teacher01bc_s1 + C:
+0.50 +/- 0.53 (120 / 108 / 72); against teacher01bca_s1 + C: +0.79 +/- 0.50. Between the thresholds, as logged.

**What each option lets the write-up claim.** The frozen verdict rule says IMPROVES needs every seed's CI above
zero. Seed 1's CI is entirely below zero, so IMPROVES is already out whatever seeds 2 and 3 do; the primary verdict
can only be WORSE (all three CIs below zero) or "no measured difference". Stopping now leaves a one-seed "between"
and no verdict at all. Continuing resolves the primary between those two outcomes, and, more useful, resolves the
pre-registered readout 1: slot01_sK + C minus teacher01bc_sK + C, paired on the same training seed and the same
data. That is the hypothesis's mechanism half (the head copies where the baseline network cannot) and the question
the next experiment hangs on: is the slot head worth keeping as the base? At one seed +0.50 +/- 0.53 is unresolved.
The per-seed difference has sd 4.67, so the three-copy mean (readout 5's instrument, +/- 0.38 in teacher01) would
carry a CI of about +/- 0.30 if the seeds behave alike: enough to resolve an effect of +0.5. Three seeds also bound
the recipe's own spread; the frozen clones spread 1.1 blinds across seeds (9.55 to 10.32 + C), so a single seed at
-0.68 says little about where the recipe sits.

**Cost.** About 3 h of box time (two clones at about 55 min on one core, two panels at about 26 min on 6 workers), no
owner time, and the thread is waiting on readouts 3 and 6 for about 2 h anyway; the clones can train at one core
beside the running recording, the panels after it. The pre-registration budgeted a day of box time for exactly this.

**Where the gap is.** Same signature as both earlier clones (closeout section 2): on the 44 seeds where run07_s1 scored
6 or less, slot01_s1 is ahead by +2.77 (6.2 vs 3.5); on the 14 seeds where run07_s1 scored 18 or more it is behind
by -4.14 (16.5 vs 20.6); on the 242 in between, -1.11. Games ending by Ante 2: 63 against run07's 40. New: slot01_s1
lost the first blind on 7 of 300 seeds; run07_s1 on none. The deficit is late-game and strong-seed, consistent with
the clone note (joker-conditional plays unlearned on 29% of the teacher's plays; discards held at death).

## Pre-stated before seeds 2 and 3 train (no recipe change)

1. Primary verdict can only be WORSE or no measured difference; the write-up says so before the seeds run.
2. Readout 1 prediction: slot01_sK + C minus teacher01bc_sK + C above zero on each seed, and the three-copy mean's
   CI above zero. If that CI includes zero, the head added nothing measurable over the baseline clone class and the
   next experiment does not build on it.
3. Run as frozen: `train_bc.py --data runs/teacher01_data --policy slot --lr 3e-3 --epochs 70 --keep-best --seed K`.
   Keep `--torch-threads 1` as seed 1 had: the thread count changes reduction order, and like-for-like copies matter
   more than 30 minutes. Clones sequentially at one core now; each panel (plain rows, A + C) after the recording ends.
4. Watch per seed, against seed 1: kept epoch (16) and held-out hand (0.506) in the baseline's range, non-tie
   logged not selected, head off about 10% of training hand decisions, readout 2 via `agreement_readout.py` beside
   teacher01bc_sK's figures, and on the panel: zero-blind games (7 at seed 1), head off (8.7%), the 9+-card and cut
   residual counts, score checks, masked_taken 0, dead ends 0. A clone whose kept epoch or held-out hand falls well
   outside seed 1's (say below 0.47 or after epoch 40) is reported, not dropped: the rule says no seed dropped.
5. Readouts 3 and 6 stay queued as planned; readout 3 on seeds 2 and 3 only if the box is free after the panels.

## If the three seeds come back as expected

Likely outcome: WORSE or no measured difference against run07 + C, and a resolved readout 1. The write-up can then
claim: the head raised exact and scored-play agreement, moved discard sizing toward the teacher, and (if readout 1
resolves) gave about half a blind over the baseline clone, but the clone class still trails run07 + C because the
student copies the structural menu where the teacher's play depends on jokers (clone note section 2) and dies holding
discards. Next one-change candidate, decided after readout 3 and the three seeds: from baseline slot01, an exact
score per slot as a slot feature (a full scored menu over all 218 combos, computed as the honest menus are), so the
joker-conditional play is an input rather than inferred through the latent; the in-sample figure 0.045 on 3,270
training labels is the number it must move.

## Claims to check

-0.68 +/- 0.52, 10.53 vs 11.21, CI -1.20 to -0.16, 82 / 91 / 127; +0.50 +/- 0.53 (120 / 108 / 72); +0.79 +/- 0.50;
per-seed diff sd 4.67, three-copy CI about +/- 0.30; frozen clones 9.55 to 10.32 + C; run07 <= 6: n 44, +2.77
(6.2 vs 3.5); run07 >= 18: n 14, -4.14 (16.5 vs 20.6); middle n 242, -1.11; by Ante 2 63 vs 40; zero-blind games 7
vs 0; head off 8.7%; about 3 h box time; in-sample zero-menu 0.045 on 3,270.
