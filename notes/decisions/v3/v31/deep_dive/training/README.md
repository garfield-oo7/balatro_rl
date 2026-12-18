# v3.1 deep dive: training dynamics

Date: 16 Dec 2026. Scope: why v3.1 learned more slowly than Ablation A2 under the same recipe, seen through the
training process (update sizes, where updates land, how the network responds to them). Game behaviour and the code
audit are covered by the sibling folders `../behaviour/` and `../code/`.

Labels: **(measured)** means a script in this folder computed it from the logs or checkpoints. **(inferred)** means it
follows from measured numbers but was not tested directly. **(guess)** means it is not tested. No training and no
evaluation panel ran for this work.

All numbers below are 3-copy means unless a cell shows s1/s2/s3. Every table is rendered from `data/` by `report.py`
into `tables.md`, which has the full versions.

## Terms used here

- **Update**: one PPO training step. It collects 8,192 decisions (8 games in parallel x 1,024 steps), then adjusts the
  network for 5 passes over them. One million steps is about 122 updates.
- **KL** (Kullback-Leibler divergence): how far one update moved the policy's choice probabilities. 0 means no change.
  **approx_kl** is SB3's logged estimate of it. **Exact KL** is the same quantity computed over all legal actions.
- **Clip fraction**: the share of decisions where the new probability of the taken action moved more than 20% from
  the old one. PPO stops pushing on those decisions, so a high clip fraction means updates are pressing against PPO's
  brake.
- **Phase**: the kind of decision: hand play (play or discard), shop, pack (choosing a card from an opened booster),
  blind select (play or skip a blind).
- **Latent**: the 256 numbers (A2: 128) that the network's shared middle part (the **trunk**) computes for a decision.
  Every output head reads it. In v3.1 the trunk is fed by the entity encoders (one small network per card, joker,
  consumable and shop item, then pooled).
- **Head**: the part that turns the latent into scores for one kind of action. v3.1 has a hand head (scores each play
  or discard from its cards), a shop head (scores each shop or pack row), and `action_net` (everything else).
- **tanh saturation**: a tanh unit outputs between -1 and +1. When its input is large it sits at -1 or +1 and stops
  passing gradient. A head with most units saturated behaves like a set of on/off switches.

## The answer in plain language

1. **v3.1's updates move its policy about 3 times as far as A2's, from about 1M steps to the end.** approx_kl rises
   to 0.034 at 10-15M while A2's falls to 0.011. The clip fraction is 0.14-0.15 against 0.07-0.08. (measured)
2. **The parameter steps themselves are the same size.** Both runs use the same Adam optimiser and learning rate, and
   the actor's parameters move by the same amount per update (0.53 against 0.51 at 10M). What differs is how much the
   policy's output moves per unit of parameter movement: 3 times as much in v3.1 from 10M on. (measured)
3. **The sensitivity sits in v3.1's shared latent and the heads that read it.** v3.1's latent grows from a norm of
   about 30 at 1M to 96 at 20M (hand decisions); A2's stays at 17-19. From 10M on, a random nudge of 1% to the latent
   moves v3.1's policy 6 to 19 times as much as A2's (hand 6-11, shop 8-13). v3.1's hand and shop heads read the latent
   through a tanh layer, and 84-92% of those units are saturated from 10M on (A2: 41-57% in its hand head, 69-81% in
   its shop head). (measured) Which of these makes the heads sensitive is not settled. A saturated tanh unit passes
   less change, not more, so saturation alone does not explain it. The candidates are the latent's size and the
   growing weights that project it into the heads (`hand_ctx`, `shop_ctx`). Check 3 under "What would test it" would
   separate them. (inferred)
4. **Most of the extra movement lands in the shop and pack phases, and it comes through the shared trunk.** The shop
   and pack account for 62-71% of the KL gap from 5M on, and almost all of it at 1-2M. Applying only the trunk-and-encoder part of one
   update moves v3.1's shop choices 9 times as much as the same test on A2 at 10M (KL 0.029 against 0.0033).
   (measured)
5. **The extra movement is larger everywhere, but it reverts more only in hand play.** It carries less well to
   decisions the update did not train on (held-out KL is 62-78% of the training-batch KL in v3.1, 85-96% in A2). In
   hand play, v3.1's choices revert more often at the 1M scale (a changed top action returns at the next checkpoint
   24-27% of the time, against 13-19%). In the shop and pack, v3.1 moves about twice as far as A2 at every gap, with
   the same amount of back-and-forth per step. At the 6-update scale, both runs' updates add up like a random walk,
   with no extra cancelling in v3.1. (measured)
