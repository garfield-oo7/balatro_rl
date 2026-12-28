# Campaign Readout: `v3_synergy_compact_300m` (`3 × 300M` Compact 3-Way Pure-RL Stack + One-Sided Floor Move Prior, Fresh Seeds `4, 5, 6`)

**Date:** 28 Dec 2026
**Branch / Staged Commit:** `v3-synergy-compact-300m` (training staged at `d4fdc9f6c95fa688eced6b6df6eacb8efd685731`, `scripts_dirty = False`, `native_dirty = False`; zero changes to `scripts/` or `native/` since `origin/main` `4379011b`)
**Engine / Precision:** `jackdaw 1.3.0`, pinned `_native.abi3.so` SHA-256 `e1001479297e28a14b0738d09daafc873ae4138e670d75cf0c21e004b5a91592`, Metal 4 NA (`BALATRO_METAL_NA=1`), exact FP32 SiLU & Tanh in training and evaluation (`BALATRO_METAL_FAST_SILU=0`, `BALATRO_AMX_FAST_SILU=0`, `BALATRO_METAL_FAST_TANH=0`, `BALATRO_AMX_FAST_TANH=0`, `--fast-amx`; logged in each eval log header)
**Confirmatory Isolation:** **`V3_CONF_1` (`1200000–1200999`) and `V3_CONF_2` (`1300000–1300999`) remain strictly untouched.** Zero confirmation panels were run or opened.

---

### Plain-Language Takeaway

Scaling the exact `v3_synergy_compact` pure-RL recipe (`--compact-actor`, `--move-prior-mode floor`, `--jm-substep-gamma 0.997`, `--ent-schedule-steps 100000000`, all three mechanics active: `--joker-moves`, `--tarot-steps`, `--hand-moves`) to **`3 × 300M` on fresh independent training seeds (`4, 5, 6`)** **did NOT advance past `v3_synergy_compact`'s `200M` record (`44.80%` `V3_DEV` / `44.53%` `V3_CONF_1`)** and exposed two critical scientific findings for the path to `50%+`:

