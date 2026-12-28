# `v3_sell_floor_screen`: Paired 50M Falsification Screen for Shop Sell Floor + Sub-Step Gamma 0.995

- **Date:** 28 Dec 2026
- **Owner approval:** Approved Option A (28 Dec 2026) — keep `V3_CONF_1` and `V3_CONF_2` strictly closed for `v3_synergy_compact_300m`, retain `v3_synergy_compact` (`200M`, `44.80%` `V3_DEV` / `44.53%` `V3_CONF_1`) as the standing pure-RL champion, diagnose `s4`'s early `SellJoker` non-emergence, and run a fast paired screen testing (i) a one-sided floor exploration prior on full-board top-level shop `SellJoker` and (ii) `--jm-substep-gamma 0.995` to curb lost-blind joker reordering.
- **Branch:** `v3-sell-floor-screen` (branched from `origin/main` `fc9600ec`)
- **Pinned native module:** `_native.abi3.so` SHA-256 `e1001479297e28a14b0738d09daafc873ae4138e670d75cf0c21e004b5a91592`
- **Confirmatory isolation:** **`V3_CONF_1` (`1200000–1200999`) and `V3_CONF_2` (`1300000–1300999`) are strictly untouched.** All screen evaluations run on `V3_DEV` (`1100000–1100999`, `1,000` paired deals) only.

---

## 1. Diagnosis of `v3_synergy_compact_300m_s4` (`0–20M` TensorBoard)

In `v3_synergy_compact_300m`, `s4` finished at `24.10%` on `V3_DEV` (`300M`) vs `43.30%` (`s5`), `47.20%` (`s6`), and `42.90–48.10%` (`200M s1–s3`), with `0` shop sells in `1,000` games (`0.054` sells/game total, all outside the shop).

Comparing `0–20M` TensorBoard curves across all six copies of the compact 3-way floor-prior recipe shows every other early diagnostic (`train/entropy_loss`, `diag/h_shop`, `diag/p_sell_hand`) was normal in `s4`, while **`diag/p_sell_full_shop`** cleanly separated `s4` by `1–2M` steps:

| Copy | `0–0.5M` | `0.5–1M` | `1–2M` | `2–3M` | `3–5M` | `5–10M` | `10–20M` | `V3_DEV` Final Win % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `200m_s1` | 0.0421 | 0.0261 | 0.0278 | 0.0095 | 0.0108 | 0.0133 | 0.1441 | 48.10% (`200M`) |
| `200m_s2` | 0.0895 | 0.0323 | 0.0103 | 0.0084 | 0.0148 | 0.0258 | 0.1911 | 42.90% (`200M`) |
| `200m_s3` | 0.0446 | 0.0134 | 0.0154 | 0.0071 | 0.0202 | 0.0799 | 0.2154 | 43.40% (`200M`) |
| `300m_s5` | 0.0660 | 0.0128 | 0.0320 | 0.0501 | 0.0713 | 0.1602 | 0.1732 | 43.30% (`300M`) |
| `300m_s6` | 0.0422 | 0.0265 | 0.0145 | 0.0142 | 0.0179 | 0.1178 | 0.1920 | 47.20% (`300M`) |
| **`300m_s4`** | **0.0460** | **0.0097** | **0.0023** | **0.0025** | **0.0022** | **0.0026** | **0.0025** | **24.10% (`300M`)** |

**Mechanism hypothesis:** Every seed initially suppresses shop `SellJoker` around `0.5–3M` steps because selling an early joker hurts immediate blind score before the critic learns the multi-ante value of freeing a slot for stronger jokers. The five healthy copies bottomed out at `0.0071–0.0142` and rebounded to `0.14–0.21` by `10–20M` steps. `s4` dipped to `0.0023` by `1–2M`, where both PPO policy gradients and Shannon entropy gradients vanish, leaving shop selling trapped near zero for the rest of training.

---

## 2. Pure-RL Mechanism: One-Sided Floor Reverse-KL on Full-Board Shop `SellJoker`

No script plays any part of the game, no strategy term is added to the reward, and all three core mechanics (`--joker-moves`, `--tarot-steps`, `--hand-moves`) remain active.

On top-level shop rows (`!is_move_substep`, `!is_tarot_substep`, `global[:, G_PHASE_SHOP] > 0.5`) with at least `5` held jokers (`round(entity_counts[:, E_JOKER]) >= 5`) where both the legal `SellJoker` real-action set `S` (`rows[:, SELL_COL] > 0.5 & real`) and the legal non-sell real shop-action set `O` (`real & ~sell_mask`) are non-empty:

