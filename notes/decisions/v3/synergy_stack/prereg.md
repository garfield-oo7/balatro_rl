# Pre-registration: `v3_synergy_stack` (Option S2 — 3-Way Pure-RL Synergy Stack + Dual Relative Move Anchoring)

**Status:** **OWNER APPROVED & CLAUDE OPUS 5.6 PRE-LAUNCH REVIEW APPROVED (`notes/decisions/advisor/v3_synergy_stack_opus_review.md`) — READY FOR EXTENDED WINDOW (`27 Dec 2026`, through `11:30 AM SGT` / `09:00 IST`).**
**Date:** 27 Dec 2026
**Driver:** Gemini 4 Neon (`gemini-4-neon-high`).
**Pre-launch blocker & post-run raw-artifact reviewer:** Claude Opus 5.6 (`claudeAgent`, `claude-opus-5-6`, `effort: "high"`, strictly read-only).
**Standing rules:** Zero scripts playing any part of Balatro; zero strategy terms in reward; exact SiLU (`BALATRO_METAL_FAST_SILU=0 BALATRO_AMX_FAST_SILU=0`); Metal 4 NA (`BALATRO_METAL_NA=1`); `V3_CONF_1` (`1200000–1200999`) and `V3_CONF_2` (`1300000–1300999`) strictly untouched until owner review; zero file deletions without owner path-list approval.

---

## 1. Motivation & Hypothesis

Three pure-RL action-space extensions now exist on `main`: `--joker-moves` (`ent100_200m`, `39.90%` `V3_DEV`), `--tarot-steps` (`arm_t_200m`, `39.77%` `V3_DEV`), and `--hand-moves --hmove-anchor` (`v3_hand_moves_fork100m`, `s3` demonstrated `11` score-improved plays on `V3_DEV`, while fresh-Adam warm-starting degraded `s1` to `12.1%`).

Raw-artifact inspection (`design.md`) further showed that unbounded `slot_head(SiLU)` (`+157..+349` on late-ante hands) crushes unanchored `MoveJoker` in `SelectingHand` to `p = 0.000` (`ent100_200m`) / `1.69e-39` (`arm_t_200m`) — leaving `2,155` / `2,059` rescue hands and `111` / `121` `bl_final_acorn` (Amber Acorn) losses completely unrecoverable. Head-to-head `163,840`-step from-scratch prototypes confirmed that unanchored `Option S1` already collapses `diag/p_joker_move_hand` to `5.45e-08` while spiking `diag/p_move_shop` to `23.7%`, whereas **Option S2 (`--jmove-anchor`, default `-3.0`)** keeps `MoveJoker` balanced across `Shop` (`5.8%`) and `SelectingHand` (`1.66%` at `-4.0`), improves critic `ev` (`0.227` vs `0.184`), and keeps combined move substep share at `1.3%`.

**Hypothesis (Option S2, Clean From-Scratch `3 × 200M`):** Training all three pure-RL mechanics together from scratch (`--joker-moves --jmove-anchor --tarot-steps --hand-moves --hmove-anchor`, `ent_coef 0.03 -> 0.005` over `100M`, `lr 3e-4 -> 3e-5` over `200M`) avoids fresh-Adam warm-start shock, keeps `MoveJoker` active mid-blind (especially on `bl_final_acorn` and rescue hands) alongside two-step Tarot/Death reordering and anchored `MoveCard`, and establishes a unified pure-RL baseline targeting a new `V3_DEV` record above `39.90%`.

---

## 2. Exact Recipe & Hyperparameters

- **Batch:** `synergy_stack` (`v3_synergy_stack_s{1,2,3}`), 3 parallel copies on M5 Pro (`15` cores, `24 GB`).
- **Steps:** `--timesteps 200000000` (`200M` real steps from scratch). Milestones kept at `--keep-ckpt-at 100000000 150000000` + `final.zip` at `200M`.
- **Schedules (identical to `ent100_200m` & `arm_t_200m`):**
  - `--lr 0.0003 --lr-schedule linear --lr-final 3e-05 --schedule-steps 200000000`
  - `--ent-coef 0.03 --ent-schedule linear --ent-final 0.005 --ent-schedule-steps 100000000`
- **Architecture & 3-way synergy flags:**
  - `--policy v3 --obs-version v3 --reward v3 --native --discard-menu --shop-actions --actions 2304 --max-steps 1000 --shop-visit-cap 30`
  - `--n-envs 8 --n-steps 1024 --batch-size 2048 --n-epochs 5 --gamma 0.99 --gae-lambda 0.95 --norm-reward --seed-in-prefix`
  - `--joker-moves --jmove-anchor --tarot-steps --hand-moves --hmove-anchor --slot-act silu --jm-substep-gamma 0.997 --jm-substep-lambda 0.95`
  - (`--jmove-init-bias -3.0` default when `--jmove-anchor` is on; `--hmove-init-bias -4.0` default when `--hmove-anchor` is on.)
