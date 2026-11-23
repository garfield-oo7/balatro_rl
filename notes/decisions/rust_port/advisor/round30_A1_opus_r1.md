# Round 30 amendment A1, council r1: Opus seat

Reviewer: Claude Opus 5.5 (fresh seat `opus`), 23 Nov 2026. Brief `round30/amendment_A1_brief.md` (sha256 e1d09990...,
checked). Reviewed: `round30/amendment_A1.md` (sha256 51ea31ed..., checked) against the frozen plan
`round30_plan.md` v4 (sha256 8484b832..., checked), the build report, the prototype (`build_stop/proto_reroll.{py,out}`,
read, not run) and the code at worktree head 62833e87b. No game was played and no file other than this one was written.

**Verdict: DISAGREE**

A1's direction is right. Both facts hold in the code, and a Python scripted step through the job's own wrapper stack
is the correct place for the route. Two sentences in A1 would give wrong gate results if the builder implemented them
as written. Each has replacement text below.

## The two facts, checked

1. **Round 30's games never reach `native/`: holds.** `rust_shop_panel.run_job` builds `make_env(**flags)`, then
   `ExposureWrapper` (v2), `CrashCaptureWrapper`, `BlindRecorder` and `HandEventWrapper` (`rust_shop_panel.py:390-397`), and
   calls `rss.play_seed` once per deal (`:417`). `CompatGymEnv._enumerate_actions` skips types 21 and 22
   (`compat_env.py:57`, `:278-280`). Only `native_vec_env.py`, `train_ppo_baseline.py`, `late_starts.py` and
   `native_env.py` import `balatro_native` (grep over `scripts/`). In `balatro_wrappers.py`, `crash_capture.py` and
   `public_view.py` the name appears only in comments.
2. **A `native/` or `V2_SOURCES` edit changes the obs v2 digest: holds.** `public_view.digest()` (`public_view.py:445-460`)
   hashes the `V2_SOURCES` files (`:438-439`, `compat_env.py` included) and every
   `native/crates/balatro_native/src/*.rs`. Recomputed at this head with `.cache/jdvenvs/py-rust023` on one core:
   `7d6e289596972040c4f5ca082a0321488bdee785b700c3f759ca685051e50357`, the pinned value. `git diff f6b0baa46 HEAD --
   native/ scripts/` is empty, and `origin/main..origin/shop26-build -- native/` has no commits.

The route also works mechanically. Every wrapper passes the action index through unchanged:
`ShopActionsWrapper.step` (`rust_shop_view.py`), `CrashCaptureWrapper.step` (`crash_capture.py:203-212`),
`BlindRecorder.step` (`blind_recorder.py:105-114`), `HandEventWrapper.step` (`rust_shop_panel.py:95-113`),
`HandSummaryWrapper.step` (`hand_features.py:323-334`; its memo reacts only to PlayHand, `rust_view.py:164-168`) and
`RunWrapper.step` (`balatro_wrappers.py:364-376`; with `scripted` set it skips the agent counters, and the reward is 0).
`CompatGymEnv.step` re-enumerates `_action_table` after every non-terminal step (`compat_env.py:247-250`), so the
appended entry disappears with the step. The engine's step bumps `_step_count` and truncates at `_max_steps`
(`jackdaw/env/balatro_env.py:235-243`), so `_max_steps += 1` is the right exemption. `play_seed` restores the cap per
game in its `finally` (`rust_scripted_shop.py:1550-1555`). A refusal under `on_refusal="raise"` raises before any state
or counter changes (`balatro_env.py:226-228`, `action.rs:474-479`). `run_job` and `pool.map` do not catch it
(`rust_shop_panel.py:302-443`, `:876`), so a refused DC step fails the whole job. Nothing passes it silently.

## Blocking items

### B1. The predicate-versus-mask check fails in both directions, so valid games would fail the DC gate (accounting)