- Define conditional log-odds `delta_S = logsumexp(z_S) - logsumexp(z_O)` and `p_tilde_S = sigmoid(delta_S)`.
- With floor `pi_0 = --sell-prior` (`0.02`) and weight `kappa = --sell-prior-coef` (`0.04`):
  - If `delta_S < log(pi_0 / (1 - pi_0))`:
    `L_sell = pi_0 * softplus(-delta_S) + (1 - pi_0) * softplus(delta_S) - H_2(pi_0)`
  - If `delta_S >= log(pi_0 / (1 - pi_0))`:
    `L_sell = 0` and gradient `= 0` identically (`C^1`-smooth at the threshold).
- **Properties:**
  1. **Zero upper drag once above the floor:** While healthy copies may briefly trigger the floor during their `0.5–5M` dip, once `p_tilde_S >= 0.02` on a decision (healthy copies naturally sit at `diag/p_sell_full_shop = 0.14–0.21` after `10M`), that decision's loss and gradient are identically zero. Note: `diag/p_sell_full_shop` logs unconditional sell probability across all full-board shop steps whereas the floor acts on conditional `p_tilde_S = P(S | S ∪ O)` per decision, so a batch mean `diag/p_sell_full_shop > 0.02` does not guarantee zero `train/sell_prior_kl` on every individual decision; we expect `train/sell_prior_kl` to decay toward a small residual, not necessarily exact zero. Also, `entity_counts[:, E_JOKER] >= 5` matches `diag/p_sell_full_shop` and may include rare boards with `> 5` capacity (e.g. Negative jokers or Antimatter).
  2. **Non-vanishing recovery gradient:** Under starvation (`p_tilde_S ~ 1e-12`), the restoring gradient stays `-kappa * pi_0 * q_S` instead of collapsing.
  3. **Zero move-head coupling:** `L_sell` depends only on real shop actions `S` and `O`, so move-entry logits (`MoveJoker`, `MoveCard`) receive exact zero gradient (both anchored and unanchored).
  4. **Zero-ULP off switch:** When `--sell-prior-coef` is absent (`0.0`), both PyTorch and Metal 4 execute bit-identically to the standing `origin/main` trainer.

---

## 3. Paired `3 × 50M` Screen Design (Zero Wasted Control Compute)

Every screen lane matches the exact rollout geometry, optimizer updates, episode cap, thread counts, and schedules of the archived `v3_synergy_compact_300m` controls (`--n-envs 8 --n-steps 1024 --batch-size 2048 --n-epochs 5 --max-steps 1000 --jm-substep-lambda 0.95 --torch-threads 2 --native-threads 3 --schedule-steps 300000000 --ent-schedule-steps 100000000 --timesteps 50000000`), so the LR schedule (`3e-4 -> 2.55e-4` at `50M`), entropy schedule (`0.03 -> 0.0175` at `50M`), and training deal streams (`TRAIN4x*`, `TRAIN5x*`) match the archived `50M` checkpoints already on disk:

| Role | Run Name | Training Seed | `--sell-prior-coef` | `--sell-prior` | `--jm-substep-gamma` | Checkpoint Source |
|---|---|---:|---:|---:|---:|---|
| Control (`s4 @ 50M`) | `v3_synergy_compact_300m_s4` | `4` | `0.0` (off) | `—` | `0.997` | Archived `ppo_50007246_steps.zip` (`9b5d0857…`) |
| Control (`s5 @ 50M`) | `v3_synergy_compact_300m_s5` | `5` | `0.0` (off) | `—` | `0.997` | Archived `ppo_50001101_steps.zip` (`6377fb40…`) |
| **Lane 1 (`s4` sell-floor)** | `screen_s4_sellfloor` | `4` | `0.04` | `0.02` | `0.997` | New `50M` run |
| **Lane 2 (`s4` sell-floor + `g995`)** | `screen_s4_sellfloor_g995` | `4` | `0.04` | `0.02` | `0.995` | New `50M` run |
| **Lane 3 (`s5` sell-floor + `g995`)** | `screen_s5_sellfloor_g995` | `5` | `0.04` | `0.02` | `0.995` | New `50M` run |

**Exact isolation of the two factors:**
- **Lane 1 vs Control `s4 @ 50M`:** Isolates `--sell-prior-coef 0.04 --sell-prior 0.02` alone on the known failing seed (`seed 4`), identical deal stream `TRAIN4x*` and initial weights.
- **Lane 2 vs Lane 1:** Strictly isolates `--jm-substep-gamma 0.995` vs `0.997` on `seed 4` with sell-floor active (note `--jm-substep-gamma` discounts both `MoveJoker` and `MoveCard` sub-steps).
- **Lane 3 vs Control `s5 @ 50M`:** Combined non-regression + reordering check on a known healthy seed (`seed 5`, which had the worst `300M` `lost_blind_extra = 4.41` and `200M` `lost_blind_extra = 3.89`); note this changes both factors together, so gamma isolation rests on Lane 2 vs Lane 1.

### Exact CLI Command Template (Run from Staged APFS Job Copy `jobs/v3_sell_floor_screen/run` with Pinned `_native.abi3.so`)

