"""Skip watch: which blinds a v3 evaluation skipped, for which tags, and what the edition tags bought.

Read-only. Reads one v3_eval output (results.json or results.json.gz) and prints plain-text tables. No replay is
needed: each played blind's record holds the joker board at its entry (`entry_board`), and there is no shop between a
skip and the next played blind, so that board is the board at the skip. An edition tag (Polychrome, Holographic, Foil)
makes the next editionless joker that appears in a shop free and gives it the edition (jackdaw tags.rs,
`apply_tags_store_joker_modify`); each such skip counts as used when its own free joker of that edition is bought
within CARRY + 1 shops of the next beaten blind.

Usage: python scripts/skip_watch.py RESULTS_JSON [--census DIR]
  --census DIR  folder with the v3.0 census replays choices_s{1,2,3}.json (branch v3-skip-census); adds the skip rate
                per offered tag on the deals those replays cover. Blind tags depend only on the deal, ante and slot.
"""
import argparse
import gzip
import json
from collections import Counter, defaultdict
from statistics import median

EDITION_TAGS = {"tag_polychrome": "polychrome", "tag_holo": "holo", "tag_foil": "foil"}
BOARD_CHANGING_TAGS = {"tag_buffoon", "tag_ethereal", "tag_top_up"}  # act at once, so the board may change before entry
CARRY = 2  # shops an edition tag may wait for an editionless joker
# Tags that act only in a later shop or only pay money: worthless when no shop is left (skipping Ante 8's Big).
SHOP_OR_MONEY_TAGS = {"tag_polychrome", "tag_holo", "tag_foil", "tag_negative", "tag_rare", "tag_uncommon",
                      "tag_coupon", "tag_d_six", "tag_voucher", "tag_double", "tag_investment", "tag_economy",
                      "tag_skip", "tag_garbage", "tag_handy"}
SLOTS = ("Small", "Big")
LATE = range(5, 9)
JOKER_SLOTS = 5  # Red Deck; each Negative joker adds one


def load(path):
    opener = gzip.open if path.endswith(".gz") else open
    with opener(path, "rt") as f:
        return json.load(f)


def games(copy):
    """One dict per game: its row, skips, played blinds and shop visits (events split at each NextRound)."""
    by_seed = defaultdict(lambda: {"blinds": [], "shops": [[]]})
    for b in copy["blinds"]:
        by_seed[b["seed"]]["blinds"].append(b)
    for e in copy["events"]:
        shops = by_seed[e["seed"]]["shops"]
        shops[-1].append(e)
        if e["action"] == "NextRound":
            shops.append([])
    mech = {m["seed"]: m for m in copy["mech"]}
    end = {g["seed"]: g for g in copy["game_end"]}
    out = []
    for row in copy["rows"]:
        g = by_seed[row["seed"]]
        g["blinds"].sort(key=lambda b: b["blind_no"])
        g["shops"] = g["shops"][:-1]  # the list after the last NextRound is empty
        out.append({"seed": row["seed"], "won": row["won"], "row": row, "skips": mech[row["seed"]]["skips"],
                    "blinds": g["blinds"], "shops": g["shops"], "end": end[row["seed"]]})
    return out


def board_stats(board_json):
    board = json.loads(board_json or "[]")
    negatives = sum(j.get("edition") == "negative" for j in board)
    return {"n": len(board), "editioned": sum(bool(j.get("edition")) for j in board),
            "full": len(board) >= JOKER_SLOTS + negatives}


def next_played(game, skip):
    order = SLOTS.index(skip["slot"])
    return next((b for b in game["blinds"] if b["ante"] == skip["ante"] and
                 (b["slot"] == "Boss" or SLOTS.index(b["slot"]) > order)), None)


