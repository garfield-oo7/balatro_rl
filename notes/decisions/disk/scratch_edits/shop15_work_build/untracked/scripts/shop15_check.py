"""shop15 evaluation side (notes/decisions/rust_port/shop15_plan.md sections 3-6; owner_questions.md Round 16; Sol plan
r1): pins, the fifteen expected identities, validity of the panel (the AO rerun against shop13's record, prefix identity,
OH accounting), recording the new cells, the readout (four Bonferroni primaries with the exposure gate, descriptives),
the smoke report (refactor check against shop14's smoke) and the calibration report (forecast half-widths). Plays
nothing, trains nothing, never calls git. `verify-pins` and `expected` need the engine; `record` needs it to write rows;
the rest read JSON only. Built on `shop14_check` (its accounting, prefix, control and component checks are reused).

    shop15_check.py verify-pins        [--shop13-results S13.json]
    shop15_check.py expected           --out out/E15.json [--shop13-results S13.json]
    shop15_check.py validity           --results R.json --expected out/E15.json --json-out V.json [--shop13-results S13.json]
    shop15_check.py record             --validity V.json --results R.json --data-out data/jackdaw_0.2.3 [--entry E]
    shop15_check.py readout            --validity V.json --results R.json --out READOUT.json [--per-seed CSV]
    shop15_check.py smoke-report       --results SMOKE/results.json --shop14 SHOP14_SMOKE/results.json [--json-out S.json]
    shop15_check.py calibration-report --results CAL/results.json [--json-out C.json]

**Cells.** Agents `shop13c_sK+ov2` (K = 1-3) on the new arms PAO, XAO, FAO, FSAO (OH variants P, X, F, FS, each with
AO) and the control AO (rerun): fifteen cells. shop13's recorded AO comes from shop13's panel results.json (pinned,
`shop14_check.load_shop13`); shop14's recorded OHAO from data/jackdaw_0.2.3/per_seed.csv (`<agent>+shopOHAO`, greedy).

**expected.** AO equals shop13's recorded AO identity of the same copy exactly; each new arm without its `oh` block
equals it too, and its `oh` block is `owner_habits_rule.config(variant)`. Writes E15.json.

**validity (section 5).** Per cell deals 100000-100299 once, masked_taken 0, no dead end, one game_end row per deal,
none truncated, identity equal to E15. AO: `shop11_check.accounting_failures` and every game row and blind-stream row
equal to shop13's recorded AO. New arms: `shop14_check.oh_accounting_failures` (engine steps = agent steps + AO swaps +
rule steps; rule steps = log rows = component sum; no rule step at or after the last step) and prefix identity against
the AO cell of the same copy in this results file (`shop14_check.prefix_failures`).

**readout (section 4).** Blinds beaten, deal-paired, copies-mean per deal over the 300 deals. Primaries P_<arm> = arm
minus shop13's recorded AO, k = 4, Bonferroni half-width Z_BONF x sd / sqrt(300) with Z_BONF = Phi^-1(1 - 0.05/8)
(= 2.4977, two-sided 1 - 0.05/4); verdict per arm HELPS (gate met, three copies, lower > 0; subject to the loophole
review) / HURTS (upper < 0) / NO MEASURED READING; INADEQUATE EXPOSURE when any copy has fewer than 30 games with a rule
step (oh_changed_firings > 0: an actual buy, sale or use). The unadjusted 95% (1.96) interval is printed beside it,
descriptive. Descriptive (1.96): FSAO - FAO, FAO - XAO, each arm minus shop14's recorded OHAO, Antes 1-4 blinds (arm -
AO), wins and 18+, components (incl. fit_rejects, j_excluded), Baseball Card holding (games with j_baseball on the board
at a blind's entry, and such blinds).

**smoke-report.** Arms A, AO, OH, OHAO of the smoke equal shop14's smoke (rows, blind stream, oh_log, identity); each
new arm: basic checks, accounting, prefix against AO, changed games, steps by kind, seconds per game.

**calibration-report.** Calibration deals (900000+), arms AO PAO XAO FAO FSAO x three copies: per arm per copy changed
games; F vs X: per copy, deals whose rule-action trace (oh_log (kind, key, step) sequence) differs between FAO and XAO,
and separately deals whose blinds differ; per arm the sd over deals of the copies-mean of (arm - AO) and the forecast
half-width Z_BONF x sd / sqrt(300). Records nothing.
"""
from __future__ import annotations

import argparse
import collections
import csv
import json
import math
import sys
from pathlib import Path
from statistics import NormalDist

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import shop09_check as sc  # noqa: E402
import shop10_check as s10  # noqa: E402
import shop11_check as s11  # noqa: E402
import shop14_check as s14  # noqa: E402

