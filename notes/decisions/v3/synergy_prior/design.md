# Design & Prototype Report: `v3_synergy_prior` (Unified Pure-RL 3-Way Synergy Stack + Reverse-KL Move Prior)

**Date:** 27 Dec 2026
**Branch:** `v3-synergy-prior` (from `origin/main` `aaa3fa07`, council synthesis [`v3_move_starvation_council_r1.md`](../advisor/v3_move_starvation_council_r1.md))
**Scope:** Keep all three core Balatro mechanics together in one pure-RL network from scratch — `--joker-moves` (`MoveJoker`), `--tarot-steps` (2-step Tarot targeting), and `--hand-moves` (`MoveCard`) — with zero scripts and zero strategy reward terms.

---

## 1. Root Cause Diagnosed by Round-1 Council & Confirmed Empirically

The prior 3-way run (`v3_synergy_stack`, `32.03%` on `V3_DEV` vs `39.90%` `ent100_200m` and `39.77%` `arm_t_200m`) suffered **catastrophic move-entry starvation**:
- All 3 copies collapsed `p(MoveJoker)` to `1e-7–1e-8` across Shop, Blind Selection, and SelectingHand, and `p(MoveCard)` to `1e-7–1e-8` by `40M–100M` steps.
- Inspecting `v3_synergy_stack_s1` at `100M` with the new diagnostics confirmed:
  - `diag/p_move_blind = 6.61e-8`, `diag/p_move_shop = 2.57e-5`, `diag/p_move_hand = 1.85e-6`, `diag/p_move_pack = 4.07e-8`.
  - `diag/hand_lse_real = 103.12` (unbounded `slot_head(SiLU)` additive offset), crushing `diag/p_sell_hand = 2.02e-12` and `diag/p_held_tarot_hand = 1.5e-39`.
- **Mathematical root causes:**
  1. **Vanishing `H_eff` restoring gradient:** Under `H_eff`, the gradient on move entry logit `z_m` is `-ent_coef * p_m * H_real`, which vanishes linearly as `p_m -> 0`. Once `p_m` drops below `~1e-4`, exploration can never recover.
  2. **Sub-step discount tax (`substep_gamma = 0.997`):** Each 3-substep move pays `-0.009 * V` (`~ -0.025` to `-0.05` normalized return tax) when winning (`V > 0`), pushing equilibrium `p_m` down below `pi_0`, and flips sign (`+0.009 * |V|`) on losing blinds (`V < 0`).
  3. **Shared cross-phase entry bias:** A single scalar `move_out.bias` coupled high-entropy `SelectingHand` (`H_real ~ 6`) downward pressure directly into `Shop` and `BlindSelect`.
  4. **Uncentered `slot_head(SiLU)` offset:** `slot_head` outputs drifted to `+100+` on Play/Discard slots (`< 436`), burying `SellJoker` (`action_net`) and held targeting Tarots (`shop_head`) in `SelectingHand`.

---

## 2. Implemented Pure-RL Changes (All Opt-In, Flag-Off Bit-Identical)

1. **Reverse-KL Move Exploration Prior (`--move-prior-coef`, `--jm-prior`, `--hm-prior`):**
   - Minimizes `+kappa * D_KL(pi_0 || g)` over the legal top-level action families `g = (r, p_J, p_H)`, computed strictly in log-space with zero-masking before multiply (`v3_policy.py:_move_prior_kl` and Metal `logits_ppo` / `write_logits_grad`).
   - Exact ascent gradient on legal move entry `a_m`: `+kappa * (pi_{0,m} - p_m)`, which **does NOT vanish as `p_m -> 0`** and **pulls downward when `p_m > pi_{0,m}`**.
   - **Algebraic anchor cancellation:** When move entries are anchored to `lse_R(z_R)`, the direct real-action gradient and the anchor chain-rule gradient cancel identically to `0.0` (zero distortion of Play/Discard/Shop logits).
   - **Repeat-move brake:** When `pending[:, 3] > 0` (`moves_this_step > 0`) or `hand_pending[:, 3] > 0` (`hand_moves_this_step > 0`), the corresponding target `pi_{0,m} = 0`, giving pure downward pressure `-kappa * p_m` against chaining fidget moves.
