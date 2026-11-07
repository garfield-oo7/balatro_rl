"""Read-only: per-round income sanity check from the pilot (money cannot appear from nowhere). Rates only."""
import json, sys
from collections import defaultdict
res = json.load(open(sys.argv[1]))["results"]
for r in res:
    if r["arm"] != "A": continue
    ev_by = defaultdict(list)
    for e in r["events"]: ev_by[e["seed"]].append(e)
    incomes, worst = [], None
    for row in r["rows"]:
        visits = row["visits"]; evs = ev_by[row["seed"]]
        # split events into visits by NextRound boundaries (shop+pack events only)
        groups, cur = [], []
        for e in evs:
            if e["phase"] not in ("shop", "pack_opening"): continue
            cur.append(e)
            if e["action"] == "NextRound": groups.append(cur); cur = []
        if cur: groups.append(cur)
        for k in range(min(len(visits), len(groups)) - 1):
            spend = 0
            for e in groups[k]:
                if e["action"] in ("BuyCard", "Reroll") and isinstance(e["cost"], (int, float)): spend += e["cost"]
                if e["action"] == "SellJoker" and isinstance(e["cost"], (int, float)): spend -= e["cost"] // 2  # approx sell value
            inc = visits[k + 1]["dollars_in"] - visits[k]["dollars_in"] + spend
            incomes.append(inc)
            if worst is None or inc > worst[0]: worst = (inc, row["seed"], k, visits[k]["ante"], visits[k]["dollars_in"], visits[k + 1]["dollars_in"], spend)
    incomes.sort()
    n = len(incomes)
    print(f"{r['agent']} arm A: rounds {n}; income per round median {incomes[n//2]}, p90 {incomes[int(n*.9)]}, max {incomes[-1]}; "
          f"worst (inc, seed, visit k, ante, $in_k, $in_k+1, spend_k) {worst}")
    # the max-dollars game trajectory
    mx = max(r["rows"], key=lambda x: max(v["dollars_in"] for v in x["visits"]))
    print(f"   max-dollar game: visits {len(mx['visits'])}, dollars at shops {mx['dollars_at_shops']}, interest {mx['interest']}")
    # sells with gained > cost: what follows the sell
    for row in r["rows"]:
        evs = ev_by[row["seed"]]
        for i, e in enumerate(evs[:-1]):
            if e["action"] == "SellJoker" and isinstance(e["cost"], (int, float)) and evs[i+1]["dollars"] - e["dollars"] > e["cost"]:
                print(f"   sell>cost: seed {row['seed']} ante {e['ante']} {e['key']} cost {e['cost']} $ {e['dollars']} -> next event {evs[i+1]['action']} {evs[i+1]['phase']} $ {evs[i+1]['dollars']}")
