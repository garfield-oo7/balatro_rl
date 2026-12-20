# B-NA1 v2 blocker review

I reviewed the opt-in Metal training diff against `3453cff3` on `perf-100k-neon`. I inspected all four changed files and ran the Python configuration branches in memory with stubbed backend availability. I checked shader registration and matrix operand sizes from source. I ran no GPU jobs, benchmarks, or training.

## 1. An explicit NA request can silently run in FP32

`scripts/train_ppo_baseline.py:1041-1062` checks a request to enable NA on resume only when the original run used Metal. For fresh runs and `--init-from`, it drops the request when the native trainer is unavailable. The later policy checks at lines 1144-1169 and 1227-1237 can also turn the request off. The constructor error at `scripts/v3_metal_train.py:519-526` cannot catch these cases because the launcher skips that constructor.

With `BALATRO_METAL_NA=1`, MPS available, and `metal_train_available()` returning false, the selection code returned `v3_want_metal_na=False`. The same request passed the resume check for a manifest with `metal_train=false` and no `metal_na` key. Both paths can spend the training window on the wrong arithmetic.

Reject an explicit request whenever the selected trainer cannot run NA. Check the effective mode before recording a launch or recovery. On resume, compare the request with the recorded mode even for non-Metal runs. Treat a missing key as false.

## 2. The parser enables mixed precision for values outside the approved switch

`scripts/v3_metal_train.py:271-278` accepts `true` and `True` as opt-ins. It also accepts an empty string, `false`, and `False` as opt-outs. I reproduced all five results. The new test at `tests/test_v3_metal_nan.py:622-636` requires those aliases, so it passes despite the strict `0` or `1` requirement.

Keep an unset variable off. For a supplied value, accept only `0` and `1`. Have the test expect `ValueError` for the aliases as well as `2` and unknown values.

VERDICT: FAIL — 2 blockers

## Re-check

Finding 1 remains open when `--policy` is omitted. At `scripts/train_ppo_baseline.py:982-1000`, only V3 policies read `BALATRO_METAL_NA`. With `BALATRO_METAL_NA=1` and `--native --discard-menu --shop-actions --obs-version v3 --actions 2304 --seed-in-prefix --n-steps 1024 --native-threads 1`, I intercepted a manifest write with no V3 block. The launcher then selected CPU `MaskablePPO` with `ScoredMenuPolicy` at lines 1207-1214. I stopped before model construction. Non-V3 warm starts and resumes bypass the same check. Validate the switch before branching on `is_v3(args)` and reject an explicit request on an unsupported policy. Add a regression test with `--policy` omitted.

The V3 launch, warm-start and resume guards passed in-memory checks for disabled or unavailable Metal, incompatible policies, retired checkpoints and missing or mismatched modes. Finding 2 is closed. The parser accepts only unset, `0` and `1`. The No-AO recipe remains 8 × 1024. The generic CLI defaults remain 8 × 512. Neither `native/` nor any input to `public_view.digest()` changed. I ran no training or benchmarks.

VERDICT: FAIL — 1 blockers

## Re-check 2

Finding 1 is closed. At `scripts/train_ppo_baseline.py:982-986`, the launcher reads `metal_na_enabled()` before the V3 branch. With `BALATRO_METAL_NA=1`, it rejects non-V3 launches before environment setup, model construction, or a manifest write.

Case 5 in `tests/test_v3_metal_nan.py:781-795` omits both `--policy` and `--ckpt-updates`. It checks `SystemExit`, the specific error, and the absence of `manifest.json`. I passed those arguments to `main()` with the output directory stubbed. Fresh launches, warm starts, and resumes all exited with the expected error. I found no new blockers against `3453cff3`. I ran no training or benchmarks.

VERDICT: PASS — 0 blockers
