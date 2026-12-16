# Arm S (v3.1 + A2-style direct shop context) at 5M: independent evaluation

Analyst 1, 17 Dec 2026. Read-only; every number below comes from a script in this folder or a file it names.

## Summary (10 lines)

1. Bar 1 (training ante ≥ 3.65 in 2 of 3 copies) **FAILS**: 3.46 / 3.54 / 3.54, 0 of 3; best copy 0.11 below the bar, about 5 times the window noise.
2. Bar 2 (Ante 5 Boss beaten ≥ 30% of 600 curve games) **FAILS**: 145 of 600 = 24.2% (95% interval 20.9-27.7%); copies 18.0 / 26.5 / 28.0%; 0 wins.
3. On the same 200 deals S matches plain v3.1 (Ante 5 Boss −0.2 points, deal interval −4.3 to +4.0) and trails A2 by 11.2 points (−16.0 to −6.2).
4. The change engaged. Swapping in another state's direct inputs, with the latent held fixed, changes S's greedy shop choice in 34-39% of states. Through that path alone, money moves the choice in only 5-10%. The latent is untouched: RMS 2.5-2.8, against v3.1's 2.3-2.4 and A2's 1.3-1.5.
5. The shop behaviour did not move measurably towards A2. S's sells and joker buys at Ante 4-6 differ from v3.1's by less than the copy-to-copy spread that L shows without any shop change. S opens fewer packs than A2 and skips less.
6. Learning dynamics did not change: approx_kl 0.028 and clip fraction 0.14 at 5M equal v3.1's (A2 0.013, 0.10). The ante curve flattens from 2M as v3.1's did (+0.08 per 1M over 2-5M; A2 +0.27).
7. Of v3.1's 5M failure signs, "s2 never skips" is gone in S, but it is also gone in arm L. "s1 almost never sells" remains in greedy play (S s1 0.017 joker sells per Ante 4-6 visit, A2 s1 0.160), though sampled training play sells at A2's rate. High KL and the plateau remain.
8. S loses more Bosses at Ante 4 than any of the four recipes (25.1% against A2 15.4%, v3.1 21.9%). The Mouth, The Wall and The Needle end most runs.
9. No trust problem found: the flag is on in all 3 manifests, the evaluated models' sha256 match the final.zip files, all 12 copies played the same 200 deals, and arm L passed through the same pipeline.
10. Recommendation: **drop S**, as hypothesis.md prescribes for a failing arm. Do not continue it to 15M, and do not add it to L's continuation; the S data give no reason to.

## Terms used

- **Training ante**: the mean ante reached in the last 200 finished training games, logged after every rollout (8,192
  steps). Training games use *sampled* play (actions drawn from the policy's probabilities).
- **Curve games**: 200 V3_DEV deals (seeds 1100000-1100199) per copy, played *greedily* (always the most probable
  action), 600 games per recipe.
- **approx_kl**: how far one training update moved the policy's action probabilities. **Clip fraction**: the share of
  decisions where an update tried to move a probability by more than 20%, so PPO's brake engaged.
- **Latent**: the actor trunk's 256-number summary of the game that every head reads. In v3.1 the shop head reads
  only this; arm S adds `global`, the joker and consumable rows, the pooled held-joker embeddings and pooled offers.
- **Wilson interval**: a 95% interval for a proportion. **Bootstrap over deals**: resample the 200 deals with
  replacement 4,000 times to get an interval for a paired difference. It covers deal luck, not copy-to-copy spread.
- **Total variation (TV)**: half the summed absolute difference between two probability distributions; 0 means
  identical, 1 means no overlap.

## Files

| File | What it is |
|---|---|
| `extract_games.py` | Reads the curve games' `ckpt/*.jsonl` for S, L, A2 (5,013,504 steps), v3.1 (5,013,504); writes `games.csv`, `ante.csv`, `bosses.csv`, `buys.csv` |
| `analyze_games.py` → `games_tables.md`, `shop_per_visit.csv` | Gate bar 2, paired comparisons, shop, cash, skips, buys, Bosses, The Needle |
| `training_curves.py` → `training_tables.md`, `training_bins.csv` | Bar 1 and the 0-5M training curves, parsed with `kl_analysis/parse_logs.series` as `gate_5m.py` does |
| `buy_mix_noise.py` → `buy_mix_noise.txt` | Noise floor for the joker-buy mix |
| `probe_shop.py` → `probe_shop.txt` | Loads S, v3.1 and A2 at 5M on CPU, 217 shop states: context split and cash sweep |
| `probe_shop2.py` → `probe_shop2.txt` | Same states: S's direct path isolated, money encodings checked, latent size of all three |

Scripts run with `jobs/v31t/run/.venvs/py-v31run/bin/python` under `nice -n 10`, 4 processes at most.

## 1. Gate

### Bar 1: training mean ante, window (4.5M, 5.0M]

From `training_tables.md` (61 logged updates per copy in the window):

| Recipe | s1 | s2 | s3 | mean ± sd | copies ≥ 3.65 |
|---|---|---|---|---|---|
| A2 | 3.752 | 3.886 | 3.871 | 3.836 ± 0.074 | 3 |
| v3.1 | 3.461 | 3.470 | 3.421 | 3.451 ± 0.026 | 0 |
| L | 3.824 | 3.948 | 3.812 | 3.862 ± 0.075 | 3 |
| **S** | **3.459** | **3.540** | **3.541** | **3.513 ± 0.047** | **0** |

These match `jobs/v31t/run/logs/gate_5m_v3_1S.txt` to two decimals. **FAIL.**

How sure:
- **Window noise is small.** Consecutive logged values share about half their 200 games, so I took every second
  reading for a standard error: 0.020-0.023 for S's copies. The two half-windows agree within 0.02 (3.47/3.45,
  3.55/3.53, 3.54/3.54). The window before, (4.0M, 4.5M], reads 3.47 / 3.60 / 3.52; no copy reaches 3.65 there either.
