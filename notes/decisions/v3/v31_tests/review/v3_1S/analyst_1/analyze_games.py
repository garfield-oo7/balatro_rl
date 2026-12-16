"""Tables for REPORT.md from the CSVs extract_games.py wrote. Read-only. Usage: python analyze_games.py DIR"""
import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

D = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
RECIPES = ("A2", "v3.1", "L", "S")
JOBS = Path.home() / "personal_projects/balatro_rl/jobs"
SUMMARY = {"A2": JOBS / "v3a2/run/eval/curves/v3_0_short_5013504_dev200/summary.json",
           "v3.1": JOBS / "v31/run/eval/curves/v3_1_5013504_dev200/summary.json",
           "L": JOBS / "v31t/run/eval/v3_1L_5M_dev200/summary.json",
           "S": JOBS / "v31t/run/eval/v3_1S_5M_dev200/summary.json"}


def rows(name):
    with open(D / f"{name}.csv") as f:
        out = list(csv.DictReader(f))
    for r in out:
        for k, v in r.items():
            try:
                r[k] = int(v)
            except ValueError:
                pass
    return out


def wilson(k, n, z=1.96):
    if n == 0:
        return (float("nan"),) * 2
    p = k / n
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return c - h, c + h


games, antes, bosses, buys = rows("games"), rows("ante"), rows("bosses"), rows("buys")
keys = [(r, k) for r in RECIPES for k in (1, 2, 3)]

print("## Check 1: deals, uniqueness, Ante 5 Boss share and SkipBlind against summary.json")
deal_sets = {}
for rec in RECIPES:
    s = json.loads(SUMMARY[rec].read_text())
    for k in (1, 2, 3):
        g = [x for x in games if x["recipe"] == rec and x["copy"] == k]
        seeds = [x["seed"] for x in g]
        deal_sets[(rec, k)] = frozenset(seeds)
        c = list(s["copies"].values())[k - 1]
        print(f"{rec} s{k}: games {len(g)} unique {len(set(seeds))} seeds {min(seeds)}-{max(seeds)} | boss5 mine "
              f"{np.mean([x['boss5'] for x in g]):.3f} summary {c['ante_boss_beaten']['5']:.3f} | skips/game mine "
              f"{np.mean([x['mech_skip'] for x in g]):.3f} summary {c['mechanics_per_game'].get('SkipBlind', 0):.3f} | "
              f"wins {sum(x['won'] for x in g)} dead_ends {sum(x['dead_end'] for x in g)} masked {sum(x['masked_taken'] for x in g)}")
print("same 200 deals in all 12 copies:", len(set(deal_sets.values())) == 1)

print("\n## Bar 2 and outcome per copy (600 curve games, greedy)")
print("| Recipe | copy | Ante 4 Boss beaten | Ante 5 Boss beaten (Wilson 95%) | wins | mean ante reached |")
print("|---|---|---|---|---|---|")
for rec in RECIPES:
    for k in (1, 2, 3, "pooled"):
        g = [x for x in games if x["recipe"] == rec and (k == "pooled" or x["copy"] == k)]
        b5 = sum(x["boss5"] for x in g)
        lo, hi = wilson(b5, len(g))
        print(f"| {rec} | {k} | {np.mean([x['boss4'] for x in g]):.3f} | {b5 / len(g):.3f} ({lo:.3f}-{hi:.3f}) | "
              f"{sum(x['won'] for x in g)} | {np.mean([x['ante'] for x in g]):.2f} |")

# paired by deal: S vs each reference, per deal pooled over copies (count of copies beating A5 boss)
print("\n## Paired by deal: Ante 5 Boss beaten, S minus reference (per-deal mean over 3 copies), bootstrap over deals")
rng = np.random.default_rng(0)
seeds = sorted(deal_sets[("S", 1)])
by = defaultdict(dict)
for x in games:
    by[(x["recipe"], x["copy"])][x["seed"]] = x["boss5"]