6. **The timing fits, but the link between KL and progress is weak.** v3.1's KL passes A2's at about 1.0M. v3.1
   led on ante reached from 1.25M to 2.25M, with its KL already 1.5 times A2's. From about 2.75M v3.1 stalls (ante
   3.3-3.5 from 2M to 6M) while A2 keeps climbing. After 3M, v3.1's ante gain stays at 0.05-0.10 per 1M while its KL
   ranges from 0.014 to 0.034, so the gain does not track the KL closely. (measured: timeline and table; inferred:
   the reading)

The short version: v3.1's network turned the same learning rate into a policy step about 3 times as large, mostly
through the shared trunk and mostly in the shop. Part of that step fits the sampled batch rather than the game, and in
hand play part of it is undone again. That the large step is what slowed the learning is inferred, and the
correlation with progress is weak. No training run tested it; see "What would test it".

## Q1. The whole-run picture

Source: `data/log_1m.csv` (`logs_table.py`). Each value is the mean over the logged updates in the 1M steps that end
at the column's step. Training games are sampled play on training deals, with the last 200 games in each log row, so
they are not the evaluation numbers.

| metric | run | 1M | 2M | 3M | 5M | 10M | 15M | 20M | 25M | 30M |
|---|---|---|---|---|---|---|---|---|---|---|
| approx_kl | v3.1 | 0.0119 | 0.0205 | 0.0239 | 0.0291 | 0.0336 | 0.0339 | 0.0294 | 0.0206 | 0.0087 |
| | A2 | 0.0148 | 0.0133 | 0.0132 | 0.0133 | 0.0117 | 0.0102 | 0.0081 | 0.0055 | 0.0025 |
| clip_fraction | v3.1 | 0.079 | 0.112 | 0.124 | 0.139 | 0.151 | 0.140 | 0.117 | 0.083 | 0.038 |
| | A2 | 0.115 | 0.104 | 0.099 | 0.097 | 0.084 | 0.068 | 0.053 | 0.034 | 0.014 |
| entropy loss | v3.1 | -2.69 | -1.89 | -1.96 | -1.99 | -1.89 | -1.70 | -1.48 | -1.18 | -0.85 |
| | A2 | -2.80 | -2.21 | -2.08 | -1.95 | -1.86 | -1.44 | -1.22 | -0.97 | -0.74 |
| explained variance | v3.1 | 0.49 | 0.75 | 0.77 | 0.77 | 0.77 | 0.79 | 0.80 | 0.83 | 0.85 |
| | A2 | 0.50 | 0.70 | 0.75 | 0.78 | 0.73 | 0.79 | 0.78 | 0.78 | 0.78 |
| value loss | v3.1 | 0.45 | 0.18 | 0.17 | 0.18 | 0.20 | 0.19 | 0.20 | 0.19 | 0.18 |
| | A2 | 0.43 | 0.22 | 0.22 | 0.21 | 0.25 | 0.23 | 0.27 | 0.31 | 0.33 |
| pg loss | v3.1 | -0.011 | -0.018 | -0.021 | -0.025 | -0.026 | -0.024 | -0.022 | -0.017 | -0.011 |
| | A2 | -0.021 | -0.022 | -0.022 | -0.022 | -0.021 | -0.017 | -0.014 | -0.010 | -0.005 |
| training win rate | v3.1 | 0.0000 | 0.0000 | 0.0001 | 0.0001 | 0.0014 | 0.0041 | 0.0072 | 0.0148 | 0.0200 |
| | A2 | 0.0000 | 0.0000 | 0.0002 | 0.0005 | 0.0048 | 0.0243 | 0.0522 | 0.0943 | 0.1205 |
| mean ante reached | v3.1 | 1.96 | 3.16 | 3.33 | 3.43 | 3.71 | 4.02 | 4.37 | 4.85 | 5.19 |
| | A2 | 2.07 | 2.95 | 3.37 | 3.82 | 4.05 | 5.08 | 5.57 | 5.98 | 6.34 |
| blinds beaten | v3.1 | 3.76 | 7.38 | 7.78 | 8.00 | 8.12 | 8.94 | 9.56 | 10.9 | 12.0 |
| | A2 | 4.11 | 6.47 | 6.83 | 7.40 | 7.06 | 10.0 | 11.3 | 12.2 | 12.8 |
| episode length | v3.1 | 41 | 72 | 77 | 80 | 83 | 90 | 94 | 105 | 113 |
| | A2 | 47 | 70 | 75 | 81 | 82 | 107 | 118 | 125 | 129 |
| skip-blind share | v3.1 | 0.011 | 0.006 | 0.008 | 0.009 | 0.018 | 0.019 | 0.024 | 0.025 | 0.023 |
| | A2 | 0.008 | 0.009 | 0.023 | 0.032 | 0.046 | 0.038 | 0.037 | 0.037 | 0.040 |
| reroll share | v3.1 | 0.012 | 0.027 | 0.026 | 0.025 | 0.026 | 0.026 | 0.030 | 0.034 | 0.038 |
| | A2 | 0.009 | 0.022 | 0.026 | 0.033 | 0.035 | 0.045 | 0.048 | 0.059 | 0.069 |
| buy share | v3.1 | 0.038 | 0.054 | 0.050 | 0.050 | 0.049 | 0.049 | 0.049 | 0.050 | 0.051 |
| | A2 | 0.045 | 0.051 | 0.051 | 0.052 | 0.055 | 0.057 | 0.054 | 0.053 | 0.054 |
| sell-joker share | v3.1 | 0.011 | 0.017 | 0.016 | 0.018 | 0.016 | 0.016 | 0.016 | 0.017 | 0.019 |
| | A2 | 0.006 | 0.008 | 0.010 | 0.015 | 0.023 | 0.029 | 0.028 | 0.028 | 0.029 |
| discard share | v3.1 | 0.25 | 0.20 | 0.21 | 0.21 | 0.21 | 0.20 | 0.18 | 0.16 | 0.14 |
| | A2 | 0.27 | 0.24 | 0.22 | 0.20 | 0.18 | 0.14 | 0.13 | 0.11 | 0.09 |

