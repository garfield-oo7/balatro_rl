# `v3_capacity_lr_screen` Readout: Paired `50M` Capacity + LR-Scaling Screen (`V3_DEV`)

- **Date:** 29 Dec 2026 (overnight Option 3 — Phase 1 of 2, owner-approved; readout reconciled after independent raw-artifact audits by GPT-6.3 Astra and Claude Opus 5.6)
- **Branch & staged commit:** `v3-capacity-sell-anneal` (`39443bc8f8edd775660aef0eb7ebd227ca32434a`, zero code changes relative to `7eec9206`; `scripts_dirty = False`, `native_dirty = False`)
- **Pinned native module:** `_native.abi3.so` SHA-256 `e1001479297e28a14b0738d09daafc873ae4138e670d75cf0c21e004b5a91592`
- **Training precision flags:** `BALATRO_METAL_NA=1 BALATRO_METAL_FAST_SILU=0 BALATRO_AMX_FAST_SILU=0 BALATRO_METAL_FAST_TANH=0 BALATRO_AMX_FAST_TANH=0`
- **Evaluation precision flags:** `BALATRO_AMX_FAST_SILU=0 BALATRO_AMX_FAST_TANH=0 --fast-amx` (recorded in both `eval_v3_dev_50m.log` header and `launch_log.tsv`)
- **Confirmatory isolation:** **`V3_CONF_1` (`1200000–1200999`) and `V3_CONF_2` (`1300000–1300999`) were not evaluated or created by this screen.** Standing pure-RL champion remains `v3_synergy_compact` (`200M`, `44.80%` `V3_DEV` / `44.53%` `V3_CONF_1`).

---

### Plain-Language Takeaway

This paired `50M` falsification screen closed the `256/128` width branch decisively and verified `128/64` + linearly annealed sell floor on healthy `seed 5`. Because `powerd` recorded a 69-second adapter disconnect (with Low Power Mode active) during early training, **the preregistered L3 continuous-AC clause was not met**, so Phase 2 launch (`v3_anneal_200m`, `3 × 200M`) is **escalated to the owner for an explicit L3 waiver** per the frozen gate in `design.md` §4 (both independent auditors verified all raw results and recommended waiving and launching `128/64` annealed):

1. **Halving the initial learning rate on `256/128` from `3e-4` to `1.5e-4` (schedule `1.5e-4 -> 1.5e-5`) normalized PPO optimization (`approx_kl` dropped `2.95×` / `2.98×` to `0.0090–0.0093`, zero logged spikes), but `256/128` still trailed `128/64` annealed on both training seeds (`12.05%` vs `17.90%`, `-5.85 pp` two-seed mean).**
   - On `seed 4`, `s4_cap256_lr15e5` recovered **`+6.20 pp`** over `256/128 @ 3e-4` (`13.40%` vs `7.20%`, paired `t(999) = +5.091`, `p = 4.25e-7`, `107 / 45`), but still lost to seed-matched `s4_sellanneal` (`18.50%`) by **`-5.10 pp`** (`p = 2.16e-4`, `70 / 121`), with elevated joker-move undos (`180` vs `5`), `8` eval cap hits, and `lost_blind_extra = 0.583` (`max = 72`, `11` lost blinds `> 10`).
   - On `seed 5`, `s5_cap256_lr15e5` scored **`10.70%`** — failing **L1** even against `256/128 @ 3e-4` (`-1.30 pp` vs `12.00%`, `p = 0.281`, `66 / 79`) and losing to `s5_sellanneal` (`17.30%`) by **`-6.60 pp`** (`p = 4.17e-7`, `53 / 119`). Its joker-move policy failed to emerge (`0.01` JM/g, `0.000/g` `p >= 0.90` entries on the 200-deal probe, `69.2%` best-order share, `61` rescued losses).
   - **Conclusion on width:** At `50M`, `256/128` is both slower (`~11.0k` vs `~16.2k` steps/s) and substantially weaker than `128/64` even with clean `0.009` `approx_kl`. Under the preregistered promotion gate, `256/128` is **not promoted**.
