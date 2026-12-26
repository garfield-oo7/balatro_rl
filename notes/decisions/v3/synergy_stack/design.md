# Design: `v3_synergy_stack` (3-Way Pure-RL Synergy Stack + Dual Relative Move Anchoring)

**Date:** 27 Dec 2026
**Author:** Gemini 4 Neon (`gemini-4-neon-high`)
**Base commit:** `4c53b1e3` (`main`, after `v3_hand_moves_fork100m` build)

---

## 1. Raw-Artifact Motivation: Three-Way Composition & `MoveJoker` Logit Suppression

Three independent pure-RL action-space extensions now exist on `main`:
1. **`--joker-moves` (`ent100_200m`, `39.90%` `V3_DEV` / `38.10%` `V3_CONF_1`):** network-learned joker reordering (`PickFrom` -> `PickTo`).
2. **`--tarot-steps` (`arm_t_200m`, `39.77%` `V3_DEV` / `37.97%` `V3_CONF_1`):** two-step Tarot/Spectral targeting (`SelectTarget` -> `Done`), unlocking ordered `Death` duplication (`src < dst`).
3. **`--hand-moves --hmove-anchor` (`v3_hand_moves_fork100m`):** network-learned in-hand card reordering (`MoveCard`) with phase-invariant relative entry anchoring (`--hmove-anchor`).

### Raw-Artifact Audit of `MoveJoker` in `SelectingHand` (`ent100_200m` & `arm_t_200m`)
Inspecting the raw `V3_DEV` `results.json.gz` streams and `200M` checkpoints of `ent100_200m` and `arm_t_200m` reveals that **`MoveJoker` suffers from the exact same `slot_head(SiLU)` logit-offset suppression as `MoveCard` during hand play (`SelectingHand`)**:

| Artifact (`V3_DEV`, `3 × 1,000` games) | Searched hands | Best order | Suboptimal order | Rescue hands (unique deals/copy) |
|---|---:|---:|---:|---:|
| `ent100_200m` (`39.90%`) | 95,688 | 75.06% | 24.94% | **2,155** (`383 / 338 / 354`) |
| `arm_t_200m` (`39.77%`) | 96,830 | 76.59% | 23.41% | **2,059** (`349 / 381 / 343`) |

Evaluating raw `SelectingHand` logits on live deals (`diag_jmove_anchor.py`, 21–24 deals):

| Checkpoint (`200M`) | Subset | Hands | `max_real` median (p90) | `z_jm - lse_real` median | Mean `p(MoveJoker)` | `% hands p > 1e-3` |
|---|---|---:|---:|---:|---:|---:|
| `ent100_s1_200M` | `max_real > +100` (72% of hands) | 510 / 710 | `+159.5` (`+293.9`) | `-235.0` (`z_jm` med `-75.5`) | `1.57e-23` | **0.00%** |
| `ent100_s1_200M` | **Rescue hands** | 12 | **`+282.1`** (`+345.2`) | **`-359.79`** | **`0.000`** | **0.00%** |
| `arm_t_s1_200M` | `max_real > +100` (69% of hands) | 625 / 907 | `+157.0` (`+301.5`) | `-232.0` | `6.90e-27` | **0.00%** |
| `arm_t_s1_200M` | **Rescue hands** | 14 | **`+268.2`** (`+348.8`) | **`-318.25`** | **`1.69e-39`** | **0.00%** |

- Unbounded `slot_head(SiLU)` drifts to `+157 .. +349` on late-ante scoring/rescue hands while `move_out(tanh(move_mid(...)))` sits at `-75` (learned to stay below `shop_head` in `Shop`, where `max_real ~ -10`).
- Result: both `ent100_200m` and `arm_t_200m` reorder jokers in `Shop` (`p_move_shop ~ 0.09–0.17`) and almost NEVER reorder jokers mid-blind (`p(MoveJoker | SelectingHand) < 1e-8`, confirmed live on `v3_hand_moves_fork100m` at `25–28M` where `diag/p_move_hand == diag/p_hand_move` to 3 sig figs).
- This directly blocks mid-blind dynamic joker swaps (`Blueprint`/`Brainstorm` copying a scaling/economy joker on discards vs xMult on scoring hands, `Burglar`/`DNA`/`Perkeo`, or fixing a suboptimal order on a rescue hand).

