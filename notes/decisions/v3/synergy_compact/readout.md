# Campaign Readout: `v3_synergy_compact` (`3 × 200M` Compact 3-Way Pure-RL Stack + One-Sided Floor Move Prior)

**Date:** 27 Dec 2026
**Branch / Commit:** `v3-synergy-compact` (staged at `56ba957dea8fba2de8b5c221c1cb214c14f9d866`, `scripts_dirty = False`)
**Engine / Precision:** `jackdaw 1.3.0`, pinned `_native.abi3.so` SHA-256 `e1001479297e28a14b0738d09daafc873ae4138e670d75cf0c21e004b5a91592`, Metal 4 NA (`BALATRO_METAL_NA=1`), exact FP32 SiLU & Tanh (`BALATRO_METAL_FAST_SILU=0`, `BALATRO_AMX_FAST_SILU=0`, `BALATRO_METAL_FAST_TANH=0`, `BALATRO_AMX_FAST_TANH=0`)
**Confirmatory Isolation:** `V3_CONF_1` (`1200000–1200999`) and `V3_CONF_2` (`1300000–1300999`) are **strictly untouched**.

---

### Plain-Language Takeaway

Stacking the compact actor (`--compact-actor`, removing 11,520 unused menu parameters from the policy trunk and adding positional 8×8 held-joker embeddings) with the one-sided floor Reverse-KL move prior (`--move-prior-mode floor`, `kappa = 0.04`, `jm_prior = 0.01`, `hm_prior = 0.005`) and `--jm-substep-gamma 0.997` sets a **new all-time pure-RL record on `V3_DEV` with all three Balatro mechanics active together**:

- **`44.80%` pooled `V3_DEV` win rate at `200M`** (`1,344 / 3,000` games, Wilson 95% CI `[43.03%, 46.59%]`, copy SD `2.87 pp`), with **every single copy** (`s1 = 48.10%`, `s2 = 42.90%`, `s3 = 43.40%`) beating the best individual copy of both standing single-mechanic records (`ent100_200m` max `41.50%`, `arm_t_200m` max `40.70%`).
- **`+4.90 pp` over `ent100_200m` (`39.90%`)** (`p = 1.03e-6` paired deal-level; Welch `p = 0.0941`), **`+5.03 pp` over `arm_t_200m` (`39.77%`)** (`p = 7.46e-7` paired; Welch `p = 0.0834`), **`+10.73 pp` over `v3_synergy_prior` (`34.07%`)** (`p = 1.86e-24` paired; Welch `p = 0.0105`), and **`+12.77 pp` over `v3_synergy_stack` (`32.03%`)** (`p = 2.26e-32` paired; Welch `p = 0.0204`).
- **Already beat the old `200M` record at `150M` (`40.27%`)** and kept climbing steeply (`+4.53 pp` from `150M` to `200M`, zero sign of plateau — unlike `ent100_300m`, which regressed from `39.90%` to `38.10%`).
- **Solved the `v3_synergy_prior` greedy-suppression bottleneck:** Confident greedy joker moves (`p >= 0.90`) jumped `254×` from `0.01/g` to **`2.54/g`** on the frozen `200`-deal probe (`s1 = 2.65`, `s2 = 2.51`, `s3 = 2.46`), pushing best-order share to **`76.4%`** (lowest rescued-loss count of all 5 recipes: `94` vs `95` in `ent100_200m` and `237` in `v3_synergy_prior`) while cutting joker-move volume nearly in half (`2.93/g` vs `5.38/g` in `ent100_200m`).
- **Two honest caveats (disclosed in full below):** (1) On the strict pre-registered H3 `lost_blind_extra < 2.0` gate on 3/3 copies, `s3` measured `2.4134` at `200M` (`s1 = 0.4027`, `s2 = 1.1524`), so H3 fails its strict 3/3 `lost_blind_extra` bar — inspection confirms `94.5%` (`223/236`) of `s3`'s extra lost-blind steps are exact multiples of 3 (`max = 18` = 6 joker moves, `0` cap hits, `p50 = 0`), roughly half of `ent100_200m s1` (`4.7231`, `max = 51`), not stalling; (2) the intermediate `100M` panel had `1` forced exit (`s2`, deal `1100976`, shop-visit cap reached once in a high-cash winning game), so `100M` was marked `INVALID` with no `.VALID` file written, whereas `150M` and `200M` both passed with `0` forced exits and valid `.VALID` certificates.

