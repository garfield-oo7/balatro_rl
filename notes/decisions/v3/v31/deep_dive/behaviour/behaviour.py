"""v3.1 vs A2 game behaviour on V3_DEV (1,000 deals x 3 copies each, greedy, arm V3AO1). Read-only.

    cd notes/decisions/v3/v31/deep_dive/behaviour && python3 behaviour.py

Writes tables/*.csv and numbers.json beside this file and prints the same tables. Twins are paired by copy name
(v3_1_sK with v3_0_short_sK: same --seed, same training deal stream) and every game by deal.
"""
import csv
import json
import math
import random
import statistics as st
from collections import Counter, defaultdict
from pathlib import Path

import games as G

HERE = Path(__file__).parent
TAB = HERE / "tables"
R = ("A2", "v3.1")
K = ("s1", "s2", "s3")
Z95 = 1.959963984540054
T_2DF = 4.302652729911275          # two-sided 95% t, 2 degrees of freedom
OUT = {}


def write(name, rows, show=True):
    TAB.mkdir(exist_ok=True)
    if not rows:
        return
    cols = list(rows[0])
    for r in rows:
        cols += [c for c in r if c not in cols]
    with open(TAB / f"{name}.csv", "w", newline="") as f:
        w = csv.DictWriter(f, cols)
        w.writeheader()
        w.writerows(rows)
    if show:
        print(f"\n## {name}")
        print("\t".join(cols))
        for r in rows:
            print("\t".join(str(r.get(c, "")) for c in cols))


def rnd(x, n=3):
    return None if x is None else round(x, n)


def mean(xs):
    xs = list(xs)
    return st.fmean(xs) if xs else None


def med(xs):
    xs = list(xs)
    return st.median(xs) if xs else None


def wilson(w, n):
    p = w / n
    den = 1 + Z95 ** 2 / n
    mid = (p + Z95 ** 2 / (2 * n)) / den
    half = Z95 * math.sqrt(p * (1 - p) / n + Z95 ** 2 / (4 * n * n)) / den
    return [round(max(0, mid - half), 4), round(min(1, mid + half), 4)]


def sign_p(b, c):
    n, k = b + c, min(b, c)
    return 1.0 if n == 0 else min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n)


# ------------------------------------------------------------------------------------------------ Q1 readout
def q1(by):
    rows = []
    for k in K + ("pooled",):
        for r in R:
            g = by[r] if k == "pooled" else [x for x in by[r] if x["copy"] == k]
            w = sum(x["won"] for x in g)
            rows.append({"copy": k, "recipe": r, "games": len(g), "wins": w, "win_rate": rnd(w / len(g), 4),
                         "wilson95": wilson(w, len(g)),
                         "mean_blinds_distinct": rnd(mean(len({(b["ante"], b["slot"]) for b in x["blinds"]
                                                               if b["outcome"] == "beaten" and 1 <= b["ante"] <= 8})
                                                          for x in g)),
                         "mean_top_boss_ante": rnd(mean(x["top_boss"] for x in g)),
                         "skips_per_game": rnd(mean(len(x["skips"]) for x in g))})
    write("q1_readout", rows)
    # paired, the A2 readout's compare() with the same seed and 4,000 deal resamples (treatment v3.1, control A2)
    idx = {(x["copy"], x["seed"]): x for r in R for x in by[r] if x["recipe"] == r}
    a2 = {(x["copy"], x["seed"]): x["won"] for x in by["A2"]}
    v31 = {(x["copy"], x["seed"]): x["won"] for x in by["v3.1"]}
    assert set(a2) == set(v31), "twins played different deals"
    deals = sorted({s for _, s in a2})
    pair = {}
    diffs = []
    for k in K:
        b = sum(v31[k, s] and not a2[k, s] for s in deals)
        c = sum(a2[k, s] and not v31[k, s] for s in deals)
        d = (sum(v31[k, s] for s in deals) - sum(a2[k, s] for s in deals)) / len(deals)
        diffs.append(d)
        pair[k] = {"v31_only": b, "A2_only": c, "sign_test_p": float(f"{sign_p(b, c):.3g}"), "diff": round(d, 4)}
    diff = {s: sum(v31[k, s] - a2[k, s] for k in K) for s in deals}
    n = 3 * len(deals)
    rng = random.Random(20261215)
    boot = sorted(sum(diff[rng.choice(deals)] for _ in deals) / n for _ in range(4000))
    m, sd = st.fmean(diffs), st.stdev(diffs)
    se = sd / math.sqrt(3)
    pair["pooled"] = {"v31_only": sum(pair[k]["v31_only"] for k in K), "A2_only": sum(pair[k]["A2_only"] for k in K),
                      "win_rate_diff": round(sum(diff.values()) / n, 4),
                      "diff_95ci_deal_clustered": [round(boot[100], 4), round(boot[3899], 4)],
                      "paired_t_twins": {"diffs": [round(d, 4) for d in diffs], "mean": round(m, 4), "sd": round(sd, 4),
                                         "t": round(m / se, 2), "ci95": [round(m - T_2DF * se, 4),
                                                                          round(m + T_2DF * se, 4)]}}
    print("\n## q1 paired\n" + json.dumps(pair, indent=1))
    OUT["q1_paired"] = pair
    del idx


