"""Round 32 Phase 2 build stage 2b: acceptance tests E1-E10 of `notes/decisions/rust_port/round32/p2_stage2b_brief.md`.

These tests are the bar for `scripts/round32_p2_estimate.py` and `scripts/round32_p2_table.py`. They were written
before either module existed and shown red at the head before the build. A build child makes them pass without
editing an assertion. Each test calls `_need` first, so a missing module or name fails that test alone.

Frozen texts read, in precedence: amendments A6 v3, A5 v3, A4 v3 (items 3, 4, 5, 7, 10), A3 v3, A2 v4, A1 v2; plan v4
sections 6.4, 6.5, 7, 8; `round32/phase2_roster.md`. A test that encodes a reading quotes the text it reads.

Data. Synthetic only: frames of `round32_p2_alloc.Unit`s built here, allocated by the frozen allocator
(`round32_p2_alloc.allocate`, imported, never edited), and dispatcher-shaped outputs built from them. No Phase 1
state, capture, fixture or result file is opened, and no arm, rebuild or dispatcher runs.

Interface bound here (the brief names `estimate(out, allocation, phase1)` and `table(estimate)`; the shapes below are
choices that change no score and bind the build):

S1 `round32_p2_estimate.estimate(out, allocation, phase1) -> dict`, a pure function of its three inputs. It opens no
   file under a capture, fixture, archive or Phase 1 result root.
   - `out`, the dispatcher's run output held in memory:
       {"units":   [UNITS.json row: {"unit", "rule", "hash", "copy", "deal", "units": [A4 item 5 unit keys], "ok",
                    "reason", ...}; other keys ("public", "descriptor", "firing") may be present and are ignored],
        "results": {unit name: OUT/units/<unit>.json, {"unit", "token", "pairs": {"A": [PAIR] * D, "B": [PAIR] * D}}},
        "exit":    OUT/exit.json, {"mode", "status", "finished", "missing", "refused": {unit name: reason}}}
     PAIR and ARM are `round32_p2_arms.play_pair`'s (its module docstring). A work unit serves every unit key in its
     row; a key reads its own target cell in each arm's "results". D is the length of a bank's pair list.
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
                      least "window", "status", "reason", "roster", "emax_horizon", "emax_all" ({"lower", "upper"})
                      and "winners" ({"certain": [[copy, deal]], "possible": [[copy, deal]]})),
        "weights":    {"<copy>:<deal>": census design weight} for every game in a roster rule's winner ledger}
     Unit targets use A4 item 5's "A7-Small" form; Phase 1 cells use "A7_Small". The roster window is the row with
     "roster" true. Phase 1 rows are taken as given: `estimate` does not re-derive the Phase 1 gate or the roster
     (some fixtures hold a roster row whose E_max is below the floor, to reach the "failed" status).
S2 The result is JSON-able (str keys) and holds at least:
     {"bootstrap": {"draws": 2000, "seed": 32},
      "rules": {rule: {
          "status": "passes" | "failed" | "unresolved",
          "reason": "" when passing, else one of REASONS, optionally followed by " (<detail>)",
          "cells": {target: {
              "N": the rule's Phase 1 design-weighted loss count at the cell (the sum of its loss strata sizes),
              "change_A", "change_B": BOUNDED, plan 6.5's stratum estimator summed over the cell's loss strata and
                                      divided by N (the weighted mean signed paired change in reach-and-clear),
              "auc_rule", "auc_pooled": BOUNDED (6.4), "validated": bool,
              "auc_undefined": bootstrap replicates (of 2000) with no eligible comparison for the cell's AUC}},
          "E": {"main" | "undiscounted" | "heavier": BOUNDED plus "interval": [2.5th, 97.5th percentile]},
          "E_B": {"main": BOUNDED plus "interval"},
          "emax_validated": float, "emax_all": {"lower", "upper"},
          "W": {"bound": float, "scored": float, "note": str ("Ante 8 Boss not validated" in it when A4 item 4
                applies)},
          "harm": BOUNDED (A4 item 10),
          "direction": "match" | "mismatch" | "unresolved",
          "outside_reach_closes_gap": bool,
          "refused_recorded": {"total", "rr78", "first_action"} (draw counts, A6 item 6),
          "refused_unknown_weight": float}}}
   BOUNDED = {"estimate", "lower", "upper"}: floats, all three equal when no mass is missing; None when unavailable
   (no validated cell for E, no comparison for an AUC). E is in win-rate points; "lower" and "upper" set every missing
   paired change to -1 and +1 (plan section 7).
S3 `round32_p2_table.table(estimate, tsv=None, md=None) -> (markdown, rows)`. `rows` is a list of dicts, one per
   (rule, window) for the late, mid and early windows of each rule in the estimate, each holding every TABLE_COLUMNS
   key. With `tsv`
   and `md` given it writes the rows as a tab-separated file (header = the row keys, one line per row) and the
   markdown as given; with neither given it writes nothing. Its CLI passes the `data/` and `round32/results/` paths.
   The markdown names every roster rule and, beside the table, states on one line the rules tested ("26" and
   "13 early rows"), the word "passing" followed by the number of late rows that pass, a "one-pilot" note, and
   "983000-985999" (plan 8).

S4 Readings the tests do take, each from the text quoted at the test: an AUC control score is the share of a unit's
   bank A control draws that clear its target (6.4 "compare bank A control scores"); a rule whose E_max on validated
   cells falls below the floor gets "unvalidated horizon" whatever else applies (6.4 "A rule that then falls below the
   floor is unresolved with reason "unvalidated horizon""); with no validated cell E is unavailable (None or 0) and
   the row still publishes the ceiling and W (plan 7).

Readings this file does not choose (left out; listed in the stage 2b test report as "reading needed"): the point
estimate while mass is missing (only bounds are asserted then), the reason when several apply outside 6.4's rule (by
plan 7's letter the winner-risk check, E - W < floor, also fails whenever E is below the floor, so those tests accept
either reason), which unknown mass gives "reconstruction gap" and which "incomplete coverage" (tests accept either),
"recurrence" in Phase 2,
K12's and K11's reason below the floor (plan 6.3), partly missing units in AUC, W and harm point values, the bootstrap
deal union's scope, the weight unit of `refused_recorded` and of "refused and unknown weight", the floor's last digits
(0.363 against `round32_rules.FLOOR` 0.363029; no fixture lands between them), the cash difference's averaging, pilot
cost, and the five non-roster classes' rows.
"""
from __future__ import annotations