---

## 1. Pre-Registered Hypotheses Verdict

| Hypothesis | Pre-Registered Bar | Measured Result (`200M`) | Verdict |
|---|---|---|---|
| H1a (Greedy Joker Moves & `p >= 0.90` Confidence) | `moves_per_game >= 1.0` AND frozen `200`-deal `p >= 0.90` `>= 0.50/g` on 3/3 copies | `2.948`, `2.659`, `3.195` moves/g; `2.645`, `2.505`, `2.460` `p >= 0.90`/g (mean `2.537/g`) | **PASS** |
| H1b (Tarot Activity) | `tarot_steps.uses_per_game >= 0.30` on 3/3 copies | `0.437`, `0.529`, `0.374` uses/g (pooled `0.447/g`; `40` Death uses, `20` reorders) | **PASS** |
| H1c (Non-Starved Exploration) | Last-10M TB `p_move_shop`, `p_move_blind`, `p_joker_move_hand`, `p_hand_move` all `>= 5e-4` on 3/3 copies | Min across all 12 copy × metric pairs is `2.10e-3` (`4.2×` above floor) | **PASS** |
| H2a (Beat Prior 3-Way Stacks) | Pooled `V3_DEV` win rate > `v3_synergy_prior` (`34.07%`) & `v3_synergy_stack` (`32.03%`), paired `p < 0.05` | `+10.73 pp` (`p = 1.86e-24`, Welch `p = 0.0105`); `+12.77 pp` (`p = 2.26e-32`, Welch `p = 0.0204`) | **PASS** |
| H2b (Beat Standing Single-Mechanic Records) | Pooled `V3_DEV` win rate > `ent100_200m` (`39.90%`) & `arm_t_200m` (`39.77%`), paired `p < 0.05` (Welch reported alongside) | `+4.90 pp` (`p = 1.03e-6`, Welch `p = 0.0941`); `+5.03 pp` (`p = 7.46e-7`, Welch `p = 0.0834`) | **PASS** |
| H3-Eval (Panel Integrity & Cap Hits) | `0` forced exits, truncations, dead ends, masked taken, AO1 firings, move-family ref overflows, selfcheck mismatches; cap hits `< 0.1/g` | `200M` & `150M`: `0` on every counter (`.VALID` written). `100M`: `1` forced exit (`s2` deal `1100976`, `INVALID`, no `.VALID`) | **PASS (`150M`/`200M`); FAIL (`100M`)** |
| H3-Eval (`lost_blind_extra < 2.0` on 3/3) | Per-copy mean extra steps on lost blinds `< 2.0` on 3/3 copies | `200M`: `s1 = 0.4027`, `s2 = 1.1524`, `s3 = 2.4134` (`2/3` pass; `150M` `s3 = 3.1916`; `100M` `s3 = 2.0167`) | **FAIL (2/3 pass)** |
| H3-Train (Sub-step Share, Cap Hits, Overflows) | 5M rolling max sub-step share `< 25%`, cap hits `< 0.1/g`, `0` ref overflows on 3/3 copies | Max 5M sub-step share `10.42%`, `11.54%`, `15.70%`; max cap hits `0.00142/g`; `0` overflows | **PASS** |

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

| Baseline Recipe | Baseline `V3_DEV` Win % | Baseline Copy SD | Delta (`v3_synergy_compact` minus Baseline) | Paired Deal-Level 95% CI | Paired Two-Sided p-Value | Across-Copy Welch 95% CI | Welch df | Welch Two-Sided p-Value |
|---|---|---|---|---|---|---|---|---|
| `ent100_200m` (standing JM record) | 39.90% | 2.60 pp | **+4.90 pp** | [+2.94, +6.86] pp | 1.03e-6 | [-1.33, +11.13] pp | 3.96 | 0.0941 |
| `arm_t_200m` (JM + Tarot) | 39.77% | 0.83 pp | **+5.03 pp** | [+3.05, +7.02] pp | 7.46e-7 | [-1.46, +11.52] pp | 2.33 | 0.0834 |
| `v3_synergy_prior` (3-way + two-sided prior) | 34.07% | 2.91 pp | **+10.73 pp** | [+8.67, +12.80] pp | 1.86e-24 | [+4.18, +17.29] pp | 4.00 | 0.0105 |
| `v3_synergy_stack` (3-way, starved) | 32.03% | 4.52 pp | **+12.77 pp** | [+10.65, +14.88] pp | 2.26e-32 | [+3.53, +22.01] pp | 3.38 | 0.0204 |
| `ent100_300m` (300M JM reference) | 38.10% | 1.13 pp | **+6.70 pp** | [+4.67, +8.73] pp | 1.36e-10 | [+0.52, +12.88] pp | 2.60 | 0.0417 |

