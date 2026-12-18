"""Q2, Q4, Q5: one PPO update replayed exactly as the run made it, measured by phase and by module.

Usage (one process at a time; read-only on jobs/; output to scratch, then copied into data/):

    update_probe.py --zip CKPT.zip --seed K --out OUT.json [--heldout 256] [--lr-mults 1,0.5]

Steps, per checkpoint (the trainer's --resume order, from kl_analysis/probe.py cmd_update):
  1. Load, restore the bundle, replay the run's own in-flight games on its TRAIN deals and collect the 8,192-decision
     rollout with SB3's own collect_rollouts. With lr multiplier 1 the update is the run's own: its logged approx_kl
     must match the log row at ckpt + 16384 (gate: 10M s1 matched to 1e-8 for both runs).
  2. Before the update: the policy gradient (PPO loss at ratio 1 plus the entropy term, actor parameters only) on the
     rollout's first half (envs 0-3) and second half (envs 4-7), advantages normalised per half. Per module: the
     cosine between the halves, raw and after Adam's preconditioning (divide by sqrt(v_hat) + eps from the optimizer
     state). A cosine near 1 means the two halves of the batch agree on the direction; near 0, the direction is noise.
  3. Held-out decisions: `--heldout` steps x 8 envs from the pre-update policy's sampled play on KLAN<seed>x deals.
  4. SB3's train() with the run's restored minibatch order, once per lr multiplier (the RNG is reset each time).
     Per module: pre-clip gradient norm (mean over minibatches), RMS parameter step, relative step |dtheta|/|theta|.
     Per phase, on the rollout and on the held-out set: exact KL(old || new), entropy, RMS change of the centred
     legal logits, top-action change rate; kl_analysis/probe.py's term-swap KLs on the rollout.
"""
from __future__ import annotations

import argparse
import copy
import json
import sys
import time
from pathlib import Path

import numpy as np
import torch as th

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[2] / "kl_analysis"))
import probe  # noqa: E402  (puts the worktree's scripts/ on sys.path, sets 1 thread)

th.set_num_threads(2)


def fine_group(kind: str, name: str) -> str:
    """Module-level groups, named the same in both policies where the role is the same."""
    n = name.replace("pi_features_extractor.", "features_extractor.")
    if n.startswith(("vf_features_extractor", "mlp_extractor.value_net", "value_net")):
        return "critic"
    if n == "menu_weights":
        return "menu"
    if n.startswith("action_net"):
        return "action_net"
    if n.startswith("mlp_extractor.policy_net."):
        return {"0": "trunk_ln", "1": "trunk_l1", "3": "trunk_l2"}[n.split(".")[2]]
    if kind == "v31":
        if n.startswith("features_extractor.queries"):
            return "attn_query"
        if n.startswith("features_extractor.key_emb"):
            return "key_emb"
        if n.startswith("features_extractor.sets."):
            s, layer = n.split(".")[2], n.split(".")[3]
            return f"enc_{s}_{'ln' if layer == '4' else 'mlp'}"
        if n.startswith("hand_head."):
            return "hand_" + n.split(".")[1]
        if n.startswith("shop_head."):
            return "shop_" + n.split(".")[1]
    else:
        if n.startswith("slot_head."):
            return {"0": "hand_inp", "2": "hand_out"}[n.split(".")[1]]
        if n.startswith("key_emb"):
            return "key_emb"
        for p, g in (("shop_row", "shop_inp"), ("shop_ctx", "shop_ctx"), ("shop_mid", "shop_mid"),
                     ("shop_out", "shop_out"), ("shop_offer", "shop_offer")):
            if n.startswith(p):
                return g
    return "other"


probe.group_of = fine_group          # Instrument and group_rms_step look group_of up at call time


def unique_params(pol):
    """(name, param) once per tensor; pi_features_extractor aliases features_extractor."""
    seen, out = set(), []
    for n, p in pol.named_parameters():
        if id(p) not in seen:
            seen.add(id(p))
            out.append((n, p))
    return out