def free_buys(game):
    """Cost-0 joker buys: shop index, key, whether a joker was sold earlier in that shop, and the edition the joker
    has on the next blind's board (None when it left the board first)."""
    beaten = [b for b in game["blinds"] if b["outcome"] == "beaten"]
    out = []
    for k, shop in enumerate(game["shops"]):
        after = [b for b in game["blinds"] if b["blind_no"] > beaten[k]["blind_no"]]
        board = json.loads((after[0]["entry_board"] if after else game["end"]["board"]) or "[]")
        for i, e in enumerate(shop):
            if e["action"] == "BuyCard" and e["set"] == "Joker" and e["cost"] == 0:
                eds = [j.get("edition") for j in board if j["key"] == e["key"] and j["ability"].get("couponed")]
                out.append({"shop": k, "key": e["key"], "edition": eds[0] if eds else None,
                            "sold_first": any(x["action"] == "SellJoker" for x in shop[:i])})
    return out


def edition_tag_outcomes(game):
    """Each edition-tag skip of the game with the board at the skip and what became of its tag. The tag fires in the
    first shop that creates an editionless joker, so a tag may wait a shop; each tag needs its own free buy of its
    edition within the first CARRY + 1 shops after its next played blind."""
    beaten = [b for b in game["blinds"] if b["outcome"] == "beaten"]
    buys, used, out = free_buys(game), set(), []
    skips = [s for s in game["skips"] if s["tag"] in EDITION_TAGS]
    for s in skips:
        nxt = next_played(game, s)
        if nxt is None:
            continue
        between = [x for x in game["skips"] if x["ante"] == s["ante"] and SLOTS.index(x["slot"]) > SLOTS.index(s["slot"])]
        res = {"board": board_stats(nxt["entry_board"]),
               "board_may_change": any(x["tag"] in BOARD_CHANGING_TAGS for x in between)}
        first = beaten.index(nxt) if nxt in beaten else None
        res["first_shop"] = first if first is not None and first < len(game["shops"]) else None
        out.append((s, res))
    for exact in (True, False):  # buys whose edition is known first, then free jokers that left the board early
        for s, res in sorted(out, key=lambda x: (x[1]["first_shop"] is None, x[1]["first_shop"] or 0)):
            if res["first_shop"] is None or "buy" in res:
                continue
            want = EDITION_TAGS[s["tag"]]
            hit = next((i for i, b in enumerate(buys) if i not in used and
                        res["first_shop"] <= b["shop"] <= res["first_shop"] + CARRY and
                        (b["edition"] == want if exact else b["edition"] is None)), None)
            if hit is not None:
                used.add(hit)
                res["buy"] = buys[hit]
    end = json.loads(game["end"]["board"] or "[]")
    for s, res in out:
        b = res.get("buy")
        if res["first_shop"] is None:
            res["shop"] = "no shop (game ended)"
        elif b is None:
            res["shop"] = "free joker not taken"
        elif b["edition"] is None:
            res["shop"] = "taken, gone by the next blind"
        else:
            res["shop"] = "taken, sold a joker first" if b["sold_first"] else "taken, slot was open"
            res["later_shop"] = b["shop"] > res["first_shop"]
            res["kept_to_end"] = any(j["key"] == b["key"] and j.get("edition") == b["edition"] for j in end)
    return out


def cash_outs(game):
    """Money paid at each beaten Small or Big blind: next shop's dollars_in minus dollars when the last shop closed."""
    visits = game["row"]["visits"]
    beaten = [b for b in game["blinds"] if b["outcome"] == "beaten"][:len(visits)]
    prev = 4  # Red Deck starts with $4
    out = []
    for b, v, shop in zip(beaten, visits, game["shops"]):
        if b["slot"] in SLOTS:
            out.append((b["ante"], b["slot"], v["dollars_in"] - prev))
        prev = shop[-1]["dollars"]
    return out


def pct(a, b):
    return f"{a}/{b} = {a / b:.0%}" if b else f"{a}/0"


