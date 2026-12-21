"""Close-out statistics for the v3-act-jm-sweep No-AO screen against all three finished 100M `tanh` panels.

usage: python3 closeout_stats.py OUT.json
The `tanh` reference pools 9 copies trained on three stacks: the FP32 baseline (v3_noao100m, 902c860f), Run A
(v3_noao100m_na_exact) and Run B (v3_noao100m_na_b1b2). Each activation (3 copies at d05902b1) is compared two ways:
- copy level: Welch t-test on the per-copy win rates (3 vs 9), which counts seed-to-seed spread;
- deal level: per deal, the activation copies' mean win minus the 9 tanh copies' mean win, a normal-approximation
  test over the 1,000 deals (copies held fixed, so it understates seed spread).
Both p-value families are Holm-adjusted over the four activations. Games are read with readout.py's loader."""
import json
import math
import sys
from pathlib import Path
from statistics import mean, stdev

sys.argv, _out = sys.argv[:1] + ["/dev/null"], sys.argv[1]   # readout.py reads argv at import; give it a dummy target
import importlib.util
_spec = importlib.util.spec_from_file_location("readout", Path(__file__).with_name("readout.py"))
readout = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(readout)   # also writes its own 100M readout to /dev/null

H = readout.H
TANH = {"fp32": (H / "v3noao100m/run/eval/v3_noao100m_100M_dev", "v3_noao100m"),
        "runA": (H / "v3noao100m_na_exact/run/eval/v3_noao100m_na_exact_100M_dev", "v3_noao100m_na_exact"),
        "runB": (H / "v3noao100m_na_b1b2/run/eval/v3_noao100m_na_b1b2_100M_dev", "v3_noao100m_na_b1b2")}
ACTS = ["silu", "softsign", "leaky_relu", "hardtanh"]


def student_t_sf(t: float, df: float) -> float:
    """Two-sided p for Student's t (regularised incomplete beta by continued fraction)."""
    x = df / (df + t * t)
    a, b = df / 2, 0.5

    def betacf(a, b, x):
        qab, qap, qam = a + b, a + 1, a - 1
        c, d = 1.0, 1 - qab * x / qap
        d = 1 / d
        h = d
        for m in range(1, 300):
            m2 = 2 * m
            aa = m * (b - m) * x / ((qam + m2) * (a + m2))
            d = 1 / (1 + aa * d)
            c = 1 + aa / c
            h *= d * c
            aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
            d = 1 / (1 + aa * d)
            c = 1 + aa / c
            h *= d * c
        return h

    lbeta = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
    front = math.exp(lbeta + a * math.log(x) + b * math.log(1 - x)) / a
    return min(1.0, front * betacf(a, b, x))


def holm(ps: dict[str, float]) -> dict[str, float]:
    order = sorted(ps, key=ps.get)
    adj, run = {}, 0.0
    for i, k in enumerate(order):
        run = max(run, min(1.0, (len(order) - i) * ps[k]))
        adj[k] = run
    return adj


tanh_games = {}
for n, (o, r) in TANH.items():
    for k, g in readout.load(o, r).items():
        tanh_games[f"{n}_s{k}"] = g
tanh_wr = {k: sum(w for w, _ in g.values()) / 1000 for k, g in tanh_games.items()}
seeds = sorted(next(iter(tanh_games.values())))
tanh_deal = {s: mean(g[s][0] for g in tanh_games.values()) for s in seeds}

res = {"tanh_copies": tanh_wr, "tanh_mean": mean(tanh_wr.values()), "tanh_sd": stdev(tanh_wr.values()), "arms": {}}
p_copy, p_deal = {}, {}
for a in ACTS:
    g = readout.load(*(readout.EVALS[f"noao_{a}"]))
    wr = [sum(w for w, _ in g[k].values()) / 1000 for k in sorted(g)]
    m1, m2, v1, v2 = mean(wr), res["tanh_mean"], stdev(wr) ** 2 / len(wr), res["tanh_sd"] ** 2 / len(tanh_wr)
    t = (m1 - m2) / math.sqrt(v1 + v2)
    df = (v1 + v2) ** 2 / (v1 ** 2 / (len(wr) - 1) + v2 ** 2 / (len(tanh_wr) - 1))
    p_copy[a] = student_t_sf(abs(t), df)
    d = [mean(g[k][s][0] for k in g) - tanh_deal[s] for s in seeds]
    se = stdev(d) / math.sqrt(len(d))
    p_deal[a] = math.erfc(abs(mean(d) / se) / math.sqrt(2))
    res["arms"][a] = {"copies": wr, "mean": m1, "diff_points": 100 * (m1 - m2), "welch_t": t, "welch_df": df,
                      "p_copy": p_copy[a], "deal_diff_points": 100 * mean(d),
                      "deal_95ci_points": [100 * (mean(d) - 1.96 * se), 100 * (mean(d) + 1.96 * se)], "p_deal": p_deal[a]}
for name, ps in (("p_copy_holm", holm(p_copy)), ("p_deal_holm", holm(p_deal))):
    for a, p in ps.items():
        res["arms"][a][name] = p
Path(_out).write_text(json.dumps(res, indent=1))
print(f"tanh 9 copies: {100 * res['tanh_mean']:.2f}% sd {100 * res['tanh_sd']:.2f}")
for a, r in res["arms"].items():
    print(f"{a:10s} {100 * r['mean']:.2f}% {r['diff_points']:+.2f} pts | copy p {r['p_copy']:.3f} Holm {r['p_copy_holm']:.3f}"
          f" | deal {r['deal_diff_points']:+.2f} [{r['deal_95ci_points'][0]:+.2f}, {r['deal_95ci_points'][1]:+.2f}]"
          f" p {r['p_deal']:.4f} Holm {r['p_deal_holm']:.4f}")
