"""Stage 0 (i)/(iii): Bull/Bootstraps dollar_buffer rule-fix gate on shop boards (plan section 1, allowed difference 1).
For every combo of the money_bull board: Rust total vs Python total; on a mismatch, name the in-hand dollar sources in
the played cards, then re-score on Rust with them switched off (Gold seal removed; a Lucky card's money roll made
impossible by a lucky_money stream state whose next rolls fail is NOT used here: Lucky combos are listed separately).
Usage: bull_gate.py DUMP.jsonl..."""
import copy, json, os, sys, collections
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [HERE, os.path.join(HERE, "upstream_0ca1802")]
import canon, board
from jackdaw.core import Game
stats = collections.Counter(); rows = []
for path in sys.argv[1:]:
    lines = open(path).read().splitlines(); base = canon.from_json_compatible(json.loads(lines[0])["base"])
    spec = next(canon.from_json_compatible(json.loads(l)) for l in lines[1:] if json.loads(l)["name"] == "money_bull")
    for k, s in enumerate(spec["samples"]):
        g = board.shop_board(base, spec, s["ids"], k); hand = g.to_dict()["areas"]["hand"]
        for combo, py in zip(s["combos"], s["totals"]):
            r = g.clone().preview_play(tuple(combo))
            if r.total == py: stats["equal"] += 1; continue
            played = [hand[i] for i in combo]
            src = [("gold_seal" if c["seal"] == "Gold" else "lucky") for c in played if c["seal"] == "Gold" or c["center"] == "m_lucky"]
            d = g.to_dict()
            for i in combo:
                if d["areas"]["hand"][i]["seal"] == "Gold": d["areas"]["hand"][i]["seal"] = None
            off = Game.from_dict(d).preview_play(tuple(combo)).total
            cls = "+".join(sorted(set(src))) or "NONE"
            stats[(cls, "off==py" if off == py else "off!=py")] += 1
            rows.append((os.path.basename(path), k, combo, py, r.total, r.dollars if hasattr(r, "dollars") else None, cls, off))
print(dict(stats))
for r in rows[:12]: print(r)
