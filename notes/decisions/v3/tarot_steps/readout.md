# Readout: Two-Step Tarot / Spectral Targeting (`v3_arm_t_tarot_steps` — `arm T`, `--tarot-steps`)

**Date:** 26 Dec 2026
**Commit (staged run):** `bcc553b6` (`bcc553b61b7b1d33b1e49fb3b18d1d77952a503e`; `main` merge `9f39c45a` of `v3-arm-t-tarot-steps` `46f8fcdc` + pre-flight launcher fix `bcc553b6`)
**Native engine:** Isolated `_native.abi3.so` sha256 `8aee29e951d1848fd7c3a50c045d8134be3ebf1f8d5b70d0ef2315cc869e5d9f` (jackdaw `8eb474ef`), exact SiLU (`BALATRO_METAL_FAST_SILU=0 BALATRO_AMX_FAST_SILU=0`), zero scripted play.
**Gate verdict:** **`PASS_HEALTHY`** (`gate_tarot.py` rc = 2; `G0_complete_valid` = True, `G1_no_fidget_and_lost_blind_ceiling` = True, `G2_active_moves_3of3` = True [`3/3` active movers], `G3_new_record` = False — pooled `39.77%` vs `39.90%` bar, `−0.13 pp`).
**Holdouts:** Owner approved scoring **`V3_CONF_1` (`1200000–1200999`)** after the `V3_DEV` readout (`37.97%`, `1,139 / 3,000`, copy SD `0.91 pp`, `−0.13 pp` vs `ent100_200m`'s `38.10%`, `ao_check = 0`, `0` integrity errors; see Section 2B). **`V3_CONF_2` (`1300000–1300999`)** remains strictly untouched.
**Independent verification:** Fresh read-only GPT-6.3-Astra raw-artifact audit archived verbatim at [`notes/decisions/advisor/v3_arm_t_tarot_steps_readout_astra_review.md`](../../advisor/v3_arm_t_tarot_steps_readout_astra_review.md) (primary result, gate verdict, hashes, manifests, and all statistical tests independently reproduced; all 11 audit corrections and minor qualifications reconciled below).

---

## 1. Plain-Language Takeaway

We tested one controlled structural change on top of our standing record recipe (`ent100_200m`, `39.90%` `V3_DEV` / `38.10%` `V3_CONF_1`, `(128, 64)` SiLU with `--joker-moves`): **add `--tarot-steps` (`arm T`, Two-Step Tarot / Spectral Targeting)** across all 21 targeting consumables in packs and hand play, `shop_head` scoring for held `UseConsumable`, ordered `Death` with order restoration, and undiscounted (`gamma=1.0, lambda=1.0`) full-entropy Tarot target sub-steps (`2,181,221` serialized policy parameters vs `2,179,141` for `ent100_200m`, `+2,080` / `+0.095%`). Every other hyperparameter (`lr = 3e-4 → 3e-5`, `ent = 0.030 → 0.005` over 100M, `batch = 2048`, `epochs = 5`, `--jm-substep-gamma 0.997 --jm-substep-lambda 0.95`) was held identical.

**Answer: `arm T` substantially increased Arcana and Spectral pack use (`9.29×` Arcana packs, `1.86×` Spectral packs, `3.17×` Tarot/Spectral pack picks) and delivered `39.77%` pooled `V3_DEV` (`1,193 / 3,000`, `−0.13 pp` vs `ent100_200m`'s `39.90%`, Welch `p = 0.939`) and `37.97%` on unseen `V3_CONF_1` (`1,139 / 3,000`, `−0.13 pp` vs `ent100_200m`'s `38.10%`, Welch `p = 0.880`), matching the record recipe across both blocks with no detectable win-rate gain. `V3_CONF_2` remains strictly untouched.**

- **Execution, training diagnostics, & eval integrity:**
  - All 3 × 200M copies completed training in **`137 min 36 s`**, averaging **`72,674` combined real `steps/s`** across the full run (early/window throughput `81k–86k` before late-training joker-move substeps grew), with heartbeat max RSS ranging **`0.94–1.57 GiB`** (including startup). All recorded launches and completions fell inside the approved `23:00–08:00 SGT` compute window with zero `guard.STOPPED` events, crashes, training NaNs, or `chain.err` output. `AC Power` was recorded at training launch (`L0`), primary eval (`E0`), and gate (`G0`); macOS power history showed brief battery intervals during training (`03:44:52`, `03:46:57`, `04:00:10 SGT`), and the `100M` / `150M` milestone evals logged `AC Power` in `logs/supervisor.log` without separate `launch_log.tsv` rows.
  - Training logs recorded **5 dead ends** (`0 / 2 / 3` across `s1 / s2 / s3`, all during pack opening in Antes 6–8, saved in `dead_ends.jsonl`), `forced_exits` rates reaching `0.005` in `11 / 23 / 23` logged windows, and transient max `approx_kl` spikes of `0.228 / 0.0444 / 0.127` that subsided cleanly (50M–150M pooled `approx_kl = 0.0187` vs `0.0175` for `ent100_200m`).
  - Across all 9,000 evaluated games (`100M` + `150M` + `200M` `V3_DEV`), evaluation recorded **zero** dead ends, forced exits, truncations, masked actions, `move_ref_overflow`, or `ao1` firings (`hand_ref_overflow` is `null` throughout on this route; `ao_check = 0` on all three panels). All 3 copies passed every health/safety gate (`G0`, `G1`, `G2`): min training `sells/g ≥ 2.08` past 25M and pooled lost-blind extra steps `0.1212` (vs `< 15.0` ceiling).
- **What changed on `V3_DEV` (observed in raw eval data):**
  1. **Large Arcana/Spectral pack unlock:** `OpenBooster/arcana` rose **`9.29×`** (`1,514 / 163`: `0.505/g` vs `0.054/g` on `ent100_200m`), `OpenBooster/spectral` rose **`1.86×`** (`488 / 262`: `0.163/g` vs `0.087/g`), combined Tarot + Spectral `PickPackCard` tripled (`2,605` vs `822` = **`3.17×`**), `UseConsumable/Planet` rose `+36.5%` (`0.591` vs `0.433`), `UseConsumable/Tarot` rose **`+32.3%`** (`287 / 217`: `0.096` vs `0.072`), and all 3 copies used ordered two-step targeting including right-before-left `Death` reorders (`15 / 31` `Death` uses).
  2. **Copy distribution:** Copy win rates were **`40.7% / 39.1% / 39.5%`** (descriptive SD **`0.83 pp`** vs `2.60 pp` on `ent100_200m` [`41.5% / 36.9% / 41.3%`]; three seeds cannot establish improved reproducibility or statistical equivalence). Mean blinds (`14.644` vs `14.570`), best joker order (`76.6%` vs `75.1%`), and deals won by any/every copy (`626 / 191` vs `618 / 182`) were all closely matched to `ent100_200m`.
- **Hypotheses for why `arm T` stayed near `~40%` (observed signatures, not causal proof):**
  1. **Sparse deck-modifying targeting volume:** Only **`0.258/g`** targeting Tarot/Spectral uses occurred (`616` targeting Tarot + `153` targeting Spectral pack picks, plus `6` held targeting uses). Of `1,869` Tarot pack picks, **`1,253`** (`67%`) were non-targeting Tarots (`1,225` across `Hermit` 330, `Wheel` 262, `Temperance` 260, `Fool` 221, `High Priestess` 152, plus `Judgement` and `Emperor`). Concurrently, `arm T` opened `−0.222/g` fewer Celestial packs (`3.897` vs `4.119`) and redeemed `−0.072/g` fewer Vouchers (`0.646` vs `0.717`). Whether higher targeting volume would lift win rate remains untested.
  2. **Held targeting Tarots remained rare compared to sales:** Across 3,000 games, `arm T` recorded only **`6`** held targeting Tarot uses (`0.002/g`: `s1: 0`, `s2: 0`, `s3: 6`) versus **`344`** recorded targeting Tarot sales (`0.115/g`: `338` shop + `6` pack; out of `400` total Tarot sales including `56` non-targeting Tarots).
  3. **Late-ante loss concentration was unchanged:** **`75.26%`** of losses (`1,360 / 1,807`) occurred in Antes 6–8 (vs `73.77%`, `1,330 / 1,803` on `ent100_200m`), with nearly identical conditional clear rates at Ante 6 (`87.0%` vs `87.9%`), Ante 7 (`80.5%` vs `81.0%`), and Ante 8 (`66.7%` vs `66.5%`).

---

## 2. Results on Exact-FP32 `V3_DEV` (1,000 deals × 3 copies = 3,000 games)

### Milestones (`100M → 150M → 200M`) vs Paired Baselines

| Recipe | 100M | 150M | 200M | 150M → 200M | Copy SD (200M) | Active Movers |
|---|---:|---:|---:|---:|---:|---:|
| **`arm_t_200m` (`--tarot-steps` on `ent100_200m`)** | **26.57%** | **32.93%** | **39.77%** | +6.83 pp | **0.83 pp** | **3 / 3** |
| **`ent100_200m`** (control & record: `(128, 64)`) | 25.43% | 33.87% | **39.90%** | +6.03 pp | 2.60 pp | 3 / 3 |
| **`fork50m_200m`** (Option B: `0.0175 → 0.005` over 50M–200M) | 21.43% | 28.90% | 38.33% | +9.43 pp | 2.14 pp | 3 / 3 |
| **`ent100_300m`** (300M / ent 100M) | 24.50% | — | 38.10% *(300M)* | — | 1.13 pp | 3 / 3 |
| **`entmv015`** (Option A1: `--jm-ent-move 0.015`) | 20.60% | 31.43% | 36.17% | +4.73 pp | 1.18 pp | 3 / 3 |
| **`jm_silu_200m`** (ent 200M, no `--jm-ent-move`) | 20.73% | 27.87% | 35.93% | +8.07 pp | 8.98 pp | 1 / 3 |
| **`v3_noao200m`** (`tanh` slot head, no joker moves) | 16.30% | 23.43% | 27.10% | +3.67 pp | 0.98 pp | 0 / 3 |
| **`cap256`** (Option 2: trunk 256 / heads 128) | 11.97% | 19.50% | 26.60% | +7.10 pp | 4.98 pp | 1 / 3 |

### Per-Copy 200M Table (Exact-FP32 `--fast-amx`, `.VALID`, `ao_check=0`)

| Copy | Wins / 1,000 | Win% `[Wilson 95%]` | Mean Blinds | Shop / Hand / Pack `SellJoker` (All)* | Moves/g (Cap hits) | Lost-Blind Extra Steps (max) | Best Order% (`ordLost`)† | Tarot Uses/g (`pack`/`held`, `Death`/`reord`) | Last-5 Substep Share (`move` / `tarot`) | Arcana / Spectral Packs/g | `H@145–155M` | Min Train `sells/g` (≥25M) |
|---|---:|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|
| `s1` | 407 | **40.7%** `[37.70, 43.77]` | 14.43 | `4,744` / `13` / `9` (`4,766`) | 5.494 (2) | 0.219 (36) | 76.2% (44) | `0.230` (`230`/`0`, `5`/`1`) | `10.37%` / `0.27%` | `0.576` / `0.134` | 0.163 | 2.50 |
| `s2` | 391 | **39.1%** `[36.12, 42.16]` | 14.86 | `4,331` / `10` / `3` (`4,344`) | 4.481 (0) | 0.015 (8) | 75.8% (41) | `0.188` (`188`/`0`, `13`/`9`) | `8.24%` / `0.17%` | `0.262` / `0.101` | 0.190 | 2.28 |
| `s3` | 395 | **39.5%** `[36.52, 42.56]` | 14.64 | `4,228` / `8` / `26` (`4,264`) | 8.171 (3) | 0.132 (15) | 77.7% (29) | `0.357` (`351`/`6`, `13`/`5`) | `12.94%` / `0.49%` | `0.676` / `0.253` | 0.188 | 2.08 |
| **Pooled** | **1,193 / 3,000** | **39.77%** *(1k-deal CI `[37.42, 42.11]`; Wilson `[38.03, 41.53]`)* | **14.644** | **`13,303` / `31` / `38` (`13,374`)** | **6.049 (5)** | **0.1212** *(219 / 1,807)* | **76.6% (114)** | **`0.258` (`769`/`6`, `31`/`15`)** | **`10.52%` / `0.31%`** | **`0.505` / `0.163`** | **0.180** | **≥ 2.08** |

*\*Event streams record `13,303` shop-phase `SellJoker` events, `31` hand-phase events (`13 / 10 / 8`), and `38` pack-opening events; `2` further sales remain unclassified against `13,374` total mechanics `SellJoker` actions.*
*†Best-order denominator uses complete `full`/`block` searches and excludes incomplete order records (`35` at 100M, `60` at 150M, `52` at 200M).*
*Interval note: Treat the 1,000-deal CI (`[37.42%, 42.11%]`) as the primary interval for these fixed 3 copies; the pooled Wilson CI (`[38.03%, 41.53%]`) ignores within-deal correlation across copies.*

- **100M per copy:** `s1` `29.7%` (`5.906` mv/g, `74.6%` best order, `0.202` tarot/g), `s2` `24.9%` (`3.593` mv/g, `74.5%`, `0.570` tarot/g), `s3` `25.1%` (`5.337` mv/g, `76.1%`, `0.241` tarot/g) → pooled **`26.57%`** (`797/3,000`, 1k-deal CI `[24.50%, 28.63%]`, Wilson `[25.02%, 28.18%]`, SD `2.72 pp`, blinds `14.1893`, `246 / 2,203 = 0.1117` extra steps/lost blind).
- **150M per copy:** `s1` `36.1%` (`8.982` mv/g, `78.3%`, `0.270` tarot/g), `s2` `32.8%` (`8.315` mv/g, `74.4%`, `0.279` tarot/g), `s3` `29.9%` (`5.540` mv/g, `75.9%`, `0.274` tarot/g) → pooled **`32.93%`** (`988/3,000`, 1k-deal CI `[30.70%, 35.17%]`, Wilson `[31.27%, 34.64%]`, SD `3.10 pp`, blinds `13.8443`, `77 / 2,012 = 0.0383` extra steps/lost blind).
- **Milestone paired progression (same copy, same 1,000 deals):**
  - `100M → 150M`: `s1` `+6.40 pp` (`+180/−116`, `p = 2.4e-4`), `s2` `+7.90 pp` (`+166/−87`, `p = 7.7e-7`), `s3` `+4.80 pp` (`+151/−103`, `p = 0.0031`).
  - `150M → 200M`: `s1` `+4.60 pp` (`+171/−125`, `p = 0.0088`), `s2` `+6.30 pp` (`+168/−105`, `p = 1.7e-4`), `s3` `+9.60 pp` (`+192/−96`, `p = 1.6e-8`).
- **Move phases at 200M:** Out of `18,146` completed joker moves across 3,000 games, `17,997` (`99.2%`) occurred in the shop (`s1: 5,376/5,494`, `s2: 4,478/4,481`, `s3: 8,143/8,171`) and `149` outside the shop.

### Statistical Comparisons (Deal-Level & Recipe-Level)

*(Secondary Welch comparisons below are nominal and unadjusted for multiple testing; with `n = 3` copies per arm, Welch tests have low power and recipes share training seed IDs `1–3`.)*

| Comparison (`arm_t_200m` vs …) | Pooled Δ | 1,000-Deal Paired 95% CI | 1,000-Deal Sign Test (`p`) | Δ Blinds | Welch `t` (`df`) | Welch `p` | Interpretation |
|---|---:|---|---|---:|---:|---:|---|
| vs `ent100_200m` (`39.90%`, sd `2.60`) | **−0.13 pp** | `[-2.10, +1.83]` pp | `+254 / −240` (`0.559`) | `+0.074` | `−0.085` (`2.41`) | `0.939` | Primary control: no detectable win-rate difference |
| vs `fork50m_200m` (`38.33%`, sd `2.14`) | `+1.43 pp` | `[-0.51, +3.38]` pp | `+261 / −227` (`0.135`) | `−0.224` | `+1.082` (`2.59`) | `0.370` | Within noise |
| vs `ent100_300m` (`38.10%`, sd `1.13`) | `+1.67 pp` | `[-0.27, +3.61]` pp | `+260 / −223` (`0.101`) | `+0.465` | `+2.060` (`3.68`) | `0.114` | Within noise (200M vs 300M) |
| vs `entmv015` (`36.17%`, sd `1.18`) | **+3.60 pp** | `[+1.71, +5.49]` pp | `+290 / −201` (`6.9e-5`) | `+0.259` | `+4.306` (`3.59`) | `0.016` | Ahead on shared deals and nominal Welch test |
| vs `jm_silu_200m` (`35.93%`, sd `8.98`) | **+3.83 pp** | `[+1.82, +5.84]` pp | `+293 / −216` (`7.4e-4`) | `−0.127` | `+0.736` (`2.03`) | `0.537` | Ahead on shared deals (wide baseline SD) |
| vs `v3_noao200m` (`27.10%`, sd `0.98`) | **+12.67 pp** | `[+10.60, +14.73]` pp | `+368 / −128` (`6.2e-28`) | — | `+17.011` (`3.89`) | `8.5e-5` | Large gain over no-move baseline |
| vs `cap256` (`26.60%`, sd `4.98`) | **+13.17 pp** | `[+11.15, +15.18]` pp | `+391 / −118` (`3.5e-35`) | `+0.632` | `+4.518` (`2.11`) | `0.041` | Large gain over wider-network negative result |

### 2B. Owner-Approved Unseen Holdout (`V3_CONF_1`, deals `1200000–1200999`, 3,000 games)

| Recipe (`V3_CONF_1`) | Copies (`s1` / `s2` / `s3`) | Pooled Win % (Wins / 3k) | Copy SD | 1k-Deal CI (Wilson 95%) | Mean Blinds | Δ (`arm T` vs …) | 1k-Deal Paired CI (Sign `p`) | Welch `p` |
|---|---|---:|---:|---|---:|---:|---|---:|
| **`arm_t_200m`** | `37.0%` / `38.1%` / `38.8%` | **37.97%** (`1,139`) | **0.91 pp** | `[35.66, 40.28]` (`[36.25, 39.72]`) | `14.368` | — | — | — |
| `ent100_200m` | `39.1%` / `36.9%` / `38.3%` | **38.10%** (`1,143`) | `1.11 pp` | — | `14.49` | **−0.13 pp** | `[-2.09, +1.83]` (`0.821`) | `0.880` |
| `fork50m_200m` | `38.5%` / `39.8%` / `36.2%` | **38.17%** (`1,145`) | `1.82 pp` | — | `14.53` | **−0.20 pp** | `[-2.09, +1.69]` (`0.684`) | `0.876` |

- `arm_t_200m` `V3_CONF_1` diagnostics: `ao_check = 0`, `0` dead ends / truncations / forced exits / masked actions, `moves = 5.957/g` (`2` cap hits), `best_order = 76.3%`, `OpenBooster/arcana = 0.483/g`, `OpenBooster/spectral = 0.166/g`, `tarot_steps = 0.230/g` (`0.228` pack, `0.002` held, `19` `Death` with `10` reorders). The exact `−0.13 pp` gap vs `ent100_200m` on unseen deals mirrors `V3_DEV`, confirming zero overfitting. **`V3_CONF_2` remains untouched.**

---

## 3. Raw-Record Mechanism & Failure Diagnostic

### A. Training Trajectory: `arm_t_200m` vs `ent100_200m` (Nearest-Step Cross-Copy Mean Across `s1–s3`)

| Step | `arm T` `H_eff` | `ent100` `H_eff` | `arm T` `KL` | `ent100` `KL` | `arm T` `clip` | `ent100` `clip` | `arm T` `EV` | `ent100` `EV` | `arm T` `wr` | `ent100` `wr` | `arm T` `mv` | `ent100` `mv` | `arm T` `tarot/g` (`tsh`) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 5M | 1.957 | 1.977 | 0.0142 | 0.0126 | 0.095 | 0.101 | 0.778 | 0.797 | 0.0% | 0.2% | 0.82 | 0.12 | `0.388` (`0.97%`) |
| 25M | 1.670 | 1.740 | 0.0136 | 0.0167 | 0.076 | 0.089 | 0.752 | 0.762 | 2.3% | 2.7% | 0.09 | 0.00 | `0.450` (`0.86%`) |
| 50M | 1.330 | 1.300 | 0.0157 | 0.0175 | 0.069 | 0.072 | 0.793 | 0.803 | 8.8% | 6.2% | 1.10 | 0.62 | `0.383` (`0.54%`) |
| 75M | 0.782 | 0.798 | 0.0188 | 0.0176 | 0.071 | 0.064 | 0.754 | 0.757 | 15.2% | 16.2% | 3.47 | 4.50 | `0.308` (`0.37%`) |
| 100M | 0.330 | 0.319 | 0.0203 | 0.0169 | 0.056 | 0.054 | 0.774 | 0.788 | 24.5% | 21.0% | 4.80 | 6.93 | `0.383` (`0.39%`) |
| 125M | 0.215 | 0.206 | 0.0160 | 0.0146 | 0.042 | 0.043 | 0.774 | 0.749 | 28.0% | 33.3% | 5.53 | 6.71 | `0.362` (`0.30%`) |
| 150M | 0.172 | 0.166 | 0.0106 | 0.0130 | 0.037 | 0.034 | 0.742 | 0.807 | 29.5% | 31.0% | 7.18 | 7.33 | `0.320` (`0.36%`) |
| 175M | 0.167 | 0.146 | 0.0092 | 0.0087 | 0.025 | 0.023 | 0.746 | 0.803 | 29.2% | 33.2% | 3.83 | 6.88 | `0.378` (`0.53%`) |
| 198M | 0.134 | 0.137 | 0.0026 | 0.0034 | 0.012 | 0.011 | 0.814 | 0.770 | 36.7% | 35.3% | 6.15 | 5.74 | `0.283` (`0.25%`) |

- **50M–150M pooled training means (`arm T` vs `ent100_200m`):** `approx_kl` `0.0187` vs `0.0175` (control equally-weighted copy mean `0.0176`), `clip_fraction` `0.0564` vs `0.0545`, `H_eff` `0.497` vs `0.492`, `EV` `0.774` vs `0.780`, `moves/g` `4.62` vs `5.38`. Transient max `approx_kl` across all logged training windows was `0.228 / 0.0444 / 0.127` (`s1 / s2 / s3`) before subsiding.

### B. Where Runs End (Per-Ante Boss Beaten & Conditional Clear Rates at 200M)

| Recipe | A1 | A2 | A3 | A4 | A5 | A6 | A7 | A8 (Win) | Cond. A6 | Cond. A7 | Cond. A8 | Ante 6–8 Share of Losses |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **`arm_t_200m`** | 97.8% | 96.5% | 95.3% | 92.3% | **85.1%** | **74.1%** | **59.6%** | **39.8%** | **87.0%** | **80.5%** | **66.7%** | **75.26%** (`1,360 / 1,807`) |
| **`ent100_200m`** | 97.8% | 95.9% | 95.0% | 92.1% | 84.2% | 74.1% | 60.0% | 39.9% | 87.9% | 81.0% | 66.5% | 73.77% (`1,330 / 1,803`) |
| **`fork50m_200m`** | 98.6% | 97.2% | 96.0% | 93.0% | 85.5% | 74.5% | 59.6% | 38.3% | 87.1% | 80.1% | 64.3% | 76.4% |
| **`entmv015`** | 98.2% | 96.4% | 95.0% | 91.7% | 83.9% | 71.8% | 55.4% | 36.2% | 85.7% | 77.1% | 65.3% | 74.7% |

*(Exact `arm_t_200m` Antes 1–8 survival counts out of 3,000 games: `2,934 / 2,894 / 2,859 / 2,769 / 2,553 / 2,222 / 1,789 / 1,193`.)*

### C. Pack, Tarot/Spectral, & Economy Comparison (200M Pooled, per game unless noted)

| Metric | `arm_t_200m` | `ent100_200m` | Exact Ratio / Δ (`arm T` vs `ent100`) |
|---|---:|---:|---:|
| `OpenBooster/arcana` (raw count) | **`0.505`** (`1,514`) | `0.054` (`163`) | **`9.29×`** |
| `OpenBooster/spectral` (raw count) | **`0.163`** (`488`) | `0.087` (`262`) | **`1.86×`** |
| `OpenBooster/celestial` | `3.897` | `4.119` | `−0.222` (`0.95×`) |
| `OpenBooster/buffoon` | `1.801` | `1.789` | `+0.012` |
| `PickPackCard` (Tarot / Spectral total in 3k games) | **`1,869` / `736`** (`2,605`) | `349` / `473` (`822`) | **`5.36×` / `1.56×`** (`3.17×`) |
| Tarot pack picks split (`non-targeting` / `targeting`) | `1,253` / `616` *(+`153` targeting Spectral)* | — | `67%` non-targeting (`1,225` in top 5) |
| `BuyAndUse/Tarot` / `BuyAndUse/Planet` | `1.591` / `2.764` | `1.478` / `2.621` | `+7.6%` / `+5.5%` |
| `UseConsumable/Tarot` (raw count) / `Planet` | `0.096` (`287`) / `0.591` | `0.072` (`217`) / `0.433` | **`+32.3%`** / `+36.5%` |
| Targeting Tarot uses (`pack` / `held`) | **`0.258`** (`769` / `6`) | *(not split)* | `31` `Death` (`15` reorders) |
| Recorded `SellConsumable` targeting Tarots (all Tarots) | **`0.115`** (`344`: `338` shop + `6` pack; `400` all) | `0.119` (`358` all) | `344` targeting sold vs `6` held used |
| `joker_moves` / `best_order` / `ordLost` | `6.05` / `76.6%` / `114` | `5.38` / `75.1%` / `95` | `+0.67` / `+1.5 pp` / `+19` |
| `RedeemVoucher` / `SkipBlind` | `0.646` / `5.664` | `0.717` / `5.686` | **`−0.072`** / **`−0.022`** |
| Median `$` at Ante 5 / Ante 8 shop | `$48` / `$74` | `$48` / `$74` | `0` / `0` |
| Deals won by any copy / every copy (of 1,000) | **`626` / `191`** | `618` / `182` | **`+8` / `+9`** |

---

## 4. Provenance & Saved Artifacts

- **Frozen `prereg.md`:** `notes/decisions/v3/tarot_steps/prereg.md` (`sha256: 5dd18e0d9bbf99b61327e3e2e65b4aa42f364c9fa5037d9b7d72e0174b1c0ee2`)
- **Isolated native binary:** `jobs/v3_arm_t_tarot/run/native/python/balatro_native/_native.abi3.so` (`sha256: 8aee29e951d1848fd7c3a50c045d8134be3ebf1f8d5b70d0ef2315cc869e5d9f`)
- **Final models (`final.zip`):**
  - `s1`: `a01f1da4bcf5786781bde094edb6ed68b28eb3fff9d89d631d8168761b0564a5`
  - `s2`: `d00b71361370f4128531a2772b2dfd285a6e9a73ae66757204dc269d14546dff`
  - `s3`: `0fd6f6a866b37ea4bce2d37690559137572afd82524932dd5b6dbb682548b2ea`
- **Eval panels (all exact-FP32 `--fast-amx`, `ao_check = 0`, finalized `.json.gz`):**
  - `200M`: `jobs/v3_arm_t_tarot/run/eval/v3_arm_t_s1-3_arm_t_200m_dev/` — **full `.VALID`** (`ao_check=0`, `panel_valid=0`, `finalize=0`, `summary=0`).
  - `200M` (`V3_CONF_1`): `jobs/v3_arm_t_tarot/run/eval/v3_arm_t_s1-3_arm_t_200m_conf1/` — owner-approved holdout (`ao_check=0`, `finalize=0`, `summary=0`; `panel_valid.py` checks `V3_DEV` block only).
  - `150M`: `jobs/v3_arm_t_tarot/run/eval/v3_arm_t_s1-3_arm_t_150m_dev/` — **milestone marker only** (`ao_check=0`, `finalize=0`, `summary=0`; `panel_valid.py` checks `final.zip` and was not run on `150M`).
  - `100M`: `jobs/v3_arm_t_tarot/run/eval/v3_arm_t_s1-3_arm_t_100m_dev/` — **milestone marker only** (`ao_check=0`, `finalize=0`, `summary=0`; `panel_valid.py` rejected checkpoint filenames as expected).
- **Supervision & audit records:** `notes/decisions/v3/tarot_steps/gate_tarot.json`, `notes/decisions/v3/tarot_steps/launch_log.tsv`, `notes/decisions/advisor/v3_arm_t_tarot_steps_readout_astra_review.md`.
