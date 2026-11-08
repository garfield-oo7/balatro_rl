"""A/B micro: preview_play and hypothetical-state routes, same board as rust_speed_bench (seed BENCH1, not a panel/pilot seed)."""
import json, sys, importlib.metadata as m
sys.path.insert(0, "/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/notes/decisions/rust_speed_bench")
from bench_rs import build, timeit
from board import HAND, JOKERS
from jackdaw.core import Game, GameBuilder
g = build(JOKERS); d = g.to_dict(); other = list(reversed(HAND)); n = 2000
def swap_hand():
    dd = g.to_dict(); a = dd["areas"]; pool = a["hand"] + a["deck"]
    a["hand"] = [next(c for c in pool if c["front"] == f) for f in other]
    h = g.clone(); h.replace_state(dd); return h
def new_board():
    b = GameBuilder(seed="BENCH1").select_blind()
    for k in JOKERS: b.joker(k)
    return b.build()
out = {"jackdaw": m.version("jackdaw"),
 "clone": timeit(g.clone, n)["best_us"],
 "preview_play flush5": timeit(lambda: g.preview_play((0,1,2,3,4)), n)["best_us"],
 "preview_play pair2": timeit(lambda: g.preview_play((0,5)), n)["best_us"],
 "scoring_cards flush5": timeit(lambda: g.scoring_cards((0,1,2,3,4)), n)["best_us"],
 "to_dict": timeit(g.to_dict, 200)["best_us"],
 "clone + replace_state": timeit(lambda: g.clone().replace_state(d), 200)["best_us"],
 "swap hand": timeit(swap_hand, 200)["best_us"],
 "clone + debug_add joker": timeit(lambda: g.clone().debug_add("j_joker"), n)["best_us"],
 "new board (GameBuilder 5 jokers)": timeit(new_board, 500)["best_us"]}
print(json.dumps(out))
