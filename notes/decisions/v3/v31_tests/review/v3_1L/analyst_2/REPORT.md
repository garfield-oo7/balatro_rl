# Arm L (v3.1 + LayerNorm on the actor latent) at 5M: independent evaluation

## Summary (10 lines)

1. **Bar 1, training ante ≥ 3.65 in at least 2 of 3 copies: PASS, 3 of 3.** Copies read 3.82, 3.95 and 3.81. A2 reads 3.75, 3.89 and 3.87, and v3.1 reads 3.46, 3.47 and 3.42. The smallest margin is +0.16. Between windows the reading moves by 0.10 to 0.15, so the pass is clear but not wide.
2. **Bar 2, Ante 5 Boss share ≥ 30% pooled: PASS, weakly.** 204 of 600 games, 34.0%, against A2's 35.3% and v3.1's 24.3%. The copies are far apart (34.5 / 44.0 / 23.5%), so the pooled value is only about 0.7 copy-standard-errors above the bar. Without s2 the share is 29%.
3. Both bars match the gate file. I recomputed them with my own log parser and from `results.json`. The evaluation, the manifests and the code diff show no bug and no confound beyond the known ones.
4. **Finding 1: the change did what it was meant to, but only in part.** The latent the heads read is now bounded (RMS 1.03 to 1.13 from 1M to 5M). Against v3.1, approx_kl closed 42% of its gap to A2 (0.0223 against 0.0288 and A2's 0.0133), and clip fraction closed 64% of its gap (0.113 against 0.141 and A2's 0.097). Since 2.5M, L's approx_kl has stayed flat while v3.1's kept rising.
5. **Finding 2: L keeps pace with A2 on both gate measures at 5M.** Its training ante passed v3.1's at 2.5M and runs level with A2's from 3.5M. On the same 200 deals, its Ante 5 Boss share is 1.3 points below A2's (95% range −6.0 to +3.3), and 9.7 points above v3.1's (+5.0 to +14.3).
6. **Finding 3: one of v3.1's habits is gone and one has spread.** "Never skips" is gone, because all three L copies skip as often as A2. But "never sells in the shop" is now in two copies, not one. s1 made 5 shop sells in 2,071 visits and s3 made 2 in 1,916, against 0.11 to 0.31 sells per visit for every A2 copy. The best L copy, s2, sells the most.
7. Not v3.1-specific at 5M, so not judged as failure signs: shop-head saturation is the same in A2 and v3.1 (0.74 and 0.75; L 0.42), and A2 does not discard before The Needle either. Per-Boss differences against A2 are within noise.
8. Not testable at 5M: wins (L 1, A2 2, v3.1 1) and the 5M-to-10M stretch, which is where A2 pulled away from v3.1 (Ante 5 Boss share 54% against 34% at 10M).
9. **Recommendation, for the owner to decide:** continue L to 15M. Read a 10M curve point during the run, with tripwires on the Ante 5 Boss share, approx_kl and shop sells per copy (section 5). If arm S also passes, consider L+S, since L leaves the shop habit untouched.
10. Confidence: the gate arithmetic is high. "L learns at A2's pace up to 5M" is moderate, from three copies and one point. "L will reach 30 wins of 600 at 15M" is low.

Terms (latent, approx_kl, clip fraction, bootstrap and the others) are explained in section 0.

Scripts and outputs in this folder: `logs_bins.py` → `log_bins.csv`; `curve_games.py` → `curve_per_copy.csv`,
`curve_bosses.csv`, `curve_paired.txt`; `boss_play.py` → `boss_play.txt`; `sells.py` → `sells.txt`;
`latent_probe.py` → `latent_probe.csv`, `latent_probe.log`; `probe_check.py` → `probe_check.txt`; `a2_shop_sat.py` → `a2_shop_sat.txt`. All jobs paths are
under `/Users/garfield007/personal_projects/balatro_rl/jobs/`. Everything ran on the CPU with at most 2 threads.

---

## 0. Terms used

- **Copy**: one trained network of a recipe (s1, s2, s3), with its own seed. Copies of one recipe differ a lot, so a
  recipe is judged across all three.