- **Distance to the bar.** The best copies (s2, s3) sit 0.11 below 3.65, about 5 standard errors. The copy spread
  (sd 0.047) is smaller than A2's or L's. Every S copy lies below every A2 and every L copy.
- S's mean is 0.06 above v3.1's. Three copies against three cannot separate that from copy luck.

### Bar 2: Ante 5 Boss beaten in the 600 curve games

Recomputed from the raw `blinds` stream (a Boss beaten at Ante 5, or a win) in `games_tables.md`. Every copy of all
four recipes matches `summary.json` `ante_boss_beaten["5"]` exactly.

| Recipe | s1 | s2 | s3 | pooled (Wilson 95%) | wins |
|---|---|---|---|---|---|
| A2 | 0.285 | 0.390 | 0.385 | 0.353 (0.316-0.392) | 2 |
| v3.1 | 0.260 | 0.285 | 0.185 | 0.243 (0.211-0.279) | 1 |
| L | 0.345 | 0.440 | 0.235 | 0.340 (0.303-0.379) | 1 |
| **S** | **0.180** | **0.265** | **0.280** | **0.242 (0.209-0.277)** | **0** |

**FAIL**, 5.8 points below the 30% bar. The upper end of the interval is still 2.3 points short. No S copy reaches 30%.

Paired by deal (all 12 copies played the same 200 deals; per-deal mean over the 3 copies, S minus reference):

| Comparison | Ante 5 Boss difference | 95% deal bootstrap |
|---|---|---|
| S − A2 | −0.112 | −0.160 to −0.062 |
| S − v3.1 | −0.002 | −0.043 to +0.040 |
| S − L | −0.098 | −0.140 to −0.058 |

