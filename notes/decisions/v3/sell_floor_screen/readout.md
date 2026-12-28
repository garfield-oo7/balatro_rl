# `v3_sell_floor_screen` Readout: Paired `50M` Falsification Screen (`V3_DEV`)

- **Date:** 28 Dec 2026
- **Branch & commit:** `v3-sell-floor-screen` (`c97ef450`, branched from `origin/main` `fc9600ec`; readout reconciled after independent raw-artifact audits by Claude Opus 5.6 and GPT-6.3 Astra)
- **Pinned native module:** `_native.abi3.so` SHA-256 `e1001479297e28a14b0738d09daafc873ae4138e670d75cf0c21e004b5a91592`
- **Training precision flags:** `BALATRO_METAL_NA=1 BALATRO_METAL_FAST_SILU=0 BALATRO_AMX_FAST_SILU=0 BALATRO_METAL_FAST_TANH=0 BALATRO_AMX_FAST_TANH=0`
- **Evaluation precision flags:** `BALATRO_AMX_FAST_SILU=0 BALATRO_AMX_FAST_TANH=0 --fast-amx` (recorded in eval log header and `launch_log.tsv`)
- **Confirmatory isolation:** **`V3_CONF_1` (`1200000–1200999`) and `V3_CONF_2` (`1300000–1300999`) were not evaluated or created by this screen.** Standing pure-RL champion remains `v3_synergy_compact` (`200M`, `44.80%` `V3_DEV` / `44.53%` `V3_CONF_1`).

---

## Plain-Language Takeaway

The paired `50M` falsification screen **did not falsify** the shop-selling floor hypothesis and produced mixed, informative evidence on `--jm-substep-gamma 0.995` (with important caveats documented below):

