# Round 30 build report: STOPPED before any edit (plan section 4 cannot be met as written)

Build child (Opus 5.5, high, pstack poteto-mode), branch `t3/round30-build-implementation`, 23 Nov 2026 09:05 SGT
(01:05 UTC). Goal: build everything the frozen Round 30 plan needs before its code review and smoke
(`build_brief.md`). Result: **no build edit was made.** The brief says a plan rule the code cannot meet is a stop and
a report to the thread. Plan section 4 is such a rule. This report gives the evidence and the options. The choice of
fix is the council's.

## Checks that passed before the stop
- Plan `round30_plan.md` v4 sha256 `8484b832378d457716ec7322639f768cb6d87efd602bf3011dd0f0c02a8f1280`: matches.
- The worktree started at `60dd6144a`, one commit behind `origin/round30`. It was fast-forwarded to `0ad0c2630`
  ("Round 30: build and rescan briefs"), which holds the brief.
- shop26 has not changed `native/`. `git log origin/main..origin/shop26-build -- native/` is empty (the only `shop26*`
  remote branch). The newest `native/` commit on `origin/jackdaw-rust-upgrade` is `718fa868b` (shop09, 13 Nov).
- `public_view.digest()` at this head is `7d6e289596972040c4f5ca082a0321488bdee785b700c3f759ca685051e50357`, the
  frozen obs v2 digest (`shop10_check.py:128`).

## The stop: two facts the plan's section 4 contradicts

### Fact 1. Round 30's games never run on `native/`
Plan section 4 places the scripted RerollBoss in `native/` because `native/crates/balatro_native/src/table.rs:33-34`
drops action types 21 and 22. That crate is the **training** route (`native_env.py`, `native_vec_env.py`,
`train_ppo_baseline.py --native`). The panel route that plays every smoke, Stage A, Stage B and panel game is the
Python stack:

- `rust_shop_panel.run_job` builds `evaluate.make_env(**flags)` (`rust_shop_panel.py:390`), then `ExposureWrapper`,
  `CrashCaptureWrapper`, `BlindRecorder` and `HandEventWrapper` (`:391-397`).
- For `shop13c_s1+ov2` (flags `honest_menu, discard_menu, actions=640, shop_actions, obs_version=v2`) the stack is
  `ShopActionsWrapper → HandSummaryWrapper → RunWrapper → CompatGymEnv`. `CompatGymEnv` subclasses jackdaw's
  `BalatroGymnasiumEnv`, and its `_inner` is jackdaw's `BalatroEnvironment` over the jackdaw wheel's `_core.Game`.
- The table that drops types 21 and 22 on this route is `compat_env.py` `SKIPPED_TYPES` (edit (a), `compat_env.py:11`,
  `:276`). `table.rs` mirrors it for training.
- Static evidence: no module on the panel path imports `balatro_native`. The grep covered `rust_shop_panel.py`,
  `rust_scripted_shop.py`, `blind_recorder.py`, `crash_capture.py`, `hand_features.py`, `rust_shop_view.py`,
  `compat_env.py`, `balatro_wrappers.py`, `evaluate.py`, `obs_exposure.py` and `public_view.py`. The only hits are
  comments.
- Dynamic evidence: `make_env(**flags)` for `shop13c_s1+ov2`, reset on probe deal 988006 and stepped 30 times, leaves
  `[m for m in sys.modules if m.startswith("balatro_native")]` empty. Limit: this ran on bare `make_env`, not the
  full `run_job` stack. The prototype below ran the full stack and also needed no `balatro_native`.

A RerollBoss entry added to `native/` would therefore never be reachable by a Round 30 game. It also cannot be "the
live transition the panel stack uses" (plan 3.5).

### Fact 2. Any `native/` source change breaks the obs v2 digest the plan pins
`public_view.digest()` hashes every `V2_SOURCES` file **and every `native/crates/balatro_native/src/*.rs` file**
(`public_view.py:438-460`). Every v2 identity block records it (`rust_shop_panel.py:265-272`, `"v2_digest":
pv.digest()`). Plan section 11 requires "obs v2, RR78 and LHF digests equal the recorded ones" as a baseline-integrity
gate before the smoke, and the 7.2 control rerun compares the identity of played references end to end. So:

- an edit to any `.rs` file under `native/crates/balatro_native/src/` changes the digest and fails the section 11
  gate and the identity checks;
- an edit to `compat_env.py`, `balatro_wrappers.py`, `evaluate.py` or any other `V2_SOURCES` file does the same.

Section 4 (a `native/` change) and section 11 (the obs v2 digest unchanged) cannot both hold.

