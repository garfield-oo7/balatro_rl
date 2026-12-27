# Pre-Registration: `v3_synergy_compact` (`3 × 200M` Compact 3-Way Pure-RL Stack + One-Sided Floor Move Prior)

**Status:** Pending fresh read-only pre-launch blocker reviews (Claude Opus 5.6 + GPT-6.3 Astra), then frozen prior to staging and launch.
**Date:** 27 Dec 2026
**Owner Approval:** Explicitly approved Option (A) on 27 Dec 2026 (`C1` `--compact-actor` + one-sided/annealed Reverse-KL move prior, `3 × 200M`, launch immediately on MacBook with AC Power & free disk checked/logged).

---

## 1. Hypotheses & Pass/Fail Gates

- **H1 (Confident Greedy Move Emergence & Non-Starved 3-Way Mechanics):** Stacking `C1` (`--compact-actor`, stripping `11,520` dead `MENU_KEYS` from the actor trunk and adding positional `8×8` held-joker embeddings to actor and critic) with the one-sided floor Reverse-KL move prior (`--move-prior-mode floor`, `kappa = 0.04`, `jm_prior = 0.010`, `hm_prior = 0.005`) and `--jm-substep-gamma 0.997` eliminates both the `1e-8` starvation of `v3_synergy_stack` AND the `p >= 0.90` greedy suppression of `v3_synergy_prior` (`0.01/g`), while keeping all three core Balatro mechanics active (`--joker-moves`, `--tarot-steps`, `--hand-moves`).
  - **H1a (Greedy Joker-Move Emergence):** `joker_moves.moves_per_game >= 1.0` on **3/3 copies** at `200M` `V3_DEV` (and confident `p >= 0.90` greedy joker-move decisions per game logged via audit probe).
  - **H1b (Tarot Activity):** `tarot_steps.uses_per_game >= 0.3` on **3/3 copies** at `200M` `V3_DEV`.
  - **H1c (Non-Starved Exploration):** Last-10M TensorBoard means at `200M` satisfy `diag/p_move_shop >= 5e-4`, `diag/p_move_blind >= 5e-4`, `diag/p_joker_move_hand >= 5e-4`, and `diag/p_hand_move >= 5e-4` on **3/3 copies** (`diag/hand_lse_real` is logged as diagnostic telemetry rather than a hard `< 20` gate, because `--slot-center` removes additive offsets while sharp late-game plays legitimately grow max-minus-mean logit spread).
- **H2 (Headline Performance on `V3_DEV`):** At `200M` (`3 × 1,000 = 3,000` paired `V3_DEV` games, greedy exact-FP32 `--fast-amx`), pooled `v3_synergy_compact` beats:
  - **H2a:** `v3_synergy_prior` (`34.07%`, paired deal-level Δ > 0, `p < 0.05`) and `v3_synergy_stack` (`32.03%`);
  - **H2b:** standing single-mechanic records `ent100_200m` (`39.90%`) and `arm_t_200m` (`39.77%`), pushing toward the `40% -> 50%+` ceiling (report both paired deal-level 95% CIs and across-copy Welch 95% CIs).
