"""(d) probe 2: Swashbuckler / Stencil / Throwback with free slots and a skip, through play and the shop, on 0.2.3.
Prints obs["joker"] cols 10-11 against 42404f6's rule (Card.set_ability's config value) at each phase change."""
import sys
sys.path.insert(0, sys.argv[1] + "/scripts")
import numpy as np
from evaluate import make_env
from jackdaw.env.observation import center_key_id, NUM_CENTER_KEYS
from rust_shop_view import PER_FRAME_FIELDS
from jackdaw.env.game_spec import FactoredAction

KEYS = ("j_joker", "j_swashbuckler", "j_stencil", "j_throwback")
ids = {center_key_id(k): k for k in KEYS}
env = make_env(seed_prefix="FCD", honest_menu=True, discard_menu=True, actions=640)
rng = np.random.default_rng(1)
diffs = total = 0
for seed in range(796211, 796216):
    obs, _ = env.reset(seed=seed)
    g = env.unwrapped.live_game
    for k in KEYS:
        g.debug_add(k)
    last = None
    for step in range(150):
        mask = env.action_masks()
        legal = np.flatnonzero(mask)
        tbl = env.action_table
        types = {i: tbl[i].action_type for i in legal}
        skip = [i for i in legal if types[i] == 3]          # SkipBlind first: Throwback counts skips
        play = [i for i in legal if types[i] == 0]
        a = skip[0] if (skip and step < 40) else (play[0] if play else int(rng.choice(legal)))
        obs, _, term, trunc, _ = env.step(int(a))
        ph = env._phase()
        for row in obs["joker"]:
            k = ids.get(int(round(row[0] * NUM_CENTER_KEYS)))
            if k in PER_FRAME_FIELDS:
                total += 1
                f = PER_FRAME_FIELDS[k]
                want10 = np.log2(1 + f["mult"]) if "mult" in f else None
                want11 = f.get("x_mult")
                bad = (want10 is not None and abs(row[10] - want10) > 1e-6) or (want11 is not None and abs(row[11] - want11) > 1e-6)
                diffs += bad
                if bad and ph != last:
                    print(f"seed {seed} step {step} {ph:15s} {k:15s} col10 {row[10]:.4f} col11 {row[11]:.4f} 42404f6 {f}")
        last = ph
        if term or trunc:
            break
print(f"rows of the three keys: {total}, differing from 42404f6's rule: {diffs}")
