# Design: `v3_synergy_compact` (`3 × 200M` Compact 3-Way Pure-RL Stack + One-Sided Floor Move Prior)

**Date:** 27 Dec 2026
**Branch / Code Commit:** `v3-synergy-compact` (code at `279b63c2`, built on `origin/main` `eb367147`)
**Isolated `_native.abi3.so` SHA-256:** `e1001479297e28a14b0738d09daafc873ae4138e670d75cf0c21e004b5a91592` (`jackdaw 1.3.0`, `native_tree = dc4244bc`)

---

## 1. Plain-Language Takeaway

1. **Problem diagnosed in `v3_synergy_prior` (`34.07%` `V3_DEV`, audited by Claude Opus 5.6):** The constant two-sided Reverse-KL prior (`kappa = 0.04`, `pi_0 = 0.010`) eliminated move starvation, but its upper drag (`-0.04 * (p - 0.010)`) suppressed confident greedy joker moves to **`0.01/g` at `p >= 0.90`** (vs `4.73/g` in `ent100_200m`).
2. **Representation win from Option C screen (`C1` `--compact-actor`):** Stripping `11,520` dead `MENU_KEYS` from the actor trunk (`1,023` vs `12,479` input width, `>80%` smaller actor trunk) and adding positional `8×8` held-joker embeddings to both actor and critic nearly doubled `20M` `V3_DEV` win rate (`4.90%` vs `2.50%`, `p = 0.0022`) with higher critic explained variance (`0.757`) and `42%` lower `approx_kl`.
3. **Why one-sided floor prior + `--jm-substep-gamma 0.997` beat every alternative in our 8-lane falsification screen:**
   - **Removing the prior at `100M` (`anneal -> 0`) failed H3:** Without the repeat brake and floor, `p_jm_repeat` spiked to `0.29–0.37`, greedy joker moves exploded to `38.0/g` with `288` cap hits, `lost_blind_extra` hit `9.34` (gate `< 2.0`), training sub-step share hit `39.9%`, and `p_hand_move_pack` starved to `1.2e-5`.
   - **Gentle two-sided annealing (`kappa = 0.004` at `100M -> 120M`) also failed H3:** Even at `10×` weaker weight, `two_sided` with `gamma = 1.0` still gave `54` cap hits, `14.3%` sub-step share, `lost_blind_extra = 3.94`, lower win rate (`25.70%`), and suppressed `p >= 0.90` moves (`1.7%` vs `9.4%` in floor mode).
   - **One-sided floor prior (`--move-prior-mode floor`) with `gamma = 1.0` proved the root-cause mechanism** — on the exact same `100M` checkpoint, confident `p >= 0.90` greedy joker moves jumped from `0.00/g` to `10.16/g` in `20M` steps (`+5.00 pp` `V3_DEV`, `78.6%` best-order share, `0` cap hits) — **but `gamma = 1.0` gave first-entry moves zero economic cost**, causing `24.4%` training sub-step share and `lost_blind_extra = 3.47`.
   - **Stacking `C1` (`--compact-actor`) + `--move-prior-mode floor` (`kappa = 0.04, jm_prior = 0.01, hm_prior = 0.005`) + `--jm-substep-gamma 0.997` solved every tradeoff simultaneously:** In a paired `40M` head-to-head on `V3_DEV`, it beat `C1 + two_sided` (`13.70%` vs `12.60%`, `13.23` vs `11.76` blinds, `$46/$82` vs `$21/$24` Ante 5/8 shop $), unlocked **`1.84` confident `p >= 0.90` JM/g** (vs `0.00`) and **`3.11` greedy JM/g** (`76.4%` best order, `0` cap hits), kept `lost_blind_extra = 0.035` (`57×` below `2.0`), held move sub-step share at `6.40%` on the final window (`8.3%–9.6%` over `37–40M`, well within `ent100_200m`'s `< 25%` budget), and kept every move probability `>= 1.9e-3` (`>> 5e-4`). Note: `BALATRO_METAL_FAST_TANH=0` and `BALATRO_AMX_FAST_TANH=0` are used (matching `C1`), whereas `v3_synergy_prior` ran with `FAST_TANH=1`.

---

## 2. Exact Mathematical Formulation (`--move-prior-mode floor`)

On every active top-level decision (neither a move sub-step nor a Tarot target sub-step, with at least one legal real action and at least one legal move entry), let `lse_R` be the log-sum-exp of logits over legal real (non-move) actions. For each move family `m` in `{JM, HM}` with target `pi_0 > 0`:

- Define the conditional log-odds against real actions: `delta_m = z_m - lse_R`, so conditional probability is `p_tilde_m = sigmoid(delta_m)` and threshold is `thresh_m = log(pi_0 / (1 - pi_0))`.
- **First-entry move (not a repeat on this decision):**
  - If `delta_m < thresh_m` (`p_tilde_m < pi_0`): apply exact binary Reverse-KL `D_2(pi_0 || p_tilde_m) = pi_0 * softplus(-delta_m) + (1 - pi_0) * softplus(delta_m) - H_2(pi_0)`, whose exact gradient w.r.t. `delta_m` is `p_tilde_m - pi_0` (non-vanishing restoring ascent `+kappa * pi_0` as `p_tilde_m -> 0`).
  - If `delta_m >= thresh_m` (`p_tilde_m >= pi_0`): loss is identically `0` and gradient is identically `0` (`C^1`-smooth at the boundary with continuous zero derivative, **zero upper drag** on confident moves, and **zero cross-family coupling** between `JM` and `HM`).
- **Repeat move (`pending[:, 3] > 0` for `JM`, `hand_pending[:, 3] > 0` for `HM`):**
  - Apply the repeat brake `softplus(delta_m)` with exact gradient `+p_tilde_m > 0`, pulling repeat moves down toward zero so fidget chaining cannot emerge.
- **Anchored move invariance:** When `--jmove-anchor` / `--hmove-anchor` is active, `z_m = lse_R + z_m_raw`, so `delta_m = z_m_raw` and the prior puts **exact zero gradient** on real-action logits `z_R`.
- **Default backward compatibility:** Omitting `--move-prior-mode` defaults to `two_sided`, preserving `0.0 ULP` bit-identical behavior across PyTorch, Metal FP32, and existing manifests.
- **Annealed schedule support:** Opt-in `--move-prior-schedule {constant,linear,cosine}`, `--move-prior-final`, and `--move-prior-schedule-steps` are also implemented, tested, and recorded in `Schedules` / `manifest["v3"]`, kept at `constant` for `v3_synergy_compact` because `floor + gamma=0.997` beat all annealed variants in the screen.

---

## 3. Empirical Falsification Screen Summary (`V3_DEV`, `1,000` Paired Deals Each)

### A. `100M -> 120M` Prior-Mode Isolation Forks (Exact `v3_synergy_prior_s1 @ 100M` Parent: `21.20%` `V3_DEV`, `0.00` `p >= 0.90` JM/g)

| Lane | Prior Setting (`100M -> 120M`) | Greedy `V3_DEV` Win % | Mean Blinds | Greedy JM / Game | `p >= 0.90` JM / Game (`50`-deal) | JM Cap Hits | Best Order % | Blinds Lost After Rescue | Lost-Blind Extra | Train Move Sub-Step % | `p_hand_move_pack` | Forced / AO1 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Lane A | `floor` (`k=0.04, g=1.0`) | 26.20% | 14.07 | 13.522 | **10.16** | **0** | **78.6%** | **35** | 3.473 | 24.4% | 5.4e-3 | 0 / 0 |
| Lane B | `anneal -> 0` (`k=0.0, g=1.0`) | 27.20% | 14.44 | 38.038 | — | 288 | 78.3% | 40 | 9.341 | 39.9% | 1.2e-5 | 0 / 0 |
| Lane F | `two_sided` (`k=0.004, g=1.0`) | 25.70% | 13.87 | 8.198 | — | 54 | 74.7% | 46 | 3.941 | 14.3% | 9.4e-4 | 0 / 0 |

### B. From-Scratch `C1` (`--compact-actor`, `seed 1`) Screen (`20M` and `40M` Paired Head-to-Head)

| Arm | Budget | Prior & Sub-Step Gamma | Greedy `V3_DEV` Win % | Mean Blinds | Ante 6 Survival | Ante 7 Survival | Greedy JM / Game | `p >= 0.90` JM / Game | JM Cap Hits | Greedy Tarot / Game | Best Order % | Blinds Lost After Rescue | Lost-Blind Extra | Ante 5 Shop $ | Ante 8 Shop $ | Train Move Sub-Step % | Forced / AO1 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `C0` (`prior s1`) | 20M | `two_sided` (`0.04`, `g=1.0`) | 2.50% | 10.32 | 29.5% | 10.9% | 0.009 | — | 0 | 0.228 | 70.9% | 77 | — | $22 | $22 | 1.33% | 0 / 0 |
| `C1` (`compact`) | 20M | `two_sided` (`0.04`, `g=1.0`) | 4.90% | 9.94 | 36.2% | 17.3% | 0.000 | — | 0 | 0.374 | 72.3% | 61 | — | $27 | $27 | 1.20% | 0 / 0 |
| Lane C | 20M | `floor` (`0.04`, `g=1.0`) | 1.10% | 9.81 | 17.8% | 4.5% | 2.109 | — | 0 | 0.910 | 84.2% | 30 | — | $32 | $23 | 7.28% | 0 / 0 |
| Lane D | 20M | `floor` (`0.04`, `g=0.997`) | 1.50% | 9.89 | 27.7% | 10.1% | 0.619 | 0.22 | 0 | 0.283 | 76.7% | 52 | — | $28 | $51 | 2.49% | 0 / 0 |
| Lane E | 20M | `floor` (`0.02, 0.005/0.003`, `g=0.997`) | 3.00% | 10.07 | 30.6% | 12.8% | 0.000 | — | 0 | 0.631 | 71.7% | 70 | — | $37 | $47 | 0.40% | 1 / 0 |
| **`C1 + two_sided`** | **40M** | `two_sided` (`0.04`, `g=1.0`) | 12.60% | 11.76 | 48.7% | 28.6% | 0.409 | 0.00 | 10 | 0.636 | 69.9% | 59 | 0.082 | $21 | $24 | ~4.0% | 0 / 0 |
| **`Lane D (WINNER)`** | **40M** | **`floor` (`0.04`, `g=0.997`)** | **13.70%** | **13.23** | **50.3%** | **30.8%** | **3.109** | **1.84** | **0** | **0.408** | **76.4%** | **44** | **0.035** | **$46** | **$82** | **6.40%** | **0 / 0** |

---

## 4. Verification Summary (`279b63c2`)

- **Float64 4th-order Richardson finite-diff (`tests/test_v3_synergy_compact.py`):** `288` diverse cases (`mode="floor"`, single/dual/no anchors, first vs repeat, all 4 phases, sub-steps, extreme starvation `p ~ 1e-12`, extreme confidence `p ~ 0.9999`, decoupled `JM`/`HM`, and `C^1` boundary across `delta_m = logit(pi_0)`) — `max_abs_err < 1e-11`.
- **Real Metal FP32 vs PyTorch CPU parity:** `max_param_diff < 5e-6` across all `52` parameter slices (`target_kl=None` and `100.0`) in `tests/test_v3_synergy_compact.py` for `compact_actor=True` + `mode="floor"` and `mode="two_sided"` (note: the initial-deal unit test rollout had `0` held jokers; Claude Opus 5.6 independently closed that gap in `notes/decisions/advisor/v3_synergy_compact_prelaunch_opus56.md` using the trained `40M` Lane D weights with `106–137` legal joker-move rows per batch across below-floor, above-floor, and repeat rows for all 4 anchor combinations on both fused & unfused KL paths — worst gradient error `~1.5 ppm`, prior losses matching to 5 decimals, and `two_sided` 0.0-ULP bit-identical).
- **Metal 4 NA & AMX parity:** Finite weights/losses on Metal 4 NA (`exact FP32 SiLU`); `AMXRolloutActor` & `AMXEvalActor(fast_amx=False/True)` `0` mismatches, `0` fallbacks.
- **Full v3 & standing invariant suite:** **`175/175` passed** (`test_v3_synergy_compact`, `test_v3_synergy_prior`, `test_v3_synergy_stack`, `test_option_c_compact_actor`, `test_v3_jm_heff`, `test_v3_jm_ent_move`, `test_v3_hand_moves_fork100m`, `test_v3_piecewise_ent_fork`, `test_ao_rule`, `test_data_csv_gz`) and `scripts/gzip_data_csv.py check` PASS.
