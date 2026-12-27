# Pre-Registration: `v3_synergy_prior` (`3 × 200M` Unified Pure-RL 3-Way Stack + Reverse-KL Move Prior)

**Status:** Frozen after pre-launch read-only blocker reviews ([Opus 5.6](../advisor/v3_synergy_prior_prelaunch_opus56.md), [Astra 6.3](../advisor/v3_synergy_prior_prelaunch_astra63.md) — both code-approved; all text/eval-counter findings resolved below).
**Date:** 27 Dec 2026
**Owner Approval:** Pre-approved execution chain (`v3_synergy_prior`, 27 Dec 2026): launch `3 × 200M` immediately once Prototype A & B gates pass AND a fresh read-only blocker review approves the final code.

---

## 1. Hypotheses

- **H1 (Starvation Elimination & Greedy Move Emergence):** Adding the Reverse-KL move exploration prior (`kappa = 0.04`, `pi_0_jm = 0.010`, `pi_0_hm = 0.005`, with the **per-family repeat-move brake**: `pending[:, 3] > 0` sets `pi_0_jm = 0` while keeping `pi_0_hm = 0.005`, and `hand_pending[:, 3] > 0` sets `pi_0_hm = 0` while keeping `pi_0_jm = 0.010`), `--move-phase-bias`, `--slot-center`, and `--jm-substep-gamma 1.0` eliminates the `1e-8` starvation collapse observed in `v3_synergy_stack` (`32.03%`) and produces real greedy move usage across all 3 training seeds (`s1, s2, s3`).
  - **H1 Pass/Fail Criterion (evaluated on the `200M` greedy `V3_DEV` panel, `3 × 1,000 = 3,000` games):**
    1. `joker_moves.moves_per_game >= 1.0` on **3/3 copies** (restoring the `synergy_stack/prereg.md` greedy move gate that `v3_synergy_stack` failed).
    2. `tarot_steps.uses_per_game >= 0.3` on **3/3 copies** (2-step Tarot targeting remains active).
    3. Training exploration probabilities remain non-starved through `200M` on **3/3 copies**: `diag/p_move_shop >= 5e-4`, `diag/p_move_blind >= 5e-4`, `diag/p_joker_move_hand >= 5e-4`, `diag/p_hand_move >= 5e-4`, and `diag/hand_lse_real < 20`.
    4. The `100M` greedy `V3_DEV` panel is logged as the mid-run greedy emergence check.
- **H2 (Headline Performance on `V3_DEV`):** At `200M`, `v3_synergy_prior` (pooled across `3 × 1,000 = 3,000` `V3_DEV` deals, greedy `--fast-amx`, exact FP32 SiLU) beats `v3_synergy_stack` (`32.03%`, paired deal-level Δ > 0, `p < 0.05`) and matches or exceeds the standing single-mechanic records `ent100_200m` (`39.90%`) and `arm_t_200m` (`39.77%`).
- **H3 (Zero Loophole / Zero Stalling):** Combined move sub-step share stays `< 10%`, `move/cap_hits` and `hand_move/cap_hits` stay `< 0.1/g`, `lost_blind_extra < 2.0`, `forced_exits = 0`, `truncations = 0`, `dead_ends = 0`, `masked_taken = 0`, `ao1_firings = 0`, `ref_overflow = 0`.

---

## 2. Frozen Training Recipe (`3 × 200M`, Seeds `1, 2, 3`, From Scratch)

- **Environment:** `/Users/garfield007/personal_projects/balatro_rl/.venvs/py-j130-fast/bin/python` (`jackdaw 1.3.0`, isolated `HEAD` `_native.abi3.so` inside APFS job copy `/Users/garfield007/personal_projects/balatro_rl/jobs/v3_synergy_prior`).
- **Environment variables:**
  ```
  BALATRO_METAL_NA=1
  BALATRO_METAL_FAST_TANH=1
  BALATRO_AMX_FAST_TANH=1
  BALATRO_METAL_FAST_SILU=0
  BALATRO_AMX_FAST_SILU=0
  ```
