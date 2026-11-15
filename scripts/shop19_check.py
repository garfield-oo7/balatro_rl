"""shop19 evaluation side (notes/decisions/rust_port/shop19_plan.md sections 2-6; Sol plan r1 as relayed by the
coordinator): noise or training-deal stream. Eighteen plain +1M continuations of the shop13c finals, reseeded: R cells
(replayed stream TRAIN{K}x: shop19ra/rb/rc, PPO seed K+20/30/40) and F cells (fresh stream TRAIN{seed}x: shop19fa/fb/fc,
PPO seed K+50/60/70), lineage K = 1-3; shop18c_sK (R) and shop18d_sK (F) re-evaluated beside them, descriptive only.
Plays nothing, trains nothing, never calls git. `verify-pins`, `expected` and `record` need the engine / torch;
`lanes` reads run folders; `validity` and `readout` read JSON (readout imports rust_scripted_shop for the diagnostics).

    shop19_check.py lanes       --json-out out/lanes.json [--runs-dir DIR]
    shop19_check.py verify-pins --pins out/finals.sha256 --lanes out/lanes.json
    shop19_check.py expected    --lanes out/lanes.json --out out/E19.json [--agents A ...]   (--agents: smoke only)
    shop19_check.py agents      --expected out/E19.json --block fresh|panel|smoke             (the agent list, one line)
    shop19_check.py validity    --block fresh|panel|smoke --results R.json --expected out/E19.json --json-out V.json
    shop19_check.py record      --block fresh|panel --validity V.json --results R.json --data-out DIR [--entry E]
    shop19_check.py readout     --lanes out/lanes.json --fresh-validity VF.json --fresh-results RF.json
                                [--panel-validity VP.json --panel-results RP.json] --out out/readout.json [--block smoke]

**Blocks.** fresh 950000-950999 (1,000 never-played deals, arm AO, every evaluated agent; the primary), panel
100000-100299 (arms A and AO, the shop19 copies; descriptive), smoke 960000-960009 (arm AO; the build smoke only, never
recorded). The fresh block is reserved for the pipeline's evaluation: the smoke block is the only other one accepted.

**lanes.** Per shop19 copy: done (gates/lane_done and final.zip), gate-stopped (`<name>_stopped_*`), recovered
(`<name>.recovery_attempt` or manifest recoveries), crash restarts (`<name>_crashed_*`, moved aside by the pipeline), and
the design read from the manifest: args.seed = the PPO seed of the mapping, args.deal_seed = K for R and absent for F,
args.reseed true, effective.seed = args.seed, init_from = shop13c_sK/final.zip. A design mismatch refuses `expected`.

**expected.** The identities `rust_shop_panel.identity()` gives for the evaluated agents (shop18c/d_sK and the done
shop19 copies, +ov2) under arms A and AO; within a lineage every agent has its own model hash (equal hashes would mean
two copies trained identically: the seed bug Sol r1 found); per agent AO without `ao` equals A.

**validity.** Exactly one job per cell of the block; per cell the block's deals once each, masked_taken 0, no dead end,
one game_end row per deal, none truncated; AO accounting; identity equal to E19's. PASS or INVALID RUN.

**readout (plan section 3, with the coordinator's Sol r1 rule).** y = a copy's mean blinds beaten over the fresh block.
S = sum_K (mean F_K - mean R_K) / 3; s^2 pooled within the six cells, df = sum over cells (n_c - 1);
SE = s * sqrt(sum_K (1/n_FK + 1/n_RK) / 9); 95% CI with t(df). FRESH HELPS if lower > 0, REPLAY HELPS if upper < 0, else
NO MEASURED READING; an empty cell gives no S. The confirmatory reading is printed only when all 18 lanes finished with no
gate stop and no recovery (crash restarts from scratch are flagged, allowed); otherwise "NO CONFIRMATORY READING (lane
stopped/recovered)" and the survivors' numbers labelled descriptive. N = s (copy-mean sd at m = 1,000, conditional on
the block) with its chi-square 95% CI, also s_R and s_F. Deal part (descriptive): per cell the mean over copy pairs of
var_deals(y_a - y_b) / (2 m), pooled with weights n_c - 1; sigma_train^2 = s^2 - deal part (point only). Budget: copies
per arm for +0.15, 80% power, two-sided 5% = 2 (1.96 + 0.8416)^2 s^2 / 0.15^2 at s and at s's upper CI end.
Heteroscedastic sensitivity: Var(S) = (1/9) sum_K (s_F^2/n_FK + s_R^2/n_RK), Satterthwaite df. Descriptive: S with
shop18c as an R copy and shop18d as an F copy; S without recovered F copies; the lineage-blocked deal-paired F - R per
deal with its deal-only 95% interval (fixed copies); Antes 1-4 and from Ante 5; wins; per-copy means; panel A and AO per
copy; the Obelisk tracking line (shop16_check's code).
"""
from __future__ import annotations

import argparse
import collections
import glob
import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import shop09_check as sc  # noqa: E402
import shop10_check as s10  # noqa: E402
import shop11_check as s11  # noqa: E402
import shop14_check as s14  # noqa: E402
import shop16_check as s16  # noqa: E402

COPIES = (1, 2, 3)
R_RUNS = ("shop19ra", "shop19rb", "shop19rc")
F_RUNS = ("shop19fa", "shop19fb", "shop19fc")
RUNS_NEW = R_RUNS + F_RUNS
OLD_ROLE = {"shop18c": "R", "shop18d": "F"}           # descriptive companions, re-evaluated on the fresh block
SEED_STEP = {"shop19ra": 20, "shop19rb": 30, "shop19rc": 40, "shop19fa": 50, "shop19fb": 60, "shop19fc": 70}
PANEL = range(100_000, 100_300)
FRESH = range(950_000, 951_000)
SMOKE = range(960_000, 960_010)
BLOCKS = {"fresh": FRESH, "panel": PANEL, "smoke": SMOKE}
BLOCK_ARMS = {"fresh": ("AO",), "panel": ("A", "AO"), "smoke": ("AO",)}
DELTA, Z_A, Z_B = 0.15, 1.96, 0.8416                  # budget line: +0.15, two-sided 5%, 80% power
BUDGET_ROUTE = 12                                     # plan section 9 item 4: copies per arm at s's point estimate
RUNS = s10.RUNS
PANEL_DATA = ROOT / "data" / "jackdaw_0.2.3"
DEFAULT_FRESH_DATA = ROOT / "data" / "shop19_fresh950000"
LANES_TOOL, EXPECTED_TOOL, VALIDITY_TOOL, READOUT_TOOL = ("shop19_check lanes", "shop19_check expected",
                                                        "shop19_check validity", "shop19_check readout")
