"""Hand-type mix of A2's V3_DEV plays (minimum cards per play bounds Play order's extra steps). Read-only.
Usage: python3 -I hand_types.py results.json"""
import collections as C, json, sys
d = json.load(open(sys.argv[1]))
c = C.Counter(h["hand_type"] for r in d["results"] for h in r["hands"])
n = sum(c.values())
for k, v in c.most_common():
    print(f"{k:20s} {v:7d} {v / n:6.1%}")
