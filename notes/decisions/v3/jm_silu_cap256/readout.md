# Readout: Network Capacity Scaling (`v3_jm_silu_cap256` — Option 2: Trunk 256 / Row Heads 128)

**Date:** 25 Dec 2026
**Commit (staged run):** `e53e208d` (`e53e208d3eeb06f9a30693f34323e4366b18792d`)
**Native engine:** `_native.abi3.so` sha256 `8226a973...` (wheel `7feed160`, jackdaw `8eb474ef`), exact SiLU (`BALATRO_METAL_FAST_SILU=0 BALATRO_AMX_FAST_SILU=0`), zero scripted play.
**Gate verdict:** **`FAIL`** (`gate_cap256.py` rc = 1; `G0` PASS with no unresolved guard stop after `R0`, `G1` PASS, `G2_active_moves_3of3` = False [`1/3` active movers], `G3_new_record` = False — pooled `26.60%` vs `39.90%` bar, `−13.30 pp`).
**Holdouts:** Both **`V3_CONF_1` (`1200000–1200999`)** and **`V3_CONF_2` (`1300000–1300999`)** remain strictly untouched for this campaign.
**Independent verification:** GPT-6.3-Astra read-only raw-artifact audit archived verbatim at [`notes/decisions/advisor/v3_jm_silu_cap256_readout_astra_review.md`](../../advisor/v3_jm_silu_cap256_readout_astra_review.md) (all provenance checks, gate decision, and raw numbers independently reproduced; all 3 publication blockers and minor qualifications reconciled below).

---

## 1. Plain-Language Takeaway

We tested one controlled architectural change on top of our standing record recipe (`ent100_200m`, `39.90%` `V3_DEV` / `38.10%` `V3_CONF_1`): **widen both the actor/critic trunks (`[128, 128] → [256, 256]`) and all four row heads (`64 → 128`, `4,487,941` serialized policy parameters vs `2,179,141` for `ent100_200m`, `2.06×` baseline)** while keeping every other hyperparameter — learning rate (`3e-4 → 3e-5`), entropy schedule (`0.030 → 0.005` over 100M), batch size (`2048`), and epochs (`5`) — identical. *(Note: the frozen `prereg.md` understated the baseline parameter count as ~`2.12M` / `2.12×`; inspecting the serialized `final.zip` tensors gives exact counts `2,179,141` vs `4,487,941`, or `2.0595×`.)* The goal was to see whether a wider network breaks through the ~38–40% Ante 6–8 plateau.

