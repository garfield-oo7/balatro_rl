"""Advisor diagnostic (read-only): tabulate the 30-seed non-panel pilot (scripted_shop.py --pilot, seeds 200000-200029).
Rates only. Blinds, steps and ante-of-death are never printed (the pilot harness hides them on purpose).
Usage: .balatro/bin/python logs/shop02/advisor_s1/pilot_tab.py logs/shop02/advisor_s1/pilot/results.json"""
import json
import sys
from collections import Counter, defaultdict

res = json.load(open(sys.argv[1]))["results"]
SHOP = ("BuyCard", "SellJoker", "Reroll", "OpenBooster", "PickPackCard", "UseConsumable", "SkipPack", "NextRound")
by = {(r["agent"], r["arm"]): r for r in res}


def tab(r):
    rows, ev = r["rows"], r["events"]
    n = len(rows)
    visits = [v for x in rows for v in x["visits"]]
    nv = max(1, len(visits))
    print(f"\n=== {r['agent']} arm {r['arm']}: {n} games, {len(visits)} shop visits ({len(visits)/n:.2f}/game), "
          f"events {len(ev)}; dead ends {sum(x['dead_end'] for x in rows)}, masked taken {sum(x['masked_taken'] for x in rows)}")
    shop_ev = [e for e in ev if e["phase"] in ("shop", "pack_opening")]
    c = Counter(e["action"] for e in shop_ev)
    print("  per game:  " + "  ".join(f"{a} {c[a]/n:.2f}" for a in SHOP))
    print("  per visit: " + "  ".join(f"{a} {c[a]/nv:.2f}" for a in ("BuyCard", "SellJoker", "Reroll", "OpenBooster", "UseConsumable")))
    # buys by set
    bs = Counter(e["set"] for e in shop_ev if e["action"] == "BuyCard")
    print("  BuyCard by set per game: " + "  ".join(f"{k or '?'} {v/n:.2f}" for k, v in bs.most_common()))
    spend = defaultdict(float)
    for e in shop_ev:
        if e["action"] == "BuyCard" and isinstance(e["cost"], (int, float)):
            spend[e["set"]] += e["cost"]
    print("  $ spent on buys per game by set: " + "  ".join(f"{k or '?'} {v/n:.1f}" for k, v in sorted(spend.items(), key=lambda kv: -kv[1])))
    # consumables used
    uc = Counter(e["key"] for e in shop_ev if e["action"] == "UseConsumable")
    print(f"  UseConsumable by key per game (top 8): " + "  ".join(f"{k} {v/n:.2f}" for k, v in uc.most_common(8)))
    bought_cons = Counter(e["key"] for e in shop_ev if e["action"] == "BuyCard" and e["set"] in ("Planet", "Tarot", "Spectral"))
    print(f"  consumables bought by key per game (top 10): " + "  ".join(f"{k} {v/n:.2f}" for k, v in bought_cons.most_common(10)))
    pk = Counter(e["set"] for e in shop_ev if e["action"] == "PickPackCard")
    print("  PickPackCard by set per game: " + "  ".join(f"{k or '?'} {v/n:.2f}" for k, v in pk.most_common()))
    jb = Counter(e["key"] for e in shop_ev if e["action"] == "BuyCard" and e["set"] == "Joker")
    print(f"  jokers bought by key per game (top 10): " + "  ".join(f"{k} {v/n:.2f}" for k, v in jb.most_common(10)))
    # sells: dollars delta to the next event in the same game, vs the sold card's cost
    sells, over, churn, sold_keys = [], 0, 0, Counter()
    by_seed = defaultdict(list)
    for e in ev:
        by_seed[e["seed"]].append(e)
    for seed, evs in by_seed.items():
        bought_this_visit = set()
        for i, e in enumerate(evs):
            if e["action"] == "NextRound":
                bought_this_visit = set()
            if e["action"] == "BuyCard":
                bought_this_visit.add(e["key"])
            if e["action"] == "SellJoker":
                sold_keys[e["key"]] += 1
                nxt = evs[i + 1]["dollars"] if i + 1 < len(evs) else None
                if nxt is not None:
                    gained = nxt - e["dollars"]
                    cost = e["cost"] if isinstance(e["cost"], (int, float)) else None
                    sells.append((gained, cost))
                    if cost is not None and gained > cost:
                        over += 1
                if e["key"] in bought_this_visit:
                    churn += 1
    if sells:
        g = [s[0] for s in sells]
        ratio = [s[0] / s[1] for s in sells if s[1]]
        print(f"  SellJoker: {len(sells)} with a next event; $ gained mean {sum(g)/len(g):.2f} max {max(g)}; "
              f"gained/cost mean {sum(ratio)/max(1,len(ratio)):.2f} max {max(ratio) if ratio else 0:.2f}; gained > cost: {over}; "
              f"sold a key bought in the same visit: {churn}")
    print(f"  jokers sold by key per game (top 8): " + "  ".join(f"{k} {v/n:.2f}" for k, v in sold_keys.most_common(8)))
    # economy
    d_in = [v["dollars_in"] for v in visits]
    band = defaultdict(list)
    for v in visits:
        band["A1-2" if v["ante"] <= 2 else "A3-4" if v["ante"] <= 4 else "A5+"].append(v["dollars_in"])
    print(f"  dollars at shop entry: mean {sum(d_in)/nv:.1f}, max {max(d_in) if d_in else 0}; by ante band " +
          "  ".join(f"{k} {sum(x)/len(x):.1f}" for k, x in sorted(band.items())))
    print(f"  per visit: rerolls {sum(v['rerolls'] for v in visits)/nv:.2f}, reroll $ {sum(v['reroll_spend'] for v in visits)/nv:.2f}, "
          f"joker buys {sum(v['joker_buys'] for v in visits)/nv:.2f}, planet buys {sum(v['planet_buys'] for v in visits)/nv:.2f}, "
          f"swaps {sum(v['swaps'] for v in visits)/nv:.3f}, packs opened {sum(v['packs_opened'] for v in visits)/nv:.2f}")
    inter = [int(x) for r_ in rows for x in r_["interest"].split()]
    print(f"  interest per round mean {sum(inter)/max(1,len(inter)):.2f}; jokers at end mean {sum(x['n_jokers_at_end'] for x in rows)/n:.2f}")
    je = Counter(k for x in rows for k in x["jokers_at_end"].split())
    print("  jokers at end by key (top 10): " + "  ".join(f"{k} {v}" for k, v in je.most_common(10)))


for key in sorted(by):
    tab(by[key])

# trunk check: shop02_s1 arm C must equal shop01b_s1 arm C game for game (same frozen hand play, same scripted shop)
a, b = by.get(("shop02_s1", "C")), by.get(("shop01b_s1", "C"))
if a and b:
    same = sum(1 for x, y in zip(a["rows"], b["rows"]) if (x["seed"], x["blinds"], x["steps"], x["jokers_at_end"]) ==
               (y["seed"], y["blinds"], y["steps"], y["jokers_at_end"]))
    print(f"\n=== arm C identity check shop02_s1 vs shop01b_s1: {same} of {len(a['rows'])} games identical (seed, blinds, steps, jokers at end); "
          f"events identical: {a['events'] == b['events']}")
