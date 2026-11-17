"""Stage 0 (v) PROTOTYPE: the clone + debug_add refill vs the per-hand from_dict board (pad route), every combo of every
sample of shopboard_py dumps. Refill board per spec: the pad-route board of sample 0 with the hand emptied and the deck
= the full composition (no pads); per sample: clone, debug_add(front, seal, edition, enhancement) per sampled card.
Classifies each board by whether any sampled card carries a non-default per-card field (perma_bonus, ability values).
Usage: refill_rs.py DUMP.jsonl..."""
import collections, copy, json, os, sys, time
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [HERE, os.path.join(HERE, "upstream_0ca1802")]
import canon, board
from jackdaw.core import Game
DEFAULT = {"perma_bonus": 0}
res = collections.defaultdict(collections.Counter); t_ref = t_ph = 0.0; n_ref = 0
for path in sys.argv[1:]:
    lines = open(path).read().splitlines(); base = canon.from_json_compatible(json.loads(lines[0])["base"])
    pool = {c["sort_id"]: c for a in ("deck", "hand", "discard") for c in base["areas"][a]}
    for ln in lines[1:]:
        spec = canon.from_json_compatible(json.loads(ln))
        g0 = board.shop_board(base, spec, spec["samples"][0]["ids"], 0); d = g0.to_dict()
        d["areas"]["deck"] = d["areas"]["deck"][:0] + [copy.deepcopy(c) for c in pool.values()]
        for c in d["areas"]["deck"]: c["debuff"] = False
        d["areas"]["hand"] = []; d["game"]["starting_deck_size"] = base["game"]["starting_deck_size"]
        empty = Game.from_dict(d)
        for k, s in enumerate(spec["samples"]):
            nondefault = any(pool[i]["ability"].get("perma_bonus", 0) for i in s["ids"])
            t = time.perf_counter(); g = empty.clone()
            for i in s["ids"]:
                c = pool[i]
                g.debug_add(c["front"], seal=c["seal"], edition=(next(iter(c["edition"])) if isinstance(c["edition"], dict) and c["edition"] else c["edition"]),
                            enhancement=None if c["center"] == "c_base" else c["center"])
            t_ref += time.perf_counter() - t; n_ref += 1
            t = time.perf_counter(); ph = board.shop_board(base, spec, s["ids"], k); t_ph += time.perf_counter() - t
            for combo in s["combos"]:
                a = g.clone().preview_play(tuple(combo)); b = ph.clone().preview_play(tuple(combo))
                same = (a.total, a.chips, a.mult, a.dollars) == (b.total, b.chips, b.mult, b.dollars)
                res[spec["name"]][("perma" if nondefault else "default", same)] += 1
for name, c in res.items():
    print(f"{name:40s} " + "  ".join(f"{k[0]}:{'eq' if k[1] else 'NE'}={v}" for k, v in sorted(c.items())))
print(f"refill {t_ref / n_ref * 1e6:.0f} us/hand, per-hand board {t_ph / n_ref * 1e6:.0f} us/hand")