# --------------------------------------------------------------------------------------------- Q2 where runs end
def q2(by):
    rows = []
    for r in R:
        for k in K + ("pooled",):
            g = by[r] if k == "pooled" else [x for x in by[r] if x["copy"] == k]
            row = {"recipe": r, "copy": k}
            for a in range(1, 9):
                row[f"boss{a}"] = rnd(sum(a in x["bosses"] for x in g) / len(g), 4)
            rows.append(row)
    write("q2_boss_clears_by_ante", rows)
    # conditional: share that clears ante a's Boss among games that reached (entered) ante a
    rows = []
    for r in R:
        for k in K + ("pooled",):
            g = by[r] if k == "pooled" else [x for x in by[r] if x["copy"] == k]
            row = {"recipe": r, "copy": k}
            for a in range(1, 9):
                reach = [x for x in g if any(b["ante"] == a for b in x["blinds"]) or any(s["ante"] == a for s in x["skips"])]
                row[f"A{a}_survive"] = rnd(sum(a in x["bosses"] for x in reach) / len(reach), 3) if reach else None
            rows.append(row)
    write("q2_ante_survival_given_reached", rows)
    # death ante x slot
    rows = []
    for r in R:
        g = by[r]
        c = Counter((x["death"]["ante"], x["death"]["slot"]) for x in g if x["death"])
        for a in range(1, 9):
            rows.append({"recipe": r, "ante": a, **{s: c[a, s] for s in ("Small", "Big", "Boss")},
                         "deaths": sum(c[a, s] for s in ("Small", "Big", "Boss")),
                         "share_of_games": rnd(sum(c[a, s] for s in ("Small", "Big", "Boss")) / len(g), 4)})
    write("q2_death_ante_slot", rows)
    # which Boss kills: deaths per encounter, pooled copies, by boss key and ante band
    rows = []
    for band, antes in (("A1-4", range(1, 5)), ("A5-7", range(5, 8)), ("A8", range(8, 9))):
        enc = {r: Counter() for r in R}
        die = {r: Counter() for r in R}
        for r in R:
            for x in by[r]:
                for b in x["blinds"]:
                    if b["slot"] == "Boss" and b["ante"] in antes:
                        enc[r][b["blind_key"]] += 1
                        die[r][b["blind_key"]] += b["outcome"] == "lost"
        keys = sorted(set(enc["A2"]) | set(enc["v3.1"]), key=lambda kk: (-(die["v3.1"][kk] + die["A2"][kk]), kk))
        for kk in keys:
            rows.append({"band": band, "boss": kk,
                         "A2_enc": enc["A2"][kk], "A2_deaths": die["A2"][kk],
                         "A2_death_rate": rnd(die["A2"][kk] / enc["A2"][kk], 3) if enc["A2"][kk] else None,
                         "v31_enc": enc["v3.1"][kk], "v31_deaths": die["v3.1"][kk],
                         "v31_death_rate": rnd(die["v3.1"][kk] / enc["v3.1"][kk], 3) if enc["v3.1"][kk] else None})
    write("q2_boss_death_rate", rows, show=False)
    print("\n## q2 boss death rate, top 12 by combined deaths per band")
    for band in ("A1-4", "A5-7", "A8"):
        for x in [y for y in rows if y["band"] == band][:12]:
            print(band, x["boss"], f"A2 {x['A2_deaths']}/{x['A2_enc']}={x['A2_death_rate']}",
                  f"v3.1 {x['v31_deaths']}/{x['v31_enc']}={x['v31_death_rate']}")
    # death rate per encounter by ante and slot (Small/Big/Boss), the "same walls" test
    rows = []
    for r in R:
        for a in range(1, 9):
            row = {"recipe": r, "ante": a}
            for s in ("Small", "Big", "Boss"):
                pl = [b for x in by[r] for b in x["blinds"] if b["ante"] == a and b["slot"] == s]
                row[f"{s}_played"] = len(pl)
                row[f"{s}_loss_rate"] = rnd(sum(b["outcome"] == "lost" for b in pl) / len(pl), 4) if pl else None
            rows.append(row)
    write("q2_loss_rate_per_blind_played", rows)


# -------------------------------------------------------------------------------------------- Q3 economy, shop
def shop_events(x):
    """Events grouped by ante, shop phase plus pack opening (packs are opened from the shop)."""
    out = defaultdict(list)
    for e in x["events"]:
        out[int(e["ante"])].append(e)
    return out


