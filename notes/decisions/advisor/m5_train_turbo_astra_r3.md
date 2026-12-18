# M5 training review, round 3

One blocker remains in the working diff against `692c4959`.

**The cached mask reader still bypasses class-level action restrictions.** In two synthetic runs through `V3MaskablePPO.collect_rollouts`, I used `FastVecNormalize` over `RecordingNativeVecEnv` with a native mask allowing only action 0. After the first step, the callback changed `FastVecNormalize.env_method` in one run and `NativeVecEnv.action_masks` in the other to allow only action 1. On the second step in both runs, SB3 returned only 1. The real `FastCPURolloutActor` chose 0 and the buffer recorded only 0 as legal.

At `scripts/v3_buffer.py:71-83`, the wrapper check reads only instance dictionaries. The base check compares inherited methods with the current methods on `NativeVecEnv`, so both sides change together. The direct read at line 91 then skips the restriction. The regression at `tests/test_v3_amx.py:399-427` covers instance overrides only.

Use `get_action_masks(env)` for each step, or compare the resolved methods on every wrapper and the base against stable references to the original implementations. Test both class changes on an existing getter.

VERDICT: BLOCKERS FOUND
