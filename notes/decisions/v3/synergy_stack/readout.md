# Readout: `v3_synergy_stack` (3-Way Pure-RL Synergy Stack + Dual Move Anchoring)

**Date:** 27 Dec 2026 (`10:15 SGT`)
**Driver:** Gemini 4 Neon (`gemini-4-neon-high`)
**Pre-Launch Reviewer & Post-Run Raw-Artifact Auditor:** Claude Opus 5.6 (`claudeAgent`, `claude-opus-5-6`, `effort: "high"`, read-only; audit archived at `notes/decisions/advisor/v3_synergy_stack_opus_postrun_audit.md`)
**Pushed `main` HEAD:** `a7c7713f` (`_native.abi3.so` `0ddf0796d20eee0b4e4a129780560deac47f3eccfb523801d82b358641bbd2e0`, `jackdaw 8eb474ef`)
**Job Directories:** Launch 2 `/Users/garfield007/personal_projects/balatro_rl/jobs/v3_synergy_stack_v2` (`19 GB` total, `17 GB` `runs/`); Launch 1 `/Users/garfield007/personal_projects/balatro_rl/jobs/v3_synergy_stack` (`2.4 GB` total, `454 MB` `runs/`, preserved untouched as audit evidence; zero file deletions)
**Verdict:** **`FAIL` (`G2_active_moves_3of3 = false`: `MoveJoker` starved on `0/3` copies; `G0` & `G1` PASS, `V3_DEV` pooled `32.03%`, `-7.87 pp` vs `ent100_200m`)**
**Holdouts:** `V3_CONF_1` (`1200000–1200999`) and `V3_CONF_2` (`1300000–1300999`) strictly untouched (this campaign scored only `V3_DEV` and `V3_SMOKE`).

---

## 1. Headline Results & Paired Comparisons (`V3_DEV`, `3 × 1,000 = 3,000` Games, Exact-FP32 `--fast-amx`)

### 1.1 Per-Copy & Pooled `200M` Readout (`gate_synergy_stack.json` + Raw `results.json.gz` / `summary.json`)

| Copy (`v3_synergy_stack`) | `V3_DEV` Win % | Mean Blinds | `joker_moves/g` | `on_best_order` (`rescues` / `lost_after_rescue`)* | `tarot/g` (`Death` reord/uses) | `hand_moves/g` (`pam` / `play_ord` / `imp`) | Lost-Blind Extra Steps | Train Last-5 `p_jm_h` / `p_m_sh` / `p_hm` |
|---|---:|---:|---:|---|---:|---|---:|---|
| `s1` | `36.8%` | `15.83` | `0.000` | `66.09%` (`1,440` / `70`) | `0.452` (`7 / 17`) | `0.000` (`0.000` / `0.000` / `0.000`) | `0.006` | `3.20e-8` / `2.28e-8` / `3.82e-8` |
| `s2` | `31.5%` | `14.56` | `0.000` | `64.13%` (`1,360` / `81`) | `0.267` (`5 / 7`) | `0.000` (`0.000` / `0.000` / `0.000`) | `0.007` | `2.38e-8` / `2.93e-8` / `4.40e-8` |
| `s3` | `27.8%` | `13.64` | `0.010` | `66.84%` (`1,205` / `92`) | `0.246` (`11 / 16`) | `0.034` (`0.019` / `0.008` / `0.000`) | `0.069` | `2.02e-6` / `9.32e-6` / **`3.03e-3`** |
| **Pooled (`3,000` games)** | **`32.03%`** (sd `4.52 pp`) | **`14.68`** | **`0.003`** (`0/3` active) | **`65.68%`** (`4,005` rescues / **`243`** lost) | **`0.322`** (**`23 / 40`** = `57.5%`) | **`0.011`** (`1/3` active; `s3` train `imp=0.001`) | **`0.029`** | Combined substep share `<= 0.0013` |

*\*Note on `gate_synergy_stack.json`: `joker_order_best_rate` and `joker_order_rescue_hands` are `null` in `gate_synergy_stack.json` because the gate looked up old key names instead of `summary.json`'s `on_best_order_share` and `rescues`. The `on_best_order` and `rescues` figures above are read directly from `summary.json` / `results.json.gz` (excluding skipped hands).*

### 1.2 Milestone Progression (`V3_DEV`, All Three `.VALID`, `ao_check=0`, `panel_valid=0`)

