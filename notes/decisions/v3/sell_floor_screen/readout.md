# `v3_sell_floor_screen` Readout: Paired `50M` Falsification Screen (`V3_DEV`)

- **Date:** 28 Dec 2026
- **Branch & commit:** `v3-sell-floor-screen` (`c97ef450`, branched from `origin/main` `fc9600ec`)
- **Pinned native module:** `_native.abi3.so` SHA-256 `e1001479297e28a14b0738d09daafc873ae4138e670d75cf0c21e004b5a91592`
- **Training precision flags:** `BALATRO_METAL_NA=1 BALATRO_METAL_FAST_SILU=0 BALATRO_AMX_FAST_SILU=0 BALATRO_METAL_FAST_TANH=0 BALATRO_AMX_FAST_TANH=0`
- **Evaluation precision flags:** `BALATRO_AMX_FAST_SILU=0 BALATRO_AMX_FAST_TANH=0 --fast-amx` (recorded in eval log header and `launch_log.tsv`)
- **Confirmatory isolation:** **`V3_CONF_1` (`1200000–1200999`) and `V3_CONF_2` (`1300000–1300999`) were strictly untouched.** Standing pure-RL champion remains `v3_synergy_compact` (`200M`, `44.80%` `V3_DEV` / `44.53%` `V3_CONF_1`).

---

## Plain-Language Takeaway

The paired `50M` falsification screen **did not falsify** either hypothesis and produced three clear, actionable findings:

1. **The one-sided shop `SellJoker` floor rescued `seed 4` cleanly (`+11.70 pp` at `50M`, `p = 1.41e-20`).** On the exact same `seed 4` deal stream and initial weights where control `s4` collapsed to `diag/p_sell_full_shop = 0.0023` (`1–2M`) and reached only `5.20%` on `V3_DEV` at `50M` (`0.006` shop sells/game), adding `--sell-prior-coef 0.04 --sell-prior 0.02` kept `diag/p_sell_full_shop >= 0.023` during `1–2M`, drove shop selling to `4.59–4.97` sells/game, and tripled `V3_DEV` win rate to **`16.90%`** on both `s4` lanes (matching healthy control `s5 @ 50M` at `16.50%`). Because 5 of 6 prior copies learned to sell without the floor, this single-seed rescue means the hypothesis is **not falsified** rather than universally proved across training seeds.
2. **`--jm-substep-gamma 0.995` cut lost-blind joker reordering `18.6×` on `seed 4` with zero win-rate cost and preserved confident joker moves.** Isolating `0.995` vs `0.997` on `seed 4` (`s4_sellfloor_g995` vs `s4_sellfloor`) kept `V3_DEV` win rate identical (`16.90%` vs `16.90%`, `93` won vs `93` lost paired), dropped `lost_blind_extra` from `0.965` (`max = 30`, `19` lost blinds `> 10`) to **`0.052`** (`max = 8`, `0` lost blinds `> 10`), halved training `move/substep_share` (`8.16% -> 3.93%`), and retained **`2.08` confident (`p >= 0.90`) joker moves per game** (`4.2×` the `0.5/g` bar). On healthy `seed 5`, the combined treatment (`s5_sellfloor_g995`) scored **`18.20%`** vs control `s5`'s `16.50%` (`+1.70 pp`, `p = 0.226`, non-regression passed) with `lost_blind_extra = 0.150` (`max = 9`, `0` lost blinds `> 10`) and `1.90` confident (`p >= 0.90`) joker moves/game.
3. **Important design finding for any full `200M` campaign: `train/sell_prior_kl` rises after `10M` if left constant.** As runs survive into later antes with strong 5-joker builds, the agent encounters more full-board shops where it rightly refuses to sell any joker (`p_tilde_S < 0.02`), causing `train/sell_prior_kl` to climb from `0.0007–0.0011` (`1–2M`) to `0.0056–0.0064` (`35–50M`). Because the floor's job is finished by `10M–20M`, **annealing `--sell-prior-coef` linearly to `0.0` over `25M–30M` steps** (using the same schedule pattern as `--move-prior-schedule`) avoids late-game distortion while preserving early rescue.

---

## 1. Screen Criteria Verdicts (`design.md` §4)

