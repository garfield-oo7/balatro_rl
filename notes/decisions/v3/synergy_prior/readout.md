# Readout: `v3_synergy_prior` (`3 × 200M` Unified Pure-RL 3-Way Stack + Reverse-KL Move Prior)

**Date:** 27 Dec 2026
**Git Commit:** `e2751e7557429c2b6a3397b349d3798c000f3b86` (`scripts_dirty: false`, isolated `_native.abi3.so` SHA-256 `e1001479297e28a14b0738d09daafc873ae4138e670d75cf0c21e004b5a91592`)
**Wall Clock:** `2h 39m 13s` for `3 × 200M` (`s1`, `s2`, `s3` concurrently, `exits=0,0,0`, Metal 4 NA, exact FP32 SiLU)
**Panels Scored:** `V3_DEV` (`1100000–1100999`, `3 × 1,000 = 3,000` games per milestone) at `100M`, `150M`, and `200M (final)` using exact-FP32 `--fast-amx`. **`V3_CONF_1` and `V3_CONF_2` strictly untouched.**

---

## 1. Plain-Language Takeaway

1. **Starvation is eliminated in training (`0` dead copies; last-10M means `3.64`–`3.92` sampled joker moves/game, `0.20`–`0.28` final-window hand moves/game, and `0.26`–`0.37` greedy Tarots/game), lifting `V3_DEV` win rate by `+2.03 pp` over starved `v3_synergy_stack` (`34.07%` vs `32.03%`, paired `p = 0.0358`, though across-copy Welch `p = 0.554` is not established across 3 copies).**
2. **However, `v3_synergy_prior` failed its pre-registered greedy H1 and H2b targets (`34.07%` vs `39.90%` `ent100_200m` and `39.77%` `arm_t_200m`, paired `-5.83 pp` / `-5.70 pp`), and post-run audit replays clarify what happened:**
   - Greedy play almost never makes a confident joker move: **`0.01` decisions per game at `p >= 0.90`**, against about **`4.73`** in `ent100_200m` and **`4.66`** in `arm_t_200m`.
   - Sampling only the joker-move choice recovers **`+2.33 ± 0.73 pp`** on `V3_DEV` (`36.40%` vs `34.07%`), and sampling every action recovers **`+1.20 ± 0.59 pp`** on `2,048` fresh deals (uneven across copies: `+3.1 / -0.3 / +0.8 pp`), so greedy move suppression costs wins but explains less than half of the `5.83 pp` `V3_DEV` gap.
   - The constant two-sided Reverse-KL prior (`kappa = 0.04` constant through `200M`, target `pi_0 = 0.010`) is the **leading hypothesis** because its downward pull (`-0.04 * (p - 0.010)`, equal to `-0.0196` at `p = 0.50` and reaching `-0.036` near `p = 0.91`) grows with `p` and acts as a drag on confident moves. No ablation in this run isolates it from the other recipe differences (move anchoring, `--slot-center`, `substep_gamma = 1.0`, and `--hand-moves`).
   - Greedy joker moves averaged `0.680/g` (vs `5.380/g` in `ent100_200m` and `6.049/g` in `arm_t_200m`), leaving `on_best_order_share = 65.7%` (unchanged from `v3_synergy_stack`) and `237` blinds lost after rescue (vs `95` / `114`, accounting for roughly `40%` — about `2.1`–`2.5 pp` — of the `5.8 pp` gap when weighted by post-blind win probability).
   - **Important off-panel audit finding:** On `2,048` fresh deals per copy (independent of `V3_DEV`), the greedy gap to `ent100_200m` is **`-1.63 ± 0.69 pp`** and to `arm_t_200m` is **`-2.57 ± 0.71 pp`** (compared to `-5.83` / `-5.70 pp` on `V3_DEV`), because `ent100_200m` gained `+2.60 ± 0.80 pp` from greedy decoding on `V3_DEV` but lost `-0.60 ± 0.58 pp` on fresh deals. The pre-registered `V3_DEV` verdict stands and H2b still fails.
   - Meanwhile, **`--slot-center` cut `hand_lse_real` from `103` down to `45.6 / 43.2 / 46.0` at `100M` and `78.2 / 83.6 / 79.6` at `200M`**, though logit scale still grew past `20` and greedy held-Tarot use remained low (`0.002`–`0.021/g`; last-10M median held-Tarot probability `~1e-30`).
   - **Clean next test (outside this frozen run):** Replace the constant two-sided prior with a **one-sided floor prior** (active only when `p < pi_0`) or **anneal `kappa -> 0`** after early exploration, isolating that single change to test the hypothesis directly.

