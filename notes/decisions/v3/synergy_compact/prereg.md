# Pre-Registration: `v3_synergy_compact` (`3 × 200M` Compact 3-Way Pure-RL Stack + One-Sided Floor Move Prior)

**Status:** Frozen after fresh read-only pre-launch blocker reviews ([Opus 5.6](../advisor/v3_synergy_compact_prelaunch_opus56.md), [GPT-6.3 Astra](../advisor/v3_synergy_compact_prelaunch_astra63.md) — both code-approved with zero code blockers; all three pre-registration blockers and four clarifications resolved below).
**Date:** 27 Dec 2026
**Owner Approval:** Explicitly approved Option (A) on 27 Dec 2026 (`C1` `--compact-actor` + one-sided/annealed Reverse-KL move prior, `3 × 200M`, launch immediately on MacBook with AC Power & free disk checked/logged). Training sub-step limits below adopt the standing record recipe `ent100_200m`'s already-approved limits (`< 25%` gate, `> 50%` stop rule) because all 6 archived copies of `ent100_200m` and `arm_t_200m` peaked at `12.6%–18.5%` while training normally.

---

## 1. Hypotheses & Pass/Fail Gates

- **H1 (Confident Greedy Move Emergence & Non-Starved 3-Way Mechanics):** Stacking `C1` (`--compact-actor`, stripping `11,520` dead `MENU_KEYS` from the actor trunk and adding positional `8×8` held-joker embeddings to actor and critic) with the one-sided floor Reverse-KL move prior (`--move-prior-mode floor`, `kappa = 0.04`, `jm_prior = 0.010`, `hm_prior = 0.005`) and `--jm-substep-gamma 0.997` eliminates both the `1e-8` starvation of `v3_synergy_stack` AND the `p >= 0.90` greedy suppression of `v3_synergy_prior` (`0.01/g`), while keeping all three core Balatro mechanics active (`--joker-moves`, `--tarot-steps`, `--hand-moves`).
  - **H1a (Confident Greedy Joker-Move Emergence):** At `200M` `V3_DEV` on **3/3 copies**:
    1. `joker_moves.moves_per_game >= 1.0` across all `1,000` `V3_DEV` deals, AND
    2. Confident greedy joker-move decisions at `p >= 0.90` are **`>= 0.50` per game** on **3/3 copies** (up from `0.01/g` in `v3_synergy_prior`), measured deterministically by `notes/decisions/v3/synergy_compact/check_panel_and_probe.py probe` on the frozen `200`-deal slice **`V3_DEV` `1100000–1100199`** using exact-FP32 PyTorch `get_distribution` (`BALATRO_AMX_FAST_SILU=0`).
  - **H1b (Tarot Activity):** `tarot_steps.uses_per_game >= 0.3` on **3/3 copies** at `200M` `V3_DEV`.
  - **H1c (Non-Starved Exploration):** Last-10M TensorBoard means at `200M` satisfy `diag/p_move_shop >= 5e-4`, `diag/p_move_blind >= 5e-4`, `diag/p_joker_move_hand >= 5e-4`, and `diag/p_hand_move >= 5e-4` on **3/3 copies** (`diag/hand_lse_real` is logged as diagnostic telemetry rather than a hard `< 20` gate, because `--slot-center` removes additive offsets while sharp late-game plays legitimately grow max-minus-mean logit spread).
- **H2 (Headline Performance on `V3_DEV`):** Evaluated at `200M` (`3 × 1,000 = 3,000` paired `V3_DEV` deals, greedy exact-FP32 `--fast-amx`). The primary pre-registered statistical test is the **two-sided paired deal-level test (`n = 1,000` deals, pooled across 3 copies, `alpha = 0.05`)**, and the **across-copy Welch 95% CI and p-value** (`df` via Welch-Satterthwaite) are ALWAYS reported alongside it to separate deal-level precision from across-seed certainty:
  - **H2a:** Pooled `V3_DEV` win rate exceeds `v3_synergy_prior` (`34.07%`, paired Δ > 0, `p < 0.05`) and `v3_synergy_stack` (`32.03%`, paired Δ > 0, `p < 0.05`).
  - **H2b:** Pooled `V3_DEV` win rate exceeds the standing single-mechanic records `ent100_200m` (`39.90%`) and `arm_t_200m` (`39.77%`) with paired Δ > 0 and two-sided paired `p < 0.05` (with across-copy Welch 95% CI reported beside it).
