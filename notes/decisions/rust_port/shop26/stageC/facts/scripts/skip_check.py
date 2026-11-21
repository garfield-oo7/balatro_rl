"""Blind-skip and shop-clock check on one out: per game, blind_index runs 1, 2, 3, ... and NextRound events equal
shop_visits. Usage: python skip_check.py OUT_DIR (reads OUT_DIR/results.json; prints counts)."""
import json
import sys
from collections import Counter, defaultdict

d = json.load(open(sys.argv[1] + "/results.json"))
c = Counter()
for r in d["results"]:
    bl, ev = defaultdict(list), defaultdict(int)
    for b in r["blinds"]:
        bl[int(b["seed"])].append(int(b["blind_index"]))
    for e in r["events"]:
        ev[int(e["seed"])] += e["action"] == "NextRound"
    for x in r["rows"]:
        s = int(x["seed"])
        c["games"] += 1
        c["blind_index_gap"] += bl[s] != list(range(1, len(bl[s]) + 1))
        c["nextround_ne_shop_visits"] += ev[s] != int(x["shop_visits"])
print(dict(c))