DEFAULT_ENTRY = {"fresh": "shop19 stream, fresh 950000-950999 (AO)", "panel": "shop19 stream, panel (A, AO)"}
FRESH_HELPS, REPLAY_HELPS, NMR = "FRESH HELPS", "REPLAY HELPS", "NO MEASURED READING"
NO_CONFIRM = "NO CONFIRMATORY READING (lane stopped/recovered)"

Refused = sc.Refused
rel, resolve, sha256_file, canonical, fmt = sc.rel, sc.resolve, sc.sha256_file, sc.canonical, sc.fmt


# ------------------------------------------------------------------------------------------------ names
def role(run: str) -> str:
    return "R" if run in R_RUNS or OLD_ROLE.get(run) == "R" else "F"


def ppo_seed(run: str, k: int) -> int:
    return k + SEED_STEP[run]


def deal_seed(run: str, k: int) -> int | None:
    return k if run in R_RUNS else None


def agent(run: str, k: int) -> str:
    return f"{run}_s{k}+ov2"


def split_agent(a: str) -> tuple[str, int]:
    base = a.removesuffix("+ov2")
    run, k = base.rsplit("_s", 1)
    return run, int(k)


def cell(run: str, k: int, arm: str) -> str:
    return sc.cell_name(agent(run, k), arm)


def model_path(run: str, k: int) -> str:
    return f"{RUNS}/{run}_s{k}/final.zip"


def block_of(name: str) -> range:
    if name not in BLOCKS:
        raise Refused(f"--block {name}: only fresh ({FRESH.start}..{FRESH.stop - 1}), panel or smoke")
    return BLOCKS[name]


def strip_ao(ident) -> dict:
    return {k: v for k, v in (ident or {}).items() if k != "ao"}


# ------------------------------------------------------------------------------------------------ statistics
def _betacf(a: float, b: float, x: float) -> float:
    """Continued fraction of the regularized incomplete beta (Lentz; Numerical Recipes betacf)."""
    tiny, qab, qap, qam = 1e-300, a + b, a + 1.0, a - 1.0
    c, d = 1.0, 1.0 - qab * x / qap
    d = 1.0 / (d if abs(d) > tiny else tiny)
    h = d
    for m in range(1, 400):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        d = 1.0 / (d if abs(d) > tiny else tiny)
        c = 1.0 + aa / c
        c = c if abs(c) > tiny else tiny
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        d = 1.0 / (d if abs(d) > tiny else tiny)
        c = 1.0 + aa / c
        c = c if abs(c) > tiny else tiny
        de = d * c
        h *= de
        if abs(de - 1.0) < 1e-15:
            break
    return h


def betainc(a: float, b: float, x: float) -> float:
    """Regularized incomplete beta I_x(a, b)."""
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    lb = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log1p(-x)
    if x < (a + 1.0) / (a + b + 2.0):
        return math.exp(lb) * _betacf(a, b, x) / a
    return 1.0 - math.exp(lb) * _betacf(b, a, 1.0 - x) / b


def gammainc_p(a: float, x: float) -> float:
    """Regularized lower incomplete gamma P(a, x) (series below a + 1, continued fraction above)."""
    if x <= 0.0:
        return 0.0
    gln = math.lgamma(a)
    if x < a + 1.0:
        ap, s, d = a, 1.0 / a, 1.0 / a
        for _ in range(10_000):
            ap += 1.0
            d *= x / ap
            s += d
            if abs(d) < abs(s) * 1e-16:
                break
        return s * math.exp(-x + a * math.log(x) - gln)
    tiny = 1e-300
    b = x + 1.0 - a
    c, d = 1.0 / tiny, 1.0 / b
    h = d
    for i in range(1, 10_000):
        an = -i * (i - a)
        b += 2.0
        d = an * d + b
        d = 1.0 / (d if abs(d) > tiny else tiny)
        c = b + an / c
        c = c if abs(c) > tiny else tiny
        de = d * c
        h *= de
        if abs(de - 1.0) < 1e-16:
            break
    return 1.0 - math.exp(-x + a * math.log(x) - gln) * h


def t_cdf(t: float, df: float) -> float:
    tail = 0.5 * betainc(df / 2.0, 0.5, df / (df + t * t))
    return 1.0 - tail if t >= 0 else tail


def chi2_cdf(x: float, df: float) -> float:
    return gammainc_p(df / 2.0, x / 2.0)


def _bisect(f, p: float, lo: float, hi: float) -> float:
    for _ in range(200):
        mid = (lo + hi) / 2.0
        if f(mid) < p:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2.0


def t_ppf(p: float, df: float) -> float:
    """Quantile of Student's t (bisection on t_cdf); scipy is not required."""
    if p == 0.5:
        return 0.0
    if p < 0.5:
        return -t_ppf(1.0 - p, df)
    return _bisect(lambda t: t_cdf(t, df), p, 0.0, 1e4)


def chi2_ppf(p: float, df: float) -> float:
    return _bisect(lambda x: chi2_cdf(x, df), p, 0.0, df + 200.0 * math.sqrt(2.0 * df) + 200.0)


def pooled(groups) -> tuple[float | None, int]:
    """(pooled within-group variance, df = sum (n_g - 1)); groups of fewer than two values add nothing."""
    ss, df = 0.0, 0
    for g in groups:
        g = np.asarray(g, dtype=float)
        if len(g) >= 2:
            ss += float(((g - g.mean()) ** 2).sum())
            df += len(g) - 1
    return (ss / df if df else None), df


def sd_ci(s2: float | None, df: int, level: float = 0.95) -> dict:
    """s and its chi-square interval on df degrees of freedom."""
    if s2 is None or df < 1:
        return {"s": None, "df": df, "lower": None, "upper": None}
    a = (1.0 - level) / 2.0
    return {"s": math.sqrt(s2), "df": df, "lower": math.sqrt(s2 * df / chi2_ppf(1.0 - a, df)),
            "upper": math.sqrt(s2 * df / chi2_ppf(a, df))}


def budget(s: float | None) -> float | None:
    """Copies per arm for +DELTA at 80% power, two-sided 5%, independent arms, normal approximation."""
    return None if s is None else 2.0 * (Z_A + Z_B) ** 2 * s * s / DELTA ** 2


