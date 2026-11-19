"""shop26 Stage B readouts (notes/decisions/rust_port/shop26/stageB_prereg.md section 7; plan 3.4-3.6). Frozen with
the build (freeze council r2, Opus S4), so only frozen code reads Stage B outcomes. Each command reads only what its
step of prereg section 7 may read; the steps run in that order. Every command first validates its inputs as complete
sets (freeze council r3, Sol must-fix 3): the scan holds the three pinned lineages on exactly the declared blocks
(922000-926999, plus 927000-929999 with --extension), AO2 holds exactly each block's union and controls, the controls'
AO2 rows equal their AO26 rows (row fields, final state hash, action chain), and each K arm holds exactly the family's
eligible games of its partition. Anything missing or extra stops the command before a number is printed.

    shop26_readout.py lists --scan OUT... [--extension] --dir DIR
        steps 2-3: per block and lineage the union (AO game held a copier or had a K-eligible exit) and the 100
        controls (smallest sha256("shop26-control|<lineage>|<deal>")); writes DIR/{ao2_union,controls,ao2_list}_<block>.txt.
        Counts only.
    shop26_readout.py extension --scan OUT... --ao2 OUT... --record EXT.json
        step 4 (initial block only): Blueprint-only eligible counts per family and lineage, and the extension decision,
        written once to EXT.json with the digests of the results read. Counts only.
    shop26_readout.py o2 --scan OUT... --ao2 OUT... [--extension] --extension-record EXT.json --record O2.json
        step 5: O2 = AO2 - AO on games whose AO game held a copier, the shadow's status counts and idle counts, and the
        reorder choice, written once to O2.json. k-lists, tranche, gate and bank take --o2-record O2.json and stop
        unless the family, the block choice and the results' digests are the recorded ones. One arm per out: an out
        holding another arm's cells is refused, so Kk and Kf runs go to separate outs.
    shop26_readout.py k-lists FAMILY --scan OUT... [--ao2 OUT...] [--extension] --dir DIR
        steps 6-7: the family's eligible games, one list per partition: the sizing tranche (922000-922999), the rest
        of the initial block, and the extension block when declared.
    shop26_readout.py tranche FAMILY --scan OUT... [--ao2 OUT...] [--extension] --kk OUT... --kf OUT...
        step 6: N, G, paired sd and clustered SE per stratum and pooled, and the smallest effect detected with 80% power
        on the full block. Never a mean.
    shop26_readout.py gate FAMILY --scan OUT... [--ao2 OUT...] [--extension] --kk OUT... --kf OUT... [--flags-agent A]
        step 8: V, Kf - base, Kk - Kf per stratum and pooled; stratum shares; the all-scan contrast; coverage; the
        route of plan 3.5 with its reasons.
    --smoke (every command but scan-list, which takes --block smoke): the smoke's block 972000-972009 replaces the
    Stage B block and tranche, no extension (its extension record never extends) and no probe range; the smoke's lists
    and checks go through the same code as production.
    shop26_readout.py scan-list --block initial|extension|smoke --out FILE
        the scan's deal list (step 1): each of the three pinned lineages on every deal of the block, in deal order.
    shop26_readout.py bank FAMILY --scan OUT... [--ao2 OUT...] [--extension] --kk OUT...
        the fitting bank's sha256 over the canonically ordered valid fitting labels (prereg section 6), before Stage C.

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


def nct_power(ncp: float, df: float, crit: float, n: int = 40001) -> float:
    """P(|T| > crit) for T noncentral t(df, ncp): T = (Z + ncp) / (U / sqrt(df)), U = sqrt(V), V chi-square(df).
    Integrated over U with density 2^(1 - df/2) u^(df - 1) exp(-u^2 / 2) / Gamma(df / 2), which is finite at 0 for
    every df >= 1 (sqrt(2/pi) at df 1), on a fixed grid (trapezoid; Sol r3 must-fix 4)."""
    import numpy as np
    top = math.sqrt(df + 40 * math.sqrt(2 * df) + 50)
    u = np.linspace(0.0, top, n)
    with np.errstate(divide="ignore", invalid="ignore"):
        logpdf = (1 - df / 2) * math.log(2) + (df - 1) * np.log(u) - u * u / 2 - math.lgamma(df / 2)
    pdf = np.exp(logpdf)
    if df == 1:
        pdf[0] = math.sqrt(2 / math.pi)
    s = u / math.sqrt(df)
    erf = np.vectorize(math.erf)
    up = 1 - 0.5 * (1 + erf((crit * s - ncp) / math.sqrt(2)))
    down = 0.5 * (1 + erf((-crit * s - ncp) / math.sqrt(2)))
    return float(np.trapezoid((up + down) * pdf, u))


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


SMOKE = (972000, 972009)


def use_smoke() -> None:
    """The smoke (prereg section 10): its 10 deals stand for the block and the tranche, no extension."""
    global BLOCK, TRANCHE, FIT, PROBE
    BLOCK = TRANCHE = SMOKE
    FIT, PROBE = (SMOKE,), (0, -1)


def blocks(extension: bool) -> list[tuple[int, int]]:
    return [BLOCK, EXTENSION] if extension else [BLOCK]


def block_of(deal: int) -> tuple[int, int] | None:
    return next((b for b in (BLOCK, EXTENSION) if in_range(deal, b)), None)


_LOADED: dict = {}


def _load(o: str) -> dict:
    """One results file, read once per process; `digest` gives the sha256 of the parsed payload (canonical JSON, so a finalized
    `.gz` and the plain file give one digest); the decision records hold these digests (Sol r5 2)."""
    import shop26_check as c26
    if o not in _LOADED:
        data = c26.load(o)
        _LOADED[o] = (data, hashlib.sha256(json.dumps(data, sort_keys=True, separators=(",", ":")).encode()).hexdigest())
    return _LOADED[o][0]


def digest(o: str) -> str:
    _load(o)
    return _LOADED[o][1]


def gather(outs: list[str], arm: str) -> tuple[dict, dict, dict]:
    """(rows, k_log, cells) keyed by (agent, deal) over several outs, one arm. `-` stands for no out (an empty
    partition, Sol r4 3). A game twice, a cell of another arm, or a cell whose summaries disagree with its recorder
    stream stops (Sol r4 2)."""
    import shop26_check as c26
    rows: dict = {}
    klog: dict = {}
    cells: dict = {}
    rep = c26.Report(quiet=True)
    for o in outs:
        if o == "-":
            continue
        for (agent, a), r in c26.cells(_load(o), rep, o).items():
            if a != arm:
                raise SystemExit(f"{o}: a {a} cell where only {arm} cells belong")
            bad = c26.reconcile_cell(r)
            if bad:
                raise SystemExit(f"{o} {agent} {a}: summaries disagree with the recorder stream: {bad[:3]}")
            cells.setdefault(agent, []).append((o, r))
            for x in r["rows"]:
                key = (agent, int(x["seed"]))
                if key in rows:
                    raise SystemExit(f"{o}: {key} {arm} twice")
                rows[key] = x
            for x in r.get("k_log", []):
                key = (agent, int(x["seed"]))
                if key in klog:
                    raise SystemExit(f"{o}: K fired twice in {key}")
                klog[key] = x
    if rep.fails:
        raise SystemExit("a cell appears twice")
    return rows, klog, cells


def require_keys(have, want, what: str) -> None:
    have, want = set(have), set(want)
    if have != want:
        miss, extra = sorted(want - have), sorted(have - want)
        raise SystemExit(f"{what}: {len(miss)} missing {miss[:3]}, {len(extra)} extra {extra[:3]}")


def eligible(rows: dict) -> dict:
    """(agent, deal) -> stratum, for games with a first eligible exit."""
    return {k: x["s26_stratum"] for k, x in rows.items() if int(x.get("s26_first_eligible_step", -1)) >= 0}


def scan_rows(scan: list[str], extension: bool) -> dict:
    """The AO26 scan: the three pinned lineages on exactly the declared blocks."""
    import shop26_check as c26
    global _SCAN
    _SCAN = list(scan)
    rows, _, _ = gather(scan, "AO26")
    want = {(a, d) for a in c26.MODEL_SHA256 for lo, hi in blocks(extension) for d in range(lo, hi + 1)}
    require_keys(rows, want, "scan (AO26)")
    return rows


_SCAN: list = []
_AO2_CELLS: dict = {}


def union_controls(ao: dict, extension: bool) -> tuple[list, list]:
    """Per block and lineage: the union and the 100 controls, chosen independently in each block (prereg 7.2-7.4)."""
    union, controls = [], []
    for blk in blocks(extension):
        for a in sorted({k[0] for k in ao}):
            mine = sorted(d for (b, d) in ao if b == a and in_range(d, blk))
            u = [d for d in mine if ao[(a, d)]["s26_copier_held_any"] or int(ao[(a, d)]["s26_first_eligible_step"]) >= 0]
            us = set(u)
            rest = sorted((d for d in mine if d not in us), key=lambda d: (control_key(a, d), d))[:N_CONTROLS]
            union += [(a, d) for d in u]
            controls += [(a, d) for d in sorted(rest)]
    return union, controls


def ao2_rows(ao: dict, ao2: list[str], extension: bool) -> tuple[dict, list, list]:
    """AO2's games: exactly each block's union and controls; the controls' rows equal AO26's (row fields, final state
    hash and action chain; `shop26_check.py control` checks the streams)."""
    import shop26_check as c26
    union, controls = union_controls(ao, extension)
    a2, _, b_cells = gather(ao2, "AO2")
    require_keys(a2, set(union) | set(controls), "AO2 (union and controls)")
    _AO2_CELLS.clear()
    _AO2_CELLS.update(b_cells)
    _, _, a_cells = gather(_SCAN, "AO26")
    bad = []
    for agent, deal in controls:                     # rows, final state, action chain and every compared stream
        a = next(r for _, r in a_cells[agent] if any(int(x["seed"]) == deal for x in r["rows"]))
        b = next(r for _, r in b_cells[agent] if any(int(x["seed"]) == deal for x in r["rows"]))
        streams, problems = c26.compared_streams(a, b)
        w = "; ".join(problems) or c26.game_diff(a, b, {deal: ao[(agent, deal)]}, {deal: a2[(agent, deal)]}, deal,
                                                 streams)
        if w:
            bad.append(((agent, deal), w))
    if bad:
        raise SystemExit(f"controls: AO2 differs from AO26 on {len(bad)} games, e.g. {bad[:3]}; no contrast opens")
    return a2, union, controls


def family_rows(family: str, scan: list[str], ao2: list[str] | None, extension: bool) -> tuple[dict, dict]:
    """(baseline rows, scan rows) of the family: AO26 for AO; for AO2 the AO2 games on the union and controls and
    AO26's elsewhere, which the passed controls license (prereg 7.3)."""
    ao = scan_rows(scan, extension)
    _, _, ca = gather(scan, "AO26")
    _BASE_FIRST.clear()
    _BASE_FIRST.update(first_rows(ca))
    if family == "AO":
        return ao, ao
    if not ao2:
        raise SystemExit("family AO2 needs --ao2")
    a2, _, _ = ao2_rows(ao, ao2, extension)
    own = first_rows(_AO2_CELLS)                     # AO2's own first rows on its games, AO26's elsewhere
    for k in set(a2):
        _BASE_FIRST.pop(k, None)
    _BASE_FIRST.update(own)
    return {k: a2.get(k, x) for k, x in ao.items()}, ao


