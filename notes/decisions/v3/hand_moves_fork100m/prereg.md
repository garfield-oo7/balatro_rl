# Pre-registration: `v3_hand_moves_fork100m` (Option H1 — Warm-Start Active `MoveCard` from `ent100_200m` `100M`)

**Status:** **OWNER APPROVED FOR OVERNIGHT LAUNCH (`27 Dec 2026`, `23:00–08:00 SGT`) PENDING FRESH GPT-6.3-ASTRA BLOCKER REVIEW.**
**Date:** 27 Dec 2026
**Driver:** Gemini 4 Neon (`gemini-4-neon-high`). **Pre-launch blocker & post-run raw-artifact reviewer:** GPT-6.3-Astra (`codex`, `gpt-6.3-astra`, `reasoningEffort: "high"`).
**Standing rules:** Zero scripts playing any part of Balatro; zero strategy terms in reward; exact SiLU (`BALATRO_METAL_FAST_SILU=0 BALATRO_AMX_FAST_SILU=0`); Metal 4 NA (`BALATRO_METAL_NA=1`); `V3_CONF_1` (`1200000–1200999`) and `V3_CONF_2` (`1300000–1300999`) strictly untouched until owner review; all 3 zero-script safeguards active; zero file deletions without owner path-list approval.

---

## 1. Motivation & Hypothesis

In Entry 91 (`v3_hand_moves`), from-scratch `--hand-moves` passed all health gates (`36.57%` `V3_DEV`, `PASS_HEALTHY`) but had `0` score-improved plays across `9,000` eval games (`67/68` moves at `200M` in `PackOpening`; `diag/p_hand_move = 1e-29` in `SelectingHand`). Diagnostic inspection of `ent100_200m`'s `100M` checkpoints revealed why (`design.md`): unbounded `slot_head(SiLU)` adds a `+26` to `+242` state-dependent offset to `SelectingHand` logits while `shop_head(Tanh)` sits around `-23` to `+25` in `PackOpening`, causing unanchored `hmove_out = 0.0` to underflow to `1e-14..1e-40` in `SelectingHand` while spamming `MoveCard` in `PackOpening`.

**Hypothesis (Option H1 + `--hmove-anchor`):** Warm-starting from `ent100_200m`'s **3 × `100M` checkpoints** (`25.43%` `V3_DEV`, `ent_coef = 0.005`, `joker_moves` active `3/3`, `VecNormalize` `ret_rms` preserved) with surgical trunk expansion (`hand_pending` zero-weighted in `Linear1`), fresh non-overlapping deals (`--deal-seed 101/102/103`), and phase-invariant relative `MoveCard` entry anchoring (`--hmove-anchor`, `hmove_out.bias = -4.0` -> `p_hand_move ≈ 1.8%` across both `SelectingHand` and `PackOpening`) will activate `MoveCard` on scoring hands without stalling and push pooled `V3_DEV` win rate past `ent100_200m`'s `39.90%` standing record.

---

## 2. Exact Pinned Parent `100M` Checkpoints (Copied with SHA-256 into `parents/`, Never Mutating `archive/`)

| Copy | Parent run | Checkpoint | `.zip` SHA-256 | `.resume.pkl` SHA-256 | Parent `ret_rms` `(mean, var, count)` | Fresh Deal Seed |
|---|---|---|---|---|---|---|
| `s1` | `v3_ent100_jm200_s1` | `ppo_100006617_steps.zip` | `5cb8c7ca24f43250899ba43b0b7bf3a0df8d62f6a8f225e43e13c85cc0da8293` | `31ddf56a973a75db4910a56f1c9a3b374651ea98ae21c87726405a9e74adfc42` | `(8.2148, 19.1921, 104,202,240)` | `101` (`TRAIN101x`) |
| `s2` | `v3_ent100_jm200_s2` | `ppo_100004578_steps.zip` | `a844137510e79b72dd360b95f5eab42c631401fabbc2f502a24d42269b9d2ff3` | `9c6b13e721005faabfbbafe4bdbc55c8c703f0485c85c8349b0b7010ab0c7a07` | `(8.2260, 19.2525, 105,127,936)` | `102` (`TRAIN102x`) |
| `s3` | `v3_ent100_jm200_s3` | `ppo_100006787_steps.zip` | `60f806af1cb4e1f63faddb1443fcab042e0906cc032ec33d626e355f9f3063a9` | `07bbc49f120263f5f956e1113521c058fd3972aec0a48cb654138afc47f00fb5` | `(8.3043, 19.6760, 106,455,040)` | `103` (`TRAIN103x`) |

---

## 3. Exact Recipe & Hyperparameters

