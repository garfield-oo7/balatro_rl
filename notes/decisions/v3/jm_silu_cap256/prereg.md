# Pre-registration: `v3_jm_silu_cap256` (Network Capacity Scaling — Trunk 256 / Row Heads 128)

**Status:** **OWNER-APPROVED FOR IMMEDIATE LAUNCH AFTER BUILD + ASTRA BLOCKER REVIEW (25 Dec 2026).**
**Date:** 25 Dec 2026
**Driver:** Gemini 4 Neon (`gemini-4-neon-high`). **Pre-launch blocker reviewer:** GPT-6.3-Astra (`codex`, `gpt-6.3-astra`, `reasoningEffort: "high"`).
**Standing rules:** Zero scripts playing any part of Balatro; zero strategy terms in the reward; no Rust rebuild (`_native.abi3.so` sha256 `8226a973...`, wheel `7feed160`, jackdaw `8eb474ef`); exact SiLU (`BALATRO_METAL_FAST_SILU=0 BALATRO_AMX_FAST_SILU=0`); `V3_CONF_2` (`1300000–1300999`) stays strictly untouched until owner review; all 3 zero-script safeguards active.

## 1. Motivation & Hypothesis

Four consecutive 200M–300M SiLU joker-move experiments using the `[128, 128]` trunk and `64`-wide row heads have clustered in the **36.2%–39.9% `V3_DEV`** band (`ent100_200m` 39.90% V3_DEV / 38.10% `V3_CONF_1`, `fork50m_200m` 38.33% / 38.17%, `ent100_300m` 38.10%, `v3_jm_silu_ent_move` 36.17%). Across all four recipes, roughly 74%–76% of all losses happen in **Antes 6–8**, where the agent must jointly track multi-joker synergies, hand composition, economy, and joker ordering.

All earlier v3 runs kept the original compact network (`[128, 128]` actor/critic trunks, `64`-wide `slot_head`, `shop_head`, `move_head`, and critic `vf_shop_row`; ~2.12M total parameters). No experiment has tested whether widening the network breaks through the ~39.9% `V3_DEV` / ~38.2% `V3_CONF_1` plateau.

**Hypothesis (Capacity Scaling — Option 2):** Keeping the exact standing record recipe (`ent100_200m`: linear entropy decay `0.030 -> 0.005` over 100M steps, LR `3e-4 -> 3e-5` over 200M, `--joker-moves --slot-act silu --jm-substep-gamma 0.997 --jm-substep-lambda 0.95`) and making a **single controlled architectural change** — widening BOTH the actor/critic trunks (`[128, 128] -> [256, 256]`) AND all four row heads (`slot_head`, `shop_head`, `move_head`, `vf_shop_row`: `64 -> 128`; **4,487,941 total parameters**, ~2.12× baseline) — will give the policy and value network enough representational capacity to improve Ante 6–8 play and push pooled `V3_DEV` past `ent100_200m` (`39.90%`) while keeping all 3 copies healthy and active.

## 2. Recipe & Arms

- **Batch 0 (`jm_silu_200m_cap256`):** 3 fresh from-scratch copies (`s1`, `s2`, `s3`), 200M real steps each.
- **Exact flags (single architectural change from `ent100_200m`):**
  - `--policy v3 --obs-version v3 --reward v3 --native --discard-menu --shop-actions --actions 2304 --max-steps 1000 --shop-visit-cap 30`
  - `--timesteps 200000000 --n-envs 8 --n-steps 1024 --batch-size 2048 --n-epochs 5`
  - `--lr 0.0003 --lr-schedule linear --lr-final 3e-05 --schedule-steps 200000000`
  - `--ent-coef 0.030 --ent-schedule linear --ent-final 0.005 --ent-schedule-steps 100000000`
  - `--gamma 0.99 --gae-lambda 0.95 --norm-reward --seed-in-prefix`
  - `--joker-moves --slot-act silu --jm-substep-gamma 0.997 --jm-substep-lambda 0.95`
  - **`--trunk-width 256 --head-width 128`** (the ONLY change vs `ent100_200m`!)
  - `--keep-ckpt 2 --keep-ckpt-at 100000000 150000000`
- **Acceleration stack (verified against canonical CPU PyTorch across all 42 parameter slices):**
  - `BALATRO_MPS_HYBRID=1 BALATRO_AMX_ACTOR=1 BALATRO_METAL_TRAIN=1 BALATRO_PINGPONG=1 BALATRO_AMX_THREADS=2 BALATRO_GPU_FLOCK=1 BALATRO_METAL_NA=1 BALATRO_METAL_FAST_TANH=1 BALATRO_AMX_FAST_TANH=1 BALATRO_METAL_FAST_SILU=0 BALATRO_AMX_FAST_SILU=0`
- **All 3 zero-script safeguards active:** rolling `balatro/sells_per_game` + `< 1.0` alarm in `guard.sh`, required `< 15.0` losing-blind extra-step ceiling in `gate_cap256.py`, read-only `diag/*` per-phase probes.

## 3. Evaluation & Gate (`gate_cap256.py`)

- **Primary panel:** Exact-FP32 `--fast-amx` `V3_DEV` (3 × 1,000 = 3,000 games, `.VALID`, `ao_check=0`), paired against `ent100_200m` (`39.90%`), `fork50m_200m` (`38.33%`), `v3_jm_silu_ent_move` (`36.17%`), `jm_silu_200m` (`35.93%`), and `v3_noao200m` (`27.10%`). Milestones scored at 100M and 150M.
- **Gates:**
  - `G0`: all 3 `final.zip`, `.VALID`, zero `guard.STOPPED`.
  - `G1`: every copy `last5 substep_share < 0.25`, `cap_hits/g < 1.0`, AND `mean_lost_blind_extra_steps < 15.0`.
  - `G2`: 3/3 copies `eval moves/g >= 1.0`.
  - `G3_new_record`: pooled `V3_DEV > 39.90%` AND every copy `>= 35.0%`.
- **Follow-up (only after owner readout review):** If `G3` passes, score `s1–s3` on `V3_CONF_1` (`1200000–1200999`) for unseen confirmation; `V3_CONF_2` (`1300000–1300999`) stays untouched until owner sign-off.

## 4. Measured Compute, Memory, & Disk Budget (M5 Pro 3-Copy Live Benchmark)

Measured on M5 Pro (`Mac17,9`, 15 cores, 24 GB RAM) running 3 concurrent `(256, 128)` copies × 245,760 steps under the exact production Metal NA stack:
- **Throughput:** ~11.2k–11.8k steps/s per copy (**~34.3k steps/s combined**) -> **~4.85 hours (~291 min)** for 3 × 200M + ~15–20 min for `V3_DEV` and milestone evals.
- **Peak RSS:** **1,513 MB (~1.48 GB) per copy** (well within `guard.sh` 6.5 GB / 8 GB ceilings).
- **Checkpoint size & disk:** **53.99 MB** per checkpoint -> **~33.6 GB** across 3 × 200M with `--keep-ckpt 2` (~200 1M ckpts/copy + finals + logs). Free disk at staging: **~95 GiB** (~61 GiB spare). Guard disk cap: **50 GiB** (`52428800` KB).
