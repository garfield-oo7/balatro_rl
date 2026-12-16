"""A2's shop-head saturation (share of hidden units with |tanh| > 0.95, h = tanh(shop_row(x) + shop_context)) at 1M and
5M on the shop states of latent_probe.py (6 deals, hand <= 8), to compare with L's and v3.1's in latent_probe.csv.
Usage: a2_shop_sat.py"""
import numpy as np
import torch as th
import latent_probe as lp
from sb3_contrib import MaskablePPO
from shop_head import KEY
from v3_policy import shop_rows

states, masks = lp.collect(6)
shop = [lp.to_hand8(o) for o in states if lp.phase(o) == "shop" and round(float(o["entity_counts"][0])) <= 8][:300]
obs = lp.stack(shop)
for st in (1032192, 5013504):
    vals = []
    for k in (1, 2, 3):
        pol = MaskablePPO.load(lp.A2.format(k=k) + f"/ckpt/ppo_{st}_steps.zip", device="cpu").policy
        pol.set_training_mode(False)
        with th.no_grad():
            pi, _ = pol.extract_features(obs)
            lat = pol.mlp_extractor.forward_actor(pi)
            b, a, rows = shop_rows(obs)
            key = th.round(rows[..., KEY]).long().clamp(0, pol.n_keys)
            x = th.cat([rows[..., :KEY], rows[..., KEY + 1:], pol.key_emb(key)], -1)
            h = th.tanh(pol.shop_row(x) + pol.shop_context(obs, lat)[b])
        vals.append((h.abs() > 0.95).float().mean().item())
    print(f"A2 step {st}: shop-head saturation per copy {' / '.join(f'{v:.2f}' for v in vals)}, mean {np.mean(vals):.2f} "
          f"({len(shop)} shop states)")
