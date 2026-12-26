# Design: `v3_hand_moves_fork100m` (Option H1 — Warm-Start Active `MoveCard` from `ent100_200m` `100M`)

**Date:** 27 Dec 2026
**Author:** Gemini 4 Neon (`gemini-4-neon-high`)
**Base commit:** `056f9f44` (`main`, after Entry 91 `v3_hand_moves` readout)

---

## 1. Root-Cause Diagnosis: Why Unanchored `MoveCard` Died in `SelectingHand`

In Entry 91 (`v3_hand_moves`, trained from scratch on `ent100_200m`), `--hand-moves` was healthy (`PASS_HEALTHY`, `36.57%` `V3_DEV`, `0` eval errors across `9,000` games) but executed **`0` score-improved plays** (`67` of `68` moves at `200M` were in `PackOpening`, and `diag/p_hand_move` fell to `1e-29` in `SelectingHand`).

Inspecting the raw logits of `ent100_200m`'s `100M` checkpoints (`v3_ent100_jm200_s{1,2,3}`) reveals a **first-order architectural offset mismatch** under `--slot-act silu`:

| Copy (`100M` parent) | `SelectingHand` max raw logit (mean `[min, max]`) | `PackOpening` max raw logit (mean) | `Shop` max raw logit (mean) |
|---|---|---|---|
| `s1` (`100,006,617`) | **`+105.0`** `[+43.2, +232.2]` (median `+70.5`) | `+10.1` (down to `-23.1`) | `-9.8` |
| `s2` (`100,004,578`) | **`+89.0`** `[+42.6, +242.1]` (median `+60.9`) | `-3.7` | `-4.7` |
| `s3` (`100,006,787`) | **`+78.8`** `[+26.1, +208.8]` (median `+44.7`) | `+25.2` | `-4.2` |

- Because `slot_head` uses unbounded `SiLU` and softmax is shift-invariant across Play/Discard slots, `slot_head` naturally drifts to a state-dependent positive additive offset of **`+33` to `+242`** in `SelectingHand` (`action_net`: `[-5.3, +18.0]`, `slot_head`: `[+32.9, +78.6]`, total `[+38.3, +92.2]` on hand 1 of deal `1400001`).
- Meanwhile, `hmove_out(tanh(hmove_mid(...)))` outputs an **unanchored** raw logit starting at **`0.0`**, bounded by `||hmove_out||_1`.
- Live `163,840`-step diagnostic of unanchored warm-start from `s1` `100M` confirmed the exact failure mode:
  - In `SelectingHand`: `p_hand_move` underflowed to **`2.95e-14 .. 2.43e-13`** -> **`0` `plays_after_move`**, **`0` `play_order_changed`**, **`0` `score_improved_plays`**.
  - In `PackOpening`: `0.0` beat negative `shop_head` logits (`-17`), causing immediate `MoveCard` spam (`2.0 moves/g`, `0.21 cap_hits/g`) that pushes `hmove_out.bias` even more negative.
- No scalar bias initialization can fix a `[+26, +242]` vs `[-23, +25]` state-dependent offset across phases.

---

## 2. Surgical Pure-RL Solution: Two Pieces

### Piece 1: Shape-Expanding `--init-from` Warm-Start (`expand_v3_policy_for_hand_moves`)
Implemented in `scripts/v3_policy.py` and wired into `scripts/train_ppo_baseline.py` (leaves all existing same-shape `--init-from` calls 100% bit-identical):
1. **Strict pre-condition validation:** Refuses any mismatch outside adding `hand_pending (16,)` and `hmove_refs (32, 5)` onto a `V3Policy` with matching `action_space`, `net_arch`, `slot_act`, `head_width`, `activation_fn`, `offers`, and `sell_rule=None`.
2. **Exact trunk index remapping (computed from extractor key lists, zero hardcoded offsets):**
   - Actor `mlp_extractor.policy_net.{0.weight, 0.bias, 1.weight}` (`12455 -> 12471`): maps every existing feature slice around the 16 inserted `hand_pending` slots (`[388:404]`), initializing the 16 new `LayerNorm` slots to `weight=1.0, bias=0.0` and `Linear1` columns to `0.0`.
   - Critic `mlp_extractor.value_net.{0.weight, 0.bias, 1.weight}` (`1071 -> 1087`): maps every existing flat slice + trailing `2*vf_row + EMB` pooled tail around `hand_pending` (`[388:404]`) identically.
   - All 35 remaining shared tensors copy 1:1; the 7 `hmove_*` tensors keep fresh initialization (`hmove_out.weight = 0`, `hmove_out.bias = hmove_init_bias`).
   - Verified step-0 parity vs parent `s1` `100M`: actor distribution L1 diff `0.0012` (`0.9744` vs `0.9742` on top action), critic max value diff `0.035`.
