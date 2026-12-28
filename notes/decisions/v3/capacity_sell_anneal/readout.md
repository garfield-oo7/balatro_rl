# `v3_capacity_sell_anneal` Readout: Paired `50M` Falsification Screen (`V3_DEV`)

- **Date:** 28 Dec 2026
- **Branch & staged commit:** `v3-capacity-sell-anneal` (`7eec9206be4e1387bd160f383c67d00a1d916b12`, branched cleanly from `origin/main` `7772b50e`; `scripts_dirty = False`, `native_dirty = False`; readout reconciled after independent raw-artifact audits by GPT-6.3 Astra and Claude Opus 5.6)
- **Pinned native module:** `_native.abi3.so` SHA-256 `e1001479297e28a14b0738d09daafc873ae4138e670d75cf0c21e004b5a91592`
- **Training precision flags:** `BALATRO_METAL_NA=1 BALATRO_METAL_FAST_SILU=0 BALATRO_AMX_FAST_SILU=0 BALATRO_METAL_FAST_TANH=0 BALATRO_AMX_FAST_TANH=0`
- **Evaluation precision flags:** `BALATRO_AMX_FAST_SILU=0 BALATRO_AMX_FAST_TANH=0 --fast-amx` (recorded in both `eval_v3_dev_50m.log` header and `launch_log.tsv`)
- **Confirmatory isolation:** **`V3_CONF_1` (`1200000–1200999`) and `V3_CONF_2` (`1300000–1300999`) were not evaluated or created by this screen.** Standing pure-RL champion remains `v3_synergy_compact` (`200M`, `44.80%` `V3_DEV` / `44.53%` `V3_CONF_1`).

---

### Plain-Language Takeaway

This paired `50M` falsification screen delivered two crisp, actionable findings:

1. **Linearly annealing the sell floor (`0.04 -> 0.0` over `30M`) removed the penalty after `30M`, preserved shop selling through `50M` without sustained relapse, and scored `18.50%` on `seed 4` (`V3_DEV`, highest `50M` copy recorded so far, though not statistically separated from constant floor or `s5`).**
   - **`s4_sellanneal` (`128/64`, `g = 0.997`)** scored **`18.50%`** (`185 / 1,000`, Wilson 95% CI `[16.22%, 21.03%]`): **`+13.30 pp`** above control `s4 @ 50M` (`5.20%`, paired `t(999) = +10.277`, `p = 1.28e-23`, `159 / 26` paired), **`+1.60 pp`** above constant `s4_sellfloor` (`16.90%`, paired 95% CI `[-1.09, +4.29]`, `p = 0.243`, `102 / 86`), and `+2.00 pp` above healthy control `s5 @ 50M` (`16.50%`, paired 95% CI `[-0.80, +4.80]`, `p = 0.161`, `112 / 92`; also `3` wins above archived `s5_sellfloor_g995`'s `18.20%`). It led every copy in this 6-copy `50M` panel at Antes 5–8 (`75.5%` / `58.0%` / `37.6%` / `18.5%`; archived `s5_sellfloor_g995` was slightly higher at Antes 5–6 with `76.2%` / `58.4%`), kept `lost_blind_extra = 0.086` (`max = 6`, `0` lost blinds `> 10`, `11.2×` lower than `s4_sellfloor`'s `0.965` at the same `g = 0.997`), and kept top-level shop `SellJoker/g = 4.526` (`4.948` shop+pack). After `train/sell_prior_coef` reached `0.0` at `30M`, window means of `diag/p_sell_full_shop` showed no sustained relapse (`0.1625` in `30–40M`, `0.1504` in `40–50M`, minimum `1M` mean `0.1290`), although `29 / 264` individual logged points dipped below `0.10` (min `0.04636` at step `36.6M`). **Tradeoffs:** compared with `s4_sellfloor`, `s4_sellanneal` made fewer joker moves (`2.80` vs `4.82/g`), fewer `p >= 0.90` confident moves (`2.16` vs `3.72/g`), and had the lowest best-order share in this 6-copy panel (`75.9%` vs `76.8%` on `s4_sellfloor` and `77.0%` on `s5` ctrl). Because this is one rescued training seed (`seed 4`) and the `+1.60 pp` lead over constant floor is not statistically significant (`p = 0.243`), the result supports multi-seed replication rather than proving superiority over constant floor.
   - **Eligible-row `sell_prior_kl` decomposition (`0–30M`):** In the annealed run (`s4_sellanneal`), the `0–30M` KL climb was driven mostly by higher per-eligible-row KL (**`6.3×`**, `0.01016` at `1–2M` -> `0.06399` at `20–30M`, reaching `0.07734` at its final active log `30.05M`), not higher eligible-row share (**`1.26×`**, `9.54% -> 11.98%`). Annealing removed the penalty at `30M` (stopping KL logging) rather than stopping the `0–30M` KL climb — indeed, `s4_sellanneal`'s `20–30M` batch-mean KL (`0.00777`) was `2.3×` higher than constant-floor `s4_sellfloor` (`0.00334`) as the weakening coefficient allowed lower sell probability (`s4_sellfloor` has no eligible-row logs for direct comparison). Whether the per-eligible-row KL rise comes specifically from late-game builds protecting core jokers remains a **hypothesis** (no ante- or joker-level KL breakdown was logged).
