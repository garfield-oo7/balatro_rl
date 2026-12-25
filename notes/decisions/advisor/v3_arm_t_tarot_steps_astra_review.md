# Pre-Launch Blocker Review: `arm T` (`--tarot-steps`, Two-Step Tarot / Spectral Targeting)

**Date:** 25 Dec 2026
**Reviewer:** GPT-6.3-Astra (`codex`, `gpt-6.3-astra`, `reasoningEffort: "high"`, strictly read-only)
**Branch:** `v3-arm-t-tarot-steps` (based on `origin/main` at `519b4bf3`)
**Scope audited:** Rust `balatro_native` (`tarot_steps.rs`, `env.rs`, `native.rs`, `table.rs`, `shop.rs`, `types.rs`, `state.rs`, `py.rs`, `py_vec.rs`), Python policy/buffer/trainer/eval (`v3_policy.py`, `slot_head.py`, `v3_buffer.py`, `v3_train.py`, `train_ppo_baseline.py`, `v3_play.py`, `v3_eval.py`), Apple Silicon backends (`v3_amx.{py,cpp}`, `v3_metal_train.{py,mm}`, `v3_eval_amx.py`, `v3_mps.py`), design/prereg, and launchers.

## Reviewer Verdict & Findings (Round 1)

**Core engine / RL / backend review:** **NO BLOCKERS** in the Rust targeting state machine, Death ordering, Cerulean Bell/Aura rules, GAE, entropy (`H_eff` vs Tarot full entropy), reward normalization, AMX/Metal FP32/Metal 4 NA routing, or holdout selection.

**3 launcher-only blockers found (all fixed immediately):**

1. **Isolated native extension path missing in launchers (`train_batch.sh`, `eval_batch.sh`, `chain.sh`).**
   - *Finding:* Launchers used `.venvs/py-j130-fast/bin/python` without `export PYTHONPATH="$J/run/native/python"`, which loads the home checkout's older `balatro_native` wheel (rejecting `joker_moves` and `tarot_steps`).
   - *Resolution:* Restored `export PYTHONPATH="$J/run/native/python"` in `train_batch.sh`, `eval_batch.sh`, and `chain.sh`, added an explicit pre-flight assertion in all three scripts verifying `_native` loads from `$J/run/native/python/balatro_native` and accepts both `joker_moves=True` and `tarot_steps=True`, and documented the isolated `_native.abi3.so` copy step in `prereg.md`.
2. **Supervisor exit code & state propagation (`chain.sh`).**
   - *Finding:* `chain.sh` only exited non-zero on `rc0 == 99`, letting training failure (`1`), eval failure (`2`), or `gate_tarot.py` crashes fall through to `state DONE` and `exit 0`.
   - *Resolution:* Propagated all non-zero `rc0` values (`1`, `2`, `98`, `99`) with explicit `TRAIN_FAILED` / `EVAL_FAILED` / `ABORT` states, preserved `rc0 == 10` as a clean resumable `--stop-at` pause, and validated `gate_tarot.py`'s exit code against `gate_tarot.json`'s `verdict` (`(0, PASS_NEW_RECORD)` and `(2, PASS_HEALTHY)` exit `0`; `(1, FAIL)` exits `1`; mismatch or missing JSON sets `GATE_ERROR` and exits `3`).
3. **Compute window enforcement & morning cutoff (`chain.sh`, `train_batch.sh`, `eval_batch.sh`, `guard.sh`).**
   - *Finding:* Launchers checked AC power but did not enforce the approved `23:00–08:00 SGT` compute window or pass a resumable morning cutoff.
   - *Resolution:* Enforced `23:00–07:44 SGT` launch window before training and evaluation (with `exit 98` outside window unless `ALLOW_DAYTIME_OVERRIDE=1`), dynamically converted `07:45 SGT` to local wall-clock `HH:MM` via `zoneinfo` for `--stop-at` (so copies stop cleanly at an update boundary with `.resume.pkl` bundles regardless of host timezone), and added an `08:00 SGT` backstop in `guard.sh`.

## Verification After Fixes

- Shell syntax (`bash -n`) and `py_compile` passed on all launcher scripts; mocked dispatch check verified `chain.sh` exits non-zero on failure (`1`, `2`, `98`, `99`) and validates gate `(rc, verdict)` pairs.
- No core Rust/Python/Metal/AMX logic was modified after Astra's review, so per `AGENTS.md` ("A second round only when a fix rewrites core logic"), no second full review round is needed.
