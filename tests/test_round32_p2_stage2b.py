"""Round 32 Phase 2 build stage 2b: acceptance tests E1-E10 of `notes/decisions/rust_port/round32/p2_stage2b_brief.md`,
aligned to amendment A7 v3 (`round32/amendment_A7.md`), with A7's input checks (E11) and K11/K12 readings (E12).

These tests are the bar for `scripts/round32_p2_estimate.py` and `scripts/round32_p2_table.py`. They were written
before either module existed and shown red at the head before the build. A build child makes them pass without
editing an assertion. Each test calls `_need` first, so a missing module or name fails that test alone.

Frozen texts read, in precedence: amendments A6 v3, A5 v3, A4 v3 (items 3, 4, 5, 7, 10), A3 v3, A2 v4, A1 v2; amendment
A7 v3 (FROZEN 25 Nov 2026, below A3 and above plan v4: the stage 2b readings); plan v4 sections 6.4, 6.5, 7, 8;
`round32/phase2_roster.md`. A test that encodes a reading quotes the text it reads.

Data. Synthetic only: frames of `round32_p2_alloc.Unit`s built here, allocated by the frozen allocator
(`round32_p2_alloc.allocate`, imported, never edited), and dispatcher-shaped outputs built from them. No Phase 1
state, capture, fixture or result file is opened, and no arm, rebuild or dispatcher runs.

Interface bound here (the brief names `estimate(out, allocation, phase1)` and `table(estimate)`; the shapes below are
choices that change no score and bind the build):

S1 `round32_p2_estimate.estimate(out, allocation, phase1, vouchers=None) -> dict`, a pure function of its inputs. It
   opens no file under a capture, fixture, archive or Phase 1 result root.
   - `out`, the dispatcher's run output held in memory, with D supplied explicitly (A7 item 13: "The in-memory output
       carries D explicitly as `out["D"]`"):
       {"D":       the scheduled D (an int),
        "units":   [UNITS.json row: {"unit", "rule", "hash", "copy", "deal", "units": [A4 item 5 unit keys], "ok",
                    "reason", ...}; other keys ("public", "descriptor", "firing") may be present and are ignored],
        "results": {unit name: OUT/units/<unit>.json, {"unit", "token", "pairs": {"A": [PAIR] * D, "B": [PAIR] * D}}},
        "exit":    OUT/exit.json, {"mode", "status", "finished", "missing", "refused": {unit name: reason}}}
     PAIR and ARM are `round32_p2_arms.play_pair`'s (its module docstring). A work unit serves every unit key in its
     row; a key reads its own target cell in each arm's "results". A7 item 14: "The pure estimator requires a run-mode
     complete or capped marker and verifies both pair-list lengths against that D"; it rejects any input that fails
     an item 14 check with `ValueError`.
   - `allocation`, the `round32_p2_alloc.Allocation` the run was dispatched from (strata with N, n, p, size and the
     selected units; `weights`; `log`).
   - `phase1`, the frozen Phase 1 inputs:
       {"digest":     the Phase 1 result digest,
        "frames":     {rule: round32_p2_alloc.RuleFrames}, the frames the allocation was made from (frame membership
                      counts and every unallocated unit come from here),
        "conversion": {Phase 1 cell name "A<ante>_<Small|Big|Boss>": {"clears", "wins_after", "conversion"}}, as
                      `round32_rules.conversion_table` returns it ("conversion" is half the clear-to-win fraction,
                      1.0 at A8_Boss),
        "table":      the Phase 1 result's "table" ([{"rule", "coverage_ledger", "windows": [row]}], each row with at
                      least "window", "status", "reason", "roster", "emax_horizon", "emax_all" ({"lower", "upper"}),
                      "recurrence" ({"certain", "possible_upper_bound"}) and "winners" ({"certain": [[copy, deal]],
                      "possible": [[copy, deal]]})),
        "weights":    {"<copy>:<deal>": census design weight} for every game in a roster rule's winner ledger}
     Unit targets use A4 item 5's "A7-Small" form; Phase 1 cells use "A7_Small". The roster window is the row with
     "roster" true. Phase 1 rows are taken as given: `estimate` does not re-derive the Phase 1 gate or the roster
     (A7 item 13; some fixtures hold a roster row whose E_max is below the floor, to reach the "failed" status).
   - `vouchers`, optional (A7 item 5: "The loader supplies an optional fourth argument to `estimate`, `vouchers`,
     keyed by work-unit name"): {work unit name: K11 voucher key}, a key being an engine id from `round32_rules.L_V`
     or "unknown".
S2 The result is JSON-able (str keys) and holds at least:
     {"bootstrap": {"draws": 2000, "seed": 32},
      "rules": {rule: {
          "status": "passes" | "failed" | "unresolved",
          "reason": "" when passing; else A7 item 1's form: the primary reason (one of REASONS), then, when there are
                    other reasons or details, " (" + those parts joined by "; " + ")", each applicable reason once,
                    in item 1's order,
          "cells": {target: {
              "N": the rule's Phase 1 design-weighted loss count at the cell (the sum of its loss strata sizes),
              "change_A", "change_B": BOUNDED, plan 6.5's stratum estimator summed over the cell's loss strata and
                                      divided by N (the weighted mean signed paired change in reach-and-clear), with
                                      A7 item 15's normalized draw-weight denominator,
              "auc_rule", "auc_pooled": BOUNDED (6.4, A7 items 7 and 18), "validated": bool,
              "auc_rule_undefined", "auc_pooled_undefined": bootstrap replicates (of 2000) with no scored eligible
                                      pair, one count per AUC readout (A7 items 13 and 16)}},
          "E": {"main" | "undiscounted" | "heavier": BOUNDED plus "interval": [2.5th, 97.5th percentile] or None},
          "E_B": {"main": BOUNDED plus "interval"},
          "emax_validated": float, "emax_all": {"lower", "upper"},
          "W": {"bound": float, "scored": float, "note": str ("Ante 8 Boss not validated" in it when A4 item 4
                applies)},
          "harm": BOUNDED (A4 item 10, A7 item 7),
          "net": {"lower", "upper"} (A7 item 18's net harm readout: E - frozen W - harm),
          "direction": "match" | "mismatch" | "unresolved",
          "outside_reach_closes_gap": bool (A7 item 12's plausibility answer),
          "direct_pilot_eligible": bool (A7 items 12 and 13),
          "winner_coverage": {"charge": float, the item 17 smallest diagnostic charge in win-rate points,
                              "could_differ": bool, or None when E is unusable} (A7 item 17),
          "refused_recorded": {"total", "rr78", "first_action"} (draw counts over both banks, A6 item 6, A7 item 9),
          "refused_recorded_bank": {"A" | "B": {"total", "rr78", "first_action"}} (draw counts per bank),
          "refused_recorded_mass": {"A" | "B": {"loss" | "clear" | "winner": {"total", "rr78", "first_action"}}}
                                   (A7 item 9's target-unit mass),
          "refused_unknown_weight": float (bank A's mass, A7 item 9),
          "refused_unknown": {"A" | "B": {"mass", "share"}} (A7 item 9, per bank)},
          and for K11 "vouchers": {"keys": {voucher key: {"allocated_units", "scored_units", "allocated_mass",
                                   "scored_mass", "E_contribution", "cash_diff"}}, "cash_share", "unknown_share"}
                                   (A7 item 5)}}
   BOUNDED = {"estimate", "lower", "upper"}: floats, all three equal when no mass is missing; "estimate" is A7 item
   3's scored-only point (item 7's for an AUC); all three None when unavailable (A7 item 4: "With no validated cell, E
   is unavailable and its numeric fields are null"; A7 item 18 for an AUC). An unavailable interval is None. E is in
   win-rate points; "lower" and "upper" set every missing paired change to -1 and +1 (plan section 7).
S3 `round32_p2_table.table(estimate, tsv=None, md=None) -> (markdown, rows)`. `rows` is a list of dicts, one per
   (rule, window) for the late, mid and early windows of every class group in the Phase 1 table (A7 item 11:
   "Publish all class groups with their late, mid and early rows"), each holding every TABLE_COLUMNS key. With `tsv`
   and `md` given it writes the rows as a tab-separated file (header = the row keys, one line per row) and the
   markdown as given; with neither given it writes nothing (A7 item 13). Its CLI passes the `data/` and
   `round32/results/` paths. The markdown names every roster rule and, beside the table, states on one line the rules
   tested ("26" and "13 early rows"), the word "passing" followed by the number of late rows that pass, a
   "one-pilot" note, and "983000-985999" (plan 8). It has a K11 section by voucher key (A7 item 5).

S4 Readings the tests take, each from the text quoted at the test: an AUC control score is the share of a unit's
   bank A control draws that clear its target (6.4 "compare bank A control scores"; A7 item 7); the status reasons,
   their order and the coverage-reason mapping are A7 items 1 and 2; with no validated cell E is unavailable (None,
   A7 item 4) and the row still publishes the ceiling and W (plan 7).

Readings still left out (A7 does not fix them; listed in the test report): the answer when usable E straddles the
floor (A7 item 12 says to report that coverage leaves the pilot need unresolved but not the field value), the
"within-reach ceiling" for unavailable E, which deals a bootstrap union holds beyond a single cell (a cell's units or
the whole frames; loss units in unvalidated cells), item 9's ordinary-clear and reserved-winner paragraph and its
"unvalidated-cell loss mass", item 5's per-key mass unit when p < 1, whether E_B goes null with E (item 4), the form
of the coverage mass details, pilot cost (item 11), whether a failed roster row with certain recurrence lists
"recurrence" (items 1 and 6), and where item 14's refused-map check sits (taken here as the estimator's, which holds
both the rows and the marker).
"""
from __future__ import annotations

import copy
import importlib
import json
import os
import re
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import round32_p2_alloc as alloc  # noqa: E402  (frozen stage 2a allocator)

R32 = ROOT / "notes" / "decisions" / "rust_port" / "round32"
ROSTER = ("K1", "K2", "K4", "K5", "K7", "K9", "K11", "K12")
ROSTER_DIGEST = "6420081d775c2f56f7c48e5c6e9b20594e3a63b29984d75501527aedc974cef2"
FLOOR = 0.363029
D = 4
CELLS = ("Small", "Big", "Boss")
FLAG_KEYS = ("refused_recorded", "refused_rr78", "refused_first_action", "face_down", "bones_save")
OUTSIDE = "outside horizon"
COVERAGE_REASONS = ("incomplete coverage", "reconstruction gap")
REASONS = ("incomplete coverage", "reconstruction gap", "unvalidated horizon", "Phase 2 effect below the floor",
           "winner risk", "recurrence", "all-later E_max below the floor", "direction mismatch",
           "P32 cannot value cash after the qualifying visit")  # A7 item 13
IC, RG, UH, BELOW, WR = COVERAGE_REASONS + ("unvalidated horizon", "Phase 2 effect below the floor", "winner risk")
TABLE_COLUMNS = ("rule", "window", "status", "reason", "exposure_by_copy", "exposure_by_cell", "emax_validated",
                 "emax_all", "effect_by_cell", "E_main", "E_main_interval", "E_main_bounds", "E_undiscounted",
                 "E_undiscounted_interval", "E_undiscounted_bounds", "E_heavier", "E_heavier_interval",
                 "E_heavier_bounds", "W_bound", "W_scored", "W_note", "winners_at_risk", "harm", "cash_diff",
                 "refused_unknown_weight", "refused_recorded", "refused_rr78", "refused_first_action", "pilot_cost")
DENIED_ROOTS = (ROOT / "runs", ROOT / "archive", R32 / "results", R32 / "lists", Path.home() / "balatro_backup")

BEHAVIOUR = {
    "E1": "the stratum estimator with missing-data bounds (plan 6.5)",
    "E2": "E at three conversions on validated cells, over every later loss cell (plan 7)",
    "E3": "AUC and cell validation (plan 6.4)",
    "E4": "winners and the W bound (plan 6.5, A4 item 4)",
    "E5": "the direction check (plan 7, A4 item 10)",
    "E6": "the status and its reason (plan 7)",
    "E7": "the harm readout and the deal bootstrap (A4 item 10)",
    "E8": "refusals and unsupported pairs never become scores (plan 7, A6 item 6)",
    "E9": "the section 8 rule table",
    "E10": "purity: identical outputs, no capture, fixture or archive opens",
    "E11": "input checks: a run-mode complete or capped marker, the explicit D, the refused map (A7 item 14)",
    "E12": "K11 by voucher key and K12's cash reason (A7 item 5)",
}


# ------------------------------------------------------------------------------------------------ module access
def _need(prop: str, module: str, *names: str):
    try:
        m = importlib.import_module(module)
    except Exception as e:  # noqa: BLE001
        pytest.fail(f"{prop}: scripts/{module}.py cannot be imported ({type(e).__name__}: {e}); {BEHAVIOUR[prop]}",
                    pytrace=False)
    missing = [n for n in names if not hasattr(m, n)]
    if missing:
        pytest.fail(f"{prop}: {module} lacks {missing}; {BEHAVIOUR[prop]}", pytrace=False)
    return m


def _run(prop: str, world: "World") -> dict:
    est = _need(prop, "round32_p2_estimate", "estimate").estimate
    out, a, p1 = world.build()
    if world.vouchers is None:
        return est(out, a, p1)
    return est(out, a, p1, world.voucher_map(out))


def _table(prop: str, est: dict, **kw):
    return _need(prop, "round32_p2_table", "table").table(est, **kw)


def approx(x):
    return pytest.approx(x, abs=1e-9)


def _rule(est: dict, rule: str = "K1") -> dict:
    return est["rules"][rule]


def _cell(est: dict, target: str, rule: str = "K1") -> dict:
    return est["rules"][rule]["cells"][target]


def _point(b: dict, x: float) -> None:
    """Nothing missing: estimate, lower and upper all equal x."""
    assert (b["estimate"], b["lower"], b["upper"]) == (approx(x), approx(x), approx(x)), b


def _bounds(b: dict, lo: float, hi: float) -> None:
    assert (b["lower"], b["upper"]) == (approx(lo), approx(hi)), b


def _reason(r: dict) -> str:
    return r["reason"].split(" (")[0]


def _parts(r: dict) -> tuple[str, list]:
    """A7 item 1: "Start with the primary reason. If there are other reasons or details, put them in one pair of
    parentheses, separated by the literal separator `"; "`." Returns (primary, [parts])."""
    m = re.fullmatch(r"([^()]+?)(?: \((.*)\))?", r["reason"], re.S)
    assert m, f"item 1 format: {r['reason']!r}"
    return m.group(1), ([] if m.group(2) is None else m.group(2).split("; "))


def _reasons(r: dict) -> list:
    """The REASONS members of a reason in order, primary first (A7 item 1: "list each applicable reason once")."""
    primary, parts = _parts(r)
    assert primary in REASONS, r["reason"]
    got = [primary] + [x for x in parts if x in REASONS]
    assert len(got) == len(set(got)), f"item 1: each reason once: {r['reason']!r}"
    return got


# ------------------------------------------------------------------------------------------------ synthetic world
def p1_cell(target: str) -> str:
    return target.replace("-", "_")


