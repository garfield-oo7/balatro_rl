"""shop06 G2 review (pre-registration "Review before acting on a HELPS"; descriptive, never a verdict). The primary
verdict was HURTS (results/primary.txt); this review describes HOW the ban changed the games, so the write-up says what
the HURTS does and does not show. Reads recorded CSVs only; plays nothing.

Per copy K (AF = shop_baseline/shop04c_sK+shopAF, A = shop04c_sK+ownshop, the recorded control equal to the plain row):
1. Changed decisions: the AF choice by action type / key; how many followed a joker sale earlier in the same visit
   (af_sales.csv changed_step).
2. Board size after a changed decision: jokers held at the entry of the next blind (AF blinds.csv); for s1 the same
   deal and blind index under A (G1, +ownshopG1 blinds.csv) beside it.
3. Per deal, AF minus A blinds (per_seed.csv), split by the deal's changed decisions: none / at least one after a
   prior sale in the visit / only without a prior sale. Descriptive subgroups (selected by the treatment's own path).
4. Churn: shop-phase joker sales per game and round trips (a joker sold in the visit it was bought), AF vs A.
5. Outcomes: dead ends, game-end outcomes (AF game_end.csv; s1 also G1), wins.
6. Ante reached (ante column of runs.csv) AF vs A: games ending at each ante.

Usage (Mac or any machine with the CSVs): python3 -I notes/decisions/rust_port/shop06/results/af_review.py
Writes notes/decisions/rust_port/shop06/results/af_review.txt.
"""
import collections
import csv
import json
import math
import statistics

DATA = "data/jackdaw_0.2.3"
SB = f"{DATA}/shop_baseline"
OUT = "notes/decisions/rust_port/shop06/results/af_review.txt"
TYPES = {5: "Reroll", 6: "NextRound", 7: "SkipPack", 8: "BuyCard", 9: "SellJoker", 10: "SellConsumable",
         11: "UseConsumable", 12: "RedeemVoucher", 13: "OpenBooster", 14: "PickPackCard"}
SHOP = ("shop", "pack_opening")
lines = []
p = lines.append


def rows(path):
    return list(csv.DictReader(open(path)))


def ci(x):
    if len(x) < 2:
        return float("nan"), float("nan")
    return statistics.mean(x), 1.96 * statistics.stdev(x) / math.sqrt(len(x))


per_seed = collections.defaultdict(dict)
for r in rows(f"{DATA}/per_seed.csv"):
    if r["mode"] == "greedy":
        per_seed[r["agent"]][int(r["seed"])] = int(r["blinds"])


def visits_of(events):
    """events.csv rows of one deal -> list of visits (lists of events), split at NextRound."""
    out, cur = [], []
    for e in events:
        if e["phase"] not in SHOP:
            continue
        cur.append(e)
        if e["action"] == "NextRound":
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return out


def churn(folder):
    ev = collections.defaultdict(list)
    for e in rows(f"{folder}/events.csv"):
        ev[int(e["seed"])].append(e)
    sales = trips = 0
    for s, es in ev.items():
        for v in visits_of(es):
            bought = set()
            for e in v:
                if e["action"] in ("BuyCard", "PickPackCard") and e["set"] == "Joker":
                    bought.add(e["key"])
                if e["action"] == "SellJoker":
                    sales += 1
                    trips += int(e["key"] in bought)
    return sales, trips, len(ev)


g1 = collections.defaultdict(dict)
for b in rows(f"{SB}/shop04c_s1+ownshopG1/blinds.csv"):
    g1[int(b["seed"])][int(b["blind_index"])] = b

