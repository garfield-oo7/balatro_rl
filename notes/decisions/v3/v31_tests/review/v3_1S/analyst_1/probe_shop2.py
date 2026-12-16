"""Follow-up to probe_shop.py: isolate S's direct shop path, and the latent size of S, v3.1 and A2 at 5M. Read-only.

Usage: python probe_shop2.py
Same 217 shop states (S s1 greedy, V3_DEV deals 1100000-1100011). For each S copy:
  a. per-unit spread across states (sd over states, RMS over units) of W_latent @ latent and W_direct @ direct;
  b. direct path only: the trunk and the shop rows see the real state, while shop_context reads (i) the same state
     with money set to $8 vs $65, (ii) another state's inputs (states shuffled). Reports the mean TV of the action
     distribution and the share of states whose greedy action changes. Masks stay at the real state's legality.
Also: the money encodings global[229] (min(dollars // 5, 5) / 5) and global[233] checked against global[12], and the
latent RMS of S, v3.1 and A2 on these states.
"""
import math
import sys
from pathlib import Path

import numpy as np
import torch as th

th.set_num_threads(2)
sys.path.insert(0, str(Path(__file__).resolve().parent))
import probe_shop as P  # noqa: E402
from sb3_contrib import MaskablePPO  # noqa: E402


def collect():
    env = P.make_env(honest_menu=True, discard_menu=True, actions=2304, shop_actions=True, max_steps=1000,
                     obs_version="v3", reward_mode="v3", shop_visit_cap=30, hand_cap=32)
    s1 = MaskablePPO.load(str(P.MODELS["S"][0]), device="cpu")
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
    return states, masks


@th.no_grad()
def dist(pol, t, masks):
    return pol.get_distribution(t, action_masks=np.stack(masks)).distribution.probs.numpy()


def main():
    states, masks = collect()
    d = np.round(2 ** np.array([s["global"][12] for s in states]) - 1)
    g229 = np.array([s["global"][229] for s in states])
    g233 = np.array([s["global"][233] for s in states])
    print(f"{len(states)} shop states; global[229] == min(d//5,5)/5 on {np.mean(np.isclose(g229, np.minimum(d // 5, 5) / 5)):.0%}; "
          f"global[233] == log2(max(0,d-25)+1) on {np.mean(np.isclose(g233, np.log2(np.maximum(0, d - 25) + 1))):.0%}, "
          f"== log2(d+1) on {np.mean(np.isclose(g233, np.log2(d + 1))):.0%}")
    t = P.stack(states)
    lo, hi = [], []
    for s in states:
        o, p = {k: v.copy() for k, v in s.items()}, {k: v.copy() for k, v in s.items()}
        o["global"][12], o["global"][229], o["global"][233] = math.log2(9), 1 / 5, math.log2(4)
        p["global"][12], p["global"][229], p["global"][233] = math.log2(66), 1.0, math.log2(41)
        lo.append(o)
        hi.append(p)
    tlo, thi = P.stack(lo), P.stack(hi)
    perm = np.random.default_rng(0).permutation(len(states))
    tsh = P.stack([states[i] for i in perm])
    print("\nS: per-unit spread across states (sd over states, RMS over the 64 units) and the direct path alone")
    for k, path in enumerate(P.MODELS["S"], 1):
        pol = MaskablePPO.load(str(path), device="cpu").policy
        with th.no_grad():
            latent = pol.mlp_extractor.forward_actor(pol.extract_features(t)[0])
            ctx = pol.shop_context(t, latent)
            W = pol.shop_head["ctx"].weight
            L = latent.shape[1]
            a, b = ctx[:, :L] @ W[:, :L].T, ctx[:, L:] @ W[:, L:].T
            sd = lambda x: x.std(0).pow(2).mean().sqrt().item()  # noqa: E731
        orig = pol.shop_context
        base = dist(pol, t, masks)
        out = []
        for alt in (tlo, thi, tsh):
            pol.shop_context = lambda obs, lat, alt=alt: orig(alt, lat)
            out.append(dist(pol, t, masks))
            pol.shop_context = orig
        tv_cash = 0.5 * np.abs(out[0] - out[1]).sum(1).mean()
        ch_cash = np.mean(out[0].argmax(1) != out[1].argmax(1))
        tv_sh = 0.5 * np.abs(base - out[2]).sum(1).mean()
        ch_sh = np.mean(base.argmax(1) != out[2].argmax(1))
        print(f"  s{k}: spread latent part {sd(a):.3f}, direct part {sd(b):.3f} (ratio {sd(b) / sd(a):.2f}); "
              f"direct path only: cash $8->$65 TV {tv_cash:.3f}, greedy changed {ch_cash:.1%}; "
              f"another state's direct inputs TV {tv_sh:.3f}, greedy changed {ch_sh:.1%}")

    print("\nLatent size on these shop states (RMS per number, and L2 norm per state), 5M")
    for rec, paths in P.MODELS.items():
        for k, path in enumerate(paths, 1):
            pol = MaskablePPO.load(str(path), device="cpu").policy
            tt = P.stack([P.hand8(s) for s in states]) if rec == "A2" else t
            with th.no_grad():
                f = pol.extract_features(tt)
                f = f[0] if isinstance(f, tuple) else f
                lat = pol.mlp_extractor.forward_actor(f)
            print(f"  {rec} s{k}: dim {lat.shape[1]}, RMS {lat.pow(2).mean().sqrt().item():.2f}, "
                  f"L2 norm {lat.norm(dim=1).mean().item():.1f}")


if __name__ == "__main__":
    main()
