# `v3_capacity_sell_anneal`: Paired `50M` Falsification Screen for Annealed Sell-Floor + Higher-Capacity Compact Representation (`256/128`)

- **Date:** 28 Dec 2026
- **Owner approval:** Approved Option A (28 Dec 2026) — pair eligible-row `sell_prior_kl` diagnostics + linear sell-floor annealing (`0.04 -> 0.0` over `30M`, keeping `--jm-substep-gamma 0.997`) with a higher-capacity compact representation upgrade (`--trunk-width 256 --head-width 128` + `--compact-actor`) aimed directly at Ante 7–8 conversion (`44.80% -> 50%+`), tested in a fast paired `3 × 50M` falsification screen on `V3_DEV` (`1,000` paired deals).
- **Branch:** `v3-capacity-sell-anneal` (branched cleanly from `origin/main` `7772b50e`)
- **Pinned native module:** `_native.abi3.so` SHA-256 `e1001479297e28a14b0738d09daafc873ae4138e670d75cf0c21e004b5a91592`
- **Standing pure-RL champion:** `v3_synergy_compact` (`200M`, `3 × 1,000` games): **`44.80%`** `V3_DEV` (`48.10%`, `42.90%`, `43.40%`) and **`44.53%`** `V3_CONF_1` (`47.00%`, `41.90%`, `44.70%`).
- **Confirmatory isolation:** **`V3_CONF_1` (`1200000–1200999`) and `V3_CONF_2` (`1300000–1300999`) are strictly untouched.** All screen evaluations run on `V3_DEV` (`1100000–1100999`, `1,000` paired deals) only.

---

## 1. Motivation & Evidence from Prior Campaigns

1. **Unresolved `train/sell_prior_kl` climb in `v3_sell_floor_screen` (`7772b50e`):**
   - `--sell-prior-coef 0.04 --sell-prior 0.02` rescued `seed 4` from `5.20%` (`0.006` shop sells/g) to `16.90%` (`+11.70 pp`, paired `p = 1.41e-20`, `4.36` top-level shop sells/g), matching healthy control `s5 @ 50M` (`16.50%`), with non-regression on `s5` (`18.20%`, `+1.70 pp`, `p = 0.226`).
   - However, batch-mean `train/sell_prior_kl` climbed `6–8×` from `0.00068–0.00108` (`1–2M`) to `0.00561–0.00636` (`35–50M`). Because `train/sell_prior_kl` averaged over *all* minibatch rows (ineligible rows = `0`), the prior run could not separate higher eligible full-board shop row share from lower per-eligible-row sell probability on strong late-game builds — nor test whether annealing `--sell-prior-coef -> 0.0` preserves the `seed 4` rescue with zero late-game drag.
2. **Sub-step gamma kept at `--jm-substep-gamma 0.997`:**
   - At `50M`, `0.995` cut `s4`'s `lost_blind_extra` (`0.965 -> 0.052`), but cut `p >= 0.90` confident joker moves by `44%–54%` and lowered `s5`'s best-order share (`77.0% -> 73.4%`, `46` vs `31` rescued losses). We keep `0.997` fixed across all lanes in this screen.
