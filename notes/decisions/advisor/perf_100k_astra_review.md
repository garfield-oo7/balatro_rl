# Tier A blocker review

I checked whether the seven-file working diff against `d0edf3ec` preserves training correctness and native memory safety. I used source tracing and in-memory Python probes that intercepted native calls. I did not run the GPU kernels, load the AMX library, train, evaluate, or access the virtual environment.

## 1. The critic can read past a short observation

`scripts/v3_amx.py:709-727` passes raw pointers to `predict_values_amx` without checking their shapes. The shop arrays bypass the flat feature assignment because `scripts/v3_policy.py:121` excludes them.

Take a one-environment shop observation, set `global[0, 3] = 1`, and replace `shop_refs` with contiguous float32 zeros shaped `(1, 1, 4)`. The Python probe reached the native call with 16 bytes. At `scripts/v3_amx.cpp:2194-2198` and `scripts/v3_amx.cpp:674-678`, the critic scans 2,304 four-float records. The second record already reads outside the allocation. A short base or card array can also lead to an invalid read.

Share the exact batch and trailing shape checks from `forward_rollout_np` with `predict_values`. Validate all raw inputs before passing pointers to C++ and raise `ValueError` on a mismatch.

## 2. An unbound actor passes null or stale slab pointers to C++

At `scripts/v3_amx.py:497-499`, the cached slab address starts at zero. A failed bind clears the logical binding at `scripts/v3_amx.py:820-822` and the other failure exits, but leaves the cached address and reference intact. Both forwarding methods use those caches directly at `scripts/v3_amx.py:943-958` and `scripts/v3_amx.py:967-982`.

Call either method for one environment before binding, or bind a valid buffer and then try to bind one with invalid masks. A probe with a stand-in native function confirmed that the base raised `TypeError` in both cases. The diff passes a null descriptor in the first case and the old descriptor in the second. For a positive count, `scripts/v3_amx.cpp:1931` dereferences the descriptor. A failed rebind can silently read the previous rollout or run beyond its bounds.

Invalidate the descriptor, both cached pointers and the keepalive list together. Require a live binding and validate position and environment range against its dimensions before either native dispatch.

## 3. A fully masked shop with populated references overflows on Metal

At `scripts/v3_metal_train.mm:2453-2469`, both compact forward paths include raw scores for masked references when the maximum is non-finite. Use a shop decision with one populated reference, a zero shop score, an all-false mask and a finite old log probability. The fallback maximum is `-1e8`. The kernel evaluates `exp(0 - (-1e8))`, which overflows FP32. The log probability becomes negative infinity and the approximate KL divergence becomes infinite at `scripts/v3_metal_train.mm:2516-2540`. This poisons the trainer. The base masked each score before exponentiation. An empty reference list alone does not trigger the defect.

Retain the total legal count computed at `scripts/v3_metal_train.mm:2442`. When that count is zero, use the original uniform normalizer of 2,304 and zero policy gradients. Keep non-finite legal scores visible to the guard. Cover both KL modes with a populated, fully masked row.

## 4. The new critic entry point admits non-finite bootstrap values

`scripts/v3_amx.cpp:2243` writes the final value without the finiteness check used at `scripts/v3_amx.cpp:1614-1621`. The new entry point returns void and `scripts/v3_amx.py:728` returns the unchecked result. Set the value head bias to NaN before refreshing the actor, or put NaN in a flat critic feature of the final observation only. The latter bypasses all earlier sampling checks. At `scripts/v3_buffer.py:1144-1146`, the value enters the advantage calculation. Even a terminal row multiplies NaN by zero at `scripts/v3_amx.cpp:2142-2146`, so NaN propagates into returns before the later trainer guard can stop the run.

Check the predicted batch for finite values before returning it and raise the same `ValueError` as the rollout sampler. Alternatively, return the native status and route it through `_check_status`.

## Scope checks

The tracked diff leaves `native/` unchanged. I checked every input to `public_view.digest()` against the base and obtained `9eb6bf3b23adbec10f58d92709ae25f0e479dfaa79a20309024ff11a691f59fc`. I found no Tier B switch, default environment-count change, scripted play, or bypass of the callback registry in the diff.

VERDICT: FAIL — 4 blockers

## Re-check

All four findings are resolved in the seven-file diff against `d0edf3ec`.

- The three AMX regression tests passed with the cached native library in `py-j130-fast`. Both entry points rejected short shop and flat arrays before native dispatch. Every explicit `False` exit from `bind_buffer` cleared the binding. Row and range guards rejected invalid calls. The critic returned `AMX_NONFINITE` through `_check_status` for non-finite predictions.
- I traced both Metal paths and reviewed `test_metal_fully_masked_populated_shop_row_matches_cpu`. A fully masked row uses the 2,304-action normalizer and writes zero policy gradients. Non-finite legal scores still reach the guard. I did not run the Metal test because it performs optimizer steps.
- The 16-environment reward and advantage parity check passed. I found no new determinism or resume blocker. The diff leaves `native/`, all inputs to `public_view.digest()`, and default shapes unchanged. It adds no Tier B flags.

VERDICT: PASS — 0 blockers