| Milestone | Pooled `V3_DEV` (sd) | `s1` | `s2` | `s3` | Mean Blinds |
|---|---:|---:|---:|---:|---:|
| `100M` | **`22.07%`** (`0.68 pp`) | `22.6%` | `21.3%` | `22.3%` | `13.93` |
| `150M` | **`26.67%`** (`2.90 pp`) | `30.0%` | `25.3%` | `24.7%` | `14.18` |
| `200M` (`final.zip`) | **`32.03%`** (`4.52 pp`) | `36.8%` | `31.5%` | `27.8%` | `14.68` |

### 1.3 Paired Deal-Level & Across-Copy Comparisons (`V3_DEV`, 3 Copies Pooled)

| Comparison (`200M` `V3_DEV`)* | `v3_synergy_stack` | Baseline | Δ | Paired Deal SE / 95% CI (`1,000` deals) | Across-Copy Welch 95% CI (`p`, `n=3 vs 3`) | `on_best_order` (`rescues` / `lost`) |
|---|---:|---:|---:|---|---|---|
| vs `ent100_200m` (standing record) | `32.03%` | `39.90%` | **`-7.87 pp`** | `1.04 pp` / `[-9.90, -5.83] pp` | `[-17.1, +1.4] pp` (`p = 0.075`) | `65.68%` (`4,005` / `243`) vs `75.06%` (`2,155` / `95`) |
| vs `arm_t_200m` (two-step Tarot) | `32.03%` | `39.77%` | **`-7.73 pp`** | `1.02 pp` / `[-9.73, -5.74] pp` | `[-18.5, +3.0] pp` (`p = 0.093`) | `65.68%` (`4,005` / `243`) vs `76.59%` (`2,059` / `114`) |
| vs `v3_hand_moves_fork100m` | `32.03%` | `26.67%` | **`+5.37 pp`** | `1.01 pp` / `[+3.38, +7.35] pp` | `[-22.3, +33.0] pp` (`p = 0.55`) | `65.68%` (`4,005` / `243`) vs `77.17%` (`1,913` / `101`) |

*\*Note: `ent100_200m` and `arm_t_200m` were scored on earlier `_native` builds with the same jackdaw commit (`8eb474ef`). Paired deal-level CIs reflect deal variance for these three trained copies; across-copy Welch CIs reflect training-seed variance (`n=3` copies per recipe).*

- **Deal-level 3-copy agreement (`v3_synergy_stack`, `1,000` deals):** `0/3 = 462`, `1/3 = 245`, `2/3 = 163`, `3/3 = 130` (`>= 1/3` winnable: `53.8%`, vs `61.8%` `ent100_200m` and `62.6%` `arm_t_200m`).
- **Gate breakdown (`gate_synergy_stack.json`):** `G0_complete_valid = true`, `G1_no_fidget_and_lost_blind_ceiling = true` (`0.029 < 15.0`), **`G2_active_moves_3of3 = false`** (`0/3` copies `>= 1.0/g`), `G3_new_record = false`.
- **Integrity & execution:** Trained `3 × 200M` in **`161 min`** (`07:12:53 -> 09:54:24 SGT`, `~20.7k fps`/copy, `0` guard stops, `0` move `ref_overflow`, `AC Power` logged at every check; `s3` logged `1` training dead end at `111.3M` steps). Evaluated all `9,000` `V3_DEV` games (`200M` + `100M` + `150M`) by `09:58:29 SGT` (`1 h 31 min` before the `11:30 AM SGT` cutoff): `ao_check=0`, `panel_valid=0`, `0` eval dead ends, `0` masked actions, `0` truncations (`1` forced exit on `s1` in the `100M` panel; `0` at `200M`). Unloaded `balatro.v3synergystack.chain` from `launchd` with `0` leftover processes.

---

## 2. Three Key Findings From This Campaign

