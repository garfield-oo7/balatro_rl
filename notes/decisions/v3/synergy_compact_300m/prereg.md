# Pre-Registration: `v3_synergy_compact_300m` (`3 × 300M` Compact 3-Way Pure-RL Stack + One-Sided Floor Move Prior)

**Status:** Draft — awaiting parallel dual Claude Opus 5.6 read-only pre-launch blocker reviews before freeze and staging.
**Date:** 28 Dec 2026
**Owner Approval:** Explicitly approved on 28 Dec 2026 after `v3_synergy_compact` (`200M`) confirmed `44.53%` on `V3_CONF_1` (`+6.43 pp` vs `ent100_200m`). Pure-duration `3 × 300M` scaling of the exact compact 3-way pure-RL recipe on fresh training seeds, with `V3_CONF_1` and `V3_CONF_2` strictly untouched until owner review after `V3_DEV`.

---

## 1. Hypotheses & Pass/Fail Gates

- **H1 (Sustained Confident Move Emergence & Non-Starved 3-Way Mechanics at `300M`):** Scaling the exact `v3_synergy_compact` recipe (`--compact-actor`, `--move-prior-mode floor`, `kappa = 0.04`, `jm_prior = 0.01`, `hm_prior = 0.005`, `--jm-substep-gamma 0.997`, `--ent-schedule-steps 100000000`) to `300M` steps on fresh training seeds (`4, 5, 6`) maintains confident greedy joker ordering, active Tarot usage, and non-starved exploration across all three Balatro mechanics (`--joker-moves`, `--tarot-steps`, `--hand-moves`):
  - **H1a (Confident Greedy Joker Moves):** At `300M` `V3_DEV` on **3/3 copies** (`s4, s5, s6`):
    1. `joker_moves.moves_per_game >= 1.0` across all `1,000` `V3_DEV` deals, AND
    2. Confident greedy joker-move entries at `p >= 0.90` are **`>= 0.50` per game** on **3/3 copies**, measured deterministically by `notes/decisions/v3/synergy_compact_300m/check_panel_and_probe.py probe` on the frozen `200`-deal slice **`V3_DEV` `1100000–1100199`** using exact-FP32 PyTorch `get_distribution` (`BALATRO_AMX_FAST_SILU=0`, `BALATRO_AMX_FAST_TANH=0`).
  - **H1b (Tarot Activity):** `tarot_steps.uses_per_game >= 0.30` on **3/3 copies** at `300M` `V3_DEV`.
  - **H1c (Non-Starved Exploration):** Last-10M TensorBoard means (`290M–300M`) satisfy `diag/p_move_shop >= 5e-4`, `diag/p_move_blind >= 5e-4`, `diag/p_joker_move_hand >= 5e-4`, and `diag/p_hand_move >= 5e-4` on **3/3 copies**.