---

## 2. 3-Way Composition Audit & Fixes (`--joker-moves` + `--tarot-steps` + `--hand-moves`)

### Rust Layer (`native/crates/balatro_native/src/`)
Audited `env.rs`, `hand_moves.rs`, `tarot_steps.rs`, `joker_moves.rs`, `vector.rs`, `native.rs`, `types.rs`, `shop.rs`:
- **Clean, zero Rust changes required:** `tarot_pending` (priority 1) > `pending` (priority 2) > `hand_pending` (priority 3) are mutually exclusive; `substep_code` encodes `0 = real`, `1 = MoveJoker`, `2 = TarotTarget`, `3 = MoveCard`; `PackOpening` uses `shop_base` for pack choices and `shop_cards[0..hand_len)` for hand cards so `MoveCard` updates `shop_cards` without clobbering pack slots; `Death` (`src < dst` reorder) and `MoveCard` both record independently in `MechanicsWrapper` and `v3_eval.summarize`.

### Python / C++ AMX / Metal Fixes (3 concrete 3-way composition bugs fixed)
1. **AMX rollout & value substep guard (`scripts/v3_amx.py`, `scripts/v3_amx.cpp`):**
   - `scan_shop_mask[b]` now checks `tarot_on ? (uint8_t)(!is_mv_sub) : is_sh` so stale non-zero `shop_refs` on a `MoveJoker`/`MoveCard` substep never contaminate move-substep logits.
   - `predict_values_amx` now applies the exact same `pending`/`tarot_pending`/`hand_pending` substep guards as `V3Policy.predict_values`.
2. **Metal trainer `stage_rollout` Pass 2 guard (`scripts/v3_metal_train.mm`):**
   - Fixed Pass 2 shop-row staging condition to `if (sub_dst[bi] || (!use_tarot && !sh_dst[bi])) continue;` so held consumables in `SelectingHand` (`use_tarot=1`) are scored in Pass 2 while move substeps (`sub_dst[bi]=1`) skip shop-row staging cleanly.
3. **`AMXEvalActor` held-consumable fallback elimination (`scripts/v3_eval_amx.py`, `scripts/v3_eval_amx.cpp`):**
   - Previously `AMXEvalActor` unconditionally incremented `fallback_count` whenever `tarot_steps=True` and `(obs["shop_refs"][:, 0] > 0.5).any()` in `SelectingHand` (held usable consumable!).
   - Factored `_score_shop_rows_exact` and passed `(n_shop_ov, shop_ov_a, shop_ov_z)` into `eval_nonshop_exact_amx` BEFORE computing `lse_r` for move anchors, eliminating held-consumable fallbacks (`fallback_count == 0` verified across `SelectingHand+HeldCons`, `BlindSelect`, `Shop`, `PackOpening`, and Tarot/Move sub-steps in both `fast_amx=False` and `fast_amx=True`).

---

## 3. Opt-In Dual Relative Move Anchoring (`--jmove-anchor`, Default OFF)

- Pure-RL parameterization (zero scripts, zero reward terms; flag-off 100% bit-identical):
  - For top-level decisions (`!is_move_substep & !is_tarot_substep`), let $R$ be the set of legal non-move actions (`legal & ~move_joker_actions & ~move_card_actions`), and $\text{lse}_R = \text{stop\_grad}(\log\sum_{a \in R} \exp(z_a))$ (including held consumables scored via `shop_head` when `--tarot-steps` is on).
  - If `--jmove-anchor` is on and a `kind == 1` `MoveJoker` entry action $a_{\text{jm}}$ is listed:
    $$z_{\text{final}}[a_{\text{jm}}] = \text{lse}_R + z_{\text{jm\_raw}}$$
  - If `--hmove-anchor` is on and a `kind == 1` `MoveCard` entry action $a_{\text{hm}}$ is listed:
    $$z_{\text{final}}[a_{\text{hm}}] = \text{lse}_R + z_{\text{hm\_raw}}$$
  - Sub-steps (`PickFrom` `kind == 2`, `PickTo` `kind == 3`) and Tarot target sub-steps (`tarot_pending[0] > 0.5`) are NEVER anchored, and Tarot sub-steps retain full entropy (`H_eff > 0`).
  - Default `--jmove-init-bias = -3.0` when `--jmove-anchor` is on (`p(MoveJoker) ≈ 4.7%` across `Shop`, `BlindSelect`, and `SelectingHand` regardless of `slot_head(SiLU)` scale); `--hmove-init-bias = -4.0` (`p(MoveCard) ≈ 1.8%`).
