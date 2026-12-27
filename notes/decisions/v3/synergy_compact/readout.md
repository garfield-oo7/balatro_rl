# Campaign Readout: `v3_synergy_compact` (`3 × 200M` Compact 3-Way Pure-RL Stack + One-Sided Floor Move Prior)

**Date:** 27–28 Dec 2026
**Branch / Commit:** `v3-synergy-compact` (training staged at `56ba957dea8fba2de8b5c221c1cb214c14f9d866`, `scripts_dirty = False`; reconciled after fresh read-only raw-artifact audit by [Claude Opus 5.6](../advisor/v3_synergy_compact_postrun_audit_opus56.md); owner-approved `.VALID` amendment & `V3_CONF_1` confirmatory panel added 28 Dec 2026)
**Engine / Precision:** `jackdaw 1.3.0`, pinned `_native.abi3.so` SHA-256 `e1001479297e28a14b0738d09daafc873ae4138e670d75cf0c21e004b5a91592`, Metal 4 NA (`BALATRO_METAL_NA=1`), exact FP32 SiLU & Tanh in training (`BALATRO_METAL_FAST_SILU=0`, `BALATRO_AMX_FAST_SILU=0`, `BALATRO_METAL_FAST_TANH=0`, `BALATRO_AMX_FAST_TANH=0`; note `v3_eval.json` does not record `BALATRO_AMX_FAST_SILU`, which was passed as `0` on the evaluation command line)
**Confirmatory Isolation:** Owner approved scoring **`V3_CONF_1`** (`1200000–1200999`) for `200M` `final.zip` on 28 Dec 2026 (results in §10 below). **`V3_CONF_2` (`1300000–1300999`) remains strictly untouched.**

---

### Plain-Language Takeaway

Stacking the compact actor (`--compact-actor`, stripping `11,520` unused menu input features from the actor trunk, cutting total model parameters from `2,204,206` to `727,006`, and adding positional `8×8` held-joker embeddings) with the one-sided floor Reverse-KL move prior (`--move-prior-mode floor`, `kappa = 0.04`, `jm_prior = 0.01`, `hm_prior = 0.005`) and `--jm-substep-gamma 0.997` achieves a **new highest pooled `V3_DEV` win rate for pure RL with all three Balatro mechanics active together**:

- **`44.80%` pooled `V3_DEV` win rate at `200M`** (`1,344 / 3,000` games, Wilson 95% CI `[43.03%, 46.59%]`, copy SD `2.87 pp`), with **every single copy** (`s1 = 48.10%`, `s2 = 42.90%`, `s3 = 43.40%`) above the best individual copy of both standing single-mechanic records (`ent100_200m` max `41.50%`, `arm_t_200m` max `40.70%`). Out-of-sample scoring on fresh `V3_CONF_1` deals (§10) confirmed `44.53%` (`-0.27 pp` vs `V3_DEV`), ruling out `V3_DEV` selection optimism.
- **Beats all four `200M` baselines on paired `V3_DEV` deals:** **`+4.90 pp`** vs `ent100_200m` (`39.90%`, paired `t(999)` `p = 1.03e-6`; Welch `p = 0.0941`), **`+5.03 pp`** vs `arm_t_200m` (`39.77%`, paired `p = 7.46e-7`; Welch `p = 0.0834`), **`+10.73 pp`** vs `v3_synergy_prior` (`34.07%`, paired `t(999)` `p = 2.47e-23`; Welch `p = 0.0105`), and **`+12.77 pp`** vs `v3_synergy_stack` (`32.03%`, paired `t(999)` `p = 2.19e-30`; Welch `p = 0.0204`). Across training seeds (`n = 3` copies per arm), the gain over `v3_synergy_prior` and `v3_synergy_stack` is statistically significant (`p <= 0.02`), whereas the gain over `ent100_200m` and `arm_t_200m` is **not yet established across training seeds** (both Welch 95% CIs cross zero).
- **Matched the old `200M` record at `150M` (`40.27%`, `+0.37 pp`, paired `p = 0.71`)** and gained another **`+4.53 pp`** from `150M` to `200M` (smaller than `ent100_200m`'s `+6.03 pp` and `arm_t_200m`'s `+6.83 pp` over the same interval; Welch `p = 0.19` for `200M` vs `150M` within `v3_synergy_compact`).
- **Resolved the `v3_synergy_prior` greedy-suppression bottleneck:** Confident greedy joker moves (`p >= 0.90`) rose from about `0.01/g` (`0.0117/g` on the same 200 deals in `v3_synergy_prior`, `7` events in `600` games) to **`2.54/g`** on the frozen `200`-deal probe (`s1 = 2.645`, `s2 = 2.505`, `s3 = 2.460`), lifting best-order share from `65.7%` to **`76.4%`** (matching `arm_t_200m`'s `76.6%` and ahead of `ent100_200m`'s `75.1%`) with the fewest rescued blinds lost (`94` vs `95` in `ent100_200m` and `237` in `v3_synergy_prior`) and nearly half the joker-move volume of `ent100_200m` (`2.93/g` vs `5.38/g`).
- **Three honest caveats & governance items (disclosed in full below):**
  1. **H3 fails at all three milestones (`100M`, `150M`, `200M`):** On the strict pre-registered H3 `lost_blind_extra < 2.0` bar on `3/3` copies, `s3` measured `2.0167` (`100M`), `3.1916` (`150M`), and `2.4134` (`200M`) while `s1` and `s2` stayed below `2.0`. In addition, `100M` had `1` forced exit (`s2`, deal `1100976`, shop-visit cap hit once in a high-cash winning game; no `.VALID` file written).
  2. **`.VALID` integrity amendment (owner-approved, 28 Dec 2026):** `150M`, `200M` (`V3_DEV`), and `200M` (`V3_CONF_1`) passed every integrity counter (`0` forced exits, `0` truncations, `0` dead ends, `0` overflows, `0` AO1 firings, exact SHA-256 disk/ledger pins). Per the dated amendment in [prereg.md](prereg.md), `.VALID` certifies panel-integrity gates only (`scripts/panel_valid.py` runs on `200M` `V3_DEV` `final.zip` and is skipped on `150M` and `V3_CONF_1`), while H3 stays strictly marked **FAIL** because `s3` exceeds the all-3-copies `lost_blind_extra < 2.0` bar.
  3. **Post-freeze gate-script parser fix:** After training finished, `check_panel_and_probe.py` was patched to match `results.json.gz`'s per-copy list schema (`r["game_end"]` and `r["mech"]`) and later extended with `--block V3_CONF_1`. No thresholds or scoring logic changed.
