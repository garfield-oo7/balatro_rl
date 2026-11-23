# Round 30 plan amendment A1 (DRAFT, 23 Nov 2026): the reroll route moves from `native/` to a Python scripted step

Amends the frozen plan `notes/decisions/rust_port/round30_plan.md` v4 (sha256 8484b832...). Written by the Round 30
thread after the build child stopped before any edit (`round30/build_report.md` on branch
`t3/round30-build-implementation`, head 28e00b1f8; prototype `round30/build_stop/proto_reroll.{py,out}`). Takes
effect only after the Sol + Opus council passes it and a dated log row records its sha256.

## Why (facts, checked by the thread)
1. **Round 30's games never run on `native/`.** Every smoke, Stage A, Stage B and panel game is played by
   `rust_shop_panel.run_job` on the Python stack `make_env` -> `ShopActionsWrapper -> HandSummaryWrapper -> RunWrapper
   -> CompatGymEnv` over the jackdaw wheel (`rust_shop_panel.py:390-397`). On that stack the action table drops types 21
   and 22 in `compat_env.py:57` (`SKIPPED_TYPES`). `balatro_native` is imported only by the training scripts
   (`native_env.py`, `native_vec_env.py`, `train_ppo_baseline.py`, `late_starts.py`). A `native/` route is unreachable.
2. **Any `native/` or `V2_SOURCES` edit changes the obs v2 digest** (`public_view.digest()`, `public_view.py:438-460`,
   hashes `V2_SOURCES`, `compat_env.py` included, and every `native/crates/balatro_native/src/*.rs`). Plan section 11
   pins the digest (7d6e2895...) and 7.2 compares identities with the Round 29 archive. Section 4 and section 11 cannot
   both hold.
3. **Origin:** a facts-stage premise error. `round30/facts/trackD.md:152-156` (build item 6) and the
   `round30_f2_probe.py` docstring named the native table as the production route; F2 ran on a bare jackdaw `Game`.
   F2 items 1-5 (engine behaviour against the Lua) are unaffected.

## Changes
**A1.1 Section 4 is replaced by:**
"## 4. The scripted-only RerollBoss route (Python, outside `native/` and `V2_SOURCES`)
- The route lives in `scripts/dc_rule.py` (not a `V2_SOURCES` file). For one call it appends one
  `FactoredAction(action_type=21)` to the live `CompatGymEnv` action table, raises `_inner._max_steps` by 1, sets
  `RunWrapper.scripted`, and steps that index at the top of the job's wrapper stack, so the step passes every wrapper
  and recorder like any other action; the temporary entry is removed before the next action selection, and the table
  and mask are re-enumerated as after any step. The network's table, mask and observation schema are unchanged.
- **Pre-check, never a refused step.** The rule issues RerollBoss only when the engine's own mask allows it
  (`type_mask[21]`, from the engine's `can_reroll_boss`, `select.rs:132-138`) and 3.2's predicate holds (phase blind
  select, Boss on deck, Ante 8, listed boss shown, Director's Cut owned, not rerolled, dollars - 10 >= 0). A disagreement
  between the predicate and the engine mask is a DC-gate failure, logged; no refused action is sent through the stack
  (it would leave a crash capture).
- **No change to `native/` or any `V2_SOURCES` file; the obs v2 digest stays 7d6e2895...** The clean-clone regression
  and the native golden records are not needed (AGENTS.md tests rule: neither `native/` nor the observation code
  changes). The coordination with shop26 Stage C on `native/` is no longer needed.
- **Tests (block the smoke):** D1 `git diff` against the freeze head is empty for `native/` and every `V2_SOURCES`
  file, `public_view.digest()` equals 7d6e2895..., and control states are byte-identical on a fixed list (fixtures use
  only spent deals 980000-980999 and probe deal 988006, never 983000-985999 or 953000-955999); D2 at engine level on a
  bare jackdaw `Game`: refused at Small or Big on deck, outside blind select, without Director's Cut, below $10, and a
  second time in one ante, each leaving the state hash unchanged; and through the stack, the pre-check declines each of
  those states without stepping (no crash capture written, counters and caps unchanged); D3 on probe deal 988006 the
  Bell-to-Leaf fixture through the route (bypassing only the listed-boss condition) reproduces Track D's replica and the
  `'boss'` stream state; D4 after a reroll, played through the Boss blind's end, the Boss blind row carries the new
  `blind_key` and its normal target, and obs v2's blind-effect block at the next decision matches the new boss; D5 the
  cap boundary (a DC step at step 599 neither truncates nor consumes a cap slot; the next game in the worker has the
  normal cap); D6 after the reroll step the action table and mask equal a fresh enumeration from the same state, with
  no type-21 entry."

**A1.2 The last-action input (ruling).** `CompatGymEnv.step` passes the action type to `obs_compat.apply`
(`compat_env.py:253-254`); no observation has followed a type-21 step before. Ruling: allowed, as part of the
treatment, like any other out-of-round step. Test D7: on the 988006 fixture, the `obs_compat` state and the
observation after the reroll step equal those produced when the same state is reached and the next step is a
non-hand, non-redeem action at blind select, field by field except the blind-effect block (which must change to the new
boss) and the boss-dependent fields D4 names; any other difference is reported to the thread before the smoke.

**A1.3 The hidden bit (3.4) is implemented outside `V2_SOURCES`:** `dc_rule.py` zeroes the Director's Cut bit in the
observation the network reads, after the observation is built (a wrapper or hook in the DC arm only), so the digest is
unchanged.

**A1.4 Section 3.5:** "the live transition the panel stack uses" means A1.1's route; the AOV-style cap exemption and
Sol r2 B1's row invariant are unchanged. Live asserts in the DC arm on every reroll: D6's table and mask equality, and
the 3.5 counters.

**A1.5 Section 11:** "Files" drops `native/`; "Baseline integrity" reads: "no diff to `native/`, `lookahead_hand_rule.py`,
`lhf_rule.py`, `rust_baselines.py` or any `V2_SOURCES` file; the obs v2 (7d6e2895...), RR78 and LHF digests equal the
recorded ones; golden network states unchanged". Section 4's shop26 coordination sentence and section 12's "shared
`native/` change" risk are removed.

**A1.6 Smoke (7.1) adds:** no crash-capture file in any smoke output; D6's live assert passed on every reroll; the
Boss blind row of each rerolled game carries the selected boss and its normal target.

**A1.7 Disclosure:** the facts-stage premise error (Why, item 3) is disclosed in the Round 30 write-up and the
build report.

Nothing else changes: the rule, eligibility, prefix comparison, stop rules, sizing, verdict, routes and deal
permissions stay as frozen.