def write_list(path: Path, keys) -> str:
    text = "".join(f"{a} {d}\n" for a, d in keys)
    path.write_text(text)
    return hashlib.sha256(text.encode()).hexdigest()


def name_of(blk: tuple[int, int]) -> str:
    return "initial" if blk == BLOCK else "extension"


# ------------------------------------------------------------------------------------------------ commands
def cmd_lists(scan: list[str], extension: bool, out_dir: str) -> None:
    ao = scan_rows(scan, extension)
    union, controls = union_controls(ao, extension)
    p = Path(out_dir)
    p.mkdir(parents=True, exist_ok=True)
    shas = {}
    for blk in blocks(extension):
        u = [k for k in union if in_range(k[1], blk)]
        c = [k for k in controls if in_range(k[1], blk)]
        n = name_of(blk)
        shas[f"ao2_union_{n}.txt"] = write_list(p / f"ao2_union_{n}.txt", u)
        shas[f"controls_{n}.txt"] = write_list(p / f"controls_{n}.txt", c)
        shas[f"ao2_list_{n}.txt"] = write_list(p / f"ao2_list_{n}.txt", u + c)
        for a in sorted({k[0] for k in ao}):
            print(json.dumps({"block": n, "agent": a, "union": sum(1 for k in u if k[0] == a),
                              "controls": sum(1 for k in c if k[0] == a)}))
    print(json.dumps({"sha256": shas}))


