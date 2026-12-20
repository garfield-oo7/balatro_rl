# GPT-6.3-Astra Blockers-Only Review — `--joker-moves` (Arm J)

- **Reviewer:** GPT-6.3-Astra (`codex` / `gpt-6.3-astra`, `reasoningEffort: high`)
- **Date:** 19 Dec 2026
- **Scope:** Read-only, blockers-only review of branch `v3-joker-moves` against `origin/main` (`77565a0b`)

## Verdict
**2 BLOCKERS. Hold the 100M-step launch.**

## Blockers Reported & Resolutions

1. **Reward normalization loses updates and leaks returns across episodes (`scripts/v3_buffer.py:1072`)**
   - *Finding:* `vn.returns = vn.returns * g_sub + raw_rewards_buf` allocated a new array and detached `vn.returns` from `vn_returns` (`vn_ret_ptr`), causing C++ `vecnorm_step_reward` and Python sub-step updates to diverge and leak returns across episode boundaries.
   - *Fix applied:* Updated `vn_returns` in place (`vn_returns *= g_sub; vn_returns += raw_rewards_buf; vn_returns[dones_buf] = 0.0`), removing the stale reassignment so `vn.returns is vn_returns` holds throughout the rollout. Added regression test `test_fast_vecnorm_cpp_substep_aliasing_parity` in `tests/test_v3_joker_moves.py`.

2. **Shop visit cap suppresses legal joker moves at BlindSelect (`native/crates/balatro_native/src/native.rs:380`)**
   - *Finding:* Both step paths call `enumerate()` before `after_step()` resets `visit_actions` upon leaving the shop, so exiting the shop on action 30 (or forced exit) suppressed `Move Joker` on the immediately following `BlindSelect`.
   - *Fix applied:* Added `NativeEnv::is_visit_capped(phase)` gating `rules.capped(visit_actions)` on `obscompat::in_visit(phase)` across `enumerate`, `fill_joker_move_obs`, and `step_joker_move_in_place`. Added regression test `test_visit_cap_exit_still_allows_blind_select_move` in `tests/test_v3_joker_moves.py`.