COPIES = s14.COPIES
NEW_ARMS = ("PAO", "XAO", "FAO", "FSAO")
CONTROL_ARMS = ("AO",)
ARMS = (*NEW_ARMS, *CONTROL_ARMS)
VARIANT = {"PAO": "P", "XAO": "X", "FAO": "F", "FSAO": "FS"}
SHOP14_ARMS = ("A", "AO", "OH", "OHAO")
PANEL = s14.PANEL
PANEL_N = len(PANEL)
EARLY_ANTE = 4
GATE_MIN = 30
K_PRIMARIES = 4
ALPHA = 0.05
Z_BONF = NormalDist().inv_cdf(1 - ALPHA / (2 * K_PRIMARIES))
assert abs(Z_BONF - 2.4977) < 5e-5, Z_BONF
Z95 = 1.96
PER_SEED = ROOT / "data" / "jackdaw_0.2.3" / "per_seed.csv"
BASEBALL = "j_baseball"
EXPECTED_TOOL, VALIDITY_TOOL, READOUT_TOOL = "shop15_check expected", "shop15_check validity", "shop15_check readout"
DEFAULT_ENTRY = "shop15 OH component ablation"
HELPS, HURTS, NMR, INADEQUATE = s11.HELPS, s11.HURTS, s11.NMR, s11.INADEQUATE

Refused = sc.Refused
rel, resolve, sha256_file, canonical, fmt = sc.rel, sc.resolve, sc.sha256_file, sc.canonical, sc.fmt
agent, model_path, strip_oh, by_seed = s14.agent, s14.model_path, s14.strip_oh, s14.by_seed
load_shop13, recorded = s14.load_shop13, s14.recorded


def cell(k: int, arm: str) -> str:
    return sc.cell_name(agent(k), arm)


def all_cells() -> list[str]:
    return [cell(k, arm) for k in COPIES for arm in ARMS]


# ------------------------------------------------------------------------------------------------ verify-pins
def cmd_verify_pins(a) -> int:
    seen: list[str] = []
    bad = s14.pins_failures(resolve(a.shop13_results), seen)
    print("\n".join(seen + [f"FAIL {b}" for b in bad] + [f"verify-pins: {'PASS' if not bad else 'FAIL'}"]))
    return 1 if bad else 0


# ------------------------------------------------------------------------------------------------ expected
def expected_failures(cells: dict, shop13: dict, oh_config) -> list[str]:
    """`oh_config(variant)` gives the expected `oh` block (owner_habits_rule.config)."""
    bad = []
    for k in COPIES:
        base = recorded(shop13, k, "AO").get("identity")
        bad += sc.identity_mismatch(cell(k, "AO"), cells[cell(k, "AO")], base)
        for arm in NEW_ARMS:
            n = cell(k, arm)
            if canonical(cells[n].get("oh")) != canonical(oh_config(VARIANT[arm])):
                bad.append(f"{n}: oh block is not owner_habits_rule.config({VARIANT[arm]!r})")
            if canonical(strip_oh(cells[n])) != canonical(base):
                bad.append(f"{n}: identity without oh differs from the recorded AO cell's in "
                           f"{sc.differing_keys(strip_oh(cells[n]), base)}")
    return bad


