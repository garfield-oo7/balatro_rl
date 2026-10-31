"""Rust 0.2.2: the cost of making a hypothetical state, which shop C (other boards) and the lookahead (sampled hands)
need before each preview_play. Usage: taskset -c 3 <py-rust022>/bin/python -I bench_rs_state.py"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bench_rs import build, timeit  # noqa: E402
from board import HAND, JOKERS  # noqa: E402

from jackdaw.core import Game, GameBuilder  # noqa: E402

n = 300
g = build(JOKERS)
d = g.to_dict()
other = list(reversed(HAND))


def swap_hand():
    """Put a different 8-card hand in a copy of the snapshot and load it (the lookahead's sampled draw)."""
    dd = g.to_dict()
    areas = dd["areas"]
    pool = areas["hand"] + areas["deck"]
    areas["hand"] = [next(c for c in pool if c["front"] == f) for f in other]
    h = g.clone()
    h.replace_state(dd)
    return h


def new_board():
    """A board with five jokers from scratch (shop C values a joker set it does not own)."""
    b = GameBuilder(seed="BENCH1").select_blind()
    for k in JOKERS:
        b.joker(k)
    return b.build()


def add_joker():
    h = g.clone()
    h.debug_add("j_joker")
    return h


out = {"n": n,
       "to_dict": timeit(g.to_dict, n),
       "from_dict": timeit(lambda: Game.from_dict(d), n),
       "clone + replace_state": timeit(lambda: g.clone().replace_state(d), n),
       "swap hand (to_dict, edit, clone, replace_state)": timeit(swap_hand, n),
       "clone + debug_add joker": timeit(add_joker, n),
       "new board (GameBuilder, select_blind, 5 jokers, build)": timeit(new_board, n // 4),
       "swap hand + preview_play flush": timeit(lambda: swap_hand().preview_play((0, 1, 2, 3, 4)), n)}
print(json.dumps(out, indent=1))
