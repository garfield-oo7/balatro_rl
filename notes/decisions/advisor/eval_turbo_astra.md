# Eval-turbo parity review against `692c4959`

**BLOCKERS FOUND.** The goal is to preserve every greedy choice, recorded game and resumed result. I reproduced a different first action at batch size two. The example uses controlled weights in memory and native reset observations. It does not establish a divergence on the archived weights.

## 1. The same deal changes action with batch size

`scripts/v3_eval_amx.py:278-283` folds the zero menu columns into separate projections. `scripts/v3_eval_amx.cpp:153-182` computes the active projection with a batch-dependent matrix multiply and adds the folded terms afterward. Those terms can nearly cancel. The gap between the resulting legal logits at `scripts/v3_eval_amx.cpp:272-294` does not bound the error relative to the CPU logits. The fallback at `scripts/v3_eval_amx.py:423-431` accepts both wrong choices below.

On this Mac, CPU and single-item AMX both returned `[1, 1]` (SkipBlind). Batched AMX returned `[0, 0]` (SelectBlind), with margins `[0.00659154, 0.00666405]` and zero fallbacks. Both actions are legal. The mechanics stream diverges on the first step. A restart can change the same decision because `scripts/v3_play.py:525-542` switches to single-item inference when only one deal remains.

Reproduce in a fresh process with `PYTHONPATH=scripts:tests` and the py-j130 interpreter. No game steps, model writes or panel runs are needed.

```python
import torch as t
t.set_num_threads(1)
t.set_num_interop_threads(1)
import native_eval as ne
import unit6_support as u
import v3_eval_amx as amx

m = u.driver()
p = m.policy
with t.no_grad():
    norm, first, _, second, _ = p.mlp_extractor.policy_net
    norm.weight.fill_(1)
    norm.bias.zero_()
    first.weight.fill_(0.125)
    first.bias.zero_()
    second.weight.copy_(t.eye(128))
    second.bias.zero_()
    p.menu_weights.zero_()
    p.action_net.weight.zero_()
    p.action_net.weight[1].fill_(0.05)
    p.action_net.bias.zero_()
    p.action_net.bias[1] = 0.004

assert amx.can_use_eval_amx(m)
actor = amx.AMXEvalActor(m)
env = ne.make_env(**u.scoring_flags())
obs, masks = [], []
for seed in (1098600, 1098601):
    obs.append(env.reset(seed=seed)[0])
    masks.append(env.action_masks())
print([int(m.predict(o, action_masks=k, deterministic=True)[0]) for o, k in zip(obs, masks)])
print([actor.predict_one(o, k) for o, k in zip(obs, masks)])
print(actor.predict_batch(obs, masks), actor.out_margins[:2], actor.fallback_count)
```

Keep canonical per-observation prediction for decisions without a proven error bound. Raising a constant threshold to cover this fixture alone would still leave the result dependent on the weights.

## 2. The menu tail scan reads floats through an incompatible type

`scripts/v3_eval_amx.py:390-397,414-418` passes float32 menu buffers. `scripts/v3_eval_amx.cpp:97-103,137-142` casts the tail to `const uint32_t*` and dereferences it. Reading a float object through a uint32_t lvalue violates C++ strict aliasing. The scan runs even for an ordinary all-zero tail. Compare each float with `0.0f` or copy its bytes into a uint32_t with `memcpy` before masking the sign bit.

## 3. Resume double-counts elapsed worker time

`scripts/v3_play.py:258-270,320-324` writes the elapsed lifetime of each concurrent game to its checkpoint. On a fresh job, line 567 reports worker time once. On resume, lines 528 and 567 sum the overlapping lifetimes. For two slots active from time 0 until times 9 and 10, a fully cached restart credits 19 seconds for 10 seconds of work. This corrupts `results.json` timing even if every game row matches. `tests/test_v3_eval_perf.py:35-36,233,249` removes that field before comparing. Store non-overlapping intervals between checkpoint writes so cached time remains additive.

## Scope

I checked the tracked diff and the three new files. No pinned file changed. I found no scripted action, additional recorder blocker or deal-order bug. I ran the single-decision diagnostic above and did not launch a panel or run the full test suite.

## Round 2 Re-check

**BLOCKERS FOUND.** Greedy action parity still fails at batch sizes one and two. Round 1's cancellation example now passes, and the packed input and trunk output matched PyTorch on the hand and shop fixtures below. Two independent errors remain after the trunk. All three examples use finite weights changed only in memory. Each fast prediction disagreed with `model.predict` with zero fallbacks. These examples do not establish a divergence on archived weights.

### 1. The slot bound misses repeated rounding of the output bias

At `scripts/v3_eval_amx.cpp:338-340`, the accumulator starts at `s_b2`. Each of 64 additions rounds the running total. The bound at lines 273-275 charges only `2 * U32 * abs(s_b2)` for the bias. With a bias of 16, each discard contribution below is smaller than half the gap to the next float. All 64 disappear. PyTorch retains their sum.

On native deal 1098600 after SelectBlind, PyTorch scored play 0 at 16.00002480 and discard 218 at 16.00005150. AMX chose play 0 with margin `2.4795532e-5` and bound `1.937884e-6`. The margin clears the fallback threshold even though the winner is wrong. Include the bias in the full accumulation error and account for the final addition to the action score, or use the canonical head.

### 2. Both paths skip SB3's normalization before masking

In py-j130, `torch/distributions/categorical.py:78` subtracts the log of the sum of exponentials across **all** scores. `sb3_contrib/common/maskable/distributions.py:42-44,56-70` saves those rounded values, applies the mask and normalizes again. This can turn distinct scores into a tie. SB3 takes the first action in a tie.