A1.1 says: "A disagreement between the predicate and the engine mask is a DC-gate failure, logged". But the engine's
`can_reroll_boss` (`select.rs:132-138`; mask `legal.rs:258` and `mask.rs:163`; step `action.rs:474-479`) checks only
cash, ownership and `boss_rerolled`. It does not check the blind on deck, the ante or the boss shown (Track D says this too:
`trackD.md:155`, "the engine also allows Small or Big on deck"). So for a game that owns Director's Cut, the engine flag
is **true** at nearly every blind select after the purchase: every Small and Big select, the Boss selects of Antes
below 8, and an Ante 8 Boss select showing Leaf or Bell. The predicate is false at all of them. Read as written, every
buyer game that reaches a blind select after the purchase "disagrees" and fails the DC gate. Stage A would then end as
INVALID EVIDENCE on valid games. The check is meaningful in one direction only, because the predicate is a subset of
the engine condition (with `bankrupt_at` 0).

**Replacement text** (in A1.1, the "Pre-check" bullet, replacing the sentence quoted above):
"The predicate is a subset of the engine condition: whenever 3.2's predicate holds, `type_mask[21]` must be true.
A predicate that holds while `type_mask[21]` is false is a DC-gate failure, logged with the state, and no step is sent.
The engine flag true while the predicate is false is the normal case at a Director's Cut owner's other blind selects
(Small or Big on deck, the Boss of Antes 1-7, an unlisted boss shown at Ante 8). It is neither logged as a failure
nor counted."

### B2. D4 and D7 require the network's observation at blind select to show the new boss. The stack cannot do that without changing the observation (identity)

A1.2 (D7) says the observation after the reroll differs from its comparison "field by field except the blind-effect
block (which must change to the new boss)". A1.1 (D4) says "obs v2's blind-effect block at the next decision matches
the new boss". The next decision after the reroll is the SelectBlind decision, still at blind select. At blind select:

- `ObsCompat.apply` runs `_rebuild` in every out-of-round phase (`obs_compat.py:224-236`). `_rebuild` overwrites
  `global[18]` and `[122:130]` (`BLIND_COLS`, `:105`) with the **last hand-play row's** values (`:256-262`), here the
  beaten Big blind. The reroll does not touch that record.
- The base encoder's `[122:130]` describes the current blind only (`jackdaw/env/observation.py:33`). No `V2_SOURCES`
  file reads `round_resets.blind_choices` (grep). The jackdaw observation has no channel for the boss shown
  (`observation.rs`: no `blind_choices`; Track D: "no boss-key channel").

So at blind select the reroll leaves `[122:130]` as it was, and the boss shown is not in the network's input at all. D7
as written cannot pass. The fastest "fix" a builder could make is to write the new boss's effects into the DC arm's
observation in `dc_rule.py`, next to the A1.3 hide hook. That would feed the network an input it has never seen at
blind select and break "the network's table, mask and observation schema are unchanged". The new boss reaches the
observation only at the first hand-play state of the Boss blind, where `ObsCompat` passes the live blind through
(`obs_compat.py:205-209`).