def cmd_expected(a) -> int:
    import owner_habits_rule as ohr
    import rust_scripted_shop as rss
    import rust_shop_panel as rsp
    try:
        shop13, sha = load_shop13(resolve(a.shop13_results))
    except Refused as e:
        print("\n".join(f"REFUSED {r}" for r in e.reasons) + "\nexpected: nothing written")
        return 1
    bad = [f"ARMS[{arm}] oh is {rss.ARMS[arm].get('oh')!r}, not {VARIANT[arm]!r}" for arm in NEW_ARMS
           if rss.ARMS[arm].get("oh") != VARIANT[arm] or not rss.ARMS[arm].get("ao")]
    cells = {}
    for k in COPIES:
        path, flags = rsp.agent_row(agent(k))
        if path != model_path(k):
            bad.append(f"{agent(k)}: registry model {path} is not {model_path(k)}")
            continue
        for arm in ARMS:
            cells[cell(k, arm)] = rsp.identity(path, flags, arm)
    bad += [] if bad else expected_failures(cells, shop13, ohr.config)
    if bad:
        print("\n".join(f"REFUSED {b}" for b in bad) + "\nexpected: nothing written")
        return 1
    out = resolve(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(s10.text_json({"tool": EXPECTED_TOOL, "cells": cells, "shop13_results_sha256": sha}))
    print(f"expected identities written: {rel(out)} (sha256 {sha256_file(out)}); {len(cells)} cells")
    return 0


# ------------------------------------------------------------------------------------------------ validity
def structure(jobs: list[dict], arms=ARMS) -> tuple[dict[str, dict], list[str]]:
    want = {(agent(k), arm) for k in COPIES for arm in arms}
    got = collections.Counter((j.get("agent"), j.get("arm")) for j in jobs)
    bad = []
    if dup := sorted(x for x, n in got.items() if n > 1):
        bad.append(f"duplicate jobs: {dup}")
    if extra := sorted(x for x in got if x not in want):
        bad.append(f"unexpected jobs (only shop13c_s1-3+ov2, arms {' '.join(arms)}): {extra}")
    if missing := sorted(x for x in want if x not in got):
        bad.append(f"missing jobs: {missing}")
    if bad:
        return {}, bad
    return {sc.cell_name(j["agent"], j["arm"]): j for j in jobs}, []


def validity_doc(jobs: list[dict], shop13: dict, expected: dict, out: dict) -> tuple[dict, list[str]]:
    cells, bad = structure(jobs)
    out["structure_failures"] = list(bad)
    lines = []
    for k in COPIES if cells else ():
        for arm in ARMS:
            n, job = cell(k, arm), cells[cell(k, arm)]
            ident = job.get("identity")
            try:
                b = s14.basic_failures(n, job, PANEL)
                if arm in CONTROL_ARMS:
                    b += s11.accounting_failures(n, job, PANEL)
                    b += s14.control_failures(n, job, recorded(shop13, k, arm))
                else:
                    b += s14.oh_accounting_failures(n, job)
                    b += s14.prefix_failures(n, job, cells[cell(k, "AO")], PANEL)
            except (KeyError, TypeError, ValueError) as e:
                b = [f"{n}: malformed job, a field the checks read is missing or wrong ({e!r})"]
            b += sc.identity_mismatch(n, ident, expected.get(n))
            rows = job.get("rows", [])
            out["cells"][n] = {"copy": k, "agent": job["agent"], "arm": arm, "valid": not b, "failures": b,
                               "games": len(rows), "model_sha256": (ident or {}).get("model_sha256"),
                               "identity_sha256": sc.identity_sha256(ident),
                               "blinds": {str(int(r["seed"])): r["blinds"] for r in rows}}
            lines.append(f"{n}: {'valid' if not b else f'INVALID ({len(b)} failures)'}; games {len(rows)}")
            bad += b
    out["status"] = "PASS" if not bad else "INVALID RUN"
    lines += [f"FAIL {b}" for b in bad[:60]] + ([f"... {len(bad) - 60} more (all in --json-out)"] if len(bad) > 60 else [])
    lines.append(f"validity (deals {PANEL.start}..{PANEL.stop - 1}, {len(all_cells())} cells): "
                 f"{'PASS' if not bad else 'FAIL (INVALID RUN: nothing is recorded; keep every file)'}")
    return out, lines


def cmd_validity(a) -> int:
    jobs, files = sc.load_results(a.results)
    s13path, epath = resolve(a.shop13_results), resolve(a.expected)
    out = {"tool": VALIDITY_TOOL, "results": files, "seeds": [PANEL.start, PANEL.stop], "structure_failures": [],
           "expected": {"path": rel(epath), "sha256": sha256_file(epath) if epath.exists() else None},
           "shop13_results": {"path": rel(s13path), "sha256": None}, "cells": {}, "status": "INVALID RUN"}
    p = resolve(a.json_out)
    p.parent.mkdir(parents=True, exist_ok=True)
    try:
        shop13, sha = load_shop13(s13path)
        out["shop13_results"]["sha256"] = sha
        edoc, _ = s10.load_doc(epath, EXPECTED_TOOL)
        expected = edoc.get("cells") or {}
        if sorted(expected) != sorted(all_cells()):
            raise Refused(f"{rel(epath)}: cells are not the fifteen cells")
    except Refused as e:
        out["structure_failures"] = [f"REFUSED {r}" for r in e.reasons]
        p.write_text(s10.text_json(out))
        print("\n".join(out["structure_failures"]) + "\nvalidity: FAIL (nothing checked)")
        return 1
    V, lines = validity_doc(jobs, shop13, expected, out)
    p.write_text(s10.text_json(V))
    print("\n".join(lines))
    return 0 if V["status"] == "PASS" else 1


def load_validity(path: Path, shop13_path: Path) -> dict:
    if not path.exists():
        raise Refused(f"--validity {rel(path)}: not found")
    V = json.loads(path.read_text())
    if V.get("tool") != VALIDITY_TOOL:
        raise Refused(f"--validity {rel(path)} is not a {VALIDITY_TOOL} JSON")
    bad = []
    if V.get("seeds") != [PANEL.start, PANEL.stop]:
        bad.append(f"validity deals {V.get('seeds')} are not the panel")
    if V.get("status") != "PASS":
        bad.append("validity status is not PASS (nothing is recorded or read out)")
    if sorted(V.get("cells", {})) != sorted(all_cells()):
        bad.append("validity JSON does not hold exactly the fifteen cells")
    _, sha = load_shop13(shop13_path)
    if sha != (V.get("shop13_results") or {}).get("sha256"):
        bad.append("the shop13 results file is not the one validity read")
    if bad:
        raise Refused(bad)
    return V


# ------------------------------------------------------------------------------------------------ record
def cmd_record(a) -> int:
    try:
        V = load_validity(resolve(a.validity), resolve(a.shop13_results))
        ps, raw, hashes = s11.read_bound(a.results, V)
    except (Refused, OSError, ValueError, LookupError, TypeError) as e:
        reasons = e.reasons if isinstance(e, Refused) else [f"unreadable input: {e!r}"]
        print("\n".join(f"REFUSED {r}" for r in reasons) + "\nrecord: nothing recorded")
        return 1
    import rust_shop_panel as rsp
    results, th = [], None
    for p in ps:
        data = json.loads(raw[p])
        t, res = rsp.check_results_for_record(data, str(p), sorted({j["agent"] for j in data["results"]}),
                                              sorted({j["arm"] for j in data["results"]}), PANEL_N, PANEL.start)
        if th is not None and t != th:
            print(f"REFUSED {rel(p)}: thresholds differ between results files\nrecord: nothing recorded")
            return 1
        th = t
        results += res
    _, bad = structure(results)
    if bad:
        print("\n".join(f"REFUSED {r}" for r in bad) + "\nrecord: nothing recorded")
        return 1
    new = [r for r in results if r["arm"] in NEW_ARMS]       # the AO control is shop13's recorded rows already
    out = rsp.record(new, th, a.entry, out=resolve(a.data_out))
    changed = [rel(p) for p, s in zip(ps, hashes) if sha256_file(p) != s]
    if changed:
        print(f"ERROR the results files changed while recording: {changed}")
        return 1
    print(f"recorded {len(new)} new cells ({' '.join(NEW_ARMS)}) into {out}; results files unchanged: "
          + ", ".join(f"{rel(p)} {s[:16]}" for p, s in zip(ps, hashes)))
    return 0


# ------------------------------------------------------------------------------------------------ statistics
def gate(changed_games: dict[int, int], minimum: int = GATE_MIN) -> bool:
    return sorted(changed_games) == list(COPIES) and all(n >= minimum for n in changed_games.values())


def verdict(lower: float, upper: float, gate_ok: bool, n_copies: int) -> str:
    return s11.verdict(lower, upper, gate_ok, n_copies)


def half(x: np.ndarray, z: float) -> tuple[float, float, float]:
    """(mean, sd ddof 1, z x sd / sqrt(n)) of a per-deal vector."""
    x = np.asarray(x, dtype=float)
    sd = float(x.std(ddof=1))
    return float(x.mean()), sd, z * sd / math.sqrt(len(x))


def contrast(x: list[np.ndarray], y: list[np.ndarray], deals: list[int], z: float = Z95) -> dict:
    """Per copy d = x - y (95%, descriptive) and the copies-mean D per deal with its z interval and the 95% beside."""
    per = s11.contrast(x, y, deals)["copies"]
    d = np.mean(np.asarray([xa - ya for xa, ya in zip(x, y)], dtype=float), 0)
    m, sd, h = half(d, z)
    _, _, h95 = half(d, Z95)
    return {"copies": per, "D": m, "sd": sd, "z": z, "h": h, "lower": m - h, "upper": m + h,
            "h95": h95, "lower95": m - h95, "upper95": m + h95}


def compute(v: dict[str, list[np.ndarray]], changed: dict[str, dict[int, int]], deals: list[int]) -> dict:
    """The four primaries (arm minus recorded AO, Bonferroni z) with gate and verdict per arm, and the descriptive
    contrasts FSAO - FAO, FAO - XAO and arm - OHAO (when `v` holds OHAO)."""
    out: dict = {"z_bonf": Z_BONF, "k": K_PRIMARIES, "primaries": {}, "descriptive": {}}
    for arm in NEW_ARMS:
        c = contrast(v[arm], v["AO"], deals, Z_BONF)
        ok = gate(changed[arm])
        c["gate"] = {"min": GATE_MIN, "changed_games": {str(k): n for k, n in sorted(changed[arm].items())}, "met": ok}
        c["verdict"] = verdict(c["lower"], c["upper"], ok, len(v[arm]))
        out["primaries"][f"P_{arm}"] = {"x": arm, "y": "AO (shop13 recorded)", **c}
    pairs = [("FSAO_FAO", "FSAO", "FAO", "sale step"), ("FAO_XAO", "FAO", "XAO", "fit condition")]
    if "OHAO" in v:
        pairs += [(f"{arm}_OHAO", arm, "OHAO", "arm minus shop14's recorded OHAO") for arm in NEW_ARMS]
    for label, x, y, what in pairs:
        out["descriptive"][label] = {"x": x, "y": y, "what": what, **contrast(v[x], v[y], deals)}
    return out


# ------------------------------------------------------------------------------------------------ descriptives
def early_blinds(job: dict, deals) -> np.ndarray:
    return s14.early_blinds(job, deals)


def components(job: dict) -> dict:
    rows = job.get("rows", [])
    c = s14.oh_components(job)
    for k in ("fit_rejects", "j_excluded"):
        c[k] = sum(int(r.get(f"oh_{k}", 0)) for r in rows)
    return c


def baseball(job: dict) -> dict:
    """Games with Baseball Card on the board at some blind's entry, and the number of such blinds."""
    held = [r for r in job.get("blinds", []) if any(j.get("key") == BASEBALL for j in json.loads(r["entry_board"] or "[]"))]
    return {"games": len({int(r["seed"]) for r in held}), "blinds_held": len(held)}


def load_ohao(path: Path, deals) -> dict[int, np.ndarray]:
    """shop14's recorded OHAO per copy from per_seed.csv (greedy, exactly the panel deals once each)."""
    want = {f"{agent(k)}+shopOHAO": k for k in COPIES}
    got: dict[int, dict[int, float]] = {k: {} for k in COPIES}
    bad = []
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            k = want.get(r["agent"])
            if k is None:
                continue
            if r["mode"] != "greedy":
                bad.append(f"{r['agent']}: mode {r['mode']}")
                continue
            s = int(r["seed"])
            if s in got[k]:
                bad.append(f"{r['agent']} deal {s}: twice")
            got[k][s] = float(r["blinds"])
    for k in COPIES:
        bad += s10.coverage(f"{agent(k)}+shopOHAO (per_seed.csv)", list(got[k]), PANEL)
    if bad:
        raise Refused(bad)
    return {k: np.array([got[k][s] for s in deals]) for k in COPIES}


def changed_games(job: dict) -> int:
    return sum(1 for r in job["rows"] if int(r["oh_changed_firings"]) > 0)


def readout(a, inputs: dict) -> dict:
    s13path = resolve(a.shop13_results)
    V = load_validity(resolve(a.validity), s13path)
    inputs[rel(resolve(a.validity))] = sha256_file(resolve(a.validity))
    ps, raw, hashes = s11.read_bound(a.results, V)
    inputs.update({rel(p): s for p, s in zip(ps, hashes)})
    shop13, sha = load_shop13(s13path)
    inputs[rel(s13path)] = sha
    pspath = resolve(a.per_seed)
    inputs[rel(pspath)] = sha256_file(pspath)
    cells, bad = structure([j for p in ps for j in json.loads(raw[p])["results"]])
    if bad:
        raise Refused(bad)
    deals = list(PANEL)
    v: dict[str, list[np.ndarray]] = {arm: [] for arm in ARMS}
    jobs_of: dict[str, dict] = {}
    for k in COPIES:
        for arm in ARMS:
            n = cell(k, arm)
            j = cells[n] if arm in NEW_ARMS else recorded(shop13, k, arm)
            b = {int(r["seed"]): float(r["blinds"]) for r in j["rows"]}
            bad += s10.coverage(n, list(b), PANEL)
            if arm in NEW_ARMS:
                if sc.identity_sha256(j.get("identity")) != V["cells"][n]["identity_sha256"]:
                    bad.append(f"{n}: identity differs from the validated cell's")
                if any(float(V["cells"][n]["blinds"].get(str(s), "nan")) != b.get(s) for s in deals):
                    bad.append(f"{n}: per-deal blinds differ from the validated cell")
            v[arm].append(np.array([b.get(s, np.nan) for s in deals]))
            jobs_of[n] = j
    ohao = load_ohao(pspath, deals)
    if bad:
        raise Refused(bad)
    v["OHAO"] = [ohao[k] for k in COPIES]
    return assemble(v, jobs_of, deals)


def assemble(v: dict[str, list[np.ndarray]], jobs_of: dict[str, dict], deals: list[int]) -> dict:
    """Every readout statistic from the per-arm, per-copy blinds vectors `v` (OHAO included) and the jobs by cell name
    (the AO cells being shop13's recorded ones)."""
    changed = {arm: {k: changed_games(jobs_of[cell(k, arm)]) for k in COPIES} for arm in NEW_ARMS}
    R = compute(v, changed, deals)
    R["early"] = {arm: {"means": [float(early_blinds(jobs_of[cell(k, arm)], deals).mean()) for k in COPIES]}
                  for arm in ARMS}
    for arm in NEW_ARMS:
        R["early"][f"{arm}_AO"] = contrast([early_blinds(jobs_of[cell(k, arm)], deals) for k in COPIES],
                                           [early_blinds(jobs_of[cell(k, "AO")], deals) for k in COPIES], deals)
    R["components"] = {cell(k, arm): components(jobs_of[cell(k, arm)]) for k in COPIES for arm in NEW_ARMS}
    R["baseball"] = {n: baseball(j) for n, j in jobs_of.items()}
    R["shares"] = {n: s14.action_shares(j) for n, j in jobs_of.items()}
    R["diagnostics"] = {n: s11.diagnostics(j) for n, j in jobs_of.items()}
    return R


def contrast_lines(label: str, c: dict, primary: bool) -> list[str]:
    lines = [f"{label} = {c['x']} minus {c['y']}{' (' + c['what'] + ')' if 'what' in c else ''}, deal-paired, blinds"]
    for p in c["copies"]:
        lines.append(f"   copy {p['copy']}: {p['mean_x']:.3f} vs {p['mean_y']:.3f}; d {fmt(p['d'], p['h'])} (95%); better "
                     f"{p['better']} / worse {p['worse']} / same {p['same']}; wins {p['wins_x']} vs {p['wins_y']}")
    if primary:
        lines.append(f"   D (copies-mean per deal, {PANEL_N} deals): {fmt(c['D'], c['h'])} (Bonferroni z {c['z']:.4f}: "
                     f"{c['lower']:+.3f} to {c['upper']:+.3f}); unadjusted 95% {fmt(c['D'], c['h95'])}, descriptive")
    else:
        lines.append(f"   D (copies-mean per deal, {PANEL_N} deals): {fmt(c['D'], c['h95'])} (95%, descriptive)")
    return lines


def text(R: dict) -> list[str]:
    lines = [f"Primaries (k = {R['k']}, Bonferroni z = {R['z_bonf']:.4f}, two-sided 1 - 0.05/{R['k']})"]
    for label, c in R["primaries"].items():
        lines += contrast_lines(label, c, True)
        g = c["gate"]
        lines.append(f"   exposure gate: games with a rule step per copy {g['changed_games']} (minimum {g['min']}): "
                     f"{'MET' if g['met'] else INADEQUATE}")
        lines.append(f"   VERDICT {label}: {c['verdict']}" + (" (subject to the loophole review)" if c["verdict"] == HELPS
                                                              else ""))
    lines.append("Descriptive contrasts (95%):")
    for label, c in R["descriptive"].items():
        lines += contrast_lines(label, c, False)
    lines.append("Antes 1-4 blinds (descriptive): per arm copy means "
                 + "; ".join(f"{arm} {[round(x, 3) for x in R['early'][arm]['means']]}" for arm in ARMS))
    for arm in NEW_ARMS:
        e = R["early"][f"{arm}_AO"]
        lines.append(f"   {arm} - AO Antes 1-4: D {fmt(e['D'], e['h95'])}")
    lines.append("Components (descriptive):")
    for n, c in R["components"].items():
        lines.append(f"   {n}: {json.dumps(c, sort_keys=True)}")
    lines.append("Baseball Card holding (games, blinds held at entry):")
    for n, b in R["baseball"].items():
        lines.append(f"   {n}: games {b['games']}, blinds {b['blinds_held']}")
    lines.append("Diagnostics (counts, no CIs):")
    for n, d in R["diagnostics"].items():
        lines.append(f"   {n}: games {d['games']}, wins {d['wins']}, 18+ blinds {d['games_18plus']}, mean steps "
                     f"{d['mean_steps']:.0f}, final ante {d['final_ante']}; loophole {d['loophole']}")
        sh = R["shares"][n]
        lines.append(f"      shop actions agent {sh['agent']}; rule {sh['oh']}; dollars at exits {sh['dollars_at_exit_mean']}")
    lines.append(f"Intervals over the {PANEL_N} deals: deal uncertainty, conditional on these three copies.")
    return lines


def cmd_readout(a) -> int:
    out = resolve(a.out)
    if out.exists():
        print(f"REFUSED --out {rel(out)} exists (a readout is never overwritten)")
        return 1
    inputs: dict[str, str] = {}
    lines = ["shop15 readout: OH component ablation (PAO XAO FAO FSAO) on the shop13c finals (obs v2), panel "
             "100000-100299, greedy"]
    try:
        R = readout(a, inputs)
    except (Refused, OSError, ValueError, LookupError, TypeError) as e:
        lines += [f"REFUSED {r}" for r in e.reasons] if isinstance(e, Refused) else [f"REFUSED unreadable input: {e!r}"]
        print("\n".join(lines + ["NO READOUT"]))
        return 1
    lines += text(R)
    print("\n".join(lines))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(s11.to_json({"tool": READOUT_TOOL, "inputs": inputs, **R}), indent=1, sort_keys=True) + "\n")
    return 0