2. **Widening the compact network to `--trunk-width 256 --head-width 128` at unchanged `LR = 3e-4` regressed sharply where width was isolated on `seed 4`, and the combined `256/128` + annealed sell-floor recipe also regressed on `seed 5`.**
   - **`s4_cap256_sellanneal`** scored **`7.20%`** (**`-11.30 pp`** vs width-matched `s4_sellanneal`'s `18.50%`, paired `t(999) = -8.460`, `p = 9.41e-17`, `39 / 152` paired), cleanly falsifying `256/128` at `LR = 3e-4` on `seed 4`. On `seed 5`, **`s5_cap256_sellanneal`** scored **`12.00%`** (**`-4.50 pp`** vs `s5` control's `16.50%`, paired `t(999) = -3.460`, `p = 5.63e-4`, `63 / 108` paired; note `seed 5` changes width and the annealed sell floor together because no `128/64` annealed `seed 5` copy was run). Both wider copies still preserved shop selling (`3.262` and `3.440` shop-only sells/g), high best-order share (`79.9%` and `78.5%`), and confident joker moves (`3.50/g` at `p >= 0.90` on both).
   - **Optimization signature:** Despite `--compact-actor` cutting `256/128` from `4.49M` to `1.62M` parameters, `20–50M` `train/approx_kl` was **`2.360×` higher on `seed 4`** (`0.02662` vs `0.01128`) and **`2.303×` higher on `seed 5`** (`0.02784` vs `0.01209`; ratio of lane means **`2.331×`**), and `20–50M` `train/clip_fraction` was **`1.690×` higher on `seed 4`** (`0.1041` vs `0.0616`) and **`1.602×` higher on `seed 5`** (`0.1050` vs `0.0655`; ratio of lane means **`1.645×`**) — similar in magnitude to old non-compact `jm_silu_cap256`'s `2.33×` KL / `1.54×` clip ratios (measured over `50–150M`, a later window). In addition, `s4_cap256_sellanneal` had a single-step `approx_kl` spike to **`1.616`** at step `6,827,962` (returning to `0.015` on the next log), and `s5_cap256_sellanneal` peaked at `0.113` (`36.8M`, vs `0.031` peak on `s4_sellanneal`). This falsifies the hypothesis that `--compact-actor` alone stabilizes `256/128` at `LR = 3e-4`; while higher KL accompanies the regression rather than proving causation, testing a width-scaled lower learning rate (e.g. `LR = 1.5e-4 -> 1.5e-5`) is the natural next test if `256/128` is revisited.

---

## 1. Screen Criteria Verdicts (`design.md` §4)

