"""Q3 (and the saturation part of Q4): every checkpoint of one copy on one fixed set of decisions.

Usage: drift.py --run {v31,a2} --seed K --out OUT.json [--steps 256]

The fixed set: `steps` x 8 decisions from the 10M checkpoint's own sampled play on DRIFTa<K>x deals, plus as many from
the 25M checkpoint's on DRIFTb<K>x deals (AO1 layer, the run's env config, kl_analysis/probe.py make_env/collect).
Each checkpoint's log-probabilities over the legal actions are computed on that set (exact, masked). Per phase:

  kl_gap[g]        mean exact KL(ckpt_i || ckpt_{i+g}) for checkpoint gaps g (1M apart from 1M to 29M; the last three
                   checkpoints are 6 and 3 updates apart), averaged over start points in a step window
  cos_consec       cosine between successive changes of the centred log-probabilities (c_{i+1} - c_i and
                   c_{i+2} - c_{i+1}), per decision, then averaged. Negative: the second step undoes the first.
                   Zero: unrelated (a random walk). Positive: the policy keeps moving the same way.
  top_change       share of decisions whose most probable action differs between consecutive checkpoints
  revert           of the decisions whose top action changed from i to i+1, the share where i+2's top action is
                   i's again (A -> B -> A)
  tv_path_over_net sum of TV(p_i, p_{i+1}) over 4 consecutive gaps divided by TV(p_i, p_{i+4}); 1 is a straight
                   path, larger is back and forth
  tanh_sat         share of the hand and shop heads' tanh units with |a| > 0.95 on the set (forward pre-hooks); A2's
                   slot head runs on all 436 slots of a hand decision, so only populated slots (kind > 0) count
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import re
import sys
from pathlib import Path

import numpy as np
import torch as th

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "kl_analysis"))
import probe  # noqa: E402

th.set_num_threads(2)
JOBS = os.path.expanduser("~/personal_projects/balatro_rl/jobs")
PAT = {"v31": f"{JOBS}/v31/run/runs/jackdaw_0.2.3/v3_1_s{{k}}/ckpt/ppo_*_steps.zip",
       "a2": f"{JOBS}/v3a2/run/runs/jackdaw_0.2.3/v3_0_short_s{{k}}/ckpt/ppo_*_steps.zip"}
TANH_INPUTS = {"v31": {"hand": "hand_head.out", "shop1": "shop_head.mid", "shop2": "shop_head.out"},
               "a2": {"hand": "slot_head.2", "shop1": "shop_mid", "shop2": "shop_out"}}
WINDOWS = {"1-5M": (1e6, 5.1e6), "5-10M": (5e6, 10.1e6), "10-20M": (10e6, 20.1e6), "20-30M": (20e6, 29.1e6)}


def step_of(z):
    return int(re.search(r"ppo_(\d+)_steps", z).group(1))


def logp_on(pol, obs, masks, run, chunk=256):
    """Flat legal log-probs (decision-major) and tanh saturation of the heads."""
    sat = {k: [0, 0] for k in TANH_INPUTS[run]}
    mods = dict(pol.named_modules())
    hooks = []
    slot_rows = {}                      # A2: its slot head runs on all 436 slots; count only populated ones (kind > 0)
    for key, name in TANH_INPUTS[run].items():
        def hook(_m, inp, key=key):
            a = inp[0].detach()
            if key == "hand" and run == "a2":
                a = a[slot_rows["mask"]]
            sat[key][0] += int((a.abs() > 0.95).sum())
            sat[key][1] += a.numel()
        hooks.append(mods[name].register_forward_pre_hook(hook))
    out = []
    with th.no_grad():
        for s in range(0, len(masks), chunk):
            o = {k: th.as_tensor(v[s:s + chunk]) for k, v in obs.items()}
            m = masks[s:s + chunk]
            if run == "a2":
                from slot_head import slot_layout
                kind, _sel, on = slot_layout(o)
                slot_rows["mask"] = kind[th.nonzero(on).squeeze(1)] > 0
            lp = pol.get_distribution(o, action_masks=m).distribution.logits.numpy()
            out.append(lp[m])
    for h in hooks:
        h.remove()
    return np.concatenate(out).astype(np.float64), {k: v[0] / max(v[1], 1) for k, v in sat.items()}


SENS_STEPS = (1032192, 2015232, 5013504, 10027008, 15040512, 20004864, 25018368, 30007296)


def latent_sensitivity(pol, obs, masks, phase, rel=0.01, chunk=256):
    """Per phase: mean exact KL when every decision's actor latent (the trunk output every head reads) gets isotropic
    noise of norm rel x its own norm (fixed noise seed), and the mean latent norm. Large KL = sensitive heads."""
    gen = th.Generator().manual_seed(0)
    kls, norms = [], []

    def hook(_m, _inp, out):
        n = th.randn(out.shape, generator=gen)
        return out + n / n.norm(dim=1, keepdim=True) * out.norm(dim=1, keepdim=True) * rel

    with th.no_grad():
        for s in range(0, len(masks), chunk):
            o = {k: th.as_tensor(v[s:s + chunk]) for k, v in obs.items()}
            m = th.as_tensor(masks[s:s + chunk])
            pre = probe.preprocess_obs(o, pol.observation_space, normalize_images=False)
            norms.append(pol.mlp_extractor.forward_actor(pol.pi_features_extractor(pre)).norm(dim=1))
            lo = pol.get_distribution(o, action_masks=m.numpy()).distribution.logits
            h = pol.mlp_extractor.policy_net.register_forward_hook(hook)
            ln = pol.get_distribution(o, action_masks=m.numpy()).distribution.logits
            h.remove()
            kls.append(probe.kl(th.where(m, lo, 0.0), th.where(m, ln, 0.0), m))
    k, nr = th.cat(kls).numpy(), th.cat(norms).numpy()
    return {probe.PHASES[c]: {"kl": float(k[phase == c].mean()), "latent_norm": float(nr[phase == c].mean())}
            for c in np.unique(phase)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", choices=["v31", "a2"], required=True)
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--steps", type=int, default=256)
    a = ap.parse_args()
    scratch = Path(a.out).parent
    zips = sorted(glob.glob(PAT[a.run].format(k=a.seed)), key=step_of)
    steps = [step_of(z) for z in zips]
    by_step = dict(zip(steps, zips))
    parts = []
    for src, pre in ((10027008, "DRIFTa"), (25018368, "DRIFTb")):
        m = probe.load(by_step[src])
        env, _ = probe.make_env(probe.kind_of(m), f"{pre}{a.seed}x", a.seed, 8, scratch, norm=False)
        parts.append(probe.collect(m, env, a.steps, a.seed))
        env.close()
    obs = {k: np.concatenate([p[0][k] for p in parts]) for k in parts[0][0]}
    masks = np.concatenate([p[1] for p in parts])
    phase = probe.phase_of({"global": th.as_tensor(obs["global"])})
    n_legal = masks.sum(1)
    off = np.concatenate([[0], np.cumsum(n_legal)])
    seg = np.repeat(np.arange(len(masks)), n_legal)
    L, sat, sens = [], {}, {}
    for t, z in zip(steps, zips):
        pol = probe.load(z).policy
        lp, s = logp_on(pol, obs, masks, a.run)
        L.append(lp)
        sat[t] = s
        if t in SENS_STEPS:
            sens[t] = latent_sensitivity(pol, obs, masks, phase)
        print(t, {k: round(v, 3) for k, v in s.items()}, flush=True)
    L = np.stack(L)                                     # (n_ckpt, total legal entries)
    P = np.exp(L)
    C = L - (np.add.reduceat(L, off[:-1], axis=1) / n_legal)[:, seg]      # centred log-probs

    def per_dec(x):                                     # (k, entries) -> (k, decisions) sums
        return np.add.reduceat(x, off[:-1], axis=-1)

    def top(i):
        best = np.full(len(masks), -1)
        v = L[i]
        mx = np.maximum.reduceat(v, off[:-1])
        hit = v >= mx[seg] - 1e-12
        idx = np.arange(len(v))
        first = np.full(len(masks), len(v))
        np.minimum.at(first, seg[hit], idx[hit])
        best[:] = first - off[:-1]
        return best

    tops = np.stack([top(i) for i in range(len(steps))])
    multi = n_legal >= 2
    res = {"run": a.run, "seed": a.seed, "steps": steps, "n_decisions": int(len(masks)),
           "phase_counts": {probe.PHASES[c]: int((phase == c).sum()) for c in np.unique(phase)}, "tanh_sat": sat,
           "latent_sensitivity_1pct": sens,
           "consecutive": [], "windows": {}}

    def kl(i, j):
        return per_dec(P[i] * (L[i] - L[j]))

    def tv(i, j):
        return 0.5 * per_dec(np.abs(P[i] - P[j]))

    ph_names = {c: probe.PHASES[c] for c in np.unique(phase) if probe.PHASES[c] in ("hand", "shop", "pack", "blind_select")}
    for i in range(len(steps) - 1):                     # consecutive pairs, every phase
        row = {"from": steps[i], "to": steps[i + 1], "phases": {}}
        k = kl(i, i + 1)
        d1 = C[i + 1] - C[i]
        if i + 2 < len(steps):
            d2 = C[i + 2] - C[i + 1]
            dot, n1, n2 = per_dec(d1 * d2), per_dec(d1 * d1), per_dec(d2 * d2)
            cos = dot / np.sqrt(np.maximum(n1 * n2, 1e-30))
        for c, name in ph_names.items():
            sel = (phase == c) & multi
            ch = sel & (tops[i] != tops[i + 1])
            r = {"kl": float(k[sel].mean()), "top_change": float(ch.sum() / max(sel.sum(), 1))}
            if i + 2 < len(steps):
                r["cos_consec"] = float(cos[sel].mean())
                r["revert"] = float((tops[i + 2][ch] == tops[i][ch]).mean()) if ch.any() else None
            row["phases"][name] = r
        res["consecutive"].append(row)
    for wname, (lo, hi) in WINDOWS.items():
        idx = [i for i, t in enumerate(steps) if lo <= t <= hi]
        w = {}
        for c, name in ph_names.items():
            sel = (phase == c) & multi
            d = {}
            for g in (1, 2, 3, 5):
                v = [kl(i, i + g)[sel].mean() for i in idx if i + g < len(steps) and steps[i + g] <= hi + 1e6]
                if v:
                    d[f"kl_gap{g}"] = float(np.mean(v))
            ratios = []
            for i in idx:
                if i + 4 < len(steps) and steps[i + 4] <= hi + 1e6:
                    path = sum(tv(i + j, i + j + 1)[sel] for j in range(4))
                    net = tv(i, i + 4)[sel]
                    ratios.append(float(path.sum() / max(net.sum(), 1e-12)))
            if ratios:
                d["tv_path_over_net_4"] = float(np.mean(ratios))
            cs = [r["phases"][name]["cos_consec"] for r in res["consecutive"]
                  if lo <= r["from"] <= hi and "cos_consec" in r["phases"].get(name, {})]
            rv = [r["phases"][name]["revert"] for r in res["consecutive"]
                  if lo <= r["from"] <= hi and r["phases"].get(name, {}).get("revert") is not None]
            tc = [r["phases"][name]["top_change"] for r in res["consecutive"] if lo <= r["from"] <= hi]
            d["cos_consec"] = float(np.mean(cs)) if cs else None
            d["revert"] = float(np.mean(rv)) if rv else None
            d["top_change"] = float(np.mean(tc)) if tc else None
            w[name] = d
        res["windows"][wname] = w
    Path(a.out).write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
