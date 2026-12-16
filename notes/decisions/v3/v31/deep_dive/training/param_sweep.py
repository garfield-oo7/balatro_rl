"""Q4, Q5: weights and Adam state per module, every checkpoint, both runs, 3 copies. No env, weights only.

Usage: param_sweep.py OUT.csv

Per checkpoint zip and module group (update_probe.fine_group): parameter count, weight norm, RMS weight, for LayerNorm
groups the mean gain and mean |bias|, and from the saved Adam state:
  adam_ratio      mean over entries of |m_hat| / (sqrt(v_hat) + eps): the size of one Adam step in units of lr
                  (1 means every step moves the entry by the full lr: a consistent gradient sign; near 0, the
                  first moment averages out: the sign keeps flipping)
  rel_adam_step   RMS of lr x m_hat / (sqrt(v_hat) + eps) divided by the RMS weight: the relative change one Adam step
                  makes to the module, at that checkpoint's lr
  below_eps       share of entries whose sqrt(v_hat) is below eps (rarely or never trained entries)
  *_live          the same two over live entries only (sqrt(v_hat) >= eps), so never-trained rows do not dilute them
The optimizer's parameter order is policy.parameters() (aliases once); it is matched to the state-dict names by
dropping the pi_features_extractor alias, and every shape is checked.
"""
import csv
import glob
import io
import os
import re
import sys
import zipfile
from pathlib import Path

import torch as th

sys.path.insert(0, str(Path(__file__).resolve().parent))
from update_probe import fine_group  # noqa: E402

JOBS = os.path.expanduser("~/personal_projects/balatro_rl/jobs")
RUNS = {"v31": f"{JOBS}/v31/run/runs/jackdaw_0.2.3/v3_1_s{{k}}/ckpt/ppo_*_steps.zip",
        "a2": f"{JOBS}/v3a2/run/runs/jackdaw_0.2.3/v3_0_short_s{{k}}/ckpt/ppo_*_steps.zip"}
LR0, LR1, T = 3e-4, 3e-5, 30_000_000


def lr_at(t):
    return LR0 + (LR1 - LR0) * min(t / T, 1.0)


def rows_for(run, k, z):
    with zipfile.ZipFile(z) as f:
        sd = th.load(io.BytesIO(f.read("policy.pth")), map_location="cpu", weights_only=True)
        opt = th.load(io.BytesIO(f.read("policy.optimizer.pth")), map_location="cpu", weights_only=False)
    kind = "v31" if run == "v31" else "v3"
    names = [n for n in sd if not n.startswith("pi_features_extractor.")]
    ids = opt["param_groups"][0]["params"]
    assert len(ids) == len(names), (z, len(ids), len(names))
    eps, (b1, b2) = opt["param_groups"][0]["eps"], opt["param_groups"][0]["betas"]
    step_t = int(re.search(r"ppo_(\d+)_steps", z).group(1))
    lr = lr_at(step_t)
    acc = {}
    for n, pid in zip(names, ids):
        p = sd[n].float()
        st = opt["state"][pid]
        assert st["exp_avg"].shape == p.shape, (n, st["exp_avg"].shape, p.shape)
        s = float(st["step"])
        m = st["exp_avg"] / (1 - b1 ** s)
        v = (st["exp_avg_sq"] / (1 - b2 ** s)).sqrt()
        r = m.abs() / (v + eps)
        g = fine_group(kind, n)
        a = acc.setdefault(g, {"n": 0, "w2": 0.0, "ratio": 0.0, "step2": 0.0, "below": 0, "ln_gain": [],
                                "ln_bias": [], "ratio_live": 0.0, "step2_live": 0.0})
        a["n"] += p.numel()
        a["w2"] += float(p.pow(2).sum())
        a["ratio"] += float(r.sum())
        a["step2"] += float((lr * m / (v + eps)).pow(2).sum())
        a["below"] += int((v < eps).sum())
        live = v >= eps
        a["ratio_live"] += float(r[live].sum())
        a["step2_live"] += float((lr * m / (v + eps))[live].pow(2).sum())
        if g.endswith("_ln") or g == "trunk_ln":
            (a["ln_gain"] if n.endswith("weight") else a["ln_bias"]).append(p)
    out = []
    for g, a in acc.items():
        rms = (a["w2"] / a["n"]) ** 0.5
        out.append({"run": run, "seed": k, "step": step_t, "group": g, "n": a["n"], "norm": f"{a['w2'] ** 0.5:.5g}",
                    "rms": f"{rms:.5g}", "adam_ratio": f"{a['ratio'] / a['n']:.4g}",
                    "rel_adam_step": f"{(a['step2'] / a['n']) ** 0.5 / max(rms, 1e-12):.4g}",
                    "below_eps": f"{a['below'] / a['n']:.4g}",
                    "adam_ratio_live": f"{a['ratio_live'] / max(a['n'] - a['below'], 1):.4g}",
                    "rel_adam_step_live": f"{(a['step2_live'] / max(a['n'] - a['below'], 1)) ** 0.5 / max(rms, 1e-12):.4g}",
                    "ln_gain_mean": f"{float(th.cat(a['ln_gain']).mean()):.4g}" if a["ln_gain"] else "",
                    "ln_bias_absmean": f"{float(th.cat(a['ln_bias']).abs().mean()):.4g}" if a["ln_bias"] else ""})
    return out


def main(out):
    w = None
    with open(out, "w", newline="") as f:
        for run, pat in RUNS.items():
            for k in (1, 2, 3):
                zs = sorted(glob.glob(pat.format(k=k)), key=lambda p: int(re.search(r"ppo_(\d+)_steps", p).group(1)))
                for z in zs:
                    for r in rows_for(run, k, z):
                        if w is None:
                            w = csv.DictWriter(f, fieldnames=list(r))
                            w.writeheader()
                        w.writerow(r)
                print(run, k, len(zs), flush=True)


if __name__ == "__main__":
    main(sys.argv[1])