# ------------------------------------------------------------------------------------------------ smoke-report
def stream_equal(a: dict, b: dict, key: str) -> bool:
    return canonical(a.get(key, [])) == canonical(b.get(key, []))


def rows_equal(a: dict, b: dict) -> bool:
    return canonical(sorted(a["rows"], key=lambda r: r["seed"])) == canonical(sorted(b["rows"], key=lambda r: r["seed"]))


def new_arm_summary(n: str, j: dict, ctrl: dict | None, deals) -> tuple[dict, list[str]]:
    """Basic checks, accounting, prefix against AO (when given), counts, time per game of one new-arm job."""
    b = s14.basic_failures(n, j, deals) + s14.oh_accounting_failures(n, j)
    if ctrl is not None:
        b += s14.prefix_failures(n, j, ctrl, deals)
    s = {"games": len(j["rows"]), "seconds_per_game": j["seconds"] / max(1, len(j["rows"])),
         "mean_blinds": float(np.mean([r["blinds"] for r in j["rows"]])), "failures": len(b),
         "changed_games": changed_games(j), "oh": components(j)}
    if ctrl is not None:
        rows = {int(r["seed"]): r for r in ctrl["rows"]}
        s["games_blinds_differ_from_AO"] = sum(1 for r in j["rows"] if r["blinds"] != rows[int(r["seed"])]["blinds"])
    return s, b


