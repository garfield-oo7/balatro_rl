"""shop01b pre-change oracle: shop01_s1/final.zip's shop-head logits on recorded shop and pack_opening decisions
(first 400 from round-2 games 4500-4519), saved before shop_head.py changes so the test can assert bit-identity."""
import sys, glob
import numpy as np, torch
sys.path.insert(0, "scripts")
from sb3_contrib import MaskablePPO
torch.set_num_threads(2)
m = MaskablePPO.load("runs/shop01_s1/final.zip", device="cpu")
keys = sorted(m.observation_space.spaces)
obs = {k: [] for k in keys}; ph = []
for f in sorted(glob.glob("runs/shop01_labels_r2/game_45[01]?.npz")):
    z = np.load(f)
    if "label" not in z.files: continue
    for k in keys: obs[k].append(z["obs_" + k])
    ph.append(z["phase"])
obs = {k: np.concatenate(v)[:400] for k, v in obs.items()}; ph = np.concatenate(ph)[:400]
with torch.no_grad():
    t = {k: torch.as_tensor(v) for k, v in obs.items()}
    lat = m.policy.extract_latent(t)
    lg = m.policy.shop_logits(t, lat).numpy()
np.savez_compressed("tests/fixtures/shop01b_oracle.npz", logits=lg, phase=ph, **{"obs_" + k: v for k, v in obs.items()})
print(len(ph), dict(zip(*np.unique(ph, return_counts=True))), lg.shape)
pk = ph == "pack_opening"
print("pack_opening shop_item counts", np.unique(np.round(obs["entity_counts"][pk, 3]), return_counts=True))
print("shop counts", np.unique(np.round(obs["entity_counts"][~pk, 3]), return_counts=True))
