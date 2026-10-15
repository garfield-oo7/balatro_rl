# sb3-contrib bug report: an all-false action mask is silently a uniform distribution

Target: https://github.com/Stable-Baselines-Team/stable-baselines3-contrib (issue not yet posted).
Repro script: `sb3_contrib_all_false_mask_repro.py` in this folder (also inlined below).
Status 2026-10-16: sb3-contrib 2.9.0 is the latest release and `master` has the same `apply_masking` code.
Related, not duplicates: #200 (rare invalid actions, closed without a cause) and #247 (Simplex validation error with
1,400 actions, closed by disabling validation). Neither names the all-false case.

---

## Title

MaskableCategorical: an all-false mask yields a uniform distribution over every action, entropy 0, and no error

## Describe the bug

`MaskableCategorical.apply_masking` replaces masked logits with `HUGE_NEG = -1e8` (`sb3_contrib/common/maskable/distributions.py`).
When a mask row is entirely false, every logit becomes -1e8, softmax renormalises them to 1/n, and the
distribution samples uniformly over actions the environment declared illegal. Nothing raises. `entropy()` returns
0 for that row because masked entries are zeroed, so the training signal says "fully determined" while `sample()`
is maximally random, and `log_prob` of the sampled action is `log(1/n)`.

The docstring promise ("set to a large negative value, resulting in near 0 probability") only holds when at least
one entry is true. The all-false case is a contract violation by the environment, but it is cheap to detect and
expensive to find by hand: in our case it surfaced three million steps into a run as an `IndexError` inside the
environment, with a sampled index that depended on the random seed.

## Code example

```python
import torch as th
from sb3_contrib.common.maskable.distributions import MaskableCategoricalDistribution

dist = MaskableCategoricalDistribution(action_dim=500)
dist.proba_distribution(action_logits=th.zeros(1, 500))
dist.apply_masking(th.zeros(1, 500, dtype=th.bool))  # every action illegal, no error raised
print("probs[:3]:", dist.distribution.probs[0, :3].tolist(), "sum:", round(dist.distribution.probs.sum().item(), 4))
print("sample:", dist.sample().item(), "| log_prob:", round(dist.log_prob(dist.sample()).item(), 3))
print("entropy:", dist.entropy().item(), "| mode:", dist.mode().item())
```

Output:

```
probs[:3]: [0.0020000000949949026, 0.0020000000949949026, 0.0020000000949949026] sum: 1.0
sample: 186 | log_prob: -8.0
entropy: -0.0 | mode: 0
```

## Expected behavior

One of:

1. Raise in `apply_masking` when any row has no valid action, for example
   `if not self.masks.any(dim=-1).all(): raise ValueError("Action mask has a row with no valid action")`.
   `MaskableMultiCategoricalDistribution` splits the mask per dimension, so each split needs the same check.
2. If raising is too strict for some users, document the behaviour in the `apply_masking` docstring and in the
   MaskablePPO guide: a mask row with no valid action gives a uniform distribution over every action, whatever the
   logits were, and the caller must guarantee at least one true entry per row.

Option 1 is my preference. The check is one reduction per batch and turns a silent, seed-dependent failure into an
error at the step that caused it.

## How we hit it

Training MaskablePPO on a Balatro simulator (jackdaw) whose Gymnasium wrapper enumerates legal actions into a
`Discrete(500)` table and exposes `action_masks()` as `mask[:len(table)] = True`. A simulator bug produced a
non-terminal state with an empty table, so the mask was all false. MaskablePPO sampled an index anyway and the
environment raised `IndexError` on `self._action_table[action]` at step 3,194,880. After we added a guard to the
environment, the state recurred twice more, with sampled indices 248 and 443 out of 500. We only understood the
cause after reading `apply_masking`; a `ValueError` at the mask would have pointed at the environment immediately.

## System info

- sb3-contrib 2.9.0, stable-baselines3 2.9.0, gymnasium 1.4.0, torch 2.14.1 (CPU)
- Python 3.13.14, macOS (Darwin 27.0.0)

## Checklist

- [x] I have checked that there is no similar issue in the repo
- [x] I have read the documentation
- [x] I have provided a minimal working example to reproduce the bug
- [x] I've used the markdown code blocks for both code and stack traces
