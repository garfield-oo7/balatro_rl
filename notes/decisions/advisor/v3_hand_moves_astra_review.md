# Pre-Launch Blocker Review — `--hand-moves` (`MoveCard`)

- **Reviewer:** GPT-6.3-Astra (`codex`, `gpt-6.3-astra`, `reasoningEffort: "high"`, read-only)
- **Builder:** Gemini 4 Neon
- **Date:** 26 Dec 2026
- **Base commit:** `a49ca771` (`origin/main`)
- **Final approved commit:** `bb20d8100ef0c44f6d8fc1da0bd43c14c1b5a606`
- **Final verdict:** **`APPROVE`**

## Round 1 (`3ff82020`, BLOCK — 4 blockers)

| # | Finding | Resolution (`5acd56ca`) |
|---|---|---|
| 1 | `py_vec.rs:309` `mark_all_dirty()` stored `1` instead of `3`, leaving bit 2 (`shop_cards`) un-invalidated after rollout fallback/reset. | Changed `flag.store(1, ...)` to `flag.store(3, ...)`, rebuilt `_native.abi3.so` (`e24633d4`), and added `test_py_vec_mark_all_dirty_clears_shop_cards`. |
| 2 | `eval_batch.sh` only checked the compute window before launching `v3_eval.py`, without enforcing a running deadline across worker processes. | Added `run_eval_with_deadline` running `v3_eval.py` in its own session (`os.setsid()`), polling the date-scoped SGT cutoff every 15s, escalating `TERM -> KILL` on the process group, and returning `98` (resumable pause). |
| 3 | `gate_hand_moves.py` defaulted missing `move/substep_share`, `hand_move/substep_share`, and eval `hand_moves.cap_hits_total` to `0`, allowing `PASS_NEW_RECORD` without hand-move evidence. | Required `>= 5` complete paired blocks and explicit `joker_moves`/`hand_moves` dicts with `moves_per_game` and `cap_hits_total` for every copy; added `test_gate_hand_moves_rejects_missing_evidence`. |
| 4 | `eval_batch.sh` silently skipped missing/failed `100m`/`150m` milestones and `chain.sh` skipped the batch once only `final`'s `.VALID` existed. | Required `.VALID` markers for `final`, `100m`, and `150m` with explicit integrity checks, non-zero failure propagation, and `98` window-deferral propagation in both `eval_batch.sh` and `chain.sh`. |

## Round 2 (`5acd56ca`, BLOCK — 3 blockers)

| # | Finding | Resolution (`bb20d810`) |
|---|---|---|
| 1 | Milestone integrity check read `c["truncated"]`, but `v3_eval.summarize` returns `c["truncations"]`. | Fixed to `c["truncations"]`. |
| 2 | `gate_hand_moves.py` filtered incomplete blocks before slicing the last 5, allowing stale paired blocks to mask newer incomplete blocks. | Sliced `blocks[-5:]` first and required both `move/substep_share` and `hand_move/substep_share` in every one of the actual last 5 blocks; added regression Case 3b. |
| 3 | `run_eval_with_deadline` killed the watchdog `$wp` immediately after `wait "$ep"`, potentially cutting off its `sleep 10` + `kill -KILL` cleanup of surviving workers. | On cutoff (`$flag_file` present), waits for `$wp` to finish escalation and sends a final `kill -KILL -- "-$ep"` before returning `98`. |

## Round 3 (`bb20d810`, **`APPROVE`**)

- Verified all 3 Round 2 fixes clean, `16/16` passing in `tests/test_v3_hand_moves.py`, `49/49` passing with `tests/test_v3_amx.py`, and `1277` passing across `@tests/current.txt`.
- Verdict: **`APPROVE`**.