def tens(obs, s, e):
    return {k: th.as_tensor(v[s:e]) for k, v in obs.items()}


def half_gradients(model, kind, obs, masks, actions, adv, chunk=256):
    """Policy gradient (ratio-1 PPO surrogate + ent_coef x entropy loss) on each half of the rollout, per module."""
    pol = model.policy
    params = [(n, p) for n, p in unique_params(pol) if fine_group(kind, n) != "critic"]
    n = len(masks)
    halves = {"A": (0, n // 2), "B": (n // 2, n)}   # buffer is env-major after SB3's flatten: envs 0-3, then 4-7
    grads = {}
    for h, (s, e) in halves.items():
        a = adv[s:e]
        a = (a - a.mean()) / (a.std() + 1e-8)
        pol.zero_grad(set_to_none=True)
        for c in range(s, e, chunk):
            ce = min(c + chunk, e)
            _v, logp, ent = pol.evaluate_actions(tens(obs, c, ce), th.as_tensor(actions[c:ce]).long(),
                                                 action_masks=masks[c:ce])
            w = (ce - c) / (e - s)
            loss = -(th.as_tensor(a[c - s:ce - s]) * logp).mean() * w - model.ent_coef * ent.mean() * w
            loss.backward()
        grads[h] = {nm: (p.grad.detach().clone() if p.grad is not None else th.zeros_like(p)) for nm, p in params}
    pol.zero_grad(set_to_none=True)
    opt = pol.optimizer
    eps, b2 = opt.defaults["eps"], opt.defaults["betas"][1]
    precond = {}
    for nm, p in params:
        st = opt.state.get(p)
        if st:
            v = st["exp_avg_sq"] / (1 - b2 ** float(st["step"]))
            precond[nm] = 1.0 / (v.sqrt() + eps)
    out = {}
    for mode in ("raw", "adam"):
        acc = {}
        for nm, _p in params:
            g = fine_group(kind, nm)
            ga, gb = grads["A"][nm].flatten(), grads["B"][nm].flatten()
            if mode == "adam":
                pc = precond.get(nm)
                if pc is None:
                    continue
                ga, gb = ga * pc.flatten(), gb * pc.flatten()
            for key in (g, "ALL_ACTOR"):
                d = acc.setdefault(key, [0.0, 0.0, 0.0])
                d[0] += float(ga @ gb)
                d[1] += float(ga @ ga)
                d[2] += float(gb @ gb)
        out[mode] = {g: {"cos": d[0] / max((d[1] * d[2]) ** 0.5, 1e-30), "norm_A": d[1] ** 0.5, "norm_B": d[2] ** 0.5}
                     for g, d in acc.items()}
    return out


def phase_metrics(p_old, p_new, obs, masks, chunk=256):
    """Per phase: exact KL, entropy, RMS change of the centred legal logits, top-action change rate, TV distance."""
    rows = {k: [] for k in ("kl", "ent", "dlogit", "flip", "tv", "phase")}
    with th.no_grad():
        for s in range(0, len(masks), chunk):
            o = tens(obs, s, s + chunk)
            m = th.as_tensor(masks[s:s + chunk])
            lo = p_old.get_distribution(o, action_masks=m.numpy()).distribution.logits
            ln = p_new.get_distribution(o, action_masks=m.numpy()).distribution.logits
            lo = th.where(m, lo, th.zeros_like(lo))
            ln = th.where(m, ln, th.zeros_like(ln))
            rows["kl"].append(probe.kl(lo, ln, m))
            rows["ent"].append(probe.entropy(lo, m))
            cnt = m.sum(1).clamp_min(1)
            d = th.where(m, ln - lo, th.zeros_like(lo))
            d = th.where(m, d - (d.sum(1) / cnt).unsqueeze(1), th.zeros_like(d))     # log-probs: shift-free change
            rows["dlogit"].append(((d ** 2).sum(1) / cnt).sqrt())
            rows["flip"].append((lo.masked_fill(~m, -1e9).argmax(1) != ln.masked_fill(~m, -1e9).argmax(1)).float())
            rows["tv"].append(0.5 * th.where(m, (lo.exp() - ln.exp()).abs(), th.zeros_like(lo)).sum(1))
            rows["phase"].append(th.as_tensor(probe.phase_of(o)))
    r = {k: th.cat(v).numpy() for k, v in rows.items()}
    res = {"n": int(len(r["kl"])), "mean_kl": float(r["kl"].mean()), "phases": {}}
    tot = r["kl"].sum()
    for code, name in probe.PHASES.items():
        sel = r["phase"] == code
        if sel.any():
            res["phases"][name] = {"n": int(sel.sum()), "share_decisions": float(sel.mean()),
                                   "mean_kl": float(r["kl"][sel].mean()),
                                   "share_kl": float(r["kl"][sel].sum() / tot) if tot > 0 else 0.0,
                                   "entropy": float(r["ent"][sel].mean()),
                                   "rms_dlogit": float(r["dlogit"][sel].mean()), "top_flip": float(r["flip"][sel].mean()),
                                   "tv": float(r["tv"][sel].mean())}
    return res


SHARED = ("trunk_ln", "trunk_l1", "trunk_l2", "attn_query", "key_emb")   # + every enc_* group: the path to the latent


def module_kl(p_old, p_new, kind, obs, masks):
    """Per module group (and two unions): the exact KL by phase when only that group's step is applied."""
    so, sn = p_old.state_dict(), p_new.state_dict()
    groups = sorted({fine_group(kind, n) for n in so} - {"critic"})
    shared = [g for g in groups if g in SHARED or g.startswith("enc_")]
    sets = {g: [g] for g in groups}
    sets["ALL_SHARED(latent path)"] = shared
    sets["ALL_HEADS(after latent)"] = [g for g in groups if g not in shared]
    out = {}
    mix = copy.deepcopy(p_old)
    for name, gs in sets.items():
        sd = {n: (sn[n] if fine_group(kind, n) in gs else so[n]) for n in so}
        mix.load_state_dict(sd)
        r = phase_metrics(p_old, mix, obs, masks)
        out[name] = {"mean_kl": r["mean_kl"], **{p: v["mean_kl"] for p, v in r["phases"].items()}}
    return out


def param_norms(pol, kind):
    s = {}
    for n, p in unique_params(pol):
        g = fine_group(kind, n)
        s[g] = s.get(g, 0.0) + float(p.detach().pow(2).sum())
    return {g: v ** 0.5 for g, v in s.items()}


def main() -> None:
    import v3_train as v3t
    ap = argparse.ArgumentParser()
    ap.add_argument("--zip", required=True)
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--heldout", type=int, default=256, help="held-out steps per env (x 8 envs)")
    ap.add_argument("--lr-mults", default="1")
    ap.add_argument("--module-kl", action="store_true", help="also the KL of applying one module's step alone")
    a = ap.parse_args()
    scratch = Path(a.out).parent
    kind = probe.kind_of(probe.load(a.zip))
    env, args = probe.make_env(kind, None, a.seed, 8, scratch, norm=True, recording=True)
    model = probe.load(a.zip, env)
    bundle = v3t.load_bundle(a.zip)
    sched = v3t.Schedules(**bundle["schedules"])
    v3t.restore(model, bundle)
    v3t.base_of(env)._reset_seeds()
    v3t.apply_schedules(model, sched)
    v3t.restore_rng(model, bundle)
    model._setup_learn(total_timesteps=8192, callback=None, reset_num_timesteps=False)
    callback = model._init_callback(None)
    t0 = time.time()
    v3t.apply_schedules(model, sched)
    model.collect_rollouts(model.env, callback, model.rollout_buffer, n_rollout_steps=model.n_steps)
    v3t.apply_schedules(model, sched)
    buf = model.rollout_buffer
    rng_np, rng_th = np.random.get_state(), th.get_rng_state()
    next(buf.get(model.batch_size))                  # flatten in place once (draws a permutation; RNG reset below)
    obs, masks = buf.observations, buf.action_masks.astype(bool)
    actions, adv = buf.actions.reshape(-1), buf.advantages.reshape(-1)
    out = {"zip": a.zip, "kind": kind, "seed": a.seed, "num_timesteps": int(bundle["num_timesteps"]),
           "lr": float(model.lr_schedule(model._current_progress_remaining)), "ent_coef": float(model.ent_coef),
           "collect_s": round(time.time() - t0, 1), "param_norm": param_norms(model.policy, kind),
           "n_params": {}, "adam": probe.adam_state_report(model, kind)}
    for n, p in unique_params(model.policy):
        g = fine_group(kind, n)
        out["n_params"][g] = out["n_params"].get(g, 0) + p.numel()
    t0 = time.time()
    out["grad_split"] = half_gradients(model, kind, obs, masks, actions, adv)
    out["grad_split_s"] = round(time.time() - t0, 1)
    henv, _ = probe.make_env(kind, f"KLAN{a.seed}x", a.seed, 8, scratch, norm=False)
    hobs, hmasks, _names = probe.collect(model, henv, a.heldout, a.seed)
    henv.close()
    sd0 = copy.deepcopy(model.policy.state_dict())
    opt0 = copy.deepcopy(model.policy.optimizer.state_dict())
    lp0 = buf.log_probs.copy()
    old = copy.deepcopy(model.policy)
    base_sched = model.lr_schedule
    out["updates"] = {}
    for mult in [float(x) for x in a.lr_mults.split(",")]:
        model.policy.load_state_dict(sd0)
        model.policy.optimizer.load_state_dict(copy.deepcopy(opt0))
        buf.log_probs[:] = lp0
        model.lr_schedule = (lambda f, m=mult: base_sched(f) * m)
        np.random.set_state(rng_np)
        th.set_rng_state(rng_th)
        before = {n: p.detach().clone() for n, p in unique_params(model.policy)}
        t0 = time.time()
        with probe.Instrument(model, kind, [], {}) as ins:
            model.train()
        logged = {k.split("/")[1]: float(x) for k, x in model.logger.name_to_value.items() if k.startswith("train/")}
        dn, bn = {}, {}
        for n, p in unique_params(model.policy):
            g = fine_group(kind, n)
            dn[g] = dn.get(g, 0.0) + float((p.detach() - before[n]).pow(2).sum())
            bn[g] = bn.get(g, 0.0) + float(before[n].pow(2).sum())
        actor = [g for g in dn if g != "critic"]
        step2 = sum(dn[g] for g in actor)
        res = {"train_s": round(time.time() - t0, 1), "logged": logged,
               "grad_norm_preclip": {"mean": float(np.mean(ins.norms)),
                                     "share_clipped": float(np.mean(np.array(ins.norms) > model.max_grad_norm))},
               "grad_norm_by_group_mean": {g: float(np.mean([d.get(g, 0.0) for d in ins.groups])) for g in ins.groups[0]},
               "step_norm": {g: dn[g] ** 0.5 for g in dn},
               "rel_step": {g: (dn[g] / max(bn[g], 1e-30)) ** 0.5 for g in dn},
               "actor_step_norm": step2 ** 0.5,
               "rollout": phase_metrics(old, model.policy, obs, masks),
               "heldout": phase_metrics(old, model.policy, hobs, hmasks)}
        res["kl_per_actor_step2"] = res["rollout"]["mean_kl"] / max(step2, 1e-30)
        if mult == 1.0:
            res["terms"] = probe.summarise(probe.run_compare(old, model.policy, obs, masks))
            if a.module_kl:
                res["module_kl"] = module_kl(old, model.policy, kind, obs, masks)
        out["updates"][str(mult)] = res
        print(mult, json.dumps({"logged_kl": logged.get("approx_kl"), "clip": logged.get("clip_fraction"),
                                "exact_kl": res["rollout"]["mean_kl"], "heldout_kl": res["heldout"]["mean_kl"],
                                "s": res["train_s"]}), flush=True)
    model.lr_schedule = base_sched
    env.close()
    Path(a.out).write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