def smoke_summary(data: dict, shop14: dict) -> tuple[dict, list[str], list[str]]:
    deals = range(data["seed_offset"], data["seed_offset"] + data["n"])
    jobs = {j["arm"]: j for j in data["results"]}
    old = {j["arm"]: j for j in shop14["results"]}
    S, lines, bad = {}, [], []
    if (shop14.get("seed_offset"), shop14.get("n")) != (data["seed_offset"], data["n"]):
        bad.append(f"shop14 smoke deals {shop14.get('seed_offset')} n {shop14.get('n')} differ from this smoke's")
    for arm in SHOP14_ARMS:
        if arm not in jobs or arm not in old:
            bad.append(f"refactor check: arm {arm} missing ({'new' if arm not in jobs else 'shop14'} smoke)")
            continue
        r = {"rows": rows_equal(jobs[arm], old[arm]), "blinds": stream_equal(jobs[arm], old[arm], "blinds"),
             "oh_log": stream_equal(jobs[arm], old[arm], "oh_log"),
             "identity": canonical(jobs[arm]["identity"]) == canonical(old[arm]["identity"])}
        S[f"{arm}_vs_shop14"] = r
        lines.append(f"refactor check arm {arm} vs shop14's smoke: "
                     + ", ".join(f"{k} {'EQUAL' if v else 'DIFFER'}" for k, v in r.items()))
        if not all(r.values()):
            bad.append(f"refactor check: arm {arm} differs from shop14's smoke in {[k for k, v in r.items() if not v]}")
    for arm in NEW_ARMS:
        if arm not in jobs:
            bad.append(f"arm {arm} missing")
            continue
        j = jobs[arm]
        s, b = new_arm_summary(sc.cell_name(j["agent"], arm), j, jobs.get("AO"), deals)
        S[arm] = s
        bad += b
        lines.append(f"{sc.cell_name(j['agent'], arm)}: {json.dumps(s, sort_keys=True)}")
    for arm in SHOP14_ARMS:
        if arm in jobs:
            j = jobs[arm]
            S.setdefault("seconds_per_game", {})[arm] = j["seconds"] / max(1, len(j["rows"]))
    lines += [f"FAIL {x}" for x in bad[:40]] + [f"smoke checks: {'PASS' if not bad else 'FAIL'}"]
    return S, lines, bad