def extension_counts(scan: list[str], ao2: list[str]) -> dict:
    """Blueprint-only eligible games per family on the initial block: in total over 922000-926999, and per lineage over
    922000-925499. Counts only."""
    ao = scan_rows(scan, False)
    a2, _, _ = ao2_rows(ao, ao2, False)
    out = {}
    for fam, rows in {"AO": ao, "AO2": {k: a2.get(k, x) for k, x in ao.items()}}.items():
        el = {k: s for k, s in eligible(rows).items() if s == BP}
        out[fam] = {"total": len(el), "per_lineage_fit": {a: sum(1 for (b, d) in el if b == a and d <= FIT[0][1])
                                                          for a in sorted({k[0] for k in ao})}}
    out["extend"] = any(v["total"] < EXT_TOTAL or any(n < EXT_LINEAGE for n in v["per_lineage_fit"].values())
                        for v in (out["AO"], out["AO2"]))
    return out


def o2_readout(scan: list[str], ao2: list[str], extension: bool) -> dict:
    ao = scan_rows(scan, extension)
    a2, _, _ = ao2_rows(ao, ao2, extension)
    held = sorted(k for k, x in ao.items() if x["s26_copier_held_any"])
    d = [float(a2[k]["blinds"]) - float(ao[k]["blinds"]) for k in held]
    c = cr1(d, [k[1] for k in held])
    status: dict[str, int] = {}
    idle_ao = idle_ao2 = copiers = hidden = 0
    vs_ao = vs_live = 0
    _, _, cells = gather(scan, "AO26")
    for agent, lst in cells.items():
        for _, r in lst:
            for x in r.get("s26_exits", []):
                if not x.get("held_copiers"):
                    continue
                st = x.get("ao2_status") or ""
                if st == "":
                    raise SystemExit(f"o2: a held-copier exit without a shadow status ({agent} {x['seed']} {x['step']})")
                status[st] = status.get(st, 0) + 1
                if st == "hidden":
                    hidden += 1
                    continue
                if x.get("ao2_idle_ao") in ("", None) or x.get("ao2_idle_chosen") in ("", None):
                    raise SystemExit(f"o2: a public held-copier board without idle counts ({agent} {x['seed']} {x['step']})")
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