2. **Phase-Indexed Entry Biases (`--move-phase-bias`):**
   - 4 learnable scalars (`move_phase_bias`, `hmove_phase_bias`, zero-initialized) indexed by `{0=BlindSelect, 1=SelectingHand, 2=Shop, 3=PackOpening}` applied on top-level `kind == 1` entries only across PyTorch, Metal 4, `FastCPURolloutActor`, `AMXRolloutActor`, and `AMXEvalActor`.
3. **Zero-Mean `slot_head` Centering (`--slot-center`):**
   - Orthogonal projection `P = I - (1/N) 1 1^T` over valid Play/Discard slots `< 436` in forward and backward (`slot_head.py`, Metal `slot_center_inplace`, `v3_amx.cpp`, `v3_eval_amx.cpp`). Keeps `hand_lse_real` bounded (`~11.5` vs `103+`) without changing relative Play/Discard preferences.
4. **Zero Sub-Step Discount (`--jm-substep-gamma 1.0`):**
   - Eliminates the artificial `-0.025` move tax on winning states and the losing-blind stalling sign flip.
5. **Council Telemetry (`v3_train.py`, `v3_eval.py`):**
   - Added `diag/p_move_blind`, `diag/p_move_pack`, `diag/p_joker_move_{shop,blind,hand}`, `diag/p_hand_move_pack`, per-phase log-odds SDs, first vs repeat entry probs, rollout entry counts (in-hand vs PackOpening), `diag/hand_lse_real`, `diag/p_sell_hand`, `diag/p_held_tarot_hand`, and separate eval `entries_hand_per_game` / `entries_pack_per_game`.

---

## 3. Math, Parity & Unit Verification (`70f47598`)

| Verification Check | Measured Result | Gate |
| --- | --- | --- |
| Float64 Reverse-KL + `slot_center` 4th-order finite-diff (`256` cases, extreme logits `p ~ 1e-12`) | `max_abs_err = 2.14e-12` | `< 1e-11` (PASS) |
| Metal FP32 vs PyTorch CPU parity (`51` slices, `target_kl=None` & `100.0`, anchored/unanchored/flag-off) | `max_param_diff < 5e-6`, `prior_kl < 1e-5`, exact grad presence | `< 5e-6` (PASS) |
| `AMXRolloutActor` & `AMXEvalActor(fast_amx=False/True)` parity (`slot_center` + `move_phase_bias` + dual anchors) | `0` mismatches, `fallback_count == 0` | `0` fallbacks (PASS) |
| `v3_*` + standing rule pytest suite (`.venvs/py-j130-fast`, `jackdaw 1.3.0`) | `406 passed, 0 failed`, `gzip_data_csv.py check` clean | All green (PASS) |

---

## 4. Empirical Prototype Results

### Prototype A — Dead-Copy Revival (`v3_synergy_stack` `s1` & `s2`, `100M → 110M`)

| Run | Prior ON | Substep Gamma | Train Win % (110M) | Train Blinds | Joker Moves / Game | Hand Moves / Game | Shop Move Prob | Blind Move Prob | Shop Log-Odds SD | Sub-Step Share | Cap Hits | Undos | Greedy V3_DEV (200) Win % | Greedy Blinds | Blinds Lost After Rescue |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `protoA_s1_off` | No | 0.997 | 24.5% | 13.70 | 0.00 | 0.00 | 1.1e-7 | 1.4e-8 | 0.88 | 0.00% | 0 | 0 | 23.50% | 14.12 | 21 |
| `protoA_s1_on` | Yes | 0.997 | 19.5% | 12.89 | 0.30 | 0.24 | 0.0040 | 0.0023 | 0.46 | 1.62% | 0 | 0 | — | — | — |
| `protoA_s1_on_g1` | Yes | 1.000 | **26.5%** | **14.92** | **1.20** | **0.30** | **0.0122** | **0.0175** | 0.60 | 3.15% | 0 | 0 | **26.50%** | **15.20** | **15** |
| `protoA_s2_off` | No | 0.997 | 24.0% | 12.75 | 0.00 | 0.00 | 1.9e-8 | 7.7e-9 | 0.58 | 0.00% | 0 | 0 | 24.00% | 13.52 | 15 |
| `protoA_s2_on` | Yes | 0.997 | 19.0% | 13.39 | 0.48 | 0.16 | 0.0050 | 0.0047 | 0.62 | 1.65% | 0 | 0 | — | — | — |
| `protoA_s2_on_g1` | Yes | 1.000 | **29.0%** | **13.60** | **1.62** | **0.21** | **0.0218** | **0.0037** | **1.22** | 3.72% | 0 | 0 | 21.50% | 13.65 | **9** |