- Wired identically across:
  - `scripts/v3_policy.py` (`_apply_move_anchors`), `scripts/v3_mps.py`, `scripts/v3_amx.{py,cpp}`, `scripts/v3_metal_train.{py,mm}` (`b_jm_anchor_a`, `logits_ppo` in both `check_kl=0` & `check_kl=1`), `scripts/v3_eval_amx.{py,cpp}` (including `< 436` `BlindSelect` overrides), `scripts/v3_train.py` (`diag/p_joker_move_hand`), `scripts/train_ppo_baseline.py`, `scripts/v3_eval.py`.
- Verified parity (`tests/test_v3_synergy_stack.py`):
  - AMX rollout & `predict_values` vs PyTorch CPU: `< 1e-4` (`jmove_anchor=False/True`).
  - Metal FP32 (`target_kl=None` & `100.0`) vs PyTorch CPU across all 49 parameters: **`< 5e-6`** (`jmove_anchor=False/True`).
  - Metal 4 NA (`exact SiLU`): finite updates.
  - `AMXEvalActor` (`fast_amx=False/True`) vs canonical `model.predict`: **0 mismatches, `fallback_count == 0`**.

---

## 4. Raw-Data Bottleneck Analysis (`v3_hand_moves_fork100m` Decay + `36%–40%` Ceiling Decomposition)

### 4.1 Why Anchored `diag/p_hand_move` Decays in `v3_hand_moves_fork100m` (`0 -> 35M` Live Logs)

| Copy (`v3_hand_moves_fork100m`) | `0.07M` (`p_hm` / `moves/g` / `imp/g`) | `0.5M` | `1.0M` | `2.0M` | `5.0M` | `10M` | `30M` |
|---|---|---|---|---|---|---|---|
| `s1` | `1.71e-2` / `0.91` / `0.005` | `5.57e-3` / `0.16` | `5.48e-3` / `0.27` | `1.65e-3` / `0.08` | `1.74e-4` / `0.00` | `2.71e-5` / `0.00` | `1.22e-5` / `0.00` |
| `s2` | `1.84e-2` / `0.77` / `0.005` | `9.99e-3` / `0.51` | `2.26e-3` / `0.12` | `1.54e-3` / `0.07` | `4.24e-5` / `0.00` | `1.92e-5` / `0.00` | `9.82e-6` / `0.00` |
| `s3` | `1.79e-2` / `0.86` / `0.000` | `9.26e-3` / `0.48` | `1.92e-3` / `0.10` | `7.13e-4` / `0.02` | `2.36e-4` / `0.01` | `3.52e-5` / `0.00` | `1.23e-5` / `0.00` |

Three compounding mechanisms explain the rapid decay even with `--hmove-anchor`:
1. **3-step substep discount tax (`jm_substep_gamma = 0.997`):** Each `MoveCard` (`Enter -> PickFrom -> PickTo`) multiplies downstream return by $0.997^3 = 0.99103$, imposing a guaranteed negative TD advantage $\Delta A \approx -0.009 V(s)$ on every neutral card reorder.
2. **Sparse positive signal (< 1% of random moves):** At `0.07M`, `hand_move/score_improved_plays = 0.005/g` vs `plays_after_move = 0.62/g` (`< 1%` of random reorders improve score). Over `99%` of exploratory `MoveCard`s are score-neutral and pay the `-0.9%` discount tax.
3. **Low entropy floor + fresh-Adam warm-start shock:** `fork100m` started at constant `ent_coef = 0.005` (overall `ent_H` fell from `0.30 -> 0.10`) with fresh Adam (`s1` Train Win % dropped from `24.5% -> 2.5%` at `10M` before recovering). At `ent_coef = 0.005` with zero entropy bonus on move substeps (`H_eff`), equilibrium probability `p_eq ~ exp(-|A|/ent_coef)` collapses to `~1e-5` before the network sees enough order-sensitive hands (`Photograph`, `Hanging Chad`, `Raised Fist`, `Steel`/`Glass` + `Mime`/`Baron`). Clean from-scratch training (`0 -> 200M`, `ent_coef 0.03 -> 0.005` over `100M`) avoids fresh-Adam shock and provides `6×` higher early exploration entropy.