def verdict(lower: float, upper: float) -> str:
    if lower > 0:
        return FRESH_HELPS
    if upper < 0:
        return REPLAY_HELPS
    return NMR


def primary(y: dict[tuple[int, str], list[float]]) -> dict:
    """The plan's S from copy means y[(K, 'R'|'F')] (general cell counts). An empty cell gives no S."""
    n = {f"{k}{r}": len(y.get((k, r), [])) for k in COPIES for r in "RF"}
    out: dict = {"n": n}
    s2, df = pooled([y.get((k, r), []) for k in COPIES for r in "RF"])
    sR2, dfR = pooled([y.get((k, "R"), []) for k in COPIES])
    sF2, dfF = pooled([y.get((k, "F"), []) for k in COPIES])
    out["N"] = {"all": sd_ci(s2, df), "R": sd_ci(sR2, dfR), "F": sd_ci(sF2, dfF)}
    s_all = out["N"]["all"]
    out["budget"] = {"at_s": budget(s_all["s"]), "at_s_upper": budget(s_all["upper"])}
    if any(v == 0 for v in n.values()):
        out["S"] = None
        out["reason"] = "an empty cell: no S (cell sizes " + ", ".join(f"{c} {v}" for c, v in n.items()) + ")"
        return out
    S = sum(np.mean(y[(k, "F")]) - np.mean(y[(k, "R")]) for k in COPIES) / len(COPIES)
    inv = sum(1.0 / len(y[(k, "F")]) + 1.0 / len(y[(k, "R")]) for k in COPIES)
    out["S"] = float(S)
    out["df"] = df
    if s2 is None:
        out["reason"] = "residual df 0: uncertainty unavailable"
        return out
    se = math.sqrt(s2 * inv / len(COPIES) ** 2)
    t = t_ppf(0.975, df)
    out.update(s=math.sqrt(s2), se=se, t=t, lower=S - t * se, upper=S + t * se)
    out["verdict"] = verdict(out["lower"], out["upper"])
    if sR2 is not None and sF2 is not None:                 # heteroscedastic sensitivity (descriptive)
        aF = sum(1.0 / len(y[(k, "F")]) for k in COPIES) / len(COPIES) ** 2
        aR = sum(1.0 / len(y[(k, "R")]) for k in COPIES) / len(COPIES) ** 2
        v = aF * sF2 + aR * sR2
        den = (aF * sF2) ** 2 / dfF + (aR * sR2) ** 2 / dfR
        hdf = v * v / den if den > 0 else float("inf")
        th = t_ppf(0.975, hdf) if math.isfinite(hdf) else Z_A
        out["hetero"] = {"se": math.sqrt(v), "df": hdf, "t": th, "lower": S - th * math.sqrt(v), "upper": S + th * math.sqrt(v)}
    return out


def deal_part(vectors: dict[tuple[int, str], list[np.ndarray]]) -> dict:
    """Per cell the mean over unordered copy pairs of var_deals(y_a - y_b) / (2 m); pooled with weights n_c - 1."""
    per, wsum, tot = {}, 0, 0.0
    for key, vs in sorted(vectors.items()):
        if len(vs) < 2:
            continue
        m = len(vs[0])
        pairs = [float(np.var(vs[a] - vs[b], ddof=1)) / (2 * m) for a in range(len(vs)) for b in range(a + 1, len(vs))]
        per[f"{key[0]}{key[1]}"] = float(np.mean(pairs))
        tot += (len(vs) - 1) * per[f"{key[0]}{key[1]}"]
        wsum += len(vs) - 1
    return {"per_cell": per, "pooled": tot / wsum if wsum else None}


def sigma_train(s: float | None, dp: float | None) -> dict:
    if s is None or dp is None:
        return {"sigma_train2": None, "sigma_train": None, "note": "not computable"}
    v = s * s - dp
    return {"sigma_train2": v, "sigma_train": math.sqrt(v) if v > 0 else 0.0,
            "note": "negative: the deal part exceeds s^2 (clipped to 0)" if v < 0 else ""}


def blocked_paired(vectors: dict[tuple[int, str], list[np.ndarray]]) -> dict | None:
    """Per deal: mean over K of (mean of F_K copies - mean of R_K copies); its deal-only 95% interval (fixed copies)."""
    if any(not vectors.get((k, r)) for k in COPIES for r in "RF"):
        return None
    d = np.mean([np.mean(vectors[(k, "F")], 0) - np.mean(vectors[(k, "R")], 0) for k in COPIES], 0)
    m, h = sc.ci(d)
    return {"D": m, "h": h, "lower": m - h, "upper": m + h, "better": int((d > 0).sum()), "worse": int((d < 0).sum())}


# ------------------------------------------------------------------------------------------------ lanes
def lane_state(runs_dir: Path, run: str, k: int) -> dict:
    name = f"{run}_s{k}"
    d = runs_dir / name
    st = {"name": name, "done": (d / "final.zip").exists() and (runs_dir / f"{name}.gates/lane_done").exists(),
          "stopped": sorted(Path(p).name for p in glob.glob(str(runs_dir / f"{name}_stopped_*")) if not p.endswith(".gates")),
          "crash_restarts": sorted(Path(p).name for p in glob.glob(str(runs_dir / f"{name}_crashed_*")) if not p.endswith(".gates")),
          "recovery_attempt": (runs_dir / f"{name}.recovery_attempt").exists(), "design_failures": []}
    m = {}
    if (d / "manifest.json").exists():
        m = json.loads((d / "manifest.json").read_text())
    st["recoveries"] = len(m.get("recoveries", []))
    st["recovered"] = st["recovery_attempt"] or st["recoveries"] > 0
    if st["done"]:
        a = m.get("args") or {}
        want = {"seed": ppo_seed(run, k), "deal_seed": deal_seed(run, k), "reseed": True}
        got = {"seed": a.get("seed"), "deal_seed": a.get("deal_seed"), "reseed": a.get("reseed")}
        if got != want:
            st["design_failures"].append(f"{name}: manifest args {got} are not {want}")
        eff = (m.get("effective") or {}).get("seed")
        if eff != ppo_seed(run, k):
            st["design_failures"].append(f"{name}: effective.seed {eff} is not {ppo_seed(run, k)}")
        init = (m.get("init_from") or {}).get("path", "")
        if not str(init).endswith(f"shop13c_s{k}/final.zip"):
            st["design_failures"].append(f"{name}: init_from {init} is not shop13c_s{k}/final.zip")
        for r in m.get("recoveries", []):
            ra = r.get("args") or {}
            if (ra.get("seed"), ra.get("deal_seed"), ra.get("reseed")) != (want["seed"], want["deal_seed"], True):
                st["design_failures"].append(f"{name}: a recovery's args differ from the design")
        st["seed"], st["deal_seed"] = a.get("seed"), a.get("deal_seed")
    return st


