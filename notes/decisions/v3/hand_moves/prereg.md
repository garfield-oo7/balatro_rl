# Pre-registration: `v3_hand_moves` (Hand Card Moves `--hand-moves` on `ent100_200m`)

**Status:** **OWNER PRE-APPROVED FOR OVERNIGHT LAUNCH (26 Dec 2026, extended compute window through `11:00 AM SGT`) PENDING FRESH ASTRA BLOCKER REVIEW.**
**Date:** 26 Dec 2026
**Driver:** Gemini 4 Neon (`gemini-4-neon-high`). **Pre-launch blocker & post-run raw-artifact reviewer:** GPT-6.3-Astra (`codex`, `gpt-6.3-astra`, `reasoningEffort: "high"`).
**Standing rules:** Zero scripts playing any part of Balatro; zero strategy terms in reward; exact SiLU (`BALATRO_METAL_FAST_SILU=0 BALATRO_AMX_FAST_SILU=0`); `V3_CONF_1` (`1200000–1200999`) and `V3_CONF_2` (`1300000–1300999`) stay strictly untouched until owner review; all 3 zero-script safeguards active; zero file deletions without owner path-list sign-off.

## 1. Motivation & Hypothesis

Five healthy `(128, 64)` SiLU joker-move recipes (`ent100_200m` `39.90%` `V3_DEV` / `38.10%` `V3_CONF_1`, `arm_t_200m` `39.77%` / `37.97%`, `fork50m_200m` `38.33%` / `38.17%`, `ent100_300m` `38.10%`, `entmv015` `36.17%`) have clustered tightly in `36.2%–39.9%` with `73.8%–76.4%` of losses in Antes 6–8, while widening the network (`cap256`, Entry 89) regressed to `26.60%` (`FAIL`).

Without `MoveCard`, the agent cannot reorder cards in hand before playing (or inside Arcana/Spectral packs):
1. Played cards score strictly **left-to-right** in hand order (Hanging Chad retriggers the leftmost scored card twice; Photograph triggers `×2` on the first scored face card; Glass `×2` cards should sit *right* of `+Mult` cards like Mult/Lucky/Hiker/Empress/Fibonacci/Odd Todd/Even Steven).
2. Held-in-hand triggers also evaluate **left-to-right** (Shoot the Moon `+13 Mult` Queens should sit *left* of Steel `×1.5` cards and Baron `×1.5` Kings).

**Hypothesis (`--hand-moves`):** Adding factorized, zero-initialized hand card moves (`MoveCard -> PickFrom -> PickTo`, Rule (d) loop guard, `cards + 2` per-decision cap, `--jm-substep-gamma 0.997 --jm-substep-lambda 0.95`, and combined `H_eff = (1 - p_move_any) * H_real`) as the **single controlled change** on top of the standing record recipe **`ent100_200m`** (`(128, 64)`, `--joker-moves --slot-act silu`) will let the network learn scoring-order optimization in `SelectingHand` without stalling or harming `SellJoker`/`MoveJoker`, pushing pooled `V3_DEV` win rate past `39.90%`.

## 2. Recipe & Arms

- **Batch 0 (`hand_moves_200m`, runs `v3_hand_moves_s{1,2,3}`):** 3 fresh from-scratch copies (`s1`, `s2`, `s3`), 200M real committing steps each.
- **Exact flags (single controlled change from `ent100_200m`):**
  - `--policy v3 --obs-version v3 --reward v3 --native --discard-menu --shop-actions --actions 2304 --max-steps 1000 --shop-visit-cap 30`
  - `--timesteps 200000000 --n-envs 8 --n-steps 1024 --batch-size 2048 --n-epochs 5`
  - `--lr 0.0003 --lr-schedule linear --lr-final 3e-05 --schedule-steps 200000000`
  - `--ent-coef 0.030 --ent-schedule linear --ent-final 0.005 --ent-schedule-steps 100000000`
  - `--gamma 0.99 --gae-lambda 0.95 --norm-reward --seed-in-prefix`
  - `--joker-moves --slot-act silu --jm-substep-gamma 0.997 --jm-substep-lambda 0.95`
  - **`--hand-moves`** (the ONLY change vs `ent100_200m`!)
  - `--keep-ckpt 2 --keep-ckpt-at 100000000 150000000`
  - `--stop-at 08:15` (local IST = `10:45 SGT`, inside the owner-approved extended window through `11:00 AM SGT` on 26 Dec 2026)
