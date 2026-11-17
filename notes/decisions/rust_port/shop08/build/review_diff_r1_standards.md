# shop08 diff review r1: Standards (3161179...HEAD, scripts native tests logs)

Read-only (git, grep, sed). The four `shop08_*.py` tool bodies were read only for docstrings, constants and deal guards.

## Hard violations

1. **Flag-off `results.json` changed** (`rust_shop_panel.py:216`). The rule is prereg item 6, `preregistration.md:412`: "flag-off rows and files byte-identical, A1". `run_job` now returns `**{k: [] for k in (*AO_STREAMS, *LH_STREAMS, *SWAP_STREAMS)}`, so every flag-off job gains `"swap_log": []` in `results.json` (dumped at line 433). `merge` (line 244) does the same through `STREAMS`. Fix: add the key only when `shop_swaps` is on, or record the exception.
2. **Stale module docstring** (`shop_head.py:7`). It still says `logit_i = shop_head(row_i, key emb, context)` and does not mention the `+ shop_swap_bias * SWAP_i` term or the width taken from the observation space. The docstring is the module's contract.

## Judgement calls

3. **Duplicated constant.** `MAX_INDEX = 32  # shop_view.N_ROWS` (shop_swap_rule.py) and `SWAP_MAX_INDEX = 32` (table.rs) are fixed numbers, not the cap. A `make_env(shop_cap=...)` other than 32 would split the rule from the head's rows. Assert cap == 32 when the flag is on.
4. **Duplicated Code.** Type 15 is defined four times: `SWAP_J_L` in shop.rs:33 and in table.rs:36, `SWAP_LEFT` in shop_swap_rule.py, and again in rust_shop_view.py, where it also sits between imports. `IDLE_LO, IDLE_HI = 15, 20` restates `IDLE_ACTION_TYPES` instead of importing it.
5. **Unexplained number.** `round(0.02 * a, 4)` (shop02_checks.py) copies `r_step` as a literal. The `--s2-noswap` option is missing from the module usage block.
6. **Primitive Obsession.** `self.swaps = shape[1] == N_FEATURES_SWAPS` infers the flag from the row width, so any future 63-column feature would gain the bias. Access to `swaps` is also inconsistent: `getattr(self, "swaps", ...)` in `head_parameters` and `_episode_end_info`, `self.swaps` everywhere else.
7. **Asymmetric guards.** Training (`SwapLayer.step_async`) raises when an idle or ineligible action is executed; evaluation does not.

## Checked, no finding

- **Flag-off mask, observation and identity.** Unchanged: the early return to `wrapper_mask`, 62 columns, no `shop_swap_bias`, `identity` and `arm_streams` gated on the flag.
- **New TensorBoard tags in every run.** These are `actions/SwapJokers*`, `run/agent_swaps` and `run/agent_steps_noswap`. Prereg item 5 (`:408`) and `:144` document them, and the existing tags are unchanged.
- **Fail-closed masks.** Neither route re-opens types 15-20, and `check_invariant` runs on both.
- **`untrunk`.** Accepts exactly one extra, TRAINABLE key.
- **The bias.** A policy parameter, not a reward term.
- **Calibration and acceptance deals.** They are confined to EVAL 797500-797519, and `check_deals` rejects panel deals.
