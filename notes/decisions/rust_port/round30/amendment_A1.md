# Round 30 plan amendment A1 (IN EFFECT 23 Nov 2026; council PASS r2): the reroll route moves from `native/` to a Python scripted step

Amends the frozen plan `notes/decisions/rust_port/round30_plan.md` v4 (sha256 8484b832...). Written by the Round 30
thread after the build child stopped before any edit (`round30/build_report.md` on branch
`t3/round30-build-implementation`, head 28e00b1f8; prototype `round30/build_stop/proto_reroll.{py,out}`). Revised after council r1: Sol B1, B2 (texts verbatim) and Opus B1, B2 (the same two defects; Opus's D4 detail and D7b
added) and both seats' should-fix items. Takes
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
- **Pre-check (Sol A1 r1 B1, verbatim).** "Evaluate the frozen 3.2 predicate on the live state. If it is false,
  decline without stepping, even if the engine allows type 21. When 3.2 is true, require the live engine mask's
  `type_mask[21]`. A false engine flag in that case is a logged DC-gate failure and invalidates the smoke or stage. Send
  no action on a decline or failure." (The engine checks phase, money and voucher state only, `select.rs:132`; it does
  not check the blind on deck, the ante or the list, so a true engine flag with a false predicate is normal.)
- **No change to `native/` or any `V2_SOURCES` file; the obs v2 digest stays 7d6e2895...** The clean-clone regression
  and the native golden records are not needed (AGENTS.md tests rule: neither `native/` nor the observation code
  changes). Round 30 no longer changes `native/`. Its build and job heads must not include any `native/` change (shop26 Stage
  C's included) until Round 30 closes, because the obs v2 digest covers `native/`; the shop26 thread is told (Opus A1
  r1). The treatment-only hide hook of A1.3 is outside `V2_SOURCES` and `native/`, runs only in the DC arm, and leaves
  the control's observation code byte-identical, so it is not "the observation code changed" under the AGENTS.md tests
  rule.
- **Tests (block the smoke):** D1 `git diff f6b0baa46` (the v4 freeze) is empty for `native/` and every `V2_SOURCES`
  file, `public_view.digest()` equals 7d6e2895..., and control states are byte-identical on a fixed list (fixtures use
  only spent deals 980000-980999 and probe deal 988006, never 983000-985999 or 953000-955999); D2 (Sol A1 r1 B1, verbatim): "In the bare engine, require a refusal and identical state hash outside blind
  select, without either voucher, below $10 on Red Deck White Stake, and on a second reroll in the ante with Director's
  Cut alone and enough cash. Through the panel stack, require the production pre-check to decline those states, Small
  and Big on deck, a Boss before Ante 8, and an unlisted Ante 8 Boss. Include a true engine flag in the Small, Big,
  earlier-Boss and unlisted-Boss fixtures. Check that the decline leaves the game hash, table, mask, counters and cap
  unchanged and writes no crash capture. With the production predicate true, inject a false engine flag and require a
  logged gate failure with the same absence of step effects."; D3 on probe deal 988006 the
  Bell-to-Leaf fixture through the route (bypassing only the listed-boss condition) reproduces Track D's replica and the
  `'boss'` stream state; D4 (Sol A1 r1 B2, verbatim): "At the decision immediately after the reroll, confirm the phase is still blind select
  and the displayed Boss is the engine's replacement. Preserve the existing obs v2 timing there. After SelectBlind, use
  the first hand-play decision to check that the active blind key is the replacement, its target is normal for that
  boss, and the v2 blind-effect block has the values the encoder defines for the active blind. That block need not
  distinguish bosses that share the same encoding. Play through the blind's end and require the recorder's Ante 8 Boss
  row to carry the replacement key and normal target." Concretely (Opus A1 r1): at the first hand-play observation
  after SelectBlind, `global[122:130]` equals `obs_compat.blind_cols_of` of the new live blind (`global[18]` included);
  at blind select, between the reroll and SelectBlind, `[122:130]` still holds the last hand-play row (`ObsCompat`
  rule B), as in every game; D5 the
  cap boundary (a DC step at step 599 neither truncates nor consumes a cap slot, and the one remaining ordinary step
  after it is checked; the cap restoration is checked with the same environment `play_seed` reuses; `scripted` is
  restored in a `finally` block and unexpected errors propagate as a job failure); D6 after the reroll step the action table and mask equal a fresh enumeration from the same state, with
  no type-21 entry (an isolated enumeration, so the assertion leaves the live table RNG and mask cache alone;
  `CompatGymEnv._np_rng.bit_generator.state` unchanged across it)."

**A1.2 The last-action input (Sol A1 r1 B2, verbatim).** "Pass the actual type 21 to `ObsCompat.apply` in
production. **D7 (blocks the smoke).** On the 988006 fixture, replay the same real reroll from the same game and wrapper
state. In the reference run only, substitute `action_type=None` at the call to `ObsCompat.apply`. Keep both runs' engine
action, resulting state, prior compatibility state and input observation identical. Compare the resulting compatibility
state and final observation field by field without exceptions. This tests the last-action input while retaining the
reroll's actual cash and boss changes. Keep D4 as the separate test for observation timing and the selected boss."
**D7b (Opus A1 r1, blocks the smoke).** On the same fixture, the `ObsCompat` state (`_rec`, `_prev`, `_post_round`,
`_last_hand`, `_rr`, `_rr_read`, `_active`) after the reroll step equals its state just before it. The observation
after the reroll step equals the observation just before it in every key and field, except fields that follow from
the $10 debit. Unchanged by assertion: `global[6:10]`, `global[18]`, `global[122:130]`, `global[130:133]`, and every
non-global key other than joker rows. Each differing field must be attributed to the debit (for example `global[12]`
dollars, `[229]` interest, `[233]` money above the interest floor, or a cash-scaling joker's value columns); any other
difference is reported to the thread before the smoke. **The observation the network receives at the next decision is
the one the reroll step returned, after A1.3's hide** (AO's and RR's helpers discard the stepped observation,
`joker_order_rule.py:425`; a DC helper must not, because the network acts next).