def q3(by):
    rows = []
    for r in R:
        for a in range(1, 9):
            vis = [(x, i, v) for x in by[r] for i, v in enumerate(x["visits"]) if int(v["ante"]) == a]
            n = len(vis)
            if not n:
                continue
            ev = [e for x in by[r] for e in x["events"] if int(e["ante"]) == a]
            he = [e for x in by[r] for e in x["hand_events"] if int(e["ante"]) == a]
            c = Counter(e["action"] + ("/" + e["set"] if e["action"] in ("BuyCard", "PickPackCard", "SellJoker",
                                                                            "UseConsumable", "SellConsumable") else "")
                        for e in ev)
            games_at = len({(x["copy"], x["seed"]) for x, _, _ in vis})
            rows.append({
                "recipe": r, "ante": a, "games_with_shop": games_at, "shop_visits": n,
                "visits_per_game": rnd(n / games_at, 2),
                "median_dollars_in": med(v["dollars_in"] for _, _, v in vis),
                "mean_dollars_in": rnd(mean(v["dollars_in"] for _, _, v in vis), 1),
                "mean_interest": rnd(mean(x["interest"][i] for x, i, _ in vis), 2),
                "interest_cap_share": rnd(mean(x["interest"][i] >= 5 for x, i, _ in vis), 3),
                "joker_buys_pv": rnd(c["BuyCard/Joker"] / n, 3),
                "joker_sells_pv": rnd((c["SellJoker/Joker"] + sum(e["action"] == "SellJoker" for e in he)) / n, 3),
                "rerolls_pv": rnd(c["Reroll"] / n, 3),
                "packs_opened_pv": rnd(c["OpenBooster"] / n, 3),
                "pack_joker_picks_pv": rnd(c["PickPackCard/Joker"] / n, 3),
                "pack_planet_picks_pv": rnd(c["PickPackCard/Planet"] / n, 3),
                "pack_skips_pv": rnd(c["SkipPack"] / n, 3),
                "buy_use_pv": rnd(c["BuyAndUse"] / n, 3),
                "vouchers_pv": rnd(c["RedeemVoucher"] / n, 3),
                "tarot_planet_bought_pv": rnd((c["BuyCard/Tarot"] + c["BuyCard/Planet"]) / n, 3),
                # per game with a shop at this ante: v3.1 skips less, so it has more shops per ante than A2
                "joker_buys_pg": rnd(c["BuyCard/Joker"] / games_at, 3),
                "joker_sells_pg": rnd((c["SellJoker/Joker"] + sum(e["action"] == "SellJoker" for e in he)) / games_at, 3),
                "rerolls_pg": rnd(c["Reroll"] / games_at, 3),
                "packs_opened_pg": rnd(c["OpenBooster"] / games_at, 3),
            })
    write("q3_shop_by_ante", rows)
    # jokers held at Boss entry, by ante: count, rarity mix, editions, slots full
    rows = []
    for r in R:
        for a in range(1, 9):
            bs = [b for x in by[r] for b in x["blinds"] if b["ante"] == a and b["slot"] == "Boss"]
            if not bs:
                continue
            boards = [G.board(b) for b in bs]
            rar = Counter(G.RARITY_NAME.get(G.RARITY.get(j["key"]), "?") for bd in boards for j in bd)
            nj = [len(bd) for bd in boards]
            rows.append({"recipe": r, "ante": a, "boss_entries": len(bs), "mean_jokers": rnd(mean(nj), 2),
                         "share_5plus": rnd(mean(n >= 5 for n in nj), 3),
                         "share_le2": rnd(mean(n <= 2 for n in nj), 3),
                         **{f"{q}_per_board": rnd(rar[q] / len(bs), 2) for q in ("common", "uncommon", "rare", "legendary")},
                         "editioned_per_board": rnd(sum(bool(j.get("edition")) for bd in boards for j in bd) / len(bs), 2),
                         "mean_entry_dollars": rnd(mean(b["entry_dollars"] for b in bs), 1)})
    write("q3_board_at_boss_entry", rows)
    # which jokers: top bought (shop + pack) and top held at the Ante 5 Boss entry
    for r in R:
        bought = Counter(e["key"] for x in by[r] for e in x["events"]
                         if e["set"] == "Joker" and e["action"] in ("BuyCard", "PickPackCard"))
        held5 = Counter(j["key"] for x in by[r] for b in x["blinds"] if b["ante"] == 5 and b["slot"] == "Boss"
                        for j in G.board(b))
        sold = Counter(e["key"] for x in by[r] for e in x["events"] + x["hand_events"] if e["action"] == "SellJoker")
        OUT.setdefault("q3_jokers", {})[r] = {"top_taken": bought.most_common(15), "top_held_A5_boss": held5.most_common(15),
                                               "top_sold": sold.most_common(10),
                                               "distinct_taken": len(bought), "taken_total": sum(bought.values())}
    print("\n## q3 jokers\n" + json.dumps(OUT["q3_jokers"], indent=0)[:4000])
    # per copy totals per game and per shop visit (copy spread matters)
    rows = []
    for r in R:
        for k in K:
            g = [x for x in by[r] if x["copy"] == k]
            nv = sum(len(x["visits"]) for x in g)
            ev = Counter(e["action"] for x in g for e in x["events"])
            sells = ev["SellJoker"] + sum(e["action"] == "SellJoker" for x in g for e in x["hand_events"])
            vou = Counter(e["key"] for x in g for e in x["events"] if e["action"] == "RedeemVoucher")
            # per game-ante with a shop, Antes 4-6 (the antes where the recipes split)
            ga = {(x["seed"], int(v["ante"])) for x in g for v in x["visits"] if 4 <= int(v["ante"]) <= 6}
            mid = [e for x in g for e in x["events"] + x["hand_events"] if 4 <= int(e["ante"]) <= 6]
            rows.append({"recipe": r, "copy": k, "shop_visits_per_game": rnd(nv / len(g), 2),
                         "joker_buys_pv": rnd(sum(e["action"] == "BuyCard" and e["set"] == "Joker"
                                                  for x in g for e in x["events"]) / nv, 3),
                         "joker_sells_pv": rnd(sells / nv, 3), "rerolls_pv": rnd(ev["Reroll"] / nv, 3),
                         "packs_pv": rnd(ev["OpenBooster"] / nv, 3), "vouchers_pv": rnd(ev["RedeemVoucher"] / nv, 3),
                         "top_vouchers": " ".join(f"{v}:{c}" for v, c in vou.most_common(4)),
                         "consumables_used_pg": rnd(sum(e["action"] == "UseConsumable" for x in g
                                                        for e in x["events"] + x["hand_events"]) / len(g), 3),
                         "sell_consumable_pg": rnd(ev["SellConsumable"] / len(g), 3),
                         "mean_jokers_at_end": rnd(mean(x["row"]["n_jokers_at_end"] for x in g), 2),
                         "A4_6_buys_per_game_ante": rnd(sum(e["action"] == "BuyCard" and e["set"] == "Joker"
                                                            for e in mid) / len(ga), 3),
                         "A4_6_sells_per_game_ante": rnd(sum(e["action"] == "SellJoker" for e in mid) / len(ga), 3),
                         "A4_6_rerolls_per_game_ante": rnd(sum(e["action"] == "Reroll" for e in mid) / len(ga), 3)})
    write("q3_shop_per_copy", rows)
    # board quality at the Ante 4 and Ante 5 Boss entries, per copy, and the Boss clear rate with a full board
    rows = []
    for r in R:
        for k in K:
            g = [x for x in by[r] if x["copy"] == k]
            row = {"recipe": r, "copy": k}
            for a in (4, 5):
                bs = [b for x in g for b in x["blinds"] if b["ante"] == a and b["slot"] == "Boss"]
                bds = [G.board(b) for b in bs]
                row[f"A{a}_jokers"] = rnd(mean(len(bd) for bd in bds), 2)
                row[f"A{a}_uncommon_rare"] = rnd(mean(sum(G.RARITY.get(j["key"], 0) >= 2 for j in bd) for bd in bds), 2)
                row[f"A{a}_editioned"] = rnd(mean(sum(bool(j.get("edition")) for j in bd) for bd in bds), 2)
                row[f"A{a}_entry_dollars"] = rnd(mean(b["entry_dollars"] for b in bs), 1)
                full = [b for b in bs if b["n_jokers_entry"] >= 5]
                row[f"A{a}_clear_5plus"] = rnd(mean(b["outcome"] == "beaten" for b in full), 3)
            rows.append(row)
    write("q3_board_quality_per_copy", rows)
    # planets: which hand types each recipe levels (shop BuyAndUse keys are not in events; use pack picks + shop
    # buys + uses, all of which carry the key)
    rows = []
    for r in R:
        c = Counter(e["key"] for x in by[r] for e in x["events"]
                    if e["set"] == "Planet" and e["action"] in ("PickPackCard", "BuyCard", "UseConsumable"))
        bu = Counter()
        for x in by[r]:
            bu.update(x["mech"].get("buy_use") or {})
        tot = sum(c.values())
        rows.append({"recipe": r, "planet_events_per_game": rnd(tot / len(by[r]), 2),
                     "buy_and_use_planet_per_game": rnd(bu["Planet"] / len(by[r]), 2),
                     **{p: rnd(v / tot, 3) for p, v in c.most_common(8)}})
    write("q3_planets", rows)