**Answer: No — widening the network under the unchanged training recipe dropped pooled `V3_DEV` win rate sharply to `26.60%` (`−13.30 pp` below `ent100_200m`'s `39.90%`, Welch `p = 0.026`, 1,000-deal sign test `p = 4.4e-32`).**

- **Integrity & sanity checks passed (substantially reducing bug/collapse concerns):**
  - Pre-launch 42-slice tests (`tests/test_v3_capacity.py`, FP32 within `2e-5` and Metal NA within `2e-3`, with Metal gradients reviewed statically in the pre-launch audit) passed on `cb3f8517` before merge, and a post-training 20-game `V3_SMOKE` check on `s3/final.zip` showed **`0 / 20` diffs** between default evaluation mode and `--fast-amx` *(note: default mode still uses `AMXEvalActor` for non-shop scoring)*.
  - Every copy avoided the previously observed selling-collapse and prolonged-stalling failure modes: `3,869–4,009` strict shop sales/1k (`12,090` total `SellJoker` actions across 3,000 games), min training `sells/g ≥ 1.88` past 25M with zero selling alarms, near-zero losing-blind overhead (**`0.0114`** extra steps/lost blind pooled across `2,202` lost blinds; max `3`), and zero dead ends, forced exits, truncations, masked actions, or scripted reorders across all 9,000 milestone games.
  - The mid-run `guard.sh` swap stop at 144–149M (recovered cleanly under owner-approved amendment `R0` after terminating `PerfPowerServicesSignpostReader` PID 24601 as logged in `launch_log.tsv`, discarding `188k–356k` logged steps per copy) cannot explain the initial deficit: the full **`−13.47 pp`** gap was already present at **100M** (`11.97%` vs `25.43%`), ~50M steps before the interruption *(though without an uninterrupted matched continuation, the experiment cannot quantify any small post-144M effect)*.
- **Two clear signatures in the raw training and eval data:**
  1. **Substantially larger PPO policy updates (`approx_kl`) and clipping throughout training:** At the original learning-rate schedule (`3e-4 → 3e-5`), the wider network produced **`1.66×–4.06×`** higher `approx_kl` (final-epoch policy divergence vs the rollout policy) across the sampled snapshots and **`2.33×`** higher mean `approx_kl` over the full 50M–150M learning window (`0.0410` vs `0.0176`), alongside **`1.54×`** higher mean `clip_fraction` (`0.0839` vs `0.0545`). Meanwhile, overall `−entropy_loss` was slightly *higher* than `ent100_200m` (`0.585` vs `0.493` over 50M–150M) and critic `explained_variance` matched `ent100_200m` (`0.787` vs `0.780`), giving no sign of premature entropy collapse or value-head collapse.
  2. **Only 1 of 3 copies developed sustained joker moving (`G2` FAIL):** `s1` (`0.036` eval moves/g, `23.1%`) and `s2` (`0.469` eval moves/g, `24.4%`) remained infrequent movers with occasional spikes during training, landing at `67.2%` / `66.7%` best joker order and `93` / `78` blinds lost after a hand a better order would have cleared. `s3` was the only sustained high-frequency mover (`7.13` eval moves/g, **`75.2%`** best order, `29` blinds lost after rescue) and scored **`32.3%`** (`+8.55 pp` above `s1`/`s2`'s average) — yet even `s3` still trailed `ent100_200m`'s pooled `39.90%` by `−7.60 pp` (and trailed `ent100_200m`'s lowest copy `s2` at `36.9%` by `−4.60 pp`). *(Note: `s3` is one active copy, so the mover-vs-non-mover difference is an association rather than causal proof, and `blinds_lost_after_rescue` measures hands where another order would have cleared that immediate blind rather than guaranteed extra full-game wins.)*
- **Interpretation (hypothesis vs. proof):** At the original learning-rate schedule, the wider network produced larger PPO policy updates and more clipping throughout the sampled training trajectory. Excessive update size is a plausible explanation for its weaker performance (alongside 2/3 move starvation and width-induced changes to initialization, representations, and experience generation). A lower learning rate would test whether reducing those updates improves the wider network, **but this experiment alone cannot identify the cause of the regression**. Notably, once LR cooled down in the second half (`100M → 200M`), `cap256` gained **`+14.63 pp`** (`11.97% → 26.60%`), matching `ent100_200m`'s **`+14.47 pp`** (`25.43% → 39.90%`) — it simply never recovered the `−13.47 pp` deficit accumulated in the first 100M.

---

## 2. Results on Exact-FP32 `V3_DEV` (1,000 deals × 3 copies = 3,000 games)

### Milestones (`100M → 150M → 200M`) vs Paired Baselines

| Recipe | 100M | 150M | 200M | 150M → 200M | Copy SD (200M) | Active Movers |
|---|---:|---:|---:|---:|---:|---:|
| **`cap256` (Option 2: trunk 256 / heads 128, LR `3e-4`)** | **11.97%** | **19.50%** | **26.60%** | +7.10 pp | 4.98 pp | **1 / 3** |
| **`ent100_200m`** (control & record: trunk 128 / heads 64) | **25.43%** | **33.87%** | **39.90%** | +6.03 pp | 2.60 pp | 3 / 3 |
| **`fork50m_200m`** (Option B: `0.0175 → 0.005` over 50M–200M) | 21.43% | 28.90% | 38.33% | +9.43 pp | 2.14 pp | 3 / 3 |
| **`entmv015`** (Option A1: `--jm-ent-move 0.015`, ent 200M) | 20.60% | 31.43% | 36.17% | +4.73 pp | 1.18 pp | 3 / 3 |
| **`jm_silu_200m`** (ent 200M, no `--jm-ent-move`) | 20.73% | 27.87% | 35.93% (`s1` 46.3%) | +8.07 pp | 8.98 pp | 1 / 3 |
| *Ref: `ent100_300m` (300M / ent 100M)* | 24.50% | — | 32.70% *(300M: 38.10%)* | — | 1.13 pp | 3 / 3 |
| *Ref: `ent_floor_200m` (`0.020 → 0.005`; `s3` collapsed)* | 16.93% | 23.53% | 28.43% | +4.90 pp | 13.92 pp | 3 / 3 *(s3 stalled)* |
| *Ref: `v3_noao200m` (`tanh` slot head, no joker moves)* | 16.30% | 23.43% | 27.10% | +3.67 pp | 0.98 pp | 0 / 3 |

### Per-Copy 200M Table (Exact-FP32 `--fast-amx`, `.VALID`, `ao_check=0`)

| Copy | Wins / 1,000 | Win% `[Wilson 95%]` | Mean Blinds | Strict Shop Sales (Hand Sales)* | Moves/g (Cap hits) | Lost-Blind Extra Steps (max) | Best Order% (`ordLost`)† | `H@145–155M` | Min Train `sells/g` (≥25M) |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| `s1` | 231 | **23.1%** `[20.59, 25.81]` | 14.22 | 4,009 (7) | **0.036** (0) | 0.003 (1) | 67.2% (93) | 0.239 | 1.88 |
| `s2` | 244 | **24.4%** `[21.84, 27.16]` | 13.86 | 3,869 (5) | **0.469** (6) | 0.003 (1) | 66.7% (78) | 0.218 | 2.15 |
| `s3` | 323 | **32.3%** `[29.47, 35.26]` | 13.96 | 3,970 (4) | **7.133** (5) | 0.031 (3) | **75.2%** (29) | 0.192 | 1.89 |
| **Pooled** | **798 / 3,000** | **26.60%** *(Wilson `[25.05, 28.21]`; 1k-deal CI `[24.54, 28.66]`)* | **14.01** | **3,949.3 / 1k (16)** | **2.546 (11)** | **0.0114** *(25 / 2,202 lost blinds)* | **69.6% (200)** | **0.216** | **≥ 1.88** |

*\*Strict shop sales (`11,848`) and recorded hand sales (`16`) count their respective phase event streams and do not exhaust all `12,090` `SellJoker` actions in the mechanics stream (which also includes `211` pack-opening sales and `15` other sales).*
*†Best-order denominator uses complete `full`/`block` searches and excludes incomplete order records (`12` at 100M, `44` at 150M, `30` at 200M).*

- **Confidence interval note:** Pooled Wilson 95% (`[25.05%, 28.21%]`) treats all 3,000 games as independent; the normal 95% CI across the 1,000 shared deal means (`[24.54%, 28.66%]`) accounts for within-deal correlation across the 3 copies (conditional on these 3 copies).
- **100M per copy:** `s1` 9.5% (`0.041` mv/g, `72.7%` best order, `71` ordLost), `s2` 12.2% (`0.044` mv/g, `69.0%` best order, `85` ordLost), `s3` 14.2% (`6.239` mv/g, `210` cap hits before cooling, `71.3%` best order, `49` ordLost) → pooled **11.97%** (`359/3,000`, sd `2.36 pp`, best order `71.0%`, `205` ordLost, `0.0083` extra steps/lost blind across `2,641` lost blinds).
- **150M per copy:** `s1` 17.1% (`0.004` mv/g, `68.0%` best order, `76` ordLost), `s2` 17.7% (`0.180` mv/g, `69.9%` best order, `66` ordLost), `s3` 23.7% (`7.930` mv/g, `39` cap hits, `74.7%` best order, `40` ordLost) → pooled **19.50%** (`585/3,000`, sd `3.65 pp`, best order `70.8%`, `182` ordLost, `0.0058` extra steps/lost blind across `2,415` lost blinds).
- **Milestone paired progression (same copy, same 1,000 deals):**
  - `100M → 150M`: `s1` +7.60 pp (`+110/−34`, `p = 1.5e-10`), `s2` +5.50 pp (`+120/−65`, `p = 6.4e-5`), `s3` +9.50 pp (`+156/−61`, `p = 8.8e-11`).
  - `150M → 200M`: `s1` +6.00 pp (`+126/−66`, `p = 1.8e-5`), `s2` +6.70 pp (`+148/−81`, `p = 1.1e-5`), `s3` +8.60 pp (`+170/−84`, `p = 7.3e-8`).
- **Move phases at 200M:** Out of `7,638` completed joker moves across 3,000 games, `7,548` occurred in the shop (`s1`: `36/36`, `s2`: `469/469`, `s3`: `7,043/7,133`) and `90` outside the shop (all on `s3`).
- **Integrity, schedule exception, & recovery:** Zero dead ends, zero forced exits, zero truncations, zero masked actions, zero `ao1` firings across all 9,000 evaluated games (100M + 150M + 200M). Both the initial daytime launch (`10:30 SGT`) and the recovery resume (`14:46 SGT`) ran under the owner-approved immediate-launch exception documented in `prereg.md`, with `AC Power` recorded on every logged `pmset` check. Total training wall time was `166 min` (initial leg, stopped by `guard.sh` at `05:17:01Z` on swap pressure `3057 -> 4862 -> 6978 -> 8850 MB`) + `88 min` (owner-approved `--resume` leg `R0` from verified checkpoints `s1@149,000,995` [discarded `253,898` logged steps], `s2@149,005,944` [`187,573`], `s3@144,003,041` [`355,891`], after killing `PerfPowerServicesSignpostReader` PID 24601 as recorded in `launch_log.tsv`) = `~255 min` combined.

### Statistical Comparisons (Deal-Level & Recipe-Level)

We report **both** deal-level paired tests across the 1,000 shared `V3_DEV` deals (comparing each recipe's 3-copy mean win rate per deal — conditional on these 3 copies) **and** recipe-level Welch's two-sample `t`-tests across the 3 copies per recipe. *(Caveats: with `n = 3` copies per arm, Welch tests have limited power; recipes reuse training seed IDs `1–3` and their `TRAIN1x/2x/3x` deal prefixes, and `fork50m` inherits 50M checkpoints from `ent100`, so the Welch tests are approximate reference checks. Secondary comparisons below are exploratory.)*

| Comparison (`cap256` vs …) | Pooled Δ | 1,000-Deal Paired 95% CI | 1,000-Deal Sign Test (`p`) | Welch `t` (`df`) | Welch `p` | Interpretation |
|---|---:|---|---|---:|---:|---|
| vs `ent100_200m` (`39.90%`, sd `2.60`) | **−13.30 pp** | `[-15.31, -11.29]` pp | `+123 / −383` (`4.4e-32`) | −4.101 (`3.02`) | **0.026** | Primary control: large, clear regression |
| vs `fork50m_200m` (`38.33%`, sd `2.14`) | **−11.73 pp** | `[-13.72, -9.74]` pp | `+134 / −375` (`2.0e-27`) | −3.750 (`2.71`) | **0.039** | Large regression |
| vs `ent100_300m` (`38.10%`, sd `1.13`) | **−11.50 pp** | `[-13.56, -9.44]` pp | `+150 / −369` (`2.5e-22`) | −3.902 (`2.20`) | 0.051 | Large regression |
| vs `entmv015` (`36.17%`, sd `1.18`) | **−9.57 pp** | `[-11.55, -7.58]` pp | `+148 / −343` (`7.0e-19`) | −3.238 (`2.23`) | 0.072 | Clearly behind on shared deals |
| vs `jm_silu_200m` (`35.93%`, sd `8.98`) | **−9.33 pp** | `[-11.21, -7.45]` pp | `+146 / −357` (`2.0e-21`) | −1.574 (`3.12`) | 0.210 | Behind on shared deals (wide baseline SD) |
| vs `ent_floor_200m` (`28.43%`, sd `13.92`) | −1.83 pp | `[-3.64, -0.02]` pp | `+194 / −238` (`0.038`) | −0.215 (`2.50`) | 0.846 | Exploratory: marginal deal diff, wide SD |
| vs `v3_noao200m` (`27.10%`, sd `0.98`) | **−0.50 pp** | `[-2.36, +1.36]` pp | `+212 / −230` (`0.419`) | −0.171 (`2.16`) | 0.879 | Exploratory: no detected difference (not proof of equivalence) |

---

## 3. Raw-Record Failure & Mechanism Diagnostic

### A. Training Trajectory: `cap256` (`256/128`) vs `ent100_200m` (`128/64`) (Nearest-Step Cross-Copy Mean Across `s1–s3`)

| Step | `cap256` `−entropy_loss` (`H_eff`) | `ent100` `−entropy_loss` (`H_eff`) | `cap256` `approx_kl` | `ent100` `approx_kl` | KL Ratio | `cap256` `clip` | `ent100` `clip` | `cap256` `EV` | `ent100` `EV` | `cap256` `wr` | `ent100` `wr` | `cap256` `moves` | `ent100` `moves` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 5M | 2.080 | 1.977 | **0.0249** | 0.0126 | **1.98×** | **0.145** | 0.101 | 0.746 | 0.797 | 0.0% | 0.2% | 0.02 | 0.12 |
| 25M | 1.853 | 1.740 | **0.0277** | 0.0167 | **1.66×** | **0.130** | 0.089 | 0.756 | 0.762 | 1.2% | 2.7% | 0.00 | 0.00 |
| 50M | 1.433 | 1.300 | **0.0329** | 0.0175 | **1.88×** | **0.115** | 0.072 | 0.754 | 0.803 | 4.5% | 6.2% | 0.01 | 0.62 |
| 75M | 0.851 | 0.798 | **0.0416** | 0.0176 | **2.36×** | **0.100** | 0.064 | 0.806 | 0.757 | **7.2%** | 16.2% | **0.03** | 4.50 |
| 100M | 0.392 | 0.319 | **0.0444** | 0.0169 | **2.63×** | **0.086** | 0.054 | 0.801 | 0.788 | **12.2%** | 21.0% | 2.32 | 6.93 |
| 125M | 0.262 | 0.206 | **0.0592** | 0.0146 | **4.06×** | **0.068** | 0.043 | 0.798 | 0.749 | **16.8%** | 33.3% | 2.73 | 6.71 |
| 150M | 0.209 | 0.166 | **0.0300** | 0.0130 | **2.31×** | **0.053** | 0.034 | 0.788 | 0.807 | **17.8%** | 31.0% | 2.85 | 7.33 |
| 175M | 0.172 | 0.146 | **0.0158** | 0.0087 | **1.81×** | **0.036** | 0.023 | 0.772 | 0.803 | 22.2% | 33.2% | 1.60 | 6.88 |
| 198M | 0.145 | 0.137 | **0.0084** | 0.0034 | **2.45×** | **0.021** | 0.011 | 0.791 | 0.770 | **25.0%** | 35.3% | 2.62 | 5.74 |

- **Full 50M–150M window means (all logged observations across `s1–s3`, excluding discarded pre-resume tail):** `cap256` vs `ent100_200m` — `approx_kl`: **`0.0410` vs `0.0176`** (`2.33×`), `clip_fraction`: **`0.0839` vs `0.0545`** (`1.54×`), `−entropy_loss`: `0.585` vs `0.493`, `explained_variance`: `0.787` vs `0.780`, `moves/g`: `0.890` vs `5.364`. Even on active-mover `s3`, mean 50M–150M `approx_kl` was **`0.0376`** (`2.14×` `ent100_200m`).
- **Per-phase probes (`cap256`):** Across the selected cross-copy snapshots above (not strictly monotonic), mean `diag/h_shop` moved `0.83 → 0.61 → 0.32 → 0.26 → 0.16`, `diag/h_hand` moved `3.77 → 2.83 → 0.79 → 0.34 → 0.27`, `diag/p_sell_full_shop` ranged `8.6%–23.8%`, `sells/g` rose `1.07 → 3.37 → 3.58 → 3.91`, and cross-copy mean `diag/p_move_hand` was `≤ 0.26%` (individual logs included one spike to `8.97%` on `s3`). Across all post-100M logged observations per copy (excluding discarded pre-resume tail):
  - **`s1`:** mean `diag/p_move_shop` **`0.117%`** (max `4.52%`), mean `moves/g` `0.052` — infrequent mover with occasional spikes.
  - **`s2`:** mean `diag/p_move_shop` **`0.471%`** (max `15.90%`), mean `moves/g` `0.180` — infrequent mover with occasional spikes.
  - **`s3`:** mean `diag/p_move_shop` **`10.978%`** (max `34.90%`), mean `moves/g` `5.312` — the only sustained high-frequency mover.

### B. Where Runs End (Per-Ante Boss Beaten & Conditional Clear Rates at 200M)

| Recipe / Copy | A1 | A2 | A3 | A4 | A5 | A6 | A7 | A8 (Win) | Cond. A6 | Cond. A7 | Cond. A8 | Ante 6–8 Share of Losses |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **`cap256` pooled** | 97.8% | 95.2% | 94.0% | 90.0% | **80.2%** | **66.3%** | **45.8%** | **26.6%** | **82.7%** | **69.1%** | **58.1%** | **73.0%** |
| *`cap256 s3` (active mover)* | 97.1% | 94.9% | 93.8% | 90.1% | 81.8% | 69.4% | 52.5% | **32.3%** | 84.8% | 75.6% | 61.5% | 73.1% |
| *`cap256 s1+s2` (infrequent movers)* | 98.2% | 95.3% | 94.1% | 90.0% | 79.4% | 64.8% | 42.5% | **23.8%** | 81.6% | 65.6% | 56.0% | 72.9% |
| **`ent100_200m`** | 97.8% | 95.9% | 95.0% | 92.1% | **84.2%** | **74.1%** | **60.0%** | **39.9%** | **87.9%** | **81.0%** | **66.5%** | 73.8% |
| **`fork50m_200m`** | 98.6% | 97.2% | 96.0% | 93.0% | 85.5% | 74.5% | 59.6% | 38.3% | 87.1% | 80.1% | 64.3% | 76.4% |
| **`entmv015`** | 98.2% | 96.4% | 95.0% | 91.7% | 83.9% | 71.8% | 55.4% | 36.2% | 85.7% | 77.1% | 65.3% | 74.7% |
| **`v3_noao200m`** | 97.3% | 95.5% | 94.2% | 90.3% | 79.7% | 64.4% | 44.9% | 27.1% | 80.8% | 69.7% | 60.4% | 72.1% |

- `cap256` already trails `ent100_200m` by **−4.0 pp by Ante 5** (`80.2%` vs `84.2%`), then drops sharply across every late ante: **−5.2 pp** conditional at Ante 6 (`82.7%` vs `87.9%`), **−11.9 pp** conditional at Ante 7 (`69.1%` vs `81.0%`), and **−8.4 pp** conditional at Ante 8 (`58.1%` vs `66.5%`). Even active-mover `s3` trails `ent100_200m` at every stage from Ante 5 (`81.8%` vs `84.2%`) through Ante 8 conditional (`61.5%` vs `66.5%`).

### C. Economy, Deck-Fixing, & Hand-Play Comparison (200M Pooled)

| Metric (per game unless noted) | `cap256` (pooled / `s3`) | `ent100_200m` | `fork50m_200m` | `entmv015` | `v3_noao200m` |
|---|---:|---:|---:|---:|---:|
| Win rate (`V3_DEV`) | **26.60%** / 32.30% | **39.90%** | 38.33% | 36.17% | 27.10% |
| Median cash at Ante 5 / Ante 8 shop | `$46 / $74` | `$48 / $74` | `$49 / $76` | `$45 / $65` | `$51 / $72` |
| Strict shop `SellJoker` / `BuyCard` / `Reroll` | 3.95 / 7.47 / 10.01 | 4.11 / 7.52 / 11.13 | 4.33 / 7.66 / 10.71 | 4.32 / 7.59 / 11.75 | 4.09 / 7.27 / 10.78 |
| `SkipBlind` / `RedeemVoucher` | 5.18 / 0.67 | 5.69 / 0.72 | 5.53 / 0.77 | 5.63 / 0.66 | 4.55 / 0.76 |
| `OpenBooster` (Cel / Buf / Arc / Spec / Std) | 6.75 (4.56 / 2.04 / 0.083 / 0.013 / 0.050) | 6.06 (4.12 / 1.79 / 0.054 / 0.087 / 0.006) | 6.53 (4.50 / 1.92 / 0.046 / 0.057 / 0.008) | 5.96 (3.98 / 1.87 / 0.048 / 0.063 / 0.003) | 6.34 (4.39 / 1.86 / 0.030 / 0.047 / 0.011) |
| `BuyAndUse` (Planet / Tarot) / `UseConsumable` | 3.81 (2.42 / 1.39) / 0.51 | 4.10 (2.62 / 1.48) / 0.51 | 4.05 (2.55 / 1.49) / 0.54 | 4.04 (2.53 / 1.51) / 0.51 | 3.79 (2.29 / 1.50) / 0.46 |
| `PlayHand` / `Discard` | 34.75 / 10.12 | 35.13 / 9.22 | 36.66 / 8.48 | 36.26 / 7.98 | 36.29 / 9.12 |
| `moves/g` / `best_order%` / `ordLost` (of 3,000) | 2.55 / 69.6% / 200 (`s3`: 7.13 / **75.2%** / 29 of 1k) | 5.38 / 75.1% / 95 | 6.23 / **76.8%** / 95 | 4.36 / 72.8% / 135 | 0.00 / 67.4% / 234 |

---

## 4. Where We Stand & Candidate Next Steps (Pending Owner Decision)

`ent100_200m` (**39.90%** `V3_DEV`, **38.10%** `V3_CONF_1`) and `fork50m_200m` (**38.33%** `V3_DEV`, **38.17%** `V3_CONF_1`) remain the project's strongest recipes. Accepting `v3_jm_silu_cap256` as a clean negative result for `(256, 128)` at the unchanged `3e-4` learning-rate schedule, we have three concrete next options:

1. **Option A (Recommended): Test a reduced learning rate (`lr = 1.5e-4 → 1.5e-5`, single-change LR-only comparison) on the already-built `(256, 128)` stack — starting with a 100M check before committing to a full 200M run.**
   - *Why:* The `(256, 128)` code and fast Metal NA / AMX backends are already built, tested, and merged on `main`. Testing a single LR-only change directly tests the hypothesis that excessive policy update size (`2.33×` higher mean `approx_kl` over 50M–150M) hurt `(256, 128)`. *(Caveat: a 100M check can inform whether a full 200M run is worthwhile, though its outcome remains uncertain and cannot by itself settle 200M capacity scaling; adding a KL brake would be a separate algorithmic change and should not be bundled.)*
2. **Option B: Pivot straight to Two-Step Tarot / Spectral Targeting (`arm T`, `notes/decisions/v3/two_step_tarot/build_plan.md`) on the proven `(128, 64)` `ent100_200m` backbone.**
   - *Why:* Unlocks genuine deck-fixing (Arcana/Spectral packs are still opened `< 0.1/g` across all recipes) without spending another run tuning `(256, 128)` optimization.
3. **Option C: Pivot to Hand Card Moves (`MoveCard`) on the `(128, 64)` `ent100_200m` backbone.**
   - *Why:* Unlocks hand-order mechanics (Steel/Glass/Hanging Chad/Raised Fist/Shoot the Moon/Death), though its upside likely compounds more strongly once Tarots/deck-fixing are also unlocked.
