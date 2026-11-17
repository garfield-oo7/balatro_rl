"""Stage 0 (iv) PROTOTYPE, Rust side of the swap route: every lookahead node of swap_py's dump, every combo.
Usage: swap_rs.py DUMP.jsonl"""
import collections, json, os, sys
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [HERE, os.path.join(HERE, "upstream_0ca1802")]
import canon, board, copy
sys.path.insert(0, os.path.join(HERE, "i")); import bounds_rs as B
from jackdaw.core import Game

def discard_board(live, ids, combo):
    """Swap route with the honest counters (hands_left as live: the view pre-lowered it) and the low-bound edits;
    under The Tooth, the pre-charge money (dollars + len(combo)) as best_low passes no patch."""
    g = board.swap_board(live, ids, extra_hands_left=0); d = g.to_dict()
    d["current_round"]["hands_left"] -= 1          # B.board adds 1 back: net live value
    if d["blind"]["key"] == "bl_tooth": pass        # B.board pre-charges dollars + len(combo)
    return B.board(d, combo, "low")
st = collections.Counter(); ex = {}
for line in open(sys.argv[1]):
    case = json.loads(line); live = canon.from_json_compatible(case["snap"]); key = "+".join(case["readers"])
    for node in case["nodes"]:
        g = board.swap_board(live, node["ids"]) if case.get("mode") != "discard" else None
        for combo, py in zip(node["combos"], node["totals"]):
            if g is None: rs = discard_board(live, node["ids"], combo).preview_play(tuple(combo)).total
            else: rs = g.clone().preview_play(tuple(combo)).total
            st[(key, rs == py)] += 1
            if rs != py and key not in ex: ex[key] = (case["case"], combo, py, rs)
for k in sorted(st): print(k, st[k])
for k, v in ex.items(): print("EX", k, v)
