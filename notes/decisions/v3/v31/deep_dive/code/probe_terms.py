"""Checks 2 and 3: logit scales, NEG handling, hand/shop head saturation, pooling health and the trunk's input mix, for
v3.1 and A2 at step 0, 1M, 10M and the final, on each final's own collected decisions (states_<kind>_s1).

usage: python probe_terms.py [SEED]  -> data/terms_s<SEED>.json
"""
import json
import math
import sys

import numpy as np
import torch as th
import torch.nn.functional as F
from stable_baselines3.common.preprocessing import preprocess_obs

import common
from slot_head import slot_features, slot_layout
from v3_policy import MENU_KEYS, ROW_KEYS, key_inputs, shop_phase, shop_rows
from v31_policy import SETS, gather_sum, slot_features_n

NEG_CUT = -1e7
SAT = 0.97
PH = {0: "blind", 1: "hand", 2: "round_eval", 3: "shop", 4: "pack", 5: "over"}


def rms(x: th.Tensor) -> float:
    return float(x.pow(2).mean().sqrt()) if x.numel() else float("nan")


def phase(obs) -> th.Tensor:
    return obs["global"][:, :6].argmax(1)


def logits_of(pol, obs, masks) -> th.Tensor:
    return pol.get_distribution(obs, action_masks=masks).distribution.logits  # masked (SB3 sets -1e8 off the mask)


def raw_logits(pol, obs) -> th.Tensor:
    """Unmasked logits (before the mask), via the policy's own path."""
    pol._menu = pol._bias_inputs(obs)
    latent = pol.mlp_extractor.forward_actor(pol.extract_features(obs)[0])
    return pol._logits_from_latent(latent), latent


def v31_terms(pol, obs, latent) -> dict:
    menu = th.stack([obs[k] for k in pol.menu_keys], -1)
    refs = obs["hand_refs"]
    on = (refs[..., 0] > 0.5) & (obs["global"][:, 1] > 0.5).unsqueeze(1)
    b, a = th.nonzero(on, as_tuple=True)
    out = {}
    if len(b):
        hc = obs["hand_card"].float()
        r = th.round(refs[b, a]).long()
        cards = r[:, 1:]
        h = pol.hand_head
        enc_rows = pol.pi_features_extractor.encode("hand_card", hc)
        x = th.cat([slot_features_n(hc, th.round(obs["entity_counts"][:, 0]), b, cards),
                    F.one_hot((r[:, 0] - 1).clamp(0, 1), 2).float(), menu[b, a]], 1)
        t_inp, t_enc, t_ctx = h["inp"](x), gather_sum(h["enc"](enc_rows), b, cards), h["ctx"](latent)[b]
        pre = t_inp + t_enc + t_ctx
        # the menu channels' own share of the inp term
        w = h["inp"].weight
        t_menu = menu[b, a] @ w[:, -5:].T
        out["hand_head"] = {"slots": len(b), "rms_inp": rms(t_inp), "rms_inp_menu_part": rms(t_menu), "rms_enc": rms(t_enc),
                            "rms_ctx": rms(t_ctx), "rms_pre": rms(pre), "sat_frac": float((th.tanh(pre).abs() > SAT).float().mean()),
                            "out_w_norm": float(h["out"].weight.norm()), "out_b": float(h["out"].bias),
                            "inp_w_menu_cols_norm": float(w[:, -5:].norm()), "inp_w_other_cols_norm": float(w[:, :-5].norm()),
                            "x_rms_by_block": {"sum15": rms(x[:, :15]), "max15": rms(x[:, 15:30]), "sel17": rms(x[:, 30:47]),
                                               "kept17": rms(x[:, 47:64]), "count": rms(x[:, 64:65]), "kind": rms(x[:, 65:67]),
                                               "menu5": rms(x[:, 67:72])}}
    if shop_phase(obs).any():
        b, a, rows = shop_rows(obs)
        sh = pol.shop_head
        pre = sh["inp"](key_inputs(rows, pol.pi_features_extractor.key_emb)) + sh["ctx"](latent)[b]
        mid = sh["mid"](th.tanh(pre))
        out["shop_head"] = {"rows": len(b), "rms_pre": rms(pre), "sat_frac": float((th.tanh(pre).abs() > SAT).float().mean()),
                            "rms_mid_pre": rms(mid), "sat_frac_mid": float((th.tanh(mid).abs() > SAT).float().mean()),
                            "out_w_norm": float(sh["out"].weight.norm())}
    return out


