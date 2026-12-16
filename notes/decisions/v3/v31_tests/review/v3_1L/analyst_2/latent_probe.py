"""Latent size, head saturation and a 1% latent-nudge sensitivity at 1M-5M for arm L, v3.1 and A2 (CPU, 2 threads).

Usage: latent_probe.py OUT_DIR [N_DEALS]
States: greedy play of arm L s1 final.zip on V3_DEV deals 1100000.. (N_DEALS, default 6), every decision kept; A2
reads only the states with at most 8 hand cards, converted to its hand_cap 8 layout (as the deep dive's
neon/probe_internals_a.py does). The same states feed every checkpoint.
Per checkpoint, per phase (blind_select, hand_play, shop, pack):
  trunk   L2 norm and RMS of the actor trunk output (mlp_extractor.forward_actor), what every head read in v3.1
  head_in the latent the heads read: for L, latent_ln(trunk); for A2 and v3.1 the trunk output itself
  sat     shop phase: share of shop-head hidden units with |tanh| > 0.95 (v3.1 and L: tanh(inp(row) + ctx(latent)));
          hand phase (v3.1 and L only): the hand head's hidden units, same test
  kl1     mean KL(pi || pi') where pi' uses trunk * (1 + 0.01 * N(0, 1)) elementwise, masked by the legal actions
For L: the LayerNorm's gain (mean |weight|) and bias norm. Writes OUT_DIR/latent_probe.csv.
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

import numpy as np
import torch as th

th.set_num_threads(2)
REPO = Path("/Users/garfield007/.t3/worktrees/balatro_rl/v3.1-build-55f8aa3092516fb0")
sys.path.insert(0, str(REPO / "scripts"))
from sb3_contrib import MaskablePPO  # noqa: E402
from evaluate import make_env  # noqa: E402

JOBS = Path("/Users/garfield007/personal_projects/balatro_rl/jobs")
L = str(JOBS / "v31t/run/runs/jackdaw_0.2.3/v3_1L_s{k}")
V31 = str(JOBS / "v31/run/runs/jackdaw_0.2.3/v3_1_s{k}")
A2 = str(JOBS / "v3a2/run/runs/jackdaw_0.2.3/v3_0_short_s{k}")
STEPS_L = [1032192, 2015232, 3047424, 4030464, 5005312]
STEPS_REF = [1032192, 2015232, 3047424, 4030464, 5013504]
PHASES = {0: "blind_select", 1: "hand_play", 3: "shop", 4: "pack"}


def phase(o):
    return PHASES.get(int(np.argmax(o["global"][:6])), "other")


def to_hand8(o):
    out = {}
    for k, v in o.items():
        if k == "hand_refs":
            continue
        if k == "hand_card":
            out[k] = v[:8].copy()
        elif k == "entity_counts":
            e = v.copy()
            e[0] = min(e[0], 8.0)
            out[k] = e
        else:
            out[k] = v.copy()
    return out


def collect(n_deals):
    env = make_env(honest_menu=True, discard_menu=True, actions=2304, shop_actions=True, max_steps=1000, obs_version="v3",
                   reward_mode="v3", shop_visit_cap=30, hand_cap=32)
    m = MaskablePPO.load(L.format(k=1) + "/final.zip", device="cpu")
    states, masks = [], []
    for i in range(n_deals):
        obs, _ = env.reset(seed=1_100_000 + i)
        done = False
        while not done:
            mk = np.asarray(env.action_masks(), dtype=bool)
            states.append({k: v.copy() for k, v in obs.items()})
            masks.append(mk.copy())
            a, _ = m.predict(obs, action_masks=mk, deterministic=True)
            obs, _, term, trunc, _ = env.step(int(a))
            done = term or trunc
    return states, masks


def stack(lst):
    return {k: th.as_tensor(np.stack([o[k] for o in lst]), dtype=th.float32) for k in lst[0]}


@th.no_grad()
def probe(model, obs_list, masks, is_l, is_v31, g):
    pol = model.policy
    pol.set_training_mode(False)
    obs = stack(obs_list)
    mask = th.as_tensor(np.stack(masks))
    pi_feat, _ = pol.extract_features(obs)
    trunk = pol.mlp_extractor.forward_actor(pi_feat)
    head_in = pol.latent_ln(trunk) if is_l else trunk

    def logits(lat):
        pol._menu = pol._bias_inputs(obs)
        z = pol._logits_from_latent(lat)
        return th.log_softmax(z.masked_fill(~mask, -1e9), -1)

    lp = logits(trunk)
    lq = logits(trunk * (1 + 0.01 * th.randn(trunk.shape, generator=g)))
    kl = (lp.exp() * (lp - lq)).sum(-1)
    out = {"trunk_l2": trunk.norm(dim=1).mean().item(), "trunk_rms": trunk.pow(2).mean(1).sqrt().mean().item(),
           "head_l2": head_in.norm(dim=1).mean().item(), "head_rms": head_in.pow(2).mean(1).sqrt().mean().item(),
           "kl1": kl.mean().item(), "n": len(obs_list), "sat": float("nan")}
    ph = phase(obs_list[0])
    if is_v31 and ph == "shop":
        from v3_policy import key_inputs, shop_rows
        b, a, rows = shop_rows(obs)
        h = th.tanh(pol.shop_head["inp"](key_inputs(rows, pol.pi_features_extractor.key_emb))
                    + pol.shop_head["ctx"](pol.shop_context(obs, head_in))[b])
        out["sat"] = (h.abs() > 0.95).float().mean().item()
    if is_v31 and ph == "hand_play":
        b, a, _ = pol.hand_logits(obs, head_in, th.stack([obs[k] for k in pol.menu_keys], dim=-1))
        # recompute the hidden layer for saturation (hand_logits returns only the output)
        refs = obs["hand_refs"]
        from v31_policy import gather_sum, slot_features_n
        import torch.nn.functional as F
        r = th.round(refs[b, a]).long()
        hc = obs["hand_card"].float()
        head = pol.hand_head
        enc = head["enc"](pol.pi_features_extractor.encode("hand_card", hc))
        menu = th.stack([obs[k] for k in pol.menu_keys], dim=-1)
        x = th.cat([slot_features_n(hc, th.round(obs["entity_counts"][:, 0]), b, r[:, 1:]),
                    F.one_hot((r[:, 0] - 1).clamp(0, 1), 2).float(), menu[b, a]], 1)
        h = th.tanh(head["inp"](x) + gather_sum(enc, b, r[:, 1:]) + head["ctx"](head_in)[b])
        out["sat"] = (h.abs() > 0.95).float().mean().item()
    return out


def main(outdir, n_deals):
    states, masks = collect(n_deals)
    by = {}
    for o, m in zip(states, masks):
        by.setdefault(phase(o), []).append((o, m))
    print({k: len(v) for k, v in by.items()})
    g = th.Generator().manual_seed(0)
    rows = []
    for name, root, steps, is_l, is_v31 in (("L", L, STEPS_L, True, True), ("v31", V31, STEPS_REF, False, True),
                                            ("A2", A2, STEPS_REF, False, False)):
        for k in (1, 2, 3):
            for st in steps:
                model = MaskablePPO.load(str(Path(str(root).format(k=k)) / f"ckpt/ppo_{st}_steps.zip"), device="cpu")
                extra = {}
                if is_l:
                    ln = model.policy.latent_ln
                    extra = {"ln_gain": ln.weight.abs().mean().item(), "ln_bias_l2": ln.bias.norm().item()}
                for ph in ("blind_select", "hand_play", "shop", "pack"):
                    lst = by.get(ph, [])
                    if not is_v31:
                        lst = [(to_hand8(o), m) for o, m in lst if round(float(o["entity_counts"][0])) <= 8]
                    lst = lst[:300]
                    if not lst:
                        continue
                    r = probe(model, [o for o, _ in lst], [m for _, m in lst], is_l, is_v31, g)
                    rows.append({"recipe": name, "copy": k, "step": st, "phase": ph, **r, **extra})
                print(name, k, st, " ".join(f"{x['phase']}:{x['trunk_rms']:.2f}/{x['head_rms']:.2f}/kl{x['kl1']:.4f}"
                                            f"/sat{x['sat']:.2f}" for x in rows if x['recipe'] == name
                                            and x['copy'] == k and x['step'] == st), flush=True)
    keys = list(rows[0].keys() | {"ln_gain", "ln_bias_l2"})
    order = ["recipe", "copy", "step", "phase", "n", "trunk_l2", "trunk_rms", "head_l2", "head_rms", "sat", "kl1",
             "ln_gain", "ln_bias_l2"]
    with open(f"{outdir}/latent_probe.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=[c for c in order if c in keys])
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 6)