def conversion_table() -> dict:
    """Phase 1 conversion rows. A7_Big: clear-to-win 0.2 (main 0.1); A8_Small: 0.5 (main 0.25); A8_Boss: 1; the rest
    0.1 (main 0.05)."""
    t = {}
    for i in range(24):
        name = f"A{i // 3 + 1}_{CELLS[i % 3]}"
        clears, wins = {"A7_Big": (1000, 200), "A8_Small": (500, 250), "A8_Boss": (105, 105)}.get(name, (100, 10))
        t[name] = {"clears": clears, "wins_after": wins,
                   "conversion": 1.0 if name == "A8_Boss" else 0.5 * wins / clears}
    return t


CONV = conversion_table()


def draws(c: int, t: int, n: int = D) -> list:
    """n paired draws: the control clears the target in the first c, the treatment in the first t."""
    return [(int(i < c), int(i < t)) for i in range(n)]


def _arm(results: dict, flags: dict | None = None) -> dict:
    f = dict.fromkeys(FLAG_KEYS, False)
    f.update(flags or {})
    f["refused_recorded"] = bool(f["refused_rr78"] or f["refused_first_action"])
    return {"start_hash": "start-0", "trace": [{"action": "NextRound", "fields": {}, "hash": "h-0"}],
            "results": copy.deepcopy(results), "exit_cash": 10, "flags": f, "hand_decisions": 2,
            "adapter_rr78": False}


def _outcome(x: int) -> dict:
    return {"outcome": "cleared" if x else "not_cleared", "reason": None, "save": False}


class World:
    """Frames, the frozen allocator's allocation, and a dispatcher-shaped `out` with per-key draws.

    A draw is (control cleared, treatment cleared), None (the pair is unsupported, "private history") or OUTSIDE (the
    cell is "outside horizon"; the pair stays ok). Keys in `refused` make their work unit refused with that reason;
    keys in `missing` leave it unfinished in a capped run. `flags` and `flags_B` set treatment flags per key and draw
    in bank A and bank B; `cash` sets a key's cash difference on its ok pairs; `recurrence` sets a rule's certain
    Phase 1 recurrence count; `vouchers` ({unit key: voucher key}) turns on `estimate`'s fourth argument."""

    def __init__(self):
        self.units: dict[str, dict[str, list]] = {}
        self.spec: dict[str, dict] = {}
        self.flags: dict[str, dict[int, dict]] = {}
        self.flags_B: dict[str, dict[int, dict]] = {}
        self.cash: dict[str, int] = {}
        self.recurrence: dict[str, int] = {}
        self.vouchers: dict[str, str] | None = None
        self.refused: dict[str, str] = {}
        self.missing: set[str] = set()
        self.possible: dict[str, list] = {}
        self.emax_all: dict[str, dict] = {}
        self.windows: dict[tuple[str, str], tuple[str, str]] = {}
        self.extra_rules: tuple[str, ...] = ()
        self.allocation = None

    def add(self, rule, label, copy_, deals, target, dw, A=None, B=None, winner=False) -> list:
        fr = self.units.setdefault(rule, {"loss": [], "clear": [], "winner": []})
        made = []
        for deal in deals:
            u = alloc.Unit(rule=rule, copy=copy_, deal=deal, target=target, label=label, design_weight=float(dw))
            fr["winner" if winner else label].append(u)
            if A is not None:
                self.set(u, A, B)
            made.append(u)
        return made

    def unit(self, rule, copy_, deal, target, label=None):
        found = [u for f in self.units[rule].values() for u in f
                 if (u.copy, u.deal, u.target) == (copy_, deal, target) and label in (None, u.label)]
        assert len(found) == 1, (rule, copy_, deal, target, found)
        return found[0]

    def set(self, u, A, B=None) -> None:
        self.spec[u.key] = {"A": list(A), "B": list(A if B is None else B)}

    def frames(self) -> dict:
        return {r: alloc.RuleFrames(loss=list(f["loss"]), clear=list(f["clear"]), winner=list(f["winner"]))
                for r, f in self.units.items()}

    def allocate(self, loss_cap: int = 600, clear_cap: int = 600):
        self.allocation = alloc.allocate(self.frames(), loss_cap, clear_cap)
        return self.allocation

    def selected(self, rule, frame, stratum=None) -> list:
        return sorted(self.allocation.strata[(rule, frame, stratum)].selected, key=lambda u: u.hash)

    def _pair(self, us, bank, i, token) -> dict:
        got = {u.target: self.spec[u.key][bank][i] for u in us}
        flags = {}
        for u in us:
            flags.update((self.flags if bank == "A" else self.flags_B).get(u.key, {}).get(i, {}))
        if any(v is None for v in got.values()):
            res = {c: {"outcome": "unsupported", "reason": "private history", "save": False} for c in got}
            return {"token": token, "status": "unsupported", "reason": "private history", "cash_diff": None,
                    "control": _arm(res), "treatment": _arm(res)}
        ctl, trt = {}, {}
        for c, v in got.items():
            if v == OUTSIDE:
                ctl[c] = trt[c] = {"outcome": "unsupported", "reason": OUTSIDE, "save": False}
            else:
                ctl[c], trt[c] = _outcome(v[0]), _outcome(v[1])
        return {"token": token, "status": "ok", "reason": None, "cash_diff": sum(self.cash.get(u.key, 0) for u in us),
                "control": _arm(ctl), "treatment": _arm(trt, flags)}

    def out(self) -> dict:
        groups: dict = {}
        for st in self.allocation.strata.values():
            for u in st.selected:
                groups.setdefault((u.rule, u.copy, u.deal), []).append(u)
        rows, results, missing, refused = [], {}, [], {}
        for (rule, c, d), us in sorted(groups.items(), key=lambda kv: (min(u.hash for u in kv[1]), kv[0])):
            h = min(u.hash for u in us)
            name, token = f"{rule}-{h[:16]}", f"u-{h[:24]}"
            keys = sorted(u.key for u in us)
            cells = sorted({u.target for u in us}, key=alloc.cell_order)
            why = next((self.refused[k] for k in keys if k in self.refused), None)
            rows.append({"unit": name, "rule": rule, "hash": h, "copy": c, "deal": d, "firing": None, "units": keys,
                         "ok": why is None, "reason": why, "public": {"probe": 0},
                         "descriptor": {"token": token, "rule": rule, "cells": cells}})
            if why is not None:
                refused[name] = why
            elif any(k in self.missing for k in keys):
                missing.append(name)
            else:
                results[name] = {"unit": name, "token": token,
                                 "pairs": {b: [self._pair(us, b, i, token) for i in range(D)] for b in "AB"}}
        ex = {"mode": "run", "status": "capped" if missing else "complete", "finished": sorted(results),
              "missing": missing, "refused": refused}
        return {"D": D, "units": rows, "results": results, "exit": ex}

    def voucher_map(self, out: dict) -> dict:
        """A7 item 5's `vouchers`: {work unit name: key}, "unknown" where no key of the unit has one."""
        got = {}
        for row in out["units"]:
            keys = {self.vouchers[k] for k in row["units"] if k in self.vouchers}
            got[row["unit"]] = keys.pop() if len(keys) == 1 else "unknown"
        return got

    def phase1(self) -> dict:
        frames = self.frames()
        table, weights = [], {}
        for rule in sorted(frames, key=alloc.rule_order):
            f = frames[rule]
            em = 100.0 / 3000 * sum(u.design_weight * CONV[p1_cell(u.target)]["conversion"] for u in f.loss)
            for u in f.winner:
                weights[f"{u.copy}:{u.deal}"] = u.design_weight
            for c, d, wt in self.possible.get(rule, []):
                weights[f"{c}:{d}"] = wt
            late = {"window": "late", "status": "phase1_pass", "reason": "", "roster": True, "gate": True,
                    "emax_horizon": {"lower": em, "upper": em}, "emax_all": self.emax_all.get(rule, {"lower": em,
                                                                                                    "upper": em}),
                    "w1": {"lower": 0.0, "upper": 0.0},
                    "recurrence": {"certain": self.recurrence.get(rule, 0),
                                   "possible_upper_bound": self.recurrence.get(rule, 0)},
                    "winners": {"certain": sorted([u.copy, u.deal] for u in f.winner),
                                "possible": [[c, d] for c, d, _ in self.possible.get(rule, [])]}}
            table.append({"rule": rule, "coverage_ledger": [], "windows": [late] + self._p1_rows(rule)})
        for rule in self.extra_rules:
            rows = [{"window": w, "status": "failed", "reason": "all-later E_max below the floor", "roster": None,
                     "emax_horizon": {"lower": 0.01, "upper": 0.01}, "emax_all": {"lower": 0.01, "upper": 0.01},
                     "recurrence": {"certain": 0, "possible_upper_bound": 0},
                     "winners": {"certain": [], "possible": []}} for w in ("mid", "late", "early")]
            table.append({"rule": rule, "coverage_ledger": [], "windows": rows})
        return {"digest": ROSTER_DIGEST, "frames": frames, "conversion": copy.deepcopy(CONV), "table": table,
                "weights": weights}

    def _p1_rows(self, rule) -> list:
        out = []
        for window, default in (("mid", ("unresolved", "winner risk (outside the horizon)")),
                                ("early", ("unresolved", "unvalidated horizon"))):
            status, reason = self.windows.get((rule, window), default)
            out.append({"window": window, "status": status, "reason": reason, "roster": False,
                        "emax_horizon": {"lower": 0.5, "upper": 0.5}, "emax_all": {"lower": 2.0, "upper": 2.0},
                        "recurrence": {"certain": 0, "possible_upper_bound": 0},
                        "winners": {"certain": [], "possible": []}})
        return out

    def build(self):
        if self.allocation is None:
            self.allocate()
        return self.out(), self.allocation, self.phase1()


def base_world() -> World:
    """K1, copy 1, D = 4, every unit selected (p = 1). Loss cells A7-Big (12 units, weight 2, change +0.5), A8-Small
    (16, weight 2, +0.25) and A8-Boss (10, weight 1, +1); 12 clears each at A7-Big and A8-Small and 10 winners at
    A8-Boss, all cleared by both arms in every draw. Every cell validates (AUC 1, at least 10 copy-deals per label).

    E main = 100/3000 x (24 x 0.5 x 0.1 + 32 x 0.25 x 0.25 + 10 x 1 x 1) = 13.2/30; undiscounted (2 x conversion
    below the A8 Boss) 16.4/30; heavier (conversion / 2) 11.6/30; E_max on validated cells 20.4/30; W = 0."""
    w = World()
    w.add("K1", "loss", 1, range(7101, 7113), "A7-Big", 2, draws(0, 2))
    w.add("K1", "clear", 1, range(7201, 7213), "A7-Big", 2, draws(4, 4))
    w.add("K1", "loss", 1, range(8101, 8117), "A8-Small", 2, draws(0, 1))
    w.add("K1", "clear", 1, range(8201, 8213), "A8-Small", 2, draws(4, 4))
    w.add("K1", "loss", 1, range(9101, 9111), "A8-Boss", 1, draws(0, 4))
    w.add("K1", "clear", 1, range(9201, 9211), "A8-Boss", 1, draws(4, 4), winner=True)
    return w


BW_E, BW_EU, BW_EH, BW_EMAX = 13.2 / 30, 16.4 / 30, 11.6 / 30, 20.4 / 30


def _loss(w: World, target: str, rule: str = "K1") -> list:
    return [u for u in w.units[rule]["loss"] if u.target == target]


def _clear(w: World, target: str, rule: str = "K1") -> list:
    return [u for u in w.units[rule]["clear"] + w.units[rule]["winner"] if u.target == target]


# ------------------------------------------------------------------------------------------------ E1 estimator
def test_E1_allocated_stratum_is_phase1_weight_times_mean_over_allocated_count():
    """Plan 6.5: "for each allocated stratum, the fixed Phase 1 stratum weight times the weighted sample mean of the
    paired draw changes, with the allocated sample as the denominator". Copy 1 at A7-Big: 6 units of weight 2
    (size 12), 3 allocated with changes 1, 0.5, 0; copy 2: 2 units (size 4), both allocated, -0.5 each. Cell sum
    12 x 0.5 + 4 x (-0.5) = 4 over N = 16: change 0.25 (a pooled unweighted mean of the 5 would give 0.1)."""
    w = World()
    w.add("K1", "loss", 1, range(101, 107), "A7-Big", 2)
    w.add("K1", "loss", 2, (201, 202), "A7-Big", 2)
    w.allocate(loss_cap=5)
    s1, s2 = w.selected("K1", "loss", (1, "A7-Big")), w.selected("K1", "loss", (2, "A7-Big"))
    assert (len(s1), len(s2)) == (3, 2), "fixture: the frozen allocator's cycling step"
    for u, t in zip(s1, (4, 2, 0)):
        w.set(u, draws(0, t))
    for u in s2:
        w.set(u, draws(2, 0))
    c = _cell(_run("E1", w), "A7-Big")
    assert c["N"] == approx(16)
    _point(c["change_A"], 0.25)


def test_E1_missing_pair_keeps_its_draw_weight_on_minus_one_to_one():
    """Plan 6.5: "each missing pair of draws kept at its prespecified draw weight. Each missing draw's change is
    bounded by [-1, +1]". Unit X: draws +1, 0, 0 and one unsupported pair: X in [0, 0.5]; unit Y: 0. Mean [0, 0.25]
    (dropping the missing draw would give X = 1/3).

    A7 item 3: "Label the descriptive point "scored-only". Within each stratum, use the design-weighted mean over
    scored draws." Seven scored draws of weight 0.5, one change of +1: point 1/7."""
    w = World()
    x, y = w.add("K1", "loss", 1, (101, 102), "A7-Big", 2)
    w.set(x, [(0, 1), (0, 0), (0, 0), None])
    w.set(y, draws(0, 0))
    c = _cell(_run("E1", w), "A7-Big")
    _bounds(c["change_A"], 0.0, 0.25)
    assert c["change_A"]["estimate"] == approx(1 / 7)


def test_E1_zero_allocation_stratum_carries_full_weight_on_minus_one_to_one():
    """Plan 6.5: "a stratum with zero allocation gets its full Phase 1 stratum weight on that interval". Copy 1: 3
    units (size 6), 1 allocated, change 0.5 -> 3; copy 2: 1 unit (size 2), none allocated -> [-2, +2]. Sum [1, 5]
    over N = 8.

    A7 item 3: "Combine strata within a cell at their fixed Phase 1 masses, renormalizing over the strata that have a
    scored mean." Only copy 1's stratum has one (0.5): the point is 0.5."""
    w = World()
    w.add("K1", "loss", 1, (101, 102, 103), "A7-Big", 2)
    w.add("K1", "loss", 2, (201,), "A7-Big", 2)
    w.allocate(loss_cap=1)
    s1 = w.selected("K1", "loss", (1, "A7-Big"))
    assert len(s1) == 1 and not w.selected("K1", "loss", (2, "A7-Big")), "fixture: one slot, largest stratum first"
    w.set(s1[0], draws(0, 2))
    c = _cell(_run("E1", w), "A7-Big")
    assert c["N"] == approx(8)
    _bounds(c["change_A"], 1 / 8, 5 / 8)
    assert c["change_A"]["estimate"] == approx(0.5)


