"""Stage 0 (x) spike (prototype): round end facts on Rust 0.2.3. Usage: spike_rs.py DUMP.jsonl"""
import copy, json, os, sys
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [HERE, os.path.join(HERE, "upstream_0ca1802")]
import canon, board
from jackdaw.core import Game
from jackdaw.engine.actions import PlayHand
lines = open(sys.argv[1]).read().splitlines(); head = json.loads(lines[0]); base = canon.from_json_compatible(head["base"])
spec = canon.from_json_compatible(json.loads(lines[1])); s = spec["samples"][0]
d = copy.deepcopy(base)
pool = {c["sort_id"]: c for a in ("deck", "hand", "discard") for c in d["areas"][a]}
print("areas", {a: len(v) for a, v in d["areas"].items()}, "phase", d["phase"], "tags", d["tags"], "modifiers", d["modifiers"])
ids = s["hands"][0]["ids"]
spec2 = dict(spec, hands=spec["levels"], blind_chips=1e300)
g = board.shop_board(base, spec2, ids, 0)
dd = g.to_dict(); board.seeded_rng(dd, f"SEQ{spec['seed_base']}"); dd["blind"]["chips"] = 0; dd["blind"]["dollars"] = 0
g = Game.from_dict(dd)
w = s["hands"][0]["winner"]; pv = g.preview_play(tuple(w))
print("preview", pv, "py", s["hands"][0]["total"])
b4 = g.to_dict()
g.step(PlayHand(card_indices=tuple(w)))
a = g.to_dict()
print("phase", a["phase"], "pending_cashout", a["sim"]["pending_cashout"], "blind", a["blind"], "last", a["sim"]["last_score"], "dollars", b4["game"]["dollars"], a["game"]["dollars"])
print("new streams", {k: v for k, v in a["rng"]["streams"].items() if b4["rng"]["streams"].get(k) != v})
print("py rng after", s["hands"][0]["rng_after"])
print("areas after", {k: len(v) for k, v in a["areas"].items()}, "hand_size", a["game"]["hand_size"])
print("current_round", a["current_round"])
