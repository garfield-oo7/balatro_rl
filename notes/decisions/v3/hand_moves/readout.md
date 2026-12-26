# Readout — `v3_hand_moves` (`--hand-moves` / `MoveCard` on `(128, 64)` `ent100_200m`)

- **Date:** 26 Dec 2026 (`05:49–08:30 SGT` / `03:19–06:00 IST`)
- **Merged `main` commit:** `d80b5139` (`v3-hand-card-moves` at `edf22c69`, Astra pre-launch **`APPROVE`** on `bb20d810`)
- **Isolated native extension:** `_native.abi3.so` SHA-256 `e24633d4` (`jackdaw 8eb474ef`)
- **Job folder:** `/Users/garfield007/personal_projects/balatro_rl/jobs/v3_hand_moves`
- **Gate verdict:** **`PASS_HEALTHY`** (`gate_hand_moves.py` exit `2`; `G0=true`, `G1=true`, `G2=true`, `G3_new_record=false`)
- **Holdouts:** **`V3_CONF_1` and `V3_CONF_2` remain strictly untouched.** `ent100_200m` (`39.90%` `V3_DEV` / `38.10%` `V3_CONF_1`) remains the standing record.

---

## 1. Headline `V3_DEV` Results (`3 × 1,000 = 3,000` Deals per Milestone)

| Milestone | `s1` WR | `s2` WR | `s3` WR | Pooled WR (`wins/3000`) | Copy Mean ± SD | Wilson 95% CI | Mean Blinds | `JM/g` (pooled) | `HM/g` (pooled) | Dead / Mask / Trunc |
|---|---|---|---|---|---|---|---|---|---|---|
| `100M` | `23.40%` | `22.20%` | `21.50%` | `22.37%` (`671/3000`) | `22.37% ± 0.96%` | `[20.91%, 23.89%]` | `13.78` | `5.40` | `0.006` | `0 / 0 / 0` |
| `150M` | `33.20%` | `27.30%` | `34.20%` | `31.57%` (`947/3000`) | `31.57% ± 3.73%` | `[29.93%, 33.25%]` | `14.37` | `8.54` | `0.023` | `0 / 0 / 0` |
| **`200M` (final)** | **`34.40%`** | **`35.50%`** | **`39.80%`** | **`36.57%` (`1097/3000`)** | **`36.57% ± 2.85%`** | **`[34.86%, 38.31%]`** | **`14.31`** | **`5.54`** | **`0.023`** | **`0 / 0 / 0`** |

### Paired Comparison on `V3_DEV` (`1,000` Paired Deals)

| Baseline | Baseline `V3_DEV` WR | `v3_hand_moves` `V3_DEV` WR | Paired Delta (pp) | SE (pp) | 95% CI (pp) |
|---|---|---|---|---|---|
| `ent100_200m` (standing record) | `39.90%` (`1197/3000`) | `36.57%` (`1097/3000`) | **`−3.33`** | `0.97` | `[−5.24, −1.42]` |
| `arm_t_200m` (two-step Tarot) | `39.77%` (`1193/3000`) | `36.57%` (`1097/3000`) | **`−3.20`** | `1.01` | `[−5.17, −1.23]` |

---

## 2. Per-Copy 200M Safety, Economy & Move Telemetry (`V3_DEV` + Final Training Logs)

| Copy | `V3_DEV` WR | Blinds | `Sells/g` (eval / train) | `Rerolls/g` | `Skips/g` | `JMove/g` (caps) | `HMove/g` (total / games / caps) | `Plays after HMove` | `Lost-Blind Extra` | `Train Last-5 Comb. Share` | `Train H @ 150M` |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `s1` | `34.40%` | `13.88` | `3.84` / `3.74` | `11.48` | `5.86` | `5.260` (`4`) | `0.002` (`2` / `2` / `0`) | `0` | `0.860` | `11.96%` (`11.96% + 0.00%`) | `0.1639` |
| `s2` | `35.50%` | `14.77` | `4.05` / `4.09` | `11.01` | `5.24` | `6.534` (`11`) | `0.036` (`36` / `7` / `3`) | `0` | `5.687` | `12.44%` (`12.44% + 0.00%`) | `0.1498` |
| `s3` | `39.80%` | `14.28` | `4.13` / `4.16` | `10.53` | `5.74` | `4.813` (`9`) | `0.030` (`30` / `7` / `1`) | `0` | `0.754` | `9.76%` (`9.76% + 0.00%`) | `0.1838` |
| **Pooled / Mean** | **`36.57%`** | **`14.31`** | **`4.01` / `4.00`** | **`11.01`** | **`5.61`** | **`5.536` (`24`)** | **`0.023` (`68` / `16` / `4`)** | **`0`** | **`2.462`** | **`11.39%`** | **`0.1658`** |

- **Gate criteria:**
  - `G0_complete_valid`: **PASS** (`3/3` `final.zip`, `200M`/`100M`/`150M` `.VALID`, `ao_check=0`, `panel_valid=0`, zero guard stops/alarms).
  - `G1_no_fidget_and_lost_blind_ceiling`: **PASS** (pooled lost-blind extra steps `2.462 < 15.0`, max copy `5.687 < 15.0`; combined last-5 substep share `9.76%–12.44% < 25%`; joker cap hits/g `≤ 0.011 < 1.0`, hand cap hits/g `≤ 0.003 < 1.0`).
  - `G2_active_moves_3of3`: **PASS** (`joker_moves/g = 4.81–6.53 >= 1.0` on `3/3` copies; `sells/g = 3.74–4.16`).
  - `G3_new_record`: **FAIL** (`36.57% <= 39.90%`, `s1 = 34.4% < 35%`).