def lanes_doc(runs_dir: Path) -> dict:
    L = {f"{run}_s{k}": lane_state(runs_dir, run, k) for run in RUNS_NEW for k in COPIES}
    all_done = all(v["done"] for v in L.values())
    clean = all_done and not any(v["stopped"] or v["recovered"] for v in L.values())
    return {"tool": LANES_TOOL, "runs_dir": rel(runs_dir), "lanes": L, "all_done": all_done, "confirmatory": clean,
            "design_failures": [f for v in L.values() for f in v["design_failures"]]}


def cmd_lanes(a) -> int:
    D = lanes_doc(resolve(a.runs_dir))
    p = resolve(a.json_out)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(s10.text_json(D))
    for v in D["lanes"].values():
        print(f"{v['name']}: {'done' if v['done'] else 'NOT DONE'}; stopped {v['stopped'] or '-'}; recovered "
              f"{v['recovered']}; crash restarts {v['crash_restarts'] or '-'}; seed {v.get('seed')} deal seed {v.get('deal_seed')}")
    print("\n".join(f"FAIL {f}" for f in D["design_failures"]))
    print(f"lanes: all done {D['all_done']}; confirmatory {D['confirmatory']}; design {'OK' if not D['design_failures'] else 'FAIL'}")
    return 1 if D["design_failures"] else 0


def load_lanes(path) -> dict:
    D, _ = s10.load_doc(resolve(path), LANES_TOOL)
    if D.get("design_failures"):
        raise Refused([f"lanes: {f}" for f in D["design_failures"]])
    return D


def done_new(L: dict) -> list[tuple[str, int]]:
    return [(run, k) for run in RUNS_NEW for k in COPIES if L["lanes"][f"{run}_s{k}"]["done"]
            and not L["lanes"][f"{run}_s{k}"]["stopped"]]


# ------------------------------------------------------------------------------------------------ pins
def cmd_verify_pins(a) -> int:
    try:
        L = load_lanes(a.lanes)
    except Refused as e:
        print("\n".join(f"REFUSED {r}" for r in e.reasons) + "\nverify-pins: FAIL")
        return 1
    want = {f"{run}_s{k}/final.zip": model_path(run, k) for run, k in done_new(L) + [(o, k) for o in OLD_ROLE for k in COPIES]}
    bad, seen, used = [], [], collections.Counter()
    for line in resolve(a.pins).read_text().splitlines():
        if not line.strip():
            continue
        sha, p = line.split()[0], line.split()[-1]
        key = next((w for w in want if p in (w, want[w]) or p.endswith("/" + w)), None)
        if key is None:
            bad.append(f"unexpected pin line for {p}")
            continue
        used[key] += 1
        f = resolve(want[key])
        got = sha256_file(f) if f.exists() else None
        seen.append(f"{want[key]} sha256 {got} (pin {sha})")
        if got != sha:
            bad.append(f"{want[key]}: sha256 {str(got)[:16]} is not the pinned {sha[:16]}")
    bad += [f"{w}: {used[w]} pin lines (need exactly one)" for w in want if used[w] != 1]
    try:
        import public_view as pv
        d = pv.digest()
        seen.append(f"public_view.digest() {d}")
        if d != s10.V2_DIGEST:
            bad.append(f"public_view.digest() {d[:16]} is not shop10's frozen {s10.V2_DIGEST[:16]}")
    except ImportError as e:
        bad.append(f"public_view not importable: {e!r}")
    print("\n".join(seen + [f"FAIL {b}" for b in bad] + [f"verify-pins: {'PASS' if not bad else 'FAIL'}"]))
    return 1 if bad else 0


# ------------------------------------------------------------------------------------------------ expected
def block_agents(E: dict, block: str) -> list[str]:
    """The agents a block evaluates: every expected agent on fresh/smoke, the shop19 ones on the panel."""
    ags = E["agents"]
    if block == "panel":
        return [x for x in ags if split_agent(x)[0] in RUNS_NEW]
    return list(ags)


def block_cells(E: dict, block: str) -> list[str]:
    return [sc.cell_name(x, arm) for x in block_agents(E, block) for arm in BLOCK_ARMS[block]]


def pair_failures(idents: dict, agents: list[str], arms) -> list[str]:
    """Per lineage every agent has its own model hash; with arm A, AO without `ao` equals A and they share one hash;
    no identity carries `lh`. `idents` maps cell name to identity."""
    bad = []
    by_k: dict[int, dict[str, str]] = collections.defaultdict(dict)
    for x in agents:
        io = idents.get(sc.cell_name(x, "AO")) or {}
        if "lh" in io or "ao" not in io:
            bad.append(f"{x}: the AO identity must carry ao and no lh")
        if "A" in arms:
            ia = idents.get(sc.cell_name(x, "A")) or {}
            if ia.get("model_sha256") != io.get("model_sha256") or not ia.get("model_sha256"):
                bad.append(f"{x}: arms A and AO do not share one model hash")
            if "ao" in ia or "lh" in ia:
                bad.append(f"{x}: the A identity carries ao or lh")
            if canonical(strip_ao(io)) != canonical(ia):
                bad.append(f"{x}: the AO identity without ao differs from A's in {sc.differing_keys(strip_ao(io), ia)}")
        by_k[split_agent(x)[1]][x] = io.get("model_sha256")
    for k, h in sorted(by_k.items()):
        if len({v for v in h.values() if v}) != len(h):
            bad.append(f"lineage {k}: model hashes are not all different {h} (two copies trained identically?)")
    return bad


