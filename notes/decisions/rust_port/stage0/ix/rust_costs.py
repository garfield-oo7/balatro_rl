"""Stage 0 (ix): Rust 0.2.3 primitive costs on shop C boards from the (iii) dumps: from_dict of a board, clone,
preview_play on a clone, the debug_add refill of one hand. Usage: rust_costs.py DUMP.jsonl"""
import json, os, sys, time, copy
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [HERE, os.path.join(HERE, "upstream_0ca1802")]
import canon, board
from jackdaw.core import Game
lines = open(sys.argv[1]).read().splitlines(); base = canon.from_json_compatible(json.loads(lines[0])["base"])
for name in ("plain", "scaling", "deck_combo"):
    spec = next(canon.from_json_compatible(json.loads(l)) for l in lines[1:] if json.loads(l)["name"] == name)
    s = spec["samples"][0]; g = board.shop_board(base, spec, s["ids"], 0); d = g.to_dict()
    N = 200
    t = time.perf_counter(); [Game.from_dict(d) for _ in range(N)]; fd = (time.perf_counter() - t) / N
    t = time.perf_counter(); [board.shop_board(base, spec, s["ids"], 0) for _ in range(N // 4)]; sb = (time.perf_counter() - t) / (N // 4)
    t = time.perf_counter(); [g.clone() for _ in range(N * 10)]; cl = (time.perf_counter() - t) / (N * 10)
    c = tuple(s["combos"][0])
    t = time.perf_counter(); [g.clone().preview_play(c) for _ in range(N * 5)]; pv = (time.perf_counter() - t) / (N * 5) - cl
    print(f"{name:12s} jokers={len(spec['jokers'])} from_dict={fd*1e3:.2f} ms  shop_board(edits+from_dict)={sb*1e3:.2f} ms  clone={cl*1e6:.1f} us  preview={pv*1e6:.0f} us")