*Interpretation note on Welch CIs: With only `n = 3` training copies per arm (`df = 2.33–3.96`), `s1` (`48.10%`) raising the within-arm SD to `2.87 pp` widens the Student-t multiplier (`t_0.975 = 3.74` at `df = 2.33`). Every individual copy of `v3_synergy_compact` (`42.90%`, `43.40%`, `48.10%`) strictly exceeds every individual copy of `ent100_200m` (`36.90%`, `41.30%`, `41.50%`) and `arm_t_200m` (`39.10%`, `39.50%`, `40.70%`), with zero range overlap.*

---

## 4. Milestone Trajectory (`100M`, `150M`, `200M` `V3_DEV`)

| Recipe | 100M Pooled Win % | 100M Copy SD | 150M Pooled Win % | 150M Copy SD | 200M Pooled Win % | 200M Copy SD | Gain 150M to 200M |
|---|---|---|---|---|---|---|---|
| **`v3_synergy_compact`** | **36.73%** *(INVALID: 1 FE)* | 2.42 pp | **40.27%** *(VALID)* | 4.01 pp | **44.80%** *(VALID)* | 2.87 pp | **+4.53 pp** |
| `ent100_200m` | 25.43% | 0.64 pp | 33.87% | 2.54 pp | 39.90% | 2.60 pp | +6.03 pp |
| `arm_t_200m` | 26.57% | 2.72 pp | 32.93% | 3.10 pp | 39.77% | 0.83 pp | +6.84 pp |
| `v3_synergy_prior` | 24.20% | 2.72 pp | 30.83% | 2.31 pp | 34.07% | 2.91 pp | +3.24 pp |
| `v3_synergy_stack` | 22.07% | 0.68 pp | 26.67% | 2.90 pp | 32.03% | 4.52 pp | +5.36 pp |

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

*Compare `v3_synergy_prior` (`200M`): `0.01` confident `p >= 0.90` joker moves per game. Switching only the upper half of the Reverse-KL prior off (`--move-prior-mode floor`) increased confident greedy joker-move decisions by `254×`.*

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
| **`v3_synergy_compact`** | **14.642** | **2.934** | **0.447** | **0.000** | **76.4%** | **94** | **6.08** | **$50** | **$77** |
| `ent100_200m` | 14.570 | 5.380 | — | — | 75.1% | 95 | 5.69 | $48 | $74 |
| `arm_t_200m` | 14.644 | 6.049 | 0.258 | — | 76.6% | 114 | 5.66 | $48 | $74 |
| `v3_synergy_prior` | 14.483 | 0.680 | 0.329 | 0.000 | 65.7% | 237 | 5.35 | $47 | $73 |
| `v3_synergy_stack` | 14.678 | 0.003 | 0.322 | 0.011 | 65.7% | 243 | 4.94 | $48 | $71 |

### Mechanism Note on `s3` `lost_blind_extra = 2.4134`

