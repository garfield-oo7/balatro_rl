# Advisor note: run09 arm A seed 1 (256x256 ReLU, lr 1e-4), read 21 Oct 2026

Evidence: `data/jackdaw_ca0c061/eval_summary.csv` and `per_seed.csv` (paired numbers recomputed, 300 panel
seeds, 95% CI), `logs/shop_panel_run09_s1.log`, `logs/shop_panel_run09m_2M.log`, `logs/run09_s1.log`,
`data/training_curves.csv`, `logs/run10_s1.log`, `logs/proto_discard_feature_d6.log`. One seed: a readout,
and the `WORSE (1 seeds)` the script prints is not a verdict under amendment 2.

## 1. What seed 1 says about width: nothing yet

run09_s1 is behind run07 everywhere: plain 7.23 against 7.87 / 7.63 / 7.77 (paired -0.64 / -0.39 / -0.54,
CIs 0.43); with shop C 10.42, -0.79 against run07_s1 + C and -1.32 / -0.96 against s2 / s3 (not a partner
effect); -1.10 against run09m_s1 + C.

The simplest reading is "run07, three times slower", and every curve agrees: its final equals run07's 2M
checkpoints (+0.62 / -0.18 / +0.51, CIs 0.44); menu weight `w_low` 2.86 at 5M (log), where run07 stood near
1.6M (1.84 at 1M, 3.49 at 2M); training blinds 5.47 at the end, run07's level at 2M (5.2 to 5.9); still
climbing, +1.67 +/- 0.41 from its 2M checkpoint (run07: +1.26 / +0.22 / +1.04).

One detail argues against "width helps once the menu catches up": at a third of the learning rate the wide
net moved the policy more per update than run07 (approx_kl 0.010 to 0.013 against 0.008 to 0.010; clip
0.08 to 0.10 against 0.05 to 0.07), yet blinds tracked the menu weight. Weak, one seed, confounded.

Arm B's 2M + C rows add one fact: at 2M arm B already plays at run07's final level under C (11.12 to
11.36; +0.13 / -0.61 / -0.26 / +0.05 / -0.38, no measured difference), and its last 3M bought only +0.13 to
+0.48 under C. With the shop fixed this architecture tops out near 11.5 by 2M; the ceiling is a decision the
menu does not score, run10's premise.

## 2. Under-checked

- `data/training_curves.csv` for run09_s1 stops at step 3,678,208; re-export it. run07 has no `menu_w_*`
  rows there; cite the source of 1.84 / 3.49 / 6.32.
- The recorded run07 + C rows carry entry 24's thresholds; the new rows add `econ_discount 0.5`. Checked:
  `scripted_shop.py` line 477 applies it only when `stage == 2`, and C is stage 1. Same shop; write it down.
- run10's rate fell from 171 to 183 steps/s at 12k to 70 to 85 at 275k beside the same five workers: the
  feature fires only where no play clears, so its cost rises as the policy reaches harder blinds. An alone
  number at 300k is an upper bound.
- run10 at 295k: discard weights 0.20 and 0.22 from 0, blinds 2.1 to 2.5 (run07 at 250k: 2.0 to 2.4). Used.

## 3. run10 throughput

A firing decision costs 142 ms mean under load (prototype log); a run07-recipe step on one worker about
11 ms (arm B's 640 to 760 fps). The pre-registered 360 divided 1,300 by 3.6, but this box never ran run07's
recipe above 760 with the learner; 190 was the honest estimate.

The limiter is lockstep: SubprocVecEnv steps all eight workers and waits for the slowest. If a fraction f
of steps fires, one of eight fires with chance 1 - (1 - f)^8: 57% at f = 0.1, so a sync step costs about
0.011 + 0.57 x 0.14 = 0.09 s for eight steps, 90 steps/s; 135 at f = 0.05. That matches the 85 to 103
observed. Alone I expect 110 to 140 at 300k, lower later: 12 to 14 h per seed.

Keeps the recipe:
- (a) Linux runs run10 alone; every panel and readout moves to the MacBook. 50 to 70 h.
- (b) Both machines. Lockstep is per run, so two runs side by side double throughput: Linux seeds 1 and 4,
  the Mac seeds 2 and 3 together (16 workers on 15 cores), then 5. About 30 to 35 h. A dated amendment
  for the machine; run09's pre-registration already classed it as floating-point order only.
- (c) A bit-identical speed-up of `compute_discard_menu`, proven equal on the 183 prototype states before
  it touches a run: profile first; likely wins are the honest view copy and the kept-cards combos re-scored
  on every draw (safe only when no joker reads the held cards). Entry 29 is the precedent.

Needs an amendment: fewer draws (a different, noisier feature; the prototype rejected cheaper ones at 38%
agreement); n_envs 16 (changes the rollout); 3 seeds (all three CIs; an acceptable fallback).

My pick: (a) now, (b) once the Mac is synced, (c) built on the Mac and deployed from the next seed to start.
Amend seeds only if the alone rate is under 80.

## 4. Next steps, in order

1. Finish the one-hour alone measurement, log it against the 150 rule. Expect 110 to 140. Under 80: open
   the 3-seed amendment with the owner.
2. run10 continues on Linux with nothing beside it. Hypothesis: run10 + C beats run07 + C per seed through
   discards; read the discard weights first. Flat weights read as "not used" and the teacher route moves up.
3. Write arm A seed 1 up as "lr 1e-4 ran run07's curve at a third of the pace; width untested".
4. Close arm B's open readouts (board-matched, bands, sampled rows) on the Mac. Prediction: no gain.
5. Width-only arm (256x256 ReLU, lr 1e-4, menu init 6, against arm B by K): queue it after run10's first
   seed is read; if run10's weights moved and seed 1 matches run07, build it on run10's recipe instead.
   Equal to its partner means width is not the lever; the per-slot head or the teacher comes next.
6. After run10's verdict, pre-register behaviour cloning of the lookahead on the 640 table.
