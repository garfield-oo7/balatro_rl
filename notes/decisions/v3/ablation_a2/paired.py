"""Paired readout of Ablation A2 (v3.0-short) against v3.0 and Ablation A (v3.0-myopic) on V3_DEV.

    cd jobs/v3a2/run && .venvs/py-v3a2/bin/python <this file> > readout.json

Copy sK of every recipe trained on the same deal stream (same --seed), so twins are v3_0_sK, v3_0_myopic_sK and
v3_0_short_sK, and all played the same 1,000 V3_DEV deals. All three are re-summarised here with this checkout's
`v3_eval.readout` (the step-2 council checked it reproduces every earlier v3.0 and A number).

Per twin pair and pooled: wins, discordant deals and an exact two-sided sign (McNemar) test; the pooled win-rate
difference with a deal-clustered 95% bootstrap interval (resample the 1,000 deals, all copies of a deal together);
(A2 - v3.0) / (A - v3.0). Per copy: the hypothesis's secondary readouts. Curves: pooled win rate at each 200-deal
point for the three recipes. `load` and `compare` take the arm per recipe, so the No-AO baseline's readout
(noao_baseline/paired_noao.py: arm V3 against A2's V3AO1) reuses them; run as a script, this file prints A2's readout.
"""
import json
import math
import random
import statistics
import sys
from pathlib import Path

sys.path.insert(0, "scripts")
from v3_eval import game_records, readout  # noqa: E402

ARM = "V3AO1"                                           # A2, A and v3.0 were evaluated with AO1

JOBS = Path.cwd().resolve().parent.parent
RECIPES = {  # name: (results folder, copy prefix, curves folder, curve prefix)
    "v3.0": (JOBS / "v3/run/eval/v3_0_30M_dev", "v3_0_s", JOBS / "v3a/run/eval/curves", "v3_0_"),
    "A": (JOBS / "v3a/run/eval/v3_0_myopic_30M_dev", "v3_0_myopic_s", JOBS / "v3a/run/eval/curves", "v3_0_myopic_"),
    "A2": (Path("eval/v3_0_short_30M_dev"), "v3_0_short_s", Path("eval/curves"), "v3_0_short_"),
}


def load(d, prefix, arm=ARM):
    data = json.loads((Path(d) / "results.json").read_text())
    recs = {r["agent"]: game_records(r) for r in data["results"] if r["arm"] == arm}
    return {K: recs[f"{prefix}{K}"] for K in (1, 2, 3)}


def sign_p(b, c):
    n = b + c
    k = min(b, c)
    return 1.0 if n == 0 else min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n)


def won(g):
    return int(g["row"]["won"])


def top(g):
    return max(g["bosses"], default=0)


def compare(x, y):
    """x, y: {K: {deal: game}}; y is the treatment. 'only' is [x only, y only]."""
    out, B, C = {}, 0, 0
    for K in (1, 2, 3):
        assert sorted(x[K]) == sorted(y[K]), "twins played different deals"
        b = sum(won(y[K][s]) and not won(x[K][s]) for s in x[K])
        c = sum(won(x[K][s]) and not won(y[K][s]) for s in x[K])
        B, C = B + b, C + c
        out[f"s{K}"] = {"wins": [sum(map(won, x[K].values())), sum(map(won, y[K].values()))],
                        "only": [c, b], "sign_test_p": float(f"{sign_p(b, c):.3g}")}
    deals = sorted(x[1])
    diff = {s: sum(won(y[K][s]) - won(x[K][s]) for K in (1, 2, 3)) for s in deals}
    n = 3 * len(deals)
    rng = random.Random(20261215)
    boot = sorted(sum(diff[rng.choice(deals)] for _ in deals) / n for _ in range(4000))
    out["pooled"] = {"only": [C, B], "sign_test_p": float(f"{sign_p(B, C):.3g}"),
                     "win_rate_diff": round(sum(diff.values()) / n, 4),
                     "diff_95ci_deal_clustered": [round(boot[100], 4), round(boot[3899], 4)]}
    return out


def voucher_games(g, key):
    if not all("vouchers" in (x["mech"] or {}) for x in g):
        return None
    return sum(key in x["mech"]["vouchers"] for x in g)


def secondary(games):
    g = list(games.values())
    r = readout(g)
    mpg = r["mechanics_per_game"]

    def keys(p):
        return {k.split("/", 1)[1]: round(v, 4) for k, v in sorted(mpg.items(), key=lambda kv: -kv[1])
                if k.startswith(p + "/")}
    return {"wins": r["wins"], "win_rate": r["win_rate"], "mean_blinds": round(r["mean_blinds"], 3),
            "mean_blinds_distinct": round(r["mean_blinds_distinct"], 3),
            "mean_top_boss_ante": round(statistics.fmean(map(top, g)), 3),
            "ante_boss_beaten": {a: round(v, 4) for a, v in r["ante_boss_beaten"].items()},
            "skips_per_game": round(mpg.get("SkipBlind", 0), 3),
            "skip_tags_per_game": dict(list(keys("SkipBlind").items())[:8]),
            "vouchers_per_game": dict(list(keys("RedeemVoucher").items())[:8]),
            # v3.0's and A's saved games predate the voucher field: None there (A's counts: ablation_a/paired.json)
            "hieroglyph_games": voucher_games(g, "v_hieroglyph"), "petroglyph_games": voucher_games(g, "v_petroglyph"),
            "win_rate_by_skips": r["win_rate_by_skips"], "dead_ends": r["dead_ends"],
            "truncations": r["truncations"], "forced_exits": r["forced_exits"]}


def main():
    data = {name: load(d, p) for name, (d, p, _, _) in RECIPES.items()}
    out = {"A2_vs_v3.0": compare(data["v3.0"], data["A2"]), "A2_vs_A": compare(data["A"], data["A2"])}
    w = {n: {K: sum(map(won, data[n][K].values())) for K in (1, 2, 3)} for n in data}
    out["share_of_A_gain"] = {f"s{K}": round((w["A2"][K] - w["v3.0"][K]) / (w["A"][K] - w["v3.0"][K]), 3)
                              for K in (1, 2, 3) if w["A"][K] != w["v3.0"][K]}
    tot = {n: sum(w[n].values()) for n in w}
    out["share_of_A_gain"]["pooled"] = round((tot["A2"] - tot["v3.0"]) / (tot["A"] - tot["v3.0"]), 3)
    out["secondary"] = {n: {**{f"s{K}": secondary(data[n][K]) for K in (1, 2, 3)},
                            "pooled": secondary({(K, s): g for K in (1, 2, 3) for s, g in data[n][K].items()})}
                        for n in data}
    curves = {}
    for n, (_, _, cdir, cp) in RECIPES.items():
        for d in sorted(Path(cdir).glob(f"{cp}*_dev200")):
            step = d.name[len(cp):-len("_dev200")]
            if not (step.isdigit() or step == "final"):
                continue
            p = json.loads((d / "summary.json").read_text())["pooled"]
            curves.setdefault(n, {})[step] = {"wins": p["wins"], "games": p["games"],
                                              "win_rate": round(p["win_rate"], 4),
                                              "skips_per_game": round(p["mechanics_per_game"].get("SkipBlind", 0), 3)}
    out["curves_pooled_dev200"] = curves
    print(json.dumps(out, indent=1, default=str))


if __name__ == "__main__":
    main()
