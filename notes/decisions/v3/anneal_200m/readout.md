# `v3_anneal_200m` Readout: `3 × 200M` Campaign of `128/64` `--compact-actor` + Linearly Annealed Sell Floor (`V3_DEV`)

- **Date:** 29 Dec 2026 (overnight Option 3 — Phase 2 of 2, owner-approved at `02:10 IST`; readout reconciled after independent raw-artifact audits by Claude Opus 5.6 and GPT-6.3 Astra)
- **Branch & staged commit:** `v3-capacity-sell-anneal` (`7d7c4467c4584e926bee98df2e1eb588f9d6173b`, pushed to `origin` before staging; `scripts_dirty = False`, `native_dirty = False`)
- **Pinned native module:** `_native.abi3.so` SHA-256 `e1001479297e28a14b0738d09daafc873ae4138e670d75cf0c21e004b5a91592`
- **Training precision flags:** `BALATRO_METAL_NA=1 BALATRO_METAL_FAST_SILU=0 BALATRO_AMX_FAST_SILU=0 BALATRO_METAL_FAST_TANH=0 BALATRO_AMX_FAST_TANH=0`
- **Evaluation precision flags:** `BALATRO_AMX_FAST_SILU=0 BALATRO_AMX_FAST_TANH=0 --fast-amx` (recorded in both `eval_v3_dev_200m.log` header and `launch_log.tsv`)
- **Confirmatory isolation:** **`V3_CONF_1` (`1200000–1200999`) and `V3_CONF_2` (`1300000–1300999`) were not evaluated or created by this campaign.** Standing pure-RL champion remains `v3_synergy_compact` (`200M`, `44.80%` `V3_DEV` / `44.53%` `V3_CONF_1`).

---

### Plain-Language Takeaway

Scaling the promoted **`128/64` `--compact-actor` + linearly annealed sell floor (`0.04 -> 0.0` over `30M`, `--jm-substep-gamma 0.997`)** to `3 × 200M` on 3 unseen training seeds for this recipe (`seed 7, 8, 9`) passed shop-selling non-regression on all 3 copies, **did not beat our standing `44.80%` champion**, and surfaced clear diagnostic hypotheses for where `200M` runs still lose games:

