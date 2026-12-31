# `v3_capacity_lr_screen` Design: Paired `50M` Capacity + LR-Scaling Falsification Screen (`V3_DEV`)

- **Date:** 29 Dec 2026 (overnight Option 3 — Phase 1 of 2, owner-approved)
- **Branch & base commit:** `v3-capacity-sell-anneal` (`0b41c56c`; zero code changes relative to staged training commit `7eec9206`)
- **Pinned native module:** `_native.abi3.so` SHA-256 `e1001479297e28a14b0738d09daafc873ae4138e670d75cf0c21e004b5a91592`
- **Training precision flags:** `BALATRO_METAL_NA=1 BALATRO_METAL_FAST_SILU=0 BALATRO_AMX_FAST_SILU=0 BALATRO_METAL_FAST_TANH=0 BALATRO_AMX_FAST_TANH=0`
- **Evaluation precision flags:** `BALATRO_AMX_FAST_SILU=0 BALATRO_AMX_FAST_TANH=0 --fast-amx`
- **Confirmatory isolation:** **`V3_CONF_1` (`1200000–1200999`) and `V3_CONF_2` (`1300000–1300999`) MUST NOT be evaluated or created.**

---

## 1. Motivation & Hypothesis

In `v3_capacity_sell_anneal` (`readout.md`, `0b41c56c`):
- **`128/64` + linearly annealed sell floor (`0.04 -> 0.0` over `30M`, `g = 0.997`)** on `seed 4` (`s4_sellanneal`) scored **`18.50%`** on `V3_DEV` (`+13.30 pp` vs `s4` ctrl's `5.20%`, `+1.60 pp` vs constant `s4_sellfloor`'s `16.90%`, `p = 0.243`), kept shop selling (`4.526/g`), and cut `lost_blind_extra` `11.2×` (`0.086` vs `0.965`). However, it was tested only on `seed 4` (no `128/64` annealed copy on healthy `seed 5`).
- **`256/128` + annealed sell floor at unchanged `LR = 3e-4`** regressed sharply on width-isolated `seed 4` (`7.20%`, `-11.30 pp`, `p = 9.41e-17`) and as a combined treatment on `seed 5` (`12.00%`, `-4.50 pp`, `p = 5.63e-4`), accompanied by **`2.360×` / `2.303×` higher `20–50M` `approx_kl`** (`0.02662` / `0.02784` vs `0.01128` / `0.01209`), **`1.690×` / `1.602×` higher `clip_fraction`**, and a `1.616` single-step `approx_kl` spike on `seed 4`.

**Hypothesis:** Under Adam + PPO, doubling hidden width (`128/64 -> 256/128`) roughly doubles effective per-step policy displacement at a fixed learning rate (`3e-4`). Scaling the learning rate inversely with width (`--lr 1.5e-4 --lr-final 1.5e-5`, half of `3e-4 -> 3e-5`) should restore `20–50M` `approx_kl` to `~0.011–0.014` and test honestly whether `256/128` has real win-rate upside over `128/64`. Simultaneously running `s5_sellanneal` (`128/64` annealed on `seed 5`) closes the two-seed `2 × 2` design so width+LR is isolated on **both** `seed 4` and `seed 5` and `128/64` annealed is verified on healthy `seed 5` before any `3 × 200M` launch.

---

## 2. Experimental Matrix (`3 × 50M`, Exact Archived Rollout Geometry)

All 3 lanes run in parallel on the MacBook (`15` cores = `3 × (3 native + 2 torch)`), using exact archived rollout geometry (`--n-envs 8 --n-steps 1024 --batch-size 2048 --n-epochs 5 --max-steps 1000 --jm-substep-gamma 0.997 --jm-substep-lambda 0.95 --torch-threads 2 --native-threads 3 --schedule-steps 300000000 --ent-schedule-steps 100000000 --timesteps 50000000 --keep-ckpt 2 --keep-ckpt-every 25000000`, pure RL with `--joker-moves --jmove-anchor --tarot-steps --hand-moves --hmove-anchor --compact-actor --slot-act silu --slot-center --move-phase-bias --move-prior-coef 0.04 --move-prior-mode floor --jm-prior 0.01 --hm-prior 0.005 --sell-prior-coef 0.04 --sell-prior 0.02 --sell-prior-schedule linear --sell-prior-final 0.0 --sell-prior-schedule-steps 30000000`):

