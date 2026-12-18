"""Check 3 follow-up: how many of the hand head's 64 hidden units still tell one slot from another inside a decision.

A unit whose pre-activation is pushed past the tanh knee by the per-decision context term gives the same output to every
slot of that decision; it then adds a constant to all play/discard logits (softmax-invariant among them) and passes
almost no gradient to the slot features. For each hand decision and unit: the std over the decision's legal
play/discard slots of tanh(pre) and the mean tanh'(pre) = 1 - tanh^2. Same for A2's slot head (its latent columns are
the context term), and the latent's own size.

usage: python probe_units.py [SEED]  -> data/units_s<SEED>.json
"""
import json
import sys

import numpy as np
import torch as th
import torch.nn.functional as F

import common
from probe_terms import raw_logits
from slot_head import slot_features, slot_layout
from v31_policy import gather_sum, slot_features_n


def v31_pre(pol, obs, latent):
    menu = th.stack([obs[k] for k in pol.menu_keys], -1)
    refs = obs["hand_refs"]
    on = (refs[..., 0] > 0.5) & (obs["global"][:, 1] > 0.5).unsqueeze(1)
    b, a = th.nonzero(on, as_tuple=True)
    hc = obs["hand_card"].float()
    r = th.round(refs[b, a]).long()
    h = pol.hand_head
    x = th.cat([slot_features_n(hc, th.round(obs["entity_counts"][:, 0]), b, r[:, 1:]),
                F.one_hot((r[:, 0] - 1).clamp(0, 1), 2).float(), menu[b, a]], 1)
    slot = h["inp"](x) + gather_sum(h["enc"](pol.pi_features_extractor.encode("hand_card", hc)), b, r[:, 1:])
    ctx = h["ctx"](latent)
    return b, a, slot, ctx, h["out"].weight[0]


def v3_pre(pol, obs, latent):
    menu = th.stack([obs[k] for k in pol.menu_keys], -1)
    kind, sel, on = slot_layout(obs)
    idx = th.nonzero(on).squeeze(1)
    kind, sel = kind[idx], sel[idx]
    in_hand = (th.arange(8) < th.round(obs["entity_counts"][idx, 0]).unsqueeze(1)).float()
    feat = th.cat([slot_features(obs["hand_card"][idx].float(), sel, in_hand), F.one_hot(kind, 3)[..., 1:].float(),
                   menu[idx, :436]], -1)
    W, bias = pol.slot_head[0].weight, pol.slot_head[0].bias
    nf = feat.shape[-1]
    live = kind > 0
    bb, aa = th.nonzero(live, as_tuple=True)
    slot = feat[bb, aa] @ W[:, :nf].T + bias
    ctx = th.zeros(latent.shape[0], W.shape[0])
    ctx[idx] = latent[idx] @ W[:, nf:].T
    return idx[bb], aa, slot, ctx, pol.slot_head[2].weight[0]


def shop_pre(kind, pol, obs, latent):
    """The shop head's first layer, split into the per-row term and the per-decision context term."""
    from v3_policy import key_inputs, shop_rows
    b, a, rows = shop_rows(obs)
    if kind == "v31":
        sh = pol.shop_head
        return b, a, sh["inp"](key_inputs(rows, pol.pi_features_extractor.key_emb)), sh["ctx"](latent), sh["out"].weight[0]
    return b, a, pol.shop_row(key_inputs(rows, pol.key_emb)), pol.shop_context(obs, latent), pol.shop_out.weight[0]


def stats(b, a, slot, ctx, w_out, masks) -> dict:
    legal = th.as_tensor(masks)[b, a]
    b, slot = b[legal], slot[legal]
    pre = slot + ctx[b]
    t = th.tanh(pre)
    disc, deriv, n_dec = [], [], 0
    for d in th.unique(b):
        s = b == d
        if s.sum() < 2:
            continue
        n_dec += 1
        disc.append((t[s].std(0) > 0.05).float().sum())
        deriv.append((1 - t[s] ** 2).mean())
    # the slot logit spread each unit could add: |w_out| x std over slots, summed
    return {"decisions": n_dec, "discriminating_units_mean": float(th.stack(disc).mean()),
            "discriminating_units_p10": float(th.stack(disc).quantile(0.1)),
            "mean_tanh_deriv": float(th.stack(deriv).mean()),
            "rms_slot_term": float(slot.pow(2).mean().sqrt()), "rms_ctx_term": float(ctx[b].pow(2).mean().sqrt()),
            "rms_ctx_across_decisions_per_unit": float(ctx[th.unique(b)].std(0).mean()),
            "out_w_abs_sum": float(w_out.abs().sum())}


def main() -> None:
    seed = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    res = {}
    for kind in ("v31", "v3"):
        store, masks, names, _ = common.load_states(f"states_{kind}_s{seed}")
        ph = store["global"][:, :6].argmax(1)
        hand = np.flatnonzero((ph == 1) & (store["entity_counts"][:, 0] <= 8))[:300]
        obs = common.tens(common.obs_for(kind, {k: v[hand] for k, v in store.items()}))
        shop = np.flatnonzero((ph == 3) | (ph == 4))[:400]
        sobs = common.tens(common.obs_for(kind, {k: v[shop] for k, v in store.items()}))
        for step in ("fresh", 540672, 1032192, 3047424, 10027008, 20004864, "final"):
            if step == "fresh":
                model, env = common.fresh(kind, seed)
                env.close()
            else:
                model = common.load(kind, seed, step)
            pol = model.policy
            with th.no_grad():
                _, latent = raw_logits(pol, obs)
                parts = (v31_pre if kind == "v31" else v3_pre)(pol, obs, latent)
                row = stats(*parts, masks[hand])
                row["latent_rms"] = float(latent.pow(2).mean().sqrt())
                _, slat = raw_logits(pol, sobs)
                row["shop"] = stats(*shop_pre(kind, pol, sobs, slat), masks[shop])
                row["ctx_weight_norm"] = float((pol.hand_head["ctx"].weight if kind == "v31"
                                                else pol.slot_head[0].weight[:, -latent.shape[1]:]).norm())
            res[f"{kind}_{step}"] = row
            print(kind, step, {k: ({kk: round(vv, 3) for kk, vv in v.items()} if isinstance(v, dict) else round(v, 3))
                               for k, v in row.items()}, flush=True)
    (common.DATA / f"units_s{seed}.json").write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
