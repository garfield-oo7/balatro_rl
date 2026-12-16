"""Noise floor for the joker-buy mix: total-variation distance between copies of one recipe, and the mean cost
of jokers bought in the shop. Read-only. Usage: python buy_mix_noise.py (in this folder, after extract_games.py)"""
import csv
from collections import Counter
from itertools import combinations

import numpy as np

buys = list(csv.DictReader(open("buys.csv")))


def mix(rec, k):
    c = Counter(b["key"] for b in buys if b["recipe"] == rec and int(b["copy"]) == k)
    n = sum(c.values())
    return {x: v / n for x, v in c.items()}


def tv(p, q):
    return 0.5 * sum(abs(p.get(x, 0) - q.get(x, 0)) for x in set(p) | set(q))


for rec in ("A2", "v3.1", "L", "S"):
    within = [tv(mix(rec, a), mix(rec, b)) for a, b in combinations((1, 2, 3), 2)]
    cost = [float(b["cost"]) for b in buys if b["recipe"] == rec]
    late = [float(b["cost"]) for b in buys if b["recipe"] == rec and 4 <= int(b["ante"]) <= 6]
    print(f"{rec}: TV between its own copies {np.mean(within):.3f} (range {min(within):.3f}-{max(within):.3f}); "
          f"mean joker cost ${np.mean(cost):.2f}, at Ante 4-6 ${np.mean(late):.2f} (n {len(late)})")
for rec in ("v3.1", "L", "S"):
    cross = [tv(mix(rec, a), mix("A2", b)) for a in (1, 2, 3) for b in (1, 2, 3)]
    print(f"{rec} copy vs A2 copy TV, mean of 9 pairs: {np.mean(cross):.3f}")
