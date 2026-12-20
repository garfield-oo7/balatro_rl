VERDICT: PASS (0 blockers)

Re-checked all three findings at `88a492b9`. Both targeted AMX tests passed.

1. The cache key includes the C++17 build flags. Clang passed with `-Werror=over-aligned`. The cached dylib calls `__ZnamSt11align_val_t` with 64-byte alignment for `HandPrep`. Ordinary arrays still use `__Znam`. The test's negative check misses that symbol because this Mac's `nm -u` prints bare names.
2. All 66 C++ and ctypes fields match in size and offset. Both actors rejected zero times NaN or either infinity in each of the five menu channels, with all-zero and partly sparse menus and both `use_gcd` settings. Restoring finite weights re-enabled zero-skipping. The refresh scan and flag checks add work. I did not measure their cost.
3. `results.md` and `STATE.md` distinguish evaluation from B2 rollout repeatability. The saved 1,000-game evaluation outputs match apart from timing. B1+B2 repeats and resume matched. Against the archive, action hashes first differed on shop-stress rollout 4 and 100M rollout 1. The largest 100M first-update parameter difference was `0.0003079027`.