- **Ante loss distribution (`200M`, `1,903` losses across `3,000` games):**
  - Ante 1: `67`, Ante 2: `68`, Ante 3: `31`, Ante 4: `104`, Ante 5: `236`, Ante 6: `365`, Ante 7: `437`, Ante 8: `595`.
  - **Antes 6–8 share:** **`73.4%`** (`1,397/1,903`; `s1 72.1%`, `s2 76.4%`, `s3 71.6%`), matching the standing `(128, 64)` ceiling (`73.8%–76.4%`).

---

## 3. Why `MoveCard` Was Driven to Zero (Root-Cause Diagnosis)

Although the `--hand-moves` engineering stack ran cleanly at full speed (`157 min` for `3 × 200M`, `~63,700` aggregate steps/s, `≤ 1.10 GiB` RSS/copy, zero overflows/NaNs), **the policies virtually never used `MoveCard`**: across `3,000` `V3_DEV` games they made only **68 hand moves in 16 games**, with **`0` plays after a hand move**, **`0` play-order changes**, **`0` held-order changes**, and **`0` score-improved plays** (the 68 moves occurred only in `PackOpening` or before discards/losses).

Tracking `diag/p_hand_move` across training exposes the exact mechanism:

| Real Steps | `s1` `p_hand_move` | `s2` `p_hand_move` | `s3` `p_hand_move` | `ent_coef` |
|---|---|---|---|---|
| `~0.1M` (init) | `1.1e-3` | `1.4e-3` | `8.5e-4` | `0.030` |
| `~31M` | `3.0e-9` | `9.4e-9` | `1.5e-9` | `0.022` |
| `~72M` | `2.1e-15` | `4.0e-14` | `4.8e-20` | `0.012` |
| `~116M` | `5.3e-24` | `1.9e-23` | `2.9e-32` | `0.005` |
| `~200M` | `1.4e-32` | `5.5e-31` | `9.0e-26` | `0.005` |

**Plain-language explanation:**
Under our anti-fidget entropy formula `H_eff = (1 - p_move_any) * H_real`, every step where a move button is legal applies a downward push `−ent_coef × p_move × H_real` on that move button's probability, and our substep discount (`gamma = 0.997`) slightly penalizes every zero-reward move step. That balance worked for `MoveJoker` (`4.81–6.53/g` on all 3 seeds) because:
1. `MoveJoker` is only legal once you own `≥ 2` jokers (rare in early random play), and in the shop `H_real` is moderate (`~1.5–2.5` nats).
2. **`MoveCard` is legal on every single `SelectingHand` step from step 0**, where `H_real` is huge (`~4.5–5.5` nats across hundreds of legal plays/discards), while early random policies almost never hold order-sensitive combos (Hanging Chad, Photograph, Glass+Mult, Shoot the Moon+Baron/Steel).

As a result, during steps `0–30M` `MoveCard` absorbed relentless downward entropy push (`−0.030 × 5.0`) with zero positive scoring-order advantage, pushing its logit down to `−20` (`p ~ 1e-9`) by `31M` and `−70` (`p ~ 1e-30`) by `150M` — far past the point where PPO can ever re-explore it once the agent later builds order-sensitive joker boards!

---

## 4. Concrete Next Options for Owner Review

1. **Keep `--hand-moves` infrastructure merged (flag-off bit-identical), do NOT score `V3_CONF_1` / `V3_CONF_2`, and keep `ent100_200m` (`39.90%` / `38.10%`) as the standing record.**
2. **If we want to test `MoveCard` *actually active* (pure RL, zero scripts):**
   - **Option H1 (Fork from `ent100_200m` at `100M` or `150M` with fresh zero-init `hand_move_head` and `ent_coef = 0.005`):** Avoids the lethal `0–50M` `ent_coef = 0.030` crushing phase so `MoveCard` starts at `p ~ 0.1%` *only after* the policy already builds Photograph / Hanging Chad / Glass / Steel / Baron boards!
   - **Option H2 (Small symmetric exploration term or logit floor for `MoveCard` only):** Keep a tiny nonzero exploration floor (e.g., `p_hand_move` entropy weight calibrated to `H_real` scale, or delayed unlock after `50M`) — must still respect `lost_blind_extra_steps < 15.0`.
3. **Or pivot next campaign to the broader `(128, 64)` `36–40%` ceiling:** Six healthy `(128, 64)` recipes (`ent100_200m` `39.90%`, `arm_t_200m` `39.77%`, `fork50m_200m` `38.33%`, `ent100_300m` `38.10%`, `hand_moves_200m` `36.57%`, `entmv015` `36.17%`) now sit in the exact same `36.2%–39.9%` band with `73%–76%` of losses in Antes 6–8, pointing strongly at representation / critic / long-horizon planning rather than missing low-level action freedoms.

## 5. Runtime & Resource Accounting

- **Training wall time:** `157 min` (`05:49 -> 08:27 SGT`, `s3` `150 min`, `s1` `152 min`, `s2` `157 min`), `~21,000–22,300` fps/copy (`~63,700` aggregate steps/s).
- **Eval wall time (`9,000` `V3_DEV` games across `200M`, `100M`, `150M`):** `3 min 25 s` (`08:27 -> 08:30 SGT`, `12` workers, `--fast-amx`).
- **Peak RSS:** `~1.10 GiB` / copy (`guard.sh` limit `6.5 GiB` soft / `8.0 GiB` hard).
- **Job disk footprint:** `~17.1 GiB` (`guard.sh` cap `30 GiB`, `138 GiB` free on `/System/Volumes/Data`).
- **Power:** `AC Power` throughout (`80% -> 67%` charging).
- **Zero files deleted** (retention / close-out awaits owner decision).