def report(results, census=None):
    copies = {c["agent"]: games(c) for c in results["results"]}
    every = [g for gs in copies.values() for g in gs]
    print(f"block {results.get('block')}, {len(every)} games, copies: {', '.join(copies)}\n")

    print("## Skips per game and win rate, per copy")
    for name, gs in copies.items():
        print(f"{name}: {sum(len(g['skips']) for g in gs) / len(gs):.2f} skips per game, "
              f"win rate {sum(g['won'] for g in gs) / len(gs):.1%}")

    print("\n## Skip rate by ante and blind (skipped / reached), pooled")
    skipped, reached = Counter(), Counter()
    for g in every:
        for s in g["skips"]:
            skipped[s["ante"], s["slot"]] += 1
            reached[s["ante"], s["slot"]] += 1
        for b in g["blinds"]:
            if b["slot"] in SLOTS:
                reached[b["ante"], b["slot"]] += 1
    for a in range(1, 9):
        print(f"Ante {a}: " + "   ".join(f"{s} {pct(skipped[a, s], reached[a, s])}" for s in SLOTS))

    print("\n## Tags taken, by ante band (count; share of the band's skips)")
    bands = {"1-2": (1, 2), "3-4": (3, 4), "5-6": (5, 6), "7-8": (7, 8)}
    for band, antes in bands.items():
        tags = Counter(s["tag"] for g in every for s in g["skips"] if s["ante"] in antes)
        n = sum(tags.values())
        print(f"Antes {band} ({n} skips): " + ", ".join(f"{t[4:]} {c} ({c / n:.0%})" for t, c in tags.most_common(6)))

    print("\n## Edition-tag skips (Polychrome, Holographic, Foil) in Antes 5-8")
    late = [(g, s) for g in every for s in g["skips"] if s["ante"] in LATE and s["tag"] in EDITION_TAGS]
    reached5 = [g for g in every if any(b["ante"] >= 5 for b in g["blinds"])]
    print(f"{len(late)} skips in {len(reached5)} games that reached Ante 5 "
          f"({len(late) / len(reached5):.2f} per such game); by tag: "
          + ", ".join(f"{t[4:]} {c}" for t, c in Counter(s["tag"] for _, s in late).most_common()))
    outcomes = [(s, o) for g in every for s, o in edition_tag_outcomes(g) if s["ante"] in LATE]
    n = len(outcomes)
    full = sum(o["board"]["full"] for _, o in outcomes)
    print(f"Board at the skip: mean {sum(o['board']['n'] for _, o in outcomes) / n:.2f} jokers, "
          f"full in {pct(full, n)}, mean {sum(o['board']['editioned'] for _, o in outcomes) / n:.2f} already "
          f"editioned; board may have changed before entry (Buffoon/Ethereal/Top-up skip between) in "
          f"{sum(o['board_may_change'] for _, o in outcomes)}")
    print("Jokers on the board at the skip: "
          + ", ".join(f"{k}: {c}" for k, c in sorted(Counter(o["board"]["n"] for _, o in outcomes).items())))
    print(f"What became of the tag (its own free joker of its edition within {CARRY + 1} shops):")
    groups = [("all", outcomes), ("board full", [x for x in outcomes if x[1]["board"]["full"]]),
              ("board not full", [x for x in outcomes if not x[1]["board"]["full"]])]
    groups += [(t[4:], [x for x in outcomes if x[0]["tag"] == t]) for t in EDITION_TAGS]
    for label, sub in groups:
        shops = Counter(o["shop"] for _, o in sub)
        print(f"  {label} ({len(sub)}): " + ", ".join(f"{k} {pct(c, len(sub))}" for k, c in shops.most_common()))
    taken = [o for _, o in outcomes if "kept_to_end" in o]
    print(f"Taken with the edition seen: in a later shop than the first {pct(sum(o['later_shop'] for o in taken), len(taken))}"
          f"; still on the board at game end {pct(sum(o['kept_to_end'] for o in taken), len(taken))}")

    a8 = [s for g in every for s in g["skips"] if s["ante"] == 8]
    dead = [s for s in a8 if (s["slot"] == "Big" and s["tag"] in SHOP_OR_MONEY_TAGS) or s["tag"] == "tag_investment"]
    print(f"\n## Ante 8 skips: {len(a8)}; tag cannot pay off before the game ends: {len(dead)} "
          f"(Big for a shop or money tag, no shop follows; Investment, paid after the last Boss)")

    print("\n## What a late skip forgoes in cash (beaten Small/Big blinds, Antes 5-8; shop not counted)")
    for slot in SLOTS:
        paid = [c for g in every for a, s, c in cash_outs(g) if a in LATE and s == slot]
        print(f"{slot}: median ${median(paid)} paid at cash-out over {len(paid)} blinds")

    print("\n## Win rate among games that reached Ante 5, by edition-tag skips in Antes 5-8 (descriptive only)")
    late_seeds = Counter((id(g)) for g, _ in late)
    for label, sub in (("none", [g for g in reached5 if id(g) not in late_seeds]),
                       ("one or more", [g for g in reached5 if id(g) in late_seeds])):
        print(f"{label}: {pct(sum(g['won'] for g in sub), len(sub))}")

    if census:
        offered_rate(every, census)


