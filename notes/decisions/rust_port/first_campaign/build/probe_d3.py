"""(d) control: does the game state hold Lua's per-frame values where the observation shows the config value?"""
import sys, json
sys.path.insert(0, sys.argv[1] + "/scripts")
import numpy as np
from evaluate import make_env
from jackdaw.env.observation import center_key_id, NUM_CENTER_KEYS

KEYS = ("j_joker", "j_swashbuckler", "j_stencil", "j_throwback")
ids = {center_key_id(k): k for k in KEYS}
env = make_env(seed_prefix="FCD", honest_menu=True, discard_menu=True, actions=640)
obs, _ = env.reset(seed=796211)
g = env.unwrapped.live_game
for k in KEYS:
    g.debug_add(k)
for step in range(60):
    legal = np.flatnonzero(env.action_masks()); tbl = env.action_table
    skip = [i for i in legal if tbl[i].action_type == 3]; play = [i for i in legal if tbl[i].action_type == 0]
    a = skip[0] if (skip and step < 20) else (play[0] if play else legal[0])
    obs, _, term, trunc, _ = env.step(int(a))
    if term or trunc: break
    if step in (5, 25, 59):
        d = env.unwrapped.live_game.to_dict()
        jok = d["areas"]["jokers"] if "areas" in d else d["jokers"]
        jok = jok.get("cards", jok) if isinstance(jok, dict) else jok
        print("step", step, env._phase(), "skips", d.get("skips"))
        for c in jok:
            key = c.get("center_key") or c.get("key") or c.get("center")
            ab = c.get("ability", {})
            print(f"   state {key}: mult {ab.get('mult')} x_mult {ab.get('x_mult')}")
        for row in obs["joker"]:
            k = ids.get(int(round(row[0] * NUM_CENTER_KEYS)))
            if k: print(f"   obs   {k}: col10 {row[10]:.4f} (2**-1 = {2**row[10]-1:.3f}) col11 {row[11]:.4f}")