From 3M on, packs opened, pack picks and pack skips are within 15% of each other in the two runs (`tables.md`).
(measured)

**Blinds beaten is not comparable between the runs.** A2 skips 2-5 times as many blinds as v3.1 from 3M on. v3.1 s2
almost never skips (share below 0.0001 from 8M). A skipped blind is not "beaten", so A2 reaches higher antes with
fewer blinds beaten. Ante reached and wins are the fair progress measures here. (measured: skip shares; inferred:
the reading) Why the skip behaviour differs is a game-behaviour question for `../behaviour/`.

### Which signal moves first

On a 250k grid (3-copy means; source: the same logs):

| step | v3.1 approx_kl | A2 approx_kl | v3.1 ante | A2 ante | v3.1 skip share | A2 skip share |
|---|---|---|---|---|---|---|
| 0.5M | 0.0105 | 0.0147 | 1.71 | 2.01 | 0.0005 | 0.0007 |
| 1.0M | 0.0163 | 0.0142 | 2.73 | 2.70 | 0.0009 | 0.0020 |
| 1.5M | 0.0196 | 0.0132 | 3.08 | 2.90 | 0.0078 | 0.0065 |
| 2.0M | 0.0220 | 0.0130 | 3.33 | 3.05 | 0.0081 | 0.0169 |
| 2.5M | 0.0234 | 0.0129 | 3.37 | 3.38 | 0.0071 | 0.0205 |
| 3.0M | 0.0247 | 0.0134 | 3.33 | 3.44 | 0.0082 | 0.0251 |
| 4.0M | 0.0281 | 0.0132 | 3.47 | 3.74 | 0.0074 | 0.0282 |
| 5.0M | 0.0289 | 0.0133 | 3.48 | 3.81 | 0.0095 | 0.0341 |
| 6.0M | 0.0303 | 0.0127 | 3.52 | 3.92 | 0.0107 | 0.0380 |

- The update size moves first. v3.1's approx_kl passes A2's at about 1.0M and keeps rising. The clip fraction passes
  at about 1.25M. (measured)
- v3.1 is ahead on ante reached from 1.25M to 2.25M (3.33 against 3.05 at 2M), with its KL already 1.5 times A2's.
  So the early lead was real progress, not only an effect of skipping. (measured)
- The ante curves cross at about 2.5M. From 2M to 6M v3.1 stays at 3.3-3.5 while A2 climbs to 3.9. In the same window
  A2's skip share rises from 0.017 to 0.038 and v3.1's stays near 0.008. (measured)
- With the strict test in `data/separation.csv` (the 3 copies of each run do not overlap for 3 bins in a row), the
  order is: approx_kl and clip fraction at 2M, value loss at 3M, ante reached at 4M, training win rate at 12M.
  (measured)
- The critic is not the weak part. v3.1's explained variance is equal or higher from 2M on, and its value loss is
  lower. (measured) Its value loss stays low partly because its games are shorter and end earlier. (inferred)

### Progress against update size

| window | v3.1 ante gain per 1M | v3.1 approx_kl | A2 ante gain per 1M | A2 approx_kl |
|---|---|---|---|---|
| 1-3M | 0.69 | 0.022 | 0.65 | 0.013 |
| 3-6M | 0.05 | 0.029 | 0.17 | 0.013 |
| 6-10M | 0.06 | 0.033 | 0.05 | 0.012 |
| 10-15M | 0.06 | 0.034 | 0.21 | 0.011 |
| 15-20M | 0.07 | 0.032 | 0.10 | 0.009 |
| 20-25M | 0.10 | 0.025 | 0.08 | 0.007 |
| 25-30M | 0.07 | 0.014 | 0.07 | 0.004 |

