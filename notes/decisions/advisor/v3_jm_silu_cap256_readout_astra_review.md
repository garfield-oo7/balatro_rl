# Readout Verification Audit — `v3_jm_silu_cap256`

- **Date:** 25 Dec 2026
- **Reviewer:** GPT-6.3-Astra (`codex`, `gpt-6.3-astra`, `reasoningEffort: "high"`, read-only)
- **Review thread:** `[Astra read-only verification of cap256 readout](t3-thread://v2/577113d0-e720-42ff-9257-38decc4b23bc/thread:delegated-task:command%3Amcp%3A6f173c74-a388-4458-b6d4-5d8ca77f2fc4%3Adelegate-task%3A84e80859-5e71-41ba-8f68-7fbc4ae47b8a)`

## Verbatim Report

# Independent readout audit — `v3_jm_silu_cap256`

**Date:** 25 Dec 2026  
**Reviewer:** GPT-6.3-Astra, high reasoning effort  
**Scope:** Fresh, strictly read-only verification of the preregistration, draft readout, raw training logs, checkpoints, evaluation records and seven comparison recipes.

## Verdict

**The campaign result and gate verdict are trustworthy. The draft needs corrections before publication.**

I independently reproduced **798 wins in 3,000 games (26.60%)**, the **−13.30 percentage-point deficit** against `ent100_200m`, and the **FAIL** verdict. G0 and G1 pass under the documented recovery amendment. G2 and G3 fail.

I found **no blocker to accepting the negative experimental result**. I found three publication blockers concerning the architecture description and scientific interpretation. None changes the measured win rate or gate verdict.

No files were created, modified or deleted. No training or evaluation jobs were launched.

## 1. Publication blockers

### BLOCKER 1 — The baseline parameter count is wrong

Affected locations include `readout.json` under `architecture.baseline_params`, `readout.md` lines 14 and 25, and the corresponding capacity statements in the preregistration.

I inspected the serialized FP32 parameter storage inside all six `final.zip` files for `cap256` and `ent100_200m`, independently of the draft's parameter calculation.

| Architecture | Parameters in each saved policy |
|---|---:|
| `ent100_200m`, trunk 128, heads 64 | 2,179,141 |
| `cap256`, trunk 256, heads 128 | 4,487,941 |
| Ratio | 2.059500× |

The draft reports 2,116,421 baseline parameters and a 2.12× increase. The baseline is understated by 62,720 parameters.

**Correction:** Report 2,179,141 versus 4,487,941 parameters, approximately **2.06×**. Preserve the frozen preregistration and document the correction in the readout.

Both architectures have 41 serialized parameter tensors. The Metal implementation splits one tensor into two slices, which explains its 42-slice layout.

### BLOCKER 2 — The draft overstates what the learning-rate evidence establishes

Affected locations include `readout.md` lines 18, 23–25, 95 and 128–131.

The logs support substantially larger policy updates in the wider network. They do not establish that the unchanged learning rate caused the regression, that the larger updates were necessarily harmful, or that adjusting the learning rate will recover the lost performance.

The draft acknowledges this limitation in one paragraph, then contradicts it elsewhere with statements that the learning rate “caused” the higher KL, that logit shifts necessarily scale up, and that one further learning-rate experiment can close width scaling definitively.

The comparison changed both trunk and head widths together. Width also changes initialization, learned representations, optimization dynamics and the policies that generate subsequent training experience. No learning-rate intervention was performed.

In addition, `approx_kl` measures policy divergence against the rollout policy over the final PPO epoch in this training implementation. It does not measure the logit displacement of one Adam gradient step. See `scripts/v3_metal_train.py` lines 945–954.

**Recommended wording:**

> At the original learning-rate schedule, the wider network produced larger PPO policy updates and more clipping throughout the sampled training trajectory. Excessive update size is a plausible explanation for its weaker performance. A lower learning rate would test whether reducing those updates improves the wider network. This experiment alone cannot identify the cause of the regression.