Across `s3`'s `566` lost blinds at `200M`: `330` had `0` extra steps (`p50 = 0`), and `223 / 236` (`94.5%`) of the remaining non-zero lost blinds were exact multiples of `3` (`3`: 112, `6`: 55, `9`: 25, `12`: 16, `15`: 8, `18`: 7; `max = 18` = 6 joker moves). Each joker move uses 3 sub-steps (`MoveJoker` + source slot + destination slot), so `2.4134` extra steps corresponds to `0.80` joker reorders per lost blind with `0` cap hits, `0` undos, and `0` forced exits. For reference, standing record `ent100_200m s1` had `lost_blind_extra = 4.7231` (`p50 = 3`, `max = 51`), while `s1` and `s2` of `v3_synergy_compact` stayed at `0.4027` and `1.1524`. Despite being normal joker reordering rather than stalling, it exceeds the frozen `< 2.0` 3/3 threshold and is recorded as **FAIL** for that sub-gate.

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
| Last-10M `diag/p_held_tarot_hand` (mean / median) | 0.0899 / 1.0e-18 | 0.0367 / 1.1e-19 | 0.0478 / 8.7e-11 | Diagnostic |
| Last-10M `move/moves` (sampled) | 3.353 | 3.867 | 4.187 | Diagnostic |
| Last-10M `hand_move/moves` (sampled) | 0.116 | 0.108 | 0.102 | Diagnostic |
| Last-10M `tarot/uses` (sampled) | 0.496 | 0.451 | 0.422 | Diagnostic |
| Last-10M `train/explained_variance` | 0.760 | 0.771 | 0.777 | Diagnostic |
| Last-10M `train/approx_kl` | 0.00262 | 0.00273 | 0.00321 | Diagnostic |
| Last-10M `train/entropy_loss` | -0.226 | -0.213 | -0.188 | Diagnostic |
| Last-10M combined sub-step share | 6.97% | 7.81% | 8.56% | `< 25%` (PASS) |
| Full-run 5M-bin max combined sub-step share | 10.42% | 11.54% | 15.70% | `< 25%` (PASS) |
| 5M bins above `10%` (secondary telemetry, out of 40) | 2 | 8 | 19 | Secondary |
| 5M bins above `25%` / `50%` | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (PASS) |
| Full-run 5M-bin max combined cap hits / game | 0.00142 | 0.00117 | 0.00063 | `< 0.1/g` (PASS) |
| Training ref overflows (all 4 counters) | 0 | 0 | 0 | `0` (PASS) |
| Training `balatro/truncations` | 0 | 0 | 0 | `0` (PASS) |
| Training `balatro/dead_ends` (cumulative across ~1.63M games) | 4 | 0 | 3 | Disclosed |
| Training `run/forced_exits` non-zero windows (max rate) | 30 (0.005) | 33 (0.005) | 37 (0.010) | Disclosed |

*Disclosed dead-end step timestamps: `s1` at `21.3M`, `127.3M`, `137.3M`, `192.1M` (4 across `1,626,639` training games); `s2` none (`0` across `1,634,595` games); `s3` at `83.1M`, `99.2M`, `184.7M` (3 across `1,636,315` games). Zero dead ends occurred across all `9,000` evaluation games (`100M`, `150M`, `200M`).*

---

## 8. Runtime, Hardware, Disk Budget & Provenance

| Resource | Measured Value |
|---|---|
| Host Machine | MacBook Pro (Darwin arm64, 15 physical cores, 24.0 GB RAM) |
| Power & Free Disk at Launch / Finish | AC Power (`90%` -> `82%` charging); `186 GiB` -> `192 GiB` free |
| Wall-Clock Training Time (`3 × 200M` parallel) | `143.5 min` (`s1`), `143.6 min` (`s2`), `145.5 min` (`s3`) -> **`2h 25m 31s` total** |
| Per-Copy / Aggregate Throughput | `23,224` (`s1`), `23,207` (`s2`), `22,912` (`s3`) -> **`69,343` steps/s combined** |
| `runs/` Disk Footprint (`--keep-ckpt 2 --keep-ckpt-every 50M --keep-ckpt-at 100M 150M`) | **`670 MB`** (`< 1.5 GB` budget; vs `17 GB` in `v3_synergy_prior`) |
| Finalized `V3_DEV` Panels Disk Footprint (`100M`, `150M`, `200M` `.json.gz`) | **`85 MB`** total (`28 MB`, `28 MB`, `29 MB`) |
| `V3_CONF_1` & `V3_CONF_2` Status | **Strictly untouched** |

### Model & Module SHA-256 Pins (`200M` `final.zip`, Verified Against `artifacts.jsonl`)

| Artifact | SHA-256 | Disk Match | Ledger Match |
|---|---|---|---|
| `_native.abi3.so` (`jackdaw 1.3.0`) | `e1001479297e28a14b0738d09daafc873ae4138e670d75cf0c21e004b5a91592` | True | — |
| `v3_synergy_compact_s1/final.zip` | `909823578d031efb2b94e76c1000bfd352f4151966a5b8dc0dc79678e1ad2ab4` | True | True |
| `v3_synergy_compact_s2/final.zip` | `9b2c0d73c5cdcd6205534df6068520bc32c53d454470fda562862f03ec176f88` | True | True |
| `v3_synergy_compact_s3/final.zip` | `12c99da491a98912e1b085d51d879e6cf6599a549e5577a5028e794abed80cd9` | True | True |

---

## 9. Failure Analysis & Where the Next `+5 pp` to `50%+` Lives