There is a second, smaller defect in D7. Its reference ("the same state is reached and the next step is a non-hand,
non-redeem action at blind select") is a different action from a different state change (for example a SellJoker), so
it is not a clean control. The natural control is the observation just before the reroll, in the same phase.

**Replacement text, D4** (in A1.1's test list, replacing D4):
"D4 after a reroll, played through the Boss blind's end, the Boss blind row carries the new `blind_key` and its normal
target. At the first hand-play observation after SelectBlind, `global[122:130]` equals `obs_compat.blind_cols_of` of
the new live blind (`global[18]` included), not the original boss. At blind select, between the reroll and SelectBlind,
`[122:130]` still holds the last hand-play row (`ObsCompat` rule B), as in every game."

**Replacement text, D7** (in A1.2, replacing the sentence that begins "Test D7:"):
"Test D7: on the 988006 fixture, the `ObsCompat` state (`_rec`, `_prev`, `_post_round`, `_last_hand`, `_rr`,
`_rr_read`, `_active`) after the reroll step equals its state just before it. The observation after the reroll step
equals the observation just before it in every key and field, except fields that follow from the $10 debit.
Unchanged by assertion: `global[6:10]`, `global[18]`, `global[122:130]`, `global[130:133]`, and every non-global key
other than joker rows. Each differing field must be attributed to the debit, for example `global[12]` dollars,
`[229]` interest, `[233]` money above the interest floor, or a cash-scaling joker's value columns. Any other
difference is reported to the thread before the smoke. The observation the network receives at the next decision is
the one the reroll step returned, after A1.3's hide."

The last sentence matters. AO's and RR's helpers discard the stepped observation
(`joker_order_rule.py:425`, `_, _, term, trunc, info = env.step(a)`). They can do that only because NextRound is then
re-resolved without a policy call. After a DC reroll, the network acts next (SelectBlind, or a sale or a consumable at
blind select). A helper copied from AO would hand the network the stale pre-reroll observation, $10 out of date.
Plan 3.5 already says the observation is refreshed. D7 makes that testable.

## Should-fix (not blocking)

1. **D2's engine half is false for Small or Big on deck.** On a bare `Game` the engine **accepts** RerollBoss at
   Small or Big on deck when Director's Cut is owned, cash is at least $10 and `boss_rerolled` is false
   (`action.rs:474-479` requires only `BlindSelect` and `can_reroll_boss`). That D2 test fails at the build. It gives
   no wrong result, so this is not blocking. Replacement for D2's first clause: "D2 at engine level on a bare jackdaw
   `Game`: refused outside blind select, without Director's Cut, below $10, and a second time in one ante, each
   leaving the state hash unchanged. At Small or Big on deck with Director's Cut and $10 the engine *accepts* (flag 21
   true), so there the pre-check is the only guard. Through the stack, the pre-check declines each of those states
   **and** the Small-on-deck and Big-on-deck states at Ante 8 with a listed boss shown, without stepping (counters,
   caps, `_action_table` and state hash unchanged; no new file in `crash_capture.capture_dir()`)."
2. **A1.6's crash-capture check looks in the wrong place.** Captures go to `capture_dir()` = `$BALATRO_CRASH_DIR` or
   `<repo>/logs/crash_capture` (`crash_capture.py:52-53`), not to the smoke output. The capturing exception also
   kills the job. Reword: "no new file in `capture_dir()` during the smoke (or set `BALATRO_CRASH_DIR` to a
   per-smoke folder and require it empty), and every smoke job exits without an exception".
3. **The shop26 sentence.** A1.1 says the coordination with shop26 Stage C on `native/` "is no longer needed". The
   reverse now holds: the pinned digest covers `native/crates/balatro_native/src/*.rs`, so no Round 30 build or job
   head may include shop26's planned `native/` change (`step_one_scripted`) until Round 30 closes. Reword: "Round 30
   no longer changes `native/`. Its build and job heads must not include any `native/` change (shop26 Stage C's
   included) until Round 30 closes, because the obs v2 digest covers `native/`. The shop26 thread is told." D1 and the
   receipts would catch a violation, but telling shop26 avoids a failed launch.
4. **Wire the reroll into the play loop explicitly.** A1 says where the step runs (the top of the stack) but not how
   the loop accounts for it. In the RR/AO pattern (`rust_scripted_shop.py:1745-1770`) the loop does `steps += n`,
   appends to `trace`, writes the event, and re-reads `table`, `snap` and `mask` afterwards. State that the DC reroll
   does the same: `steps += 1` and `dc_steps += 1`, an executed-action row labelled `DC` with its pre-action step,
   `trace` appended, and `obs`, `table` and `mask` replaced before the next action selection. The 3.5 row invariant
   would catch a missed `steps`, but the event and trace rows have no such check.
