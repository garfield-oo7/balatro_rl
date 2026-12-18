"""Per-game agent steps and decision mix in A2's V3_DEV record (final policy, greedy), for the sub-step estimate.
Read-only. Usage: python3 -I steps_per_game.py results.json"""
import collections as C, json, sys
d = json.load(open(sys.argv[1]))
t = C.Counter(); g = 0
for res in d["results"]:
    for m in res["mech"]:
        g += 1
        t["agent_steps"] += m["agent_steps"]
        for k, v in m["actions"].items():
            t["act " + k] += v
    for b in res["blinds"]:
        n = b["end_step"] - b["entry_step"]
        t["hand-play steps"] += n
        if b["n_jokers_entry"] >= 2:
            t["hand-play steps, >=2 jokers at entry"] += n
    for r in res["rows"]:
        t["rows steps"] += r["steps"]; t["hand_decisions"] += r["hand_decisions"]
    for h in res["hands"]:
        t["plays"] += 1
print("games", g)
for k, v in sorted(t.items()):
    print(f"{k:45s} {v:9d} {v / g:8.2f}/game")