- **Latent**: the 256 numbers the actor's trunk (the shared middle of the network) outputs. Every head (the parts that
  score blind, hand, shop and pack actions) reads it. In v3.1 it grew without limit as training went on.
- **LayerNorm**: rescales a vector to mean 0 and spread 1, then applies a learned gain and offset per element. Arm L
  puts one on the latent before the heads read it. The critic (the value estimate) is untouched.
- **approx_kl**: how far one PPO update moved the policy, measured on the update's own data. **Clip fraction**: the
  share of samples where PPO's safety brake (the clip) was active. Higher values in both mean bigger, noisier steps.
- **Curve games**: the 600 evaluation games at a checkpoint, made of the first 200 V3_DEV deals played by each of the 3
  copies with the most probable action. **Ante 5 Boss share**: the share of those games that beat the Boss of Ante 5.
- **Standard error**: the typical distance between a measured mean and the true one; a margin of 2 standard errors or
  more is usually taken as clear. **Bootstrap**: redraw the deals (or games) at random with replacement many times and
  see how much the result moves; it gives a range. **Fisher test**: an exact test of whether two loss counts differ by
  more than chance; its p-value is the chance of a gap this large if they did not differ.

## 1. Gate, recomputed

### Bar 1: training mean ante reached, the 0.5M window (4.5M, 5.0M]

The source is the SB3 log tables (`jobs/v31t/run/logs/v3_1L_s{1,2,3}.1216_171453.n1.log`). Each logged row is the mean
over the last 200 finished episodes (`scripts/train_ppo_baseline.py` `stats_callback(window=200)`). I parsed the logs
with my own parser (`logs_bins.py`), not with `kl_analysis/parse_logs.py`, and it gives the same values as
`logs/gate_5m_v3_1L.txt` to two decimals.

| Copy | L ante | margin over 3.65 | halves (4.5-4.75 / 4.75-5.0) | window before (4.0-4.5M) | A2 | v3.1 |
|---|---|---|---|---|---|---|
| s1 | 3.824 | +0.17 | 3.775 / 3.872 | 3.672 | 3.752 | 3.461 |
| s2 | 3.948 | +0.30 | 3.987 / 3.911 | 4.025 | 3.886 | 3.470 |
| s3 | 3.812 | +0.16 | 3.783 / 3.841 | 3.656 | 3.871 | 3.421 |
| mean | 3.861 | | | 3.784 | 3.836 | 3.451 |

Each copy has 61 updates in the window, and the last logged row is at T = 5,005,312.

How sure is this?
- The sampling noise inside one window is small. Taking every other row, so the rows do not overlap, the standard
  error is 0.021 to 0.024 per copy.
- The drift between windows is bigger. s1 and s3 read 3.67 and 3.66 one window earlier and moved by about 0.1 within
  the gate window. So the honest margin is about 1 to 1.5 times the window-to-window movement, not 7 standard errors.
- Every half-window and the window before still clear 3.65 in at least 2 of 3 copies. The pass does not depend on
  where the window falls.
- The copy spread (3.81 to 3.95) is as wide as A2's (3.75 to 3.89). L's copies overlap A2's and sit about 0.35 to 0.5
  above every v3.1 copy.

### Bar 2: the share of the 600 curve games that beat the Ante 5 Boss

I counted it from `eval/v3_1L_5M_dev200/results.json` as a `blinds` row with ante 5, slot Boss and outcome "beaten"
(`curve_games.py`). It matches `summary.json` exactly: 204 of 600, 34.0%.

| | s1 | s2 | s3 | pooled | wins |
|---|---|---|---|---|---|
| L | 34.5% | 44.0% | 23.5% | **34.0%** | 1 (s2) |
| A2 at 5,013,504 | 28.5% | 39.0% | 38.5% | 35.3% | 2 |
| v3.1 at 5,013,504 | 26.0% | 28.5% | 18.5% | 24.3% | 1 |

How sure is this (`curve_paired.txt`)?
- **Copy spread is the main uncertainty.** L's copy shares have sd 0.103, so the standard error of the 3-copy mean is
  0.059. 34.0% is 0.68 standard errors above 30%. A second set of three seeds could easily land below the bar.
