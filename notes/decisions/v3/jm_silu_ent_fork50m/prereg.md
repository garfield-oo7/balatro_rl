# Pre-registration: `v3_jm_silu_ent_fork50m` (Option B — Paired 50M Fork)

**Date:** 23 Dec 2026
**Owner approval:** Approved for immediate daytime build, smoke, and AC-power launch (23 Dec 2026, ~13:52 SGT).
**Driver:** Gemini 4 Neon (`gemini-4-neon-high`). **Pre-launch blocker reviewer:** GPT-6.3-Astra (`codex`, `gpt-6.3-astra`, `reasoningEffort: "high"`).
**Standing rules:** Zero scripts playing any part of Balatro; zero strategy terms in the reward; no Rust rebuild (`_native.abi3.so` sha256 `8226a97318d286a024665cc50135fa668bc85715e07e1328cc5c6684c97a0d51`, wheel `7feed160`, jackdaw `8eb474ef`); exact SiLU (`BALATRO_METAL_FAST_SILU=0 BALATRO_AMX_FAST_SILU=0`); `H_eff = (1 - p_M) * H_real` active.

## 1. Motivation & Hypothesis

In `v3_jm_silu_ent_floor` (Entry 86, `0.020 -> 0.005` over 200M), starting `ent_coef` at `0.020` caused 2 of 3 copies (`s2`, `s3`) to stop selling jokers early; `s3` never recovered (1 shop sale in 1,000 games, 12.8% V3_DEV). Meanwhile, `v3_jm_silu_ent100` (Entry 85, `0.030 -> 0.005` over 100M, then flat `0.005` to 200M) had 3/3 healthy sellers at 50M and set the current pooled V3_DEV record (**39.90%**: `s1` 41.5%, `s2` 36.9%, `s3` 41.3%), but its entropy dropped to `0.16–0.44` by 150M.

