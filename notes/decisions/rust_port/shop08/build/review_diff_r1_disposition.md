# shop08 diff review r1: disposition

The review covered `3161179...46f3647` (`review_diff_r1_standards.md`, `review_diff_r1_spec.md`). Every fix below was
tested on the Mac dev clone with the dev module venv. The shop08 suites, `test_shop01c_primary_suffix`,
`test_shop03_checks` and `test_native_O_ref` give 219 passed. The full-suite result is in the campaign-log row.

## Standards

| # | Finding | Disposition |
|---|---|---|
| 1 | Flag-off `results.json` gains `"swap_log": []` | Fixed. `rust_shop_panel.run_job` adds `swap_log` only through `arm_streams` when the flag is on, and `merge_chunks` keeps it only when present. Flag-off files are byte-identical again; the formal A1 rerun on the acceptance module checks this. |
| 2 | Stale `shop_head.py` docstring | Fixed. It now states the width comes from the observation space, and gives the `+ shop_swap_bias * SWAP_i` term (63-column spaces only). |
| 3 | `MAX_INDEX = 32` duplicates the shop cap | Fixed by assertion. `evaluate.make_env` and `native_env` assert 32 shop rows when `shop_swaps` is on. |
| 4 | Type 15 and idle range 15-20 defined in several places | Kept. The Rust and Python routes cannot share a constant. `tests/test_shop08_rule.py` and `test_shop08_check.py` pin the Python copies to each other and to the action table. |
| 5 | `0.02` literal; `--s2-noswap` missing from usage | Fixed. `SWAP_STEP_COST = 0.02` is named after `RunWrapper.r_step`, and the usage block lists `--s2-noswap`. |
| 6 | Flag inferred from width 63 | Kept. 63 columns exist only under `shop_swaps` (`shop_view.n_features`), and `untrunk` accepts exactly the one scalar. A future 63-column feature would have to change `n_features`, which the pin tests catch. |
| 7 | Evaluation route has no executed-action guard | Fixed. `RunWrapper._took_swap` raises `SwapMaskError` on an executed idle type (15-20) that the rule does not allow. |

## Spec

| # | Finding | Disposition |
|---|---|---|
| 1 | AM1 f8: scalar not logged with the gate readouts | Fixed. The `stop` readout carries `swap/bias`, read from the checkpoint. The trainer logs `swap/bias` every rollout. |
| 2 | Plan 4 T early-warning signs not computed | Fixed. The `stop` readout gives `swap_share_of_shop_actions` (agent swaps over agent shop actions, `SHOP_ACTION_NAMES`), `undo_share_of_swaps` and `early_warning` (the sign or signs that fired). These are readouts only and not stop rules, as the plan says. Approximation, disclosed: the shop-action denominator counts `UseConsumable` in all phases. |
| 3 | Swap reward cost not a TensorBoard record | Disclosed. It appears in the gate readout (`swap_reward_cost` = 0.02 x agent swaps) and can be derived from `run/agent_swaps`. |
| 4 | V2 "0 swaps at index 32 or more" only inferred | Fixed. The swap log has an `index` column (the table index of the action taken). `shop08_check` V2 fails a treatment row whose index is missing or at least `MAX_INDEX` (32), with two new mutation tests. |
| 5 | A5 idle-only fallback not exercised on the SwapLayer route | Disclosed. It is covered by synthetic tables (Python rule), the cargo unit test `swap_mask_rules` (Rust) and SwapLayer's error mapping. No reachable shop state with only idle entries was found to drive it end to end. |
| 6 | `swap_over_cap` counted after AO's scripted steps | Fixed. `RunWrapper._observe_swaps` reads over-cap entries only on states reached by an agent step or a reset. Scripted states still advance the visit counter. AO-on and AO-off cells now count alike, as on the training route, which has no scripted steps. The count remains per state reached (one state per agent decision), as the plan's "each excluded entry is counted" reads. The A5 parity harness now uses the same rule. |
| 7 | Python rule reads the table prefix, not `env.action_masks()` | Fixed by assertion. Under the flag, `RunWrapper.action_masks` asserts that the engine's raw mask equals the table prefix, and raises `SwapMaskError` with the deal and step if it does not. |

The benign scope items in (b) stay as they are. The panel-play assert makes a mid-panel disagreement an incomplete,
INVALID panel, which is the intended fail-closed outcome.
