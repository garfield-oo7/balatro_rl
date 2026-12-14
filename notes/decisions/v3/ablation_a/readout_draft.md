# Ablation A and the v3 learning curves: readout (14 Dec 2026, revised after the council, about 05:00 SGT)

Revised from the first draft (commit 6143dfea) after the council: GPT-6.3 Astra 8/10, Gemini 4 Neon 7/10, Claude Opus
5.5 6/10 (`notes/decisions/advisor/v3_curves_council_{astra,neon,opus}.md`). Every finding used here was checked
against the raw files by the coordinator (section "Council"). Exploratory track; the reading rule is the one
`hypothesis.md` fixed before launch (written before launch, committed 9 s after it). Deals: V3_DEV
(1,100,000-1,100,999), greedy, arm V3AO1, `scripts/v3_eval.py`, code e89087c3 for both recipes.

## Verdict

**The pre-specified rule is met: the myopic settings are better on V3_DEV.** Ablation A (gamma 0.99, GAE lambda
0.95, legacy reward; everything else as v3.0) won **347 of 3,000** games (**11.6%**) against v3.0's **249 of 3,000
(8.3%)**: +3.3 points pooled, **all 3 paired copies higher** (+2.8, +1.1, +5.9).

**How sure.** For these six trained models on these deals, the gain is solid: deal-clustered 95% interval +1.7 to
+4.9 points. For the recipe on new training seeds it is exploratory: the three copy differences give a paired t of
2.3 on 2 degrees of freedom (p about 0.15, 95% interval -2.8 to +9.3 points), and s2 on its own is not significant
(deal-level sign test p 0.44). The pooled sign test in the first draft (p 5.7e-6) treated 3,000 pairs as independent
and is dropped as headline evidence.

**What caused it is open.** The legacy reward differs from v3's in four ways at once, besides the horizon
(`native/.../obscompat.rs:88-92, 627-650` at e89087c3):