- **H3 (Zero Loophole / Zero Stalling):**
  - **Evaluation panels (`100M`, `150M`, `200M` `V3_DEV`, verified by `notes/decisions/v3/synergy_compact/check_panel_and_probe.py gate`):**
    - `lost_blind_extra < 2.0` on **3/3 copies**, defined as the per-copy mean of `(end_step - entry_step - hands_played - discards_used)` over all blinds with `outcome == "lost"` in raw `results.json(.gz)` (matching the repo's `gate_hand_moves.py` / `v3_synergy_prior` audit definition).
    - `joker_moves.cap_hits_total / 1000 < 0.1` and `hand_moves.cap_hits_total / 1000 < 0.1` on **3/3 copies**.
    - Strictly **`0`** `forced_exits`, **`0`** `truncations`, **`0`** `dead_ends`, **`0`** `masked_taken`, **`0`** `ao1_firings`, **`0`** `joker_moves.ref_overflow_total`, **`0`** `hand_moves.ref_overflow_total`, and **`0`** `selfcheck_mismatch` (`hand_ref_overflow` is `null` by design under `--hand-cap 8`; `shop/ref_overflow` is training-only and verified below). Both move-family overflow counters are written explicitly into `.VALID`.
  - **Training health (fixed 5M-step rolling TB means on 3/3 copies):**
    - Combined move sub-step share (`move/substep_share + hand_move/substep_share`) **`< 25%`** (adopting `ent100_200m`'s standing limit; archived `ent100_200m` and `arm_t_200m` peaked at `12.6%–18.5%`; whether each copy also stayed `< 10%` is reported as secondary telemetry),
    - `move/cap_hits + hand_move/cap_hits < 0.1/g`,
    - Training overflow totals (`balatro/ref_overflow_total`, `balatro/move_ref_overflow_total`, `balatro/hand_move_ref_overflow_total`) strictly `0`.
    - Any single-point training excursions, forced-exit windows, or dead ends are disclosed explicitly in `readout.md`.

---

## 2. Frozen Training Recipe (`3 × 200M`, Seeds `1, 2, 3`, From Scratch)

- **Environment:** `/Users/garfield007/personal_projects/balatro_rl/.venvs/py-j130-fast/bin/python` (`jackdaw 1.3.0`, isolated `HEAD` `_native.abi3.so` SHA-256 `e1001479297e28a14b0738d09daafc873ae4138e670d75cf0c21e004b5a91592` inside clean APFS job copy `/Users/garfield007/personal_projects/balatro_rl/jobs/v3_synergy_compact/run`).
- **Environment variables (exact FP32 SiLU, Metal 4 NA; note `FAST_TANH=0` matching `C1`, vs `1` in `v3_synergy_prior`):**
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
  - Run `scripts/ao_check.py OUT`, `scripts/panel_valid.py OUT --run v3_synergy_compact` (for `200M` `final.zip`), `notes/decisions/v3/synergy_compact/check_panel_and_probe.py gate OUT` (for `100M`, `150M`, and `200M` — verifies `artifacts.jsonl` SHA-256 pins, exact `3 × 1,000` `V3_DEV` deals, `forced_exits == 0`, `truncations == 0`, `dead_ends == 0`, `masked_taken == 0`, `ao1_firings == 0`, `joker_moves.ref_overflow_total == 0`, `hand_moves.ref_overflow_total == 0`, `selfcheck_mismatch == 0`, per-copy `lost_blind_extra`, and module/model SHA-256 pins), and `scripts/finalize_panel.py OUT`.
  - **Write full gate outputs directly into `<panel>.VALID`.**
  - **Failed-panel rule:** If ANY gate fails (including `forced_exits > 0`), **`.VALID` is NEVER written**; the panel is disclosed in `readout.md` as `INVALID (forced_exits = K)` with the exact failing deal ID(s) and H3 is marked **FAIL** for that milestone.
  - **Amendment (owner-approved, 28 Dec 2026):** `.VALID` certifies **panel-integrity gates** (`ao_check`, canonical `panel_valid` on `200M` `V3_DEV` `final.zip`, exact `3 × 1,000` deals, SHA-256 disk/ledger pins, `forced_exits == 0`, `truncations == 0`, `dead_ends == 0`, `masked_taken == 0`, `ao1_firings == 0`, `joker_moves.ref_overflow_total == 0`, `hand_moves.ref_overflow_total == 0`, `selfcheck_mismatch == 0`; `scripts/panel_valid.py` is hard-coded to `V3_DEV` `final.zip` and is skipped by `check_panel_and_probe.py` on intermediate checkpoints and `V3_CONF_1`). Behavioural stalling thresholds (`lost_blind_extra < 2.0` on all 3 copies, cap hits `< 0.1/g`) remain logged in `.VALID` and strictly evaluated under H3, which stays marked **FAIL** whenever any copy exceeds them (so `v3_synergy_compact_{150m,200m}_dev.VALID` and `v3_synergy_compact_200m_conf1.VALID` remain valid integrity certificates while H3 stays **FAIL** because `s3` exceeds `2.0`).
- **Strict confirmatory isolation:** **`V3_CONF_1` (`1200000–1200999`) and `V3_CONF_2` (`1300000–1300999`) MUST NOT be touched** until explicit owner review. *(Owner approved scoring `V3_CONF_1` for `200M` `final.zip` on 28 Dec 2026; `V3_CONF_2` remains strictly untouched.)*
- **Baselines for paired deal-level Δ & across-copy Welch 95% CIs:**
  - `ent100_200m` (`39.90%` `V3_DEV`, standing record)
  - `arm_t_200m` (`39.77%` `V3_DEV`)
  - `v3_synergy_prior` (`34.07%` `V3_DEV`, prior-only full-actor baseline)
  - `v3_synergy_stack` (`32.03%` `V3_DEV`, starved 3-way baseline)

---

## 4. Stop Rules & Disk Budget (`< 1.5 GB` Checkpoints)

- **Deterministic stop rules (explicit action & scope):**
  1. **Per-copy hard fault -> abort that copy only:** Any non-finite gradient (`metal_trainer_nonfinite_grads > 0`), NaN loss, or `ref_overflow > 0` aborts the affected copy immediately (trainer raises `FloatingPointError` / fails loud); unaffected copies continue.
  2. **Per-copy stalling runaway -> abort that copy only (matching `ent100_200m`):** Combined move sub-step share `> 50%` sustained for **3 consecutive 5M-step windows**, OR `move/cap_hits + hand_move/cap_hits > 1.0/g` sustained for **3 consecutive 5M-step windows** -> terminate only the affected copy (do not abort healthy sibling copies).
  3. **Per-copy total starvation -> abort that copy only:** `diag/p_move_shop` AND `diag/p_move_blind` simultaneously `< 2e-4` for **3 consecutive 5M-step windows** (`15M` steps) -> terminate only the affected copy.
  4. **Host safety -> pause ALL 3 copies cleanly:** If Mac loses AC power or free disk drops below `30 GiB`, pause all 3 copies and notify the owner.
- **Disk budget (`~192 GiB` currently free on `/System/Volumes/Data`):**
  - Clean APFS job copy (`git clone --shared` + `_native.abi3.so`): `~0.5 GB`.
  - `3 ×` training runs with **`--keep-ckpt 2 --keep-ckpt-every 50000000 --keep-ckpt-at 100000000 150000000`**: each compact `V3Policy` checkpoint is **`~11.5 MB`**. Retaining only `50M`, `100M`, `150M`, `200M` + `final.zip` uses **`~0.18 GB`** for checkpoints across all 3 copies, plus `~0.6 GB` for `deals.jsonl` and TB logs -> **`< 1.0 GB` total in `runs/`** (well under `< 1.5 GB`, vs `17 GB` in `v3_synergy_prior`).
  - `3 ×` `V3_DEV` panels (`100M`, `150M`, `200M`): finalized `.gz` total `~4.5 GB`.
  - Total disk footprint: **`~6.0 GB`** (`~3%` of free disk).
