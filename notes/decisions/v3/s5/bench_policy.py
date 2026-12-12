"""S5 micro-benchmark: V3Policy evaluate_actions forward + backward on reference-stored shop rows, packed vs dense.

    .venvs/<venv>/bin/python notes/decisions/v3/s5/bench_policy.py --variant packed --batch 2048 [--threads 2] [--reps 5]

One variant per process (ru_maxrss is a high-water mark). "dense" is the dense-equivalent baseline: every one of the
2,304 rows rebuilt and scored in the actor and pooled in the critic, then masked (what the 192 x 93 design did, at the
reference layout's size). Synthetic batch: ~70% hand play (8 cards, hands and discards left, so the slot head is on), ~28% shop/pack with 5-60 populated refs, ~2% packs with
300-600 refs. Prints one line of JSON. An indication only: Linux, synthetic data, no rollout.
"""
from __future__ import annotations

import argparse
import json
import resource
import sys
import time
from pathlib import Path

import gymnasium as gym
import numpy as np
import torch as th

ROOT = Path(__file__).resolve().parents[4]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "tests")]
from shop_head import NEG  # noqa: E402
from slot_head import G_DISCARDS, G_HAND_SIZE, G_HANDS, SlotHeadPolicy, slot_layout  # noqa: E402
from test_v3_policy_refs import A, HAND, PACK, SHOP, decision, dense_rows, randomize, ref_space  # noqa: E402
from v3_policy import KEY, V3CriticExtractor, V3Policy, VF_ROW, shop_phase  # noqa: E402


class DenseCritic(V3CriticExtractor):
    def pool_rows(self, obs, n):
        rows, pop = dense_rows(obs)
        key = th.round(rows[..., KEY]).long().clamp(0, self.n_keys)
        h = th.nn.functional.silu(self.vf_shop_row(th.cat([rows[..., :KEY], rows[..., KEY + 1:], self.vf_key_emb(key)], -1)))
        m = pop.unsqueeze(-1)
        return (h * m).sum(1), th.where(m.any(1), h.masked_fill(~m, -1e9).amax(1), 0.0)


class DensePolicy(V3Policy):
    def _build_mlp_extractor(self):
        super()._build_mlp_extractor()
        dense = DenseCritic(self.observation_space)
        dense.load_state_dict(self.vf_features_extractor.state_dict())
        self.vf_features_extractor = dense

    def _logits_from_latent(self, latent_pi):
        obs = self._shop_obs
        self._shop_obs = None
        logits = SlotHeadPolicy._logits_from_latent(self, latent_pi)
        shop = shop_phase(obs)
        rows, pop = dense_rows(obs)
        z = self.score_rows(rows, self.shop_context(obs, latent_pi).unsqueeze(1))
        return th.where(pop, z, th.where(shop.unsqueeze(1), NEG, logits))


def make_batch(n: int, seed: int = 0) -> dict:
    g = np.random.default_rng(seed)
    space = ref_space()
    obs = []
    for _ in range(n):
        u = g.random()
        if u < 0.70:                   # an 8-card hand with hands and discards left: the slot head is on
            o = decision(g, space, HAND, 0)
            o["global"][[G_HANDS, G_DISCARDS, G_HAND_SIZE]] = [0.4, 0.4, 8 / 15]
            o["entity_counts"][0] = 8
            obs.append(o)
        elif u < 0.98:
            obs.append(decision(g, space, int(g.choice([SHOP, PACK])), int(g.integers(5, 61))))
        else:
            obs.append(decision(g, space, PACK, int(g.integers(300, 601))))
    return {k: th.as_tensor(np.stack([o[k] for o in obs])) for k in obs[0]}


def timed(fn, reps: int) -> float:
    fn()
    ts = []
    for _ in range(reps):
        t = time.perf_counter()
        fn()
        ts.append(time.perf_counter() - t)
    return 1000 * float(np.median(ts))


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--variant", choices=("packed", "dense"), required=True)
    p.add_argument("--batch", type=int, default=2048)
    p.add_argument("--threads", type=int, default=2)
    p.add_argument("--reps", type=int, default=5)
    a = p.parse_args()
    th.set_num_threads(a.threads)
    obs = make_batch(a.batch)
    rss_data = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    th.manual_seed(0)
    pol = randomize((DensePolicy if a.variant == "dense" else V3Policy)(ref_space(), gym.spaces.Discrete(A), lambda _: 3e-4))
    g = obs["global"]
    shop = shop_phase(obs)
    refs = obs["shop_refs"][..., 0] > 0
    actions = th.where(shop, refs.float().argmax(1), 0)
    mask = th.where(shop.unsqueeze(1), refs, th.arange(A) < 40)

    def total():
        pol.zero_grad(set_to_none=True)
        v, lp, ent = pol.evaluate_actions(obs, actions, action_masks=mask)
        (v.sum() + lp.sum() + ent.sum()).backward()

    def critic():
        pol.zero_grad(set_to_none=True)
        pol.vf_features_extractor(obs).sum().backward()

    def trunk():                       # actor features + trunk + action_net (the slot head and menus excluded)
        pol.zero_grad(set_to_none=True)
        pol.action_net(pol.mlp_extractor.forward_actor(pol.pi_features_extractor(obs))).sum().backward()

    def heads():                       # the slot head and the shop head on a fixed latent
        pol.zero_grad(set_to_none=True)
        latent = th.randn(len(actions), pol.mlp_extractor.latent_dim_pi, requires_grad=True)
        pol._menu = pol._bias_inputs(obs)
        pol._logits_from_latent(latent).sum().backward()

    def slot():
        pol.zero_grad(set_to_none=True)
        latent = th.randn(len(actions), pol.mlp_extractor.latent_dim_pi, requires_grad=True)
        pol.slot_term(obs, latent).sum().backward()

    out = {"variant": a.variant, "batch": a.batch, "threads": a.threads, "torch": th.__version__,
           "shop_decisions": int(shop.sum()), "populated_rows": int((refs & shop.unsqueeze(1)).sum()),
           "slot_head_on": int(slot_layout(obs)[2].sum()),
           "pi_features": pol.features_dim, "ms_total": timed(total, a.reps), "ms_critic_extractor": timed(critic, a.reps),
           "ms_actor_trunk": timed(trunk, a.reps), "ms_menu_slot_shop_heads": timed(heads, a.reps),
           "ms_slot_head": timed(slot, a.reps), "rss_after_batch_mib": rss_data / 1024,
           "peak_rss_mib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024}
    print(json.dumps(out))


if __name__ == "__main__":
    main()
