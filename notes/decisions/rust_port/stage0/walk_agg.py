"""Aggregate walk_rs.py *.agg.json: (phase, action, field pattern) -> walks with the diff, total count, example.
Usage: walk_agg.py DIR"""
import collections, glob, json, re, sys
tot = collections.Counter(); walks = collections.Counter(); ex = {}; steps = collections.Counter()
for p in sorted(glob.glob(sys.argv[1] + "/*.jsonl.agg.json")):
    for (ph, act), k, n, e in json.load(open(p)):
        key = (ph, act, k); tot[key] += n; walks[key] += 1; ex.setdefault(key, e)
for p in sorted(glob.glob(sys.argv[1] + "/*.rs.log")):
    for l in open(p):
        if l.startswith("SUMMARY"):
            d = eval(l.split(" ", 2)[2].split(" native")[0]); steps.update(d)
print("steps:", dict(steps))
for key, n in sorted(tot.items(), key=lambda kv: (kv[0][0], kv[0][1], -kv[1])):
    print(f"{key[0]:15s} {key[1]:14s} {key[2]:60s} steps={n:4d} walks={walks[key]:3d}  e.g. {ex[key][:90]}")