def cmd_k_lists(family: str, scan: list[str], ao2: list[str] | None, extension: bool, out_dir: str) -> None:
    fam, _ = family_rows(family, scan, ao2, extension)
    keys = sorted(eligible(fam))
    # one list per partition, each inside one block, so `shop26_check.py pairs` reads it against that block's
    # baseline out (Sol r3 2; review-diff r3): the tranche, the rest of the initial block, the extension
    parts = {"tranche": [TRANCHE]}
    if TRANCHE[1] < BLOCK[1]:
        parts["rest"] = [(TRANCHE[1] + 1, BLOCK[1])]
    if extension:
        parts["extension"] = [EXTENSION]
    p = Path(out_dir)
    p.mkdir(parents=True, exist_ok=True)
    out: dict = {"family": family, "eligible": len(keys), "partitions": {}}
    for name, rngs in parts.items():
        ks = [k for k in keys if any(in_range(k[1], r) for r in rngs)]
        # a list names only the lineages that have games (`read_deal_list` refuses an agent with no deals); the K run
        # passes only those as --agents, and an empty partition is run by nobody and checked "not exercised"
        sha = write_list(p / f"k_{family}_{name}.txt", ks)
        out["partitions"][name] = {"file": f"k_{family}_{name}.txt", "games": len(ks), "sha256": sha,
                                   "partition": " ".join(f"{lo}-{hi}" for lo, hi in rngs),
                                   "agents": sorted({a for a, _ in ks})}
    print(json.dumps(out, indent=1))


def _diffs(a: dict, b: dict, keys: list) -> tuple[list[float], list[int]]:
    miss = [k for k in keys if k not in a or k not in b]
    if miss:
        raise SystemExit(f"missing games for {len(miss)} keys, e.g. {miss[:3]}")
    return [float(a[k]["blinds"]) - float(b[k]["blinds"]) for k in keys], [k[1] for k in keys]


def first_rows(cells: dict) -> dict:
    """(agent, deal) -> the game's first eligible recorder row, from reconciled cells."""
    out = {}
    for agent, lst in cells.items():
        for _, r in lst:
            for e in r["s26_exits"]:
                if int(e["first_eligible"]) == 1:
                    out[(agent, int(e["seed"]))] = e
    return out


_BASE_FIRST: dict = {}


def k_cells(family: str, kk: list[str], kf: list[str] | None, want) -> tuple[dict, dict, dict]:
    """Kk and Kf rows and Kk's k_log, each holding exactly `want`, with the pairs check's core done here (Sol r5 2):
    each K game's first eligible exit equals its baseline's in the prefix fields, K fired there once, and Kk and Kf
    made the same trade. Needs `family_rows` first (it records the baseline's first eligible rows)."""
    import shop26_check as c26
    _, kk_arm, kf_arm = c26.FAMILY[family]
    rk, klog, ck = gather(kk, kk_arm)
    require_keys(rk, want, kk_arm)
    sides = [(rk, klog, first_rows(ck), kk_arm)]
    rf: dict = {}
    if kf is not None:
        rf, flog, cf = gather(kf, kf_arm)
        require_keys(rf, want, kf_arm)
        sides.append((rf, flog, first_rows(cf), kf_arm))
    bad = []
    for k in want:
        b = _BASE_FIRST.get(k)
        if b is None:
            bad.append((k, "no baseline first eligible row"))
            continue
        for _, log, fr, arm in sides:
            x, f = fr.get(k), log.get(k)
            if x is None or [str(x[p]) for p in c26.PREFIX] != [str(b[p]) for p in c26.PREFIX]:
                bad.append((k, arm, "prefix"))
            elif f is None or int(f["step"]) != int(x["step"]):
                bad.append((k, arm, "K did not fire at the first eligible exit"))
        if kf is not None and k in klog and k in sides[1][1] and \
                [str(klog[k].get(t)) for t in c26.TRADE] != [str(sides[1][1][k].get(t)) for t in c26.TRADE]:
            bad.append((k, "Kk and Kf trades differ"))
    if bad:
        raise SystemExit(f"K games: {len(bad)} fail the pairs checks, e.g. {bad[:3]}")
    return rk, rf, klog


