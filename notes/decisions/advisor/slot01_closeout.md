# Advisor note: slot01 close-out (28 Oct 2026)

Read: the campaign rows from 10:15:48Z to the verdict, `per_seed.csv` (every paired figure recomputed here), the
three `runs.csv`, `data/slot01/*.json`, the readout-4 texts, the `bc_log.json` files, `eval_summary.csv`,
`failure_analysis.py` and `train_ppo_baseline.py`. No code, runs or units touched.

## 1. Verdict and numbers (question 1)

**WORSE is right by the frozen rule.** slot01_sK + C minus run07_sK + C: -0.68 +/- 0.52 (CI -1.20 to -0.16),
-1.36 +/- 0.53 (-1.89 to -0.83), -0.56 +/- 0.50 (-1.06 to -0.07): every CI below zero. Every number in the rows
from 10:15Z on reconciles with its file: readout 1 per seed and copies-mean (+0.61 +/- 0.42, CI +0.19..1.03),
readout 5, readout 6, readout 3, the seed-2 and seed-3 clone and readout-2 figures, readout 4, the Ante counts (by
the `ante` column), zero-blind games, head-off and residual counts, cut tables 0, unexplained 0. No error found.
My own +/- 0.30 three-copy estimate assumed copies independent across panel seeds; they share the deals, so the
measured +/- 0.42 is the right figure.

**Readout 1 wording.** The 10:15Z row pre-stated "above zero on each seed and the three-copy mean's CI above zero;
if that CI includes zero, the head added nothing measurable". Both clauses hold on what they name: the per-seed
clause is about the per-seed *mean* (all three positive); the CI clause is about the copies-mean (+0.19 to +1.03).
The frozen text does not let the write-up say "each seed's CI clears zero"; only seed 2's does, seeds 1 and 3 touch
zero at -0.02. State it as: the head adds +0.6 +/- 0.4 blinds over the same-seed baseline clone, three copies paired;
one seed resolves it on its own.

## 2. What entry 34 may and may not claim (question 2)

May claim: (i) WORSE vs run07 + C on all three seeds; copies-mean -0.87 +/- 0.38; -2.51 +/- 0.48 to the lookahead
+ C. (ii) The head adds +0.61 +/- 0.42 over the baseline clone class on the same data (paired, three copies), and on
every seed raises exact (0.506 / 0.538 / 0.483 vs 0.481 / 0.462 / 0.399), scored-play (0.80-0.82 vs 0.62-0.77) and
non-tie agreement on the same held-out games, with best combo on offer 94-95% own-shop (frozen clones 64-65%) and
five-card discards 66-82% (97-98%). (iii) No compounding: own-state agreement (0.547, 0.396) above held-out
(0.506, 0.325), so DAgger is not indicated. (iv) The gap's mechanism, with the clone note's numbers: on 29% of
the teacher's plays the best play depends on jokers the structural menu never lists (Raised Fist, Odd Todd, Seeing
Double); the students play the menu's best at 0.64 of the score, in-sample agreement 0.045; and the play-or-discard
choice lost more value than the frozen clones' (value-weighted kind error 0.0241 / 0.0262 vs 0.0225 / 0.0203 on
seeds 2 and 3; own states 0.0196 vs 0.0128): the better-fitted copy plays through where the teacher discards, the
amendment-1 lesson again. (v) Where it loses: -4.1 to -5.3 on the 13-17 seeds where run07 scored 18 or more, -1.0
to -1.7 on the middle 240, +2.0 to +3.1 on the 38-44 where run07 scored 6 or less; 7 / 7 / 6 games lost on the first
blind in 4-8 hand decisions (run07 0 / 2 / 4).

Readout 6: twice the data gave a worse copy, -0.77 +/- 0.50 against slot01_s1 + C, with the highest held-out hand
agreement of any copy (0.542). Limits: one copy each, and copies of one recipe spread 0.43 blinds across seeds
(10.38 to 10.81), so one pair cannot separate "more data hurts" from copy noise; the held-out draws differ, so the
agreement figures are not paired. It does say: doubling the games does not reliably help, and for the third time
held-out agreement did not predict the panel.

May not claim: that the head "copies the teacher where the network could not" (zero-menu plays 0.013-0.026, flat);
that more data would close the gap; that any agreement figure forecasts blinds; a per-seed readout-1 CI; or anything
about the lookahead being reachable by cloning.

## 3. Failure analysis (question 3)