A 50M–100M pilot can inform whether another full run is worthwhile. It cannot establish the final 200M result or definitively settle whether additional capacity helps. Introducing an active KL brake would also change the optimization procedure and should be distinguished from a learning-rate-only comparison.

### BLOCKER 3 — The per-copy training probe claims contradict the raw logs

Affected location is `readout.md` line 94.

The statement that `s3` sustained `diag/p_move_shop` between 4.8% and 11.0% past 100M, while `s1` and `s2` stayed below 0.6%, is incorrect.

I reconstructed the training trajectory from the initial and resumed logs, excluding discarded updates after the recovery checkpoints.

| Training copy | Mean `p_move_shop` after 100M | Maximum after 100M | Mean `moves` after 100M |
|---|---:|---:|---:|
| `s1` | 0.117% | 4.52% | 0.052 |
| `s2` | 0.471% | 15.90% | 0.180 |
| `s3` | 10.978% | 34.90% | 5.312 |

At the nearest logged observations to 100M, 125M and 150M, `s3` recorded **14.0%, 18.4% and 21.0%**, respectively. `s2` exceeded 0.6% in 279 of 1,225 post-100M logged observations.

The `diag/p_move_hand ≤ 0.26%` statement is also valid only for the selected cross-copy snapshots. `s3` reached 8.97% at one logged observation.

**Correction:** Describe `s3` as the only sustained high-frequency mover. Describe `s1` and `s2` as infrequent movers with occasional spikes. Report the averaging window and distinguish individual-copy probes from cross-copy means.

The evaluation-based mover classification remains correct.

## 2. Provenance and protocol verification

| Check | Independent finding |
|---|---|
| Worktree and staged job HEAD | Both `e53e208d3eeb06f9a30693f34323e4366b18792d` |
| Frozen preregistration SHA-256 | `2fc2afef4377b01f3426fc22c555e95d460db70464fba62a2d7d562c2c261cba` |
| Native module SHA-256 | `8226a97318d286a024665cc50135fa668bc85715e07e1328cc5c6684c97a0d51` |
| Source wheel | Verified `7feed1608ac67c5275461d9b467c46973977b0a75f4eda4feebbd97ff73f6aef` and matching embedded module |
| jackdaw source | `8eb474efd23f21eb12bc4f68648512a808fdfdcd` |
| Job and worktree gate JSON | Byte-identical |
| Job and worktree launch logs | Byte-identical |
| Final archives | All three passed ZIP integrity checks and matched their artifact ledgers |
| Campaign state | `DONE` |
| Launch agent | Unloaded, `.plist.unloaded` archived and identical to the staged plist |
| Lingering campaign processes | None found |
| Holdout use | No evidence of either confirmation panel being accessed by this campaign |

All three original manifests and their recovery entries agree on the requested architecture, eight environments, 1,024 rollout steps, batch size 2,048, five epochs, exact SiLU, Metal NA, AMX actor, 100M entropy schedule, 200M learning-rate schedule, reward normalization and joker-move settings.

Comparing the three original argument dictionaries against their `ent100_200m` counterparts yielded only the run-name and width differences. The original runs started from scratch. The recovery entries retain the original settings and resume at the expected schedule values.

Actual final checkpoint steps were 200,002,239, 200,007,927 and 200,006,185. The small overshoots are consistent with completing an update.

All three development evaluations contained each game seed from 1,100,000 through 1,100,999 exactly once per training copy. All nine evaluated checkpoint hashes matched the corresponding saved model files and ledgers.

I also checked all three training deal ledgers. Every recorded deal used the expected `TRAIN1x`, `TRAIN2x` or `TRAIN3x` prefix. The campaign's evaluation manifests contain only `V3_DEV` and `V3_SMOKE`. Neither `V3_CONF_1` nor `V3_CONF_2` appears in the campaign evaluation records.

### Recovery amendment

The guard recorded a swap-pressure stop at 05:17:01 UTC, with successive swap readings of 3,057, 4,862, 6,978 and 8,850 MB. All three interrupted processes exited with status 143. The recovered stop marker and failed status were retained.