- At native reset, only actions 0 and 1 are legal. Setting masked action 2 to 512 makes both legal scores round to -512 during normalization. PyTorch chose 0. The legal-only scan at `scripts/v3_eval_amx.cpp:144-153,345-391` chose 1 with margin `1.2e-5` and bound `1.9455114e-10`. Setting action 2 back to zero made both choose 1.
- In a synthetic shop with three legal rows, scores were `[0, 4.4941e-8, 0]`. PyTorch chose 0. The near-tie branch at `scripts/v3_eval_amx.py:357-364` applied softmax directly to the masked raw scores and chose 1.

Use the canonical distribution on the complete shop scores. For non-shop decisions, fall back unless the guard also covers normalization and masked scores. A bound on legal raw scores alone cannot guarantee the same action.

### Reproduction

Run in a fresh py-j130 process with `PYTHONPATH=scripts:tests`.

```python
import torch as t
t.set_num_threads(1)
t.set_num_interop_threads(1)
import native_eval as ne
import unit6_support as u
import v3_eval_amx as amx

m = u.driver()
p = m.policy
env = ne.make_env(**u.scoring_flags())
o = env.reset(seed=1098600)[0]

def check(o, k):
    assert amx.can_use_eval_amx(m)
    a = amx.AMXEvalActor(m)
    print(int(m.predict(o, action_masks=k, deterministic=True)[0]),
          a.predict_one(o, k), a.predict_batch([o, o], [k, k]), a.fallback_count)

# Hand. Prints 218 0 [0, 0] 0.
o = env.step(0)[0]
with t.no_grad():
    p.menu_weights.zero_()
    p.action_net.weight.zero_()
    p.action_net.bias.zero_()
    p.action_net.bias[0] = 2.5e-5
    p.slot_head[0].weight.zero_()
    p.slot_head[0].bias.zero_()
    p.slot_head[0].weight[:, 66] = 3
    p.slot_head[2].weight.fill_(8e-7)
    p.slot_head[2].bias.fill_(16)
check(o, env.action_masks())

# Reset. Prints 0 1 [1, 1] 0.
o = env.reset(seed=1098600)[0]
with t.no_grad():
    p.menu_weights.zero_()
    p.action_net.weight.zero_()
    p.action_net.bias.zero_()
    p.action_net.bias[1] = 1.2e-5
    p.action_net.bias[2] = 512
check(o, env.action_masks())

# Synthetic shop. Prints 0 1 [1, 1] 0.
o["global"][:5] = [0, 0, 0, 1, 0]
o["shop_refs"][:3, 0] = [1, 2, 3]
o["shop_base"][:3, 61] = 1
o["shop_base"][[0, 1, 2], [0, 1, 3]] = 1
k = env.action_masks()
k[:3] = True
with t.no_grad():
    for layer in (p.shop_row, p.shop_mid, p.shop_ctx, p.shop_out):
        for param in layer.parameters():
            param.zero_()
    p.shop_row.weight[0, 1] = 1
    p.shop_mid.weight[0, 0] = 1
    p.shop_out.weight[0, 0] = 7e-8
check(o, k)
```

### Resolved checks

Round 1 blockers 2 and 3 are resolved. The tail scan compares floats directly. The batched checkpoint clock now records disjoint intervals. I checked the timing change by inspection and ran the cancellation and edge-case regression functions in `tests/test_v3_eval_perf.py`. Both passed, including signed zero and NaN. I did not run a panel or the full suite.

## Round 3 Re-check

**PASS.** Both Round 2 blockers are resolved. The slot head now sums the products before adding the bias. Its error bound covers the bias and the final addition to the action score. The non-shop guard accounts for all 2,304 logits, including masked actions. The shop guard checks all populated rows before masking and calls `model.predict` when rounding could change the winner.

I ran `tests/test_v3_eval_perf.py::test_astra_round2_slot_bias_and_premask_normalization` in py-j130. All three cases took the canonical fallback for both single predictions and batches of two. The hand chose discard 218. The reset and synthetic shop each chose action 0. I ran only this regression, with no panel or training run.

## Round 4 review of `ceb85987` against `23de550f`

**BLOCKERS FOUND.** A default restart can silently reuse games played with `--fast-amx`. A partially completed panel can therefore mix the two modes even when the restart requests the exact path.

`scripts/v3_eval.py:487-491` passes the mode to workers but omits it from the output pin. In `scripts/v3_play.py:520-530`, the model cache key distinguishes the modes, but the checkpoint identity does not. The worker accepts matching rows before loading the actor and skips those deals.

I reproduced this in py-j130 with the real `run_job` checkpoint writer and reader backed by an in-memory file. I stubbed game play to return a marked row after checking `actor.fast_amx`. I repeated the same job with the flag omitted. Both calls returned the marked row with identical identities. The stub ran only on the first call. This demonstrates cross-mode reuse without assuming any difference in model predictions.

Pin the mode in `v3_eval.json` and check it on each checkpoint line. A separate checkpoint field can preserve the existing results format. Test that both directions of a mode change refuse reuse and that same-mode restarts still resume. Existing unmarked outputs from this revision cannot establish which mode produced them.

I found no other blocker. The fast trunk and shop regression, Round 2 guard regression, and lazy dictionary checks passed. I also checked empty and stripped-only dictionaries and synthetic shops with 1, 128, 129, and 2,304 populated rows. Single and batched predictions matched the CPU on those inputs. The diff against `main` leaves the pinned files untouched and adds no scripted play. I ran no panel or training job.