**Primary question (Option B, Opus #1):** Starting from the **exact 50M checkpoints** of `v3_jm_silu_ent100` (where all three copies are already selling jokers normally and `ent_coef = 0.0175`), does decaying `ent_coef` gently over the remaining 150M steps (`0.0175 -> 0.005` from 50M to 200M) beat keeping `ent_coef` on the fast 100M decay (`0.0175 -> 0.005` by 100M, then flat `0.005` to 200M)?

**Why a paired fork isolates the question cleanly:**
- **0–50M is identical:** Every copy inherits the exact weights, Adam optimizer state, VecNormalize return statistics, in-flight deals, RNG state, and LR schedule (`3e-4 -> 3e-5` over 200M) of its `ent100_200m` twin at 50M.
- **Only the 50M–200M entropy schedule changes:** `0:0.030,50000000:0.0175,200000000:0.005` (continuous at 50M, zero jump in `ent_coef` or `lr`).
- **Paired twin comparison:** Each forked copy (`s1`, `s2`, `s3`) is paired directly against its own finished `ent100_200m` twin on the same 1,000 V3_DEV deals (`1100000–1100999`), eliminating early-training seed lottery variance and saving 25% compute (~1 h 40 m wall time vs ~2 h 15 m).

## 2. Exact Parent 50M Checkpoints (Copied with sha256 into `parent_50m/`)

Source directory: `/Users/garfield007/personal_projects/balatro_rl/jobs/v3_jm_silu_ent100/run/runs/jackdaw_1.3.0/`

| Seed | Parent run | Exact 50M checkpoint | `.zip` sha256 | `.resume.pkl` sha256 | `manifest.json` sha256 | `artifacts.jsonl` sha256 |
|---|---|---|---|---|---|---|
| `s1` | `v3_ent100_jm200_s1` | `ckpt/ppo_50001746_steps.zip` | `5dce7794ccd286ae0c01122c10096685d207b2fe0bf2f730c09edce6b750c0da` | `2292aae1246861b4f9b155057cdcd4534c10a27911960f1894495b44b57c1377` | `35cf1d099ee08148ece390c72cf25b5dae60b141d3152df006d4ce55389a69bd` | `f1bb720317f18b79dbfbaaa6f6183ebc2a3595375a82a549dc73b984cfb830d5` |
| `s2` | `v3_ent100_jm200_s2` | `ckpt/ppo_50007592_steps.zip` | `18be64d42856fe97176d5edba4f51a40590e5b2a4fda104ea9689549b7c59f6d` | `3408f63f5fc6d4ef67ec1aca08c9433d982f094f453870873149b6da3e00b4c5` | `14d4994a29d09bee0e124ad5700ce30bf362f32151aa2e0b978374c874de1999` | `2c5b69022203891c59073eb11a175442a9b049b64bb38aff72c7f3b746b04f16` |
| `s3` | `v3_ent100_jm200_s3` | `ckpt/ppo_50001470_steps.zip` | `516521599a55d47f24b822adb186a739ac81db832f6d59be8f63f3d22d0d7747` | `cd0a1513d845d7aa878a09c22de92698de551932fffcae588a72844d9d4c94d0` | `426cfd8643715cc81a6eba97465e51b4a4b807a6431441bca59e4d6b6577648d43` | `a901bf2ea6ac70121171f2403d31563bf4e43404a270cd083017a11ead200609` |

*(Note: `v3_ent100_jm200_s3/ckpt/` also contains a 5M checkpoint `ppo_5000550_steps.zip`; launchers bind the exact 8-digit 50M filenames above, never wildcards.)*

## 3. Recipe & Three Zero-Script Safeguards

- **Batch:** `jm_silu_200m_fork50m` (`v3_fork50m_jm200_s{1,2,3}`), 3 copies running in parallel on Apple M5 Pro (`Mac17,9`, 15 cores, 24 GB).
- **Steps:** `50M -> 200M` (`--timesteps 200000000`, ~150M steps/copy, ~1 h 40 m wall time at ~25k steps/s per copy).
- **Schedules:**
  - LR: `--lr 0.0003 --lr-schedule linear --lr-final 3e-05 --schedule-steps 200000000` (exact continuity at 50M: `lr = 2.325e-4`).
  - Entropy: `--ent-coef 0.030 --ent-schedule piecewise --ent-knots 0:0.030,50000000:0.0175,200000000:0.005` (`0.0175` at 50M, `0.01333` at 100M, `0.00917` at 150M, `0.005` at 200M).
- **Milestones retained:** `--keep-ckpt 2 --keep-ckpt-at 100000000 150000000` (exact-FP32 V3_DEV scored at 100M, 150M, and 200M `final.zip`).
- **Three zero-script safeguards (from Astra + Opus 5.6 Entry 86 reviews):**
  1. **Direct selling monitor (`balatro/sells_per_game` + `guard.sh` alarm):** Rolling 200-episode exact `SellJoker` count per game logged every dump; `guard.sh` logs a loud `ALARM` if any copy drops below `1.0` sells/game (provisional threshold from Entry 86; monitoring only — does not stop the run or alter play).
  2. **Required losing-blind extra-step ceiling in `gate_fork50m.py`:** Recomputes mean extra non-play/non-discard steps per lost blind (`(end_step - entry_step) - hands_played - discards_used`) directly from `results.json.gz` and requires `< 15.0` on every copy alongside `cap_hits/g < 1.0` and `last5 substep_share < 0.25`. (Also records `active_moves` `>= 1.0`.)
  3. **Per-phase committing-action diagnostics (`v3_train.phase_diagnostics`):** Read-only `torch.no_grad()` probe every `log_interval` rollouts logging `diag/h_{shop,pack,hand,blind}`, `diag/p_move_{shop,hand}`, and `diag/p_sell_full_shop` without touching RNG, weights, or Metal/AMX kernels.

## 4. Evaluation, Gate & Follow-Up Criteria

- **Primary metric:** Exact-FP32 `--fast-amx` V3_DEV (`1100000–1100999`, 1,000 deals/copy, 3,000 games pooled), verified with `ao_check.py`, `panel_valid.py`, `finalize_panel.py`, and `.VALID`.
- **Gate (`gate_fork50m.py`):**
  - `G0`: all 3 `final.zip` exist, `.VALID` present, zero `guard.STOPPED`.
  - `G1`: every copy has `train_last5_substep_share < 0.25`, `eval cap_hits/g < 1.0`, AND `mean_lost_blind_extra_steps < 15.0` (required losing-blind stalling ceiling).
  - `G2`: 3/3 copies have `eval moves/g >= 1.0`.
  - `G3_beat_ent100`: pooled V3_DEV win rate `> 39.90%` (`ent100_200m` baseline) AND every copy `>= 30.0%`.
- **Decision rule after readout (owner decides next step):**
  - **Strong win (pooled >= 42.0% or >= 2/3 twins clearly ahead, G0–G2 pass):** Proceed to clean from-scratch confirmation on fresh seeds (plus `V3_CONF_1` holdout check), or test 300M extension.
  - **Neutral (~39–41%, no clear twin separation):** Late entropy shape is not the primary lever; pivot to **structural next step** (decoupling the `MoveJoker` entropy tax from `ent_coef`, or `ent_coef` 0.030 -> 0.010 over 100M, or network/arch levers).
  - **Regression (< 38.5%) or losing-blind stalling returns:** Report root cause from `diag/*` logs and do not extend.

## 5. Compute & Disk Budget

- **Wall time:** ~100 min training (3 × 150M parallel on M5 Pro) + ~8 min final V3_DEV eval + ~16 min milestone evals (100M, 150M).
- **Disk estimate:** ~87 MB `parent_50m/` + ~12–14 GB checkpoints (`--keep-ckpt 2` retains 1/M steps = ~150 ckpts/copy × 28 MB ≈ 12.6 GB) + ~200 MB eval panels. Guard disk cap: `24 GB` (`25165824 KB`).
- **Guard hard stops:** RSS > 8 GB (or > 6.5 GB across 2 heartbeats), swap growth across 3 heartbeats, free memory < 15%, disk > 24 GB, non-finite metric, nonzero `ref_overflow`/`subsampled`, stall across 2 heartbeats, or `substep_share > 0.50` across 3 checks.
