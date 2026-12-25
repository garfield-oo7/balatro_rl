# Independent Read-Only Audit: `v3_arm_t_tarot_steps` Readout

- **Reviewer:** GPT-6.3-Astra (`codex`, `gpt-6.3-astra`, `reasoningEffort: "high"`, strictly read-only)
- **Thread:** [Astra read-only readout audit: v3\_arm\_t\_tarot\_steps](t3-thread://v2/577113d0-e720-42ff-9257-38decc4b23bc/thread:delegated-task:command%3Amcp%3A4ec6d4c0-fd5e-460c-bd3d-123cf1a9e090%3Adelegate-task%3Afc8969c1-04f4-4160-a6a7-95d34745e2ae)
- **Date:** 26 Dec 2026
- **Reconciliation status:** All 11 publication blockers and all minor qualifications reconciled in `notes/decisions/v3/tarot_steps/readout.md` and `readout.json`.

---

## Verbatim Audit Report

# BLOCKERS FOUND

**The primary result and `PASS_HEALTHY` verdict are correct.** The draft readout needs factual corrections before publication. None requires retraining or reevaluation.

## Publication blockers

| Draft lines | Finding and required correction |
|---|---|
| 18–21, 96 | Remove “zero anomalies” and “completely clean.” Training recorded **five dead ends**, all during pack opening in Antes 6–8, distributed 0/2/3 across copies. Forced-exit rates reached 0.005 in 11/23/23 logged windows. Maximum approximate KL was 0.228/0.0444/0.127. The spikes subsided, and evaluation recorded zero dead ends or forced exits. |
| 19 | Training took **137 min 36 s**, averaging **72,674 combined real steps/s**. The stated 81k–86k describes early throughput. Heartbeat maximum RSS ranged from **0.94 to 1.57 GiB**, including startup. |
| 19 | AC was recorded at training and primary evaluation launch. The Mac’s power history shows brief battery use during training, including 03:44:52, 03:46:57 and 04:00:10 SGT. Do not claim uninterrupted AC. The milestone evaluations lack separate launch-power records. |
| 20 | The post-training `0/1,000` parity result lacks a saved supporting artifact in the supplied job. The available smoke log documents a 16,384-step preflight training run. Supply the parity evidence or remove the claim from Markdown and JSON. |
| 21 | Evaluation **move-reference overflow** was zero. `hand_ref_overflow` is null throughout. Narrow the claim accordingly. |
| 16, 23, 111–121 | Calculate ratios from raw counts. Arcana **1,514/163 = 9.29×**, Spectral **488/262 = 1.86×**, Tarot `UseConsumable` **287/217 = +32.3%**. Voucher and skip differences are **−0.072/g** and **−0.022/g**. |
| 26–27 | **344 targeting Tarots** were sold in recorded events, comprising 338 shop sales and six pack-opening sales. The 400 figure includes 56 non-targeting Tarots. Compare six held targeting uses with **344 recorded targeting sales, 0.115/g**. Remove unsupported claims about free acquisition and $1 proceeds. |
| 56 | The hand-event stream contains **31 hand-phase Joker sales**, distributed 13/10/8. Shop sales were 13,303 and pack sales 38. Two further sales remain unclassified against 13,374 mechanics sales. |
| 38 | The exact 150M-to-200M increase is **+6.83 pp**, from 205 additional wins across 3,000 games. |
| 25–28 | Present the explanation for the plateau as hypotheses. These records establish low targeting volume and similar late-ante survival. They cannot establish why win rate stopped improving or that targeting was insufficient to reshape the deck. |
| 137–138 | Explicitly distinguish milestone markers from full validation. The 100M validator rejected all three checkpoint filenames as expected. No 150M validator output was saved. Both milestone markers record AO, finalization and summary success only. |

Evidence includes the training dead ends for s2 (`jobs/v3_arm_t_tarot/run/runs/jackdaw_1.3.0/v3_arm_t_s2/dead_ends.jsonl`), s3 (`jobs/v3_arm_t_tarot/run/runs/jackdaw_1.3.0/v3_arm_t_s3/dead_ends.jsonl`), heartbeats (`jobs/v3_arm_t_tarot/run/logs/arm_t_200m/heartbeats.tsv`), and 100M validator output (`jobs/v3_arm_t_tarot/run/logs/arm_t_200m/eval_v3_arm_t_100m_123_panel_valid.txt`).

## Independently verified results

| Milestone | Wins / 3,000 | Win rate | Wilson 95% | 1,000-deal 95% CI | Copy SD | Mean blinds | Extra steps per lost blind |
|---|---:|---:|---|---|---:|---:|---:|
| 100M | 797 | 26.57% | 25.02–28.18% | 24.50–28.63% | 2.72 pp | 14.1893 | 246/2,203 = 0.1117 |
| 150M | 988 | 32.93% | 31.27–34.64% | 30.70–35.17% | 3.10 pp | 13.8443 | 77/2,012 = 0.0383 |
| 200M | 1,193 | 39.77% | 38.03–41.53% | 37.42–42.11% | 0.83 pp | 14.6440 | 219/1,807 = 0.1212 |

| Primary comparison against `ent100_200m` | Verified |
|---|---:|
| Baseline wins | 1,197/3,000 |
| Difference | −0.1333 pp |
| Paired deal CI | [−2.0987, +1.8320] pp |
| Sign test | +254/−240, p = 0.558660 |
| Welch test across training copies | t = −0.084591, df = 2.405986, p = 0.939114 |
| Mean blinds difference | +0.07367 |
| Deals won by any / every copy | 626/191 vs 618/182 |

All seven final recipe comparisons reproduce to the draft’s stated precision apart from minor rounding. All six within-copy milestone progression comparisons reproduce.

| 200M diagnostic | s1 | s2 | s3 |
|---|---:|---:|---:|
| Wins | 407 | 391 | 395 |
| Minimum training sales/game after 25M | 2.50 | 2.28 | 2.08 |
| Final five move sub-step shares | 10.372% | 8.240% | 12.940% |
| Final five Tarot sub-step shares | 0.2662% | 0.1684% | 0.4906% |
| Moves/game | 5.494 | 4.481 | 8.171 |
| Move cap hits | 2 | 0 | 3 |
| Targeting uses, pack / held | 230/0 | 188/0 | 351/6 |
| Death uses / reorders | 5/1 | 13/9 | 13/5 |
| Maximum extra steps on a lost blind | 36 | 8 | 15 |

The gate independently resolves to **G0 pass, G1 pass, G2 pass, G3 fail**, correctly yielding `PASS_HEALTHY`, exit code 2.

The 200M survival counts for Antes 1–8 are **2,934 / 2,894 / 2,859 / 2,769 / 2,553 / 2,222 / 1,789 / 1,193**. The late-ante loss share is **1,360/1,807 = 75.26%**, against **1,330/1,803 = 73.77%**. The reported conditional rates reproduce.

## Provenance and training

All three manifests match the registered recipe, exact SiLU flags, zero AO, and committed code. All nine evaluated model hashes match their files and artifact ledgers. All 9,000 checkpoint game records contain the correct model identities, fast-AMX mode and complete unique development deals. The frozen launchers and copied supervision records match byte-for-byte.

| Artifact | Verified SHA-256 |
|---|---|
| Preregistration | `5dd18e0d9bbf99b61327e3e2e65b4aa42f364c9fa5037d9b7d72e0174b1c0ee2` |
| Native binary | `8aee29e951d1848fd7c3a50c045d8134be3ebf1f8d5b70d0ef2315cc869e5d9f` |
| s1 final | `a01f1da4bcf5786781bde094edb6ed68b28eb3fff9d89d631d8168761b0564a5` |
| s2 final | `d00b71361370f4128531a2772b2dfd285a6e9a73ae66757204dc269d14546dff` |
| s3 final | `0fd6f6a866b37ea4bce2d37690559137572afd82524932dd5b6dbb682548b2ea` |

Commit `bcc553b61b7b1d33b1e49fb3b18d1d77952a503e` and jackdaw `8eb474ef` match. Serialized parameter counts reproduce at 2,181,221 versus 2,179,141. All training deal logs use their assigned `TRAIN` prefixes. No campaign holdout artifacts, guard stops, crashes, training NaNs or chain errors were found. All recorded launches and completions fall inside the SGT window.

| 50M–150M pooled training means | Arm T | Control |
|---|---:|---:|
| Approximate KL | 0.018733 | 0.017549 |
| Clip fraction | 0.056363 | 0.054454 |
| Effective entropy | 0.497198 | 0.492407 |
| Explained variance | 0.773554 | 0.779663 |
| Moves/game | 4.6227 | 5.3833 |

The nearest-step trajectory reproduces. The control pooled KL rounds to **0.0175** at four decimal places. The control’s equally weighted copy mean rounds to 0.0176.

## Minor qualifications

- Report 1,253 non-targeting Tarot pack picks, including Judgement and Emperor, or explicitly label 1,225 as the five named cards. The targeting split is 616 Tarot plus 153 Spectral pack picks.
- Include the registered Tarot versus Joker sub-step comparison shown above.
- The three-copy SD is descriptively smaller. Three training seeds cannot establish improved reproducibility or statistical equivalence. Secondary Welch comparisons are nominal and unadjusted.
- Treat the deal-level interval as the primary interval for these fixed copies. The pooled Wilson interval ignores shared deals.
- The draft’s pending reviewer link does not yet exist. This strictly read-only audit created no file.

**Recommended conclusion:** Arm T substantially increased Arcana and Spectral pack use. It won four fewer development games than the record recipe, with no detectable win-rate difference. Held targeting remained rare, and late-ante losses remained concentrated. The registered new-record gate failed, so the holdouts remain untouched.
