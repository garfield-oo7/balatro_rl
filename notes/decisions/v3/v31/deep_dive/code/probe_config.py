"""Check 5 (optimizer and init) and check 4 (actor/critic gradient isolation), on a fresh model built as the trainer
builds it and on the s1 finals.

usage: python probe_config.py  -> data/config.json
"""
import json

import numpy as np
import torch as th

import common


def groups(pol) -> dict:
    out: dict[str, int] = {}
    for n, p in pol.named_parameters():
        g = n.split(".")[0] + ("." + n.split(".")[1] if n.startswith(("pi_features_extractor", "vf_features_extractor",
                                                                       "mlp_extractor", "hand_head", "shop_head")) else "")
        out[g] = out.get(g, 0) + p.numel()
    return out


def optimizer_report(pol) -> dict:
    opt = pol.optimizer
    in_opt = [p for g in opt.param_groups for p in g["params"]]
    ids = [id(p) for p in in_opt]
    named = dict(pol.named_parameters())
    missing = [n for n, p in named.items() if id(p) not in set(ids)]
    frozen = [n for n, p in named.items() if not p.requires_grad]
    return {"param_groups": len(opt.param_groups), "lr": [g["lr"] for g in opt.param_groups],
            "eps": [g.get("eps") for g in opt.param_groups], "betas": [g.get("betas") for g in opt.param_groups],
            "params_in_optimizer": len(in_opt), "unique_in_optimizer": len(set(ids)),
            "named_params": len(named), "missing_from_optimizer": missing, "frozen": frozen,
            "optimizer_class": type(opt).__name__}


def ortho_report(pol) -> dict:
    """For each Linear: how close W W^T (or W^T W) is to gain^2 I (orthogonal init) and the bias norm; at step 0 this
    says which layers got SB3's ortho init and with what gain."""
    out = {}
    for n, mod in pol.named_modules():
        if isinstance(mod, th.nn.Linear):
            w = mod.weight.detach()
            g = w @ w.T if w.shape[0] <= w.shape[1] else w.T @ w
            gain2 = float(g.diagonal().mean())
            off = float((g - th.diag(g.diagonal())).abs().max())
            out[n] = {"shape": list(w.shape), "gain": round(gain2 ** 0.5, 4), "max_offdiag": round(off, 4),
                      "orthogonal": off < 1e-4 * max(gain2, 1e-8) + 1e-5,
                      "bias_norm": None if mod.bias is None else round(float(mod.bias.detach().norm()), 4)}
    return out


def isolation(model, kind: str) -> dict:
    """Backward of the value alone and of the log-probability alone on real decisions: which parameter groups get a
    gradient from each."""
    store, masks, names, _ = common.load_states(f"states_{kind}_s1")
    idx = np.arange(256)
    obs = common.tens(common.obs_for(kind, {k: v[idx] for k, v in store.items()}))
    pol = model.policy
    acts = th.as_tensor(np.array([np.flatnonzero(m)[0] for m in masks[idx]]))
    res = {}
    for what in ("value", "logp"):
        pol.zero_grad(set_to_none=True)
        v, lp, ent = pol.evaluate_actions(obs, acts, action_masks=th.as_tensor(masks[idx]))
        (v.sum() if what == "value" else lp.sum()).backward()
        res[what] = sorted({".".join(n.split(".")[:2]) if n.startswith("mlp_extractor") else n.split(".")[0]
                            for n, p in pol.named_parameters() if p.grad is not None and float(p.grad.abs().sum()) > 0})
    pol.zero_grad(set_to_none=True)
    return res


def main() -> None:
    out = {}
    for kind in ("v31", "v3"):
        m, env = common.fresh(kind)
        pol = m.policy
        out[f"{kind}_fresh"] = {
            "class": type(pol).__name__, "net_arch": pol.net_arch, "activation": pol.activation_fn.__name__,
            "share_features_extractor": pol.share_features_extractor, "ortho_init": pol.ortho_init,
            "policy_kwargs": {k: str(v) for k, v in m.policy_kwargs.items()},
            "params_total": sum(p.numel() for p in pol.parameters()), "params_by_group": groups(pol),
            "optimizer": optimizer_report(pol), "linears": ortho_report(pol),
            "menu_weights": [round(float(x), 4) for x in pol.menu_weights.data],
        }
        env.close()
        f = common.load(kind, 1)
        out[f"{kind}_final_s1"] = {"params_total": sum(p.numel() for p in f.policy.parameters()),
                                   "optimizer": optimizer_report(f.policy), "isolation": isolation(f, kind),
                                   "menu_weights": [round(float(x), 4) for x in f.policy.menu_weights.data],
                                   "lr_now": f.policy.optimizer.param_groups[0]["lr"]}
    common.DATA.mkdir(exist_ok=True)
    (common.DATA / "config.json").write_text(json.dumps(out, indent=1))
    for k, v in out.items():
        print(k, {kk: vv for kk, vv in v.items() if kk not in ("linears",)})


if __name__ == "__main__":
    main()
