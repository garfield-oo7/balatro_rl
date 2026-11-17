"""Stage 0 (i) PROTOTYPE, Rust side: exact bounds by board edit (plan section 3) vs 42404f6 Scorer.bounds, combo by
combo, every returned field (total, chips, mult, hand type, dollars). Usage: bounds_rs.py DUMP.jsonl [--no-lucky-edit]

Board = from_dict(conv(raw)); caller edits for prepare_state's unadjusted view: hands_left + 1; The Hook disabled;
Cerulean Bell forced_selection cleared; The Tooth: dollars + len(combo) before the preview (Python charged nothing).
high: probabilities_normal = 1e9; Misprint min = max.
low : global N from the Lucky constants (N = 1e-300 if live < 5; 5 if 5 <= live < 15; 1e9 if live >= 15); every
      own-odds chance joker gets odds = N if certain at the live odds (live >= odds) else 1e308; Misprint max = min;
      if 5 <= live < 15, rng.streams.lucky_money is set to a state whose next 12 rolls are all >= 5/15, chosen offline
      with 42404f6's pseudorandom code (no live value copied)."""
import collections, copy, json, os, sys
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [HERE, os.path.join(HERE, "upstream_0ca1802"), os.path.join(HERE, "i")]
import canon
import py_rng_42404f6 as PR
from jackdaw.core import Game

ODDS_NUM = {"j_business", "j_space", "j_8_ball", "j_hallucination"}       # extra is the odds number
ODDS_KEY = {"j_bloodstone", "j_reserved_parking", "j_gros_michel", "j_cavendish"}  # extra.odds

def odds_of(j):
    if j["center"] in ODDS_NUM: return j["ability"]["extra"]
    if j["center"] in ODDS_KEY: return j["ability"]["extra"]["odds"]
    return None

def set_odds(j, v):
    if j["center"] in ODDS_NUM: j["ability"]["extra"] = v
    else: j["ability"]["extra"]["odds"] = v

def lucky_money_state(d, threshold, n=12):
    """A lucky_money stream value whose next n rolls are all >= threshold (searched offline, 42404f6 pseudorandom)."""
    hs = d["rng"]["hashed_seed"]
    for i in range(1, 100000):
        s = (i * 0.6180339887498949) % 1
        r = PR.PseudoRandom("X"); r._state = {"seed": "X", "hashed_seed": hs, "lucky_money": round(s, 13)}
        if all(r.random("lucky_money") >= threshold for _ in range(n)):
            return round(s, 13)
    raise RuntimeError("no stream state found")

def board(base, combo, mode, lucky_edit=True):
    d = copy.deepcopy(base)
    cr = d["current_round"]; cr["hands_left"] += 1
    b = d["blind"]
    if b["key"] == "bl_hook": b["disabled"] = True
    if b["key"] == "bl_final_bell":
        for c in d["areas"]["hand"]: c["ability"]["forced_selection"] = None
    if b["key"] == "bl_tooth": d["game"]["dollars"] += len(combo)
    live = float(d["game"]["probabilities_normal"])
    if mode == "high_gate":   # rule-fix gate: every chance effect on except lucky_money (Bull/Bootstraps then read Python's money)
        d["game"]["probabilities_normal"] = 5.0
        for j in d["areas"]["jokers"]:
            if j["center"] == "j_misprint": j["ability"]["extra"]["min"] = j["ability"]["extra"]["max"]
            if odds_of(j) is not None: set_odds(j, 5.0)
        d["rng"]["streams"]["lucky_money"] = lucky_money_state(d, 5.0 / 15.0)
        return Game.from_dict(d)
    if mode == "high":
        d["game"]["probabilities_normal"] = 1e9
        for j in d["areas"]["jokers"]:
            if j["center"] == "j_misprint": j["ability"]["extra"]["min"] = j["ability"]["extra"]["max"]
    else:
        N = 1e-300 if live < 5 else (5.0 if live < 15 else 1e9)
        d["game"]["probabilities_normal"] = N
        for j in d["areas"]["jokers"]:
            if j["center"] == "j_misprint": j["ability"]["extra"]["max"] = j["ability"]["extra"]["min"]
            o = odds_of(j)
            if o is not None: set_odds(j, N if live >= o else 1e308)
        if N == 5.0 and lucky_edit:
            d["rng"]["streams"]["lucky_money"] = lucky_money_state(d, 5.0 / 15.0)
    return Game.from_dict(d)

def fields(s):
    return [s.total, s.chips, s.mult, str(s.hand_type), s.dollars]

if __name__ == "__main__":
    lucky_edit = "--no-lucky-edit" not in sys.argv
    stats = collections.Counter(); bad = collections.defaultdict(list); bosses = collections.Counter()
    for line in open(sys.argv[1]):
        case = json.loads(line); base = canon.from_json_compatible(case["snap"]); bosses[case["boss"]] += 1
        for combo, lo_py, hi_py in zip(case["combos"], case["low"], case["high"]):
            modes = [("low", lo_py), ("high", hi_py)]
            if "--gate" in sys.argv and case["variant"].startswith(("bull", "bootstraps")): modes.append(("high_gate", hi_py))
            for mode, py in modes:
                rs = fields(board(base, combo, mode, lucky_edit).preview_play(tuple(combo)))
                if mode == "high_gate": rs[4] = py[4]   # the gate compares totals (plan section 1); dollars differ by the switched-off roll by construction
                diff = [name for name, a, b in zip(("total", "chips", "mult", "hand_type", "dollars"), py, rs) if not (a == b or (isinstance(a, (int, float)) and isinstance(b, (int, float)) and float(a) == float(b)))]
                key = (case["variant"], mode)
                stats[key + (("exact",) if not diff else ("DIFF:" + ",".join(diff),))] += 1
                if diff and len(bad[key]) < 3: bad[key].append((case["case"], case["boss"], combo, py, rs))
    for k in sorted(stats): print(k, stats[k])
    for k, v in bad.items():
        for x in v: print("EX", k, x)
    print("bosses", dict(bosses))
