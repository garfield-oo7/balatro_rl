"""Piece D: reference vectors for the Rust port of `hand_combos.keep_sets` (native/crates/balatro_native/src/discard.rs).

The vectors file `native/crates/balatro_native/tests/data/d_keep_sets.json` is read by the Rust test
`tests/D_discard.rs::keep_sets_python_vectors`. This test checks that the file still equals what the Python
`keep_sets` gives today, so a change on either side fails one of the two tests.

Write the file:  .balatro/bin/python tests/test_native_D_keep_sets.py --write
"""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from hand_combos import keep_sets  # noqa: E402

DATA = ROOT / "native/crates/balatro_native/tests/data/d_keep_sets.json"
SUITS = ["Spades", "Hearts", "Clubs", "Diamonds"]   # types::SUITS
NOMINAL = {**{r: r for r in range(2, 11)}, 11: 10, 12: 10, 13: 10, 14: 11}


def _card(rank: int, suit: int) -> SimpleNamespace:
    return SimpleNamespace(base=SimpleNamespace(id=rank, suit=SUITS[suit], nominal=NOMINAL[rank]))


def _cases(n_cases: int = 2000, seed: int = 785001) -> list[dict]:
    rng = random.Random(seed)
    out = []
    for c in range(n_cases):
        n = rng.choice([1, 2, 3, 4, 5, 6, 7, 8, 8, 8, 8, 9, 9, 10, 11])
        if c % 3 == 0:     # straight- and flush-rich hands: few ranks or few suits
            ranks = rng.sample(range(2, 15), rng.randint(3, 7))
            suits = rng.sample(range(4), rng.randint(1, 2))
            hand = [(rng.choice(ranks), rng.choice(suits)) for _ in range(n)]
        else:              # a deck draw, duplicates allowed now and then (copied cards)
            deck = [(r, s) for r in range(2, 15) for s in range(4)]
            hand = rng.sample(deck, n) if c % 5 else [rng.choice(deck) for _ in range(n)]
        k = rng.randint(1, min(5, n))
        best = sorted(rng.sample(range(n), k))
        keeps = keep_sets([_card(r, s) for r, s in hand], tuple(best))
        out.append({"hand": [[r, s, NOMINAL[r]] for r, s in hand], "best": best, "keep": [list(t) for t in keeps]})
    return out


def test_keep_sets_vectors_match_python() -> None:
    data = json.loads(DATA.read_text())
    assert data["cases"] == _cases(), "d_keep_sets.json is stale: rerun with --write and the Rust test"


if __name__ == "__main__":
    if sys.argv[1:] == ["--write"]:
        DATA.parent.mkdir(parents=True, exist_ok=True)
        DATA.write_text(json.dumps({"generator": "tests/test_native_D_keep_sets.py", "cases": _cases()}) + "\n")
        print(f"wrote {DATA}")
    else:
        test_keep_sets_vectors_match_python()
        print("ok")