| Criterion | Outcome | Evidence & Qualifications |
|---|---|---|
| **C1** (Annealed sell-floor & eligible-row decomposition, Lane 1 vs `s4` ctrl & `s4_sellfloor`) | **PASS on window means & eval outcomes; pointwise `>= 0.10` sub-condition NOT met** | In `s4_sellanneal`, `train/sell_prior_eligible_frac` (`9.54% -> 11.98%`, `1.26×`) vs `train/sell_prior_kl_eligible` (`0.01016 -> 0.06399`, `6.3×`; `0.07734` at `30.05M`) decomposes the `0–30M` KL climb; `train/sell_prior_coef` decays linearly `0.04 -> 0.0` at `30M` and holds `0.0` over `30–50M`; `diag/p_sell_full_shop` shows no sustained collapse (`30–40M` mean `0.1625`, `40–50M` mean `0.1504`, min `1M` mean `0.1290`), **but `29 / 264` individual logged points in `30–50M` dipped below `0.10` (min `0.04636` at step `36,602,553`)**; `V3_DEV` top-level shop `SellJoker/g = 4.526`; `V3_DEV` win rate **`18.50%`** (`+13.30 pp` vs `s4` ctrl, `p = 1.28e-23`; `+1.60 pp` vs `s4_sellfloor`, `p = 0.243`; `lost_blind_extra = 0.086`). Single rescued seed (`seed 4`), with lower joker-move rate (`2.80` vs `4.82/g`) and best-order share (`75.9%` vs `76.8%`). |
| **C2** (`256/128` compact capacity at `LR = 3e-4`, Lanes 2–3 vs Lane 1 & `s5` ctrl) | **FALSIFIED on width-isolated `seed 4`; combined recipe also regressed on `seed 5`** | Width-isolated `seed 4` regressed **`-11.30 pp`** (`7.20%` vs `18.50%`, `p = 9.41e-17`); combined `256/128` + annealed sell-floor on `seed 5` regressed **`-4.50 pp`** (`12.00%` vs `16.50%`, `p = 5.63e-4`; changes width and sell floor together). Both preserved shop selling (`3.26–3.44/g`), joker ordering (`79.9% / 78.5%`), and `p >= 0.90` confident moves (`3.50/g`), but showed higher `20–50M` `approx_kl` (`2.360×` on `s4`, `2.303×` on `s5`; ratio of means `2.331×`, plus a `1.616` spike at `6.83M` on `s4_cap256`) and higher `clip_fraction` (`1.690×` on `s4`, `1.602×` on `s5`; ratio of means `1.645×`). Falsifies `256/128` at `LR = 3e-4`; does not rule out `256/128` at a width-scaled lower LR (`1.5e-4`). |
| **C3** (Integrity) | **EVAL PASS; training exceptions disclosed** | **Evaluation (`6,000` games):** `0` forced exits, `0` truncations, `0` dead ends, `0` masked actions, `0` AO1 firings (`ao_check = PASS`), `0` move/hand-move ref overflows, `0` self-check mismatches (`s4_sellfloor` had `4` hands skipped as incomplete in the joker-order check; `0` on the other 5 copies); `scripts_dirty = False`, `native_dirty = False`, all 6 SHA-256 pins verified across disk/pin/ledger; continuous uninterrupted `AC Power` confirmed via `pmset -g log` (`0` battery events). **Training (`0–50M`):** `0` truncations, `0` overflows, `0` non-finite values; **disclosed exceptions:** `1` pack-opening dead end on `s4_sellanneal` (actual step `18,556,772`, first TB log `18,587,341`; `0` on `s4_cap256_sellanneal` and `s5_cap256_sellanneal`), nonzero `run/forced_exits` windows (`14 / 4 / 10`, peak rate `0.005` on all 3 lanes), training `move/cap_hits` max `0.045 / 0.005 / 0.010`, training `hand_move/cap_hits` max `0.000 / 0.005 / 0.000`, and a `1.616` single-step `approx_kl` spike on `s4_cap256_sellanneal` (`6.83M`). All three manifests used `--keep-ckpt-every 25000000` (more conservative than `50000000` in `design.md`, harmless). |

---

