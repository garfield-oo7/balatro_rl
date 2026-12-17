# [Jackdaw 1.3.0 checkpoint 1 review](/Users/garfield007/.t3/worktrees/balatro_rl/a2-two-step-tarot-cfa6d62d2c14528c/notes/decisions/advisor/upgrade130_cp1_astra.md)

## Blockers for No-AO training and scoring

**Judgment at `d2a8184a`.** I found no blocker introduced by units 0–4 and no evidence of a native v3 regression among the 21 failures. Proceed with the build. Scoring still uses Python through `rust_shop_panel.run_job` at lines 434 and 535. Finish engine verification, the native adapter and the joker-order recorder before training.

**Risk on panel restart.** The worker accepts cached games before constructing the environment. Its identity uses wheel metadata and the Python Bell guard at lines 288–300, then compares that identity at line 490. Switching to native without changing the identity could reuse Python games or games missing the order check. Include the route, loaded module hash, jackdaw source commit, native guard and recorder setting in the native cache identity. Reject mismatches. Check the source commit and observation digest for the initial launch and every recovery. `v3_eval.copy_spec` currently accepts a missing digest.

## What the evidence covers

**Prove It Works.** I checked the actual imports in `py-j130`. The extension in this worktree hashes to `c30b17b9` and reports `8a26e59a`, matching the clean Cargo dependency checkout. The installed wheel is 1.3.0 and its local archive hashes to `8c0598e5`. Cargo points to `third_party/jackdaw`. The old `py-v3co` still pairs this same extension with a 0.2.3 wheel. Verify the job copy's own import paths and hashes before launch and resume.

Both Rust fixes look correct. `engine.rs:109` preserves tracing and clears play, discard and cash-out records, matching upstream `trace.rs:537–550`. Upstream `action.rs:259–287` now marks Aura as targeted and allows only editionless cards. `table.rs:217–228` keeps Aura out of generic enumeration and emits exactly those targets.

**Explain the Number.** I compared both golden files and both archived lossless dumps. The 440 matching native v3 records comprise two space definitions, 24 resets and 414 steps. The only differing array columns across the dumps were hand column 11, including terminal observations, and pack columns 0, 1, 2 and 8. The golden driver uses legacy reward, no visit cap and eight hand observation rows. Its vector records use v1. Exercise the actual v3 reward, visit cap and vector settings in the planned smoke.

V3 does change in the boss probes. Both `boss_diff_out.txt` and `bossF_diff_out.txt` report matching state lines but differences in the discard histogram and draw odds under Wheel, House, Mark and Fish, including Chicot. In Open mode, `public.rs:458–505,674–677` passes those values through except for Stone corrections. The owner accepted this. Upstream also removes sliced jokers before shuffling in `flow.rs:123–126`. A comparison with A2 cannot isolate the effect of removing AO.

## Triage and remaining work

- **11 old encoder checks.** Ten `test_shop09_native` cases expect v1 leaks and one `test_native_base` case compares old hand bytes. Scope skips to obsolete expectations. Preserve v2 checks and unaffected fixture columns. Re-pin both failing Rust fixtures narrowly.
- **Three Aura failures**, all Python. Two v2 cases and one v1 case failed. Keep both native boundary cases.
- **Six version assertions.** Four in `test_rs_first_campaign` and two in `test_rs_scripts`. Keep current provenance, manifest, folder and overwrite checks. Update the label to `ACTION_VERSION 3` as well as 1.3.0. Preserve historical pins.
- **One Mac test failure.** The command checked at `test_rs_first_campaign.py:370` exits 127 before checking the missing milestone. Its stub uses `/bin/true`, absent here. Use `/usr/bin/true` or resolve it dynamically. A version skip would hide this.
- Check the adapter against native blind, hand and terminal state. Replay orders on pre-play clones, verify identical games with recording on and off, and compare the shortcut with exhaustive search through six jokers. A2's launch template still specifies `ao1`, a 0.2.3 run root and a 500k checkpoint. Check the new recipe for arm V3, no scripted swaps, the 1.3.0 root and retention of 15M.

I used saved runs and read-only checks. I did not rebuild, reinstall, train or evaluate.