1. **`v3_anneal_200m` (`s7, s8, s9`) averaged `43.23% ± 3.68 pp` on `V3_DEV` (`s7 = 44.10%`, `s8 = 39.20%`, `s9 = 46.40%`) vs `44.80% ± 2.87 pp` for standing champion `v3_synergy_compact` (`s1 = 48.10%`, `s2 = 42.90%`, `s3 = 43.40%`) — no statistically detectable difference (`-1.57 pp`).**
   - Paired deal-level recipe-mean difference across `1,000` shared deals: **`-1.57 pp`**, 95% CI `[-3.59, +0.45]`, `t(999) = -1.522`, two-sided `p = 0.128`.
   - Across-copy Welch (`n = 3` vs `3`, `df = 3.78`): **`-1.57 pp`**, 95% CI `[-9.22, +6.09]`, `t = -0.582`, two-sided `p = 0.594`. Because the Welch interval spans several percentage points in either direction (and the two arms also differ in training seeds and training-code commit), this result neither establishes a gain nor proves exact neutrality.
   - Mean blinds beaten across `s7–s9` was **`15.01`** (`15.25 / 14.33 / 15.44`, `+0.36` above champion `s1–s3`'s `14.64`, unrounded `15.0067 - 14.6423 = +0.3643`), with `s9` reaching `15.44` blinds and `46.40%`. Under preregistered **A2**, **`V3_CONF_1` is NOT evaluated** on this candidate.
2. **All 3 copies passed non-regression on shop selling (`A1`) with zero post-`30M` collapse:**
   - Top-level shop `SellJoker/g` at `200M` held **`4.133 / 4.324 / 4.407`** across `s7 / s8 / s9` (matching champion `3.871 / 4.279 / 4.046`).
   - Across all `17` `10M`-windows from `30M` to `200M`, every copy's `diag/p_sell_full_shop` window mean stayed **`>= 0.1046`** (`s7` min `0.10456`, `s8` min `0.10713`, `s9` min `0.10906`; `190–200M` `0.1137 / 0.1108 / 0.1130`), well above the preregistered `0.08` bar.
3. **Diagnostic observations & hypotheses for pushing past `44.8%` toward `50%+`:**
   - **`s8` mechanics flag (`A3`, observational — not proven causal):** Alongside its lower win rate (`39.20%`), `v3_anneal_200m_s8` exceeded A3's `< 2.0` `lost_blind_extra` target (**`4.495`**, `max = 27`, **`98` lost blinds `> 10` extra steps**, vs `0.696` on `s7`, `1.619` on `s9`, and `2.413` on champion `s3`), had the highest joker-move rate (`4.62/g`, `3.720/g` at `p >= 0.90`), and opened fewer boosters (`5.98` vs `7.82 / 6.79`) and vouchers (`0.70` vs `1.08 / 0.82`). However, the data do not establish that joker-move drift caused `s8`'s losses: `s8` had fewer rescued losses (`26`) than `s9` (`32`) and champion `s3` (`37`), beat `s3` on best-order share (`75.2%` vs `74.0%`), and had slightly lower `150–200M` `move/substep_share` (`10.35%`) than `s9` (`10.82%`; `s8` was already `11.6–12.4%` at `100–120M` and `11.36%` at `190–200M`).
   - **Late-ante attrition & cash-conversion hypothesis (`6`-copy pooled `V3_DEV`):** Across all `6` `200M` copies (`44.02%` pooled mean, `790 / 1,000` deals won by at least one copy), Ante 1–4 survival is **`93.0%`** and Ante 5 is **`86.3%`**, dropping at Ante 6 (`76.9%`), Ante 7 (`63.6%`), and Ante 8 (`44.0%`). Median cash at Ante 8 shop visits is `$69–$84` (`$76` pooled), and median cash specifically upon **entering the Ante 8 Boss** (`n = 3,730` boss entries) is **`$85.0`** overall (`$75.0–$95.5` across copies): winners enter with more cash (`$95.0` pooled, `$86.0–$101.5` per copy), while the **`1,089` Ante 8 Boss losses** still enter with **`$57.0`** median unspent cash (`$43.0–$63.0` per copy). Whether under-spending late cash causes avoidable Ante 8 losses remains a hypothesis to test directly, and `HandMove` (`HM/g`) remains unused (`0.000` across all 6 copies).

---

## 1. Preregistered Criteria Verdicts (`design.md` §4)

| Criterion | Outcome | Evidence & Qualifications |
|---|---|---|
| **A1** (Non-regression / zero selling collapse across 3 seeds) | **PASS** | Top-level shop `SellJoker/g` at `200M`: `4.133` (`s7`), `4.324` (`s8`), `4.407` (`s9`), all `>= 3.0`. Minimum `10M`-window mean of `diag/p_sell_full_shop` across `30–200M`: `0.10456` (`s7`, `170–180M`), `0.10713` (`s8`, `180–190M`), `0.10906` (`s9`, `170–180M`), all `>= 0.08`. Minimum `1M` means (`30–200M`): `0.08425` (`s7`), `0.09170` (`s8`), `0.07678` (`s9`); pointwise dips `< 0.10`: `672 / 2,282` (`s7`), `714 / 2,323` (`s8`), `692 / 2,332` (`s9`). |
| **A2** (`V3_DEV` headline vs `44.80%` champion) | **DO NOT PROMOTE TO `V3_CONF_1`** | `v3_anneal_200m` mean `43.23% ± 3.68 pp` (`s7 = 44.10%`, `s8 = 39.20%`, `s9 = 46.40%`) vs champion `44.80% ± 2.87 pp` (`s1 = 48.10%`, `s2 = 42.90%`, `s3 = 43.40%`). Paired `t(999)` delta `-1.57 pp`, 95% CI `[-3.59, +0.45]`, `p = 0.128`; across-copy Welch delta `-1.57 pp`, `df = 3.78`, 95% CI `[-9.22, +6.09]`, `p = 0.594`. Standing champion remains `v3_synergy_compact`. |
| **A3** (Mechanics & late-run reordering health) | **PASS on `s7` & `s9`; `lost_blind_extra` overshoot flagged on `s8`** | All 3 new copies cleared shop-only `SellJoker/g >= 3.0`, `best-order >= 73%` (`77.6% / 75.2% / 76.0%`), `p >= 0.90` confident moves `>= 0.5/g` (`2.870 / 3.720 / 2.605`), and eval joker-move cap hits `< 0.1/g` (`0` on all 3). **`s8` exceeded `< 2.0` `lost_blind_extra` (`4.495`, `max = 27`, `98` lost blinds `> 10`, vs `0.696` on `s7`, `1.619` on `s9`, and `2.413` on champion `s3`)** and ended with `190–200M` `move/substep_share = 11.36%`. |
| **A4** (Integrity, power & confirmatory isolation) | **EVAL PASS; recorded AC uninterrupted; training dead ends disclosed** | **Evaluation (`6,000` games):** `ao_check = PASS` (`0` firings, `0` reorders, `0` scripted games), `0` forced exits / truncations / dead ends / masked actions / unexplained score mismatches / self-check mismatches; both move-family overflow counters (`joker_moves.ref_overflow_total`, `hand_moves.ref_overflow_total`) were `0` across all `6,000` games (`hand_ref_overflow` field is `null` in all `6,000` rows); incomplete skipped order checks: `15 / 13 / 20` on `s1–s3`, `0 / 5 / 20` on `s7–s9` (`1` lost blind held an incomplete hand on `s2`); `scripts_dirty = False`, `native_dirty = False`, `pin == disk == ledger` across all 6 models; all 3 archived champions reproduced `481 / 429 / 434` bit-for-bit; **`V3_CONF_1` and `V3_CONF_2` strictly untouched**. **Power:** all `26` recorded `pmset -g log` summaries during `02:11–04:48 IST` reported `Using AC(Charge: 90)` with `0` recorded battery transitions, sleep, or wake events, and `launch_log.tsv` recorded `AC Power 90%` at `05:09` and `05:13 IST`. **Training (`0–200M`):** `0` truncations, `0` ref overflows; **disclosed exceptions:** `pack_opening` training dead ends: `2` on `s7` (steps `134,176,718` and `160,233,172`, Ante 7), `1` on `s8` (step `51,174,148`, Ante 8), `1` on `s9` (step `14,846,255`, Ante 6); nonzero `run/forced_exits` windows (`26 / 31 / 45`, peak `0.005 / 0.005 / 0.010`); max `move/cap_hits` (`0.025 / 0.020 / 0.010`); max `hand_move/cap_hits` (`0.005 / 0.000 / 0.000`). |

---

## 2. `V3_DEV` `200M` Results (`1,000` Paired Deals Each, `1100000–1100999`)

| Copy | Recipe | Training Seed | Wins (of 1,000) | Eval Win % | Wilson 95% CI | Train Win % (190–200M) | Mean Blinds | Shop-Only Sell/g | Shop+Pack Sell/g | Buy/g | Reroll/g | JM/g | JM Undos | JM Cap Hits | HM/g | Tarot/g | Best-Order % | Rescued Losses | `lost_blind_extra` | Max Extra | Lost Blinds `> 10` |
|---|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `v3_synergy_compact_s1` | Champion (off) | 1 | 481 | 48.10% | [45.02, 51.20] | 44.80% | 15.06 | 3.871 | 3.945 | 7.42 | 11.79 | 2.95 | 0 | 0 | 0.000 | 0.44 | 78.7% | 23 | 0.403 | 18 | 2 |
| `v3_synergy_compact_s2` | Champion (off) | 2 | 429 | 42.90% | [39.87, 45.99] | 43.44% | 14.24 | 4.279 | 4.391 | 7.68 | 11.14 | 2.66 | 0 | 0 | 0.000 | 0.53 | 76.4% | 34 | 1.152 | 24 | 23 |
| `v3_synergy_compact_s3` | Champion (off) | 3 | 434 | 43.40% | [40.36, 46.49] | 42.82% | 14.62 | 4.046 | 4.058 | 7.31 | 10.90 | 3.19 | 0 | 0 | 0.000 | 0.37 | 74.0% | 37 | 2.413 | 18 | 31 |
| **`v3_anneal_200m_s7`** | **Annealed (`30M->0`)** | **7** | **441** | **44.10%** | **[41.05, 47.19]** | **43.92%** | **15.25** | **4.133** | **4.148** | **7.57** | **9.12** | **3.60** | **0** | **0** | **0.000** | **0.42** | **77.6%** | **25** | **0.696** | **15** | **4** |
| **`v3_anneal_200m_s8`** | **Annealed (`30M->0`)** | **8** | **392** | **39.20%** | **[36.22, 42.26]** | **40.32%** | **14.33** | **4.324** | **4.336** | **7.74** | **11.61** | **4.62** | **1** | **0** | **0.000** | **0.32** | **75.2%** | **26** | **4.495** | **27** | **98** |
| **`v3_anneal_200m_s9`** | **Annealed (`30M->0`)** | **9** | **464** | **46.40%** | **[43.33, 49.50]** | **43.92%** | **15.44** | **4.407** | **4.421** | **7.82** | **10.71** | **3.26** | **1** | **0** | **0.000** | **0.34** | **76.0%** | **32** | **1.619** | **21** | **17** |

*(Raw best-order counts & incomplete skipped hands: `s1` `25,753 / 32,741` (`78.657%`, skip `15`), `s2` `23,602 / 30,895` (`76.394%`, skip `13`), `s3` `23,579 / 31,847` (`74.038%`, skip `20`), `s7` `25,926 / 33,390` (`77.646%`, skip `0`), `s8` `24,076 / 32,001` (`75.235%`, skip `5`), `s9` `25,634 / 33,707` (`76.049%`, skip `20`). Lost-blind extra step distributions `{0, 1–5, 6–10, >10}`: `s1` `464 / 43 / 10 / 2`, `s2` `488 / 26 / 34 / 23`, `s3` `330 / 124 / 81 / 31`, `s7` `470 / 62 / 23 / 4`, `s8` `275 / 119 / 116 / 98`, `s9` `380 / 83 / 56 / 17`.)*

### Recipe-Level Comparison (`3 × 1,000` Deals Per Recipe)

| Recipe | Copies | Mean Eval Win % | Sample SD (pp) | Mean Blinds | Delta vs Champion (pp) | Paired Deal-Level `t(999)` 95% CI (`p`) | Across-Copy Welch 95% CI (`df`, `p`) |
|---|---|---:|---:|---:|---:|---|---|
| `v3_synergy_compact` (champion) | `s1, s2, s3` | 44.80% | 2.87 | 14.64 | — | — | — |
| `v3_anneal_200m` | `s7, s8, s9` | 43.23% | 3.68 | 15.01 | -1.57 | `[-3.59, +0.45]` (`t = -1.522`, `p = 0.128`) | `[-9.22, +6.09]` (`df = 3.78`, `p = 0.594`) |

### Ante Boss Survival (`%` of `1,000` Deals) & Economy

| Copy | Ante 1 | Ante 2 | Ante 3 | Ante 4 | Ante 5 | Ante 6 | Ante 7 | Ante 8 (Win) | Skip/g | Median `$` A5 Shop | Median `$` A8 Shop | End Jokers |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `v3_synergy_compact_s1` | 98.4% | 96.3% | 94.9% | 93.4% | 87.7% | 79.2% | 66.5% | 48.1% | 5.83 | $55.0 | $84.0 | 5.32 |
| `v3_synergy_compact_s2` | 98.2% | 96.1% | 95.4% | 93.3% | 85.9% | 77.9% | 63.3% | 42.9% | 6.38 | $46.0 | $72.0 | 5.31 |
| `v3_synergy_compact_s3` | 98.2% | 96.5% | 95.7% | 93.4% | 86.5% | 77.0% | 63.1% | 43.4% | 6.03 | $47.0 | $75.0 | 5.30 |
| `v3_anneal_200m_s7` | 98.3% | 96.7% | 95.8% | 92.5% | 86.0% | 74.8% | 63.0% | 44.1% | 5.33 | $44.0 | $77.0 | 5.23 |
| `v3_anneal_200m_s8` | 98.1% | 96.0% | 95.2% | 91.8% | 85.3% | 74.7% | 61.4% | 39.2% | 6.03 | $49.0 | $69.0 | 5.26 |
| `v3_anneal_200m_s9` | 98.5% | 96.6% | 96.1% | 93.5% | 86.4% | 78.0% | 64.5% | 46.4% | 5.32 | $53.0 | $81.0 | 5.29 |

---

## 3. Frozen `200`-Deal `p >= 0.90` Confidence Probe (`1100000–1100199`, Exact FP32 PyTorch)

| Copy | Eval Wins on Probe Deals (of 200) | `p in [0.25, 0.50)` /g | `p in [0.50, 0.75)` /g | `p in [0.75, 0.90)` /g | `p >= 0.90` /g | Greedy JM Entries /g |
|---|---:|---:|---:|---:|---:|---:|
| `v3_synergy_compact_s1` | 95 | 0.350 | 0.260 | 0.195 | 2.645 | 3.115 |
| `v3_synergy_compact_s2` | 90 | 0.230 | 0.205 | 0.165 | 2.505 | 2.880 |
| `v3_synergy_compact_s3` | 94 | 0.410 | 0.270 | 0.220 | 2.460 | 2.995 |
| `v3_anneal_200m_s7` | 90 | 0.545 | 0.345 | 0.220 | 2.870 | 3.475 |
| `v3_anneal_200m_s8` | 84 | 0.610 | 0.465 | 0.300 | 3.720 | 4.550 |
| `v3_anneal_200m_s9` | 94 | 0.320 | 0.295 | 0.270 | 2.605 | 3.180 |

---

## 4. `0–200M` Training Telemetry (`v3_anneal_200m`, Strict `<= 200M` Step Cutoff)

### Optimization, Sell Floor (`0–30M` Active & `30–200M` Retention), and Late-Run Health

| Copy | `100–150M` `approx_kl` | `150–200M` `approx_kl` | Peak `approx_kl` | `150–200M` `explained_var` | `1–2M` Elig KL | `20–30M` Elig KL | Min `10M` `p_sell` (`30–200M`) | `190–200M` `p_sell` | Min `1M` `p_sell` (`30–200M`) | `150–200M` JM Sub-Step % | `190–200M` JM Sub-Step % | Med Steps/s (`time/fps`) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `v3_anneal_200m_s7` | 0.01329 | 0.00580 | 0.1160 | 0.770 | 0.01998 | 0.05341 | 0.10456 (`170M`) | 0.11366 | 0.08425 (`183M`) | 8.24% | 7.94% | 18,705 |
| `v3_anneal_200m_s8` | 0.01244 | 0.00606 | 0.2742 | 0.784 | 0.01237 | 0.04614 | 0.10713 (`180M`) | 0.11079 | 0.09170 (`188M`) | 10.35% | 11.36% | 18,655 |
| `v3_anneal_200m_s9` | 0.01151 | 0.00608 | 0.1253 | 0.777 | 0.00641 | 0.04847 | 0.10906 (`170M`) | 0.11303 | 0.07678 (`121M`) | 10.82% | 7.93% | 18,650 |

### Training Integrity Counters (`<= 200M` Cutoff)

| Copy | Last Logged Episodes (`<= 200M`) | Truncations | Dead Ends (Actual Steps) | Forced-Exit Windows (Peak) | Max JM Cap-Hit | Max HM Cap-Hit | Overflows |
|---|---:|---:|---|---|---:|---:|---:|
| `v3_anneal_200m_s7` | 1,608,546 | 0 | 2 (`134,176,718` & `160,233,172`, Ante 7 `pack_opening`) | 26 (`0.005`) | 0.025 | 0.005 | 0 |
| `v3_anneal_200m_s8` | 1,662,072 | 0 | 1 (`51,174,148`, Ante 8 `pack_opening`) | 31 (`0.005`) | 0.020 | 0.000 | 0 |
| `v3_anneal_200m_s9` | 1,615,593 | 0 | 1 (`14,846,255`, Ante 6 `pack_opening`) | 45 (`0.010`) | 0.010 | 0.000 | 0 |

*(Note: `v3_anneal_200m_s9` logged one final TB point just past `200M`: `1,616,127` episodes at step `200,006,109`.)*

---

## 5. Provenance, Runtime, and Power Summary

| Resource | Measured Value |
|---|---|
| Wall Clock | `2h 57m 06s` (`3 × 200M` parallel training, `02:11:32–05:08:38 IST`: `s7` `2h 55m 08s`, `s8` `2h 56m 43s`, `s9` `2h 57m 06s`) + `4m 16s` (`6 × 1,000` `V3_DEV` eval + `ao_check` + `finalize`, `05:09:03–05:13:19 IST`) + `2m 15s` (`6 × 200` exact-FP32 PyTorch probe, `05:13:19–05:15:34 IST`) |
| Power | All `26` recorded `pmset -g log` summaries during `02:11–04:48 IST` reported `Using AC(Charge: 90)` with `0` recorded battery transitions, sleep, or wake events; `launch_log.tsv` recorded `AC Power 90%` at `05:09` and `05:13 IST` |
| Disk Usage | Settled `du -sk`: `605.2 MiB` (`3` runs: `204,792 + 209,364 + 205,596 KiB`, holding `50M / 100M / 150M / final` checkpoints) + `51.0 MiB` (`eval_v3_dev_200m`, `52,208 KiB`, compressed from `1,303.8 MB` to `53.4 MB` by `finalize_panel.py`); `164 GiB` free on `/` at eval completion |
| SHA-256 Pins | `pin == disk == ledger` verified for all `6` models (`s7`: `efb0e2c7…`, `s8`: `edc2fde9…`, `s9`: `f68f3d93…`, `s1`: `90982357…`, `s2`: `9b2c0d73…`, `s3`: `12c99da4…`); pinned `_native.abi3.so` `e1001479…`; `scripts_dirty = False`, `native_dirty = False` |
| `ao_check.py` | **PASS** (`V3`: `6` jobs, `6,000` games, `0` firings, `0` reorder events, `0` scripted games) |

### Full SHA-256 Model Pins (`eval_v3_dev_200m/v3_eval.json`)

| Copy | SHA-256 | Disk Match | Ledger Match |
|---|---|---|---|
| `v3_synergy_compact_s1` | `909823578d031efb2b94e76c1000bfd352f4151966a5b8dc0dc79678e1ad2ab4` | True | True |
| `v3_synergy_compact_s2` | `9b2c0d73c5cdcd6205534df6068520bc32c53d454470fda562862f03ec176f88` | True | True |
| `v3_synergy_compact_s3` | `12c99da491a98912e1b085d51d879e6cf6599a549e5577a5028e794abed80cd9` | True | True |
| `v3_anneal_200m_s7` | `efb0e2c7e17545f32cd710d77032ce62ca9cec237958008d2dc45dcc2e49a75d` | True | True |
| `v3_anneal_200m_s8` | `edc2fde953cd58946d093c7e3c5556890cfd481e8055883c7eabac97dce14012` | True | True |
| `v3_anneal_200m_s9` | `f68f3d931778a8bbabaa22b438c8f9326fb5dd4ff6c466362f4947304219cbe0` | True | True |
