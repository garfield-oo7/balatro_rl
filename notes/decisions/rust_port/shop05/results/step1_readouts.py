"""shop05 step 1 readouts (frozen pre-registration, "Secondary" and "Review triggers"). Descriptive only; the primary
verdict is step1_primary.txt. Reads data/jackdaw_0.2.3 (per_seed.csv and shop_baseline/shop04c_sK+{ownshop,shopAM,shopAR}).

Writes, under notes/decisions/rust_port/shop05/results/:
  step1_readouts.txt    per-arm tables: rule-bound actions by kind (and the sale share), joker sales, money and rerolls
                        by ante, per-ante pass rates, wins, dead ends, truncations, packs, the bought-after-rule-reroll share
  step1_am_sales.csv    every rule-bound joker sale (AM), one row each, with the visit's later actions and the deal's
                        blinds under A and AM for that copy (the game-by-game review the pre-registration requires)

Usage: python3 -I notes/decisions/rust_port/shop05/results/step1_readouts.py
"""
import collections
import csv
import os

DATA = "data/jackdaw_0.2.3"
OUT = "notes/decisions/rust_port/shop05/results"
ARMS = {"A": "ownshop", "AM": "shopAM", "AR": "shopAR"}
REROLL = "5"
TRUNC = 600


def rows(path):
    return list(csv.DictReader(open(path)))


def folder(k, arm):
    return f"{DATA}/shop_baseline/shop04c_s{k}+{ARMS[arm]}"


blinds = collections.defaultdict(dict)
for r in rows(f"{DATA}/per_seed.csv"):
    if r["mode"] == "greedy":
        blinds[r["agent"]][int(r["seed"])] = float(r["blinds"])
AGENT = {"A": "shop04c_s{}", "AM": "shop04c_s{}+shopAM", "AR": "shop04c_s{}+shopAR"}

out = []
p = out.append
sales_rows = []


def visits_of(events):
    """Shop-phase events per seed split into visits: a visit ends at its NextRound (pack-opening events stay in the visit)."""
    by = collections.defaultdict(list)
    for e in events:
        by[int(e["seed"])].append(e)
    res = {}
    for s, ev in by.items():
        vs, cur = [], []
        for e in ev:
            cur.append(e)
            if e["action"] == "NextRound":
                vs.append(cur)
                cur = []
        if cur:
            vs.append(cur)
        res[s] = vs
    return res