On the outcome that matters, S is indistinguishable from v3.1 at 5M. By training seed (the copies share deal
streams, not every initial weight, because S's shop head has a different shape): s1 0.180 against v3.1 s1 0.260,
s2 0.265 against 0.285, s3 0.280 against 0.185. Two twins are worse and one is better, so copy luck dominates.

## 2. Did the change do what it was meant to?

### It engaged (measured)

From `probe_shop.txt`: S s1 played 12 deals greedily, giving 217 shop-phase states. Each S copy's shop-head context
projection was split into the latent block and the direct block:

| Copy | W_latent·latent: RMS / spread across states | W_direct·direct: RMS / spread across states | direct path only: another state's inputs (TV, greedy changed) | direct path only: $8 → $65 (TV, greedy changed) |
|---|---|---|---|---|
| s1 | 4.05 / 2.76 | 2.77 / 0.92 | 0.284, 39% | 0.052, 4.6% |
| s2 | 3.74 / 2.87 | 2.71 / 0.93 | 0.284, 34% | 0.088, 9.7% |
| s3 | 4.62 / 3.12 | 3.03 / 0.86 | 0.263, 36% | 0.062, 8.8% |

(`probe_shop.txt`, `probe_shop2.txt`.) "Spread across states" is the standard deviation over the 217 states, RMS over
the 64 units. It removes the part of the direct block that is constant from state to state and acts like a bias.
"Direct path only" patches `shop_context` so that only the shop head's direct inputs see the other state or the
swept money, while the trunk, the latent and the shop rows see the real state. The masks stay at the real state's
legality.

The direct-input weights grew from an initial RMS of 0.022 (PyTorch's default init; `_head` in
`scripts/v31_policy.py` lines 193-199 sets no other) to 0.036-0.037. The latent weights grew to 0.047-0.048. The
varying part of the direct block is about 0.3 times the latent's. Yet replacing it with another state's changes the
greedy shop choice in a third of states, so the shop head depends on its new inputs. The money signal through that
path is weak: 5-10% of choices change between $8 and $65.

**Latent size** (hypothesis.md diagnostic, same states; `probe_shop2.txt`): RMS per number S 2.74 / 2.53 / 2.77,
v3.1 2.41 / 2.29 / 2.37, A2 1.40 / 1.51 / 1.31 (A2's latent has 128 numbers, v3.1's 256). Arm S leaves the latent
growth in place; S's is slightly larger than v3.1's.

**Cash sweep.** On the same 217 states I set the money inputs (`global[12]`, `[229]`, `[233]`, the deep dive's neon
probe indices; `2**global[12] − 1` gives whole dollars on every state, and `global[229]` equals
`min(dollars // 5, 5) / 5` on all 217. `global[233]` matches neither formula the probe's comment offers on most
states, so the $8 and $65 values set there may be off) to $8 and to $65. I then
measured how far each model's shop action distribution moved:

| Recipe | s1 | s2 | s3 | mean TV |
|---|---|---|---|---|
| A2 (5M) | 0.151 | 0.211 | 0.150 | 0.171 |
| v3.1 (5M) | 0.046 | 0.060 | 0.106 | 0.071 |
| S (5M) | 0.078 | 0.158 | 0.106 | 0.114 |

The greedy shop action changed in 9-22% of states for S, 4-15% for v3.1 and 21-27% for A2. S reads money more
strongly than v3.1 and less than A2. Most of that comes through the trunk, not the new path (table above). Limits: the states come from S s1's own early-game play (median $10), only 12
deals, and the sweep changes the trunk's input too, so it measures the whole actor, not the shop head alone.

### Shop behaviour moved only part of the way to A2 (measured)

Per shop visit, shop phase only (pack-phase actions counted apart), from `shop_per_visit.csv`. Ante 4-6 is where the
Ante 5 Boss is won or lost. Visits are grouped by the ante the shop shows. Per-visit rates avoid crediting a copy for
simply surviving longer.

| Ante 4-6, per visit | A2 s1 / s2 / s3 | v3.1 s1 / s2 / s3 | L s1 / s2 / s3 | S s1 / s2 / s3 |
|---|---|---|---|---|
| visits | 901 / 1011 / 968 | 1022 / 1037 / 761 | 1028 / 1086 / 877 | 807 / 898 / 940 |
| joker buys | 0.26 / 0.49 / 0.35 | 0.10 / 0.23 / 0.41 | 0.15 / 0.60 / 0.12 | 0.14 / 0.31 / 0.38 |
| joker sells | 0.160 / 0.429 / 0.251 | 0.001 / 0.146 / 0.265 | 0.002 / 0.530 / 0.001 | 0.017 / 0.227 / 0.286 |
| consumable sells | 0.008 / 0.035 / 0.072 | 0.013 / 0.003 / 0.007 | 0.012 / 0.037 / 0.033 | 0.010 / 0.010 / 0.004 |
| rerolls | 0.23 / 0.55 / 0.68 | 0.34 / 0.39 / 0.56 | 0.37 / 0.57 / 0.29 | 0.40 / 0.40 / 0.48 |
| packs opened | 0.75 / 0.29 / 0.67 | 0.61 / 0.41 / 0.49 | 0.67 / 0.45 / 0.48 | 0.25 / 0.32 / 0.39 |

At Ante 1-3, joker buys per visit are A2 0.70 / 0.75 / 0.73, v3.1 0.43 / 0.52 / 0.70, S 0.57 / 0.64 / 0.67, and L
0.62 / 0.79 / 0.59.

Entry cash at Ante 4-6 shops (`visits[].dollars_in`):

| | A2 | v3.1 | L | S |
|---|---|---|---|---|
| median $ (s1 / s2 / s3) | 22 / 15 / 12 | 16 / 30 / 14 | 29 / 32 / 30 | **40 / 27 / 22** |
| share at $60 or more | 0.10 / 0.09 / 0.04 | 0.07 / 0.19 / 0.06 | 0.16 / 0.16 / 0.16 | **0.25 / 0.16 / 0.11** |

Skips (share of Small and Big blinds skipped; `mech.skips`):

| | A2 | v3.1 | L | S |
|---|---|---|---|---|
| skip share | 0.39 / 0.33 / 0.28 | 0.00 / 0.00 / 0.35 | 0.35 / 0.24 / 0.35 | 0.29 / 0.27 / 0.23 |
| skips per game at Ante 4-6 | 0.66 / 0.61 / 0.78 | 0 / 0 / 0.60 | 0.60 / 0.46 / 0.65 | 0.37 / 0.68 / 0.34 |
| games with no skip (of 200) | 4 / 12 / 18 | 200 / 200 / 23 | 10 / 28 / 19 | 46 / 49 / 43 |

What S buys (`buys.csv`, `buy_mix_noise.txt`): the joker mix differs from A2's by TV 0.213 (mean over the 9 copy
pairs), against 0.237 for v3.1, 0.205 for L, and 0.170 between A2's own copies. The top-12 lists share most keys
(Abstract, Gros Michel, Banner, Misprint, Raised Fist, Swashbuckler). S pays more per joker than A2 ($4.39 against
$3.88), as v3.1 ($4.55) and L ($4.19) do.