5. **Exception paths.** Put `rw.scripted = False` and the removal of the temporary entry in a `finally`, as the
   prototype does for `scripted`. Assert `len(_action_table) < MAX_ACTIONS` before appending (always true at blind
   select, but the index must stay inside `Discrete(640)` and `_MASK_TABLE`).
6. **D6: also pin the table generator.** Add "`CompatGymEnv._np_rng.bit_generator.state` is unchanged across the
   reroll step's enumeration". No draws happen at blind select (no card combos; whole-table subsampling only above
   `MAX_ACTIONS`), and this makes the extra enumeration provably free of side effects.
7. **A1.3's hide: name where it applies.** Apply it outermost, so every network call reads the hidden bit: the
   ordinary `model.predict`, `fbr.greedy_pair` and any other call. Find the column from the voucher order, not a
   literal. Test that, with Director's Cut owned, only that column changes. Say that `ExposureWrapper`
   (descriptive) sits below the hide and still counts the unhidden observation.
8. **Baseline integrity: add `obs_compat.py`.** It shapes the network's base observation but is not in `V2_SOURCES`,
   so the digest does not protect it. Add it, together with `blind_recorder.py` and `crash_capture.py`, to A1.5's
   no-diff list. The 7.2 control rerun would catch a change anyway, but this list is checked earlier.
9. **D1's "freeze head".** Name the commit: `f6b0baa46` (the v4 freeze). `git diff f6b0baa46 HEAD -- native/ scripts/`
   is empty today.
10. **Gate the hook on ownership.** Evaluate the reroll pre-check only in games where the DC rule bought Director's
    Cut. Treatment games that never buy then run no new reads, which keeps the skip and screen checks (end-to-end
    equality with control) easy to read. The checks verify it anyway.
11. **Clean-clone rule.** One line on why A1.3's treatment-only hide hook does not count as "the observation code
    changed" under the AGENTS.md tests rule: it is outside `V2_SOURCES` and `native/`, it runs only in the DC arm, and
    the control's observation code is byte-identical.

## A1.2's ruling on the last-action input: correct

`obs_compat.apply(..., action_type=21)` at blind select changes nothing. `_reroll_rule` takes the
`phase != HAND, != game_over` branch, which sets `_rr` and `_rr_read` to `None` and `False`. They already hold those
values at blind select. In `apply`, `_last_hand` is `None`, and the H rule adds `hands - prev[1]` and
`discards - prev[2]`, both 0 (the reroll changes neither). `_prev` is rewritten with the same tuple, and
`_post_round` is already `False` (`obs_compat.py:199-255`). So "allowed, as part of the treatment" is safe. B2's D7
text makes this an equality test.

## A1.4, A1.5, A1.7

A1.4 is consistent with 3.5 and the Sol r2 B1 invariant (the reroll is a scripted step outside the cap with its own
`dc_steps` term; `RunWrapper._agent_steps` does not move, as the prototype shows: 93 to 93). A1.5's wording is right
apart from should-fix 8. A1.7 is right.

## What I could not check

- B2 comes from reading the code. No observation was produced after a real reroll. The prototype printed only the
  observation's keys.
- I read the engine source in the `jackdaw-wt/score-api-023` checkout (label "0.2.3+scoreapi.597d581"), not the
  installed wheel's compiled code. The wheel's behaviour on 988006 agrees with it (prototype: flag 21 true at the
  Ante 8 Boss select; Track D F2 items 1-4).
- The D3 and D5 fixtures were not exercised. D5's step-599 state needs a constructed fixture.
- I did not open `rust_shop_state.snapshot_of` or `ShopController.observe`, so whether a second blind-select state in
  a row (after the reroll) moves any visit counter is inferred only from the fact that sales and consumable use at
  blind select already produce such states.
