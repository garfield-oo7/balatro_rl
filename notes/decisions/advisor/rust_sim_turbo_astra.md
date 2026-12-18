# Rust simulator review for parity and overnight use

**BLOCKERS FOUND**

I reviewed the native diff against `692c4959` and verified that P11 matches the local jackdaw commit `8cd5424` by patch ID. I used the existing Python extension for the two snapshot checks below. Both use `NativeEnv(actions=2304, discard_menu=True, shop_actions=True, obs_version="v3", reward_mode="v3", shop_visit_cap=30)` with the default seed prefix. These are injected states. I did not establish that an ordinary deal produces either one.

1. **A failed shop encoding contaminates later episodes.** In `native/crates/balatro_native/src/shop.rs:1355-1365`, the encoder clears the old dirty ranges and sets their lengths to zero. At line 1396, `fill_row_gs` can return an error after writing part of a row. Earlier rows and references have already been written. Lines 1419-1420 record the new lengths only on success, so a reset skips the cleanup.

   I saved the observation from `reset(1)`, called `step(0)`, set `blind.chips` to 1 in the snapshot, injected it, and called `step(0)` twice. In the shop I set `areas.shop_jokers[1].stickers.perishable` to true and left `perish_tally` null. Injection raised `UnsupportedError` at `shop.rs:1041`. The next two calls to `reset(1)` both returned nonzero `shop_base` and `shop_refs`. The original reset had zeros in both. The stale reference floats at indices 0, 4 and 8 were 1, 2 and 3.

   Record each dirty end before writing the row or reference. Alternatively, mark the full buffers dirty before the first fallible write and narrow the ranges on success. Compare the reset bytes after this error with a fresh environment.

2. **Scoring can erase a forced selection and skip validation on later draws.** P11 checks only the current hand at `crates/jackdaw-core/src/scoring.rs:189-195`. Both undo paths call `clear_forced_selection` at `action.rs:492` and `action.rs:556`. That clears flags across all playing areas at `area.rs:1930-1946`. Neither restore block at `action.rs:507-514` or `action.rs:570-577` restores those card fields. The discard scorer also reuses the original plan after changing the hand at `native/crates/balatro_native/src/bounds.rs:559-560,590,606`. A forced card in the deck can therefore lose its flag before a draw or enter the hand without the required selection check.

   In a fresh environment I called `reset(1)`, then `step(0)`. I set the snapshot's `blind.key` to `bl_flint`, `blind.boss` to true and `areas.deck[0].ability.forced_selection` to true. Injection returned a discard menu. In a second fresh environment the same edit with an unused modifier `{"review_noop": true}` forced the validated path and raised `IllegalActionError("the forced card (Cerulean Bell) must be selected")`. Both paths succeeded without the forced flag.

   Exclude boards with any forced playing card from both undo paths and the cached discard plan. Route those draws through the existing per-draw scorer so it applies the Bell rules after the hand changes. Check that an undo leaves the canonical snapshot unchanged.

3. **The standard job build cannot reproduce the reviewed engine.** `native/crates/balatro_native/src/bounds.rs:35` unconditionally imports `ScorePlan`. The checkout selected by `native/fetch_jackdaw.sh:12,27` lacks that type and the P11 methods. With the patches installed, the module still reports `8a26e59a` at `native/crates/balatro_native/src/py.rs:674`, while the actual checkout is `8cd5424`. I ran `test_the_clone_is_at_jackdaw_sha_and_clean` directly and reproduced the assertion failure at `tests/test_jackdaw_pin.py:30`. The No-AO prelaunch check also rejects that checkout at `notes/decisions/v3/noao_baseline/prelaunch_check.sh:44-45`.

   Keep the standard build compatible with the pinned engine by gating the fork-dependent code behind an opt-in build feature. For a turbo launch, provide a reproducible patched checkout and verify its actual revision or tree hash in the module, manifest and launch checks. Keep the existing baseline pin intact.