After 3M, v3.1's gain stays between 0.05 and 0.10 per 1M while its KL ranges from 0.014 to 0.034. Its lowest-KL
window (25-30M) gains no more than its highest-KL windows. So v3.1's progress does not track its KL closely. A2 makes
its two large gains (3-6M, 10-15M) in windows where v3.1 barely moves. The learning rate and the entropy bonus both
fall on the same linear schedule, so these windows differ in more than KL. (measured: table; inferred: the reading,
a weak correlation)

## Q2. Where the large updates land

Method: `update_probe.py` reloads a checkpoint with its resume bundle and replays the exact update the run made next.
The same games are replayed on the same training deals, with the same minibatch order. All 66 replays (48 in
`data/updates/`, 18 in `data/module_kl/`) reproduce the logged approx_kl to within 7e-9 (`data/replay_check.csv`).
(measured)

Exact KL per decision, by phase:

| step | run | approx_kl | clip | exact KL | hand | shop | pack | blind select |
|---|---|---|---|---|---|---|---|---|
| 1M | v3.1 | 0.0175 | 0.103 | 0.0159 | 0.0130 | 0.0277 | 0.0375 | 0.0057 |
| | A2 | 0.0136 | 0.109 | 0.0108 | 0.0152 | 0.0104 | 0.0109 | 0.0015 |
| 2M | v3.1 | 0.0230 | 0.118 | 0.0193 | 0.0136 | 0.0368 | 0.0413 | 0.0073 |
| | A2 | 0.0123 | 0.097 | 0.0097 | 0.0130 | 0.0101 | 0.0115 | 0.0020 |
| 5M | v3.1 | 0.0267 | 0.138 | 0.0235 | 0.0219 | 0.0415 | 0.0409 | 0.0038 |
| | A2 | 0.0139 | 0.101 | 0.0107 | 0.0129 | 0.0134 | 0.0151 | 0.0032 |
| 10M | v3.1 | 0.0339 | 0.154 | 0.0289 | 0.0248 | 0.0510 | 0.0565 | 0.0069 |
| | A2 | 0.0113 | 0.081 | 0.0086 | 0.0101 | 0.0100 | 0.0147 | 0.0038 |
| 15M | v3.1 | 0.0328 | 0.143 | 0.0279 | 0.0258 | 0.0503 | 0.0362 | 0.0055 |
| | A2 | 0.0094 | 0.062 | 0.0080 | 0.0096 | 0.0106 | 0.0107 | 0.0014 |
| 20M | v3.1 | 0.0314 | 0.116 | 0.0248 | 0.0203 | 0.0476 | 0.0396 | 0.0036 |
| | A2 | 0.0080 | 0.052 | 0.0072 | 0.0086 | 0.0102 | 0.0085 | 0.0013 |

- **The shop and pack carry the excess from the start.** Per decision, v3.1's shop moves 2.7 times as much as A2's at
  1M and 5 times as much at 10M. Its pack choices move 2.7 to 4.6 times as much. Hand play matches A2 up to 2M and
  moves 1.7 to 2.7 times as much from 5M on. (measured)
- **The gap is not about which decisions get trained on.** Splitting the exact-KL gap into "the two runs see a
  different mix of phases" and "the same phase moves more" puts almost all of it in the second: the mix term is
  below 0.0005 at every step. From 5M on, the within-phase gap is 62-71% shop and pack and 28-36% hand play. At 1-2M
  it is almost all shop and pack (`tables.md`, "The exact-KL gap split"). (measured)
- **v3.1's shop moves more although it is more decided.** At 10M its shop entropy is 0.62 against 0.75, yet the RMS
  change of its shop log-probabilities is 0.56 per update against 0.26. (measured)

### Which part of the network makes the KL

`update_probe.py --module-kl` applies one group's part of the update and leaves the rest at the old weights. KL is
not additive, so the parts need not sum to the whole.

| step | run | full update | latent path only | heads only | trunk layer 1 only | trunk layer 2 only |
|---|---|---|---|---|---|---|
| 5M | v3.1 | 0.0235 | 0.0130 (shop 0.025) | 0.0058 (shop 0.007) | 0.0050 | 0.0021 |
| | A2 | 0.0107 | 0.0049 (shop 0.004) | 0.0059 (shop 0.011) | 0.0036 | 0.0004 |
| 10M | v3.1 | 0.0289 | 0.0163 (shop 0.029) | 0.0073 (shop 0.011) | 0.0059 | 0.0027 |
| | A2 | 0.0086 | 0.0041 (shop 0.003) | 0.0038 (shop 0.007) | 0.0030 | 0.0004 |
| 20M | v3.1 | 0.0248 | 0.0147 (shop 0.030) | 0.0053 (shop 0.008) | 0.0050 | 0.0021 |
| | A2 | 0.0072 | 0.0036 (shop 0.003) | 0.0032 (shop 0.007) | 0.0026 | 0.0003 |