# ----------------------------------------------------------------------------------------------- Q4 hand play
def q4(by):
    rows = []
    for r in R:
        for a in range(1, 9):
            for s in ("Small", "Big", "Boss"):
                bs = [b for x in by[r] for b in x["blinds"] if b["ante"] == a and b["slot"] == s]
                won = [b for b in bs if b["outcome"] == "beaten"]
                if not bs:
                    continue
                rows.append({"recipe": r, "ante": a, "slot": s, "played": len(bs),
                             "hands_used_beaten": rnd(mean(b["hands_played"] for b in won), 2),
                             "discards_used_beaten": rnd(mean(b["discards_used"] for b in won), 2),
                             "last_hand_share": rnd(mean(b["hands_left"] == 0 for b in won), 3),
                             "median_score_over_target_beaten": rnd(med(b["chips"] / b["target"] for b in won), 2),
                             "median_score_over_target_lost": rnd(med(b["chips"] / b["target"] for b in bs
                                                                      if b["outcome"] == "lost"), 2),
                             "mean_jokers_entry": rnd(mean(b["n_jokers_entry"] for b in bs), 2)})
    write("q4_blinds", rows, show=False)
    print("\n## q4_blinds (Boss only)")
    for x in rows:
        if x["slot"] == "Boss":
            print(x)
    # hand types, share of hands, by ante band
    rows = []
    for r in R:
        for band, antes in (("A1-2", (1, 2)), ("A3-4", (3, 4)), ("A5-8", (5, 6, 7, 8))):
            hs = [h for x in by[r] for h in x["hands"] if h["ante"] in antes]
            c = Counter(h["hand_type"] for h in hs)
            rows.append({"recipe": r, "band": band, "hands": len(hs),
                         **{t: rnd(c[t] / len(hs), 3) for t in ("High Card", "Pair", "Two Pair", "Three of a Kind",
                                                                "Straight", "Flush", "Full House", "Four of a Kind",
                                                                "Straight Flush")}})
    write("q4_hand_types", rows)
    # paired hand-play test: Ante 1 Small, both copies played it with no jokers, same deal, same twin.
    # The first eight cards come from the same shuffle, so the first play or discard is from the same hand.
    idx = {r: {(x["copy"], x["seed"]): x for x in by[r]} for r in R}
    pairs = []
    for key, a2 in idx["A2"].items():
        v = idx["v3.1"][key]
        ba = next((b for b in a2["blinds"] if b["ante"] == 1 and b["slot"] == "Small"), None)
        bv = next((b for b in v["blinds"] if b["ante"] == 1 and b["slot"] == "Small"), None)
        if ba and bv and ba["n_jokers_entry"] == 0 and bv["n_jokers_entry"] == 0:
            pairs.append((key, a2, ba, v, bv))

    def first_hand(x, b):
        return next((h for h in x["hands"] if h["blind_no"] == b["blind_no"] and h["hand_no"] == 1), None)

    def hand_stats(x, b):
        hs = [h for h in x["hands"] if h["blind_no"] == b["blind_no"]]
        return {"best": max((h["total"] for h in hs), default=0), "mean": mean(h["total"] for h in hs) or 0}

    res = {}
    for r, pos in (("A2", (1, 2)), ("v3.1", (3, 4))):
        xs = [p[pos[0]] for p in pairs]
        bs = [p[pos[1]] for p in pairs]
        fh = [first_hand(x, b) for x, b in zip(xs, bs)]
        hst = [hand_stats(x, b) for x, b in zip(xs, bs)]
        res[r] = {"pairs": len(pairs), "beaten": rnd(mean(b["outcome"] == "beaten" for b in bs), 4),
                  "hands_used": rnd(mean(b["hands_played"] for b in bs), 3),
                  "discards_used": rnd(mean(b["discards_used"] for b in bs), 3),
                  "score_over_target_median": rnd(med(b["chips"] / b["target"] for b in bs), 3),
                  "first_hand_total_mean": rnd(mean(h["total"] for h in fh if h), 1),
                  "first_hand_total_median": med(h["total"] for h in fh if h),
                  "best_hand_mean": rnd(mean(h["best"] for h in hst), 1),
                  "mean_hand_total": rnd(mean(h["mean"] for h in hst), 1),
                  "first_hand_types": Counter(h["hand_type"] for h in fh if h).most_common(6),
                  "discarded_before_first_play": rnd(mean(f is not None and b["discards_used"] > 0 and
                                                          b["hands_played"] >= 1 and _discard_first(x, b) for f, x, b
                                                          in zip(fh, xs, bs)), 3)}
    # paired difference of first-hand score on identical opening deals
    d = [first_hand(p[3], p[4])["total"] - first_hand(p[1], p[2])["total"] for p in pairs
         if first_hand(p[1], p[2]) and first_hand(p[3], p[4])]
    res["paired_first_hand_diff_v31_minus_A2"] = {"n": len(d), "mean": rnd(mean(d), 1), "median": med(d),
                                                  "v31_higher": sum(x > 0 for x in d), "A2_higher": sum(x < 0 for x in d),
                                                  "equal": sum(x == 0 for x in d)}
    # cleanest case: both played their first hand as their first action, so both chose from the same eight cards
    same = [(first_hand(p[1], p[2]), first_hand(p[3], p[4])) for p in pairs
            if not _discard_first(p[1], p[2]) and not _discard_first(p[3], p[4])
            and first_hand(p[1], p[2]) and first_hand(p[3], p[4])]
    dd = [v["total"] - a["total"] for a, v in same]
    res["same_eight_cards_first_play"] = {
        "n": len(same), "A2_mean": rnd(mean(a["total"] for a, _ in same), 1),
        "v31_mean": rnd(mean(v["total"] for _, v in same), 1), "v31_higher": sum(x > 0 for x in dd),
        "A2_higher": sum(x < 0 for x in dd), "equal": sum(x == 0 for x in dd),
        "same_hand_type": sum(a["hand_type"] == v["hand_type"] for a, v in same),
        "top_type_pairs_A2_to_v31": Counter(f"{a['hand_type']} -> {v['hand_type']}" for a, v in same
                                            if a["hand_type"] != v["hand_type"]).most_common(6)}
    hu = [p[4]["hands_played"] - p[2]["hands_played"] for p in pairs]
    res["paired_hands_used_diff_v31_minus_A2"] = {"mean": rnd(mean(hu), 3), "v31_more": sum(x > 0 for x in hu),
                                                  "A2_more": sum(x < 0 for x in hu)}
    print("\n## q4 paired Ante 1 Small, no jokers\n" + json.dumps(res, indent=1))
    OUT["q4_ante1_small_paired"] = res
    # Boss clear rate by ante and jokers at entry: is v3.1 worse with the same board size?
    rows = []
    for a in range(1, 9):
        for nb, lab in ((range(0, 3), "0-2"), (range(3, 5), "3-4"), (range(5, 20), "5+")):
            row = {"ante": a, "jokers_at_entry": lab}
            for r in R:
                bs = [b for x in by[r] for b in x["blinds"] if b["ante"] == a and b["slot"] == "Boss"
                      and b["n_jokers_entry"] in nb]
                row[f"{r}_n"] = len(bs)
                row[f"{r}_clear"] = rnd(mean(b["outcome"] == "beaten" for b in bs), 3) if len(bs) >= 20 else None
            rows.append(row)
    write("q4_boss_clear_by_board_size", rows)
    # same, within board-quality strata (full board; uncommon+rare count; editioned count), Antes 4-6 Bosses
    rows = []
    for a in (4, 5, 6):
        for ur in ((0,), (1,), (2, 3, 4, 5, 6)):
            for ed in ((0,), (1,), (2,), (3, 4, 5, 6, 7, 8)):
                row = {"ante": a, "unc_rare": f"{ur[0]}+" if len(ur) > 1 else ur[0],
                       "editioned": f"{ed[0]}+" if len(ed) > 1 else ed[0]}
                for r in R:
                    bs = [b for x in by[r] for b in x["blinds"] if b["ante"] == a and b["slot"] == "Boss"
                          and b["n_jokers_entry"] >= 5]
                    bs = [b for b in bs if sum(G.RARITY.get(j["key"], 0) >= 2 for j in G.board(b)) in ur
                          and sum(bool(j.get("edition")) for j in G.board(b)) in ed]
                    row[f"{r}_n"] = len(bs)
                    row[f"{r}_clear"] = rnd(mean(b["outcome"] == "beaten" for b in bs), 3) if len(bs) >= 30 else None
                rows.append(row)
    write("q4_boss_clear_by_board_quality", rows)
    q4_standardised(by)
    q4_same_type_scores(by)