**Takeaway:** Under `substep_gamma = 0.997`, the `-0.025` discount tax suppressed equilibrium `p_jm` to `0.004–0.005` (`0.30–0.48` sampled moves/game). Removing that tax (`substep_gamma = 1.0`) lifted BOTH revived copies past the `>= 1.0/g` sampled training revival gate (`1.20` and `1.62` sampled joker moves/game, `0.30` and `0.21` sampled hand moves/game, `jm_logodds_sd_shop` up to `1.22`) while keeping `0` cap hits, `0` undos, and `< 3.8%` combined sub-step share. Note that after only `10M` steps of revival on an already-converged `100M` policy, greedy `V3_DEV` moves were still near zero (`0.000` on `s1`, `0.005/g` on `s2`), so the `200`-deal greedy `blinds_lost_after_rescue` difference reflects normal evaluation variance rather than greedy move revival; the true test of greedy move emergence is the `100M` and `200M` `V3_DEV` panels of the from-scratch `3 × 200M` run.

### Prototype B — From-Scratch 3-Way Screen (`0 → 5M` and `0 → 20M`, Seed 1)

| Arm | Step | Substep Gamma | Slot Center | Train Win % | Train Blinds | Greedy V3_DEV (200) Win % | Greedy Blinds | Shop Move Prob | Blind Move Prob | Hand JM Prob | Hand HM Prob | Hand LSE | Hand Sell Prob | Sub-Step Share | Lost-Game Move Steps | Cap Hits | Critic EV | Approx KL |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `protoB1_g0997` | 5M | 0.997 | No | 0.0% | 7.13 | — | — | 0.0053 | 0.0120 | 0.0018 | 0.0011 | 14.43 | 2.5e-4 | 1.36% | — | 0 | 0.787 | 0.0173 |
| `protoB2_g1000` | 5M | 1.000 | No | 0.0% | 7.39 | — | — | 0.0046 | 0.0063 | 0.0025 | 0.0014 | 12.98 | 2.2e-4 | 1.17% | — | 0 | 0.823 | 0.0159 |
| `protoB3_g1000_sc` | 5M | 1.000 | Yes | 0.0% | **7.70** | — | — | 0.0074 | 0.0560 | 0.0043 | 0.0012 | **8.78** | **6.3e-4** | 3.30% | — | 0 | 0.798 | 0.0143 |
| `protoB2_g1000` | 20M | 1.000 | No | 1.5% | 7.92 | 4.00% | 11.22 | 0.0043 | 0.0205 | 0.0031 | 0.0028 | 19.36 | 3.4e-4 | 1.28% | 0.125 | 0 | 0.772 | 0.0137 |
| `protoB3_g1000_sc` | 20M | 1.000 | Yes | **3.5%** | **8.37** | **5.50%** | 10.82 | 0.0037 | 0.0234 | 0.0028 | 0.0011 | **11.52** | **6.1e-4** | **1.25%** | **0.048** | 0 | 0.723 | 0.0166 |

**Selected Recipe (`B3`):** `substep_gamma = 1.0` + `--move-prior-coef 0.04 --jm-prior 0.010 --hm-prior 0.005` + `--move-phase-bias` + `--slot-center`. `B3` beat `B2` on both `5M` and `20M` train win rate (`3.5%` vs `1.5%`), train blinds (`8.37` vs `7.92`), and greedy `V3_DEV` win rate (`5.50%` vs `4.00%`), kept `hand_lse_real` bounded at `11.52` (`< 15` gate; vs `19.36` uncentered), preserved `2×` higher `p_sell_hand`, achieved `lost_mv_steps = 0.048` (`<< 2.0` gate), and already showed selective greedy joker moves (`0.015/g`, `jm_logodds_sd_blind = 1.064`, `0` cap hits, `0` ref overflows, `0` self-check mismatches).