import copy
import importlib
import json
import os
import re
import sys
from pathlib import Path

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
           "winner risk", "recurrence")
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
    return est(*world.build())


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
    keys in `missing` leave it unfinished in a capped run."""

    def __init__(self):
        self.units: dict[str, dict[str, list]] = {}
        self.spec: dict[str, dict] = {}
        self.flags: dict[str, dict[int, dict]] = {}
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
        if bank == "A":
            for u in us:
                flags.update(self.flags.get(u.key, {}).get(i, {}))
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
        return {"token": token, "status": "ok", "reason": None, "cash_diff": 0, "control": _arm(ctl),
                "treatment": _arm(trt, flags)}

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
        return {"units": rows, "results": results, "exit": ex}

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
                    "winners": {"certain": sorted([u.copy, u.deal] for u in f.winner),
                                "possible": [[c, d] for c, d, _ in self.possible.get(rule, [])]}}
            table.append({"rule": rule, "coverage_ledger": [], "windows": [late] + self._p1_rows(rule)})
        for rule in self.extra_rules:
            rows = [{"window": w, "status": "failed", "reason": "all-later E_max below the floor", "roster": None,
                     "emax_horizon": {"lower": 0.01, "upper": 0.01}, "emax_all": {"lower": 0.01, "upper": 0.01},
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
    (dropping the missing draw would give X = 1/3)."""
    w = World()
    x, y = w.add("K1", "loss", 1, (101, 102), "A7-Big", 2)
    w.set(x, [(0, 1), (0, 0), (0, 0), None])
    w.set(y, draws(0, 0))
    _bounds(_cell(_run("E1", w), "A7-Big")["change_A"], 0.0, 0.25)


def test_E1_zero_allocation_stratum_carries_full_weight_on_minus_one_to_one():
    """Plan 6.5: "a stratum with zero allocation gets its full Phase 1 stratum weight on that interval". Copy 1: 3
    units (size 6), 1 allocated, change 0.5 -> 3; copy 2: 1 unit (size 2), none allocated -> [-2, +2]. Sum [1, 5]
    over N = 8."""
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