| Copy | Last original logged step | Verified resume checkpoint | Logged progress discarded |
|---|---:|---:|---:|
| `s1` | 149,254,893 | 149,000,995 | 253,898 |
| `s2` | 149,193,517 | 149,005,944 | 187,573 |
| `s3` | 144,358,932 | 144,003,041 | 355,891 |

The resume checkpoints and their companion recovery bundles matched the artifact ledgers. Each copy recorded eight environment resume events. The resumed processes all exited successfully.

The launch log records owner approval, termination of `PerfPowerServicesSignpostReader` PID 24601 and reduced swap usage. The supplied artifacts establish the swap stop and successful recovery. They do not independently establish the daemon's reported 30 GB memory consumption or prove it was the sole cause of the pressure.

The recorded training durations of 166 and 88 whole minutes agree with the launch timeline. The underlying timestamps give approximately 254 minutes and 40 seconds combined.

**MINOR:** Attribute the daemon diagnosis to the recovery log. Describe the lost progress as the difference from the last logged steps, since the precise interrupted instruction is unknown. The statement that AC power was used throughout is stronger than the available recorded samples establish.

**MINOR:** Explicitly describe the daytime launch as the owner-approved immediate-launch exception documented in the preregistration. The initial launch and recovery occurred outside the repository's standing overnight window.

## 3. Independent numerical reconstruction

I calculated the following figures directly from the evaluation records. Wilson intervals use the individual game outcomes. The deal-level normal intervals use the sample standard deviation of the 1,000 three-copy deal means. Copy SD uses the sample standard deviation across the three training copies.

### Milestone results

| Metric | 100M | 150M | 200M |
|---|---:|---:|---:|
| Wins / 3,000 | 359 | 585 | 798 |
| Win rate | 11.97% | 19.50% | 26.60% |
| Wilson 95% CI | 10.85–13.18% | 18.12–20.96% | 25.05–28.21% |
| Deal-level 95% CI | 10.51–13.42% | 17.71–21.29% | 24.54–28.66% |
| Copy SD | 2.36 pp | 3.65 pp | 4.98 pp |
| Mean blinds | 12.749 | 13.458 | 14.012 |
| Strict shop sales | 10,571 | 10,543 | 11,848 |
| Recorded hand sales | 33 | 24 | 16 |
| Moves/game | 2.108 | 2.705 | 2.546 |
| Shop moves | 6,324 | 8,054 | 7,548 |
| Non-shop moves | 0 | 60 | 90 |
| Cap hits | 212 | 41 | 11 |
| Extra steps / lost blinds | 22 / 2,641 | 14 / 2,415 | 25 / 2,202 |
| Mean extra steps | 0.00833 | 0.00580 | 0.01135 |
| Maximum extra steps | 4 | 5 | 3 |
| Best-order hands / searched hands | 67,712 / 95,410 | 66,142 / 93,448 | 66,240 / 95,112 |
| Best-order share | 70.97% | 70.78% | 69.64% |
| Blinds lost after rescue | 205 | 182 | 200 |

The raw milestone results agree with the draft JSON at its reported precision.

### Per-copy results

The shop and hand sales columns count their respective phase-specific event streams. The order statistic uses complete `full` or `block` searches. Lost-after-rescue counts distinct lost blinds, joining each hand to its blind within the same copy and game seed.