def stratum(b):
    """Board stratum at a blind's entry: jokers (0-2, 3-4, 5+), uncommon or rare (0, 1, 2+), editioned (0-3+)."""
    bd = G.board(b)
    n = len(bd)
    ur = sum(G.RARITY.get(j["key"], 0) >= 2 for j in bd)
    ed = sum(bool(j.get("edition")) for j in bd)
    return ("0-2" if n <= 2 else "3-4" if n <= 4 else "5+", min(ur, 2), min(ed, 3))


def q4_standardised(by):
    """Direct standardisation of the Boss clear rate: each recipe's per-stratum clear rates applied to the other
    recipe's mix of boards. The gap that remains at the same mix is not explained by board size, rarity or edition
    counts. Strata seen by only one recipe are dropped from both (their share is reported)."""
    rows = []
    for a in range(2, 9):
        cell = {r: defaultdict(lambda: [0, 0]) for r in R}
        for r in R:
            for x in by[r]:
                for b in x["blinds"]:
                    if b["ante"] == a and b["slot"] == "Boss":
                        c = cell[r][stratum(b)]
                        c[0] += 1
                        c[1] += b["outcome"] == "beaten"
        common = set(cell["A2"]) & set(cell["v3.1"])
        n = {r: sum(cell[r][s][0] for s in common) for r in R}
        rate = {r: {s: cell[r][s][1] / cell[r][s][0] for s in common} for r in R}
        mix = {r: {s: cell[r][s][0] / n[r] for s in common} for r in R}
        obs = {r: sum(cell[r][s][1] for s in common) / n[r] for r in R}
        v_on_a = sum(mix["A2"][s] * rate["v3.1"][s] for s in common)
        a_on_v = sum(mix["v3.1"][s] * rate["A2"][s] for s in common)
        gap = obs["A2"] - obs["v3.1"]
        rows.append({"ante": a, "A2_entries": n["A2"], "v31_entries": n["v3.1"],
                     "dropped_share": rnd(1 - min(n[r] / sum(c[0] for c in cell[r].values()) for r in R), 3),
                     "A2_clear": rnd(obs["A2"], 3), "v31_clear": rnd(obs["v3.1"], 3), "gap_pts": rnd(100 * gap, 1),
                     "v31_rates_on_A2_mix": rnd(v_on_a, 3), "A2_rates_on_v31_mix": rnd(a_on_v, 3),
                     "gap_from_board_mix_pts": f"{rnd(100 * (obs['A2'] - a_on_v), 1)} to {rnd(100 * (v_on_a - obs['v3.1']), 1)}",
                     "gap_at_same_mix_pts": f"{rnd(100 * (obs['A2'] - v_on_a), 1)} to {rnd(100 * (a_on_v - obs['v3.1']), 1)}"})
    write("q4_boss_clear_standardised", rows)


