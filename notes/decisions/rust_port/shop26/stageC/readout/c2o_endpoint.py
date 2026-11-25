"""shop26 Stage C2-O confirmatory endpoint (frozen prereg `notes/decisions/rust_port/shop26/stageC_prereg.md` 5.4 "C2-O"
and "Joint decision rule", section 2 "Seeds (C2 and C2-O)"; plan `shop26_plan.md` section 6 "Primary", "Full cohort",
"Descriptive"). Read-only: it reads C2-O panel results and writes a text table and a JSON. It never plays a game.

The scheduled family is C2-O alone (no C1 arm reached PASS, logged 25 Nov), so B_O is tested at two-sided alpha 0.05
with no Holm step.

Data shape: `copies` = {(arm, K, slot): {"agent", "deals": {deal: (blinds, won)}, "problems": [validity lines]}}, the
union of every shard of that copy (a (copy, deal) seen twice is refused), arm P / O, K 1-3, slot 1-5. The cohort check
reads `copies` and the deal list; the primary endpoint and the unequal-variance sensitivity are functions of the
copy-mean table {(arm, K, slot): mean}; the block split and the deal bootstrap read the deal table.

    python notes/decisions/rust_port/shop26/stageC/readout/c2o_endpoint.py --results R1.json[.gz] [R2 ...] \\
        [--out OUT.json]
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from c1_readout import BOOT_N, BOOT_SEED, bootstrap, read_json  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[6] / "scripts"))
import shop26_stage_c as sc  # noqa: E402

ARMS, LINEAGES = ("P", "O"), (1, 2, 3)
ALPHA = 0.05
BLOCKS = sc.STAGE_BLOCKS["C2O"]["AO1C"]
#: every C2-O seed-slot copy's agent name -> (arm, K, slot); exact names, so `shop26c2o1` never reads `shop26c2o10`
AGENTS = {f"{run}_s{k}+ov2": (arm, k, slot) for run, (arm, slot) in sc.C2_RUNS.items()
          if slot in sc.C2O_COHORT.get(arm, []) for k in LINEAGES}
COHORT = sorted(AGENTS.values())
HEADER = "shop26 Stage C2-O endpoint per frozen prereg 5.4 (family: C2-O alone, two-sided alpha 0.05)"
NO_READING = "NO CONFIRMATORY READING"
PREREG_SENSITIVITY = ("prereg 5.4 sensitivity (quoted, alpha 0.05, 80% power): about +0.13 at copy sd 0.144 and +0.24 "
                      "at 0.237. Those sds are shop19 copy-mean sds on 1,000 deals. Derived here, not prereg text: the "
                      "quoted figures equal (t_.975,24 + t_.80,24) x sqrt(2 x (sd^2 - 0.0119/2) / 15), the deal part "
                      "halved for 2,000 deals. The realised sd above is measured on 2,000 deals and already holds its "
                      "deal part.")
NOT_CHECKED = ("not checked here: a copy resumed from a checkpoint (plan 6 full-cohort rule) and each cell's model and "
               "identity binding; the verdict is confirmatory only if the lane records show no required copy was "
               "resumed and the results passed the export's binding check")


# ------------------------------------------------------------------------------------------------ loading
def role(agent: str, arm: str) -> tuple[str, int, int]:
    if arm != "AO1C":
        raise SystemExit(f"c2o_endpoint: {agent} is evaluated under {arm}, not AO1C")
    if agent not in AGENTS:
        raise SystemExit(f"c2o_endpoint: {agent} is not a C2-O cohort copy (P and O seed slots 1-5, lineages s1-s3; "
                         f"prereg 5.4)")
    return AGENTS[agent]


def add_shard(copies: dict, path: str, doc: dict) -> None:
    """Add one results document's cells: the copy's (blinds, won) per deal, and `sc.validity` on the raw cell (it needs
    every stream). Refuses a (copy, deal) seen twice, a non-cohort agent and any evaluation arm but AO1C."""
    for r in doc["results"]:
        key = role(r["agent"], r["arm"])
        c = copies.setdefault(key, {"agent": r["agent"], "deals": {}, "problems": []})
        for row in r["rows"]:
            d = int(row["seed"])
            if d in c["deals"]:
                raise SystemExit(f"c2o_endpoint: {r['agent']} plays deal {d} twice ({path})")
            c["deals"][d] = (int(row["blinds"]), int(row["won"]))
        c["problems"] += [f"{path}: {p}" for p in sc.validity(r)]


# ------------------------------------------------------------------------------------------------ Student t
def betainc(a: float, b: float, x: float) -> float:
    """Regularized incomplete beta I_x(a, b) (continued fraction, modified Lentz)."""
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    if x > (a + 1) / (a + b + 2):
        return 1.0 - betainc(b, a, 1.0 - x)
    front = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log1p(-x)) / a
    tiny, f, c, d = 1e-300, 1.0, 1.0, 0.0
    for i in range(400):
        m = i // 2
        num = 1.0 if i == 0 else (m * (b - m) * x / ((a + 2 * m - 1) * (a + 2 * m)) if i % 2 == 0
                                  else -(a + m) * (a + b + m) * x / ((a + 2 * m) * (a + 2 * m + 1)))
        d = 1.0 + num * d
        d = 1.0 / (d if abs(d) > tiny else tiny)
        c = 1.0 + num / c
        c = c if abs(c) > tiny else tiny
        f *= c * d
        if abs(1.0 - c * d) < 1e-15:
            break
    return front * (f - 1.0)


def t_p2(t: float, df: float) -> float:
    """Two-sided p-value of Student's t with `df` degrees of freedom."""
    return betainc(df / 2, 0.5, df / (df + t * t))


