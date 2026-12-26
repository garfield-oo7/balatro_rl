# Readout — `v3_hand_moves` (`--hand-moves` / `MoveCard` on `(128, 64)` `ent100_200m`)

- **Date:** 26 Dec 2026 (`05:49:58–08:30:29 SGT` / `03:19:58–06:00:29 IST`)
- **Merged `main` commit:** `d80b5139` (second parent `edf22c69`; pre-launch GPT-6.3-Astra **`APPROVE`** on `bb20d810`)
- **Isolated native extension:** `_native.abi3.so` SHA-256 `e24633d4c6fcf18b2b9000e06dd268715090af31a641f7d4b818e650bdb8ee89` (`jackdaw 8eb474efd23f21eb12bc4f68648512a808fdfdcd`)
- **Job folder:** `/Users/garfield007/personal_projects/balatro_rl/jobs/v3_hand_moves`
- **Gate verdict:** **`PASS_HEALTHY`** (`gate_hand_moves.py` exit `2`; `G0=true`, `G1=true`, `G2=true`, `G3_new_record=false`)
- **Raw-artifact audit:** Reconciled against fresh read-only GPT-6.3-Astra raw-artifact audit ([v3_hand_moves_readout_astra_review.md](../../advisor/v3_hand_moves_readout_astra_review.md)) across all `9,000` evaluation games (`39` gzipped files SHA-256 verified) and `7,983` training log blocks.
- **Holdouts:** **`V3_CONF_1` and `V3_CONF_2` remain strictly untouched.** `ent100_200m` (`39.90%` `V3_DEV` / `38.10%` `V3_CONF_1`) remains the standing record.

---

## 1. Headline `V3_DEV` Results (`3 × 1,000 = 3,000` Deals per Milestone)

| Milestone | `s1` WR | `s2` WR | `s3` WR | Pooled WR (`wins/3000`) | Copy Mean ± SD | Wilson 95% CI | Mean Blinds | `JM/g` (pooled) | `HM/g` (pooled) | Dead / Mask / Trunc |
|---|---|---|---|---|---|---|---|---|---|---|
| `100M` | `23.40%` | `22.20%` | `21.50%` | `22.37%` (`671/3000`) | `22.37% ± 0.96%` | `[20.91%, 23.89%]` | `13.784` | `5.401` | `0.006` | `0 / 0 / 0` |
| `150M` | `33.20%` | `27.30%` | `34.20%` | `31.57%` (`947/3000`) | `31.57% ± 3.73%` | `[29.93%, 33.25%]` | `14.369` | `8.539` | `0.023` | `0 / 0 / 0` |
| **`200M` (final)** | **`34.40%`** | **`35.50%`** | **`39.80%`** | **`36.57%` (`1097/3000`)** | **`36.57% ± 2.85%`** | **`[34.86%, 38.31%]`** | **`14.309`** | **`5.536`** | **`0.023`** | **`0 / 0 / 0`** |

### Paired Comparisons on `V3_DEV` (`1,000` Shared Game Seeds `1100000–1100999`)

| Baseline | Baseline `V3_DEV` WR | `v3_hand_moves` `V3_DEV` WR | Paired Delta (pp) | SE (pp) | 95% CI (pp) |
|---|---|---|---|---|---|
| `ent100_200m` (standing record) | `39.90%` (`1197/3000`) | `36.57%` (`1097/3000`) | **`−3.33`** | `0.97` | `[−5.24, −1.42]` |
| `arm_t_200m` (two-step Tarot) | `39.77%` (`1193/3000`) | `36.57%` (`1097/3000`) | **`−3.20`** | `1.01` | `[−5.17, −1.23]` |
| `fork50m_200m` | `38.33%` | `36.57%` | `−1.77` | — | — |
| `entmv015` | `36.17%` | `36.57%` | `+0.40` | — | — |
| `noao200m` | `27.10%` | `36.57%` | `+9.47` | — | — |

---

## 2. Per-Copy 200M Safety, Economy & Move Telemetry (`V3_DEV` + Final Training Logs)