Reading:
- **Toward A2, weakly:** joker sells and buys at Ante 4-6 in s2 and s3 sit at or inside A2's range, and are higher
  than v3.1's twin copies in s1 and s2. But v3.1 s3 was already inside A2's range. Arm L, with no shop change, spans
  0.001 to 0.530 sells per visit across its copies. The S − v3.1 differences are well inside that spread. Every S
  copy skips, unlike v3.1 s1 and s2.
- **Not toward A2, or away from it:** S opens the fewest packs at Ante 4-6 (0.25-0.39 against A2's 0.29-0.75).
  Its skip share is below A2's in every copy (0.23-0.29 against 0.28-0.39), and about a quarter of its games
  never skip (43-49 of 200, against A2's 4-18). S s1 enters a quarter of its Ante 4-6 shops with $60 or more, while
  A2 does so in 4-10%. Interest stops at $25 held, so money above that earns nothing until spent (game rule).
- **Not specific to S:** arm L, with no shop change, moves the buy mix as close to A2's, sells as much (in s2) and
  also skips in every copy. The buy mix of S is no closer to A2's than L's is. L also carries more cash than A2
  (medians $29-32, 16% of visits at $60 or more) and passed, so the cash level does not separate pass from fail.

Measured: the shop head now depends on its direct inputs, and its response to money grew a little. Measured: its
buy, sell, reroll and skip rates did not move towards A2's by more than copy-to-copy noise.

## 3. Learning pace and behaviour against A2 and v3.1

### Training ante, 0-5M (mean of 3 copies, range in brackets; `training_tables.md`)

| Steps | A2 | v3.1 | L | S |
|---|---|---|---|---|
| 1.0M | 2.58 (2.54-2.61) | 2.54 (2.47-2.60) | 2.56 (2.49-2.66) | 2.60 (2.53-2.69) |
| 2.0M | 3.04 (2.93-3.18) | 3.29 (3.17-3.41) | 3.27 (3.22-3.29) | 3.26 (3.22-3.28) |
| 3.0M | 3.42 (3.34-3.51) | 3.34 (3.28-3.40) | 3.53 (3.46-3.66) | 3.34 (3.31-3.37) |
| 4.0M | 3.72 (3.57-3.85) | 3.48 (3.38-3.52) | 3.69 (3.61-3.80) | 3.47 (3.38-3.53) |
| 5.0M | 3.84 (3.75-3.89) | 3.45 (3.42-3.47) | 3.86 (3.81-3.95) | 3.51 (3.46-3.54) |

S follows v3.1's curve: an early lead to 2M, then a plateau. Gain from 2M to 5M per 1M steps: A2 +0.27, L +0.20,
v3.1 +0.05, S +0.08.

### Update size (approx_kl / clip fraction, per copy, 1M bins)

| Steps | A2 | v3.1 | L | S |
|---|---|---|---|---|
| 2M kl | 0.013 / 0.014 / 0.013 | 0.020 / 0.020 / 0.022 | 0.018 / 0.020 / 0.019 | 0.019 / 0.019 / 0.020 |
| 5M kl | 0.013 / 0.014 / 0.014 | 0.030 / 0.026 / 0.031 | 0.022 / 0.022 / 0.024 | 0.028 / 0.028 / 0.029 |
| 5M clip | 0.093 / 0.100 / 0.099 | 0.139 / 0.134 / 0.145 | 0.114 / 0.115 / 0.111 | 0.147 / 0.138 / 0.140 |

S's updates are as large as v3.1's. The deep dive measured that shop and pack decisions carried 62-71% of v3.1's KL
gap from 5M on. Giving the shop head direct inputs did not shrink that gap. Measured: the KL did not fall. Inferred:
the excess movement comes through the latent, which S still feeds to the shop head at full weight (section 2: the
latent block remains the larger and more variable part of the context, and the latent is as large as v3.1's).

### Curve-game outcomes beyond the bar

Mean ante at game end in the 600 curve games (`games_tables.md`): A2 4.82 / 5.01 / 5.04, v3.1 4.84 / 4.92 / 4.55,
L 5.12 / 5.25 / 4.74, S 4.51 / 4.84 / 4.82 (pooled 4.96, 4.77, 5.04, 4.72). Wins: A2 2, v3.1 1, L 1, S 0.

Boss loss rate per Boss played (pooled copies; losses / played):

| | Ante 3 | Ante 4 | Ante 5 | Ante 6 |
|---|---|---|---|---|
| A2 | 4.2% (23/547) | 15.4% (77/501) | 39.3% (137/349) | 58.9% (93/158) |
| v3.1 | 4.7% (26/551) | 21.9% (107/489) | 50.3% (148/294) | 53.5% (53/99) |
| L | 3.6% (20/555) | 15.4% (80/519) | 41.6% (146/351) | 48.0% (71/148) |
| S | 4.2% (23/552) | **25.1%** (126/502) | 47.3% (130/275) | 62.1% (59/95) |

The Ante 4 Boss share beaten is S 0.625 pooled (0.565 / 0.660 / 0.650), against A2 0.707, v3.1 0.637 and L 0.730.
S's gap opens one ante earlier than the bar measures. Bosses that ended most S runs at Ante 4-6 were The Mouth
(28 losses of 48 played), The Wall (27/38), The Needle (26/38), The Window (17/71), The Wheel (17/43) and The Psychic
(17/31).

**The Needle** (one hand only), every encounter in the curve games:

| | played | lost | mean discards used | share using no discard | discards left at a loss |
|---|---|---|---|---|---|
| A2 | 95 | 28 (29%) | 0.51 | 0.73 | 3.21 |
| v3.1 | 92 | 31 (34%) | 0.50 | 0.70 | 3.26 |
| L | 94 | 27 (29%) | 0.38 | 0.77 | 3.56 |
| S | 98 | 38 (39%) | 0.66 | 0.64 | 2.97 |

At 5M, A2 does not yet discard before The Needle either (0.51 against v3.1's 0.50). The deep dive's contrast
(0.25 against 1.34) is a 30M finding, so it is not a 5M failure sign. S loses The Needle most often, but 38 against
28 losses from about 95 encounters is within chance (two-proportion difference 9.3 points, standard error
about 6.8 points).

### v3.1's failure signs at 5M: gone or still there

I recomputed v3.1 at 5M rather than taking the deep dive's 10-30M figures.

| Sign | v3.1 at 5M | S at 5M | Verdict |
|---|---|---|---|
| s1 almost never sells | 0.000 / 0.001 sells per visit (Ante 1-3 / 4-6) | 0.002 / 0.017 | **Remains** in S s1's greedy play. In sampled training play the SellJoker share at 5M is S s1 0.0115, v3.1 s1 0.0101, A2 s1 0.0096 (all phases, so pack-phase sells included), so the copy can sell. Its most probable action rarely is a sell. L s1 and L s3 show the same, so the habit is not tied to the shop's inputs |
| s2 never skips | s1 and s2: 0 skips in 200 games | every copy skips (23-29% of chances) | **Gone**, but also gone in L. In training, S s2 and s3 nearly stopped skipping around 1.5-2M (skip share 0.0003 and 0.0004) and recovered by 3-4M (`training_tables.md`), so the collapse risk is still there |
| Large updates (KL 2x A2) | 0.026-0.031 | 0.028-0.029 | **Remains** |
| Plateau after 2M | +0.05 per 1M | +0.08 per 1M | **Remains** |
| Shop reads money weakly | cash sweep TV 0.07 | 0.11 (A2 0.17); direct path alone 0.05-0.09 | **Slightly better** |
| Large latent | RMS 2.3-2.4 | 2.5-2.8 (A2 1.3-1.5) | **Remains** |
| Weak late-Boss play | Ante 5 Boss loss 50% | 47%; Ante 4 worst of four recipes | **Remains** |

## 4. Trust checks

All measured:
- **Flag on, nothing else changed.** All three S manifests read `args.v31_shop_direct: true`,
  `effective.v3.shop_direct: true` and `effective.v3.latent_norm: false`. Against each v3.1 twin manifest the only
  differences are the flag, `timesteps` (5M against 30M), `keep_ckpt_at`, `run_name`, commits, and the
  `v31_policy` module hash. `schedule_steps` is 30,000,000 in both, so the learning rate at 5M is the same (0.000255
  in both logs).
- **Evaluated models.** `v3_eval.json` `model_sha256` equals the sha256 of each `final.zip` for s1-s3.
- **Same deals.** All 12 copies across the four recipes played exactly seeds 1100000-1100199, each once. There were
  0 dead ends and 0 masked actions taken.
- **Gate file.** My recomputation reproduces `gate_5m_v3_1S.txt` (ante, KL, clip, Ante 5 Boss share).
- **Pipeline control.** Arm L ran through the same supervisor, evaluator and gate script and passed. That argues
  against a broken pipeline that holds S down.
- **Step mismatch.** The reference curve points are at 5,013,504 steps and S's final is at 5,000,000. The difference
  is under 2 rollouts, and I ignore it.
- **Shared hardware.** Speed does not change per-step results (hypothesis.md).
- **One correction in my own extraction.** A Boss can recur after an effect sets the ante back (L s3, deal 1100038:
  Ante 5 Boss beaten, Ante 6, then Ante 5 again). My first pass kept the last outcome and undercounted that game.
  It now counts "beaten at least once", matching `summary.json`. S was unaffected.
- **Not checked.** Whether S's trunk and other non-shop initial weights equal its v3.1 twin's. The shop head's shape
  differs, so at least it differs. I also did not run new games beyond the 12-deal probe.

## 5. What next (the owner decides)

| Option | For | Against |
|---|---|---|
| **A. Drop S** (pre-registered reading for a failing arm) | Fails both bars by margins well outside window noise. Matches v3.1 deal for deal. KL and plateau unchanged | The shop head's new inputs are in use; that is set aside with the arm |
| B. Continue S to 15M (needs 30+ wins of 600) | None from the data: v3.1 reached 9 of 600 at 15M, and S tracks v3.1 | Costs about two thirds of a night on 3 copies for an arm the gate rejected |
| C. Add S's shop context to L's 15M continuation | A2 has both features; S's probe shows the shop head uses the new inputs | Outside the pre-registration. S gives no evidence of an outcome gain, and a combined run would lose L's single-change reading at 15M |
| D. Revisit the shop only after L's 15M point, if L's shop habits lag A2 then | Keeps L's test clean; S's code is built, launched once and can be switched on later | Delays any shop fix by one test cycle |

**Recommendation: A, with D as the later option.** Reasons:
1. The gate's two bars and the pre-registered reading both say drop. The margins are not borderline. The bar-1 gap
   is 5 standard errors on the best copy. The bar-2 interval tops out at 27.7%.
2. The change engaged (the shop head uses its new inputs), yet neither shop habits nor outcomes moved beyond copy
   noise. Learning dynamics (KL, clip, plateau) and the latent's size are unchanged. At 5M the shop's information
   gap is not what holds v3.1 back (inferred). Arm L, which changes only
   the latent's scale, passed on the same pipeline and lifted the curve to A2's. That fits the deep dive's rank-1
   explanation (inferred from two single-change arms at one point).
3. Adding S to L now would mix two changes in the run that should confirm L alone. If L's 15M games later show
   shop-specific weaknesses (low sells, idle cash at Ante 4-6), S's flag is a ready follow-up.
