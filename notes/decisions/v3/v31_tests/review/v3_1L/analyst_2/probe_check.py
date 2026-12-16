"""Check for latent_probe.py: on the same states, the argmax of the probe's masked logits must equal
model.predict(deterministic=True), per recipe at 5M (copy 1) and phase. Usage: probe_check.py"""
import numpy as np
import torch as th
import latent_probe as lp
from sb3_contrib import MaskablePPO

states, masks = lp.collect(2)
for name, root, st, is_l in (("L", lp.L, 5005312, True), ("v31", lp.V31, 5013504, False), ("A2", lp.A2, 5013504, False)):
    m = MaskablePPO.load(root.format(k=1) + f"/ckpt/ppo_{st}_steps.zip", device="cpu")
    pol = m.policy
    pol.set_training_mode(False)
    for ph in ("blind_select", "hand_play", "shop", "pack"):
        sel = [(o, k) for o, k in zip(states, masks) if lp.phase(o) == ph]
        if name == "A2":
            sel = [(lp.to_hand8(o), k) for o, k in sel if round(float(o["entity_counts"][0])) <= 8]
        obs = lp.stack([o for o, _ in sel])
        mask = th.as_tensor(np.stack([k for _, k in sel]))
        with th.no_grad():
            pi, _ = pol.extract_features(obs)
            pol._menu = pol._bias_inputs(obs)
            z = pol._logits_from_latent(pol.mlp_extractor.forward_actor(pi)).masked_fill(~mask, -1e9)
        mine = z.argmax(-1).numpy()
        ref = np.array([int(m.predict(o, action_masks=k, deterministic=True)[0]) for o, k in sel])
        print(f"{name:4} {ph:12} n={len(sel):3} argmax agrees {np.mean(mine == ref):.3f}")
