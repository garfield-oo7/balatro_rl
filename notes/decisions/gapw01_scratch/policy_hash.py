import sys, hashlib
sys.path.insert(0, "scripts")
from sb3_contrib import MaskablePPO
m = MaskablePPO.load(sys.argv[1], device="cpu")
h = hashlib.sha256()
for k, v in sorted(m.policy.state_dict().items()):
    h.update(k.encode()); h.update(v.cpu().numpy().tobytes())
print(h.hexdigest())