## 2. `V3_DEV` `50M` Results (`1,000` Paired Deals Each, `1100000–1100999`)

| Copy | Role | Seed | Width | Sell Prior | Wins / 1,000 | Win % | Wilson 95% CI | Blinds | Shop-Only Sell/g | Shop+Pack Sell/g | All-Phase Sell/g | Buy/g | Reroll/g | JM/g | JM Undos | JM Cap Hits | HM/g | Tarot/g | Best-Order % | Rescued Losses | `lost_blind_extra` | Max Extra | Lost Blinds `> 10` |
|---|---|---:|---|---|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `v3_synergy_compact_300m_s4` | Control | 4 | 128/64 | Off | 52 | 5.20% | [3.99, 6.76] | 11.70 | 0.006 | 0.006 | 0.060 | 4.29 | 4.33 | 1.74 | 5 | 0 | 0.000 | 0.66 | 80.6% | 23 | 0.139 | 6 | 0 |
| `s4_sellfloor` | Control | 4 | 128/64 | Const 0.04 | 169 | 16.90% | [14.70, 19.35] | 12.80 | 4.362 | 4.588 | 4.600 | 7.08 | 6.67 | 4.82 | 6 | 0 | 0.000 | 0.29 | 76.8% | 45 | 0.965 | 30 | 19 |
| **`s4_sellanneal`** | **Lane 1** | **4** | **128/64** | **Lin 0.04->0 (30M)** | **185** | **18.50%** | **[16.22, 21.03]** | **12.26** | **4.526** | **4.948** | **4.972** | **7.74** | **8.99** | **2.80** | **5** | **0** | **0.000** | **0.69** | **75.9%** | **40** | **0.086** | **6** | **0** |
| `s4_cap256_sellanneal` | Lane 2 | 4 | 256/128 | Lin 0.04->0 (30M) | 72 | 7.20% | [5.76, 8.97] | 11.63 | 3.262 | 3.555 | 3.577 | 6.43 | 7.28 | 4.65 | 5 | 0 | 0.000 | 0.23 | 79.9% | 23 | 0.039 | 3 | 0 |
| `v3_synergy_compact_300m_s5` | Control | 5 | 128/64 | Off | 165 | 16.50% | [14.33, 18.93] | 13.16 | 4.262 | 4.655 | 4.684 | 7.45 | 10.03 | 5.58 | 4 | 0 | 0.014 | 0.28 | 77.0% | 31 | 0.066 | 9 | 0 |
| `s5_cap256_sellanneal` | Lane 3 | 5 | 256/128 | Lin 0.04->0 (30M) | 120 | 12.00% | [10.13, 14.16] | 11.76 | 3.440 | 3.505 | 3.557 | 6.36 | 7.99 | 4.33 | 4 | 0 | 0.000 | 0.67 | 78.5% | 37 | 0.113 | 6 | 0 |

*(All 6 copies trained with `--jm-substep-gamma 0.997`. All 3 archived controls reproduced their exact `v3_sell_floor_screen` `V3_DEV` counts bit-for-bit in this single 6-copy panel. All 6 copies had `0` forced exits, `0` truncations, `0` dead ends, `0` masked actions, `0` AO1 firings, `0` move/hand-move overflows, and `0` self-check mismatches. `Best-Order %` is computed directly from raw hand counts (`s4_cap256_sellanneal`: `22,717 / 28,448 = 79.8545% -> 79.9%`); `s4_sellfloor` had `4` hands skipped as incomplete in the joker-order check, `0` on the other 5 copies.)*

### Ante Boss Survival (`%` of `1,000` Deals) & Economy