def cmd_expected(a) -> int:
    import rust_shop_panel as rsp
    if a.agents:
        agents = list(a.agents)
    else:
        try:
            L = load_lanes(a.lanes)
        except Refused as e:
            print("\n".join(f"REFUSED {r}" for r in e.reasons) + "\nexpected: nothing written")
            return 1
        agents = [agent(o, k) for o in OLD_ROLE for k in COPIES] + [agent(run, k) for run, k in done_new(L)]
    cells = {}
    for x in agents:
        run, k = split_agent(x)
        path, flags = rsp.agent_row(x)
        if path != model_path(run, k):
            print(f"REFUSED {x}: registry model {path} is not {model_path(run, k)}\nexpected: nothing written")
            return 1
        for arm in ("A", "AO"):
            cells[sc.cell_name(x, arm)] = rsp.identity(path, flags, arm)
    bad = pair_failures(cells, agents, ("A", "AO"))
    if bad:
        print("\n".join(f"REFUSED {b}" for b in bad) + "\nexpected: nothing written")
        return 1
    out = resolve(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(s10.text_json({"tool": EXPECTED_TOOL, "agents": agents, "cells": cells}))
    print(f"expected identities written: {rel(out)} (sha256 {sha256_file(out)}); {len(agents)} agents, {len(cells)} cells")
    return 0


def cmd_agents(a) -> int:
    E, _ = s10.load_doc(resolve(a.expected), EXPECTED_TOOL)
    print(" ".join(block_agents(E, a.block)))
    return 0


# ------------------------------------------------------------------------------------------------ validity
def structure(jobs: list[dict], E: dict, block: str) -> tuple[dict[str, dict], list[str]]:
    want = {(x, arm) for x in block_agents(E, block) for arm in BLOCK_ARMS[block]}
    got = collections.Counter((j.get("agent"), j.get("arm")) for j in jobs)
    bad = []
    if dup := sorted(x for x, n in got.items() if n > 1):
        bad.append(f"duplicate jobs: {dup}")
    if extra := sorted(x for x in got if x not in want):
        bad.append(f"unexpected jobs: {extra}")
    if missing := sorted(x for x in want if x not in got):
        bad.append(f"missing jobs: {missing}")
    if bad:
        return {}, bad
    return {sc.cell_name(j["agent"], j["arm"]): j for j in jobs}, []


def validity_doc(jobs: list[dict], block: str, E: dict, out: dict) -> tuple[dict, list[str]]:
    deals = block_of(block)
    expected = E.get("cells") or {}
    cells, bad = structure(jobs, E, block)
    out["structure_failures"] = list(bad)
    lines = []
    for n in block_cells(E, block) if cells else ():
        job = cells[n]
        ident = job.get("identity")
        try:
            b = s14.basic_failures(n, job, deals) + s11.accounting_failures(n, job, deals)
        except (KeyError, TypeError, ValueError) as e:
            b = [f"{n}: malformed job, a field the checks read is missing or wrong ({e!r})"]
        b += sc.identity_mismatch(n, ident, expected.get(n))
        rows = job.get("rows", [])
        out["cells"][n] = {"agent": job["agent"], "arm": job["arm"], "valid": not b, "failures": b, "games": len(rows),
                           "model_sha256": (ident or {}).get("model_sha256"), "identity_sha256": sc.identity_sha256(ident),
                           "blinds": {str(int(r["seed"])): r["blinds"] for r in rows},
                           "loophole": {"masked_taken": sum(int(r.get("masked_taken", 0)) for r in rows),
                                        "dead_ends": sum(int(r.get("dead_end", 0)) for r in rows),
                                        "truncated": sum(1 for g in job.get("game_end", []) if g.get("outcome") == "truncated")}}
        lo = out["cells"][n]["loophole"]
        lines.append(f"{n}: {'valid' if not b else f'INVALID ({len(b)} failures)'}; games {len(rows)}, masked "
                     f"{lo['masked_taken']}, dead ends {lo['dead_ends']}, truncated {lo['truncated']}")
        bad += b
    if cells:
        pb = pair_failures({n: j.get("identity") for n, j in cells.items()}, block_agents(E, block), BLOCK_ARMS[block])
        out["pair_failures"] = pb
        bad += pb
    out["status"] = "PASS" if not bad else "INVALID RUN"
    lines += [f"FAIL {b}" for b in bad[:60]] + ([f"... {len(bad) - 60} more (all in --json-out)"] if len(bad) > 60 else [])
    lines.append(f"validity ({block} deals {deals.start}..{deals.stop - 1}, {len(block_cells(E, block))} cells): "
                 f"{'PASS' if not bad else 'FAIL (INVALID RUN: nothing is recorded; keep every file)'}")
    return out, lines


def cmd_validity(a) -> int:
    p = resolve(a.json_out)
    p.parent.mkdir(parents=True, exist_ok=True)
    epath = resolve(a.expected)
    out = {"tool": VALIDITY_TOOL, "block": a.block, "seeds": None, "results": [], "structure_failures": [],
           "expected": {"path": rel(epath), "sha256": sha256_file(epath) if epath.exists() else None},
           "cells": {}, "status": "INVALID RUN"}
    try:
        deals = block_of(a.block)
        out["seeds"] = [deals.start, deals.stop]
        jobs, files = sc.load_results(a.results)
        out["results"] = files
        E, _ = s10.load_doc(epath, EXPECTED_TOOL)
        out["agents"] = block_agents(E, a.block)
    except (Refused, OSError, ValueError, LookupError, TypeError) as e:
        out["structure_failures"] = [f"REFUSED {r}" for r in (e.reasons if isinstance(e, Refused) else [repr(e)])]
        p.write_text(s10.text_json(out))
        print("\n".join(out["structure_failures"]) + "\nvalidity: FAIL (nothing checked)")
        return 1
    V, lines = validity_doc(jobs, a.block, E, out)
    p.write_text(s10.text_json(V))
    print("\n".join(lines))
    return 0 if V["status"] == "PASS" else 1


def load_validity(path: Path, block: str) -> dict:
    if not path.exists():
        raise Refused(f"--validity {rel(path)}: not found")
    V = json.loads(path.read_text())
    deals = block_of(block)
    bad = []
    if V.get("tool") != VALIDITY_TOOL:
        bad.append(f"--validity {rel(path)} is not a {VALIDITY_TOOL} JSON")
    if V.get("block") != block or V.get("seeds") != [deals.start, deals.stop]:
        bad.append(f"validity block {V.get('block')} {V.get('seeds')} is not {block} {deals.start}..{deals.stop - 1}")
    if V.get("status") != "PASS":
        bad.append("validity status is not PASS (nothing is recorded or read out)")
    want = sorted(sc.cell_name(x, arm) for x in V.get("agents", []) for arm in BLOCK_ARMS[block])
    if not want or sorted(V.get("cells", {})) != want:
        bad.append(f"validity JSON does not hold exactly the {block} cells of its agents")
    if bad:
        raise Refused(bad)
    return V


# ------------------------------------------------------------------------------------------------ record
def record_plan(block: str, data_out: Path) -> dict:
    block_of(block)
    if block == "smoke":
        raise Refused("the smoke block is never recorded")
    if block == "fresh":
        if Path(data_out).resolve() == PANEL_DATA.resolve():
            raise Refused(f"--data-out {rel(data_out)} is the panel's data folder; the fresh block is recorded apart")
        return {"arms": ("AO",), "export_a": False}
    return {"arms": ("A", "AO"), "export_a": True}


def cmd_record(a) -> int:
    try:
        deals = block_of(a.block)
        plan = record_plan(a.block, resolve(a.data_out))
        V = load_validity(resolve(a.validity), a.block)
        ps, raw, hashes = s11.read_bound(a.results, V)
    except (Refused, OSError, ValueError, LookupError, TypeError) as e:
        print("\n".join(f"REFUSED {r}" for r in (e.reasons if isinstance(e, Refused) else [f"unreadable input: {e!r}"]))
              + "\nrecord: nothing recorded")
        return 1
    import rust_shop_panel as rsp
    results, th = [], None
    for p in ps:
        data = json.loads(raw[p])
        t, res = rsp.check_results_for_record(data, str(p), sorted({j["agent"] for j in data["results"]}),
                                              sorted({j["arm"] for j in data["results"]}), len(deals), deals.start)
        if th is not None and t != th:
            print(f"REFUSED {rel(p)}: thresholds differ between results files\nrecord: nothing recorded")
            return 1
        th = t
        results += res
    _, bad = structure(results, {"agents": V["agents"]}, a.block)
    if bad:
        print("\n".join(f"REFUSED {r}" for r in bad) + "\nrecord: nothing recorded")
        return 1
    out = rsp.record(results, th, a.entry or DEFAULT_ENTRY[a.block], out=resolve(a.data_out), export_a=plan["export_a"])
    changed = [rel(p) for p, s in zip(ps, hashes) if sha256_file(p) != s]
    if changed:
        print(f"ERROR the results files changed while recording: {changed}")
        return 1
    print(f"recorded {len(results)} cells ({a.block}) into {out}; results files unchanged: "
          + ", ".join(f"{rel(p)} {s[:16]}" for p, s in zip(ps, hashes)))
    return 0


# ------------------------------------------------------------------------------------------------ readout
def bound_cells(validity: str, results: list[str], block: str, inputs: dict) -> tuple[dict[str, dict], list[str]]:
    V = load_validity(resolve(validity), block)
    inputs[rel(resolve(validity))] = sha256_file(resolve(validity))
    ps, raw, hashes = s11.read_bound(results, V)
    inputs.update({rel(p): s for p, s in zip(ps, hashes)})
    cells, bad = structure([j for p in ps for j in json.loads(raw[p])["results"]], {"agents": V["agents"]}, block)
    deals = list(block_of(block))
    for n, j in cells.items():
        b = {int(r["seed"]): float(r["blinds"]) for r in j["rows"]}
        bad += s10.coverage(n, list(b), block_of(block))
        if sc.identity_sha256(j.get("identity")) != V["cells"][n]["identity_sha256"]:
            bad.append(f"{n}: identity differs from the validated cell's")
        if any(float(V["cells"][n]["blinds"].get(str(s), "nan")) != b.get(s) for s in deals):
            bad.append(f"{n}: per-deal blinds differ from the validated cell")
        lo = V["cells"][n].get("loophole", {})
        if any(lo.get(x, 1) for x in ("masked_taken", "dead_ends", "truncated")):
            bad.append(f"{n}: loophole counts not zero {lo}")
    if bad:
        raise Refused(bad)
    return cells, V["agents"]


def vec(job: dict, deals: list[int]) -> np.ndarray:
    b = {int(r["seed"]): float(r["blinds"]) for r in job["rows"]}
    return np.array([b[s] for s in deals])


def gather(cells: dict, agents: list[str], deals: list[int], keep) -> dict[tuple[int, str], list[np.ndarray]]:
    """Per-deal vectors per (K, role) of the agents `keep(run, k)` accepts (AO cells)."""
    out: dict[tuple[int, str], list[np.ndarray]] = collections.defaultdict(list)
    for x in agents:
        run, k = split_agent(x)
        if keep(run, k):
            out[(k, role(run))].append(vec(cells[sc.cell_name(x, "AO")], deals))
    return dict(out)


def means(vectors: dict) -> dict[tuple[int, str], list[float]]:
    return {key: [float(v.mean()) for v in vs] for key, vs in vectors.items()}


def compute(fresh: dict, fresh_agents: list[str], L: dict, deals: list[int], panel: dict | None = None,
            panel_agents: list[str] | None = None) -> dict:
    lanes = L["lanes"]
    recovered = {n for n, v in lanes.items() if v["recovered"]}
    new = lambda run, k: run in RUNS_NEW  # noqa: E731
    V = gather(fresh, fresh_agents, deals, new)
    R: dict = {"confirmatory": bool(L["confirmatory"]), "m": len(deals)}
    P = primary(means(V))
    dp = deal_part(V)
    P["deal_part"] = dp
    P["sigma_train"] = sigma_train(P["N"]["all"]["s"], dp["pooled"])
    R["primary"] = P
    R["paired"] = blocked_paired(V)
    E = gather({n: {"rows": [{"seed": s, "blinds": b} for s, b in zip(deals, s14.early_blinds(j, deals))]}
                for n, j in fresh.items()}, fresh_agents, deals, new)
    late = {key: [v - e for v, e in zip(V[key], E[key])] for key in V}
    R["antes_1_4"], R["from_ante_5"] = blocked_paired(E), blocked_paired(late)
    R["antes_1_4_S"], R["from_ante_5_S"] = primary(means(E)).get("S"), primary(means(late)).get("S")
    with_old = gather(fresh, fresh_agents, deals, lambda run, k: run in RUNS_NEW or run in OLD_ROLE)
    R["with_shop18"] = primary(means(with_old))
    if any(n in recovered for n in lanes if n.startswith("shop19f")):
        R["without_recovered_F"] = primary(means(gather(
            fresh, fresh_agents, deals, lambda run, k: new(run, k) and not (role(run) == "F" and f"{run}_s{k}" in recovered))))
    R["copies"] = {}
    for x in fresh_agents:
        run, k = split_agent(x)
        j = fresh[sc.cell_name(x, "AO")]
        b = vec(j, deals)
        e = s14.early_blinds(j, deals)
        st = lanes.get(f"{run}_s{k}", {})
        R["copies"][x] = {"role": role(run), "lineage": k, "mean": float(b.mean()), "wins": int((b >= 24).sum()),
                          "antes_1_4": float(e.mean()), "from_ante_5": float((b - e).mean()),
                          "recovered": bool(st.get("recovered")), "crash_restarts": st.get("crash_restarts", []),
                          "descriptive_only": run in OLD_ROLE}
    if panel is not None:
        pd = list(PANEL)
        R["panel"] = {x: {arm: float(vec(panel[sc.cell_name(x, arm)], pd).mean()) for arm in ("A", "AO")}
                      for x in panel_agents}
    ob = {}
    groups = {"R": [x for x in fresh_agents if split_agent(x)[0] in R_RUNS],
              "F": [x for x in fresh_agents if split_agent(x)[0] in F_RUNS],
              **{o: [x for x in fresh_agents if split_agent(x)[0] == o] for o in OLD_ROLE}}
    for g, xs in groups.items():
        if not xs:
            continue
        per = {i: s16.obelisk_stats(fresh[sc.cell_name(x, "AO")].get("blinds", []), fresh[sc.cell_name(x, "AO")].get("hands", []))
               for i, x in enumerate(xs)}
        p, r = s16.obelisk_lines(f"{g}+AO", per, label=lambda i, xs=xs: sc.cell_name(xs[i], "AO"))
        ob[g] = {"pooled": p, "per_copy": r}
    R["obelisk"] = ob
    R["stops"] = {n: v["stopped"] for n, v in lanes.items() if v["stopped"]}
    R["recovered"] = sorted(recovered)
    R["crash_restarts"] = {n: v["crash_restarts"] for n, v in lanes.items() if v["crash_restarts"]}
    return R


def _f(x, nd=3, sign=False) -> str:
    if x is None:
        return "n/a"
    return f"{x:+.{nd}f}" if sign else f"{x:.{nd}f}"


def primary_lines(P: dict, label: str) -> list[str]:
    lines = [f"{label}: cell sizes " + ", ".join(f"{c} {n}" for c, n in P["n"].items())]
    if P.get("S") is None or "lower" not in P:
        lines.append(f"   S: {P.get('reason', 'n/a')}" + (f" (S {P['S']:+.3f})" if P.get("S") is not None else ""))
    else:
        lines.append(f"   S = {P['S']:+.3f}; s {P['s']:.3f} (df {P['df']}); SE {P['se']:.3f}; t({P['df']}) {P['t']:.3f}; "
                     f"95% CI {P['lower']:+.3f} to {P['upper']:+.3f} (unrounded {P['lower']!r}, {P['upper']!r}) -> {P['verdict']}")
        if "hetero" in P:
            h = P["hetero"]
            lines.append(f"   heteroscedastic sensitivity (descriptive): SE {h['se']:.3f}, Satterthwaite df {h['df']:.1f}, "
                         f"CI {h['lower']:+.3f} to {h['upper']:+.3f}")
    return lines


def n_lines(P: dict) -> list[str]:
    lines = []
    for nm, lab in (("all", "s (all six cells)"), ("R", "s_R (within R)"), ("F", "s_F (within F)")):
        c = P["N"][nm]
        lines.append(f"   {lab}: {_f(c['s'])} (95% chi-square CI {_f(c['lower'])} to {_f(c['upper'])}; df {c['df']})")
    dp, st = P.get("deal_part", {}), P.get("sigma_train", {})
    if dp:
        lines.append(f"   deal part of a copy mean's variance (pooled over cells, descriptive): {_f(dp['pooled'], 5)} "
                     f"(per cell {', '.join(f'{c} {v:.5f}' for c, v in dp['per_cell'].items()) or 'n/a'})")
        lines.append(f"   s^2 {_f(None if P['N']['all']['s'] is None else P['N']['all']['s'] ** 2, 5)}; sigma_train^2 = s^2 - deal part "
                     f"= {_f(st.get('sigma_train2'), 5)} (sigma_train {_f(st.get('sigma_train'))}; point only, no CI) {st.get('note', '')}")
    b = P["budget"]
    ceil = lambda x: "unavailable" if x is None else str(math.ceil(x))  # noqa: E731
    lines.append(f"   budget: copies per arm for +{DELTA} at 80% power, two-sided 5% (whole copies, rounded up): "
                 f"{ceil(b['at_s'])} at s, {ceil(b['at_s_upper'])} at s's upper CI end")
    if b["at_s"] is not None:                  # plan section 9 item 4: the route by the point-estimate budget
        lines.append("   route (plan section 9 item 4): " + (
            f"budget above {BUDGET_ROUTE} copies per arm: the next passes favour fixed-checkpoint (evaluation-time) tests "
            "or effects large enough for the copies they can afford, stating that budget in their plan"
            if b["at_s"] > BUDGET_ROUTE else f"budget at most {BUDGET_ROUTE} copies per arm: trained comparisons at that "
            "budget are affordable (conditional on these parents and this protocol)"))
    return lines


def paired_line(label: str, d: dict | None) -> str:
    if d is None:
        return f"   {label}: n/a (an empty cell)"
    return f"   {label}: {fmt(d['D'], d['h'])} (deal-only 95%, fixed copies); better {d['better']} / worse {d['worse']}"


def text(R: dict, block: str) -> list[str]:
    P = R["primary"]
    lines = []
    if R["confirmatory"]:
        lines.append(f"Primary (plan section 3; {block} block, {R['m']} deals, AO, copy = unit, lineage fixed)")
        lines += primary_lines(P, "S = mean over K of (mean F_K - mean R_K)")
        lines.append(f"   VERDICT S: {P.get('verdict', 'NO S')}" + ("" if P.get("verdict") != FRESH_HELPS else
                                                                    " (loophole check clean: required and met by validity; "
                                                                    "consistent with a stream contribution for this "
                                                                    "protocol, not a decomposition of shop18d's gap)"))
    else:
        lines.append(f"VERDICT S: {NO_CONFIRM}; stops {R['stops'] or '-'}; recovered {R['recovered'] or '-'}")
        lines += primary_lines(P, "S on the surviving copies (DESCRIPTIVE ONLY)")
    lines.append("Secondary N (training-copy sd; " + ("routing quantity s" if R["confirmatory"] else "DESCRIPTIVE ONLY") + ")")
    lines += n_lines(P)
    lines.append("Descriptive:")
    lines += [f"   {x}" for x in primary_lines(R["with_shop18"], "S including shop18c_sK as R and shop18d_sK as F copies")]
    if "without_recovered_F" in R:
        lines += [f"   {x}" for x in primary_lines(R["without_recovered_F"], "S without recovered F copies")]
    lines.append(paired_line("deal-paired F - R (lineage-blocked copies-mean per deal)", R["paired"]))
    lines.append(paired_line("Antes 1-4", R["antes_1_4"]) + f"; S {_f(R['antes_1_4_S'], sign=True)}")
    lines.append(paired_line("from Ante 5", R["from_ante_5"]) + f"; S {_f(R['from_ante_5_S'], sign=True)}")
    lines.append("   per copy (fresh block AO): mean blinds, wins, Antes 1-4, from Ante 5, flags")
    for x, c in R["copies"].items():
        fl = [f for f, on in (("RECOVERED", c["recovered"]), (f"crash restarts {c['crash_restarts']}", c["crash_restarts"]),
                              ("descriptive companion", c["descriptive_only"])) if on]
        lines.append(f"      {x} ({c['role']}, lineage {c['lineage']}): {c['mean']:.3f}, wins {c['wins']}, "
                     f"{c['antes_1_4']:.3f}, {c['from_ante_5']:.3f}{'; ' + '; '.join(fl) if fl else ''}")
    if "panel" in R:
        lines.append("   panel 100000-100299 (reused deals), mean blinds A / AO per copy:")
        lines += [f"      {x}: {v['A']:.3f} / {v['AO']:.3f}" for x, v in R["panel"].items()]
    lines.append("Obelisk tracking line (standing owner item; shop16_check's code; fresh AO cells):")
    for o in R["obelisk"].values():
        lines += [f"   {x}" for x in o["pooled"] + o["per_copy"]]
    lines.append("Diagnostics (counts, no CIs):")
    for nm, dg in R.get("diagnostics", {}).items():
        ms = "n/a" if dg["mean_steps"] is None else f"{dg['mean_steps']:.0f}"
        lines.append(f"   {nm}: games {dg['games']}, wins {dg['wins']}, 18+ blinds {dg['games_18plus']}, mean steps {ms}, "
                     f"final ante {dg['final_ante']}; loophole {dg['loophole']}")
    return lines


def cmd_readout(a) -> int:
    out = resolve(a.out)
    if out.exists():
        print(f"REFUSED --out {rel(out)} exists (a readout is never overwritten)")
        return 1
    inputs: dict[str, str] = {}
    head = ["shop19 readout: replayed (R) vs fresh (F) training-deal stream, plain reseeded +1M continuations of the "
            "shop13c finals, obs v2, greedy"]
    try:
        L = load_lanes(a.lanes)
        inputs[rel(resolve(a.lanes))] = sha256_file(resolve(a.lanes))
        fresh, fa = bound_cells(a.fresh_validity, a.fresh_results, a.block, inputs)
        panel, pa = (bound_cells(a.panel_validity, a.panel_results, "panel", inputs) if a.panel_validity else (None, None))
    except (Refused, OSError, ValueError, LookupError, TypeError) as e:
        print("\n".join(head + [f"REFUSED {r}" for r in (e.reasons if isinstance(e, Refused) else [f"unreadable input: {e!r}"])]
                        + ["NO READOUT"]))
        return 1
    R = compute(fresh, fa, L, list(block_of(a.block)), panel, pa)
    if a.block == "smoke":
        R["confirmatory"] = False
    R["diagnostics"] = {n: s11.diagnostics(j) for n, j in fresh.items()}
    if panel is not None:
        R["diagnostics"].update({n: s11.diagnostics(j) for n, j in panel.items()})
    R["valid"] = True
    lines = head + ["inputs: " + ", ".join(f"{p} {s[:16]}" for p, s in inputs.items())] + text(R, a.block)
    print("\n".join(lines))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(s11.to_json({"tool": READOUT_TOOL, "inputs": inputs, **R}), indent=1, sort_keys=True,
                              default=str) + "\n")
    out.with_suffix(".txt").write_text("\n".join(lines) + "\n")
    return 0


