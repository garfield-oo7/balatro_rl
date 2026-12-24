# Readout: Decoupled `MoveJoker` Entropy Tax (`v3_jm_silu_ent_move` — Option A1)

**Date:** 25 Dec 2026
**Commit (staged run):** `ab1c708d` (`ab1c708d0bec571baa60653db5c5763bd9b163a0`)
**Native engine:** `_native.abi3.so` sha256 `8226a973...` (wheel `7feed160`, jackdaw `8eb474ef`), exact SiLU (`BALATRO_METAL_FAST_SILU=0 BALATRO_AMX_FAST_SILU=0`), zero scripted play.
**Gate verdict:** **`PASS_HEALTHY`** (`gate_ent_move.py` rc = 2; `G0`/`G1`/`G2` all PASS, `G3_new_record` = False — pooled `36.17% < 39.90%` and `s1` `34.8% < 35.0%`).
**Independent verification:** GPT-6.3-Astra read-only raw-artifact audit archived at [`notes/decisions/advisor/v3_jm_silu_ent_move_readout_astra_review.md`](../../advisor/v3_jm_silu_ent_move_readout_astra_review.md) (all provenance checks, gate decision, and raw numbers verified; all mechanistic and statistical corrections applied below).
**Batch 1 (`s4–s6`) & holdouts:** Conditional Batch 1 **not launched** (`G3` = False). Both `V3_CONF_1` (`1200000–1200999`) and `V3_CONF_2` (`1300000–1300999`) remain strictly untouched for this campaign.

---

## 1. Plain-Language Takeaway

We tested one clean change on top of `jm_silu_200m` (where main exploration entropy `ent_coef` decays linearly from `0.030 → 0.005` over 200M steps): **separate the penalty coefficient on joker-move substeps (`--jm-ent-move 0.015`, held flat) from the main exploration bonus (`--ent-coef`).** The goal was to keep `0.030` high enough early to protect joker selling, halve the early move-penalty coefficient (`0.015` vs `0.030`) so all 3 seeds learn to reorder jokers, and keep a stronger late brake (`0.015` vs `0.005`) to discourage losing-blind stalling — testing whether that reproduces `jm_silu_200m s1`'s 46.3% curve across all 3 seeds.

**Answer: All 3 copies trained cleanly with active joker moves, healthy selling, low average losing-blind overhead, and a tight `1.18 pp` spread — but pooled `V3_DEV` win rate landed at `36.17%` (`−3.73 pp` below our `ent100_200m` record of `39.90%`). The 46.3% result was not reproduced.**

- **What Option A1 achieved on these 3 seeds:** Compared with the identical recipe without `--jm-ent-move` (`jm_silu_200m`, where 2/3 copies were move-starved at `0.02` moves/g and copy SD was `8.98 pp`), all 3 copies here woke up on joker moves (`2.62–6.77` moves/g), kept selling healthily (`4,211–4,425` strict shop sales/1k, min training `sells/g ≥ 2.17` past 25M), kept low average losing-blind overhead (`0.0924` extra steps/lost blind pooled across 1,915 lost blinds; 5 cap hits in 3,000 games), and had the tightest copy spread among the compared 200M SiLU joker-move recipes (`1.18 pp`: `34.8% / 36.9% / 36.8%`; `v3_noao200m` had `0.98 pp`). *(With `n = 3` copies, this spread difference is descriptive rather than proof of future-seed reliability.)*
- **What did NOT happen:** The 46.3% win rate of `jm_silu_200m s1` did not reproduce under the 200M linear entropy decay even with 3/3 active movers. Across **4 distinct entropy-schedule recipes (12 healthy 200M–300M SiLU joker-move copies)** — `ent100_200m` **39.90%** (`38.10%` `V3_CONF_1`), `fork50m_200m` **38.33%** (`38.17%` `V3_CONF_1`), `ent100_300m` **38.10%**, and `entmv015` **36.17%** — none exceeded `39.90%`. While 4 recipes do not prove a hard theoretical ceiling on entropy tuning, they make **non-entropy structural levers** the higher-leverage next direction.
- **Two notable patterns behind the `−3.73 pp` gap vs `ent100_200m`:**
  1. **Late joker-order regression (`150M → 200M`):** Best joker order fell from **`75.5%` at 150M → `72.8%` at 200M** and blinds lost after a hand a better order would have won (`blinds_lost_after_rescue`) rose from **`106 → 135`** (vs **`95`** on both `ent100_200m` and `fork50m_200m`). Matched-condition checks (Section 3B) confirm this drop is real after controlling for ante and joker count, though **`s2` actually improved (`+2.67 pp`)** under the same `0.015` tax while `s1` (`−2.32 pp`) and `s3` (`−7.03 pp`) dropped. Late over-suppression from the `0.015 × p_move × H_real` penalty is therefore a **plausible hypothesis**, not an isolated causal proof.
  2. **Ante 6–7 survival & economy gap:** `entmv015` matched `ent100_200m` through Ante 5 (`83.9%` vs `84.2%`), then trailed in Ante 6 (`85.6%` vs `87.9%` conditional) and Ante 7 (`77.1%` vs `81.0%` conditional), carrying less late-game cash (`$65` vs `$74` median at Ante 8), fewer discards (`7.98` vs `9.22`), and a smaller `150M → 200M` finish (`+4.73 pp` vs `+6.03 pp` on `ent100_200m` and `+9.43 pp` on `fork50m_200m`).