| Copy | Ante 1 | Ante 2 | Ante 3 | Ante 4 | Ante 5 | Ante 6 | Ante 7 | Ante 8 (Win) | Skip/g | Median `$` A5 Shop Entry | Median `$` A8 Shop Entry | End Jokers |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `v3_synergy_compact_300m_s4` | 96.9% | 92.4% | 90.5% | 81.2% | 59.8% | 34.9% | 14.5% | 5.2% | 4.15 | $37 | $59 | 4.85 |
| `s4_sellfloor` | 97.6% | 94.3% | 92.1% | 86.6% | 73.1% | 53.4% | 33.9% | 16.9% | 5.09 | $37 | $69 | 4.91 |
| **`s4_sellanneal`** | **97.7%** | **94.5%** | **92.7%** | **87.3%** | **75.5%** | **58.0%** | **37.6%** | **18.5%** | **6.00** | **$38** | **$43** | **5.06** |
| `s4_cap256_sellanneal` | 93.4% | 89.1% | 86.2% | 77.9% | 58.5% | 37.6% | 19.4% | 7.2% | 3.94 | $31 | $45 | 4.59 |
| `v3_synergy_compact_300m_s5` | 96.7% | 94.2% | 92.3% | 86.6% | 73.6% | 55.3% | 33.3% | 16.5% | 4.75 | $35 | $27 | 4.95 |
| `s5_cap256_sellanneal` | 95.5% | 91.5% | 88.8% | 83.3% | 66.6% | 45.5% | 26.4% | 12.0% | 5.04 | $25 | $36 | 4.84 |

### Paired `t(999)` Deal-Level Comparisons (`1,000` Shared `V3_DEV` Deals)

| Comparison | Factor Isolated | Delta (pp) | Paired 95% CI (pp) | `t(999)` | Two-Sided `p` | Won / Lost Paired |
|---|---|---:|---|---:|---:|---:|
| `s4_sellanneal` vs `s4` control | Annealed sell floor (`0.04->0`, `30M`) vs off (`seed 4`) | **+13.30** | [+10.76, +15.84] | +10.277 | 1.28e-23 | 159 / 26 |
| `s4_sellanneal` vs `s4_sellfloor` | Linear anneal (`30M->0`) vs constant `0.04` (`seed 4`) | **+1.60** | [-1.09, +4.29] | +1.167 | 0.243 | 102 / 86 |
| `s4_sellanneal` vs `s5` control | Cross-seed reference (`s4` annealed vs healthy `s5` ctrl) | +2.00 | [-0.80, +4.80] | +1.401 | 0.161 | 112 / 92 |
| `s4_cap256_sellanneal` vs `s4_sellanneal` | `256/128` vs `128/64` (`seed 4`, both annealed, `lr=3e-4`) | **-11.30** | [-13.92, -8.68] | -8.460 | 9.41e-17 | 39 / 152 |
| `s4_cap256_sellanneal` vs `s4` control | Combined `256/128` + annealed sell floor (`seed 4`) | +2.00 | [+0.06, +3.94] | +2.023 | 0.0433 | 59 / 39 |
| `s5_cap256_sellanneal` vs `s5` control | Combined `256/128` + annealed sell floor (`seed 5`) | **-4.50** | [-7.05, -1.95] | -3.460 | 5.63e-4 | 63 / 108 |

*(Single-copy paired `t(999)` tests measure deal-level reliability on fixed copies, not across-seed generalization.)*

---

## 3. Frozen `200`-Deal `p >= 0.90` Confidence Probe (`1100000–1100199`, Exact FP32 PyTorch)

| Copy | Eval Wins on Probe Deals (of 200) | `p in [0.25, 0.50)` /g | `p in [0.50, 0.75)` /g | `p in [0.75, 0.90)` /g | `p >= 0.90` /g | Greedy JM Entries /g |
|---|---:|---:|---:|---:|---:|---:|
| `v3_synergy_compact_300m_s4` *(ref)* | 11 | 0.665 | 0.425 | 0.265 | 0.780 | 1.530 |
| `s4_sellfloor` *(ref)* | 34 | 0.580 | 0.455 | 0.445 | 3.720 | 4.720 |
| **`s4_sellanneal`** | **40** | **0.410** | **0.300** | **0.280** | **2.160** | **2.770** |
| `s4_cap256_sellanneal` | 15 | 0.610 | 0.525 | 0.500 | 3.500 | 4.575 |
| `v3_synergy_compact_300m_s5` *(ref)* | 33 | 1.025 | 0.860 | 0.730 | 4.105 | 5.835 |
| `s5_cap256_sellanneal` | 28 | 0.610 | 0.445 | 0.405 | 3.500 | 4.380 |

