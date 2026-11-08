import json
from jackdaw.core import GameBuilder
g = GameBuilder(seed="JRUSHAPE1").select_blind().joker("j_bloodstone").build()
d = g.to_dict()
def shape(x, depth=0, maxd=2):
    if isinstance(x, dict):
        return {k: (shape(v, depth+1) if depth < maxd else type(v).__name__) for k, v in x.items()}
    if isinstance(x, list):
        return [shape(x[0], depth+1)] if x else []
    return repr(x)[:40]
print(json.dumps(shape(d), indent=1)[:6000])
print(sorted(d["areas"].keys()))
print(json.dumps(d["areas"]["hand"][0], indent=None)[:1500])
print(json.dumps(d["areas"]["jokers"][0])[:1200])
print(json.dumps(d["rng"])[:800])