| Lane | Run Name | Training Seed | Width | LR Schedule (`300M` horizon) | Primary Paired Comparisons (`V3_DEV`, `1,000` deals) |
|---|---|---:|---|---|---|
| Lane 1 | `s4_cap256_lr15e5` | 4 | `256/128` | `1.5e-4 -> 1.5e-5` | vs `s4_cap256_sellanneal` (`7.20%`, isolates LR on `256/128` s4) & vs `s4_sellanneal` (`18.50%`, isolates `256/128 @ 1.5e-4` vs `128/64 @ 3e-4` s4) |
| Lane 2 | `s5_cap256_lr15e5` | 5 | `256/128` | `1.5e-4 -> 1.5e-5` | vs `s5_cap256_sellanneal` (`12.00%`, isolates LR on `256/128` s5) & vs Lane 3 `s5_sellanneal` (isolates `256/128 @ 1.5e-4` vs `128/64 @ 3e-4` s5) |
| Lane 3 | `s5_sellanneal` | 5 | `128/64` | `3.0e-4 -> 3.0e-5` | vs `s5` ctrl (`16.50%`, isolates annealed sell floor on healthy `seed 5`) & completes `2 × 2` comparator for Lane 2 |

### Exact Archived Comparators Scored in the Same Single `V3_DEV` Panel (`8 × 1,000` Deals)

1. `v3_synergy_compact_300m_s4` (`50M` ckpt, `9b5d08577a62b0db7ea9147bddc69e77869ebb112e386dd5bf9931398a61c88d`)
2. `s4_sellanneal` (`final.zip`, `8a8da2e78632c5b5ef36e8eb5540af396bb14c1f784ccb99438ee8d13638a1e2`)
3. `s4_cap256_sellanneal` (`final.zip`, `b159a156dd32d3c9d13253df742dcf573954297f155d6b8b8ef5245e0fe0e867`)
4. `v3_synergy_compact_300m_s5` (`50M` ckpt, `6377fb40cbe96d2bee03c8304571a372da48ab4bccddb51a1d2fab5bc7b7579e`)
5. `s5_cap256_sellanneal` (`final.zip`, `0b5162183c9cbad2d7b389362ba4168b316a9d74124adf7070b043269d18321c`)
6. Lane 1: `s4_cap256_lr15e5` (`final.zip`)
7. Lane 2: `s5_cap256_lr15e5` (`final.zip`)
8. Lane 3: `s5_sellanneal` (`final.zip`)

Plus exact FP32 PyTorch `200`-deal (`1100000–1100199`) `p >= 0.90` confidence probe on the 3 new lanes.

---

## 3. Launch Command Template

Staged APFS clone: `/Users/garfield007/personal_projects/balatro_rl/jobs/v3_capacity_lr_screen/run` (cloned from clean committed head; pinned `_native.abi3.so` SHA-256 `e1001479…` copied and verified; `runs/logs/` created without pre-creating `runs/jackdaw_1.3.0/<run_name>`).

```bash
BALATRO_METAL_NA=1 BALATRO_METAL_FAST_SILU=0 BALATRO_AMX_FAST_SILU=0 \
BALATRO_METAL_FAST_TANH=0 BALATRO_AMX_FAST_TANH=0 PYTHONPATH=native/python \
/Users/garfield007/personal_projects/balatro_rl/.venvs/py-j130-fast/bin/python \
scripts/train_ppo_baseline.py \
  --policy v3 --obs-version v3 --reward v3 --actions 2304 \
  --honest-menu --discard-menu --discard-draws 6 --shop-actions --shop-visit-cap 30 \
  --native --native-threads 3 --torch-threads 2 --device cpu --seed-in-prefix \
  --n-envs 8 --n-steps 1024 --batch-size 2048 --n-epochs 5 --max-steps 1000 \
  --gamma 0.99 --gae-lambda 0.95 --norm-reward \
  --lr <LR> --lr-schedule linear --lr-final <LR_FINAL> --schedule-steps 300000000 \
  --ent-coef 0.03 --ent-schedule linear --ent-final 0.005 --ent-schedule-steps 100000000 \
  --joker-moves --jmove-anchor --tarot-steps --hand-moves --hmove-anchor \
  --jm-substep-gamma 0.997 --jm-substep-lambda 0.95 \
  --slot-act silu --slot-center --move-phase-bias --compact-actor \
  --trunk-width <TW> --head-width <HW> \
  --move-prior-coef 0.04 --move-prior-mode floor --jm-prior 0.01 --hm-prior 0.005 \
  --sell-prior-coef 0.04 --sell-prior 0.02 \
  --sell-prior-schedule linear --sell-prior-final 0.0 --sell-prior-schedule-steps 30000000 \
  --timesteps 50000000 --keep-ckpt 2 --keep-ckpt-every 25000000 \
  --seed <SEED> --run-name <RUN_NAME>
```

