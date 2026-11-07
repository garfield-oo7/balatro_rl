"""Count Spectral handling in recorded shop-phase events (runs/*/ckpt/*.jsonl written by scripted_shop.run_job).

Read-only. Per agent and arm: games, Spectral packs opened, Spectral cards picked (by key), Spectral consumables
used or sold in shop phases, and any Spectral bought. Arm A rows are the network's own shop.
Usage: .balatro/bin/python notes/research/spectral_probe/count_recorded.py
"""
import glob
import json
from collections import Counter, defaultdict

games = Counter(); ev = defaultdict(Counter); picks = defaultdict(Counter); arcana = defaultdict(Counter)
seen = set()
for path in sorted(glob.glob("runs/*/ckpt/*.jsonl")):
    for line in open(path):
        if not line.strip():
            continue
        d = json.loads(line)
        if "row" not in d:   # evaluate.py panel rows (no shop events)
            continue
        row = d["row"]
        name = path.split("/")[-1].rsplit(".", 1)[0].split("_part")[0]
        k = (name, row["seed"], json.dumps(d.get("thresholds"), sort_keys=True))
        if k in seen:
            continue
        seen.add(k)
        games[name] += 1
        for e in d.get("events", []):
            a, key, s = e["action"], e["key"], e["set"]
            if a == "OpenBooster":
                ev[name]["open_" + key.rsplit("_", 2)[0].replace("p_", "") if key.startswith("p_") else "open_?"] += 1
            if s == "Spectral":
                ev[name][a + "_spectral"] += 1
                if a == "PickPackCard":
                    picks[name][key] += 1
            if a == "PickPackCard" and s in ("Tarot", "Planet") :
                arcana[name][s] += 1
for name in sorted(games):
    print(f"{name:28s} games {games[name]:5d}  " + " ".join(f"{k}={v}" for k, v in sorted(ev[name].items())))
    if picks[name]:
        print(" " * 30 + "spectral picks: " + " ".join(f"{k}={v}" for k, v in picks[name].most_common()))