- The two weaker copies together give 116 of 400, 29.0%. s3's 23.5% is below v3.1's pooled 24.3%.
- A bootstrap over deals with the copies held fixed puts the pooled share at 29.8% to 38.2% (Wilson 95%: 30.3% to
  37.9%). That interval only covers which deals were drawn, not which seeds.
- **Paired against the references on the same 200 deals:**
  - L − A2 = −1.3 points (bootstrap over deals, 95%: −6.0 to +3.3).
  - L − v3.1 = +9.7 points (+5.0 to +14.3).
  - On this measure L sits with A2 and clearly above v3.1.

**Verdict:** the arm passes both bars as written. Bar 1 passes clearly. Bar 2 passes on a margin smaller than the
spread between copies.

### Trust checks (no bug found)

- **Manifests.** The args differ from v3.1's only in `v31_latent_norm: true`, `timesteps` (5M against 30M),
  `keep_ckpt_at` and `run_name`. `schedule_steps` is 30M in both, so the learning rate at 5M matches: 0.000255 in both
  logs. `effective` records `latent_norm: True, shop_direct: False` for every copy.
- **Code.** In `git diff 50fa836c e7d009e4` (v3.1's commit against L's), with the flag off, `shop_context` returns the
  latent unchanged and `latent_ln` is never built. With the flag on, LayerNorm is applied once in
  `_logits_from_latent`, before `action_net`, the hand head and the shop head. The critic is untouched.
  `v3_policy.py`'s sha256 is the same in both manifests.
- **The pause.** Each copy has one log file and one launch (`logs/supervisor.log`: launch 09:14Z, final.zip verified
  19:25Z). There are 610 update tables and `n_updates` reaches 3050 = 5 × 610. The slowest `steps_per_second_window`
  value, 0.35, is the pause. It was a suspend, not a relaunch.
- **Checkpoint step.** L was evaluated on `final.zip` at 5,005,312 steps (`v3_eval.json`). The references were
  evaluated on `ppo_5013504_steps.zip`, one rollout of 8,192 steps later. The difference is negligible.
- **Evaluation identity.** The engine wheel sha256 and the flags are the same for all three evaluations. A2's
  `v2_digest` differs (72f2… against aa91…). A2 reads `hand_cap` 8 and v3.1 and L read 32, so this is presumably the
  digest of a different observation layout. I did not trace the digest's inputs. `ao_check` passed for L (6,347 AO
  firings, 396 reorder events), and there were 0 truncations, dead ends or masked actions.
- **Selection.** The bars were drawn on 16 Dec to split A2 from v3.1 at 5M. A pass therefore means "looks like A2 at
  5M". It does not mean "will look like A2 at 10M".

## 2. Did the change do what it was meant to?

### The latent's size (`latent_probe.py`, `latent_probe.csv`)

Method:
- I collected 544 decision states by greedy play of L s1's final model on 6 V3_DEV deals (1100000-1100005). I probed
  the 492 in four phases: 90 blind selections, 228 hand plays, 136 shops and 38 pack openings. The other 52 are
  round-end screens.
- Every checkpoint of every copy saw the same states. A2 saw only the states with at most 8 hand cards (227 of 228 hand
  states), in its own layout.
- Probe check: on 2 deals, the argmax of the probe's masked logits equals `model.predict(deterministic=True)` on 100%
  of states, for every recipe and phase (`probe_check.txt`).
- In the tables below, RMS is the root mean square per element of the latent, as a 3-copy mean.

**Hand-play states:**

| Step | L trunk output RMS | L latent the heads read (after LayerNorm) | v3.1 latent | A2 latent |
|---|---|---|---|---|
| 1M | 0.91 | 1.04 | 1.88 | 1.69 |
| 2M | 0.90 | 1.06 | 1.95 | 1.61 |
| 3M | 0.90 | 1.07 | 2.36 | 1.66 |
| 4M | 0.96 | 1.09 | 2.56 | 1.65 |
| 5M | 1.12 | 1.11 | 2.86 | 1.66 |