- **Confirmed out-of-sample on `V3_CONF_1` (`1200000–1200999`, `3 × 1,000` fresh deals, §10):** **`44.53%`** pooled (`s1 = 47.00%`, `s2 = 41.90%`, `s3 = 44.70%`, copy SD `2.55 pp`, `-0.27 pp` vs `V3_DEV`). Beats every archived `V3_CONF_1` baseline by **`+6.37` to `+6.57 pp`** on paired deals (`p < 2.1e-9`) with nominally significant uncorrected Welch tests at `n = 3` copies (`+6.43 pp` vs `ent100_200m` `p = 0.0332`, `+6.57 pp` vs `arm_t_200m` `p = 0.0351`, `+6.37 pp` vs `fork50m_200m` `p = 0.0289`; Holm-adjusted `~0.087`, same 3 trained copies as `V3_DEV`).

---

## 1. Pre-Registered Hypotheses Verdict

| Hypothesis | Pre-Registered Bar | Measured Result (`200M`) | Verdict |
|---|---|---|---|
| H1a (Greedy Joker Moves & `p >= 0.90` Confidence) | `moves_per_game >= 1.0` AND frozen `200`-deal `p >= 0.90` `>= 0.50/g` on 3/3 copies | `2.948`, `2.659`, `3.195` moves/g; `2.645`, `2.505`, `2.460` `p >= 0.90`/g (mean `2.537/g`) | **PASS** |
| H1b (Tarot Activity) | `tarot_steps.uses_per_game >= 0.30` on 3/3 copies | `0.437`, `0.529`, `0.374` uses/g (pooled `0.447/g`; `40` Death uses, `20` reorders) | **PASS** |
| H1c (Non-Starved Exploration) | Last-10M TB `p_move_shop`, `p_move_blind`, `p_joker_move_hand`, `p_hand_move` all `>= 5e-4` on 3/3 copies | Min across all 12 copy × metric pairs is `2.10e-3` (`4.2×` above floor) | **PASS** |
| H2a (Beat Prior 3-Way Stacks) | Pooled `V3_DEV` win rate > `v3_synergy_prior` (`34.07%`) & `v3_synergy_stack` (`32.03%`), paired `p < 0.05` | `+10.73 pp` (`p = 2.47e-23`, Welch `p = 0.0105`); `+12.77 pp` (`p = 2.19e-30`, Welch `p = 0.0204`) | **PASS** |
| H2b (Beat Standing Single-Mechanic Records) | Pooled `V3_DEV` win rate > `ent100_200m` (`39.90%`) & `arm_t_200m` (`39.77%`), paired `p < 0.05` (Welch reported alongside) | `+4.90 pp` (`p = 1.03e-6`, Welch `p = 0.0941`); `+5.03 pp` (`p = 7.46e-7`, Welch `p = 0.0834`). Not established across training seeds (`n = 3`) | **PASS (primary paired test)** |
| H3-Eval (Integrity Counters & Cap Hits) | `0` forced exits, truncations, dead ends, masked taken, AO1 firings, move-family ref overflows, selfcheck mismatches; cap hits `< 0.1/g` | `200M` & `150M` (`V3_DEV`) and `200M` (`V3_CONF_1`): `0` on every integrity counter (owner-approved integrity-only `.VALID`). `100M`: `1` forced exit (`s2` deal `1100976`, `INVALID`, no `.VALID`) | **PASS (`150M`/`200M`); FAIL (`100M`)** |
| H3-Eval (All-3-Copies `lost_blind_extra < 2.0`) | Per-copy mean extra steps on lost blinds `< 2.0` on all 3 copies | Fails the all-3-copies bar at all 3 milestones because `s3` exceeds `2.0`: `200M` (`0.4027`, `1.1524`, `2.4134`), `150M` (`0.3557`, `0.7145`, `3.1916`), `100M` (`0.7020`, `0.9615`, `2.0167`) | **FAIL (2/3 pass; `s3` fails)** |
| H3-Train (Sub-step Share, Cap Hits, Overflows) | 5M rolling max sub-step share `< 25%`, cap hits `< 0.1/g`, `0` ref overflows on 3/3 copies | Fixed 5M-bin max `10.42%`, `11.54%`, `15.70%` (true rolling 5M max `11.02%`, `12.83%`, `15.73%`); max cap hits `0.00142/g`; `0` overflows | **PASS** |

