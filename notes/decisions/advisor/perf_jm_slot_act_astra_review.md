# Blocker review of the joker-move merge and slot activations

I checked merge `24afc3cb` and the working changes to `--slot-act` and `--log-interval` for failures that could invalidate screening results. I used read-only inspection and small synthetic probes. I ran no training, benchmarks, or panels.

## 1. AMX can choose a different action for leaky ReLU and SiLU

In `scripts/v3_eval_amx.cpp:246-266,384-436,483-498`, the evaluator computes `max_abs_h` only over legal slots. The later `max_raw_all_ub` still assumes every hidden value has magnitude at most one. Both leaky ReLU and SiLU can exceed that limit. SB3 normalizes logits over all actions before applying the mask. A large masked logit can round two distinct legal logits to a tie. The AMX guard then accepts the wrong winner without calling the canonical predictor.

I reproduced this with a single synthetic observation using the helpers in `tests/test_v3_slot_act.py`.

1. Use row 7 of `_make_hand_obs()`. Clear the mask and set its first 436 entries to `slot_head.layout_tables()[0][34, :, 0].bool()`. This models the Cerulean Bell forcing card 0, as in `native/crates/balatro_native/src/table.rs:417-423`.
2. Zero all five menus and set the first menu's slot 2 to 1. That slot is masked. Zero all policy parameters, then set `slot_head[0].weight[0, 67] = 131072`, `slot_head[2].weight[0, 0] = 1`, and `action_net.bias[8] = 0.002`.
3. With either `leaky_relu` or `silu`, deterministic `MaskablePPO.predict` returned 0. Both modes of `AMXEvalActor.predict_one` returned 8 with no fallback. The reported margin was 0.002 and the error bound was about 0.0000113. With `tanh`, all three returned 8.

This is a synthetic parity failure. It does not establish how often a trained model hits it. Bound the pre-mask normalization over every valid slot, including masked slots, or fall back to canonical prediction when that bound is unavailable. Include the forced-card case in the parity tests.

VERDICT: FAIL — 1 blocker

## Re-Check

Blocker 1 is closed. In `scripts/v3_eval_amx.cpp:249-346,509-529`, the normalization bound now covers every valid slot for leaky ReLU and SiLU, even when the mask excludes all of them. I found no new blocker in the evaluator or the regression test.

All 10 cases of `test_eval_amx_forced_card_masked_slot_premask_logsumexp_parity` passed. I also repeated the original probe with only action 8 biased. In both AMX modes, the error bound rose to 0.06251 for leaky ReLU and SiLU. The 0.002 margin triggered fallback and both returned SB3's action 0. The three bounded activations returned 8.

With only actions 499 and 500 legal and 500 biased by 0.002, both unbounded activations fell back to 499. With no valid slots, all five returned 500. A masked logit above the one-million cutoff triggered fallback. Masked NaN and both infinities in each menu triggered fallback and the same `ValueError` as SB3. These were synthetic checks only.

VERDICT: PASS — 0 blockers