### Finding 1: Launch 1 Post-Mortem — Detached `stop_grad(lse_real)` Violated Shift Invariance (Fixed in `a7c7713f`)
- Launch 1 (`jobs/v3_synergy_stack`, `06:28–06:33 SGT`) was cleanly halted by `guard.sh` at `4.16M` steps (`s2` non-finite `pg_loss`/`ent_loss`/`approx_kl`; `policy_net.1.weight` norm blew up `10×` to `181.2` at the `4.0M` checkpoint).
- **Root cause (confirmed by algebra, code diff, and clean Launch 2):** Parameterizing $z_{\text{final}}[a_m] = \text{stop\_grad}(\text{lse}_R) + z_{m,\text{raw}}$ broke softmax shift invariance in $z_R$: $\sum_{j \in R} \partial H_{\text{eff}}/\partial z_j = +s_r \pi_m H_{\text{real}} > 0$. Maximizing `ent_coef * H_eff` at from-scratch `ent_coef = 0.03` drove a positive-feedback shift into `policy_net` + `slot_head(SiLU)`.
- **Permanent fix (`a7c7713f`, Claude Opus 5.6 Round-2 `APPROVE`):** Kept exact gradient through `lse_real` in `scripts/v3_policy.py` and added the exact chain-rule term `g_anc_sum / s_r * p` inside Metal `write_logits_grad` (`scripts/v3_metal_train.mm`; verified in the Round-2 review at `6.7e-16` formula vs autograd across `4,320` float64 cases and `1.2e-7` real Metal vs PyTorch across `192` dual-anchor rows, plus `tests/test_v3_synergy_stack.py` and the `test_v3_{hand_moves_fork100m,tarot_steps,hand_moves}` / `test_ao_rule` / `test_data_csv_gz` suites). On the fixed code, `seed 2` held `policy_net.1.weight` norm `18.05` at `1M`, and Launch 2 completed all `3 × 200M` steps cleanly with `0` guard stops.

### Finding 2: `MoveJoker` Starvation (`0/3` Active) & Hypotheses on Dual Anchoring Under `H_eff`
- **Observed deficit:** With `MoveJoker` starved (`0.003/g`, `0/3` active), `on_best_order` fell from `75.06%` (`ent100_200m`) to **`65.68%`**, `rescues` nearly doubled (`2,155 -> 4,005`), and `blinds_lost_after_rescue` rose `2.56×` (`95` in `ent100_200m` `summary.json` -> **`243`** here; Ante 8 boss rescue losses specifically were `52` vs `38`, `~0.47 pp` direct wins). Meanwhile, Tarot (`--tarot-steps`) was active `3/3` (`0.322/g`, `23/40` = `57.5%` Death reorders) and `MoveCard` activated on `s3` (`0.034/g`, `0.019 plays_after_move/g`, `p_hm = 3.03e-3`).
- **Caveats on causality:** Because `--jmove-anchor`, `--tarot-steps`, and `--hand-moves --hmove-anchor` were combined without single-variable ablations, `MoveJoker` starvation is not proven to be the sole driver of `-7.87 pp` (`s1` won `36.8%` with `0.000` joker moves/g, level with `ent100_200m` `s2` `36.9%`, while `s3` won `27.8%`; across-copy Welch `p = 0.075`). Furthermore, unanchored recipes (`jm_silu_200m` and `v3_jm_silu_cap256`) also suffered `2/3` copy starvation.
- **Working hypothesis for `MoveJoker` + `MoveCard` suppression:** Under `jm_move_scale = 1.0` (the default when `--jm-ent-move` is omitted), `H_eff = (1 - p_m) * H_real` applies a downward entropy gradient $\partial H_{\text{eff}}/\partial z_m = -p_m s_r H_{\text{real}} < 0$ to every move entry on top of the `0.997^3` (`-0.9%`) substep discount tax. In Launch 2, `p_jm_h` and `p_m_sh` fell to `~1e-7..2e-7` by `100M` across all 3 copies and stayed low through `200M` (`~2e-8` on `s1`/`s2`, `2.0e-6` / `9.3e-6` on `s3`). By contrast, in `ent100_200m` (`move/moves` dipped to `0.001–0.024/g` around `10–20M` before recovering) and `arm_t_200m` (`p_move_shop` spanned `2.7e-5` to `0.27` in `1–50M`, mostly `< 0.03`, settling near `~0.1` from `100–150M`, with `199M` training `p_move_hand` `4e-5..2e-3` while late-ante rescue-hand eval `p_jm` was `1.69e-39` per `design.md`), unanchored `MoveJoker` did not anchor against `shop_head` in `Shop`, which may have made `Shop` recovery easier once `ent_coef` decayed.

### Finding 3: Raw-Data Decomposition of the `36%–40%` `(128, 64)` Ceiling (`ent100_200m` & `arm_t_200m` `V3_DEV`)