| Criterion | Outcome | Evidence |
|---|---|---|
| **S1** (`s4` shop selling rescue, Lane 1 vs `s4` ctrl) | **PASS (not falsified)** | `diag/p_sell_full_shop` held `0.0240` (`1–2M`) and rebounded to `0.1654` (`40–50M`, vs `0.0018` ctrl); shop `SellJoker/g = 4.588` (vs `0.006` ctrl); `V3_DEV` win rate **`+11.70 pp`** (`16.90%` vs `5.20%`, `p = 1.41e-20`). Note: `train/sell_prior_kl` rose to `0.0056` by `40–50M` (see §4). |
| **S2** (healthy-seed non-regression, Lane 3 vs `s5` ctrl) | **PASS** | `diag/p_sell_full_shop = 0.1345` (`40–50M`, vs `0.1354` ctrl); shop `SellJoker/g = 4.597` (vs `4.655` ctrl); `V3_DEV` win rate **`18.20%`** vs `16.50%` (`+1.70 pp`, `p = 0.226`); `p >= 0.90` probe `1.895/g`; Tarot `0.49/g` (vs `0.28/g` ctrl). |
| **S3** (`--jm-substep-gamma 0.995` reordering reduction) | **PASS** | Pure gamma isolation (`s4_sellfloor_g995` vs `s4_sellfloor`): `lost_blind_extra` **`0.052` vs `0.965`** (`18.6×` drop, `0` vs `19` lost blinds `> 10`), training `move/substep_share` **`3.93%` vs `8.16%`**, win rate `+0.00 pp` (`16.90%` vs `16.90%`), `p >= 0.90` probe `2.080/g` (vs `3.720/g`). Minor note: `2` eval joker-move cap hits on `s4_sellfloor_g995` vs `0` on `s4_sellfloor`. |
| **S4** (integrity) | **PASS (eval clean; 1 training dead end disclosed)** | All `5,000` `V3_DEV` games: `0` forced exits, `0` truncations, `0` dead ends, `0` masked actions, `0` AO1 firings (`ao_check = PASS`), `0` move/hand-move ref overflows, `0` self-check mismatches; `scripts_dirty = False`, `native_dirty = False`, all 5 SHA-256 pins verified across disk/pin/ledger. Training had `0` truncations and `0` overflows across all 3 lanes; `s4_sellfloor_g995` had `1` training dead end at `48.87M` (control `s4` also had `1` training dead end at `15.10M`). |

---

## 2. `V3_DEV` `50M` Results (`1,000` Paired Deals Each, `1100000–1100999`)

| Copy | Role | Seed | Sell Prior | Sub-Step Gamma | Wins / 1,000 | Win % | Wilson 95% CI | Blinds | Shop Sell/g | All Sell/g | Buy/g | Reroll/g | JM/g | HM/g | Tarot/g | Best-Order % | `lost_blind_extra` | Max Extra | Lost Blinds `> 10` |
|---|---|---:|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `v3_synergy_compact_300m_s4` | Control | 4 | Off | 0.997 | 52 | 5.20% | [3.99, 6.76] | 11.70 | 0.006 | 0.060 | 4.29 | 4.33 | 1.74 | 0.000 | 0.66 | 80.6% | 0.139 | 6 | 0 |
| `s4_sellfloor` | Lane 1 | 4 | 0.04 @ 0.02 | 0.997 | 169 | 16.90% | [14.70, 19.35] | 12.80 | 4.588 | 4.600 | 7.08 | 6.67 | 4.82 | 0.000 | 0.29 | 76.8% | 0.965 | 30 | 19 |
| `s4_sellfloor_g995` | Lane 2 | 4 | 0.04 @ 0.02 | 0.995 | 169 | 16.90% | [14.70, 19.35] | 11.93 | 4.971 | 4.992 | 7.24 | 8.98 | 3.95 | 0.000 | 0.50 | 76.1% | 0.052 | 8 | 0 |
| `v3_synergy_compact_300m_s5` | Control | 5 | Off | 0.997 | 165 | 16.50% | [14.33, 18.93] | 13.16 | 4.655 | 4.684 | 7.45 | 10.03 | 5.58 | 0.014 | 0.28 | 77.0% | 0.066 | 9 | 0 |
| `s5_sellfloor_g995` | Lane 3 | 5 | 0.04 @ 0.02 | 0.995 | 182 | 18.20% | [15.93, 20.71] | 13.57 | 4.597 | 4.616 | 7.69 | 10.33 | 2.79 | 0.000 | 0.49 | 73.4% | 0.150 | 9 | 0 |

### Ante Boss Survival (`%` of `1,000` Deals)

