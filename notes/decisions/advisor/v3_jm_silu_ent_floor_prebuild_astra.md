# Pre-build Review (GPT-6.3-Astra): `v3_jm_silu_ent_floor`

Thread: [Astra pre-build scientific \& diagnostic review of v3\_jm\_silu\_ent\_floor](t3-thread://v2/577113d0-e720-42ff-9257-38decc4b23bc/thread:delegated-task:command%3Amcp%3Afdf8120f-dc47-4a6e-8131-3ff803423b7f%3Adelegate-task%3Ab1093cea-8540-4943-809d-7bc5e2cf9130)

# Pre-build review — valid result, revise the diagnosis

**The campaign is scientifically usable. The STOP verdict is correct. The proposed explanation needs revision before publication.**

The strongest finding is that **s3 almost completely stopped selling jokers in the shop**. Across 1,000 final evaluation games, it made exactly **one shop sale**, compared with 4,292 for `ent100` s3. The problem appeared early, persisted for 200M steps, and preceded the late explosion in joker moves.

My recommendation is a fourth schedule that preserves `ent100`'s successful first 80M steps exactly and tests a higher late entropy floor without changing training code.

I performed this review strictly read-only. No files were changed, no training or evaluation was launched, and all calculations used existing artifacts.

## 1. Integrity audit

| Check | Independent result | Verdict |
|---|---|---|
| Pre-registration SHA-256 | Matches `b1b2a76f…` | PASS |
| Training manifests | All three match the intended schedule, engine, SiLU, discounting and code commit | PASS |
| Model identity | All nine evaluated checkpoint/model hashes match their evaluation manifests | PASS |
| Compressed artifacts | Compressed and decompressed hashes match all three finalization manifests | PASS |
| Panel coverage | 1,000 unique deals per copy, 1100000–1100999, all three milestones | PASS |
| Evaluation integrity | Zero dead ends, truncations, forced exits, masked actions, AO firings or order self-check mismatches across 9,000 games | PASS |
| Launch records | Job and repository launch logs and gate JSON match byte-for-byte | PASS |
| Gate decision | G0 and G2 pass. G1, G3 and G4 fail | **STOP** |

The early launch at 22:44 SGT was explicitly covered by the pre-registration's immediate-launch override.

Sources include [prereg.md:3–5](notes/decisions/v3/jm_silu_ent_floor/prereg.md#L3), [launch_log.tsv:2–9](notes/decisions/v3/jm_silu_ent_floor/launch_log.tsv#L2), [gate implementation:104–151](notes/decisions/v3/jm_silu_ent_floor/launchers/gate_200m.py#L104), [raw supervisor log:4–9](/Users/garfield007/personal_projects/balatro_rl/jobs/v3_jm_silu_ent_floor/run/logs/supervisor.log:4), and [s3 manifest:95–130](/Users/garfield007/personal_projects/balatro_rl/jobs/v3_jm_silu_ent_floor/run/runs/jackdaw_1.3.0/v3_entfl_jm200_e020_005_s3/manifest.json:95).

### Recomputed outcomes

| V3_DEV | s1 | s2 | s3 | Pooled | Copy SD |
|---|---:|---:|---:|---:|---:|
| 100M | 278 | 177 | 53 | 508/3,000 · 16.93% | 11.27 pp |
| 150M | 363 | 251 | 92 | 706/3,000 · 23.53% | 13.62 pp |
| 200M | 395 | 330 | 128 | 853/3,000 · 28.43% | 13.92 pp |

I independently reconstructed the milestone tables from the raw game streams, including boss progression, mechanics, move counts, joker-order checks, shop medians and Wilson intervals. They agree with [readout.json:554–801](notes/decisions/v3/jm_silu_ent_floor/readout.json#L554).

### The overlooked training anomaly

s3 recorded two dead ends, both in `pack_opening` with an empty action table.

| Real step | Ante | Cash | Training stream |
|---:|---:|---:|---|
| 77,950,012 | 7 | $86 | TRAIN3x1 |
| 184,421,641 | 6 | $77 | TRAIN3x0 |

That is approximately 1.1 per million completed training episodes. The first occurs long after the dysfunctional selling behaviour appears. Neither explains the result.

Document them and preserve the records for a simulator investigation. The existing zero-dead-end claim is accurate for evaluation games.

[Raw dead ends:1–2](/Users/garfield007/personal_projects/balatro_rl/jobs/v3_jm_silu_ent_floor/run/runs/jackdaw_1.3.0/v3_entfl_jm200_e020_005_s3/dead_ends.jsonl:1) · [Counter implementation:126–135](scripts/train_ppo_baseline.py#L126)

### Corrections needed before publication

1. **s1 did not lead everyone at 150M.** `ent100` s3 scored 36.8%, beating its 36.3%. The genuine 100M `jm_silu_100m` recipe also scored 33.9%, 29.5% and 31.6%, all above 27.8%, although it used a different training horizon.
2. **The historical entropy range is inaccurate.** The nine requested historical copies span 1.950–2.070 during 0–20M. Including `ent100_300m` extends that to 1.930–2.070. The four-campaign table in the readout also omits the `jm_silu_100m` row.
3. **The historical 150M entropy comparison needs consistent windows.** Using the gate's exact 145–155M definition, `jm_silu_200m` s1 measures 0.7612, `ent100_200m` averages 0.1683 and `ent_floor` averages 0.5389.
4. **The pre-registration specified a low-entropy fallback threshold of 0.40.** It did not establish a validated optimal entropy window.
5. **The training trajectory JSON contains minor rounding discrepancies**, generally around the fourth decimal place. Its `final_steps` fields describe the last logged update. The actual final checkpoint steps were 200,004,394, 200,007,000 and 200,005,243.
6. **The measured training interval was 134 minutes 41 seconds.** AC power is documented at the recorded checks. Continuous power throughout cannot be established from the heartbeat file alone.

See [readout.md:69–96](notes/decisions/v3/jm_silu_ent_floor/readout.md#L69) and [gate entropy calculation:50–59](notes/decisions/v3/jm_silu_ent_floor/launchers/gate_200m.py#L50).

### Statistical interpretation

The paired counts reproduce independently.

| Reference | Difference | Floor-only wins | Reference-only wins | Deal-clustered SE |
|---|---:|---:|---:|---:|
| ent100 200M | −11.47 pp | 302 | 646 | 0.979 pp |
| ent100 300M | −9.67 pp | 292 | 582 | 0.967 pp |
| jm_silu 200M | −7.50 pp | 344 | 569 | 1.030 pp |
| noao 200M | +1.33 pp | 444 | 404 | 1.016 pp |

The tiny pooled sign-test probabilities should stay secondary. The three copies share deals, and only three training seeds represent recipe variability. The observed Welch statistic against `ent100` is −1.402 with 2.14 degrees of freedom.

**We have strong evidence that these trained models performed worse on these deals. We have much weaker evidence about the average effect across future training seeds.**

I recomputed the discordant counts, sign probabilities and deal-clustered standard errors. I did not independently reproduce the exact bootstrap random draws behind the published interval endpoints.

## 2. What went wrong

### A. The early failure was a collapse in joker turnover

The training logs report rolling 200-episode averages of each action's share within an episode. The following figures average those logged observations across real-step windows. They are percentages of recorded actions, not probabilities conditional on a particular shop opportunity.

[Logging implementation:92–114, 144–185](scripts/train_ppo_baseline.py#L92)

**0–20M, all 12 requested copies**

| Recipe | Copy | Entropy | SellJoker | BuyCard | Reroll | OpenBooster | PlayHand | Discard | SkipBlind |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| JM 100M | s1 | 2.013 | 1.930 | 4.844 | 2.952 | 3.974 | 30.408 | 19.121 | 3.288 |
| | s2 | 1.950 | 1.560 | 4.820 | 3.113 | 4.161 | 29.019 | 19.478 | 3.887 |
| | s3 | 1.962 | 2.188 | 5.173 | 3.150 | 3.976 | 29.565 | 18.725 | 3.460 |
| JM 200M | s1 | 2.040 | 2.282 | 5.199 | 3.006 | 3.877 | 30.362 | 18.589 | 3.454 |
| | s2 | 2.070 | 2.212 | 5.050 | 3.014 | 3.901 | 29.820 | 19.340 | 3.366 |
| | s3 | 2.007 | 2.068 | 5.029 | 3.216 | 3.988 | 29.338 | 19.640 | 3.642 |
| ent100 | s1 | 1.990 | 2.223 | 5.211 | 3.095 | 3.949 | 29.233 | 19.008 | 3.036 |
| | s2 | 2.027 | 2.074 | 5.048 | 3.151 | 3.924 | 29.956 | 19.061 | 3.544 |
| | s3 | 1.998 | 2.103 | 5.092 | 3.133 | 4.001 | 29.518 | 19.059 | 3.473 |
| ent_floor | s1 | 1.514 | 1.754 | 5.060 | 3.169 | 4.673 | 26.899 | 18.404 | 3.225 |
| | s2 | 1.465 | **0.123** | 4.236 | 3.056 | 5.164 | 27.482 | 18.066 | 3.409 |
| | s3 | 1.602 | **0.126** | 4.285 | 2.836 | 5.222 | 28.115 | 18.613 | 3.089 |

The historical mean selling share was 2.071%. s2 and s3 sold at roughly **one-sixteenth** that rate. Their reroll shares remained comparatively ordinary.

By 20–40M, the divergence was unmistakable.

| Window | Historical nine, SellJoker | Floor s1 | Floor s2 | Floor s3 |
|---|---:|---:|---:|---:|
| 0–20M | 2.071% | 1.754% | 0.123% | 0.126% |
| 20–40M | 2.793% | 2.804% | 0.074% | 0.045% |
| 40–60M | 2.732% | 2.795% | 0.235% | 0.037% |

At 40–60M the corresponding value-loss and explained-variance figures were:

| Group | Value loss | Explained variance |
|---|---:|---:|
| Historical nine | 0.2994 | 0.7734 |
| Floor s1 | 0.3593 | 0.7665 |
| Floor s2 | 0.1540 | 0.8548 |
| Floor s3 | 0.1727 | 0.8421 |

The critic predicts the returns of the policy it encounters. High explained variance can coexist with a weak policy. It does not establish that the policy is repetitive or identify the cause of poor exploration.

**s2's recovery is particularly informative.** Its selling share rose from 0.160% at 50–55M to 0.611% at 55–60M and 1.506% at 60–65M. Training wins rose from 1.66% to 2.01% to 4.40%, reaching 10.0% at 70–75M. s3 remained below 0.05% selling throughout those latter windows.

Raw evidence: [s2 log around recovery](/Users/garfield007/personal_projects/balatro_rl/jobs/v3_jm_silu_ent_floor/run/logs/jm_silu_200m_ent020_005/v3_entfl_jm200_e020_005_s2.log:50197), [s3 log around the same period](/Users/garfield007/personal_projects/balatro_rl/jobs/v3_jm_silu_ent_floor/run/logs/jm_silu_200m_ent020_005/v3_entfl_jm200_e020_005_s3.log:47677).

### B. The raw evaluation games confirm the failure

| Final 1,000 games | Floor s3 | ent100 s3 |
|---|---:|---:|
| Shop-phase joker sales | **1** | **4,292** |
| Games with a shop-phase sale | **1** | **955** |
| Total joker sales, all phases | 245 | 4,317 |
| Joker purchases | 4,371 | 7,726 |
| Rerolls | 5,854 | 10,689 |
| Shop visits | 13,536 | 14,054 |
| Hands played | 37,180 | 34,814 |
| Discards | 12,183 | 9,111 |
| Wins | 128 | 413 |

The single shop sale occurred on deal **1100814**, Ante 6, selling Bootstraps with $5 available.

The matched-deal comparison is even stronger. On 404 deals where both copies entered the Ante 4 boss with at least five jokers and reached the Ante 6 boss, floor s3 retained the same set of joker keys 225 times (55.7%). `ent100` s3 did so 41 times (10.1%).

This controls for reaching the same stages with an already populated board.

**My interpretation:** s3 learned how to assemble a board, then largely stopped replacing its early purchases as score targets rose. Lower rerolling and accumulating cash are consistent with that behaviour. Its weak Ante 5–8 conversion follows naturally.

Lowering the starting entropy coefficient is a plausible cause. The experiment does not isolate the initial 20M because the treatment changed the entire coefficient trajectory.

### C. The late fidgeting was concentrated in losing blinds

The previous explanation combines sampled training averages and greedy evaluation into one apparent continuous curve. Keep these series separate.

| Training window | Moves/game | Cap hits/game | Substep share | Entropy |
|---|---:|---:|---:|---:|
| 140–160M | 0.868 | 0.036 | 2.07% | 0.679 |
| 160–180M | 3.231 | 0.150 | 6.80% | 0.522 |
| 180–200M | 8.252 | 0.408 | 15.98% | 0.402 |
| 195–200M | 11.093 | 0.604 | 20.92% | 0.367 |

The final greedy evaluation produced **20,204 moves, 4,227 undos and 1,249 cap hits across 545 games**.

Only 1,372 moves were recorded in shops. Approximately 18,832 occurred during hand selection, inferred from the action and step accounting. One game has a one-action residual in that reconstruction.

This corrects the interpretation of 68.44 hand decisions per game. The recorder counts top-level moves during hand selection. Actual hands plus discards averaged **49.36** for s3 versus **45.53** for s1. Most of the apparent excess consisted of joker manipulation.

[Hand-decision counter:217–220](scripts/v3_play.py#L217) · [Move accounting:242–246](scripts/v3_eval.py#L242) · [Native cap and undo logic:273–295](native/crates/balatro_native/src/joker_moves.rs#L273)

I also reconstructed the gaps between scored hands using the blind recorder's environment-step counters.

- 100M s3 had zero gaps of at least 31 steps.
- 150M s3 had six.
- 200M s3 had 889, including 443 immediately before the final hand of a lost blind.
- Of 872 lost blinds, 505 contained at least 30 environment steps beyond hands and discards. That happened in only 201 of 13,664 beaten blinds.

This is compelling evidence that shuffling concentrates in difficult positions. It cannot establish whether shuffling caused the loss or was a response to an already losing position. Among the 323 deals `ent100` s3 won and floor s3 lost, **141 had no move-cap hit**.

The selling problem was already obvious at 100M, when greedy s3 averaged only 0.252 moves and won 5.3%.

[Blind recorder:108–152](scripts/blind_recorder.py#L108) · [Late training log](/Users/garfield007/personal_projects/balatro_rl/jobs/v3_jm_silu_ent_floor/run/logs/jm_silu_200m_ent020_005/v3_entfl_jm200_e020_005_s3.log:137977)

### D. Why the move interaction remains plausible

The active Metal implementation computes

\[
H_{\mathrm{eff}}=(1-p_M)H_{\mathrm{real}}.
\]

The entropy contribution to the gradient of the top-level move logit is proportional to

\[
-\beta p_M(1-p_M)H_{\mathrm{real}}.
\]

As the entropy coefficient falls and the policy becomes more certain about committing actions, the direct pressure against moving weakens. It also becomes small when move probability approaches either extreme.

The move sequence consumes three zero-reward substeps. The substep discount of 0.997 gives approximately \(0.997^3=0.991\) discount per move. That discouragement is small and depends on predicted future value. It does not guarantee negative advantage for every useless move.

The logged entropy also includes zero-entropy substeps. Increasing their frequency mechanically depresses the reported average. The readout cannot infer the actual diversity of shop decisions from aggregate entropy alone.

[Metal entropy gradient:2107–2126](scripts/v3_metal_train.mm#L2107) · [Metal forward calculation:2441–2457](scripts/v3_metal_train.mm#L2441) · [Python reference:194–206](scripts/v3_policy.py#L194) · [Return calculation:380–398](scripts/v3_buffer.py#L380) · [Real-step accounting:803–808](scripts/v3_buffer.py#L803)

The specific claim that real-action advantage became flat is unverified. The available logs contain no phase-specific advantage distributions.

## 3. Two deals worth putting on the page

### Deal 1100768 — the same five jokers, two different endings

Both s3 copies held Onyx Agate, Crafty, Runner, Constellation and Bootstraps at the Ante 3, 4 and 5 bosses.

| | Floor s3 | ent100 s3 |
|---|---|---|
| Later changes | Kept all five until the final boss | Replaced Onyx Agate, Crafty and Runner with Ice Cream, Blue Joker and Banner |
| Rerolls | 1 | 6 |
| Joker moves | 60 | 4 |
| Cap hits | 5 | 0 |
| Final boss | Crimson Heart | Crimson Heart |
| Entry cash | $162 | $128 |
| Final score | **81,424 / 100,000** | **109,531 / 100,000** |

Floor s3 played its first three boss hands at steps 164, 165 and 166. Its fourth hand came at **step 337**. It sold Bootstraps and Onyx Agate during the boss and scored only 8,953 on the last hand.

The final blind's 175 environment steps comprise four plays, four discards, two sales and **55 three-step joker moves**.

The winning copy played all four hands at steps 148–151.

[Floor raw record, line 19](/Users/garfield007/personal_projects/balatro_rl/jobs/v3_jm_silu_ent_floor/run/eval/v3_entfl_jm200_e020_005_s1-3_jm_silu_200m_ent020_005_dev/ckpt/v3_entfl_jm200_e020_005_s3_V3_part3of4.jsonl.gz:19) · [ent100 raw record, line 19](/Users/garfield007/personal_projects/balatro_rl/jobs/v3_jm_silu_ent100/run/eval/v3_ent100_jm200_s1-3_jm_silu_200m_ent100_dev/ckpt/v3_ent100_jm200_s3_V3_part3of4.jsonl.gz:19)

### Deal 1100451 — both played Pairs, one had stronger scoring

Both s1 copies reached Amber Acorn and played exclusively Pairs at the final boss.

| | Floor s1 | JM 200M s1 |
|---|---|---|
| Final board | Stuntman, Clever Joker, Swashbuckler, Half Joker, The Duo | Stuntman, Acrobat, Bull, Throwback, The Duo |
| Mercury pack picks | 4 | 6 |
| Entry cash | $43 | $90 |
| Boss-hand scores | 25,347 · 24,495 · 25,347 · 24,069 | 41,060 · 41,654 · 58,880 |
| Total | **99,258** | **141,594** |

The losing copy missed by 742 chips. The winner assembled a board that generated substantially more points per Pair.

[Floor raw record, line 202](/Users/garfield007/personal_projects/balatro_rl/jobs/v3_jm_silu_ent_floor/run/eval/v3_entfl_jm200_e020_005_s1-3_jm_silu_200m_ent020_005_dev/ckpt/v3_entfl_jm200_e020_005_s1_V3_part1of4.jsonl.gz:202) · [JM raw record, line 202](/Users/garfield007/personal_projects/balatro_rl/jobs/v3_jm_silu_200m/run/eval/v3_jmsilu200_jm_silu_s1-3_200M_dev/ckpt/v3_jmsilu200_jm_silu_s1_V3_part1of4.jsonl.gz:202)

These examples illustrate observed strategies. Different decisions change subsequent game states and opportunities, so individual purchases cannot be credited with the entire difference.

## 4. Why s1 slowed down

The most interesting strategic difference appears in late-game Pair specialization and planet investment.

| Metric | Floor s1 150M | Floor s1 200M | JM s1 150M | JM s1 200M |
|---|---:|---:|---:|---:|
| Wins | 363 | 395 | 344 | 463 |
| Celestial packs | 4,392 | 4,544 | 4,424 | 5,745 |
| Mercury pack picks | 2,070 | 2,008 | 2,315 | 3,189 |
| Telescope vouchers | 0 | 0 | 224 | 300 |
| Pair share of Ante 5+ hands | 51.8% | 48.1% | 64.3% | 69.4% |
| Median Ante 5+ Pair score | 13,904 | 13,990 | 14,057 | 15,216 |

Floor s1's median late-game Pair score barely changed. JM s1 developed a much more concentrated strategy and continued improving its Pair scores.

The paired milestone transitions reinforce that distinction.

- Floor s1 gained 155 previously lost deals and lost 123 previously won deals. Net gain 32, paired sign-test \(p=0.0628\).
- JM s1 gained 209 and lost 90. Net gain 119.
- `ent100` s1 gained 184 and lost 93. Net gain 91 despite considerably lower late entropy.

This directly challenges the claim that floor s1's slower finish was caused by insufficient entropy. Low measured entropy did not prevent substantial late improvement elsewhere.

Telescope is an interesting marker, not a universal requirement. JM s2 bought it 285 times and finished at 31.1%. `ent100` s3 bought none and reached 41.3%.

The defensible explanation is that **floor s1 found a competitive strategy early but made less progress improving its late-game scoring engine**. The reason that particular strategy emerged remains unresolved.

## 5. Ranked next experiments

| Rank | Experiment | Assessment |
|---|---|---|
| **1** | **0.030 → 0.010 over 80M, then hold to 200M** | Cleanest available test of the late-floor hypothesis. Existing trainer supports it. |
| 2 | 0.030 → 0.010 over 100M | Zero trainer changes. Also changes early exploration and retains the move penalty longer. |
| 3 | Separate macro-action entropy from the move penalty | Strong structural research direction. Requires new diagnostics, gradient verification and CPU/Metal parity. |
| 4 | 0.030 → 0.014 over 50M, then 0.005 at 200M | Tests several changes simultaneously and lacks an established threshold guaranteeing successful move activation. |

### Recommended experiment — preserve the record's first 80M

The `ent100` record uses a decay slope of 0.00025 per million real steps. It reaches 0.010 at 80M.

The proposed schedule has precisely the same mathematical slope up to that point.

| Real steps | ent100 record | Recommended | Proposed 100M floor | Proposed piecewise |
|---|---:|---:|---:|---:|
| 0M | .0300 | .0300 | .0300 | .0300 |
| 20M | .0250 | .0250 | .0260 | .0236 |
| 50M | .0175 | .0175 | .0200 | .0140 |
| 80M | .0100 | .0100 | .0140 | .0122 |
| 100M | .0050 | .0100 | .0100 | .0110 |
| 150M | .0050 | .0100 | .0100 | .0080 |
| 200M | .0050 | .0100 | .0100 | .0050 |

During 60–80M, the three successful `ent100` copies already averaged 3.89, 3.22 and 5.54 moves/game, with selling shares of 2.75%, 2.86% and 2.68%.

That makes 80M a sensible point to change the schedule.

```text
--ent-coef 0.030
--ent-schedule linear
--ent-final 0.010
--ent-schedule-steps 80000000
--schedule-steps 200000000
```

[Supported schedule logic:39–88](scripts/v3_train.py#L39) · [Argument validation:681–695](scripts/train_ppo_baseline.py#L681)

**Proposed falsifiable prediction**

- All three copies retain a 20–40M SellJoker share above 1.5%.
- All three activate moves by 100M.
- Mean 145–155M effective entropy exceeds 0.30.
- Final V3_DEV reaches at least 42%, every copy reaches 30%, and the existing no-fidget gates pass.

The first three are proposed diagnostic predictions. Keep the original win and behavioural gates authoritative. If entropy rises without improved wins, the hypothesized benefit of the higher late floor fails this test.

**Risk:** The higher floor may suppress useful joker moves or prevent the policy from settling on a reliable late-game strategy. Matching the coefficient trajectory does not guarantee identical learned weights.

**Cost:** No trainer or Rust changes. A new pre-registration and launcher configuration, one smoke and three 200M copies. Budget approximately 2¼ hours of training plus milestone evaluation, based on this batch, with the existing 32 GB guard.

### Why the originally recommended piecewise schedule ranks lower

At 20M its coefficient is already 0.0236, so it does not preserve full 0.030 exploration through that interval. Its 150M coefficient is exactly 0.008, below the failed floor schedule's 0.00875 and the historical JM schedule's 0.01125.

The assertion that crossing 0.0238 guarantees activation is contradicted by floor s3's prolonged move starvation despite starting below that threshold.

### Structural fix for a later pass

Before changing the learning objective, separately record:

- Shop, hand and blind-selection entropy over committing actions.
- Probability of beginning a move, by phase.
- Probability of selling a joker when selling is legal and the board is full.
- Move advantages versus committing-action advantages.
- Repeated moves by blind outcome and remaining hands.

Then test independent control of ordinary action exploration and the pressure against unnecessary moves. Preserve zero entropy on the two pending selection stages unless a separate experiment explicitly tests that choice.

Simply removing the existing weighting risks reintroducing the earlier fidgeting failure documented in [silu_confirm/readout.md:57–66](notes/decisions/v3/silu_confirm/readout.md#L57).

None of these recommendations scripts a Balatro decision or adds a strategy-specific reward.

## 6. Six interactive visuals for the explainer

1. **The selling collapse.** Twelve selectable training trajectories for SellJoker share, with BuyCard, Reroll and OpenBooster toggles. Highlight s2's recovery at 55–70M and s3's persistent collapse. This should be the primary diagnostic chart.

2. **The frozen joker board.** A synchronized Ante 1–8 replay of deal 1100768. Keep the same joker identities aligned across both copies. Animate replacements, cash and the final boss's four hand scores. Reveal the 55 joker moves before the losing copy finishes its last hand.

3. **Where the games were lost.** Interactive cumulative boss-clear curves, with an option to switch to conditional survival. For floor s3, only 128 of 294 games that cleared Ante 7 ultimately won. Let readers compare that with the other copies.

4. **What the move counter hides.** Separate training and evaluation plots with a stacked breakdown of plays, discards and reordering. Show the 545 cap-hit games and the concentration of excess steps in lost blinds.

5. **Why the early leader slowed.** A 150M/200M slider comparing floor s1 and JM s1. Display Mercury picks, Telescope purchases, Pair share, median Pair score and paired wins gained/lost. Include deal 1100451 as a worked example.

6. **The next experiment.** A schedule editor with the five historical and proposed curves. Highlight the identical 0–80M segment of `ent100` and the recommended schedule. Let users vary move probability and ordinary-action entropy to see how the effective bonus changes. Clearly distinguish observed outcomes from proposed schedules.

## Final verdict

Publish the campaign as a valid negative result. Revise the explanatory headline to:

**Two copies nearly stopped selling jokers early. One recovered. The other kept its early board, struggled against later blinds and eventually spent many decisions rearranging jokers as it lost.**

The strongest next experiment preserves the successful early learning schedule and changes the late floor alone. The evidence supports testing that idea. It cannot yet establish that higher late entropy is the solution.

The review applied **Explain the Number** to distinguish training-seed uncertainty from deal uncertainty, and **Prove It Works** to verify the compressed evaluation records and model identities directly. Throughput benchmarking was outside this read-only investigation.
