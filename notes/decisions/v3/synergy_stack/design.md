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

## 4. Post-`v3_hand_moves_fork100m` Findings & Head-to-Head `163k`-Step Prototype Matrix

*(To be populated immediately after `v3_hand_moves_fork100m` reaches `DONE` and passes its `>= 35%` + `G0–G2` gate — zero CPU contention while `fork100m` runs.)*

Planned head-to-head `163,840`-step single-copy prototypes:
- **Option S1:** From scratch (`3 × 200M`), `--joker-moves --tarot-steps --hand-moves --hmove-anchor` (unanchored `MoveJoker`, anchored `MoveCard`).
- **Option S2:** From scratch (`3 × 200M`), `--joker-moves --tarot-steps --hand-moves --hmove-anchor --jmove-anchor` (dual relative anchoring on both `MoveJoker` and `MoveCard`).
- **Option S3 (conditional):** Evaluated only if `v3_hand_moves_fork100m` raw findings or wall-time budget make an alternative (e.g., warm-start from `arm_t_200m` `100M` or bias tuning) clearly superior within the `11:30 AM SGT` `2026-12-27` cutoff.
