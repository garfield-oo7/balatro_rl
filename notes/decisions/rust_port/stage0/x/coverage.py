"""Stage 0 (x) PROTOTYPE: what the Python logs exercised (events per board). Usage: coverage.py DUMP.jsonl..."""
import collections, gzip, json, sys
for path in sys.argv[1:]:
    lines = (gzip.open(path, "rt") if path.endswith(".gz") else open(path)).read().splitlines(); head = json.loads(lines[0])
    for ln in lines[1:]:
        b = json.loads(ln); c = collections.Counter(); names = [j["center"] for j in b["jokers"]]
        for s in b["samples"]:
            prev_size = b["hand_size"]; prev_j = len(b["jokers"])
            for h in s["hands"]:
                c["hands"] += 1
                c["jokers removed in play"] += len(h["jokers_removed"])
                c["hands with dollars"] += bool(h["dollars_earned"])
                c["cards destroyed (py keeps)"] += len(h["cards_destroyed"])
                c["hands with card mutations"] += bool(h["cards_changed"])
                c["rng keys drawn"] = max(c["rng keys drawn"], len(h["rng_after"]))
            for r in s["rounds"]:
                c["rounds"] += 1
                c["rounds paying != 0"] += r["paid"] != 0
                c["pool flag set"] += bool(r["pool_flags"])
            sizes = [r["state_after"]["hand_size"] for r in s["rounds"]]
            c["hand size changed over sequence"] += sizes[-1] != b["hand_size"]
            c["jokers lost by end"] += len(b["jokers"]) - len(s["rounds"][-1]["jokers_after"])
        keys = sorted({k for s in b["samples"] for r in s["rounds"] for k in r["rng_after"]})
        print(head["seed"], head["variant"], b["name"], names, dict(c), "streams:", keys)