def cmd_tranche(family: str, scan: list[str], ao2: list[str] | None, extension: bool, kk: list[str],
                kf: list[str]) -> None:
    fam, _ = family_rows(family, scan, ao2, extension)
    el = eligible(fam)
    tranche = sorted(k for k in el if in_range(k[1], TRANCHE))
    rk, rf, _ = k_cells(family, kk, kf, tranche)
    out = {"family": family}
    for name, sel in (("blueprint", lambda s: s == BP), ("pooled", lambda s: True)):
        keys = [k for k in tranche if sel(el[k])]
        g_full = len({k[1] for k, s in el.items() if sel(s)})
        for cname, (x, y) in (("Kk-base", (rk, fam)), ("Kf-base", (rf, fam))):
            d, cl = _diffs(x, y, keys)
            out[f"{name} {cname}"] = sizing(d, cl, g_full)
    print(json.dumps(out, indent=1))


def _side(o: str, agent: str, arm: str, deal: int) -> dict:
    import gzip
    return json.loads(gzip.open(Path(o) / "side" / f"{agent}_{arm}" / f"{deal}.json.gz", "rt").read())


def trade_labels(o: str, agent: str, arm: str, deal: int, row: dict, krow: dict | None) -> list[dict]:
    """A game's label group, checked against the side record and the game's one K firing (Sol r4 2, r5 4). The side
    record must name this deal and arm and hold one snapshot per recorder row and the game's label count; every label
    belongs to the K firing's step; a non-trade has none. For a trade the group is exactly `[buy]` (direct) or
    `[sale, buy]` (sale-funded) in `k_step` order, all flagged valid or all not. A group flagged valid must pass
    `shop26_stage_b.label_ok` with the trade's own sort ids, or the command stops. Returns the valid group, or [] for
    a group flagged invalid (it counts nowhere)."""
    import shop26_stage_b as s26
    side = _side(o, agent, arm, deal)
    if not (isinstance(side, dict) and isinstance(side.get("snapshots"), list) and isinstance(side.get("labels"), list)):
        raise SystemExit(f"{o} {agent} {arm} {deal}: malformed side record")
    if (side.get("deal"), side.get("arm"), len(side["snapshots"]), len(side["labels"])) != \
            (deal, arm, int(row["s26_exits_n"]), int(row.get("k_labels", 0))):
        raise SystemExit(f"{o} {agent} {arm} {deal}: side record does not match the game")
    labs = side["labels"]
    if krow is None or krow["outcome"] != "trade":
        if labs:
            raise SystemExit(f"{o} {agent} {arm} {deal}: labels without a K trade")
        return []
    if [int(lab["step"]) for lab in labs] != [int(krow["step"])] * len(labs):
        raise SystemExit(f"{o} {agent} {arm} {deal}: labels at another step than the K trade's ({krow['step']})")
    flags = {int(lab["pair_valid"]) for lab in labs}
    if not labs or flags == {0}:          # Sol r6: a capture the recorder marked invalid (a masked step skipped) counts 0
        return []
    want = ["buy"] if krow["path"] == "direct" else ["sale", "buy"]
    if flags != {1} or [lab["kind"] for lab in labs] != want or \
            [int(lab["k_step"]) for lab in labs] != list(range(len(want))):
        raise SystemExit(f"{o} {agent} {arm} {deal}: label group {[lab['kind'] for lab in labs]} flagged "
                         f"{sorted(flags)} does not match the {krow['path']} trade at step {krow['step']}")
    ids = {"copier_sid": int(krow["buy_sid"]), "sold_sid": None if krow["path"] == "direct" else int(krow["sell_sid"])}
    own = all(int(lab.get("copier_sid", -1)) == ids["copier_sid"] and
              (ids["sold_sid"] is None or int(lab.get("sold_sid") or -1) == ids["sold_sid"]) for lab in labs)
    if not own or not all(s26.label_ok({**lab, **ids}) for lab in labs):
        raise SystemExit(f"{o} {agent} {arm} {deal}: a label group flagged valid fails its checks")
    return labs