| Step | Copy | Wins | Wilson 95% | Mean blinds | Shop / hand sales | Moves/g | Shop / other moves | Cap hits | Extra / lost | Best order | Lost after rescue |
|---|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 100M | s1 | 95 | 7.83–11.48% | 12.169 | 3,404 / 17 | 0.041 | 41 / 0 | 1 | 8 / 905 | 72.72% | 71 |
| 100M | s2 | 122 | 10.31–14.37% | 13.611 | 3,441 / 3 | 0.044 | 44 / 0 | 1 | 2 / 878 | 69.04% | 85 |
| 100M | s3 | 142 | 12.17–16.50% | 12.466 | 3,726 / 13 | 6.239 | 6,239 / 0 | 210 | 12 / 858 | 71.33% | 49 |
| 150M | s1 | 171 | 14.89–19.56% | 13.114 | 3,528 / 11 | 0.004 | 4 / 0 | 0 | 4 / 829 | 67.97% | 76 |
| 150M | s2 | 177 | 15.46–20.19% | 13.998 | 3,257 / 5 | 0.180 | 180 / 0 | 2 | 0 / 823 | 69.87% | 66 |
| 150M | s3 | 237 | 21.17–26.43% | 13.261 | 3,758 / 8 | 7.930 | 7,870 / 60 | 39 | 10 / 763 | 74.70% | 40 |
| 200M | s1 | 231 | 20.59–25.81% | 14.220 | 4,009 / 7 | 0.036 | 36 / 0 | 0 | 2 / 769 | 67.17% | 93 |
| 200M | s2 | 244 | 21.84–27.16% | 13.858 | 3,869 / 5 | 0.469 | 469 / 0 | 6 | 2 / 756 | 66.68% | 78 |
| 200M | s3 | 323 | 29.47–35.26% | 13.957 | 3,970 / 4 | 7.133 | 7,043 / 90 | 5 | 21 / 677 | 75.19% | 29 |

**MINOR:** The shop and hand sale counts are correct as separately recorded phase counts. They do not exhaust all `SellJoker` actions. At 200M the mechanics stream contains 12,090 sales, including 11,848 strict shop sales, 211 pack-opening sales, 16 recorded hand sales and 15 remaining sales outside those counted streams. Avoid describing shop plus hand sales as the complete total.

**MINOR:** The best-order denominator excludes incomplete searches. There were 12, 44 and 30 incomplete order records across the three milestones, respectively. This is a small fraction of the observed hands. A short denominator note would make the statistic reproducible.

### Panel integrity and parity

Across the 9,000 development games, the raw records establish:

- Zero dead ends, forced exits, truncations and masked actions.
- Zero scripted reorder firings, scripted reorder events or scripted shop-rule actions.
- Zero move-reference overflows.
- Complete game, mechanics and outcome records for every expected deal.

All three `.VALID` markers and AO reports are present. The final 200M panel also has a separate successful `panel_valid` report. The milestone markers record AO, finalization and summary success without a separate `panel_valid` invocation. My independent completeness and identity checks passed for both milestones.

The two parity outputs use the same trained `s3` final model and 20 smoke deals. **All recorded game content matches, with zero differing games.** Only elapsed runtime differs.

**MINOR:** The standard evaluation route without `--fast-amx` can still use `AMXEvalActor`, with a PyTorch trunk and optimized non-shop scoring. See `scripts/v3_play.py` lines 510–511 and `scripts/v3_eval_amx.py` lines 604–660. The recorded parity artifacts establish agreement between the default and `--fast-amx` evaluation modes. They do not independently prove that every reference decision used an entirely unoptimized PyTorch `model.predict` call.

## 4. Statistical comparisons

I aligned all recipes by game seed, computed each recipe's mean win outcome per deal, and formed the 1,000 paired differences.

The sign tests exclude ties and use the exact two-sided binomial probability. Welch statistics use the three individual copy win rates in each recipe. I independently calculated the Student-t tail probabilities by numerical integration.

| Baseline | Δ pp | Paired 95% CI, pp | Positive / negative | Sign p | Welch t | df | Welch p |
|---|---:|---|---:|---:|---:|---:|---:|
| `ent100_200m` | −13.30 | [−15.31, −11.29] | 123 / 383 | 4.359e−32 | −4.101 | 3.015 | 0.02598 |
| `fork50m_200m` | −11.73 | [−13.72, −9.74] | 134 / 375 | 1.976e−27 | −3.750 | 2.714 | 0.03926 |
| `ent100_300m` | −11.50 | [−13.56, −9.44] | 150 / 369 | 2.526e−22 | −3.902 | 2.204 | 0.05103 |
| `entmv015` | −9.57 | [−11.55, −7.58] | 148 / 343 | 7.032e−19 | −3.238 | 2.226 | 0.07249 |
| `jm_silu_200m` | −9.33 | [−11.21, −7.45] | 146 / 357 | 1.959e−21 | −1.574 | 3.123 | 0.21007 |
| `ent_floor_200m` | −1.83 | [−3.64, −0.02] | 194 / 238 | 0.03844 | −0.215 | 2.503 | 0.84623 |
| `v3_noao200m` | −0.50 | [−2.36, +1.36] | 212 / 230 | 0.41877 | −0.171 | 2.156 | 0.87920 |