"Latent path" is every module before the latent: the trunk, and in v3.1 also the entity encoders, the attention
queries and the key embeddings. "Heads" is everything after it.

- In v3.1, the latent path makes 2 to 3 times as much KL as the heads. In A2 the two are about equal. (measured)
- The latent-path step moves v3.1's shop choices 6 to 10 times as much as A2's. In A2, the shop moves mostly through
  its own head. (measured)
- One reason is structural. A2's shop head reads raw observation features directly: its context is 551 numbers, the
  latent plus `global`, the jokers, the consumables and its own 8-wide key embedding (`scripts/shop_head.py`,
  `shop_context`). v3.1's shop head sees the game state only through the shared latent (`scripts/v31_policy.py`,
  `_score`). So in v3.1 any trunk change, including one driven by hand-play gradients, reaches the shop. (measured:
  the code; inferred: the consequence)

## Q3. Is the policy oscillating rather than improving?

Method: `drift.py` builds one fixed set of 8,192 decisions per copy (half from the 10M checkpoint's play, half from
the 25M checkpoint's play, on deals no run trained on). It then scores every checkpoint (33-34 per copy, about 1M
apart) on that set.

How to read the measures:

- **cos**: the cosine between two successive 1M changes of the policy's log-probabilities on the same decision. -0.5
  means pure jitter around a slow trend: each change is undone by the next. 0 means unrelated steps (a random walk).
  Positive means the policy keeps moving one way.
- **revert**: of the decisions whose top action changed between two checkpoints, the share whose top action is back
  at the next checkpoint (A to B to A).
- **gap5 / gap1**: KL between checkpoints 5M apart divided by KL between neighbours. A steady trend gives a large
  ratio. Back-and-forth around a fixed point gives a ratio near 1.

Window 10-20M (all windows are in `tables.md`):

| phase | run | KL 1M apart | KL 5M apart | gap5 / gap1 | cos | top action changes | revert |
|---|---|---|---|---|---|---|---|
| hand | v3.1 | 0.79 | 1.19 | 1.5 | -0.37 | 0.48 | 0.24 |
| | A2 | 0.65 | 1.42 | 2.2 | -0.27 | 0.51 | 0.15 |
| shop | v3.1 | 0.98 | 1.54 | 1.6 | -0.32 | 0.37 | 0.32 |
| | A2 | 0.46 | 0.83 | 1.8 | -0.30 | 0.27 | 0.34 |
| pack | v3.1 | 0.81 | 1.21 | 1.5 | -0.33 | 0.35 | 0.28 |
| | A2 | 0.47 | 0.85 | 1.8 | -0.32 | 0.28 | 0.31 |

- **Both runs jitter at the 1M scale.** Successive 1M changes have a cosine of about -0.3 in every phase and window,
  in both runs. Each 1M step partly undoes the last one. (measured)
- **Hand play churns more in v3.1.** Its hand choices move more between neighbours (0.79 against 0.65) but less over
  5M (1.19 against 1.42). A changed top action comes back 24% of the time against 15%. The same pattern holds in 1-5M
  (revert 0.27 against 0.14) and 5-10M (0.25 against 0.13). (measured) So v3.1 spends more of its hand-play movement
  going back and forth. (inferred)
- **The shop moves about twice as far in v3.1, at every gap, with the same churn.** Its cosine and revert rate match
  A2's. So in the shop, v3.1's larger steps are not more back-and-forth per step. They are just larger, both the
  jitter and the drift. (measured: numbers; inferred: the reading)
- **At the shortest gap, no extra cancelling.** Between the checkpoints 6 updates apart near the end (29933568 to
  29982720), the KL is about what 6 independent updates would give in both runs. The ratio is 1.07-1.46 for v3.1 and
  1.19-1.51 for A2. (measured; small-KL regime, so this calibration holds here) The longer gaps are 1 to 4 nats apart,
  where that calibration fails, so the "122 x per-update" table in `tables.md` is shown for reference only.

## Q4. Gradient and parameter scale per module

