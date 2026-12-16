"""Check 4 detail: the critic's first layer after LayerNorm, as probe_terms.trunk_mix does for the actor: the LayerNorm
input's std and each input block's share of the first layer's pre-activation, step 0 and final, both policies.

usage: python probe_critic.py  -> data/critic.json
"""
import json

import numpy as np
import torch as th

import common
from v31_policy import SETS
from v3_policy import MENU_KEYS, ROW_KEYS


def blocks(pol, kind):
    sp = pol.observation_space.spaces
    if kind == "v31":
        names = [(k, int(np.prod(sp[k].shape))) for k in ("global", "v3", "hand_summary", "entity_counts")]
        names += [(f"{s}.{p}", 64) for s in SETS for p in ("sum", "max", "attn")]
        return names + [("shop_rows.sum", 64), ("shop_rows.max", 64)]
    names = [(k, int(np.prod(sp[k].shape))) for k in sp if k not in MENU_KEYS and k not in ROW_KEYS]
    return names + [("shop_rows.sum", 64), ("shop_rows.max", 64), ("held_joker_emb", 8)]


def mix(pol, obs, kind):
    feats = pol.extract_features(obs)[1]
    ln, lin = pol.mlp_extractor.value_net[0], pol.mlp_extractor.value_net[1]
    x = ln(feats)
    off, parts, raw = 0, {}, {}
    for nm, w in blocks(pol, kind):
        sl = slice(off, off + w)
        parts[nm] = float((x[:, sl] @ lin.weight[:, sl].T).pow(2).sum(1).mean())
        raw[nm] = float(feats[:, sl].pow(2).mean().sqrt())
        off += w
    assert off == feats.shape[1], (off, feats.shape)
    tot = sum(parts.values())
    group = {}
    for nm, v in parts.items():
        g = nm.split(".")[0]
        group[g] = group.get(g, 0.0) + v / tot
    return {"ln_input_std_mean": float(feats.std(1).mean()), "share": {k: round(v, 4) for k, v in sorted(group.items(), key=lambda kv: -kv[1])},
            "raw_rms": {k: round(v, 4) for k, v in raw.items()}}


out = {}
for kind in ("v31", "v3"):
    store, masks, names, _ = common.load_states(f"states_{kind}_s1")
    idx = np.random.default_rng(0).choice(len(masks), 1500, replace=False)
    obs = common.tens(common.obs_for(kind, {k: v[idx] for k, v in store.items()}))
    for step in ("fresh", "final"):
        if step == "fresh":
            m, env = common.fresh(kind, 1)
            env.close()
        else:
            m = common.load(kind, 1)
        with th.no_grad():
            out[f"{kind}_{step}"] = mix(m.policy, obs, kind)
        print(kind, step, out[f"{kind}_{step}"]["ln_input_std_mean"], out[f"{kind}_{step}"]["share"])
(common.DATA / "critic.json").write_text(json.dumps(out, indent=1))
