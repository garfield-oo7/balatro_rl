"""An all-false action mask gives a uniform distribution, zero entropy and no error.

sb3-contrib 2.9.0, stable-baselines3 2.9.0, torch 2.14.1, Python 3.13.
"""
import torch as th
from sb3_contrib.common.maskable.distributions import MaskableCategoricalDistribution

dist = MaskableCategoricalDistribution(action_dim=500)
dist.proba_distribution(action_logits=th.zeros(1, 500))
dist.apply_masking(th.zeros(1, 500, dtype=th.bool))  # every action illegal, no error raised
print("probs[:3]:", dist.distribution.probs[0, :3].tolist(), "sum:", round(dist.distribution.probs.sum().item(), 4))
print("sample:", dist.sample().item(), "| log_prob:", round(dist.log_prob(dist.sample()).item(), 3))
print("entropy:", dist.entropy().item(), "| mode:", dist.mode().item())
