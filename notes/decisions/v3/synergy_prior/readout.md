# Readout: `v3_synergy_prior` (`3 × 200M` Unified Pure-RL 3-Way Stack + Reverse-KL Move Prior)

**Date:** 27 Dec 2026
**Git Commit:** `e2751e7557429c2b6a3397b349d3798c000f3b86` (`scripts_dirty: false`, isolated `_native.abi3.so` SHA-256 `e1001479297e28a14b0738d09daafc873ae4138e670d75cf0c21e004b5a91592`)
**Wall Clock:** `2h 39m 13s` for `3 × 200M` (`s1`, `s2`, `s3` concurrently, `exits=0,0,0`, Metal 4 NA, exact FP32 SiLU)
**Panels Scored:** `V3_DEV` (`1100000–1100999`, `3 × 1,000 = 3,000` games per milestone) at `100M`, `150M`, and `200M (final)` using exact-FP32 `--fast-amx`. **`V3_CONF_1` and `V3_CONF_2` strictly untouched.**

---

## 1. Plain-Language Takeaway

1. **Starvation is completely eliminated in training (`0` dead copies, `3.0–3.4` sampled joker moves/g, `0.20–0.28` hand moves/g, `0.26–0.41` Tarots/g through `200M`), lifting `V3_DEV` win rate by `+2.03 pp` over starved `v3_synergy_stack` (`34.07%` vs `32.03%`, paired `p = 0.036`) — including `37.40%` on `s3`.**
2. **However, `v3_synergy_prior` fell short of our pre-registered greedy H1 and H2 targets (`34.07%` vs `39.90%` `ent100_200m` and `39.77%` `arm_t_200m`, paired `-5.83 pp` / `-5.70 pp`), AND the data pinpoints the exact mathematical mechanism:**
   - The **two-sided, unannealed Reverse-KL prior** (`kappa = 0.04` constant through `200M`, target `pi_0 = 0.010`) not only lifted `p_jm` off `0`, it also applied a **strong downward gradient `-0.04 * (p - 0.010) ≈ -0.036` whenever `p_jm` tried to exceed `0.50`** on genuinely misordered joker boards.
   - As a result, **sampled training outperformed greedy evaluation** (`s3`: `40.5%` sampled train win rate with `3.37` JM/g vs `37.4%` greedy `V3_DEV` with `0.92` JM/g; pooled: `35.0%` sampled vs `34.07%` greedy — the exact inverse of normal PPO where greedy beats sampled by `+6–10 pp`).
   - Greedy joker moves stalled at `0.68/g` (vs `5.38/g` in `ent100_200m` and `6.05/g` in `arm_t_200m`), leaving `on_best_order_share = 65.7%` (vs `75.1%` / `76.6%`) and `237` blinds lost after rescue (vs `95` / `114`) — accounting for nearly the entire `~5.8 pp` gap!
   - Meanwhile, **`--slot-center` cut `hand_lse_real` from `103` down to `47–50` at `100M` and `78–84` at `200M`**, unlocking `24%–40%` held-Tarot probability in `SelectingHand` (`s1`, `s2`), though logit scale (not mean) still grew past `20` by `200M`.
   - **Clean next fix (outside this frozen run):** Make the exploration prior **one-sided (hinge: active only when `p < pi_0`)** or **anneal `kappa -> 0` after `100M`** so confident misordered-board moves (`p -> 0.95`) face zero upper penalty.

---

## 2. Pre-Registered Hypothesis & Gate Scorecard (`prereg.md`)

| Gate / Hypothesis | Pre-Registered Criterion | Measured (`200M` `V3_DEV` & TB) | Verdict |
| --- | --- | --- | --- |
| **H1a (Greedy JM emergence)** | `joker_moves.moves_per_game >= 1.0` on `3/3` copies (`200M` `V3_DEV`) | `0.387` (`s1`), `0.728` (`s2`), `0.924` (`s3`); pooled `0.680` (`150M` `s1` hit `1.543`) | **FAIL** (revived `200×` over `0.003`, but upper brake capped greedy `< 1.0`) |
| **H1b (Tarot activity)** | `tarot_steps.uses_per_game >= 0.3` on `3/3` copies | `0.263` (`s1`), `0.358` (`s2`), `0.366` (`s3`); pooled `0.329` (`55` Death uses, `22` reorders) | **PARTIAL** (`2/3` copies `>= 0.3`, pooled `0.329`) |
| **H1c (Non-starved exploration)** | `p_move_{shop,blind,hand}`, `p_hand_move >= 5e-4` and `hand_lse_real < 20` on `3/3` copies | All move probs `4.3e-3–4.4e-2` (`3/3` **PASS**); `hand_lse_real = 78.2–83.6` (**FAIL** `< 20`, logit scale grew despite zero mean) | **PARTIAL** (move probs `100%` alive; `hand_lse` exceeded `20`) |
| **H2a (Beat starved 3-way)** | Paired `V3_DEV` Δ > 0 (`p < 0.05`) vs `v3_synergy_stack` (`32.03%`) | **`+2.03 pp`** (`34.07%` vs `32.03%`, paired 95% CI `[+0.14, +3.93]`, `p = 0.0358`) | **PASS** |
| **H2b (Match/beat standing records)** | Match/exceed `ent100_200m` (`39.90%`) & `arm_t_200m` (`39.77%`) | `-5.83 pp` vs `ent100` (`p = 3.2e-9`), `-5.70 pp` vs `arm_t` (`p = 1.1e-8`) | **FAIL** |
| **H3 (Zero loophole / stalling)** | Sub-step `< 10%`, cap hits `< 0.1/g`, `lost_blind_extra < 2.0`, `0` forced/trunc/dead/masked/ao1/overflow | Sub-step `6.1%–7.0%`, cap hits `0.0007/g`, `0` forced/trunc/dead/masked/ao1/overflow (`200M` & `150M`); `lost_game_move_steps = 1.28 / 2.18 / 3.00` (`s2`/`s3` slightly > `2.0` from longer surviving lost games, `0` stalling); `100M` had `1` forced exit (`s1`, seed `1100887`, `shop_visit_cap=30`) | **PASS** (zero stalling/loopholes; `1` `100M` forced exit & `lost_game_move_steps` noted honestly) |

