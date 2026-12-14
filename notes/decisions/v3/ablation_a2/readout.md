# Ablation A2 (v3.0-short): readout (15 Dec 2026, revised after the council)

Exploratory track. The reading rule is the one `hypothesis.md` fixed before launch. Deals: V3_DEV
(1,100,000-1,100,999), 1,000 per copy, greedy, arm V3AO1, `scripts/v3_eval.py` at 122e562e. Recipe `ABLATION_A2`:
v3.0 with only `--gamma 0.99 --gae-lambda 0.95`, v3 reward unchanged. Sources: `data/v3/v3_dev_eval.csv` (rows
`v3.0-short`), `data/v3/v3_0_short_30M_V3_DEV_summary.json`, `readout.json` (from `paired.py`, which re-summarises
v3.0's and A's saved games with the same evaluator).

## Verdict

**The first row of the rule matches: the shorter horizon carries Ablation A's gain under the v3 reward.**
A2 won **408 of 3,000** games (**13.6%**), against v3.0's 249 (8.3%) and A's 347 (11.6%). All 3 copies beat their
v3.0 twin (133 vs 66, 149 vs 118, 126 vs 65), and none collapsed (weakest copy 126 of 1,000; the floor was 33).
Copy spread: 12.6% to 14.9%.

**How sure.**
- **For these six models on these deals** the gain over v3.0 is solid: +5.3 points pooled, deal-clustered 95%
  interval +3.8 to +6.8; per twin, sign tests p 9e-9, 0.014 and 2e-7.
- **For the recipe on new training seeds** it is directional, as the hypothesis said: the three twin differences
  (+6.7, +3.1, +6.1 points) give a paired t of 4.8 on 2 degrees of freedom (p about 0.04, 95% interval +0.5 to +10.1
  points). That is stronger than A's own evidence (t 2.3, p about 0.15) but rests on three copies.
- **A2 against A is not a reading.** The gap is +2.0 points; the hypothesis set no rule for gaps under about 3
  points. Per twin it is +3.9, +2.0 and +0.2 (s3 is a tie: 126 vs 124); paired t 1.9, p about 0.2, interval -2.6 to
  +6.6. For these six models on these deals the deal-clustered interval is +0.2 to +3.9 points (pooled sign test p
  0.011), but that describes these models, not the recipe. Do not read it as "the v3 reward beats the legacy reward".
- **Share of A's gain:** (A2 - v3.0) / (A - v3.0) = 1.62 pooled (159 / 98 wins). Its denominator, A's own gain, is
  only about 2.3 paired standard errors (t 2.3), so the ratio is imprecise: read it as "A2 reproduced A's gain", not
  as a share; the per-copy ratios (2.4, 2.8, 1.0) are noise.

**What v3.1 takes, by the rule:** gamma 0.99 / lambda 0.95 with the v3 reward. The hypothesis recommends a
confirmation run (V3_CONF, 6 copies) before v3.1 changes its horizon on this result alone; that is the owner's call.

## Numbers

### Finals, 1,000 deals per copy

| Copy | v3.0 | A | A2 | A2 only / v3.0 only | A2 only / A only | Top Boss ante (v3.0 / A / A2) | Skips per game (v3.0 / A / A2) |
|---|---:|---:|---:|---|---|---|---|
| s1 | 66 | 94 | 133 | 102 / 35 | 105 / 66 | 5.22 / 5.33 / 5.58 | 2.89 / 0 / 4.00 |
| s2 | 118 | 129 | 149 | 91 / 60 | 108 / 88 | 5.42 / 5.53 / 5.54 | 1.67 / 0 / 5.02 |
| s3 | 65 | 124 | 126 | 98 / 37 | 96 / 94 | 5.22 / 5.48 / 5.49 | 3.59 / 0 / 5.50 |
| Pooled | 249 (8.3%) | 347 (11.6%) | 408 (13.6%) | 291 / 132 | 309 / 248 | 5.29 / 5.45 / 5.54 | 2.72 / 0 / 4.84 |

"Top Boss ante" is the mean of the highest Ante whose Boss the game beat (a Boss cannot be skipped, and a replayed
Boss counts once).

Share of games that beat each Ante's Boss, pooled:

| | A1 | A2 | A3 | A4 | A5 | A6 | A7 | A8 (win) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| v3.0 | 96.9% | 94.5% | 92.9% | 87.5% | 72.2% | 49.8% | 26.5% | 8.3% |
| A | 98.4% | 96.5% | 95.2% | 90.0% | 73.0% | 51.4% | 28.8% | 11.6% |
| A2 | 97.1% | 95.0% | 93.3% | 88.6% | 75.7% | 56.7% | 33.7% | 13.6% |

A2 is level with v3.0 through Ante 4 and pulls ahead from Ante 5 on; A is ahead early and level at Ante 5.

### Why blinds beaten went down while wins went up

A2's mean blinds beaten is the lowest of the three (13.28, against v3.0's 14.72 and A's 18.92), because it skips
more: 4.84 blinds per game against v3.0's 2.72 (A never skips: the legacy reward did not pay for skipped blinds).
A skipped blind is not "beaten", so blinds beaten is not comparable across these recipes. A's figure is also inflated
by Hieroglyph replays (distinct blinds 17.84). Wins, Boss clears per ante and top Boss ante are the comparable
measures here.

