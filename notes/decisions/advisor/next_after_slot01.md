# Advisor note: the experiment after slot01 (28 Oct 2026)

Fresh advisor; no part in slot01 or the full01 proposal. Read: AGENTS.md, campaign_protocol.md, entries 33-34, the
slot01 log, advisor notes and trail review, the failure-analysis summaries and CSVs, data/slot01/*.json, the
teacher, head, cloning and menu scripts. Checks run here at 1 core (`/tmp/adv_next/kind_by_gap.py`, the recorded
data, per_seed.csv); nothing edited, trained or launched.

## 1. Where the 0.9 blinds are

Every paired figure recomputes from `data/jackdaw_ca0c061/per_seed.csv`: slot01 minus run07 + C -0.68 / -1.36 /
-0.56, copies-mean -0.87 +/- 0.38; head alone +0.79 / +0.32 / +0.58, copies-mean +0.56 +/- 0.32.

**The play-or-discard choice (the "kind") is the lever; which play is secondary.**
- Two players that both play the exact best combo differ only in discarding: greedy + C 5.41, lookahead + C 13.09
  (`data/jackdaw_ca0c061/step0_lookahead_shopC/summary.txt`). The whole 7.7 blinds is the kind and keep-set search.
- slot01_s1 dies holding a discard on a blind the lookahead clears in 110 of 297 deaths (37%); run07_s1 / s2 / s3
  56 / 43 / 25 (19 / 14 / 8%) (`failure_analysis/slot01_s1+shopC.csv`, `run07_s*+shopC.csv`, columns
  discards_left, cf_lookahead). Of its 75 deaths at 0.9 or more of the target, 59 held a discard.
- On the teacher's held-out states (`kind_by_gap.py runs/slot01_s1`) the lost value sits at the top: decisions with
  gap >= 0.2 are 149 of 646 non-ties and hold 68% of the lost gap; in the gap >= 0.4 bin (n 40, 37 "discard") the
  student plays through 49% of the time (bca_s1 46%). Where the teacher discards (n 484) the student plays 31%,
  worth 0.28 of the 0.33 lost; where it plays (n 162) the student discards 29%, worth 0.05.
- Training set (`runs/teacher01_data`): 17,527 hand decisions, 11,001 searched, 5,112 ties (4,164 with both
  options at 1.0), 5,889 non-ties, discard better on 73%; 65% of the total gap lies in the 1,529 decisions with
  gap >= 0.2, 3.5 per game. Cross-entropy weights those 3.5 like the other 40.

**What each lever can plausibly close** (immediate = deaths deferred one blind; continuing runs add more):
- (b) kind: matching run07's profile is 54-85 fewer such deaths per 300: at least +0.2 immediate, +0.5 to +0.9
  plausible. The gap-weighted kind error already predicted the amended clone's panel when exact agreement did not
  (`advisor/teacher01_gate_closeout.md` section 2).
- (a) full01: a clearing combo was on offer in the fatal hand in 33 deaths (11%), 22 with a discard in hand; deaths
  at >= 0.9 of target with no discard left, 16 (5%); 55 of 148 clearing plays missed on 44 held-out games
  (`advisor/slot01_s1_clone.md` section 2). Plausible +0.1 to +0.4, not the closeout's +0.5 to +1.0: exact play
  choice without the kind decision is worth 5.4 blinds, and a better fit may again raise the kind error (amendment
  1's lesson). A day of tooling plus a re-encoding of the recorded data.
- (c) PPO fine-tune: run08 trained with shop C in the loop and stayed on run07's plateau (11.54 / 11.28 / 11.35,
  README); from a 10.6 clone it rejoins the plateau at best; 1M steps about 3 h at run10's 72-117 steps/s
  (`run09_campaign.tsv`), more with the head's 7.5x update cost. The fallback.
- (d) hybrid (network plays, lookahead decides the kind): a ceiling at 6.2 h per copy on 8 workers (lookahead + C
  wall 22,309 s). Only if (b)'s mechanism gate fails and the route's future rests on knowing the ceiling.

## 2. Recommended experiment: gapw01, a gap-weighted kind loss

**Question.** Does the student stop playing through where the teacher's search says discard, once the loss pays for
the kind decision in proportion to what is at stake?

**Hypothesis.** A kind term weighted by the recorded gap cuts the held-out share of gap lost from 0.33 to 0.22 or
less, the copy dies holding discards far less often, and gapw01 + C beats slot01 + C per panel seed.

**Baseline.** slot01's frozen recipe, seeds 1-3 (`train_bc.py --data runs/teacher01_data --policy slot --lr 3e-3
--epochs 70 --keep-best --torch-threads 1`): same held-out games, trunk init and keep-best criterion.

**The one change: the loss.** On every searched decision add `lambda * gap * (-log P(teacher's kind))`, where
P(kind) is the masked distribution's mass over that kind's slot block (`slot_head.slot_layout`, as
`agreement_readout.py` reads it) and `gap = |v_discard - v_play|`. Ties and unsearched decisions get a zero term;
the label cross-entropy stays. The term pays for the kind, not one discard slot (the student picks the teacher's
slot on 41% of its correct-kind discards; that lever stays untouched). `--gap-weight 0` reproduces the baseline loss
bit for bit (test).

**Lambda pilot, seed 1 only.** Three clones at lambda 2, 5, 15 in parallel at 1 core each; keep the lowest held-out
share of gap lost (`agreement_readout.py`). Optimistic, as keep-best is; the panel is the honest test. The chosen
lambda is frozen for seeds 2-3.

**Seed-1 gates.** (1) Mechanism, before any panel: share of gap lost <= 0.26 (slot01_s1 0.330,
`data/slot01/agreement_slot01_s1.json`); otherwise stop with no panel. (2) Panel: gapw01_s1 + C minus
slot01_s1 + C >= +0.2 go, <= -0.3 stop, between: advisor.

**Primary verdict rule.** Per panel seed (300, greedy), gapw01_sK + C minus slot01_sK + C, K = 1-3. IMPROVES if
every seed's mean is above zero and the three-copy mean's CI (per panel seed; +/- 0.32-0.42 as slot01 measured) is
above zero; WORSE symmetric; else no measured difference. Reported beside gapw01_sK + C minus run07_sK + C per seed
(the project bar: every CI above zero is the first clone past run07 + C) and minus the lookahead + C.

**Secondary readouts, predictions stated.**
1. Held-out, same games as slot01_sK: share of gap lost <= 0.22 per seed (0.330 / 0.306 / 0.328); kind error in the
   gap >= 0.4 bin <= 0.25 (0.49); non-tie agreement above 0.40 (0.325 / 0.374 / 0.369); exact within +/- 0.03;
   zero-menu play agreement unchanged at 1-3%; discard share 0.29-0.34 (slot01 0.28, teacher 0.27); above 0.40 is
   over-discarding, the frozen clones' failure.
2. Failure analysis of seed 1: deaths holding discards 53% -> 40% or less; the lookahead still clears about 70% of
   those; in-reach 70% toward run07's 65%; deaths by Ante 2 (63) down.
3. Panel: minus slot01 copies-mean +0.3 to +0.8; minus run07 -0.5 to +0.1; zero-blind games <= 12 (slot01 7, the
   both-batches copy 18: the first-blind spread the trail review flagged).

**Stop and watch rules.** The two gates; a seed with held-out hand agreement below 0.45 or kept epoch after 40 is
reported, never dropped; score checks 0 unexplained; arm A identical to the plain row.

**Cost on this box (8 cores, 14 GB, idle at 21:55 SGT).** Tooling 2-3 h of thread time (a `--gap-weight` flag, two
tests). Pilot about 1 h (clones 38-56 min on 1 core, `advisor/slot01_s1_clone.md` section 4). Seed-1 plain rows +
A + C about 40 min on 6 workers. Seeds 2-3: clones 1 h in parallel, panels 2 x 26 min, failure analysis 1 h. About
5-6 h of box time, half a day of thread time; no new recording.

**Main risk.** 1,529 high-gap decisions times 70 epochs can over-fit, and the gap is an 8-draw depth-2 estimate
(`lookahead_shop_panel.py` DRAWS, DEPTH), so weight follows noise as well as signal; the keep-best curve and the
over-discard bound are the watch. Second: the kind improves but the discard slot does not, so blinds move less than
the gap readout.

## 3. When to leave the cloning route

Return to PPO (a fine-tune of the best clone with shop C in the loop; its critic is already fitted to recorded
returns) if either the mechanism gate fails at all three lambdas (the network cannot learn the kind decision from
the run10 inputs; run10's PPO did not use menu_discard either), or the mechanism works on three seeds (share lost
<= 0.22) and the copies-mean gain over slot01 has a CI including zero: the teacher's value gap then does not buy
blinds, and the one cloning target left, exact play scores, is bounded near parity with run07.

## Claims to check

Paired: -0.68 / -1.36 / -0.56, -0.87 +/- 0.38, +0.79 / +0.32 / +0.58, +0.56 +/- 0.32. Step 0: 5.41, 13.09,
22,309 s. Failure CSVs: 110/297, 75 at >= 0.9 (59 holding), clear_missed 33 (22 holding), 16; run07 56 / 43 / 25.
Recorded data: 17,527 / 11,001 / 5,112 (4,164 both 1.0) / 5,889 / 73% / 1,529 with 65%. Held-out slot01_s1: 646,
0.330; n 149 with 68%; n 40 at 0.49 (bca 0.46); n 484 at 0.308 (0.28), n 162 at 0.290 (0.05); slot agreement 0.41.
Timing 38-56 min, 7.5x, 72-117 steps/s; run08 11.54 / 11.28 / 11.35.
