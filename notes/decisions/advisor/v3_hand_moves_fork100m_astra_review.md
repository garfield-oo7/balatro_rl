# GPT-6.3-Astra Pre-Launch Blocker Review — `v3_hand_moves_fork100m` (Option H1)

- **Reviewer:** GPT-6.3-Astra (`codex`, `gpt-6.3-astra`, `reasoningEffort: "high"`, read-only)
- **Date:** 27 Dec 2026
- **Branch:** `v3-hand-moves-fork100m` (base `main` at `056f9f44`)

---

## Round 1 (`3362f1c7`) — Verdict: `BLOCK`

| Blocker | Evidence and Impact | Resolution in `21284ed1` |
|---|---|---|
| **1. `AMXEvalActor` ignored `hmove_anchor`** | `scripts/v3_eval_amx.py:609–613, 688–692, 805–810` (`v3_play.py:532` selects this actor even without `--fast-amx`). Both eval modes scored unanchored raw `MoveCard` logits instead of the trained anchored policy. | Implemented exact `lse_real` anchoring in `_predict_shop_exact` (`scripts/v3_eval_amx.py`) and `eval_nonshop_exact_amx` (`scripts/v3_eval_amx.cpp`, called by both `predict_one` and `_predict_one_fast_amx`), including `anchor_err` in Higham error bound. Verified `fallback_count == 0` exact parity vs canonical `model.predict` in `tests/test_v3_hand_moves_fork100m.py`. |
| **2. `v3_train.phase_diagnostics` omitted `action_masks`** | `scripts/v3_train.py:539–557` called `_logits_from_latent` without stashing `action_masks`; `_apply_hmove_anchor` (`scripts/v3_policy.py:625–631`) fell back to `ones_like`, inflating `lse_real` over illegal actions (reporting `99.75%` instead of `1.80%` `diag/p_hand_move`). | Stashed `policy._cur_action_masks = masks` (restored in `finally`) in `v3_train.phase_diagnostics` AND changed `_apply_hmove_anchor` to raise `RuntimeError` loudly if `action_masks is None`. Verified exact `0.0180` in `tests/test_v3_hand_moves_fork100m.py`. |
| **3. `08:00 SGT` cutoff permitted overruns** | `eval_batch.sh:42–51` (`15s` poll + `10s` grace) and `guard.sh:72–75, 131` (`30s` poll + `10s` grace) triggered at `08:00 SGT`, allowing overrun past `08:00:00 SGT`. | Shifted `eval_batch.sh` & `chain.sh` eval start gate and `guard.sh` cutoff trigger to `07:58 SGT`, and `eval_batch.sh` live watchdog to `07:59:00 SGT` (`5s` poll, `10s` grace -> guaranteed dead before `08:00:00 SGT`). |

---

## Round 2 (`21284ed1`) — Verdict: `APPROVE`

> All three prior blockers are resolved at `21284ed1`. No remaining launch blockers found across `056f9f44..21284ed1`.
> Read-only review completed. Launcher syntax and plist validation passed. No files changed.
> **APPROVE**