---

## 2. Per-Copy `200M (Final)` `V3_DEV` Results (`3 × 1,000 = 3,000` Games)

| Copy | Train Win % (Last 10M) | `V3_DEV` Win % | Wilson 95% CI | Mean Blinds | Joker Moves / Game | Tarot Uses / Game | Hand Moves / Game | Best-Order Share | Rescued Blinds Lost | Lost Blind Extra | Median Shop $ (Ante 5) | Median Shop $ (Ante 8) | Forced Exits |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `v3_synergy_compact_s1` | 44.80% | 48.10% | [45.02%, 51.20%] | 15.061 | 2.948 | 0.437 | 0.000 | 78.7% | 23 | 0.4027 | $55 | $84 | 0 |
| `v3_synergy_compact_s2` | 43.43% | 42.90% | [39.87%, 45.99%] | 14.241 | 2.659 | 0.529 | 0.000 | 76.4% | 34 | 1.1524 | $46 | $72 | 0 |
| `v3_synergy_compact_s3` | 42.82% | 43.40% | [40.36%, 46.49%] | 14.625 | 3.195 | 0.374 | 0.000 | 74.0% | 37 | 2.4134 | $47 | $75 | 0 |
| **Pooled / Mean** | **43.68%** | **44.80%** | **[43.03%, 46.59%]** | **14.642** | **2.934** | **0.447** | **0.000** | **76.4%** | **94** | **1.3228** | **$50** | **$77** | **0** |

*Across-copy win-rate SD: `2.87 pp`. Deals won by at least one copy: `695 / 1,000` (`69.5%`). Deals won by all three copies: `212 / 1,000` (`21.2%`). Zero truncations, dead ends, masked actions, AO1 firings, cap hits, ref overflows, or self-check mismatches on all 3 copies.*

---

## 3. Paired Deal-Level & Across-Copy Welch Comparisons (`200M`, `V3_DEV`, `n = 1,000` Paired Deals)

| Baseline Recipe | Baseline `V3_DEV` Win % | Baseline Copy SD | Delta (`v3_synergy_compact` minus Baseline) | Paired Deal-Level 95% CI | Paired Two-Sided p-Value (`t(999)`) | Across-Copy Welch 95% CI | Welch df | Welch Two-Sided p-Value |
|---|---|---|---|---|---|---|---|---|
| `ent100_200m` (standing JM record) | 39.90% | 2.60 pp | **+4.90 pp** | [+2.94, +6.86] pp | 1.03e-6 | [-1.33, +11.13] pp | 3.96 | 0.0941 |
| `arm_t_200m` (JM + Tarot) | 39.77% | 0.83 pp | **+5.03 pp** | [+3.05, +7.02] pp | 7.46e-7 | [-1.46, +11.52] pp | 2.33 | 0.0834 |
| `v3_synergy_prior` (3-way + two-sided prior) | 34.07% | 2.91 pp | **+10.73 pp** | [+8.67, +12.80] pp | 2.47e-23 | [+4.18, +17.29] pp | 4.00 | 0.0105 |
| `v3_synergy_stack` (3-way, starved) | 32.03% | 4.52 pp | **+12.77 pp** | [+10.65, +14.88] pp | 2.19e-30 | [+3.53, +22.01] pp | 3.38 | 0.0204 |
| `ent100_300m` (separate 300M JM run) | 38.10% | 1.13 pp | **+6.70 pp** | [+4.67, +8.73] pp | 1.36e-10 | [+0.52, +12.88] pp | 2.60 | 0.0417 |

*Interpretation note on across-seed certainty: With `n = 3` training copies per arm (`df = 2.33–3.96`), `s1` (`48.10%`) raising the within-arm SD to `2.87 pp` widens the Student-t multiplier (`t_0.975 = 3.76` at `df = 2.33`). Every individual copy of `v3_synergy_compact` (`42.90%`, `43.40%`, `48.10%`) sits strictly above every individual copy of `ent100_200m` (`36.90%`, `41.30%`, `41.50%`) and `arm_t_200m` (`39.10%`, `39.50%`, `40.70%`), with zero range overlap, but the advantage over those two records is not statistically significant across training seeds at `n = 3`. Cross-build deal parity was audited directly (`0` Ante 1 boss mismatches across `999` deals and `0` Ante 1 skip-tag mismatches across `580–635` deals vs older native builds).*

---

