"""Python 0.1 side of the JOB 2 micro-benchmark: shop C's exact scoring path (pure_score.Scorer, as in
scripted_shop.py stage 1) on the shared board. Usage (box idle, one core):
    taskset -c 2 <venv>/bin/python -I bench_py.py <worktree> [--quick]"""
import json
import pickle
import sys
import time
from pathlib import Path

WT = Path(sys.argv[1])
QUICK = "--quick" in sys.argv
sys.path.insert(0, str(WT / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from board import COMBOS, HAND, JOKERS, RNG_JOKER  # noqa: E402

import pure_score  # noqa: E402
from balatro_wrappers import RunWrapper, make_base_env  # noqa: E402
from hand_features import structural_combos  # noqa: E402
from jackdaw.engine.card_factory import create_joker  # noqa: E402
from jackdaw.env import ActionType  # noqa: E402
from reevaluate import jackdaw_commit  # noqa: E402

SUIT = {"H": "Hearts", "S": "Spades", "D": "Diamonds", "C": "Clubs"}
RANK = {"A": "Ace", "K": "King", "Q": "Queen", "J": "Jack", "T": "10", **{str(i): str(i) for i in range(2, 10)}}


def front(card) -> str:
    s = {v: k for k, v in SUIT.items()}[card.base.suit.value if hasattr(card.base.suit, "value") else str(card.base.suit)]
    r = {v: k for k, v in RANK.items()}[card.base.rank.value if hasattr(card.base.rank, "value") else str(card.base.rank)]
    return s + "_" + r


def build(jokers):
    env = RunWrapper(make_base_env(seed_prefix="BENCH"))
    env.reset(seed=100_000)
    base = env.env
    base.step(next(i for i, a in enumerate(base._action_table) if a.action_type == ActionType.SelectBlind))
    raw = env.raw_state
    pool = list(raw["hand"]) + list(raw["deck"])
    hand = [next(c for c in pool if front(c) == f) for f in HAND]
    raw["deck"] = [c for c in pool if c not in hand]
    raw["hand"] = hand
    raw["jokers"] = [create_joker(k) for k in jokers]
    return pure_score.scoring_view(raw), hand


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


def main():
    n = 50 if QUICK else 2000
    out = {"engine": f"python jackdaw {jackdaw_commit()}", "python": sys.version.split()[0], "n": n}
    out["timer_floor_us"] = timeit(lambda: None, n * 10)["best_us"]
    for label, jokers in (("5 jokers", JOKERS), ("5 jokers + bloodstone", JOKERS[:4] + [RNG_JOKER])):
        pure_score.set_rng_mode("independent", 0)          # shop C stage 1's mode
        gs, hand = build(jokers)
        scorer = pure_score.Scorer(gs, hand)
        blob = scorer._blob
        res = {"totals": {k: scorer.total(c) for k, c in COMBOS.items()},
               "Scorer() (freeze)": timeit(lambda: pure_score.Scorer(gs, hand), n),
               "pickle.loads (copy)": timeit(lambda: pickle.loads(blob), n)}
        for k, c in COMBOS.items():
            res[f"total {k}"] = timeit(lambda c=c: scorer.total(c), n)
            res[f"bounds {k}"] = timeit(lambda c=c: scorer.bounds(c), n)
        combos = structural_combos(hand)
        res["structural combos"] = len(combos)
        res["structural list"] = [list(c) for c in combos]
        res["whole board (Scorer + max over combos)"] = timeit(
            lambda: max(pure_score.Scorer(gs, hand).total(c) for c in combos), max(5, n // 20))
        out[label] = res
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