**All seven comparisons reproduce.**

The draft appropriately cautions that the deal-level analysis is conditional on these trained copies and that the Welch tests have limited power with only three training copies. Retain those qualifications.

**MINOR:** Treat the secondary comparisons as exploratory. The marginal sign-test result against `ent_floor_200m` is particularly weak evidence after considering multiple comparisons and the large training-copy variation. The comparison against `v3_noao200m` fails to detect a difference. It does not establish equivalence.

### Paired milestone gains

| Progression | Copy | Gain | New wins / lost wins | Exact two-sided p |
|---|---|---:|---:|---:|
| 100M to 150M | s1 | +7.60 pp | 110 / 34 | 1.520e−10 |
| 100M to 150M | s2 | +5.50 pp | 120 / 65 | 6.404e−5 |
| 100M to 150M | s3 | +9.50 pp | 156 / 61 | 8.828e−11 |
| 150M to 200M | s1 | +6.00 pp | 126 / 66 | 1.781e−5 |
| 150M to 200M | s2 | +6.70 pp | 148 / 81 | 1.129e−5 |
| 150M to 200M | s3 | +8.60 pp | 170 / 84 | 7.307e−8 |

All six comparisons reproduce. Every copy improved on the fixed development panel.

## 5. Failure analysis

### Ante progression

I counted beaten boss blinds directly from the blind records. Conditional clear rates divide the boss count for an ante by the preceding ante's boss count. Late-loss share divides the number of losses after beating Ante 5 by all losses.

| Recipe | Bosses beaten, A1 through A8 | Conditional A6 / A7 / A8 | A6–8 loss share |
|---|---|---|---:|
| `cap256` | 2934 / 2855 / 2819 / 2701 / 2405 / 1989 / 1374 / 798 | 82.70 / 69.08 / 58.08% | 72.98% |
| `cap256 s3` | 971 / 949 / 938 / 901 / 818 / 694 / 525 / 323 | 84.84 / 75.65 / 61.52% | 73.12% |
| `cap256 s1+s2` | 1963 / 1906 / 1881 / 1800 / 1587 / 1295 / 849 / 475 | 81.60 / 65.56 / 55.95% | 72.92% |
| `ent100_200m` | 2934 / 2877 / 2850 / 2762 / 2527 / 2222 / 1800 / 1197 | 87.93 / 81.01 / 66.50% | 73.77% |
| `fork50m_200m` | 2958 / 2916 / 2881 / 2790 / 2564 / 2234 / 1789 / 1150 | 87.13 / 80.08 / 64.28% | 76.43% |
| `entmv015` | 2945 / 2893 / 2849 / 2750 / 2516 / 2155 / 1662 / 1085 | 85.65 / 77.12 / 65.28% | 74.73% |
| `v3_noao200m` | 2919 / 2866 / 2826 / 2709 / 2390 / 1931 / 1346 / 813 | 80.79 / 69.70 / 60.40% | 72.11% |

The main interpretation holds. `cap256` trails the control by Ante 5, with its largest conditional deficit at Ante 7. The active mover also underperforms the control in the late antes.

**MINOR:** A few values in the Markdown table appear to have been derived from already-rounded percentages.

- `s1+s2` conditional A7 is 849/1295 = **65.56%**, which rounds to **65.6%**, rather than 65.5%.
- The exact pooled A5 deficit is 122/3000 = **4.07 pp**, which rounds to **4.1 pp**, rather than 4.0 pp.
- The exact 100M win-rate deficit is 404/3000 = **13.4667 pp**, which rounds to **13.47 pp**, rather than 13.46 pp.

### Economy and mechanics