## 4. Milestone Trajectory (`100M`, `150M`, `200M` `V3_DEV`)

| Recipe | 100M Pooled Win % | 100M Copy SD | 150M Pooled Win % | 150M Copy SD | 200M Pooled Win % | 200M Copy SD | Gain 150M to 200M |
|---|---|---|---|---|---|---|---|
| **`v3_synergy_compact`** | **36.73%** *(INVALID: 1 FE; H3 FAIL)* | 2.42 pp | **40.27%** *(integrity-only `.VALID`; H3 FAIL)* | 4.01 pp | **44.80%** *(integrity-only `.VALID`; H3 FAIL)* | 2.87 pp | **+4.53 pp** |
| `ent100_200m` | 25.43% | 0.64 pp | 33.87% | 2.54 pp | 39.90% | 2.60 pp | +6.03 pp |
| `arm_t_200m` | 26.57% | 2.72 pp | 32.93% | 3.10 pp | 39.77% | 0.83 pp | +6.83 pp |
| `v3_synergy_prior` | 24.20% *(1 FE, deal 1100887)* | 2.72 pp | 30.83% | 2.31 pp | 34.07% | 2.91 pp | +3.23 pp |
| `v3_synergy_stack` | 22.07% *(1 FE, deal 1100583)* | 0.68 pp | 26.67% | 2.90 pp | 32.03% | 4.52 pp | +5.37 pp |

Per-copy milestone progression for `v3_synergy_compact`:

| Copy | 100M Win % | 100M Lost Blind Extra | 100M Forced Exits | 150M Win % | 150M Lost Blind Extra | 150M Forced Exits | 200M Win % | 200M Lost Blind Extra | 200M Forced Exits |
|---|---|---|---|---|---|---|---|---|---|
| `v3_synergy_compact_s1` | 38.60% | 0.7020 | 0 | 44.90% | 0.3557 | 0 | 48.10% | 0.4027 | 0 |
| `v3_synergy_compact_s2` | 37.60% | 0.9615 | 1 *(deal 1100976)* | 38.00% | 0.7145 | 0 | 42.90% | 1.1524 | 0 |
| `v3_synergy_compact_s3` | 34.00% | 2.0167 | 0 | 37.90% | 3.1916 | 0 | 43.40% | 2.4134 | 0 |

---

## 5. Frozen `200`-Deal `p >= 0.90` Confidence Probe (`V3_DEV` `1100000–1100199`, Exact FP32 PyTorch)

| Copy | Deals Probed | `p in [0.25, 0.50)` / Game | `p in [0.50, 0.75)` / Game | `p in [0.75, 0.90)` / Game | Confident `p >= 0.90` / Game | Greedy JM Entries / Game | H1a Bar (`>= 0.50/g`) |
|---|---|---|---|---|---|---|---|
| `v3_synergy_compact_s1` | 200 | 0.350 | 0.260 | 0.195 | **2.645** | 3.115 | PASS |
| `v3_synergy_compact_s2` | 200 | 0.230 | 0.205 | 0.165 | **2.505** | 2.880 | PASS |
| `v3_synergy_compact_s3` | 200 | 0.410 | 0.270 | 0.220 | **2.460** | 2.995 | PASS |
| **Mean** | **200** | **0.330** | **0.245** | **0.193** | **2.537** | **2.997** | **PASS (3/3)** |

*On the same 200 deals, `v3_synergy_prior` (`200M`) scored `0.0117` confident `p >= 0.90` joker moves per game (`7` events in `600` games). Under the full `v3_synergy_compact` recipe (`--move-prior-mode floor`, `--compact-actor`, `--jm-substep-gamma 0.997`, exact-FP32 tanh), confident `p >= 0.90` joker-move entries rose from about `0.01/g` to `2.54/g`.*

---

## 6. Ante 1–8 Boss Survival & Mechanics Comparison (`200M` Pooled `V3_DEV`)

### Ante Boss Survival Curve

| Recipe | Ante 1 | Ante 2 | Ante 3 | Ante 4 | Ante 5 | Ante 6 | Ante 7 | Ante 8 (Win) |
|---|---|---|---|---|---|---|---|---|
| **`v3_synergy_compact`** | **98.27%** | **96.30%** | **95.33%** | **93.37%** | **86.70%** | **78.03%** | **64.30%** | **44.80%** |
| `ent100_200m` | 97.80% | 95.90% | 95.00% | 92.07% | 84.23% | 74.07% | 60.00% | 39.90% |
| `arm_t_200m` | 97.80% | 96.47% | 95.30% | 92.30% | 85.10% | 74.07% | 59.63% | 39.77% |
| `v3_synergy_prior` | 98.23% | 96.27% | 94.73% | 91.30% | 82.73% | 70.27% | 53.60% | 34.07% |
| `v3_synergy_stack` | 97.97% | 96.27% | 95.13% | 91.30% | 82.23% | 68.00% | 49.83% | 32.03% |

### Mechanics, Joker Ordering & Economy