- **CLI flags (identical across `s1`, `s2`, `s3` except `--seed` and `--run-name`):**
  ```
  --policy v3 --obs-version v3 --reward v3 --native --discard-menu --shop-actions --actions 2304
  --max-steps 1000 --shop-visit-cap 30
  --n-envs 8 --n-steps 1024 --batch-size 2048 --n-epochs 5
  --lr 0.0003 --lr-schedule linear --lr-final 3e-05 --schedule-steps 200000000
  --ent-coef 0.03 --ent-schedule linear --ent-final 0.005 --ent-schedule-steps 100000000
  --gamma 0.99 --gae-lambda 0.95 --norm-reward --seed-in-prefix
  --joker-moves --jmove-anchor --tarot-steps --hand-moves --hmove-anchor
  --slot-act silu --slot-center
  --move-phase-bias --move-prior-coef 0.04 --jm-prior 0.010 --hm-prior 0.005
  --jm-substep-gamma 1.0 --jm-substep-lambda 0.95
  --timesteps 200000000 --keep-ckpt 2 --keep-ckpt-at 100000000 150000000
  --torch-threads 2 --native-threads 3 --log-interval 10
  ```
- **Concurrency:** 3 copies (`v3_synergy_prior_s1`, `_s2`, `_s3`) side by side on the 15-core MacBook (`3 × (3 + 2) = 15` threads; Metal GPU flock serializes GPU bursts; expected throughput `~22–26k` steps/s per copy -> `~2.2–2.6 hours` wall clock for `3 × 200M`).

---

## 3. Evaluation & Confirmation Discipline

- **Evaluated checkpoints:** `100M`, `150M`, and `200M (final)` on **`V3_DEV`** (`1100000–1100999`, `3 × 1,000 = 3,000` games, greedy `--fast-amx`, exact SiLU `BALATRO_AMX_FAST_SILU=0`).
- **Validation gates on every panel:**
  - **`100M` and `150M` milestone panels** (scored from `ckpt/ppo_<step>_steps.zip`, which `panel_valid.py` rejects because it requires `final.zip`): run `scripts/ao_check.py OUT` (`0` AO firings), `scripts/finalize_panel.py OUT`, and the checkpoint-aware ledger & panel gate (verifying each copy's exact `artifacts.jsonl` sha256 pin, `3 × 1,000 = 3,000` unique `V3_DEV` deals, `0` masked actions, `0` dead ends, `0` truncations, `0` forced exits, `0` ref overflows, `0` joker-order self-check mismatches, exact identity pins), then write `.VALID`.
  - **`200M (final)` panel** (scored from `final.zip`): run `scripts/ao_check.py OUT`, `scripts/panel_valid.py` (`0` masked actions, `0` dead ends, `0` truncations, exact `final.zip` ledger & identity pins), explicit `forced_exits == 0` check, and `scripts/finalize_panel.py OUT`, then write `.VALID`.
- **Confirmation panels strictly untouched:** **`V3_CONF_1` (`1200000–1200999`) and `V3_CONF_2` (`1300000–1300999`) MUST NOT be touched** until explicit owner review.
- **Baselines for paired deal-level Δ & across-copy Welch 95% CIs:**
  - `ent100_200m` (`39.90%` `V3_DEV`, standing record)
  - `arm_t_200m` (`39.77%` `V3_DEV`)
  - `v3_synergy_stack` (`32.03%` `V3_DEV`, starved 3-way baseline)

---

## 4. Stop Rules & Disk Budget

- **Abort / pause conditions during training:**
  1. Any non-finite gradient (`metal_trainer_nonfinite_grads > 0`), NaN loss, or `ref_overflow > 0`.
  2. Combined move sub-step share `> 15%` sustained for `> 5M` steps, or `move/cap_hits + hand_move/cap_hits > 1.0/g`.
  3. Any copy's `diag/p_move_shop` AND `diag/p_move_blind` simultaneously dropping `< 2e-4` for `> 5M` steps (starvation failure).
  4. Mac loses AC power or free disk drops below `30 GiB`.
- **Disk estimate (`~18 GB` total, `~203 GiB` free on `/System/Volumes/Data`):**
  - APFS job copy + compiled `_native.abi3.so` + Rust target: `~1.5 GB`.
  - `3 ×` training runs (checkpoints `--keep-ckpt 2 --keep-ckpt-at 100M 150M` + `final.zip` + TensorBoard logs): `~1.5 GB`.
  - `3 ×` `V3_DEV` panels (`100M`, `150M`, `200M`, `~5 GB` raw before `finalize_panel.py` gzip, `~1.5 GB` finalized): peak `~15 GB` raw, `~4.5 GB` finalized.
  - Peak total: `~18 GB` (`< 10%` of the `~203 GiB` currently free).