per_deal = {rec: np.array([np.mean([by[(rec, k)][s] for k in (1, 2, 3)]) for s in seeds]) for rec in RECIPES}
for ref in ("A2", "v3.1", "L"):
    d = per_deal["S"] - per_deal[ref]
    bs = [d[rng.integers(0, len(d), len(d))].mean() for _ in range(4000)]
    print(f"S - {ref}: {d.mean():+.3f}  (deal bootstrap 95% {np.percentile(bs, 2.5):+.3f} to {np.percentile(bs, 97.5):+.3f})")
for k in (1, 2, 3):
    print(f"twin s{k}: S {np.mean(list(by[('S', k)].values())):.3f}  v3.1 {np.mean(list(by[('v3.1', k)].values())):.3f}  "
          f"A2 {np.mean(list(by[('A2', k)].values())):.3f}  L {np.mean(list(by[('L', k)].values())):.3f}")


def band(a):
    return "1-3" if a <= 3 else "4-6" if a <= 6 else "7-8"


print("\n## Shop behaviour per visit (shop phase only), by ante band of the visit")
print("| Recipe | copy | band | visits | joker buys/visit | joker sells/visit | consumable sells/visit | rerolls/visit | "
      "packs opened/visit | Buffoon joker picks/visit | pack-phase joker sells (total) |")
print("|---|---|---|---|---|---|---|---|---|---|---|")
shop_tab = []
for rec, k in keys:
    for bd in ("1-3", "4-6"):
        a = [x for x in antes if x["recipe"] == rec and x["copy"] == k and band(x["ante"]) == bd]
        v = sum(x["visits"] for x in a)
        s = {c: sum(x[c] for x in a) for c in ("joker_buys", "sell_joker", "sell_cons", "rerolls", "packs",
                                                 "pack_joker_picks", "pack_sell_joker", "next_round")}
        shop_tab.append([rec, k, bd, v] + [s[c] / v for c in ("joker_buys", "sell_joker", "sell_cons", "rerolls", "packs",
                                                                "pack_joker_picks")] + [s["pack_sell_joker"]])
        print(f"| {rec} | s{k} | {bd} | {v} | {s['joker_buys'] / v:.2f} | {s['sell_joker'] / v:.3f} | "
              f"{s['sell_cons'] / v:.3f} | {s['rerolls'] / v:.2f} | {s['packs'] / v:.2f} | {s['pack_joker_picks'] / v:.2f} | "
              f"{s['pack_sell_joker']} |")
with open(D / "shop_per_visit.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["recipe", "copy", "band", "visits", "joker_buys", "sell_joker", "sell_cons", "rerolls", "packs",
                "pack_joker_picks", "pack_sell_joker_total"])
    w.writerows(shop_tab)

# check: NextRound events vs visits recorded
nr = sum(x["next_round"] for x in antes)
vv = sum(x["visits"] for x in antes)
print(f"\nNextRound events {nr} vs visits recorded {vv}")

print("\n## Entry cash at Ante 4-6 shops (visit ante 4-6)")
print("| Recipe | copy | visits | median $ | mean $ | share >= $60 | share >= $25 (5 interest) |")
print("|---|---|---|---|---|---|---|")
for rec, k in keys:
    cash = [int(c) for x in antes if x["recipe"] == rec and x["copy"] == k and 4 <= x["ante"] <= 6
            for c in str(x["cash_in"]).split()]
    cash = np.array(cash)
    print(f"| {rec} | s{k} | {len(cash)} | {np.median(cash):.0f} | {cash.mean():.1f} | {np.mean(cash >= 60):.2f} | "
          f"{np.mean(cash >= 25):.2f} |")

print("\n## Skips: share of Small/Big blinds skipped, by ante")
print("| Recipe | copy | skip share all | skips/game | skips Ante 1-3 /game | skips Ante 4-6 /game | games with 0 skips |")
print("|---|---|---|---|---|---|---|")
for rec, k in keys:
    g = [x for x in games if x["recipe"] == rec and x["copy"] == k]
    print(f"| {rec} | s{k} | {sum(x['skips'] for x in g) / sum(x['skip_chances'] for x in g):.3f} | "
          f"{np.mean([x['skips'] for x in g]):.2f} | {np.mean([x['skips_a1_3'] for x in g]):.2f} | "
          f"{np.mean([x['skips_a4_6'] for x in g]):.2f} | {sum(x['skips'] == 0 for x in g)} |")