1. A skipped blind never pays its +1 (v3's ladder pays it when the next blind is beaten).
2. **A blind replayed after an ante-lowering voucher pays +1 again** (v3's ladder pays nothing until the old highest
   slot is passed; `test_hieroglyph_replay_pays_zero_until_the_old_maximum` pins that). Ablation A learned to use it: it redeemed Hieroglyph in 290, 307 and
   305 of 1,000 games per copy and Petroglyph 199 times in all; v3.0 redeemed neither. 96, 110 and 122 games per copy
   show more than 24 blinds beaten (maximum 30).
3. A step cost of -0.02 (v3: 0).
4. A win pays +10 (v3: +25).

## The replay loophole (to write up, AGENTS.md goal 2)

Under the legacy reward the agent buys Hieroglyph (lower the ante by one, lose a hand every round) in about 30% of
games and is paid again for the replayed blinds. It is not how A wins more: a win still needs the Ante 8 Boss, and
A's games **without** Hieroglyph won 9.9%, 13.6% and 12.7% per copy, against v3.0's 6.6%, 11.8% and 6.5%. Its
Hieroglyph games won less (8.3%, 11.4%, 11.8%); which games reach those shops is not random, so that is description,
not cause. It does inflate A's blind counts: **distinct blinds beaten** (each ante and slot once) are 17.58, 18.10
and 17.97 per copy (mean 17.88), against the reported 18.57, 19.13 and 19.05. v3.0's figure is unaffected
(14.39 / 16.11 / 13.66, every blind distinct) but understates its progress by its skips (2.72 per game): at most
17.44 slots passed. On blind slots passed the recipes are within about 0.4.

## Numbers

### Finals on 1,000 deals per copy

Sources: `data/v3/v3_dev_eval.csv`, `data/v3/v3_0_30M_V3_DEV_summary.json`,
`data/v3/v3_0_myopic_30M_V3_DEV_summary.json`, `notes/decisions/v3/ablation_a/paired.json` (`paired.py`).

| Copy | v3.0 wins | A wins | Won by A only | Won by v3.0 only | Skips per game (v3.0 / A) | Hieroglyph games (A) |
|---|---:|---:|---:|---:|---|---:|
| s1 | 66 (6.6%) | 94 (9.4%) | 80 | 52 | 2.89 / 0 | 290 |
| s2 | 118 (11.8%) | 129 (12.9%) | 90 | 79 | 1.67 / 0 | 307 |
| s3 | 65 (6.5%) | 124 (12.4%) | 109 | 50 | 3.59 / 0 | 305 |
| Pooled | 249 (8.3%) | 347 (11.6%) | 279 | 181 | 2.72 / 0 | 902 |

Share of games that beat each Ante's Boss (a Boss cannot be skipped, and a replayed Boss counts once):

| | A1 | A2 | A3 | A4 | A5 | A6 | A7 | A8 (win) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| v3.0 | 96.9% | 94.5% | 92.9% | 87.5% | 72.2% | 49.8% | 26.5% | 8.3% |
| Ablation A | 98.4% | 96.5% | 95.2% | 90.0% | 73.0% | 51.4% | 28.8% | 11.6% |

The gap is small up to Ante 7 (+0.8, +1.6, +2.3 points at Antes 5-7) and large at the last step: of the games that
beat the Ante 7 Boss, A wins 40% (347 of 864) and v3.0 31% (249 of 794). Both recipes lose most runs at Antes 5-7.

**Skipping.** The first draft leaned toward "not skipping explains the gain" from the copy pattern (the copy that
skipped most gained most). Dropped: three points, and the pattern is also what regression to the mean predicts (v3.0
s2 was its best copy). Within v3.0's own games the data point the other way, though they are confounded by what each
deal offers: among games that beat the Ante 3 Boss (2,787), those with no skip in Antes 1-3 won least (7.7%, against
8.0%, 9.9% and 9.7% for 1, 2 and 3+ skips) and trailed their A twin most (-6.4 points, against -0.8, -2.4, -3.5); and
in every copy, games with an Ante 1 skip won more often than games without (Opus: 8.4 vs 5.0%, 13.0 vs 11.1%, 7.2 vs
6.0%). Nothing here says skipping hurts.

**Shop behaviour** (pooled, per game): A opens 6.9 packs (v3.0 12.1), nearly no Standard, Arcana or Spectral packs
(0.035 / 0.067 / 0.007, against 1.45 / 1.38 / 0.25), uses fewer consumables (0.22 vs 1.49) and buy-and-use items
(3.7 vs 5.5), redeems 1.16 vouchers (0.29), 32% of them Hieroglyph or Petroglyph, and takes fewer steps per game
(148.8 vs 157.0). Median cash entering an Ante 8 shop is $50 (v3.0 $23); replays add rounds of interest, and only
games that reach Ante 8 count. The step cost and the lost skip credit both push toward this economy; the data cannot
separate them.

**Integrity.** Both finals: 0 dead ends, truncations, forced exits and masked moves; `scripts/ao_check.py` PASS on
both finals (A 56,295 firings, 3,170 reorders; v3.0 43,911 and 4,754) and, per Neon, on all 12 curve points. Greedy
evaluation is deterministic: the first 200 deals of each 1,000-deal final reproduce the 30M curve point game for game.
Code e89087c3 and native module d8ebfb0f for all six models; final sha256 as in the launch log.

### Learning curves (first 200 V3_DEV deals per copy, 600 games per point; `curve_table.md`)

| Steps | v3.0 wins | A wins | v3.0 Ante 6 Boss | A Ante 6 Boss | v3.0 Ante 7 Boss | A Ante 7 Boss | v3.0 skips |
|---|---:|---:|---:|---:|---:|---:|---:|
| 5M | 0.0% | 0.0% | 5.3% | 6.3% | 1.5% | 1.5% | 2.23 |
| 10M | 0.0% | 1.7% | 9.3% | 18.0% | 2.8% | 5.7% | 3.52 |
| 15M | 1.3% | 4.7% | 20.7% | 31.5% | 7.0% | 12.8% | 4.49 |
| 20M | 3.2% | 6.8% | 31.2% | 40.8% | 13.5% | 19.0% | 3.35 |
| 25M | 6.5% | 10.7% | 40.5% | 48.2% | 18.8% | 27.2% | 3.37 |
| 30M | 8.3% | 13.7% | 49.0% | 49.8% | 25.3% | 29.3% | 2.75 |

(All columns from the curve summaries, collected in `paired.json` under `curves_pooled`; Opus's and Neon's tables
agree with them.)

- **Ablation A learns faster early** on every measure (Ante 6 Boss 18.0% vs 9.3% at 10M).
- **v3.0 is still climbing at 30M and has not converged**: its Ante 6 Boss rate rises about 9 points per 5M in a near
  straight line from 10M to 30M, Ante 7 +6.5 points in the last 5M, while the learning rate and entropy bonus anneal
  to their floors. The training win rate (sampled play) rose in every copy over the last 5M (Astra and Neon, from
  TensorBoard).
- **A's late-ante curve flattens**: its last 5M added +1.6 points at Ante 6 and +2.1 at Ante 7; at Ante 6 the two
  curves meet at 30M (49.8% vs 49.0%). On 600 games the interval on one rate is about ±4 points, so "the long horizon
  catches up" is a hint, not a finding.
- **The 30M curve point flatters A**: its first 200 deals gave 13.7%, the full 1,000 11.6% (deals 1,100,200-1,100,999:
  11.0%); v3.0 is 8.3% on both. The 25M-30M win-rate change (+1.8 for v3.0, +3.0 for A in the first draft) should not
  be read from this subset.

End-of-training diagnostics (trailing 29-30M means, from TensorBoard per Neon): explained variance v3.0 0.72-0.75, A
0.87-0.88; value loss v3.0 0.30-0.38, A 0.14-0.16; approx KL 0.002-0.004 and clip fraction 0.01-0.02 for all. The
shorter horizon and the smaller win term both make A's value target easier; the data cannot tell which.

## What it does and does not mean

- It means the long horizon plus v3 reward was not needed for v3.0's level on these deals: the same network with the
  legacy reward and a shorter horizon did better.
- It does not say which of the five differences (horizon, skip credit, replay pay, step cost, win size) did it.
- Whether the v3 network's gain over the old learned shops comes from what it sees and can do is a reading, not a
  result: the old agents were measured on other deals with other recipes.
- V3_DEV only; the confirmation blocks and the panel are kept for a frozen recipe.
- Procedure: Ablation A restarted three times in its first 2.5% (kills at about 0.39M and 0.52M steps, and a
  deliberate stop at 737,280 to change the launchd job class; `night2_launch_log.tsv` rows A4-A8); v3.0 restarted
  twice (about 12.8M and 25.2M). Each resume restored the checkpoint's full state (sha256 checked); the following
  updates match the uninterrupted ones to within about 5e-7 (floating point), not bit for bit.

## Next pass

Constraints found by the council, checked on `origin/main` (5fad5af3):

- **Softlock-as-loss applies only under the v3 reward** (`obscompat.rs` `dead_end`: `RewardMode::V3 => loss`,
  otherwise truncated; same in `balatro_wrappers.py`). A legacy-reward v3.1 would not get the owner's rule.
- **Skip-tag logging is not on `main`**: only the decision row is; `scripts/v3_eval.py` counts `SkipBlind` but
  records no tag, and `origin/v3-skip-census` is a separate replay script. It must be built before the next launch.
- **The evaluator's blind count includes replays under any reward**: the wrapper adds 1 to its blind counter for every
  beaten blind, outside the ladder branch (`obscompat.rs` `after_step_from`), and `v3_eval.py` reads that counter. Report
  distinct blinds in `v3_eval.py` together with the skip-tag logging, or A2's blind column is wrong again whenever a copy
  buys Hieroglyph. A2's Hieroglyph rate is a free readout: with no replay pay, buying it is strategy.
- **30M steps take about 11 hours** at 750 steps/s per copy with three copies, longer than the 9-hour night window
  (23:00-08:00). A 30M pass needs two nights (exact resume) or a shorter budget with its own schedule.

**Recommendation (all three council members agree): Ablation A2**, v3.0's network and the v3 reward as decided
(ladder, win +25, step 0, softlock-as-loss) with gamma 0.99 and lambda 0.95, on `main` plus the skip-tag logging,
3 copies x 30M, V3_DEV. Hypothesis: the shorter horizon causes A's faster learning and higher win rate. If A2 is
within about 1 point of A and 2-3 points above v3.0 with 2 of 3 copies higher, v3.1 takes gamma 0.99 / lambda 0.95
with the v3 reward. If A2 lands near v3.0, the legacy-reward package as a whole (skip credit, replay pay, step cost,
win size) carried the gain; A2 does not separate skipping from the rest of that package. v3.1 (the entity network) is
built by day meanwhile. A2 also differs from v3.0 in code (visit-cap fix, softlock-as-loss); training dead ends were
rare (one in v3.0), so the effect should be small.

Not recommended: v3.1 on the legacy reward (loses softlock-as-loss, pays for Hieroglyph replays, overrides the v3
reward decision and the 13 Dec "no reward change for skipping"). Extending v3.0 alone: all three say move on and give
a longer budget (a fresh 50-60M schedule, not a warm restart) to the recipe that gets frozen.

Optional cheap checks (no training, about 15 minutes each, if the evaluator can mask an action; not yet checked):
v3.0's finals with SkipBlind masked; A's finals with Hieroglyph and Petroglyph masked. A policy never trained without
those actions makes these suggestive only.

## Council

| Delegate | Round 1 |
|---|---|
| GPT-6.3 Astra | 8/10 |
| Gemini 4 Neon | 7/10 |
| Claude Opus 5.5 | 6/10 |

Checked by the coordinator against the raw files before use: the Hieroglyph and Petroglyph counts and the >24-blind
games (exact), A's win rates with and without Hieroglyph (exact), distinct blinds (exact), Neon's skip breakdown among
Ante 3 Boss survivors (exact), the softlock gate and the missing skip-tag logging on `origin/main` (confirmed), the
legacy reward's per-blind pay without a ladder (`obscompat.rs:627-636`). All of these, and the curve columns, are
computed by `paired.py` into `paired.json`. Taken from the delegates without a separate check: TensorBoard trailing
means, the clustered and t intervals (two delegates agree), Opus's Ante 1 skip split.