def v3_terms(pol, obs, latent) -> dict:
    menu = th.stack([obs[k] for k in pol.menu_keys], -1)
    kind, sel, on = slot_layout(obs)
    out = {}
    idx = th.nonzero(on).squeeze(1)
    if len(idx):
        kind, sel = kind[idx], sel[idx]
        in_hand = (th.arange(8) < th.round(obs["entity_counts"][idx, 0]).unsqueeze(1)).float()
        feat = th.cat([slot_features(obs["hand_card"][idx].float(), sel, in_hand), F.one_hot(kind, 3)[..., 1:].float(),
                       menu[idx, :436]], -1)
        W, bias = pol.slot_head[0].weight, pol.slot_head[0].bias
        nf = feat.shape[-1]
        t_feat = feat @ W[:, :nf].T
        t_menu = menu[idx, :436] @ W[:, nf - 5:nf].T
        t_lat = (latent[idx] @ W[:, nf:].T).unsqueeze(1)
        pre = t_feat + t_lat + bias
        live = kind > 0
        out["slot_head"] = {"slots": int(live.sum()), "rms_feat": rms(t_feat[live]), "rms_feat_menu_part": rms(t_menu[live]),
                            "rms_latent": rms(t_lat.expand_as(pre)[live]), "rms_pre": rms(pre[live]),
                            "sat_frac": float((th.tanh(pre[live]).abs() > SAT).float().mean()),
                            "out_w_norm": float(pol.slot_head[2].weight.norm())}
    if shop_phase(obs).any():
        b, a, rows = shop_rows(obs)
        ctx = pol.shop_context(obs, latent)[b]
        x = key_inputs(rows, pol.key_emb)
        pre = pol.shop_row(x) + ctx
        mid = pol.shop_mid(th.tanh(pre))
        out["shop_head"] = {"rows": len(b), "rms_pre": rms(pre), "sat_frac": float((th.tanh(pre).abs() > SAT).float().mean()),
                            "rms_mid_pre": rms(mid), "sat_frac_mid": float((th.tanh(mid).abs() > SAT).float().mean()),
                            "out_w_norm": float(pol.shop_out.weight.norm())}
    return out


def pooling(pol, obs) -> dict:
    """Attention entropy over the valid rows (1 = uniform), query norms, and the max pool's share of dims set by one row."""
    ex = pol.pi_features_extractor
    counts = th.round(obs["entity_counts"])
    out = {}
    for j, name in enumerate(SETS):
        h = ex.encode(name, obs[name])
        n = counts[:, j]
        valid = th.arange(h.shape[1]) < n.unsqueeze(1)
        keep = n >= 2
        if keep.sum() == 0:
            out[name] = {"decisions_with_2plus": 0, "query_norm": float(ex.queries[j].norm())}
            continue
        score = (h @ ex.queries[j] / math.sqrt(h.shape[-1])).masked_fill(~valid, -math.inf)
        w = score.softmax(1)
        ent = -(w * w.clamp_min(1e-12).log()).sum(1)
        rel = (ent / n.clamp_min(2).log())[keep]
        out[name] = {"decisions_with_2plus": int(keep.sum()), "query_norm": float(ex.queries[j].norm()),
                     "attn_entropy_rel_mean": float(rel.mean()), "attn_entropy_rel_p10": float(rel.quantile(0.1)),
                     "attn_max_weight_mean": float(w[keep].max(1).values.mean()),
                     "row_rms": rms(h[valid]), "row_mean_abs": float(h[valid].abs().mean())}
    out["key_emb_row_norm_mean"] = float(ex.key_emb.weight[1:].norm(dim=1).mean())
    out["key_emb_pad_norm"] = float(ex.key_emb.weight[0].norm())
    return out


