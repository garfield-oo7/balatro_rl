# Pre-registration: `v3_arm_t_tarot_steps` (Two-Step Tarot / Spectral Targeting on `ent100_200m`)

**Status:** **READY FOR FRESH ASTRA BLOCKER REVIEW & OWNER MERGE/LAUNCH APPROVAL (DO NOT LAUNCH YET).**
**Date:** 25 Dec 2026
**Driver:** Gemini 4 Neon (`gemini-4-neon-high`). **Pre-launch blocker reviewer:** GPT-6.3-Astra (`codex`, `gpt-6.3-astra`, `reasoningEffort: "high"`).
**Standing rules:** Zero scripts playing any part of Balatro; zero strategy terms in the reward; exact SiLU (`BALATRO_METAL_FAST_SILU=0 BALATRO_AMX_FAST_SILU=0`); `V3_CONF_1` (`1200000–1200999`) and `V3_CONF_2` (`1300000–1300999`) stay strictly untouched until owner review; all 3 zero-script safeguards active; zero file deletions without owner path-list sign-off.

## 1. Motivation & Hypothesis

Across four healthy `(128, 64)` SiLU joker-move experiments (`ent100_200m` `39.90%` V3_DEV / `38.10%` `V3_CONF_1`, `fork50m_200m` `38.33%` / `38.17%`, `ent100_300m` `38.10%`, `entmv015` `36.17%`), win rates clustered tightly in `36.2%–39.9%` with `73.8%–76.4%` of losses in Antes 6–8, and widening the network (`cap256`, Entry 89) regressed to `26.60%` (`FAIL`).

Meanwhile, every top `(128, 64)` recipe opens `< 0.1` Arcana/Spectral packs per game and sells most held targeting Tarots, because:
1. Targeting Tarots/Spectrals expand into 8–92 flat `(tarot, card_combo)` action-table entries per card in packs and hand play, diluting exploration and credit assignment across combinatorial slots.
2. Held consumables (`UseConsumable`) in hand play have no `shop_refs` row and are scored only by raw shifting table index (`action_net`).
3. Death always converts the leftmost card into the rightmost card, so without ordered targeting the agent cannot choose which card to convert when the target sits right of the source.

**Hypothesis (`arm T` — `--tarot-steps`):** Adding `--tarot-steps` (two-step Tarot/Spectral targeting for all 21 targeting consumables in packs and hand play, `shop_head` scoring for held `UseConsumable`, ordered Death with order restoration, undiscounted `gamma=1.0, lambda=1.0` and full exploration entropy on non-looping Tarot target sub-steps) as the **single controlled change** on top of the standing record recipe **`ent100_200m`** (`(128, 64)`, `--joker-moves --slot-act silu`) will unlock Arcana/Spectral deck-building and held-Tarot usage, improving Ante 6–8 scaling and pushing pooled `V3_DEV` win rate past `39.90%` while preserving healthy joker moves and shop selling across all 3 copies.

## 2. Recipe & Arms

- **Batch 0 (`arm_t_200m`, runs `v3_arm_t_s{1,2,3}`):** 3 fresh from-scratch copies (`s1`, `s2`, `s3`), 200M real committing steps each.
- **Exact flags (single controlled change from `ent100_200m`):**
  - `--policy v3 --obs-version v3 --reward v3 --native --discard-menu --shop-actions --actions 2304 --max-steps 1000 --shop-visit-cap 30`
  - `--timesteps 200000000 --n-envs 8 --n-steps 1024 --batch-size 2048 --n-epochs 5`
  - `--lr 0.0003 --lr-schedule linear --lr-final 3e-05 --schedule-steps 200000000`
  - `--ent-coef 0.030 --ent-schedule linear --ent-final 0.005 --ent-schedule-steps 100000000`
  - `--gamma 0.99 --gae-lambda 0.95 --norm-reward --seed-in-prefix`
  - `--joker-moves --slot-act silu --jm-substep-gamma 0.997 --jm-substep-lambda 0.95`
  - **`--tarot-steps`** (the ONLY change vs `ent100_200m`!)
  - `--keep-ckpt 2 --keep-ckpt-at 100000000 150000000`
- **Acceleration stack (verified against canonical CPU PyTorch across all 42 parameter slices):**
  - `BALATRO_MPS_HYBRID=1 BALATRO_AMX_ACTOR=1 BALATRO_METAL_TRAIN=1 BALATRO_PINGPONG=1 BALATRO_AMX_THREADS=2 BALATRO_GPU_FLOCK=1 BALATRO_METAL_NA=1 BALATRO_METAL_FAST_TANH=1 BALATRO_AMX_FAST_TANH=1 BALATRO_METAL_FAST_SILU=0 BALATRO_AMX_FAST_SILU=0`
