"""shop26 Stage B readouts (notes/decisions/rust_port/shop26/stageB_prereg.md section 7; plan 3.4-3.6). Frozen with
the build (freeze council r2, Opus S4), so only frozen code reads Stage B outcomes. Each command reads only what its
step of prereg section 7 may read; the steps run in that order.

    shop26_readout.py lists SCAN_OUT [SCAN_OUT...] --dir DIR
        step 2-3: per lineage the union (AO game held a copier or had a K-eligible exit) and the 100 controls; writes
        DIR/ao2_union.txt, DIR/controls.txt, DIR/ao2_list.txt (union then controls). Counts only.
    shop26_readout.py extension --scan OUT [OUT...] --ao2 OUT [OUT...]
        step 4: Blueprint-only eligible counts per family and lineage, and the extension decision. Counts only.
    shop26_readout.py o2 --scan OUT [OUT...] --ao2 OUT [OUT...]
        step 5: O2 = AO2 - AO on games whose AO game held a copier, the shadow's status counts and idle counts, and the
        reorder choice.
    shop26_readout.py k-lists FAMILY --scan OUT [OUT...] [--ao2 OUT [OUT...]] --dir DIR
        steps 6-7: the family's eligible games, split into the sizing tranche (922000-922999) and the rest.
    shop26_readout.py tranche FAMILY --base OUT [OUT...] --kk OUT [OUT...] --kf OUT [OUT...] --full-list FILE
        step 6: N, G, paired sd and clustered SE per stratum and pooled, and the smallest effect detected with 80% power
        on the full block. Never a mean.
    shop26_readout.py gate FAMILY --scan OUT [OUT...] --base ... --kk ... --kf ... [--flags-agent AGENT]
        step 8: V, Kf - base, Kk - Kf per stratum and pooled; stratum shares; the all-scan contrast; coverage; the
        route of plan 3.5.

Statistics (prereg section 7): the unit is the lineage-by-deal difference, each distinct deal one cluster;
`SE^2 = G / (G - 1) * sum_g (sum_{i in g} (d_i - mean))^2 / N^2`; interval `mean +/- t(0.975, G - 1) * SE`;
unavailable when G < 2. scipy is not installed, so the t quantile and the noncentral t power use the incomplete beta
function and a fixed quadrature written here, tested against known values.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

BLOCK = (922000, 926999)
FIT = ((922000, 925499), (927000, 929999))
PROBE = (925500, 926999)
EXTENSION = (927000, 929999)
TRANCHE = (922000, 922999)
N_CONTROLS = 100
BP = "blueprint"
STRATA = ("blueprint", "brainstorm", "both")
COVERAGE = {"purchases": 40, "pairs": 20, "probe_paths": 10}
O2_MIN_GAMES, O2_FLOOR = 150, -0.5
EXT_TOTAL, EXT_LINEAGE = 150, 40


# ------------------------------------------------------------------------------------------------ statistics
def _betacf(a: float, b: float, x: float) -> float:
    """Continued fraction for the regularised incomplete beta (Numerical Recipes, betacf)."""
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c, d = 1.0, 1.0 - qab * x / qap
    d = 1.0 / (d if abs(d) > 1e-300 else 1e-300)
    h = d
    for m in range(1, 400):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        d = 1.0 / (d if abs(d) > 1e-300 else 1e-300)
        c = 1.0 + aa / c if abs(1.0 + aa / c) > 1e-300 else 1e-300
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        d = 1.0 / (d if abs(d) > 1e-300 else 1e-300)
        c = 1.0 + aa / c if abs(1.0 + aa / c) > 1e-300 else 1e-300
        de = d * c
        h *= de
        if abs(de - 1.0) < 1e-15:
            break
    return h


def betai(a: float, b: float, x: float) -> float:
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    lbt = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1 - x)
    if x < (a + 1) / (a + b + 2):
        return math.exp(lbt) * _betacf(a, b, x) / a
    return 1.0 - math.exp(lbt) * _betacf(b, a, 1 - x) / b


def t_cdf(t: float, df: float) -> float:
    x = df / (df + t * t)
    p = 0.5 * betai(df / 2, 0.5, x)
    return 1 - p if t > 0 else p


def t_quantile(p: float, df: float) -> float:
    lo, hi = -1e3, 1e3
    for _ in range(200):
        mid = (lo + hi) / 2
        if t_cdf(mid, df) < p:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def _phi(x: float) -> float:
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def nct_power(ncp: float, df: float, crit: float, n: int = 20000) -> float:
    """P(|T| > crit) for T noncentral t(df, ncp): T = (Z + ncp) / sqrt(V / df), V chi-square(df), integrated over V
    on a fixed grid (trapezoid)."""
    import numpy as np
    top = df + 40 * math.sqrt(2 * df) + 50
    v = np.linspace(1e-9, top, n)
    logpdf = (df / 2 - 1) * np.log(v) - v / 2 - (df / 2) * math.log(2) - math.lgamma(df / 2)
    pdf = np.exp(logpdf)
    s = np.sqrt(v / df)
    erf = np.vectorize(math.erf)
    up = 1 - 0.5 * (1 + erf((crit * s - ncp) / math.sqrt(2)))
    down = 0.5 * (1 + erf((-crit * s - ncp) / math.sqrt(2)))
    return float(np.trapezoid((up + down) * pdf, v))


def cr1(d: list[float], cluster: list) -> dict:
    """Mean, CR1 SE and 95% interval of `d` clustered by `cluster` (prereg section 7)."""
    n = len(d)
    out = {"N": n, "G": len(set(cluster)), "mean": None, "se": None, "lo": None, "hi": None}
    if n == 0:
        return out
    m = sum(d) / n
    out["mean"] = m
    g = out["G"]
    if g < 2:
        return out
    sums: dict = {}
    for x, c in zip(d, cluster):
        sums[c] = sums.get(c, 0.0) + (x - m)
    se = math.sqrt(g / (g - 1) * sum(v * v for v in sums.values()) / (n * n))
    t = t_quantile(0.975, g - 1)
    out.update(se=se, lo=m - t * se, hi=m + t * se)
    return out


def sizing(d: list[float], cluster: list, g_full: int) -> dict:
    """The sizing tranche's output (prereg 7.6): N, G, paired sd, clustered SE, the SE scaled to the full block and
    the smallest effect a two-sided t test at alpha 0.05 with G_full - 1 df detects with 80% power. The mean enters
    only the centring inside the SE; it is not returned. Assumes the full block's clusters look like the tranche's
    (same composition and spread)."""
    c = cr1(d, cluster)
    n, g = c["N"], c["G"]
    out = {"N": n, "G": g, "G_full": g_full, "sd": None, "se": None, "se_full": None, "mde80": None,
           "assumption": "the full block's clusters have the tranche's composition and spread"}
    if n >= 2:
        m = sum(d) / n
        out["sd"] = math.sqrt(sum((x - m) ** 2 for x in d) / (n - 1))
    if g < 2 or g_full < 2:
        out["mde80"] = "unavailable (fewer than two clusters)"
        return out
    out["se"] = c["se"]
    out["se_full"] = c["se"] * math.sqrt(g / g_full)
    df = g_full - 1
    crit = t_quantile(0.975, df)
    lo, hi = 0.0, 50.0
    for _ in range(100):
        mid = (lo + hi) / 2
        if nct_power(mid, df, crit) < 0.8:
            lo = mid
        else:
            hi = mid
    out["mde80"] = hi * out["se_full"]
    return out


# ------------------------------------------------------------------------------------------------ data
def lineage(agent: str) -> str:
    return agent.split("+", 1)[0]


def control_key(agent: str, deal: int) -> str:
    return hashlib.sha256(f"shop26-control|{lineage(agent)}|{deal}".encode("utf-8")).hexdigest()


def in_range(deal: int, rng: tuple[int, int]) -> bool:
    return rng[0] <= deal <= rng[1]


def gather(outs: list[str], arm: str) -> tuple[dict, dict]:
    """(rows, k_log) keyed by (agent, deal) over several outs, one arm; a key twice raises."""
    import shop26_check as c26
    rows: dict = {}
    klog: dict = {}
    rep = c26.Report()
    for o in outs:
        for (agent, a), r in c26.cells(c26.load(o), rep, o).items():
            if a != arm:
                continue
            for x in r["rows"]:
                key = (agent, int(x["seed"]))
                if key in rows:
                    raise SystemExit(f"{o}: {key} {arm} twice")
                rows[key] = x
            for x in r.get("k_log", []):
                klog[(agent, int(x["seed"]))] = x
    if rep.fails:
        raise SystemExit("a cell appears twice")
    return rows, klog


def eligible(rows: dict) -> dict:
    """(agent, deal) -> stratum, for games with a first eligible exit."""
    return {k: x["s26_stratum"] for k, x in rows.items() if int(x.get("s26_first_eligible_step", -1)) >= 0}


def write_list(path: Path, keys) -> str:
    text = "".join(f"{a} {d}\n" for a, d in keys)
    path.write_text(text)
    return hashlib.sha256(text.encode()).hexdigest()


# ------------------------------------------------------------------------------------------------ commands
def cmd_lists(scan: list[str], out_dir: str) -> None:
    rows, _ = gather(scan, "AO26")
    agents = sorted({a for a, _ in rows})
    union, controls = [], []
    for a in agents:
        mine = sorted(d for (b, d) in rows if b == a)
        u = [d for d in mine if rows[(a, d)]["s26_copier_held_any"] or int(rows[(a, d)]["s26_first_eligible_step"]) >= 0]
        rest = sorted((d for d in mine if d not in set(u)), key=lambda d: (control_key(a, d), d))[:N_CONTROLS]
        union += [(a, d) for d in u]
        controls += [(a, d) for d in sorted(rest)]
        print(json.dumps({"agent": a, "scanned": len(mine), "union": len(u), "controls": len(rest)}))
    p = Path(out_dir)
    p.mkdir(parents=True, exist_ok=True)
    shas = {"ao2_union.txt": write_list(p / "ao2_union.txt", union),
            "controls.txt": write_list(p / "controls.txt", controls),
            "ao2_list.txt": write_list(p / "ao2_list.txt", union + controls)}
    print(json.dumps({"sha256": shas}))


def extension_counts(scan: list[str], ao2: list[str]) -> dict:
    """Blueprint-only eligible games per family: total over 922000-926999, per lineage over 922000-925499."""
    out = {}
    for fam, (outs, arm) in {"AO": (scan, "AO26"), "AO2": (ao2, "AO2")}.items():
        rows, _ = gather(outs, arm)
        el = {k: s for k, s in eligible(rows).items() if s == BP and in_range(k[1], BLOCK)}
        agents = sorted({a for a, _ in rows})
        out[fam] = {"total": len(el), "per_lineage_fit": {a: sum(1 for (b, d) in el if b == a and d <= FIT[0][1])
                                                          for a in agents}}
    out["extend"] = any(v["total"] < EXT_TOTAL or any(n < EXT_LINEAGE for n in v["per_lineage_fit"].values())
                        for v in out.values() if isinstance(v, dict) and "total" in v)
    return out


def o2_readout(scan: list[str], ao2: list[str]) -> dict:
    import shop26_check as c26
    ao, _ = gather(scan, "AO26")
    a2, _ = gather(ao2, "AO2")
    held = sorted(k for k, x in ao.items() if x["s26_copier_held_any"])
    miss = [k for k in held if k not in a2]
    if miss:
        raise SystemExit(f"o2: AO2 games missing for {len(miss)} held-copier games, e.g. {miss[:3]}")
    d = [float(a2[k]["blinds"]) - float(ao[k]["blinds"]) for k in held]
    c = cr1(d, [k[1] for k in held])
    status: dict[str, int] = {}
    idle_ao = idle_ao2 = copiers = hidden = 0
    vs_ao = vs_live = 0
    rep = c26.Report()
    for o in scan:
        for (agent, arm), r in c26.cells(c26.load(o), rep, o).items():
            if arm != "AO26":
                continue
            for x in r.get("s26_exits", []):
                if not x.get("held_copiers"):
                    continue
                st = x.get("ao2_status") or "missing"
                status[st] = status.get(st, 0) + 1
                if st == "hidden":
                    hidden += 1
                    continue
                if x.get("ao2_idle_ao") in ("", None):
                    status["no_idle_" + st] = status.get("no_idle_" + st, 0) + 1
                    continue
                idle_ao += int(x["ao2_idle_ao"])
                idle_ao2 += int(x["ao2_idle_chosen"])
                copiers += int(x["n_copiers"])
                vs_ao += int(x["ao2_vs_ao"])
                vs_live += int(x["ao2_vs_live"])
    choose = (c["N"] >= O2_MIN_GAMES and c["mean"] is not None and c["mean"] >= 0 and c["lo"] is not None
              and c["lo"] > O2_FLOOR and idle_ao2 < idle_ao)
    return {"O2": c, "status": dict(sorted(status.items())), "boards_hidden_excluded": hidden,
            "idle_ao": idle_ao, "idle_ao2": idle_ao2, "copiers": copiers, "ao2_differs_from_ao": vs_ao,
            "ao2_differs_from_live": vs_live, "reorder": "AO2" if choose else "AO"}


def family_rows(family: str, scan: list[str], ao2: list[str] | None) -> dict:
    """The family's baseline rows: AO26 for AO; for AO2 the AO2 games, AO26's outside the union (prereg 7.3)."""
    ao, _ = gather(scan, "AO26")
    if family == "AO":
        return ao
    a2, _ = gather(ao2 or [], "AO2")
    return {k: a2.get(k, x) for k, x in ao.items()}


def cmd_k_lists(family: str, scan: list[str], ao2: list[str] | None, out_dir: str) -> None:
    el = eligible(family_rows(family, scan, ao2))
    keys = sorted(el, key=lambda k: (k[0], k[1]))
    tr = [k for k in keys if in_range(k[1], TRANCHE)]
    rest = [k for k in keys if not in_range(k[1], TRANCHE)]
    p = Path(out_dir)
    p.mkdir(parents=True, exist_ok=True)
    shas = {f"k_{family}_tranche.txt": write_list(p / f"k_{family}_tranche.txt", tr),
            f"k_{family}_rest.txt": write_list(p / f"k_{family}_rest.txt", rest),
            f"k_{family}_full.txt": write_list(p / f"k_{family}_full.txt", keys)}
    print(json.dumps({"family": family, "eligible": len(keys), "tranche": len(tr), "rest": len(rest), "sha256": shas}))


def _diffs(a: dict, b: dict, keys: list) -> tuple[list[float], list[int]]:
    miss = [k for k in keys if k not in a or k not in b]
    if miss:
        raise SystemExit(f"missing games for {len(miss)} keys, e.g. {miss[:3]}")
    return [float(a[k]["blinds"]) - float(b[k]["blinds"]) for k in keys], [k[1] for k in keys]


def cmd_tranche(family: str, base: list[str], kk: list[str], kf: list[str], full_list: str) -> None:
    import shop26_check as c26
    from shop26_check import FAMILY
    b_arm, kk_arm, kf_arm = FAMILY[family]
    rb, _ = gather(base, b_arm)
    rk, _ = gather(kk, kk_arm)
    rf, _ = gather(kf, kf_arm)
    full = {(a, d) for a, ds in c26.deal_list(full_list).items() for d in ds}
    strata = {k: rb[k]["s26_stratum"] for k in full if k in rb}
    out = {"family": family}
    for name, sel in (("blueprint", lambda s: s == BP), ("pooled", lambda s: True)):
        keys = sorted(k for k in rk if in_range(k[1], TRANCHE) and sel(strata.get(k, "")))
        g_full = len({k[1] for k in full if sel(strata.get(k, ""))})
        for cname, (x, y) in (("Kk-base", (rk, rb)), ("Kf-base", (rf, rb))):
            d, cl = _diffs(x, y, keys)
            out[f"{name} {cname}"] = sizing(d, cl, g_full)
    print(json.dumps(out, indent=1))


def coverage(family: str, kk: list[str], flags_agent: str | None) -> dict:
    """Per lineage, on the Blueprint-only stratum of the Kk arm: valid executed Blueprint purchases on fitting deals,
    the full-board sale-and-buy pairs among them, and evaluable full-board Blueprint probe paths (the rebuilt
    pre-sale state stepped through the sale reproduces the saved buy decision; prereg section 6)."""
    import gzip

    import numpy as np

    import shop26_check as c26
    import shop26_stage_b as s26
    from shop26_check import FAMILY
    arm = FAMILY[family][1]
    out: dict = {}
    flags = None
    if flags_agent:
        from rust_shop_panel import agent_row
        flags = agent_row(flags_agent)[1]
    rep = c26.Report()
    for o in kk:
        for (agent, a), r in c26.cells(c26.load(o), rep, o).items():
            if a != arm:
                continue
            c = out.setdefault(agent, {"purchases": 0, "pairs": 0, "probe_paths": 0, "probe_paths_tried": 0,
                                       "by_kind": {}})
            rows = {int(x["seed"]): x for x in r["rows"]}
            for x in r["k_log"]:
                deal = int(x["seed"])
                if x["outcome"] != "trade" or x["buy_key"] != "j_blueprint" or rows[deal]["s26_stratum"] != BP:
                    continue
                side = json.loads(gzip.open(Path(o) / "side" / f"{agent}_{a}" / f"{deal}.json.gz", "rt").read())
                labs = [lab for lab in side["labels"] if lab["step"] == int(x["step"])]
                if not labs or not all(lab["pair_valid"] == 1 for lab in labs):
                    continue
                kind = ("full_pair" if x["path"] == "sale" else "direct") + ("_full" if int(x["pre_full"]) else "")
                c["by_kind"][kind] = c["by_kind"].get(kind, 0) + 1
                if any(in_range(deal, f) for f in FIT):
                    c["purchases"] += 1
                    c["pairs"] += int(x["path"] == "sale" and int(x["pre_full"]) == 1)
                elif in_range(deal, PROBE) and x["path"] == "sale" and int(x["pre_full"]) == 1 and flags is not None:
                    c["probe_paths_tried"] += 1
                    sale, buy = labs
                    rb = s26.Rebuilt(flags, sale["d"], sale["rebuild"])
                    rb.step(sale["row"], scripted=True)
                    ok = (s26.obs_sha(rb.obs) == buy["obs_sha"]
                          and np.flatnonzero(rb.mask()).tolist() == buy["mask_true"]
                          and [list(t) if isinstance(t, tuple) else t for t in map(_aslist, s26.table_rows(rb.table()))]
                          == [_aslist(t) for t in buy["table"]])
                    c["probe_paths"] += int(ok)
    for c in out.values():
        c["met"] = all(c[k] >= v for k, v in COVERAGE.items())
    return out


def _aslist(t):
    return [list(x) if isinstance(x, tuple) else x for x in t]


def cmd_gate(family: str, scan: list[str], ao2: list[str] | None, base: list[str], kk: list[str], kf: list[str],
             flags_agent: str | None) -> None:
    from shop26_check import FAMILY
    b_arm, kk_arm, kf_arm = FAMILY[family]
    rb, _ = gather(base, b_arm)
    fam = family_rows(family, scan, ao2)
    rk, _ = gather(kk, kk_arm)
    rf, _ = gather(kf, kf_arm)
    el = eligible(fam)
    scanned = sorted(fam)
    out: dict = {"family": family, "scanned_games": len(scanned)}
    for name in (*STRATA, "pooled"):
        keys = sorted(k for k, s in el.items() if name == "pooled" or s == name)
        out[name] = {"games": len(keys), "share": len(keys) / len(scanned) if scanned else None}
        for cname, (x, y) in (("V Kk-base", (rk, rb)), ("Kf-base", (rf, rb)), ("Kk-Kf", (rk, rf))):
            d, cl = _diffs(x, y, keys)
            out[name][cname] = cr1(d, cl)
        v = out[name]["V Kk-base"]["mean"]
        out[name]["share_x_V"] = None if v is None or out[name]["share"] is None else out[name]["share"] * v
    d_all = [float(rk[k]["blinds"]) - float(rb[k]["blinds"]) if k in el else 0.0 for k in scanned]
    out["all_scan V"] = cr1(d_all, [k[1] for k in scanned])
    cov = coverage(family, kk, flags_agent)
    out["coverage"] = cov
    v = out[BP]["V Kk-base"]
    if not cov or not all(c["met"] for c in cov.values()) or len(cov) < 3:
        route = "HOLD: coverage missing (plan 3.5 gate 1)"
    elif v["mean"] is None or v["mean"] <= 0:
        route = "STOP: V for Blueprint at or below zero (plan 3.5 gate 2)"
    elif v["lo"] is not None and v["lo"] > 0:
        route = "C1: value confirmed"
    else:
        route = "C1: value not confirmed (interval spans zero)"
    out["route"] = route
    print(json.dumps(out, indent=1, default=str))


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("lists")
    a.add_argument("scan", nargs="+")
    a.add_argument("--dir", required=True)
    for name in ("extension", "o2"):
        s = sub.add_parser(name)
        s.add_argument("--scan", nargs="+", required=True)
        s.add_argument("--ao2", nargs="+", required=True)
    k = sub.add_parser("k-lists")
    k.add_argument("family", choices=("AO", "AO2"))
    k.add_argument("--scan", nargs="+", required=True)
    k.add_argument("--ao2", nargs="+")
    k.add_argument("--dir", required=True)
    t = sub.add_parser("tranche")
    t.add_argument("family", choices=("AO", "AO2"))
    for x in ("--base", "--kk", "--kf"):
        t.add_argument(x, nargs="+", required=True)
    t.add_argument("--full-list", required=True)
    g = sub.add_parser("gate")
    g.add_argument("family", choices=("AO", "AO2"))
    g.add_argument("--scan", nargs="+", required=True)
    g.add_argument("--ao2", nargs="+")
    for x in ("--base", "--kk", "--kf"):
        g.add_argument(x, nargs="+", required=True)
    g.add_argument("--flags-agent", default="shop13c_s1+ov2")
    args = p.parse_args()
    if args.cmd == "lists":
        cmd_lists(args.scan, args.dir)
    elif args.cmd == "extension":
        print(json.dumps(extension_counts(args.scan, args.ao2), indent=1))
    elif args.cmd == "o2":
        print(json.dumps(o2_readout(args.scan, args.ao2), indent=1))
    elif args.cmd == "k-lists":
        cmd_k_lists(args.family, args.scan, args.ao2, args.dir)
    elif args.cmd == "tranche":
        cmd_tranche(args.family, args.base, args.kk, args.kf, args.full_list)
    else:
        cmd_gate(args.family, args.scan, args.ao2, args.base, args.kk, args.kf, args.flags_agent)


if __name__ == "__main__":
    main()