### Skips and vouchers (new evaluator fields; v3.0's and A's saved games predate them: not recorded, not zero)

- **Skip tags taken, per game, pooled:** Polychrome 0.51, Holographic 0.44, Foil 0.40, Buffoon 0.34, Investment
  0.33, Orbital 0.31, Skip 0.30, Meteor 0.30. The top three (Polychrome, Holographic, Foil) come in the same order
  in every copy; ranks 4-8 differ by copy (s3 adds Negative 0.34).
- **Win rate by skips (descriptive: a longer game has more blinds to skip):** 0 skips 5.1% (79 games), 1 skip 3.0%
  (169), 2 skips 5.4% (239), 3 or more 15.4% (2,513).
- **Vouchers redeemed per game:** Grabber 0.18, Wasteful 0.09, Overstock 0.03, Nacho Tong 0.02, others under 0.01.
  **Hieroglyph and Petroglyph: 0 games** in all 3 copies (A: Hieroglyph in 290, 307 and 305 games per copy,
  `ablation_a/paired.json`). Under the v3 reward a replayed blind pays nothing, and A2 never buys them.

### Learning curve, first 200 V3_DEV deals, 600 games per point (pooled over 3 copies)

| Steps | v3.0 | A | A2 | A2 skips per game |
|---|---:|---:|---:|---:|
| 5M | 0.0% | 0.0% | 0.3% | 3.29 |
| 10M | 0.0% | 1.7% | 1.3% | 4.54 |
| 15M | 1.3% | 4.7% | 6.2% | 4.37 |
| 20M | 3.2% | 6.8% | 10.0% | 4.54 |
| 25M | 6.5% | 10.7% | 14.0% | 4.17 |
| 30M | 8.3% | 13.7% | 15.7% | 4.92 |

A2 is still rising at 30M (+1.7 points over the last 5M, against +4.0 in the 5M before). The 30M point matches the
first 200 deals of the 1,000-deal evaluation game for game (94 of 600).

### Health

- Evaluation: forced exits, truncations, dead ends and masked actions 0 in all 3,000 games.
- Training: 1 dead end in 90M steps (s2, before the resume; scored as a loss under bd5fff26); reference overflow and
  subsampling 0.

## How the run differed from the plan

- **One session, not two nights.** The owner approved an early start (17:27 SGT on 14 Dec) and extended the window to
  10:30 SGT; training ended about 06:57 SGT on 15 Dec, the evaluation at 07:10, the curves at 07:25.
- **One unplanned restart per copy instead of a planned `--stop-at` restart.** At 01:36 SGT the guard's swap rule
  stopped all copies (swap 3.1 to 14.8 GB in 15 minutes). The cause was outside A2: another project's Whisper
  transcription job (about 17 GB on the 24 GB Mac); A2's copies peaked at 3.5-3.7 GB each in those 15 minutes
  (medians 1.5-1.7 GB, as pages were compressed or swapped). The owner approved the
  resume, which started at 03:00 SGT from ledger-verified checkpoints (s1 19.12M, s2 19.02M, s3 19.17M; under 50,000
  steps repeated per copy). The schedules carried over: the logged learning rate at 19.12M (1.279e-4) is the linear
  schedule's value.
- **Speed:** median 736 steps/s over 435 heartbeat readings (5-minute windows); about half fell between 450 and 750,
  and 5 below 300 (the minutes before the guard stop, and a stretch on battery with other apps busy).

**Post-mortem (process):** the guard's swap rule watches the whole machine, so another project's job stopped this
run, and nobody was told for about 75 minutes (the heartbeat ran every 2 hours). Next time: tell the owner at once
when the guard stops a run, and keep other heavy jobs off the Mac during a run.

## Confounds (from the hypothesis, unchanged)

Gamma also scales reward normalisation; code differs from v3.0's (visit-cap fix b4b9e215, softlock-as-loss bd5fff26);
the native module is rebuilt (the digest guard stops evaluating v3.0's and A's models with it, so the engines cannot
be compared on the same models); same deal streams meet different schedule points; restarts; evaluator fields only
added.

## Council (steps 4-5 combined, blockers only, 15 Dec about 07:40-08:20 SGT)

GPT-6.3 Astra 8/10, Gemini 4 Neon 9/10, Claude Opus 5.5 9/10
(`notes/decisions/advisor/v3_a2_readout_{astra,neon,opus}.md`). None found a blocker to the verdict or to the
result's trustworthiness. Each re-checked the rule, the model sha256 values against the ledgers, the deals, the twin
manifests (only gamma, lambda and run name differ from v3.0), the resume (about 41k, 8k and 25k steps repeated;
schedules and reward normalisation carried over) and the statistics. Opus re-ran `paired.py` and got `readout.json`
byte for byte. Corrections, each checked against the raw files and applied: the skip-tag order claim (all three);
A's own gain is 2.3 paired standard errors, not 1.4, and the share-of-gain wording (Astra); A's distinct blinds
17.84 (Astra); copy memory as peak and median (Astra); speed as median and spread (Astra, Opus); the A2 vs A
deal-clustered interval added with its caveat (Opus).