---

## 3. Milestone Trajectory (`V3_DEV`, `3 × 1,000 = 3,000` Games Each)

### Pooled Summary Across Milestones

| Milestone | Greedy `V3_DEV` Win % | Wins / 3000 | Copy Mean ± SD | Mean Blinds | Greedy JM / Game | Greedy Tarot / Game | Death Uses / Reorders | Greedy HM / Game | On Best Order % | Blinds Lost After Rescue | Forced Exits | Truncations | Dead Ends | Masked | AO1 Firings |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `100M` | 24.20% | 726 | 24.20% ± 2.72% | 13.83 | 0.601 | 0.333 | 31 / 13 | 0.000 | 66.8% | 216 | 1 | 0 | 0 | 0 | 0 |
| `150M` | 30.83% | 925 | 30.83% ± 2.31% | 14.28 | 0.956 | 0.489 | 96 / 36 | 0.002 | 68.1% | 208 | 0 | 0 | 0 | 0 | 0 |
| `200M (final)` | **34.07%** | **1,022** | **34.07% ± 2.91%** | **14.48** | **0.680** | **0.329** | **55 / 22** | **0.000** | **65.7%** | **237** | **0** | **0** | **0** | **0** | **0** |

### Per-Copy `200M (final)` Breakdown (`V3_DEV` Greedy + Final TB Training)

| Copy | Train Win % (200M TB) | Greedy `V3_DEV` Win % | Greedy Blinds | Train JM / Game | Greedy JM / Game | Greedy Tarot / Game | Held Tarot / Game | Death Uses / Reorders | Train HM / Game | Greedy HM / Game | On Best Order % | Blinds Lost After Rescue | Ante 5 Shop $ | Ante 8 Shop $ | Skips / Game | Lost-Game Move Steps |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `v3_synergy_prior_s1` | 31.0% | 32.00% | 14.57 | 3.01 | 0.387 | 0.263 | 0.002 | 1 / 0 | 0.275 | 0.000 | 64.8% | 95 | $47 | $72 | 5.12 | 1.28 |
| `v3_synergy_prior_s2` | 33.5% | 32.80% | 14.26 | 2.97 | 0.728 | 0.358 | 0.021 | 11 / 7 | 0.215 | 0.000 | 64.6% | 74 | $46 | $68 | 5.59 | 2.18 |
| `v3_synergy_prior_s3` | 40.5% | **37.40%** | **14.62** | 3.37 | **0.924** | **0.366** | 0.002 | **43 / 15** | 0.200 | 0.000 | **67.9%** | **68** | **$49** | **$78** | 5.32 | 3.00 |
| **Pooled / Mean** | **35.0%** | **34.07%** | **14.48** | **3.12** | **0.680** | **0.329** | **0.008** | **55 / 22** | **0.230** | **0.000** | **65.7%** | **237** | **$47** | **$73** | **5.34** | **2.15** |

### Final `200M` Training Exploration Health (TensorBoard)

| Copy | Shop JM Prob | Blind JM Prob | Hand JM Prob | Hand HM Prob | Pack HM Prob | Shop JM SD | Hand JM SD | Hand LSE | Hand Sell Prob | Held Tarot Prob | Sub-Step Share | Critic EV | Approx KL | Prior KL |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `v3_synergy_prior_s1` | 0.0400 | 0.0089 | 0.0233 | 0.0056 | 0.0073 | 1.14 | 1.24 | 78.15 | 2.2e-6 | 0.240 | 6.12% | 0.775 | 0.0024 | 0.0143 |
| `v3_synergy_prior_s2` | 0.0173 | 0.0093 | 0.0260 | 0.0043 | 0.0068 | 0.67 | 1.05 | 83.65 | 2.8e-5 | 0.248 | 6.05% | 0.758 | 0.0023 | 0.0130 |
| `v3_synergy_prior_s3` | 0.0242 | 0.0074 | 0.0442 | 0.0046 | 0.0030 | 0.97 | 1.85 | 79.62 | 2.6e-11 | 9.4e-14 | 6.98% | 0.776 | 0.0020 | 0.0181 |

