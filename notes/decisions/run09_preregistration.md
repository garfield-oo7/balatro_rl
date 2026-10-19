# run09 pre-registration (FROZEN before launch, 20 Oct 2026)

Campaign log: `notes/decisions/run09_campaign.tsv` (sha256 and commit of this file in its launch row).
Any later change is a dated amendment in that TSV, never an edit of this file.

## Question and hypotheses
The training-process audit (item 6) found the policy's hand play is almost entirely the scored-menu
bias: the 2,175-number observation passes through a 64-and-64-unit Tanh MLP into 500 logits, and the
learned menu weights of run07 are 6.3 and 6.2 at 5M. The advisor review added that those weights never
converged (w_low 1.83 / 3.48 / 6.32 at 1M / 2M / 5M, rising almost linearly, every seed): a scalar
under Adam moves at most about the learning rate per update, so the policy's sharpness is
learning-rate-limited. Two cheap arms test the two readings:

- **Arm A, run09 (width):** can a wider, ReLU network learn more hand play than the menu bias alone?
- **Arm B, run09m (menu init):** if the menu head starts where run07 ended (sum 6), what does the
  same small MLP learn once the menu is already sharp?

**Hypothesis A:** run09 + C beats run07 + C per panel seed. **Hypothesis B:** run09m + C beats
run07 + C per panel seed. Both are stated as improvements; the rule below decides.

## Recipe (run07's, with one change per arm)
run07 (entry 22): MaskablePPO, honest-menu observation and logit-bias head, RunWrapper reward
(+1 blind, +1 ante, +10 win, −1 loss, −0.02 per step), n_envs 8, n_steps 512, batch 1024, lr 3e-4,
ent_coef 0.01, gamma 0.99, max_steps 600, the agent's own shop in training, from scratch, 5,000,000
steps, jackdaw ca0c061. Training seeds 1 to 5 per arm (audit item 12).
- **Arm A (run09_sK):** `--net-arch 256 256 --activation relu`; menu head unchanged (starts 0.5 / 0.5 / 0).
- **Arm B (run09m_sK):** run07's network (64 / 64, Tanh) with `--menu-init 6` (3 / 3 / 0 at the start).
- Not the one change, stated now: wrapper note 8 (a step-cap truncation is rewarded 0, not −1; no
  recorded game of run07 reached the cap, so an expected no-op), SubprocVecEnv with one torch thread
  on the Linux box (run07: DummyVecEnv, default threads, on the Mac; same initialisation by seed,
  a different floating-point order, audit item 5), the enumeration cache (bit-identical, entry 29).
  Every run writes `manifest.json`.
- Commands, seeds one after the other on the Linux box (`scripts/run09_launch.sh`):
  `.balatro/bin/python scripts/train_ppo_baseline.py --timesteps 5000000 --n-envs 8 --seed K --honest-menu --subproc --torch-threads 1 --net-arch 256 256 --activation relu --run-name run09_sK`
  `.balatro/bin/python scripts/train_ppo_baseline.py --timesteps 5000000 --n-envs 8 --seed K --honest-menu --subproc --torch-threads 1 --menu-init 6 --run-name run09m_sK`

## Primary result and verdict rule (per arm, read separately)
Per panel seed (300 seeds, offset 100000, greedy), blinds beaten by <arm>_sK + shop C minus the
recorded run07_sJ + shop C with J = ((K − 1) mod 3) + 1 (seeds 4 and 5 pair with run07_s1 and s2;
`scripted_shop.pair_seed`), mean with 95% CI (1.96 sd / sqrt 300). Both sides go through
`scripted_shop.play_seed` with `ShopController("C")`.
**IMPROVES** if all five CIs are above zero; **WORSE** if all five are below; otherwise **no measured
difference**. No other reading, no seed dropped. `scripts/scripted_shop.py --run run09 --arms A C --versus run07 --record`.

## Secondary readouts (reported, not gating)
1. Arm B against arm A, per panel seed, same rule (which reading of the audit holds).
2. Plain rows (own shop), greedy and sampled (`reevaluate.py`), against run07's 7.87 / 7.63 / 7.77.
3. Board-matched hand play on run07 + C's 893 recorded fatal blinds (`board_matched.py --fatal run07`),
   greedy and sampled ×8, paired per blind: the mechanism readout (entry 27's 2b). Direction: up.
4. Failure analysis bands for the new arms' own +C games (`failure_analysis.py --run run09`).
5. Menu weights at 1M / 2M / 5M (run07: 1.84 / 3.49 / 6.32) and the per-phase action shares, from
   `data/training_curves.csv` (exported with the new scalars).
6. The 2M checkpoint + C against run07 (final) + C, same pairing.
7. Sampled play with shop C would be the co-primary the audit asks for (item 13); `play_seed` is
   greedy-only today, so this panel reports greedy with C and both modes without. Named here so that
   adding it later is not a change of rule.
8. **Gate:** 0 unexplained score mismatches on the panel (as entry 22).
9. **Gate:** arm A (no shop control) reproduces each model's recorded plain rows.

## Monitoring and stop rules during training (run07's curves, data/training_curves.csv)
- `balatro/mean_rounds_beaten` (honest blinds; run07 at 1M: 3.9 to 4.4, at 2M: 5.2 to 6.0): below
  3.0 at 1M → stop and diagnose.
- `train/approx_kl` sustained above 0.02, or `train/clip_fraction` above 0.15, in the first 500k
  steps (run07: at most 0.011 and 0.096 at 0.25M) → stop and diagnose: a wider ReLU net can override
  the menu bias early, and the critic can overfit the 10 epochs.
- `train/entropy_loss` toward 0 before 1M → premature collapse, stop and diagnose.
- `balatro/dead_ends` or `balatro/truncations` rising over a 250k window → diagnose (loophole check).
- `time/steps_per_second_window` under 600 for an hour with the box otherwise idle → investigate.
- Crash: resume from the last 50k checkpoint with `--resume`, logged as a dated amendment.

## Expected cost
About an hour per seed alone on the Linux box (1,300 steps/s for run07's recipe after entry 29; arm A
a few per cent slower), ten seeds one after the other: 10 to 12 hours, starting when the step 0 panel
has finished (a training run beside a panel halves both, entry 28; a smoke with the panel running
measured 188 steps/s).

## After training
Plain rows for all ten models (`reevaluate.py --agents ...`), the +C panel with `--versus run07
--record`, the board-matched readout, the failure analysis, data rows, the results page, the
notebook entry, the README row, per AGENTS.md.