def q4_same_type_scores(by):
    """Score of each hand played at an Ante 5-6 Boss entered with a full board, as a share of the target, by hand
    type and board stratum. Equal same-type scores at equal strata point at play (which hand, when); lower same-type
    scores point at board strength the counts miss (synergy, scaling values, hand levels, card enhancements).
    Also The Needle (one hand only) at every ante: the single hand's score over the target."""
    rows = []
    for t in ("High Card", "Pair", "Two Pair", "Three of a Kind", "Straight", "Flush", "Full House"):
        row = {"hand_type": t}
        per = {}
        for r in R:
            vals = defaultdict(list)
            for x in by[r]:
                bl = {b["blind_no"]: b for b in x["blinds"] if b["ante"] in (5, 6) and b["slot"] == "Boss"
                      and b["n_jokers_entry"] >= 5}
                for h in x["hands"]:
                    b = bl.get(h["blind_no"])
                    if b is not None and h["hand_type"] == t and not h["debuffed"]:
                        vals[stratum(b)].append(h["total"] / b["target"])
            per[r] = vals
            allv = [v for vs in vals.values() for v in vs]
            row[f"{r}_hands"] = len(allv)
            row[f"{r}_median"] = rnd(med(allv), 3)
        # stratum-matched: median of each stratum's median difference, weighted by the smaller count
        diffs = [(med(per["v3.1"][s]) - med(per["A2"][s]), min(len(per["A2"][s]), len(per["v3.1"][s])))
                 for s in set(per["A2"]) & set(per["v3.1"]) if min(len(per["A2"][s]), len(per["v3.1"][s])) >= 20]
        w = sum(n for _, n in diffs)
        row["matched_strata"] = len(diffs)
        row["v31_minus_A2_median_weighted"] = rnd(sum(d * n for d, n in diffs) / w, 3) if w else None
        rows.append(row)
    write("q4_same_type_score_A5_6_boss", rows)
    rows = []
    for band, antes in (("A1-3", (1, 2, 3)), ("A4-5", (4, 5)), ("A6-8", (6, 7, 8))):
        row = {"band": band}
        for r in R:
            bs = [(x, b) for x in by[r] for b in x["blinds"] if b["blind_key"] == "bl_needle" and b["ante"] in antes]
            hs = [next((h for h in x["hands"] if h["blind_no"] == b["blind_no"]), None) for x, b in bs]
            ratio = [h["total"] / b["target"] for h, (_, b) in zip(hs, bs) if h]
            row[f"{r}_n"] = len(bs)
            row[f"{r}_clear"] = rnd(mean(b["outcome"] == "beaten" for _, b in bs), 3)
            row[f"{r}_median_score_over_target"] = rnd(med(ratio), 3)
            row[f"{r}_jokers"] = rnd(mean(b["n_jokers_entry"] for _, b in bs), 2)
            row[f"{r}_discards"] = rnd(mean(b["discards_used"] for _, b in bs), 2)
            row[f"{r}_top_types"] = " ".join(f"{t}:{c}" for t, c in Counter(h["hand_type"] for h in hs if h).most_common(3))
        rows.append(row)
    write("q4_needle", rows)
    # every Boss at Antes 4-6: hands and discards the blind gave at entry, discards used, clear rate
    rows = []
    keys = sorted({b["blind_key"] for r in R for x in by[r] for b in x["blinds"] if b["slot"] == "Boss"
                   and 4 <= b["ante"] <= 6})
    for kk in keys:
        row = {"boss": kk}
        for r in R:
            bs = [b for x in by[r] for b in x["blinds"] if b["blind_key"] == kk and 4 <= b["ante"] <= 6]
            row[f"{r}_n"] = len(bs)
            row[f"{r}_entry_hands"] = rnd(mean(b["entry_hands_left"] for b in bs), 2)
            row[f"{r}_entry_discards"] = rnd(mean(b["entry_discards_left"] for b in bs), 2)
            row[f"{r}_discards_used"] = rnd(mean(b["discards_used"] for b in bs), 2)
            row[f"{r}_hands_used"] = rnd(mean(b["hands_played"] for b in bs), 2)
            row[f"{r}_clear"] = rnd(mean(b["outcome"] == "beaten" for b in bs), 3)
        rows.append(row)
    write("q4_boss_discards_A4_6", rows)
    # discards still unused when the game was lost
    rows = []
    for r in R:
        lost = [b for x in by[r] for b in x["blinds"] if b["outcome"] == "lost"]
        for lab, sub in (("all", lost), ("not Needle or Water", [b for b in lost if b["blind_key"] not in
                                                                  ("bl_needle", "bl_water")]),
                         ("The Needle", [b for b in lost if b["blind_key"] == "bl_needle"])):
            rows.append({"recipe": r, "lost_blinds": lab, "n": len(sub),
                         "entry_discards": rnd(mean(b["entry_discards_left"] for b in sub), 2),
                         "discards_left_at_death": rnd(mean(b["discards_left"] for b in sub), 2),
                         "share_with_unused": rnd(mean(b["discards_left"] > 0 for b in sub), 3)})
    write("q4_unused_discards_at_death", rows)
    # hand size above 8 (row fields exist for both recipes; v3.1 also has the mech decision count)
    rows = []
    for r in R:
        for k in K + ("pooled",):
            g = by[r] if k == "pooled" else [x for x in by[r] if x["copy"] == k]
            over = [x for x in g if x["row"]["hand_size_over_8"] > 0]
            rest = [x for x in g if x["row"]["hand_size_over_8"] == 0]
            rows.append({"recipe": r, "copy": k, "hand_size_over_8_decisions": sum(x["row"]["hand_size_over_8"] for x in g),
                         "games_with_over_8": len(over), "wins_over_8": sum(x["won"] for x in over),
                         "win_rate_over_8": rnd(mean(x["won"] for x in over), 3) if over else None,
                         "win_rate_rest": rnd(mean(x["won"] for x in rest), 3),
                         "top_boss_over_8": rnd(mean(x["top_boss"] for x in over), 2) if over else None,
                         "top_boss_rest": rnd(mean(x["top_boss"] for x in rest), 2),
                         "mech_hand_over_8": sum(x["mech"].get("hand_over_8") or 0 for x in g)
                         if r == "v3.1" else None,
                         "max_hand_len": max((x["mech"].get("max_hand_len") or 0 for x in g), default=None)
                         if r == "v3.1" else None})
    write("q4_hand_over_8", rows)


