# Pre-registration: `v3_jm_silu_ent_move` (Option A1 — Decoupled MoveJoker Entropy Tax)

**Status:** **READY FOR LATER LAUNCH (DO NOT LAUNCH YET — awaits owner night/daytime launch approval).**
**Date:** 23 Dec 2026
**Driver:** Gemini 4 Neon (`gemini-4-neon-high`). **Pre-launch blocker reviewer:** GPT-6.3-Astra (`codex`, `gpt-6.3-astra`, `reasoningEffort: "high"`).
**Standing rules:** Zero scripts playing any part of Balatro; zero strategy terms in the reward; no Rust rebuild (`_native.abi3.so` sha256 `8226a973...`, wheel `7feed160`, jackdaw `8eb474ef`); exact SiLU (`BALATRO_METAL_FAST_SILU=0 BALATRO_AMX_FAST_SILU=0`); all 3 zero-script safeguards active.

## 1. Motivation & Hypothesis

Across three completed 200M–300M SiLU joker-move experiments (`ent100_200m` 39.90% V3_DEV / 38.10% `V3_CONF_1`, `fork50m_200m` 38.33% V3_DEV / 38.17% `V3_CONF_1`, `ent100_300m` 38.10% V3_DEV), all 9 healthy copies cluster tightly at **38.1%–39.9%**, while `ent_floor_200m` (`0.020` start) showed that lowering `ent_coef` early risks `SellJoker` collapse and lowering `ent_coef` late weakens the brake on losing-blind move stalling.

The root structural tension is that **one scalar `ent_coef` currently plays two conflicting roles**:
1. **Real-action exploration (`ent_coef * H_real`):** Must start high (`0.030`) so shop selling and pack opening stay alive, then cool gently over 200M so the policy can explore early and polish late.
2. **`MoveJoker` entropy tax (`-jm_ent_move * p_M * H_real`):** At `0.030` early, the tax is so harsh that 2/3 copies get move-starved under a 200M decay (`jm_silu_200m`); at `0.005` late, the tax becomes so weak that a struggling copy can stall inside lost blinds (`ent_floor s3`).

**Hypothesis (Option A1):** Decoupling the `MoveJoker` entropy tax with **`--jm-ent-move 0.015`** (held constant) while decaying main `--ent-coef` smoothly from **`0.030 -> 0.005` over 200M** (`--schedule-steps 200000000`, matching `jm_silu_200m s1`'s 46.3% curve!) lets:
- **Early (0–50M):** `ent_coef = 0.030` protect `SellJoker` (3/3 healthy sellers), while the lighter `jm_ent_move = 0.015` (0.5× early tax) unlocks `MoveJoker` cleanly across 3/3 copies without starving `s2`/`s3`.
- **Late (150–200M):** `ent_coef` cools cleanly to `0.005`, while `jm_ent_move = 0.015` (3× late brake) suppresses losing-blind move stalling.

## 2. Recipe & Arms

- **Batch 0 (`jm_silu_200m_entmv015`):** 3 fresh from-scratch copies (`s1`, `s2`, `s3`), 200M real steps each.
- **Exact flags (single structural change from `jm_silu_200m`):**
  - `--policy v3 --obs-version v3 --reward v3 --native --discard-menu --shop-actions --actions 2304 --max-steps 1000 --shop-visit-cap 30`
  - `--timesteps 200000000 --n-envs 8 --n-steps 1024 --batch-size 2048 --n-epochs 5`
  - `--lr 0.0003 --lr-schedule linear --lr-final 3e-05 --schedule-steps 200000000`
  - `--ent-coef 0.030 --ent-schedule linear --ent-final 0.005 --ent-schedule-steps 200000000`
  - **`--jm-ent-move 0.015`** (the ONLY change vs `jm_silu_200m`!)
  - `--gamma 0.99 --gae-lambda 0.95 --norm-reward --seed-in-prefix`
  - `--joker-moves --slot-act silu --jm-substep-gamma 0.997 --jm-substep-lambda 0.95`
  - `--keep-ckpt 2 --keep-ckpt-at 100000000 150000000`
- **All 3 zero-script safeguards active:** rolling `balatro/sells_per_game` + `< 1.0` alarm in `guard.sh`, required `< 15.0` losing-blind extra-step ceiling in `gate_ent_move.py`, read-only `diag/*` per-phase probes.

## 3. Evaluation & Gate (`gate_ent_move.py`)

- **Primary panel:** Exact-FP32 `--fast-amx` `V3_DEV` (3 × 1,000 = 3,000 games, `.VALID`, `ao_check=0`), paired against `ent100_200m` (`39.90%`) and `jm_silu_200m` (`35.93%`). Milestones scored at 100M and 150M.
- **Gates:**
  - `G0`: all 3 `final.zip`, `.VALID`, zero `guard.STOPPED`.
  - `G1`: every copy `last5 substep_share < 0.25`, `cap_hits/g < 1.0`, AND `mean_lost_blind_extra_steps < 15.0`.
  - `G2`: 3/3 copies `eval moves/g >= 1.0` (confirms `--jm-ent-move 0.015` eliminated the 2/3 move starvation of `jm_silu_200m`!).
  - `G3_new_record`: pooled `V3_DEV > 39.90%` AND every copy `>= 35.0%`.
- **Follow-up (only after owner readout review):** If `G3` passes (especially `>= 42%`), confirm on fresh seeds (`s4–s6`) and score `V3_CONF_1` (keeping `V3_CONF_2` strictly untouched for the 6-copy headline promotion).

## 4. Compute & Disk Budget

- **Wall time:** ~2 h 15 m overnight (~75k steps/s combined on M5 Pro) + ~8 min V3_DEV eval + ~15 min milestone evals.
- **Disk estimate:** ~17 GB (`--keep-ckpt 2` retains 1/M steps = ~200 ckpts/copy). Guard disk cap: `32 GB`.