---

## 4. Preregistered Criteria & Promotion Gate to Phase 2 (`3 × 200M`)

| Criterion | Pass / Promotion Definition |
|---|---|
| **L1 (KL normalization & LR recovery on `256/128`)** | On **each** of `s4_cap256_lr15e5` and `s5_cap256_lr15e5`: (a) mean of logged `train/approx_kl` points over `20–50M` is `<= 0.018`, and no logged point is `> 0.5` over `0–50M` (noting logging occurs every `10` rollouts, so this covers logged observations); and (b) each beats its same-seed `3e-4` counterpart (`s4_cap256_sellanneal` `7.20%`, `s5_cap256_sellanneal` `12.00%`) with a positive delta and paired `t(999)` two-sided `p < 0.05`. |
| **L2 (Healthy-seed verification of `128/64` annealed)** | `s5_sellanneal` achieves `V3_DEV >= 15.0%` (within `-1.50 pp` of `s5` ctrl `16.50%`), maintains top-level shop-only `SellJoker/g >= 3.0`, and shows no sustained post-`30M` collapse — defined numerically as both `30–40M` and `40–50M` window means of `diag/p_sell_full_shop >= 0.10` AND every `1M` window mean in `30–50M` `>= 0.10` (reporting pointwise dips `< 0.10` separately). |
| **L3 (Integrity)** | `ao_check = PASS` across all `8,000` eval games (`0` firings), `0` eval dead ends / overflows / mismatches, `scripts_dirty = False`, `native_dirty = False`, `pin == disk == ledger` for all 8 models, early logged `train/learning_rate` verified near `1.5e-4` on Lanes 1–2 (`~3e-4` on Lane 3), and continuous AC power verified via `pmset -g log`. |
| **Promotion to Phase 2 (`3 × 200M`, seeds `7, 8, 9` — unseen for this recipe; `--schedule-steps 200000000 --ent-schedule-steps 100000000`)** | **Promote `256/128 @ 1.5e-4 -> 1.5e-5` + annealed sell floor** ONLY IF **L1 + L2 + L3** ALL pass AND mean `V3_DEV` across `{s4, s5}` beats `{s4_sellanneal, s5_sellanneal}` by **`>= +1.50 pp`** (a pragmatic decision rule, not statistical proof across training seeds) with neither seed regressing more than `-1.00 pp` vs its matched `128/64` annealed copy, AND **each** `256/128` lane independently satisfies shop-only `SellJoker/g >= 3.0`, `best-order >= 73%`, and no sustained post-`30M` collapse (every `1M` window mean and both `10M` window means of `diag/p_sell_full_shop >= 0.10`). **Otherwise, promote `128/64 @ 3e-4 -> 3e-5` + annealed sell floor** IF **L2 + L3** pass. **Stop & escalate to owner** if **L2** or **L3** fails. |

---

## 5. Estimated Runtime & Disk

- **Training (`3 × 50M` parallel):** `~60 min` (bottlenecked by the two `256/128` lanes at `~12.5k` steps/s; `s5_sellanneal` finishes in `~43 min`).
- **Evaluation (`8 × 1,000` `V3_DEV` + `finalize` + `3 × 200` probe):** `~5–6 min`.
- **Disk:** `~360 MiB` training + `~65 MiB` finalized eval (`~425 MiB` total; `177 GiB` free on `/`).