```bash
BALATRO_METAL_NA=1 \
BALATRO_METAL_FAST_SILU=0 \
BALATRO_AMX_FAST_SILU=0 \
BALATRO_METAL_FAST_TANH=0 \
BALATRO_AMX_FAST_TANH=0 \
PYTHONPATH=native/python \
/Users/garfield007/personal_projects/balatro_rl/.venvs/py-j130-fast/bin/python \
  scripts/train_ppo_baseline.py \
  --policy v3 --native --obs-version v3 --honest-menu --discard-menu \
  --shop-actions --actions 2304 --reward v3 --shop-visit-cap 30 \
  --joker-moves --tarot-steps --hand-moves \
  --jmove-anchor --hmove-anchor --move-phase-bias \
  --slot-act silu --slot-center --compact-actor \
  --move-prior-coef 0.04 --move-prior-mode floor \
  --jm-prior 0.01 --hm-prior 0.005 \
  --sell-prior-coef 0.04 --sell-prior 0.02 \
  --jm-substep-gamma <0.997|0.995> --jm-substep-lambda 0.95 \
  --n-envs 8 --n-steps 1024 --batch-size 2048 --n-epochs 5 \
  --gamma 0.99 --gae-lambda 0.95 --norm-reward \
  --lr 3e-4 --lr-schedule linear --lr-final 3e-5 \
  --ent-coef 0.03 --ent-schedule linear --ent-final 0.005 \
  --schedule-steps 300000000 --ent-schedule-steps 100000000 \
  --timesteps 50000000 --max-steps 1000 --log-interval 10 \
  --torch-threads 2 --native-threads 3 \
  --keep-ckpt 2 --keep-ckpt-every 50000000 \
  --seed <4|5> --seed-in-prefix --run-name <LANE_NAME>
```

---

## 4. Screen Success / Falsification Criteria (`V3_DEV`, `1,000` Paired Deals)

This is a **falsification screen**, not a headline campaign. Because 5 of 6 prior copies learned shop selling without the floor, rescuing a single seed (`s4`) means the hypothesis is **not falsified** (supporting a multi-seed follow-up), not proof of universal prevention across training seeds.

1. **S1 — `s4` Shop Selling Rescue (Lane 1 vs Control `s4 @ 50M`):**
   - `diag/p_sell_full_shop` avoids collapsing to control `s4`'s `~0.002` floor and rebounds to `>= 0.10` by `20–50M` (vs `0.0006–0.0025` in control `s4`).
   - `V3_DEV` `50M` shop `SellJoker/g >= 1.5` (vs `~0` in control `s4`) and paired `V3_DEV` win rate rises materially above control `s4 @ 50M` (`p < 0.05` paired `t(999)`).
   - `train/sell_prior_kl` decays to a small residual after `diag/p_sell_full_shop` rebounds well above `0.02`.
2. **S2 — Healthy-Seed Non-Regression (Lane 3 vs Control `s5 @ 50M`):**
   - Lane 3 preserves `s5`'s healthy shop selling (`diag/p_sell_full_shop >= 0.10`, small residual `train/sell_prior_kl` after `10M`), does not meaningfully regress `V3_DEV` `50M` win rate vs control `s5 @ 50M`, and keeps `MoveJoker` / `MoveCard` / `Tarot` usage healthy (`p >= 0.90` confident joker moves preserved).
3. **S3 — Lost-Blind Reordering Reduction (`--jm-substep-gamma 0.995`):**
   - Isolate `--jm-substep-gamma 0.995` vs `0.997` via **Lane 2 vs Lane 1 (`seed 4`)** (and inspect combined Lane 3 vs Control `s5 @ 50M`) on `lost_blind_extra`, `substep_share`, confident joker moves (`p >= 0.90` probe on `200` `V3_DEV` deals), and `V3_DEV` win rate.
4. **S4 — Integrity:**
   - `0` forced exits, `0` truncations, `0` dead ends, `0` masked actions, `0` AO1 firings (`ao_check = PASS`), `0` move-family ref overflows, `0` NaN/Inf grads, `scripts_dirty = False`, `native_dirty = False`.

---

## 5. Compute, Disk, and Power Budget

- **Wall clock:** `3 × 50M` in parallel at `~23k` steps/s/copy ≈ **`36 min`** training + **`~10 min`** `V3_DEV` evaluation (`5 × 1,000` games across 15 workers) + `200`-deal probe. Total `< 1 hour`.
- **Disk:** `~180 MB` total (`3 × ~45 MB` runs + `5 × ~8 MB` gzipped eval panels), against `189 GiB` free on `/`.
- **Power:** Require `AC Power` logged via `pmset -g batt` and `df -h /` + `BALATRO_AMX_FAST_*` env flags in `notes/decisions/v3/sell_floor_screen/launch_log.tsv` before every training and evaluation launch.