- **All 3 zero-script safeguards active:** rolling `balatro/sells_per_game` + `< 1.0` alarm in `guard.sh`, required `< 15.0` losing-blind extra-step ceiling in `gate_tarot.py`, read-only `diag/*` per-phase probes (including `diag/h_tarot`).

## 3. Evaluation, Diagnostics & Gate (`gate_tarot.py`)

- **Primary panel:** Exact-FP32 `--fast-amx` `V3_DEV` (3 × 1,000 = 3,000 games, `.VALID`, `ao_check=0`), paired against `ent100_200m` (`39.90%`), `fork50m_200m` (`38.33%`), `entmv015` (`36.17%`), and `v3_noao200m` (`27.10%`). Milestones scored at 100M and 150M.
- **Arm-T-specific diagnostics (reported in readout alongside win rate / blinds / Ante 5–8 boss rates):**
  - Arcana & Spectral packs opened per game (`packs["arcana"]`, `packs["spectral"]`),
  - Targeting Tarot/Spectral uses per game (`tarot/uses`, `tarot/pack_uses`, `tarot/held_uses`, `tarot/death_uses`, `tarot/death_reorders`),
  - Held targeting Tarots used vs sold,
  - Tarot sub-step share vs Joker-move sub-step share,
  - Best joker order share, moves/g, strict shop sales/1k, losing-blind extra steps.
- **Gates (`gate_tarot.py`):**
  - `G0`: all 3 `final.zip`, `.VALID`, zero `guard.STOPPED`, zero eval integrity errors.
  - `G1`: every copy `last5 move_substep_share < 0.25`, `cap_hits/g < 1.0`, AND `mean_lost_blind_extra_steps < 15.0`.
  - `G2`: 3/3 copies `eval moves/g >= 1.0` (rolling `balatro/sells_per_game < 1.0` alarm in `guard.sh`, logged in `gate_tarot.json`).
  - `G3_new_record`: pooled `V3_DEV > 39.90%` AND every copy `>= 35.0%`.
- **Follow-up (only after owner readout review):** If `G3` passes, score `s1–s3` on `V3_CONF_1` (`1200000–1200999`) for unseen holdout confirmation (or expand to 6 seeds for `V3_CONF_2` promotion). Both `V3_CONF_1` and `V3_CONF_2` remain untouched until owner sign-off.

## 4. Compute, Memory & Disk Budget (Measured on M5 Pro, 3-Copy Production Concurrency)

- **Parameter delta:** `+2,080` parameters (`+0.095%`) vs `ent100_200m` (`+8 × 128 × 2` trunk Lin1 weights + `+8 × 2 × 2` trunk LayerNorm weight/bias for `tarot_pending (8,)`).
- **Live 3-copy paired benchmark on M5 Pro** (exact production flags + Metal 4 NA + exact SiLU, `n_envs=8, n_steps=1024, batch_size=2048, n_epochs=5, torch_threads=2, native_threads=3`, 65,536 steps/copy):
  - Baseline `ent100_200m` (`--tarot-steps` off): `11,786` steady steps/s/copy (`35,357` combined), peak RSS `2,489 MB` max/copy (`~6.8 GB` total across 3 copies), `final.zip = 27.56 MB`.
  - **`arm T` (`--tarot-steps` on):** `10,688` steady steps/s/copy (`32,064` combined; wall `8.9s` vs `10.5s`), peak RSS `2,628 MB` max/copy (`~6.7 GB` total across 3 copies, `< 30%` of 24 GB RAM), `final.zip = 27.58 MB` (`+0.02 MB`), early `tarot/tarot_substep_share = 0.0066–0.0109`.
- **Projected 3 × 200M wall time & disk:** ~5.0–5.6 hours wall time on AC power + ~15 min `V3_DEV` eval (fits cleanly inside one 23:00–08:00 SGT 9-hour overnight window; enforced in `chain.sh`/`train_batch.sh`/`eval_batch.sh`/`guard.sh` with a clean resumable `--stop-at` boundary at `07:45 SGT`); ~16.6 GB total checkpoints across 3 copies with `--keep-ckpt 2` (~200 × 27.7 MB/copy), comfortably under `guard.sh`'s `30 GiB` disk cap.
- **Job-copy isolation:** After merge, copy the built arm T `_native.abi3.so` into `jobs/v3_arm_t_tarot/run/native/python/balatro_native/_native.abi3.so`; `train_batch.sh`, `eval_batch.sh`, and `chain.sh` export `PYTHONPATH="$J/run/native/python"` and pre-flight verify that `_native` loads from that isolated path with both `joker_moves=True` and `tarot_steps=True`.