def test_E1_capped_interruption_leaves_unfinished_unit_missing():
    """Plan 6.5: "A capped interruption keeps every allocated but unfinished unit as missing." Unit X change 0.5;
    unit Y unfinished in a capped run: mean [(0.5 - 1)/2, (0.5 + 1)/2]; A7 item 3's scored-only point 0.5."""
    w = World()
    x, y = w.add("K1", "loss", 1, (101, 102), "A7-Big", 2)
    w.set(x, draws(0, 2))
    w.missing.add(y.key)
    out, a, p1 = w.build()
    assert out["exit"]["status"] == "capped" and len(out["exit"]["missing"]) == 1
    est = _need("E1", "round32_p2_estimate", "estimate").estimate(out, a, p1)
    _bounds(_cell(est, "A7-Big")["change_A"], -0.25, 0.75)
    assert _cell(est, "A7-Big")["change_A"]["estimate"] == approx(0.5)


def test_E1_unequal_draw_weights_use_the_normalized_denominator():
    """A7 item 15: "Give each selected unit's bank draw a weight equal to its design weight divided by its inclusion
    probability and by D. Divide the weighted sum of paired changes by the sum of these weights over all allocated
    draws, including the missing ones. ... Multiply the result by the fixed Phase 1 stratum mass. Both missing-data
    bounds and both banks use the same denominator."

    One stratum, p = 1: unit a (weight 1) changes +1 in all 4 draws (draw weight 1/4); unit b (weight 3) changes 0 in
    3 draws and has one unsupported draw (draw weight 3/4). Denominator 4 x 1/4 + 4 x 3/4 = 4; numerator 1 + 3/4 x
    [-1, +1]; stratum mass 4 = N: change in [1/16, 7/16]. Scored-only point (item 3) 1 / (1 + 9/4) = 4/13. A count
    denominator would give [3/8, 5/8] and 4/7."""
    w = World()
    w.add("K1", "loss", 1, (101,), "A7-Big", 1, draws(0, 4))
    w.add("K1", "loss", 1, (102,), "A7-Big", 3, [(0, 0), (0, 0), (0, 0), None])
    c = _cell(_run("E1", w), "A7-Big")
    assert c["N"] == approx(4)
    for bank in ("change_A", "change_B"):
        _bounds(c[bank], 1 / 16, 7 / 16)
        assert c[bank]["estimate"] == approx(4 / 13)


# ------------------------------------------------------------------------------------------------ E2 E and conversions
def test_E2_E_uses_bank_A_at_three_conversions():
    """Plan 7: "E = the same sum with 1 replaced by Phase 2's weighted mean signed paired change in that cell's
    reach-and-clear probability (bank A, validated cells). Main estimate at the item 9 conversion (half the
    clear-to-win fraction); sensitivities undiscounted (the full fraction) and heavier (one quarter); the Ante 8 Boss
    is 1 in all three." Bank B raises every loss change to +1, which must move E_B only."""
    w = base_world()
    for u in w.units["K1"]["loss"]:
        w.set(u, w.spec[u.key]["A"], draws(0, 4))
    r = _rule(_run("E2", w))
    _point(r["E"]["main"], BW_E)
    _point(r["E"]["undiscounted"], BW_EU)
    _point(r["E"]["heavier"], BW_EH)
    _point(r["E_B"]["main"], BW_EMAX)
    assert r["emax_validated"] == approx(BW_EMAX)
    assert (r["emax_all"]["lower"], r["emax_all"]["upper"]) == (approx(BW_EMAX), approx(BW_EMAX))


def test_E2_sum_runs_over_unnamed_later_loss_cells():
    """Plan 7: "The sums run over every blind cell with losses (for example Ante 8 Big and Ante 8 Small), not only the
    named cells." Only A8-Small (not a named cell) carries a change: E = 32 x 0.25 x 0.25 / 30."""
    w = base_world()
    for u in _loss(w, "A7-Big") + _loss(w, "A8-Boss"):
        w.set(u, draws(0, 0))
    r = _rule(_run("E2", w))
    _point(r["E"]["main"], 2.0 / 30)
    _point(r["cells"]["A8-Small"]["change_A"], 0.25)


# ------------------------------------------------------------------------------------------------ E3 AUC
def test_E3_weighted_auc_gives_ties_half_credit():
    """Plan 6.4: "Compare weighted clear-loss pairs within a rule and give half credit to ties." Clears a (weight 1,
    score 1) and b (weight 2, score 0.5); losses x (weight 2, score 0.5) and y (weight 2, score 0). Pair weights
    2, 2, 4, 4; credit 1, 1, 0.5, 1: AUC 10/12."""
    w = World()
    w.add("K1", "clear", 1, (7201,), "A7-Big", 1, draws(4, 4))
    w.add("K1", "clear", 1, (7202,), "A7-Big", 2, draws(2, 2))
    w.add("K1", "loss", 1, (7101,), "A7-Big", 2, draws(2, 2))
    w.add("K1", "loss", 1, (7102,), "A7-Big", 2, draws(0, 0))
    c = _cell(_run("E3", w), "A7-Big")
    _point(c["auc_rule"], 10 / 12)
    _point(c["auc_pooled"], 10 / 12)


def test_E3_pooled_weights_divide_by_frozen_membership_count_including_zero_allocation_frames():
    """Plan 6.4: "count the scoring-roster frames that contain each (copy, deal, target, label) unit. Freeze that
    count for the pooled statistic, including membership in a frame with zero allocation. A unit's pooled population
    weight is its Phase 1 design weight divided by that count."

    A7-Big, all weight 2, p = 1. Clear a (copy 1, deal 101) sits in K1's, K9's and K12's clear frames (K12's stratum
    gets no allocation: its winner reserve takes its whole quota), so its count is 3; loss x (deal 201) is in K1 and
    K9 (count 2). K1: a 1, b 0.5 against x 0.5, y 0; K9: a 1, c 0 against x 0.5, z 0.25. Pooled weights a 2/3, x 1,
    the rest 2: K1 7/8, K9 2/8, pooled 9/16 (11/18 if K12's zero-allocation membership is dropped). Per-rule AUCs use
    the usual weights: K1 3.5/4, K9 2/4."""
    w = World()
    w.add("K1", "clear", 1, (101,), "A7-Big", 2, draws(4, 4))
    w.add("K1", "clear", 1, (102,), "A7-Big", 2, draws(2, 2))
    w.add("K1", "loss", 1, (201,), "A7-Big", 2, draws(2, 2))
    w.add("K1", "loss", 1, (202,), "A7-Big", 2, draws(0, 0))
    w.add("K9", "clear", 1, (101,), "A7-Big", 2, draws(4, 4))
    w.add("K9", "clear", 1, (103,), "A7-Big", 2, draws(0, 0))
    w.add("K9", "loss", 1, (201,), "A7-Big", 2, draws(2, 2))
    w.add("K9", "loss", 1, (203,), "A7-Big", 2, draws(1, 1))
    w.add("K12", "clear", 1, (101,), "A7-Big", 2, draws(4, 4))
    w.add("K12", "clear", 1, (9601, 9602, 9603), "A8-Boss", 1, draws(4, 4), winner=True)
    a = w.allocate(clear_cap=7)
    assert a.strata[("K12", "clear", (1, "A7-Big"))].n == 0, "fixture: K12's reserve takes its whole clear quota"
    assert a.strata[("K1", "clear", (1, "A7-Big"))].n == 2 and a.strata[("K9", "clear", (1, "A7-Big"))].n == 2
    est = _run("E3", w)
    for rule in ("K1", "K9"):
        _point(_cell(est, "A7-Big", rule)["auc_pooled"], 9 / 16)
    _point(_cell(est, "A7-Big", "K1")["auc_rule"], 0.875)
    _point(_cell(est, "A7-Big", "K9")["auc_rule"], 0.5)


def test_E3_missing_comparisons_bounded_zero_to_one():
    """Plan 6.4: "Bound missing comparisons with concordance in [0, 1] using the frozen frame weights." Clear a
    (score 1) and b (refused) against losses x, y (score 0), equal weights: 2 of 4 comparisons observed and
    concordant: AUC in [0.5, 1]."""
    w = World()
    w.add("K1", "clear", 1, (7201,), "A7-Big", 2, draws(4, 4))
    (b,) = w.add("K1", "clear", 1, (7202,), "A7-Big", 2)
    w.refused[b.key] = "reconstruction gap"
    w.add("K1", "loss", 1, (7101, 7102), "A7-Big", 2, draws(0, 0))
    c = _cell(_run("E3", w), "A7-Big")
    _bounds(c["auc_rule"], 0.5, 1.0)
    _bounds(c["auc_pooled"], 0.5, 1.0)


@pytest.mark.parametrize("n_clear, valid", [(10, True), (9, False)])
def test_E3_validation_needs_ten_distinct_scored_copy_deals_per_label(n_clear, valid):
    """Plan 6.4: "Require at least 10 distinct scored copy-deals per label among the contributing frames and a
    pooled within-rule AUC of at least 0.70." AUC 1 in both cases; only the clear count differs."""
    w = World()
    w.add("K1", "clear", 1, range(7201, 7201 + n_clear), "A7-Big", 2, draws(4, 4))
    w.add("K1", "loss", 1, range(7101, 7111), "A7-Big", 2, draws(0, 0))
    assert _cell(_run("E3", w), "A7-Big")["validated"] is valid


def test_E3_distinct_copy_deals_are_counted_once_across_frames():
    """Plan 6.4: "at least 10 distinct scored copy-deals per label among the contributing frames". K1 and K9 hold
    the same 6 clear copy-deals: 6 distinct (12 units), so neither rule validates, though the pooled AUC is 1."""
    w = World()
    for rule, loss_deals in (("K1", range(1101, 1113)), ("K9", range(2101, 2113))):
        w.add(rule, "clear", 1, range(1201, 1207), "A7-Big", 2, draws(4, 4))
        w.add(rule, "loss", 1, loss_deals, "A7-Big", 2, draws(0, 0))
    est = _run("E3", w)
    for rule in ("K1", "K9"):
        c = _cell(est, "A7-Big", rule)
        _point(c["auc_pooled"], 1.0)
        assert c["validated"] is False


def test_E3_own_auc_and_own_labels_rules():
    """Plan 6.4: "A rule may use the cell only if its scored frame contributed both labels. Where a rule has at least
    10 distinct scored copy-deals per label, require its own AUC to reach 0.70 as well."

    A7-Big, weights 2. K1: 10 clears (3 score 1, 7 score 0) against 10 losses at 0: own AUC 0.65. K9: 10 against 10,
    own AUC 1. K5: 2 clears at 0 against 2 losses at 1: own AUC 0, below the 10 needed for it to apply. K7: 3 losses,
    no clear. Pooled (660/816) passes. K1 fails its own AUC, K9 and K5 validate, K7 lacks a label."""
    w = World()
    clears_k1 = w.add("K1", "clear", 1, range(1201, 1211), "A7-Big", 2)
    for i, u in enumerate(clears_k1):
        w.set(u, draws(4, 4) if i < 3 else draws(0, 0))
    w.add("K1", "loss", 1, range(1101, 1111), "A7-Big", 2, draws(0, 0))
    w.add("K9", "clear", 1, range(2201, 2211), "A7-Big", 2, draws(4, 4))
    w.add("K9", "loss", 1, range(2101, 2111), "A7-Big", 2, draws(0, 0))
    w.add("K5", "clear", 1, (5201, 5202), "A7-Big", 2, draws(0, 0))
    w.add("K5", "loss", 1, (5101, 5102), "A7-Big", 2, draws(4, 4))
    w.add("K7", "loss", 1, (7101, 7102, 7103), "A7-Big", 2, draws(0, 0))
    est = _run("E3", w)
    _point(_cell(est, "A7-Big", "K1")["auc_pooled"], 660 / 816)
    _point(_cell(est, "A7-Big", "K1")["auc_rule"], 0.65)
    _point(_cell(est, "A7-Big", "K5")["auc_rule"], 0.0)
    got = {r: _cell(est, "A7-Big", r)["validated"] for r in ("K1", "K9", "K5", "K7")}
    assert got == {"K1": False, "K9": True, "K5": True, "K7": False}


@pytest.mark.parametrize("n_refused, valid, lower", [(6, False, 144 / 216), (2, True, 144 / 168)])
def test_E3_cell_whose_coverage_can_change_validation_is_unvalidated(n_refused, valid, lower):
    """Plan 6.4: "If coverage can change validation, mark the cell unvalidated for the affected rule." 12 clears at
    1 against 12 losses at 0, plus refused clears: their comparisons in [0, 1] put the AUC's lower bound at 144/216
    (below 0.70) with 6, 144/168 with 2.

    With 6 the rule has no validated cell. A7 item 1: "Put "unvalidated horizon" first when E_max on validated cells is
    below the floor. If coverage could change a cell's validation, name the cell in the detail. Then list the
    applicable coverage reasons in item 2's order"; item 2: ""Incomplete coverage" covers every other unknown cause,
    including unsupported". The loss changes are 0, so no positive E contribution opens the E floor explanation; the
    validation check is the open one."""
    w = World()
    w.add("K1", "clear", 1, range(7201, 7213), "A7-Big", 2, draws(4, 4))
    w.add("K1", "loss", 1, range(7101, 7113), "A7-Big", 2, draws(0, 0))
    for u in w.add("K1", "clear", 1, range(7301, 7301 + n_refused), "A7-Big", 2):
        w.refused[u.key] = "unsupported"
    est = _run("E3", w)
    c = _cell(est, "A7-Big")
    _bounds(c["auc_rule"], lower, 1.0)
    assert c["validated"] is valid
    if not valid:
        r = _rule(est)
        assert r["status"] == "unresolved" and _reasons(r) == [UH, IC]
        assert "A7-Big" in r["reason"], "item 1: name the cell in the detail"


def test_E3_unvalidated_cells_leave_E_and_E_max_and_give_unvalidated_horizon():
    """Plan 6.4: "Recompute within-reach E_max and E on each rule's validated cells. A rule that then falls below the
    floor is unresolved with reason "unvalidated horizon"." The base world with A7-Big's and A8-Small's clears scored
    like their losses (AUC 0.5): only A8-Boss validates, so E_max = E = 10/30, below the floor.

    A7 item 1: "Put "unvalidated horizon" first ... The below-floor effect reason applies when usable E's upper bound is
    below the floor." E is usable (bank B matches) and 10/30 < floor; W = 0, so no winner risk."""
    w = base_world()
    for u in _clear(w, "A7-Big") + _clear(w, "A8-Small"):
        w.set(u, draws(0, 0))
    est = _run("E3", w)
    r = _rule(est)
    assert [_cell(est, t)["validated"] for t in ("A7-Big", "A8-Small", "A8-Boss")] == [False, False, True]
    assert r["emax_validated"] == approx(10 / 30)
    _point(r["E"]["main"], 10 / 30)
    assert (r["status"], _reason(r)) == ("unresolved", "unvalidated horizon")
    assert _reasons(r) == [UH, BELOW]


