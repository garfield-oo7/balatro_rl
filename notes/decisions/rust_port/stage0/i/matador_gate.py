"""Gate for the Tooth + Matador + Bootstraps mismatches: re-score on Rust without Matador (its $8 is the in-hand dollar
source Rust's Bootstraps reads under dollar_buffer); totals must equal Python's. Usage: matador_gate.py DUMP.jsonl"""
import copy, json, os, sys, collections
sys.path[:0] = [os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), d) for d in ("upstream_0ca1802", "i")]
import canon, bounds_rs as B
st = collections.Counter()
for line in open(sys.argv[1]):
    case = json.loads(line)
    if case["boss"] != "bl_tooth": continue
    base = canon.from_json_compatible(case["snap"])
    for combo, lo, hi in zip(case["combos"], case["low"], case["high"]):
        for mode, py in (("low", lo), ("high", hi)):
            full = B.board(base, combo, mode).preview_play(tuple(combo)).total
            if full == py[0]: st["equal"] += 1; continue
            d = copy.deepcopy(base); d["areas"]["jokers"] = [j for j in d["areas"]["jokers"] if j["center"] != "j_matador"]
            off = B.board(d, combo, mode).preview_play(tuple(combo)).total
            st["off==py" if off == py[0] else "off!=py"] += 1
print(dict(st))
