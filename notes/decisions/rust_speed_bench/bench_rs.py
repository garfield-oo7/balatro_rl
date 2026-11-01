"""Rust 0.2.2 side of the JOB 2 micro-benchmark: the same board, timed through the Python API we would call
(Game.clone, Game.preview_play: the real play on a copy, jokers, boss and RNG included; Game.check). Usage:
    taskset -c 2 <py-rust022>/bin/python -I bench_rs.py [--quick]"""
import json
import sys
import time
from pathlib import Path

QUICK = "--quick" in sys.argv
sys.path.insert(0, str(Path(__file__).resolve().parent))
from board import COMBOS, HAND, JOKERS, RNG_JOKER, STRUCTURAL  # noqa: E402

import jackdaw  # noqa: E402
from jackdaw.core import Game, GameBuilder  # noqa: E402


def build(jokers) -> Game:
    b = GameBuilder(seed="BENCH1").select_blind()
    for k in jokers:
        b.joker(k)
    g = b.build()
    d = g.to_dict()
    areas = d["areas"]
    pool = areas["hand"] + areas["deck"]
    hand = [next(c for c in pool if c["front"] == f) for f in HAND]
    areas["deck"] = [c for c in pool if not any(c is h for h in hand)]
    areas["hand"] = hand
    g.replace_state(d)
    assert [c["front"] for c in g.to_dict()["areas"]["hand"]] == HAND
    return g


def timeit(fn, n):
    for _ in range(min(n, 200)):
        fn()
    reps = []
    for _ in range(5):
        t = time.perf_counter()
        for _ in range(n):
            fn()
        reps.append((time.perf_counter() - t) / n * 1e6)
    return {"best_us": round(min(reps), 3), "median_us": round(sorted(reps)[2], 3), "spread_us": round(max(reps) - min(reps), 3)}


def structural_like(n_cards: int):
    """Same count of combos as the Python side's structural_combos is not available here; time all 218 and report it."""
    from itertools import combinations
    return [c for k in range(1, 6) for c in combinations(range(n_cards), k)]


def main():
    n = 50 if QUICK else 20000
    out = {"engine": f"rust jackdaw {getattr(jackdaw, '__version__', '0.2.2')}", "python": sys.version.split()[0], "n": n}
    out["timer_floor_us"] = timeit(lambda: None, n)["best_us"]
    for label, jokers in (("5 jokers", JOKERS), ("5 jokers + bloodstone", JOKERS[:4] + [RNG_JOKER])):
        g = build(jokers)
        res = {"totals": {k: int(g.preview_play(c).total) for k, c in COMBOS.items()},
               "clone (copy)": timeit(g.clone, n)}
        for k, c in COMBOS.items():
            res[f"preview_play {k}"] = timeit(lambda c=c: g.preview_play(c), n)
        res["structural combos"] = len(STRUCTURAL)
        res["whole board (max preview_play over the structural combos)"] = timeit(
            lambda: max(g.preview_play(c).total for c in STRUCTURAL), max(5, n // 20))
        combos = structural_like(8)
        res["all 218 combos, whole board"] = timeit(lambda: max(g.preview_play(c).total for c in combos), max(5, n // 200))
        out[label] = res
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