def t_ppf(q: float, df: float) -> float:
    """Quantile of Student's t for q in (0.5, 1), by bisection on the two-sided p."""
    lo, hi = 0.0, 1e3
    for _ in range(200):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if t_p2(mid, df) > 2 * (1 - q) else (lo, mid)
    return (lo + hi) / 2


# ------------------------------------------------------------------------------------------------ cohort
def cohort(copies: dict, deals: list[int]) -> dict:
    """Plan 6 full-cohort rule on what the results show: every required copy present, its deals exactly the list (each
    once: a repeat is refused at load), and `sc.validity` empty on every shard."""
    want, reasons, survivors = set(deals), [], []
    for key in COHORT:
        name = "|".join(map(str, key))
        if key not in copies:
            reasons.append(f"{name}: missing")
            continue
        got = set(copies[key]["deals"])
        bad = ([f"{name}: {len(got - want)} deals outside the list {sorted(got - want)[:5]}"] if got - want else []) \
            + ([f"{name}: {len(want - got)} deals of the list missing {sorted(want - got)[:5]}"] if want - got else []) \
            + ([f"{name}: invalid: {'; '.join(copies[key]['problems'])}"] if copies[key]["problems"] else [])
        reasons += bad
        survivors += [] if bad else [key]
    return {"complete": not reasons, "required_copies": len(COHORT), "present": len(copies),
            "survivors": len(survivors), "deals_per_copy": len(want), "reasons": reasons,
            "survivor_keys": ["|".join(map(str, k)) for k in survivors]}


# ------------------------------------------------------------------------------------------------ endpoint
def cells_of(means: dict) -> dict[tuple[str, int], list[float]]:
    out: dict[tuple[str, int], list[float]] = {}
    for (a, k, _), m in sorted(means.items(), key=lambda kv: (ARMS.index(kv[0][0]), kv[0][1:])):
        out.setdefault((a, k), []).append(m)
    return out