# ------------------------------------------------------------------------------------------------ CLI
def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("lanes")
    s.add_argument("--runs-dir", default=RUNS)
    s.add_argument("--json-out", required=True)
    s = sub.add_parser("verify-pins")
    s.add_argument("--pins", required=True)
    s.add_argument("--lanes", required=True)
    s = sub.add_parser("expected")
    s.add_argument("--lanes", default=None)
    s.add_argument("--agents", nargs="+", default=None, help="smoke only: these agents instead of the lanes' list")
    s.add_argument("--out", required=True)
    s = sub.add_parser("agents")
    s.add_argument("--expected", required=True)
    s.add_argument("--block", required=True, choices=tuple(BLOCKS))
    s = sub.add_parser("validity")
    s.add_argument("--block", required=True, choices=tuple(BLOCKS))
    s.add_argument("--results", nargs="+", required=True)
    s.add_argument("--expected", required=True)
    s.add_argument("--json-out", required=True)
    s = sub.add_parser("record")
    s.add_argument("--block", required=True, choices=("fresh", "panel"))
    s.add_argument("--validity", required=True)
    s.add_argument("--results", nargs="+", required=True)
    s.add_argument("--data-out", required=True)
    s.add_argument("--entry", default=None)
    s = sub.add_parser("readout")
    s.add_argument("--lanes", required=True)
    s.add_argument("--block", default="fresh", choices=("fresh", "smoke"))
    s.add_argument("--fresh-validity", required=True)
    s.add_argument("--fresh-results", nargs="+", required=True)
    s.add_argument("--panel-validity", default=None)
    s.add_argument("--panel-results", nargs="+", default=None)
    s.add_argument("--out", required=True)
    a = p.parse_args(sys.argv[1:] if argv is None else argv)
    if a.cmd == "expected" and not (a.lanes or a.agents):
        p.error("expected needs --lanes (or --agents for the smoke)")
    return {"lanes": cmd_lanes, "verify-pins": cmd_verify_pins, "expected": cmd_expected, "agents": cmd_agents,
            "validity": cmd_validity, "record": cmd_record, "readout": cmd_readout}[a.cmd](a)


if __name__ == "__main__":
    raise SystemExit(main())