---

## 2. Results on Exact-FP32 `V3_DEV` (1,000 deals × 3 copies = 3,000 games)

### Milestones (`100M → 150M → 200M`) vs Paired Baselines

| Recipe | 100M | 150M | 200M | 150M → 200M | Copy SD (200M) | Active Movers |
|---|---:|---:|---:|---:|---:|---:|
| **`entmv015` (Option A1: `--jm-ent-move 0.015`, ent 200M)** | 20.60% | 31.43% | **36.17%** | +4.73 pp | **1.18 pp** | **3 / 3** |
| **`ent100_200m`** (record: ent `0.030 → 0.005` by 100M, flat to 200M) | **25.43%** | **33.87%** | **39.90%** | +6.03 pp | 2.60 pp | 3 / 3 |
| **`fork50m_200m`** (Option B: `0.0175 → 0.005` over 50M–200M) | 21.43% | 28.90% | 38.33% | +9.43 pp | 2.14 pp | 3 / 3 |
| **`jm_silu_200m`** (identical recipe WITHOUT `--jm-ent-move`) | 20.73% | 27.87% | 35.93% (`s1` 46.3%) | +8.07 pp | 8.98 pp | 1 / 3 |
| *Ref: `ent100_300m` (300M / ent 100M)* | 24.50% | — | 32.70% *(300M: 38.10%)* | — | 1.13 pp | 3 / 3 |
| *Ref: `ent_floor_200m` (`0.020 → 0.005`; `s3` collapsed)* | 16.93% | 23.53% | 28.43% | +4.90 pp | 13.92 pp | 3 / 3 *(s3 stalled)* |
| *Ref: `v3_noao200m` (`tanh` slot head, no joker moves)* | 16.30% | 23.43% | 27.10% | +3.67 pp | 0.98 pp | 0 / 3 |

### Per-Copy 200M Table (Exact-FP32 `--fast-amx`, `.VALID`, `ao_check=0`)

| Copy | Wins / 1,000 | Win% `[Wilson 95%]` | Mean Blinds | Strict Shop Sales (Hand Sales) | Moves/g (Cap hits) | Lost-Blind Extra Steps (max) | Best Order% (`ordLost`) | `H@145–155M` (weighted) | Min Train `sells/g` (≥25M) |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| `s1` | 348 | **34.8%** `[31.91, 37.81]` | 14.10 | 4,425 (28) | 3.68 (2) | 0.037 (3) | 72.3% (43) | 0.749 | 2.27 |
| `s2` | 369 | **36.9%** `[33.96, 39.94]` | 14.81 | 4,327 (0) | 6.77 (1) | 0.005 (3) | 74.3% (49) | 0.757 | 2.50 |
| `s3` | 368 | **36.8%** `[33.87, 39.83]` | 14.24 | 4,211 (6) | 2.62 (2) | 0.237 (36) | 71.8% (43) | 0.755 | 2.17 |
| **Pooled** | **1,085 / 3,000** | **36.17%** *(Wilson `[34.47, 37.90]`; 1k-deal CI `[33.86, 38.47]`)* | **14.39** | **4,321 / 1k (34)** | **4.36 (5)** | **0.0924** *(177 / 1,915 lost blinds)* | **72.8% (135)** | **0.754** | **≥ 2.17** |