### Where the premise came from
The premise is a facts-stage error, not a build choice. `round30/facts/trackD.md:152-156` (build item 6) and the
`round30_f2_probe.py` docstring both say the production route is the native table ("No production route can issue
RerollBoss (the native table drops action type 21)"). F2 ran on a raw jackdaw `Game`, so it never met the panel's
wrapper stack.

## A route that meets the plan's intent without touching `native/` or `V2_SOURCES` (prototype, unreviewed)
`build_stop/proto_reroll.py` (output in `build_stop/proto_reroll.out`) is a timeboxed scratch run on probe deal 988006
only. It builds the `run_job` stack (`make_env` + `ExposureWrapper` + `CrashCaptureWrapper` + `BlindRecorder` +
`HandEventWrapper`, `record_step` on). It wins each blind with `debug_set("chips")` as `round30_f2_probe.py` does,
sets cash with `debug_set("money", 60)` at each `round_eval`, redeems the deal's own Director's Cut through its
RedeemVoucher table index (Ante 4), and stops at the Ante 8 Boss select. Then it issues one scripted RerollBoss. It
appends one `FactoredAction(action_type=21)` to `CompatGymEnv._action_table` for this single call, raises
`_inner._max_steps` by 1, sets `RunWrapper.scripted`, and calls `env.step(index)` at the **top** of the job's stack.

Measured on that one fixture:

| Check | Result |
|---|---|
| `native/` or `V2_SOURCES` diff | none (the code would live in `dc_rule.py`, outside `V2_SOURCES`) |
| Engine type flag 21 before / after | True / False (the engine's own `can_reroll_boss`) |
| Boss shown | `bl_final_bell` → `bl_final_leaf` (Track D's Bell-to-Leaf on 988006) |
| Cash | $72 → $62 (one $10 debit) |
| `boss_rerolled` | False → True |
| Engine `_step_count` / cap | 93 → 94 / 600 → 601 (AOV-style exemption) |
| `RunWrapper._agent_steps` | 93 → 93 (scripted, not an agent step) |
| `HandEventWrapper.n_steps` (play loop count) | 93 → 94 |
| Reward, term, trunc | 0.0, False, False |
| Table and mask after the step | equal to the pre-step table and mask, no type-21 entry, equal to a fresh `_enumerate_actions` on a saved RNG state |
| Live blind after SelectBlind | `bl_final_leaf` |

What the prototype does **not** settle (each needs a test or a council ruling):

1. **The last-action input.** `CompatGymEnv.step` calls `obs_compat.apply(..., action_type=21)`
   (`compat_env.py:253-254`). Reading `obs_compat.py:199-255`, type 21 at blind select only reaches `_reroll_rule`'s
   reset branch (`phase != HAND`) and the `action_type != REDEEM_VOUCHER` test, so it should act like any other
   out-of-round step. This is inferred, not tested. No observation has followed a type-21 step before, so the council
   may want an explicit ruling, as it gave for the hidden bit in 3.4.
2. **Refusals.** `CrashCaptureWrapper.step` writes a capture file on any exception (`crash_capture.py:204-212`). A
   refused RerollBoss sent through the stack would leave a capture file. D2 would then need a pre-check on the engine
   mask (`ce.last_mask.type_mask[21]` plus the production predicate) before the step, so a refusal never reaches the
   engine. Not exercised: the prototype sent no refused action through the stack.
3. **The Boss blind row.** The recorder writes the Boss row at blind end. The prototype stopped after SelectBlind, so
   D4's "next blind row carries the new `blind_key` and its normal target" was not checked. The live blind key was.
4. **Table-RNG draws.** At blind select the table has no card combos, so enumeration draws nothing from `_np_rng`. The
   prototype confirmed equality on this one state only.

## Options for the council (no pick made here)
- **A. Python-side scripted step in `dc_rule.py`** (the prototype's shape): amend section 4 to place the route in the
  panel's Python stack outside `V2_SOURCES`. Under this option D1 becomes "the network's table, mask and obs schema
  unchanged; no diff to `native/` or `V2_SOURCES`; obs v2 digest unchanged". D2 refusals are pre-checked on the engine
  mask. D3-D5 stay. The clean-clone regression drops, because `native/` and the observation code do not change
  (AGENTS.md tests rule). The 7.2 control rerun still proves the control path end to end.
- **B. Edit `compat_env.py` (a `V2_SOURCES` file)** to add a scripted entry point. This changes the obs v2 digest, so
  every Round 30 identity would differ from Round 29's archive. The section 11 digest gate and the 7.2 identity
  comparisons would need an amendment that re-pins the digest.
- **C. Keep section 4 as written (`native/`).** Not workable: Round 30 games never reach `native/` (fact 1), and the
  digest changes (fact 2).

## Work items and the stop
Items whose text the amendment rewrites: 1 (route, D1-D5, clean-clone and golden records), part of 3 (3.5 accounting
of the reroll step and its cap handling), and the section 11 integrity wording. The other items do not depend on
where the route lives: 2 except the reroll call (predicate, purchase, Retcon mask, hidden bit and diagnostic,
logging), the rest of 3 (ARMS entry, constants, permission checks), 4 (panel routes), 5 (substitutions, boss list for
983000-985999), 6 (finalization), 7 (checker), 8 except D1-D5, and 9 (committed inputs). None was started.

## Tests
None run. No production code changed. The prototype ran on probe deal 988006 only. No game was played on
983000-985999 or 953000-955999, nothing was trained, and nothing outside this branch's new files was written or
deleted.