3. **Ante 7–8 conversion bottleneck (`v3_synergy_compact` `200M` & `300M`):**
   - In `v3_synergy_compact` (`200M`), `60%` of all losses happen in Antes 7–8 (`s1`: `127` A7 + `184` A8 of `519` losses; `s2`: `146` + `204` of `571`; `s3`: `139` + `197` of `566`), dropping `19.5 pp` in Ante 8 alone (`64.3% -> 44.8%`) despite full boards (`~5.5` ending jokers) and `$77` median Ante 8 shop entry cash.
   - The standing `--compact-actor` policy (`128/64`) has only **`724,606` parameters** (`3×` smaller than old non-compact `ent100_200m`'s `2,179,141`).
   - Crucially, why did old `v3_jm_silu_cap256` (`256/128` without `--compact-actor` or `--move-prior-mode floor`) regress? Without `--compact-actor`, `256/128` had `4,487,941` parameters (dominated by `12,479 -> 256` dead menu columns), producing `2.33×` higher `approx_kl` (`0.0410` vs `0.0176`) and `2/3` move starvation.
   - **Direct probe with `--compact-actor` + 3-way stack + Metal 4 NA (`exact FP32 SiLU/Tanh`, `B=2048`, `n_envs=8`, `40k` steps):**

| Config (`--compact-actor`) | Params | `can_use_metal_train` | `can_use_amx_actor` | `can_use_eval_amx` | Measured Steps/s (1 Copy) | Isolated Process RSS | Early `approx_kl` | Early `clip_fraction` |
|---|---:|---|---|---|---:|---:|---:|---:|
| `128 / 64` (`lr=3e-4`) | `724,606` | `True` | `True` | `True` | `27,020` | `850 MB` | `0.02263` | `0.2354` |
| `256 / 64` (`lr=3e-4`) | `1,429,502` | `True` | `True` | `True` | `24,015` | `869 MB` | `0.02636` | `0.2324` |
| **`256 / 128` (`lr=3e-4`)** | **`1,623,742`** | **`True`** | **`True`** | **`True`** | **`17,679`** | **`882 MB`** | **`0.01748`** | **`0.1671`** |
| `256 / 128` (`lr=2e-4`) | `1,623,742` | `True` | `True` | `True` | `16,718` | `880 MB` | `0.01906` | `0.1455` |

   - Because `--compact-actor` strips all `11,520` dead menu columns from `policy_net` and puts positional `8×8` held-joker embeddings + all `8×15` joker stats + hand/shop/consumable state into a compact `1,023`-dim vector, **`--trunk-width 256 --head-width 128`** doubles BOTH trunks (`128 -> 256`, connecting every held joker with every other held joker, hand card, and shop offer in dense 2-layer SiLU MLPs) AND all four row heads (`slot_head`, `shop_head`, `move_head`, `hmove_head`) AND critic `vf_shop_row` (`64 -> 128`, `2×` wider pooled shop critic summary) at only **`1.62M` total parameters**, **`882 MB` RSS**, **`~17.7k` steps/s**, and **lower** early `approx_kl` (`0.0175` vs `0.0226`) than `128/64` at `lr = 3e-4` — with native Metal 4 NA, AMX rollout, and AMX eval already implemented and verified.

---

## 2. Code Changes Implemented (`scripts/` & `tests/`)

1. **Eligible-row `sell_prior_kl` diagnostics (PyTorch + Metal 4):**
   - `scripts/v3_policy.py`: `_sell_prior_kl(..., return_active=True)` returns `(kl, active)` where `active` is the exact `(B,)` bool mask of eligible full-board top-level shop rows (`!is_move_substep & !is_tarot_substep & G_PHASE_SHOP > 0.5 & round(entity_counts[:, E_JOKER]) >= 5 & has_legal_sell & has_legal_other`). `V3Policy` stores `_last_sell_prior_active` alongside `_last_sell_prior_kl`.
   - `scripts/v3_metal_train.mm` & `scripts/v3_metal_train.py`: expands `b_prior_kl_rows` (`2*B -> 3*B`) and `b_mb_stats` (`8 -> 10` floats) to track `sell_active = 1.0f` on eligible rows (`isfinite(max_s) && isfinite(max_o)`) and reduce `sell_prior_elig_frac = sum_active / B` and `sell_prior_kl_elig = sum_kl / sum_active` (safe `0.0f` when `sum_active == 0`), keeping `0.0 ULP` bit-identical behavior when `sell_prior_coef == 0.0`.
   - `scripts/v3_buffer.py`: records `train/sell_prior_kl`, `train/sell_prior_eligible_frac`, `train/sell_prior_kl_eligible` (exact eligible-row-weighted mean across all minibatches in the rollout update), and `train/sell_prior_coef` on both Metal and CPU paths; when an annealed run reaches `sell_prior_coef == 0.0` (with `sell_prior > 0.0`), still records `train/sell_prior_coef = 0.0` while skipping the sell-prior GPU kernel (`0.0 ULP` off).
2. **Linear / Cosine sell-floor annealing (`--sell-prior-schedule*`):**
   - Mirrors `--move-prior-schedule`, `--move-prior-final`, and `--move-prior-schedule-steps` across `scripts/train_ppo_baseline.py` (CLI parser, `V3_ONLY`, `V3_FORK_VARYING`, `check_v3_args`, `manifest["v3"]`), `scripts/v3_train.py` (`Schedules.sell_prior_coef_at(t)`, `config()`, `schedules_of(args)`), and `scripts/v3_eval.py` (`TRAIN_ARGS`).
3. **Verification (`tests/test_v3_sell_floor.py` + standing suite):**
   - Float64 4th-order Richardson finite-diff (`288` cases, `max_abs_err < 1e-11`, exact `active` mask check).
   - Metal FP32 vs PyTorch CPU parity (`< 5e-6`, fused `target_kl=None` & unfused `target_kl=100.0`, active & zero-eligible batches, `sell_prior_elig_frac < 1e-6`, `sell_prior_kl_elig < 1e-5`, `0.0 ULP` when `sell_prior_coef=0`) on **both `128/64` and `256/128`** with `--compact-actor` + 3-way stack.
   - Metal 4 NA finite check, AMX rollout & AMX eval (`fast_amx=False` and `True`) parity (`0` mismatches, `0` fallbacks on real rows), and `V3MaskablePPO.train()` CPU vs Metal logging parity + `learn()` end-to-end annealing check (`115/115` passed across `test_v3_sell_floor`, `test_v3_mps`, `test_v3_synergy_compact`, `test_v3_capacity`, `test_ao_rule`, `test_data_csv_gz`, plus `scripts/gzip_data_csv.py check` PASS).

---

## 3. Paired `3 × 50M` Screen Design

All three new lanes match the exact archived rollout geometry, optimizer updates, episode cap, thread counts, and schedules of the archived `50M` baselines (`--n-envs 8 --n-steps 1024 --batch-size 2048 --n-epochs 5 --max-steps 1000 --jm-substep-gamma 0.997 --jm-substep-lambda 0.95 --torch-threads 2 --native-threads 3 --schedule-steps 300000000 --ent-schedule-steps 100000000 --timesteps 50000000`):

| Role | Run Name | Seed | Trunk / Head | Params | Sell Prior (`pi_0 = 0.02`) | Sub-Step Gamma | Checkpoint Source / SHA-256 |
|---|---|---:|---|---:|---|---:|---|
| Control (`s4 @ 50M`) | `v3_synergy_compact_300m_s4` | `4` | `128 / 64` | `724,606` | Off | `0.997` | Archived `ppo_50007246_steps.zip` (`9b5d0857…`) |
| Control (`s5 @ 50M`) | `v3_synergy_compact_300m_s5` | `5` | `128 / 64` | `724,606` | Off | `0.997` | Archived `ppo_50001101_steps.zip` (`6377fb40…`) |
| Control (`s4_sellfloor @ 50M`) | `s4_sellfloor` | `4` | `128 / 64` | `724,606` | Constant `0.04` | `0.997` | Archived `final.zip` (`7faeea35…`) |
| **Lane 1 (`s4` annealed sell-floor)** | `s4_sellanneal` | `4` | `128 / 64` | `724,606` | Linear `0.04 -> 0.0` (`30M`) | `0.997` | **New `50M` run** |
| **Lane 2 (`s4` `256/128` + annealed)** | `s4_cap256_sellanneal` | `4` | **`256 / 128`** | `1,623,742` | Linear `0.04 -> 0.0` (`30M`) | `0.997` | **New `50M` run** |
| **Lane 3 (`s5` `256/128` + annealed)** | `s5_cap256_sellanneal` | `5` | **`256 / 128`** | `1,623,742` | Linear `0.04 -> 0.0` (`30M`) | `0.997` | **New `50M` run** |

**Exact isolation structure:**
- **Lane 1 (`s4_sellanneal`) vs Control `s4 @ 50M` & Control `s4_sellfloor @ 50M`:** Isolates linear sell-floor annealing (`0.04 -> 0.0` over `30M`, leaving a `20M` zero-prior runway from `30M` to `50M`) vs constant `0.04` and vs no floor on `seed 4`, while logging `train/sell_prior_eligible_frac` and `train/sell_prior_kl_eligible` across `0–30M`.
- **Lane 2 (`s4_cap256_sellanneal`) vs Lane 1 (`s4_sellanneal`):** Strictly isolates `--trunk-width 256 --head-width 128` vs `128/64` on `seed 4` with identical annealed sell-floor and `g = 0.997`.
- **Lane 3 (`s5_cap256_sellanneal`) vs Control `s5 @ 50M`:** Tests `256/128` + annealed sell-floor on healthy `seed 5`, checking `V3_DEV` win rate, Ante 6–8 survival, `approx_kl` / `clip_fraction` stability under `--compact-actor`, `best_order%`, and `lost_blind_extra`.

### Exact CLI Command Template (Staged APFS Copy `jobs/v3_capacity_sell_anneal/run`, Pinned `_native.abi3.so`)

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
  [--trunk-width 256 --head-width 128] \
  --move-prior-coef 0.04 --move-prior-mode floor \
  --jm-prior 0.01 --hm-prior 0.005 \
  --sell-prior-coef 0.04 --sell-prior 0.02 \
  --sell-prior-schedule linear --sell-prior-final 0.0 --sell-prior-schedule-steps 30000000 \
  --jm-substep-gamma 0.997 --jm-substep-lambda 0.95 \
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

## 4. Screen Criteria (`V3_DEV`, `1,000` Paired Deals)

1. **C1 — Sell-Floor Annealing & Eligible-Row Decomposition (Lane 1 vs Controls `s4` & `s4_sellfloor`):**
   - `train/sell_prior_eligible_frac` and `train/sell_prior_kl_eligible` decompose the `0–30M` `train/sell_prior_kl` rise cleanly.
   - `train/sell_prior_coef` anneals smoothly `0.04 -> 0.0` at `30M` and remains `0.0` over `30M–50M`.
   - `diag/p_sell_full_shop` stays `>= 0.10` through `30M–50M` (no relapse after `sell_prior_coef` hits `0.0`), `V3_DEV` top-level shop `SellJoker/g >= 1.5`, and `V3_DEV` win rate matches or exceeds `s4_sellfloor` (`16.90%`) and materially beats `s4` control (`5.20%`, paired `p < 0.05`).
2. **C2 — Higher-Capacity Compact Representation (`256/128`, Lanes 2–3 vs Lane 1 & Control `s5`):**
   - Under `--compact-actor`, `256/128` avoids the old non-compact `cap256` `approx_kl` blowup (`approx_kl` stays bounded near `128/64`, no move starvation).
   - Evaluates whether `256/128` improves or holds `V3_DEV` `50M` win rate, Ante 6–8 boss survival, `best_order%`, and critic `explained_variance` on both `seed 4` (Lane 2 vs Lane 1) and `seed 5` (Lane 3 vs `s5 @ 50M`), informing whether `256/128 + annealed sell-floor` should scale to a `3 × 200M` campaign aimed at `50%+`.
3. **C3 — Integrity:**
   - `0` forced exits, `0` truncations, `0` dead ends, `0` masked actions, `0` AO1 firings (`ao_check = PASS`), `0` move-family ref overflows, `0` self-check mismatches, `0` NaN/Inf grads, `scripts_dirty = False`, `native_dirty = False`.

---

## 5. Compute, Disk, and Power Budget

- **Wall clock:** `3 × 50M` parallel (`1 × 128/64` + `2 × 256/128`) ≈ **`55–70 min`** training (bound by the two `256/128` lanes at `~13–16k` steps/s under 3-way GPU sharing) + **`~4–5 min`** `V3_DEV` evaluation (`6 × 1,000` games across 15 workers — or reusing archived panels for the 3 archived baselines and evaluating all 3 new lanes + re-verifying/pairing directly against the archived `V3_DEV` `results.json.gz`, OR scoring all 6 in one clean `V3_DEV` panel for strict single-run parity; `6 × 1,000` takes only ~4 min!) + `~2.5 min` frozen `200`-deal `p >= 0.90` probe.
- **Disk:** `~320 MiB` (`1 × ~78 MiB` + `2 × ~105 MiB` runs + `~45 MiB` finalized eval panel), against `184 GiB` free on `/`.
- **Memory:** `~2.6 GB` total RSS (`850 + 882 + 882 MB`) on 24 GB MacBook Pro.
- **Power & logging:** Check `pmset -g batt` and `df -h /` before every launch, record exact command-start timestamps and `BALATRO_AMX_FAST_*` flags in `notes/decisions/v3/capacity_sell_anneal/launch_log.tsv`, put training logs in `runs/logs/` (never pre-create run directories), and verify `pmset -g log` before claiming continuous AC power.
