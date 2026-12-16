"""Does arm S's shop head use its direct inputs, and does its shop respond to money? Read-only, CPU, 2 threads.

Usage: python probe_shop.py
1. Plays arm S s1 greedily on V3_DEV deals 1100000-1100011 and keeps every shop-phase state (global phase 3).
2. For S s1-s3 (final.zip): splits the shop head's context projection W @ ctx into the latent block and the direct
   block (global, joker rows, consumable rows, pooled held keys, offer sum, offer max) and reports their sizes.
3. Cash sweep, as the deep dive's neon probe 3.2 did: set dollars to $8 and to $65 in global[12], [229], [233] (the
   neon probe's indices; the script checks that 2**global[12] - 1 is a whole number) and measure how far the shop
   action distribution moves (total variation), and the greedy Reroll / NextRound / buy shares, for S, v3.1 and A2 at
   5M. A2 reads hand_cap 8 observations; shop states hold no hand cards, so they are cut to 8 rows as the neon probe did.
"""
import io
import math
import sys
import zipfile
from pathlib import Path

import numpy as np
import torch as th

th.set_num_threads(2)
REPO = Path(__file__).resolve().parents[7]
sys.path.insert(0, str(REPO / "scripts"))
from sb3_contrib import MaskablePPO  # noqa: E402
from evaluate import make_env  # noqa: E402

JOBS = Path.home() / "personal_projects/balatro_rl/jobs"
MODELS = {"S": [JOBS / f"v31t/run/runs/jackdaw_0.2.3/v3_1S_s{k}/final.zip" for k in (1, 2, 3)],
          "v3.1": [JOBS / f"v31/run/runs/jackdaw_0.2.3/v3_1_s{k}/ckpt/ppo_5013504_steps.zip" for k in (1, 2, 3)],
          "A2": [JOBS / f"v3a2/run/runs/jackdaw_0.2.3/v3_0_short_s{k}/ckpt/ppo_5013504_steps.zip" for k in (1, 2, 3)]}


def hand8(o):
    out = {k: v.copy() for k, v in o.items() if k != "hand_refs"}
    out["hand_card"] = o["hand_card"][:8].copy()
    out["entity_counts"][0] = min(out["entity_counts"][0], 8.0)
    return out


def stack(obs):
    return {k: th.as_tensor(np.stack([o[k] for o in obs]), dtype=th.float32) for k in obs[0]}


@th.no_grad()
def probs(model, obs, masks):
    d = model.policy.get_distribution(stack(obs), action_masks=np.stack(masks))
    return d.distribution.probs.numpy()


def main():
    env = make_env(honest_menu=True, discard_menu=True, actions=2304, shop_actions=True, max_steps=1000,
                   obs_version="v3", reward_mode="v3", shop_visit_cap=30, hand_cap=32)
    s1 = MaskablePPO.load(str(MODELS["S"][0]), device="cpu")
    states, masks = [], []
    for seed in range(1_100_000, 1_100_012):
        obs, _ = env.reset(seed=seed)
        done = False
        while not done:
            m = np.asarray(env.action_masks(), dtype=bool)
            if obs["global"][3] > 0.5:
                states.append({k: v.copy() for k, v in obs.items()})
                masks.append(m.copy())
            a, _ = s1.predict(obs, action_masks=m, deterministic=True)
            obs, _, term, trunc, _ = env.step(int(a))
            done = term or trunc
    g12 = np.array([s["global"][12] for s in states])
    dollars = 2 ** g12 - 1
    print(f"shop states {len(states)} from 12 deals; dollars from global[12]: median {np.median(dollars):.1f}, "
          f"whole numbers {np.allclose(dollars, np.round(dollars), atol=1e-3)}; hand rows populated "
          f"{int(max(s['entity_counts'][0] for s in states))}")

    # 2. context split for S
    print("\nS shop-head context projection on these states: RMS of W_latent @ latent vs W_direct @ direct")
    for k, path in enumerate(MODELS["S"], 1):
        m = MaskablePPO.load(str(path), device="cpu")
        pol = m.policy
        with th.no_grad():
            t = stack(states)
            feats = pol.extract_features(t)[0]
            latent = pol.mlp_extractor.forward_actor(feats)
            ctx = pol.shop_context(t, latent)
            W = pol.shop_head["ctx"].weight
            L = latent.shape[1]
            a = ctx[:, :L] @ W[:, :L].T
            b = ctx[:, L:] @ W[:, L:].T
            r = lambda x: x.pow(2).mean().sqrt().item()  # noqa: E731
            print(f"  s{k}: latent dim {L}, latent RMS {r(ctx[:, :L]):.2f}; W_latent@latent RMS {r(a):.3f}, "
                  f"W_direct@direct RMS {r(b):.3f}, ratio direct/latent {r(b) / r(a):.2f}; "
                  f"corr of the two parts {np.corrcoef(a.flatten(), b.flatten())[0, 1]:+.2f}")

    # 3. cash sweep
    lo, hi = [], []
    for s in states:
        o, p = {k: v.copy() for k, v in s.items()}, {k: v.copy() for k, v in s.items()}
        o["global"][12], o["global"][229], o["global"][233] = math.log2(9), 1 / 5, math.log2(4)
        p["global"][12], p["global"][229], p["global"][233] = math.log2(66), 1.0, math.log2(41)
        lo.append(o)
        hi.append(p)
    print("\nCash sweep $8 -> $65 on the same shop states: mean total-variation distance of the action distribution;"
          " share of states whose greedy action changes")
    for rec, paths in MODELS.items():
        for k, path in enumerate(paths, 1):
            m = MaskablePPO.load(str(path), device="cpu")
            conv = (lambda xs: [hand8(x) for x in xs]) if rec == "A2" else (lambda xs: xs)
            pl, ph = probs(m, conv(lo), masks), probs(m, conv(hi), masks)
            pb = probs(m, conv(states), masks)
            tv = 0.5 * np.abs(pl - ph).sum(1).mean()
            gl, gh = pl.argmax(1), ph.argmax(1)
            changed = np.mean(gl != gh)
            print(f"  {rec} s{k}: TV {tv:.3f}; greedy action changed in {changed:.1%} of states; "
                  f"max prob at real cash {pb.max(1).mean():.2f}")


if __name__ == "__main__":
    main()
