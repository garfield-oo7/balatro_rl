"""(e) repro: score API finding 780004 step 44 (same observation, different action mask, 42404f6 vs 0.2.3).
Replays traj_split.py's driver (run07_s1, honest menu, seed prefix SAPI, greedy, torch 1 thread) on game seed 780004
and dumps, at STEP, the mask, the action table, the phase and the hand. Usage: repro_e.py PORT CKPT STEP OUT.json"""
import json, sys
from pathlib import Path
import numpy as np
port, ckpt, STEP, out = Path(sys.argv[1]), sys.argv[2], int(sys.argv[3]), sys.argv[4]
sys.path.insert(0, str(port / "scripts"))
import torch
from sb3_contrib import MaskablePPO
from evaluate import make_env
torch.set_num_threads(1)
try:
    import rust_score as rs
    rs.set_rng_mode("copy")
except ImportError:
    pass
env = make_env(seed_prefix="SAPI", honest_menu=True)
model = MaskablePPO.load(ckpt, device="cpu")
obs, _ = env.reset(seed=780004)
acts = []
for step in range(STEP + 1):
    mask = env.action_masks()
    if step == STEP:
        base = env.unwrapped
        tbl = getattr(env, "action_table", None) or getattr(base, "action_table", None) or getattr(base, "_action_table", None)
        def fa(x):
            return {"type": int(getattr(x, "action_type", -1)), "card": list(getattr(x, "card_target", None) or []),
                    "entity": getattr(x, "entity_target", None)} if not isinstance(x, (tuple, list)) else str(x)
        rows = [fa(x) for x in tbl] if tbl is not None else None
        try:
            phase = env._phase()
        except Exception:
            phase = str(getattr(base, "raw_state", {}).get("phase", "?"))
        json.dump({"step": step, "acts": acts, "phase": phase, "mask": mask.astype(int).tolist(),
                   "table": rows, "obs_sha": {k: __import__("hashlib").sha256(np.ascontiguousarray(v).tobytes()).hexdigest()[:12]
                                              for k, v in sorted(obs.items())}}, open(out, "w"))
        break
    a = int(model.predict(obs, action_masks=mask, deterministic=True)[0])
    acts.append(a)
    obs, r, term, trunc, info = env.step(a)
print("done", out)
# pack contents at STEP (appended for classification)
g = env.unwrapped.live_game
print("PACK", [(getattr(c, "center_key", None) or getattr(c, "key", None) or repr(c)[:80]) for c in g.pack_cards])
print("HAND", [(getattr(c, "edition", None)) for c in g.hand])