1. **The one-sided shop `SellJoker` floor is consistent with a full rescue of `seed 4` (`+11.70 pp` at `50M`, paired `p = 1.41e-20`).** Launching from the exact same `seed 4` training config and deal prefixes as control `s4` (confirmed identical non-timing training scalars at `78k` and `158k` steps, diverging only after the sell floor first became active), adding `--sell-prior-coef 0.04 --sell-prior 0.02` kept the `1–2M` window mean `diag/p_sell_full_shop` at `0.0234–0.0240` (individual logged points still dipped to `0.0046–0.0063`, vs control `s4`'s `1–2M` mean `0.0023` that never recovered), drove top-level shop `SellJoker/g` to **`4.36–4.45`** (`4.59–4.97` including pack-opening sells, vs `0.006` in control `s4`), and tripled `V3_DEV` win rate from `5.20%` to **`16.90%`** on both `s4` lanes (matching healthy control `s5 @ 50M` at `16.50%`). Because 5 of 6 prior copies learned to sell without the floor and there was no perturbed `seed 4` lane without the floor, this single-seed result is **consistent with a rescue (not falsified)** rather than proof of universal prevention across training seeds.
2. **`--jm-substep-gamma 0.995` sharply reduced `lost_blind_extra` on `seed 4`, with real tradeoffs and open questions on `seed 5`.** Isolating `0.995` vs `0.997` on `seed 4` (`s4_sellfloor_g995` vs `s4_sellfloor`) showed no detected win-rate difference (`16.90%` vs `16.90%`, paired 95% CI `±2.68 pp`; `0.87` fewer blinds beaten offset by `0.72` more skips), dropped `lost_blind_extra` from `0.965` (`max = 30`, `19` lost blinds `> 10` — note `s4_sellfloor` itself was `7×` higher than control `s4`'s `0.139`) down to **`0.052`** (`max = 8`, `0` lost blinds `> 10`), and halved training `move/substep_share` (`8.16% -> 3.93%`), while increasing joker-move undos (`64` vs `6`) and eval joker-move cap hits (`2` vs `0`) and cutting `p >= 0.90` confident moves by `44%` (`3.720 -> 2.080/g`, still `> 0.5/g`). On healthy `seed 5`, the combined treatment (`s5_sellfloor_g995`) scored `18.20%` vs control `s5`'s `16.50%` (`+1.70 pp`, `p = 0.226`), but `lost_blind_extra` **rose** slightly (`0.066 -> 0.150`), best-order share fell (`77.0% -> 73.4%`, blinds lost after a hand a best order would have won rose `31 -> 46`), and `p >= 0.90` moves fell `54%` (`4.105 -> 1.895/g`). In addition, `move/substep_share` in both `g995` lanes climbed late (`4.2%` and `7.8%` at `45–50M`), so a `50M` screen cannot confirm whether `0.995` prevents `300M` reordering drift or merely delays it.
3. **The preregistered `train/sell_prior_kl` decay prediction failed (`~6–8×` rise from `1–2M` to `35–50M`).** Batch-mean `train/sell_prior_kl` rose from `0.00068–0.00108` (`1–2M`) to **`0.00561–0.00636`** (`35–50M`) across all three lanes. Because `train/sell_prior_kl` averages over *all* minibatch rows (with ineligible rows contributing `0`), this rise may reflect a higher share of eligible full-board shop rows as episodes survive longer, lower per-row sell probability on strong late-game boards, or both — neither decomposition was logged here. Adding `--sell-prior-schedule` annealing (e.g. linearly decaying `--sell-prior-coef` to `0.0` by `25M–30M`) is an **untested proposal** motivated by this observation that would require logging eligible-row share / per-eligible-row KL and testing directly before assuming it preserves rescue without late-game cost.

---

## 1. Screen Criteria Verdicts (`design.md` §4)

| Criterion | Outcome | Evidence & Qualifications |
|---|---|---|
| **S1** (`s4` shop selling rescue, Lane 1 vs `s4` ctrl) | **PASS on primary outcomes; KL-decay sub-criterion NOT met** | Window-mean `diag/p_sell_full_shop` averaged `0.0240` (`1–2M`, min point `0.0046`) and rebounded to `0.1654` (`40–50M`, vs `0.0018` ctrl); `V3_DEV` `SellJoker/g = 4.362` top-level shop / `4.588` shop+pack (vs `0.006` ctrl); `V3_DEV` win rate **`+11.70 pp`** (`16.90%` vs `5.20%`, `p = 1.41e-20`). **Sub-criterion missed:** `train/sell_prior_kl` rose `8×` (`0.00068 -> 0.00563`) rather than decaying to a small residual. |
| **S2** (healthy-seed non-regression, Lane 3 vs `s5` ctrl) | **PASS on primary outcomes; KL-decay sub-criterion NOT met; mechanics caveats** | `diag/p_sell_full_shop = 0.1345` (`40–50M`, vs `0.1358` ctrl at strict `<= 50M`); `V3_DEV` `SellJoker/g = 4.541` shop-only / `4.597` shop+pack (vs `4.262` / `4.655` ctrl); `V3_DEV` win rate `18.20%` vs `16.50%` (`+1.70 pp`, `p = 0.226`, no frozen non-inferiority margin); Tarot `0.49/g` (vs `0.28/g` ctrl). **Missed / caveats:** `train/sell_prior_kl` rose `6×` (`0.00108 -> 0.00636`); `p >= 0.90` joker moves dropped `54%` (`4.105 -> 1.895/g`, still `> 0.5/g`); `best-order %` fell `77.0% -> 73.4%` (`46` vs `31` rescued losses); `MoveCard` eval moves `0.000/g` (vs `0.014/g` ctrl). |
| **S3** (`--jm-substep-gamma 0.995` reordering reduction) | **MIXED / NOT FALSIFIED ON `s4` (caveats on `s5` & `50M` horizon)** | Pure gamma isolation (`s4_sellfloor_g995` vs `s4_sellfloor`): `lost_blind_extra` proxy **`0.052` vs `0.965`** (`0` vs `19` lost blinds `> 10`; note `s4_sellfloor` was itself `7×` above `s4` ctrl's `0.139`), training `move/substep_share` **`3.93%` vs `8.16%`**, no detected win-rate difference (`16.90%` vs `16.90%`, `±2.68 pp` CI; `-0.87` blinds offset by `+0.72` skips), `p >= 0.90` probe `2.080/g` vs `3.720/g` (`-44%`), `64` vs `6` undos, `2` vs `0` eval cap hits. On `s5` (combined treatment), `lost_blind_extra` rose (`0.066 -> 0.150`), and late `45–50M` sub-step share climbed (`4.2%` / `7.8%`). Applies to both joker and hand sub-steps. |
| **S4** (integrity) | **EVAL PASS; training exceptions disclosed** | **Evaluation (`5,000` games):** `0` forced exits, `0` truncations, `0` dead ends, `0` masked actions, `0` AO1 firings (`ao_check = PASS`), `0` move/hand-move ref overflows, `0` self-check mismatches; `scripts_dirty = False`, `native_dirty = False`, all 5 SHA-256 pins verified across disk/pin/ledger. **Training (`0–50M`):** `0` truncations, `0` overflows, `0` non-finite values; **disclosed exceptions:** `1` training dead end on `s4_sellfloor_g995` (actual step `48,820,694`, first TB log `48.87M`; control `s4` had `1` at `15,032,747`), nonzero `run/forced_exits` windows (`21 / 21 / 27` across Lanes 1–3 vs `0 / 7` on controls, peak rate `0.005–0.015`, ~`2` per `10,000` episodes), and training move-cap hits (`max 0.010–0.025`). |

---

## 2. `V3_DEV` `50M` Results (`1,000` Paired Deals Each, `1100000–1100999`)

| Copy | Role | Seed | Sell Prior | Sub-Step Gamma | Wins / 1,000 | Win % | Wilson 95% CI | Blinds | Shop-Only Sell/g | Shop+Pack Sell/g | All-Phase Sell/g | Buy/g | Reroll/g | JM/g | JM Undos | JM Cap Hits | HM/g | Tarot/g | Best-Order % | Rescued Losses | `lost_blind_extra` | Max Extra | Lost Blinds `> 10` |
|---|---|---:|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `v3_synergy_compact_300m_s4` | Control | 4 | Off | 0.997 | 52 | 5.20% | [3.99, 6.76] | 11.70 | 0.006 | 0.006 | 0.060 | 4.29 | 4.33 | 1.74 | 5 | 0 | 0.000 | 0.66 | 80.6% | 23 | 0.139 | 6 | 0 |
| `s4_sellfloor` | Lane 1 | 4 | 0.04 @ 0.02 | 0.997 | 169 | 16.90% | [14.70, 19.35] | 12.80 | 4.362 | 4.588 | 4.600 | 7.08 | 6.67 | 4.82 | 6 | 0 | 0.000 | 0.29 | 76.8% | 45 | 0.965 | 30 | 19 |
| `s4_sellfloor_g995` | Lane 2 | 4 | 0.04 @ 0.02 | 0.995 | 169 | 16.90% | [14.70, 19.35] | 11.93 | 4.447 | 4.971 | 4.992 | 7.24 | 8.98 | 3.95 | 64 | 2 | 0.000 | 0.50 | 76.1% | 39 | 0.052 | 8 | 0 |
| `v3_synergy_compact_300m_s5` | Control | 5 | Off | 0.997 | 165 | 16.50% | [14.33, 18.93] | 13.16 | 4.262 | 4.655 | 4.684 | 7.45 | 10.03 | 5.58 | 4 | 0 | 0.014 | 0.28 | 77.0% | 31 | 0.066 | 9 | 0 |
| `s5_sellfloor_g995` | Lane 3 | 5 | 0.04 @ 0.02 | 0.995 | 182 | 18.20% | [15.93, 20.71] | 13.57 | 4.541 | 4.597 | 4.616 | 7.69 | 10.33 | 2.79 | 1 | 0 | 0.000 | 0.49 | 73.4% | 46 | 0.150 | 9 | 0 |

*(Shop-only Sell/g counts top-level `phase == "shop"` sells, the exact phase targeted by `--sell-prior`; Shop+Pack adds `pack_opening` sells recorded in `events`; All-Phase adds blind/hand sells from `mech["actions"]`. `Rescued Losses` = blinds lost after a hand a best joker order would have won.)*

### Ante Boss Survival (`%` of `1,000` Deals) & Economy

| Copy | Ante 1 | Ante 2 | Ante 3 | Ante 4 | Ante 5 | Ante 6 | Ante 7 | Ante 8 (Win) | Skip/g | Median `$` A5 Shop Entry | Median `$` A8 Shop Entry | End Jokers |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `v3_synergy_compact_300m_s4` | 96.9% | 92.4% | 90.5% | 81.2% | 59.8% | 34.9% | 14.5% | 5.2% | 4.15 | $37 | $59 | 4.85 |
| `s4_sellfloor` | 97.6% | 94.3% | 92.1% | 86.6% | 73.1% | 53.4% | 33.9% | 16.9% | 5.09 | $37 | $69 | 4.91 |
| `s4_sellfloor_g995` | 96.6% | 93.8% | 91.2% | 85.0% | 72.0% | 53.6% | 34.7% | 16.9% | 5.81 | $32 | $35 | 4.91 |
| `v3_synergy_compact_300m_s5` | 96.7% | 94.2% | 92.3% | 86.6% | 73.6% | 55.3% | 33.3% | 16.5% | 4.75 | $35 | $27 | 4.95 |
| `s5_sellfloor_g995` | 98.1% | 95.8% | 94.2% | 89.9% | 76.2% | 58.4% | 37.3% | 18.2% | 4.91 | $26 | $17 | 5.10 |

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

Both `--jm-substep-gamma 0.995` lanes kept confident (`p >= 0.90`) joker-move entries well above the `0.5/g` H1a bar (`1.90–2.08/g`), though roughly halved vs `0.997` (`-44%` on `s4`, `-54%` on `s5`). Lost-blind extra step distributions (`{0, 1–5, 6–10, >10}`): `s4` ctrl `889 / 56 / 3 / 0`, `s4_sellfloor` `697 / 74 / 41 / 19`, `s4_sellfloor_g995` `807 / 23 / 1 / 0`, `s5` ctrl `814 / 20 / 1 / 0`, `s5_sellfloor_g995` `782 / 29 / 7 / 0`.

---

## 4. `0–50M` Training Telemetry (Strict `<= 50M` Step Cutoff)

### `diag/p_sell_full_shop` Window Means (`0–50M`)

| Copy | `0–1M` | `1–2M` | `2–5M` | `5–10M` | `10–20M` | `20–35M` | `35–50M` | `40–50M` Train Win % | `40–50M` Sells/g |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `s4` control | 0.0262 | **0.0023** | **0.0023** | **0.0026** | **0.0025** | **0.0012** | **0.0017** | 2.27% | 0.12 |
| `s4_sellfloor` | 0.0371 | 0.0240 | 0.0550 | 0.2288 | 0.2081 | 0.1887 | 0.1697 | 9.33% | 4.06 |
| `s4_sellfloor_g995` | 0.0315 | 0.0234 | 0.0419 | 0.1181 | 0.2247 | 0.2023 | 0.1511 | 9.77% | 4.08 |
| `s5` control | 0.0341 | 0.0320 | 0.0644 | 0.1602 | 0.1732 | 0.1464 | 0.1376 | 10.15% | 3.62 |
| `s5_sellfloor_g995` | 0.0290 | 0.0346 | 0.0726 | 0.1665 | 0.1961 | 0.1610 | 0.1348 | 9.57% | 3.96 |

*(Note: `1–2M` values are window means; individual logged points dipped to `0.00461` on `s4_sellfloor` and `0.00633` on `s4_sellfloor_g995`.)*

### `train/sell_prior_kl` & Training Integrity (`<= 50M` Cutoff)

| Copy | `0–1M` KL | `1–2M` KL | `5–10M` KL | `10–20M` KL | `20–35M` KL | `35–50M` KL | `40–50M` JM Sub-Step % | Med Steps/s | Last Logged Episodes (`<= 50M`) | Truncations | Dead Ends (Actual Step) | Forced-Exit Windows (Peak Rate) | Max JM Cap-Hit Rate | Overflows |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|
| `s4` control | — | — | — | — | — | — | 6.18% | 20,206 | 558,111 | 0 | 1 (`15,032,747`) | 0 (`0.000`) | 0.030 | 0 |
| `s4_sellfloor` | 0.00039 | 0.00068 | 0.00079 | 0.00236 | 0.00362 | 0.00563 | 8.16% | 20,503 | 526,586 | 0 | 0 | 21 (`0.005`) | 0.010 | 0 |
| `s4_sellfloor_g995` | 0.00015 | 0.00097 | 0.00104 | 0.00265 | 0.00361 | 0.00561 | 3.93% | 21,270 | 518,257 | 0 | 1 (`48,820,694`) | 21 (`0.010`) | 0.025 | 0 |
| `s5` control | — | — | — | — | — | — | 10.34% | 20,300 | 510,868 | 0 | 0 | 7 (`0.010`) | 0.010 | 0 |
| `s5_sellfloor_g995` | 0.00049 | 0.00108 | 0.00092 | 0.00193 | 0.00442 | 0.00636 | 6.43% | 20,883 | 521,359 | 0 | 0 | 27 (`0.015`) | 0.020 | 0 |

**Hypothesis for the `train/sell_prior_kl` rise after `10M`:** Because `train/sell_prior_kl` averages over *all* minibatch rows (ineligible rows = `0`), the `6–8×` climb from `1–2M` to `35–50M` could be driven by a higher share of eligible full-board shop rows as episodes survive into later antes, lower conditional sell probability `p_tilde_S` on settled late-game builds, or both. Neither component was logged separately in this screen. Future work should log eligible-row share and per-eligible-row KL, and treat annealing `--sell-prior-coef -> 0` (currently unimplemented) as a hypothesis to test directly.

---

## 5. Provenance, Runtime, and Power Summary

| Resource | Measured Value |
|---|---|
| Wall Clock | `42m 41s` (`3 × 50M` parallel training, `12:53:29–13:36:10 IST`) + `3m 13s` (`5 × 1,000` `V3_DEV` eval, `13:36:38–13:39:51 IST`) + `~2m 23s` (`5 × 200` probe, `13:40:22–13:42:45 IST`) |
| Power | `pmset -g log` shows a 6-second battery blip (`12:53:28–12:53:34 IST`) overlapping the `12:53:29` training launch; strict `AC Power` (`90%`) held continuously from `12:53:34` through the end of training, evaluation, and probing (negligible impact) |
| Disk Usage | `233.9 MiB` (`3` runs: `78.4 / 77.6 / 77.9 MiB`) + `38.8 MiB` (`eval_v3_dev_50m`, `40,658,090` bytes compressed from `956,268,433` bytes) + `22.2 MiB` (`smoke_sellfloor`); `184 GiB` free on `/` |
| SHA-256 Pins | `pin == disk == ledger` verified for all `5` models (`9b5d0857…`, `7faeea35…`, `ff29e0ac…`, `6377fb40…`, `8fd6dd9d…`); pinned `_native.abi3.so` `e1001479…` verified across all training and eval manifests |
| `ao_check.py` | **PASS** (`V3`: `5` jobs, `5,000` games, `0` firings, `0` reorder events, `0` scripted games) |
| Failed First Launch | Initial launch at `12:53:13 IST` failed immediately (`FileExistsError` on pre-created `runs/jackdaw_1.3.0/screen_s*` dirs); those 3 directories hold `train.log` tracebacks and are preserved untouched per the no-deletion rule; clean relaunch ran 16s later (`12:53:29`) under `s4_sellfloor*` / `s5_sellfloor_g995` |

---

## 6. Recommended Next Steps Toward `50%+` on Red Deck White Stake

The screen leaves both fixes **not falsified, with clear caveats** (rising `sell_prior_kl` after `10M`, and `g = 0.995` halving `p >= 0.90` moves & lowering `s5` best-order share at `50M` while its `300M` reordering behavior remains untested):

1. **Before scaling the sell floor to `200M`:** Add diagnostic logging for eligible full-board shop row share + per-eligible-row `sell_prior_kl`, and optionally implement + test an annealed `--sell-prior-schedule` (e.g. `0.04 -> 0.0` over `25M–30M`) rather than assuming constant `0.04` or untested annealing is optimal.
2. **Re-check `--jm-substep-gamma` tradeoff:** Keep `0.997` (preserving `77%` best-order share and `3.7–4.1` confident moves/g) vs `0.995` (strong `s4` `lost_blind_extra` reduction, mixed on `s5`) — or test `0.996` / keep `0.997` while prioritizing the higher-capacity representation upgrade (**Option B**) directly targeting Ante 7–8 conversion (`44.8% -> 50%+`).
