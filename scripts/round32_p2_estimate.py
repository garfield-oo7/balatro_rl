"""Round 32 Phase 2 estimator: paired changes, AUC validation, E, W, harm, direction, the deal bootstrap, and each
roster rule's status and reason (plan v4 sections 6.4, 6.5 and 7; amendments A4 items 1, 4, 10, A6 items 6, 7, 12
and A7 v3 FROZEN items 1-19). Build stage 2b deliverable 1.

    estimate(out, allocation, phase1, vouchers=None) -> dict

A pure function of its inputs: it opens no file. The interface (S1, S2) is bound by `tests/test_round32_p2_stage2b.py`'s
header; `scripts/round32_p2_load.py` builds the inputs from real files and `scripts/round32_p2_table.py` turns the
result into the section 8 rule table.

Inputs, in short (the test header has them in full):
- `out`: {"D", "units": UNITS rows, "results": {unit name: unit document with "pairs" {"A", "B"}}, "exit": the
  exit marker}. Optional, for the pilot-cost readout only: "timing": {"workers": workers.jsonl rows, "host",
  "worker_count"}.
- `allocation`: the `round32_p2_alloc.Allocation` the run was dispatched from.
- `phase1`: {"digest", "frames", "conversion", "table", "weights"}; optional "qualifying": {rule: the summed Phase 1
  design weight of its certainly qualifying games}, for the pilot-cost readout only.
- `vouchers`: {work unit name: K11 voucher key}, optional (A7 item 5).

Readings this module takes where A7 leaves a choice are listed in `round32/p2_stage2b_build_report.md` ("Judgment
calls"); each is marked `JC<n>` at the code that applies it.
"""
from __future__ import annotations

import math

import numpy as np
import round32_p2_alloc as alloc
import round32_rules as rules

FLOOR = rules.FLOOR
SCALE = 100.0 / 3000
DRAWS, SEED = 2000, 32
BANKS = ("A", "B")
ARMS = ("control", "treatment")
A8_BOSS = "A8-Boss"
CONVERSIONS = ("main", "undiscounted", "heavier")
AUC_MIN, SUPPORT_MIN = 0.70, 10

IC, RG = "incomplete coverage", "reconstruction gap"
UH, BELOW, WR, REC = "unvalidated horizon", "Phase 2 effect below the floor", "winner risk", "recurrence"
FAILED = "all-later E_max below the floor"
MISMATCH = "direction mismatch"
K12_CASH = "P32 cannot value cash after the qualifying visit"
REASONS = (IC, RG, UH, BELOW, WR, REC, FAILED, MISMATCH, K12_CASH)
CHECKS = ("E floor", "E minus W", "direction", "validation")       # A7 item 2's order
CASH_KEYS = ("v_seed_money", "v_reroll_surplus", "v_clearance_sale", "v_overstock_norm")   # A7 item 5
assert set(CASH_KEYS) <= set(rules.L_V)
UNKNOWN = "unknown"
CASH_MECHANISM = ("P32 measures the cash a voucher changes up to the end of the simulated horizon, through the shops "
                  "and blinds P32 plays there. It leaves unmeasured any value of that cash after the horizon, and any "
                  "effect of later firings of the rule.")


def _fail(why: str):
    raise ValueError(f"round32_p2_estimate: {why}")


def _bounded(est, lo, hi) -> dict:
    f = (lambda x: None if x is None else float(x))
    return {"estimate": f(est), "lower": f(lo), "upper": f(hi)}


NONE3 = {"estimate": None, "lower": None, "upper": None}


# ------------------------------------------------------------------------------------------------ input checks
def _check(out) -> tuple[int, dict, dict]:
    """A7 item 14's estimator part: a run-mode complete or capped marker, the explicit D, the refused map, the finished
    and missing lists, the result documents and both ordered bank lists. ValueError on any discrepancy."""
    if not isinstance(out, dict) or not isinstance(out.get("exit"), dict):
        _fail("markerless output")
    ex = out["exit"]
    if ex.get("mode") != "run":
        _fail(f"exit mode {ex.get('mode')!r}, not run")
    if ex.get("status") not in ("complete", "capped"):
        _fail(f"exit status {ex.get('status')!r}: only a run-mode complete or capped marker is scored")
    D = out.get("D")
    if isinstance(D, bool) or not isinstance(D, int) or D < 1:
        _fail(f"explicit D {D!r}")
    rows = out.get("units")
    if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
        _fail("units is not a list of rows")
    by = {}
    for r in rows:
        if r.get("unit") in by or not isinstance(r.get("unit"), str) or not isinstance(r.get("ok"), bool):
            _fail(f"unit row {r.get('unit')!r}: duplicate name or no boolean ok")
        by[r["unit"]] = r
    fin, mis = ex.get("finished"), ex.get("missing")
    if not isinstance(fin, list) or not isinstance(mis, list):
        _fail("finished or missing is not a list")
    if len(set(fin)) != len(fin) or len(set(mis)) != len(mis) or set(fin) & set(mis):
        _fail("finished and missing must be disjoint, duplicate-free lists")
    ok = {n for n, r in by.items() if r["ok"]}
    if set(fin) | set(mis) != ok:
        _fail("finished and missing do not account for exactly the rows with ok=true")
    if ex["status"] == "complete" and mis:
        _fail("a complete marker with a non-empty missing list")
    want = {n: r.get("reason") for n, r in by.items() if not r["ok"]}
    if not isinstance(ex.get("refused"), dict) or ex["refused"] != want:
        _fail("the refused map differs from the rows with ok=false and their reasons")
    res = out.get("results")
    if not isinstance(res, dict) or set(res) != set(fin):
        _fail("the result documents do not match the finished set")
    for name in sorted(fin):
        _check_doc(res[name], by[name], D)
    return D, by, res


def _check_doc(doc, row: dict, D: int) -> None:
    name = row["unit"]
    if not isinstance(doc, dict) or doc.get("unit") != name:
        _fail(f"{name}: the document names another unit")
    # Sol 2b r1 E3: the descriptor is ignored here; the loader binds the document token to it. A pair token, when
    # present, must equal its document's token (below).
    if not isinstance(doc.get("token"), str) or not doc["token"]:
        _fail(f"{name}: the document has no token")
    if "D" in doc and doc["D"] != D:
        _fail(f"{name}: the document's D differs from the explicit D")
    for k in ("rule", "copy", "deal", "hash", "units"):
        if k == "units" and doc.get(k) is None:
            continue                           # A7 item 19: stored selected keys are optional
        if k in doc and doc[k] != row.get(k):
            _fail(f"{name}: the document's {k} differs from the bound row")
    pairs = doc.get("pairs")
    if not isinstance(pairs, dict) or sorted(pairs) != sorted(BANKS):
        _fail(f"{name}: bank keys {sorted(pairs) if isinstance(pairs, dict) else None}")
    for b in BANKS:
        recs = pairs[b]
        if not isinstance(recs, list) or len(recs) != D:
            _fail(f"{name}: bank {b} holds {len(recs) if isinstance(recs, list) else 'no'} pairs, D is {D}")
        for i, p in enumerate(recs):
            if not isinstance(p, dict) or p.get("status") not in ("ok", "unsupported"):
                _fail(f"{name} {b}{i}: no pair status")
            if ("token" in p and p["token"] != doc.get("token")) or ("bank" in p and p["bank"] != b) or \
                    ("draw" in p and p["draw"] != i):
                _fail(f"{name} {b}{i}: token, bank or draw differs")
            for side in ARMS:
                if not isinstance(p.get(side), dict) or not isinstance(p[side].get("results"), dict):
                    _fail(f"{name} {b}{i}: {side} has no results")


# ------------------------------------------------------------------------------------------------ unit data
class _U:
    """One selected unit's draws: per bank the paired change (or None), and bank A's control clear (or None)."""
    __slots__ = ("u", "skey", "frame", "p", "w", "f", "work", "state", "why", "delta", "ctl", "cause", "cash",
                 "fd", "save")

    def kind(self, cause: str) -> str:
        """A7 item 2: "reconstruction gap" covers units refused with exactly that normalized reason."""
        return RG if self.state == "refused" and self.why == RG else IC