Shop states at 5M: L reads 1.10 after LayerNorm and 1.38 before it, v3.1 2.54, A2 1.58. Pack states at 5M: L 1.09
after and 2.27 before, v3.1 2.64, A2 1.60. In L2 norm on hand states, v3.1 grows from 30 to 46 between 1M and 5M,
while A2 stays at 18 to 19 and L's head input at about 17.

- **The latent the heads read is now bounded.** It stays at 1.03 to 1.13 in every phase, copy and checkpoint. The LayerNorm gain
  creeps up slowly, from a mean |weight| of 1.03 at 1M to between 1.07 and 1.09 at 5M. Its offset grows from
  0.24-0.29 to 0.46-0.56 in L2 norm.
- **The trunk output before the LayerNorm still grows, but more slowly than v3.1's.** On hand states it goes from 0.91
  to 1.12 RMS, against v3.1's 1.88 to 2.86. On pack states it grows faster, from 1.51 to 2.27. The heads cannot see
  this growth. It only matters if the trunk's own steps get noisier.
- **Head saturation is lower than in both references, and rising in all three.** Saturation is the share of hidden units with |tanh| > 0.95, which
  learn almost nothing.
  - Hand head: L 0.48 at 1M to 0.60 at 5M; v3.1 0.52 to 0.74.
  - Shop head: L 0.26 to 0.42; v3.1 0.52 to 0.75; A2 0.55 to 0.74 (its own shop head, `a2_shop_sat.py`,
    `a2_shop_sat.txt`). At 5M A2 saturates as much as v3.1, so saturation does not mark v3.1 out at 5M. The deep
    dive's gap (A2 69-77% against v3.1 90-92%) was measured later in training.
  - The head input is bounded, so L's rise must come from the heads' own weights (`ctx`, `inp`) growing. The latent
    was one cause of saturation, not the only one.
- **Sensitivity to a 1% nudge of the trunk output.** This is the mean KL divergence between the policy before and
  after the nudge, at 5M:
  - Hand states: L 3.6e-5, v3.1 1.3e-4, A2 5.3e-5.
  - Shop states: L 8.8e-5, v3.1 2.3e-4, A2 5.5e-5.
  - Blind selection: L 1.2e-5, v3.1 2.9e-5, A2 2.1e-5. Pack: L 6.0e-5, v3.1 1.7e-4, A2 5.9e-5.
  - L is below v3.1 everywhere. It is below A2 on hand and blind states, level on pack states, and 1.6 times A2 on
    shop states.
  - Sensitivity rises with training in every recipe. On hand states, L's is about 6 times higher at 5M than at 1M,
    A2's about 3 times and v3.1's about 6.5 times.
  - The nudge is my own measure, not the one used in the deep dive. Read the ratios, not the levels.

### approx_kl and clip fraction (from `log_bins.csv`, 3-copy means per 0.5M bin)

| Bin | L kl | A2 kl | v3.1 kl | L clip | A2 clip | v3.1 clip |
|---|---|---|---|---|---|---|
| 0.0-0.5M | 0.0088 | 0.0151 | 0.0085 | 0.058 | 0.121 | 0.061 |
| 1.0-1.5M | 0.0184 | 0.0133 | 0.0192 | 0.103 | 0.105 | 0.108 |
| 2.0-2.5M | 0.0213 | 0.0130 | 0.0234 | 0.111 | 0.098 | 0.122 |
| 3.0-3.5M | 0.0226 | 0.0133 | 0.0260 | 0.116 | 0.099 | 0.130 |
| 4.0-4.5M | 0.0225 | 0.0132 | 0.0295 | 0.114 | 0.097 | 0.138 |
| 4.5-5.0M | **0.0223** | 0.0133 | 0.0288 | **0.113** | 0.097 | 0.141 |

- In the gate window the copies read: L 0.0221 / 0.0215 / 0.0235, A2 0.0127 / 0.0136 / 0.0137, v3.1 0.0294 / 0.0262 /
  0.0306. There is no overlap between any two recipes.
- approx_kl fell towards A2's, but only 42% of the way: 1.68 times A2's, against v3.1's 2.17 times. Clip fraction fell
  64% of the way: 1.16 times A2's, against v3.1's 1.45 times.