def test_E1_capped_interruption_leaves_unfinished_unit_missing():
    """Plan 6.5: "A capped interruption keeps every allocated but unfinished unit as missing." Unit X change 0.5;
    unit Y unfinished in a capped run: mean [(0.5 - 1)/2, (0.5 + 1)/2]."""
    w = World()
    x, y = w.add("K1", "loss", 1, (101, 102), "A7-Big", 2)
    w.set(x, draws(0, 2))
    w.missing.add(y.key)
    out, a, p1 = w.build()
    assert out["exit"]["status"] == "capped" and len(out["exit"]["missing"]) == 1
    est = _need("E1", "round32_p2_estimate", "estimate").estimate(out, a, p1)
    _bounds(_cell(est, "A7-Big")["change_A"], -0.25, 0.75)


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
    (below 0.70) with 6, 144/168 with 2."""
    w = World()
    w.add("K1", "clear", 1, range(7201, 7213), "A7-Big", 2, draws(4, 4))
    w.add("K1", "loss", 1, range(7101, 7113), "A7-Big", 2, draws(0, 0))
    for u in w.add("K1", "clear", 1, range(7301, 7301 + n_refused), "A7-Big", 2):
        w.refused[u.key] = "unsupported"
    c = _cell(_run("E3", w), "A7-Big")
    _bounds(c["auc_rule"], lower, 1.0)
    assert c["validated"] is valid


def test_E3_unvalidated_cells_leave_E_and_E_max_and_give_unvalidated_horizon():
    """Plan 6.4: "Recompute within-reach E_max and E on each rule's validated cells. A rule that then falls below the
    floor is unresolved with reason "unvalidated horizon"." The base world with A7-Big's and A8-Small's clears scored
    like their losses (AUC 0.5): only A8-Boss validates, so E_max = E = 10/30, below the floor."""
    w = base_world()
    for u in _clear(w, "A7-Big") + _clear(w, "A8-Small"):
        w.set(u, draws(0, 0))
    est = _run("E3", w)
    r = _rule(est)
    assert [_cell(est, t)["validated"] for t in ("A7-Big", "A8-Small", "A8-Boss")] == [False, False, True]
    assert r["emax_validated"] == approx(10 / 30)
    _point(r["E"]["main"], 10 / 30)
    assert (r["status"], _reason(r)) == ("unresolved", "unvalidated horizon")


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
    vary. With two of four bank B pairs unsupported, each loss change lies in [-0.25, 0.75], so E_B's sign is open."""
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
    if want == "unresolved":
        assert r["E_B"]["main"]["lower"] < 0 < r["E_B"]["main"]["upper"]
        assert r["status"] == "unresolved" and _reason(r) in COVERAGE_REASONS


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
    30 does not; no missing mass, W = 0, direction matches. By the letter of plan 7 the winner-risk check (E - W <
    0.363) fails too, so either reason is accepted (reading needed: reason order). Outside validated reach nothing is
    left (E_max all-later equals E_max validated), so that exposure cannot close the gap."""
    w = base_world()
    for u in _loss(w, "A7-Big") + _loss(w, "A8-Small"):
        w.set(u, draws(0, 0))
    for u in _loss(w, "A8-Boss"):
        w.set(u, draws(0, 1))
    r = _rule(_run("E6", w))
    _point(r["E"]["main"], 2.5 / 30)
    assert r["status"] == "unresolved"
    assert _reason(r) in ("Phase 2 effect below the floor", "winner risk"), "both apply by plan 7's letter"
    assert r["outside_reach_closes_gap"] is False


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


@pytest.mark.parametrize("how", ["missing", "refused"])
def test_E6_unknown_mass_that_can_change_the_floor(how):
    """Plan 7: "A rule stays unresolved ("incomplete coverage" or "reconstruction gap") when that unknown mass can
    change a gate." Four of A8-Small's 16 losses are unfinished in a capped run, or refused with "reconstruction
    gap": A8-Small's sum lies in [6 - 8, 6 + 8], so E lies in [10.7/30, 14.7/30] around the floor. A8-Small still
    validates (12 scored losses; AUC lower bound 144/192). Which of the two reasons each kind of mass gives is a
    reading the tests leave open."""
    w = base_world()
    for u in _loss(w, "A8-Small")[:4]:
        if how == "missing":
            w.missing.add(u.key)
        else:
            w.refused[u.key] = "reconstruction gap"
    est = _run("E6", w)
    r = _rule(est)
    assert _cell(est, "A8-Small")["validated"] is True
    _bounds(r["E"]["main"], 10.7 / 30, 14.7 / 30)
    assert r["status"] == "unresolved"
    assert _reason(r) in COVERAGE_REASONS


def test_E6_fails_only_when_all_later_E_max_is_below_floor():
    """Plan 7: "A class fails only when adequate coverage establishes that its all-later-loss E_max is below the
    floor." K1 with only its A8-Boss cell: E_max all-later = 10/30 at both Phase 1 bounds."""
    w = base_world()
    for t in ("A7-Big", "A8-Small"):
        for f in ("loss", "clear"):
            w.units["K1"][f] = [u for u in w.units["K1"][f] if u.target != t]
    r = _rule(_run("E6", w))
    assert r["status"] == "failed"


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