def test_E3_partly_scored_units_bound_scores_over_D():
    """A7 item 7: "A unit's control score is the share of its bank A control draws that clear the target, over the D
    allocated draws. With k clears among s scored draws, the score lies in [k / D, (k + D - s) / D], and the reported
    point is k / s. Each comparison's concordance is bounded by evaluating it at the score ends that minimize and
    maximize it, with half credit for equality."

    Clear a: 2 clears of 2 scored draws (2 unsupported): score [0.5, 1], point 1. Loss x: 1 clear of 3 scored: [0.25,
    0.5], point 1/3. Loss y: 0. Equal pair weights. (a, x): minimum at a = x = 0.5, a tie (0.5), maximum 1; (a, y): 1.
    AUC in [0.75, 1], point 1. Point scores alone would give [1, 1]; treating partly scored units as missing [0, 1]."""
    w = World()
    w.add("K1", "clear", 1, (7201,), "A7-Big", 2, [(1, 1), (1, 1), None, None])
    w.add("K1", "loss", 1, (7101,), "A7-Big", 2, [(1, 1), (0, 0), (0, 0), None])
    w.add("K1", "loss", 1, (7102,), "A7-Big", 2, draws(0, 0))
    c = _cell(_run("E3", w), "A7-Big")
    for k in ("auc_rule", "auc_pooled"):
        _bounds(c[k], 0.75, 1.0)
        assert c[k]["estimate"] == approx(1.0)


@pytest.mark.parametrize("refused_clear, valid", [(True, False), (False, True)])
def test_E3_possible_support_activates_the_own_auc(refused_clear, valid):
    """A7 item 7: "A unit counts toward the 10 distinct scored copy-deals when at least one of its bank A draws is
    scored. Validation needs observed pooled support and both observed labels in the rule's own frame. When completing
    missing allocated units could bring a rule to the 10-per-label support that activates its own AUC test, the own
    AUC's lower bound must also reach 0.70 before the cell validates."

    A7-Big, weight 2, distinct deals. K1: 9 scored clears (1 scores 1, 8 score 0) against 10 losses at 0, and in the
    first case one refused clear (a 10th possible clear). K1's own AUC: 10 + 8 x 10 x 0.5 = 50 of 90 scored pairs
    (point 5/9); with the refused clear its bounds are [50, 60] / 100 = [0.5, 0.6], below 0.70. K9: 20 clears at 1
    against 20 losses at 0. Pooled lower bound (50 + 400) / 500 = 0.9 and support 29 clears, 30 losses: the pooled
    test passes either way. Without the refused clear K1 has 9 possible clears, its own AUC does not apply, and the
    cell validates (as K5 does in the test above)."""
    w = World()
    w.add("K1", "clear", 1, (1201,), "A7-Big", 2, draws(4, 4))
    w.add("K1", "clear", 1, range(1202, 1210), "A7-Big", 2, draws(0, 0))
    w.add("K1", "loss", 1, range(1101, 1111), "A7-Big", 2, draws(0, 0))
    if refused_clear:
        (u,) = w.add("K1", "clear", 1, (1210,), "A7-Big", 2)
        w.refused[u.key] = "reconstruction gap"
    w.add("K9", "clear", 1, range(2201, 2221), "A7-Big", 2, draws(4, 4))
    w.add("K9", "loss", 1, range(2101, 2121), "A7-Big", 2, draws(0, 0))
    est = _run("E3", w)
    k1 = _cell(est, "A7-Big", "K1")
    assert k1["auc_rule"]["estimate"] == approx(5 / 9)
    if refused_clear:
        _bounds(k1["auc_rule"], 0.5, 0.6)
    assert k1["validated"] is valid
    assert _cell(est, "A7-Big", "K9")["validated"] is True


def test_E3_auc_with_no_scored_comparison():
    """A7 item 18: "AUC with no scored comparison. The point is null. Keep [0, 1] bounds when the prespecified missing
    comparisons have positive weight. If the full denominator is zero, the bounds are unavailable and the cell cannot
    validate through that frame alone."

    A7-Big. K1: both clears refused, two losses scored: point None, bounds [0, 1], not validated. K7: three losses
    and no clear unit: no comparison at all, so its own AUC is unavailable (all three None). The pooled cell AUC (K1's
    missing comparisons only) is None with bounds [0, 1]."""
    w = World()
    for u in w.add("K1", "clear", 1, (7201, 7202), "A7-Big", 2):
        w.refused[u.key] = "reconstruction gap"
    w.add("K1", "loss", 1, (7101, 7102), "A7-Big", 2, draws(0, 0))
    w.add("K7", "loss", 1, (7301, 7302, 7303), "A7-Big", 2, draws(0, 0))
    est = _run("E3", w)
    k1, k7 = _cell(est, "A7-Big", "K1"), _cell(est, "A7-Big", "K7")
    assert k1["auc_rule"]["estimate"] is None
    _bounds(k1["auc_rule"], 0.0, 1.0)
    assert k1["validated"] is False
    assert (k7["auc_rule"]["estimate"], k7["auc_rule"]["lower"], k7["auc_rule"]["upper"]) == (None, None, None)
    assert k7["validated"] is False
    for c in (k1, k7):
        assert c["auc_pooled"]["estimate"] is None
        _bounds(c["auc_pooled"], 0.0, 1.0)


# ------------------------------------------------------------------------------------------------ E4 winners
def _winner_world(n_a8_losses: int) -> World:
    """K1 with 13 winners at A8-Boss, 11 sampled (p = 11/13), and one possible winner. In hash order the sampled
    winners have bank A changes -0.5, -0.25, +0.25, then one refused, then 0; bank B shows no harm. A8-Boss losses
    score 0."""
    w = World()
    w.add("K1", "loss", 1, range(9101, 9101 + n_a8_losses), "A8-Boss", 1, draws(0, 0))
    w.add("K1", "clear", 1, range(9201, 9214), "A8-Boss", 1, winner=True)
    w.possible["K1"] = [(1, 9301, 1.0)]
    w.allocate(clear_cap=11)
    sel = w.selected("K1", "winner")
    assert len(sel) == 11, "fixture: the reserve takes the clear quota"
    for u in sel:
        w.set(u, draws(4, 4))
    w.set(sel[0], draws(4, 2), draws(4, 4))
    w.set(sel[1], draws(4, 3), draws(4, 4))
    w.set(sel[2], draws(3, 4))
    w.refused[sel[3].key] = "reconstruction gap"
    return w


def test_E4_W_bound_charges_unusable_winners_fully_and_scored_W_is_separate():
    """Plan 6.5: "every triggered winner is in the winner ledger and is charged once, at the Ante 8 Boss, with its
    census weight. A winner without a usable Ante 8 Boss estimate (out of horizon, unsampled, missing or refused),
    and every possibly triggered winner, counts as fully at risk under the bound. Inverse-probability weights are
    used only for the separate scored-winner estimate". A8-Boss validates (10 losses, 10 scored winners).
    Bound: (0.5 + 0.25 + refused 1 + unsampled 2 + possible 1) / 30. Scored: 13/11 x 0.75 / 30."""
    r = _rule(_run("E4", _winner_world(10)))
    assert r["W"]["bound"] == approx(4.75 / 30)
    assert r["W"]["scored"] == approx(13 / 11 * 0.75 / 30)
    assert "Ante 8 Boss not validated" not in r["W"]["note"]


def test_E4_unvalidated_ante8_boss_counts_every_winner_and_says_so():
    """A4 item 4: "Otherwise every triggered winner of that rule counts as a full loss in W, and the row says "Ante 8
    Boss not validated" beside W. The scored-winner W is still reported as a readout." Only 5 A8-Boss losses: the
    cell cannot validate. Bound (13 certain + 1 possible) / 30."""
    est = _run("E4", _winner_world(5))
    r = _rule(est)
    assert _cell(est, "A8-Boss")["validated"] is False
    assert r["W"]["bound"] == approx(14 / 30)
    assert r["W"]["scored"] == approx(13 / 11 * 0.75 / 30)
    assert "Ante 8 Boss not validated" in r["W"]["note"]
    _, rows = _table("E4", est)
    (late,) = [x for x in rows if (x["rule"], x["window"]) == ("K1", "late")]
    assert "Ante 8 Boss not validated" in str(late["W_note"])


def test_E4_partly_scored_winner_is_charged_in_full():
    """A7 item 7: "A certain winner has a usable estimate only when every allocated bank A pair at its Ante 8 Boss is
    scored and that cell validates (A4 item 4). Otherwise the winner is charged at its full census weight." and "For
    each scored-only W or harm contribution, take the positive part of minus the unit's scored-only paired mean."

    The winner world with the fifth sampled winner (change 0) missing one of its four bank A pairs. A8-Boss still
    validates (10 winners with a scored draw; AUC lower bound 100/110). Bound: (0.5 + 0.25 + refused 1 + partly scored 1
    + unsampled 2 + possible 1) / 30 = 5.75/30. Its scored-only mean is 0, so the scored W stays 13/11 x 0.75 / 30."""
    w = _winner_world(10)
    w.set(w.selected("K1", "winner")[4], [None, (1, 1), (1, 1), (1, 1)])
    est = _run("E4", w)
    r = _rule(est)
    assert _cell(est, "A8-Boss")["validated"] is True
    assert r["W"]["bound"] == approx(5.75 / 30)
    assert r["W"]["scored"] == approx(13 / 11 * 0.75 / 30)


def test_E4_winner_coverage_readout_is_separate_from_the_gate():
    """A7 item 17: "The frozen full-loss W bound decides the winner-risk gate. For the separate coverage readout, hold
    the validated cells fixed. Charge every possible winner ... at full census weight in both ends of this readout. For
    a certain in-horizon winner at a validated Ante 8 Boss, leave its known bank A changes fixed. Bound missing changes
    over the allocated denominator on [-1, +1]. An unsampled winner's paired mean ranges over [-1, +1]. Take the
    positive part of minus the upper mean to obtain the smallest possible harm. Count each winner once at its census
    weight. ... Compare E minus this smaller diagnostic charge with E minus the frozen W charge over the same allowed E
    range. Report whether the result of the floor check could differ for some fixed E in that range."

    The winner world with 14 A8-Boss losses that each change by +1: E = 14/30, fixed. Frozen W 4.75/30 (as above): E - W
    = 9.25/30 < floor, so the rule is unresolved with "winner risk" (item 1: E usable, W positive, E's upper bound at
    least the floor). Diagnostic charge: winners at -0.5 and -0.25 keep 0.5 and 0.25; the +0.25 winner 0; the refused
    and the two unsampled winners have upper mean +1, so 0; the possible winner 1: 1.75/30. E - 1.75/30 = 12.25/30 >=
    floor: the check could differ. The status does not change."""
    w = _winner_world(14)
    for u in w.units["K1"]["loss"]:
        w.set(u, draws(0, 4))
    r = _rule(_run("E4", w))
    _point(r["E"]["main"], 14 / 30)
    assert r["W"]["bound"] == approx(4.75 / 30)
    assert r["winner_coverage"]["charge"] == approx(1.75 / 30)
    assert r["winner_coverage"]["could_differ"] is True
    assert r["status"] == "unresolved" and _reasons(r) == [WR]


# ------------------------------------------------------------------------------------------------ E5 direction
@pytest.mark.parametrize("case, b_draws, want", [
    ("same sign", None, "match"),
    ("exactly zero", draws(0, 0), "mismatch"),
    ("opposite sign", draws(4, 0), "mismatch"),
    ("coverage can flip", [None, None, (0, 1), (0, 0)], "unresolved"),
])
def test_E5_direction(case, b_draws, want):
    """Plan 7 and A4 item 10: "A bank B E of exactly zero does not match a passing bank A sign. Apply section 6.5's
    direction bounds when coverage can change the sign." Bank A is the base world (E = 13.2/30); bank B's loss draws
    vary. With two of four bank B pairs unsupported, each loss change lies in [-0.25, 0.75], so E_B's sign is open.

    A7 item 4: "Bank B at exactly zero cannot match a positive bank A sign. A mismatch makes E unusable, with reason
    "direction mismatch". An unresolved direction makes E unusable for a status or pilot decision, with the applicable
    coverage reason." Item 2: the first open check is direction (bank A is fully scored, so the E floor and E - W checks
    are closed); its unknown mass is bank B's unsupported ("private history") pairs, so "incomplete coverage"."""
    w = base_world()
    if b_draws is not None:
        for u in w.units["K1"]["loss"]:
            w.set(u, w.spec[u.key]["A"], b_draws)
    r = _rule(_run("E5", w))
    assert r["direction"] == want, case
    if want == "match":
        assert r["status"] == "passes"
    else:
        assert r["status"] != "passes"
    if want == "mismatch":
        assert r["status"] == "unresolved" and _reasons(r) == ["direction mismatch"]
    if want == "unresolved":
        assert r["E_B"]["main"]["lower"] < 0 < r["E_B"]["main"]["upper"]
        assert r["status"] == "unresolved" and _reason(r) in COVERAGE_REASONS
        assert _reasons(r) == [IC]


# ------------------------------------------------------------------------------------------------ E6 status
def test_E6_passes_when_every_gate_holds_at_every_bound():
    """Plan 7: "A class passes when both gates and the winner-risk check pass." Base world: E = 13.2/30 >= floor,
    W = 0, bank B matches, nothing missing."""
    r = _rule(_run("E6", base_world()))
    assert (r["status"], r["reason"]) == ("passes", "")
    assert r["direction"] == "match"
    assert (r["W"]["bound"], r["W"]["scored"]) == (approx(0.0), approx(0.0))


def test_E6_effect_below_floor():
    """Plan 7 status list: "Phase 2 effect below the floor". Validated E_max 20.4/30 clears the floor, E = 10 x 0.25 /
    30 does not; no missing mass, W = 0, direction matches. Outside validated reach nothing is left (E_max all-later
    equals E_max validated), so that exposure cannot close the gap.

    A7 item 1 settles the reason: "The below-floor effect reason applies when usable E's upper bound is below the floor.
    "Winner risk" applies when E is usable, W is positive, E's upper bound reaches the floor, and ..." (W = 0 and E is
    below the floor: no winner risk). Item 12: "A zero outside ceiling cannot close a gap"; "Direct eligibility on
    horizon grounds needs usable E, a yes plausibility answer, and ..."."""
    w = base_world()
    for u in _loss(w, "A7-Big") + _loss(w, "A8-Small"):
        w.set(u, draws(0, 0))
    for u in _loss(w, "A8-Boss"):
        w.set(u, draws(0, 1))
    r = _rule(_run("E6", w))
    _point(r["E"]["main"], 2.5 / 30)
    assert r["status"] == "unresolved"
    assert _reasons(r) == [BELOW]
    assert r["outside_reach_closes_gap"] is False
    assert r["direct_pilot_eligible"] is False