- **The shape changed more than the level.** v3.1's approx_kl rose in every bin from 1M to 4.5M. L's stopped rising at
  about 2.5M and stayed flat at about 0.022 through 5M. If v3.1's step size kept growing after 5M (deep dive: 0.034 at
  10M and 15M), L's flat line is the more important result. Whether L stays flat past 5M is untested.
- L's approx_kl is still 1.7 times A2's although its head input is bounded and its nudge sensitivity is near A2's.
  So the rest of the gap probably comes from elsewhere: the trunk, the heads' own weights, or the wider network. This
  is inferred, not tested.

## 3. Learning pace and behaviour

### Training ante curve, 0-5M (3-copy means per 0.5M bin, `log_bins.csv`)

| Bin | L | A2 | v3.1 |
|---|---|---|---|
| 0.0-0.5M | 1.40 | 1.56 | 1.37 |
| 0.5-1.0M | 2.56 | 2.58 | 2.54 |
| 1.0-1.5M | 3.03 | 2.86 | 3.03 |
| 1.5-2.0M | 3.27 | 3.04 | 3.29 |
| 2.0-2.5M | 3.45 | 3.31 | 3.32 |
| 2.5-3.0M | 3.53 | 3.42 | 3.34 |
| 3.0-3.5M | 3.67 | 3.52 | 3.38 |
| 3.5-4.0M | 3.69 | 3.72 | 3.48 |
| 4.0-4.5M | 3.78 | 3.80 | 3.41 |
| 4.5-5.0M | 3.86 | 3.84 | 3.45 |

- L and v3.1 track each other up to 2M, both ahead of A2, as v3.1 did. They split at 2.0-2.5M. After that, v3.1
  stalls at 3.3 to 3.5 while L keeps climbing.
- From 3.5M on, L runs level with A2. L s2 is the top copy of all nine in 3 of the 4 bins from 3.0M (A2 s2 leads at
  3.5-4.0M).
- The split at 2.0-2.5M comes right after the bins where v3.1's approx_kl rose above L's (1.5-2.5M). That fits the
  deep dive's step-size explanation, but the timing alone does not prove it.
- Skips confound this comparison. v3.1's s1 and s2 almost stopped skipping in training from 0.5M (SkipBlind action
  share below 0.0013 in every bin after 1M). L's three copies skip at A2's rate: a share of 0.031 to 0.035 against
  A2's 0.030 to 0.038 at 4.5-5M. Part of L's lead over v3.1 may come through skipping, through tags or through avoiding
  weak blinds. This data cannot separate the two. Blinds beaten (`mean_rounds_beaten`) is not a fair measure here,
  because it drops for every skip. On it, v3.1 leads both other recipes (8.04 against 7.54 and 7.34), which is the
  trap the kl_analysis correction describes.

### The 600 curve games (`curve_per_copy.csv`, `sells.txt`)

| Copy | Ante 5 Boss | mean blinds | skips/game | games with 0 skips | shop sells per shop visit | mid-blind sells | joker buys/game |
|---|---|---|---|---|---|---|---|
| L s1 | 34.5% | 10.4 | 3.58 | 10 | **0.002** (5 / 2,071) | 52 | 3.75 |
| L s2 | 44.0% | 11.8 | 2.54 | 28 | 0.428 (1,010 / 2,360) | 19 | 7.96 |
| L s3 | 23.5% | 9.6 | 3.26 | 19 | **0.001** (2 / 1,916) | 71 | 3.50 |
| A2 s1 | 28.5% | 9.2 | 3.77 | 4 | 0.109 | 26 | 4.35 |
| A2 s2 | 39.0% | 10.4 | 3.28 | 12 | 0.305 | 14 | 6.21 |
| A2 s3 | 38.5% | 10.8 | 2.84 | 18 | 0.191 | 81 | 5.86 |
| v3.1 s1 | 26.0% | 13.1 | **0** | **200** | **0.000** (1 / 2,612) | 137 | 3.84 |
| v3.1 s2 | 28.5% | 13.3 | **0** | **200** | 0.105 | 62 | 5.20 |
| v3.1 s3 | 18.5% | 9.1 | 3.15 | 23 | 0.208 | 195 | 5.17 |