| Recipe | Mean Blinds | Joker Moves / Game | Tarot Uses / Game | Hand Moves / Game | Best-Order Share | Rescued Blinds Lost | Skips / Game | Median Shop $ (Ante 5) | Median Shop $ (Ante 8) |
|---|---|---|---|---|---|---|---|---|---|
| **`v3_synergy_compact`** | 14.642 | 2.934 | **0.447** | 0.000 | 76.4% | **94** | 6.08 | **$50** | **$77** |
| `ent100_200m` | 14.570 | 5.380 | — | — | 75.1% | 95 | 5.69 | $48 | $74 |
| `arm_t_200m` | 14.644 | 6.049 | 0.258 | — | **76.6%** | 114 | 5.66 | $48 | $74 |
| `v3_synergy_prior` | 14.483 | 0.680 | 0.329 | 0.000 | 65.7% | 237 | 5.35 | $47 | $73 |
| `v3_synergy_stack` | **14.678** | 0.003 | 0.322 | 0.011 | 65.7% | 243 | 4.94 | $48 | $71 |

### Diagnostic Note on `s3` `lost_blind_extra = 2.4134`

Across `s3`'s `566` lost blinds at `200M`: `330` had `0` extra steps (`p50 = 0`), and `223 / 236` (`94.5%`) of the remaining non-zero lost blinds were exact multiples of `3` (`3`: 112, `6`: 55, `9`: 25, `12`: 16, `15`: 8, `18`: 7; `max = 18` = 6 joker moves), with `0` cap hits, `0` undos, and `0` forced exits. Each joker move consumes 3 sub-steps (`MoveJoker` + source slot + destination slot), so `2.4134` corresponds to `~0.80` joker moves per lost blind. Relative to the four `200M` baselines, `s3` is genuinely high: while `ent100_200m s1` was higher (`4.7231`, `max = 51`), all 11 other copies across the four `200M` baselines stayed at or below `0.92` (`s1` and `s2` of `v3_synergy_compact` were `0.4027` and `1.1524`). While the multiples-of-3 distribution and zero cap hits suggest bounded joker reordering rather than cap-hitting stalling, that remains an interpretation rather than a proof, and `s3` fails the pre-registered `< 2.0` bar at all three milestones (`100M`, `150M`, `200M`).

---

## 7. Training Health & Exploration Telemetry (Last 10M & Full-Run Bounds)

| Metric | `v3_synergy_compact_s1` | `v3_synergy_compact_s2` | `v3_synergy_compact_s3` | Gate / Target |
|---|---|---|---|---|
| Last-10M `Train Win %` (`balatro/win_rate`) | 44.80% | 43.43% | 42.82% | Diagnostic |
| Last-10M `diag/p_move_shop` | 0.03797 | 0.00713 | 0.00533 | `>= 5e-4` (PASS) |
| Last-10M `diag/p_move_blind` | 0.05282 | 0.11098 | 0.07107 | `>= 5e-4` (PASS) |
| Last-10M `diag/p_joker_move_hand` | 0.01321 | 0.02522 | 0.06046 | `>= 5e-4` (PASS) |
| Last-10M `diag/p_hand_move` | 0.00247 | 0.00224 | 0.00210 | `>= 5e-4` (PASS) |
| Last-10M `diag/jm_p90_frac` | 2.23% | 2.67% | 2.88% | Diagnostic |
| Last-10M `diag/hand_lse_real` | 54.37 | 54.56 | 57.83 | Diagnostic |
| Last-10M `diag/p_held_tarot_hand` mean (common 10M window) | 0.0915 | 0.0375 | 0.0478 | Diagnostic |
| Last-10M `diag/p_held_tarot_hand` median (common 10M window) | 6.3e-19 | 3.3e-16 | 6.9e-11 | Diagnostic |
| Last-10M `move/moves` (sampled) | 3.353 | 3.867 | 4.187 | Diagnostic |
| Last-10M `hand_move/moves` (sampled) | 0.116 | 0.108 | 0.102 | Diagnostic |
| Last-10M `tarot/uses` (sampled) | 0.496 | 0.451 | 0.422 | Diagnostic |
| Last-10M `train/explained_variance` | 0.760 | 0.771 | 0.777 | Diagnostic |
| Last-10M `train/approx_kl` | 0.00262 | 0.00273 | 0.00321 | Diagnostic |
| Last-10M `train/entropy_loss` | -0.226 | -0.213 | -0.188 | Diagnostic |
| Last-10M combined sub-step share | 6.97% | 7.81% | 8.56% | `< 25%` (PASS) |
| Fixed 5M-bin max combined sub-step share | 10.42% | 11.54% | 15.70% | `< 25%` (PASS) |
| True rolling 5M max combined sub-step share | 11.02% | 12.83% | 15.73% | `< 25%` (PASS) |
| Fixed 5M bins above `10%` (secondary telemetry, out of 40) | 2 | 8 | 19 | Secondary |
| Fixed 5M bins above `25%` / `50%` | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (PASS) |
| Fixed 5M-bin max combined cap hits / game | 0.00142 | 0.00117 | 0.00063 | `< 0.1/g` (PASS) |
| Training ref overflows (all 4 counters) | 0 | 0 | 0 | `0` (PASS) |
| Training `balatro/truncations` | 0 | 0 | 0 | `0` (PASS) |
| Training `balatro/dead_ends` (cumulative across ~1.63M deals started) | 4 | 0 | 3 | Disclosed |
| Training `run/forced_exits` non-zero windows (max rate) | 30 (0.005) | 33 (0.005) | 37 (0.010) | Disclosed |

