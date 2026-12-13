BLOCKERS: none

Review of 253c8ff0 (tests) and b4b9e215 (fix), v3 visit cap in a pack that cannot be skipped. Opus 5.5, read-only,
13 Dec 2026. Checks run on ~/.cache/jdvenvs/py-v3official (native module built from this head), 2 cores.

## 1. Do the two routes agree?

Yes. Both keep `mask & is_exit` only if one entry survives, else return the mask unchanged
(`scripts/balatro_wrappers.py:321`, `native/crates/balatro_native/src/table.rs:313-321`). The fix does not touch the
counters (`_count_visit` balatro_wrappers.py:305-311, `before_step` obscompat.rs:549-557). The training vec route
calls the same function (`vector.rs:114` maps `NativeEnv::action_masks`; `visit_cap_mask` has one caller).
Evidence: two directed checks at cap 1 in a stuck Mega Arcana compared masks and `agent_steps, visit_actions,
forced_exits` on both routes after every step: all equal. (a) Sell, pick Hermit, pick Judgement: the pack closes to
blind_select and visit_actions resets to 0. (b) 2 jokers + Hermit and Death held: legal types after the cap binds are
{9, 10, 11, 14} (sell joker, sell consumable, use, pick), never an idle type 15-20. Sell, sell, sell, pick, then the
table is empty: the existing dead end. Tests: `test_v3_stuck_pack.py` 3 passed; `test_v3_reward.py` (14) plus
`test_v3_parity.py` cap_binds and legacy_reward_with_cap: 16 passed.

## 2. New failures?

None. Wherever the old code did not raise, the new mask is bit-identical (both return `mask & keep` when non-empty).
Where it raised, the new mask equals the mask that state gives with `visit_actions < cap`. So the fix adds no
(state, mask) pair that an uncapped visit does not already reach, and `max_steps` bounds it as before.
- v1/v2: unchanged. The cap runs only with `shop_visit_cap` set (`Rules::capped`, `_capped`).
- All-false mask with a non-empty table: not possible. The uncapped mask is all-false only for an empty table, which
  is the existing dead end.
- Masked action executed: no. Every entry in the returned mask is a legal engine action.

## 3. Anything relying on the old error?

No. Nothing catches it: no `except RuntimeError`/`ObsError` around `action_masks` in the trainer, `v3_eval.py`,
`native_env.py` or the joker layers. A full grep of `scripts/` and `tests/` for `visit_actions`, `_capped(` and
`_cap_mask` finds no consumer that assumes a capped visit has an exit-only mask. The only test of the error was the
Rust unit test, and that is updated. Docs only (not blockers): `notes/decisions/v3/build_plan.md:119-121` still
states the cap with no exception. The new test's docstring cites `notes/decisions/v3/day1_dead_end.md`, which does
not exist at this head.

## 4. Do the tests test the claim?

Yes. `test_capped_visit_in_an_unskippable_pack_keeps_the_uncapped_mask` would fail on the old code on both routes:
after the sell, `_same` and native `action_masks` both raise. On its own it cannot tell "native never capped" from
"native fell back", because the masks are the same there. `test_capped_visit_with_a_legal_skip_still_keeps_only_the_skip`
and the parity tests (which compare native `visit_actions`) close that gap.

## Non-blocking notes
- Past the cap in a stuck pack, the agent's moves are not recorded in any metric (forced_exits counts only shop
  NextRounds). This does not affect correctness.
- Already on the base: a stuck pack with no usable pick leaves the agent only sell/use moves until the table is
  empty (a dead end). That comes from jackdaw's `can_skip_booster`, capped or not.
- I did not run the Rust unit test (cargo would write `target/` into the worktree). Its updated assertions match the
  new function, and the Python tests above run both branches through the built module.