def test_E6_winner_risk():
    """Plan 7: "The check fails when E - W < 0.363." Six of the ten winners lose half their Ante 8 Boss clears:
    W = 6 x 0.5 / 30 = 0.1; E - W = 0.34."""
    w = base_world()
    for u in _clear(w, "A8-Boss")[:6]:
        w.set(u, draws(4, 2))
    r = _rule(_run("E6", w))
    assert r["W"]["bound"] == approx(0.1)
    assert r["W"]["scored"] == approx(0.1)
    assert (r["status"], _reason(r)) == ("unresolved", "winner risk")
    assert _reasons(r) == [WR]


@pytest.mark.parametrize("n_missing, n_gap, want", [
    (4, 0, [IC]),
    (0, 4, [RG]),
    (3, 1, [IC, RG]),
    (2, 2, [RG, IC]),
], ids=["missing", "refused", "joint, more unfinished", "joint, tie"])
def test_E6_unknown_mass_that_can_change_the_floor(n_missing, n_gap, want):
    """Plan 7: "A rule stays unresolved ("incomplete coverage" or "reconstruction gap") when that unknown mass can
    change a gate." Four of A8-Small's 16 losses (weight 2 each) are unfinished in a capped run or refused with
    "reconstruction gap": A8-Small's sum lies in [6 - 8, 6 + 8], so E lies in [10.7/30, 14.7/30] around the floor.
    A8-Small still validates (12 scored losses; AUC lower bound 144/192). A7 item 3's scored-only point is 13.2/30.

    A7 item 2: "take the first open check in this order: the E floor, ..."; ""Reconstruction gap" covers units refused
    with exactly that normalized reason. "Incomplete coverage" covers every other unknown cause, including ...
    unfinished"; "When both kinds appear in the first open check, list the larger mass in census-weight units first.
    A tie goes to "reconstruction gap"."; "When a check is open only because the causes act together, report both."
    Each unit moves E's lower bound by 0.625/30: three units alone leave it at 11.325/30 >= floor, so in the two mixed
    cases the E floor check is open only because the causes act together. Masses: 3 x 2 = 6 against 2, and 4 against 4.
    E - W, direction (bank B has the same bounds, positive) and validation add no other reason."""
    w = base_world()
    for i, u in enumerate(_loss(w, "A8-Small")[:4]):
        if i < n_missing:
            w.missing.add(u.key)
        else:
            w.refused[u.key] = "reconstruction gap"
    assert n_missing + n_gap == 4
    est = _run("E6", w)
    r = _rule(est)
    assert _cell(est, "A8-Small")["validated"] is True
    _bounds(r["E"]["main"], 10.7 / 30, 14.7 / 30)
    assert r["E"]["main"]["estimate"] == approx(BW_E)
    assert r["status"] == "unresolved"
    assert _reason(r) in COVERAGE_REASONS
    assert _reasons(r) == want
    assert r["direct_pilot_eligible"] is False
    assert r["outside_reach_closes_gap"] is not True, "item 12: a yes needs E's upper bound below the floor"


def test_E6_winner_risk_open_under_coverage_gives_the_coverage_reason():
    """A7 item 1: "When E's upper bound minus W reaches the floor but its lower bound minus W does not, give the
    applicable coverage reason with detail "winner-risk check open under coverage"."

    Base world, six winners lose half their clears (W = 3/30), and three A8-Small losses unfinished: E in [11.325/30,
    14.325/30], whose lower bound clears the floor (E floor check closed). E - W lies in [8.325/30, 11.325/30] around
    the floor: the first open check is E - W, its unknown mass is unfinished ("incomplete coverage"). "Winner risk"
    needs E's upper bound minus W below the floor, which it is not."""
    w = base_world()
    for u in _clear(w, "A8-Boss")[:6]:
        w.set(u, draws(4, 2))
    for u in _loss(w, "A8-Small")[:3]:
        w.missing.add(u.key)
    r = _rule(_run("E6", w))
    _bounds(r["E"]["main"], 11.325 / 30, 14.325 / 30)
    assert r["W"]["bound"] == approx(0.1)
    assert r["status"] == "unresolved" and _reasons(r) == [IC]
    assert "winner-risk check open under coverage" in _parts(r)[1]


def test_E6_joint_coverage_case_cells_explain_the_E_floor():
    """A7 item 2 (Sol r3 text): "For the E floor explanation, test the positive upper E contributions of coverage-case
    cells jointly. If the current E upper bound is below the floor and adding these contributions can reach it, include
    the unknown AUC mass of the cells that can contribute to closing the gap, including cells needed together. Name
    those cells. Combine their causes with the applicable bank A loss causes using the same weighting and tie rule."
    And "take the first open check in this order: the E floor, E minus the frozen W bound, direction, then validation".

    K1, weights 2 (A8-Boss 1), every clear scores 1 and every loss control 0:
    - A7-Big: 12 losses at +1, 12 clears, 6 clears refused "reconstruction gap" (mass 12). AUC lower bound 144/216.
    - A8-Small: 16 losses at +0.25, 12 clears, 7 clears refused "unsupported" (mass 14). AUC lower bound 12/19.
    - A8-Big: 10 losses at 0, 12 clears, 10 clears refused "reconstruction gap" (mass 20). AUC lower bound 12/22.
    - A8-Boss: 10 losses at +0.75 and 10 winners: validated, E = 7.5/30 (fixed), E_max validated 10/30.
    The three refused-clear cells are coverage cases (all clears scoring 1 would validate them). Their upper E
    contributions: A7-Big 2.4/30, A8-Small 2/30, A8-Big 0. Neither positive one alone lifts 7.5/30 to the floor (9.9/30,
    9.5/30); together they do (11.9/30). The E floor explanation therefore holds A7-Big's and A8-Small's masses: 14
    "incomplete coverage" against 12 "reconstruction gap". (Taking every unvalidated cell, or the validation check
    alone, gives 32 against 14, the other order.)
    Reasons, item 1's order: "unvalidated horizon", the coverage reasons, then "Phase 2 effect below the floor" (usable
    E below the floor)."""
    w = World()
    w.add("K1", "loss", 1, range(7101, 7113), "A7-Big", 2, draws(0, 4))
    w.add("K1", "clear", 1, range(7201, 7213), "A7-Big", 2, draws(4, 4))
    for u in w.add("K1", "clear", 1, range(7301, 7307), "A7-Big", 2):
        w.refused[u.key] = "reconstruction gap"
    w.add("K1", "loss", 1, range(8101, 8117), "A8-Small", 2, draws(0, 1))
    w.add("K1", "clear", 1, range(8201, 8213), "A8-Small", 2, draws(4, 4))
    for u in w.add("K1", "clear", 1, range(8301, 8308), "A8-Small", 2):
        w.refused[u.key] = "unsupported"
    w.add("K1", "loss", 1, range(8601, 8611), "A8-Big", 2, draws(0, 0))
    w.add("K1", "clear", 1, range(8701, 8713), "A8-Big", 2, draws(4, 4))
    for u in w.add("K1", "clear", 1, range(8801, 8811), "A8-Big", 2):
        w.refused[u.key] = "reconstruction gap"
    w.add("K1", "loss", 1, range(9101, 9111), "A8-Boss", 1, draws(0, 3))
    w.add("K1", "clear", 1, range(9201, 9211), "A8-Boss", 1, draws(4, 4), winner=True)
    est = _run("E6", w)
    r = _rule(est)
    assert [_cell(est, t)["validated"] for t in ("A7-Big", "A8-Small", "A8-Big", "A8-Boss")] == [False] * 3 + [True]
    assert r["emax_validated"] == approx(10 / 30)
    _point(r["E"]["main"], 7.5 / 30)
    assert r["status"] == "unresolved"
    assert _reasons(r) == [UH, IC, RG, BELOW]
    assert "A7-Big" in r["reason"] and "A8-Small" in r["reason"], "item 2: name those cells"


def test_E6_fails_only_when_all_later_E_max_is_below_floor():
    """Plan 7: "A class fails only when adequate coverage establishes that its all-later-loss E_max is below the
    floor." K1 with only its A8-Boss cell: E_max all-later = 10/30 at both Phase 1 bounds. A7 item 1: "A failed roster
    row says "all-later E_max below the floor"." (The fixture records no recurrence.)"""
    w = base_world()
    for t in ("A7-Big", "A8-Small"):
        for f in ("loss", "clear"):
            w.units["K1"][f] = [u for u in w.units["K1"][f] if u.target != t]
    r = _rule(_run("E6", w))
    assert r["status"] == "failed"
    assert r["reason"] == "all-later E_max below the floor"


@pytest.mark.parametrize("upper, want", [(FLOOR, "unresolved"), (FLOOR - 1e-6, "failed")])
def test_E6_ceiling_failure_needs_strict_inequality_at_the_floor(upper, want):
    """A7 item 10: "Use `round32_rules.FLOOR` of 0.363029. ... A roster row can fail only when its frozen all-later
    E_max upper bound is strictly below that floor. At equality the ceiling does not establish a failure." The rule of
    the test above with Phase 1's all-later E_max set to the floor, then just below it."""
    w = base_world()
    for t in ("A7-Big", "A8-Small"):
        for f in ("loss", "clear"):
            w.units["K1"][f] = [u for u in w.units["K1"][f] if u.target != t]
    w.emax_all["K1"] = {"lower": upper, "upper": upper}
    r = _rule(_run("E6", w))
    assert r["status"] == want
    if want == "failed":
        assert r["reason"] == "all-later E_max below the floor"
    else:
        assert _reason(r) != "all-later E_max below the floor"


def test_E6_no_failure_while_coverage_could_lift_E_max():
    """Plan 7 ("adequate coverage establishes"): the same rule with Phase 1's all-later E_max in [10/30, 0.40] is not
    failed."""
    w = base_world()
    for t in ("A7-Big", "A8-Small"):
        for f in ("loss", "clear"):
            w.units["K1"][f] = [u for u in w.units["K1"][f] if u.target != t]
    w.emax_all["K1"] = {"lower": 10 / 30, "upper": 0.40}
    r = _rule(_run("E6", w))
    assert r["status"] == "unresolved"
    assert _reasons(r) == [UH, BELOW], "A7 item 1: E_max validated 10/30 and usable E 10/30, both below the floor"


def test_E6_unvalidated_horizon_with_outside_reach_that_could_close_the_gap():
    """Plan 7: "A direct spent-deal pilot on horizon grounds is eligible only when exposure outside validated reach
    could close the remaining gap. If Phase 2 gives a usable E, add at most the ceiling from outside validated reach
    to that E when checking the gap." E = 10/30 on the validated A8-Boss; the ceiling outside validated reach is
    20.4/30 - 10/30, enough to close the gap.

    A7 item 12: "The horizon plausibility answer is yes when E's upper bound is below the floor and E's upper bound plus
    the outside ceiling is at least the floor. ... Direct eligibility on horizon grounds needs usable E, a yes
    plausibility answer, and E's lower bound plus the outside ceiling at least the floor. The separate winner-risk check
    applies the frozen W bound to that same augmented lower endpoint before the pilot is called eligible." E fixed at
    10/30; augmented 20.4/30, W = 0: eligible."""
    w = base_world()
    for u in _clear(w, "A7-Big") + _clear(w, "A8-Small"):
        w.set(u, draws(0, 0))
    r = _rule(_run("E6", w))
    assert (r["status"], _reason(r)) == ("unresolved", "unvalidated horizon")
    assert _reasons(r) == [UH, BELOW]
    assert r["outside_reach_closes_gap"] is True
    assert r["direct_pilot_eligible"] is True


def test_E6_direct_pilot_needs_the_winner_risk_check_on_the_augmented_endpoint():
    """A7 item 12: "The separate winner-risk check applies the frozen W bound to that same augmented lower endpoint
    before the pilot is called eligible." The world of the test above with all ten winners losing every Ante 8 Boss
    clear (control still clears, so A8-Boss validates): W = 10/30. Plausibility is still yes (10/30 + 10.4/30 >= floor);
    the augmented lower endpoint minus W is 20.4/30 - 10/30 = 10.4/30 < floor: not eligible."""
    w = base_world()
    for u in _clear(w, "A7-Big") + _clear(w, "A8-Small"):
        w.set(u, draws(0, 0))
    for u in _clear(w, "A8-Boss"):
        w.set(u, draws(4, 0))
    est = _run("E6", w)
    r = _rule(est)
    assert _cell(est, "A8-Boss")["validated"] is True
    _point(r["E"]["main"], 10 / 30)
    assert r["W"]["bound"] == approx(10 / 30)
    assert r["outside_reach_closes_gap"] is True
    assert r["direct_pilot_eligible"] is False
    assert r["status"] == "unresolved" and _reasons(r) == [UH, BELOW]


@pytest.mark.parametrize("extra, want", [(0.0, False), (0.4, True)],
                         ids=["zero outside ceiling", "outside ceiling 0.4"])
def test_E6_unusable_E_outside_ceiling_alone_must_reach_the_floor(extra, want):
    """A7 item 12: "The outside-reach ceiling is the rule's all-later E_max upper bound minus its E_max on validated
    cells, at the main conversion. ... A zero outside ceiling cannot close a gap." and "With validated cells but
    unusable E (direction mismatch or unresolved direction), the answer is yes only when the outside ceiling alone is
    at least the floor. In both cases without usable E, publish W ... The plausibility answer alone confers no
    direct-pilot eligibility." Item 17: "When E is unusable, report the diagnostic check as unavailable."

    Base world with bank B opposite in sign (direction mismatch, E unusable), and Phase 1's all-later E_max upper bound
    at 20.4/30 + extra: the outside ceiling is 0 (cannot close the gap) or 0.4 (>= floor)."""
    w = base_world()
    for u in w.units["K1"]["loss"]:
        w.set(u, w.spec[u.key]["A"], draws(4, 0))
    w.emax_all["K1"] = {"lower": BW_EMAX, "upper": BW_EMAX + extra}
    r = _rule(_run("E6", w))
    assert r["direction"] == "mismatch"
    assert r["status"] == "unresolved" and _reasons(r) == ["direction mismatch"]
    assert r["emax_validated"] == approx(BW_EMAX)
    assert r["W"]["bound"] == approx(0.0)
    assert r["outside_reach_closes_gap"] is want
    assert r["direct_pilot_eligible"] is False
    assert r["winner_coverage"]["could_differ"] is None


def test_E6_unavailable_E_publishes_ceiling_and_W_bound():
    """Plan 7: "Where E is unavailable, the row publishes the ceiling and the winner-risk bound and says whether
    exposure outside validated reach could plausibly close the gap". No cell validates (every clear scores like the
    losses): W counts all 10 winners (Ante 8 Boss not validated), and the all-later ceiling 20.4/30 stays published.
    E_max on validated cells is 0, below the floor: 6.4's "unvalidated horizon".

    A7 item 4: "With no validated cell, E is unavailable and its numeric fields are null." Item 16: "Report an
    unavailable interval when the point is unavailable". Item 12: "With unavailable E (no validated cell), report
    whether a positive outside ceiling could lift the within-reach ceiling to the floor. ... The plausibility answer
    alone confers no direct-pilot eligibility." The outside ceiling is the whole 20.4/30. No coverage, no usable E: the
    only reason is "unvalidated horizon"."""
    w = base_world()
    for u in _clear(w, "A7-Big") + _clear(w, "A8-Small") + _clear(w, "A8-Boss"):
        w.set(u, draws(0, 0))
    r = _rule(_run("E6", w))
    for conv in ("main", "undiscounted", "heavier"):
        e = r["E"][conv]
        assert (e["estimate"], e["lower"], e["upper"], e["interval"]) == (None, None, None, None), conv
    assert r["emax_validated"] == approx(0.0)
    assert (r["emax_all"]["lower"], r["emax_all"]["upper"]) == (approx(BW_EMAX), approx(BW_EMAX))
    assert r["W"]["bound"] == approx(10 / 30)
    assert r["outside_reach_closes_gap"] is True
    assert (r["status"], _reason(r)) == ("unresolved", "unvalidated horizon")
    assert _reasons(r) == [UH]
    assert r["direct_pilot_eligible"] is False