*Disclosed dead-end TensorBoard log steps (logged ~`0.03–0.06M` steps after the underlying episode): `s1` at `21.3M`, `127.3M`, `137.3M`, `192.1M` (`4` across `1,626,639` deals started); `s2` none (`0` across `1,634,595` deals started); `s3` at `83.1M`, `99.2M`, `184.7M` (`3` across `1,636,315` deals started). Zero dead ends occurred across all `9,000` evaluation games (`100M`, `150M`, `200M`).*

---

## 8. Runtime, Hardware, Disk Budget & Provenance

| Resource | Measured Value |
|---|---|
| Host Machine | MacBook Pro (Darwin arm64, 15 physical cores, 24.0 GB RAM) |
| Power at Launch & Finish | AC Power throughout (`90%`, "AC attached; not charging" at launch -> `82%` charging at finish) |
| Free Disk at Launch / Finish | `186 GiB` logged at launch (`192 GiB` observed at finish, not persisted in `launch_log.tsv`) |
| Wall-Clock Training Time (`3 × 200M` parallel) | `143.5 min` (`s1`), `143.6 min` (`s2`), `145.5 min` (`s3`) -> **`2h 25m 31s` total** |
| Per-Copy / Aggregate Throughput | `23,224` (`s1`), `23,207` (`s2`), `22,912` (`s3`) -> **`69,343` steps/s combined** |
| `runs/` Disk Footprint (`--keep-ckpt 2 --keep-ckpt-every 50M --keep-ckpt-at 100M 150M`) | **`628 MiB`** (`642,428 KiB`; `< 1.5 GB` budget, vs `17 GB` in `v3_synergy_prior`) |
| Finalized `V3_DEV` Panels Disk Footprint (`100M`, `150M`, `200M` `.json.gz`) | **`76 MiB`** total (`25.6 MiB`, `25.1 MiB`, `25.3 MiB`) |
| `V3_CONF_1` & `V3_CONF_2` Status | `V3_CONF_1` scored 28 Dec 2026 (owner-approved, §10; ran on Battery Power `71%`, `200 GiB` free, logged in `launch_log.tsv`); **`V3_CONF_2` strictly untouched** |

### Model & Module SHA-256 Pins (`200M` `final.zip`, Verified Against `artifacts.jsonl`)

| Artifact | SHA-256 | Disk Match | Ledger Match |
|---|---|---|---|
| `_native.abi3.so` (`jackdaw 1.3.0`) | `e1001479297e28a14b0738d09daafc873ae4138e670d75cf0c21e004b5a91592` | True | — |
| `v3_synergy_compact_s1/final.zip` | `909823578d031efb2b94e76c1000bfd352f4151966a5b8dc0dc79678e1ad2ab4` | True | True |
| `v3_synergy_compact_s2/final.zip` | `9b2c0d73c5cdcd6205534df6068520bc32c53d454470fda562862f03ec176f88` | True | True |
| `v3_synergy_compact_s3/final.zip` | `12c99da491a98912e1b085d51d879e6cf6599a549e5577a5028e794abed80cd9` | True | True |

---

## 9. Failure Analysis & Next Paths Toward `50%+`

1. **Out-of-sample `V3_CONF_1` confirmation completed (§10):** `v3_synergy_compact` held `44.53%` on `V3_CONF_1` (`-0.27 pp` vs `V3_DEV`), outperforming `ent100_200m` (`38.10%`), `arm_t_200m` (`37.97%`), and `fork50m_200m` (`38.17%`) by `+6.37` to `+6.57 pp` on fresh deals.
2. **Next campaign — `3 × 300M` (`v3_synergy_compact_300m`, owner-approved on a new thread):** `v3_synergy_compact` gained `+4.53 pp` from `150M` (`40.27%`) to `200M` (`44.80%`), with low `approx_kl` (`0.0026–0.0032`) and healthy entropy (`-0.188` to `-0.226`). For comparison, the separate `ent100_300m` run rose across its own checkpoints (`32.70%` at `200M` -> `37.07%` at `250M` -> `38.10%` at `300M`), ending `1.80 pp` below the separate `ent100_200m` run (`39.90%`, paired `p = 0.058`, Welch `p = 0.36`). Because `v3_synergy_compact` starts `~5–6.5 pp` higher at `200M` with a `3×` smaller parameter count (`727k` vs `2.20M`) and confirmed out-of-sample on `V3_CONF_1`, a fresh `3 × 300M` run (with `--schedule-steps 300000000`) is the next experiment to test crossing `50%` on Red Deck White Stake (and provides fresh training seeds).
3. **Late-game Ante 7–8 conversion is the main loss funnel:** `93.4%` beat Ante 4, `86.7%` beat Ante 5, `78.0%` beat Ante 6, `64.3%` beat Ante 7, and `44.8%` beat Ante 8 (`19.5 pp` drop in Ante 8 alone, despite `$77` median Ante 8 shop cash).
4. **Held Tarot & `MoveCard` remain under-used at greedy eval:** Pack Tarot use is healthy (`0.422/g`), but held-consumable Tarot use is still low (`0.024/g`; common-window `diag/p_held_tarot_hand` medians `6.3e-19`, `3.3e-16`, `6.9e-11`), and greedy `MoveCard` stays `0.000/g` (sampled `0.109/g`, kept non-starved at `p_hand_move ~ 0.0023`).
5. **Tightening `s3`'s lost-blind joker moves (`lost_blind_extra = 2.41` vs `s1 = 0.40`):** `s1` reached `48.10%` with `78.7%` best-order share, only `23` rescued blinds lost, `$55/$84` Ante 5/8 shop cash, and `lost_blind_extra = 0.4027`. Slightly stronger sub-step discounting (e.g., `--jm-substep-gamma 0.995`) or more seeds (`n = 5`) could reduce both copy spread and `s3`-style lost-blind reordering.