The raw visits, mechanic counts and event streams reproduce the economy table with the following values.

| Per-game metric | cap256 | ent100 | fork50m | entmv015 | noao |
|---|---:|---:|---:|---:|---:|
| Median A5 / A8 shop cash | 46 / 74 | 48 / 74 | 49 / 76 | 45 / 65 | 51 / 72 |
| Strict shop sales | 3.949 | 4.112 | 4.331 | 4.321 | 4.086 |
| BuyCard | 7.473 | 7.516 | 7.664 | 7.592 | 7.267 |
| Reroll | 10.013 | 11.126 | 10.713 | 11.747 | 10.777 |
| SkipBlind | 5.181 | 5.686 | 5.532 | 5.630 | 4.555 |
| RedeemVoucher | 0.674 | 0.717 | 0.769 | 0.664 | 0.761 |
| OpenBooster | 6.746 | 6.056 | 6.531 | 5.964 | 6.336 |
| Celestial / Buffoon | 4.563 / 2.038 | 4.119 / 1.789 | 4.503 / 1.917 | 3.975 / 1.874 | 4.393 / 1.855 |
| Arcana / Spectral / Standard | .083 / .013 / .050 | .054 / .087 / .006 | .046 / .057 / .008 | .048 / .063 / .003 | .030 / .047 / .011 |
| BuyAndUse | 3.808 | 4.099 | 4.048 | 4.043 | 3.786 |
| Planet / Tarot | 2.419 / 1.389 | 2.621 / 1.478 | 2.554 / 1.494 | 2.531 / 1.512 | 2.289 / 1.498 |
| UseConsumable | 0.509 | 0.506 | 0.535 | 0.505 | 0.456 |
| PlayHand | 34.749 | 35.128 | 36.665 | 36.263 | 36.292 |
| Discard | 10.120 | 9.220 | 8.483 | 7.981 | 9.122 |
| Moves | 2.546 | 5.380 | 6.226 | 4.359 | 0 |
| Best-order share | 69.64% | 75.06% | 76.81% | 72.80% | 67.36% |
| Lost after rescue | 200 | 95 | 95 | 135 | 234 |

**MINOR:** Check rounding of the fork's `PlayHand` value. The raw 36.66533 rounds to 36.67. The no-AO Buffoon rate is 1.85467, which rounds to 1.85.

**MINOR:** Line 133 claims Arcana and Spectral packs are below 0.1/game across all recipes. That is true for each category individually in the five-column economy table. It is false across every comparison recipe. `jm_silu_200m` opened 0.153 Arcana packs/game, and `ent_floor_200m` opened 0.165 Arcana and 0.107 Spectral packs/game. The combined Arcana plus Spectral rate also exceeds 0.1 for several recipes in the displayed table.

**MINOR:** Per-game activity is affected by survival duration and skipping. The table is descriptive. It cannot independently establish which shopping or hand-playing decisions caused the late losses.

## 6. Training trajectory and diagnostics

I parsed the original and recovery logs independently and compared the nearest logged block at each requested step for each training copy.

The numeric trajectory entries in `readout.json` reproduce at their recorded precision, including the additional 15M row, value loss, move substep share and phase probes.