def endpoint(means: dict) -> dict:
    """B_O from the copy-mean table: per lineage d_K = mean O copy - mean P copy, B_O their equal-weight mean; the
    pooled within-cell variance on N - 2L df; SE = sqrt(sum_K (s^2/n_OK + s^2/n_PK)) / L (sqrt(2 s^2/15) for the full
    cohort); two-sided t test and 95% interval. Lineages missing an arm are left out (survivors only)."""
    cells = cells_of(means)
    lins = [k for k in LINEAGES if cells.get(("O", k)) and cells.get(("P", k))]
    if not lins:
        return {"lineages": [], "B_O": None}
    d = {k: float(np.mean(cells[("O", k)]) - np.mean(cells[("P", k)])) for k in lins}
    b = sum(d.values()) / len(lins)
    used = [cells[(a, k)] for k in lins for a in ARMS]
    ss = sum(float(((np.array(c) - np.mean(c)) ** 2).sum()) for c in used)
    df = sum(len(c) for c in used) - len(used)
    s2 = ss / df if df > 0 else None
    se = None if s2 is None else math.sqrt(sum(s2 / len(cells[(a, k)]) for k in lins for a in ARMS)) / len(lins)
    out = {"lineages": [f"s{k}" for k in lins], "d_K": {f"s{k}": d[k] for k in lins}, "B_O": b, "df": df,
           "pooled_var": s2, "pooled_copy_sd": None if s2 is None else math.sqrt(s2), "SE": se,
           "t": None, "p": None, "ci95": None, "mdd80": None}
    if se:
        tc = t_ppf(0.975, df)
        out |= {"t": b / se, "p": t_p2(b / se, df), "ci95": [b - tc * se, b + tc * se],
                "mdd80": (tc + t_ppf(0.80, df)) * se}
    return out


def verdict(e: dict) -> str:
    if e.get("p") is None:
        return "UNDEFINED (no within-cell variance): counts as p = 1"
    if e["p"] < ALPHA:
        return "HELPS" if e["B_O"] > 0 else "HURTS"
    return "UNRESOLVED (no significant difference)"


def welch(means: dict) -> dict:
    """Unequal-variance sensitivity: Var = (1/L^2) sum_K (s_OK^2/n_OK + s_PK^2/n_PK), Welch-Satterthwaite df."""
    cells = cells_of(means)
    lins = [k for k in LINEAGES if len(cells.get(("O", k), [])) > 1 and len(cells.get(("P", k), [])) > 1]
    if not lins:
        return {"lineages": [], "B_O": None}
    v = [float(np.var(cells[(a, k)], ddof=1)) / len(cells[(a, k)]) / len(lins) ** 2 for k in lins for a in ARMS]
    n = [len(cells[(a, k)]) for k in lins for a in ARMS]
    b = sum(float(np.mean(cells[("O", k)]) - np.mean(cells[("P", k)])) for k in lins) / len(lins)
    var = sum(v)
    out = {"lineages": [f"s{k}" for k in lins], "B_O": b, "SE": math.sqrt(var), "df": None, "p": None, "ci95": None}
    if var > 0:
        df = var ** 2 / sum(x * x / (m - 1) for x, m in zip(v, n))
        tc, se = t_ppf(0.975, df), math.sqrt(var)
        out |= {"df": df, "p": t_p2(b / se, df), "ci95": [b - tc * se, b + tc * se]}
    return out


# ------------------------------------------------------------------------------------------------ descriptive
def copy_means(copies: dict, deals) -> dict:
    keep = set(deals)
    out = {}
    for key, c in copies.items():
        got = [v[0] for d, v in c["deals"].items() if d in keep]
        if got:
            out[key] = sum(got) / len(got)
    return out


def deal_bootstrap(copies: dict, deals: list[int], n_boot: int) -> dict:
    """Deals resampled jointly across every copy, copies fixed: B_O is linear in copy means, so it is the mean over
    deals of the per-deal contrast (1/L) sum_K (mean O copy - mean P copy), and `c1_readout.bootstrap` resamples it."""
    cells = {}
    for key in copies:
        cells.setdefault(key[:2], []).append(key)
    lins = [k for k in LINEAGES if ("O", k) in cells and ("P", k) in cells]
    common = sorted(set(deals).intersection(*(set(copies[key]["deals"]) for k in lins for a in ARMS
                                              for key in cells[(a, k)]))) if lins else []
    if not common:
        return {"deals": 0, "ci95": None}
    blinds = {key: np.array([copies[key]["deals"][d][0] for d in common], float) for key in copies}
    contrast = sum(np.mean([blinds[x] for x in cells[("O", k)]], axis=0) - np.mean([blinds[x] for x in cells[("P", k)]],
                                                                                  axis=0) for k in lins) / len(lins)
    return {"lineages": [f"s{k}" for k in lins], "deals": len(common), "B_O": float(contrast.mean()),
            "ci95": bootstrap(contrast, n_boot=n_boot),
            "method": f"percentile, {n_boot} resamples of whole deals, numpy default_rng({BOOT_SEED}); copies fixed, "
                      f"so it ignores copy-to-copy variance"}