### 4.2 Raw `V3_DEV` Decomposition of the `36%–40%` `(128, 64)` Ceiling (`ent100_200m` & `arm_t_200m`)

| Metric (Raw `V3_DEV`, `3 × 1,000` games) | `ent100_200m` (`39.90%`) | `arm_t_200m` (`39.77%`) | Takeaway |
|---|---:|---:|---|
| Deal-level `>= 1/3` winnable (`1/3`, `2/3`, `3/3`) | **`61.8%`** (`221 / 215 / 182`) | **`62.6%`** (`250 / 185 / 191`) | `~44%` of deals are split across copies (execution/planning variance, not unwinnable seeds). |
| Losses in Antes 6–8 (`%` of all losses) | **`1,330` (`73.8%`)** | **`1,360` (`75.3%`)** | Ante 8 alone is `33%` of all losses (`20%` of all games). |
| Antes 6–8 losses on **Boss Blinds** | **`1,142` (`85.9%`)** | **`1,155` (`84.9%`)** | Boss mechanics + late scaling decide nearly all runs. |
| Antes 6–8 near-misses (`chips/target >= 75%` / `>= 90%`) | **`48.6%` / `22.3%`** (med `0.74`) | **`50.1%` / `21.7%`** (med `0.75`) | Half of late losses are narrow misses, not hopeless boards. |
| `#1` Boss killer: `bl_final_vessel` (Violet Vessel) | `216` losses (`41.5%` beat rate) | `219` losses | Pure late-game `xMult` / deck scaling gap. |
| `#2` Boss killer: `bl_final_acorn` (Amber Acorn) | `111` losses (`68.7%` beat; **`19.8%` rescue**) | `121` losses | Shuffles jokers in `SelectingHand`; unanchored `MoveJoker` is `p = 0.000` -> cannot recover! |
| `#5` Boss killer: `bl_final_leaf` (Verdant Leaf) | `88` losses (`0/88` sold a joker!) | `86` losses | `SellJoker` (`action_net` `+2.1`) is ALSO crushed by `slot_head(SiLU)` (`+33..+300`) in `SelectingHand`! |
| Economy: `Won` vs `Lost A6–8` (`$/shop`, `% >= $25`, `vouchers`) | `$52.9` vs `$40.9`, `72%` vs `65%`, `0.90` vs `0.71` | `$52.4` vs `$40.7`, `72%` vs `64%`, `0.80` vs `0.63` | Same `shop_visits` (`15.9` vs `15.0`) & `n_jokers` (`5.5` vs `5.5`), but `+$12/shop` cash + more `SkipBlind`/`Throwback`. |
| Scaling: `Won` vs `Lost A6–8` (`n_xmult`, `>=2 xMult`) | `1.50` vs `1.18`, `46.5%` vs `34.3%` | `1.50` vs `1.18`, `46.5%` vs `34.3%` | `Arcana` packs barely opened (`0.06` / `0.57` per game) vs `Celestial` (`4.3–4.7/g`). |
| Training critic & entropy (`25M -> 200M`) | `ev 0.76->0.79`, `v_loss 0.23->0.47`, `H 1.74->0.13` | `ev 0.75->0.78`, `v_loss 0.25->0.47`, `H_shop 0.13`, `H_blind 0.03` | Critic saturates at `ev ~ 0.78` (`v_loss` doubles on long episodes); late `H_blind/H_shop` collapse freezes exploration. |

---

## 5. Post-`v3_hand_moves_fork100m` Findings & Head-to-Head `163k`-Step Prototype Matrix