---

## 2. Pre-Registered Hypothesis & Gate Scorecard (`prereg.md`)

| Gate / Hypothesis | Pre-Registered Criterion | Measured (`200M` `V3_DEV` & TB) | Reconciled Verdict |
| --- | --- | --- | --- |
| **H1a (Greedy JM emergence)** | `joker_moves.moves_per_game >= 1.0` on `3/3` copies (`200M` `V3_DEV`) | `0.387` (`s1`), `0.728` (`s2`), `0.924` (`s3`); pooled `0.680` (`150M` `s1` reached `1.543`) | **FAIL** (`0/3` copies `>= 1.0` at `200M`) |
| **H1b (Tarot activity)** | `tarot_steps.uses_per_game >= 0.3` on `3/3` copies | `0.263` (`s1`), `0.358` (`s2`), `0.366` (`s3`); pooled `0.329` (`55` Death uses, `22` reorders) | **FAIL** (`2/3` copies `>= 0.3`; criterion required `3/3`) |
| **H1c (Non-starved exploration)** | `p_move_{shop,blind,hand}`, `p_hand_move >= 5e-4` and `hand_lse_real < 20` on `3/3` copies | Move probs `4.3e-3`–`4.4e-2` at `200M` (after early `p_hand_move` dips before `16.5M`/`51.6M`/`29.4M`); `hand_lse_real = 78.2 / 83.6 / 79.6` (`0/3` `< 20`) | **FAIL** (move probs alive at `200M`; `hand_lse_real < 20` failed `3/3`) |
| **H2a (Beat starved 3-way)** | Paired `V3_DEV` Δ > 0 (`p < 0.05`) vs `v3_synergy_stack` (`32.03%`) | **`+2.03 pp`** (`34.07%` vs `32.03%`, paired 95% CI `[+0.14, +3.93]`, `p = 0.0358`; across-copy Welch `p = 0.554`) | **PASS** (as pre-registered; across-copy gain not established) |
| **H2b (Match/beat standing records)** | Match/exceed `ent100_200m` (`39.90%`) & `arm_t_200m` (`39.77%`) | `-5.83 pp` vs `ent100` (`p = 3.18e-9`), `-5.70 pp` vs `arm_t` (`p = 1.08e-8`) | **FAIL** |
| **H3 (Zero loophole / stalling)** | Sub-step `< 10%`, cap hits `< 0.1/g`, `lost_blind_extra < 2.0`, `0` forced/trunc/dead/masked/ao1/overflow | **`200M` panel:** `lost_blind_extra = 0.437 / 0.814 / 0.919` (`3/3` `< 2.0`), cap hits `0.0007/g`, `0` forced/trunc/dead/masked/ao1/overflow. **`100M` panel:** `1` forced exit (`s1`, deal `1100887`). **Training:** last-10M mean sub-step share `7.5%`–`8.1%` (no 5M mean `> 8.8%`), but `33`–`41` individual logged points per copy (`~1.5%`, peak `14.0%`) exceeded `10%`, plus `1` dead end (`s3`, step `164.87M`) and `11`/`18`/`9` windows with forced exits | **`200M` panel PASS; `100M` panel & per-point training criteria NOT fully met** (disclosed below) |

---

## 3. Milestone Trajectory (`V3_DEV`, `3 × 1,000 = 3,000` Games Each)

### Pooled Summary Across Milestones

| Milestone | Greedy `V3_DEV` Win % | Wins / 3000 | Copy Mean ± SD | Mean Blinds | Greedy JM / Game | Greedy Tarot / Game | Death Uses / Reorders | Greedy HM / Game | On Best Order % | Blinds Lost After Rescue | Forced Exits | Truncations | Dead Ends | Masked | AO1 Firings |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `100M` | 24.20% | 726 | 24.20% ± 2.72% | 13.83 | 0.601 | 0.333 | 31 / 13 | 0.000 | 66.8% | 216 | 1 | 0 | 0 | 0 | 0 |
| `150M` | 30.83% | 925 | 30.83% ± 2.31% | 14.28 | 0.956 | 0.489 | 96 / 36 | 0.002 | 68.1% | 208 | 0 | 0 | 0 | 0 | 0 |
| `200M (final)` | **34.07%** | **1,022** | **34.07% ± 2.91%** | **14.48** | **0.680** | **0.329** | **55 / 22** | **0.000** | **65.7%** | **237** | **0** | **0** | **0** | **0** | **0** |