- **Confidence interval note:** Pooled Wilson 95% (`[34.47%, 37.90%]`) treats all 3,000 games as independent; the normal 95% CI across the 1,000 shared deal means (`[33.86%, 38.47%]`) accounts for within-deal correlation across the 3 copies (conditional on these 3 copies).
- **Lost-blind overhead note:** Average extra steps per lost blind stayed very low (`0.0924` pooled across 1,915 lost blinds; `0.005–0.237` per copy, far under the `< 15.0` gate ceiling). Two tail losses on `s3` still had `36` and `27` extra steps (with no hand sales or consumable uses in either game), showing that rare tail overhead can occur even while average overhead stays near zero.
- **100M per copy:** `s1` 18.2% (`0.09` mv/g, `69.6%` best order, `83` ordLost — still waking up), `s2` 20.9% (`4.16` mv/g, `73.9%` best order), `s3` 22.7% (`14.36` mv/g, `414` cap hits before cooling, `76.9%` best order) → pooled **20.60%** (`618/3,000`, sd `2.26 pp`, best order `73.5%`, `151` ordLost, `0.0319` extra steps/lost blind across 2,382 lost blinds).
- **150M per copy:** `s1` 28.8% (`4.04` mv/g, `74.6%` best order), `s2` 32.6% (`4.41` mv/g, `73.4%` best order), `s3` 32.9% (`5.44` mv/g, `78.5%` best order) → pooled **31.43%** (`943/3,000`, sd `2.29 pp`, best order **`75.5%`**, `106` ordLost, `0.0355` extra steps/lost blind across 2,057 lost blinds).
- **150M → 200M paired gains (same copy, same 1,000 deals):** `s1` +6.00 pp (`+166/−106`, `p = 3.3e-4`), `s2` +4.30 pp (`+168/−125`, `p = 0.014`), `s3` +3.90 pp (`+144/−105`, `p = 0.016`).
- **Integrity:** Zero dead ends, zero forced exits, zero truncations, zero masked actions, zero `ao1` firings across all 9,000 games (100M + 150M + 200M). Zero guard stops and zero `sells_per_game < 1.0` alarms during the 131-minute training run (`AC Power` throughout).

### Statistical Comparisons (Deal-Level & Recipe-Level)

