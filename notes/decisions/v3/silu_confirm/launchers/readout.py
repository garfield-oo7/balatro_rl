"""Readout of the SiLU confirmation (prereg: notes/decisions/v3/silu_confirm/prereg.md, primary test frozen there).

usage: python3 readout.py OUT.json [JOB]
Reads the four V3_DEV panels (noao_tanh and noao_silu, the training seeds of JOB/batches.tsv: 7-9 and 10-12) from
each output's merged results.json[.gz], through v3_eval.game_records: the file panel_valid validated, never the
ckpt/ part files (a restarted evaluation can leave stale parts there). A panel counts only with the `.VALID` marker
that eval_batch.sh writes when ao_check, panel_valid, finalize_panel and the summary all passed; otherwise this
refuses.
Primary: two-sided Welch t-test on the 6 vs 6 per-copy win rates, alpha 0.05. Secondary: the deal-level difference
(copies paired by seed position, mean over the 6 pairs per deal, 95% normal interval over the 1,000 deals), blinds
beaten, the boss pass rate by ante, and each arm's copy sd. The screen's copies are not pooled in."""
import json
import math
import re
import sys
from pathlib import Path
from statistics import mean, stdev

J = Path(sys.argv[2]) if len(sys.argv) > 2 else Path.home() / "personal_projects/balatro_rl/jobs/v3_silu_confirm"
ARMS = ("noao_tanh", "noao_silu")
sys.path.insert(0, str(J / "run/scripts"))


def arm_seeds(arm: str) -> list[int]:
    """The arm's training seeds in batches.tsv order (column 3 = arm, column 4 = seeds)."""
    rows = [r.split("\t") for r in (J / "batches.tsv").read_text().splitlines() if r.strip()]
    return [int(k) for r in rows if r[2] == arm for k in r[3].split()]


def _betacf(a: float, b: float, x: float) -> float:
    """Continued fraction of the regularised incomplete beta (Numerical Recipes betacf)."""
    qab, qap, qam = a + b, a + 1, a - 1
    c, d = 1.0, 1 - qab * x / qap
    d = 1 / (d if abs(d) > 1e-300 else 1e-300)
    h = d
    for m in range(1, 300):
        m2 = 2 * m
        for aa in (m * (b - m) * x / ((qam + m2) * (a + m2)), -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))):
            d = 1 + aa * d
            d = 1 / (d if abs(d) > 1e-300 else 1e-300)
            c = 1 + aa / c
            c = c if abs(c) > 1e-300 else 1e-300
            h *= d * c
    return h


def _betai(a: float, b: float, x: float) -> float:
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    bt = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1 - x))
    if x < (a + 1) / (a + b + 2):
        return bt * _betacf(a, b, x) / a
    return 1.0 - bt * _betacf(b, a, 1 - x) / b


def student_t_sf(t: float, df: float) -> float:
    """Two-sided Student t p-value: I_x(df/2, 1/2) with x = df / (df + t^2); 1.0 at t = 0."""
    return min(1.0, _betai(df / 2, 0.5, df / (df + t * t)))


def load(arm: str, seeds: list[int]) -> dict[int, dict[int, tuple[int, float, set]]]:
    """{seed: {deal: (won, blinds, bosses beaten)}} from the arm's two validated results.json files."""
    import v3_eval as ve
    from raw_files import read_bytes
    games: dict[int, dict[int, tuple[int, float, set]]] = {}
    rows = [r.split("\t") for r in (J / "batches.tsv").read_text().splitlines() if r.strip()]
    want_panels = sum(1 for r in rows if r[2] == arm)
    outs = sorted((J / "run/eval").glob(f"v3_silucf_{arm}_s*_100M_dev"))
    bad = [o.name for o in outs if not Path(f"{o}.VALID").is_file()]
    if bad or len(outs) != want_panels:
        raise SystemExit(f"refused: {arm} needs {want_panels} validated panels, found {[o.name for o in outs]}, without .VALID {bad}")
    for out in outs:
        data = json.loads(read_bytes(out / "results.json"))
        want = ve.results_arm(data)
        for r in data["results"]:
            m = re.fullmatch(rf"v3_silucf_{arm}_s(\d+)", r["agent"])
            assert m and r["arm"] == want, (out.name, r["agent"], r["arm"])
            k = int(m.group(1))
            assert k not in games, (arm, k, "in two panels")
            recs = ve.game_records(r)
            assert all(g["outcome"] is not None for g in recs.values()), (arm, k, "a game without game_end")
            games[k] = {d: (int(g["row"]["won"]), g["row"]["blinds"], set(g["bosses"])) for d, g in recs.items()}
    assert sorted(games) == sorted(seeds), (arm, sorted(games), seeds)
    for k, g in games.items():
        assert len(g) == 1000, (arm, k, len(g))
    return games


def boss_pass(g: dict[int, tuple[int, float, set]]) -> list[float]:
    """Per ante 1-8: the share of games that beat that ante's boss (v3_eval's ante_boss_beaten)."""
    return [sum(a in b for _, _, b in g.values()) / len(g) for a in range(1, 9)]


def main() -> None:
    seeds = {a: arm_seeds(a) for a in ARMS}
    n_copies = len(seeds["noao_tanh"])
    assert n_copies >= 2 and len(seeds["noao_silu"]) == n_copies, seeds
    g = {a: load(a, seeds[a]) for a in ARMS}
    wr = {a: [sum(x[0] for x in g[a][k].values()) / 1000 for k in seeds[a]] for a in ARMS}
    bl = {a: [sum(x[1] for x in g[a][k].values()) / 1000 for k in seeds[a]] for a in ARMS}
    boss = {a: [mean(boss_pass(g[a][k])[i] for k in seeds[a]) for i in range(8)] for a in ARMS}
    s, t = wr["noao_silu"], wr["noao_tanh"]
    v1, v2 = stdev(s) ** 2 / len(s), stdev(t) ** 2 / len(t)
    tt = (mean(s) - mean(t)) / math.sqrt(v1 + v2)
    df = (v1 + v2) ** 2 / (v1 ** 2 / (len(s) - 1) + v2 ** 2 / (len(t) - 1))
    p = student_t_sf(abs(tt), df)
    pairs = list(zip(seeds["noao_silu"], seeds["noao_tanh"]))         # paired by seed position (same seed here)
    deals = sorted(g["noao_tanh"][seeds["noao_tanh"][0]])
    d = [mean(g["noao_silu"][ks][x][0] - g["noao_tanh"][kt][x][0] for ks, kt in pairs) for x in deals]
    se = stdev(d) / math.sqrt(len(d))
    bd = [mean(g["noao_silu"][ks][x][1] - g["noao_tanh"][kt][x][1] for ks, kt in pairs) for x in deals]
    bse = stdev(bd) / math.sqrt(len(bd))
    collapsed = {a: [k for k, w in zip(seeds[a], wr[a]) if w < 0.16] for a in ARMS}
    diff = mean(s) - mean(t)
    if any(collapsed.values()):
        verdict = "CHECK: a copy under the 16% collapse line; owner decides"
    elif p < 0.05 and diff > 0:
        verdict = "SILU_CONFIRMED"
    elif p < 0.05 and diff < 0:
        verdict = "TANH_BETTER"
    else:
        verdict = "NOT_SEPARATED"
    res = {"seeds": seeds, "win_rate_per_copy": wr, "blinds_per_copy": bl, "boss_pass_by_ante_mean_of_copies": boss,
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