def _discard_first(x, b):
    """True when the blind's first hand was played after a discard (hands stream step vs blind entry: the first hand
    is at entry_step + 1 when nothing came before it)."""
    h = next((h for h in x["hands"] if h["blind_no"] == b["blind_no"] and h["hand_no"] == 1), None)
    return h is not None and h["step"] > b["entry_step"] + 1


# ------------------------------------------------------------------------------------------------------ Q5 skips
def q5(by):
    rows = []
    for r in R:
        for k in K + ("pooled",):
            g = by[r] if k == "pooled" else [x for x in by[r] if x["copy"] == k]
            sk, reach = Counter(), Counter()
            for x in g:
                for s in x["skips"]:
                    sk[s["ante"], s["slot"]] += 1
                    reach[s["ante"], s["slot"]] += 1
                for b in x["blinds"]:
                    if b["slot"] in ("Small", "Big"):
                        reach[b["ante"], b["slot"]] += 1
            row = {"recipe": r, "copy": k, "skips_per_game": rnd(mean(len(x["skips"]) for x in g), 2)}
            for a in range(1, 9):
                for s in ("Small", "Big"):
                    row[f"A{a}{s[0]}"] = rnd(sk[a, s] / reach[a, s], 2) if reach[a, s] else None
            late = [sum(sk[a, s] for a in range(5, 9)) for s in ("Small", "Big")]
            lr = [sum(reach[a, s] for a in range(5, 9)) for s in ("Small", "Big")]
            row["late_small_rate"] = rnd(late[0] / lr[0], 3) if lr[0] else None
            row["late_big_rate"] = rnd(late[1] / lr[1], 3) if lr[1] else None
            rows.append(row)
    write("q5_skip_rate_by_ante", rows)
    rows = []
    for r in R:
        n = len(by[r])
        c = Counter(s["tag"] for x in by[r] for s in x["skips"])
        tot = sum(c.values())
        for t, v in c.most_common():
            rows.append({"recipe": r, "tag": t, "per_game": rnd(v / n, 3), "share": rnd(v / tot, 3)})
    write("q5_skip_tags", rows, show=False)
    rows = []
    for r in R:
        for k in K + ("pooled",):
            g = by[r] if k == "pooled" else [x for x in by[r] if x["copy"] == k]
            for b in ("0", "1", "2", "3+"):
                sub = [x for x in g if ("3+" if len(x["skips"]) >= 3 else str(len(x["skips"]))) == b]
                rows.append({"recipe": r, "copy": k, "skips": b, "games": len(sub), "wins": sum(x["won"] for x in sub),
                             "win_rate": rnd(mean(x["won"] for x in sub), 3) if sub else None})
    write("q5_win_rate_by_skips", rows, show=False)