2. **`s5_sellanneal` (`128/64` + linearly annealed sell floor `0.04 -> 0.0` over `30M`, `g = 0.997`) passed healthy-seed verification (`L2`) cleanly and led the 8-copy panel in mean blinds (`13.82`) and Ante 5–7 survival (`76.1% / 59.1% / 38.3%`).**
   - `s5_sellanneal` scored **`17.30%`** (`173 / 1,000`, Wilson `[15.08%, 19.77%]`), **`+0.80 pp`** above `s5` control (`16.50%`, paired 95% CI `[-1.82, +3.42]`, `p = 0.549`, `93 / 85`), with top-level shop `SellJoker/g = 4.367` (`4.681` shop+pack), best-order **`77.4%`** (`26,773 / 34,573`, `5` skipped incomplete), `lost_blind_extra = 0.164` (`max = 7`, `0` > `10`), `3` undos, `0` eval cap hits, and `2.305/g` `p >= 0.90` confident joker moves on the 200-deal probe.
   - Post-`30M` `diag/p_sell_full_shop` showed **no sustained collapse**: `30–40M` mean `0.1609`, `40–50M` mean `0.1384`, and every `1M` window mean in `30–50M` `>= 0.1092` (minimum `1M` mean `0.10919` at `49–50M`; under strict `<= 50M` cutoff, `28 / 265` individual logged points dipped `< 0.10`, minimum `0.03917` at `48.4M`, reported separately).
   - Across both tested seeds (`{s4, s5}`), `128/64` annealed averages **`17.90%`** (`18.50%` / `17.30%`) vs `10.85%` (`5.20%` / `16.50%`) for `128/64` off — passing **L2** and all evaluation/code integrity clauses of **L3**, with Phase 2 launch (`v3_anneal_200m`, `3 × 200M`) awaiting explicit owner waiver of the 69-second adapter disconnect.

---

## 1. Preregistered Criteria & Promotion Verdict (`design.md` §4)

| Criterion | Outcome | Evidence & Qualifications |
|---|---|---|
| **L1** (`256/128 @ 1.5e-4` KL normalization & LR recovery) | **FAIL (KL normalized, `s5` win-rate recovery failed)** | Logged `20–50M` `train/approx_kl` normalized cleanly on both lanes (`0.00904` on `s4_cap256_lr15e5`, max `0.0214`; `0.00933` on `s5_cap256_lr15e5`, max `0.0176`; `0` logged spikes `> 0.5` over `0–50M`, sampled every 10 rollouts). `s4_cap256_lr15e5` beat `s4_cap256_sellanneal` (`+6.20 pp`, `p = 4.25e-7`), **but `s5_cap256_lr15e5` trailed `s5_cap256_sellanneal` (`-1.30 pp`, `p = 0.281`)** and lost joker-move activity (`0.01` JM/g, `69.2%` best order). |
| **L2** (`s5_sellanneal` healthy-seed verification) | **PASS** | `V3_DEV = 17.30%` (`>= 15.0%` bar; `+0.80 pp` vs `s5` ctrl `16.50%`, `p = 0.549`); shop-only `SellJoker/g = 4.367` (`>= 3.0`); no sustained post-`30M` collapse (`30–40M` mean `0.1609`, `40–50M` mean `0.1384`, min `1M` mean `0.10919`, all `>= 0.10`; strict `<= 50M` pointwise dips `< 0.10`: `28 / 265` points, min `0.03917` at `48.4M`). |
| **L3** (Integrity & continuous AC power) | **AC-power clause NOT met; integrity clauses PASS** | **Evaluation (`8,000` games):** `ao_check = PASS` (`0` firings, `0` reorders, `0` scripted games), `0` forced exits / truncations / dead ends / masked actions / overflows / unexplained score mismatches / joker-order self-check mismatches (`529` known view-related score differences; `s5_sellanneal` had `5` hands skipped as incomplete in joker-order check, `0` on the other 7 copies); `scripts_dirty = False`, `native_dirty = False`, `pin == disk == ledger` across all 8 models; initial `train/learning_rate` verified at `1.4997e-4` (Lanes 1–2) and `2.9994e-4` (Lane 3). **AC-power clause NOT met:** `powerd` / `pmset -g log` recorded a confirmed adapter disconnect with Low Power Mode active from `00:32:45` to `00:33:54 IST` (`69s`, charge `90%`, zero sleep/wake events, continuous `Using AC(Charge: 90)` thereafter through `01:53 IST`); no evidence of impact on step-indexed schedules or evaluation integrity. **Training exceptions disclosed:** `1` training `pack_opening` dead end on `s5_cap256_lr15e5` (Ante 2, actual step `10,900,004`, first TB log `10,905,174`; `0` on `s4_cap256_lr15e5` and `s5_sellanneal`); nonzero `run/forced_exits` windows (`12 / 21 / 4`, peak `0.005 / 0.010 / 0.005`); training `move/cap_hits` max `0.115 / 0.000 / 0.015`, `hand_move/cap_hits` max `0.000` on all 3 lanes. First probe run (`01:46:13–01:47:21`) used wrong action index `2304` and was overwritten by clean rerun (`probe_200_50m_3new_fixed`, `01:51:57–01:52:56`, verified by independent rerun). |
| **Phase 2 Promotion Decision** | **ESCALATED TO OWNER (awaiting L3 AC-power waiver)** | `256/128 @ 1.5e-4` failed **L1** and trailed `128/64` annealed by `-5.85 pp` on the `{s4, s5}` mean (`12.05%` vs `17.90%`, missing the `+1.50 pp` bar). **L2** and all evaluation/code integrity clauses of **L3** passed, supporting promotion of `128/64 @ 3e-4 -> 3e-5` + linearly annealed sell floor (`0.04 -> 0.0` over `30M`, `g = 0.997`) to Phase 2 (`v3_anneal_200m`, seeds `7, 8, 9`), **paused for explicit owner waiver of the 69-second L3 AC-power disconnect** per frozen `design.md` §4. |