def test_E6_unvalidated_horizon_with_outside_reach_that_could_close_the_gap():
    """Plan 7: "A direct spent-deal pilot on horizon grounds is eligible only when exposure outside validated reach
    could close the remaining gap. If Phase 2 gives a usable E, add at most the ceiling from outside validated reach
    to that E when checking the gap." E = 10/30 on the validated A8-Boss; the ceiling outside validated reach is
    20.4/30 - 10/30, enough to close the gap."""
    w = base_world()
    for u in _clear(w, "A7-Big") + _clear(w, "A8-Small"):
        w.set(u, draws(0, 0))
    r = _rule(_run("E6", w))
    assert (r["status"], _reason(r)) == ("unresolved", "unvalidated horizon")
    assert r["outside_reach_closes_gap"] is True


def test_E6_unavailable_E_publishes_ceiling_and_W_bound():
    """Plan 7: "Where E is unavailable, the row publishes the ceiling and the winner-risk bound and says whether
    exposure outside validated reach could plausibly close the gap". No cell validates (every clear scores like the
    losses): E is unavailable (None, or the empty sum 0), W counts all 10 winners (Ante 8 Boss not validated), and the
    all-later ceiling 20.4/30 stays published. E_max on validated cells is 0, below the floor: 6.4's "unvalidated
    horizon"."""
    w = base_world()
    for u in _clear(w, "A7-Big") + _clear(w, "A8-Small") + _clear(w, "A8-Boss"):
        w.set(u, draws(0, 0))
    r = _rule(_run("E6", w))
    assert r["E"]["main"]["estimate"] in (None, approx(0.0))
    assert r["emax_validated"] == approx(0.0)
    assert (r["emax_all"]["lower"], r["emax_all"]["upper"]) == (approx(BW_EMAX), approx(BW_EMAX))
    assert r["W"]["bound"] == approx(10 / 30)
    assert r["outside_reach_closes_gap"] is True
    assert (r["status"], _reason(r)) == ("unresolved", "unvalidated horizon")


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
    harm in [0, 1]. Upper bound adds 2 x 1.5 x 0.1 / 30."""
    w = _harm_world()
    w.set(w.unit("K1", 1, 7205, "A7-Big"), [(1, 0), (1, 1), (1, 1), None])
    w.refused[w.unit("K1", 1, 7206, "A7-Big").key] = "unsupported"
    _bounds(_rule(_run("E7", w))["harm"], 0.75 / 30, 1.05 / 30)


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
    practically never misses a label."""
    w = World()
    w.add("K1", "clear", 1, (7201,), "A7-Big", 2, draws(4, 4))
    w.add("K1", "loss", 1, (7101,), "A7-Big", 2, draws(0, 0))
    w.add("K1", "loss", 1, range(9101, 9113), "A8-Boss", 1, draws(0, 4))
    w.add("K1", "clear", 1, range(9201, 9213), "A8-Boss", 1, draws(4, 4), winner=True)
    est = _run("E7", w)
    assert 0 < _cell(est, "A7-Big")["auc_undefined"] < 2000
    assert _cell(est, "A8-Boss")["auc_undefined"] == 0


# ------------------------------------------------------------------------------------------------ E8 refusals
@pytest.mark.parametrize("how", ["refused unit", "unsupported pairs", "outside horizon"])
def test_E8_refused_and_unsupported_never_become_scores(how):
    """Plan 7: "refused, unsupported, missing and unallocated mass is never dropped. E is reported with bounds
    obtained by setting every missing paired change to -1 and to +1." A6 item 12: "Use "outside horizon" only on the
    affected cell, without changing pair status." Loss 8101 at A8-Small yields no score: A8-Small's sum lies in
    [7.5 - 2, 7.5 + 2] over N = 32."""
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
    _, rows = _table("E8", est)
    (late,) = [x for x in rows if (x["rule"], x["window"]) == ("K1", "late")]
    assert float(late["refused_unknown_weight"]) > 0, "brief E8: the weight appears in the table"


def test_E8_complete_run_has_no_refused_or_unknown_weight():
    r = _rule(_run("E8", base_world()))
    assert r["refused_unknown_weight"] == approx(0.0)
    assert r["refused_recorded"] == {"total": 0, "rr78": 0, "first_action": 0}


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
    with a coverage reason."""
    r = _rule(est)
    _bounds(r["E"]["main"], 10.7 / 30, 14.7 / 30)
    assert r["status"] == "unresolved" and _reason(r) in COVERAGE_REASONS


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