def cmd_smoke_report(a) -> int:
    data = json.loads(resolve(a.results).read_text())
    shop14 = json.loads(resolve(a.shop14).read_text())
    S, lines, bad = smoke_summary(data, shop14)
    print("\n".join(lines))
    if a.json_out:
        resolve(a.json_out).write_text(json.dumps(s11.to_json(S), indent=1, sort_keys=True) + "\n")
    return 1 if bad else 0


# ------------------------------------------------------------------------------------------------ calibration-report
def trace(job: dict) -> dict[int, list[tuple]]:
    """Per deal the rule-action trace: the oh_log (kind, key, step) sequence."""
    out: dict[int, list[tuple]] = collections.defaultdict(list)
    for e in job.get("oh_log", []):
        out[int(e["seed"])].append((e["kind"], e["key"], int(e["step"])))
    return out


def calibration(data: dict) -> tuple[dict, list[str], list[str]]:
    deals = list(range(data["seed_offset"], data["seed_offset"] + data["n"]))
    cells, bad = structure(data["results"])
    if bad:
        return {}, [f"FAIL {b}" for b in bad], bad
    C: dict = {"deals": [deals[0], deals[-1]], "n": len(deals), "z_bonf": Z_BONF, "panel_n": PANEL_N, "arms": {}}
    lines = [f"calibration deals {deals[0]}..{deals[-1]} ({len(deals)} per copy); forecast half-width = "
             f"{Z_BONF:.4f} x sd / sqrt({PANEL_N}), sd over deals of the copies-mean of (arm - AO)"]
    for k in COPIES:
        n = cell(k, "AO")
        bad += s14.basic_failures(n, cells[n], range(deals[0], deals[-1] + 1))
        bad += s11.accounting_failures(n, cells[n], range(deals[0], deals[-1] + 1))
    ao = [np.array([float({int(r["seed"]): r["blinds"] for r in cells[cell(k, "AO")]["rows"]}[s]) for s in deals])
          for k in COPIES]
    for arm in NEW_ARMS:
        per, xs = {}, []
        for k in COPIES:
            n, j = cell(k, arm), cells[cell(k, arm)]
            _, b = new_arm_summary(n, j, cells[cell(k, "AO")], range(deals[0], deals[-1] + 1))
            bad += b
            bl = {int(r["seed"]): float(r["blinds"]) for r in j["rows"]}
            x = np.array([bl[s] for s in deals])
            xs.append(x)
            per[str(k)] = {"changed_games": changed_games(j), "mean_d": float((x - ao[k - 1]).mean()),
                           "seconds_per_game": j["seconds"] / max(1, len(j["rows"]))}
        D = np.mean(np.asarray([x - y for x, y in zip(xs, ao)]), 0)
        m, sd, _ = half(D, Z_BONF)
        hw = Z_BONF * sd / math.sqrt(PANEL_N)
        C["arms"][arm] = {"copies": per, "D_mean": m, "sd": sd, "forecast_half_width": hw,
                          "forecast_half_width_95": Z95 * sd / math.sqrt(PANEL_N)}
        lines.append(f"{arm}: changed games per copy {[per[str(k)]['changed_games'] for k in COPIES]} of {len(deals)}; "
                     f"sd {sd:.3f}; forecast half-width {hw:.3f} (95%: {Z95 * sd / math.sqrt(PANEL_N):.3f}); "
                     f"calibration D {m:+.3f} (not a result); s/game {[round(per[str(k)]['seconds_per_game'], 2) for k in COPIES]}")
    fx = {}
    for k in COPIES:
        f, x = cells[cell(k, "FAO")], cells[cell(k, "XAO")]
        tf, tx = trace(f), trace(x)
        bf = {int(r["seed"]): r["blinds"] for r in f["rows"]}
        bx = {int(r["seed"]): r["blinds"] for r in x["rows"]}
        fx[str(k)] = {"trace_differs": sum(1 for s in deals if tf.get(s, []) != tx.get(s, [])),
                      "blinds_differ": sum(1 for s in deals if bf[s] != bx[s])}
    C["f_vs_x"] = fx
    lines.append(f"F vs X (FAO vs XAO, same copy and deal): rule-action trace differs {[fx[str(k)]['trace_differs'] for k in COPIES]}; "
                 f"blinds differ {[fx[str(k)]['blinds_differ'] for k in COPIES]} (per copy, of {len(deals)})")
    lines += [f"FAIL {b}" for b in bad[:40]] + [f"calibration checks: {'PASS' if not bad else 'FAIL'}"]
    C["failures"] = bad
    return C, lines, bad