def coverage(family: str, kk: list[str], strata: dict, flags_agent: str | None) -> dict:
    """Per lineage, on the Blueprint-only stratum of the Kk arm: valid executed Blueprint purchases on fitting deals,
    the full-board sale-and-buy pairs among them, and evaluable full-board Blueprint probe paths (the rebuilt
    pre-sale state stepped through the sale reproduces the saved buy decision; prereg section 6). Every executed
    trade is also broken down by copier, decision type, board type and exit target."""
    import shop26_check as c26
    import shop26_stage_b as s26
    arm = c26.FAMILY[family][1]
    del flags_agent                               # Sol r4 4: the rebuild flags come from each cell's own identity
    out = {a: {"purchases": 0, "pairs": 0, "probe_paths": 0, "probe_paths_tried": 0, "breakdown": {}}
           for a in c26.MODEL_SHA256}
    _, _, cells = gather(kk, arm)
    for agent, lst in cells.items():
        c = out[agent]
        for o, r in lst:
            flags = dict(r["identity"]["flags"])
            rows = {int(x["seed"]): x for x in r["rows"]}
            for x in r["k_log"]:
                deal = int(x["seed"])
                labs = trade_labels(o, agent, arm, deal, rows[deal], x)
                if x["outcome"] != "trade":
                    continue
                valid = bool(labs)
                kind = ("sale" if x["path"] == "sale" else "direct") + ("_full" if int(x["pre_full"]) else "_free")
                key = f"{x['buy_key']}|{kind}|target {x.get('exit_target_key') or '-'}|{'valid' if valid else 'invalid'}"
                c["breakdown"][key] = c["breakdown"].get(key, 0) + 1
                if not valid or x["buy_key"] != "j_blueprint" or strata.get((agent, deal)) != BP:
                    continue
                if any(in_range(deal, f) for f in FIT):
                    c["purchases"] += 1
                    c["pairs"] += int(x["path"] == "sale" and int(x["pre_full"]) == 1)
                elif in_range(deal, PROBE) and x["path"] == "sale" and int(x["pre_full"]) == 1:
                    c["probe_paths_tried"] += 1
                    try:
                        ok, why = s26.sale_reaches_buy(flags, *labs), "differs"
                    except Exception as e:            # Fable r5: a rebuild that raises is named with its error
                        ok, why = False, f"{type(e).__name__}: {str(e)[:80]}"
                    c["probe_paths"] += int(ok)
                    if not ok:                        # Fable r4: a failed rebuild is named, never silent
                        c.setdefault("probe_paths_failed", []).append([deal, why])
    for c in out.values():
        c["short"] = {k: f"{c[k]} < {v}" for k, v in COVERAGE.items() if c[k] < v}
        c["met"] = not c["short"]
    return out


def bank(family: str, scan: list[str], ao2: list[str] | None, extension: bool, kk: list[str]) -> dict:
    """The fitting bank: every valid label of the Kk arm on fitting deals, in (lineage, deal, step, k_step) order;
    its sha256 over (lineage, deal, step, k_step, kind, row, obs sha256, mask, table). The Kk outs must hold exactly
    the family's eligible games (all partitions), so a partial bank is never hashed."""
    import shop26_check as c26
    arm = c26.FAMILY[family][1]
    fam, _ = family_rows(family, scan, ao2, extension)
    k_cells(family, kk, None, eligible(fam))           # exactly the eligible games, each with its K firing
    _, klog, cells = gather(kk, arm)
    rows = []
    for agent, lst in cells.items():
        for o, r in lst:
            for x in r["rows"]:
                deal = int(x["seed"])
                if not any(in_range(deal, f) for f in FIT):
                    continue
                for lab in trade_labels(o, agent, arm, deal, x, klog.get((agent, deal))):
                    rows.append((lineage(agent), deal, int(lab["step"]), int(lab["k_step"]), lab["kind"],
                                 int(lab["row"]), lab["obs_sha"], lab["mask_true"], lab["table"]))
    rows.sort(key=lambda t: t[:4])
    return {"family": family, "labels": len(rows),
            "sha256": hashlib.sha256(json.dumps(rows, separators=(",", ":")).encode()).hexdigest()}


HALF_WIDTH_ORDINARY = 0.11      # plan 3.5: an ordinary-deal comparison at 15 copies per arm (F6b)