- **Acceleration stack (exact parity verified against CPU PyTorch across all 49 parameter slices):**
  - `BALATRO_MPS_HYBRID=1 BALATRO_AMX_ACTOR=1 BALATRO_METAL_TRAIN=1 BALATRO_PINGPONG=1 BALATRO_AMX_THREADS=2 BALATRO_GPU_FLOCK=1 BALATRO_METAL_NA=1 BALATRO_METAL_FAST_TANH=1 BALATRO_AMX_FAST_TANH=1 BALATRO_METAL_FAST_SILU=0 BALATRO_AMX_FAST_SILU=0`
- **All 3 zero-script safeguards active:** rolling `balatro/sells_per_game < 1.0` alarm in `guard.sh`, required `< 15.0` losing-blind extra-step ceiling in `gate_hand_moves.py`, and read-only `diag/*` + `hand_move/*` telemetry (`hand_move/moves`, `hand_move/substep_share`, `hand_move/cap_hits`, `hand_move/undos`, `diag/p_hand_move`).

## 3. Evaluation, Diagnostics & Gate (`gate_hand_moves.py`)

- **Primary panel:** Exact-FP32 `--fast-amx` `V3_DEV` (3 × 1,000 = 3,000 games, `.VALID`, `ao_check=0`), paired against `ent100_200m` (`39.90%`), `arm_t_200m` (`39.77%`), `fork50m_200m` (`38.33%`), `entmv015` (`36.17%`), and `v3_noao200m` (`27.10%`). Milestones scored at 100M and 150M.
- **Hand-move diagnostics (reported in readout alongside win rate / blinds / Ante 5–8 boss rates):**
  - `hand_move/moves`, `hand_move/undos`, `hand_move/cap_hits`, `hand_move/substep_share`, `diag/p_hand_move`,
  - `hand_move/plays_after_move`, `hand_move/play_order_changed`, `hand_move/held_order_changed`, `hand_move/score_improved_plays`,
  - Best joker order share, joker moves/g, strict shop sales/1k, losing-blind extra steps.
- **Gates (`gate_hand_moves.py`):**
  - `G0`: all 3 `final.zip`, `.VALID`, zero unresolved `guard.STOPPED`, zero eval integrity errors.
  - `G1`: every copy `last5 (move_substep_share + hand_move_substep_share) < 0.25`, `move_cap_hits/g < 1.0`, `hand_move_cap_hits/g < 1.0`, AND `mean_lost_blind_extra_steps < 15.0`.
  - `G2`: 3/3 copies `eval joker_moves/g >= 1.0` (rolling `balatro/sells_per_game < 1.0` alarm in `guard.sh`, logged in `gate_hand_moves.json`).
  - `G3_new_record`: pooled `V3_DEV > 39.90%` AND every copy `>= 35.0%`.
- **Holdouts:** Both `V3_CONF_1` and `V3_CONF_2` remain strictly untouched until the owner reviews the morning readout.

## 4. Compute, Memory & Disk Budget

- **Parameter delta:** `+22,977` parameters (`+1.05%`) vs `ent100_200m` (`18,817` head + `4,160` trunk for `hand_pending (16,)`).
- **Live 3-copy benchmark on M5 Pro (exact production flags, Metal 4 NA, exact SiLU, `3 × 131,072` steps):**
  - Wall time `21 s` (`11,621 / 11,541 / 9,743` steps/s including startup; steady-state aggregate `~33,000` steps/s -> full `3 × 200M` projected `~2.3–2.6 h`), max RSS `1,219 MiB` (`1.19 GiB` / copy), initial `p_hand_move = 0.0008–0.0014`, `hand_move/substep_share = 0.0022–0.0037`.
- **Native extension SHA-256 (`_native.abi3.so`):** `e24633d4c6fcf18b2b9000e06dd268715090af31a641f7d4b818e650bdb8ee89`.
- **Extended overnight window (owner-approved 26 Dec 2026):** Training `--stop-at 08:15` local IST (`10:45 SGT`), `guard.sh` hard cutoff `11:00 SGT` (`08:30 IST`), AC power logged via `pmset -g batt`, free disk `~179 GiB` vs `~17 GB` expected checkpoint footprint (`guard.sh` `30 GiB` cap).
- **Job-copy isolation:** Built `_native.abi3.so` copied into `/Users/garfield007/personal_projects/balatro_rl/jobs/v3_hand_moves/run/native/python/balatro_native/_native.abi3.so`; `train_batch.sh`, `eval_batch.sh`, and `chain.sh` export `PYTHONPATH="$J/run/native/python"` and pre-flight verify that `balatro_native._native.__file__` resolves to that isolated path and accepts `joker_moves=True, hand_moves=True`.
