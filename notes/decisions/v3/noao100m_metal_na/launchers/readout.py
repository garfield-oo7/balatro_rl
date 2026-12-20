"""Deal-paired V3_DEV readout for the NA validation (prereg: notes/decisions/v3/noao100m_metal_na/prereg.md).
usage: python3 readout.py OUT.json [30M|60M|100M]   (compares every pair among baseline, A, B whose eval output exists)
Games are read from each eval output's ckpt/*.jsonl[.gz] `row` lines (seed, won, blinds); copies pair s1-s1, s2-s2, s3-s3."""
import gzip, json, math, re, sys
from pathlib import Path
from statistics import mean, stdev
H = Path("/Users/garfield007/personal_projects/balatro_rl/jobs")
M = sys.argv[2] if len(sys.argv) > 2 else "100M"   # milestone: 30M, 60M or 100M
EVALS = {"base": (H / f"v3noao100m/run/eval/v3_noao100m_{M}_dev", "v3_noao100m"),
         "A": (H / f"v3noao100m_na_exact/run/eval/v3_noao100m_na_exact_{M}_dev", "v3_noao100m_na_exact"),
         "B": (H / f"v3noao100m_na_b1b2/run/eval/v3_noao100m_na_b1b2_{M}_dev", "v3_noao100m_na_b1b2")}
COLLAPSE = 0.16; MARGIN = -0.03

def load(out, run):
    games = {k: {} for k in (1, 2, 3)}
    for f in sorted((out / "ckpt").iterdir()):
        m = re.match(rf"{re.escape(run)}_s([123])_V3", f.name)
        if not m:
            continue
        op = gzip.open if f.suffix == ".gz" else open
        with op(f, "rt") as fh:
            for line in fh:
                r = json.loads(line).get("row")
                if r is not None:
                    games[int(m.group(1))][r["seed"]] = (int(r["won"]), r["blinds"])
    for k in games:
        assert len(games[k]) == 1000, (run, k, len(games[k]))
    return games

def binom_two_sided(a, n):
    if n == 0:
        return 1.0
    k = min(a, n - a)
    p = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * p)

def arm_summary(g):
    wr = [sum(w for w, _ in g[k].values()) / 1000 for k in (1, 2, 3)]
    bl = [sum(b for _, b in g[k].values()) / 1000 for k in (1, 2, 3)]
    return {"win_rate_per_copy": wr, "win_rate_mean": mean(wr), "win_rate_sd": stdev(wr),
            "blinds_per_copy": bl, "blinds_mean": mean(bl), "blinds_sd": stdev(bl),
            "wins_pooled": sum(sum(w for w, _ in g[k].values()) for k in (1, 2, 3)),
            "collapsed_copies": [k for k, w in zip((1, 2, 3), wr) if w < COLLAPSE]}

def compare(x, y, sx, sy):
    seeds = sorted(x[1])
    per_deal = [mean(x[k][s][0] - y[k][s][0] for k in (1, 2, 3)) for s in seeds]
    d = mean(per_deal); se = stdev(per_deal) / math.sqrt(len(per_deal))
    only_x = sum(1 for k in (1, 2, 3) for s in seeds if x[k][s][0] > y[k][s][0])
    only_y = sum(1 for k in (1, 2, 3) for s in seeds if x[k][s][0] < y[k][s][0])
    bd = [mean(x[k][s][1] - y[k][s][1] for k in (1, 2, 3)) for s in seeds]
    bse = stdev(bd) / math.sqrt(len(bd))
    lo, hi = d - 1.96 * se, d + 1.96 * se
    collapsed = sx["collapsed_copies"]
    if lo > MARGIN and not collapsed:
        verdict = "PARITY"
    elif hi < 0 and lo < MARGIN:
        verdict = "WORSE"
    else:
        verdict = "INCONCLUSIVE"
    return {"win_rate_diff": d, "diff_95ci_deal_clustered": [lo, hi], "only": [only_x, only_y],
            "sign_test_p": binom_two_sided(only_x, only_x + only_y),
            "blinds_diff": mean(bd), "blinds_diff_95ci": [mean(bd) - 1.96 * bse, mean(bd) + 1.96 * bse],
            "copy_mean_diff_points": 100 * (sx["win_rate_mean"] - sy["win_rate_mean"]),
            "verdict": verdict}

games = {n: load(o, r) for n, (o, r) in EVALS.items() if (o / "ckpt").is_dir()}
out = {"arms": {n: arm_summary(g) for n, g in games.items()}, "comparisons": {}}
for a, b in (("A", "base"), ("B", "base"), ("B", "A")):
    if a in games and b in games:
        out["comparisons"][f"{a}_vs_{b}"] = compare(games[a], games[b], out["arms"][a], out["arms"][b])
json.dump(out, open(sys.argv[1], "w"), indent=1)
print(json.dumps(out, indent=1))