| Step | Effective entropy, cap / control | Approx. KL, cap / control | KL ratio | Clip fraction, cap / control | Explained variance, cap / control | Training win %, cap / control | Moves, cap / control |
|---|---|---|---:|---|---|---|---|
| 5M | 2.080 / 1.977 | .02487 / .01263 | 1.97× | .1453 / .1015 | .746 / .797 | 0.0 / 0.2 | .025 / .118 |
| 15M | 2.010 / 1.900 | .02673 / .01337 | 2.00× | .1353 / .0924 | .651 / .734 | 0.5 / 1.0 | .002 / .002 |
| 25M | 1.853 / 1.740 | .02770 / .01673 | 1.66× | .1297 / .0885 | .756 / .762 | 1.2 / 2.7 | .002 / .002 |
| 50M | 1.433 / 1.300 | .03290 / .01747 | 1.88× | .1147 / .0718 | .754 / .803 | 4.5 / 6.2 | .005 / .625 |
| 75M | .851 / .798 | .04163 / .01760 | 2.37× | .0997 / .0641 | .806 / .757 | 7.2 / 16.2 | .030 / 4.497 |
| 100M | .392 / .319 | .04443 / .01687 | 2.63× | .0861 / .0541 | .801 / .788 | 12.2 / 21.0 | 2.323 / 6.933 |
| 125M | .262 / .206 | .05923 / .01460 | 4.06× | .0679 / .0432 | .798 / .749 | 16.8 / 33.3 | 2.732 / 6.707 |
| 150M | .209 / .166 | .03003 / .01300 | 2.31× | .0533 / .0345 | .788 / .807 | 17.8 / 31.0 | 2.847 / 7.330 |
| 175M | .172 / .146 | .01577 / .00869 | 1.81× | .0361 / .0234 | .772 / .803 | 22.2 / 33.2 | 1.597 / 6.880 |
| 198M | .145 / .137 | .00837 / .00342 | 2.45× | .0206 / .0112 | .791 / .770 | 25.0 / 35.3 | 2.622 / 5.737 |

### Evidence across the full learning window

To check whether the KL result depends on a few selected snapshots, I also calculated the mean over each copy's logged observations between 50M and 150M, then averaged the three copy means.

| Metric | cap256 | ent100_200m |
|---|---:|---:|
| Approximate KL | 0.04097 | 0.01757 |
| Clip fraction | 0.08392 | 0.05447 |
| Effective entropy | 0.58478 | 0.49266 |
| Explained variance | 0.78718 | 0.77962 |
| Moves/game | 0.88982 | 5.36429 |

The wider model's KL averaged **2.33×** the control's, with **1.54×** the clip fraction. This strengthens the descriptive finding that policy updates were larger.

There were also intermittent large KL spikes. The largest observed values in that interval were 0.172 for `s1`, 1.68 for `s2` and 0.339 for `s3`. The respective control maxima were 0.0904, 0.0899 and 0.104. The wider network's per-copy median KL values were 0.0447, 0.0367 and 0.0354, compared with 0.0186, 0.0175 and 0.0156. The difference persists beyond the outliers.

**MINOR:** The claim of 2.0×–4.1× higher KL at every checkpoint is numerically incorrect. The sampled range is approximately **1.66×–4.06×**, with ratios below 2× at 5M, 25M, 50M and 175M. The 125M value is the largest displayed cross-copy snapshot. It is not the full-log peak.

**MINOR:** The `s3` snapshot range of 0.028–0.038 misses its 75M value of 0.0397 and understates the full-log variability. Its 50M–150M mean was 0.03757.

**MINOR:** The selected cross-copy entropy probes and selling values broadly support the draft's description, although their paths were not strictly monotonic. Label the snapshots and their averaging method. The trajectory table's `-H` heading should read `−entropy_loss` or `H_eff`.

### Entropy and critic interpretation

The logs provide evidence against a sustained global entropy collapse or catastrophic critic failure.

They cannot exclude phase-specific exploration failures, biased value predictions in important late-game states or other local training problems. In particular, `scripts/v3_policy.py` defines the effective entropy objective as a move-weighted real-action entropy. A low move probability can itself raise that objective relative to an otherwise similar active-mover policy.

The higher effective entropy therefore deserves care when comparing the two architectures. The low move activity is itself evidence of a specific exploration or policy-learning difference.

Explained variance is broadly comparable across the central training window. The 15M cross-copy value of 0.651 is outside the draft's quoted 0.75–0.81 range. The draft should limit its claim to the absence of sustained aggregate collapse.

## 7. Gate reconstruction

| Metric | s1 | s2 | s3 |
|---|---:|---:|---:|
| Final win rate | 23.1% | 24.4% | 32.3% |
| Evaluation moves/game | 0.036 | 0.469 | 7.133 |
| Cap hits/game | 0 | 0.006 | 0.005 |
| Lost-blind extra steps | 0.002601 | 0.002646 | 0.031019 |
| Last-five substep share | 0.001978 | 0.003736 | 0.129000 |
| Last-five training sells/game | 4.024 | 3.846 | 3.884 |
| Minimum recorded sells/game from 25M | 1.88 | 2.15 | 1.89 |
| Gate entropy at 145M–155M | 0.2387 | 0.2179 | 0.1921 |