*(Note: `p_025..p_ge_090` and `greedy_jm_entries_per_game` for the 3 new lanes come from `probe_200_50m.log` using exact FP32 PyTorch; reference rows come from `jobs/v3_sell_floor_screen/run/runs/logs/probe_200_50m.log` on the exact same SHA-256 models. `Eval Wins on Probe Deals` reports the `--fast-amx` win count on deals `1100000–1100199` from `eval_v3_dev_50m/results.json.gz`. Lost-blind extra step distributions `{0, 1–5, 6–10, >10}`: `s4_sellanneal` `785 / 29 / 1 / 0`, `s4_cap256_sellanneal` `908 / 20 / 0 / 0`, `s5_cap256_sellanneal` `837 / 42 / 1 / 0`.)*

---

## 4. `0–50M` Training Telemetry (Strict `<= 50M` Step Cutoff)

### `diag/p_sell_full_shop` Window Means & `40–50M` Outcomes (`0–50M`)

| Copy | `0–1M` | `1–2M` | `2–5M` | `5–10M` | `10–20M` | `20–30M` | `30–40M` | `40–50M` | `40–50M` Train Win % | `40–50M` Sells/g |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `s4` control | 0.0262 | **0.0023** | **0.0023** | **0.0026** | **0.0025** | **0.0011** | **0.0014** | **0.0018** | 2.27% | 0.12 |
| `s4_sellfloor` | 0.0371 | 0.0240 | 0.0550 | 0.2288 | 0.2081 | 0.1949 | 0.1775 | 0.1654 | 9.33% | 4.06 |
| **`s4_sellanneal`** | **0.0483** | **0.0214** | **0.0282** | **0.1730** | **0.2116** | **0.1843** | **0.1625** | **0.1504** | **11.08%** | **4.09** |
| `s4_cap256_sellanneal` | 0.0669 | 0.0870 | 0.2106 | 0.2205 | 0.2464 | 0.2057 | 0.1777 | 0.1561 | 4.04% | 3.08 |
| `s5` control | 0.0341 | 0.0320 | 0.0644 | 0.1602 | 0.1732 | 0.1415 | 0.1490 | 0.1358 | 10.15% | 3.62 |
| `s5_cap256_sellanneal` | 0.0483 | 0.0920 | 0.0988 | 0.1270 | 0.2436 | 0.2064 | 0.1719 | 0.1490 | 5.60% | 3.51 |

*(Individual logged `1–2M` minimum points for `diag/p_sell_full_shop`: `s4_sellanneal = 0.00420`, `s4_cap256_sellanneal = 0.02962`, `s5_cap256_sellanneal = 0.02005`, vs `s4` ctrl `0.00039`. Post-`30M` individual-point dips below `0.10`: `s4_sellanneal` `29 / 264` points, min `0.04636` at step `36,602,553`, min `1M` mean `0.1290`; `s4_cap256_sellanneal` `31 / 269` points, min `0.05015`, min `1M` mean `0.1173`; `s5_cap256_sellanneal` `39 / 270` points, min `0.05406`, min `1M` mean `0.1307`.)*

### Eligible-Row `sell_prior_kl` Decomposition (`0–30M` Active Annealing Window)

