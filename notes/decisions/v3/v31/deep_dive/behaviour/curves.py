"""Q7: how v3.1's and A2's play changed from 5M to 30M steps, from the curve points (first 200 V3_DEV deals x 3
copies, greedy). Read-only.

    cd notes/decisions/v3/v31/deep_dive/behaviour && python3 curves.py

Writes tables/q7_curves.csv (per recipe, step and copy, plus pooled) and prints it. The 'final' point is checked
against the first 200 deals of the 1,000-deal evaluation, game for game.
"""
from statistics import fmean

import games as G
from behaviour import write, rnd

LABEL = dict(zip(G.STEPS, ("5M", "10M", "15M", "20M", "25M", "30M")))


def stats(g):
    nv = sum(len(x["visits"]) for x in g) or 1
    ev = [e for x in g for e in x["events"]]
    sells = sum(e["action"] == "SellJoker" for e in ev) + sum(e["action"] == "SellJoker" for x in g for e in x["hand_events"])
    skips = [s for x in g for s in x["skips"]]
    reach_late_small = sum(b["ante"] >= 5 and b["slot"] == "Small" for x in g for b in x["blinds"]) + \
        sum(s["ante"] >= 5 and s["slot"] == "Small" for s in skips)
    a4 = [b for x in g for b in x["blinds"] if b["ante"] == 4 and b["slot"] == "Boss"]
    boards = [G.board(b) for b in a4]
    return {
        "games": len(g), "wins": sum(x["won"] for x in g),
        "mean_top_boss": rnd(fmean(x["top_boss"] for x in g), 2),
        "boss5_share": rnd(fmean(5 in x["bosses"] for x in g), 3),
        "skips_pg": rnd(len(skips) / len(g), 2),
        "late_small_skip": rnd(sum(s["ante"] >= 5 and s["slot"] == "Small" for s in skips) / reach_late_small, 3)
        if reach_late_small else None,
        "joker_buys_pv": rnd(sum(e["action"] == "BuyCard" and e["set"] == "Joker" for e in ev) / nv, 3),
        "joker_sells_pv": rnd(sells / nv, 3),
        "rerolls_pv": rnd(sum(e["action"] == "Reroll" for e in ev) / nv, 3),
        "packs_pv": rnd(sum(e["action"] == "OpenBooster" for e in ev) / nv, 3),
        "A4boss_jokers": rnd(fmean(len(bd) for bd in boards), 2) if boards else None,
        "A4boss_unc_rare": rnd(fmean(sum(G.RARITY.get(j["key"], 0) >= 2 for j in bd) for bd in boards), 2)
        if boards else None,
        "A4boss_editioned": rnd(fmean(sum(bool(j.get("edition")) for j in bd) for bd in boards), 2) if boards else None,
        "A5_shop_dollars_mean": rnd(fmean(v["dollars_in"] for x in g for v in x["visits"] if v["ante"] == 5), 1)
        if any(v["ante"] == 5 for x in g for v in x["visits"]) else None,
    }


def main():
    rows = []
    finals = {}
    for r, (folder, prefix) in G.CURVES.items():
        for step in G.STEPS:
            gs = G.load(folder / f"{prefix}{step}_dev200", r)
            if step == "final":
                finals[r] = gs
            for k in ("s1", "s2", "s3", "pooled"):
                g = gs if k == "pooled" else [x for x in gs if x["copy"] == k]
                rows.append({"recipe": r, "step": LABEL[step], "copy": k, **stats(g)})
    write("q7_curves", rows)
    # the 30M curve point must be the first 200 deals of the final evaluation, game for game
    for r, f in G.FINALS.items():
        full = {(x["copy"], x["seed"]): x["won"] for x in G.load(f, r) if x["seed"] < 1100200}
        cur = {(x["copy"], x["seed"]): x["won"] for x in finals[r]}
        print(f"{r}: 30M curve point vs final evaluation first 200 deals: identical outcomes = {full == cur}")


if __name__ == "__main__":
    main()