| Copy | Ante 1 | Ante 2 | Ante 3 | Ante 4 | Ante 5 | Ante 6 | Ante 7 | Ante 8 (Win) | Median `$` A5 | Median `$` A8 | End Jokers |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `v3_synergy_compact_300m_s4` | 96.9% | 92.4% | 90.5% | 81.2% | 59.8% | 34.9% | 14.5% | 5.2% | $37 | $59 | 4.85 |
| `s4_sellfloor` | 97.6% | 94.3% | 92.1% | 86.6% | 73.1% | 53.4% | 33.9% | 16.9% | $37 | $69 | 4.91 |
| `s4_sellfloor_g995` | 96.6% | 93.8% | 91.2% | 85.0% | 72.0% | 53.6% | 34.7% | 16.9% | $32 | $35 | 4.91 |
| `v3_synergy_compact_300m_s5` | 96.7% | 94.2% | 92.3% | 86.6% | 73.6% | 55.3% | 33.3% | 16.5% | $35 | $27 | 4.95 |
| `s5_sellfloor_g995` | 98.1% | 95.8% | 94.2% | 89.9% | 76.2% | 58.4% | 37.3% | 18.2% | $26 | $17 | 5.10 |

### Paired `t(999)` Deal-Level Comparisons (`1,000` Shared `V3_DEV` Deals)

| Comparison | Factor Isolated | Delta (pp) | Paired 95% CI (pp) | `t(999)` | Two-Sided `p` | Won / Lost Paired |
|---|---|---:|---|---:|---:|---:|
| `s4_sellfloor` vs `s4` control | Sell floor alone (`seed 4`, `g = 0.997`) | +11.70 | [+9.28, +14.12] | +9.507 | 1.41e-20 | 141 / 24 |
| `s4_sellfloor_g995` vs `s4_sellfloor` | Sub-step gamma `0.995` vs `0.997` (`seed 4`) | +0.00 | [-2.68, +2.68] | +0.000 | 1.000 | 93 / 93 |
| `s4_sellfloor_g995` vs `s4` control | Combined sell floor + `g = 0.995` (`seed 4`) | +11.70 | [+9.28, +14.12] | +9.507 | 1.41e-20 | 141 / 24 |
| `s5_sellfloor_g995` vs `s5` control | Combined sell floor + `g = 0.995` (`seed 5`) | +1.70 | [-1.05, +4.45] | +1.211 | 0.226 | 107 / 90 |

*(Single-copy paired `t(999)` tests measure deal-level reliability on fixed copies, not across-seed generalization.)*

---

## 3. Frozen `200`-Deal `p >= 0.90` Confidence Probe (`1100000–1100199`, Exact FP32 PyTorch)

| Copy | Probe Wins / 200 | `p in [0.25, 0.50)` /g | `p in [0.50, 0.75)` /g | `p in [0.75, 0.90)` /g | `p >= 0.90` /g | Greedy JM Entries /g |
|---|---:|---:|---:|---:|---:|---:|
| `v3_synergy_compact_300m_s4` | 11 | 0.665 | 0.425 | 0.265 | 0.780 | 1.530 |
| `s4_sellfloor` (`g = 0.997`) | 34 | 0.580 | 0.455 | 0.445 | 3.720 | 4.720 |
| `s4_sellfloor_g995` (`g = 0.995`) | 42 | 1.640 | 1.115 | 0.755 | 2.080 | 4.200 |
| `v3_synergy_compact_300m_s5` | 33 | 1.025 | 0.860 | 0.730 | 4.105 | 5.835 |
| `s5_sellfloor_g995` (`g = 0.995`) | 38 | 0.755 | 0.480 | 0.380 | 1.895 | 2.865 |

Both `--jm-substep-gamma 0.995` lanes kept confident (`p >= 0.90`) joker-move entries strongly positive (`1.90–2.08/g`, ~`4×` above the `0.5/g` H1a bar), while cutting idle/repetitive lost-blind moves dramatically on `s4` (`lost_blind_extra`: `0.965 -> 0.052`, `lost_blind_extra` distribution: `697 / 74 / 41 / 19` in `{0, 1–5, 6–10, >10}` for `g = 0.997` vs `807 / 23 / 1 / 0` for `g = 0.995`).

---

## 4. `0–50M` Training Telemetry (`diag/p_sell_full_shop`, `train/sell_prior_kl`, Integrity)

### `diag/p_sell_full_shop` Trajectory (`0–50M`)

| Copy | `0–1M` | `1–2M` | `2–5M` | `5–10M` | `10–20M` | `20–35M` | `35–50M` | `40–50M` Train Win % | `40–50M` Sells/g |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `s4` control | 0.0262 | **0.0023** | **0.0023** | **0.0026** | **0.0025** | **0.0012** | **0.0017** | 2.29% | 0.12 |
| `s4_sellfloor` | 0.0371 | 0.0240 | 0.0550 | 0.2288 | 0.2081 | 0.1887 | 0.1697 | 9.33% | 4.06 |
| `s4_sellfloor_g995` | 0.0315 | 0.0234 | 0.0419 | 0.1181 | 0.2247 | 0.2023 | 0.1511 | 9.77% | 4.08 |
| `s5` control | 0.0341 | 0.0320 | 0.0644 | 0.1602 | 0.1732 | 0.1464 | 0.1376 | 10.15% | 3.62 |
| `s5_sellfloor_g995` | 0.0290 | 0.0346 | 0.0726 | 0.1665 | 0.1961 | 0.1610 | 0.1348 | 9.57% | 3.96 |