def _frame_of(skey) -> str:
    return skey[1]


def _selected(allocation) -> tuple[dict, dict]:
    sel, norm = {}, {}
    for skey, st in allocation.strata.items():
        den = sum(u.design_weight / st.p for u in st.selected) if st.n else 0.0
        norm[skey] = st.size / den if den else 0.0
        for u in st.selected:
            if u.key in sel:
                _fail(f"unit {u.key} selected twice")
            sel[u.key] = (u, skey, st)
    return sel, norm


def _units(rows: dict, docs: dict, sel: dict, norm: dict, D: int) -> dict[str, _U]:
    seen, data = set(), {}
    for name in sorted(rows):
        row = rows[name]
        keys = row.get("units")
        if not isinstance(keys, list) or not keys:
            _fail(f"{name}: no unit keys")
        for k in keys:
            if k not in sel or k in seen:
                _fail(f"{name}: unit key {k} is not a selected unit, or is in two work units")
            seen.add(k)
            u, skey, st = sel[k]
            if (u.rule, u.copy, u.deal) != (row.get("rule"), row.get("copy"), row.get("deal")):
                _fail(f"{name}: unit key {k} does not belong to the row's rule, copy and deal")
            x = _U()
            x.u, x.skey, x.frame, x.p = u, skey, _frame_of(skey), st.p
            x.w, x.f, x.work = u.design_weight / st.p, norm[skey], name
            x.why = None if row["ok"] else row.get("reason")
            x.state = "refused" if not row["ok"] else ("scored" if name in docs else "missing")
            x.delta = {b: [None] * D for b in BANKS}
            x.cause = {b: [None] * D for b in BANKS}
            x.cash = {b: [None] * D for b in BANKS}
            x.fd = {b: {a: [None] * D for a in ARMS} for b in BANKS}
            x.save = {b: {a: [None] * D for a in ARMS} for b in BANKS}
            x.ctl = [None] * D
            if x.state != "scored":
                c = x.why if x.state == "refused" else "unfinished"
                x.cause = {b: [str(c)] * D for b in BANKS}
            else:
                _fill(x, docs[name], D)
            data[k] = x
    if missing := sorted(set(sel) - seen):
        _fail(f"{len(missing)} selected units are in no work unit, e.g. {missing[0]}")
    return data


def _fill(x: _U, doc: dict, D: int) -> None:
    t = x.u.target
    for b in BANKS:
        for i, p in enumerate(doc["pairs"][b]):
            if p["status"] != "ok":
                x.cause[b][i] = str(p.get("reason") or "unsupported")
                continue
            c, r = p["control"]["results"].get(t), p["treatment"]["results"].get(t)
            if not isinstance(c, dict) or not isinstance(r, dict):
                _fail(f"{x.work} {b}{i}: an ok pair has no result for target {t}")
            if "unsupported" in (c.get("outcome"), r.get("outcome")):
                x.cause[b][i] = str(c.get("reason") or r.get("reason") or "unsupported")
                continue
            if not {c.get("outcome"), r.get("outcome")} <= {"cleared", "not_cleared"}:
                _fail(f"{x.work} {b}{i}: outcome {c.get('outcome')!r} / {r.get('outcome')!r}")
            cc, rr = int(c["outcome"] == "cleared"), int(r["outcome"] == "cleared")
            x.delta[b][i] = rr - cc
            if b == "A":
                x.ctl[i] = cc
            cd = p.get("cash_diff")
            if isinstance(cd, (int, float)) and not isinstance(cd, bool):
                x.cash[b][i] = float(cd)
            for a, res in zip(ARMS, (c, r)):
                x.fd[b][a][i] = bool((p[a].get("flags") or {}).get("face_down"))
                x.save[b][a][i] = bool(res.get("save"))


# ------------------------------------------------------------------------------------------------ small helpers
def _conversions(table: dict) -> dict:
    out = {}
    for name, row in table.items():
        c = float(row["conversion"])
        cell = name.replace("_", "-")
        boss = cell == A8_BOSS
        out[cell] = {"main": c, "undiscounted": 1.0 if boss else 2 * c, "heavier": 1.0 if boss else c / 2}
    return out


def _conv(conv: dict, cell: str) -> dict:
    if cell not in conv:
        _fail(f"the conversion table lacks {cell}")
    return conv[cell]


def _phase1_rows(table: list) -> list[dict]:
    order = {"late": 0, "mid": 1, "early": 2}
    out = []
    for t in table:
        for w in t["windows"]:
            out.append({"rule": t["rule"], "window": w["window"], "status": w["status"], "reason": w["reason"],
                        "roster": w.get("roster"), "emax_all": w.get("emax_all"), "emax_horizon": w.get("emax_horizon"),
                        "recurrence": w.get("recurrence"), "per_copy": w.get("per_copy"),
                        "cells": w.get("cells")})
    return sorted(out, key=lambda r: (alloc.rule_order(r["rule"]), order.get(r["window"], 9), r["window"]))


def _roster_row(table: list, rule: str) -> dict:
    hits = [w for t in table if t["rule"] == rule for w in t["windows"] if w.get("roster") is True]
    if len(hits) != 1:
        _fail(f"{rule}: {len(hits)} roster rows in the Phase 1 table, want 1")
    return hits[0]


def _mass(entries: dict) -> dict:
    """{kind: mass} and {cause: mass} of a mass-entry dict (key -> (cause, kind, mass)); a draw counts once."""
    kinds, causes = {RG: 0.0, IC: 0.0}, {}
    for k in sorted(entries, key=repr):
        cause, kind, m = entries[k]
        kinds[kind] += m
        causes[cause] = causes.get(cause, 0.0) + m
    return {"kinds": kinds, "causes": dict(sorted(causes.items()))}


def _kinds_in_order(m: dict) -> list[str]:
    """A7 item 2: the larger mass first; a tie goes to "reconstruction gap"."""
    got = [(k, v) for k, v in m["kinds"].items() if v > 0]
    return [k for k, _ in sorted(got, key=lambda kv: (-kv[1], kv[0] != RG))]


def _fmt(x: float) -> str:
    return f"{x:.6g}"


def _cells_str(cells) -> str:
    return ", ".join(sorted(cells, key=alloc.cell_order))


# ------------------------------------------------------------------------------------------------ bootstrap
class _Boot:
    """A7 item 16: one fresh `default_rng(32)` per distinct sorted union; each replicate's deal multiplicities."""

    def __init__(self):
        self.cache: dict[tuple, np.ndarray] = {}

    def mult(self, deals) -> tuple[list, np.ndarray]:
        union = tuple(sorted({int(d) for d in deals}))
        if union not in self.cache:
            n = len(union)
            if n == 0:
                self.cache[union] = np.zeros((DRAWS, 0))
            else:
                idx = np.random.default_rng(SEED).integers(0, n, size=(DRAWS, n))
                m = np.zeros((DRAWS, n))
                np.add.at(m, (np.repeat(np.arange(DRAWS), n), idx.ravel()), 1.0)
                self.cache[union] = m
        return list(union), self.cache[union]


def _interval(reps) -> list | None:
    reps = np.asarray(reps, dtype=float)
    reps = reps[~np.isnan(reps)]
    if reps.size == 0:
        return None
    lo, hi = np.percentile(reps, [2.5, 97.5])
    return [float(lo), float(hi)]


def _vec(per_deal: dict, union: list) -> np.ndarray:
    return np.array([per_deal.get(d, 0.0) for d in union], dtype=float)


# ------------------------------------------------------------------------------------------------ AUC
class _Ent:
    """One unit in an AUC comparison: weight, score bounds and point, and whether it is a missing comparison."""
    __slots__ = ("key", "copy", "deal", "frame", "skey", "w", "wp", "lo", "hi", "pt", "missing", "scored",
                 "allocated", "x")


