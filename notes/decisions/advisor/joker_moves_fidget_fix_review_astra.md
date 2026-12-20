# GPT-6.3-Astra Blockers-Only Review — Fast-Scorer Merge + `--joker-moves` Fidget-Tax Fix

- **Reviewer:** GPT-6.3-Astra (`codex` / `gpt-6.3-astra`, `reasoningEffort: high`, read-only)
- **Date:** 20 Dec 2026
- **Reviewed Commit:** `8bf83f06` on `v3-joker-moves` (merge of `origin/main` `d0edf3ec` + Fix A + Fix B + `PIN_DIGEST`)
- **Round 1 Verdict:** `VERDICT: 4 BLOCKERS`

## Round 1 Findings (Verbatim)

1. **AMX discounts joker substeps.** `scripts/v3_buffer.py:1215` dispatches production rollouts to `scripts/v3_amx.cpp:2044`, which applies fixed gamma and lambda without reading substeps. This corrupts advantages and returns relative to CPU. Use the Python GAE implementation whenever the rollout contains substeps.
2. **CPU fallback saves checkpoints under incorrect step counts and applies schedules early.** `scripts/v3_buffer.py:744–752` subtracts substeps after SB3 has called `on_rollout_end`. The boundary callback retains the inflated count for its next save, while the model contains the corrected count. Account for substeps before invoking step and rollout callbacks.
3. **Explicit checkpoint frequency skips updates.** `scripts/train_ppo_baseline.py:335–336` converts `--ckpt-updates N` into a real-step threshold. With `--ckpt-updates 1`, an 8,192-transition rollout containing substeps misses its first recovery checkpoint. Use the persisted total environment-step count for update-based saves and real steps for named milestones.
4. **Metal can silently accept a legal negative-infinite logit.** `scripts/v3_metal_train.mm:1967` treats all negative-infinite real logits as an empty entropy mask. With a finite selected Move Joker logit, the policy statistics and gradients can remain finite, bypassing fail-fast and diverging from CPU entropy. Distinguish empty masks from nonfinite legal logits and propagate a nonfinite statistic for the latter.

## Resolutions Applied

1. **`scripts/v3_buffer.py` & `scripts/v3_amx.py`:** Gated `_v3_amx.compute_gae` dispatch on `not has_substeps` (`rollout_buffer.substeps is not None and bool(rollout_buffer.substeps.any())`), routing any substep-containing rollout to Python substep-aware GAE (`gamma=lambda=1` on substeps). Added a defensive `ValueError` guard inside `v3_amx.compute_gae` if `buf.substeps` has any True entry. Also added `time/total_env_steps` and `move/substep_share` logging on the fast return path.
2. **`scripts/v3_buffer.py` (`_super_collect`):** When `joker_moves` is ON, runs the CPU rollout loop directly, reading `info.get("substep", False)` and updating `self.num_timesteps` (by `n_envs - n_sub_step`) and `self._total_env_steps` (by `n_envs`) *before* `callback.on_step()` and `callback.on_rollout_end()`, passing `_substep=sub_mask` into `rollout_buffer.add(...)`. Flag-OFF path calls `super().collect_rollouts(...)` verbatim.
3. **`scripts/train_ppo_baseline.py` & `scripts/v3_train.py`:** Extended `V3CheckpointPlan.due(t, anchor, prev_t=None, env_t=None, prev_env_t=None)` to check `(prev_env_t, env_t)` for explicit `--ckpt-updates N` and `(prev_t, t)` for aligned milestones (`early`, `every`, `at`). Updated `boundary_callback` to track `self.prev_env` alongside `self.prev_t` and pass both to 4-arg `save_due`.
4. **`scripts/v3_metal_train.mm` (`compute_real_ent_from_vals`):** Reduced `local_cnt` alongside `local_max` inside the same two threadgroup barriers. Early-returns `0` (`out_any_ent = false`) *only* when `tg_sum[0] == 0.0f` (truly empty `ent_mask`); when `tg_sum[0] > 0.0f && !isfinite(max_e)` (e.g., all legal real logits are `-INFINITY`), explicitly sets `out_any_ent = true`, `out_H_e = NAN`, `q_v = NAN`, `lsme_v = NAN` so fail-fast always triggers and matches CPU.
5. **Regression test:** Added `test_astra_blockers_gae_callbacks_ckpt_updates_and_metal_neginf` in `tests/test_v3_joker_moves.py` covering all 4 blockers.

## Round 2 Re-Check (`6b803a43`)

- **Verdict:** `VERDICT: 1 BLOCKER` (all 3 other Round 1 blockers confirmed resolved)
- **Finding:** `scripts/v3_metal_train.mm:1972–2000` — threadgroup WAR race on `tg_sum[0]`: SIMD group 0 could overwrite `tg_sum[0]` with `sse` before later SIMD groups read the count `tg_sum[0]`, potentially causing divergent early return before the next barrier.
- **Resolution:** Copied `float cnt_e = tg_sum[0]; float max_e = tg_max[0];` followed by an unconditional `threadgroup_barrier(mem_flags::mem_threadgroup);` before branching on `cnt_e == 0.0f` and `!isfinite(max_e)`. Re-verified `test_v3_joker_moves.py` + `test_v3_metal_nan.py`.

