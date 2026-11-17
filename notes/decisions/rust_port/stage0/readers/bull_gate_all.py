"""readers/ PROTOTYPE: iii/bull_gate.py generalised to every board of an sb dump (not only money_bull). For each combo
whose Rust total differs from Python's, name the in-hand dollar sources among the played cards (Gold seal, Lucky card)
and the board's money readers, then re-score on Rust with the Gold seals removed. A mismatch counts as the admitted
dollar_buffer rule fix only if the board holds Bull or Bootstraps and the switched-off total equals Python's.
Usage: bull_gate_all.py DUMP.jsonl..."""
import collections, json, os, sys
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [HERE, os.path.join(HERE, "upstream_0ca1802")]
import canon, board
from jackdaw.core import Game
stats = collections.Counter(); rows = []
for path in sys.argv[1:]:
    lines = open(path).read().splitlines(); base = canon.from_json_compatible(json.loads(lines[0])["base"])
    for l in lines[1:]:
        spec = canon.from_json_compatible(json.loads(l))
        money = sorted({j["center"] for j in spec["jokers"]} & {"j_bull", "j_bootstraps"})
        for k, s in enumerate(spec["samples"]):
            g = None
            for combo, py in zip(s["combos"], s["totals"]):
                if g is None: g = board.shop_board(base, spec, s["ids"], k); hand = g.to_dict()["areas"]["hand"]
                r = g.clone().preview_play(tuple(combo))
                if r.total == py: stats[(spec["name"] if not money else "money boards", "equal")] += 1; continue
                played = [hand[i] for i in combo]
                src = sorted({("gold_seal" if c["seal"] == "Gold" else "lucky") for c in played if c["seal"] == "Gold" or c["center"] == "m_lucky"})
                d = g.to_dict()
                for i in combo:
                    if d["areas"]["hand"][i]["seal"] == "Gold": d["areas"]["hand"][i]["seal"] = None
                off = Game.from_dict(d).preview_play(tuple(combo)).total
                cls = ("+".join(money) or "NO_MONEY_READER") + " / " + ("+".join(src) or "NO_SOURCE")
                stats[(cls, "off==py" if off == py else "off!=py")] += 1
                rows.append((os.path.basename(path), spec["name"], k, combo, py, r.total, cls, off))
for k, v in sorted(stats.items(), key=str): print(k, v)
for r in rows: print(r)
