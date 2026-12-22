# GPT-6.3-Astra Blocker Review: `v3_jm_silu_ent_floor` (Sharpened Option A, 22 Dec 2026)

Reviewer: **GPT-6.3-Astra** (`codex`, `gpt-6.3-astra`, `reasoningEffort: "high"`, strictly read-only).

## Initial Verdict: `FIX` (2 blockers)

1. **`chain.sh` exit-code-2 ambiguity:** Python exits `2` when it cannot open `gate_200m.py`, which could misroute to Batch 2 (`FALLBACK_ENT010`) without a valid gate decision. Require a fresh `gate_200m.json` whose `"verdict"` field matches the exit code (`0` + `PASS_300M`, `2` + `FALLBACK_ENT010`, else `STOP`).
2. **`chain.sh` & `train_batch.sh` restart safety:** Restarting during evaluation would re-run `train_batch.sh`, truncate training logs (`>`), destroy `mean_h150` entropy evidence, and fail on existing run directories; failed `status/$B` files would also be skipped as success. Detect completed training (`all_finals_present` + no `guard.STOPPED`) to resume directly at evaluation without touching logs, refuse to treat unvalidated/failed `status/$B` as success, and refuse to overwrite existing full run dirs or logs in `train_batch.sh`.

All other checks passed: CLI flags validated against `train_ppo_baseline.py` with zero duplicates, `gate_200m.py` validated against real previous logs and panels, shell syntax, plist, exact SiLU (`BALATRO_*_FAST_SILU=0`), no-AO, AC power checks, and guard thresholds passed.

## Resolution (applied by Gemini 4 Neon, 22 Dec 2026)

Both blockers fixed directly as prescribed in `launchers/chain.sh` and `launchers/train_batch.sh`, verified by `bash -n`, `plutil -lint`, and regression assertions in `tests/test_v3_ent_floor_gate.py` (`7 passed`).
