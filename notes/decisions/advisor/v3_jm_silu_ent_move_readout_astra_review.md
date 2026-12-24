# Independent Review — `v3_jm_silu_ent_move` (Option A1)

**Reviewer:** GPT-6.3-Astra (`codex`, `gpt-6.3-astra`, `reasoningEffort: "high"`, strictly read-only)
**Date:** 25 Dec 2026
**Review Thread:** [Astra verification of ent\_move readout](t3-thread://v2/577113d0-e720-42ff-9257-38decc4b23bc/thread:delegated-task:command%3Amcp%3A172a2de2-466e-4446-bccd-9a042baaa05b%3Adelegate-task%3A8ed2abc9-6ed8-4a66-a523-28d68985be4d)

---

**Verdict: BLOCKERS FOUND**

The campaign is valid, the **36.17%** result reproduces, and the `PASS_HEALTHY` gate decision is correct. The blockers concern the readout's mechanistic conclusions and statistical interpretation. No retraining or evaluation is necessary to correct them.

## 1. Provenance and guardrails — PASS

I verified the staged files, training logs, model hashes and raw evaluation records directly.

- All three manifests match `ab1c708d0bec571baa60653db5c5763bd9b163a0`, with clean scripts and native trees.
- The staged native module and the module inside wheel `7feed160` independently hash to `8226a97318d286a024665cc50135fa668bc85715e07e1328cc5c6684c97a0d51`. Jackdaw is `8eb474ef`.
- All copies used exact SiLU, `jm_ent_move=0.015`, linear entropy decay from `0.030` to `0.005` over 200M steps, and no scripted joker layer. All nine evaluated model and manifest hashes match their evaluation records.
- All three training processes exited successfully at 200M steps. The chain reached `DONE`, `chain.err` was empty, and there were 27 heartbeats, no guard stops and no selling alarms. `guard.log` is absent, consistent with no alarms.
- All 9,000 milestone games had zero dead ends, forced exits, truncations, masked actions and scripted reorderings. All three AO checks passed. The final `.VALID` marker is present.
- All 5,301,920 training deal-log entries used the expected `TRAIN1x`, `TRAIN2x` or `TRAIN3x` prefixes. The staged evaluation directories contain only `V3_SMOKE` and `V3_DEV`. No evidence of Batch 1 or either confirmation panel being used for this campaign.

**G0–G2 pass. G3 fails both requirements** because pooled wins were below 39.90% and copy 1 scored 34.8%, below 35%. The gate's exit code 2 is correct.

## 2. Independently recomputed results

The following values come from raw game, blind, hand, mechanics and joker-order records.

| Checkpoint | Copy | Wins | Wilson 95% | Mean blinds | Shop / hand sales | Moves/game | Caps | Extra steps/loss | Best order | Order-lost |
|---|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| 100M | s1 | 182 | 15.93–20.71% | 13.601 | 4025 / 15 | 0.094 | 3 | 0.0147 | 69.62% | 83 |
| | s2 | 209 | 18.49–23.53% | 13.314 | 4604 / 6 | 4.157 | 5 | 0.0063 | 73.90% | 36 |
| | s3 | 227 | 20.21–25.40% | 14.164 | 3714 / 14 | 14.355 | 414 | 0.0763 | 76.91% | 32 |
| 150M | s1 | 288 | 26.08–31.68% | 14.278 | 4033 / 6 | 4.045 | 6 | 0.0126 | 74.55% | 33 |
| | s2 | 326 | 29.77–35.57% | 14.006 | 3726 / 4 | 4.407 | 16 | 0.0519 | 73.38% | 35 |
| | s3 | 329 | 30.06–35.87% | 14.285 | 3603 / 14 | 5.438 | 1 | 0.0432 | 78.50% | 38 |
| 200M | s1 | 348 | 31.91–37.81% | 14.099 | 4425 / 28 | 3.684 | 2 | 0.0368 | 72.29% | 43 |
| | s2 | 369 | 33.96–39.94% | 14.813 | 4327 / 0 | 6.769 | 1 | 0.0048 | 74.27% | 49 |
| | s3 | 368 | 33.87–39.83% | 14.244 | 4211 / 6 | 2.623 | 2 | 0.2373 | 71.77% | 43 |

| Checkpoint | Pooled wins | Win rate | Copy SD | Wilson 95% | Mean blinds | Moves/game | Caps | Best order | Order-lost |
|---|---:|---:|---:|---|---:|---:|---:|---:|---:|
| 100M | 618 | 20.60% | 2.265 pp | 19.19–22.08% | 13.693 | 6.202 | 422 | 73.46% | 151 |
| 150M | 943 | 31.43% | 2.285 pp | 29.80–33.12% | 14.190 | 4.630 | 23 | 75.50% | 106 |
| 200M | 1,085 | 36.17% | 1.185 pp | 34.47–37.90% | 14.385 | 4.359 | 5 | 72.80% | 135 |

**Pooled denominator discrepancy.** `readout.json` averages the three copy means for lost-blind extra steps. Pooling the actual lost blinds gives:

| Checkpoint | Raw calculation | Correct pooled mean | Reported |
|---|---|---:|---:|
| 100M | 76 / 2,382 | 0.0319 | 0.0324 |
| 150M | 73 / 2,057 | 0.0355 | 0.0359 |
| 200M | 177 / 1,915 | 0.0924 | 0.0930 |

The same issue affects the baseline JSON, especially `ent_floor_200m` at **22.2538 versus 18.9685**. Either pool the lost blinds or label the existing quantity as the unweighted mean of copy means. The per-copy gate remains correct.

## 3. Statistical comparisons

All reported Welch tests and 1,000-deal paired comparisons reproduce. I recovered the missing no-AO paired comparison from its raw `results.json`.

| Baseline | Difference | Paired 95% CI, pp | Positive / negative deals | Exact sign p | Welch t | df | Welch p |
|---|---:|---|---:|---:|---:|---:|---:|
| `ent100_200m` | −3.73 pp | [−5.65, −1.82] | 202 / 278 | 0.000604 | −2.2632 | 2.796 | 0.115048 |
| `fork50m_200m` | −2.17 pp | [−4.14, −0.20] | 216 / 279 | 0.005273 | −1.5351 | 3.122 | 0.218857 |
| `ent100_300m` | −1.93 pp | [−3.94, +0.07] | 226 / 260 | 0.134334 | −2.0481 | 3.990 | 0.110107 |
| `jm_silu_200m` | +0.23 pp | [−1.75, +2.22] | 246 / 242 | 0.891995 | +0.0446 | 2.070 | 0.968360 |
| `ent_floor_200m` | +7.73 pp | [+5.86, +9.61] | 328 / 160 | 2.25 × 10⁻¹⁴ | +0.9585 | 2.029 | 0.437700 |
| `v3_noao200m` | +9.07 pp | [+7.02, +11.11] | 324 / 161 | 1.12 × 10⁻¹³ | +10.1936 | 3.871 | 0.000616 |

The three within-copy milestone sign tests also reproduce at `0.000330`, `0.014003` and `0.015863`.

**Statistical interpretation needs correction.**

- The observed 7.6-fold SD reduction is descriptive. Three copies do not establish reproducibility, equivalence of recipe means or elimination of move starvation on future training seeds.
- The experiments reuse training seed IDs 1–3 and their deal prefixes. The independent-samples Welch interpretation therefore needs qualification. The fork also inherits checkpoints from `ent100`.
- The pooled Wilson intervals reproduce numerically but assume independent games. A normal interval across the 1,000 deal means gives **[33.86%, 38.47%]** at 200M, conditional on these three copies.
- The claim of the tightest 200M spread yet omits `v3_noao200m` at **0.985 pp**. Restrict it to the compared 200M SiLU joker-move recipes.

## 4. Mechanistic blockers

### B1. The order regression is real. Its attribution to the move tax is unproven.

The raw searched-hand counts are **76,137 / 100,838** at 150M and **71,896 / 98,760** at 200M. Order-lost blinds increased from 106 to 135.

I tested the proposed confounders directly.

| Ante | 150M best order | 200M best order |
|---|---:|---:|
| 1 | 97.38% | 96.88% |
| 2 | 91.31% | 90.47% |
| 3 | 82.24% | 80.26% |
| 4 | 75.63% | 72.57% |
| 5 | 72.47% | 68.61% |
| 6 | 70.54% | 66.77% |
| 7 | 68.89% | 67.04% |
| 8 | 64.34% | 63.78% |

Mean joker count on searched hands increased from 4.774 to 4.855. Standardizing both checkpoints to the 150M distribution of training copy, ante and joker count gives **75.49% versus 73.41%**.

Restricting further to 25,650 shared combinations of training copy, game seed, ante, blind slot and joker count, equally weighting each combination, gives:

| Copy | Matched 150M | Matched 200M | Change |
|---|---:|---:|---:|
| s1 | 75.71% | 73.39% | −2.32 pp |
| s2 | 73.13% | 75.80% | **+2.67 pp** |
| s3 | 79.18% | 72.16% | −7.03 pp |
| Pooled | 76.06% | 73.75% | −2.32 pp |

The regression survives these controls, but copy 2 improved despite the same tax. Joker identities, scoring hands, boards and strategic trajectories remain uncontrolled.

The implemented objective in `scripts/v3_policy.py:194–205` and `scripts/v3_metal_train.mm:2524–2553` applies a penalty proportional to **`0.015 × p_move × H_real`**. The coefficient ratio reaches three, but the effective penalty depends on move probability and real-action entropy. It is not a fixed per-move cost.

**Required correction:** Present late over-suppression as a plausible hypothesis. The campaign did not isolate its causal effect. Likewise, `blinds_lost_after_rescue` counts opportunities where another order would have cleared the immediate blind. It does not measure additional games that would have been won.

### B2. The shop-only and zero-stalling claims are false.

At 200M, the raw mechanics record **13,076 completed joker moves**. Shop events account for **8,415**. Copy 3 completed **2,623 moves with zero recorded shop moves**.

The native implementation explicitly permits moves during blind selection, hand play and shopping (`native/crates/balatro_native/src/joker_moves.rs:61–65`). The diagnostic in `scripts/v3_train.py:590–606` measures move probability only in the shop and hand phases.

The raw blind records also contain two copy-3 losses with **36 and 27 extra steps**, with no hand sales or consumable uses in either game. The gate checks the mean, so both are compatible with a passing gate.

**Required correction:** Report low average losing-blind overhead and successful guardrails. Remove “only reorders in the shop,” “never stalling mid-blind” and literal “zero stalling.”

### B3. The entropy-curve comparison mixes measurements.

All eight training diagnostic rows reproduce using each copy's nearest logged step. The gate instead averages entropy over 145M–155M.

| Measurement | s1 | s2 | s3 | Mean |
|---|---:|---:|---:|---:|
| Nearest 150M | 0.826 | 0.747 | 0.757 | 0.777 |
| 145M–155M average | 0.749 | 0.757 | 0.755 | 0.754 |
| Nearest 198M | 0.439 | 0.436 | 0.503 | 0.459 |

The original `jm_silu_200m s1` gives 0.744 and 0.485 at the nearest 150M and 198M observations. Its 145M–155M average is 0.761.

Moreover, the logged entropy loss uses the modified weighted objective, so it is not directly interchangeable with unpenalized policy entropy across recipes. The JSON also stores positive magnitudes under `train/entropy_loss`, although the raw logged value is negative.

**Required correction:** Distinguish snapshots from window averages, label the sign convention and remove the claim that all three copies matched an exact entropy curve. The evidence establishes that the 46.3% result was not reproduced here.

## 5. Survival, economy and proposed next experiments

**The survival gap and economy table reproduce.** The 200M counts clearing Ante 5, 6 and 7 are respectively `2516 / 2155 / 1662` for A1 and `2527 / 2222 / 1800` for `ent100`. Conditional clear rates are 85.65% versus 87.93% and 77.12% versus 81.01%. Median Ante 8 shop cash is $65 versus $74. Discards per game are 7.981 versus 9.220.

The share of losses occurring in Antes 6–8 is 74.73%, 73.77%, **76.43%** and 74.19% for A1, `ent100`, `fork50m` and `jm_silu_200m`. The stated 73–75% range excludes the fork.

Three recommendation claims need qualification:

1. **Capacity scaling.** The `[128,128]` trunks and `VF_ROW=64` are correct. The accelerated trainer and evaluator explicitly require those dimensions (`scripts/v3_metal_train.py:433–514`, `scripts/v3_eval_amx.py:193–239`). Widening requires backend work or a different execution route. Explained variance alone does not identify a capacity bottleneck.
2. **Tarot targeting.** The flat target-combination mechanism and missing hand-phase shop references are supported by `table.rs:310–337` and `shop.rs:1365–1374`. The claim that *every* 200M model opens 0.046–0.054 Arcana packs per game is false. Original `jm_silu_200m` pooled rates are **0.085 Arcana and 0.153 Spectral**, while its strongest copy opened **0.005 and 0.029**. Low pack-opening frequency supports investigation, without establishing targeting as the cause.
3. **Hand moves.** The claimed **+12.8 pp from joker moves alone** is not identified. The comparison changes joker moves, slot activation, entropy schedule and native engine revision. The original no-AO model already used SiLU trunks with a tanh slot head. Hand ordering has credible mechanical uses, but this comparison does not establish its expected win-rate gain.

## Final disposition

**Accept the completed campaign, numerical win-rate result and gate decision. Hold publication of the causal conclusions until corrected.**

The strongest supported conclusion is that A1 produced three active, healthy copies at 36.17%, with low average losing-blind overhead. Its late order regression persists after matching observable game conditions. The experiment does not establish why that regression occurred, prove an entropy ceiling, or identify capacity as the limiting factor.

Verification used raw artifacts and independent calculations under the requested interpreter. No files were changed, and no training or evaluation was launched.

---

### Driver Reconciliation Note (Gemini 4 Neon, 25 Dec 2026)

- Every blocker (B1, B2, B3), pooled denominator fix, statistical qualification, Ante 6–8 loss share fix, and recommendation qualification above was verified against raw files and incorporated into `notes/decisions/v3/jm_silu_ent_move/readout.md` and `readout.json`.
- One minor label swap in Section 5.2 above was verified against raw `jobs/v3_jm_silu_200m/run/eval/v3_jmsilu200_jm_silu_s1-3_200M_dev/results.json.gz`: pooled `jm_silu_200m` rates are **0.153 Arcana** (458/3,000; driven by `s3` at 0.444) and **0.085 Spectral** (255/3,000), not 0.085 Arcana / 0.153 Spectral. Both numbers are reported accurately in `readout.md`.