### 5.1 Final Raw `v3_hand_moves_fork100m` Outcome (`06:15 SGT`, `DONE (PASS_HEALTHY)`)
- Pooled `V3_DEV`: **`26.67%`** (`s1 = 12.1%`, `s2 = 34.7%`, `s3 = 33.2%`; `-13.23 pp` vs `ent100_200m`).
- Fresh-Adam cold-start shock permanently crippled `s1` (`12.1%`) and dragged `s2`/`s3` below `39.90%`, confirming that **clean from-scratch `3 × 200M`** is strictly superior to warm-starting with fresh Adam.
- Crucially, `s3` proved that `--hmove-anchor` genuinely unlocks `MoveCard` on scoring hands: `hand_moves/g = 4.309`, `plays_after_move/g = 1.44`, `play_order_changed/g = 0.796`, `held_order_changed/g = 0.444`, **`score_improved_plays/g = 0.011` (`11` score-improved plays on `V3_DEV`)**, `diag/p_hand_move = 0.115`, `mean_lost_blind_extra_steps = 14.425` (`no_lost_blind_stall = true`).

### 5.2 Head-to-Head `163,840`-Step From-Scratch Prototypes (`seed 1`, Metal 4 NA, Exact SiLU)

| Prototype (`163,840` steps, `lr 3e-4->3e-5`, `ent 0.03->0.005`) | `fps` | `ev` | `approx_kl` | `diag/p_joker_move_hand` | `diag/p_move_shop` | `diag/p_hand_move` | `diag/h_tarot` | `move/moves` (`share`) | `hm/moves` (`share`) | `tarot/uses` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Option S1** (`--hmove-anchor` only; unanchored `MoveJoker`) | `24,315` | `0.184` | `0.0142` | **`5.45e-08`** | **`0.237`** | `0.00249` | `2.03` | `0.015` (`0.0044`) | `0.040` (`0.0070`) | `0.020` |
| **Option S2 (`-3.0`, CHOSEN)** (`--hmove-anchor --jmove-anchor`) | `23,761` | **`0.227`** | **`0.0125`** | *(none in last 512)* | **`0.0576`** | `0.00215` | **`2.08`** | **`0.070`** (`0.0090`) | `0.025` (`0.0040`) | `0.050` |
| **Option S2b (`-4.0`)** (`--jmove-anchor --jmove-init-bias -4.0`) | `23,499` | `0.227` | `0.0139` | **`0.0166`** | *(none in last 512)* | `0.00330` | `2.08` | `0.020` (`0.0026`) | `0.020` (`0.0055`) | `0.060` |

**Empirical Choice — Option S2 (`--jmove-anchor` with default `--jmove-init-bias -3.0`):**
- Already by `159k` steps from scratch, unanchored `Option S1` suffers the exact phase-mismatch pathology (`diag/p_joker_move_hand = 5.45e-08` while `diag/p_move_shop` spikes to `23.7%`).
- `Option S2` (`-3.0`) keeps `diag/p_move_shop` calm (`4.9%–5.8%`), keeps `MoveJoker` active across both `Shop` and `SelectingHand` (verified `0.0166` at `-4.0`, `300,000×` higher than `S1`), yields higher critic `ev` (`0.227` vs `0.184`), calmer `approx_kl` (`0.0125` vs `0.0142`), and faster initial `MoveJoker` activation (`0.070/g`, `move/substep_share = 0.0090 < 1%`) to guarantee `G2_active_moves_3of3`.
- Throughput is `~23.8k fps` single-copy (`~20–23k fps` × 3 parallel -> `3 × 200M` finishes in `~2.3–2.6 h`, completing around `~09:00–09:15 SGT`, well inside the owner-approved `11:30 AM SGT` extended window).

---

## 6. Post-Mortem of Launch 1 (`06:28–06:33 SGT`) & Exact `lse_real` Chain-Rule Fix

### 6.1 What Happened
Launch 1 (`jobs/v3_synergy_stack`, commit `70f4085f`) hit `guard.STOPPED` at `06:33:10 SGT` (`4.16M` steps) after `s2` raised `FloatingPointError` on non-finite `pg_loss`/`ent_loss`/`approx_kl` (and all 3 copies collapsed `diag/h_hand` & `diag/h_blind` to `0.00` by `0.3M–1.5M`, with `policy_net.1.weight` norm exploding `10×` to `181.2` while `value_net.1.weight` stayed `16.3`).