We report **both** deal-level paired tests across the 1,000 shared `V3_DEV` deals (comparing each recipe's 3-copy mean win rate per deal — conditional on these 3 copies) **and** recipe-level Welch's two-sample `t`-tests across the 3 copies per recipe. *(Caveats: with `n = 3` copies per arm, Welch tests only have strong power for large shifts; furthermore, recipes reuse training seed IDs `1–3` and their `TRAIN1x/2x/3x` deal prefixes, and `fork50m` inherits 50M checkpoints from `ent100`, so the Welch tests should be read as approximate reference checks rather than strictly independent-seed proofs.)*

| Comparison (`entmv015` vs …) | Pooled Δ | 1,000-Deal Paired 95% CI | 1,000-Deal Sign Test (`p`) | Welch `t` (`df`) | Welch `p` | Interpretation |
|---|---:|---|---|---:|---:|---|
| vs `ent100_200m` (`39.90%`, sd `2.60`) | **−3.73 pp** | `[-5.65, -1.82]` pp | `+202 / −278` (`6.0e-4`) | −2.263 (`2.80`) | **0.115** | Clearly behind on shared deals; not separated at `n=3` copies |
| vs `fork50m_200m` (`38.33%`, sd `2.14`) | **−2.17 pp** | `[-4.14, -0.20]` pp | `+216 / −279` (`0.0053`) | −1.535 (`3.12`) | **0.219** | Modestly behind on deals; not separated at `n=3` copies |
| vs `ent100_300m` (`38.10%`, sd `1.13`) | −1.93 pp | `[-3.94, +0.07]` pp | `+226 / −260` (`0.134`) | −2.048 (`3.99`) | **0.110** | Slightly behind; not separated |
| vs `jm_silu_200m` (`35.93%`, sd `8.98`) | +0.23 pp | `[-1.75, +2.22]` pp | `+246 / −242` (`0.892`) | +0.045 (`2.07`) | **0.968** | Similar pooled mean; descriptively tighter SD (`1.18` vs `8.98 pp`), 3/3 active movers vs 1/3 |
| vs `ent_floor_200m` (`28.43%`, sd `13.92`) | +7.73 pp | `[+5.86, +9.61]` pp | `+328 / −160` (`2.2e-14`) | +0.959 (`2.03`) | **0.438** | Avoided sell collapse & heavy stalling on these 3 copies (3/3 healthy vs 1/3) |
| vs `v3_noao200m` (`27.10%`, sd `0.98`) | **+9.07 pp** | `[+7.02, +11.11]` pp | `+324 / −161` (`1.1e-13`) | +10.194 (`3.87`) | **0.00062** | Clear improvement across the bundled stack changes |

---

## 3. Raw-Record Failure & Mechanism Diagnostic

### A. Training Phase Diagnostics (`25M → 198M`, nearest-step snapshot mean across `s1–s3`)

*Sign & objective note:* `train/entropy_loss` is logged as a **negative** number using the modified weighted objective (including the `--jm-ent-move` term), so `-train/entropy_loss` below is its positive magnitude and is not directly interchangeable with raw unpenalized policy entropy across recipes. Also distinguish nearest-step snapshots (`150M` snapshot mean **`0.777`**: `s1` 0.826, `s2` 0.747, `s3` 0.757; `198M` snapshot mean **`0.459`**: `s1` 0.439, `s2` 0.436, `s3` 0.503) from the gate's `145M–155M` window average (**`0.754`**: `s1` 0.749, `s2` 0.757, `s3` 0.755; vs `jm_silu_200m s1` `0.761` window avg / `0.744` snapshot at 150M / `0.485` at 198M).

| Step (nearest) | `-entropy_loss` (weighted) | `diag/h_shop` | `diag/h_hand` | `diag/h_pack` | `diag/p_move_shop` | `diag/p_move_hand` | `diag/p_sell_full_shop` | `sells/g` | `moves/g` | `substep_share` | `approx_kl` | `expl_var` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 25M | 1.747 | 0.78 | 3.85 | 0.97 | 0.3% | 0.02% | 15.3% | 3.48 | 0.75 | 0.026 | 0.0129 | 0.764 |
| 50M | 1.580 | 0.65 | 3.42 | 0.70 | 0.0% | 0.00% | 12.6% | 3.52 | 1.07 | 0.028 | 0.0136 | 0.796 |
| 75M | 1.360 | 0.51 | 3.30 | 0.87 | 2.1% | 0.00% | 18.2% | 3.24 | 1.66 | 0.045 | 0.0135 | 0.768 |
| 100M | 1.038 | 0.42 | 2.93 | 0.57 | 4.6% | 0.00% | 14.4% | 3.86 | 6.37 | 0.108 | 0.0128 | 0.777 |
| 125M | 0.986 | 0.41 | 2.57 | 0.64 | 5.7% | 0.24% | 10.4% | 3.84 | 4.19 | 0.086 | 0.0103 | 0.752 |
| 150M | 0.777 | 0.26 | 2.11 | 0.26 | 3.3% | 0.01% | 9.4% | 3.82 | 4.70 | 0.092 | 0.0171 | 0.748 |
| 175M | 0.557 | 0.20 | 1.67 | 0.36 | 2.9% | 0.00% | 12.3% | 4.21 | 6.02 | 0.124 | 0.0093 | 0.790 |
| 198M | 0.459 | 0.19 | 1.34 | 0.23 | 5.1% | 0.00% | 11.4% | 4.19 | 4.97 | 0.099 | 0.0036 | 0.770 |

- **Where joker moves actually happen (important finding from raw event logs):** `diag/p_move_shop` and `diag/p_move_hand` only probe the shop and hand phases (`scripts/v3_train.py:590–606`), whereas the native engine allows `MoveJoker` in **shop, blind selection, and hand play** (`joker_moves.rs:61–65`). At 200M eval, out of **13,076** completed joker moves, **8,415** occurred in the shop and **4,661** occurred outside the shop (predominantly blind selection): `s2` moved almost exclusively in the shop (`6,767 / 6,769`), `s1` split between shop (`1,648`) and non-shop (`2,036`), and **`s3` completed all `2,623` of its moves outside the shop** (which is why `s3`'s `diag/p_move_shop` read `0.000` throughout training).
- **`s1` late wake-up:** `s1` stayed near `0` moves through 100M (`0.09/g`), then woke up cleanly around 105–120M (`4.04/g` at 150M, `3.68/g` at 200M). `diag/p_sell_full_shop` stayed steady at `9–18%`.

### B. Matched-Condition Check on the `150M → 200M` Joker-Order Regression

Raw searched-hand best-order share dropped from **`75.50%`** (`76,137 / 100,838`) at 150M to **`72.80%`** (`71,896 / 98,760`) at 200M, while `blinds_lost_after_rescue` rose from **`106 → 135`** (note: `blinds_lost_after_rescue` counts lost blinds where another order would have cleared that immediate blind, not guaranteed extra full-game wins). To rule out simple survival/board-size confounders (mean joker count rose from `4.774 → 4.855`), Astra's independent check standardized both checkpoints to the 150M `(copy, ante, joker_count)` distribution (**`75.49% → 73.41%`**) and compared **25,650 shared `(copy, deal, ante, blind_slot, joker_count)` cells**:

| Copy | Matched 150M Best Order | Matched 200M Best Order | Change |
|---|---:|---:|---:|
| `s1` | 75.71% | 73.39% | −2.32 pp |
| `s2` | 73.13% | 75.80% | **+2.67 pp** |
| `s3` | 79.18% | 72.16% | −7.03 pp |
| **Pooled (25,650 matched cells)** | **76.06%** | **73.75%** | **−2.32 pp** |

The regression is real after matching observable game conditions — **but `s2` improved (`+2.67 pp`) under the exact same `--jm-ent-move 0.015` penalty.** Because the penalty scales as `0.015 × p_move × H_real` (not a fixed per-move fee) and joker identities/boards remain uncontrolled, late over-suppression is a **plausible hypothesis**, not a proven causal link.

### C. Where Runs End (Per-Ante Boss Beaten & Conditional Clear Rates at 200M)

| Recipe | A1 | A2 | A3 | A4 | A5 | A6 | A7 | A8 (Win) | Cond. A6 | Cond. A7 | Cond. A8 | Ante 6–8 Share of All Losses |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **`entmv015`** | 98.2% | 96.4% | 95.0% | 91.7% | 83.9% | **71.8%** | **55.4%** | **36.2%** | **85.6%** | **77.1%** | 65.3% | **74.7%** |
| **`ent100_200m`** | 97.8% | 95.9% | 95.0% | 92.1% | 84.2% | **74.1%** | **60.0%** | **39.9%** | **87.9%** | **81.0%** | 66.5% | **73.8%** |
| **`fork50m_200m`** | 98.6% | 97.2% | 96.0% | 93.0% | 85.5% | **74.5%** | **59.6%** | 38.3% | **87.1%** | **80.1%** | 64.3% | **76.4%** |
| **`jm_silu_200m`** | 98.5% | 96.5% | 95.3% | 92.0% | 83.5% | 70.9% | 55.3% | 35.9% | 84.9% | 78.0% | 65.0% | **74.2%** |

- **`73.8%–76.4%` of all losses across every 200M recipe happen at the Ante 6–8 scaling wall** (`14.5%–16.5%` die before Ante 6; `44%–48%` of all deals die in Antes 6–8).
- **`entmv015` vs `ent100_200m` gap opens cleanly in Antes 6–7:** nearly identical through Ante 5 (`2,516` vs `2,527` clears), then `−2.3 pp` conditional at Ante 6 (`2,155` vs `2,222`) and `−3.9 pp` conditional at Ante 7 (`1,662` vs `1,800`).

### D. Economy, Deck-Fixing, & Hand-Play Comparison (200M Pooled)

| Metric (per game unless noted) | `entmv015` | `ent100_200m` | `fork50m_200m` | `jm_silu_200m` (pooled / `s1` 46.3%) |
|---|---:|---:|---:|---:|
| Win rate (`V3_DEV`) | 36.17% | **39.90%** | 38.33% | 35.93% / 46.30% |
| Median cash at Ante 5 / Ante 8 shop | `$45 / $65` | `$48 / $74` | `$49 / $76` | `$48 / $71` (`s1`: `$46 / $73.5`) |
| Strict shop `SellJoker` / `BuyCard` / `Reroll` | 4.32 / 7.59 / 11.75 | 4.11 / 7.52 / 11.13 | 4.33 / 7.66 / 10.71 | 4.16 / 7.29 / 10.56 (`s1`: 4.39 / 7.32 / 10.22) |
| `SkipBlind` / `RedeemVoucher` | 5.63 / 0.66 | 5.69 / 0.72 | 5.53 / 0.77 | 5.23 / 0.90 (`s1`: 4.83 / 1.00) |
| `OpenBooster` total (Celestial / Buffoon / Arcana / Spectral / Standard) | 5.96 (3.98 / 1.87 / 0.048 / 0.063 / 0.003) | 6.06 (4.12 / 1.79 / 0.054 / 0.087 / 0.006) | 6.53 (4.50 / 1.92 / 0.046 / 0.057 / 0.008) | 7.14 (5.00 / 1.89 / **0.153** / 0.085 / 0.015; `s1`: 0.005 / 0.029) |
| `BuyAndUse` (Planet / Tarot) / `UseConsumable` | 4.04 (2.53 / 1.51) / 0.51 | 4.10 (2.62 / 1.48) / 0.51 | 4.05 (2.55 / 1.49) / 0.54 | 3.54 (2.08 / 1.46) / 0.47 |
| `PlayHand` / `Discard` | 36.26 / 7.98 | 35.13 / 9.22 | 36.67 / 8.48 | 36.92 / 8.61 (`s1`: 37.74 / 7.80) |
| `moves/g` / `best_order%` / `ordLost` (of 3,000) | 4.36 / 72.8% / 135 | 5.38 / 75.1% / 95 | 6.23 / **76.8%** / 95 | 1.42 / 69.3% / 224 (`s1`: 4.20 / 72.0% / 48 of 1k) |
| Games with hand size `> 8` (of 3,000) | 86 (2.9%) | 75 (2.5%) | 47 (1.6%) | 84 (2.8%) |

---

## 4. Candidate Next Non-Entropy Levers (Pending Owner Decision)

`ent100_200m` (`39.90%` `V3_DEV`, `38.10%` `V3_CONF_1`) and `fork50m_200m` (`38.33%` `V3_DEV`, `38.17%` `V3_CONF_1`) remain the project's strongest recipes. Because `73.8%–76.4%` of all remaining losses occur in Antes 6–8 and 4 entropy-schedule variants all landed in `36.2%–39.9%`, the three clearest **non-entropy, zero-script** candidates to prototype next are:

1. **Network Capacity Scaling (`[128, 128]` → wider trunk/heads, built on `ent100_200m`):**
   - *Context:* Both actor and critic trunks (`NET_ARCH = [128, 128]`) and critic row width (`VF_ROW = 64`) in `scripts/v3_policy.py` have not been scaled since v3.0, while critic `explained_variance` sits around `0.75–0.79` *(descriptive observation, not proof of a capacity bottleneck)*.
   - *Engineering caveat:* The accelerated Metal trainer (`scripts/v3_metal_train.py:433–514`) and AMX evaluator (`scripts/v3_eval_amx.py:193–239`) currently hardcode `[128, 128]` / `VF_ROW = 64`, so widening requires updating those fast backends (or benchmarking a different execution route) before training.
2. **Two-Step Tarot / Spectral Targeting (`arm T`, `notes/decisions/v3/two_step_tarot/build_plan.md`):**
   - *Context:* Arcana and Spectral pack opening is rare on our top recipes (`0.046–0.054` Arcana and `0.057–0.087` Spectral/game on `entmv015`/`ent100`/`fork50m`; `jm_silu_200m` pooled `0.153` Arcana / `0.085` Spectral mainly from `s3`, while its strongest copy `s1` opened only `0.005` / `0.029`). In the current encoding, targeting Tarots expand into flat `(tarot, card_combo)` actions (`table.rs:310–337`) and held Tarots lack hand-phase target references (`shop.rs:1365–1374`). Low usage motivates investigating two-step targeting, though it does not by itself prove targeting is the only reason deck-fixing is avoided.
3. **Hand Card Moves (`MoveCard`):**
   - *Context:* Reordering cards in hand unlocks Steel/Glass/Hanging Chad/Raised Fist/Shoot the Moon/Death mechanics. *(Note: the `+12.8 pp` jump from `v3_noao200m` `27.1%` to `ent100_200m` `39.9%` bundled joker moves, `tanh → SiLU` slot head, entropy schedule, and native engine changes — so joker moves alone are not isolated as `+12.8 pp`, and hand moves are an independent mechanical test whose upside likely compounds with deck-fixing.)* *(Separately, `hand_cap=32` affects only `1.6%–2.9%` of games, so it is a minor edge-case improvement rather than a major win-rate lever.)*
