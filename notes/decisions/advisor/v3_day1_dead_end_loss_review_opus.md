BLOCKERS: none

Review of 43088407 (tests) and bd5fff26 (fix) on v3-day1, blockers only. Opus 5.5, 13 Dec 2026. Read-only; small checks
on ~/.cache/jdvenvs/py-v3official (native module built from this worktree), 2 cores.

## 1. Both routes agree, batched path included
- Native `RunWrapperState::dead_end` (obscompat.rs:667-682) returns `(step+loss, true, false, info)` for
  `RewardMode::V3`, else `(step, false, true, info)`; `step_with` (native.rs:334-337) passes the tuple through.
  Python `RunWrapper.step` (balatro_wrappers.py:445-452) branches on `reward_mode == "v3"` the same way. Only two
  reward modes exist (`REWARD_TABLES` legacy/v3; `RewardMode` Legacy/V3), so the `_ =>` arm is exactly legacy.
- Wrappers above RunWrapper key on `terminated || truncated` (native.rs:358-369 score counters, shop/ref_overflow),
  so the episode-end info keys are unchanged by the flag swap. tests/test_v3_stuck_pack.py asserts `_strict` info
  equality across routes: 4 passed.
- Batched path: vector.rs:102 autoresets on `terminated || truncated`; native_vec_env.py:178 sets
  `TimeLimit.truncated = trunc and not term`; spectral_layer.py:285-287 the same. Checked live
  (~/.cache/v3day1/review2_vec_check.py, NativeVecEnv, obs v3, cap 30, action past the table):
  v3 -> r -1.0, done, TimeLimit.truncated False, terminal_observation present, run/dead_end present, run/won False;
  legacy -> r -0.02, done, TimeLimit.truncated True, rest the same. The other env is untouched.

## 2. Downstream (every reader of run/dead_end, TimeLimit.truncated, dead_ends, "truncated" in scripts/ grepped)
- sb3_contrib ppo_mask.py:250-258 bootstraps only when `TimeLimit.truncated` is True: a v3 dead end is now a true
  terminal with no bootstrap, the intended "loss" semantics. v3_policy.py and v3_train.py do not read the flag.
- JokerOrderLayer.step_wait (joker_order_layer.py:131-142) passes the inner vector's dones/infos through unchanged.
- shop02_checks S3 stop rule reads `balatro/truncations`, which never counted dead ends. late_starts.py:150 and
  round31_check/shop13_check only record or report; none is on the v3 training/eval path.
- Note for diagnostics only: the night-1 joker_layer.jsonl row showed `truncated: true` for the dead end; under v3
  it will be false, so find dead ends by `run/dead_end` / dead_ends.jsonl, not by that field.
- VecNormalize (norm_reward, train_ppo_baseline.py:1025) resets returns on `dones`; -1 is inside the clip. No issue.
- stats_callback (train_ppo_baseline.py:165-171): dead-end counter and dead_ends.jsonl key on `run/dead_end` in info,
  so they still count; truncations already excluded dead ends, and now TimeLimit.truncated is False anyway. The
  episode stats branch (`run/blinds_beaten`) is unchanged.
- joker_order_layer.py:231 / spectral_layer.py:190 `truncated` row field becomes False for v3 dead ends. Record only;
  no v3 reader uses it. AO1 scripted steps (`step_one_scripted`) always hit a valid SwapJokersLeft index, never a dead end.
- v3_train.py replay (:168-173) aborts on any `term or trunc` mid-replay, so the flag swap changes nothing.
- v3_eval.py:89 `end["truncated"]` becomes 0 (unused by `readout`); readout counts truncations from the recorder
  `outcome` and dead ends from `row["dead_end"]`. blind_recorder.py:152-166 checks `dead` before `trunc and not term`,
  so outcome stays `dead_end`. Win rate and blinds unaffected.

## 3. Legacy unchanged
- Python legacy branch is byte-identical to before; native `_ =>` arm reproduces the old `(step, false, true)`.
  `Rules::default()` is Legacy (native.rs:26-31), so O_fixtures.rs replay is unchanged. Live check above and
  `test_dead_end_under_the_legacy_reward_is_unchanged` (cap 30, legacy = Ablation A's rules) confirm -0.02, truncated.

## 4. Do the tests test the claim
- Yes for single-env routes: the observed Immolate route on both routes, reward/terminated/truncated pinned to
  (-1.0, True, False) under v3 and (-0.02, False, True) under legacy, info equal across routes, run/won False,
  run/dead_end record kept.
- Not covered by a test (not a blocker, verified live above): the NativeVecEnv path (TimeLimit.truncated False,
  terminal_observation). Under v3 step = 0, so the test cannot tell "step + loss" from "loss"; the code adds both on
  both routes, so this only matters if the v3 step term ever changes.