- **Headline `300M` `V3_DEV` outcome: `38.20%` pooled (`1,146 / 3,000`, copy SD `12.37 pp`) — `INVALID` panel (`1` forced exit) and `H3-Eval-Behavioral = FAIL`:**
  - Copy `s6` reached **`47.20%`** and copy `s5` reached **`43.30%`** (both landing squarely inside `v3_synergy_compact`'s `200M` band of `42.90%–48.10%`), **but copy `s4` collapsed into a `24.10%` local basin** (`17.10%` at `150M` -> `18.60%` at `200M` -> `23.90%` at `250M` -> `24.10%` at `300M`), pulling the pooled 3-copy mean down to `38.20%`.
  - Per the frozen pre-registration (`prereg.md` §1 & §3), the `300M` `V3_DEV` panel is **`INVALID (forced_exits = 1)`** because `s6` hit the 30-action shop-visit cap once on deal `1100895` (a high-cash Ante 8 shop peaking at `$156` with `21` rerolls and `12` joker sells). **No `.VALID` certificate was written for `300M`**, H3-Eval-Integrity is **FAIL** at `300M`, and H2a/H2b/H2c are recorded as **`INCONCLUSIVE (INVALID PANEL)`**. (`150M`, `200M`, and `250M` all passed every integrity counter with `0` forced exits and received panel-integrity `.VALID` certificates.)
  - Even descriptively (ignoring the single forced exit), `300M` (`38.20%`) sits **`-6.60 pp`** below `v3_synergy_compact` `200M` (`44.80%`, paired `p = 4.64e-10`, Welch `p = 0.4548`), **`-1.70 pp`** below `ent100_200m` (`39.90%`), **`-1.57 pp`** below `arm_t_200m` (`39.77%`), and **`+0.10 pp`** vs `ent100_300m` (`38.10%`). Within the run, `s4–s6` climbed monotonically from `27.87%` (`150M`) -> `31.23%` (`200M`) -> `35.27%` (`250M`) -> `38.20%` (`300M`, `+6.97 pp` from `200M` to `300M`, paired `p = 1.87e-12`, Welch `p = 0.5101`).
- **Root cause of `s4`'s `24.10%` basin collapse — `SellJoker` extinction (`0.05/game` vs `3.96–4.40/game`):**
  - Across all five healthy copies (`200M s1–s3` + `300M s5–s6`, win rates `42.90%–48.10%`, mean `44.98%`), every copy averaged **`3.96–4.40` `SellJoker` actions per game** and **`7.31–7.68` `BuyCard` actions per game** to cycle weak early jokers into late-game scaling/xMult builds.
  - Copy `s4` collapsed to **`0.05` `SellJoker` actions per game** (`84×` lower; already `0.11/g` by `150M`), filling its 5 joker slots early (`BuyCard = 4.48/g`, `n_jokers_end = 5.01`) and refusing to sell weak early jokers for the rest of the run — even though `s4` learned the **highest** best-order share (`80.6%`, only `17` rescued blinds lost) and the **highest** held-Tarot usage (`0.166/g`, `0.886` total Tarots/g) of all three copies.
- **Two clear lessons for next experiments (and why `V3_CONF_1` / `V3_CONF_2` should NOT be touched for this run):**
  1. **Pure duration scaling (`200M -> 300M`) does not break the `~48%` ceiling** — even excluding `s4`, healthy copies `s5` (`43.30%`) and `s6` (`47.20%`) match `200M` (`42.90%–48.10%`) rather than climbing into the `50%+` range, and extending training under `--jm-substep-gamma 0.997` increased lost-blind joker reordering (`s5` `lost_blind_extra = 4.4092`, pooled `2.9952`, failing H3-Eval-Behavioral).
  2. **The `v3_synergy_compact` `200M` recipe (`44.80%` `V3_DEV` / `44.53%` `V3_CONF_1`) remains the standing pure-RL champion.** Do **not** promote `v3_synergy_compact_300m` to `V3_CONF_1` or `V3_CONF_2`; next work should target (a) preventing `SellJoker` extinction / improving late-game shop build upgrades, and (b) tightening `--jm-substep-gamma` (e.g., `0.995`) to curb `lost_blind_extra` drift.

---

## 1. Pre-Registered Hypotheses Verdict

| Hypothesis | Pre-Registered Bar | Measured Result (`300M`) | Verdict |
|---|---|---|---|
| H1a (Confident Greedy Joker Moves) | `moves_per_game >= 1.0` AND frozen `200`-deal `p >= 0.90` `>= 0.50/g` on 3/3 copies | `3.199`, `4.045`, `4.376` moves/g; `2.735`, `3.805`, `4.100` `p >= 0.90`/g (mean `3.547/g`) | **PASS** |
| H1b (Tarot Activity) | `tarot_steps.uses_per_game >= 0.30` on 3/3 copies | `0.886`, `0.475`, `0.394` uses/g (pooled `0.585/g`; `34` Death uses, `17` reorders) | **PASS** |
| H1c (Non-Starved Exploration) | Last-10M TB `p_move_shop`, `p_move_blind`, `p_joker_move_hand`, `p_hand_move` all `>= 5e-4` on 3/3 copies | Min across all 12 copy × metric pairs is `2.21e-3` (`4.4×` above floor) | **PASS** |
| H2a (Fresh-Seed Replication vs `ent100_200m`, `arm_t_200m`, `ent100_300m`) | `PASS (deal-level)` paired `p < 0.05`; `PASS (across-seed, Welch)` Welch 95% CI > 0; INVALID panel -> `INCONCLUSIVE` | `300M` panel is `INVALID` (`1` forced exit); descriptively `-1.70 pp`, `-1.57 pp`, `+0.10 pp` (none passes even descriptively) | **INCONCLUSIVE (INVALID PANEL)** |
| H2b (`300M` `s4–s6` vs `200M` `v3_synergy_compact` `s1–s3`) | `PASS (deal-level)` paired `p < 0.05`; `PASS (across-seed, Welch)` Welch 95% CI > 0; INVALID panel -> `INCONCLUSIVE` | `300M` panel is `INVALID` (`1` forced exit); descriptively `-6.60 pp` (paired `p = 4.64e-10`, Welch `p = 0.4548`) | **INCONCLUSIVE (INVALID PANEL)** |
| H2c (`50%` Red Deck Target — Tracked Milestone) | Pooled `300M` `V3_DEV` win rate `>= 50.0%` on valid panel | `38.20%` pooled (`INVALID` panel; max single copy `s6 = 47.20%`) | **NOT MET (INCONCLUSIVE / INVALID PANEL)** |
| H3-Eval-Integrity (`150M`, `200M`, `250M`, `300M`) | Strictly `0` forced exits, truncations, dead ends, masked taken, AO1 firings, move-family ref overflows, selfcheck mismatches | `150M`, `200M`, `250M`: `0` on all 8 counters (`.VALID` written). **`300M`: `1` forced exit (`s6` deal `1100895`, `INVALID`, no `.VALID` written)**; `0` on all other 7 counters | **PASS (`150M`/`200M`/`250M`); FAIL (`300M`)** |
| H3-Eval-Behavioral (`300M` Verdict Only) | Cap hits `< 0.1/g` on 3/3 copies AND pooled `lost_blind_extra < 2.0` AND per-copy `< 3.0` on 3/3 copies | Cap hits `0 / 0 / 0` (PASS); **`lost_blind_extra` FAIL**: pooled unweighted `2.9952` (`>= 2.0`), per-copy `1.8643`, **`4.4092`** (`>= 3.0`), `2.7121` (`1/3` under `2.0`) | **FAIL** |
| H3-Train (`0–300M`) | Fixed 5M-bin max combined sub-step share `< 25%`, cap hits `< 0.1/g`, `0` ref overflows & truncations on 3/3 copies | Fixed 5M-bin max `12.84%`, `12.18%`, `13.69%` (true rolling 5M max `13.14%`, `12.26%`, `13.85%`); max 5M cap hits `0.00572/g`; `0` overflows & truncations | **PASS** |

---

## 2. Per-Copy `300M (Final)` `V3_DEV` Results (`3 × 1,000 = 3,000` Games — `INVALID: 1` Forced Exit)

| Copy | Train Win % (Last 10M) | `V3_DEV` Win % | Wilson 95% CI | Mean Blinds | Joker Moves / Game | Tarot Uses / Game | Hand Moves / Game | Best-Order Share | Rescued Blinds Lost | Lost Blind Extra | SellJoker / Game | BuyCard / Game | Median Shop $ (Ante 5) | Median Shop $ (Ante 8) | Forced Exits |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `v3_synergy_compact_300m_s4` | 24.68% | 24.10% | [21.55%, 26.85%] | 14.139 | 3.199 | 0.886 | 0.000 | 80.6% | 17 | 1.8643 | 0.05 | 4.48 | $43 | $74 | 0 |
| `v3_synergy_compact_300m_s5` | 43.03% | 43.30% | [40.26%, 46.39%] | 14.075 | 4.045 | 0.475 | 0.000 | 74.1% | 26 | 4.4092 | 4.20 | 7.51 | $47 | $72.5 | 0 |
| `v3_synergy_compact_300m_s6` | 43.99% | 47.20% | [44.12%, 50.30%] | 14.823 | 4.376 | 0.394 | 0.007 | 77.9% | 37 | 2.7121 | 4.34 | 7.52 | $49 | $68 | 1 *(deal 1100895)* |
| **Pooled / Mean** | **37.23%** | **38.20%** | **[36.48%, 39.95%]** | **14.346** | **3.873** | **0.585** | **0.002** | **77.6%** | **80** | **2.9952** | **2.86** | **6.50** | **$47** | **$72** | **1** |

*Across-copy win-rate SD: `12.37 pp`. Deals won by at least one copy: `636 / 1,000` (`63.6%`). Deals won by all three copies: `127 / 1,000` (`12.7%`). Pooled `lost_blind_extra = 2.9952` is the unweighted mean of the three copy means (lost-blind-weighted mean: `2.8840` across `1,854` lost blinds). Zero truncations, dead ends, masked actions, AO1 firings, cap hits, move-family ref overflows, or self-check mismatches on all 3 copies.*

---

## 3. Descriptive Paired Deal-Level & Across-Copy Welch Comparisons (`300M` `V3_DEV`, `n = 1,000` Paired Deals)

*Because the `300M` panel is `INVALID` (`1` forced exit on `s6` deal `1100895`), all comparisons below are descriptive only (`H2 = INCONCLUSIVE`).*

| Baseline Recipe | Baseline `V3_DEV` Win % | Baseline Copy SD | Delta (`300M` minus Baseline) | Paired Deal-Level 95% CI | Paired Two-Sided p-Value (`t(999)`) | Across-Copy Welch 95% CI | Welch df | Welch Two-Sided p-Value |
|---|---|---|---|---|---|---|---|---|
| `v3_synergy_compact` (`200M`, `s1–s3`) | 44.80% | 2.87 pp | **-6.60 pp** | [-8.66, -4.54] pp | 4.64e-10 | [-35.38, +22.18] pp | 2.21 | 0.4548 |
| `ent100_200m` (`200M`, `s1–s3`) | 39.90% | 2.60 pp | **-1.70 pp** | [-3.72, +0.32] pp | 0.0989 | [-30.77, +27.37] pp | 2.18 | 0.8358 |
| `arm_t_200m` (`200M`, `s1–s3`) | 39.77% | 0.83 pp | **-1.57 pp** | [-3.59, +0.46] pp | 0.1288 | [-32.09, +28.96] pp | 2.02 | 0.8468 |
| `ent100_300m` (`300M`, `s1–s3`) | 38.10% | 1.13 pp | **+0.10 pp** | [-1.93, +2.13] pp | 0.9230 | [-30.27, +30.47] pp | 2.03 | 0.9901 |
| Within-run `200M` (`s4–s6`, `LR = 1.2e-4`) | 31.23% | 11.21 pp | **+6.97 pp** | [+5.05, +8.88] pp | 1.87e-12 | [-19.89, +33.82] pp | 3.96 | 0.5101 |
| Within-run `250M` (`s4–s6`, `LR = 7.5e-5`) | 35.27% | 9.90 pp | **+2.93 pp** | [+1.11, +4.76] pp | 1.67e-3 | [-22.95, +28.81] pp | 3.82 | 0.7652 |

*Cross-build deal parity verified directly on `V3_DEV`: `0` Ante-1 boss mismatches across `993` shared deals vs `v3_synergy_compact` (`200M`) and `0` mismatches across `988` shared deals vs `ent100_200m`. Descriptive 6-copy compact summary (`s1–s3` at `200M` + `s4–s6` at `300M`): mean `41.50%`, SD `8.80 pp` (`5` non-collapsed copies excluding `s4`: `48.10%`, `42.90%`, `43.40%`, `43.30%`, `47.20%`, mean `44.98%`).*

---

## 4. Milestone Trajectory (`150M`, `200M`, `250M`, `300M` `V3_DEV`)

| Milestone | Panel Integrity Status | Pooled Win % | Wilson 95% CI | Copy SD | `s4` Win % | `s5` Win % | `s6` Win % | Pooled `lost_blind_extra` | `s4` / `s5` / `s6` `lost_blind_extra` | Forced Exits | HM / JM Cap Hits |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `150M` | **VALID** (`.VALID` written) | 27.87% | [26.29%, 29.50%] | 9.33 pp | 17.10% | 33.60% | 32.90% | 1.2717 *(PASS)* | 0.9807 / 1.1190 / 1.7154 | 0 | 0 / 0 |
| `200M` | **VALID** (`.VALID` written) | 31.23% | [29.60%, 32.91%] | 11.21 pp | 18.60% | 35.10% | 40.00% | 2.8763 *(FAIL)* | 2.2432 / 3.8906 / 2.4950 | 0 | 1 / 0 |
| `250M` | **VALID** (`.VALID` written) | 35.27% | [33.58%, 36.99%] | 9.90 pp | 23.90% | 39.90% | 42.00% | 1.3130 *(PASS)* | 1.2602 / 1.9700 / 0.7086 | 0 | 0 / 0 |
| **`300M (Final)`** | **`INVALID` (no `.VALID`)** | **38.20%** | **[36.48%, 39.95%]** | **12.37 pp** | **24.10%** | **43.30%** | **47.20%** | **2.9952 *(FAIL)*** | **1.8643 / 4.4092 / 2.7121** | **1 *(s6 1100895)*** | **0 / 0** |

*For reference, the separate `ent100_300m` run followed a similar stretched-LR trajectory (`32.70%` at `200M` -> `37.07%` at `250M` -> `38.10%` at `300M`), ending `-1.80 pp` below `ent100_200m` (`39.90%`).*

---

## 5. Frozen `200`-Deal `p >= 0.90` Confidence Probe (`V3_DEV` `1100000–1100199`, `300M final.zip`, Exact FP32 PyTorch)

| Copy | Deals Probed | Probe Wins | `p in [0.25, 0.50)` / Game | `p in [0.50, 0.75)` / Game | `p in [0.75, 0.90)` / Game | Confident `p >= 0.90` / Game | Greedy JM Entries / Game | H1a Bar (`>= 0.50/g`) |
|---|---|---|---|---|---|---|---|---|
| `v3_synergy_compact_300m_s4` | 200 | 55 | 0.485 | 0.440 | 0.290 | **2.735** | 3.500 | PASS |
| `v3_synergy_compact_300m_s5` | 200 | 87 | 0.465 | 0.335 | 0.275 | **3.805** | 4.435 | PASS |
| `v3_synergy_compact_300m_s6` | 200 | 95 | 0.285 | 0.240 | 0.230 | **4.100** | 4.600 | PASS |
| **Mean** | **200** | **79.0** | **0.412** | **0.338** | **0.265** | **3.547** | **4.178** | **PASS (3/3)** |

---

## 6. Ante 1–8 Boss Survival & Failure Forensics (`300M` `V3_DEV`)

### Ante Boss Survival Curve

| Copy / Recipe | Ante 1 | Ante 2 | Ante 3 | Ante 4 | Ante 5 | Ante 6 | Ante 7 | Ante 8 (Win) |
|---|---|---|---|---|---|---|---|---|
| `v3_synergy_compact_300m_s4` | 97.60% | 94.50% | 92.70% | 87.70% | 77.70% | 60.90% | 43.70% | 24.10% |
| `v3_synergy_compact_300m_s5` | 98.60% | 96.90% | 95.50% | 93.20% | 86.50% | 76.50% | 62.30% | 43.30% |
| `v3_synergy_compact_300m_s6` | 98.80% | 97.30% | 96.70% | 93.40% | 86.40% | 78.60% | 65.90% | 47.20% |
| **`v3_synergy_compact_300m` Pooled** | **98.33%** | **96.23%** | **94.97%** | **91.43%** | **83.53%** | **72.00%** | **57.30%** | **38.20%** |
| `v3_synergy_compact` (`200M` Pooled) | 98.27% | 96.30% | 95.33% | 93.37% | 86.70% | 78.03% | 64.30% | 44.80% |

### Forensic 1: Why `s4` Plateaued at `24.10%` (`SellJoker` Extinction Basin)

| Metric (`V3_DEV`) | `300M s4` | `300M s5` | `300M s6` | `200M s1` (Ref) |
|---|---|---|---|---|
| `V3_DEV` Win % | **24.10%** | 43.30% | 47.20% | 48.10% |
| `SellJoker` / Game (`150M` -> `200M` -> `250M` -> `300M`) | **0.11 -> 0.08 -> 0.09 -> 0.05** | 3.88 -> 3.96 -> 4.49 -> 4.20 | 3.79 -> 4.29 -> 4.64 -> 4.34 | 3.96 (`200M`) |
| `BuyCard` / Game | **4.48** | 7.51 | 7.52 | 7.42 |
| `Reroll` / Game | **8.02** | 10.72 | 11.25 | 11.79 |
| `OpenBooster` / Game | **9.28** | 7.07 | 7.81 | 6.48 |
| `SkipBlind` / Game | **4.59** | 6.54 | 6.05 | 5.83 |
| `Discard` / Game | **13.3** | 8.9 | 9.1 | 9.3 |
| `n_jokers_at_end` | 5.01 | 5.33 | 5.29 | 5.32 |
| Tarot Uses / Game (Pack / Held) | **0.886** (0.720 / **0.166**) | 0.475 (0.452 / 0.023) | 0.394 (0.385 / 0.009) | 0.437 (0.425 / 0.012) |
| Best-Order Share / Rescued Blinds Lost | **80.6%** / **17** | 74.1% / 26 | 77.9% / 37 | 78.7% / 23 |

`s4` never learned joker turnover: once it bought ~4–5 jokers early, `SellJoker` collapsed to `0.05/g` (`84×` below healthy copies `3.96–4.40/g`). Even though `s4` mastered joker ordering (`80.6%`) and held-Tarot play (`0.166/g`), being stuck with early-game jokers caused survival to diverge sharply from Ante 4 onward (`87.7% -> 77.7% -> 60.9% -> 43.7% -> 24.1%`).

### Forensic 2: `s6` Forced Exit on Deal `1100895` (`300M`)

In deal `1100895` (`s6` at `300M`), the game reached Ante 8 with high shop cash (`$9 -> $19 -> ... -> $107 -> $142 -> $151 -> $156 -> $44`), performing `21` rerolls, `12` joker buys, `12` joker sells, `14` BuyAndUse, and `10` boosters across `16` shop visits. One high-cash shop visit hit `--shop-visit-cap 30` (`forced_exits = 1`, `truncated = 0`, `agent_steps = 229`, `steps = 268`), and the run subsequently lost the Ante 8 Boss (`56,682 / 75,000` chips). Per frozen `prereg.md` §3, this single forced exit invalidates the `300M` panel (no `.VALID` written).

### Forensic 3: `lost_blind_extra` Breakdown (`300M`)

| Copy | Lost Blinds | Mean `lost_blind_extra` | Zero-Extra Lost Blinds | Non-Zero Multiples of 3 | Median (`p50`) | Max Extra Steps | Top Non-Zero Counts |
|---|---|---|---|---|---|---|---|
| `v3_synergy_compact_300m_s4` | 759 | 1.8643 | 486 | 228 / 273 (83.5%) | 0 | 18 | `3`: 122, `6`: 49, `9`: 33, `1`: 21, `12`: 15 |
| `v3_synergy_compact_300m_s5` | 567 | **4.4092** | 233 | 318 / 334 (95.2%) | **3** | **27** | `3`: 108, `6`: 84, `9`: 47, `12`: 45, `15`: 21, `21`: 7 |
| `v3_synergy_compact_300m_s6` | 528 | 2.7121 | 334 | 190 / 194 (97.9%) | 0 | 24 | `3`: 80, `6`: 38, `9`: 27, `12`: 20, `15`: 13, `24`: 5 |

All three copies had `0` cap hits, `0` undos, and `83.5%–97.9%` exact multiples of 3 on non-zero lost blinds, showing bounded 3-sub-step joker reordering rather than cap-hitting stalling — **but** `s5`'s `4.4092` (median `3`, max `27` = 9 joker moves on a lost blind, comparable to `ent100_200m s1 = 4.7231`) and the `2.9952` pooled mean clearly fail H3-Eval-Behavioral and show that `--jm-substep-gamma 0.997` permits excessive late-training reordering on lost blinds.

---

## 7. Training Health & Exploration Telemetry (`0–300M` Full-Run Bounds & Last `10M`)

| Metric | `v3_synergy_compact_300m_s4` | `v3_synergy_compact_300m_s5` | `v3_synergy_compact_300m_s6` | Gate / Target |
|---|---|---|---|---|
| Last-10M `Train Win %` (`balatro/win_rate`) | 24.68% | 43.03% | 43.99% | Diagnostic |
| Last-10M `diag/p_move_shop` | 0.02350 | 0.01682 | 0.03513 | `>= 5e-4` (PASS) |
| Last-10M `diag/p_move_blind` | 0.01528 | 0.05126 | 0.07252 | `>= 5e-4` (PASS) |
| Last-10M `diag/p_joker_move_hand` | 0.04208 | 0.07290 | 0.04518 | `>= 5e-4` (PASS) |
| Last-10M `diag/p_hand_move` | 0.00235 | 0.00221 | 0.00229 | `>= 5e-4` (PASS) |
| Last-10M `diag/jm_p90_frac` | 1.86% | 3.31% | 3.62% | Diagnostic |
| Last-10M `diag/hand_lse_real` | 84.01 | 99.81 | 98.10 | Diagnostic |
| Last-10M `diag/p_held_tarot_hand` mean | 0.2103 | 0.1104 | 0.0649 | Diagnostic |
| Last-10M `diag/p_held_tarot_hand` median | 9.95e-02 | 9.27e-30 | 2.37e-27 | Diagnostic |
| Last-10M `move/moves` (sampled) | 3.127 | 4.898 | 4.889 | Diagnostic |
| Last-10M `hand_move/moves` (sampled) | 0.130 | 0.108 | 0.113 | Diagnostic |
| Last-10M `tarot/uses` (sampled) | 0.789 | 0.402 | 0.370 | Diagnostic |
| Last-10M `train/explained_variance` | 0.819 | 0.788 | 0.778 | Diagnostic |
| Last-10M `train/approx_kl` | 0.00372 | 0.00331 | 0.00327 | Diagnostic |
| Last-10M `train/entropy_loss` | -0.129 | -0.124 | -0.111 | Diagnostic |
| Last-10M combined sub-step share | 6.62% | 9.79% | 9.68% | `< 25%` (PASS) |
| Fixed 5M-bin max combined sub-step share | 12.84% | 12.18% | 13.69% | `< 25%` (PASS) |
| True rolling 5M max combined sub-step share | 13.14% | 12.26% | 13.85% | `< 25%` (PASS) |
| Fixed 5M bins above `10%` (secondary, out of 60) | 14 | 25 | 30 | Secondary |
| Fixed 5M bins above `25%` / `50%` | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (PASS) |
| Fixed 5M-bin max combined cap hits / game | 0.00167 | 0.00037 | 0.00572 | `< 0.1/g` (PASS) |
| Training ref overflows (all 4 counters) | 0 | 0 | 0 | `0` (PASS) |
| Training `balatro/truncations` | 0 | 0 | 0 | `0` (PASS) |
| Training `balatro/dead_ends` (deals started) | 4 (`2,455,229`) | 1 (`2,359,888`) | 1 (`2,358,062`) | Disclosed |
| Training `run/forced_exits` non-zero windows (max rate) | 0 (0.000) | 17 (0.010) | 22 (0.005) | Disclosed |

*Disclosed dead-end TensorBoard log steps: `s4` at `15.10M`, `51.16M`, `263.01M`, `299.74M` (`4` across `2,455,229` deals started); `s5` at `74.79M` (`1` across `2,359,888`); `s6` at `178.64M` (`1` across `2,358,062`). Zero dead ends occurred across all `12,000` evaluation games (`150M`, `200M`, `250M`, `300M`).*

---

## 8. Runtime, Hardware, Disk Budget & Provenance

| Resource | Measured Value |
|---|---|
| Host Machine | MacBook Pro (Darwin arm64, 15 physical cores, 24.0 GB RAM) |
| Power Throughout Training & Evals | `AC Power` throughout (`84%` charging at launch -> `81%` at `SIGSTOP` pause -> `90%` AC attached at `SIGCONT` resume -> `89%–90%` across finish & all evals; every launch logged in `launch_log.tsv`) |
| Free Disk at Launch / Finish | `188 GiB` at launch -> `190 GiB` at resume, finish, and all evals |
| Active Training Wall-Clock Time | `~3h 43m` active (`198.5 min` before owner-requested `SIGSTOP` pause at `262–264M`, plus `24.1–25.4 min` after `SIGCONT` resume; `~6h 40m` paused in between; trainer logs reported `274.9–276.2 min` including monotonic clock drift across pause) |
| Active Per-Copy / Aggregate Throughput | `~22.3–22.5k` active steps/s/copy -> `~67k` active steps/s combined |
| `runs/` Disk Footprint (`--keep-ckpt 2 --keep-ckpt-every 50M --keep-ckpt-at 150M 200M 250M`) | **`902.84 MiB`** (`946,693,766` bytes; `925,128 KiB` allocated; `< 1.5 GB` budget) |
| Finalized `V3_DEV` Panels Disk Footprint (`150M`, `200M`, `250M`, `300M`) | **`98.67 MiB`** total (`23.76`, `24.87`, `25.18`, `24.86 MiB`) |
| `V3_CONF_1` & `V3_CONF_2` Status | **Strictly untouched** (zero panels, pins, or eval logs) |

### Model & Module SHA-256 Pins (`300M` `final.zip`, Verified Against Disk & `artifacts.jsonl`)

| Artifact | SHA-256 | Disk Match | Ledger Match |
|---|---|---|---|
| `_native.abi3.so` (`jackdaw 1.3.0`) | `e1001479297e28a14b0738d09daafc873ae4138e670d75cf0c21e004b5a91592` | True | — |
| `v3_synergy_compact_300m_s4/final.zip` | `943b82c6a1dc00ce6b63d980610338f4f4154dd77292da1e84025eab3f4a5f78` | True | True |
| `v3_synergy_compact_300m_s5/final.zip` | `9647c85be9f4283422ba1aacad937f13de0fa1840d5b2f44edbc0ac2a8d91e72` | True | True |
| `v3_synergy_compact_300m_s6/final.zip` | `2cc4a17041b2507f42e8d857339e645dbb6e02f918b794bd2f3e61a8b18b4524` | True | True |

---

## 9. Next Paths Toward `50%+` Red Deck White Stake

1. **Do NOT promote `v3_synergy_compact_300m` to `V3_CONF_1` or `V3_CONF_2`:** The `300M` `V3_DEV` panel is `INVALID` (`1` forced exit), fails H3-Eval-Behavioral (`s5` `lost_blind_extra = 4.41`), and trails `v3_synergy_compact` (`200M`) due to `s4`'s `SellJoker` collapse. `v3_synergy_compact` (`200M`, `44.80%` `V3_DEV` / `44.53%` `V3_CONF_1`) remains the standing pure-RL champion.
2. **Diagnose & fix `SellJoker` extinction (seed-robustness & build-upgrade ceiling breaker):** `1` out of `6` compact seeds (`s4`) collapsed to `SellJoker = 0.05/g` (`24.10%` win rate), while all `5` copies that maintained `SellJoker ~ 4.0–4.4/g` hit `42.90%–48.10%`. Investigating *when* `SellJoker` probability collapsed in `s4` (e.g., `0–50M` early entropy decay or critic value-estimation noise when selling a joker drops immediate hand score) and testing targeted representation or exploration fixes (such as a mild one-sided floor prior on shop `SellJoker` or longer entropy warmup before `100M`, without adding any reward shaping or script) directly addresses both seed variance and late-game build upgrading.
3. **Tighten `--jm-substep-gamma` from `0.997` to `0.995`:** At `300M`, `s5` drifted to `lost_blind_extra = 4.4092` (`p50 = 3`, `max = 27`), confirming that `0.997` does not penalize superfluous lost-blind joker reordering tightly enough over long horizons.
4. **Target the Ante 7–8 `~48%` ceiling directly (representation / architecture / credit assignment rather than more steps):** Even the strongest individual copies (`200M s1 = 48.10%`, `300M s6 = 47.20%`) plateau around `~47–48%` despite `$68–$84` Ante 8 shop cash. Purely adding steps (`200M -> 300M`) yielded `0 pp` improvement on healthy copies; breaking `50%` likely requires stronger late-game build representation (e.g., joker-synergy/slot interaction capacity, deeper/wider compact actor-critic trunk, or improved value-function credit assignment across Ante 5–8 shops).

---

### Artifacts

- **Campaign Notes, Gate Script & Launch Log**
  - [design.md](file:///Users/garfield007/.t3/worktrees/balatro_rl/v3-synergy-compact-300m-0e24ef0db8ee8856/notes/decisions/v3/synergy_compact_300m/design.md)
  - [prereg.md](file:///Users/garfield007/.t3/worktrees/balatro_rl/v3-synergy-compact-300m-0e24ef0db8ee8856/notes/decisions/v3/synergy_compact_300m/prereg.md)
  - [readout.md](file:///Users/garfield007/.t3/worktrees/balatro_rl/v3-synergy-compact-300m-0e24ef0db8ee8856/notes/decisions/v3/synergy_compact_300m/readout.md)
  - [check_panel_and_probe.py](file:///Users/garfield007/.t3/worktrees/balatro_rl/v3-synergy-compact-300m-0e24ef0db8ee8856/notes/decisions/v3/synergy_compact_300m/check_panel_and_probe.py)
  - [launch_log.tsv](file:///Users/garfield007/.t3/worktrees/balatro_rl/v3-synergy-compact-300m-0e24ef0db8ee8856/notes/decisions/v3/synergy_compact_300m/launch_log.tsv)
- **Independent Read-Only Reviews & Audits (Dual Claude Opus 5.6)**
  - [v3_synergy_compact_300m_prelaunch_opus56.md](file:///Users/garfield007/.t3/worktrees/balatro_rl/v3-synergy-compact-300m-0e24ef0db8ee8856/notes/decisions/advisor/v3_synergy_compact_300m_prelaunch_opus56.md)
- **Raw Evaluation Panels, Certificates & Logs (MacBook)**
  - [v3_synergy_compact_300m_250m_dev.VALID](file:///Users/garfield007/personal_projects/balatro_rl/jobs/v3_synergy_compact_300m/eval/v3_synergy_compact_300m_250m_dev.VALID)
  - [v3_synergy_compact_300m_200m_dev.VALID](file:///Users/garfield007/personal_projects/balatro_rl/jobs/v3_synergy_compact_300m/eval/v3_synergy_compact_300m_200m_dev.VALID)
  - [v3_synergy_compact_300m_150m_dev.VALID](file:///Users/garfield007/personal_projects/balatro_rl/jobs/v3_synergy_compact_300m/eval/v3_synergy_compact_300m_150m_dev.VALID)
  - [v3_synergy_compact_300m_300m_p90_probe.log](file:///Users/garfield007/personal_projects/balatro_rl/jobs/v3_synergy_compact_300m/eval/v3_synergy_compact_300m_300m_p90_probe.log)
  - [eval_300m_dev.log](file:///Users/garfield007/personal_projects/balatro_rl/jobs/v3_synergy_compact_300m/logs/eval_300m_dev.log)
  - [eval_250m_dev.log](file:///Users/garfield007/personal_projects/balatro_rl/jobs/v3_synergy_compact_300m/logs/eval_250m_dev.log)
  - [eval_200m_dev.log](file:///Users/garfield007/personal_projects/balatro_rl/jobs/v3_synergy_compact_300m/logs/eval_200m_dev.log)
  - [eval_150m_dev.log](file:///Users/garfield007/personal_projects/balatro_rl/jobs/v3_synergy_compact_300m/logs/eval_150m_dev.log)