@pytest.mark.parametrize("passing", [False, True])
def test_E6_recurrence_is_listed_last_and_never_changes_a_status(passing):
    """A7 item 6: "A non-passing rule whose Phase 1 row records certain recurrence (games with at least two qualifying
    points in the window) lists "recurrence" last, with the certain count in the detail. ... It never changes a status.
    A passing rule does not list it." Phase 1's late row records 3 certain recurrences. Non-passing: the effect-below
    world of the test above ("Phase 2 effect below the floor", then "recurrence"); passing: the base world."""
    w = base_world()
    if not passing:
        for u in _loss(w, "A7-Big") + _loss(w, "A8-Small"):
            w.set(u, draws(0, 0))
        for u in _loss(w, "A8-Boss"):
            w.set(u, draws(0, 1))
    w.recurrence["K1"] = 3
    r = _rule(_run("E6", w))
    if passing:
        assert (r["status"], r["reason"]) == ("passes", "")
    else:
        assert r["status"] == "unresolved" and _reasons(r) == [BELOW, "recurrence"]
        assert re.search(r"\b3\b", r["reason"]), "item 6: the certain count in the detail"


# ------------------------------------------------------------------------------------------------ E7 harm and bootstrap
def _harm_world() -> World:
    """Base world plus harmed non-winner clears (bank A only): A7-Big 7201-7203 at -0.5 and 7204 at -1; A8-Small
    8201-8202 at -0.25. Winner 9201 also has an A7-Big clear unit at -1 (a winner: no harm, and no W)."""
    w = base_world()
    for deal, t in ((7201, 2), (7202, 2), (7203, 2), (7204, 0)):
        w.set(w.unit("K1", 1, deal, "A7-Big"), draws(4, t), draws(4, 4))
    for deal in (8201, 8202):
        w.set(w.unit("K1", 1, deal, "A8-Small"), draws(4, 3), draws(4, 4))
    w.add("K1", "clear", 1, (9201,), "A7-Big", 1, draws(4, 0))
    return w


def test_E7_harm_over_matched_non_winner_clears():
    """A4 item 10: "matched non-winner clears are the rule's selected and scored clear units whose archived copy-deal
    did not win. Estimate each cell's harm as the sum of each such unit's design weight divided by inclusion
    probability times the positive part of minus its paired change. Use the bank A paired changes and the same cell
    conversion as E. Multiply the sum across cells by 100/3,000". Harm = (2 x 2.5 x 0.1 + 2 x 0.5 x 0.25) / 30.
    The winner's clear is "charged once, at the Ante 8 Boss" (plan 6.5): W stays 0."""
    r = _rule(_run("E7", _harm_world()))
    _point(r["harm"], 0.75 / 30)
    assert (r["W"]["bound"], r["W"]["scored"]) == (approx(0.0), approx(0.0))
    _point(r["E"]["main"], BW_E)


def test_E7_harm_bounds_partly_and_wholly_missing_units():
    """A4 item 10: "For each allocated non-winner clear unit, bound its bank A paired change using every missing pair
    at its prescribed weight, including units with no scored pairs. Apply the harm function to the two endpoints in
    reverse order." 7205: draws -1, 0, 0 and one unsupported: change in [-0.5, 0], harm in [0, 0.5]; 7206 refused:
    harm in [0, 1]. Upper bound adds 2 x 1.5 x 0.1 / 30.

    A7 item 7: "For each scored-only W or harm contribution, take the positive part of minus the unit's scored-only
    paired mean." 7205's scored-only mean is -1/3: the point adds 2 x 1/3 x 0.1 / 30 (49/60 / 30 in all); refused 7206
    has no scored contribution."""
    w = _harm_world()
    w.set(w.unit("K1", 1, 7205, "A7-Big"), [(1, 0), (1, 1), (1, 1), None])
    w.refused[w.unit("K1", 1, 7206, "A7-Big").key] = "unsupported"
    h = _rule(_run("E7", w))["harm"]
    _bounds(h, 0.75 / 30, 1.05 / 30)
    assert h["estimate"] == approx(49 / 60 / 30)


def test_E7_net_harm_readout_pairs_opposite_endpoints():
    """A7 item 18: "Net harm readout. Section 7's E minus W minus matched non-winner clear harm uses the frozen W
    charge. With interval endpoints, subtract the harm upper bound from E's lower bound, and the harm lower bound from
    E's upper bound. It stays out of the pass check." The world of the test above: E = 13.2/30 fixed, W = 0, harm in
    [0.75/30, 1.05/30]: net in [12.15/30, 12.45/30]; the rule passes."""
    w = _harm_world()
    w.set(w.unit("K1", 1, 7205, "A7-Big"), [(1, 0), (1, 1), (1, 1), None])
    w.refused[w.unit("K1", 1, 7206, "A7-Big").key] = "unsupported"
    r = _rule(_run("E7", w))
    _point(r["E"]["main"], BW_E)
    assert (r["net"]["lower"], r["net"]["upper"]) == (approx(12.15 / 30), approx(12.45 / 30))
    assert r["status"] == "passes"


def test_E7_harm_bounds_include_zero_allocation_clear_frames():
    """A4 item 10: "Include the non-winner portion of each zero-allocation clear frame at its full Phase 1 design
    weight with harm per unit in [0, 1]." K1's winner reserve takes 10 of its 12 clear slots; its ordinary A7-Big
    strata (copies 1-3, sizes 6, 4, 2) get 1, 1, 0. The copy 1 unit (p = 1/3) has change -0.5: harm 6 x 0.5 = 3; copy
    2's has 0; copy 3's zero-allocation stratum adds [0, 2]. A7-Big validates through K9's clears pooled with K1's.
    Harm estimate 3 x 0.1 / 30, bounds [3, 5] x 0.1 / 30."""
    w = World()
    w.add("K1", "loss", 1, range(7101, 7113), "A7-Big", 2, draws(0, 2))
    w.add("K1", "clear", 1, (7201, 7202, 7203), "A7-Big", 2)
    w.add("K1", "clear", 2, (7211, 7212), "A7-Big", 2)
    w.add("K1", "clear", 3, (7221,), "A7-Big", 2)
    w.add("K1", "clear", 1, range(9201, 9211), "A8-Boss", 1, draws(4, 4), winner=True)
    w.add("K9", "loss", 1, range(7301, 7313), "A7-Big", 2, draws(0, 0))
    w.add("K9", "clear", 1, range(7401, 7413), "A7-Big", 2, draws(4, 4))
    a = w.allocate(clear_cap=24)
    n = [a.strata[("K1", "clear", (c, "A7-Big"))].n for c in (1, 2, 3)]
    assert n == [1, 1, 0], "fixture: ordinary quota 2 cycles over three strata"
    w.set(w.selected("K1", "clear", (1, "A7-Big"))[0], draws(4, 2))
    w.set(w.selected("K1", "clear", (2, "A7-Big"))[0], draws(4, 4))
    est = _run("E7", w)
    assert _cell(est, "A7-Big")["validated"] is True
    h = _rule(est)["harm"]
    assert h["estimate"] == approx(0.3 / 30)
    _bounds(h, 0.3 / 30, 0.5 / 30)


def test_E7_harm_readout_enters_no_gate():
    """A4 item 10: "This readout enters no gate." Every A7-Big clear loses all its clears: harm = 24 x 0.1 / 30 =
    0.08, so E - W - harm = 0.36 < floor, yet the rule still passes."""
    w = base_world()
    for u in _clear(w, "A7-Big"):
        w.set(u, draws(4, 0))
    r = _rule(_run("E7", w))
    _point(r["harm"], 0.08)
    assert r["status"] == "passes"


def test_E7_bootstrap_parameters():
    """Brief deliverable 1: "the 2,000-draw deal bootstrap (seed 32)"; A4 item 10: "Use 2,000 draws, seed 32"."""
    est = _run("E7", base_world())
    assert est["bootstrap"] == {"draws": 2000, "seed": 32}


def test_E7_bootstrap_gives_copies_of_a_deal_one_shared_multiplicity():
    """A4 item 10: "Give every copy and repeated observation of a deal the same multiplicity across strata, frames,
    banks, and ledgers. Keep the original inclusion weights, allocated stratum denominators for E ... fixed." Two
    equal A7-Big loss strata (copies 1 and 2 of the same 12 deals): copy 1 of deal 7101 changes by +0.5, copy 2 by
    -0.5, every other loss by 0. Every replicate then cancels: E's interval is [0, 0]."""
    w = World()
    w.add("K1", "loss", 1, range(7101, 7113), "A7-Big", 2, draws(0, 0))
    w.add("K1", "loss", 2, range(7101, 7113), "A7-Big", 2, draws(0, 0))
    w.add("K1", "clear", 1, range(7201, 7213), "A7-Big", 2, draws(4, 4))
    w.set(w.unit("K1", 1, 7101, "A7-Big"), draws(0, 2))
    w.set(w.unit("K1", 2, 7101, "A7-Big"), draws(2, 0))
    est = _run("E7", w)
    assert _cell(est, "A7-Big")["validated"] is True
    e = _rule(est)["E"]["main"]
    _point(e, 0.0)
    assert e["interval"] == [approx(0.0), approx(0.0)]


def test_E7_bootstrap_never_changes_a_status():
    """Brief E7: "Bootstrap numbers are readouts and never change a status." 10 of 100 A8-Boss losses sampled; 4
    change by +1: E = 100 x 0.4 / 30. Most of E rides on 4 of 20 deals, so E's 2.5th percentile falls below the floor
    (P(at most 1 of them in a replicate) is about 0.07), and the rule still passes."""
    w = World()
    w.add("K1", "loss", 1, range(30001, 30101), "A8-Boss", 1)
    w.add("K1", "clear", 1, range(9201, 9211), "A8-Boss", 1, draws(4, 4), winner=True)
    w.allocate(loss_cap=10)
    sel = w.selected("K1", "loss", (1, "A8-Boss"))
    assert len(sel) == 10, "fixture: one stratum takes the rule's 10 slots"
    for i, u in enumerate(sel):
        w.set(u, draws(0, 4) if i < 4 else draws(0, 0))
    r = _rule(_run("E7", w))
    _point(r["E"]["main"], 40 / 30)
    assert r["E"]["main"]["interval"][0] < FLOOR
    assert r["status"] == "passes"


def test_E7_auc_replicates_without_comparison_are_counted_undefined():
    """A4 item 10: "Mark an AUC replicate with no eligible comparison undefined and report the count." A7-Big has one
    clear deal and one loss deal: a replicate often misses one of them. A8-Boss has 12 deals per label: a replicate
    practically never misses a label. A7 item 13: "Each AUC readout gets its own undefined count. ... E7 checks the
    rule-cell undefined count by name." Item 16: "Count undefined replicates separately for each rule-cell and
    pooled-cell AUC"."""
    w = World()
    w.add("K1", "clear", 1, (7201,), "A7-Big", 2, draws(4, 4))
    w.add("K1", "loss", 1, (7101,), "A7-Big", 2, draws(0, 0))
    w.add("K1", "loss", 1, range(9101, 9113), "A8-Boss", 1, draws(0, 4))
    w.add("K1", "clear", 1, range(9201, 9213), "A8-Boss", 1, draws(4, 4), winner=True)
    est = _run("E7", w)
    for k in ("auc_rule_undefined", "auc_pooled_undefined"):
        assert 0 < _cell(est, "A7-Big")[k] < 2000, k
        assert _cell(est, "A8-Boss")[k] == 0, k


def _spec_multiplicities(deals) -> tuple[list, np.ndarray]:
    """A7 item 16, verbatim recipe: "Sort each union by numeric deal ID. Initialize `numpy.random.default_rng(32)` anew
    for each distinct sorted union. For a nonempty union of n deals, draw a 2,000 by n array of uniform integer indices
    in [0, n), with replacement." Returns the sorted union and each replicate's multiplicity per deal."""
    union = sorted({int(d) for d in deals})
    idx = np.random.default_rng(32).integers(0, len(union), size=(2000, len(union)))
    return union, np.stack([(idx == j).sum(axis=1) for j in range(len(union))], axis=1)


def _bootstrap_world() -> World:
    """K1 and K9, A8-Boss only, weight 1, p = 1. K1: losses at copy 1 on deals 95-106 (change t/4 with t = deal mod 5)
    and winners at copy 2 on deals 95-104; K9: losses at copy 1 on deals 990-1001 (t = 3 x deal mod 5) and winners at
    copy 2 on deals 990-999. Every winner deal is also a loss deal, so each rule's union is its 12 loss deals whatever
    the union's scope. Units go in reversed deal order; string order differs from numeric order in both rules."""
    w = World()
    for rule, first, t in (("K9", 990, lambda d: 3 * d % 5), ("K1", 95, lambda d: d % 5)):
        for d in reversed(range(first, first + 12)):
            w.add(rule, "loss", 1, (d,), "A8-Boss", 1, draws(0, t(d)))
        w.add(rule, "clear", 2, reversed(range(first, first + 10)), "A8-Boss", 1, draws(4, 4), winner=True)
    return w


def test_E7_bootstrap_intervals_use_a_fresh_generator_per_sorted_union():
    """A7 item 16: "Use the item 8 unions. ... Sort each union by numeric deal ID. Initialize
    `numpy.random.default_rng(32)` anew for each distinct sorted union. ... Use each replicate's shared deal
    multiplicities on the original contributions. Keep E's allocated denominators fixed. ... Use the 2.5th and 97.5th
    percentiles over defined replicates, with `numpy.percentile` and its default linear method." Item 8: "per rule for
    that rule's E, W and harm"; "An individual rule-cell AUC uses the rule-wide replicates."

    With p = 1 and equal weights each loss unit contributes its change x weight x conversion (1) / 30, so a replicate's
    E is the multiplicity-weighted sum of those. Each rule's sorted union gets its own default_rng(32): K1 and K9 both
    have 12 deals, so they share the same index array (one generator run on in sequence would not). A8-Boss validates
    in both; no replicate of the rule-cell AUC lacks a label (every winner deal absent needs all 12 draws on 2
    deals)."""
    est = _run("E7", _bootstrap_world())
    for rule, deals, t in (("K1", range(95, 107), lambda d: d % 5), ("K9", range(990, 1002), lambda d: 3 * d % 5)):
        union, m = _spec_multiplicities(deals)
        contrib = np.array([t(d) / 4 / 30 for d in union])
        reps = m @ contrib
        want = np.percentile(reps, [2.5, 97.5])
        e = _rule(est, rule)["E"]["main"]
        _point(e, float(contrib.sum()))
        assert _cell(est, "A8-Boss", rule)["validated"] is True
        assert e["interval"] == [approx(float(want[0])), approx(float(want[1]))], rule
        winners = [j for j, d in enumerate(union) if d <= union[9]]
        undefined = int(((m[:, winners].sum(axis=1) == 0) | (m.sum(axis=1) == 0)).sum())
        assert _cell(est, "A8-Boss", rule)["auc_rule_undefined"] == undefined == 0