### Per-Copy `200M (final)` Breakdown (`V3_DEV` Greedy + Training Last-10M TB Means)

| Copy | Train Win % (Last-10M Mean) | Greedy `V3_DEV` Win % | Greedy Blinds | Train JM / Game (Last-10M) | Greedy JM / Game | Greedy Tarot / Game | Held Tarot / Game | Death Uses / Reorders | Train HM / Game (Final Window) | Greedy HM / Game | On Best Order % | Blinds Lost After Rescue | Ante 5 Shop $ | Ante 8 Shop $ | Skips / Game | Lost-Blind Extra Steps |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `v3_synergy_prior_s1` | 35.1% | 32.00% | 14.57 | 3.64 | 0.387 | 0.263 | 0.002 | 1 / 0 | 0.275 | 0.000 | 64.8% | 95 | $47 | $72 | 5.12 | **0.437** |
| `v3_synergy_prior_s2` | 36.9% | 32.80% | 14.26 | 3.92 | 0.728 | 0.358 | 0.021 | 11 / 7 | 0.215 | 0.000 | 64.6% | 74 | $46 | $68 | 5.59 | **0.814** |
| `v3_synergy_prior_s3` | 38.1% | **37.40%** | **14.62** | 3.75 | **0.924** | **0.366** | 0.002 | **43 / 15** | 0.200 | 0.000 | **67.9%** | **68** | **$49** | **$78** | 5.32 | **0.919** |
| **Pooled / Mean** | **36.7%** | **34.07%** | **14.48** | **3.77** | **0.680** | **0.329** | **0.008** | **55 / 22** | **0.230** | **0.000** | **65.7%** | **237** | **$47** | **$73** | **5.35** | **0.723** |

*(Note: The single final 200-episode TB windows were `31.0% / 33.5% / 40.5%` train win rate and `3.01 / 2.97 / 3.37` train JM/g; the last-10M means above are much lower-variance. Pre-registered `lost_blind_extra` is measured by `gate_hand_moves.py`: `end_step - entry_step - hands - discards` on lost blinds — all 3 copies pass `< 2.0` comfortably.)*

### Final `200M` Training Exploration Health (TensorBoard — Final Logged Point, Last-10M Sub-Step Mean Noted)

| Copy | Shop JM Prob | Blind JM Prob | Hand JM Prob | Hand HM Prob | Pack HM Prob | Shop JM SD | Hand JM SD | Hand LSE | Hand Sell Prob | Held Tarot Median (Last-10M) | Sub-Step Share (Final / Last-10M Mean) | Critic EV | Approx KL | Prior KL |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `v3_synergy_prior_s1` | 0.0400 | 0.0089 | 0.0233 | 0.0056 | 0.0073 | 1.14 | 1.24 | 78.15 | 2.2e-6 | ~1e-30 (last pt 0.240) | 6.12% / 7.5% | 0.775 | 0.0024 | 0.0143 |
| `v3_synergy_prior_s2` | 0.0173 | 0.0093 | 0.0260 | 0.0043 | 0.0068 | 0.67 | 1.05 | 83.65 | 2.8e-5 | ~1e-30 (last pt 0.248) | 6.05% / 8.1% | 0.758 | 0.0023 | 0.0130 |
| `v3_synergy_prior_s3` | 0.0242 | 0.0074 | 0.0442 | 0.0046 | 0.0030 | 0.97 | 1.85 | 79.62 | 2.6e-11 | ~1e-30 (last pt 9.4e-14) | 6.98% / 7.8% | 0.776 | 0.0020 | 0.0181 |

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

## 5. Failure-Mode Diagnosis, Auditor Probes & Disclosed Anomalies

