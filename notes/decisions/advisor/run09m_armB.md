# Advisor note: run09 arm B (menu init 6), read 20 Oct 2026

Evidence: `logs/shop_panel_run09m.log`, `data/jackdaw_ca0c061/eval_summary.csv` and `per_seed.csv`,
`data/training_curves.csv` (metrics `menu_w_low`, `menu_w_high`, `share_*`), campaign TSV rows of
20 Oct. Paired numbers are my recomputation from `per_seed.csv` (300 panel seeds, 95% CI).

## 1. The "never converged, lr-limited" claim

The weights did not converge here either. Every seed started at 3.0 / 3.0 and ended at 7.8 to 8.1
(`menu_w_low` at 5M: 7.89 / 7.79 / 8.06 / 7.95 / 7.83), on a drift that hardly depends on the seed
(4.40 to 4.48 at 1M). run07 drifted the same way from 0.5 (1.84 / 3.49 / 6.32); arm A at lr 1e-4
drifts a third as fast (run09_s1: 2.25 at 3.7M). The pace is set by the learning rate, as the audit said.

The consequence was wrong. At 5M arm B's menu is sharper than run07's ever was (7.9 vs 6.3) and play
is the same: plain 8.02 / 7.89 / 7.43 / 7.83 / 7.73 vs run07 7.87 / 7.63 / 7.77 (paired +0.15 /
+0.26 / -0.34 / -0.04 / +0.10, CIs about 0.42); with shop C 11.49 to 11.60 vs 11.21 / 11.74 / 11.38.
Greedy play takes the largest logit; once the menu term dominates, a larger weight changes nothing.
Beyond about 6 the weight is scale, not skill.

"Faster to 2M, same at 5M" holds, with a correction: against run07's 2M checkpoints arm B leads on
three of five pairs (+0.90 / +0.32 / +0.78 / +0.52 / -0.32, CIs 0.38 to 0.45), not four, and is
still behind run07's finals at 2M (-0.36 / +0.11 / -0.27 / -0.73 / -0.54). A sharp menu buys about
half a blind of head start; the gain from 2M to 5M is the MLP's. The menu was an early bottleneck,
not the ceiling. run07, run08 and arm B all land at 11.2 to 11.7 with C, and the lookahead is 1.49
to 1.60 above every arm B model (CIs 0.45 to 0.48), the gap it had over run07.

## 2. Suspicious or under-checked

- **The mixed signs are run07's noise.** The five arm B models sit within 0.11 blinds of each other
  under C; each is +0.28 to +0.39 against run07_s1, -0.14 to -0.25 against s2, +0.11 to +0.22
  against s3. The verdict stands (pooled about +0.1); the write-up should say the sign comes from
  the partner.
- **Secondary readouts still open:** sampled plain rows (readout 2; no `run09m` sampled row in
  `eval_summary.csv`, and the audit asked for sampled play as co-primary), board-matched hand play
  on the 893 fatal blinds (readout 3, the mechanism check), failure bands (4), 2M + C (6).
- **Wins belong to the shop.** Every arm B model and run07_s2 / s3 win the same two panel seeds
  (100079, 100279); the lookahead wins 100079 and 100230. Do not read win rate.
- **Ante bands match run07 within a point** (Ante 5 or later: 48.7% vs 48.3%).
- **Own-shop habits are arbitrary per seed:** dollars at entry 7.9 (s4) to 20.5 (s5), interest per
  round 0.10 to 1.46, same blinds. Audit item 8 (the economy is invisible at gamma 0.99) in data form.
- Gates, dead ends, truncations, entropy, KL and clip are in run07's band. Seed 3's restart is the
  lowest plain row (7.43) but inside CI.

## 3. Arm A at lr 1e-4

It confounds width with learning rate, and arm B shows which half bites: the menu. run09_s1's weight
will end near 3, where run07 stood at 1.7M; training blinds 5.63 at 3.76M vs run07 6.0 to 6.5 and
arm B 6.2 to 6.5. Arm B puts the cost of a menu that far behind at about half a blind, so a null at
5M says nothing about width, as amendment 1's caveat predicted.

Options, each a dated amendment before seed 2 starts; the owner decides:
- (a) Let seed 1 finish (about 40 minutes), record its rows, stop seeds 2 to 5, start run10.
  Reclaims about 10 hours.
- (b) Seeds 2 to 5 also get `--menu-init 6`, compared against arm B by K (same seeds, same init).
  Removes the menu confound; lr stays the one difference from run07.
- (c) Continue unchanged: ten hours for a result already declared uninterpretable.

My pick: (a), with (b) queued after run10 if the box is idle.

## 4. run10 and the teacher route

Arm B strengthens run10's premise: the play menu is saturated, so the next gain must come from a
decision the menu does not score, and discards are the measured gap (entry 27: 31% vs 59% of fatal
blinds cleared). Read run10's discard weights first; near zero means "not used".

The teacher route stays the direct one: the lookahead's +1.5 lead under C holds on eight paired
comparisons. Two cautions for its pre-registration: label cost (3 s per decision alone, 6.5 s with
C; 50k to 100k decisions is 5 to 10 hours on 8 workers), and labels must be indices on the 640-slot
table, since the 500-slot table resamples past 500 (audit item 1).

## 5. Recommended order

1. Finish arm A seed 1; owner picks (a) or (b). If its plain row matches run07 with a weight near
   3, width helps and the seeds are worth it; otherwise confounded, stop.
2. Close arm B's open readouts, board-matched first. Prediction: no gain on fatal blinds. A gain
   there with flat +C would put the loss in boss or economy states.
3. run10 as frozen. Discard weights near zero or no +C gain: go to 4. A gain: per-slot features for
   consumables next.
4. Pre-register behaviour cloning of the lookahead on the 640 table, then PPO fine-tuning, judged
   against lookahead + C (13.09) and run07 + C. A student stuck at 11.5 means the head cannot express
   the teacher's choice, and the per-slot action head (audit item 6) returns.
5. Later: gamma or per-ante returns for the economy, which arm B's shop readouts show is unlearned.