3. **`VecNormalize` `ret_rms` preservation:** When `--norm-reward` is active, requires the parent checkpoint's sibling `.resume.pkl` (refuses retired AO bundles or mismatched `(gamma, clip_reward, epsilon)` or non-finite stats), copies `(mean, var, count)` into `FastVecNormalize.ret_rms` (preventing a `4.4×` reward-scale shock against `std = sqrt(19.2)`), and zeroes `vn.returns` for fresh episodes.
4. **Fresh Adam optimizer state & step counter `0 -> 100M`:** Trains `100M` additional real steps (`100M -> 200M` cumulative) with fresh non-overlapping deal prefixes (`--deal-seed 101/102/103` -> `TRAIN101x/102x/103x`), matching second-half LR (`1.65e-4 -> 3e-5` linear over `100M`) and constant `ent_coef = 0.005`.
5. **Full manifest provenance:** Records `hand_moves_expand=True`, `parent_num_timesteps`, `expand_info`, `vecnorm_bundle_path`, `vecnorm_bundle_sha256`, and `vecnorm_ret_rms` in `manifest["init_from"]`.

### Piece 2: Phase-Invariant Relative `MoveCard` Entry Logit (`--hmove-anchor`, opt-in, default OFF)
1. **Pure-RL parameterization (zero scripts, zero reward terms):**
   - For top-level decisions (`!is_move_substep & !is_tarot_substep`) with a `kind == 1` `MoveCard` entry action `a_hm` and at least one legal real action (`R = legal & ~listed_move_actions`):
     $$z_{\text{final}}[a_{\text{hm}}] = \text{stop\_grad}(\text{lse}_R) + z_{\text{hm\_raw}}$$
   - Sub-steps (`PickFrom` `kind == 2`, `PickTo` `kind == 3`) are untouched (`z_hm = z_hm_raw`), because all legal actions in a sub-step come from `hmove_out`.
   - Result: $\pi(\text{MoveCard}) / \pi(R) = \exp(z_{\text{hm\_raw}})$ identically across `SelectingHand` (`+240` `slot_head`) and `PackOpening` (`-20` `shop_head`).
   - With `hmove_out.weight = 0`, `hmove_out.bias = -4.0` (default for `--hmove-anchor`), initial `p(MoveCard) = sigmoid(-4.0) ≈ 1.80%` across every eligible `SelectingHand` and `PackOpening` decision, while greedy step-0 play matches the `100M` parent (`lse_R - 4.0 < max_R` whenever `H_real < 4.0` nats).
2. **Exact parity across all backends (`hmove_anchor=False` remains 0.0-ULP bit-identical):**
   - Implemented in `scripts/v3_policy.py` (`_apply_hmove_anchor`), `scripts/v3_mps.py`, `scripts/v3_amx.{py,cpp}` (rollout + `--fast-amx` eval), and `scripts/v3_metal_train.{py,mm}` (`logits_ppo` in both `check_kl=0` fused and `check_kl=1` split paths via `LogitsPpoParams`, leaving `write_logits_grad` and `fused_logits_cat_ppo_bwd` untouched).
   - Verified parity against PyTorch CPU:
     - AMX rollout vs PyTorch: `max_v_diff = 1.43e-6`, `max_lp_diff = 8.61e-5`.
     - Metal FP32 (`target_kl=None` AND `target_kl=100.0`) vs PyTorch across all 49 parameters: **`max_param_diff = 7.45e-7`**.
   - Live `163,840`-step anchored warm-start diagnostic from `s1` `100M`:
     - `diag/p_hand_move = 0.0155–0.0279`, `hand_move/moves = 0.76–0.91/g`, **`hand_move/plays_after_move = 0.53–0.67/g`**, **`hand_move/play_order_changed = 0.19–0.34/g`**, **`hand_move/score_improved_plays = 0.005/g` within 70k steps**, **`hand_move/cap_hits = 0.000`**, `hand_move/substep_share = 0.012–0.021`, `26,917 steps/s`.