def cmd_gate(family: str, scan: list[str], ao2: list[str] | None, extension: bool, kk: list[str], kf: list[str],
             flags_agent: str | None) -> None:
    fam, _ = family_rows(family, scan, ao2, extension)
    el = eligible(fam)
    rk, rf, klog = k_cells(family, kk, kf, el)
    scanned = sorted(fam)
    out: dict = {"family": family, "scanned_games": len(scanned), "extension": extension}
    for name in (*STRATA, "pooled"):
        keys = sorted(k for k, s in el.items() if name == "pooled" or s == name)
        out[name] = {"games": len(keys), "share": len(keys) / len(scanned)}
        for cname, (x, y) in (("V Kk-base", (rk, fam)), ("Kf-base", (rf, fam)), ("Kk-Kf", (rk, rf))):
            d, cl = _diffs(x, y, keys)
            out[name][cname] = cr1(d, cl)
        v = out[name]["V Kk-base"]["mean"]
        out[name]["share_x_V"] = None if v is None else out[name]["share"] * v
    d_all = [float(rk[k]["blinds"]) - float(fam[k]["blinds"]) if k in el else 0.0 for k in scanned]
    out["all_scan V"] = cr1(d_all, [k[1] for k in scanned])
    out["ordinary_deal_half_width"] = HALF_WIDTH_ORDINARY
    cov = coverage(family, kk, el, flags_agent)
    out["coverage"] = cov
    if family == "AO":
        out["limit"] = "AO kept: a copier K buys in Antes 1-2 is not ordered until Ante 3 (plan 3.5)"
    bp_keys = sorted(k for k, s in el.items() if s == BP)
    v = out[BP]["V Kk-base"]
    if not all(c["met"] for c in cov.values()):
        route = "HOLD: coverage missing (plan 3.5 gate 1): " + "; ".join(
            f"{a} " + ", ".join(f"{k} {txt}" for k, txt in c["short"].items()) for a, c in cov.items() if not c["met"])
    elif v["mean"] is None or v["mean"] <= 0:
        sold: dict[str, int] = {}
        causes: dict[str, int] = {}
        for k in bp_keys:
            x = klog.get(k)
            if x and x["outcome"] == "trade":
                name = x["sell_key"] or "(direct)"
                sold[name] = sold.get(name, 0) + 1
            elif x:
                cause = f"{x['outcome']}: {x.get('unsupported') or '-'}"
                causes[cause] = causes.get(cause, 0) + 1
        traded = [k for k in bp_keys if klog.get(k, {}).get("outcome") == "trade"]
        removed = [k for k in traded if int(rf[k].get("k_copier_removed") or 0)]
        resold = sum(1 for k in removed if str(rf[k].get("k_removed_sold")) in ("1", "True"))
        out["stop_report"] = {"interval": [v["lo"], v["hi"]], "k_sold": dict(sorted(sold.items())),
                              "kf_copier_removed": f"{len(removed)} of {len(traded)} trades",
                              "kf_copier_resold": resold, "kf_removed_otherwise": len(removed) - resold,
                              "k_no_trade_causes": dict(sorted(causes.items())),
                              "gain_still_compatible": None if v["hi"] is None else max(0.0, v["hi"]),
                              "caveat": "the interval bounds the scripted trade's effect (K's rule); what a taught "
                                        "policy would gain from copiers is a separate effect Stage B does not measure"}
        route = (f"STOP: V for Blueprint at or below zero (plan 3.5 gate 2); interval {v['lo']}..{v['hi']}; "
                 f"details in stop_report")
    elif v["lo"] is None:
        route = "C1: value not confirmed (interval unavailable, fewer than two clusters)"
    elif v["lo"] > 0:
        route = "C1: value confirmed"
    else:
        route = "C1: value not confirmed (interval spans zero)"
    out["route"] = route
    print(json.dumps(out, indent=1, default=str))


def role_digests(outs: list[str] | None, block: str | None = None) -> list[list[str]]:
    """[block name, digest] of each out, sorted; an out's games all lie in one block. With `block`, only that block's
    outs. The decision records hold these, and later steps compare them (Sol r5 2)."""
    import shop26_check as c26
    out = []
    for o in outs or []:
        if o == "-":
            continue
        blks = {block_of(int(x["seed"])) for r in c26.cells(_load(o), c26.Report(quiet=True), o).values()
                for x in r["rows"]}
        if len(blks) != 1 or None in blks:
            raise SystemExit(f"{o}: an out's games must lie in one declared block, not {sorted(map(str, blks))}")
        n = name_of(blks.pop())
        if block in (None, n):
            out.append([n, digest(o)])
    return sorted(out)


def same_inputs(rec: dict, path: str, role: str, have: list) -> None:
    if rec["inputs"][role] != have:
        raise SystemExit(f"{path}: the {role} results differ from the ones this decision read "
                         f"({len(have)} given, {len(rec['inputs'][role])} recorded)")


def write_record(path: str, body: dict) -> None:
    """A decision record (Sol r4 2): what a step decided and the sha256 of the results it read. Later steps require it,
    so a readout cannot run past or around a decision."""
    if Path(path).exists():
        raise SystemExit(f"{path} exists: a decision record is written once")
    Path(path).write_text(json.dumps(body, indent=1, sort_keys=True))


