"""Shop sells per shop visit vs mid-blind sells, skips, joker buys and full-slot visits, per copy, in the 600 curve games
at 5M of L, A2 and v3.1. Read-only. Usage: sells.py
Shop sells: `events` with phase "shop" and action SellJoker; mid-blind sells: `hand_events` with action SellJoker;
shop visits: rows[].shop_visits; joker buys: `events` BuyCard whose key starts with "j_"; full slots: rows[].visits with
5 or more jokers held on entry (field n_jokers_in, if present)."""
import json
from collections import Counter

JOBS = "/Users/garfield007/personal_projects/balatro_rl/jobs"
CURVES = {"L": f"{JOBS}/v31t/run/eval/v3_1L_5M_dev200", "A2": f"{JOBS}/v3a2/run/eval/curves/v3_0_short_5013504_dev200",
          "v31": f"{JOBS}/v31/run/eval/curves/v3_1_5013504_dev200"}
for n, p in CURVES.items():
    d = json.load(open(f"{p}/results.json"))
    for r in d["results"]:
        visits = sum(x["shop_visits"] for x in r["rows"])
        shop_sell = sum(e["phase"] == "shop" and e["action"] == "SellJoker" for e in r["events"])
        mid_sell = sum(e["action"] == "SellJoker" for e in r["hand_events"])
        jbuy = sum(e["action"] == "BuyCard" and str(e.get("key", "")).startswith("j_") for e in r["events"])
        skips = sum(len(m.get("skips", [])) for m in r["mech"])
        jend = Counter(x["n_jokers_at_end"] for x in r["rows"])
        full = sum(x["n_jokers_at_end"] >= 5 for x in r["rows"])
        print(f"{n:4} {r['agent']:15} visits {visits:5}  shop sells {shop_sell:4} ({shop_sell/visits:.3f}/visit)  "
              f"mid-blind sells {mid_sell:4}  joker buys {jbuy/200:.2f}/game  skips {skips/200:.2f}/game  "
              f"games ending with 5 jokers {full}/200")
    print(" visit keys:", sorted(d["results"][0]["rows"][0]["visits"][0].keys()))