| Copy | Metric | `0–1M` | `1–2M` | `2–5M` | `5–10M` | `10–20M` | `20–30M` | `30–40M` | `40–50M` |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `s4_sellanneal` | `train/sell_prior_coef` | 0.03932 | 0.03798 | 0.03532 | 0.03003 | 0.02003 | 0.00666 | 0.00000 | 0.00000 |
| `s4_sellanneal` | `train/sell_prior_kl` (batch mean) | 0.00026 | 0.00096 | 0.00086 | 0.00092 | 0.00310 | 0.00777 | —* | — |
| `s4_sellanneal` | `train/sell_prior_eligible_frac` | 0.06767 | 0.09538 | 0.08217 | 0.08440 | 0.10103 | 0.11978 | —* | — |
| `s4_sellanneal` | **`train/sell_prior_kl_eligible`** | **0.00302** | **0.01016** | **0.01012** | **0.01029** | **0.03017** | **0.06399** | —* | — |
| `s4_cap256_sellanneal` | `train/sell_prior_eligible_frac` | 0.06649 | 0.06644 | 0.06686 | 0.08715 | 0.07137 | 0.08129 | —* | — |
| `s4_cap256_sellanneal` | `train/sell_prior_kl_eligible` | 0.00227 | 0.00219 | 0.00556 | 0.01005 | 0.01638 | 0.03770 | —* | — |
| `s5_cap256_sellanneal` | `train/sell_prior_eligible_frac` | 0.07290 | 0.07135 | 0.07186 | 0.07998 | 0.07175 | 0.08662 | —* | — |
| `s5_cap256_sellanneal` | `train/sell_prior_kl_eligible` | 0.00306 | 0.00442 | 0.00798 | 0.01137 | 0.01553 | 0.03897 | —* | — |

*\*Note: Exactly one 10-rollout TensorBoard flush straddling the `30M` boundary (`30,045,164` / `30,072,077` / `30,075,151`) logged the final pre-`30M` active rollouts; zero `sell_prior_kl` points were logged past `30.1M`, while `train/sell_prior_coef` stayed identically `0.0` from `30.05M` through `50M`.*

### Optimization Health & Training Integrity (`<= 50M` Cutoff)

| Copy | `20–50M` `approx_kl` | `20–50M` `clip_fraction` | `40–50M` `explained_variance` | `40–50M` JM Sub-Step % | Med Steps/s | Last Logged Episodes (`<= 50M`) | Truncations | Dead Ends (Actual Step) | Forced-Exit Windows (Peak Rate) | Max JM Cap-Hit Rate | Overflows |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|
| `s4` control | 0.01110 | 0.0630 | 0.845 | 6.18% | 18,127 | 558,111 | 0 | 1 (`15,032,747`) | 0 (`0.000`) | 0.030 | 0 |
| `s4_sellfloor` | 0.01138 | 0.0654 | 0.772 | 8.16% | 19,207 | 526,586 | 0 | 0 | 21 (`0.005`) | 0.010 | 0 |
| **`s4_sellanneal`** | **0.01128** | **0.0616** | **0.755** | **7.08%** | **18,059** | **521,792** | **0** | **1 (`18,556,772`)** | **14 (`0.005`)** | **0.045** | **0** |
| `s4_cap256_sellanneal` | **0.02662** | **0.1041** | 0.765 | 8.54% | 12,599 | 578,268 | 0 | 0 | 4 (`0.005`) | 0.005 | 0 |
| `s5` control | 0.01209 | 0.0655 | 0.778 | 10.34% | 18,202 | 510,868 | 0 | 0 | 7 (`0.010`) | 0.010 | 0 |
| `s5_cap256_sellanneal` | **0.02784** | **0.1050** | 0.760 | 8.86% | 12,329 | 559,507 | 0 | 0 | 10 (`0.005`) | 0.010 | 0 |

