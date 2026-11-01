"""shop01 round-0 smoke checks (runs/shop01_smoke_labels, seeds 6000-6299): (a) the plan's identity check, the first 6
recorded games against scripted_shop.play_seed with ft01_s1@1M + C (blinds, steps, jokers at end); (b) table length per
shop phase and overflow past the 32-row cap; (c) label types and rules."""
import collections, json, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
sys.path.insert(0, "scripts")
D = Path("runs/shop01_smoke_labels")

def replay(seed):
    import scripted_shop as ss
    from evaluate import make_env
    from sb3_contrib import MaskablePPO
    m = MaskablePPO.load("runs/ft01_s1/ckpt/ppo_1000000_steps.zip", device="cpu")
    r = ss.play_seed(make_env(honest_menu=True, discard_menu=True, actions=640), m, ss.ShopController("C"), seed)
    return seed, (r["blinds"], r["steps"], r["jokers_at_end"])

with ProcessPoolExecutor(6) as ex:
    got = dict(ex.map(replay, range(6000, 6006)))
same = 0
for s, v in got.items():
    j = json.loads((D / f"game_{s}.json").read_text())
    same += (j["blinds"], j["steps"], j["jokers_at_end"]) == v
print(f"(a) identity: {same} of 6 recorded games equal play_seed (blinds, steps, jokers_at_end)")
tl, lt, rules, over = collections.defaultdict(list), collections.Counter(), collections.Counter(), collections.Counter()
for f in sorted(D.glob("game_*.npz")):
    z = np.load(f)
    if "label" not in z.files:
        continue
    for ph, n, t, r in zip(z["phase"], z["table_len"], z["label_type"], z["rule"]):
        tl[str(ph)].append(int(n)); lt[int(t)] += 1; rules[str(r)] += 1
        over[str(ph)] += int(n > 32)
from jackdaw.env import ActionType
for ph, v in tl.items():
    print(f"(b) {ph}: {len(v)} decisions, table length max {max(v)}, p99 {np.percentile(v, 99):.0f}, mean {np.mean(v):.1f}; over the cap {over[ph]}")
print("(c) label types", {ActionType(k).name: v for k, v in lt.most_common()})
print("    rules", dict(rules.most_common()))
