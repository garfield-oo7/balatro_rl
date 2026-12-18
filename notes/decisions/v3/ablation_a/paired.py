"""Paired comparison of Ablation A (v3.0-myopic) with v3.0 on V3_DEV, deal by deal and copy twin by copy twin.

    cd jobs/v3a/run && .venvs/py-v3/bin/python <this file> ../../v3/run/eval/v3_0_30M_dev eval/v3_0_myopic_30M_dev

Copy sK of each recipe trained on the same deal stream (same --seed), so twin pairs are (v3_0_sK, v3_0_myopic_sK).
Per twin and pooled: wins of each, discordant deals (won by one twin only) and an exact two-sided McNemar (sign) test;
the highest Ante whose Boss was beaten (a progress measure that skipping cannot distort, unlike blinds beaten); skips.
Added after the council (14 Dec): per copy, the Hieroglyph and Petroglyph redemptions, games over 24 blinds, A's win
rate with and without Hieroglyph, distinct blinds beaten (each ante and slot once; the row's `blinds` counts a replayed
blind again), and, pooled over v3.0's games that beat the Ante 3 Boss, win rates by skips in Antes 1-3 (a skipped blind
has no `blinds` stream row, so skips = 9 - blinds played in Antes 1-3) next to the A twin's. Third argument (optional):
the curves folder; prints each point's Boss-beaten shares and skips per game from its summary.json.
"""
import json
import math
import statistics
import sys
from pathlib import Path

sys.path.insert(0, "scripts")
from v3_eval import game_records  # noqa: E402

ARM = "V3AO1"                                           # A and v3.0 were evaluated with AO1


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


def raw(d):
    data = json.loads((Path(d) / "results.json").read_text())
    return {r["agent"]: r for r in data["results"] if r["arm"] == ARM}


def extra(r):
    """Per copy: voucher replays, games over 24 blinds, distinct blinds, per-seed Hieroglyph flag and early skips."""
    hiero = {e.get("seed") for e in r.get("events", []) if "v_hieroglyph" in json.dumps(e)}
    petro = sum("v_petroglyph" in json.dumps(e) for e in r.get("events", []))
    beaten, early = {}, {}
    for b in r["blinds"]:
        if b.get("outcome") == "beaten":
            beaten.setdefault(b["seed"], set()).add((int(b["ante"]), b["slot"]))
        if int(b["ante"]) <= 3:
            early[b["seed"]] = early.get(b["seed"], 0) + 1
    rows = r["rows"]
    return {"hieroglyph_games": len(hiero), "petroglyph_redemptions": petro,
            "games_over_24_blinds": sum(int(x["blinds"]) > 24 for x in rows),
            "mean_blinds_reported": round(statistics.fmean(int(x["blinds"]) for x in rows), 3),
            "mean_blinds_distinct": round(statistics.fmean(len(beaten.get(x["seed"], ())) for x in rows), 3),
            "_hiero": hiero, "_early_skips": {x["seed"]: 9 - early.get(x["seed"], 0) for x in rows}}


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

rb, ra = raw(sys.argv[1]), raw(sys.argv[2])
split = {k: [0, 0, 0] for k in range(4)}
for K in (1, 2, 3):
    eb, ea = extra(rb[f"v3_0_s{K}"]), extra(ra[f"v3_0_myopic_s{K}"])
    y, x = abl[f"v3_0_myopic_s{K}"], base[f"v3_0_s{K}"]
    h = ea["_hiero"]
    won = lambda g, ss: [int(g[s]["row"]["won"]) for s in ss]  # noqa: E731
    with_h, without = [s for s in y if s in h], [s for s in y if s not in h]
    out[f"s{K}"]["v3_0_extra"] = {k: v for k, v in eb.items() if not k.startswith("_")}
    out[f"s{K}"]["myopic_extra"] = {**{k: v for k, v in ea.items() if not k.startswith("_")},
                                    "win_rate_with_hieroglyph": round(statistics.fmean(won(y, with_h)), 4),
                                    "win_rate_without_hieroglyph": round(statistics.fmean(won(y, without)), 4)}
    for s in x:
        if 3 in x[s]["bosses"]:
            k = min(eb["_early_skips"][s], 3)
            split[k][0] += 1
            split[k][1] += int(x[s]["row"]["won"])
            split[k][2] += int(y[s]["row"]["won"])
out["v3_0_ante3_survivors_by_early_skips"] = {
    f"{k}{'+' if k == 3 else ''}": {"games": n, "v3_0_win_rate": round(w / n, 4), "myopic_twin_win_rate": round(t / n, 4)}
    for k, (n, w, t) in split.items()}
if len(sys.argv) > 3:
    curves = {}
    for d in sorted(Path(sys.argv[3]).glob("*_dev200")):
        p = json.loads((d / "summary.json").read_text())["pooled"]
        curves[d.name] = {"win_rate": p["win_rate"], "ante_boss_beaten": p["ante_boss_beaten"],
                          "skips_per_game": p["mechanics_per_game"].get("SkipBlind")}
    out["curves_pooled"] = curves
print(json.dumps(out, indent=1))
