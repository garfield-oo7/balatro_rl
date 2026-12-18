"""H1 over time: the norm of each zero-initialised output layer (hand / slot head, shop head) and the menu weights, per
checkpoint. Usage: head_norms.py ZIP... (prints one CSV row per zip; reads policy weights only, no env)."""
import io
import re
import sys
import zipfile

import torch as th

print("zip,step,head_out_w_norm,head_out_b,shop_out_w_norm,menu_weights")
for z in sys.argv[1:]:
    with zipfile.ZipFile(z) as f:
        sd = th.load(io.BytesIO(f.read("policy.pth")), map_location="cpu", weights_only=True)
    head = sd.get("hand_head.out.weight", sd.get("slot_head.2.weight"))
    hb = sd.get("hand_head.out.bias", sd.get("slot_head.2.bias"))
    shop = sd.get("shop_head.out.weight", sd.get("shop_out.weight"))
    step = re.search(r"ppo_(\d+)_steps", z).group(1)
    mw = " ".join(f"{x:.3f}" for x in sd["menu_weights"].tolist())
    print(f"{z.split('/')[-3] if 'jobs' in z else z.split('/')[-2]},{step},{head.norm():.4f},{float(hb):.4f},{shop.norm():.4f},{mw}")