def descriptive(copies: dict, surv: dict, deals: list[int], n_boot: int) -> dict:
    """Per copy over every present copy (flagged); every other line over the survivors `surv` (all 30 copies when the
    cohort is complete)."""
    slots = sc.seed_slots()
    means = copy_means(surv, deals)
    keep = set(deals)
    per_copy = {}
    for key, c in sorted(copies.items(), key=lambda kv: (ARMS.index(kv[0][0]), kv[0][1:])):
        got = [v for d, v in c["deals"].items() if d in keep]
        per_copy["|".join(map(str, key))] = {"agent": c["agent"], "ppo_seed": slots[key], "games": len(got),
                                             "outside_list": len(c["deals"]) - len(got), "mean_blinds": sum(b for b, _ in got) / len(got) if got else None,
                                             "wins": sum(w for _, w in got), "valid": not c["problems"],
                                             "survivor": key in surv}
    per_cell = {f"{a}|s{k}": {"copies": len(v), "mean": float(np.mean(v)),
                              "sd": float(np.std(v, ddof=1)) if len(v) > 1 else None}
                for (a, k), v in cells_of(means).items()}
    wins = {}
    for a in ARMS:
        got = [v for key, c in surv.items() if key[0] == a for d, v in c["deals"].items() if d in keep]
        wins[a] = {"wins": sum(w for _, w in got), "games": len(got),
                   "rate": sum(w for _, w in got) / len(got) if got else None}
    blocks = {}
    for lo, hi in BLOCKS:
        e = endpoint(copy_means(surv, [d for d in deals if lo <= d <= hi]))
        blocks[f"{lo}-{hi}"] = {"B_O": e["B_O"], "d_K": e.get("d_K")}
    return {"per_copy": per_copy, "per_cell": per_cell, "per_block": blocks, "wins": wins,
            "unequal_variance": welch(means), "deal_only": deal_bootstrap(surv, deals, n_boot)}


# ------------------------------------------------------------------------------------------------ assembly
def analyse(copies: dict, deals: list[int], n_boot: int = BOOT_N) -> dict:
    co = cohort(copies, deals)
    surv = {k: copies[k] for k in copies if "|".join(map(str, k)) in co["survivor_keys"]}
    e = endpoint(copy_means(surv, deals))
    out = {"header": HEADER, "family": {"endpoints": ["C2O"], "alpha": ALPHA, "holm": False},
           "deal_list": {"n": len(deals), "first": deals[0], "last": deals[-1],
                         "is_prereg_list": deals == sc.C2O_LIST},
           "cohort": co, "not_checked": NOT_CHECKED, "prereg_sensitivity": PREREG_SENSITIVITY}
    if co["complete"]:
        v = verdict(e)
        out["primary"] = e | {"verdict": v, "family_p": e["p"] if e["p"] is not None else 1.0}
    else:
        out["primary"] = {"verdict": NO_READING, "family_p": 1.0}
        out["survivors_descriptive"] = e
    out["descriptive"] = descriptive(copies, surv, deals, n_boot)
    return out


def _f(x, nd: int = 3) -> str:
    return "-" if x is None else f"{x:.{nd}f}" if isinstance(x, float) else str(x)


def _ci(c) -> str:
    return "-" if c is None else f"[{c[0]:.3f}, {c[1]:.3f}]"


def _endpoint_lines(e: dict, label: str) -> list[str]:
    if e.get("B_O") is None:
        return [f"  {label}: no lineage with both arms present"]
    return [f"  {label}: B_O {_f(e['B_O'])}  SE {_f(e['SE'])}  t {_f(e['t'])}  df {e['df']}  p {_f(e['p'], 4)}  "
            f"95% CI {_ci(e['ci95'])}",
            f"  per lineage d_K: " + "  ".join(f"{k} {_f(v)}" for k, v in e["d_K"].items()),
            f"  pooled copy sd {_f(e['pooled_copy_sd'])}; 80%-power detectable difference at this sd {_f(e['mdd80'])} "
            f"(normal-approximation form (t_.975,df + t_.80,df) x SE, df {e['df']})"]