Sources: `param_sweep.py` (every checkpoint's weights and saved Adam state; `data/param_sweep.csv`), the replays
(`data/updates/`), and the fixed set (`data/drift/`).

- **No weight blows up.** Every module's weight norm grows smoothly and levels off after 20M. LayerNorm gains stay at
  0.85-1.11 in v3.1 and 0.99-1.0 in A2. The key embeddings and the attention queries stay small (query norm 1.4 at
  30M). (measured)
- **The output layers of v3.1's heads grow larger than A2's.** The hand head's output layer is at 4.7 against 4.2 at
  10M and 7.4 against 5.9 at 30M; the shop head's at 4.6 against 3.8 and 8.1 against 5.8. The layer that projects
  the latent into the hand head (`hand_ctx`) doubles, from 4.8 to 10.4. (measured)
- **v3.1's latent grows; A2's does not.** On hand decisions, the latent's norm is 30 at 1M, 49 at 5M, 74 at 10M and 96
  at 20M in v3.1. A2 stays at 17-19 throughout. On shop decisions the v3.1 values are 27 to 80, A2's 13-17. The width difference (256 against 128) explains a factor of 1.4, not 3 to 5. (measured)
- **v3.1's heads are mostly saturated.** On the fixed set, the share of tanh units at |a| > 0.95:

  | | 1M | 5M | 10M | 20M | 30M |
  |---|---|---|---|---|---|
  | v3.1 hand head | 0.40-0.59 | 0.75-0.78 | 0.84-0.87 | 0.89-0.91 | 0.88-0.90 |
  | A2 slot head (hand, populated slots) | 0.17-0.22 | 0.40-0.47 | 0.53-0.57 | 0.50-0.54 | 0.41-0.45 |
  | v3.1 shop head, first layer | 0.49-0.55 | 0.72-0.75 | 0.85-0.87 | 0.91-0.92 | 0.90-0.92 |
  | A2 shop head, first layer | 0.53-0.58 | 0.73-0.74 | 0.74-0.80 | 0.73-0.81 | 0.69-0.77 |

  (measured) A2's slot head runs on all 436 slots of a hand decision; only the populated slots are counted, as in
  v3.1. The latent feeds these layers through `hand_ctx` and `shop_ctx`, so a larger latent pushes their inputs
  further out. (inferred)
- **Gradient norms.** v3.1's largest per-module gradients from 10M on are `hand_ctx` (0.60-0.88), `shop_ctx`
  (0.39-0.83), the second trunk layer (0.35-0.50) and the hand-card encoder (0.42-0.51). A2's are `trunk_l1`
  (0.62-0.70) and `shop_ctx` (0.53-0.96). Gradient clipping at 0.5 scales every module by one factor, and Adam divides
  that factor out, so the norms show where the gradient points, not the step size. (measured: norms; inferred: the
  reading)
- **Adam steps.** Over the entries that train (from 5M on, 87-92% of A2's `trunk_l1` entries get no gradient: its
  inputs are mostly the sparse menu channels), one Adam step moves each module by a similar or smaller fraction of its
  weights in v3.1. At 10M, `trunk_l1` moves 0.00076 of its RMS weight per Adam step in v3.1 against 0.0024 in A2. The
  head modules move 0.00008-0.001 in both. So v3.1's parameters do not move more than A2's. (measured)

## Q5. Effective step size

| step | run | actor parameter step | KL per (parameter step)^2 | latent move per update (relative) | held-out / batch KL | lr x0.5: KL ratio |
|---|---|---|---|---|---|---|
| 1M | v3.1 | 0.82 | 0.024 | 0.09-0.15 | 0.78 | 0.53 |
| | A2 | 0.69 | 0.023 | 0.10-0.17 | 0.96 | 0.56 |
| 2M | v3.1 | 0.79 | 0.031 | 0.08-0.12 | 0.76 | 0.57 |
| | A2 | 0.65 | 0.023 | 0.09-0.14 | 0.89 | 0.69 |
| 5M | v3.1 | 0.67 | 0.053 | 0.06-0.08 | 0.72 | 0.52 |
| | A2 | 0.62 | 0.028 | 0.07-0.12 | 0.91 | 0.64 |
| 10M | v3.1 | 0.53 | 0.101 | 0.04-0.05 | 0.73 | 0.52 |
| | A2 | 0.51 | 0.033 | 0.06-0.08 | 0.88 | 0.74 |
| 15M | v3.1 | 0.42 | 0.160 | 0.03 | 0.72 | 0.52 |
| | A2 | 0.39 | 0.052 | 0.05-0.08 | 0.85 | 0.61 |
| 20M | v3.1 | 0.32 | 0.237 | 0.02 | 0.62 | 0.52 |
| | A2 | 0.30 | 0.081 | 0.04-0.07 | 0.90 | 0.65 |
| 25M | v3.1 | 0.22 | 0.379 | 0.02 | 0.70 | 0.51 |
| | A2 | 0.20 | 0.123 | 0.03-0.06 | 0.88 | 0.58 |

Columns: the norm of the actor's parameter change in one update; exact KL divided by its square; the latent's change
divided by its size, by phase; the KL on decisions the update did not train on divided by the KL on its own batch; the
same update at half the learning rate, as a share of the full update's KL.

- **Same parameter step, larger policy step.** The actor's step is at most 1.2 times A2's at every checkpoint. Per unit
  of squared step, v3.1's policy moves the same as A2's at 1M, 1.4 times as much at 2M, 1.9 times at 5M and 3 times
  from 10M to 25M. (measured)
- **The latent moves less, but the heads respond more.** v3.1's latent changes by a smaller fraction per update than
  A2's (0.04-0.05 against 0.06-0.08 at 10M). In absolute terms that is 3.3 against 1.5, because v3.1's latent is 4
  times as large. (measured: relative move and norm; inferred: the product)
- **Head sensitivity.** Random noise of 1% of the latent's own norm moves v3.1's policy as much as A2's in hand play at
  1M and 6.4 times as much at 10M (KL 4.9e-4 against 7.5e-5). In the shop it is 6.3 times as much at 1M and 8.3 times
  at 10M (6.8e-4 against 8.1e-5). At 20M the factors are 10 and 11; at 25M the pack reaches 19. (measured) Random noise is not the update's
  direction, so this measures how sensitive the heads are, not the update itself.
- **The extra movement fits the batch, not the game.** On decisions outside the update's batch, v3.1's update keeps
  62-78% of its batch KL. A2's keeps 85-96%. v3.1's shop is the lowest: 0.48-0.64 from 5M on. (measured) So part of
  every v3.1 update moves the policy on the sampled states only. (inferred)
- **The gradient direction is mostly noise in both runs from 2M on.** The cosine between the policy gradient on the
  batch's first four games and its last four is -0.06 to 0.04 for v3.1 and -0.02 to 0.12 for A2 from 2M to 30M. At 1M,
  A2's halves agree (0.43) and v3.1's barely do (0.10). (measured) With noise-dominated gradients, a larger policy step
  per update is mostly a larger noise step. (inferred)
- **Halving the learning rate halves v3.1's KL.** The ratio is 0.49-0.57 at every checkpoint. At half the learning
  rate, v3.1's update at 10M has an exact KL of 0.015, still above A2's 0.0086 at the full rate. A2's ratio (0.50-0.74) is further
  from the smooth-step value of 0.25 than v3.1's. Neither run is in the regime where KL scales with the square of the
  step, so this ratio is not evidence of a v3.1 fault by itself. (measured, one update per checkpoint)

## Hypotheses for the cause, ranked

| Rank | Hypothesis | Evidence for | Evidence against |
|---|---|---|---|
| 1 | **The learning rate is effectively too high for v3.1's network.** The latent grows 3-5 times and the heads that read it become more sensitive, so the same parameter step moves the policy 3 times as far. Part of that movement fits the batch rather than the game, and in hand play part of it reverts. | KL per (parameter step)^2 goes from 1x A2's at 1M to 3x at 10-25M (measured). Latent norm 30 to 96 against a flat 18 (measured). Head sensitivity to a 1% latent nudge 6-19 times A2's from 10M on (measured). Held-out share 0.62-0.78 against 0.85-0.96 (measured). Hand revert rate 0.24-0.27 against 0.13-0.19 (measured). Clip fraction 0.14-0.15 at 5-15M: PPO's brake engaged on 1 in 7 decisions (measured). v3.1's flat stretch (3-20M) is where its KL is highest (measured; correlation). | Not tested with a training run (the main gap). v3.1 kept pace on ante reached at 1-3M with KL already 1.7 times A2's (measured). Its lowest-KL window (25-30M) gains no more than its highest-KL windows: gain 0.05-0.10 per 1M against KL 0.014-0.034 (measured). At the 6-update scale both runs' updates add up like a random walk, with no extra cancelling in v3.1 (measured). The entropy bonus falls on the same schedule as the KL, so the late improvement has two candidate causes (inferred). A2 also jitters at the 1M scale (cos -0.3 in both). |
| 2 | **Cross-phase interference through the shared trunk.** v3.1's shop and pack scores depend on the game state only through the shared latent, so every trunk step, whichever phase's gradient drives it, also moves the shop. | Applying only the latent-path step moves v3.1's shop 6-10 times as much as A2's (measured). The shop and pack make 62-71% of the within-phase KL gap from 5M on, and almost all of it at 1-2M (measured). A2's shop context has a direct path to the observation (551 inputs; code). | A single-update attribution does not show that the interference hurts. v3.1's shop churn per step (cos, revert) matches A2's (measured). This is a mechanism inside hypothesis 1 more than a separate cause (inferred). |
| 3 | **Noisier gradients early.** At 1M the two halves of a v3.1 batch agree less on the gradient direction than A2's (cos 0.10 against 0.43). | Measured at 1M on 3 copies. | From 2M on both runs are near 0, so the effect cannot explain the 3-20M stall (measured). |
| Rejected | Weights blow up, LayerNorm collapses, Adam's eps on unused rows, a weak critic, or larger parameter steps. | | Weight norms level off; LayerNorm gains stay 0.85-1.11. The unused rows (97% of v3.1's `action_net`) serve no decision: play and discard slots do not use `action_net` in v3.1. Explained variance is equal or higher and value loss lower in v3.1. v3.1's live parameters move by the same or a smaller fraction per Adam step. (all measured) |

