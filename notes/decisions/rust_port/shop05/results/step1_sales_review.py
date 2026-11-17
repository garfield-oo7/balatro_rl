"""shop05 step 1: the registered game-by-game examination of every AM rule-bound joker sale (pre-registration "Review
triggers"; Sol results r1 finding 1). Automated and reproducible; it reads every sale in every affected copy-deal.

Each rule-bound sale (events.csv rule "AM", action SellJoker) is classified by what follows it in the same shop visit
(a visit = the shop-phase and pack events up to its NextRound):
  joker_replaced    a joker enters later in the visit (BuyCard set Joker, or PickPackCard set Joker from a pack)
  other_purchase    no joker enters, but a consumable or a pack is bought
  no_purchase       nothing is bought after it in the visit
Checks on every sale, any hit listed as an exception:
  rebuy_same_key    the same joker key enters again later in the visit
  round_trip        the sold joker was bought earlier in the same visit
  round_trip_gain   a round trip whose sale proceeds > what was paid for it (a pack pick counts the pack's price;
                    a grouped check also sums the proceeds of every pick sold from one pack against its price) (the only way a per-joker sell/buy cycle can show a profit)
  proceeds          the money change from the sale (dollars of the next event minus dollars at the sale); a sale that
                    raises money by more than $10 is listed (sell values are about half the price, so this flags unusual
                    values such as a grown Egg or Gift Card effects)
Per copy-deal: number of sales, the classes, the exceptions, the money at the start and end of the bound visits, and
the deal's blinds under A and AM (descriptive; selected subgroups, never a verdict).

Writes step1_sales_review.csv (one row per affected copy-deal) and step1_sales_review.txt (summary plus every exception).
Usage: python3 -I notes/decisions/rust_port/shop05/results/step1_sales_review.py
"""
import collections
import csv

DATA = "data/jackdaw_0.2.3"
OUT = "notes/decisions/rust_port/shop05/results"

blinds = collections.defaultdict(dict)
for r in csv.DictReader(open(f"{DATA}/per_seed.csv")):
    if r["mode"] == "greedy":
        blinds[r["agent"]][int(r["seed"])] = float(r["blinds"])


def joker_in(e):
    return e["action"] in ("BuyCard", "PickPackCard") and e["set"] == "Joker"


def bought(e):
    return e["action"] in ("BuyCard", "OpenBooster") or (e["action"] == "PickPackCard" and e["set"] == "Joker")


