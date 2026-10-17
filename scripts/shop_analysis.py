"""Read shop_log.py's output: which shop behaviour goes with runs that get far (entry 23).

Longer runs visit more shops, so totals over a whole run favour long runs by construction. This
compares behaviour in a fixed window instead: the shops of Ante 1 and Ante 2 (the first six
visits at most), against how far the run got afterwards. It also lists what the strongest runs
hold when they die, by joker type (from each joker's config in jackdaw's prototypes: xmult,
mult, chips, money, other).

Usage:
    .balatro/bin/python scripts/shop_analysis.py data/jackdaw_ca0c061/shop/run07_s1 data/jackdaw_ca0c061/shop/run07_s2 ...
"""
from __future__ import annotations

import csv
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np


def joker_type(key: str) -> str:
    from jackdaw.engine.data.prototypes import JOKERS
    proto = JOKERS.get(key)
    if proto is None:
        return "?"
    flat = str(proto.config).lower()
    for t, words in (("xmult", ("xmult", "x_mult")), ("mult", ("'mult'", "s_mult", "t_mult")), ("chips", ("chips", "t_chips")),
                     ("money", ("dollars", "money", "interest"))):
        if any(w in flat for w in words):
            return t
    return "other"


def group(blinds: int) -> str:
    return "1-2 (Ante 1)" if blinds < 3 else "3-5 (Ante 2)" if blinds < 6 else "6-10 (Ante 3-4)" if blinds < 11 else "11+ (Ante 4+)"


def main(dirs: list[str]) -> None:
    runs, events = [], defaultdict(list)
    for d in dirs:
        tag = Path(d).name
        for r in csv.DictReader(open(Path(d) / "runs.csv")):
            r["id"] = (tag, r["seed"])
            runs.append(r)
        for e in csv.DictReader(open(Path(d) / "events.csv")):
            events[(tag, e["seed"])].append(e)
    early = {}
    for r in runs:
        ev = [e for e in events[r["id"]] if int(e["ante"] or 0) <= 2]
        c = Counter((e["action"], e["set"]) for e in ev)
        dollars = [int(x) for x in r["dollars_at_shops"].split()[:6]]
        early[r["id"]] = {
            "jokers bought": c[("BuyCard", "Joker")] + c[("PickPackCard", "Joker")],
            "jokers sold": c[("SellJoker", "Joker")],
            "tarot/planet/spectral bought": sum(v for (a, s), v in c.items() if a == "BuyCard" and s in ("Tarot", "Planet", "Spectral")),
            "packs opened": c[("OpenBooster", "Booster")],
            "rerolls": sum(v for (a, _), v in c.items() if a == "Reroll"),
            "consumables used": sum(v for (a, _), v in c.items() if a == "UseConsumable"),
            "vouchers": sum(v for (a, _), v in c.items() if a == "RedeemVoucher"),
            "dollars at shop entry": float(np.mean(dollars)) if dollars else 0.0,
        }
    # condition on reaching the end of Ante 2's shops: runs with >= 6 blinds vs runs that died in Ante 3 or 4 vs went further
    print(f"{len(runs)} runs from {', '.join(Path(d).name for d in dirs)}")
    print("\nAnte 1-2 shop behaviour by how far the run got (mean per run):")
    groups = defaultdict(list)
    for r in runs:
        groups[group(int(r["blinds"]))].append(r["id"])
    order = ["1-2 (Ante 1)", "3-5 (Ante 2)", "6-10 (Ante 3-4)", "11+ (Ante 4+)"]
    keys = list(next(iter(early.values())))
    print(f"{'':32s}" + "".join(f"{g:>18s}" for g in order))
    print(f"{'runs':32s}" + "".join(f"{len(groups[g]):>18d}" for g in order))
    for k in keys:
        print(f"{k:32s}" + "".join(f"{np.mean([early[i][k] for i in groups[g]]):>18.2f}" if groups[g] else f"{'-':>18s}" for g in order))
    # among runs that cleared Ante 2 (>= 6 blinds): does early shop behaviour predict going further?
    deep = [r for r in runs if int(r["blinds"]) >= 6]
    if deep:
        b = np.array([int(r["blinds"]) for r in deep])
        print(f"\nAmong {len(deep)} runs that cleared Ante 2: correlation of Ante 1-2 behaviour with final blinds")
        for k in keys:
            x = np.array([early[r["id"]][k] for r in deep])
            rho = np.corrcoef(x, b)[0, 1] if x.std() > 0 else float("nan")
            print(f"  {k:32s} r = {rho:+.2f}")
    # jokers held at death, by type, per group
    print("\nJokers held at the end of the run, by type (mean per run):")
    print(f"{'':12s}" + "".join(f"{t:>9s}" for t in ("count", "xmult", "mult", "chips", "money", "other")))
    for g in order:
        ids = set(groups[g])
        held = [r["jokers_at_end"].split() for r in runs if r["id"] in ids]
        if not held:
            continue
        types = [Counter(joker_type(k) for k in h) for h in held]
        print(f"{g:12s}" + f"{np.mean([len(h) for h in held]):>9.2f}" + "".join(f"{np.mean([t[x] for t in types]):>9.2f}" for x in ("xmult", "mult", "chips", "money", "other")))
    # jokers bought in Ante 1-2: final blinds of runs that bought each (most common)
    bought = defaultdict(list)
    for r in runs:
        for key in {e["key"] for e in events[r["id"]] if int(e["ante"] or 0) <= 2 and e["action"] in ("BuyCard", "PickPackCard") and e["set"] == "Joker"}:
            bought[key].append(int(r["blinds"]))
    allb = np.mean([int(r["blinds"]) for r in runs])
    print(f"\nJokers bought in Ante 1-2 (>= 25 runs): mean final blinds of the runs that bought one (all runs: {allb:.2f})")
    for key, bl in sorted(bought.items(), key=lambda kv: -np.mean(kv[1])):
        if len(bl) >= 25:
            print(f"  {key:22s} {joker_type(key):6s} runs {len(bl):4d}  mean blinds {np.mean(bl):5.2f}")
    # how money is spent
    spent = Counter()
    for r in runs:
        for e in events[r["id"]]:
            if e["action"] in ("BuyCard", "OpenBooster", "RedeemVoucher") and e["cost"]:
                spent[(e["action"], e["set"])] += int(float(e["cost"]))
            if e["action"] == "Reroll":
                spent[("Reroll", "")] += 5          # base reroll cost; increases within a shop, so this is a lower bound
    tot = sum(spent.values())
    print("\nWhere the money goes (all antes; rerolls counted at $5, a lower bound):")
    for (a, s), v in spent.most_common(10):
        print(f"  {a + ' ' + s:28s} ${v:7d}  {100 * v / tot:4.1f}%")
    ends = Counter(int(r["ante"]) for r in runs)
    print("\nAnte reached:", dict(sorted(ends.items())))


if __name__ == "__main__":
    main(sys.argv[1:])