---

## 2. `V3_DEV` `50M` Results (`1,000` Paired Deals Each, `1100000–1100999`)

| Copy | Role | Training Seed | Width | LR (`300M` Horizon) | Sell Prior | Wins (of 1,000) | Win % | Wilson 95% CI | Mean Blinds | Shop-Only Sell/g | Shop+Pack Sell/g | Buy/g | Reroll/g | JM/g | JM Undos | JM Cap Hits | HM/g | Tarot/g | Best-Order % | Rescued Losses | `lost_blind_extra` | Max Extra | Lost Blinds `> 10` |
|---|---|---:|---|---|---|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `v3_synergy_compact_300m_s4` | Archived ctrl | 4 | 128/64 | 3.0e-4 | Off | 52 | 5.20% | [3.99, 6.76] | 11.70 | 0.006 | 0.006 | 4.29 | 4.33 | 1.74 | 5 | 0 | 0.000 | 0.66 | 80.6% | 23 | 0.139 | 6 | 0 |
| **`s4_sellanneal`** | **Archived ref** | **4** | **128/64** | **3.0e-4** | **Lin 0.04->0 (30M)** | **185** | **18.50%** | **[16.22, 21.03]** | **12.26** | **4.526** | **4.948** | **7.74** | **8.99** | **2.80** | **5** | **0** | **0.000** | **0.69** | **75.9%** | **40** | **0.086** | **6** | **0** |
| `s4_cap256_sellanneal` | Archived ref | 4 | 256/128 | 3.0e-4 | Lin 0.04->0 (30M) | 72 | 7.20% | [5.76, 8.97] | 11.63 | 3.262 | 3.555 | 6.43 | 7.28 | 4.65 | 5 | 0 | 0.000 | 0.23 | 79.9% | 23 | 0.039 | 3 | 0 |
| `s4_cap256_lr15e5` | **Lane 1** | 4 | 256/128 | 1.5e-4 | Lin 0.04->0 (30M) | 134 | 13.40% | [11.43, 15.65] | 13.03 | 3.948 | 3.985 | 6.70 | 8.55 | 3.71 | 180 | 8 | 0.000 | 0.39 | 77.0% | 26 | 0.583 | 72 | 11 |
| `v3_synergy_compact_300m_s5` | Archived ctrl | 5 | 128/64 | 3.0e-4 | Off | 165 | 16.50% | [14.33, 18.93] | 13.16 | 4.262 | 4.655 | 7.45 | 10.03 | 5.58 | 4 | 0 | 0.014 | 0.28 | 77.0% | 31 | 0.066 | 9 | 0 |
| **`s5_sellanneal`** | **Lane 3** | **5** | **128/64** | **3.0e-4** | **Lin 0.04->0 (30M)** | **173** | **17.30%** | **[15.08, 19.77]** | **13.82** | **4.367** | **4.681** | **7.51** | **9.31** | **3.40** | **3** | **0** | **0.000** | **0.25** | **77.4%** | **30** | **0.164** | **7** | **0** |
| `s5_cap256_sellanneal` | Archived ref | 5 | 256/128 | 3.0e-4 | Lin 0.04->0 (30M) | 120 | 12.00% | [10.13, 14.16] | 11.76 | 3.440 | 3.505 | 6.36 | 7.99 | 4.33 | 4 | 0 | 0.000 | 0.67 | 78.5% | 37 | 0.113 | 6 | 0 |
| `s5_cap256_lr15e5` | **Lane 2** | 5 | 256/128 | 1.5e-4 | Lin 0.04->0 (30M) | 107 | 10.70% | [8.93, 12.77] | 11.47 | 3.227 | 3.384 | 6.51 | 9.19 | 0.01 | 0 | 0 | 0.002 | 0.54 | 69.2% | 61 | 0.045 | 5 | 0 |

