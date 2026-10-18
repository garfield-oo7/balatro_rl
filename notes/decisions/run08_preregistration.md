# run08 pre-registration (DRAFT, awaiting the owner's approval; nothing launched)

Written 18 Oct 2026, before any run08 training. Once approved, this text is frozen and logged in
`notes/decisions/run08_shop_in_loop.tsv`; any later change is a dated amendment, never an edit.

## Question and hypothesis
The failure analysis of run07 + scripted shop C (data/jackdaw_ca0c061/failure_analysis/) found that
65% of the blinds the runs died on could be cleared by another hand player on the same deck order.
run07 learned hand play while running its own weak shop, so it rarely saw the strong boards shop C
gives it (Ante 5+ in 9% of its own runs, 48% with shop C).

**Hypothesis:** training the same recipe with shop C making every shop decision during training
improves hand play on those boards, so run08 + C beats run07 + C on the panel.

## Recipe (one change from run07)
- Same as run07 (notebook entry 22; `site/lab_notebook.html`): MaskablePPO, honest-menu observation
  and logit-bias head, reward table (RunWrapper defaults), n_envs 8, n_steps 512, batch 1024,
  lr 3e-4, ent_coef 0.01, gamma 0.99, max_steps 600, from scratch, training seeds 1, 2, 3
  (same network initialisation and first episodes as run07_s1–s3), 5,000,000 agent steps each.
- **The one change:** `--shop C`. Shop C (scripts/scripted_shop.py, ARM_THRESHOLDS["C"] = buy bar
  0.01, swap margin 0.3; 32 sampled hands; pinned by tests/test_hand_pool.py) acts in the `shop` and
  `pack_opening` phases; the agent keeps blind selection, hand play and cash-out, the phases it
  keeps at evaluation.
- Infrastructure that changes no decision: SubprocVecEnv (checked: identical weights to
  DummyVecEnv after one update, same seed); `--shop-pool 4` (hand_pool.py; bit-identical shop
  decisions, tests/test_hand_pool.py incl. recorded panel games); `--torch-threads 1`.
- Command (per seed K, all three concurrently, in the background with logs):
  `.balatro/bin/python scripts/train_ppo_baseline.py --timesteps 5000000 --n-envs 8 --seed K --honest-menu --subproc --shop C --shop-pool 4 --torch-threads 1 --run-name run08_sK`
- Budget accounting: `--timesteps` counts agent decisions only. run07's 5M included its own shop
  decisions (about a third of its panel actions), so run08 gets more hand-play practice per 5M;
  the 3,350,000-step checkpoint is read as a secondary "equal practice" readout (a lower bound on
  the parity point; see run08_plan.md §4).

## Primary result and verdict rule
For K = 1, 2, 3: per panel seed (300 seeds, offset 100000, greedy), blinds beaten by
run08_sK + shop C minus run07_sK + shop C (recorded rows in data/jackdaw_ca0c061/per_seed.csv:
means 11.21 / 11.74 / 11.38), mean with 95% CI (1.96 sd / sqrt 300). Both sides go through
`scripted_shop.play_seed` with `ShopController("C")`.
- **IMPROVES** if all three CIs are above zero; **WORSE** if all three are below zero; otherwise
  **no measured difference**. No other reading, no seed dropped.

## Secondary readouts (direction stated now; reported, not gating unless marked)
1. Ante 5+ share over 900 games (baseline 48%).
2. failure_analysis.py on run08 + C, per ante band (A1–3 / A4 / A5 / A6+; baseline in-reach
   82–95% / 67% / 54% / 55%) plus an ante-reweighted pooled figure: the hypothesis predicts
   in-reach down by at least 5 points in the A4 and A5 bands.
3. Best-combo rate in the fatal blind (baseline 38%), by ante band.
4. Death rate per encounter at The Serpent (76%) and The Plant (54%).
5. run08_sK with its own (untrained) shop: expected poor by construction; reported only.
6. Checkpoints at 2M and 3.35M, paired the same way.
7. **Gate:** the honest score check on the panel shows 0 unexplained mismatches (as entry 22).
8. **Gate:** arm A reproduces run08's recorded plain rows (harness check).

Reading: IMPROVES with in-reach down in A4/A5 → training on strong boards improved hand play.
IMPROVES without it → the gain came from elsewhere (skips, sells, longer runs); inspect before
crediting hand play. No measured difference → 5M steps on shop C's boards did not move hand
play; next candidates are a hand-play teacher or more budget, not more shop work.

## Monitoring and stop rules during training (from run07's curves, data/training_curves.csv)
- `balatro/mean_rounds_beaten` in TensorBoard (despite the name, RunWrapper's honest blinds beaten;
  exported as mean_blinds_beaten in data/training_curves.csv; run07 at 0.25M / 1M / 2M / 5M:
  2.0–2.4 / 4.2–4.7 / 5.2–6.0 / 6.5–6.9). run08 below run07's range at 1M → stop and diagnose.
- `train/entropy_loss` (run07: −0.85 to −1.3 early, −0.91 to −0.98 at 5M): a fall toward 0 before
  1M → premature collapse, stop and diagnose.
- `train/explained_variance` (run07: 0.39–0.43 at 0.25M rising to 0.66–0.70): under 0.3 after 1M
  → critic problem, diagnose.
- `train/approx_kl` (run07: 0.003–0.011): sustained above 0.05 → instability, diagnose.
- Loopholes: skip share = `run/skips` ÷ `run/blind_choices` (per-episode means; untrained smoke
  0.17 skips per episode; run07 + C warm smoke 0 of 11.6): above 10% after 1M → stop and look.
  `run/sells` (joker/consumable sells by the agent per episode; run07 + C warm smoke 0.15): above
  1 per episode after 1M → the agent undoing the shop's buys, investigate. Any `shop/fallbacks` or `balatro/dead_ends` → stop
  at the first few (controller or mask bug).
- Throughput: a sustained fall below 40 agent steps/s per run → investigate.

## Expected cost
- Measured in this stack (warm smoke: run07_s1's weights continued for 11k steps with shop C in the
  loop, pool 4, one run alone): **127 agent steps/s** at the trained visit rate (10.6 shop visits
  per episode). Memory per run 3.8 GB (32 helpers at 52 MB after making SB3/torch imports lazy in
  the training script; they were 225 MB each before, 21 GB for three runs), so three runs ≈ 11–12 GB.
- Three runs concurrent: not measured in this stack (a three-way background launch for the
  measurement was blocked by a permission check). The speedup study's lockstep benchmark measured
  76 agent steps/s per run with three concurrent, so **at most about 18–19 h** for all three;
  less in practice, because early episodes rarely reach a shop (the untrained smoke ran at
  1,650 steps/s). The first hour of the real runs gives the number.

## Before launch
- `review-diff` of the run08 infrastructure commit (AGENTS.md: after a wrapper change); the
  advisor reviewed the wrapper and pool design, which is not the same as that pass.

## After training (tooling to build during the training window)
`scripted_shop.MODELS`, `failure_analysis.py` and `reevaluate.ROWS` are hard-coded to run07; they
need a run08 model list (and `--record` rows run08_sK+shopC) before the panel can run.

Panel evaluation of run08_sK + C, run08_sK with its own shop, the checkpoints, the failure
analysis, the data rows, a notebook entry, the results page and the README, per AGENTS.md.