**Outside this lane but in the way.** v3.1 skips far fewer blinds than A2 from 2M on, and v3.1 s2 almost never skips.
A2's two big ante gains (3-6M, 10-15M) coincide with its skip share rising to 0.03-0.05. If skipping is a large part of
A2's edge, the dynamics above may explain only part of the gap. `../behaviour/` should settle this. (measured:
shares; guess: its weight)

## What would test it

These are proposals for the owner. They need training compute, so the night-window approval applies.

1. **Lower the effective step on v3.1 only.** Continue v3.1 from its 5M checkpoint for 5M steps with the learning rate
   x0.33, or with `target_kl` 0.012, alongside an unchanged continuation, on all 3 seeds. Read the V3_DEV curve points
   at 10M. Prediction if hypothesis 1 holds: approx_kl near 0.011, ante gain per 1M near A2's 10-15M rate (0.2), and
   more wins than the unchanged continuation. If nothing improves, hypothesis 1 is wrong or incomplete. (guess:
   outcome)
2. **Normalise the latent.** Add a LayerNorm (or RMS norm) on the trunk output before the heads, or give the shop head
   the same direct observation path as A2's. Then train a short v3.1 from scratch for 5M. Prediction: latent norm and
   tanh saturation stay near A2's, KL per (parameter step)^2 stays near 1x A2's, and the 3M ante stall disappears.
   (guess: outcome)