| Gate | Independent outcome | Evidence |
|---|---|---|
| G0 | PASS | Three verified finals, valid final panel, no unresolved guard stop |
| G1 | PASS | All copies meet substep, cap-hit and lost-blind overhead ceilings |
| G2 | FAIL | Only `s3` reaches one evaluation move/game |
| G3 | FAIL | 26.60% pooled versus the required >39.90%, with all copies below 35% |
| Overall | **FAIL, rc 1** | Matches the saved gate and launch log |

The saved gate object also matches the gate embedded in the draft JSON.

**MINOR — Resume-log boundary:** The gate parser retains original log blocks before the first resumed log observation, instead of cutting precisely at the saved resume checkpoint. This retains one discarded observation per copy. For the entropy window, the effect is 0.238656 versus 0.238694 for `s1`, and 0.217894 versus 0.217803 for `s2`. `s3` is unchanged. The Markdown values at three decimal places and all gate decisions remain unchanged. For future campaigns, use the manifest's checkpoint step as the cutoff.

**MINOR — G0 wording:** The preregistration says zero `guard.STOPPED`. One stop did occur. G0 passes under the documented recovery amendment and the implemented gate's treatment of archived stops. Phrase this as “no unresolved guard stop after R0” to preserve the historical record.

## 8. Scientific conclusions and recommended disposition

### Supported by the evidence

- Widening this architecture under the existing training recipe substantially reduced development-panel performance.
- Every widened copy scored below every `ent100_200m` copy.
- The large deficit was already present before the interruption. The control led by 13.47 pp at 100M, 14.37 pp at 150M and 13.30 pp at 200M.
- The wider network had larger measured PPO policy changes and more clipping.
- Only `s3` developed sustained high-frequency joker movement. It beat the average of `s1` and `s2` by 8.55 pp and still trailed the weakest control copy by 4.60 pp.
- The observed selling behavior and losing-blind overhead give strong evidence against the previously observed selling-collapse and prolonged-stalling failure modes.
- The improvement from 100M to 200M was similar for the two recipes, at +14.63 pp and +14.47 pp.

### Claims requiring qualification

**MINOR:** The interruption cannot explain the initial deficit. The available experiment cannot quantify its effect on the subsequent trajectory. There was no uninterrupted matched continuation.

**MINOR:** Matching parity records, the pre-launch review and successful integrity checks substantially reduce concern about implementation and evaluation errors. They cannot exclude every possible bug. Replace the categorical “Not a code, eval, or stall bug” with a statement describing which checks passed.

**MINOR:** `s3` provides an association between more frequent moves, better measured joker order and more wins. One active training copy cannot establish the causal benefit of moving jokers. The rescue diagnostic concerns a better ordering for a particular observed hand. It does not establish that the policy could have selected that order with its available information or converted every rescued blind into a game win.

**MINOR:** Specify that the pre-launch 42-slice tests use numerical tolerances. The reviewed test checks FP32 updates within `2e-5` and Metal NA updates within `2e-3`. The archived pre-launch review reports static inspection of Metal gradients. This audit did not rerun those tests.

**MINOR:** Replace the stale independent-verification placeholder once the report is archived.

### Final recommendation

Accept the campaign as a **valid negative result** for the tested `(256,128)` architecture and unchanged optimization schedule. Retain `ent100_200m` as the development-panel record. Keep both confirmation panels untouched for this recipe.

Correct the baseline parameter count, per-copy probe claims and causal language before publication. A reduced-learning-rate experiment is a defensible next hypothesis for owner consideration. Its outcome remains uncertain.

The audit applied **Prove It Works** by checking the raw model, evaluation and recovery artifacts, and **Explain the Number** by independently reconstructing the pairing, denominators, uncertainty estimates and full-window training diagnostics.