1. **Reconciled diagnosis of the `-5.83 pp` `V3_DEV` gap (audited by Claude Opus 5.6, `notes/decisions/advisor/v3_synergy_prior_postrun_audit_opus56.md`):**
   - Antes 1–4 and shop economy (`$47/$73` vs `$48/$74`) are virtually identical across all recipes; the gap opens in **Antes 5–8** (`-1.5 pp` at A5, `-3.8 pp` at A6, `-6.4 pp` at A7, `-5.8 pp` at A8).
   - Greedy play almost never makes a confident joker move: **`0.01` decisions per game at `p >= 0.90`**, against **`4.73`** in `ent100_200m` and **`4.66`** in `arm_t_200m`. Sampling only the joker-move choice recovers **`+2.33 ± 0.73 pp`** on `V3_DEV` (sampling every action recovers **`+1.20 ± 0.59 pp`** on `2,048` fresh deals), so this costs wins but explains less than half of the `5.83 pp` gap.
   - Blinds lost after rescue (`237` vs `95` / `114`) explain roughly **40%** (`~2.1`–`2.5 pp`) of the `5.8 pp` gap when weighted by post-blind win probability.
   - The constant two-sided Reverse-KL prior (`-0.04 * (p - 0.010)`, equal to `-0.0196` at `p = 0.50` and `-0.036` near `p = 0.91`) is the **leading hypothesis** because its downward pull grows with `p`, though no ablation in this run isolates it from move anchoring, `--slot-center`, `substep_gamma = 1.0`, and `--hand-moves`.
   - **Fresh-deal auditor probe (`2,048` deals/copy, independent of `V3_DEV` and `V3_CONF`):** Greedy `v3_synergy_prior` trails `ent100_200m` by `-1.63 ± 0.69 pp` and `arm_t_200m` by `-2.57 ± 0.71 pp` (vs `-5.83` / `-5.70 pp` on `V3_DEV`), partly because `ent100_200m` gained `+2.60 ± 0.80 pp` from greedy decoding on `V3_DEV` but lost `-0.60 ± 0.58 pp` on fresh deals.
   - **H2a caveat:** Across copies the `+2.03 pp` gain over `v3_synergy_stack` is not established (Welch `p = 0.554`), and best-order share (`65.7%` in both) barely changed.
   - **Direct follow-up test:** A **one-sided floor prior** (zero gradient when `p >= pi_0`) or **annealing `kappa -> 0`** tested as a single-variable ablation from this recipe.
2. **Anomalies & record-keeping gaps disclosed (audited 27 Dec 2026):**
   - **`100M` milestone panel forced exit & `.VALID` gate exception:** `v3_synergy_prior_s1` had `1` forced exit out of `3,000` games (`deal 1100887`, `shop_visit_cap=30`). `v3_synergy_prior_100m_dev.VALID` was written despite the pre-registration requiring `0` forced exits; disclosed here as a gate exception (no files deleted without owner approval). `150M` and `200M` had `0` forced exits across all `6,000` games.
   - **Empty `.VALID` markers:** All three `.VALID` marker files were created empty and standalone gate outputs were not saved alongside them; the post-run audit independently re-verified provenance, hashes, deal lists, AO=0, and integrity from raw `.json.gz` files.
   - **Training anomalies:** Training had `1` dead end (`s3`, step `164,869,382`, pack opening, Ante 7), `11 / 18 / 9` logged windows with forced exits across `s1 / s2 / s3`, `33`–`41` individual logged points (`~1.5%`, peak `14.0%`, though no 5M mean exceeded `8.8%`) above the `10%` sub-step threshold, and early `p_hand_move < 5e-4` dips before steps `16.5M / 51.6M / 29.4M`.
   - **Disk usage (`17 GB` intermediate checkpoints):** `200` per-million checkpoints per copy were retained on disk (`17 GB` total in `jobs/v3_synergy_prior/run/runs/`, because `--keep-ckpt 2` retains every 1M milestone by design). Cleanup awaits owner path-list approval.
3. **Artifacts & Validation Pins:**
   - Post-run raw-artifact audit: `notes/decisions/advisor/v3_synergy_prior_postrun_audit_opus56.md` (Claude Opus 5.6, `NEEDS_RECONCILIATION` — reconciled in this version)
   - `200M`: `/Users/garfield007/personal_projects/balatro_rl/jobs/v3_synergy_prior/eval/v3_synergy_prior_200m_dev` (`.VALID`, `panel_valid.py` PASS, `ao_check.py` PASS, finalized `.gz`)
   - `150M`: `/Users/garfield007/personal_projects/balatro_rl/jobs/v3_synergy_prior/eval/v3_synergy_prior_150m_dev` (`.VALID`, ledger/identity/integrity PASS, `ao_check.py` PASS, finalized `.gz`)
   - `100M`: `/Users/garfield007/personal_projects/balatro_rl/jobs/v3_synergy_prior/eval/v3_synergy_prior_100m_dev` (`.VALID` gate exception noted above, `ao_check.py` PASS, finalized `.gz`, `1` forced exit)
   - `launch_log.tsv`: `/Users/garfield007/personal_projects/balatro_rl/jobs/v3_synergy_prior/logs/launch_log.tsv`
