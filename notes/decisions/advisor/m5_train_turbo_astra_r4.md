# M5 training review, round 4

I checked the Round 3 mask failure and reviewed the full `scripts/v3_buffer.py` diff against `692c4959` at working-tree blob `6eeb9675`. I found no remaining blocker.

I reran `V3MaskablePPO.collect_rollouts` with two synthetic environments under `FastVecNormalize`. The native mask allowed only action 0 throughout. After the first step, a callback restricted the mask to action 1 through `FastVecNormalize.env_method` or `NativeVecEnv.action_masks` in separate runs.

With both `FastCPURolloutActor` and `AMXRolloutActor`, each environment received 0 on the first step and 1 on the second. The buffer stored those actions and the exact single-action masks. The existing getter matched SB3 immediately after each override. New getters declined the fast path.

`test_amx_neon_helpers_and_fast_buffer_add_exact` also passed with the native library loaded. I used an inert trainer for the synthetic rollouts and ran no training or evaluation jobs.

VERDICT: NO BLOCKERS