def cmd_calibration_report(a) -> int:
    data = json.loads(resolve(a.results).read_text())
    if data["seed_offset"] < 900_000:
        print("REFUSED calibration deals must be 900000+ (never the panel)")
        return 1
    C, lines, bad = calibration(data)
    print("\n".join(lines))
    if a.json_out:
        resolve(a.json_out).write_text(json.dumps(s11.to_json(C), indent=1, sort_keys=True) + "\n")
    return 1 if bad else 0


# ------------------------------------------------------------------------------------------------ CLI
def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)

    def s13(s):
        s.add_argument("--shop13-results", default=str(s14.DEFAULT_SHOP13), help="shop13's panel results.json (pinned)")

    s = sub.add_parser("verify-pins")
    s13(s)
    s = sub.add_parser("expected")
    s.add_argument("--out", required=True)
    s13(s)
    s = sub.add_parser("validity")
    s.add_argument("--expected", required=True)
    s.add_argument("--results", nargs="+", required=True)
    s.add_argument("--json-out", required=True)
    s13(s)
    s = sub.add_parser("record")
    s.add_argument("--validity", required=True)
    s.add_argument("--results", nargs="+", required=True)
    s.add_argument("--data-out", required=True)
    s.add_argument("--entry", default=DEFAULT_ENTRY)
    s13(s)
    s = sub.add_parser("readout")
    s.add_argument("--validity", required=True)
    s.add_argument("--results", nargs="+", required=True)
    s.add_argument("--out", required=True)
    s.add_argument("--per-seed", default=str(PER_SEED), help="per_seed.csv holding shop14's OHAO rows")
    s13(s)
    s = sub.add_parser("smoke-report")
    s.add_argument("--results", required=True)
    s.add_argument("--shop14", required=True, help="shop14's smoke results.json (arms A AO OH OHAO, same deals)")
    s.add_argument("--json-out", default=None)
    s = sub.add_parser("calibration-report")
    s.add_argument("--results", required=True)
    s.add_argument("--json-out", default=None)
    a = p.parse_args(argv)
    return {"verify-pins": cmd_verify_pins, "expected": cmd_expected, "validity": cmd_validity, "record": cmd_record,
            "readout": cmd_readout, "smoke-report": cmd_smoke_report,
            "calibration-report": cmd_calibration_report}[a.cmd](a)


if __name__ == "__main__":
    raise SystemExit(main())
