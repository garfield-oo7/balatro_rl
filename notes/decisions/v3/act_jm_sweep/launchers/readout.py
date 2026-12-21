"""Deal-paired V3_DEV readout for the v3-act-jm-sweep (prereg: notes/decisions/v3/act_jm_sweep/prereg.md).
Pairing and interval code copied from notes/decisions/v3/noao100m_metal_na/launchers/readout.py.
usage: python3 readout.py OUT.json [30M|60M|100M]
Games come from each eval output's ckpt/*.jsonl[.gz] `row` lines (seed, won, blinds); copies pair s1-s1, s2-s2, s3-s3.
References: Run B (v3_noao100m_na_b1b2, tanh, 21.73%) and the pre-fix v3_jm100m (17.00%). Every batch whose eval output
exists is compared with its references; a batch with fewer than 3 scored copies is summarised but not compared."""
import gzip, json, math, re, sys
from pathlib import Path
from statistics import mean, stdev
H = Path("/Users/garfield007/personal_projects/balatro_rl/jobs")
S = H / "v3_act_jm_sweep/run/eval"
M = sys.argv[2] if len(sys.argv) > 2 else "100M"
ACTS = ["tanh", "softsign", "leaky_relu", "hardtanh", "silu"]
EVALS = {"runB": (H / f"v3noao100m_na_b1b2/run/eval/v3_noao100m_na_b1b2_{M}_dev", "v3_noao100m_na_b1b2"),
         "jm_prefix": (H / f"v3jm100m/run/eval/v3_jm100m_{M}_dev", "v3_jm100m")}
for a in ACTS:
    for fam in ("noao", "jm"):
        if fam == "noao" and a == "tanh":
            continue
        EVALS[f"{fam}_{a}"] = (S / f"v3_actjm_{fam}_{a}_{M}_dev", f"v3_actjm_{fam}_{a}")
PAIRS = [(f"noao_{a}", "runB") for a in ACTS[1:]] + [("jm_tanh", "runB"), ("jm_tanh", "jm_prefix")] \
    + [(f"jm_{a}", "jm_tanh") for a in ACTS[1:]] + [(f"jm_{a}", f"noao_{a}") for a in ACTS[1:]]
ADVANCE = {f"noao_{a}": "runB" for a in ACTS[1:]} | {"jm_tanh": "runB"} | {f"jm_{a}": "jm_tanh" for a in ACTS[1:]}

def collapse_line(name):
    return 0.12 if name.startswith("jm") else 0.16

def load(out, run):
    games = {}
    for f in sorted((out / "ckpt").iterdir()):
        m = re.match(rf"{re.escape(run)}_s([123])_V3", f.name)
        if not m:
            continue
        op = gzip.open if f.suffix == ".gz" else open
        with op(f, "rt") as fh:
            for line in fh:
                r = json.loads(line).get("row")
                if r is not None:
                    games.setdefault(int(m.group(1)), {})[r["seed"]] = (int(r["won"]), r["blinds"])
    for k in games:
        assert len(games[k]) == 1000, (run, k, len(games[k]))
    return games

def binom_two_sided(a, n):
    if n == 0:
        return 1.0
    k = min(a, n - a)
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n)

def arm_summary(name, g):
    ks = sorted(g)
    wr = [sum(w for w, _ in g[k].values()) / 1000 for k in ks]
    bl = [sum(b for _, b in g[k].values()) / 1000 for k in ks]
    sd = (lambda v: stdev(v) if len(v) > 1 else None)
    return {"copies": ks, "win_rate_per_copy": wr, "win_rate_mean": mean(wr), "win_rate_sd": sd(wr),
            "blinds_per_copy": bl, "blinds_mean": mean(bl), "blinds_sd": sd(bl),
            "wins_pooled": sum(sum(w for w, _ in g[k].values()) for k in ks), "games": 1000 * len(ks),
            "collapsed_copies": [k for k, w in zip(ks, wr) if w < collapse_line(name)]}

def compare(x, y):
    seeds = sorted(x[1])
    per_deal = [mean(x[k][s][0] - y[k][s][0] for k in (1, 2, 3)) for s in seeds]
    d = mean(per_deal); se = stdev(per_deal) / math.sqrt(len(per_deal))
    only_x = sum(1 for k in (1, 2, 3) for s in seeds if x[k][s][0] > y[k][s][0])
    only_y = sum(1 for k in (1, 2, 3) for s in seeds if x[k][s][0] < y[k][s][0])
    bd = [mean(x[k][s][1] - y[k][s][1] for k in (1, 2, 3)) for s in seeds]
    bse = stdev(bd) / math.sqrt(len(bd))
    return {"win_rate_diff": d, "diff_95ci_deal_clustered": [d - 1.96 * se, d + 1.96 * se], "only": [only_x, only_y],
            "sign_test_p": binom_two_sided(only_x, only_x + only_y),
            "blinds_diff": mean(bd), "blinds_diff_95ci": [mean(bd) - 1.96 * bse, mean(bd) + 1.96 * bse]}

games = {n: load(o, r) for n, (o, r) in EVALS.items() if (o / "ckpt").is_dir()}
out = {"milestone": M, "arms": {n: arm_summary(n, g) for n, g in games.items()}, "comparisons": {}, "verdicts": {}}
full = {n for n, g in games.items() if sorted(g) == [1, 2, 3]}
for a, b in PAIRS:
    if a in full and b in full:
        out["comparisons"][f"{a}_vs_{b}"] = compare(games[a], games[b])
for a, ref in ADVANCE.items():
    c = out["comparisons"].get(f"{a}_vs_{ref}")
    if c is None:
        continue
    lo, hi = c["diff_95ci_deal_clustered"]
    if out["arms"][a]["collapsed_copies"]:
        v = "COLLAPSE"
    elif hi < 0:
        v = "WORSE"
    elif c["win_rate_diff"] >= -0.01:
        v = "ADVANCE"
    else:
        v = "NOT_ADVANCED"
    out["verdicts"][a] = {"reference": ref, "verdict": v, "diff_points": 100 * c["win_rate_diff"]}
json.dump(out, open(sys.argv[1], "w"), indent=1)
print(json.dumps({"arms": {n: [a["wins_pooled"], round(100 * a["win_rate_mean"], 2), a["win_rate_per_copy"]]
                           for n, a in out["arms"].items()}, "verdicts": out["verdicts"]}, indent=1))
