# Advisor round: gapw01 seed 1 panel, failure analysis, and seeds 2-3 clones (29 Oct 2026)

Same advisor as the draft review and the pilot round. Read: the gapw01 log from "SEED-1 PANEL GATE" on,
`notes/decisions/failure_gapw01_s1.txt`, `data/jackdaw_ca0c061/failure_analysis/{gapw01_s1,slot01_s1,run07_s1-3}+shopC.csv`,
`data/jackdaw_ca0c061/per_seed.csv`, `data/gapw01/batch2_gapw01_s{2,3}.json`, `batch2_slot01_s{2,3}.json`,
`runs/gapw01_s{2,3}/bc_log.json`. Checks at 1 core (`per_seed.csv` and the failure CSVs recomputed in numpy, a
200,000-draw simulation of the verdict rule); nothing run against the panel tools, nothing under `data/` touched.

## 1. The numbers check

Panel, paired per panel seed, greedy, 300 seeds: gapw01_s1 + C 10.97 vs slot01_s1 + C 10.53, **+0.44 +/- 0.50**
(better 100, worse 86): gate "go" at +0.2, as logged; inside my pre-stated range (+0.25, -0.2 to +0.7). Minus
run07_s1 + C -0.24 +/- 0.48 (95 / 111); minus teacher01bca_s1 + C +1.23 +/- 0.54. Zero-blind games 7 (slot01_s1 7),
games ending by Ante 2 (blinds below 6) 48 (63), 2 wins (24 blinds). Plain row 2.90. All as logged.

Failure analysis (298 deaths): holding discards 104 (35%; slot01_s1 156, 53%), lookahead clears 67% of those;
unused discards per death 0.94 (1.54); in reach 66% (70%); lookahead clears 59% of fatal blinds (64%); best combo
in the fatal blind 55% (56%); deaths with a clearing combo offered and not played 33 (11%; slot01_s1 33, 11%). The
four pre-registered predictions are met as logged. One comparator to correct in the write-up: "run07 19%" for deaths
holding discards is the three-seed mean; run07_s1 alone is 27% (79/297), s2 21%, s3 10%.

Seeds 2-3 clones (lambda 45, frozen command, kept epochs 20 / 31): batch-2 share lost 0.268 / 0.255 (slot01
0.308 / 0.312), head-on 0.207 / 0.197 (0.274 / 0.249), discard share 0.296 / 0.302, exact 0.509 / 0.496
(0.517 / 0.504), non-tie 0.367 / 0.364 (0.355 / 0.353). As logged: the kind moves on every seed (0.075 / 0.040 /
0.057 of the gap recovered), the "0.24 or less" prediction is met on seed 1 only, "non-tie above 0.40" missed on all
three. Seed 3's held-out exact at the kept epoch is 0.460 (watch at 0.45: inside, barely).

## 2. Where gapw01_s1 still dies, and whether the cost side shows

**Deaths moved later and off the hand.** By ante, gapw01_s1 / slot01_s1 / run07_s1: A1-2 48 / 63 / 40, A3 44 / 29 /
36, A4 76 / 86 / 80, A5 74 / 77 / 96, A6+ 56 / 42 / 45. The failure label shifted toward run07's profile: weak board
31% (slot01_s1 25%, run07_s1 31%), in reach 66% (70%, 65%). The term bought the early antes (15 fewer deaths by Ante
2, the gain the proposal called "immediate") and the runs then die where run07's do, on boards the hand cannot carry.