*(All 5 archived copies reproduced their exact prior `V3_DEV` counts bit-for-bit in this single 8-copy panel. `Best-Order %` is computed directly from raw searched hand counts: `s4_cap256_lr15e5` `24,018 / 31,204 = 76.971%`, `s5_sellanneal` `26,773 / 34,573 = 77.439%` with `5` incomplete hands skipped, `s5_cap256_lr15e5` `19,971 / 28,869 = 69.178%`. Lost-blind extra step distributions `{0, 1–5, 6–10, >10}`: `s4_cap256_lr15e5` `802 / 44 / 9 / 11`, `s5_cap256_lr15e5` `877 / 16 / 0 / 0`, `s5_sellanneal` `782 / 36 / 9 / 0`.)*

### Ante Boss Survival (`%` of `1,000` Deals) & Economy

| Copy | Ante 1 | Ante 2 | Ante 3 | Ante 4 | Ante 5 | Ante 6 | Ante 7 | Ante 8 (Win) | Skip/g | Median `$` A5 Shop | Median `$` A8 Shop | End Jokers |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `v3_synergy_compact_300m_s4` | 96.9% | 92.4% | 90.5% | 81.2% | 59.8% | 34.9% | 14.5% | 5.2% | 4.15 | $37.0 | $59.0 | 4.85 |
| `s4_sellanneal` | 97.7% | 94.5% | 92.7% | 87.3% | 75.5% | 58.0% | 37.6% | 18.5% | 6.00 | $38.0 | $43.0 | 5.06 |
| `s4_cap256_sellanneal` | 93.4% | 89.1% | 86.2% | 77.9% | 58.5% | 37.6% | 19.4% | 7.2% | 3.94 | $31.0 | $45.0 | 4.59 |
| `s4_cap256_lr15e5` | 97.2% | 95.1% | 93.2% | 87.6% | 72.1% | 53.5% | 31.4% | 13.4% | 4.78 | $32.0 | $38.0 | 4.98 |
| `v3_synergy_compact_300m_s5` | 96.7% | 94.2% | 92.3% | 86.6% | 73.6% | 55.3% | 33.3% | 16.5% | 4.75 | $35.0 | $27.0 | 4.95 |
| **`s5_sellanneal`** | **98.1%** | **95.1%** | **93.6%** | **88.5%** | **76.1%** | **59.1%** | **38.3%** | **17.3%** | **4.61** | **$31.5** | **$28.5** | **5.05** |
| `s5_cap256_sellanneal` | 95.5% | 91.5% | 88.8% | 83.3% | 66.6% | 45.5% | 26.4% | 12.0% | 5.04 | $25.0 | $36.0 | 4.84 |
| `s5_cap256_lr15e5` | 97.2% | 92.7% | 90.3% | 84.7% | 70.1% | 48.7% | 26.3% | 10.7% | 5.67 | $28.0 | $15.0 | 4.94 |