print("\n## Joker buys in the shop: top keys per recipe (pooled copies), and distinct keys")
for rec in RECIPES:
    c = Counter(x["key"] for x in buys if x["recipe"] == rec)
    n = sum(c.values())
    print(f"{rec}: {n} buys, {len(c)} distinct; top 12: " + ", ".join(f"{k[2:]} {v / n:.1%}" for k, v in c.most_common(12)))
print("Overlap of top-20 sets with A2's:")
top = {rec: {k for k, _ in Counter(x["key"] for x in buys if x["recipe"] == rec).most_common(20)} for rec in RECIPES}
for rec in RECIPES:
    print(f"  {rec}: {len(top[rec] & top['A2'])} of 20")
# total-variation distance between buy distributions
dist = {}
for rec in RECIPES:
    c = Counter(x["key"] for x in buys if x["recipe"] == rec)
    n = sum(c.values())
    dist[rec] = {k: v / n for k, v in c.items()}
for rec in RECIPES:
    ks = set(dist[rec]) | set(dist["A2"])
    tv = 0.5 * sum(abs(dist[rec].get(k, 0) - dist["A2"].get(k, 0)) for k in ks)
    print(f"  total-variation distance of {rec}'s joker-buy mix from A2's: {tv:.3f}")
for k in (1, 2, 3):
    ks = set()
    dd = {}
    for rec in ("A2", "v3.1", "S"):
        c = Counter(x["key"] for x in buys if x["recipe"] == rec and x["copy"] == k)
        n = sum(c.values())
        dd[rec] = {kk: v / n for kk, v in c.items()}
    for rec in ("v3.1", "S"):
        ks = set(dd[rec]) | set(dd["A2"])
        print(f"  s{k} TV({rec}, A2 s{k}) = {0.5 * sum(abs(dd[rec].get(x, 0) - dd['A2'].get(x, 0)) for x in ks):.3f}")

print("\n## Boss loss rate per Boss played, by ante (pooled copies)")
print("| Recipe | Ante 3 | Ante 4 | Ante 5 | Ante 6 |")
print("|---|---|---|---|---|")
for rec in RECIPES:
    cells = []
    for a in (3, 4, 5, 6):
        b = [x for x in bosses if x["recipe"] == rec and x["ante"] == a]
        lost = sum(x["outcome"] != "beaten" for x in b)
        cells.append(f"{lost / len(b):.3f} ({lost}/{len(b)})")
    print(f"| {rec} | " + " | ".join(cells) + " |")

print("\n## Bosses that end the most runs at Ante 4-6 (pooled copies): losses / played")
for rec in RECIPES:
    b = [x for x in bosses if x["recipe"] == rec and 4 <= x["ante"] <= 6]
    lost = Counter(x["blind_key"] for x in b if x["outcome"] != "beaten")
    played = Counter(x["blind_key"] for x in b)
    print(f"{rec}: " + ", ".join(f"{k[3:]} {v}/{played[k]}" for k, v in lost.most_common(6)))

print("\n## The Needle (one hand): every encounter, pooled copies")
print("| Recipe | played | lost | mean discards used | share with 0 discards used | discards left at loss (mean) |")
print("|---|---|---|---|---|---|")
for rec in RECIPES:
    b = [x for x in bosses if x["recipe"] == rec and x["blind_key"] == "bl_needle"]
    lostb = [x for x in b if x["outcome"] != "beaten"]
    print(f"| {rec} | {len(b)} | {len(lostb)} | {np.mean([x['discards_used'] for x in b]):.2f} | "
          f"{np.mean([x['discards_used'] == 0 for x in b]):.2f} | "
          f"{np.mean([x['discards_left'] for x in lostb]) if lostb else float('nan'):.2f} |")