- **Batch:** `hm_fork100m` (`v3_hm_fork100m_s{1,2,3}`), 3 parallel copies on M5 Pro (`15` cores, `24 GB`).
- **Steps:** `--timesteps 100000000` (`100M` additional real steps = `100M -> 200M` cumulative). Milestone kept at `--keep-ckpt-at 50000000` (`150M` cumulative) + `final.zip` at `100M` (`200M` cumulative).
- **Schedules (exact second half of `ent100_200m`):**
  - `--lr 0.000165 --lr-schedule linear --lr-final 3e-05 --schedule-steps 100000000`
  - `--ent-coef 0.005 --ent-schedule constant`
- **Architecture & move flags:**
  - `--policy v3 --obs-version v3 --reward v3 --native --discard-menu --shop-actions --actions 2304 --max-steps 1000 --shop-visit-cap 30`
  - `--n-envs 8 --n-steps 1024 --batch-size 2048 --n-epochs 5 --gamma 0.99 --gae-lambda 0.95 --norm-reward --seed-in-prefix --deal-seed 10{1,2,3}`
  - `--joker-moves --hand-moves --hmove-anchor --slot-act silu --jm-substep-gamma 0.997 --jm-substep-lambda 0.95`
  - `--init-from $J/parents/v3_ent100_jm200_s{K}/ppo_10000*_steps.zip` (omitted on `--resume`, which uses `--resume <latest_ckpt>`)
- **Acceleration stack:** `BALATRO_MPS_HYBRID=1 BALATRO_AMX_ACTOR=1 BALATRO_METAL_TRAIN=1 BALATRO_PINGPONG=1 BALATRO_AMX_THREADS=2 BALATRO_GPU_FLOCK=1 BALATRO_METAL_NA=1 BALATRO_METAL_FAST_TANH=1 BALATRO_AMX_FAST_TANH=1 BALATRO_METAL_FAST_SILU=0 BALATRO_AMX_FAST_SILU=0`.
- **Compute window:** Strictly standard `23:00–08:00 SGT` (`--stop-at 07:45 SGT` = `05:15 IST`; `guard.sh` and `eval_batch.sh` hard cutoff `08:00 SGT` = `05:30 IST`). AC power logged via `pmset -g batt` on every launch.

---

## 4. Evaluation, Diagnostics & Gate (`gate_hm_fork100m.py`)

- **Primary panel:** Exact-FP32 `--fast-amx` `V3_DEV` (`1100000–1100999`, `3 × 1,000 = 3,000` games) scored at `final.zip` (`200M` cum.) AND `50M` milestone (`150M` cum.), paired against `ent100_200m` (`39.90%`), `arm_t_200m` (`39.77%`), `fork50m_200m` (`38.33%`), and `v3_hand_moves` (`36.57%`).
- **Holdouts:** `V3_CONF_1` and `V3_CONF_2` remain strictly untouched.
- **Gates (`gate_hm_fork100m.py`):**
  - `G0_complete_valid`: all 3 `final.zip`, `.VALID` present, zero unresolved `guard.STOPPED`, `ao_check=0`, `panel_valid=0`.
  - `G1_no_fidget_and_lost_blind_ceiling`: every copy has `>= 5` latest paired training log blocks with `last5 (move/substep_share + hand_move/substep_share) < 0.25`, eval `joker_cap_hits/g < 1.0`, eval `hand_cap_hits/g < 1.0`, AND `mean_lost_blind_extra_steps < 15.0`.
  - `G2_active_moves_3of3`: `3/3` copies have `eval joker_moves/g >= 1.0` (rolling `balatro/sells_per_game < 1.0` alarm past `5M` steps in `guard.sh`).
  - `G3_new_record`: pooled `V3_DEV > 39.90%` AND every copy `>= 35.0%`.
  - Descriptive `MoveCard` activation telemetry recorded in `gate_hm_fork100m.json` and readout: `hand_moves/g`, `plays_after_move/g`, `play_order_changed/g`, `held_order_changed/g`, `score_improved_plays/g`, `diag/p_hand_move`, and `active_hand_moves_copies`.

---

## 5. Compute & Disk Budget

- **Wall time:** `~70–80 min` training (`3 × 100M` parallel on M5 Pro) + `~2.5 min` `V3_DEV` eval (`200M` + `150M` milestones = `6,000` games).
- **Disk estimate:** `~90 MB` `parents/` + `~9 GB` checkpoints (`--keep-ckpt 2`, ~100 ckpts/copy × 29 MB) + `~150 MB` eval panels (`~10 GB` total vs `24 GiB` `guard.sh` cap; `~127 GiB` free on disk).
- **Isolated native extension:** Fresh `HEAD` build `_native.abi3.so` copied into `$J/run/native/python/balatro_native/_native.abi3.so` and verified in pre-flight of `train_batch.sh`, `eval_batch.sh`, and `chain.sh`.