def check_record(path: str, step: str, **want) -> dict:
    rec = json.loads(Path(path).read_text())
    bad = {k: (rec.get(k), v) for k, v in {"step": step, **want}.items() if rec.get(k) != v}
    if bad:
        raise SystemExit(f"{path}: this command does not follow the recorded decision {bad}")
    return rec


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)

    def common(s, ao2_required=False):
        s.add_argument("--smoke", action="store_true", help="the smoke's deals 972000-972009 as the block")
        s.add_argument("--scan", nargs="+", required=True)
        s.add_argument("--ao2", nargs="+", required=ao2_required)
        s.add_argument("--extension", action="store_true", help="the extension block 927000-929999 was taken")
    a = sub.add_parser("lists")
    common(a)
    a.add_argument("--extension-record", default=None)
    a.add_argument("--dir", required=True)
    e = sub.add_parser("extension")
    e.add_argument("--scan", nargs="+", required=True)
    e.add_argument("--ao2", nargs="+", required=True)
    e.add_argument("--smoke", action="store_true")
    e.add_argument("--record", required=True, help="write the extension decision record here")
    o = sub.add_parser("o2")
    common(o, True)
    o.add_argument("--extension-record", required=True)
    o.add_argument("--record", required=True, help="write the reorder decision record here")
    for name in ("k-lists", "tranche", "gate"):
        s = sub.add_parser(name)
        s.add_argument("family", choices=("AO", "AO2"))
        common(s)
        if name == "k-lists":
            s.add_argument("--dir", required=True)
        else:
            s.add_argument("--kk", nargs="+", required=True)
            s.add_argument("--kf", nargs="+", required=True)
        if name == "gate":
            s.add_argument("--flags-agent", default=None, help="ignored: rebuild flags come from each cell's identity")
        s.add_argument("--o2-record", required=True, help="the reorder decision record (o2 --record)")
    sl = sub.add_parser("scan-list")
    sl.add_argument("--block", choices=("initial", "extension", "smoke"), required=True)
    sl.add_argument("--out", required=True)
    b = sub.add_parser("bank")
    b.add_argument("family", choices=("AO", "AO2"))
    common(b)
    b.add_argument("--kk", nargs="+", required=True)
    b.add_argument("--o2-record", required=True)
    args = p.parse_args()
    if getattr(args, "record", None) and Path(args.record).exists():   # Fable r5: before the readout runs
        raise SystemExit(f"{args.record} exists: a decision record is written once")
    if getattr(args, "smoke", False):
        if getattr(args, "extension", False):
            raise SystemExit("--smoke has no extension")
        use_smoke()
    if args.cmd in ("k-lists", "tranche", "gate", "bank"):   # only the selected family, on the decided blocks and
        rec = check_record(args.o2_record, "o2", reorder=args.family, extension=args.extension, smoke=args.smoke)
        same_inputs(rec, args.o2_record, "scan", role_digests(args.scan))        # the very results it read
        if args.family == "AO2" or args.ao2:
            same_inputs(rec, args.o2_record, "ao2", role_digests(args.ao2))
    if args.cmd == "lists" and args.extension:              # the extension's lists only after the decision to extend
        if not args.extension_record:
            raise SystemExit("lists --extension needs --extension-record")
        rec = check_record(args.extension_record, "extension", extend=True, smoke=args.smoke)
        same_inputs(rec, args.extension_record, "scan", role_digests(args.scan, "initial"))
    if args.cmd == "scan-list":
        import shop26_check as c26
        lo, hi = {"initial": BLOCK, "extension": EXTENSION, "smoke": SMOKE}[args.block]
        sha = write_list(Path(args.out), [(a, d) for a in c26.MODEL_SHA256 for d in range(lo, hi + 1)])
        print(json.dumps({"block": args.block, "deals": f"{lo}-{hi}", "lineages": 3, "sha256": sha}))
    elif args.cmd == "lists":
        cmd_lists(args.scan, args.extension, args.dir)
    elif args.cmd == "extension":
        res = extension_counts(args.scan, args.ao2)
        if args.smoke:                                       # the smoke never extends (prereg 10, Sol r5 1)
            res["extend"], res["reason"] = False, "smoke: no extension block"
        write_record(args.record, {"step": "extension", "extend": res["extend"], "smoke": args.smoke,
                                   "inputs": {"scan": role_digests(args.scan), "ao2": role_digests(args.ao2)}})
        print(json.dumps(res, indent=1))
    elif args.cmd == "o2":
        ext = check_record(args.extension_record, "extension", extend=args.extension, smoke=args.smoke)
        for role, outs in (("scan", args.scan), ("ao2", args.ao2)):       # the initial block as the decision read it
            same_inputs(ext, args.extension_record, role, role_digests(outs, "initial"))
        res = o2_readout(args.scan, args.ao2, args.extension)
        write_record(args.record, {"step": "o2", "reorder": res["reorder"], "extension": args.extension,
                                   "smoke": args.smoke, "extension_record": hashlib.sha256(
                                       json.dumps(ext, sort_keys=True).encode()).hexdigest(),
                                   "inputs": {"scan": role_digests(args.scan), "ao2": role_digests(args.ao2)}})
        print(json.dumps(res, indent=1))
    elif args.cmd == "k-lists":
        cmd_k_lists(args.family, args.scan, args.ao2, args.extension, args.dir)
    elif args.cmd == "tranche":
        cmd_tranche(args.family, args.scan, args.ao2, args.extension, args.kk, args.kf)
    elif args.cmd == "gate":
        cmd_gate(args.family, args.scan, args.ao2, args.extension, args.kk, args.kf, args.flags_agent)
    else:
        print(json.dumps(bank(args.family, args.scan, args.ao2, args.extension, args.kk), indent=1))


if __name__ == "__main__":
    main()