Shop sells come from the `events` records with phase "shop" (`sells.py`). Mid-blind sells come from `hand_events`,
which keeps the deep-dive council's split between the two.

- **Gone: never skipping.** At 5M, v3.1 s1 and s2 skipped in none of their 400 games. Every L copy skips 2.5 to 3.6
  times per game, as A2 does.
- **Spread: never selling in the shop.** L s1 and s3 made 7 shop sells in 3,987 visits. v3.1 had this habit in s1
  only. Every A2 copy sells 0.11 to 0.31 times per visit. These two L copies buy fewer jokers, 3.5 to 3.75 per game
  against 4.4 to 8.0. They end most games with 5 jokers (156 and 140 of 200 games), so a full board blocks new joker
  buys and they do not sell to make room.
  - L sK and v3.1 sK share the training seed, but their games differ from the first rollout: the LayerNorm changes the
    starting policy (first logged update, s1: BuyCard share 0.00084 against 0.00025). So the habit coming back in s1
    is not the same trajectory replayed.
  - In training, s3's SellJoker action share fell steadily, from 0.015 at 1.0-1.5M to 0.004 at 4.5-5M. The habit was
    still forming at 5M.
  - The deep-dive council proposed a copy-collapse stop rule of "< 0.05 shop sells per visit"
    (`advisor/v3_31_deepdive_council_neon.md` line 87). It was never adopted for this test, but under it 2 of L's 3
    copies would count as collapsed.
- **The best copy is the one that sells.** L s2 has the highest Ante 5 Boss share, the only win, the most shop sells
  (0.43 per visit) and the most joker buys (8.0 per game). Within L the two non-selling copies are the middle
  and the worst. In v3.1 the non-selling s1 was the middle copy. The link between selling and winning is a correlation across six copies, not a
  test.
- **Wins:** L 1, A2 2, v3.1 1, out of 600 each. Wins cannot judge 5M.

### Boss-specific hand play (`boss_play.txt`, `curve_bosses.csv`)

- **The Needle (one hand only).** Mean discards before the single hand: L 0.38, A2 0.51, v3.1 0.50. Losses: L 27/94,
  A2 28/95, v3.1 31/92. At 5M even A2 barely discards before The Needle. The deep-dive gap (A2 1.34 against v3.1 0.25
  at Antes 4-6) was measured at 30M. **It cannot be judged at 5M.** L dies with discards left in 26 of its 27 Needle
  losses, which matches the deep-dive pattern, but so does A2 (26 of 28).
- **Other Bosses.** Loss rates against A2 over all encounters, all antes pooled, as unadjusted Fisher tests across
  about 22 Bosses:
  - L is worse on The Eye (24/71 against 8/63, p = 0.005) and The Mouth (39/124 against 26/129, p = 0.045).
  - L is better on The Wheel (7/105 against 22/112, p = 0.005) and The Manacle (12/161 against 25/166, p = 0.036).
  - The Serpent: L 17/30, A2 18/31, v3.1 19/25.
  - Effects of the same size go both ways, so none survives a correction for multiple tests. Treat them as
    exploratory, not as evidence that a boss-specific weakness remains or has gone.

### v3.1's failure signs at 5M

