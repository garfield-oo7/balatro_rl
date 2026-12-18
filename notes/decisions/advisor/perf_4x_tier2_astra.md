# Tier 2 rollout inference review

**NO BLOCKERS**

I reviewed the working tree against `82bb4f0b`, including the new actor, native library source, and tests. I found no issue that would invalidate a result or waste a training window on the supported CPU float32 V3 path.

## Numerical parity

I randomized the slot output, shop output, and menu weights as in `tests/test_v3_amx.py`. Replaying the test's fixed random draws reached hands, blind selection, and pack opening, with no ordinary shop visits. I used the snapshot setup from `tests/test_v3_actions.py` to check actual shop decisions on game seeds 1097000 through 1097005.

Across those fixtures and a separate 50-step check with eight environments, the largest absolute differences against CPU `V3Policy.evaluate_actions` were 9.54e-7 for values and 1.44e-6 for sampled-action log probabilities, rounded up. Both were below 1e-4. The mixed batch of 24 crossed the native chunk boundary. With the same uniform draws, the native samples matched the CPU cumulative probabilities on the fixtures. GCD on and off returned identical actions, values, and log probabilities on paired hand rows and mixed phases. I limited parallel calls to two hand rows.

## Input handling and recovery

Malformed fixed-width arrays, a short mask, and a mismatched width in each menu raised `ValueError`. The menus share a stride of at least 436. The collector checks for nonzero tails before calling the actor. Empty batches returned empty outputs. The oversized reference test left the neighboring buffer row intact. Fractional references widened the buffer to float32 and preserved the preceding row. Noncontiguous inputs passed the NumPy conversion check.

I intercepted CLI manifest writes and used in-memory checkpoints. The default model recorded both flags. A one-layer 128-unit model selected Tier 1. A missing `v3.amx_actor` field also kept Tier 1. Disabling AMX, simulating an unavailable library, or claiming AMX without MPS stopped Tier 2 recovery before a write. Widening a menu retired both paths across save and reload. Selecting a checkpoint from before retirement restored both. Plain CPU `MaskablePPO.load` read the retired checkpoint. Both `native_eval.code_pins()` hashes matched the base commit.

I used `py-j130` and the cached library matching the C++ source hash. I stubbed bundle restoration and stopped CLI checks before learning. I ran no training or panel evaluation, so I did not independently repeat the end-to-end stop and resume test.
