"""PROTOTYPE, Stage 0 item (ii): the independent-mode (NOPEEK) board for Rust jackdaw 0.2.3, built from a live
snapshot (`Game.to_dict()`). No jackdaw import: plain dicts.

The board's `rng` section is built from the seed string alone; nothing in it is read from the live snapshot:
    run.seed = rng.seed = "NOPEEK<n>", rng.hashed_seed = pseudohash("NOPEEK<n>"), rng.streams = {}.
`pseudohash` is copied from jackdaw 42404f6 `jackdaw/engine/rng.py:269-290` (the plan's RNG contract)."""
from __future__ import annotations

import copy
import math


def pseudohash(s: str) -> float:
    """Copy of 42404f6 jackdaw/engine/rng.py:269-290 (Balatro's pseudohash, misc_functions.lua:279)."""
    num = 1.0
    for i in range(len(s), 0, -1):
        byte = ord(s[i - 1])
        try:
            q = 1.1239285023 / num
        except ZeroDivisionError:
            q = math.copysign(math.inf, num)
        num = (q * byte * math.pi + math.pi * i) % 1
    return num


def fresh_rng(seed: str) -> dict:
    return {"seed": seed, "hashed_seed": pseudohash(seed), "streams": {}}


def seeded_board(live: dict, seed: str) -> dict:
    """A copy of the live snapshot whose RNG is a fresh one for `seed` (built from the seed alone)."""
    rng = fresh_rng(seed)                                  # built before the live snapshot is touched
    board = copy.deepcopy({k: v for k, v in live.items() if k != "rng"})
    board["rng"] = rng
    board["run"]["seed"] = seed                            # Rust requires $.rng.seed == $.run.seed (snapshot.rs:1305)
    return board


def nopeek_board(live: dict, n: int) -> dict:
    return seeded_board(live, f"NOPEEK{n}")