def test_E7_undefined_counts_per_rule_cell_and_pooled_cell():
    """A7 item 16: "Initialize `numpy.random.default_rng(32)` anew for each distinct sorted union. ... Count undefined
    replicates separately for each rule-cell and pooled-cell AUC. An AUC replicate with no scored eligible pair is
    undefined." Item 8: "per rule ...; across the contributing rule frames for a pooled cell AUC. An individual
    rule-cell AUC uses the rule-wide replicates."

    A7-Big only. K1: loss deal 101, clear deal 102; K9: loss 103, clear 104. Each rule's union has 2 deals and its own
    fresh generator, so K1 and K9 get the same index array and the same count: the replicates that miss deal 1 or deal 2
    of the pair. The pooled cell's union is all 4 deals, with its own fresh generator: a replicate is undefined when
    neither rule keeps both of its deals (comparisons stay within a rule, plan 6.4)."""
    w = World()
    for rule, (loss, clear) in (("K1", (101, 102)), ("K9", (103, 104))):
        w.add(rule, "loss", 1, (loss,), "A7-Big", 2, draws(0, 0))
        w.add(rule, "clear", 1, (clear,), "A7-Big", 2, draws(4, 4))
    est = _run("E7", w)
    _, m2 = _spec_multiplicities((101, 102))
    rule_cell = int(((m2[:, 0] == 0) | (m2[:, 1] == 0)).sum())
    _, m4 = _spec_multiplicities((101, 102, 103, 104))
    pooled = int((~(((m4[:, 0] > 0) & (m4[:, 1] > 0)) | ((m4[:, 2] > 0) & (m4[:, 3] > 0)))).sum())
    for rule in ("K1", "K9"):
        c = _cell(est, "A7-Big", rule)
        assert c["auc_rule_undefined"] == rule_cell, rule
        assert c["auc_pooled_undefined"] == pooled, rule


# ------------------------------------------------------------------------------------------------ E8 refusals
@pytest.mark.parametrize("how", ["refused unit", "unsupported pairs", "outside horizon"])
def test_E8_refused_and_unsupported_never_become_scores(how):
    """Plan 7: "refused, unsupported, missing and unallocated mass is never dropped. E is reported with bounds
    obtained by setting every missing paired change to -1 and to +1." A6 item 12: "Use "outside horizon" only on the
    affected cell, without changing pair status." Loss 8101 at A8-Small yields no score: A8-Small's sum lies in
    [7.5 - 2, 7.5 + 2] over N = 32.

    A7 item 9: "For "refused and unknown weight", report each bank's unscored loss draw mass within validated reach,
    ... Use the same census-weight normalization as E, before conversion and scaling. Divide by total loss mass in that
    reach for the share. ... The single `refused_unknown_weight` field holds bank A's mass." 8101 (weight 2, p = 1) is
    unscored in both banks: mass 2 of 24 + 32 + 10 = 66 (every cell validates): share 1/33."""
    w = base_world()
    u = w.unit("K1", 1, 8101, "A8-Small")
    if how == "refused unit":
        w.refused[u.key] = "unsupported"
    elif how == "unsupported pairs":
        w.set(u, [None] * D)
    else:
        w.set(u, [OUTSIDE] * D)
    est = _run("E8", w)
    r = _rule(est)
    _bounds(r["cells"]["A8-Small"]["change_A"], 5.5 / 32, 9.5 / 32)
    assert r["refused_unknown_weight"] > 0
    assert r["refused_unknown_weight"] == approx(2.0)
    for bank in "AB":
        ru = r["refused_unknown"][bank]
        assert (ru["mass"], ru["share"]) == (approx(2.0), approx(1 / 33)), bank
    _, rows = _table("E8", est)
    (late,) = [x for x in rows if (x["rule"], x["window"]) == ("K1", "late")]
    assert float(late["refused_unknown_weight"]) > 0, "brief E8: the weight appears in the table"


def test_E8_complete_run_has_no_refused_or_unknown_weight():
    r = _rule(_run("E8", base_world()))
    assert r["refused_unknown_weight"] == approx(0.0)
    assert r["refused_recorded"] == {"total": 0, "rr78": 0, "first_action": 0}
    for bank in "AB":
        assert (r["refused_unknown"][bank]["mass"], r["refused_unknown"][bank]["share"]) == (approx(0.0), approx(0.0))
        assert r["refused_recorded_bank"][bank] == {"total": 0, "rr78": 0, "first_action": 0}


def test_E8_refused_recorded_counts_two_kinds_and_those_draws_still_score():
    """A4 item 1: "This refusal alone does not make the pair unsupported. Count its draws and allocation-adjusted
    weight by rule." A6 item 6: "`refused_recorded` ... includes a treatment's refusal of a recorded RR78 decision;
    the table reports the two kinds separately." Bank A treatment flags: 8101 refuses its first action in 2 draws,
    8102 its RR78 decision in 3 (both single-target work units). The draws keep their scores."""
    w = base_world()
    w.flags[w.unit("K1", 1, 8101, "A8-Small").key] = {0: {"refused_first_action": True},
                                                      1: {"refused_first_action": True}}
    w.flags[w.unit("K1", 1, 8102, "A8-Small").key] = {i: {"refused_rr78": True} for i in range(3)}
    est = _run("E8", w)
    r = _rule(est)
    assert r["refused_recorded"] == {"total": 5, "rr78": 3, "first_action": 2}
    _point(r["cells"]["A8-Small"]["change_A"], 0.25)
    _point(r["E"]["main"], BW_E)
    _, rows = _table("E8", est)
    (late,) = [x for x in rows if (x["rule"], x["window"]) == ("K1", "late")]
    assert [str(late[k]) for k in ("refused_recorded", "refused_rr78", "refused_first_action")] == ["5", "3", "2"]


def test_E8_refusal_flags_by_bank_with_target_unit_mass():
    """A7 item 9: "Count each treatment refusal flag once per rule, work unit, bank and draw. Report the A4 item 1 skip,
    refusal of a recorded RR78 decision, and their union. Keep the aggregate and bank details. For each flagged pair,
    add each selected target unit's design weight divided by its inclusion probability and D to that unit's own frame.
    Label this number target-unit mass. A supported skip stays scored. ... `refused_recorded.total` holds the union over
    both banks." Item 13: "the bank and weight detail fields get their own fields."

    A8-Small losses (weight 2, p = 1, D = 4: 0.5 per flagged pair). Bank A: 8101 skips its first action in draws 0
    and 1; 8102 refuses RR78 in draws 0-2; 8103 does both in draw 0 (one draw in the union). Bank B: 8101 skips in
    draw 0 (a different bank, so counted again). Bank A: total 6, rr78 4, first action 3; bank B: 1, 0, 1. Aggregate
    7, 4, 4. Loss-frame target-unit mass is half the counts; the clear and winner frames carry none. Every draw still
    scores."""
    w = base_world()
    key = {d: w.unit("K1", 1, d, "A8-Small").key for d in (8101, 8102, 8103)}
    w.flags[key[8101]] = {0: {"refused_first_action": True}, 1: {"refused_first_action": True}}
    w.flags[key[8102]] = {i: {"refused_rr78": True} for i in range(3)}
    w.flags[key[8103]] = {0: {"refused_first_action": True, "refused_rr78": True}}
    w.flags_B[key[8101]] = {0: {"refused_first_action": True}}
    r = _rule(_run("E8", w))
    assert r["refused_recorded"] == {"total": 7, "rr78": 4, "first_action": 4}
    assert r["refused_recorded_bank"]["A"] == {"total": 6, "rr78": 4, "first_action": 3}
    assert r["refused_recorded_bank"]["B"] == {"total": 1, "rr78": 0, "first_action": 1}
    mass = r["refused_recorded_mass"]
    for bank, want in (("A", (3.0, 2.0, 1.5)), ("B", (0.5, 0.0, 0.5))):
        got = mass[bank]["loss"]
        assert (got["total"], got["rr78"], got["first_action"]) == tuple(approx(x) for x in want), bank
        for frame in ("clear", "winner"):
            assert all(v == approx(0.0) for v in mass[bank][frame].values()), (bank, frame)
    _point(r["cells"]["A8-Small"]["change_A"], 0.25)
    _point(r["E"]["main"], BW_E)


# ------------------------------------------------------------------------------------------------ E9 table
def _roster_world() -> World:
    """The 8 roster rules: K1 is the base world (passes); each other rule has 10 A8-Boss losses (no change) and 10
    winners, so its all-later E_max is 10/30 (failed). Phase 1 rows vary by rule; K3, K6, K8, K10, K13 have Phase 1
    rows only."""
    w = base_world()
    for i, rule in enumerate(ROSTER[1:], start=1):
        base = 20000 + 100 * i
        w.add(rule, "loss", 1, range(base, base + 10), "A8-Boss", 1, draws(0, 0))
        w.add(rule, "clear", 1, range(base + 50, base + 60), "A8-Boss", 1, draws(4, 4), winner=True)
    w.windows[("K12", "early")] = ("failed", "all-later E_max below the floor")
    w.windows[("K4", "mid")] = ("unresolved", "incomplete coverage (prefix withheld)")
    w.extra_rules = ("K3", "K6", "K8", "K10", "K13")
    return w


def test_E9_table_has_every_section_8_column_for_each_roster_window():
    """Plan 8: "One class row with its two window rows (and the Phase 1-only early row): exposure by copy and cell;
    E_max within validated reach and over all later cells; the Phase 2 effect by cell; E (main, undiscounted,
    heavier) with intervals and missing-data bounds; W (bound and scored-only) and the winners at risk; the cash
    difference at the qualifying exit (section 6.3); refused and unknown weight; status and reason; pilot cost." A4
    item 4's W note, item 10's harm and A6 item 6's two refusal kinds are columns too."""
    w = _roster_world()
    est = _run("E9", w)
    md, rows = _table("E9", est)
    for rule in ROSTER:
        got = sorted(x["window"] for x in rows if x["rule"] == rule)
        assert got == ["early", "late", "mid"], rule
    for x in rows:
        lacking = [c for c in TABLE_COLUMNS if c not in x]
        assert not lacking, (x.get("rule"), x.get("window"), lacking)
    late = {x["rule"]: x for x in rows if x["window"] == "late"}
    assert late["K1"]["status"] == "passes"
    assert all(late[r]["status"] == _rule(est, r)["status"] for r in ROSTER)


def test_E9_early_and_mid_rows_keep_their_phase1_status():
    """Brief E9: "the early and mid rows carry their Phase 1 status unchanged" (plan 6.5: excluded mid rules "stay
    unresolved and get no Phase 2 slots"; plan 3.4: early rows are exposure only)."""
    w = _roster_world()
    p1 = w.build()[2]
    want = {(t["rule"], x["window"]): (x["status"], x["reason"]) for t in p1["table"] for x in t["windows"]
            if t["rule"] in ROSTER and x["window"] in ("mid", "early")}
    _, rows = _table("E9", _run("E9", w))
    got = {(x["rule"], x["window"]): (x["status"], x["reason"]) for x in rows
           if x["rule"] in ROSTER and x["window"] in ("mid", "early")}
    assert got == want


def test_E9_table_notes_counts_pilot_rule_and_reservation():
    """Plan 8: "Beside the table: the number of rules tested (26 plus 13 early rows) and the number passing
    (multiplicity, Opus should-fix 8); item 12's one-pilot rule and the fresh-deal reservation check (983000-985999
    after rechecking the ledger and shop26 Stage C's reservations)." One rule (K1) passes."""
    md, _ = _table("E9", _run("E9", _roster_world()))
    for rule in ROSTER:
        assert re.search(rf"\b{rule}\b", md), rule
    assert re.search(r"\b26\b[^\n]*\b13\b[^\n]*early", md, re.I), "rules tested: 26 plus 13 early rows"
    assert re.search(r"passing\W{0,3}\s*1\b", md, re.I), "number passing"
    assert re.search(r"one[- ]pilot", md, re.I)
    assert "983000-985999" in md


def test_E9_table_writes_only_where_told(tmp_path):
    """Brief deliverable 2: a TSV under `data/` and a markdown table under `round32/results/` (S3: the paths are
    arguments; a call without them writes nothing, so tests never touch the shared tree)."""
    est = _run("E9", _roster_world())
    watched = (ROOT / "data", R32 / "results")
    before = {p: sorted(os.listdir(p)) for p in watched}
    md, rows = _table("E9", est)
    assert {p: sorted(os.listdir(p)) for p in watched} == before
    tsv, mdp = tmp_path / "rule_table.tsv", tmp_path / "rule_table.md"
    md2, rows2 = _table("E9", est, tsv=tsv, md=mdp)
    assert (md2, rows2) == (md, rows)
    lines = tsv.read_text().splitlines()
    assert lines[0].split("\t") == list(rows[0].keys())
    assert len(lines) == len(rows) + 1
    assert mdp.read_text() == md


def test_E9_non_roster_class_groups_keep_their_phase1_rows():
    """A7 item 11: "Publish all class groups with their late, mid and early rows. Rows outside the scoring roster keep
    their Phase 1 status and reason, and their Phase 2 fields are marked unavailable." K3, K6, K8, K10 and K13 have
    Phase 1 rows only (failed, "all-later E_max below the floor"): 15 rows, each with every column."""
    w = _roster_world()
    p1 = w.build()[2]
    want = {(t["rule"], x["window"]): (x["status"], x["reason"]) for t in p1["table"] for x in t["windows"]
            if t["rule"] in w.extra_rules}
    _, rows = _table("E9", _run("E9", w))
    extra = [x for x in rows if x["rule"] in w.extra_rules]
    assert {(x["rule"], x["window"]): (x["status"], x["reason"]) for x in extra} == want
    assert len(extra) == len(want) == 15
    for x in extra:
        assert not [c for c in TABLE_COLUMNS if c not in x], (x["rule"], x["window"])


# ------------------------------------------------------------------------------------------------ E10 purity
def _rich_world() -> World:
    w = base_world()
    for u in _loss(w, "A8-Small")[:4]:
        w.missing.add(u.key)
    w.refused[w.unit("K1", 1, 7201, "A7-Big").key] = "unsupported"
    u = w.unit("K1", 1, 8105, "A8-Small")
    w.set(u, draws(0, 1), [None, (0, 1), (0, 0), (0, 0)])
    w.flags[w.unit("K1", 1, 7101, "A7-Big").key] = {0: {"refused_first_action": True}}
    return w