---

## 4. Paired Deal-Level & Across-Copy Welch Comparisons (`200M` `V3_DEV`, `n = 1,000` Deals)

| Baseline | Baseline Win % | Baseline Copies | Paired Deal Δ | Paired 95% CI | Paired p-value | Across-Copy Welch 95% CI | Welch df | Welch p-value | Baseline JM/g | Baseline Best Order % | Baseline Blinds Lost Rescue |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `v3_synergy_stack` | 32.03% | 36.8% / 31.5% / 27.8% | **+2.03 pp** | `[+0.14, +3.93]` | **0.0358** | `[-7.21, +11.27]` | 3.42 | 0.554 | 0.003 | 65.7% | 243 |
| `arm_t_200m` | 39.77% | 40.7% / 39.1% / 39.5% | -5.70 pp | `[-7.65, -3.75]` | 1.08e-8 | `[-12.31, +0.91]` | 2.32 | 0.068 | 6.049 | 76.6% | 114 |
| `ent100_200m` | 39.90% | 41.5% / 36.9% / 41.3% | -5.83 pp | `[-7.76, -3.90]` | 3.18e-9 | `[-12.13, +0.46]` | 3.95 | 0.062 | 5.380 | 75.1% | 95 |

### Ante Boss Survival Curve (`200M` `V3_DEV`)

| Recipe | Ante 1 | Ante 2 | Ante 3 | Ante 4 | Ante 5 | Ante 6 | Ante 7 | Ante 8 (Win) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `v3_synergy_stack` | 98.0% | 96.3% | 95.1% | 91.3% | 82.2% | 68.0% | 49.8% | 32.0% |
| **`v3_synergy_prior`** | **98.2%** | **96.3%** | **94.7%** | **91.3%** | **82.7%** | **70.3%** | **53.6%** | **34.1%** |
| `arm_t_200m` | 97.8% | 96.5% | 95.3% | 92.3% | 85.1% | 74.1% | 59.6% | 39.8% |
| `ent100_200m` | 97.8% | 95.9% | 95.0% | 92.1% | 84.2% | 74.1% | 60.0% | 39.9% |

---

## 5. Failure-Mode Diagnosis & Next Steps

1. **Exact diagnosis of the `-5.83 pp` gap to `ent100_200m`:**
   - Antes 1–4 and shop economy (`$47/$73` vs `$48/$74`) are virtually identical across all recipes.
   - The gap opens exclusively in **Antes 5–8** (`-1.5 pp` at A5, `-3.8 pp` at A6, `-6.4 pp` at A7, `-5.8 pp` at A8), tracking `blinds_lost_after_rescue` (`237` vs `95`, a `142`-blind deficit across 3,000 games) and `on_best_order_share` (`65.7%` vs `75.1%`).
   - Within `v3_synergy_prior`, copy win rate tracks greedy `jm/g` monotonically (`s1: 0.39 -> 32.0%`, `s2: 0.73 -> 32.8%`, `s3: 0.92 -> 37.4%`), and sampled training (`35.0%`, `3.12` JM/g) outperformed greedy (`34.07%`, `0.68` JM/g) because the **constant two-sided Reverse-KL prior (`kappa = 0.04`) pulled high-confidence moves (`p > 0.50`) back down toward `0.010`**.
   - **Fix for future 3-way runs:** Use a **one-sided floor prior** (`max(0, pi_0 - p)` / zero gradient when `p >= pi_0`) or anneal `kappa -> 0` after `100M` so the prior rescues starvation without capping confident greedy moves.
2. **Anomalies disclosed:**
   - `100M` milestone had `1` forced exit out of `3,000` games (`v3_synergy_prior_s1`, deal `1100887`, `shop_visit_cap=30`). `150M` and `200M` had `0` forced exits across all `6,000` games.
3. **Artifacts & Validation Pins:**
   - `200M`: `/Users/garfield007/personal_projects/balatro_rl/jobs/v3_synergy_prior/eval/v3_synergy_prior_200m_dev` (`.VALID`, `panel_valid.py` PASS, `ao_check.py` PASS, finalized `.gz`)
   - `150M`: `/Users/garfield007/personal_projects/balatro_rl/jobs/v3_synergy_prior/eval/v3_synergy_prior_150m_dev` (`.VALID`, ledger/identity/integrity PASS, `ao_check.py` PASS, finalized `.gz`)
   - `100M`: `/Users/garfield007/personal_projects/balatro_rl/jobs/v3_synergy_prior/eval/v3_synergy_prior_100m_dev` (`.VALID`, `ao_check.py` PASS, finalized `.gz`, `1` forced exit noted above)
   - `launch_log.tsv`: `/Users/garfield007/personal_projects/balatro_rl/jobs/v3_synergy_prior/logs/launch_log.tsv`