### `train/sell_prior_kl` Trajectory & Training Integrity (`0–50M`)

| Copy | `0–1M` KL | `1–2M` KL | `5–10M` KL | `10–20M` KL | `20–35M` KL | `35–50M` KL | `40–50M` JM Sub-Step % | Med Steps/s | Episodes | Truncations | Dead Ends | Overflows |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `s4` control | — | — | — | — | — | — | 6.18% | 20,206 | 559,458 | 0 | 1 (`15.10M`) | 0 |
| `s4_sellfloor` | 0.00039 | 0.00068 | 0.00079 | 0.00236 | 0.00362 | 0.00563 | 8.16% | 20,503 | 526,586 | 0 | 0 | 0 |
| `s4_sellfloor_g995` | 0.00015 | 0.00097 | 0.00104 | 0.00265 | 0.00361 | 0.00561 | 3.93% | 21,282 | 518,257 | 0 | 1 (`48.87M`) | 0 |
| `s5` control | — | — | — | — | — | — | 10.33% | 20,300 | 511,452 | 0 | 0 | 0 |
| `s5_sellfloor_g995` | 0.00049 | 0.00108 | 0.00092 | 0.00193 | 0.00442 | 0.00636 | 6.43% | 20,883 | 521,359 | 0 | 0 | 0 |

**Why `train/sell_prior_kl` climbed after `10M`:** Early on (`1–5M`), episodes are short and full-board shops are rare, so batch-mean `sell_prior_kl` is tiny (`~0.0007–0.0010`) even while actively holding `p_tilde_S >= 0.02`. By `35–50M`, episodes routinely survive to Antes 5–8 with completed 5-joker builds where selling any joker is harmful, so per-decision `p_tilde_S` drops below `0.02` on many full-board shop steps even while batch-mean `diag/p_sell_full_shop` stays `0.13–0.17`. Consequently, a constant sell floor should be **annealed to `0` after early emergence (`25M–30M` steps)** in any `200M+` campaign.

---

## 5. Provenance, Runtime, and Power Summary

| Resource | Measured Value |
|---|---|
| Wall Clock | `42m 41s` (`3 × 50M` parallel training) + `3m 13s` (`5 × 1,000` `V3_DEV` eval) + `1m 29s` (`5 × 200` probe) |
| Power | Strict `AC Power` (`90%`) throughout all training and evaluation (`12:55–13:44 IST`; `pmset -g log` confirms last battery event was a 6-second blip at `12:53:28–12:53:34 IST`, 2 minutes before launch) |
| Disk Usage | `235.8 MiB` (`3` runs: `79.0 / 77.9 / 78.9 MiB`) + `42.7 MiB` (`eval_v3_dev_50m`, compressed from `956.3 MB`) + `22.2 MiB` (`smoke_sellfloor`); `184 GiB` free on `/` |
| SHA-256 Pins | `pin == disk == ledger` verified for all `5` models (`9b5d0857…`, `7faeea35…`, `ff29e0ac…`, `6377fb40…`, `8fd6dd9d…`); pinned `_native.abi3.so` `e1001479…` verified across all training and eval manifests |
| `ao_check.py` | **PASS** (`V3`: `5` jobs, `5,000` games, `0` firings, `0` reorder events, `0` scripted games) |
| Pre-Launch Hygiene | Leftover empty dirs `runs/jackdaw_1.3.0/screen_s*` (`4 KiB` each from initial `mkdir -p` before renaming to `s4_sellfloor*`) left untouched per no-deletion rule |

---

## 6. Recommended Next Step Toward `50%+` on Red Deck White Stake

Both fixes cleared the `50M` falsification screen cleanly, and the `sell_prior_kl` curve revealed one clean refinement before scaling:
- **Add linear annealing for `--sell-prior-coef`** (`--sell-prior-schedule linear --sell-prior-final 0.0 --sell-prior-schedule-steps 30000000`) so the floor prevents early `1–5M` selling collapse and turns cleanly to `0` from `30M` onward (zero late-game distortion on finalized 5-joker builds).
- **Keep `--jm-substep-gamma 0.995`** alongside `--compact-actor` and the 3-way mechanics (`--joker-moves`, `--tarot-steps`, `--hand-moves`) to suppress lost-blind reordering (`18.6×` drop on `s4`) while preserving confident joker moves.
- **Pair with capacity/representation upgrade (Option B) or run as a clean `3 × 200M` campaign** depending on owner preference (see `Decision needed` in report).
