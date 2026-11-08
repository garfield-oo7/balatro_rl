"""Rust side of the converter check. Usage: load_check.py converted.json [native.json]
Prints: load ok, re-export diff (fields Rust rewrites on import), diff vs native, state_hash stability."""
import json, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "upstream_0ca1802"))
import canon
from jackdaw.core import Game
conv = canon.from_json_compatible(json.load(open(sys.argv[1])))
g = Game.from_dict(conv)
back = g.to_dict()
print("LOAD ok phase", g.phase)
print("RE-EXPORT diff:", canon.diff(conv, back, limit=40) or "none")
h1 = g.state_hash(); g2 = Game.from_dict(back); print("state_hash stable:", h1 == g2.state_hash())
if len(sys.argv) > 2:
    nat = json.load(open(sys.argv[2]))
    import re, collections
    lines = canon.diff(back, nat, limit=100000)
    groups = collections.OrderedDict()
    for ln in lines:
        path, _, vals = ln.partition(": ")
        key = re.sub(r"\[\d+\]", "[*]", path)
        groups.setdefault(key, []).append(vals)
    print("VS NATIVE diff (conv-loaded != native), grouped:")
    for k, v in groups.items():
        print(f"  {k}  x{len(v)}  e.g. {v[0]}  {sorted(set(v))[:3] if len(set(v)) > 1 else ''}")
