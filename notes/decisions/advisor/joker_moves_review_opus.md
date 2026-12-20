# Claude Opus 5.5 Blockers-Only Review — `--joker-moves` (Arm J)

- **Reviewer:** Claude Opus 5.5 (`claudeAgent` / `claude-opus-5-5`, `effort: high`)
- **Date:** 19 Dec 2026
- **Scope:** Read-only, blockers-only review of branch `v3-joker-moves` against `origin/main` (`77565a0b`)

## Verdict
**1 BLOCKER. Arm J should not launch until fixed.**

## Blocker Reported & Resolution

1. **Reward normalisation goes stale in the fast C++ path (`scripts/v3_buffer.py:1065-1079`, `852-853`)**
   - *Finding:* Same root cause independently identified by GPT-6.3-Astra: `vn.returns = vn.returns * g_sub + raw_rewards_buf` created a new array and broke pointer aliasing with `vn_returns` / `vn_ret_ptr`, silently corrupting `ret_rms` and leaking returns across finished episodes whenever `use_cpp_vn` (`n_envs == 8`, `--norm-reward`) hit any move sub-step.
   - *Fix applied:* Updated `vn_returns` in place (`vn_returns *= g_sub; vn_returns += raw_rewards_buf; vn_returns[dones_buf] = 0.0`), preserving `vn.returns is vn_returns`. Added regression test `test_fast_vecnorm_cpp_substep_aliasing_parity` verifying exact parity against Python `FastVecNormalize.step_wait` over mixed sub-steps, C++ steps, and episode resets.

## Checked and Confirmed Clean by Reviewer
- Sub-step GAE alignment (`StepMeta.substep`, `infer_substeps_from_pending`, rollout boundary bootstrap) — no off-by-one.
- Rust state machine (Begin legality, sub-step non-consumption of `max_steps` / shop visit cap, move cap, pinned jokers, >16 / >32 jokers, Rule (d) undo/blocked consistency).
- Action IDs 15/16 reuse and shop-row exclusion; face-down joker masking (`move_jokers` reveals nothing beyond `obs["joker"]`); `reapply_readonly` post-move observation consistency.
- Logits overwrite order and `index_put` backward across PyTorch, `FastCPURolloutActor`, and Metal 4 kernels; Metal buffer sizing; `v3_eval` action accounting.

## Pre-Registration Note
- Sub-steps count toward the 100M `--timesteps` budget, so arm J executes slightly fewer committing game steps than `v3_noao100m` per 100M timesteps; documented explicitly in `notes/decisions/v3/joker_moves/hypothesis.md`.