def _conc(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    return (a > b).astype(float) + 0.5 * (a == b)


def _arrays(C: list, L: list, wkey: str):
    wc = np.array([getattr(c, wkey) for c in C])
    wl = np.array([getattr(e, wkey) for e in L])
    pw = np.outer(wc, wl)
    mc = np.array([c.missing for c in C])
    ml = np.array([e.missing for e in L])
    miss = mc[:, None] | ml[None, :]
    g = (lambda es, a: np.array([0.0 if getattr(e, a) is None else getattr(e, a) for e in es]))
    lo = np.where(miss, 0.0, _conc(g(C, "lo")[:, None], g(L, "hi")[None, :]))
    hi = np.where(miss, 1.0, _conc(g(C, "hi")[:, None], g(L, "lo")[None, :]))
    sc = np.array([c.pt is not None for c in C])[:, None] & np.array([e.pt is not None for e in L])[None, :]
    pt = np.where(sc, _conc(g(C, "pt")[:, None], g(L, "pt")[None, :]), 0.0)
    return pw, lo, hi, sc, pt


def _auc(groups: list, wkey: str) -> dict:
    """Weighted concordance over the clear-loss pairs of each group (one group per rule), ties at half credit (6.4);
    bounds from A7 item 7's score ends, missing comparisons in [0, 1]; the point over scored pairs only (item 18)."""
    tot = lo = hi = snum = sden = 0.0
    for C, L in groups:
        if not C or not L:
            continue
        pw, cl, ch, sc, pt = _arrays(C, L, wkey)
        tot += float(pw.sum())
        lo += float((pw * cl).sum())
        hi += float((pw * ch).sum())
        snum += float((pw * sc * pt).sum())
        sden += float((pw * sc).sum())
    if tot <= 0:
        return dict(NONE3)
    return _bounded(snum / sden if sden > 0 else None, lo / tot, hi / tot)


def _auc_boot(groups: list, wkey: str, boot: _Boot, deals) -> tuple[list | None, int]:
    """Replicate AUC points (A7 item 16): each observation's weight times its deal's multiplicity; a replicate with
    no scored eligible pair is undefined."""
    union, M = boot.mult(deals)
    pos = {d: j for j, d in enumerate(union)}
    num, den = np.zeros(DRAWS), np.zeros(DRAWS)
    for C, L in groups:
        C = [c for c in C if c.pt is not None]
        L = [e for e in L if e.pt is not None]
        if not C or not L:
            continue
        pw, _, _, sc, pt = _arrays(C, L, wkey)
        Mc = M[:, [pos[c.deal] for c in C]]
        Ml = M[:, [pos[e.deal] for e in L]]
        num += ((Mc @ (pw * pt)) * Ml).sum(axis=1)
        den += ((Mc @ pw) * Ml).sum(axis=1)
    undefined = int((den <= 0).sum()) if union else DRAWS
    if not union:
        return None, undefined
    with np.errstate(invalid="ignore", divide="ignore"):
        reps = np.where(den > 0, num / np.where(den > 0, den, 1.0), np.nan)
    return _interval(reps), undefined


# ------------------------------------------------------------------------------------------------ the estimator
def estimate(out, allocation, phase1, vouchers=None) -> dict:
    D, rows, docs = _check(out)
    sel, norm = _selected(allocation)
    data = _units(rows, docs, sel, norm, D)
    frames = phase1["frames"]
    rule_list = sorted(frames, key=alloc.rule_order)
    if extra := sorted({k[0] for k in allocation.strata} - set(rule_list)):
        _fail(f"the allocation holds rules outside the Phase 1 frames: {extra}")
    conv = _conversions(phase1["conversion"])
    table = phase1["table"]
    weights = phase1["weights"]
    boot = _Boot()

    # Every frame unit in AUC form, and the frozen pooled membership counts (6.4).
    members: dict[tuple, int] = {}
    entries: dict[tuple, dict] = {}          # (rule, cell) -> {"clear": [_Ent], "loss": [_Ent]}
    for r in rule_list:
        f = frames[r]
        for frame, units in (("loss", f.loss), ("clear", f.clear), ("winner", f.winner)):
            for u in units:
                members[(u.copy, u.deal, u.target, u.label)] = members.get((u.copy, u.deal, u.target, u.label), 0) + 1
    for r in rule_list:
        f = frames[r]
        for frame, units in (("loss", f.loss), ("clear", f.clear), ("winner", f.winner)):
            for u in sorted(units, key=lambda u: u.key):
                skey = (r, frame, None if frame == "winner" else u.stratum)
                st = allocation.strata.get(skey)
                if st is None:
                    _fail(f"the allocation has no stratum {skey}")
                e = _Ent()
                e.key, e.copy, e.deal, e.frame, e.skey = u.key, u.copy, u.deal, frame, skey
                cnt = members[(u.copy, u.deal, u.target, u.label)]
                if st.n == 0:                       # A7 item 7: zero-allocation population weight, missing
                    e.w, e.allocated, e.x = u.design_weight, False, None
                    e.lo = e.hi = e.pt = None
                    e.missing, e.scored = True, False
                elif u.key in data:
                    x = data[u.key]
                    e.w, e.allocated, e.x = x.w, True, x
                    s = sum(1 for c in x.ctl if c is not None)
                    k = sum(c for c in x.ctl if c is not None)
                    e.scored = s > 0
                    e.missing = s == 0
                    e.lo, e.hi = (k / D, (k + D - s) / D) if s else (None, None)
                    e.pt = k / s if s else None
                else:
                    continue                        # represented by the selected units' inverse inclusion weights
                e.wp = e.w / cnt
                entries.setdefault((r, u.target), {"clear": [], "loss": []})["loss" if frame == "loss" else
                                                                                "clear"].append(e)
    cells_of = {r: sorted({t for (rr, t) in entries if rr == r}, key=alloc.cell_order) for r in rule_list}

    # Pooled AUC, support and its bootstrap per cell, over the contributing frames at the cell (Sol 2b r1 E1, r1 fix
    # rulings 5 and 6): a rule's frame at the cell contributes only when it holds at least one clear and one loss unit
    # (allocated or zero-allocation), so it can supply a clear-loss comparison. Only those frames enter pooled possible
    # support and the pooled bootstrap union; observed support also needs one allocated clear and one allocated loss in
    # the frame (zero-allocation units add positive-weight comparison bounds but no observed support).
    pooled, pooled_units = {}, {}
    for t in sorted({t for (_, t) in entries}, key=alloc.cell_order):
        groups = [(entries[(r, t)]["clear"], entries[(r, t)]["loss"]) for r in rule_list if (r, t) in entries]
        groups = [(C, L) for C, L in groups if C and L]
        obs = {lab: set() for lab in ("clear", "loss")}
        poss = {lab: set() for lab in ("clear", "loss")}
        for C, L in groups:
            observed = any(e.allocated for e in C) and any(e.allocated for e in L)
            for lab, es in (("clear", C), ("loss", L)):
                if observed:
                    obs[lab] |= {(e.copy, e.deal) for e in es if e.scored}
                poss[lab] |= {(e.copy, e.deal) for e in es}
        auc = _auc(groups, "wp")
        deals = [e.deal for C, L in groups for e in C + L if e.allocated]
        auc["interval"], undefined = _auc_boot(groups, "wp", boot, deals)
        if auc["estimate"] is None:
            auc["interval"] = None
        pooled[t] = {"auc": auc, "undefined": undefined, "observed": {k: len(v) for k, v in obs.items()},
                     "possible": {k: len(v) for k, v in poss.items()}}
        pooled_units[t] = [e for C, L in groups for e in C + L]

    results = {}
    for r in rule_list:
        results[r] = _rule(r, D, data, allocation, frames[r], entries, cells_of[r], pooled, pooled_units, conv, table,
                           weights, boot, docs, rows, vouchers, out, phase1)
    return {"schema": "round32-phase2-estimate-v1", "D": D, "floor": FLOOR,
            "bootstrap": {"draws": DRAWS, "seed": SEED},
            "phase1": {"digest": phase1.get("digest"), "rows": _phase1_rows(table)},
            "exit": {"status": out["exit"]["status"], "finished": len(out["exit"]["finished"]),
                     "missing": len(out["exit"]["missing"]), "refused": len(out["exit"]["refused"])},
            "rules": results}


def _rule(r, D, data, allocation, f, entries, cells, pooled, pooled_units, conv, table, weights, boot, docs, rows,
          vouchers, out, phase1) -> dict:
    row = _roster_row(table, r)
    units = sorted((x for x in data.values() if x.u.rule == r), key=lambda x: x.u.key)
    strata = {k: st for k, st in allocation.strata.items() if k[0] == r}
    loss_strata = {t: sorted((k for k in strata if k[1] == "loss" and k[2][1] == t), key=repr) for t in cells}
    by_key = {x.u.key: x for x in units}

    # ---- per-cell AUC and validation (6.4, A7 items 7, 18, 19)
    cell_out, validated, coverage_case, open_by, pilot = {}, {}, {}, {}, {}
    rule_deals = sorted({x.u.deal for x in units} | {int(d) for _, d in row["winners"]["certain"]} |
                        {int(d) for _, d in row["winners"]["possible"]})
    for t in cells:
        C, L = entries[(r, t)]["clear"], entries[(r, t)]["loss"]
        own = _auc([(C, L)], "w")
        own["interval"], und = _auc_boot([(C, L)], "w", boot, rule_deals)
        if own["estimate"] is None:
            own["interval"] = None
        P = pooled[t]
        obs = {lab: len({(e.copy, e.deal) for e in es if e.scored}) for lab, es in (("clear", C), ("loss", L))}
        alloc_poss = {lab: len({(e.copy, e.deal) for e in es if e.allocated}) for lab, es in (("clear", C),
                                                                                              ("loss", L))}
        all_poss = {lab: len({(e.copy, e.deal) for e in es}) for lab, es in (("clear", C), ("loss", L))}
        pa = P["auc"]
        own_active = min(alloc_poss.values()) >= SUPPORT_MIN       # A7 item 7: observed or completable support
        # Sol 2b r1 E2: which requirement leaves the cell open, named in the coverage detail.
        open_by[t] = [name for name, bad in (
            ("pooled support", min(P["observed"].values()) < SUPPORT_MIN),
            ("pooled AUC", pa["lower"] is None or pa["lower"] < AUC_MIN),
            ("own-label support", min(obs.values()) < 1),
            ("own AUC", own_active and (own["lower"] is None or own["lower"] < AUC_MIN))) if bad]
        ok = not open_by[t]
        validated[t] = bool(ok)
        # A7 item 2: a coverage case could meet every requirement once all unknown evidence resolves.
        case = (not ok and min(P["possible"].values()) >= SUPPORT_MIN and pa["upper"] is not None and
                pa["upper"] >= AUC_MIN and min(all_poss.values()) >= 1 and
                (min(all_poss.values()) < SUPPORT_MIN or (own["upper"] is not None and own["upper"] >= AUC_MIN)))
        coverage_case[t] = bool(case)
        # A9 v3 item 1: a pilot coverage cell is an A7 item 2 coverage case, or an unvalidated cell whose possible
        # pooled support and pooled AUC upper bound meet the pooled gates and whose allocated own frame holds both
        # labels; the own-rule AUC check is activated by allocated support at the frozen allocation (A7 item 7, freeze
        # clarification 2), and when active the own AUC upper bound must reach its gate. Eligibility only (JC48).
        extra = (not ok and min(P["possible"].values()) >= SUPPORT_MIN and pa["upper"] is not None and
                 pa["upper"] >= AUC_MIN and min(alloc_poss.values()) >= 1 and
                 (not own_active or (own["upper"] is not None and own["upper"] >= AUC_MIN)))
        pilot[t] = bool(case or extra)
        cell_out[t] = {"auc_rule": own, "auc_pooled": dict(pa), "validated": validated[t],
                       "auc_rule_undefined": und, "auc_pooled_undefined": P["undefined"],
                       "coverage_case": coverage_case[t],
                       "support": {"rule_observed": obs, "rule_possible": all_poss, "rule_allocated": alloc_poss,
                                   "pooled_observed": P["observed"], "pooled_possible": P["possible"]}}

    # ---- the stratum estimator per cell and bank (6.5, A7 items 3 and 15)
    cellsum = {b: {} for b in BANKS}         # t -> (lo, est, hi, point mean or None, N)
    evec = {b: {c: {} for c in CONVERSIONS} for b in BANKS}   # per-deal scored-only E contributions (bootstrap)
    loss_unknown = {b: {} for b in BANKS}    # t -> mass entries
    for t in cells:
        N = sum(strata[k].size for k in loss_strata[t])
        for b in BANKS:
            lo = est = hi = 0.0
            pt_num = pt_den = 0.0
            ent = {}
            means = []
            for k in loss_strata[t]:
                st = strata[k]
                if st.n == 0:
                    lo -= st.size
                    hi += st.size
                    ent[("stratum", k)] = ("unallocated", IC, st.size)
                    continue
                den = sum(u.design_weight / st.p for u in st.selected)
                num = miss = sw = 0.0
                per_deal = {}
                for u in sorted(st.selected, key=lambda u: u.key):
                    x = by_key[u.key]
                    dw = x.w / D
                    for i in range(D):
                        v = x.delta[b][i]
                        if v is None:
                            miss += dw
                            ent[("draw", b, u.key, i)] = (x.cause[b][i], x.kind(x.cause[b][i]), x.f * dw)
                        else:
                            num += dw * v
                            sw += dw
                            per_deal[u.deal] = per_deal.get(u.deal, 0.0) + dw * v
                est += st.size * num / den
                lo += st.size * (num - miss) / den
                hi += st.size * (num + miss) / den
                if sw > 0:
                    pt_num += st.size * num / sw
                    pt_den += st.size
                    means.append((st.size, sw, per_deal))
            point = pt_num / pt_den if pt_den > 0 else None
            cellsum[b][t] = (lo, est, hi, point, N)
            loss_unknown[b][t] = ent
            if point is not None and N > 0:
                for c in CONVERSIONS:
                    cv = _conv(conv, t)[c]
                    for size, sw, per_deal in means:
                        for d, v in per_deal.items():
                            evec[b][c].setdefault(t, {})
                            evec[b][c][t][d] = evec[b][c][t].get(d, 0.0) + SCALE * cv * N * size / pt_den * v / sw
        for b in BANKS:
            lo, est, hi, point, N = cellsum[b][t]
            cell_out[t][f"change_{b}"] = (_bounded(point, lo / N, hi / N) if N > 0 else dict(NONE3))
        cell_out[t]["N"] = float(N)

    vcells = [t for t in cells if validated[t]]
    vloss = [t for t in vcells if cellsum["A"][t][4] > 0]
    available = bool(vcells)                   # A7 item 4: with no validated cell E is unavailable

    def e_of(b: str, c: str) -> dict:
        if not available:
            return dict(NONE3)
        lo = sum(SCALE * _conv(conv, t)[c] * cellsum[b][t][0] for t in vloss)
        hi = sum(SCALE * _conv(conv, t)[c] * cellsum[b][t][2] for t in vloss)
        pts = [cellsum[b][t][3] for t in vloss]
        pt = None if any(p is None for p in pts) else sum(SCALE * _conv(conv, t)[c] * cellsum[b][t][4] * cellsum[b][t][3]
                                                           for t in vloss)
        return _bounded(pt, lo, hi)

    E = {c: e_of("A", c) for c in CONVERSIONS}
    E_B = {"main": e_of("B", "main")}         # JC5: E_B goes null with E
    emax_valid = sum(SCALE * _conv(conv, t)["main"] * cellsum["A"][t][4] for t in vloss)
    emax_all = {"lower": float(row["emax_all"]["lower"]), "upper": float(row["emax_all"]["upper"])}

    # ---- direction (A7 items 3 and 4, A4 item 10)
    def signs(b: dict) -> set:
        s = set()
        if b["lower"] < 0:
            s.add(-1)
        if b["lower"] <= 0 <= b["upper"]:
            s.add(0)
        if b["upper"] > 0:
            s.add(1)
        return s
    if not available:
        direction, sA, sB = "unresolved", set(), set()
    else:
        sA, sB = signs(E["main"]), signs(E_B["main"])
        if len(sA) == 1 and sA == sB:
            direction = "match"
        elif not (sA & sB):                    # bank B at exactly zero against a positive bank A lands here
            direction = "mismatch"
        else:
            direction = "unresolved"
    usable = available and direction == "match"

    # ---- winners (6.5, A4 item 4, A7 items 7 and 17)
    a8_valid = validated.get(A8_BOSS, False)
    wframe = {(u.copy, u.deal): u for u in f.winner}
    possible = sorted({(int(c), int(d)) for c, d in row["winners"]["possible"]})
    certain = sorted({(int(c), int(d)) for c, d in row["winners"]["certain"]} - set(possible))
    ledger = {"usable": 0, "possible": len(possible), "not_validated": 0, "beyond_horizon": 0, "unsampled": 0,
              "refused_or_unfinished": 0, "partly_scored": 0}

    def wt(c, d) -> float:
        k = f"{c}:{d}"
        if k not in weights:
            _fail(f"{r}: Phase 1 weights lack winner {k}")
        return float(weights[k])
    W_bound = W_diag = W_diag_hi = 0.0
    wvec = {}
    for c, d in certain:
        w = wt(c, d)
        u = wframe.get((c, d))
        x = by_key.get(u.key) if u is not None else None
        known = [v for v in x.delta["A"] if v is not None] if x is not None else []
        nmiss = D - len(known)
        if u is None:
            ledger["beyond_horizon"] += 1
        elif not a8_valid:
            ledger["not_validated"] += 1
        elif x is None:
            ledger["unsampled"] += 1
        elif x.state != "scored":
            ledger["refused_or_unfinished"] += 1
        elif nmiss:
            ledger["partly_scored"] += 1
        usable_w = u is not None and a8_valid and x is not None and x.state == "scored" and nmiss == 0
        charge = w * max(0.0, -sum(known) / D) if usable_w else w
        if usable_w:
            ledger["usable"] += 1
        W_bound += charge
        wvec[d] = wvec.get(d, 0.0) + SCALE * charge
        if u is None or not a8_valid:
            W_diag += w
            W_diag_hi += w
        elif x is None:
            W_diag_hi += w                     # an unsampled winner's mean ranges over [-1, +1]
        else:
            W_diag += w * max(0.0, -(sum(known) + nmiss) / D)
            W_diag_hi += w * max(0.0, -(sum(known) - nmiss) / D)
    for c, d in possible:
        w = wt(c, d)
        W_bound += w
        W_diag += w
        W_diag_hi += w
        wvec[d] = wvec.get(d, 0.0) + SCALE * w
    W = SCALE * W_bound
    W_scored = 0.0
    for u in sorted(f.winner, key=lambda u: u.key):
        x = by_key.get(u.key)
        if x is None:
            continue
        known = [v for v in x.delta["A"] if v is not None]
        if known:
            W_scored += x.w * max(0.0, -sum(known) / len(known))
    W_scored *= SCALE
    notes = []
    if not a8_valid:
        notes.append("Ante 8 Boss not validated")
    if ledger["beyond_horizon"]:
        notes.append("triggered winners not scored (horizon)")

    # ---- harm over matched non-winner clears (A4 item 10, A7 item 7)
    won = set(certain) | set(possible) | set(wframe)
    harm_lo = harm_hi = harm_pt = 0.0
    hvec = {}
    harm_cells = {}
    for t in vcells:
        cv = _conv(conv, t)["main"]
        hl = hh = hp = 0.0
        for k in sorted((k for k in strata if k[1] == "clear" and k[2][1] == t), key=repr):
            st = strata[k]
            if st.n == 0:
                hh += sum(u.design_weight for u in f.clear if u.stratum == k[2] and (u.copy, u.deal) not in won)
                continue
            for u in sorted(st.selected, key=lambda u: u.key):
                if (u.copy, u.deal) in won:
                    continue
                x = by_key[u.key]
                known = [v for v in x.delta["A"] if v is not None]
                nmiss = D - len(known)
                hl += x.w * max(0.0, -(sum(known) + nmiss) / D)
                hh += x.w * max(0.0, -(sum(known) - nmiss) / D)
                if known:
                    h = x.w * max(0.0, -sum(known) / len(known))
                    hp += h
                    hvec[u.deal] = hvec.get(u.deal, 0.0) + SCALE * cv * h
        harm_cells[t] = _bounded(SCALE * cv * hp, SCALE * cv * hl, SCALE * cv * hh)
        harm_lo += SCALE * cv * hl
        harm_hi += SCALE * cv * hh
        harm_pt += SCALE * cv * hp
    harm = _bounded(harm_pt, harm_lo, harm_hi)
    # Sol 2b r1 E4: E's scored-only point minus the frozen W bound minus scored-only harm; opposite-endpoint bounds.
    net = (_bounded(None if E["main"]["estimate"] is None else E["main"]["estimate"] - W - harm_pt,
                    E["main"]["lower"] - W - harm_hi, E["main"]["upper"] - W - harm_lo)
           if available else dict(NONE3))

    # ---- bootstrap intervals (A7 items 8, 16, 19)
    union, M = boot.mult(rule_deals)
    flat = {b: {c: {} for c in CONVERSIONS} for b in BANKS}
    for b in BANKS:
        for c in CONVERSIONS:
            for t in vloss:
                for d, v in evec[b][c].get(t, {}).items():
                    flat[b][c][d] = flat[b][c].get(d, 0.0) + v
    intervals = {}
    for c in CONVERSIONS:
        E[c]["interval"] = _interval(M @ _vec(flat["A"][c], union)) if E[c]["estimate"] is not None and union \
            else None
    E_B["main"]["interval"] = (_interval(M @ _vec(flat["B"]["main"], union))
                               if E_B["main"]["estimate"] is not None and union else None)
    ev, wv, hv = (_vec(flat["A"]["main"], union), _vec(wvec, union), _vec(hvec, union)) if union else (None,) * 3
    harm["interval"] = _interval(M @ hv) if union else None
    intervals["W"] = _interval(M @ wv) if union else None
    if E["main"]["estimate"] is not None and union:
        intervals["E_minus_W"] = _interval(M @ (ev - wv))
        intervals["net"] = _interval(M @ (ev - wv - hv))
    else:
        intervals["E_minus_W"] = intervals["net"] = None

    # ---- coverage masses per check (A7 item 2)
    def loss_entries(b: str, ts) -> dict:
        got = {}
        for t in ts:
            got.update(loss_unknown[b][t])
        return got

    def auc_entries(t: str) -> dict:
        """The unknown AUC evidence at cell t: the rule's own frame and every contributing pooled frame (Sol 2b r1 E2,
        JC15); a draw or a zero-allocation stratum counts once."""
        got = {}
        for e in entries[(r, t)]["clear"] + entries[(r, t)]["loss"] + pooled_units.get(t, []):
            if not e.allocated:
                got[("stratum", e.skey)] = ("unallocated", IC, allocation.strata[e.skey].size)
                continue
            x = e.x
            for i in range(D):
                if x.ctl[i] is None:
                    got[("draw", "A", x.u.key, i)] = (x.cause["A"][i], x.kind(x.cause["A"][i]), x.f * x.w / D)
        return got
    cov_cells = [t for t in cells if coverage_case[t]]
    EL, EU = (E["main"]["lower"], E["main"]["upper"]) if available else (None, None)

    # A8 item 1 (and item 3): each coverage-case cell's E contribution bounds per bank at the main conversion; the
    # worst case adds min(0, lower contribution) of every coverage-case cell to the validated lower bound.
    def contrib(b: str, t: str, k: int) -> float:
        return SCALE * _conv(conv, t)["main"] * cellsum[b][t][k] if cellsum[b][t][4] > 0 else 0.0
    harmful_A = [t for t in cov_cells if contrib("A", t, 0) < 0]
    EL_worst = EL + sum(contrib("A", t, 0) for t in harmful_A) if available else None
    a8, a8_cells = None, []
    if usable and EL >= FLOOR and EL - W >= FLOOR and cov_cells:
        # JC30: item 1 decides only rows whose pass checks all hold on the validated cells.
        if EL_worst < FLOOR or EL_worst - W < FLOOR:
            a8 = "E floor" if EL_worst < FLOOR else "E minus W"
            a8_cells = harmful_A
            got = loss_entries("A", vloss + harmful_A)
            for t in harmful_A:
                got.update(auc_entries(t))
        else:
            got, loose = {}, []
            for b, s in (("A", sA), ("B", sB)):
                Eb = E["main"] if b == "A" else E_B["main"]
                lo = Eb["lower"] + sum(min(0.0, contrib(b, t, 0)) for t in cov_cells)
                hi = Eb["upper"] + sum(max(0.0, contrib(b, t, 2)) for t in cov_cells)
                if lo > 0 or hi < 0 or lo == hi == 0:
                    continue
                moving = [t for t in cov_cells if (contrib(b, t, 0) < 0 and s != {-1}) or
                          (contrib(b, t, 2) > 0 and s != {1})]
                loose.append(b)
                got.update(loss_entries(b, vloss + moving))
                for t in moving:
                    got.update(auc_entries(t))
                a8_cells = sorted(set(a8_cells) | set(moving), key=alloc.cell_order)
            if loose:
                a8 = "direction"
    checks, helping = ({a8: got} if a8 else {}), []
    lossA = loss_entries("A", vloss)
    if available and EL < FLOOR <= EU:
        checks["E floor"] = lossA
    else:
        base = EU if available else 0.0
        contrib = {t: SCALE * _conv(conv, t)["main"] * max(0.0, cellsum["A"][t][2]) for t in cov_cells}
        if base < FLOOR and cov_cells and base + sum(contrib.values()) >= FLOOR:
            helping = [t for t in cov_cells if contrib[t] > 0]
            got = dict(lossA)
            got.update(loss_entries("A", helping))
            for t in helping:
                got.update(auc_entries(t))
            checks["E floor"] = got
    if available and EL - W < FLOOR <= EU - W:
        checks["E minus W"] = lossA
    if available and direction == "unresolved":
        got = {}
        for b, s in (("A", sA), ("B", sB)):
            if len(s) > 1:
                got.update(loss_entries(b, vloss))
        checks["direction"] = got
    if cov_cells:
        got = {}
        for t in cov_cells:
            got.update(auc_entries(t))
        checks["validation"] = got
    all_checks = {"E floor": lossA, "E minus W": lossA,
                  "direction": {**loss_entries("A", vloss), **loss_entries("B", vloss)},
                  # Sol 2b r1 E2: a closed validation check still shows the unknown AUC evidence of every cell
                  "validation": {k: v for t in cells for k, v in auc_entries(t).items()}}
    coverage = {c: {"open": c in checks, **_mass(checks.get(c, all_checks[c]))} for c in CHECKS}

    # ---- outside reach (A7 items 12 and 18)
    outside = max(0.0, emax_all["upper"] - emax_valid)
    if usable:
        if EU < FLOOR:
            plaus = outside > 0 and EU + outside >= FLOOR
        elif EL < FLOOR:
            plaus = None                      # JC1: coverage leaves the horizon-pilot need unresolved
        else:
            plaus = False
        # A8 item 3 (and the r1 fix brief's reading 6): the augmented lower endpoint, and its winner-risk check, start
        # from E's lower bound plus min(0, lower contribution) of every coverage-case cell.
        direct = bool(plaus) and EL_worst + outside >= FLOOR and EL_worst + outside - W >= FLOOR
        reach_note = ("E alone straddles the floor: coverage leaves the need for a horizon pilot unresolved"
                      if plaus is None else "")
        pilot_cells = [t for t in cells if pilot[t]]
        if plaus is True and pilot_cells:
            # A9 v3 item 1 replaces A8 item 3's last bullet when there are pilot coverage cells; with none, the A7
            # item 12 test above stands. A9's lower endpoint never exceeds A8 item 3's (more cells, a smaller credit).
            failed = _a9_failures(pilot_cells, vloss, cellsum, conv, E["main"], W, outside, signs)
            direct = not failed
            if failed:
                reach_note = (f"A9: not eligible for a direct pilot over pilot coverage cells {_cells_str(pilot_cells)}"
                              f": {'; '.join(failed)}")
    elif not available:
        plaus = outside > 0 and emax_valid + outside >= FLOOR     # JC2: the within-reach ceiling is emax_valid
        direct = False
        reach_note = ("the within-reach ceiling alone already reaches the floor" if emax_valid >= FLOOR else
                      "E unavailable; W published; the winner-risk check has not been cleared by Phase 2")
    else:
        plaus = outside >= FLOOR and outside > 0
        direct = False
        reach_note = "E unusable; W published; the winner-risk check has not been cleared by Phase 2"
    unval_in_horizon = sum(SCALE * _conv(conv, t)["main"] * cellsum["A"][t][4] for t in cells
                           if not validated[t] and cellsum["A"][t][4] > 0)
    eh = row.get("emax_horizon") or {}
    exposure = {"outside_ceiling": outside, "unvalidated_in_horizon": unval_in_horizon,
                "beyond_horizon": {k: (float(emax_all[k]) - float(eh[k])) if k in eh else None
                                   for k in ("lower", "upper")},
                "emax_all": emax_all, "emax_horizon": eh or None, "note": reach_note}

    # ---- item 17 winner coverage readout
    C17 = SCALE * W_diag
    if usable:
        could = bool(C17 < W and EU >= FLOOR + C17 and EL < FLOOR + W)
    else:
        could = None
    winner_coverage = {"charge": C17, "charge_upper": SCALE * W_diag_hi, "could_differ": could,
                       "note": "a diagnostic that holds validation fixed; it enters no gate"}

    # ---- refusal flags and unknown weights (A7 item 9)
    rec = {"total": 0, "rr78": 0, "first_action": 0}
    rec_bank = {b: {"total": 0, "rr78": 0, "first_action": 0} for b in BANKS}
    rec_mass = {b: {fr: {"total": 0.0, "rr78": 0.0, "first_action": 0.0} for fr in ("loss", "clear", "winner")}
                for b in BANKS}
    for name in sorted(n for n, row_ in rows.items() if row_.get("rule") == r and n in docs):
        keys = sorted(rows[name]["units"])
        for b in BANKS:
            for p in docs[name]["pairs"][b]:
                fl = (p.get("treatment") or {}).get("flags") or {}
                rr, fa = bool(fl.get("refused_rr78")), bool(fl.get("refused_first_action"))
                tot = rr or fa or bool(fl.get("refused_recorded"))
                for kind, on in (("total", tot), ("rr78", rr), ("first_action", fa)):
                    if not on:
                        continue
                    rec[kind] += 1
                    rec_bank[b][kind] += 1
                    for k in keys:
                        x = data[k]
                        rec_mass[b][x.frame][kind] += x.w / D
    loss_total_valid = sum(cellsum["A"][t][4] for t in vloss)
    unknown = {}
    for b in BANKS:
        m = sum(v[2] for v in loss_entries(b, vloss).values())
        unval = [t for t in cells if not validated[t]]
        unknown[b] = {"mass": m, "share": (m / loss_total_valid) if loss_total_valid > 0 else None,
                      "unvalidated_unscored_mass": sum(v[2] for v in loss_entries(b, unval).values()),
                      "unvalidated_total_mass": float(sum(cellsum[b][t][4] for t in unval))}
    clear_unknown = {b: {"clear": {}, "winner": {}} for b in BANKS}
    for k in sorted((k for k in strata if k[1] in ("clear", "winner")), key=repr):
        st = strata[k]
        t = A8_BOSS if k[1] == "winner" else k[2][1]
        for b in BANKS:
            slot = clear_unknown[b][k[1]].setdefault(t, {"mass": 0.0, "population": 0.0})
            slot["population"] += st.size
            if st.n == 0:
                slot["mass"] += st.size
                continue
            for u in st.selected:
                x = by_key[u.key]
                slot["mass"] += sum(x.f * x.w / D for v in x.delta[b] if v is None)
    for b in BANKS:
        for fr in clear_unknown[b].values():
            for slot in fr.values():
                slot["share"] = slot["mass"] / slot["population"] if slot["population"] > 0 else None

    # ---- cash, face-down share, saves (A7 item 11)
    cash = _cash(units, D)
    face, saves = _face_saves(units, cells)

    # ---- K11 by voucher key (A7 item 5)
    vsec = _vouchers(r, units, strata, cellsum, vloss, conv, D, vouchers) if r == "K11" else None

    # ---- status and reason (plan 7, A7 items 1, 2, 5, 6, 10)
    W_ok = W
    if emax_all["upper"] < FLOOR and not checks:
        # Plan 7: "fails only when adequate coverage establishes" the ceiling (A7 item 10: strictly below the floor);
        # JC10: adequate means no item 2 check is open. JC6: a failed row gives only this reason.
        status, reason = "failed", FAILED
    elif usable and EL >= FLOOR and EL - W_ok >= FLOOR and a8 is None:
        status, reason = "passes", ""
    else:
        status = "unresolved"
        reason = _reason(r, emax_valid, cov_cells, checks, helping, available, usable, EL, EU, W, direction,
                         int((row.get("recurrence") or {}).get("certain") or 0), vsec, open_by, a8, a8_cells)

    return {"window": row["window"], "status": status, "reason": reason, "cells": cell_out,
            "E": E, "E_B": E_B, "emax_validated": float(emax_valid), "emax_all": emax_all,
            "W": {"bound": float(W), "scored": float(W_scored), "note": "; ".join(notes), "ledger": ledger},
            "harm": harm, "harm_cells": harm_cells, "net": net, "intervals": intervals, "direction": direction,
            "outside_reach_closes_gap": plaus, "direct_pilot_eligible": bool(direct), "exposure": exposure,
            "winner_coverage": winner_coverage, "coverage": coverage,
            "refused_recorded": rec, "refused_recorded_bank": rec_bank, "refused_recorded_mass": rec_mass,
            "refused_unknown_weight": float(unknown["A"]["mass"]), "refused_unknown": unknown,
            "refused_unknown_clear": clear_unknown, "cash": cash, "face_down": face, "saves": saves,
            "pilot_cost": _pilot(r, units, D, out, phase1),
            **({"vouchers": vsec} if vsec is not None else {})}


def _a9_failures(P: list, vloss: list, cellsum: dict, conv: dict, EA: dict, W: float, outside: float, signs) -> list:
    """A9 v3 item 1's three checks over the validated cells plus any subset of the pilot coverage cells P; returns a
    description of each failing check, empty when all hold. The sums of min(0, lower) and max(0, upper) contributions
    are the worst subsets, so no subset is enumerated. Every subset uses the same outside credit and the same W bound."""
    def contrib(b: str, t: str, k: int, c: str = "main") -> float:
        return SCALE * _conv(conv, t)[c] * cellsum[b][t][k] if cellsum[b][t][4] > 0 else 0.0

    def emax(t: str) -> float:                 # 100 x (weighted N / 3,000) x the main conversion
        return SCALE * _conv(conv, t)["main"] * cellsum["A"][t][4]
    out = []
    # Lower endpoint: bank A contributions; the credit is the published (zero-clamped) outside ceiling less E_max over
    # every pilot coverage cell, kept when negative (JC49).
    credit = outside - sum(emax(t) for t in P)
    lower = EA["lower"] + sum(min(0.0, contrib("A", t, 0)) for t in P) + credit
    if lower < FLOOR or lower - W < FLOOR:
        out.append(f"lower endpoint {_fmt(lower)}, {_fmt(lower - W)} less the W bound, floor {_fmt(FLOOR)}")
    upper = EA["upper"] + sum(max(0.0, contrib("A", t, 2)) for t in P)
    if not upper < FLOOR:
        out.append(f"upper endpoint {_fmt(upper)} not strictly below the floor")
    # Direction at every conversion at which E is reported (freeze clarification 1), both banks recomputed there from
    # the cells. Signs follow A7 item 4 as frozen (coordinator ruling 5, JC50): `signs` gives the allowed sign set with
    # zero; a range is fixed when the set has one sign, and two fixed equal signs match, so two ranges at exactly zero
    # match, and a bank at exactly zero never matches a positive bank.
    bad = []
    for c in CONVERSIONS:
        got = []
        for b in BANKS:
            lo = sum(contrib(b, t, 0, c) for t in vloss) + sum(min(0.0, contrib(b, t, 0, c)) for t in P)
            hi = sum(contrib(b, t, 2, c) for t in vloss) + sum(max(0.0, contrib(b, t, 2, c)) for t in P)
            got.append(signs({"lower": lo, "upper": hi}))
        if len(got[0]) != 1 or got[0] != got[1]:
            bad.append(c)
    if bad:
        out.append(f"direction not one matching fixed sign in both banks at the {', '.join(bad)} conversion")
    return out


def _open_str(cells, open_by: dict) -> str:
    """Each cell with the requirements that leave it open (Sol 2b r1 E2), e.g. "A8-Boss by pooled support"."""
    return ", ".join(f"{t} by {' and '.join(open_by[t])}" if open_by.get(t) else t
                     for t in sorted(cells, key=alloc.cell_order))


def _reason(r, emax_valid, cov_cells, checks, helping, available, usable, EL, EU, W, direction, recurrence,
            vsec, open_by, a8, a8_cells) -> str:
    """A7 item 1: each applicable reason once, "unvalidated horizon" first when it applies, then item 2's coverage
    reasons from the first open check, direction mismatch, the below-floor reason, winner risk and recurrence. A8
    item 1's failing check, when there is one, is the first open check and names its coverage-case cells."""
    parts: list[tuple[str, list]] = []
    if emax_valid < FLOOR:
        parts.append((UH, [f"coverage could change validation of {_cells_str(cov_cells)}"] if cov_cells else []))
    first = next((c for c in CHECKS if c in checks), None)
    if first is not None:
        m = _mass(checks[first])
        kinds = _kinds_in_order(m) or [IC]
        det = [f"{first} check open: reconstruction gap mass {_fmt(m['kinds'][RG])}, incomplete coverage mass "
               f"{_fmt(m['kinds'][IC])}"]
        if first == a8:
            det.append(f"coverage-case cells that can fail the {first} check: {_open_str(a8_cells, open_by)}")
        if first == "E floor" and helping:
            det.append(f"coverage-case cells that could close the E floor gap: {_open_str(helping, open_by)}")
        if first == "validation":
            det.append(f"coverage cases: {_open_str(cov_cells, open_by)}")
        if available and EL - W < FLOOR <= EU - W:
            det.append("winner-risk check open under coverage")
        parts.append((kinds[0], det))
        parts += [(k, []) for k in kinds[1:]]
    if direction == "mismatch":
        parts.append((MISMATCH, []))
    caveat = []
    if vsec is not None and vsec["cash_caveat"]:
        caveat = [f"cash caveat: Seed Money, Reroll Surplus, Clearance Sale or Overstock hold "
                  f"{_fmt(100 * vsec['cash_share'])}% of K11's in-horizon Phase 1 loss mass, unknown "
                  f"{_fmt(100 * vsec['unknown_share'])}%, and P32 does not value cash after the horizon"]
    if usable and EU < FLOOR:                  # Sol 2b r1 E5, call 11: the caveat rides on this reason only
        parts.append((K12_CASH if r == "K12" else BELOW, caveat))
    if usable and W > 0 and EU >= FLOOR and EU - W < FLOOR:
        parts.append((WR, []))
    if recurrence > 0:
        parts.append((REC, [f"certain recurrence {recurrence}"]))
    if not parts:
        parts.append((IC, ["no specific reason found: unresolved by default"]))
    primary = parts[0][0]
    rest = list(parts[0][1])
    for name, det in parts[1:]:
        rest += [name] + det
    for x in rest:
        assert "; " not in x and "(" not in x and ")" not in x, x
    return primary + (f" ({'; '.join(rest)})" if rest else "")


# ------------------------------------------------------------------------------------------------ readouts
def _cash(units: list, D: int) -> dict:
    """A7 item 11: bank A scored cash differences at the qualifying exit, design- and inclusion-weighted within each
    frame (each pair takes its unit's weight over D); the loss-frame mean is the headline."""
    out = {}
    tot_n = tot_d = 0.0
    tot_pairs = 0
    for fr in ("loss", "clear", "winner"):
        n = d = 0.0
        pairs = 0
        for x in units:
            if x.frame != fr:
                continue
            for v in x.cash["A"]:
                if v is not None:
                    n += x.w / D * v
                    d += x.w / D
                    pairs += 1
        out[fr] = {"mean": n / d if d > 0 else None, "pairs": pairs}
        tot_n += n
        tot_d += d
        tot_pairs += pairs
    out["target_unit_weighted"] = {"mean": tot_n / tot_d if tot_d > 0 else None, "pairs": tot_pairs}
    out["headline"] = out["loss"]
    return out


def _face_saves(units: list, cells: list) -> tuple[dict, dict]:
    """A7 item 11: the share of scored bank A pairs with a face-down decision anywhere in the simulated horizon (the
    denominator includes scored draws that end before the target), by target and arm; save counts per target from
    the per-cell save flag, by bank and arm."""
    face = {}
    saves = {}
    for t in cells:
        xs = [x for x in units if x.u.target == t]
        scored = [(x, i) for x in xs for i in range(len(x.ctl)) if x.delta["A"][i] is not None]
        face[t] = {a: {"pairs": len(scored),
                       "share": (sum(1 for x, i in scored if x.fd["A"][a][i]) / len(scored)) if scored else None}
                   for a in ARMS}
        saves[t] = {b: {a: sum(1 for x in xs for v in x.save[b][a] if v) for a in ARMS} for b in BANKS}
    face["label"] = ("share with a face-down decision anywhere in the simulated horizon; the denominator includes "
                     "scored draws that end before the target")
    return face, saves


def _vouchers(r, units, strata, cellsum, vloss, conv, D, vouchers) -> dict:
    """A7 item 5: K11 by voucher key. Masses use item 15's fixed-stratum normalization (JC4); contributions use the K11
    scored-only point's cell and stratum weights and scored denominators."""
    def blank() -> dict:
        return {"allocated_units": 0, "scored_units": 0, "allocated_mass": 0.0, "scored_mass": 0.0,
                "E_contribution": 0.0, "_cn": 0.0, "_cd": 0.0}
    keys: dict[str, dict] = {UNKNOWN: blank()}       # Sol 2b r1 E5: the unknown row is always present
    loss_units = [x for x in units if x.frame == "loss"]
    vmap = vouchers or {}
    sw = {}
    for x in loss_units:
        sw[x.skey] = sw.get(x.skey, 0.0) + sum(x.w / D for v in x.delta["A"] if v is not None)
    pt_den = {}
    for t in vloss:
        pt_den[t] = sum(strata[k].size for k in sw if k[2][1] == t and sw[k] > 0)
    for x in loss_units:
        key = vmap.get(x.work, UNKNOWN)
        key = key if isinstance(key, str) and key else UNKNOWN
        s = keys.setdefault(key, blank())
        s["allocated_units"] += 1
        s["allocated_mass"] += x.f * x.w
        scored = [v for v in x.delta["A"] if v is not None]
        if scored:
            s["scored_units"] += 1
            s["scored_mass"] += x.f * x.w / D * len(scored)
        t = x.u.target
        if t in vloss and sw.get(x.skey, 0) > 0 and pt_den.get(t, 0) > 0:
            st = strata[x.skey]
            s["E_contribution"] += (SCALE * _conv(conv, t)["main"] * cellsum["A"][t][4] * st.size / pt_den[t] *
                                    sum(x.w / D * v for v in scored) / sw[x.skey])
        for v in x.cash["A"]:
            if v is not None:
                s["_cn"] += x.w / D * v
                s["_cd"] += x.w / D
    total = sum(st.size for k, st in strata.items() if k[1] == "loss")
    zero = sum(st.size for k, st in strata.items() if k[1] == "loss" and st.n == 0)
    for s in keys.values():
        s["cash_diff"] = s["_cn"] / s["_cd"] if s["_cd"] > 0 else None
        del s["_cn"], s["_cd"]
    cash_mass = sum(s["allocated_mass"] for k, s in keys.items() if k in CASH_KEYS)
    unk = keys.get(UNKNOWN, {}).get("allocated_mass", 0.0) + zero
    return {"keys": dict(sorted(keys.items())), "cash_keys": list(CASH_KEYS),
            "cash_share": cash_mass / total if total > 0 else None,
            "unknown_share": unk / total if total > 0 else None,
            "cash_caveat": cash_mass > 0, "mechanism": CASH_MECHANISM,
            "note": "these readouts enter no gate"}


def _pilot(r, units, D, out, phase1) -> dict:
    """A7 item 11's continuation-only worker-seconds subtotal, or unavailable. The full pilot cost needs both arms of
    all 900 paired pilot games priced, which these inputs never supply."""
    timing, qual = out.get("timing"), (phase1.get("qualifying") or {}).get(r)
    formula = "mean successful run-mode active worker seconds per completed work unit / (2 x D) x Q, " \
              "Q = 900 x (summed design weight of certainly qualifying games) / 3000"
    base = {"full_cost": "unavailable: no input prices both arms of all 900 paired pilot games",
            "formula": formula, "note": "cost enters no gate"}
    if not isinstance(timing, dict) or not isinstance(timing.get("workers"), list) or qual is None:
        return {**base, "subtotal": None, "why": "no usable timing source or exposure denominator"}
    names = {x.work for x in units if x.state == "scored"}
    host = timing.get("host")
    secs = {}
    for w in timing["workers"]:
        # Sol 2b r1 E6, r1 fix ruling 7: only the bound host's rows are a timing source; a row without a host is not.
        if not isinstance(w, dict) or not isinstance(host, str) or w.get("host") != host:
            continue
        if w.get("mode") == "run" and w.get("status") == "ok" and w.get("unit") in names:
            s = w.get("active_seconds")
            # Sol 2b r2 E7: a boolean is not a measurement (bool is an int subclass).
            if isinstance(s, (int, float)) and not isinstance(s, bool):
                # Sol 2b r3: an integer too large for a float (10**400) is not a usable timing either.
                try:
                    s = float(s)
                except OverflowError:
                    continue
                if math.isfinite(s) and s > 0:
                    secs[w["unit"]] = s
    if not secs:
        return {**base, "subtotal": None, "why": "no successful run-mode timing for this rule"}
    mean = sum(secs[k] for k in sorted(secs)) / len(secs)
    Q = 900.0 * float(qual) / 3000.0
    return {**base, "subtotal": mean / (2 * D) * Q, "why": "",
            "inputs": {"host": timing.get("host"), "workers": timing.get("worker_count"), "units": len(secs),
                       "mean_active_seconds": mean, "D": D, "qualifying_weight": float(qual), "Q": Q}}