- **H3 (Zero Loophole / Zero Stalling):**
  - **Evaluation panels (`100M`, `150M`, `200M` `V3_DEV`):** `lost_blind_extra < 2.0` on **3/3 copies** (computed by the repo's canonical formula `end_step - entry_step - hands_played - discards_used` on `outcome == "lost"` blinds), `joker_moves.cap_hits_total / 1000 < 0.1` and `hand_moves.cap_hits_total / 1000 < 0.1` on **3/3 copies**, and strictly **`0`** `forced_exits`, **`0`** `truncations`, **`0`** `dead_ends`, **`0`** `masked_taken`, **`0`** `ao1_firings`, **`0`** `ref_overflow`, **`0`** `selfcheck_mismatch`.
  - **Training health (5M-step rolling TB means):** combined move sub-step share (`move/substep_share + hand_move/substep_share`) `< 10%` on **3/3 copies**, and `move/cap_hits + hand_move/cap_hits < 0.1/g`. Any single-point training excursions or dead ends are disclosed explicitly in the readout.

---

## 2. Frozen Training Recipe (`3 × 200M`, Seeds `1, 2, 3`, From Scratch)

- **Environment:** `/Users/garfield007/personal_projects/balatro_rl/.venvs/py-j130-fast/bin/python` (`jackdaw 1.3.0`, isolated `HEAD` `_native.abi3.so` SHA-256 `e1001479297e28a14b0738d09daafc873ae4138e670d75cf0c21e004b5a91592` inside clean APFS job copy `/Users/garfield007/personal_projects/balatro_rl/jobs/v3_synergy_compact/run`).
- **Environment variables (exact FP32 SiLU, Metal 4 NA):**
  ```
  BALATRO_METAL_NA=1
  BALATRO_METAL_FAST_SILU=0
  BALATRO_AMX_FAST_SILU=0
  BALATRO_METAL_FAST_TANH=0
  BALATRO_AMX_FAST_TANH=0
  PYTHONPATH=native/python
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
  --slot-act silu --slot-center --move-phase-bias --compact-actor
  --move-prior-coef 0.04 --move-prior-mode floor --jm-prior 0.01 --hm-prior 0.005
  --jm-substep-gamma 0.997 --jm-substep-lambda 0.95
  --timesteps 200000000
  --keep-ckpt 2 --keep-ckpt-every 50000000 --keep-ckpt-at 100000000 150000000
  --torch-threads 2 --native-threads 3 --log-interval 10
  ```
- **Concurrency:** 3 copies (`v3_synergy_compact_s1`, `_s2`, `_s3`) side-by-side on the 15-core MacBook (`3 × (3 + 2) = 15` threads; Metal GPU flock serializes GPU bursts; expected throughput `~22–26k` steps/s per copy -> `~2.2–2.6 hours` wall clock for `3 × 200M`).

---

## 3. Evaluation, `.VALID` Record-Keeping & Confirmation Discipline

- **Evaluated checkpoints:** `100M`, `150M`, and `200M (final)` on **`V3_DEV`** (`1100000–1100999`, `3 × 1,000 = 3,000` games per milestone, greedy exact-FP32 `--fast-amx`, `BALATRO_AMX_FAST_SILU=0`).
- **Strict `.VALID` gate discipline (fixing all `v3_synergy_prior` audit gaps):**
  - Run `scripts/ao_check.py OUT`, `scripts/panel_valid.py OUT --run v3_synergy_compact` (for `200M` `final.zip`) or inline checkpoint-aware ledger/identity/deal/integrity verification (for `100M` and `150M` `ckpt/` milestones), explicit `forced_exits == 0` check, `lost_blind_extra` computation, and `scripts/finalize_panel.py OUT`.
  - **Write full gate outputs** (`ao_check`, `panel_valid` / milestone gate output, `forced_exits` count, model & module SHA-256 pins, `lost_blind_extra`) directly into each `<panel>.VALID` file.
  - **NEVER write `.VALID` if `forced_exits > 0` or any integrity check fails.**
- **Strict confirmatory isolation:** **`V3_CONF_1` (`1200000–1200999`) and `V3_CONF_2` (`1300000–1300999`) MUST NOT be touched** until explicit owner review.
- **Baselines for paired deal-level Δ & across-copy Welch 95% CIs:**
  - `ent100_200m` (`39.90%` `V3_DEV`, standing record)
  - `arm_t_200m` (`39.77%` `V3_DEV`)
  - `v3_synergy_prior` (`34.07%` `V3_DEV`, prior-only full-actor baseline)
  - `v3_synergy_stack` (`32.03%` `V3_DEV`, starved 3-way baseline)

---

## 4. Stop Rules & Disk Budget (`< 1.5 GB` Checkpoints)

- **Abort / pause conditions during training:**
  1. Any non-finite gradient (`metal_trainer_nonfinite_grads > 0`), NaN loss, or `ref_overflow > 0`.
  2. Combined move sub-step share `> 15%` sustained over a `5M`-step rolling window, or `move/cap_hits + hand_move/cap_hits > 1.0/g`.
  3. Any copy's `diag/p_move_shop` AND `diag/p_move_blind` simultaneously dropping `< 2e-4` for `> 5M` steps (starvation failure).
  4. Mac loses AC power or free disk drops below `30 GiB`.
- **Disk budget (`~192 GiB` currently free on `/System/Volumes/Data`):**
  - Clean APFS job copy (`git clone --shared` + `_native.abi3.so`): `~0.5 GB`.
  - `3 ×` training runs with **`--keep-ckpt 2 --keep-ckpt-every 50000000 --keep-ckpt-at 100000000 150000000`**: each compact `V3Policy` checkpoint is **`~11.5 MB`** (vs `29 MB` full-actor). Keeping `<= 5` checkpoints (`50M`/`100M`/`150M`/`200M` + `final.zip`) per copy uses **`~0.18 GB`** for checkpoints across all 3 copies, plus `~0.6 GB` for `deals.jsonl` and TB logs -> **`< 1.0 GB` total in `runs/`** (well under `< 1.5 GB`, vs `17 GB` in `v3_synergy_prior`).
  - `3 ×` `V3_DEV` panels (`100M`, `150M`, `200M`): finalized `.gz` total `~4.5 GB`.
  - Total disk footprint: **`~6.0 GB`** (`~3%` of free disk).
