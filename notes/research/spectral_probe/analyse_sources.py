"""Summarise logs/spectral/{visits,games,pack_contents}.csv (measure_sources.py output).
Usage: .balatro/bin/python notes/research/spectral_probe/analyse_sources.py
"""
import csv
import math
from collections import Counter, defaultdict

L = "logs/spectral/"
visits = list(csv.DictReader(open(L + "visits.csv")))
games = list(csv.DictReader(open(L + "games.csv")))
packs = list(csv.DictReader(open(L + "pack_contents.csv")))


def ci(k, n):  # Wilson 95%
    if n == 0:
        return (float("nan"),) * 2
    p, z = k / n, 1.96
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


print(f"games {len(games)}, shop visits {len(visits)}, mean ante reached {sum(int(g['ante']) for g in games)/len(games):.2f}, "
      f"wins {sum(int(g['won']) for g in games)}")
spec = lambda b: [k for k in b.split() if k.startswith("p_spectral")]
slots = sum(len(v["boosters"].split()) for v in visits)
nspec = sum(len(spec(v["boosters"])) for v in visits)
vis_with = sum(1 for v in visits if spec(v["boosters"]))
print(f"booster slots {slots}; Spectral packs offered {nspec} = {nspec/slots:.4f} per slot (weights predict 0.0433), "
      f"{nspec/len(visits):.3f} per visit; visits with one {vis_with}/{len(visits)} CI {ci(vis_with, len(visits))}")
print("by size:", Counter(k for v in visits for k in spec(v["boosters"])))
# per ante reached: did the run see a Spectral pack offer during that ante?
by_ante = defaultdict(lambda: [0, 0])
seen = defaultdict(set)
for v in visits:
    seen[(v["seed"], int(v["ante"]))].add(bool(spec(v["boosters"])))
for (s, a), flags in seen.items():
    by_ante[a][0] += 1; by_ante[a][1] += int(any(flags))
print("ante: runs with a shop in that ante, of them offered >=1 Spectral pack")
for a in sorted(by_ante):
    n, k = by_ante[a]; lo, hi = ci(k, n)
    print(f"  ante {a}: {k}/{n} = {k/n:.2f} (95% CI {lo:.2f}-{hi:.2f})")
per_game = Counter(sum(len(spec(v["boosters"])) for v in visits if v["seed"] == g["seed"]) for g in games)
print("Spectral packs offered per game (count: games):", dict(sorted(per_game.items())))
# contents
print("\nCounterfactual contents (generated on a copy at first sight; a pack repeated unopened within an ante holds the same cards)")
for kind in ("spectral", "arcana", "celestial"):
    rows = [p for p in packs if p["pack"].split("_")[1] == kind]
    cards = Counter(c for p in rows for c in p["cards"].split())
    n_cards = sum(cards.values())
    distinct = {(p["seed"], p["ante"], p["pack"], p["cards"]) for p in rows}
    print(f"{kind}: packs {len(rows)} ({len(distinct)} distinct), cards {n_cards}; c_soul {cards['c_soul']}, c_black_hole {cards['c_black_hole']}")
    if kind == "spectral":
        print("  per key:", " ".join(f"{k}={v}" for k, v in cards.most_common()))
        afford = sum(int(p["affordable"]) for p in rows)
        print(f"  affordable when offered: {afford}/{len(rows)}")
print("\nSoul / Black Hole sightings (seed ante pack):")
for p in packs:
    if "c_soul" in p["cards"] or "c_black_hole" in p["cards"]:
        print(" ", p["seed"], p["ante"], p["pack"], p["cards"])
print("\nSeance held at any visit:", len({v['seed'] for v in visits if v['seance'] == '1'}), "games;",
      "Sixth Sense:", len({v['seed'] for v in visits if v['sixth_sense'] == '1'}), "games")
print("Spectrals entering consumable slots:", [g["spectral_held"] for g in games if g["spectral_held"]])
tags = Counter(t for g in games for t in g["tags"].split())
print("tags awarded (all games):", dict(tags))