| Raw `V3_DEV` Finding (`ent100_200m` `39.90%` / `arm_t_200m` `39.77%`, `3 × 1,000` games) | Measured Raw Evidence | Takeaway for `40% -> 50%` |
|---|---|---|
| **Deal winnability headroom** | **`61.8%` / `62.6%`** of deals won by `>= 1/3` copies (`~44%` split `1/3` or `2/3`). | Variance & late-game execution, not unwinnable seeds. |
| **Late-ante Boss Blind cliff** | **`73.8%` / `75.3%`** of all losses in Antes 6–8; **`85.9%` / `84.9%`** of those on Boss Blinds; **`48.6%` / `50.1%`** near-misses (`chips/target >= 75%`, med `0.74–0.75`). | Modest late-ante scoring & boss gains flip hundreds of near-misses. |
| **All Winners vs All Ante 6–8 Losers (Economy & Scaling)** | Winners hold `+$12/shop` (`$52.9` vs `$40.9`, `72%` vs `65%` shops `>= $25`), more `xMult` (`1.50` vs `1.18`, `46.5%` vs `34.3%` `>=2 xMult`), and more vouchers (`0.90` vs `0.71`) at similar `shop_visits` (`15.9` vs `15.0`). `Arcana` packs remain rare (`0.054` `ent100` / `0.505` `arm_t` per game). | Scaling & economy quality separate Ante 8 winners from late losers. |
| **Top Ante 6–8 Boss killers** | `#1` `bl_final_vessel` (`216`/`219` losses, `41.5%` beat rate); `#2` `bl_final_acorn` (`111`/`121` losses, `19.8%` rescue); `#5` `bl_final_leaf` (`88`/`86` losses; `0/88` sold a joker, though `ent100` also beat it `233` times with only `10` sales and `arm_t` `1/229` — non-discriminating on its own, though `design.md` shows `SellJoker` raw logit `+2.1` vs `slot_head` `+33..+350`). | `slot_head(SiLU)` additive shift suppresses non-slot `SelectingHand` actions (`MoveJoker`, `MoveCard`, `SellJoker`, held consumables). |
| **Training critic & late entropy** | `ev` plateaus at `0.76–0.80` while `value_loss` rises (`0.23 -> 0.47`); `arm_t` last-5 blocks show `h_shop = 0.145–0.172`, `h_blind ~ 0.03`, `approx_kl ~ 0.003` (`ent100` did not log `h_shop`/`h_blind`). Crucially, **`v3_jm_silu_cap256` (`256/128`) already ran and scored `26.60%` `FAIL`** (`ev = 0.787` vs `0.780`, `1/3` active moves). | Naive MLP widening (`cap256`) did **not** raise critic `ev`; breaking `~0.78` requires better critic training/features or architecture, not just width. |

---

## 3. Recommended Next Options (For Owner Decision)

1. **Option A — Re-test 3-way stack with unanchored `MoveJoker` + anchored `MoveCard` (or modest `--jm-ent-move`):**
   - Keeps `ent100_200m` / `arm_t_200m`'s proven `3/3` `MoveJoker` activation in `Shop` while keeping `--tarot-steps` + `--hand-moves --hmove-anchor`.
   - *Caution on `--jm-ent-move 0.0` (old "Fix A"):* Commit `4813743b` replaced unweighted `H_real` after `jm_softsign` collapsed to `2.03%` (`85–92%` steps spent moving). If testing reduced move entropy penalty with `--jmove-anchor`, test an intermediate value (the prior `--jm-ent-move 0.015` test scored `36.17%` with `3/3` active copies) with a short `10M` prototype first to verify zero fidget before committing a full `3 × 200M` run.
2. **Option B — Root-cause `SelectingHand` logit centering (`slot_head` zero-mean across legal `< 436` slots):**
   - Fixes the `slot_head(SiLU)` `+33..+350` additive shift at its source rather than per-head anchoring, keeping `MoveJoker`, `MoveCard`, `SellJoker`, and held `UseConsumable` on the same scale as `PlayHand`/`Discard` in `SelectingHand` without removing `Shop`'s natural dynamics.
3. **Housekeeping / Cleanup (Pending Explicit Owner Approval — Zero Deletions Performed):**
   - `~/Library/LaunchAgents/balatro.v3synergystack.chain.plist` is unloaded from `launchd` but still on disk with `RunAtLoad = true` (at next login, `chain.sh` would skip training and rewrite `gate_synergy_stack.json`). Requesting owner approval to remove/move the plist, and to archive or clean `jobs/v3_synergy_stack` (`2.4 GB`) and `jobs/v3_synergy_stack_v2` (`19 GB`).
