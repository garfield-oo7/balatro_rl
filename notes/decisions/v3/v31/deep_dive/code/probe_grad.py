"""Finding A, tested functionally: does the shop head's saturation shrink its learning signal or its row choices?

On shop and pack decisions from the policy's own play (states_<kind>_s<seed>), split by ante (global[10] * 8 below 5,
or 5 and up), at 3M, 10M, 20M and the final:

  logit_std        std of the legal shop-row logits within a decision (how sharply the head separates rows)
  units            hidden units of the first shop layer whose tanh output varies across the rows (std > 0.05)
  g_row, g_ctx     per-sample gradient norm of log pi(a) (a drawn from the policy) into the row-side first-layer
                   weight (v3.1 shop_head.inp, A2 shop_row) and the context-side one (v3.1 shop_head.ctx, A2 shop_ctx)
  coh_row          |mean gradient| / mean |gradient| over the decisions for the row-side weight: how much the
                   per-sample signals agree (1 = all point the same way); Adam rescales size, not agreement

usage: python probe_grad.py SEED  -> data/grad_s<SEED>.json
"""
import json
import sys

import numpy as np
import torch as th

import common
from probe_units import shop_pre, stats
from probe_terms import raw_logits

STEPS = (3047424, 10027008, 20004864, "final")


def weights(kind, pol):
    if kind == "v31":
        return pol.shop_head["inp"].weight, pol.shop_head["ctx"].weight
    return pol.shop_row.weight, pol.shop_ctx.weight


def measure(kind, pol, store, masks, rows, seed) -> dict:
    obs = common.tens(common.obs_for(kind, {k: v[rows] for k, v in store.items()}))
    M = th.as_tensor(masks[rows])
    with th.no_grad():
        L, latent = raw_logits(pol, obs)
        b, a, slot, ctx, w = shop_pre(kind, pol, obs, latent)
        u = stats(b, a, slot, ctx, w, masks[rows])
    Lm = L.masked_fill(~M, float("nan"))
    spread = [float(r[~r.isnan()].std()) for r in Lm if (~r.isnan()).sum() > 1]
    wr, wc = weights(kind, pol)
    g = th.Generator().manual_seed(seed)
    grs, gcs, gsum = [], [], th.zeros_like(wr)
    for j in range(len(rows)):
        o = {k: v[j:j + 1] for k, v in obs.items()}
        pol.zero_grad(set_to_none=True)
        dist = pol.get_distribution(o, action_masks=M[j:j + 1])
        p = dist.distribution.probs[0]
        act = th.multinomial(p, 1, generator=g)
        dist.log_prob(act).sum().backward()
        grs.append(float(wr.grad.norm()))
        gcs.append(float(wc.grad.norm()))
        gsum += wr.grad
    pol.zero_grad(set_to_none=True)
    return {"decisions": len(rows), "logit_std": float(np.mean(spread)), "units": u["discriminating_units_mean"],
            "tanh_slope": u["mean_tanh_deriv"], "g_row": float(np.mean(grs)), "g_ctx": float(np.mean(gcs)),
            "coh_row": float((gsum / len(rows)).norm() / np.mean(grs))}


def main() -> None:
    seed = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    res = {}
    for kind in ("v31", "v3"):
        store, masks, names, _ = common.load_states(f"states_{kind}_s{seed}")
        ph = store["global"][:, :6].argmax(1)
        ante = np.round(store["global"][:, 10] * 8)
        shop = (ph == 3) | (ph == 4)
        rng = np.random.default_rng(0)
        groups = {}
        for name, sel in (("ante1-4", shop & (ante < 5)), ("ante5+", shop & (ante >= 5))):
            idx = np.flatnonzero(sel)
            groups[name] = rng.choice(idx, min(200, len(idx)), replace=False) if len(idx) else idx
        for step in STEPS:
            pol = common.load(kind, seed, step).policy
            for name, rows in groups.items():
                if len(rows) < 20:
                    continue
                r = measure(kind, pol, store, masks, rows, seed)
                res[f"{kind}_{step}_{name}"] = r
                print(kind, step, name, {k: round(v, 4) for k, v in r.items()}, flush=True)
    (common.DATA / f"grad_s{seed}.json").write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