---

## 10. Out-of-Sample Confirmation: `V3_CONF_1` (`1200000–1200999`, `3 × 1,000 = 3,000` Fresh Deals, 28 Dec 2026)

*Scored after explicit owner approval using the exact `200M` `final.zip` models (`--block V3_CONF_1 --fast-amx`, `BALATRO_AMX_FAST_SILU=0`, `ao_check = PASS`, integrity `.VALID` written; `scripts/panel_valid.py` is hard-coded to `V3_DEV` so it was skipped by `check_panel_and_probe.py`, and both independent Opus 5.6 audits ran its checks in-memory on `V3_CONF_1` with zero issues; **`V3_CONF_2` remains strictly untouched**). Comparisons below are descriptive (`prereg.md` froze no `V3_CONF_1` pass bar, and `fork50m_200m` is an additional archived `V3_CONF_1` reference).*

### Per-Copy `V3_CONF_1` Results

| Copy | `V3_CONF_1` Win % | Wilson 95% CI | Mean Blinds | Joker Moves / Game | Tarot Uses / Game | Hand Moves / Game | Best-Order Share | Rescued Blinds Lost | Lost Blind Extra | Median Shop $ (Ante 5) | Median Shop $ (Ante 8) | Forced Exits | JM Cap Hits |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `v3_synergy_compact_s1` | 47.00% | [43.92%, 50.10%] | 15.074 | 2.738 | 0.403 | 0.000 | 78.0% | 34 | 0.3491 | $54 | $76 | 0 | 0 |
| `v3_synergy_compact_s2` | 41.90% | [38.88%, 44.98%] | 14.183 | 2.572 | 0.594 | 0.000 | 77.0% | 36 | 0.9621 | $46 | $69 | 0 | 0 |
| `v3_synergy_compact_s3` | 44.70% | [41.64%, 47.80%] | 14.707 | 3.274 | 0.348 | 0.000 | 73.9% | 22 | 2.6474 | $48 | $70 | 0 | 1 |
| **Pooled / Mean** | **44.53%** | **[42.76%, 46.32%]** | **14.655** | **2.861** | **0.448** | **0.000** | **76.3%** | **92** | **1.3195** | **$50** | **$72** | **0** | **1** |

*Across-copy win-rate SD: `2.55 pp`. Deals won by at least one copy: `676 / 1,000` (`67.6%`). Deals won by all three copies: `225 / 1,000` (`22.5%`). Zero forced exits, truncations, dead ends, masked actions, AO1 firings, move-family ref overflows, or self-check mismatches (`1` single `jm_cap` on `s3`, `0.0003/g`). Ante 1–8 boss survival: `98.53%`, `96.50%`, `95.20%`, `92.70%`, `86.87%`, `79.20%`, `64.67%`, `44.53%`. Death uses / reorders: `14/6` (`s1`), `19/10` (`s2`), `5/2` (`s3`). Note `s3` `lost_blind_extra = 2.6474` again exceeds `2.0` (consistent with `V3_DEV` `2.4134`; compare `ent100_200m s1 = 4.980` on `V3_CONF_1`).*

### Paired Deal-Level & Across-Copy Welch Comparisons on `V3_CONF_1` (`n = 1,000` Fresh Paired Deals)

| Baseline Recipe (`V3_CONF_1`) | Baseline Win % | Baseline Copy SD | Delta (`v3_synergy_compact` minus Baseline) | Paired Deal-Level 95% CI | Paired Two-Sided p-Value (`t(999)`) | Across-Copy Welch 95% CI | Welch df | Welch Two-Sided p-Value |
|---|---|---|---|---|---|---|---|---|
| `ent100_200m` | 38.10% | 1.11 pp | **+6.43 pp** | [+4.35, +8.52] pp | 2.09e-9 | **[+1.02, +11.85] pp** | 2.73 | **0.0332** |
| `arm_t_200m` | 37.97% | 0.91 pp | **+6.57 pp** | [+4.49, +8.64] pp | 8.19e-10 | **[+0.97, +12.17] pp** | 2.50 | **0.0351** |
| `fork50m_200m` | 38.17% | 1.82 pp | **+6.37 pp** | [+4.37, +8.37] pp | 6.01e-10 | **[+1.12, +11.61] pp** | 3.62 | **0.0289** |

