"""The 600 curve games at 5M (first 200 V3_DEV deals x 3 copies) of arm L, A2 and v3.1, recomputed from results.json.

Usage: curve_games.py OUT_DIR      (read-only on jobs/; writes OUT_DIR/curve_per_copy.csv, curve_bosses.csv,
                                    curve_paired.txt)
Ante 5 Boss beaten: the game has a blinds row with ante 5, a Boss slot and outcome "beaten" (checked against
summary.json ante_boss_beaten["5"]). Actions per game from the `mech` records. Boss losses: the blind on which a lost
game ended (the last blinds row of the game, outcome not "beaten").
"""
import csv
import json
import sys
from collections import Counter, defaultdict

import numpy as np

JOBS = "/Users/garfield007/personal_projects/balatro_rl/jobs"
CURVES = {"L": f"{JOBS}/v31t/run/eval/v3_1L_5M_dev200", "A2": f"{JOBS}/v3a2/run/eval/curves/v3_0_short_5013504_dev200",
          "v31": f"{JOBS}/v31/run/eval/curves/v3_1_5013504_dev200"}
ACTS = ["SkipBlind", "SellJoker", "BuyCard", "Reroll", "OpenBooster", "BuyAndUse", "UseConsumable", "RedeemVoucher",
        "SellConsumable", "Discard", "PlayHand"]


def wilson(k, n, z=1.96):
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def load(name):
    d = json.load(open(f"{CURVES[name]}/results.json"))
    s = json.load(open(f"{CURVES[name]}/summary.json"))
    out = {}
    for r in d["results"]:
        games = {}
        blinds = defaultdict(list)
        for b in r["blinds"]:
            blinds[b["seed"]].append(b)
        mech = {m["seed"]: m for m in r["mech"]}
        for row in r["rows"]:
            sd = row["seed"]
            bl = sorted(blinds[sd], key=lambda b: b["blind_no"])
            b5 = any(b["ante"] == 5 and b["slot"] == "Boss" and b["outcome"] == "beaten" for b in bl)
            last = bl[-1] if bl else None
            games[sd] = {"won": row["won"], "ante": row["ante"], "blinds": row["blinds"], "boss5": b5,
                         "acts": mech[sd]["actions"], "last": last, "bl": bl}
        out[r["agent"]] = games
    return out, s


def main(outdir):
    data, summ = {}, {}
    for n in CURVES:
        data[n], summ[n] = load(n)
    # per copy table
    with open(f"{outdir}/curve_per_copy.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["recipe", "copy", "games", "wins", "boss5_share", "summary_boss5", "mean_blinds", "mean_ante_end",
                    "games_0_skips", "games_0_sells"] + [f"{a}_per_game" for a in ACTS])
        for n, copies in data.items():
            pooled = []
            for c, g in copies.items():
                pooled += list(g.values())
                v = list(g.values())
                sb = summ[n]["copies"][c]["ante_boss_beaten"]["5"]
                w.writerow([n, c, len(v), sum(x["won"] for x in v), f"{np.mean([x['boss5'] for x in v]):.4f}", sb,
                            f"{np.mean([x['blinds'] for x in v]):.3f}", f"{np.mean([x['ante'] for x in v]):.3f}",
                            sum(x["acts"].get("SkipBlind", 0) == 0 for x in v),
                            sum(x["acts"].get("SellJoker", 0) == 0 for x in v)]
                           + [f"{np.mean([x['acts'].get(a, 0) for x in v]):.3f}" for a in ACTS])
            k = sum(x["boss5"] for x in pooled)
            lo, hi = wilson(k, len(pooled))
            print(f"{n:4} pooled: {len(pooled)} games, wins {sum(x['won'] for x in pooled)}, Ante 5 Boss {k}/{len(pooled)}"
                  f" = {k/len(pooled):.3f} (Wilson 95% {lo:.3f}-{hi:.3f}; summary.json {summ[n]['pooled']['ante_boss_beaten']['5']})")
    # paired by deal: per deal, the share of the 3 copies beating the Ante 5 Boss
    lines = []
    deals = sorted(next(iter(data["L"].values())).keys())
    per = {n: np.array([np.mean([g[d]["boss5"] for g in data[n].values()]) for d in deals]) for n in data}
    rng = np.random.default_rng(0)
    for ref in ("A2", "v31"):
        diff = per["L"] - per[ref]
        boots = [diff[rng.integers(0, len(diff), len(diff))].mean() for _ in range(5000)]
        lines.append(f"L - {ref}: Ante 5 Boss share difference {diff.mean():+.3f} (deal bootstrap 95% "
                     f"{np.percentile(boots, 2.5):+.3f} to {np.percentile(boots, 97.5):+.3f}; 200 deals, 3 copies each)")
    # copy-level spread and a 3-copy bootstrap of the pooled share against the 0.30 bar
    for n in data:
        shares = [np.mean([x["boss5"] for x in g.values()]) for g in data[n].values()]
        lines.append(f"{n}: copy shares {' / '.join(f'{s:.3f}' for s in shares)}, mean {np.mean(shares):.3f}, "
                     f"sd {np.std(shares, ddof=1):.3f}, se of mean {np.std(shares, ddof=1)/np.sqrt(3):.3f}")
    # deal-bootstrap of L's pooled share vs bar
    allL = np.array([[data["L"][c][d]["boss5"] for c in data["L"]] for d in deals], float)
    boots = [allL[rng.integers(0, 200, 200)].mean() for _ in range(5000)]
    lines.append(f"L pooled share, deal bootstrap 95%: {np.percentile(boots, 2.5):.3f} to {np.percentile(boots, 97.5):.3f};"
                 f" P(share < 0.30) {np.mean(np.array(boots) < 0.30):.3f}")
    open(f"{outdir}/curve_paired.txt", "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))
    # bosses: encounters, losses, loss rate, per recipe pooled
    rows = []
    for n, copies in data.items():
        enc, lost = Counter(), Counter()
        for g in copies.values():
            for x in g.values():
                for b in x["bl"]:
                    if b["boss"]:
                        enc[b["blind_key"]] += 1
                if not x["won"] and x["last"] is not None and x["last"]["outcome"] != "beaten" and x["last"]["boss"]:
                    lost[x["last"]["blind_key"]] += 1
        for k in enc:
            rows.append([n, k, enc[k], lost[k], f"{lost[k]/enc[k]:.3f}"])
    with open(f"{outdir}/curve_bosses.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["recipe", "boss", "encounters", "games_lost_there", "loss_rate"])
        w.writerows(sorted(rows))
    outcomes = Counter(b["outcome"] for g in data["L"].values() for x in g.values() for b in x["bl"])
    print("blind outcomes in L:", dict(outcomes))


if __name__ == "__main__":
    main(sys.argv[1])
