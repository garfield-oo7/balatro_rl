# Pre-Launch Reviews & Reconciliation: `v3_sell_floor_screen` (`4f77121e`)

- **Date:** 28 Dec 2026
- **Reviewed commit:** `4f77121e` on branch `v3-sell-floor-screen` (base `origin/main` `fc9600ec`)
- **Reviewers (parallel fresh read-only):**
  - Reviewer A: Claude Opus 5.6 (`claudeAgent`, `effort: "high"`)
  - Reviewer B: GPT-6.3 Astra (`codex`, `reasoningEffort: "high"`)

## Summary of Verdicts

Both independent reviewers returned **`BLOCK`** on the exact same two launch blockers while confirming that the PyTorch and Metal 4 sell-floor math, threadgroup atomics/barriers, gradient signs, ABI, statistics strides, `0.0 ULP` off-switch bit-identity (verified independently vs `origin/main` across 160k steps by Opus 5.6 and across FP32 + NA by Astra), pure-RL compliance, and archived control SHA-256 hashes are sound.

## Reconciled Findings

| ID | Raised By | Severity | Finding | Resolution Applied |
|---|---|---|---|---|
| B1 | Opus 5.6 + Astra | **BLOCK** | `V3MPSHybridTrainer.train_epochs` (`scripts/v3_mps.py:2733–2774`) did not accept or forward `sell_prior_coef` / `sell_prior`, causing `TypeError` on the first `V3MaskablePPO.train()` update (and failing 4 tests in `tests/test_v3_mps.py`). Fallback guard at line 2781 also needed `sell_prior_coef != 0.0`. | Added `sell_prior_coef=0.0, sell_prior=0.0` to `V3MPSHybridTrainer.train_epochs`, forwarded both to `self._metal_trainer.train_epochs(...)`, extended the fallback `NotImplementedError` guard, and added `test_sell_floor_hybrid_ppo_train_end_to_end` (`V3MaskablePPO.learn()` with `sp_coef in {0.0, 0.04}`). |
| B2 | Opus 5.6 + Astra | **BLOCK** | `design.md` CLI template mismatched archived `v3_synergy_compact_300m` controls (`--n-envs 16 --n-steps 512 --batch-size 1024 --n-epochs 4 --max-steps 500`, missing `--jm-substep-lambda 0.95 --torch-threads 2 --native-threads 3`). | Restored exact archived CLI flags (`--n-envs 8 --n-steps 1024 --batch-size 2048 --n-epochs 5 --max-steps 1000 --jm-substep-lambda 0.95 --torch-threads 2 --native-threads 3`) and specified running from the staged APFS job copy. |
| N1 | Opus 5.6 + Astra | Non-blocking | S1 `1–5M` `>= 0.015` threshold would reject 4 of 5 healthy copies; `diag/p_sell_full_shop` is unconditional while the floor uses conditional `p_tilde_S`; `>= 5` can include boards with `> 5` capacity; single-seed rescue means "not falsified", not universal proof. | Updated `design.md` §2 and §4 to calibrate S1 on `20–50M` rebound (`>= 0.10`), disclose unconditional vs conditional distinction and `>= 5` edge case, and frame S1 pass as "not falsified". |
| N2 | Opus 5.6 | Non-blocking | S3 Lane 3 vs `s5 @ 50M` changes both factors; `--jm-substep-gamma` also discounts `MoveCard` sub-steps. | Clarified in `design.md` §3 and §4 that Lane 2 vs Lane 1 isolates gamma, while Lane 3 vs `s5 @ 50M` is a combined healthy-seed check. |
