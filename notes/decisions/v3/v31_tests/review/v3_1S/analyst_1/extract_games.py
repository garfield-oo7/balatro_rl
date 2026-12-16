"""Per-game, per-ante shop and blind records from the 600 curve games of four recipes at 5M. Read-only.

Usage: python extract_games.py OUT_DIR
Reads the evaluator's ckpt/*.jsonl (one JSON line per game: row, events, blinds, mech, ...) for
  S     jobs/v31t/run/eval/v3_1S_5M_dev200
  L     jobs/v31t/run/eval/v3_1L_5M_dev200
  A2    jobs/v3a2/run/eval/curves/v3_0_short_5013504_dev200
  v3.1  jobs/v31/run/eval/curves/v3_1_5013504_dev200
and writes games.csv (one row per game), ante.csv (one row per game and shop ante: visits, entry cash, shop-phase
actions), bosses.csv (one row per Boss blind played) and buys.csv (joker keys bought in the shop phase).
Shop-phase counts use events with phase == "shop" only; pack-phase actions are counted apart (pack_*).
"""
import csv
import glob
import json
import sys
from collections import Counter
from multiprocessing import Pool
from pathlib import Path

JOBS = Path.home() / "personal_projects/balatro_rl/jobs"
RECIPES = {"A2": (JOBS / "v3a2/run/eval/curves/v3_0_short_5013504_dev200", "v3_0_short"),
           "v3.1": (JOBS / "v31/run/eval/curves/v3_1_5013504_dev200", "v3_1"),
           "L": (JOBS / "v31t/run/eval/v3_1L_5M_dev200", "v3_1L"),
           "S": (JOBS / "v31t/run/eval/v3_1S_5M_dev200", "v3_1S")}
SHOP = {"BuyCard/Joker": "joker_buys", "SellJoker": "sell_joker", "SellConsumable": "sell_cons", "Reroll": "rerolls",
        "OpenBooster": "packs", "RedeemVoucher": "vouchers", "BuyAndUse": "buy_use", "NextRound": "next_round"}


def one_file(args):
    recipe, copy, path = args
    games, antes, bosses, buys = [], [], [], []
    for line in open(path):
        d = json.loads(line)
        r, mech = d["row"], d["mech"][0]
        seed = r["seed"]
        beaten = {b["ante"] for b in d["blinds"] if b["boss"] and b["outcome"] == "beaten"}  # a Boss can recur (ante set back)
        skips = mech.get("skips", [])
        small_big_played = sum(1 for b in d["blinds"] if b["slot"] in ("Small", "Big"))
        per = {}
        cash_by_ante = {}
        for v in r["visits"]:
            per.setdefault(v["ante"], Counter())["visits"] += 1
            cash_by_ante.setdefault(v["ante"], []).append(v["dollars_in"])
        for e in d["events"]:
            a = per.setdefault(e["ante"], Counter())
            act = e["action"]
            if e["phase"] == "shop":
                k = SHOP.get(f"{act}/{e['set']}") or SHOP.get(act)
                if act == "BuyCard" and e["set"] != "Joker":
                    k = "cons_buys"
                if k:
                    a[k] += 1
                if act == "BuyCard" and e["set"] == "Joker":
                    buys.append([recipe, copy, seed, e["ante"], e["key"], e["cost"]])
            else:
                if act == "PickPackCard" and e["set"] == "Joker":
                    a["pack_joker_picks"] += 1
                elif act == "SellJoker":
                    a["pack_sell_joker"] += 1
        for ante, c in sorted(per.items()):
            antes.append([recipe, copy, seed, ante, c["visits"], " ".join(map(str, cash_by_ante.get(ante, [])))]
                         + [c[k] for k in ("joker_buys", "sell_joker", "sell_cons", "rerolls", "packs", "vouchers",
                                           "buy_use", "cons_buys", "next_round", "pack_joker_picks", "pack_sell_joker")])
        for b in d["blinds"]:
            if b["boss"]:
                bosses.append([recipe, copy, seed, b["ante"], b["blind_key"], b["outcome"], b["hands_played"],
                               b["discards_used"], b["discards_left"], b["entry_discards_left"], b["n_jokers_entry"],
                               b["entry_dollars"]])
        games.append([recipe, copy, seed, r["ante"], r["blinds"], r["won"], int(5 in beaten or bool(r["won"])),
                      int(4 in beaten or bool(r["won"])), len(skips), small_big_played + len(skips),
                      sum(1 for s in skips if s["ante"] <= 3), sum(1 for s in skips if 4 <= s["ante"] <= 6),
                      r["shop_visits"], r["n_jokers_at_end"], mech["actions"].get("SellJoker", 0),
                      mech["actions"].get("SellConsumable", 0), mech["actions"].get("Reroll", 0),
                      mech["actions"].get("BuyCard", 0), mech["actions"].get("SkipBlind", 0), r["steps"],
                      r.get("dead_end", 0), r.get("masked_taken", 0)])
    return games, antes, bosses, buys


def main(out):
    out = Path(out)
    jobs = []
    for recipe, (d, run) in RECIPES.items():
        for k in (1, 2, 3):
            files = sorted(glob.glob(str(d / "ckpt" / f"{run}_s{k}_V3AO1_part*of12.jsonl")))
            assert len(files) == 12, (recipe, k, len(files))
            jobs += [(recipe, k, f) for f in files]
    with Pool(4) as p:
        parts = p.map(one_file, jobs)
    heads = {"games": ["recipe", "copy", "seed", "ante", "blinds", "won", "boss5", "boss4", "skips", "skip_chances",
                       "skips_a1_3", "skips_a4_6", "shop_visits", "n_jokers_end", "mech_sell_joker", "mech_sell_cons",
                       "mech_reroll", "mech_buycard", "mech_skip", "steps", "dead_end", "masked_taken"],
             "ante": ["recipe", "copy", "seed", "ante", "visits", "cash_in", "joker_buys", "sell_joker", "sell_cons",
                      "rerolls", "packs", "vouchers", "buy_use", "cons_buys", "next_round", "pack_joker_picks",
                      "pack_sell_joker"],
             "bosses": ["recipe", "copy", "seed", "ante", "blind_key", "outcome", "hands_played", "discards_used",
                        "discards_left", "entry_discards_left", "n_jokers_entry", "entry_dollars"],
             "buys": ["recipe", "copy", "seed", "ante", "key", "cost"]}
    for i, name in enumerate(heads):
        with open(out / f"{name}.csv", "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(heads[name])
            for part in parts:
                w.writerows(part[i])


if __name__ == "__main__":
    main(sys.argv[1])