| Sign (deep dive) | In L at 5M |
|---|---|
| Latent the heads read grows without limit | **Gone** (bounded at about 1.1 RMS) |
| approx_kl / clip fraction high and rising | **Lower (approx_kl −23%, 42% of the gap to A2 closed) and no longer rising** (still 1.7 and 1.2 times A2's) |
| Head tanh saturation | Not v3.1-specific at 5M (shop head: A2 0.74, v3.1 0.75, L 0.42) |
| Training ante stalls after 2-3M | **Gone** (level with A2) |
| Ante 5 Boss share below A2's at 5M | **Gone** (−1.3 points, CI includes 0) |
| s2 never skips | **Gone** (every copy skips) |
| s1 never sells in the shop | **Remains, now in 2 of 3 copies** |
| Needle discards | Cannot judge at 5M |
| Shop head reads the game only through the latent | **Unchanged by design** (arm S tests this) |

## 4. What makes the result weaker (no blocker found)

1. **The copy spread on bar 2** (sd 10 points), and three copies at one checkpoint. The hypothesis already calls this
   "directional only".
2. **No data from 5M to 10M.** This is where A2 and v3.1 separated hardest on the curve games: Ante 5 Boss share at
   10M was A2 53.7% against v3.1 34.3% (`jobs/v3a2/run/eval/curves/v3_0_short_10027008_dev200/summary.json`,
   `jobs/v31/run/eval/curves/v3_1_10027008_dev200/summary.json`). v3.1 led A2 on training ante until 2.5M too. L has
   shown it is level at 5M, not that it stays level.
3. **The skip confound** (section 3). L differs from v3.1 in skip habits as well as network scale. The two cannot be
   separated, but this does not threaten the gate, because the Ante 5 Boss measure does not count skipped blinds.
4. **The no-sell habit in two copies** is the main behavioural risk for the 15M bar. At 15M, A2's copies won 10, 17 and
   10 games (37 in all). v3.1's s1, which never sells, won 3 there.
5. **I could not check** what goes into `v2_digest`, and I ran no new evaluation games, as the brief asked. The probe
   states come from 6 deals that one L copy played, so its numbers describe those states only.

## 5. What next: options for the owner

**Option A, recommended: continue L to 15M with a curve point at 10M read during the run.** Extend L from 5M on the
same 30M schedule. Keep the pre-registered 15M bar: 30 or more wins of 600 (A2 37, v3.1 9).

Cost: the first 5M took 609.3 minutes per copy, including the pause from 17:57 to 00:31 SGT (394 minutes), so about
215 minutes of training (`logs/v3_1L_s1.1216_171453.n1.log`, last line). 10M more is about 7.2 hours with 3 copies
running side by side, at the same speed and with nothing else training. That fits one 23:00-08:00 window with little
room to spare, and it cannot share the night with arm S or with A2.

Add three tripwires at 10M. Fix them before the launch; the values below are proposals.
- The Ante 5 Boss share on the 600 curve games at 10M is 45% or more pooled. That is halfway between v3.1's 34% and
  A2's 54% at 10M. Below it, stop, and the nights go to A2.
- approx_kl over (9.5M, 10M] stays at or below 0.025 in at least 2 copies, i.e. not rising the way v3.1's did. Above
  it, flag it and look before continuing.
- Shop sells per visit for each copy, from that point's `results.json`. Report the number of copies below 0.05. This is
  a diagnostic, not a stop rule, unless the owner wants it to be one.

Reasons for A:
- It passed both pre-registered bars.
- It is the first entity-network variant that is level with A2 at a matched step, and the result is paired on the same
  deals.
- The change it tests did measurably what it was meant to.
- A 10M point catches the failure v3.1 showed in time, which the deep dive's post-mortem asked for. L's own 600-game curve
  evaluation took about 2 minutes (`logs/supervisor.log`, 19:25:08Z to 19:27:28Z), so it costs little compute.

**Option B: wait for arm S's gate, then decide.** The hypothesis says the owner chooses if both arms pass. L leaves the
shop habit and the shop head's narrow view unchanged, and that is exactly what S changes. If S passes, an L+S run
could be the better candidate than either arm alone. That makes it a new recipe, which needs its own 5M check. If S
fails, go back to A. S is training now, so this costs at most a few hours of waiting.

**Option C: drop L, and give every night to A2.** This is defensible only if the owner judges the bar 2 margin (0.7
copy-standard-errors) too thin to justify a night. It gives up the only evidence so far that the entity network can
match A2.

**Not recommended:** adding seeds at 5M to tighten bar 2. It costs about as much as reading the 10M point and says less
about the question that matters: whether L holds level past 5M.

Recommendation: **A, with B's check folded in.** If S's gate is out before L's continuation launches, put L+S to the
owner as an alternative to it. Either way, the 10M point is read during the run, not after it.
