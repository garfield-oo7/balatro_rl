# GPT-6.3-Astra Read-Only Blocker Review: `v3_jm_silu_ent_move` (Option A1 `--jm-ent-move`) & `V3_CONF_1` Holdout

- **Date:** 23 Dec 2026
- **Reviewer:** GPT-6.3-Astra (`codex`, `gpt-6.3-astra`, `reasoningEffort: "high"`, strictly read-only)
- **Reviewed commit:** `e3a44252e3fd0e61672ffdc0a91ac4202f7f6601` (branch `v3-jm-ent-move`, parent `ebf586e8`)
- **Initial verdict:** **BLOCK** (5 blockers — all resolved and regression-tested below; no core gradient math rewritten)

## Blockers Found & Resolution

1. **Hybrid trainer rejected `jm_move_scale`** (`scripts/v3_mps.py:2693–2724`, called from `scripts/v3_buffer.py:1483`).
   - *Fix:* Added `jm_move_scale: float = 1.0` to `V3MPSHybridTrainer.train_epochs`, forwarded `jm_move_scale=jm_move_scale` into `self._metal_trainer.train_epochs(...)`, and raised `NotImplementedError` if the PyTorch MPS hook fallback is ever entered with `jm_move_scale != 1.0`.
   - *Test:* `test_mps_hybrid_trainer_forwards_jm_move_scale` exercises `V3MPSHybridTrainer.train_epochs` directly with `BALATRO_METAL_TRAIN=1` against CPU at `scale in {0.5, 1.0, 3.0}`.
2. **Fresh launches lost every training argument on macOS Bash 3.2.57** (`train_batch.sh:73–96`, empty `RES_ARGS[@]` under `set -u`).
   - *Fix:* Replaced `"${RES_ARGS[@]}"` with Bash 3.2-safe `${RES_ARGS[@]+"${RES_ARGS[@]}"}`, checked `latest_resume_ckpt` return code, captured `recipe_args` fail-closed into an explicit `ARGS` array, and refused to launch on error or empty args.
   - *Test:* `test_train_batch_sh_bash32_recipe_args_and_guard_stop_preservation` runs `recipe_args` directly under `/bin/bash` with `set -u`.
3. **Second recovery `.resume.TIMESTAMP.log` sorted before `.resume.log`** (`gate_ent_move.py:26–50`).
   - *Fix:* Added `_chronological_logs` ordering `[base.log, .resume.log, sorted(.resume.*.log)]`, dropped rolled-back blocks (`total_timesteps >= t0`) on each resume, and sorted merged blocks by `total_timesteps`.
   - *Test:* `test_option_a1_launchers_and_gate` reproduces Astra's exact `.log` + `.resume.log` (`0.11`) + `.resume.20261224T010203Z.log` (`0.31`) case and asserts `FAIL`.
4. **Recovery/smoke could erase `guard.STOPPED`** (`train_batch.sh:50`, `chain.sh:50–59`).
   - *Fix:* Smoke mode now writes to `logs/${B}_smoke` (never touching production logs); `train_batch.sh` never deletes `guard.STOPPED` and refuses to launch (exit 5) unless `ALLOW_GUARD_RECOVERY=1` is explicitly set (in which case it archives `guard.STOPPED` to `guard.STOPPED.recovered.<UTC_TS>`, also recorded in `gate_ent_move.json`); `chain.sh` checks `guard.STOPPED` before auto-resuming and stops cleanly.
   - *Test:* `test_train_batch_sh_bash32_recipe_args_and_guard_stop_preservation` verifies exit code 5 and intact `guard.STOPPED`.
5. **CLI validation admitted non-finite entropy schedules and FP32-overflowing scales** (`scripts/train_ppo_baseline.py:700–704`).
   - *Fix:* Validated finite non-negative `--ent-coef` and `--ent-final`, finite positive schedule endpoints under `--jm-ent-move`, and `jm_ent_move / min(ent_coef) <= 1e30` across constant, linear, and piecewise schedules.
   - *Test:* `test_schedules_cli_resume_and_eval_for_jm_ent_move` verifies rejection of `--ent-coef inf`, `--ent-final nan`, `--jm-ent-move 1e38`, and `--jm-ent-move nan`.

## Astra Verified Checks (Passed at `e3a44252`)

- **CPU entropy & gradients:** Matched independent calculation at scales `0`, `0.5`, `1`, and `3`, including saturated moves and sub-steps; scale `1` matched parent bit-for-bit in FP32 and FP64.
- **Metal kernels:** Static audit confirmed consistent buffer indices, gradient signs, entropy scaling, fused/unfused dispatch, and Metal NA routing.
- **Recipe & checkpoints:** `jm_silu_200m_entmv015` parses cleanly, retains 100M/150M milestones, and passes `v3_eval.py` manifest admission.
- **`V3_CONF_1` unseen holdout (1,000 unseen deals `1200000–1200999`, exact-FP32 `--fast-amx`, 0 integrity errors, `ao_check` PASS, `V3_CONF_2` untouched):**
  - `ent100_200m`: **38.10%** (`1,143/3,000`, copy SD `1.11 pp`, `s1` 39.1% / `s2` 36.9% / `s3` 38.3%)
  - `fork50m_200m`: **38.17%** (`1,145/3,000`, copy SD `1.82 pp`, `s1` 38.5% / `s2` 39.8% / `s3` 36.2%)
