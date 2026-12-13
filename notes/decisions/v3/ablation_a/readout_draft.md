# Ablation A and the v3 learning curves: draft readout (14 Dec 2026, about 05:10 SGT)

Draft by the Mac home thread for the council (Astra, Opus, Neon) and then the owner. Exploratory track: the reading
rule is the one `hypothesis.md` fixed before launch. Every number below names its file. Deals: V3_DEV
(1,100,000-1,100,999), greedy, arm V3AO1, `scripts/v3_eval.py`, code e89087c3 for both recipes.

## Verdict

**Under the pre-registered rule, the myopic settings are better.** Ablation A (gamma 0.99, GAE lambda 0.95, legacy
reward; everything else as v3.0) won **347 of 3,000** V3_DEV games (**11.6%**, Wilson 95% 10.5-12.8%), against v3.0's
**249 of 3,000 (8.3%)**. That is +3.3 points pooled, and **all 3 paired copies are higher**. The rule ("at least 2-3
points higher, with at least 2 of 3 copies higher: v3.1 takes them") is met.

**But the ablation bundles three changes, and the result cannot say which one did it**: the shorter horizon (gamma,
lambda), the reward's win and step terms (win +10 vs +25, step -0.02 vs 0), and the **skip penalty**. Under the legacy
reward a skipped blind pays nothing, ever (`ADVICE.md` section 1, item 5: "still punishes skipping by -1.0 directly"),
while v3's reward catches the skipped slot's credit up on the next beaten blind. The myopic copies **never skip**
(0.000 skips per game in all three copies), while v3.0 skipped 2.7 per game (s1 2.9, s2 1.7, s3 3.6). So the gain
could come from the horizon, from not skipping, or from both. The copy pattern leans toward skipping: the v3.0 copy
that skipped most (s3, 3.6) gained most (+5.9 points), the one that skipped least (s2, 1.7) gained least (+1.1). Three
points are not a test.

## Numbers

### Finals on 1,000 deals per copy (`data/v3/v3_dev_eval.csv`; summaries `data/v3/v3_0_30M_V3_DEV_summary.json`, `data/v3/v3_0_myopic_30M_V3_DEV_summary.json`)

| Copy | v3.0 wins | Ablation A wins | Won by Ablation A only | Won by v3.0 only | Sign test p | Skips per game (v3.0 / A) |
|---|---:|---:|---:|---:|---:|---|
| s1 | 66 (6.6%) | 94 (9.4%) | 80 | 52 | 0.018 | 2.89 / 0 |
| s2 | 118 (11.8%) | 129 (12.9%) | 90 | 79 | 0.44 | 1.67 / 0 |
| s3 | 65 (6.5%) | 124 (12.4%) | 109 | 50 | 3.3e-6 | 3.59 / 0 |
| Pooled | 249 (8.3%) | 347 (11.6%) | 279 | 181 | 5.7e-6 | 2.72 / 0 |

Paired by deal and by training seed (copy sK of each recipe saw the same training deal stream); source
`notes/decisions/v3/ablation_a/paired.json` (`paired.py`). The pooled sign test treats 3,000 deal-copy pairs as
independent; the copies are only 3, so the honest unit for "the recipe is better" is still the copy (3 of 3 higher;
copy sd 1.9 points for A, 3.0 for v3.0).

**Progress measure.** Mean blinds (18.92 vs 14.72) is not comparable: a skipped blind is never counted as beaten, and
v3.0 skips. The share of games that beat each Ante's Boss is (pooled, Antes 1-8):

| | A1 | A2 | A3 | A4 | A5 | A6 | A7 | A8 (win) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| v3.0 | 96.9% | 94.5% | 92.9% | 87.5% | 72.2% | 49.8% | 26.5% | 8.3% |
| Ablation A | 98.4% | 96.5% | 95.2% | 90.0% | 73.0% | 51.4% | 28.8% | 11.6% |

The highest Ante whose Boss was beaten rises by +0.11, +0.12 and +0.26 Antes per game (s1-s3, paired SE about 0.07).
Both recipes still lose most runs at Antes 5-7.

**Integrity** (both recipes): 0 dead ends, truncations, forced shop exits and masked moves; `scripts/ao_check.py` PASS
on both outputs (A: 56,295 AO1 firings, 3,170 reorders; v3.0: 43,911 and 4,754).

### Shop behaviour (pooled, per game; same summaries)

| | v3.0 | Ablation A |
|---|---:|---:|
| Packs opened | 12.1 | 6.9 |
| of which Standard / Arcana / Spectral | 1.45 / 1.38 / 0.25 | 0.04 / 0.07 / 0.007 |
| Buy-and-use (mostly Planets) | 5.5 | 3.7 |
| Vouchers redeemed | 0.29 | 1.16 |
| Median cash entering an Ante 8 shop | $23 | $50 |

Ablation A opens fewer packs, nearly drops Standard, Arcana and Spectral packs (so the Immolate softlock route is
almost never reached), buys four times as many vouchers and keeps more money.

### Learning curves (first 200 V3_DEV deals per copy, 600 games per point; `curve_table.md`)

| Steps | v3.0 win rate | A win rate | v3.0 mean blinds | A mean blinds |
|---|---:|---:|---:|---:|
| 5.0M | 0.0% | 0.0% | 9.52 | 13.55 |
| 10.0M | 0.0% | 1.7% | 8.70 | 15.27 |
| 15.0M | 1.3% | 4.7% | 9.60 | 17.11 |
| 20.0M | 3.2% | 6.8% | 12.17 | 17.75 |
| 25.0M | 6.5% | 10.7% | 13.04 | 18.72 |
| 30M | 8.3% | 13.7% | 14.75 | 18.96 |

(Mean blinds again understate v3.0 because of skips.) Ablation A learns faster from the start and stays ahead at every
point; neither curve is flat at 30M. From 25M to 30M v3.0 gained +1.8 points and A +3.0 on these 600 games (95%
interval about ±2-3 points at these rates), while the learning rate and entropy coefficient annealed to their floors.
"Still rising at 30M" is a reading, not a proof of what more steps would give.

End-of-training diagnostics (last logged update; `jobs/v3/run/logs/v3_0_s*.resume2.log`,
`jobs/v3a/run/logs/v3_0_myopic_s*.s0839.log`): entropy loss v3.0 -1.02 / -1.15 / -0.98, A -0.73 / -0.62 / -0.53 (A's
policy is more decided); explained variance v3.0 0.76 / 0.75 / 0.83, A 0.82 / 0.88 / 0.90 (a shorter horizon is an
easier value target); approx KL 0.0016-0.0042, clip fraction 0.008-0.021 for all.

## What it does and does not mean

- It means the v3.0 recipe's long horizon and skip-neutral reward did **not** carry its gain over the old learned
  shops: the same network with the old reward and horizon does better on these deals. The gain came from what the
  network sees and can do (the observation, actions and shop-aware critic), and the myopic settings add to it.
- It does not say whether the horizon or the skip behaviour is responsible. That decides what v3.1 should use: if
  skipping is the harm, v3.1 could keep the long horizon and fix how skipping is learned; if the horizon is the harm,
  v3.1 takes gamma 0.99 / lambda 0.95.
- It is V3_DEV only, the development block, used for every v3 decision so far. The confirmation blocks and the panel
  are kept for a frozen recipe.
- Procedure: Ablation A was killed from outside twice (at about 0.39M and 0.52M steps) and resumed exactly from
  checkpoints (sha256 against `artifacts.jsonl`; `night2_launch_log.tsv` rows A4-A8); the last segment ran 737,280 to
  30M steps with no stop.

## Next pass: coordinator's proposal for the council to test

The owner's decisions require the softlock-as-loss change and the skip-tag logging (both on `main`). Two candidates:

1. **v3.1 on the myopic settings** (the rule's literal outcome): gamma 0.99, lambda 0.95, legacy reward, plus the main
   changes. Risk: it bakes in "never skip" through the reward, which `ADVICE.md` called a penalty to remove.
2. **Ablation A2, splitting the bundle**: v3.0's v3 (skip-neutral) reward with gamma 0.99 / lambda 0.95. If it matches
   Ablation A, the horizon did it and skips are harmless; if it falls back towards v3.0 while still skipping, the skip
   behaviour is the harm. One night (3 copies x 30M on this Mac).

Coordinator's lean: candidate 2 first, as it decides v3.1's horizon and reward on evidence, and it reuses the v3.0
code with the main fixes; the entity network (v3.1) is built in the daytime meanwhile.