| Copy | `V3_DEV` WR | Blinds | `Sells/g` (eval / train last-5) | `Rerolls/g` | `Skips/g` | `JMove/g` (caps) | `HMove/g` (moves / games / caps) | `Lost-Blind Extra` | `Train Last-5 Comb. Share` | `Train H @ 150M` |
|---|---|---|---|---|---|---|---|---|---|---|
| `s1` | `34.40%` | `13.877` | `3.84` / `3.74` | `11.48` | `5.86` | `5.260` (`4`) | `0.002` (`2` / `2` / `0`) | `0.860` | `11.96%` (`11.96% + 0.00%`) | `0.1639` |
| `s2` | `35.50%` | `14.774` | `4.05` / `4.09` | `11.01` | `5.24` | `6.534` (`11`) | `0.036` (`36` / `7` / `3`) | `5.687` | `12.44%` (`12.44% + 0.00%`) | `0.1498` |
| `s3` | `39.80%` | `14.275` | `4.13` / `4.16` | `10.53` | `5.74` | `4.813` (`9`) | `0.030` (`30` / `7` / `1`) | `0.754` | `9.76%` (`9.76% + 0.00%`) | `0.1838` |
| **Pooled / Mean** | **`36.57%`** | **`14.309`** | **`4.01` / `3.99`** | **`11.01`** | **`5.61`** | **`5.536` (`24`)** | **`0.023` (`68` / `16` / `4`)** | **`2.462`** | **`11.39%`** | **`0.1658`** |

### Preregistered Secondary Metrics (`200M` `V3_DEV`, `3,000` Games)

| Metric | Value |
|---|---|
| Best joker order share | **`74.43%`** |
| Strict shop sales (`SellJoker` in shop) | **`3,966 / 1,000` games (`3.966/g`)** |
| Ante 5 / 6 / 7 / 8 Boss clear rates | **`83.13%` / `70.97%` / `56.40%` / `36.57%`** |
| Ante 1–8 loss counts (`1,903` losses) | `67, 68, 31, 104, 236, 365, 437, 595` (**Antes 6–8 share: `73.41%`**, `1,397/1,903`) |
| Training dead ends (`dead_ends.jsonl`) | `1` total (`s3` at `168,218,422` steps during `PackOpening`); **`0` eval dead ends** |

### Hand-Move & Lost-Blind Milestone Evolution (`V3_DEV`)

| Milestone | Hand Moves / Games / Caps | Undos | Plays After HMove | Played / Held Order Changes | Score-Improved Plays | Pooled Lost-Blind Extra Steps |
|---|---|---|---|---|---|---|
| `100M` | `18` / `4` / `1` | `1` | `0` | `0` / `0` | `0` | `0.143` |
| `150M` | `68` / `12` / `5` | `5` | `4` (`s2`) | `4` / `1` (`s2`) | `0` | `10.016` (`s2 = 27.752` across `727` losses) |
| `200M` | `68` / `16` / `4` | `3` | `0` | `0` / `0` | `0` | `2.462` (`s2` recovered to `5.687`) |

- **Gate verdict (`PASS_HEALTHY`):**
  - `G0_complete_valid`: **PASS** (`3/3` `final.zip`, `200M`/`100M`/`150M` `.VALID`, `ao_check=0`, `panel_valid=0`, zero guard stops/alarms).
  - `G1_no_fidget_and_lost_blind_ceiling`: **PASS** (final pooled lost-blind extra steps `2.462 < 15.0`, max copy `5.687 < 15.0`; last-5 combined substep share `9.76%–12.44% < 25%`; joker cap hits/g `≤ 0.011 < 1.0`, hand cap hits/g `≤ 0.003 < 1.0`). Note: `s2` transiently exceeded the `15.0` ceiling at the `150M` milestone (`27.752`) before recovering by `200M`.
  - `G2_active_moves_3of3`: **PASS** (`joker_moves/g = 4.81–6.53 >= 1.0` on `3/3` copies; `sells/g = 3.74–4.16`). Note that `G2` gates active *joker* moves, so `PASS_HEALTHY` is compatible with essentially unused hand moves.
  - `G3_new_record`: **FAIL** (`36.57% <= 39.90%`, `s1 = 34.4% < 35%`).

---

## 3. Hand-Move Usage & Diagnostic Findings

Across all three `V3_DEV` milestones (`9,000` games), **zero score-improved plays** were recorded from hand reordering:
- At `200M`, **`67` of `68`** hand moves occurred during `PackOpening` and `1` (`s1`, seed `1100163`, won) occurred before a discard in Blind 1 (`0` plays after a hand move).
- At `150M`, `s2` executed `4` plays after a hand move (`4` played-order changes, `1` held-order change), none of which improved hand score.

Nearest logged `diag/p_hand_move` across training (note: `diag/p_hand_move` samples `512` rollout rows and averages over eligible hand-phase decisions, excluding `PackOpening`):