**A1.3 The hidden bit (3.4) is implemented outside `V2_SOURCES`:** `dc_rule.py` zeroes the Director's Cut bit
(`global[94]`, `observation.rs:66, 714`) on a copy at the policy boundary in the DC arm only, so the digest is unchanged.
It applies outermost, so every network call reads the hidden bit (`model.predict`, `fbr.greedy_pair` and any other);
the column is found from the voucher order, not a literal; a test shows that with Director's Cut owned only that
column changes; `ExposureWrapper` (descriptive) sits below the hide and still counts the unhidden observation.
The set-bit diagnostic input differs from the policy input only at that index, uses the same effective mask, and leaves
the underlying observation and `isolation_state` unchanged (asserted). D1's control fixtures compare network input
bytes, the observation schema, the action table and the mask against the frozen reference.

**A1.4 Section 3.5:** "the live transition the panel stack uses" means A1.1's route; the AOV-style cap exemption and
Sol r2 B1's row invariant are unchanged. The play loop accounts for the reroll as for RR and AO steps
(`rust_scripted_shop.py:1745-1770`): `steps += 1` and `dc_steps += 1`, an executed-action row labelled `DC` with its
pre-action step, `trace` appended, and `obs`, `table`, `snap` and `mask` replaced before the next action selection.
`rw.scripted = False` and the removal of the temporary entry sit in a `finally`; `len(_action_table) < MAX_ACTIONS` is
asserted before appending. The reroll pre-check runs only in games where the DC rule bought Director's Cut. Live asserts in the DC arm on every reroll: D6's table and mask equality, and
the 3.5 counters.

**A1.5 Section 11:** "Files" drops `native/`; "Baseline integrity" reads: "no diff to `native/`, `lookahead_hand_rule.py`,
`lhf_rule.py`, `rust_baselines.py`, `obs_compat.py`, `blind_recorder.py`, `crash_capture.py` or any `V2_SOURCES` file; the obs v2 (7d6e2895...), RR78 and LHF digests equal the
recorded ones; golden network states unchanged". Section 4's shop26 sentence becomes A1.1's (no `native/` change may enter a Round 30 head until Round 30 closes);
section 12's "shared `native/` change" risk becomes "a `native/` change from another thread entering a Round 30 head
(D1 and the receipts refuse it)".

**A1.6 Smoke (7.1) adds:** each smoke run sets its own `BALATRO_CRASH_DIR` and that folder holds no capture file; D6's
live assert passed on every reroll; every smoke job exits without an exception; D4's timing checks live on every reroll (blind select shows the replacement; after
SelectBlind the active blind is the replacement at its normal target; the Ante 8 Boss row carries it).

**A1.7 Disclosure:** the facts-stage premise error (Why, item 3) is disclosed in the Round 30 write-up and the
build report.

Nothing else changes: the rule, eligibility, prefix comparison, stop rules, sizing, verdict, routes and deal
permissions stay as frozen.

**A1.8 Build brief:** the build brief is refreshed to A1 before the build resumes (no native edit, no native
clean-clone check; the A1.5 control golden-state gate and the frozen deal permissions stated explicitly).

**A1.9 Implementation clarifications (Sol A1 r2 should-fix, no change to any gate).** D4: at the first hand-play
decision, compare `global[list(obs_compat.BLIND_COLS)]` against `obs_compat.blind_cols_of(new_live_blind)` converted to
the observation dtype (nine values, `[18]` first, then `[122:130]`). D7 and D7b take independent snapshots
(`ObsCompat.apply` mutates the global array and can update `_rec` in place); D7b compares observations at the same
boundary before and after the step, then asserts separately that the next policy input is the post-step observation
with A1.3's hide applied. D6 compares like masks: the factored engine mask against a fresh engine enumeration, and the
flat policy mask (with wrapper restrictions) against a reference derived at that layer. A1.4's cleanup removes the
injected entry only if it is still present (a successful step already installs the new table).

**A1.10 Opus A1 r2 should-fix (no change to any gate).** A1.6: the replacement boss is read from
`round_resets.blind_choices.Boss` in the game state, never from the observation. A1.5's no-diff list compares against
`f6b0baa46` (the v4 freeze). Plan section 11's test list reads D1-D7b. The fixture rule (only spent deals
980000-980999 and probe deal 988006, never 983000-985999 or 953000-955999) covers every Round 30 test, not only D1.
D7b's checks also run live on every smoke reroll. D6's live check runs after A1.4's `finally`.

**Council:** r1 Sol DISAGREE and Opus DISAGREE (the same two defects), r2 Sol AGREE and Opus AGREE
(`advisor/round30_A1_{sol,opus}_r{1,2}.md`). A1.9 and A1.10 are the r2 should-fix items, applied after the r2 reviews.