games, exceptions, totals = [], [], collections.Counter()
pack_sales = {}   # (copy, seed, visit, pack event) -> (pack price, summed proceeds of its picks sold in the visit)
for k in (1, 2, 3):
    ev = list(csv.DictReader(open(f"{DATA}/shop_baseline/shop04c_s{k}+shopAM/events.csv")))
    by = collections.defaultdict(list)
    for e in ev:
        by[int(e["seed"])].append(e)
    for s in sorted(by):
        visits, cur = [], []
        for e in by[s]:
            cur.append(e)
            if e["action"] == "NextRound":
                visits.append(cur)
                cur = []
        if cur:
            visits.append(cur)
        g = collections.Counter()
        exc = []
        for vn, v in enumerate(visits, 1):
            sold_here = False
            for i, e in enumerate(v):
                if not (e["rule"] == "AM" and e["action"] == "SellJoker"):
                    continue
                sold_here = True
                g["sales"] += 1
                later, earlier = v[i + 1:], v[:i]
                if any(joker_in(x) for x in later):
                    g["joker_replaced"] += 1
                elif any(bought(x) for x in later):
                    g["other_purchase"] += 1
                else:
                    g["no_purchase"] += 1
                proceeds = (int(later[0]["dollars"]) - int(e["dollars"])) if later else None
                tag = f"s{k} deal {s} ante {e['ante']} visit {vn} sold {e['key']} at ${e['dollars']}"
                if any(joker_in(x) and x["key"] == e["key"] for x in later):
                    g["rebuy_same_key"] += 1
                    exc.append(f"rebuy_same_key: {tag}")
                prior = [x for x in earlier if joker_in(x) and x["key"] == e["key"]]
                if prior:
                    g["round_trip"] += 1
                    src = prior[-1]
                    if src["action"] == "BuyCard":
                        paid = int(src["cost"])
                    else:                                        # a pack pick: what was paid is the pack's price
                        j = earlier.index(src) if src in earlier else i
                        packs = [x for x in earlier[:j] if x["action"] == "OpenBooster"]
                        paid = int(packs[-1]["cost"]) if packs else 0
                    if proceeds is not None and proceeds == paid:
                        g["round_trip_even"] += 1
                    if src["action"] == "PickPackCard" and packs:  # grouped pack check (Sol results r2 A)
                        pack_sales[(k, s, vn, id(packs[-1]))] = (int(packs[-1]["cost"]),
                                                                 pack_sales.get((k, s, vn, id(packs[-1])), (0, 0))[1]
                                                                 + (proceeds or 0))
                    if proceeds is not None and proceeds > paid:
                        g["round_trip_gain"] += 1
                        exc.append(f"round_trip_gain: {tag}; paid {paid}, proceeds {proceeds}")
                    else:
                        exc.append(f"round_trip: {tag}; paid {paid}, proceeds {proceeds}")
                if proceeds is not None and proceeds > 10:
                    g["big_proceeds"] += 1
                    exc.append(f"proceeds > $10: {tag}; proceeds {proceeds}")
            if sold_here:
                g["visits"] += 1
                g["money_in"] += int(v[0]["dollars"])
                g["money_out"] += int(v[-1]["dollars"])
        if g["sales"]:
            row = {"copy": k, "seed": s, **{c: g[c] for c in ("sales", "joker_replaced", "other_purchase", "no_purchase",
                                                              "rebuy_same_key", "round_trip", "round_trip_gain",
                                                              "big_proceeds", "visits")},
                   "mean_money_visit_start": round(g["money_in"] / g["visits"], 1),
                   "mean_money_visit_end": round(g["money_out"] / g["visits"], 1),
                   "blinds_A": blinds[f"shop04c_s{k}"][s], "blinds_AM": blinds[f"shop04c_s{k}+shopAM"][s],
                   "exceptions": len(exc)}
            row["class"] = ("exception" if exc else "all_replaced" if g["joker_replaced"] == g["sales"]
                            else "mixed_no_exception")
            games.append(row)
            exceptions += exc
            totals.update(g)
            totals["games"] += 1
            totals[row["class"]] += 1

out = []
p = out.append
n = totals["sales"]
p(f"AM rule-bound joker sales examined: {n} sales in {totals['games']} copy-deals (of 900); every sale classified.")
for c in ("joker_replaced", "other_purchase", "no_purchase"):
    p(f"  {c}: {totals[c]} ({totals[c] / n:.1%})")
for c in ("rebuy_same_key", "round_trip", "round_trip_gain", "big_proceeds"):
    p(f"  check {c}: {totals[c]}")
p(f"  round trips: {totals['round_trip']} = {totals['round_trip'] - totals['round_trip_even'] - totals['round_trip_gain']} "
  f"losses + {totals['round_trip_even']} break-even + {totals['round_trip_gain']} gains")
gain_packs = [key for key, (price, got) in pack_sales.items() if got > price]
p(f"  grouped pack check: {len(pack_sales)} packs with a rule-bound sale of a joker picked from them; packs whose summed "
  f"same-visit sale proceeds exceed the pack's price: {len(gain_packs)}")
p(f"copy-deals: all sales replaced by a joker {totals['all_replaced']}, mixed without exception "
  f"{totals['mixed_no_exception']}, with at least one exception {totals['exception']}")
p(f"money in visits with a rule-bound sale: mean at start ${sum(g['mean_money_visit_start'] for g in games) / len(games):.1f}, "
  f"at the visit's end ${sum(g['mean_money_visit_end'] for g in games) / len(games):.1f} (per-game means, averaged)")
p("Scope: these checks cover immediate same-visit trading around rule-bound sales (per joker, and grouped per pack). "
  "They do not clear every possible money mechanism, and they do not judge whether replacements were good choices.")
p(f"\nEvery exception ({len(exceptions)}):")
out += [f"  {x}" for x in exceptions]
text = "\n".join(out) + "\n"
open(f"{OUT}/step1_sales_review.txt", "w").write(text)
with open(f"{OUT}/step1_sales_review.csv", "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(games[0]))
    w.writeheader()
    w.writerows(games)
print(text[:4000])