| Real-Step Target | `s1` `p_hand_move` | `s2` `p_hand_move` | `s3` `p_hand_move` | `ent_coef` |
|---|---|---|---|---|
| First logged (`~81k`) | `1.86e−3` | `2.82e−3` | `1.30e−3` | `0.030` |
| `31M` | `1.35e−11` | `1.34e−8` | `9.74e−9` | `0.022` |
| `72M` | `1.14e−15` | `6.70e−12` | `1.30e−16` | `0.012` |
| `116M` | `1.11e−23` | `2.85e−24` | `1.77e−32` | `0.005` |
| `150M` | `1.54e−29` | **`0.0407`** | `3.38e−30` | `0.005` |
| Last logged (`~200M`) | `5.02e−29` | `5.66e−31` | `9.01e−26` | `0.005` |

**Interpretation (grounded in observed logs):**
- Weighted entropy `H_eff = (1 - p_move_any) * H_real` combined with the `0.997` substep discount is a **plausible contributor** to the early drop in `p_hand_move`: during steps `0–30M`, observed mean hand-phase entropy was `3.66–3.78` nats versus `0.77–0.78` nats in the shop (max observed shop entropy `1.35`), and `MoveCard` is legal whenever the player holds `≥ 2` cards with an available legal move under the cap, whereas `MoveJoker` requires `≥ 2` jokers.
- However, this single run **does not isolate** entropy push from policy-gradient / discount effects and **does not prove rediscovery is impossible**: late training contained real transient spikes (`s2` reached `p_hand_move = 0.0407` at `150,023,682` steps; `s1` reached `0.0287` at `177,181,468` steps), which coincided with `s2`'s temporary `150M` hand-move activity (`4` plays after move) and elevated lost-blind extra steps before decaying back down by `200M`.

---

## 4. Next Options for Owner Review

1. **Keep `--hand-moves` merged on `main` (flag-off bit-identical), leave `V3_CONF_1` / `V3_CONF_2` unscored, and keep `ent100_200m` (`39.90%` / `38.10%`) as the standing record.**
2. **If we want a direct test of *active* `MoveCard` (pure RL, zero scripts):**
   - **Option H1 (Warm-start / fork from `ent100_200m` at `100M` or `150M` where `ent_coef = 0.005`, with fresh zero-initialized `hmove_out`):** Skips the `0–100M` high-entropy ramp (`0.030 -> 0.005`) so `MoveCard` begins with zero initial logit only after the policy already reaches order-sensitive joker/enhancement boards.
   - **Option H2 (Dedicated small exploration floor / separate move-entropy weight for `MoveCard`):** Preserves a small nonzero exploration budget on `MoveCard` while keeping the `lost_blind_extra_steps < 15.0` safety ceiling.
3. **Or pivot the next campaign toward breaking the `36.2%–39.9%` `(128, 64)` cluster:** Six healthy `(128, 64)` recipes (`ent100_200m` `39.90%`, `arm_t_200m` `39.77%`, `fork50m_200m` `38.33%`, `ent100_300m` `38.10%`, `hand_moves_200m` `36.57%`, `entmv015` `36.17%`) sit in the same band with `73%–76%` of losses in Antes 6–8; since this run barely exercised `MoveCard` for scoring, whether representation/critic/long-horizon changes or an active `MoveCard` recipe breaks the ceiling remains an open hypothesis.

---

## 5. Runtime, Provenance & Resource Accounting

- **Training completion times:** `s1 = 153.3 min`, `s2 = 157.0 min`, `s3 = 149.4 min` (overall wall `157 min`, `05:49:58 -> 08:27:01 SGT`, `~63,700` aggregate steps/s).
- **Eval wall time (`9,000` `V3_DEV` games across `200M`, `100M`, `150M`):** `3 min 25 s` (`08:27:01 -> 08:30:26 SGT`, `12` workers, `--fast-amx`).
- **Peak RSS (from `heartbeats.tsv`):** `1,269,344 KiB = 1.211 GiB` / copy (Heartbeat 14; well below `6.5 GiB` soft / `8.0 GiB` hard guard limits).
- **Disk footprint:** `18.96 GiB` whole job (`16.89 GiB` in guard-monitored `runs/` + `logs/` vs `30 GiB` cap).
- **Power:** Observed on `AC Power` at launch (`80%`, not charging), evaluations, and completion (`67%`, charging); continuous polling was not logged beyond `guard.sh`'s 30s battery check (zero battery stops).
- **File lifecycle:** Automated `--keep-ckpt 2` pruned 6 earlier rolling checkpoints during training and `finalize_panel.py` replaced 39 uncompressed eval files with verified `.gz` copies; **zero manual close-out deletions** have been performed (retention/close-out awaits owner review).