for k in (1, 2, 3):
    af_dir, a_dir = f"{SB}/shop04c_s{k}+shopAF", f"{SB}/shop04c_s{k}+ownshop"
    ch = rows(f"{af_dir}/af_changes.csv")
    sa = rows(f"{af_dir}/af_sales.csv")
    after_sale = {(int(x["seed"]), int(x["changed_step"])) for x in sa}
    p(f"===== shop04c_s{k}: AF vs A")
    p(f"1. changed decisions {len(ch)} in {len({x['seed'] for x in ch})} games; following a joker sale in the same visit "
      f"{sum((int(x['seed']), int(x['step'])) in after_sale for x in ch)}")
    c = collections.Counter(TYPES.get(int(x["af_type"]), x["af_type"]) + (f" {x['af_key']}" if x["af_key"] else "") for x in ch)
    p("   AF choice instead: " + ", ".join(f"{a} {n}" for a, n in c.most_common(12)))
    c = collections.Counter(x["base_key"] for x in ch)
    p("   baseline choice blocked: " + ", ".join(f"{a} {n}" for a, n in c.most_common()))
    sold = collections.Counter(x["sold"] for x in sa)
    p(f"   jokers sold before a changed decision ({len(sa)}): " + ", ".join(f"{a} {n}" for a, n in sold.most_common(10)))
    p(f"   jokers held when they were sold: {dict(sorted(collections.Counter(x['n_jokers'] for x in sa).items()))}")

    bl = collections.defaultdict(list)
    for b in rows(f"{af_dir}/blinds.csv"):
        bl[int(b["seed"])].append(b)
    nxt, nxt_a = [], []
    for x in ch:
        s, step = int(x["seed"]), int(x["step"])
        b = next((b for b in bl[s] if int(b["entry_step"]) > step), None)
        if b is None:
            continue
        nxt.append(int(b["n_jokers_entry"]))
        if k == 1 and int(b["blind_index"]) in g1.get(s, {}):
            nxt_a.append(int(g1[s][int(b["blind_index"])]["n_jokers_entry"]))
    p(f"2. jokers at the next blind's entry after a changed decision: AF mean {statistics.mean(nxt):.2f} "
      f"(held 4 or fewer: {sum(n <= 4 for n in nxt)} of {len(nxt)})"
      + (f"; same deal and blind under A (G1): mean {statistics.mean(nxt_a):.2f} (4 or fewer: {sum(n <= 4 for n in nxt_a)} "
         f"of {len(nxt_a)})" if nxt_a else ""))

    af, a = per_seed[f"shop04c_s{k}+shopAF"], per_seed[f"shop04c_s{k}"]
    by = collections.defaultdict(list)
    seeds_changed = collections.defaultdict(set)
    for x in ch:
        seeds_changed[int(x["seed"])].add((int(x["seed"]), int(x["step"])) in after_sale)
    for s in a:
        grp = "none" if s not in seeds_changed else ("after a sale" if True in seeds_changed[s] else "no prior sale")
        by[grp].append(af[s] - a[s])
    p("3. AF minus A blinds per deal by the deal's changed decisions (descriptive subgroups):")
    for grp in ("none", "after a sale", "no prior sale"):
        m, h = ci(by[grp])
        p(f"   {grp:14s} deals {len(by[grp]):3d}  mean {m:+.3f} +/- {h:.3f}  worse {sum(d < 0 for d in by[grp])}  "
          f"better {sum(d > 0 for d in by[grp])}")
    s_af, t_af, n_af = churn(af_dir)
    s_a, t_a, n_a = churn(a_dir)
    p(f"4. shop joker sales per game: AF {s_af / n_af:.2f} (round trips {t_af}), A {s_a / n_a:.2f} (round trips {t_a})")
    ge = collections.Counter(r["outcome"] for r in rows(f"{af_dir}/game_end.csv"))
    rr_af = rows(f"{af_dir}/runs.csv")
    p(f"5. AF game ends {dict(ge)}; dead ends {sum(int(r['dead_end']) for r in rr_af)}; wins AF "
      f"{sum(int(r['won']) for r in rr_af)}")
    ante_af = collections.Counter(int(r["ante"]) for r in rr_af)
    ante_a = collections.Counter(int(r["ante"]) for r in rows(f"{a_dir}/runs.csv"))
    p("6. games ending at ante (AF / A): " + ", ".join(f"{x}: {ante_af[x]}/{ante_a[x]}" for x in sorted(set(ante_af) | set(ante_a))))

g1e = collections.Counter(r["outcome"] for r in rows(f"{SB}/shop04c_s1+ownshopG1/game_end.csv"))
p(f"===== G1 (shop04c_s1 arm A, recorder) game ends {dict(g1e)}")
open(OUT, "w").write("\n".join(lines) + "\n")
print("\n".join(lines))