*(Note: `s4_sellanneal`'s single training dead end occurred in `pack_opening` at Ante 8, actual step `18,556,772`, first TB log `18,587,341`, across `521,792` episodes. Zero dead ends occurred across all `6,000` evaluation games. Peak single-step `train/approx_kl` over `0–50M`: `0.0314` on `s4_sellanneal`, `1.6159` at step `6,827,962` on `s4_cap256_sellanneal` (returning to `0.0151` on the next log), and `0.1128` at step `36,832,174` on `s5_cap256_sellanneal`. Peak training `hand_move/cap_hits`: `0.000` on `s4_sellanneal`, `0.005` at step `48,115,329` on `s4_cap256_sellanneal`, `0.000` on `s5_cap256_sellanneal`.)*

---

## 5. Provenance, Runtime, and Power Summary

| Resource | Measured Value |
|---|---|
| Wall Clock | `60m 22s` (`3 × 50M` parallel training, `15:06:10–16:06:32 IST`: `s4_sellanneal` `43m 14s`, `s4_cap256` `59m 47s`, `s5_cap256` `60m 22s`) + `3m 26s` (`6 × 1,000` `V3_DEV` eval + `ao_check` + `finalize`, `16:07:23–16:10:49 IST`) + `59s` (`3 × 200` exact-PyTorch probe, `16:10:49–16:11:48 IST`) |
| Power | Continuous uninterrupted `AC Power` (`90%`) across the entire `15:06–16:12 IST` window; verified via `pmset -g log` (`0` battery events) |
| Disk Usage | `361.1 MiB` (`3` runs: `92,068 + 139,356 + 138,328 KiB`) + `48.8 MiB` (`eval_v3_dev_50m`, `50,000 KiB`, compressed from `1,107.6 MB` to `47.4 MB` by `finalize_panel.py`); `179 GiB` free on `/` |
| SHA-256 Pins | `pin == disk == ledger` verified for all `6` models (`8a8da2e7…`, `b159a156…`, `0b516218…`, `9b5d0857…`, `6377fb40…`, `7faeea35…`); pinned `_native.abi3.so` `e1001479…` verified across all training and eval manifests; `scripts_dirty = False`, `native_dirty = False` |
| `ao_check.py` | **PASS** (`V3`: `6` jobs, `6,000` games, `0` firings, `0` reorder events, `0` scripted games) |

### Full SHA-256 Model Pins (`eval_v3_dev_50m/v3_eval.json`)

| Copy | SHA-256 | Disk Match | Ledger Match |
|---|---|---|---|
| `s4_sellanneal` (`final.zip`) | `8a8da2e78632c5b5ef36e8eb5540af396bb14c1f784ccb99438ee8d13638a1e2` | True | True |
| `s4_cap256_sellanneal` (`final.zip`) | `b159a156dd32d3c9d13253df742dcf573954297f155d6b8b8ef5245e0fe0e867` | True | True |
| `s5_cap256_sellanneal` (`final.zip`) | `0b5162183c9cbad2d7b389362ba4168b316a9d74124adf7070b043269d18321c` | True | True |
| `v3_synergy_compact_300m_s4` (`50M` ckpt) | `9b5d08577a62b0db7ea9147bddc69e77869ebb112e386dd5bf9931398a61c88d` | True | True |
| `v3_synergy_compact_300m_s5` (`50M` ckpt) | `6377fb40cbe96d2bee03c8304571a372da48ab4bccddb51a1d2fab5bc7b7579e` | True | True |
| `s4_sellfloor` (`final.zip`) | `7faeea35c1d3216359f514241f49be0247c765066957927a54d10613aab15710` | True | True |

---

## 6. Recommended Next Steps Toward `50%+` on Red Deck White Stake

1. **Option 1 (Fastest Capacity Isolation — Recommended Next Screen):** Run a tiny paired `50M` LR-scaling falsification screen (`~1h`) testing **`256/128` + annealed sell-floor at width-scaled `LR = 1.5e-4 -> 1.5e-5`** (and optionally `256/64` at `LR = 2e-4 -> 2e-5`, which runs at full `~24k` steps/s) on `seed 4` and `seed 5`, directly testing whether restoring `approx_kl` from `0.027` back down to `~0.011` unlocks `256/128`'s extra capacity.
2. **Option 2 (Scale Leading `50M` Candidate to `200M`):** Run a fresh multi-seed **`3 × 200M`** campaign of **`128/64` `--compact-actor` + annealed sell-floor (`0.04 -> 0.0` over `30M`, `g = 0.997`)** (`s4_sellanneal` recipe, `18.50% @ 50M` — the highest `50M` copy recorded to date, though not statistically separated from constant floor at `50M`) to test across-seed stability and whether combining `s4`-style selling rescue with removing the late-game sell-floor penalty pushes past `44.80%` toward `50%`.
