# run10 pre-registration (FROZEN before launch, 20 Oct 2026)

Campaign log: `notes/decisions/run09_campaign.tsv` (sha256 and commit in its launch row). Any later
change is a dated amendment in that TSV, never an edit of this file. run10 trains after run09's ten
seeds, from the same launcher chain; its rule does not depend on run09's result.

## Question and hypothesis
The measured gap in hand play is discards: at the blinds the networks die on, a never-discard greedy
player clears 25%, the networks 31%, the lookahead player 59% (entry 27). The scored menu gave PlayHand
slots a per-slot value and a logit bias, and that was the project's largest gain (entry 20); Discard
slots have no such feature, so each of the 218 discard logits learns only when sampled, through the
64-unit bottleneck (audit item 6, advisor review). run10 gives Discard slots the same treatment.

**Hypothesis:** run10 + C beats run07 + C per panel seed, through better discards.

## Recipe (run07's, with the discard menu; two expected no-ops ride along)
run07 (entry 22): MaskablePPO, honest-menu observation and logit-bias head, RunWrapper reward with note 8,
n_envs 8, n_steps 512, batch 1024, lr 3e-4, ent_coef 0.01, gamma 0.99, max_steps 600, own shop in
training, from scratch, 5,000,000 steps, run07's network (64 / 64, Tanh), jackdaw ca0c061, SubprocVecEnv,
one torch thread, on the Linux box. Training seeds 1 to 5.
- **The change: `--discard-menu` (scripts/discard_menu.py).** At a hand-play decision with a discard left
  and no structural play that clears, each keep-set the lookahead player considers (best play's cards,
  all paired cards, 4-card straight and flush draws, three highest cards) gets a depth-one Monte Carlo
  value: 6 draws of the discarded count from the unseen deck's composition (never its order; a generator
  seeded by the visible state), each drawn hand scored by the honest scorer (jokers, lower bound of random
  effects). Two channels on the Discard slot of that keep-set's complement: share of draws that clear
  (0..1) and mean best score / chips needed (0..3). Zero elsewhere, zero when a play clears, zero with a
  face-down card in hand. Two new head weights, starting at 0 (the play weights start at 0.5 / 0.5 / 0 as
  run07). Measured on the prototype (scripts/proto_discard_feature.py, 166 states from run07_s1's games,
  6 draws): the feature's best keep-set is the lookahead's (8 draws, depth 2) on 45%; cheaper variants
  (jokerless scaled 38%, exact completion odds 34%) were rejected. Cost: a smoke under the panel's load
  ran at 75 steps/s against 271 for run07's recipe, a 3.6× slowdown, so about 360 steps/s alone.
- **Riding along, pre-registered as expected no-ops on blinds:** `--actions 640` (audit item 1: jackdaw
  subsampled the table at random past 500 slots on 0.24% of run07's steps; menus and the policy head are
  640 wide) and `--seed-in-prefix` (audit item 9: seed K's workers deal `TRAIN<K>x<worker>_<episode>`,
  so the five seeds see different games; the across-seed spread then includes deal variance, which the
  earlier recipes' spreads do not). Neither changes the panel (seed prefix EVAL, offset 100000).
- Command (per seed K, one after the other, `scripts/run10_launch.sh` after run09's launcher ends):
  `.balatro/bin/python scripts/train_ppo_baseline.py --timesteps 5000000 --n-envs 8 --seed K --discard-menu --discard-draws 6 --actions 640 --seed-in-prefix --subproc --torch-threads 1 --run-name run10_sK`

## Primary result and verdict rule
Per panel seed (300, offset 100000, greedy), blinds beaten by run10_sK + shop C minus the recorded
run07_sJ + shop C, J = ((K − 1) mod 3) + 1, mean with 95% CI. **IMPROVES** if all five CIs are above
zero, **WORSE** if all five below, otherwise **no measured difference**. No other reading, no seed
dropped. `scripts/scripted_shop.py --run run10 --arms A C --versus run07 --record`.

## Secondary readouts (reported, not gating)
1. **Mechanism:** the hand-play diagnostic's discard metrics on 50 panel seeds (discards per blind,
   discarded while holding a clearing hand, played with no clearing hand and discards to spare) and
   the best-combo rate, against run07's (entry 22: 2 / 3 / 2% bad discards). Direction: fewer plays made
   when a discard was the better option; bad discards stay near zero.
2. Board-matched hand play on run07 + C's 893 fatal blinds (greedy and sampled ×8), paired per blind.
3. The failure-analysis bands and the lookahead + C bar from step 0 (`runs/step0_lookahead_shopC`).
4. Against run09's arms (A and B) per panel seed, same pairing by K: which of the three changes helped.
5. Menu weights (five, from `data/training_curves.csv`): the discard weights are the first thing to read;
   if they stay near zero the feature was ignored and the result is read as "not used", not "no effect".
6. Plain rows, greedy and sampled; the 2M checkpoint + C.
7. Table overflow: with 640 slots the base env never subsamples on the panel (a count in the run's games).
8. **Gates:** 0 unexplained score mismatches on the panel; arm A reproduces the plain rows.

## Monitoring and stop rules
As run09's (blinds below 3.0 at 1M; approx_kl sustained above 0.02 or clip fraction above 0.15 in the
first 500k; entropy toward 0 before 1M; dead ends or truncations rising) plus: `time/steps_per_second_window`
under 150 for an hour on an idle box → investigate the feature's cost before continuing.

## Expected cost
About 3.9 hours per seed alone (5M at about 360 steps/s), five seeds one after the other: about 20 hours,
starting when run09's launcher has finished. The first seed's hour gives the real rate.

## After training
Plain rows (`reevaluate.py`, run10 rows are registered), the +C panel with `--versus run07 --record`,
the diagnostic, the board-matched readout, data rows, the results page, the notebook entry, the README.
