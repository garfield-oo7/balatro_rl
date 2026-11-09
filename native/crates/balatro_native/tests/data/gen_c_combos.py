"""Reference vectors for piece C's `structural_combos` (tests/c_combos.rs): Python's `hand_combos.structural_combos`
on random hands of 0-12 cards, weighted toward ties (10/J/Q/K share nominal 10) and repeated ranks.

Usage (Mac, through the queue, a venv with jackdaw for `rust_view`):
  q.sh C <venv>/bin/python native/crates/balatro_native/tests/data/gen_c_combos.py <repo>/scripts OUT.json
"""
import json
import random
import sys
from types import SimpleNamespace

sys.path.insert(0, sys.argv[1])
from hand_combos import structural_combos  # noqa: E402

SUITS = ["Spades", "Hearts", "Clubs", "Diamonds"]
NOMINAL = {11: 10, 12: 10, 13: 10, 14: 11}


def card(rank, suit):
    return SimpleNamespace(base=SimpleNamespace(id=rank, suit=SUITS[suit], nominal=NOMINAL.get(rank, rank)))


rng = random.Random(785001)
cases = []
for n in range(0, 13):
    for rep in range(400):
        mode = rep % 4
        hand = []
        for _ in range(n):
            if mode == 0:
                r = rng.randint(2, 14)
            elif mode == 1:
                r = rng.choice([10, 11, 12, 13, 14, 9])          # ties and broadways
            elif mode == 2:
                r = rng.choice([2, 3, 4, 5, 14, 6])              # wheel straights, repeated ranks
            else:
                r = rng.choice([7, 7, 8, 8, 13, 12])             # pairs, two pairs, full houses
            s = rng.randrange(4) if mode != 3 else rng.choice([0, 0, 0, 1])   # flushes
            hand.append((r, s))
        combos = structural_combos([card(r, s) for r, s in hand])
        cases.append({"hand": [[r, s, NOMINAL.get(r, r)] for r, s in hand], "combos": [list(c) for c in combos]})
json.dump({"generator": "gen_c_combos.py seed 785001", "cases": cases}, open(sys.argv[2], "w"), separators=(",", ":"))
print(len(cases), "cases")