def _rich_expected(est: dict) -> None:
    """The rich world is the base world with four A8-Small losses unfinished (plan 6.5 bounds, as in E6), one refused
    A7-Big clear, a partly unsupported bank B loss and a treatment refusal flag: E in [10.7/30, 14.7/30], unresolved
    with a coverage reason. A7 item 2: the first open check is the E floor; its unknown mass is unfinished, and the
    other unknown causes (an "unsupported" refusal, a "private history" pair) are "incomplete coverage" too."""
    r = _rule(est)
    _bounds(r["E"]["main"], 10.7 / 30, 14.7 / 30)
    assert r["status"] == "unresolved" and _reason(r) in COVERAGE_REASONS
    assert _reasons(r) == [IC]


def _canon(x) -> str:
    return json.dumps(x, sort_keys=True, separators=(",", ":"))


def _shuffled(out: dict, p1: dict) -> tuple[dict, dict]:
    out = copy.deepcopy(out)
    out["units"] = out["units"][::-1]
    out["results"] = dict(reversed(list(out["results"].items())))
    ex = out["exit"]
    ex["finished"], ex["missing"] = ex["finished"][::-1], ex["missing"][::-1]
    ex["refused"] = dict(reversed(list(ex["refused"].items())))
    p1 = dict(p1)
    p1["frames"] = {r: alloc.RuleFrames(loss=f.loss[::-1], clear=f.clear[::-1], winner=f.winner[::-1])
                    for r, f in reversed(list(p1["frames"].items()))}
    p1["table"] = p1["table"][::-1]
    p1["weights"] = dict(reversed(list(p1["weights"].items())))
    return out, p1


def test_E10_same_inputs_give_byte_identical_outputs_in_any_container_order():
    """Brief E10: "The same inputs give byte-identical outputs." The bootstrap included: a deal list built in input
    order would change the replicates."""
    m = _need("E10", "round32_p2_estimate", "estimate")
    out, a, p1 = _rich_world().build()
    first = m.estimate(copy.deepcopy(out), a, p1)
    _rich_expected(first)
    again = m.estimate(copy.deepcopy(out), a, p1)
    assert _canon(first) == _canon(again)
    so, sp = _shuffled(out, p1)
    assert _canon(m.estimate(so, a, sp)) == _canon(first)
    t1, t2 = _table("E10", first), _table("E10", again)
    assert _canon(list(t1)) == _canon(list(t2))


_GUARD: list = []


def _audit(event, args):
    if not _GUARD or event not in ("open", "os.listdir", "os.scandir") or not args:
        return
    p = args[0]
    if p is None or isinstance(p, int):
        return
    try:
        rp = os.path.realpath(os.fsdecode(p))
    except (TypeError, ValueError):
        return
    for root in _GUARD[-1]:
        if rp == root or rp.startswith(root + os.sep):
            raise PermissionError(f"E10: the estimator opened {rp}")


sys.addaudithook(_audit)


def test_E10_estimator_opens_no_capture_fixture_archive_or_result_path():
    """Brief deliverable 1: "a pure function of its inputs that reads no capture or fixture path"; E10: "The estimator
    opens no capture, fixture or archive path". Every open or listing under runs/, archive/, the round32 results and
    lists folders and ~/balatro_backup raises during the call."""
    m = _need("E10", "round32_p2_estimate", "estimate")
    out, a, p1 = _rich_world().build()
    _GUARD.append([os.path.realpath(r) for r in DENIED_ROOTS])
    try:
        est = m.estimate(out, a, p1)
    finally:
        _GUARD.pop()
    _rich_expected(est)


def test_E10_hidden_state_changes_leave_output_unchanged():
    """Brief E10: "changing a hidden part of a capture leaves its output unchanged." Arm start hashes and trace steps
    (they hash the full engine state) and the rows' capture-derived fields change; outcomes, flags and cash do not."""
    m = _need("E10", "round32_p2_estimate", "estimate")
    out, a, p1 = _rich_world().build()
    base = m.estimate(copy.deepcopy(out), a, p1)
    _rich_expected(base)
    alt = copy.deepcopy(out)
    for row in alt["units"]:
        row["public"] = {"probe": 1, "hidden": {"deck": [7, 3, 1]}}
        row["firing"] = "1:999999:9:9"
    for doc in alt["results"].values():
        for pairs in doc["pairs"].values():
            for p in pairs:
                for arm in ("control", "treatment"):
                    p[arm]["start_hash"] = "other-start"
                    p[arm]["trace"] = [{"action": "SelectBlind", "fields": {"x": 1}, "hash": "other"}] * 3
    assert _canon(m.estimate(alt, a, p1)) == _canon(base)


# ------------------------------------------------------------------------------------------------ E11 input checks
def _valid_build(kind: str):
    """The base world, complete; with A8-Small loss 8101 unfinished (capped); or with it refused (complete)."""
    w = base_world()
    k = w.unit("K1", 1, 8101, "A8-Small").key
    if kind == "capped":
        w.missing.add(k)
    elif kind == "refused":
        w.refused[k] = "reconstruction gap"
    return w.build()


def _unit_name(out: dict, deal: int) -> str:
    (name,) = [row["unit"] for row in out["units"] if row["deal"] == deal and row["rule"] == "K1"]
    return name


def _first_doc(out: dict) -> dict:
    return out["results"][sorted(out["results"])[0]]


@pytest.mark.parametrize("kind", ["complete", "capped", "refused"])
def test_E11_valid_markers_are_accepted(kind):
    """A7 item 14: "A complete marker permits prepared refusals and requires an empty missing list. A capped marker
    retains unfinished allocations as missing." The unmutated outputs of the next test run."""
    est = _need("E11", "round32_p2_estimate", "estimate").estimate(*_valid_build(kind))
    assert _rule(est)["status"] in ("passes", "failed", "unresolved")


_MUTATIONS = {
    "timing mode": ("complete", lambda o: o["exit"].update(mode="timing")),
    "interrupted": ("complete", lambda o: o["exit"].update(status="interrupted")),
    "failed": ("complete", lambda o: o["exit"].update(status="failed")),
    "refused status": ("complete", lambda o: o["exit"].update(status="refused")),
    "shortfall": ("complete", lambda o: o["exit"].update(status="shortfall")),
    "markerless": ("complete", lambda o: o.pop("exit")),
    "complete with missing": ("capped", lambda o: o["exit"].update(status="complete")),
    "finished and missing overlap": ("capped", lambda o: o["exit"]["finished"].append(o["exit"]["missing"][0])),
    "duplicate finished": ("complete", lambda o: o["exit"]["finished"].append(o["exit"]["finished"][0])),
    "ok row not accounted for": ("capped", lambda o: o["exit"].update(missing=[])),
    "result outside finished": ("complete", lambda o: o["exit"]["finished"].remove(_unit_name(o, 8102))),
    "refused map lacks a refused row": ("refused", lambda o: o["exit"].update(refused={})),
    "refused map reason differs": ("refused", lambda o: o["exit"]["refused"].update(
        {k: "unsupported" for k in o["exit"]["refused"]})),
    "refused map names an ok row": ("complete", lambda o: o["exit"]["refused"].update(
        {_unit_name(o, 8102): "unsupported"})),
    "pair list shorter than D": ("complete", lambda o: _first_doc(o)["pairs"]["A"].pop()),
    "explicit D differs": ("complete", lambda o: o.update(D=D + 1)),
    "bank key missing": ("complete", lambda o: _first_doc(o)["pairs"].pop("B")),
    "document token differs": ("complete", lambda o: _first_doc(o).update(token="u-other")),
}


@pytest.mark.parametrize("case", sorted(_MUTATIONS))
def test_E11_invalid_inputs_are_rejected(case):
    """A7 item 14: "Require the exit marker's refused map to equal the map of bound prepared rows with `ok=false`,
    including each normalized reason. Require finished and missing to be disjoint, duplicate-free lists that together
    account for exactly the bound rows with `ok=true`. Require the result files to match the finished set. Check each
    finished document and pair against the bound unit and token. Check the bank keys and each ordered bank list against
    scheduled D. Reject discrepancies. A complete marker permits prepared refusals and requires an empty missing list.
    ... The pure estimator requires a run-mode complete or capped marker and verifies both pair-list lengths against
    that D. ... Reject failed, refused, timing-mode, or markerless output." Item 13: "The pair-length assertion checks
    against that explicit D." Each case changes a valid output in one way; `estimate` raises ValueError (S1)."""
    m = _need("E11", "round32_p2_estimate", "estimate")
    kind, mutate = _MUTATIONS[case]
    out, a, p1 = _valid_build(kind)
    mutate(out)
    with pytest.raises(ValueError):
        m.estimate(out, a, p1)


# ------------------------------------------------------------------------------------------------ E12 K11 and K12
CASH_KEYS = {"v_seed_money": 2, "v_grabber": -1, "v_overstock_norm": 4}


def _cash_world(rule: str, vouchers: bool) -> World:
    """One rule, A8-Boss only, weight 1, p = 1: 12 losses (control never clears) and 10 winners (clear in every draw).
    - 4 losses at +0.25 and 1 loss with two unsupported draws and two at 0: voucher v_seed_money, cash +2 per pair;
    - 4 losses at 0: v_grabber, cash -1;
    - 2 losses at +0.5: v_overstock_norm, cash +4;
    - 1 loss refused "unsupported", with no voucher key ("unknown").
    Draw weight 1/4 each, denominator 48 x 1/4 = 12 = the stratum mass. Known sum 1 + 1 = 2; missing 2 x 1/4 and
    4 x 1/4 on [-1, +1]: E in [0.5/30, 3.5/30], below the floor. Scored-only point: 42 scored draws, sum of changes 8,
    so 4/21 x 12 / 30 = 8/105. A8-Boss validates (11 losses with a scored draw, AUC lower bound 110/120); E_max on
    validated cells 12/30 clears the floor; bank B equals bank A."""
    w = World()
    seed = w.add(rule, "loss", 1, range(11001, 11005), "A8-Boss", 1, draws(0, 1))
    seed += w.add(rule, "loss", 1, (11005,), "A8-Boss", 1, [None, None, (0, 0), (0, 0)])
    grab = w.add(rule, "loss", 1, range(11011, 11015), "A8-Boss", 1, draws(0, 0))
    over = w.add(rule, "loss", 1, (11021, 11022), "A8-Boss", 1, draws(0, 2))
    (x,) = w.add(rule, "loss", 1, (11031,), "A8-Boss", 1)
    w.refused[x.key] = "unsupported"
    w.add(rule, "clear", 1, range(11101, 11111), "A8-Boss", 1, draws(4, 4), winner=True)
    keys = {}
    for us, key in ((seed, "v_seed_money"), (grab, "v_grabber"), (over, "v_overstock_norm")):
        for u in us:
            w.cash[u.key] = CASH_KEYS[key]
            keys[u.key] = key
    if vouchers:
        w.vouchers = keys
    return w


@pytest.mark.parametrize("rule, want", [("K1", "Phase 2 effect below the floor"),
                                        ("K12", "P32 cannot value cash after the qualifying visit")])
def test_E12_below_floor_reason_for_K12(rule, want):
    """A7 item 5: "When usable E's upper bound is below the floor, use "P32 cannot value cash after the qualifying
    visit" for K12. Use "Phase 2 effect below the floor" for K11 and all other rules." The cash world: usable E in
    [0.5/30, 3.5/30]; no coverage can lift it to the floor and W = 0, so this is the only reason."""
    r = _rule(_run("E12", _cash_world(rule, False)), rule)
    _bounds(r["E"]["main"], 0.5 / 30, 3.5 / 30)
    assert r["E"]["main"]["estimate"] == approx(8 / 105)
    assert r["status"] == "unresolved" and _reasons(r) == [want]


def test_E12_K11_cash_caveat_and_voucher_section():
    """A7 item 5: "Keep one E, one status, and one reason for K11. For K11, add the cash caveat to that reason's
    detail when Seed Money, Reroll Surplus, Clearance Sale, or Overstock holds any allocated loss mass. Show their
    combined share of all K11's in-horizon Phase 1 loss mass. Weight their allocated loss units by item 15's
    fixed-stratum normalization, including those with unscored draws. Show the unknown share separately. ... Report
    K11 by voucher key in a separate section of the markdown and the estimate. ... For each key, show allocated and
    scored loss-unit counts and mass. A unit with a scored draw counts as a scored unit. Count only its scored draw
    weights in scored mass.
    Report each key's contribution to scored-only E using the same cell and stratum weights and scored denominators as
    the K11 point. Include the unknown key so the contributions sum to the K11 point when that point is available.
    Report cash difference using item 11's loss-frame draw weights. ... These readouts enter no gate." "Compare the cash
    keys using the engine IDs in `round32_rules.L_V`, including `v_overstock_norm` for Overstock."

    The cash world as K11 with `vouchers`. Each unit's normalized mass is 1 (each draw 1/4):
    - v_seed_money: 5 units, all with a scored draw; mass 5, scored 4 + 2 x 1/4 = 4.5; E share 1 / (42/4) x 12 / 30 =
      4/105; cash 2.
    - v_grabber: 4, 4, 4, 4; contribution 0; cash -1.
    - v_overstock_norm: 2, 2, 2, 2; contribution 4/105; cash 4.
    - unknown: 1 unit, none scored; mass 1, scored 0; contribution 0; cash unavailable (None).
    Cash share (5 + 2) / 12 = 7/12; unknown share 1/12. The same world as K1 gets the plain reason: K11's differs by
    its caveat only."""
    w = _cash_world("K11", True)
    est = _run("E12", w)
    r = _rule(est, "K11")
    _bounds(r["E"]["main"], 0.5 / 30, 3.5 / 30)
    assert r["E"]["main"]["estimate"] == approx(8 / 105)
    assert r["status"] == "unresolved" and _reasons(r) == [BELOW]
    plain = _rule(_run("E12", _cash_world("K1", False)), "K1")
    assert _parts(plain)[0] == _parts(r)[0] == BELOW
    assert r["reason"] != plain["reason"], "item 5: the cash caveat in K11's detail"
    v = r["vouchers"]
    want = {"v_seed_money": (5, 5, 5.0, 4.5, 4 / 105, 2.0), "v_grabber": (4, 4, 4.0, 4.0, 0.0, -1.0),
            "v_overstock_norm": (2, 2, 2.0, 2.0, 4 / 105, 4.0), "unknown": (1, 0, 1.0, 0.0, 0.0, None)}
    assert sorted(v["keys"]) == sorted(want)
    fields = ("allocated_units", "scored_units", "allocated_mass", "scored_mass", "E_contribution", "cash_diff")
    for key, row in want.items():
        got = tuple(v["keys"][key][f] for f in fields)
        assert got[:2] == row[:2], key
        assert got[2:5] == tuple(approx(x) for x in row[2:5]), key
        assert got[5] == (None if row[5] is None else approx(row[5])), key
    assert sum(v["keys"][k]["E_contribution"] for k in want) == approx(8 / 105)
    assert (v["cash_share"], v["unknown_share"]) == (approx(7 / 12), approx(1 / 12))
    md, _ = _table("E12", est)
    for key in CASH_KEYS:
        assert key in md, key