- **H2 (Headline Performance on `V3_DEV`):** Evaluated at `300M` (`3 × 1,000 = 3,000` paired `V3_DEV` deals, greedy exact-FP32 `--fast-amx`, `BALATRO_AMX_FAST_SILU=0`, `BALATRO_AMX_FAST_TANH=0`). The primary pre-registered statistical test is the **two-sided paired deal-level `t(999)` test (`n = 1,000` paired deals, pooled across 3 copies, `alpha = 0.05`)**; the **across-copy Welch 95% CI, Welch-Satterthwaite `df`, and two-sided Welch `p`-value** are ALWAYS reported alongside it to separate deal-level precision from across-seed certainty:
  - **H2a (Fresh-Seed Replication Over Standing Single-Mechanic & `300M` Baselines):** Pooled `300M` `V3_DEV` win rate exceeds `ent100_200m` (`39.90%`), `arm_t_200m` (`39.77%`), and `ent100_300m` (`38.10%`) with paired Δ > 0 and two-sided paired `t(999)` `p < 0.05` (Welch CI and `p` reported alongside).
  - **H2b (Duration Scaling Gain Over `200M` `v3_synergy_compact`):** Pooled `300M` `V3_DEV` win rate exceeds `v3_synergy_compact` (`200M`, `44.80%`) with paired Δ > 0 and two-sided paired `t(999)` `p < 0.05` (Welch CI and `p` reported alongside; within-run `300M` vs `200M` paired Δ on `s4, s5, s6` is also reported as a secondary trajectory diagnostic).
  - **H2c (`50%` Red Deck Target — Tracked Milestone, Not a Failure Condition):** Report explicitly whether pooled `300M` `V3_DEV` win rate reaches **`>= 50.0%`** (toward the project's two-evaluation `>= 50%` Red Deck bar; `V3_CONF_1` and `V3_CONF_2` remain untouched until explicit owner approval, and Blue Deck is never started without meeting the standing two-evaluation `>= 50%` bar and explicit owner approval).
- **H3 (Zero Loophole / Zero Stalling — Separated Cleanly from `.VALID` Integrity):**
  - **H3-Eval-Integrity (`150M`, `200M`, `250M`, `300M` `V3_DEV`, verified by `check_panel_and_probe.py gate`):**
    - Strictly **`0`** `forced_exits`, **`0`** `truncations`, **`0`** `dead_ends`, **`0`** `masked_taken`, **`0`** `ao1_firings`, **`0`** `joker_moves.ref_overflow_total`, **`0`** `hand_moves.ref_overflow_total`, and **`0`** `selfcheck_mismatch` on **3/3 copies**.
  - **H3-Eval-Behavioral (`300M` `V3_DEV`, tracked across `150M`, `200M`, `250M`, `300M`, calibrated from `v3_synergy_compact` `200M`):**
    - `joker_moves.cap_hits_total / 1000 < 0.1` and `hand_moves.cap_hits_total / 1000 < 0.1` on **3/3 copies**, AND
    - **Pooled mean `lost_blind_extra < 2.0` AND per-copy `lost_blind_extra < 3.0` on 3/3 copies**, where `lost_blind_extra` is the per-copy mean of `(end_step - entry_step - hands_played - discards_used)` over all blinds with `outcome == "lost"` in raw `results.json(.gz)` (matching `gate_hand_moves.py` and `v3_synergy_compact`). The stricter `< 2.0` per-copy count and the multiples-of-3 / max-steps distribution are also reported transparently for any copy `>= 2.0`. *(Calibration note: `v3_synergy_compact` `200M` measured `0.4027`, `1.1524`, `2.4134`, pooled `1.3228` with `0` cap hits and `94.5%` multiples of 3; real stalling screens measured `3.47`–`9.34`.)*
  - **H3-Train (Fixed 5M-Step Bins Across `0–300M` on 3/3 Copies; True Rolling 5M Max Reported Alongside):**
    - Combined move sub-step share (`move/substep_share + hand_move/substep_share`) **`< 25%`** (standing `ent100_200m` / `v3_synergy_compact` limit; bins `> 10%` reported as secondary telemetry),
    - `move/cap_hits + hand_move/cap_hits < 0.1/g`,
    - Training overflow totals (`balatro/ref_overflow_total`, `balatro/move_ref_overflow_total`, `balatro/hand_move_ref_overflow_total`, plus `balatro/truncations`) strictly `0`.
    - All training dead ends and non-zero `run/forced_exits` windows are disclosed explicitly in `readout.md`.

---

## 2. Frozen Training Recipe (`3 × 300M`, Fresh Seeds `4, 5, 6`, From Scratch)

- **Environment:** `/Users/garfield007/personal_projects/balatro_rl/.venvs/py-j130-fast/bin/python` (`jackdaw 1.3.0`, pinned `_native.abi3.so` SHA-256 `e1001479297e28a14b0738d09daafc873ae4138e670d75cf0c21e004b5a91592` copied from `/Users/garfield007/personal_projects/balatro_rl/jobs/v3_synergy_compact/run/native/python/balatro_native/_native.abi3.so` into clean APFS job copy `/Users/garfield007/personal_projects/balatro_rl/jobs/v3_synergy_compact_300m/run`).
- **Environment variables (exact FP32 SiLU & Tanh, Metal 4 NA, identical to `v3_synergy_compact`):**
  ```
  BALATRO_METAL_NA=1
  BALATRO_METAL_FAST_SILU=0
  BALATRO_AMX_FAST_SILU=0
  BALATRO_METAL_FAST_TANH=0
  BALATRO_AMX_FAST_TANH=0
  PYTHONPATH=native/python
  ```
- **Copy names & fresh training seeds:**
  - `v3_synergy_compact_300m_s4` (`--seed 4`, deal prefix `TRAIN4x`)
  - `v3_synergy_compact_300m_s5` (`--seed 5`, deal prefix `TRAIN5x`)
  - `v3_synergy_compact_300m_s6` (`--seed 6`, deal prefix `TRAIN6x`)
- **CLI flags (identical across `s4`, `s5`, `s6` except `--seed` and `--run-name`):**
  ```
  --policy v3 --obs-version v3 --reward v3 --native --discard-menu --shop-actions --actions 2304
  --max-steps 1000 --shop-visit-cap 30
  --n-envs 8 --n-steps 1024 --batch-size 2048 --n-epochs 5
  --lr 0.0003 --lr-schedule linear --lr-final 3e-05 --schedule-steps 300000000
  --ent-coef 0.03 --ent-schedule linear --ent-final 0.005 --ent-schedule-steps 100000000
  --gamma 0.99 --gae-lambda 0.95 --norm-reward --seed-in-prefix
  --joker-moves --jmove-anchor --tarot-steps --hand-moves --hmove-anchor
  --slot-act silu --slot-center --move-phase-bias --compact-actor
  --move-prior-coef 0.04 --move-prior-mode floor --jm-prior 0.01 --hm-prior 0.005
  --jm-substep-gamma 0.997 --jm-substep-lambda 0.95
  --timesteps 300000000
  --keep-ckpt 2 --keep-ckpt-every 50000000 --keep-ckpt-at 150000000 200000000 250000000
  --torch-threads 2 --native-threads 3 --log-interval 10
  ```
- **Concurrency:** 3 copies (`s4`, `s5`, `s6`) side-by-side on the 15-core MacBook (`3 × (3 + 2) = 15` threads; Metal GPU flock serializes GPU bursts; expected throughput `~22–24k` steps/s/copy -> `~3.5–3.8 hours` wall clock for `3 × 300M`).

---

## 3. Evaluation, `.VALID` Integrity Scope & Confirmatory Isolation

- **Evaluated milestones:** `150M`, `200M`, `250M`, and `300M (final)` on **`V3_DEV`** (`1100000–1100999`, `3 × 1,000 = 3,000` games per milestone, greedy exact-FP32 `--fast-amx`, with `BALATRO_AMX_FAST_SILU=0 BALATRO_AMX_FAST_TANH=0` explicitly set and logged in `launch_log.tsv` and eval log headers). Plus the frozen `200`-deal `p >= 0.90` probe at `300M` (`final.zip`).
- **Explicit `.VALID` scope (frozen from Day 1 — panel-integrity certificate only):**
  - Run `notes/decisions/v3/synergy_compact_300m/check_panel_and_probe.py gate OUT --run v3_synergy_compact_300m --seeds 4 5 6 [--final] --write-valid` and `scripts/finalize_panel.py OUT` on each milestone panel.
  - `.VALID` strictly certifies **panel-integrity gates**:
    1. `scripts/ao_check.py OUT` PASS (`0` AO1 firings, `0` scripted swaps),
    2. Canonical `scripts/panel_valid.py OUT --run v3_synergy_compact_300m --seeds 4 5 6` PASS on `300M` `V3_DEV` `final.zip` only (`scripts/panel_valid.py` is hard-coded to `V3_DEV` `final.zip` and is skipped on intermediate checkpoints `150M`, `200M`, `250M`),
    3. Pinned `_native.abi3.so` SHA-256 equals `e1001479297e28a14b0738d09daafc873ae4138e670d75cf0c21e004b5a91592`,
    4. Every copy's model SHA-256 matches across `v3_eval.json` pin, disk, and `artifacts.jsonl` ledger,
    5. Exact `3 × 1,000` `V3_DEV` deals (`1100000–1100999`) for `s4, s5, s6`,
    6. Strictly **`0`** `forced_exits`, **`0`** `truncations`, **`0`** `dead_ends`, **`0`** `masked_taken`, **`0`** `ao1_firings`, **`0`** `joker_moves.ref_overflow_total`, **`0`** `hand_moves.ref_overflow_total`, and **`0`** `selfcheck_mismatch` on all 3 copies.
  - **Failed-panel rule:** If ANY integrity gate above fails (including **`forced_exits > 0`**), **`.VALID` is NEVER written**; the panel is disclosed in `readout.md` as `INVALID (forced_exits = K)` with the exact failing deal ID(s) and H3-Eval-Integrity is marked **FAIL** for that milestone.
  - **Behavioural metrics separation:** `lost_blind_extra`, pooled mean `lost_blind_extra`, `jm_cap`, and `hm_cap` are printed inside `.VALID` for auditability and strictly evaluated under **H3-Eval-Behavioral** (they do not block `.VALID`, and H3-Eval-Behavioral stays marked **FAIL** if any threshold is exceeded).
- **Strict confirmatory isolation:** **`V3_CONF_1` (`1200000–1200999`) and `V3_CONF_2` (`1300000–1300999`) MUST NOT be touched** during this campaign until explicit owner review after `V3_DEV` and dual Opus 5.6 post-run audits finish.
- **Baselines for paired `t(999)` deal-level Δ & across-copy Welch 95% CIs (`V3_DEV`, `n = 1,000` paired deals):**
  - `v3_synergy_compact` (`200M`, `44.80%`, SD `2.87 pp`, `s1–s3` — direct duration-scaling baseline)
  - `ent100_200m` (`200M`, `39.90%`, SD `2.60 pp`, `s1–s3`)
  - `arm_t_200m` (`200M`, `39.77%`, SD `0.83 pp`, `s1–s3`)
  - `ent100_300m` (`300M`, `38.10%`, SD `1.13 pp`, `s1–s3`)

---

## 4. Stop Rules, Power/Disk Discipline & Disk Budget (`< 1.5 GB` in `runs/`)

- **Power & disk check before EVERY launch (training AND every milestone evaluation):** Check and append `pmset -g batt` and `df -h /` to `notes/decisions/v3/synergy_compact_300m/launch_log.tsv` before launching. If on Battery Power before starting `3 × 300M` training, pause and ask the owner.
- **Deterministic stop rules (explicit action & scope):**
  1. **Per-copy hard fault -> abort that copy only:** Any non-finite gradient (`metal_trainer_nonfinite_grads > 0`), NaN loss, or `ref_overflow > 0` aborts the affected copy immediately; unaffected copies continue.
  2. **Per-copy stalling runaway -> abort that copy only:** Combined move sub-step share `> 50%` sustained for **3 consecutive 5M-step windows**, OR `move/cap_hits + hand_move/cap_hits > 1.0/g` sustained for **3 consecutive 5M-step windows** -> terminate only the affected copy.
  3. **Per-copy total starvation -> abort that copy only:** `diag/p_move_shop` AND `diag/p_move_blind` simultaneously `< 2e-4` for **3 consecutive 5M-step windows** (`15M` steps) -> terminate only the affected copy.
  4. **Host safety -> pause ALL 3 copies cleanly:** If Mac loses AC power during training or free disk drops below `30 GiB`, pause all 3 copies and notify the owner.
- **Disk budget (`189 GiB` currently free on `/System/Volumes/Data`):**
  - Clean APFS job copy (`git clone --shared` + `_native.abi3.so`): `~0.5 GB`.
  - `3 × 300M` training runs with `--keep-ckpt 2 --keep-ckpt-every 50000000 --keep-ckpt-at 150000000 200000000 250000000`: retains `50M, 100M, 150M, 200M, 250M, 300M + final.zip` (`~11.5 MB` each -> `~245 MB` total checkpoints across 3 copies) + `~0.85 GB` for `deals.jsonl` and TB logs (`~1.5×` `v3_synergy_compact`'s `628 MiB`) -> **`~1.0–1.2 GB` in `runs/`** (`< 1.5 GB`).
  - `4 ×` finalized `V3_DEV` panels (`150M`, `200M`, `250M`, `300M` `.json.gz`): `~105 MiB` total (`~26 MiB` each).
  - Total disk footprint: **`~1.8 GB`** (`< 1%` of free disk).