for arm in ARMS:
    p(f"==================== arm {arm}")
    tot = collections.Counter()
    for k in (1, 2, 3):
        f = folder(k, arm)
        ev = rows(f"{f}/events.csv")
        vi = rows(f"{f}/visits.csv")
        ru = rows(f"{f}/runs.csv")
        rule = collections.Counter(e["action"] for e in ev if e["rule"])
        n_rule = sum(rule.values())
        sells = collections.Counter(e["action"] for e in ev if e["action"] == "SellJoker")
        games_with_rule_sale = len({e["seed"] for e in ev if e["rule"] and e["action"] == "SellJoker"})
        bound_visits = sum(int(v.get("rule_actions") or 0) > 0 for v in vi)
        p(f"-- shop04c_s{k}: {len(ru)} games, {len(vi)} visits, rule-bound visits {bound_visits}, rule-bound actions "
          f"{n_rule} ({n_rule / max(1, bound_visits):.2f} per bound visit)")
        if n_rule:
            kinds = ", ".join(f"{a} {c} ({c / n_rule:.1%})" for a, c in rule.most_common())
            p(f"   rule-bound kinds: {kinds}")
            p(f"   rule-bound joker sales {rule['SellJoker']} = {rule['SellJoker'] / n_rule:.1%} of rule-bound actions "
              f"(aggregate flag at > 10%); games with at least one: {games_with_rule_sale} of 300")
        p(f"   shop-phase joker sales, all: {sells['SellJoker']} ({sells['SellJoker'] / len(ru):.2f} per game)")
        # money and rerolls by ante
        by_ante = collections.defaultdict(list)
        for v in vi:
            by_ante[int(v["ante"])].append(v)
        p("   ante: visits, mean $ at entry, rerolls/visit, joker buys/visit")
        for a in sorted(by_ante):
            vs = by_ante[a]
            p(f"     {a}: {len(vs):5d}  ${sum(float(v['dollars_in']) for v in vs) / len(vs):5.1f}  "
              f"{sum(int(v['rerolls']) for v in vs) / len(vs):.2f}  {sum(int(v['joker_buys']) for v in vs) / len(vs):.2f}")
        # per-ante pass rates from the end ante (won games pass ante 8)
        end = [(int(r["ante"]), int(r["won"])) for r in ru]
        rates = []
        for a in range(1, 9):
            reach = sum(1 for e, w in end if e >= a)
            passed = sum(1 for e, w in end if e > a or (a == 8 and w))
            rates.append(f"{a}:{passed}/{reach}")
        p("   per-ante pass (passed/reached): " + " ".join(rates))
        wins = sum(int(r["won"]) for r in ru)
        dead = sum(int(r["dead_end"]) for r in ru)
        trunc = sum(int(r["steps"]) >= TRUNC for r in ru)
        opens = sum(e["action"] == "OpenBooster" for e in ev)
        p(f"   wins {wins}, dead ends {dead}, truncations (steps >= {TRUNC}) {trunc}, packs opened {opens} "
          f"({opens / len(ru):.2f} per game), mean blinds {sum(float(r['blinds']) for r in ru) / len(ru):.3f}")
        # bought after a rule reroll (offers.csv)
        offers = rows(f"{f}/offers.csv")
        if arm != "A":
            shown = collections.defaultdict(set)    # (seed, visit) -> sort_ids shown right after a rule reroll
            bought = collections.defaultdict(set)
            for o in offers:
                key = (o["seed"], o["visit"])
                if o["area"] == "shop_cards" and o["after"] == f"{REROLL}:{arm}":
                    shown[key].add(o["sort_id"])
                elif o["area"] == "bought":
                    bought[key].add(o["sort_id"])
            hit = sum(1 for key in shown if shown[key] & bought[key])
            # the registered denominator: rule-bound visits (visits.csv rule_actions > 0), numbered per seed from 1 as
            # offers.csv's `visit` (len(ctrl.visits) at the decision)
            nth = collections.Counter()
            bound_keys = set()
            for v in vi:
                nth[v["seed"]] += 1
                if int(v.get("rule_actions") or 0) > 0:
                    bound_keys.add((v["seed"], str(nth[v["seed"]])))
            hit_b = sum(1 for key in bound_keys if shown.get(key, set()) & bought.get(key, set()))   # .get: no defaultdict growth
            p(f"   REGISTERED: rule-bound visits where a card shown after a rule reroll was bought: {hit_b} of "
              f"{len(bound_keys)} ({hit_b / max(1, len(bound_keys)):.1%}); [visits with a rule reroll: {hit} of "
              f"{len(shown)} ({hit / max(1, len(shown)):.1%}); rule-reroll visits outside the bound set "
              f"{len(set(shown) - bound_keys)}]")
        tot.update({"rule": n_rule, "sell": rule["SellJoker"], "games": len(ru), "wins": wins, "trunc": trunc,
                    "dead": dead, "opens": opens, "allsell": sells["SellJoker"]})
        if arm == "AM":
            vis = visits_of(ev)
            ag_a, ag_m = AGENT["A"].format(k), AGENT["AM"].format(k)
            for s, vs in vis.items():
                for vn, v in enumerate(vs, 1):
                    for i, e in enumerate(v):
                        if e["rule"] == "AM" and e["action"] == "SellJoker":
                            later = " ".join(x["action"] + (":" + x["key"] if x["key"] else "") for x in v[i + 1:])
                            sales_rows.append({"copy": k, "seed": s, "ante": e["ante"], "visit_in_game": vn,
                                               "sold": e["key"], "cost": e["cost"], "dollars": e["dollars"],
                                               "later_in_visit": later,
                                               "rebought_same_key": int(any(x["action"] == "BuyCard" and x["key"] == e["key"]
                                                                            for x in v[i + 1:])),
                                               "blinds_A": blinds[ag_a][s], "blinds_AM": blinds[ag_m][s]})
    if tot["rule"]:
        p(f"== arm {arm} pooled: rule-bound actions {tot['rule']}, joker sales among them {tot['sell']} "
          f"({tot['sell'] / tot['rule']:.1%}); review flag {'FIRES' if tot['sell'] / tot['rule'] > 0.10 else 'quiet'}")
    p(f"== arm {arm} pooled: shop joker sales {tot['allsell']} ({tot['allsell'] / tot['games']:.2f}/game), wins "
      f"{tot['wins']}, dead ends {tot['dead']}, truncations {tot['trunc']}, packs {tot['opens']}\n")

# summary of the game-by-game sales review
if sales_rows:
    n = len(sales_rows)
    reb = sum(r["rebought_same_key"] for r in sales_rows)
    then_buy = sum("BuyCard" in r["later_in_visit"] for r in sales_rows)
    keys = collections.Counter(r["sold"] for r in sales_rows)
    by_game = collections.Counter((r["copy"], r["seed"]) for r in sales_rows)
    games = len(by_game)
    sold_games = set(by_game)
    d_sold = [blinds[AGENT["AM"].format(k)][s] - blinds[AGENT["A"].format(k)][s] for k, s in sold_games]
    d_other = [blinds[AGENT["AM"].format(k)][s] - blinds[AGENT["A"].format(k)][s] for k in (1, 2, 3)
               for s in range(100000, 100300) if (k, s) not in sold_games]
    p("==================== AM rule-bound joker sales, game by game (step1_am_sales.csv)")
    p(f"sales {n} in {games} of 900 copy-deals; per such game mean {n / games:.1f}, max {max(by_game.values())}")
    p(f"followed by a BuyCard later in the same visit: {then_buy} ({then_buy / n:.1%}); the same joker key bought back "
      f"in that visit: {reb} ({reb / n:.1%})")
    p("most-sold keys: " + ", ".join(f"{k_} {c}" for k_, c in keys.most_common(12)))
    for k in (1, 2, 3):
        wa = sorted(s for s, b in blinds[AGENT["A"].format(k)].items() if b >= 24)
        wm = sorted(s for s, b in blinds[AGENT["AM"].format(k)].items() if b >= 24)
        p(f"wins s{k}: A {wa}, AM {wm}; lost under AM {sorted(set(wa) - set(wm))}, new {sorted(set(wm) - set(wa))}")
    p(f"AM - A blinds on copy-deals with a rule-bound sale: mean {sum(d_sold) / len(d_sold):+.3f} (n {len(d_sold)}); "
      f"on the other copy-deals: {sum(d_other) / len(d_other):+.3f} (n {len(d_other)}). Descriptive; selected subgroups.")
    with open(f"{OUT}/step1_am_sales.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(sales_rows[0]))
        w.writeheader()
        w.writerows(sales_rows)

text = "\n".join(out) + "\n"
open(f"{OUT}/step1_readouts.txt", "w").write(text)
print(text)