- **Acceleration stack:** `BALATRO_MPS_HYBRID=1 BALATRO_AMX_ACTOR=1 BALATRO_METAL_TRAIN=1 BALATRO_PINGPONG=1 BALATRO_AMX_THREADS=2 BALATRO_GPU_FLOCK=1 BALATRO_METAL_NA=1 BALATRO_METAL_FAST_TANH=1 BALATRO_AMX_FAST_TANH=1 BALATRO_METAL_FAST_SILU=0 BALATRO_AMX_FAST_SILU=0`.
- **Compute window (date-aware):**
  - **Morning of `2026-12-27` ONLY** (`SGT_DATE == 2026-12-27 && SGT_HM < 1200`): owner-approved extended window through **`11:30 AM SGT` (`09:00 IST`)** (`--stop-at 11:15 SGT` = `08:45 IST`; `guard.sh` hard cutoff `11:28 SGT`; `eval_batch.sh` hard cutoff `11:29 SGT` so every process is guaranteed dead before `11:30:00 SGT`).
  - **All other dates:** standard `23:00–08:00 SGT` (`--stop-at 07:45 SGT`; `guard.sh` `07:58 SGT`; `eval_batch.sh` `07:59 SGT`).
  - AC power (`pmset -g batt`) and free disk logged on every launch.

---

## 3. Evaluation, Diagnostics & Gate (`gate_synergy_stack.py`)

- **Primary panel:** Exact-FP32 `--fast-amx` `V3_DEV` (`1100000–1100999`, `3 × 1,000 = 3,000` games) scored at `final.zip` (`200M`) AND `100M` & `150M` milestones, paired deal-level Δ + SE + 95% CI vs `ent100_200m` (`39.90%`), `arm_t_200m` (`39.77%`), and `v3_hand_moves_fork100m` (`26.67%`).
- **Holdouts:** `V3_CONF_1` and `V3_CONF_2` remain strictly untouched.
- **Gates (`gate_synergy_stack.py`):**
  - `G0_complete_valid`: all 3 `final.zip`, `.VALID` present, zero unresolved `guard.STOPPED`, `ao_check=0`, `panel_valid=0`.
  - `G1_no_fidget_and_lost_blind_ceiling`: every copy has `>= 5` latest paired training log blocks with `last5 (move/substep_share + hand_move/substep_share) < 0.25`, eval `joker_cap_hits/g < 1.0`, eval `hand_cap_hits/g < 1.0`, AND `mean_lost_blind_extra_steps < 15.0`.
  - `G2_active_moves_3of3`: `3/3` copies have `eval joker_moves/g >= 1.0`.
  - `G3_new_record`: pooled `V3_DEV > 39.90%` AND every copy `>= 35.0%`.
  - Full descriptive 3-way telemetry logged in `gate_synergy_stack.json` & readout: `joker_moves`, `joker_order` (`best_order_rate`, `rescue_hands`, `blinds_lost_after_rescue`, `bl_final_acorn` beat rate), `tarot_steps` (`uses/g`, `death_uses_total`, `death_reorders_total`), `hand_moves` (`moves/g`, `plays_after_move/g`, `play_order_changed/g`, `held_order_changed/g`, `score_improved_plays/g`), and training `diag/p_joker_move_hand`, `diag/p_move_shop`, `diag/p_hand_move`, `diag/h_tarot`.

---

## 4. Compute & Disk Budget

- **Wall time:** `~3.0–3.6 h` training (`3 × 200M` parallel on M5 Pro at `15.6k–18.5k fps` observed with `--hand-moves`) + `~3.5 min` `V3_DEV` eval (`200M` + `100M` + `150M` = `9,000` games). Launching at `~06:35 SGT` finishes `~09:45–10:15 SGT`, leaving `> 1 h` margin before `11:30 AM SGT`.
- **Disk estimate:** `~18 GB` checkpoints (`--keep-ckpt 2`, ~200 ckpts/copy × 30 MB) + `~250 MB` eval panels (`~19 GB` total vs `32 GiB` `guard.sh` cap; `113 GiB` free on disk).
- **Isolated native extension:** `HEAD` `_native.abi3.so` copied into `$J/run/native/python/balatro_native/_native.abi3.so` with SHA-256 verified at staging (`0ddf0796d20e...`), isolated path + all-3-flag pre-flight verified in `train_batch.sh`, `eval_batch.sh`, and `chain.sh`, and SHA-256 prefix logged by `chain.sh`.

---

## 5. Amendment 1 (`27 Dec 2026`, `07:07 SGT`): Exact `lse_real` Gradient Fix & Clean Relaunch (`jobs/v3_synergy_stack_v2`)

- **Launch 1 (`06:28–06:33 SGT`, `jobs/v3_synergy_stack`, `70f4085f`):** Stopped by `guard.sh` at `4.16M` steps (`s2` `FloatingPointError` on non-finite `pg_loss`/`ent_loss`/`approx_kl`; `h_hand`/`h_blind` collapsed to `0.00`; `policy_net.1.weight` norm blew up to `181.2`). Preserved untouched on disk as audit evidence (zero deletions).
- **Root cause & fix (`design.md` §6):** `stop_grad(lse_real)` broke shift invariance in `z_R` (`sum_{j in R} d(H_eff)/dz_j = +s_r * pi_m * H_real > 0`), driving a positive-feedback shift rocket at from-scratch `ent_coef = 0.03`. Fixed by keeping exact gradient through `lse_real` in `scripts/v3_policy.py` and adding the exact chain-rule term `g_anc_sum / s_r * p` in Metal `write_logits_grad` (`scripts/v3_metal_train.mm`). Verified `< 5e-6` Metal FP32 parity, exact shift-invariance regression test, and `1M`-step live Metal 4 NA `seed 2` run (`H = 2.12`, `ev = 0.730`, `kl = 0.0149`, `policy_net` norm `18.05`, `26,907 fps`).
- **Relaunch job directory:** Fresh APFS clone at `/Users/garfield007/personal_projects/balatro_rl/jobs/v3_synergy_stack_v2` (same Option S2 recipe, same `2026-12-27` `11:30 AM SGT` extended window, `V3_CONF_1`/`V3_CONF_2` strictly untouched).