def render(out: dict) -> str:
    co, pr, ds = out["cohort"], out["primary"], out["descriptive"]
    dl = out["deal_list"]
    L = [HEADER, f"deal list: {dl['n']} deals {dl['first']}..{dl['last']}"
         + ("" if dl["is_prereg_list"] else "  (NOT the prereg list: test or fixture use)"), "",
         f"1. cohort (full-cohort rule): {co['present']} of {co['required_copies']} required copies present, "
         f"{co['deals_per_copy']} deals each, {co['survivors']} complete and valid: "
         f"{'COMPLETE' if co['complete'] else 'INCOMPLETE'}"]
    L += [f"   {r}" for r in co["reasons"][:40]] + ([f"   ... {len(co['reasons']) - 40} more"]
                                                   if len(co["reasons"]) > 40 else [])
    L += [f"   {out['not_checked']}", "", "2. primary endpoint B_O (copies as the unit, pooled within-cell variance)"]
    if co["complete"]:
        L += _endpoint_lines(pr, "primary")
        L.append(f"  VERDICT: {pr['verdict']}  (family p {_f(pr['family_p'], 4)})")
    else:
        L.append(f"  VERDICT: {NO_READING} (the endpoint counts as p = 1)")
        L += _endpoint_lines(out["survivors_descriptive"], "survivors, DESCRIPTIVE ONLY")
    L += [f"  {out['prereg_sensitivity']}", "", "3. descriptive (never verdicts)",
          "  per copy (every present copy): games, mean blinds, wins (PPO seed); every line after it is over the "
          "complete, valid copies"]
    L += [f"   {k:8} {v['games']:5} {_f(v['mean_blinds'])} w{v['wins']:<3} (seed {v['ppo_seed']})"
          + ("" if v["valid"] else "  INVALID") + (f"  {v['outside_list']} deals outside the list"
                                                   if v["outside_list"] else "") for k, v in ds["per_copy"].items()]
    L.append("  per cell (arm|lineage): copies, mean of copy means, sd")
    L += [f"   {k:5} {v['copies']} {_f(v['mean'])} sd {_f(v['sd'])}" for k, v in ds["per_cell"].items()]
    L.append("  per block B_O: " + "  ".join(f"{b} {_f(v['B_O'])}" for b, v in ds["per_block"].items()))
    L.append("  wins per arm: " + "  ".join(f"{a} {v['wins']}/{v['games']} ({_f(v['rate'], 4)})"
                                            for a, v in ds["wins"].items()))
    w = ds["unequal_variance"]
    L.append(f"  unequal-variance sensitivity (separate cell variances, Welch-Satterthwaite df): B_O {_f(w['B_O'])} "
             f"SE {_f(w.get('SE'))} df {_f(w.get('df'), 1)} p {_f(w.get('p'), 4)} 95% CI {_ci(w.get('ci95'))}")
    b = ds["deal_only"]
    L.append(f"  deal-only sensitivity over {b['deals']} common deals: B_O {_f(b.get('B_O'))} 95% {_ci(b['ci95'])} "
             f"({b.get('method', 'no common deal')})")
    return "\n".join(L)


def main(argv: list[str] | None = None, *, deals: list[int] | None = None) -> dict:
    """CLI. `deals` (Python callers only, for tests) replaces the prereg list sc.C2O_LIST; the output names the list."""
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--results", nargs="+", required=True)
    ap.add_argument("--out", default=None)
    ap.add_argument("--n-boot", type=int, default=BOOT_N, help=argparse.SUPPRESS)
    a = ap.parse_args(argv)
    deals = sorted(sc.C2O_LIST if deals is None else deals)
    copies, stages = {}, []
    for p in a.results:                  # one document in memory at a time
        doc = read_json(p)
        stages.append(f"{p}: {doc.get('stage_c', {}).get('stage')}")
        add_shard(copies, p, doc)
        del doc
    out = analyse(copies, deals, a.n_boot) | {"inputs": {"results": a.results, "stages": stages}}
    print(render(out))
    if a.out:
        Path(a.out).write_text(json.dumps(out, indent=1))
    return out


if __name__ == "__main__":
    main()