### Paired `t(999)` Deal-Level Comparisons (`1,000` Shared `V3_DEV` Deals)

| Comparison | Factor Isolated | Delta (pp) | Paired 95% CI (pp) | `t(999)` | Two-Sided `p` (`t(999)`) | Won / Lost Paired |
|---|---|---:|---|---:|---:|---:|
| `s4_cap256_lr15e5` vs `s4_cap256_sellanneal` | LR `1.5e-4` vs `3e-4` on `256/128` (`seed 4`) | +6.20 | [+3.81, +8.59] | +5.091 | 4.25e-7 | 107 / 45 |
| `s5_cap256_lr15e5` vs `s5_cap256_sellanneal` | LR `1.5e-4` vs `3e-4` on `256/128` (`seed 5`) | -1.30 | [-3.66, +1.06] | -1.080 | 0.281 | 66 / 79 |
| `s4_cap256_lr15e5` vs `s4_sellanneal` | `256/128 @ 1.5e-4` vs `128/64 @ 3e-4` (`seed 4`, both annealed) | -5.10 | [-7.79, -2.41] | -3.714 | 2.16e-4 | 70 / 121 |
| `s5_cap256_lr15e5` vs `s5_sellanneal` | `256/128 @ 1.5e-4` vs `128/64 @ 3e-4` (`seed 5`, both annealed) | -6.60 | [-9.14, -4.06] | -5.095 | 4.17e-7 | 53 / 119 |
| `s5_sellanneal` vs `s5` control | Annealed sell floor vs off on `128/64` (`seed 5`) | +0.80 | [-1.82, +3.42] | +0.599 | 0.549 | 93 / 85 |
| `s4_cap256_lr15e5` vs `s4` control | Combined `256/128 @ 1.5e-4` + anneal (`seed 4`) | +8.20 | [+5.99, +10.41] | +7.265 | 7.52e-13 | 108 / 26 |
| `s5_cap256_lr15e5` vs `s5` control | Combined `256/128 @ 1.5e-4` + anneal (`seed 5`) | -5.80 | [-8.32, -3.28] | -4.518 | 6.99e-6 | 55 / 113 |

---

## 3. Frozen `200`-Deal `p >= 0.90` Confidence Probe (`1100000–1100199`, Exact FP32 PyTorch)

| Copy | Eval Wins on Probe Deals (of 200) | `p in [0.25, 0.50)` /g | `p in [0.50, 0.75)` /g | `p in [0.75, 0.90)` /g | `p >= 0.90` /g | Greedy JM Entries /g |
|---|---:|---:|---:|---:|---:|---:|
| `s4_cap256_lr15e5` | 27 | 1.060 | 1.010 | 0.855 | 1.870 | 3.870 |
| `s5_cap256_lr15e5` | 22 | 0.020 | 0.000 | 0.000 | 0.000 | 0.000 |
| `s5_sellanneal` | 37 | 0.640 | 0.545 | 0.450 | 2.305 | 3.360 |

---

## 4. `0–50M` Training Telemetry (Strict `<= 50M` Step Cutoff)

### Optimization Health, Sell Floor, and `40–50M` Outcomes