Run it for seed 1 only, now, in the background (about 1 h on the idle box). Readouts 2-4 locate the gap on the
teacher's states and on short own-shop games; they do not say what kills slot01 + C at Ante 4-5 with five jokers.
The failure analysis gives two numbers nothing else measures: whether the fatal blind was in reach (the lookahead
cleared 74% of bca's) and whether the student died holding discards (bca 65%, frozen clones 24%). slot01 discards
like the teacher in count but loses more value on the kind decision, so the bca signature may or may not persist.
Seeds 2 and 3 add 2 h for a signature the copies agree on everywhere else; skip them.

## 4. The next experiment (question 4)

**Weighing.** (c) PPO fine-tune on shop C: run08 already trained the run07 recipe with shop C in the loop and
landed at 11.28-11.54 + C, the run07 plateau (11.21-11.74); a fine-tune from a 10.6 clone can at best rejoin it,
and the slot head makes PPO 7.5x costlier per update. (b) Value-weighted loss: aims at the kind decision (33% of
the searched value gap lost), cheap, but the frozen clones show the opposite kind error at the same blinds; gain
small and uncertain. (a) Exact per-slot score: targets the largest measured mechanism with a number checkable
in-sample before any panel.

**Proposal: full01.** Question: does the clone class trail because the network cannot infer joker-conditional
scores? Hypothesis: with the engine's score of every offered play as a per-slot input, the student copies the
teacher's play where slot01 could not, and the copy + C closes the gap to run07 + C. Baseline: slot01 (frozen recipe,
seeds 1-3). One change: the `menu` / `menu_high` channels cover every PlayHand slot of the live table (exact honest
bounds over the face-up cards, as `honest_view.score_bounds` computes them for the structural set), not the
structural combos; discard channels, head, loss, data and training unchanged. The head already reads the channels
as slot features (`slot_head.py:124`), and the live table covers hands above 8 cards, so the head-off decisions get
a score too. Recorded data: add the channel by bit-exact replay of the 870 games (`slot_map_check.py` has the loop;
about 35 min on 6 workers), no new recording. Pre-stated readouts, in order: in-sample agreement on the formerly
zero-menu plays above 0.6 (now 0.045), held-out above 0.5, then the panel. Primary: full01_sK + C minus slot01_sK +
C, paired per panel seed, K = 1-3, IMPROVES if every CI above zero; reported beside run07_sK + C and the
copies-mean; seed-1 gate as slot01's. Cost: tooling about a day of thread time, replay 35 min, clones 3 x 1 h,
panels 3 x 30 min (218 exact scorings add 40-80 ms per hand decision); about a day of box time. Expected reach:
the unlisted plays carry 0.64 of the score and 55 of 148 of their clearing plays were missed on 44 games;
recovering most of that is worth about +0.5 to +1.0 blinds, parity with run07 + C (11.4), not the lookahead (13.1);
the kind decision is the remaining lever (then (b)). Risks: the bounds stay honest only if scored on the player's
view (face-down cards, The Hook); the per-step scoring slows a later PPO run 2-3x per env step; a better-fitted copy
may again lose more value on the kind decision, so the value-weighted readout is reported beside the panel.

## Claims to check

CIs -1.20..-0.16, -1.89..-0.83, -1.06..-0.07; readout 1 CIs -0.02..1.03, +0.27..1.38, -0.02..1.00; copies-mean
+0.61 +/- 0.42 (CI +0.19..1.03), 10.57 vs 9.97; -0.87 +/- 0.38 (10.57 vs 11.44); lookahead -2.51 +/- 0.48; readout
6 -0.77 +/- 0.50, 9.76, 68 / 106, 0.542, epoch 13, 87 held-out games; copy spread 10.38-10.81; run07 >= 18: n 14 /
13 / 17, -4.14 / -5.31 / -4.18; run07 <= 6: n 44 / 38 / 44, +2.77 / +2.03 / +3.07; middle -1.11 / -1.67 / -0.97;
zero-blind 7 / 7 / 6 vs 0 / 2 / 4 vs 10 / 17 / 6, 4-8 hand decisions; value-weighted 0.0241 / 0.0262 vs 0.0225 /
0.0203, matched 0.0196 vs 0.0128; run08 + C 11.28-11.54, run07 + C 11.21-11.74; bca failure analysis 74% / 65%,
frozen 24%; 7.5x per update; 0.64, 55 of 148, 0.045; 35 min replay, 40-80 ms per decision.
