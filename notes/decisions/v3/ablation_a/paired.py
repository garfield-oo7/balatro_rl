"""Paired comparison of Ablation A (v3.0-myopic) with v3.0 on V3_DEV, deal by deal and copy twin by copy twin.

    cd jobs/v3a/run && .venvs/py-v3/bin/python <this file> ../../v3/run/eval/v3_0_30M_dev eval/v3_0_myopic_30M_dev

Copy sK of each recipe trained on the same deal stream (same --seed), so twin pairs are (v3_0_sK, v3_0_myopic_sK).
Per twin and pooled: wins of each, discordant deals (won by one twin only) and an exact two-sided McNemar (sign) test;
the highest Ante whose Boss was beaten (a progress measure that skipping cannot distort, unlike blinds beaten); skips.
"""
import json
import math
import statistics
import sys
from pathlib import Path

sys.path.insert(0, "scripts")
from v3_eval import ARM, game_records  # noqa: E402


def load(d):
    data = json.loads((Path(d) / "results.json").read_text())
    return {r["agent"]: game_records(r) for r in data["results"] if r["arm"] == ARM}


def sign_p(b, c):
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n)


def top(g):
    return max(g["bosses"], default=0)


def skips(g):
    return (g["mech"] or {}).get("actions", {}).get("SkipBlind", 0)


base, abl = load(sys.argv[1]), load(sys.argv[2])
out, B, C = {}, 0, 0
for K in (1, 2, 3):
    x, y = base[f"v3_0_s{K}"], abl[f"v3_0_myopic_s{K}"]
    assert sorted(x) == sorted(y), "twins played different deals"
    b = sum(int(y[s]["row"]["won"]) and not int(x[s]["row"]["won"]) for s in x)
    c = sum(int(x[s]["row"]["won"]) and not int(y[s]["row"]["won"]) for s in x)
    B, C = B + b, C + c
    d = [top(y[s]) - top(x[s]) for s in x]
    out[f"s{K}"] = {"deals": len(x), "wins_v3_0": sum(int(x[s]["row"]["won"]) for s in x),
                    "wins_myopic": sum(int(y[s]["row"]["won"]) for s in x), "myopic_only": b, "v3_0_only": c,
                    "sign_test_p": float(f"{sign_p(b, c):.3g}"),
                    "mean_top_boss_ante": [round(statistics.fmean(top(x[s]) for s in x), 3),
                                           round(statistics.fmean(top(y[s]) for s in x), 3)],
                    "top_boss_ante_diff_mean": round(statistics.fmean(d), 3),
                    "top_boss_ante_diff_se": round(statistics.stdev(d) / math.sqrt(len(d)), 3),
                    "skips_per_game": [round(statistics.fmean(skips(x[s]) for s in x), 3),
                                       round(statistics.fmean(skips(y[s]) for s in x), 3)]}
out["pooled"] = {"myopic_only": B, "v3_0_only": C, "sign_test_p": sign_p(B, C)}
print(json.dumps(out, indent=1))
