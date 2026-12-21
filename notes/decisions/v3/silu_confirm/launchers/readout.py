"""Readout of the SiLU confirmation (prereg: notes/decisions/v3/silu_confirm/prereg.md, primary test frozen there).

usage: python3 readout.py OUT.json [JOB]
Reads the four V3_DEV panels (noao_tanh and noao_silu, copies s1-s3 and s4-s6) from each output's ckpt/*.jsonl[.gz]
`row` lines (seed, won, blinds). Primary: two-sided Welch t-test on the 6 vs 6 per-copy win rates, alpha 0.05.
Secondary: the deal-level difference (copies paired by seed index, mean over the 6 pairs per deal, 95% normal
interval over the 1,000 deals), blinds beaten, and each arm's copy sd. The screen's copies are not pooled in."""
import gzip
import json
import math
import re
import sys
from pathlib import Path
from statistics import mean, stdev

J = Path(sys.argv[2]) if len(sys.argv) > 2 else Path.home() / "personal_projects/balatro_rl/jobs/v3_silu_confirm"
ARMS = ("noao_tanh", "noao_silu")


def student_t_sf(t: float, df: float) -> float:
    """Two-sided Student t p-value (regularised incomplete beta, continued fraction)."""
    x, a, b = df / (df + t * t), df / 2, 0.5
    qab, qap, qam = a + b, a + 1, a - 1
    c, d = 1.0, 1 / (1 - qab * x / qap)
    h = d
    for m in range(1, 300):
        m2 = 2 * m
        for aa in (m * (b - m) * x / ((qam + m2) * (a + m2)), -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))):
            d = 1 / (1 + aa * d)
            c = 1 + aa / c
            h *= d * c
    front = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1 - x)) / a
    return min(1.0, front * h)


def load(arm: str) -> dict[int, dict[int, tuple[int, float]]]:
    games: dict[int, dict[int, tuple[int, float]]] = {}
    for out in sorted((J / "run/eval").glob(f"v3_silucf_{arm}_s*_100M_dev")):
        for f in sorted((out / "ckpt").iterdir()):
            m = re.match(rf"v3_silucf_{arm}_s(\d)_V3", f.name)
            if not m:
                continue
            with (gzip.open if f.suffix == ".gz" else open)(f, "rt") as fh:
                for line in fh:
                    r = json.loads(line).get("row")
                    if r is not None:
                        games.setdefault(int(m.group(1)), {})[r["seed"]] = (int(r["won"]), r["blinds"])
    assert sorted(games) == [1, 2, 3, 4, 5, 6], (arm, sorted(games))
    for k, g in games.items():
        assert len(g) == 1000, (arm, k, len(g))
    return games


def main() -> None:
    g = {a: load(a) for a in ARMS}
    wr = {a: [sum(w for w, _ in g[a][k].values()) / 1000 for k in range(1, 7)] for a in ARMS}
    bl = {a: [sum(b for _, b in g[a][k].values()) / 1000 for k in range(1, 7)] for a in ARMS}
    s, t = wr["noao_silu"], wr["noao_tanh"]
    v1, v2 = stdev(s) ** 2 / 6, stdev(t) ** 2 / 6
    tt = (mean(s) - mean(t)) / math.sqrt(v1 + v2)
    df = (v1 + v2) ** 2 / (v1 ** 2 / 5 + v2 ** 2 / 5)
    p = student_t_sf(abs(tt), df)
    seeds = sorted(g["noao_tanh"][1])
    d = [mean(g["noao_silu"][k][x][0] - g["noao_tanh"][k][x][0] for k in range(1, 7)) for x in seeds]
    se = stdev(d) / math.sqrt(len(d))
    bd = [mean(g["noao_silu"][k][x][1] - g["noao_tanh"][k][x][1] for k in range(1, 7)) for x in seeds]
    bse = stdev(bd) / math.sqrt(len(bd))
    collapsed = {a: [k + 1 for k, w in enumerate(wr[a]) if w < 0.16] for a in ARMS}
    diff = mean(s) - mean(t)
    if any(collapsed.values()):
        verdict = "CHECK: a copy under the 16% collapse line; owner decides"
    elif p < 0.05 and diff > 0:
        verdict = "SILU_CONFIRMED"
    elif p < 0.05 and diff < 0:
        verdict = "TANH_BETTER"
    else:
        verdict = "NOT_SEPARATED"
    res = {"win_rate_per_copy": wr, "blinds_per_copy": bl,
           "win_rate_mean": {a: mean(wr[a]) for a in ARMS}, "win_rate_sd": {a: stdev(wr[a]) for a in ARMS},
           "primary": {"diff_points": 100 * diff, "welch_t": tt, "welch_df": df, "p_two_sided": p},
           "deal_level": {"diff_points": 100 * mean(d), "ci95_points": [100 * (mean(d) - 1.96 * se), 100 * (mean(d) + 1.96 * se)]},
           "blinds_diff": {"mean": mean(bd), "ci95": [mean(bd) - 1.96 * bse, mean(bd) + 1.96 * bse]},
           "collapsed_copies": collapsed, "verdict": verdict}
    Path(sys.argv[1]).write_text(json.dumps(res, indent=1))
    print(json.dumps({k: res[k] for k in ("win_rate_mean", "primary", "deal_level", "verdict")}))
    print(f"verdict {verdict}")


if __name__ == "__main__":
    main()