def census_tags(census_dir):
    """(seed, ante, slot) -> tag from the v3.0 replays; records carry no seed, so a game starts at each Ante 1
    Small choice, and the replays played the first deals of V3_DEV in order (seed offset 1100000)."""
    tags = {}
    for s in (1, 2, 3):
        game = -1
        for x in load(f"{census_dir}/choices_s{s}.json")["skips"]:
            st = x["states"]
            if x["ante"] == 1 and st.get("Small") == "Select" and st.get("Big") == "Upcoming":
                game += 1
            slot = next((k for k in ("Small", "Big", "Boss") if st.get(k) == "Select"), None)
            if slot in SLOTS:
                tags.setdefault((1100000 + game, x["ante"], slot), set()).add(x["tag"])
    return tags


def offered_rate(every, census_dir):
    tags = census_tags(census_dir)
    agree = sum(tags.get((g["seed"], s["ante"], s["slot"])) == {s["tag"]} for g in every for s in g["skips"]
                if (g["seed"], s["ante"], s["slot"]) in tags)
    checked = sum((g["seed"], s["ante"], s["slot"]) in tags for g in every for s in g["skips"])
    print(f"\n## Skip rate per offered tag, on the deals the v3.0 replays cover")
    print(f"Check: this file's skip tags match the replays' tag at the same deal, ante and slot in {pct(agree, checked)}")
    seeds = {k[0] for k in tags}
    off, sk, off_late, sk_late, missing = Counter(), Counter(), Counter(), Counter(), 0
    for g in (g for g in every if g["seed"] in seeds):
        choices = [(s["ante"], s["slot"], True) for s in g["skips"]]
        choices += [(b["ante"], b["slot"], False) for b in g["blinds"] if b["slot"] in SLOTS]
        for ante, slot, was_skip in choices:
            t = tags.get((g["seed"], ante, slot))
            if not t or len(t) != 1:
                missing += 1
                continue
            t = next(iter(t))
            off[t] += 1
            sk[t] += was_skip
            if ante in LATE:
                off_late[t] += 1
                sk_late[t] += was_skip
    print(f"{len(seeds)} deals; choices with no known tag (the replays never reached them): {missing}")
    for t, _ in sorted(off.items(), key=lambda kv: -sk[kv[0]] / kv[1]):
        print(f"{t[4:]:12s} all antes {pct(sk[t], off[t]):16s} Antes 5-8 {pct(sk_late[t], off_late[t])}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("results")
    ap.add_argument("--census")
    args = ap.parse_args()
    report(load(args.results), args.census)


if __name__ == "__main__":
    main()