def trunk_mix(pol, obs, kind: str) -> dict:
    """The first trunk layer after LayerNorm: each input slice's share of the pre-activation (||W_s x_s||^2 / sum)."""
    pre = preprocess_obs(obs, pol.observation_space, normalize_images=False)
    if kind == "v31":
        feats = pol.pi_features_extractor(pre)
        sp = pol.observation_space.spaces
        names = [("global", 235), ("v3", 185), ("hand_summary", 61), ("entity_counts", 5)]
        for s in SETS:
            names += [(f"{s}.sum", 64), (f"{s}.max", 64), (f"{s}.attn", 64)]
    else:
        feats = pol.extract_features(obs)[0]
        keys = sorted(k for k in pol.observation_space.spaces if k not in ROW_KEYS)
        names = [(k, int(np.prod(pol.observation_space.spaces[k].shape))) for k in keys]
    ln, lin = pol.mlp_extractor.policy_net[0], pol.mlp_extractor.policy_net[1]
    x = ln(feats)
    off, parts, raw = 0, {}, {}
    for nm, w in names:
        sl = slice(off, off + w)
        parts[nm] = float((x[:, sl] @ lin.weight[:, sl].T).pow(2).sum(1).mean())
        raw[nm] = rms(feats[:, sl])
        off += w
    assert off == feats.shape[1], (off, feats.shape)
    tot = sum(parts.values())
    group = {}
    for nm, v in parts.items():
        g = nm.split(".")[0] if kind == "v31" else ("menu*" if nm in MENU_KEYS else nm)
        group[g] = group.get(g, 0.0) + v / tot
    units = lin.weight.shape[0]
    absg = {}
    for nm, v in parts.items():
        g = nm.split(".")[0] if kind == "v31" else ("menu*" if nm in MENU_KEYS else nm)
        absg[g] = absg.get(g, 0.0) + v
    return {"share": {k: round(v, 4) for k, v in sorted(group.items(), key=lambda kv: -kv[1])},
            "abs_rms_per_unit": {k: round((v / units) ** 0.5, 4) for k, v in sorted(absg.items(), key=lambda kv: -kv[1])},
            "raw_rms": {k: round(v, 4) for k, v in raw.items()}, "ln_input_std_mean": float(feats.std(1).mean()),
            "ln_gain_mean": float(ln.weight.mean()), "ln_gain_std": float(ln.weight.std())}


def logit_report(pol, obs, masks) -> dict:
    raw, _ = raw_logits(pol, obs)
    ph = phase(obs)
    m = th.as_tensor(masks)
    out = {}
    for p in sorted(set(ph.tolist())):
        sel = ph == p
        L, M = raw[sel], m[sel]
        legal_neg = ((L < NEG_CUT) & M).sum(1)
        Lm = L.masked_fill(~M, float("nan"))
        spread = th.stack([row[~row.isnan()].std() if (~row.isnan()).sum() > 1 else th.tensor(0.0) for row in Lm])
        rng = th.stack([row[~row.isnan()].max() - row[~row.isnan()].min() for row in Lm])
        lp = th.log_softmax(L.masked_fill(~M, -1e8), -1)
        ent = -(lp.exp() * lp.masked_fill(~M, 0)).sum(1)
        out[PH[p]] = {"decisions": int(sel.sum()), "legal_mean": float(M.sum(1).float().mean()),
                      "decisions_with_legal_NEG": int((legal_neg > 0).sum()), "legal_NEG_mean": float(legal_neg.float().mean()),
                      "legal_logit_absmax": float(L.masked_fill(~M, 0).masked_fill(L < NEG_CUT, 0).abs().max()),
                      "legal_logit_std_mean": float(spread.mean()), "legal_logit_range_mean": float(rng.mean()),
                      "entropy_mean": float(ent.mean()), "max_prob_mean": float(lp.exp().max(1).values.mean())}
    return out


def main() -> None:
    seed = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    res = {}
    for kind in ("v31", "v3"):
        store, masks, names, _ = common.load_states(f"states_{kind}_s{seed}")
        ph = store["global"][:, :6].argmax(1)
        rng = np.random.default_rng(0)
        idx = np.concatenate([rng.choice(np.flatnonzero(ph == p), min(400, int((ph == p).sum())), replace=False)
                              for p in (0, 1, 3, 4) if (ph == p).any()])
        obs_np = common.obs_for(kind, {k: v[idx] for k, v in store.items()})
        obs = common.tens(obs_np)
        for step in ("fresh", 1032192, 10027008, "final"):
            if step == "fresh":
                model, env = common.fresh(kind, seed)
                env.close()
            else:
                model = common.load(kind, seed, step)
            pol = model.policy
            with th.no_grad():
                raw, latent = raw_logits(pol, obs)
                row = {"logits": logit_report(pol, obs, masks[idx]),
                       "heads": (v31_terms if kind == "v31" else v3_terms)(pol, obs, latent),
                       "trunk": trunk_mix(pol, obs, kind),
                       "menu_weights": [round(float(x), 4) for x in pol.menu_weights]}
                if kind == "v31":
                    row["pooling"] = pooling(pol, obs)
            res[f"{kind}_{step}"] = row
            print(kind, step, json.dumps(row["heads"])[:600], flush=True)
    (common.DATA / f"terms_s{seed}.json").write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