3. **A no-training check first.** Re-score a v3.1 checkpoint with its latent rescaled to A2's size (with the heads'
   context projections scaled to compensate, so the logits are unchanged) and repeat `update_probe.py`. This does not
   test learning, but it shows whether the sensitivity follows the latent scale or the saturated heads. (guess: value)

## Reproduce

| Script | What | Output |
|---|---|---|
| `logs_table.py` | 1M-bin tables from the SB3 logs (reuses `../../kl_analysis/parse_logs.py`) | `data/log_1m.csv`, `data/separation.csv` |
| `update_probe.py` | Exact replay of one update: per-phase KL, held-out KL, lr x0.5, gradient halves, per-module norms and steps, `--module-kl` attribution (reuses `../../kl_analysis/probe.py`) | `data/updates/up_*.json`, `data/module_kl/mk_*.json` |
| `check_replays.py` | Every replay's approx_kl against the log row | `data/replay_check.csv` |
| `param_sweep.py` | Weights and Adam state per module, every checkpoint | `data/param_sweep.csv` |
| `drift.py` | Every checkpoint on one fixed set of decisions per copy; tanh saturation; latent sensitivity | `data/drift/drift_*.json` |
| `report.py` | Renders every table | `tables.md` |

Command lists: `data/queue_updates.sh`, `data/queue2.sh`, `data/queue3.sh`, `data/queue4.sh`. The first run of
`drift.py` inside `queue2.sh` failed on an axis bug and wrote nothing; `queue3.sh` re-ran it after the fix, with 8,192
decisions per copy. `queue4.sh` re-ran the three A2 copies so that A2's hand-head saturation counts only populated
slots; every other number in those files came out identical. Python: `~/personal_projects/balatro_rl/.venvs/py-v31run`, scripts imported from this worktree's `scripts/`,
whose policy files match the v3.1 job's by sha256. A2's job has an older `train_ppo_baseline.py`; the exact replays of
A2's updates confirm that the difference does not matter here.

**Run cost.** About 75 minutes of wall time on 16 Dec 2026, one process at a time, 2 threads, nice 10. Peak memory 5.1 GB (an A2 replay). Nothing under `jobs/` was written, and no file was deleted.

## Limits

- Every update measurement is one update per checkpoint, at 8 checkpoints, on 3 copies. Between minibatch orders a
  single update's KL varies by about 20% (`../../kl_analysis/README.md`). The v3.1-A2 gaps reported here are 2 to 5
  times, well above that.
- The fixed decision set comes from the 10M and 25M checkpoints' own play. Early checkpoints are scored on states they
  would rarely reach.
- Training-game numbers use sampled actions on training deals and the last 200 games. They are not the V3_DEV
  evaluation.
- "The large step caused the slow learning" is inferred from correlation and mechanism. Only a training run can test
  it.