| Copy | Initial `train/lr` | `20–50M` `approx_kl` | Peak `approx_kl` (`0–50M`) | `20–50M` `clip_fraction` | `40–50M` `explained_variance` | `30–40M` `p_sell_full_shop` | `40–50M` `p_sell_full_shop` | Post-`30M` Min `1M` Mean | Post-`30M` Points `< 0.10` (`<= 50M`, Min) | `40–50M` Train Win % | `40–50M` Sells/g | Med Steps/s (`time/fps`, `<= 50M`) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|
| `s4_cap256_lr15e5` | `1.4997e-4` | 0.00904 | 0.0214 | 0.0592 | 0.784 | 0.1531 | 0.1458 | 0.1257 | `34 / 253` (`0.04848`) | 6.90% | 3.80 | 11,037 |
| `s5_cap256_lr15e5` | `1.4997e-4` | 0.00933 | 0.0176 | 0.0602 | 0.788 | 0.1929 | 0.1476 | 0.1101 | `32 / 249` (`0.05674`) | 6.32% | 3.63 | 11,033 |
| `s5_sellanneal` | `2.9994e-4` | 0.01131 | 0.0170 | 0.0640 | 0.766 | 0.1609 | 0.1384 | 0.1092 | `28 / 265` (`0.03917`) | 9.75% | 3.57 | 16,161 |

### Eligible-Row `sell_prior_kl` Decomposition (`0–30M`) & Training Integrity

| Copy | `1–2M` Elig Frac | `20–30M` Elig Frac | `1–2M` Elig KL | `20–30M` Elig KL | `40–50M` JM Sub-Step % | Last Logged Episodes (`<= 50M`) | Truncations | Dead Ends (Actual Step) | Forced-Exit Windows (Peak) | Max JM Cap-Hit | Max HM Cap-Hit | Overflows |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|
| `s4_cap256_lr15e5` | 9.93% | 11.74% | 0.00934 | 0.03536 | 4.19% | 507,687 | 0 | 0 | 12 (`0.005`) | 0.115 | 0.000 | 0 |
| `s5_cap256_lr15e5` | 9.29% | 11.43% | 0.00658 | 0.02705 | 1.20% | 539,327 | 0 | 1 (`10,900,004`, Ante 2 `pack_opening`) | 21 (`0.010`) | 0.000 | 0.000 | 0 |
| `s5_sellanneal` | 9.09% | 12.51% | 0.01077 | 0.04382 | 7.82% | 522,872 | 0 | 0 | 4 (`0.005`) | 0.015 | 0.000 | 0 |

*(Note: Final TensorBoard episode totals just past `50M` were `540,046` at step `50,002,959` for `s5_cap256_lr15e5` and `523,448` at step `50,000,687` for `s5_sellanneal`.)*

---

## 5. Provenance, Runtime, and Power Summary

| Resource | Measured Value |
|---|---|
| Wall Clock | `70m 51s` (`3 × 50M` parallel training, `00:30:02–01:40:53 IST`: `s5_sellanneal` `51m 26s`, `s5_cap256_lr15e5` `70m 39s`, `s4_cap256_lr15e5` `70m 51s`) + `4m 33s` (`8 × 1,000` `V3_DEV` eval + `ao_check` + `finalize`, `01:41:40–01:46:13 IST`) + `59s` (fixed `3 × 200` probe, `01:51:57–01:52:56 IST`; superseded first probe `01:46:13–01:47:21` was overwritten and logged in `launch_log.tsv`) |
| Power | `powerd` / `pmset -g log` recorded a confirmed adapter disconnect with Low Power Mode active from `00:32:45` to `00:33:54 IST` (`69s`, charge `90%`, zero sleep/wake events), followed by continuous `Using AC(Charge: 90)` through `01:53 IST` (**L3 continuous-AC clause not met; escalated to owner for waiver**) |
| Disk Usage | `349.7 MiB` (`3` runs: `132,100 + 134,700 + 91,296 KiB`) + `60.9 MiB` (`eval_v3_dev_50m`, `62,336 KiB`, compressed from `1,495.5 MB` to `63.7 MB` by `finalize_panel.py`); `173 GiB` free on `/` |
| SHA-256 Pins | `pin == disk == ledger` verified for all `8` models (`s4_cap256_lr15e5`: `97525960…`, `s5_cap256_lr15e5`: `67c220b0…`, `s5_sellanneal`: `ce22869a…`, plus all `5` archived refs); pinned `_native.abi3.so` `e1001479…`; `scripts_dirty = False`, `native_dirty = False` |
| `ao_check.py` | **PASS** (`V3`: `8` jobs, `8,000` games, `0` firings, `0` reorder events, `0` scripted games) |