*Note on `lost_blind_extra` pooled mean: `1.3195` is the mean of the three copy means (weighted by lost blind: `1.3269`). Cross-build deal parity across native builds (`e1001479` vs archived `8226a973`/`8aee29e9`) was independently verified: `0` Ante 1 skip-tag mismatches across `635–667` shared deals and `999 / 1,000` Ante 1 boss matches (deal `1200896` differed only because `s1` and `s3` skipped for a Boss Tag, while `s2` on the same build matched all nine baseline copies). Out-of-sample confirmation validates the gain on unseen deals (`44.53%` vs `44.80%` `V3_DEV`, `-0.27 pp`). Across training seeds, the evidence is nominally significant on this block (uncorrected Welch `p = 0.029–0.035`, Holm-adjusted `~0.087`, `n = 3` copies — the same three trained copies as `V3_DEV`; averaging each copy across `V3_DEV + V3_CONF_1` gives Welch `p = 0.044` vs `ent100_200m`, `0.061` vs `arm_t_200m`, and `0.031` vs `fork50m_200m`); fresh training seeds are needed to establish across-seed significance cleanly.*

---

### Artifacts

- **Campaign Notes, Gate Script & Launch Log**
  - [design.md](file:///Users/garfield007/.t3/worktrees/balatro_rl/v3-synergy-compact-d754ab68471110c3/notes/decisions/v3/synergy_compact/design.md)
  - [prereg.md](file:///Users/garfield007/.t3/worktrees/balatro_rl/v3-synergy-compact-d754ab68471110c3/notes/decisions/v3/synergy_compact/prereg.md)
  - [readout.md](file:///Users/garfield007/.t3/worktrees/balatro_rl/v3-synergy-compact-d754ab68471110c3/notes/decisions/v3/synergy_compact/readout.md)
  - [check_panel_and_probe.py](file:///Users/garfield007/.t3/worktrees/balatro_rl/v3-synergy-compact-d754ab68471110c3/notes/decisions/v3/synergy_compact/check_panel_and_probe.py)
  - [launch_log.tsv](file:///Users/garfield007/.t3/worktrees/balatro_rl/v3-synergy-compact-d754ab68471110c3/notes/decisions/v3/synergy_compact/launch_log.tsv)
- **Independent Read-Only Reviews & Audits**
  - [v3_synergy_compact_conf1_audits_opus56.md](file:///Users/garfield007/.t3/worktrees/balatro_rl/v3-synergy-compact-d754ab68471110c3/notes/decisions/advisor/v3_synergy_compact_conf1_audits_opus56.md)
  - [v3_synergy_compact_postrun_audit_opus56.md](file:///Users/garfield007/.t3/worktrees/balatro_rl/v3-synergy-compact-d754ab68471110c3/notes/decisions/advisor/v3_synergy_compact_postrun_audit_opus56.md)
  - [v3_synergy_compact_prelaunch_opus56.md](file:///Users/garfield007/.t3/worktrees/balatro_rl/v3-synergy-compact-d754ab68471110c3/notes/decisions/advisor/v3_synergy_compact_prelaunch_opus56.md)
  - [v3_synergy_compact_prelaunch_astra63.md](file:///Users/garfield007/.t3/worktrees/balatro_rl/v3-synergy-compact-d754ab68471110c3/notes/decisions/advisor/v3_synergy_compact_prelaunch_astra63.md)
- **Raw Evaluation Panels & Certificates (MacBook)**
  - [v3_synergy_compact_200m_conf1.VALID](file:///Users/garfield007/personal_projects/balatro_rl/jobs/v3_synergy_compact/eval/v3_synergy_compact_200m_conf1.VALID)
  - [v3_synergy_compact_200m_dev.VALID](file:///Users/garfield007/personal_projects/balatro_rl/jobs/v3_synergy_compact/eval/v3_synergy_compact_200m_dev.VALID)
  - [v3_synergy_compact_150m_dev.VALID](file:///Users/garfield007/personal_projects/balatro_rl/jobs/v3_synergy_compact/eval/v3_synergy_compact_150m_dev.VALID)
  - [v3_synergy_compact_200m_p90_probe.log](file:///Users/garfield007/personal_projects/balatro_rl/jobs/v3_synergy_compact/eval/v3_synergy_compact_200m_p90_probe.log)
  - [eval_200m_conf1.log](file:///Users/garfield007/personal_projects/balatro_rl/jobs/v3_synergy_compact/logs/eval_200m_conf1.log)
  - [eval_200m_dev.log](file:///Users/garfield007/personal_projects/balatro_rl/jobs/v3_synergy_compact/logs/eval_200m_dev.log)
  - [eval_150m_dev.log](file:///Users/garfield007/personal_projects/balatro_rl/jobs/v3_synergy_compact/logs/eval_150m_dev.log)
  - [eval_100m_dev.log](file:///Users/garfield007/personal_projects/balatro_rl/jobs/v3_synergy_compact/logs/eval_100m_dev.log)