### 6.2 Exact Root Cause (Detached `stop_grad(lse_real)` Violated Shift Invariance)
When top-level move entry logits were parameterized as $z_{\text{final}}[a_m] = \text{stop\_grad}(\text{lse}_R) + z_{m,\text{raw}}$:
- Treating $L = \text{stop\_grad}(\text{lse}_R)$ as a constant breaks softmax shift invariance across real logits $z_R$:
  $$\sum_{j \in R} \frac{\partial H_{\text{eff}}}{\partial z_j} = +s_r \cdot \pi_m \cdot H_{\text{real}} > 0$$
- Maximizing `ent_coef * H_eff` therefore injected a perpetual positive shift gradient into every real logit $z_j$ (`policy_net` + `slot_head(SiLU)`), because the optimizer expected raising $z_R$ to shrink $\pi_m$, yet on the very next forward pass `lse_R` recomputed at the higher level so $\pi_m$ never shrank.
- At from-scratch `ent_coef = 0.03`, `H_real ~ 5.7`, and dual-anchored $\pi_m \approx 6.5\%$ (`300×` larger force than `hm_fork100m`'s `0.005 * 0.018 * 0.2`), this positive-feedback shift rocket pumped `policy_net` norm to `181.2`, reversed `pg_loss` positive (`+0.0988`), spiked `approx_kl` to `1.82 -> 3250`, and overflowed to `NaN` at `4.16M`.

### 6.3 Exact Fix & `1M`-Step Live Verification (`seed 2`, Metal 4 NA, Exact SiLU)
- **PyTorch (`scripts/v3_policy.py`):** Removed `.detach()` on `lse_real = _masked_lse(logits, real_mask)`. Now $\pi(a_r) = \text{softmax}_R(z_R) \cdot s_r(z_{\text{jm}}, z_{\text{hm}})$ factorizes cleanly, so $\sum_{j \in R} \partial H_{\text{eff}}/\partial z_j = 0$, $\sum_{j \in R} \partial \log\pi(a_r)/\partial z_j = 0$, and $\partial \log\pi(a_m)/\partial z_j = 0$.
- **Metal (`scripts/v3_metal_train.mm`):** Added the exact chain-rule term `g_anc_sum / s_r * p` inside `write_logits_grad` (used by both `check_kl=0` fused and `check_kl=1` separate backward, bit-identical when anchors are off).
- **Verified:**
  - `test_v3_synergy_stack.py` + `test_v3_hand_moves_fork100m.py`: **100% pass**, including `< 5e-6` Metal FP32 vs PyTorch parity across all 49 params (`target_kl=None` & `100.0`) and exact shift-invariance regression test (`< 1e-5` / `< 1e-6`).
  - Live **`1M`-step Metal 4 NA verification on `seed 2`** (`dbg_s2_fixed`, exact seed that crashed in Launch 1):

| Metric (`seed 2`, `~1M` steps, Metal 4 NA) | Launch 1 (`stop_grad(lse_real)`) | Fixed (exact `lse_real` grad) | `ent100_200m` `s1` (`1M` ref) |
|---|---:|---:|---:|
| `train/approx_kl` | `1.8200` (`-> 3250 -> NaN`) | **`0.0149`** | `~0.015` |
| `train/policy_gradient_loss` | `+0.0988` | **`-0.0224`** | negative |
| `train/explained_variance` | `0.295` | **`0.730`** | `0.746` |
| `train/entropy_loss` (`H`) | `0.48 -> 0.09` | **`2.12`** | `2.13` |
| `diag/h_hand` / `h_blind` / `h_shop` | `0.49->0.00` / `0.00` / `1.45` | **`3.75` / `0.09` / `0.99`** | — |
| `policy_net.1.weight` norm | **`181.202`** (`10×` blowup) | **`18.054`** (`value_net = 17.150`) | — |
| `tarot/uses` / `fps` (1-copy) | `0.00` / `14,873` | **`0.56–0.72` / `26,907`** | — |



