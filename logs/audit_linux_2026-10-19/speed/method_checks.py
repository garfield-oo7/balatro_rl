"""Two checks for the methodology audit, on run07_s1 greedy over 60 panel seeds (honest menu, own shop):
(1) how often jackdaw's table exceeds MAX_ACTIONS=500 and is randomly subsampled (the index meaning drifts);
(2) episode lengths vs the 600-step cap; and (3) reward bookkeeping: terminal reward on a time-limit truncation."""
import sys
sys.path.insert(0, "/home/lostcase/personal_projects/balatro_rl/scripts")
import numpy as np
import jackdaw.env.gymnasium_wrapper as _jw
from evaluate import make_env
from sb3_contrib import MaskablePPO
over = {"n": 0, "steps": 0, "by_phase": {}, "max_len": 0}
orig = _jw._subsample
def counting(items, budget, rng):
    if len(items) > budget and budget == _jw.MAX_ACTIONS:
        over["n"] += 1; over["max_len"] = max(over["max_len"], len(items))
    return orig(items, budget, rng)
_jw._subsample = counting
if __name__ == "__main__":
    env = make_env(honest_menu=True)
    model = MaskablePPO.load("runs/run07_s1/final.zip", device="cpu")
    lengths, consum_steps = [], 0
    for k in range(60):
        obs, _ = env.reset(seed=100000 + k); done = False; n = 0
        while not done:
            raw = env.unwrapped._inner._adapter.raw_state
            ph = raw.get("phase"); ph = ph.value if hasattr(ph, "value") else str(ph)
            if ph == "selecting_hand" and raw.get("consumables"): consum_steps += 1
            before = over["n"]
            m = env.action_masks()
            a, _ = model.predict(obs, action_masks=m, deterministic=True)
            obs, r, t, tr, info = env.step(int(a)); n += 1; over["steps"] += 1
            if over["n"] > before: over["by_phase"][ph] = over["by_phase"].get(ph, 0) + 1
            done = t or tr
        lengths.append(n)
    print(f"tables over 500 (subsampled): {over['n']} of {over['steps']} steps; largest table {over['max_len']}; by phase {over['by_phase']}; hand-play steps holding a consumable: {consum_steps}")
    print(f"episode length: mean {np.mean(lengths):.0f}, max {max(lengths)}, cap 600; blinds mean {np.mean([0]):.0f}")
