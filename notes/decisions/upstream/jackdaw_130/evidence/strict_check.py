"""Strict check of the step model: in every blind, steps entry_step+1..end_step = plays + discards_used (+ in-hand
sells/uses). Usage: python3 -I strict_check.py results.json"""
import collections as C, json, sys
d = json.load(open(sys.argv[1]))
t = C.Counter()
for res in d["results"]:
    plays = C.defaultdict(set)
    for h in res["hands"]:
        plays[(h["seed"], h["blind_no"])].add(h["step"])
    for b in res["blinds"]:
        n = b["end_step"] - b["entry_step"]
        diff = n - b["hands_played"] - b["discards_used"]
        t[("all", diff)] += 1
        if b["blind_key"] in ("bl_wheel", "bl_house", "bl_mark", "bl_fish"):
            t[("four", diff)] += 1
for k, v in sorted(t.items()):
    print(k, v)