**The discard mechanism did what the gap readout said.** Deaths holding a discard on a blind the lookahead clears:
70 (slot01_s1 110, run07_s1 56; the proposal's target was "54 to 85 fewer such deaths", achieved 40). Deaths at 0.9
or more of the target while holding a discard: 32 (slot01_s1 59, run07_s1 35). Deaths with zero discards left 65%
(47%; run07 73 to 90%). Discards used per death 2.94 (2.30; run07 3.19 to 3.49). The clone is halfway from slot01
to run07 on every discard figure, consistent with recovering a quarter of the kind gap.

**The cost side I flagged did not materialise.** Deaths with a clearing combo offered and not played: 33 on both
clones (11%), and among those the ones still holding a discard fell from 22 to 12, so the extra discards were not
spent where a clearing play was on offer. Best combo in the fatal blind 55% vs 56%: no measurable loss of play
quality on the panel, despite the 0.81 to 0.76 drop in scored-play agreement on batch 2. The one cost visible is
that the lookahead clears 59% of the fatal blinds now (64%): fewer deaths are in reach of better hand play, because
the reachable ones were taken.

**What is left, by size.** 196 in-reach deaths of which the lookahead clears 59% of the blinds: that is still about
175 blinds the teacher's search would clear from the same position, 70 of them holding a discard, 105 with none.
The 105 with no discard left are the exact-play-choice lever (which combo to play), the one full01 targets and the
one the proposal bounded near +0.1 to +0.4. The 92 weak-board deaths (31%) are the shop and economy, outside L1.
The route's ceiling from here is near run07 + C: -0.24 +/- 0.48 on seed 1 already includes zero.

## 3. Seeds 2 and 3: expected panel differences and verdict odds, stated before they read

The kind gain on batch 2 is smaller on seeds 2 and 3 (0.040 and 0.057 of the gap recovered against seed 1's
0.075), and seed 1's +0.44 is one draw with a +/-0.50 interval around a true value I put near +0.3 before it read.
Scaling by the batch-2 gain: **gapw01_s2 + C minus slot01_s2 + C central +0.15, gapw01_s3 central +0.25**, each with
an observed sd near 0.26 (CI +/- 0.5), range -0.35 to +0.65 for seed 2 and -0.25 to +0.75 for seed 3. Seed 3's weaker
exact agreement (0.496 batch 2, 0.460 held-out) is the main downside risk.

Under the frozen rule (IMPROVES: all three means above zero and the copies-mean CI above zero; copies-mean half-width
near 0.35; seed 1 fixed at +0.44), simulated:

| scenario for (s2, s3) true effect | P(IMPROVES) | P(no measured difference) | P(WORSE) |
|---|---|---|---|
| central (+0.15, +0.25) | 0.27 | 0.73 | 0 |
| scaled from seed 1's observed +0.44 (+0.23, +0.33) | 0.43 | 0.57 | 0 |
| pessimistic (+0.05, +0.10) | 0.10 | 0.90 | 0 |

WORSE is impossible now: it needs every seed's mean below zero and seed 1 is +0.44. My stated expectation:
**"no measured difference" at about 70%, IMPROVES about 30%**, with both seeds' means above zero about 60% likely.
The copies-mean needs the two remaining differences to sum above about +0.6 for its CI to clear zero.

## 4. Flags before the verdict (no change to the frozen rule)

1. **The likely verdict is the power limit, not a null.** The pre-registration says a true +0.3 gives "no measured
   difference" more often than not. If seeds 2 and 3 come in positive and the CI includes zero, the honest reading
   is "a gain of about +0.2 to +0.4 per copy, not yet resolved", and the cheap follow-up is more copies of both
   recipes (seeds 4 and 5 of slot01 and gapw01, about 1 h of clones and 2 h of panels per seed pair), not a new
   recipe. That is a post-verdict advisor decision; I state it now so it is not improvised.
2. **The term does not move the slot within the kind.** Non-tie agreement 0.364 to 0.367 on all three seeds
   (prediction above 0.40 missed), scored-play agreement down 0.81 to 0.76 on seed 1. The proposal's second risk
   ("the kind improves but the discard slot does not") is the measured state; blinds moved about as the gap readout
   said, not less. For the write-up.
3. **The route's ceiling is now measurable.** gapw01_s1 + C minus run07_s1 + C is -0.24 +/- 0.48 and the failure
   profile has run07's shape (weak board 31%). The next kind-sized lever is not visible in these CSVs: the remaining
   in-reach deaths split between exact play choice (bounded +0.1 to +0.4 by the proposal) and the economy. The
   post-verdict advisor round should weigh the PPO fine-tune from the best gapw01 copy (critic already fitted) against
   full01, with this ceiling in view.
4. **Seed 3 watches.** Held-out exact 0.460 (watch 0.45), kept epoch 31, batch-2 exact 0.496 vs 0.504. Inside every
   bound; report them beside seed 3's panel row so a low seed-3 difference is readable.
5. **Comparator wording.** "run07 19%" (deaths holding discards) is the three-seed mean; per seed 27 / 21 / 10%. Use
   run07_s1's 27% where the comparison is seed 1 to seed 1.

## Claims to check

Panel: 10.97 vs 10.53, +0.44 +/- 0.50, 100 / 86; -0.24 +/- 0.48, 95 / 111; +1.23 +/- 0.54; zero-blind 7 / 7;
blinds below 6: 48 / 63; wins 2; plain 2.90; blind bands gapw01 / slot01 / run07_s1: 0-5 48 / 63 / 40, 6-8 44 / 29 / 36,
9-11 76 / 86 / 80, 12-14 74 / 77 / 96, 15-17 44 / 34 / 34, 18+ 14 / 11 / 14; per-seed sd of the paired difference
4.39. Failure CSVs (deaths, won = 0): gapw01_s1 298, slot01_s1 297, run07_s1 297; by ante gapw01 16 / 32 / 44 / 76 /
74 / 44 / 9 / 3, slot01 25 / 38 / 29 / 86 / 77 / 34 / 6 / 2, run07_s1 17 / 23 / 36 / 80 / 96 / 34 / 9 / 2; holding
discards 104 (35%) / 156 (53%) / 79 (27%), run07_s2 63 (21%), s3 31 (10%); lookahead clears those 67 / 71 / 71%;
holding and lookahead clears 70 / 110 / 56 (s2 43, s3 25); zero discards left 194 (65%) / 141 (47%) / 218 (73%),
s2 79%, s3 90%; deaths with a clear missed 33 (11%) / 33 (11%) / 25 (8%), holding a discard 12 / 22 / 9; frac >= 0.9
62 (holding 32) / 75 (59) / 62 (35); in reach 66 / 70 / 65%, weak board 31 / 25 / 31%; discards used 2.94 / 2.30 /
3.19, left 0.94 / 1.54 / 0.69; lookahead clears fatal 59 / 64 / 59%; best combo 55 / 56%. Batch 2 s2 / s3: 0.268 /
0.255 (slot01 0.308 / 0.312), head-on 0.207 / 0.197 (0.274 / 0.249), head-off 0.061 / 0.058, discard 0.296 / 0.302,
exact 0.509 / 0.496 (0.517 / 0.504), non-tie 0.367 / 0.364 (0.355 / 0.353), kind right 0.817 / 0.822; kept epochs
20 / 31, seconds 3,015 / 3,312; held-out exact 0.519 / 0.460, held-out share lost 0.288 / 0.310. Simulation: sd 0.26
per seed, copies-mean threshold 0.35, seed 1 at +0.44: 0.27 / 0.43 / 0.10 IMPROVES under the three scenarios.