# ------------------------------------------------------------------------------------------------ Q6 paired deals
def q6(by):
    idx = {r: {(x["copy"], x["seed"]): x for x in by[r]} for r in R}
    a2_only = [(idx["A2"][kk], idx["v3.1"][kk]) for kk in idx["A2"] if idx["A2"][kk]["won"] and not idx["v3.1"][kk]["won"]]
    v_only = [(idx["A2"][kk], idx["v3.1"][kk]) for kk in idx["A2"] if idx["v3.1"][kk]["won"] and not idx["A2"][kk]["won"]]
    both = sum(idx["A2"][kk]["won"] and idx["v3.1"][kk]["won"] for kk in idx["A2"])
    c = Counter((v["death"]["ante"], v["death"]["slot"]) for _, v in a2_only)
    rows = [{"v31_death_ante": a, **{s: c[a, s] for s in ("Small", "Big", "Boss")}} for a in range(1, 9)]
    write("q6_v31_death_on_A2_only_wins", rows)
    bosses = Counter(v["death"]["blind_key"] for _, v in a2_only if v["death"]["slot"] == "Boss")
    a2_end = Counter((a["death"]["ante"], a["death"]["slot"]) for a, _ in v_only)
    # deal-level: how many copies won the deal, per recipe
    deals = sorted({s for _, s in idx["A2"]})
    dl = {r: Counter(sum(idx[r][kk, s]["won"] for kk in K) for s in deals) for r in R}
    any_w = {r: sum(any(idx[r][kk, s]["won"] for kk in K) for s in deals) for r in R}
    v_any_a2_none = sum(any(idx["v3.1"][kk, s]["won"] for kk in K) and not any(idx["A2"][kk, s]["won"] for kk in K)
                        for s in deals)
    # on the deals A2 won and v3.1 lost: was v3.1 behind at the same point? Compare boards at the Ante 4 Boss entry
    def b4(x):
        b = next((b for b in x["blinds"] if b["ante"] == 4 and b["slot"] == "Boss"), None)
        return None if b is None else (b["n_jokers_entry"], b["entry_dollars"])
    pr = [(b4(a), b4(v)) for a, v in a2_only]
    pr = [(p, q) for p, q in pr if p and q]
    res = {"A2_only": len(a2_only), "v31_only": len(v_only), "both": both,
           "v31_death_boss_keys_on_A2_only": bosses.most_common(10),
           "A2_death_on_v31_only": sorted(((f"A{a} {s}", n) for (a, s), n in a2_end.items()), key=lambda t: -t[1]),
           "copies_winning_each_deal": {r: dict(sorted(dl[r].items())) for r in R},
           "deals_won_by_any_copy": any_w, "deals_v31_any_and_A2_none": v_any_a2_none,
           "A2_only_at_A4_boss_entry_jokers_A2_vs_v31": [rnd(mean(p[0] for p, _ in pr), 2), rnd(mean(q[0] for _, q in pr), 2)],
           "A2_only_at_A4_boss_entry_dollars_A2_vs_v31": [rnd(mean(p[1] for p, _ in pr), 1), rnd(mean(q[1] for _, q in pr), 1)],
           "A2_only_with_both_at_A4_boss": len(pr)}
    print("\n## q6\n" + json.dumps(res, indent=1))
    OUT["q6"] = res


def main():
    by = {r: G.load(f, r) for r, f in G.FINALS.items()}
    for q in (q1, q2, q3, q4, q5, q6):
        q(by)
    (HERE / "numbers.json").write_text(json.dumps(OUT, indent=1, default=str))


if __name__ == "__main__":
    main()
