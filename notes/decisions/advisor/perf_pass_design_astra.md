# Performance pass design review

**BLOCKERS** at `f1009eb2`. The goal is to speed up the No-AO baseline while preserving decisions, Package A weights, and exact continuation after a stop. References to `design.md` mean `notes/decisions/v3/perf_pass/design.md`. Library paths are relative to `py-j130/lib/python3.13/site-packages`. I used CPU tensor diagnostics with at most two threads. I ran no training or game evaluations.

## 1. A3 changes the menu gradient

`design.md:80` shortens the operation at `scripts/scored_menu.py:70-79`. Its backward pass sums contributions to each shared menu weight across decisions and actions. Removing zero rows changes float32 reduction order.

I reproduced this with Torch 2.14.1, two threads and `manual_seed(1)`. Start with zeros of shape `(2048, 2304, 5)`. Fill `[:, :218, :2]` and then `[:, 218:436, 3:]` with uniform random values. Draw actions with `randint(0, 436, (2048,))`. Use the initial weights at `scripts/scored_menu.py:31-32,47-48`, mask out actions 436 onward, and differentiate the negative mean masked log probability. The full product and the contiguous 436-row product padded back to 2,304 gave identical log probabilities. The first weight's gradient was 0.0946671814 versus 0.0946671441. Keep the full product for Package A updates. Compact storage can stay.

## 2. A3 also breaks V31Policy's action width

`design.md:80` slices before the shared stack. `V31Policy` inherits that stack but adds the resulting bias to all 2,304 logits in its own override (`scripts/v31_policy.py:229-231,250-256`, `scripts/v3_shapes.py:25-26`). Adding 436 columns raises a shape error. Keep the shared stack full width for this caller. The mixed-batch test also indexes the bias with a full-width mask (`tests/test_v31_policy.py:146-152,166-171`).

## 3. A3 can select a different legal action

`design.md:78` assumes that finite logits preserve the winner through normalization. The evaluator calls greedy prediction at `scripts/v3_play.py:127-129`. The current policy selects by probability (`scripts/shop_head.py:173-177`, `sb3_contrib/common/maskable/distributions.py:42-44,57-70,148-149`).

I passed 2,304 float32 zeros with logit 1 set to `1e-7` and only actions 0 and 1 legal to the installed MaskableCategoricalDistribution. The probabilities tied at 0.5 and SB3 chose 0. Direct masked argmax chose 1. Keep SB3's greedy path. For the same reason, choose the dense inference option at `design.md:114-115` for every evaluation batch. The reported B1 rounding error can change a close decision. A sample of matching games cannot guarantee identical decisions for cached results (`scripts/v3_play.py:256-260,286-289`).

## 4. A3 can reuse another observation's shop rows

The cache at `design.md:73` clears on consumption. A standalone `extract_features(A)` populates it without consuming it. A subsequent `get_distribution(B)` stages B but bypasses the override that would refresh the rows (`scripts/scored_menu.py:56-68`, `sb3_contrib/common/maskable/policies.py:355-368`). The actor then uses A's action indices and rows with B's context (`scripts/v3_policy.py:203-216`). A larger A can index past B. Limit reuse to the same forward or evaluate-actions call and clear any prior rows when staging a new observation. Standalone extraction must leave no pending rows.

## 5. A3 bypasses required preprocessing

`design.md:76` skips the call at `scripts/v3_policy.py:194-197` on float32 boxes. `tests/test_v3_policy_refs.py:182-195` requires exactly one call, one shared dictionary and unchanged float32 reference storage. Its fixture uses float32 boxes (`tests/test_v3_policy_refs.py:35-45,51,79`). Preserve that single pass for float32 input. Handle compact references separately.

## 6. A2 must preserve the two layout outputs

Extending the return tuple at `design.md:65-69` breaks two-value unpacking in `scripts/slot_head.py:45-60,70`, `tests/test_v31_hand_cap.py:89`, `tests/test_v31_policy.py:358-359` and `tests/test_rs_slot_head.py:211-212`. Keep `layout_tables()` returning `(sel, kind)` and cache the derived tensors separately.

## 7. B2 would lose microbatching on resume

`design.md:60,117-122` specifies a buffer override on load and a PPO subclass for updates. The trainer calls `MaskablePPO.load` (`scripts/train_ppo_baseline.py:761-766,978-990`). SB3 constructs the class on which load was called (`stable_baselines3/common/base_class.py:730-740`). Restoring the buffer cannot restore the subclass's train method. A resumed B run would switch update arithmetic and memory use even if the observation and mask checks passed.

Select the same algorithm class on fresh start and resume, with the saved update mode distinguishing B from existing runs. Keep ordinary `MaskablePPO.load` usable for scoring (`scripts/v3_play.py:313`). The planned resume test uses batches of 64, below the 512 threshold (`tests/test_v3_trainer.py:35-38,582-584,605-610,644-645`). Exercise a split minibatch when comparing uninterrupted and resumed B updates.

## 8. A1 and B2 change promised training statistics

The permutation claim at `design.md:55` fails for float32. SB3 flattens values and returns in environment order before computing variance (`sb3_contrib/common/maskable/buffers.py:198-206`, `sb3_contrib/ppo_mask/ppo_mask.py:413,422`, `stable_baselines3/common/utils.py:63-65`). For the second draw of `default_rng(0).standard_normal((2, 1024, 8), dtype=np.float32)` from one generator, SB3 returned -1.0069725513 in environment order and -1.0069723129 in step order. Use the transpose option for these two small arrays. This difference affects logging alone.

B2 also changes reductions outside matrix multiplication despite `design.md:46,121-122`. With Torch seed 0 and log ratios `x = torch.randn(2048) * 0.1`, the full mean of `exp(x) - 1 - x` was 0.00523349317. Averaging four float32 means of 512 gave 0.00523349270. SB3 uses the full mean for the KL stopping decision before the optimizer step (`sb3_contrib/ppo_mask/ppo_mask.py:392-408`). When `target_kl` is enabled, a threshold between those results changes whether the update runs. Preserve sample order and reduce the detached per-sample terms once across the minibatch for stopping and logging. Disclose gradient accumulation rounding alongside matrix multiplication rounding when seeking approval for B.