1. **Still climbing sharply at `200M` (`+4.53 pp` from `150M` to `200M`):** Unlike `ent100_200m` (whose full actor regressed at `300M`), the compact actor's `approx_kl` (`0.0026–0.0032`), entropy (`-0.188` to `-0.226`), and `150M -> 200M` slope (`s1: 44.9% -> 48.1%`, `s2: 38.0% -> 42.9%`, `s3: 37.9% -> 43.4%`) show substantial remaining headroom. Extending `v3_synergy_compact` to `300M` (or a fresh `3 × 300M` with `--schedule-steps 300000000`) is the lowest-risk path to test crossing `50%` on Red Deck White Stake.
2. **Late-game Ante 7–8 conversion is the main loss funnel:** `93.4%` beat Ante 4, `86.7%` beat Ante 5, `78.0%` beat Ante 6, `64.3%` beat Ante 7, and `44.8%` beat Ante 8 (`19.5 pp` drop in Ante 8 alone, despite `$77` median Ante 8 shop cash!).
3. **Held Tarot & `MoveCard` remain under-exploited at greedy eval:** Pack Tarot use is healthy (`0.422/g`), but held-consumable Tarot use is still low (`0.024/g`; `diag/p_held_tarot_hand` median `~1e-18`), and greedy `MoveCard` stays `0.000/g` (sampled `0.109/g`, kept non-starved at `p_hand_move ~ 0.0023`).
4. **Across-copy spread (`42.9%` vs `48.1%`):** `s1` already reached `48.10%` (`[45.02%, 51.20%]`), with `78.7%` best-order share, only `23` rescued blinds lost, and `$55/$84` Ante 5/8 shop cash. Understanding what drove `s1`'s stronger economy and lower `lost_blind_extra` (`0.40` vs `2.41`) is a clear diagnostic target.

---

### Artifacts

- **Campaign Notes & Scripts**
  - [design.md](file:///Users/garfield007/.t3/worktrees/balatro_rl/v3-synergy-compact-d754ab68471110c3/notes/decisions/v3/synergy_compact/design.md)
  - [prereg.md](file:///Users/garfield007/.t3/worktrees/balatro_rl/v3-synergy-compact-d754ab68471110c3/notes/decisions/v3/synergy_compact/prereg.md)
  - [check_panel_and_probe.py](file:///Users/garfield007/.t3/worktrees/balatro_rl/v3-synergy-compact-d754ab68471110c3/notes/decisions/v3/synergy_compact/check_panel_and_probe.py)
  - [launch_log.tsv](file:///Users/garfield007/.t3/worktrees/balatro_rl/v3-synergy-compact-d754ab68471110c3/notes/decisions/v3/synergy_compact/launch_log.tsv)
- **Pre-Launch Reviews**
  - [v3_synergy_compact_prelaunch_opus56.md](file:///Users/garfield007/.t3/worktrees/balatro_rl/v3-synergy-compact-d754ab68471110c3/notes/decisions/advisor/v3_synergy_compact_prelaunch_opus56.md)
  - [v3_synergy_compact_prelaunch_astra63.md](file:///Users/garfield007/.t3/worktrees/balatro_rl/v3-synergy-compact-d754ab68471110c3/notes/decisions/advisor/v3_synergy_compact_prelaunch_astra63.md)
- **Raw Evaluation Panels & Certificates (MacBook)**
  - [v3_synergy_compact_200m_dev.VALID](file:///Users/garfield007/personal_projects/balatro_rl/jobs/v3_synergy_compact/eval/v3_synergy_compact_200m_dev.VALID)
  - [v3_synergy_compact_150m_dev.VALID](file:///Users/garfield007/personal_projects/balatro_rl/jobs/v3_synergy_compact/eval/v3_synergy_compact_150m_dev.VALID)
  - [v3_synergy_compact_200m_p90_probe.log](file:///Users/garfield007/personal_projects/balatro_rl/jobs/v3_synergy_compact/eval/v3_synergy_compact_200m_p90_probe.log)
  - [eval_200m_dev.log](file:///Users/garfield007/personal_projects/balatro_rl/jobs/v3_synergy_compact/logs/eval_200m_dev.log)
  - [eval_150m_dev.log](file:///Users/garfield007/personal_projects/balatro_rl/jobs/v3_synergy_compact/logs/eval_150m_dev.log)
  - [eval_100m_dev.log](file:///Users/garfield007/personal_projects/balatro_rl/jobs/v3_synergy_compact/logs/eval_100m_dev.log)
