"""Stage 0 (iii) PROTOTYPE, Rust side of `_passives` (plan section 3): a throwaway snapshot with the caller's baseline,
phase shop, no pack, joker_slots raised, dollars high; add = the actual candidate dict placed in shop_jokers then
BuyCard; remove = the held joker sold in place (eternal stripped on the throwaway) with SellCard. Reads
game.hand_size and game.probabilities_normal. Usage: passives_rs.py CASES.jsonl"""
import collections, copy, json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "upstream_0ca1802"))
import canon
from jackdaw.core import Game

def throwaway(base):
    d = copy.deepcopy(base)
    d["phase"] = "shop"; d["pack"] = None; d["areas"]["pack_cards"] = []
    d["game"]["dollars"] = 10 ** 6; d["game"]["joker_slots"] = len(d["areas"]["jokers"]) + 6
    return d

def rust_passives(case):
    d = throwaway(canon.from_json_compatible(case["base"]))
    if case["cand"] is not None:
        c = canon.from_json_compatible(case["cand"]); c["added_to_deck"] = bool(case.get("flag_added"))
        c["added_to_deck"] = False  # route: the throwaway copy is a fresh shop card (Rust's BuyCard skips flagged cards)
        c["sort_id"] = d["sim"]["next_sort_id"]; d["sim"]["next_sort_id"] += 1
        d["areas"]["shop_jokers"] = [c]; g = Game.from_dict(d); g.step(["BuyCard", 0])
    else:
        j = d["areas"]["jokers"][case["held_index"]]; j["stickers"]["eternal"] = False
        g = Game.from_dict(d); g.step(["SellCard", "jokers", case["held_index"]])
    gg = g.to_dict()["game"]
    return [gg["hand_size"], gg["probabilities_normal"]]

stats = collections.Counter(); bad = []
for line in open(sys.argv[1]):
    case = json.loads(line)
    try:
        rs = rust_passives(case)
    except Exception as e:
        rs = f"ERR {type(e).__name__}: {str(e)[:160]}"
    ok = isinstance(rs, list) and rs[0] == case["py"][0] and float(rs[1]) == float(case["py"][1])
    stats[(case["kind"], ok)] += 1
    if not ok: bad.append((case["id"], case["kind"], case.get("key"), case.get("edition"), case.get("note"), case["py"], rs))
print("STATS", dict(stats))
for b in bad[:60]: print("MISMATCH", b)
print("mismatches", len(bad))
