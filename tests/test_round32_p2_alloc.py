"""Round 32 Phase 2 allocator: acceptance tests for `scripts/round32_p2_alloc.py`.

These tests are the bar. They were written before the module existed and shown red. A build child makes them pass
without editing an assertion. Each test imports the module in its own body, so a missing module or name fails that
test alone, with a message that names the property.

Spec (binding): plan v4 sections 6.5 and 6.6 (`notes/decisions/rust_port/round32_plan.md`), amendment A4 v3 items 5
and 7 (`round32/amendment_A4.md`), and the frozen roster table (`round32/phase2_roster.md`). Real-data tests read the
committed `round32/results/phase1_result_v2.json.gz` and `round32/lists/sample.tsv`. They never print a frame,
stratum or exposure count beyond the roster table and Sol r2's "15 ordinary clear strata" for K1 and K9: real-data
checks below that level compare booleans or digests.

Interface (conventions the builder follows; each is a reading chosen here where the spec leaves it open):

I1 `Unit(rule, copy, deal, target, label, design_weight)`, constructible by keyword and hashable. `rule` "K1".."K12",
   `copy` int 1-3, `deal` int, `target` "A<ante>-<Small|Big|Boss>", `label` "loss" | "clear", `design_weight` the
   `sample.tsv` design weight as a float. Derived attributes: `stratum == (copy, target)`; `key` the A4 item 5 ASCII
   string `round32-phase2-v1:<rule>:<copy>:<deal>:<target>:<label>`; `hash` its SHA-256 hex digest.
I2 `RuleFrames(loss, clear, winner)`, constructible by keyword, each a list of `Unit`. `clear` is the ORDINARY clear
   frame, with the reserved winner frame excluded. The plan's "clear frame" (the roster's "Clear frame" column) is
   `len(clear) + len(winner)`. `winner` holds the rule's in-horizon Ante 8 Boss winner units (label "clear").
I3 `frames(result, sample_rows) -> {rule: RuleFrames}`. `result` is the parsed Phase 1 v2 result. `sample_rows` is
   `list(csv.DictReader(sample.tsv, delimiter="\\t"))`, values as strings. The keys are exactly the rules whose
   window row has `roster` true (the 8 late rules).
I4 `allocate(frames, loss_cap=600, clear_cap=600) -> Allocation` with:
     .loss_cap, .clear_cap       the caps used (int)
     .loss_quota[rule], .clear_quota[rule]   rule quotas (int); clear_quota includes the winner reserve
     .reserve[rule] == (m, M)    winner reserve selected / frame
     .ordinary_quota[rule]       clear_quota - m
     .strata[(rule, frame, stratum)] -> object with .N, .n, .p (== n / N), .size (the stratum's design-weighted size,
         the sum of its units' design weights) and .selected (tuple of Unit, ascending hash). `frame` is "loss",
         "clear" (ordinary) or "winner"; `stratum` is the units' `stratum` for "loss" and "clear" and None for the
         single "winner" stratum, present when M > 0. Every non-empty stratum is present, zero allocations included.
     .weights[unit.key] -> design_weight / p, for every selected unit and no other
     .log    a JSON-serialisable dict holding at least
               log["caps"] == {"loss": loss_cap, "clear": clear_cap}
               log["rules"][rule] == {"loss", "clear", "reserve_m", "reserve_M", "ordinary": int, ...}
               log["strata"] a list of {"rule", "frame", "copy", "target", "N", "n", "p", ...}, one per stratum
               (copy and target None for the winner stratum)
I5 `check_roster(allocation) -> list[str]`, one string per difference from `phase2_roster.md`'s table; empty when
   every cell reproduces.
I6 `shrink(frames, fraction) -> Allocation` for 0 < fraction < 1: `allocate(frames, c, c)` with the equal integer
   cap c = floor(600 x fraction).

Readings chosen here:

R1 Rule-level redistribution restarts in numeric rule-id order each round: every round splits the unused slots in
   equal shares among the rules with frame left, the remainders to the first rules in numeric order (Sol r2's stated
   method, `facts/phase2/frames_probe.py` `quotas`). The roster cannot tell this from "continue the remainder cycle
   where it stopped" (600/8 leaves no first-round remainder); `test_r1_redistribution_restarts_in_rule_order` is the
   only test that binds it.
R2 The minimum step's branch: when the stratum quota q >= sum over strata of min(N, 5), every stratum gets its
   minimum and the residual follows; otherwise slots go one per stratum per cycle, in descending starting
   design-weighted size (ties copy, then ante, then Small, Big, Boss), until q runs out, and no residual remains.
R3 Residual apportionment (A4 item 7): stratum weight = remaining capacity x original mean design weight; a stratum
   whose continuous share reaches its remaining capacity is filled and the shares recalculated on the rest; then
   floors, then the leftover places by descending fractional remainder. Within one rule's frame the rule id is
   constant, so ties fall to copy, then ante, then Small, Big, Boss.
R4 Strata are copy x target cell in both the loss and the ordinary clear frames. A loss unit's target is its archived
   terminal loss cell. The winner reserve is one stratum per rule.
R5 shrink rounds the cap down (floor), so the shrunk caps never exceed the proportional share.
"""
from __future__ import annotations

import csv
import functools
import gzip
import hashlib
import importlib
import json
import math
import os
import random
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

R32 = ROOT / "notes" / "decisions" / "rust_port" / "round32"
RESULT = R32 / "results" / "phase1_result_v2.json.gz"
SAMPLE = R32 / "lists" / "sample.tsv"
ROSTER_MD = R32 / "phase2_roster.md"
PREFIX = "round32-phase2-v1"
KEY_RE = re.compile(r"^round32-phase2-v1:K(?:1[0-2]|[1-9]):[1-3]:\d+:A[1-8]-(?:Small|Big|Boss):(?:loss|clear)$")


# ------------------------------------------------------------------------------------------------ helpers
def _mod(prop: str):
    try:
        return importlib.import_module("round32_p2_alloc")
    except ImportError as e:
        pytest.fail(f"{prop}: scripts/round32_p2_alloc.py cannot be imported ({e})", pytrace=False)


def _api(prop: str, *names: str):
    m = _mod(prop)
    missing = [n for n in names if not hasattr(m, n)]
    if missing:
        pytest.fail(f"{prop}: round32_p2_alloc has no {', '.join(missing)}", pytrace=False)
    return m


def _sha(s: str) -> str:
    return hashlib.sha256(s.encode("ascii")).hexdigest()


def _key(u) -> str:
    return f"{PREFIX}:{u.rule}:{u.copy}:{u.deal}:{u.target}:{u.label}"


def _digest(obj) -> str:
    return hashlib.sha256(repr(obj).encode()).hexdigest()


@functools.cache
def _inputs():
    with gzip.open(RESULT, "rt") as f:
        result = json.load(f)
    with open(SAMPLE, newline="") as f:
        rows = list(csv.DictReader(f, delimiter="\t"))
    return result, rows


@functools.cache
def _real_frames(m):
    result, rows = _inputs()
    return m.frames(result, rows)


@functools.cache
def _real_alloc(m):
    return m.allocate(_real_frames(m))


def _roster():
    """phase2_roster.md's allocation table: {rule: {column: int}} and the totals row."""
    cols = ("loss_frame", "clear_frame", "loss", "clear", "m", "M", "ordinary")
    rows, total = {}, None
    for line in ROSTER_MD.read_text().splitlines():
        if not line.startswith("|"):
            continue
        c = [x.strip().replace(",", "").replace("*", "") for x in line.strip().strip("|").split("|")]
        if re.fullmatch(r"K\d+", c[0]):
            m_, M_ = (int(x) for x in c[5].split("/"))
            rows[c[0]] = dict(zip(cols, (int(c[1]), int(c[2]), int(c[3]), int(c[4]), m_, M_, int(c[6]))))
        elif c[0] == "Total":
            total = {"loss": int(c[3]), "clear": int(c[4]), "m": int(c[5]), "ordinary": int(c[6])}
    assert len(rows) == 8 and total is not None, "phase2_roster.md: the allocation table did not parse"
    return rows, total


def _units(m, rule, copy, target, label, n, dw, deal0):
    return [m.Unit(rule=rule, copy=copy, deal=deal0 + i, target=target, label=label, design_weight=float(dw))
            for i in range(n)]


def _loss_only(m, rule, spec):
    """A one-rule frame set with only a loss frame: spec is [(copy, target, N, design_weight)]."""
    loss = []
    for j, (copy, target, n, dw) in enumerate(spec):
        loss += _units(m, rule, copy, target, "loss", n, dw, 1000 * (j + 1))
    return {rule: m.RuleFrames(loss=loss, clear=[], winner=[])}


def _n(alloc, rule, frame):
    return {k[2]: s.n for k, s in alloc.strata.items() if k[0] == rule and k[1] == frame}


def _remap(m, fr, fn):
    return {r: m.RuleFrames(loss=fn(f.loss), clear=fn(f.clear), winner=fn(f.winner)) for r, f in fr.items()}


def _redeal(m, units, offset):
    return [m.Unit(rule=u.rule, copy=u.copy, deal=u.deal + offset, target=u.target, label=u.label,
                   design_weight=u.design_weight) for u in units]


def _shape(alloc):
    """Everything an allocation fixes before selection: caps, rule quotas, reserve and per-stratum N, n, p."""
    return (alloc.loss_cap, alloc.clear_cap, sorted(alloc.loss_quota.items()), sorted(alloc.clear_quota.items()),
            sorted(alloc.reserve.items()), sorted(alloc.ordinary_quota.items()),
            sorted((repr(k), s.N, s.n, s.p) for k, s in alloc.strata.items()))


def _selected(alloc, offset=0):
    """Each stratum's selected deals (deal ids shifted back by `offset`), as sets."""
    return sorted((repr(k), tuple(sorted(u.deal - offset for u in s.selected))) for k, s in alloc.strata.items())


def _validity(fr, alloc) -> list[str]:
    """Structural problems of an allocation against its frames (messages name rules and frames, never counts)."""
    bad = []
    for r, f in fr.items():
        by = {"loss": {}, "clear": {}}
        for frame in by:
            for u in getattr(f, frame):
                by[frame].setdefault(u.stratum, []).append(u)
        for frame, groups in by.items():
            keys = {k[2] for k in alloc.strata if k[0] == r and k[1] == frame}
            if keys != set(groups):
                bad.append(f"{r} {frame}: strata differ from the frame's copy x target cells")
            if sum(s.N for k, s in alloc.strata.items() if k[:2] == (r, frame)) != sum(map(len, groups.values())):
                bad.append(f"{r} {frame}: stratum N do not sum to the frame")
        if sum(_n(alloc, r, "loss").values()) != alloc.loss_quota[r]:
            bad.append(f"{r}: loss strata n do not sum to the loss quota")
        if sum(_n(alloc, r, "clear").values()) != alloc.ordinary_quota[r]:
            bad.append(f"{r}: ordinary clear strata n do not sum to the ordinary quota")
        m_, M_ = alloc.reserve[r]
        if M_ != len(f.winner) or m_ != min(alloc.clear_quota[r], M_):
            bad.append(f"{r}: reserve is not min(clear quota, winner frame) of the winner frame")
        if alloc.ordinary_quota[r] != alloc.clear_quota[r] - m_:
            bad.append(f"{r}: ordinary quota is not clear quota minus the reserve")
        w = alloc.strata.get((r, "winner", None))
        if M_ and (w is None or (w.N, w.n) != (M_, m_)):
            bad.append(f"{r}: winner stratum does not hold m of M")
        if alloc.loss_quota[r] > len(f.loss) or alloc.clear_quota[r] > len(f.clear) + len(f.winner):
            bad.append(f"{r}: a quota exceeds its frame")
    for k, s in alloc.strata.items():
        if not (0 <= s.n <= s.N) or s.N == 0:
            bad.append(f"{k[0]} {k[1]}: a stratum has n outside [0, N] or is empty")
        if s.p != s.n / s.N:
            bad.append(f"{k[0]} {k[1]}: a stratum's p is not n / N")
        if len(s.selected) != s.n:
            bad.append(f"{k[0]} {k[1]}: a stratum selected a number of units other than n")
    tl, tc = sum(len(f.loss) for f in fr.values()), sum(len(f.clear) + len(f.winner) for f in fr.values())
    if sum(alloc.loss_quota.values()) != min(alloc.loss_cap, tl):
        bad.append("loss quotas do not use min(cap, total loss frame)")
    if sum(alloc.clear_quota.values()) != min(alloc.clear_cap, tc):
        bad.append("clear quotas do not use min(cap, total clear frame)")
    return bad


# ------------------------------------------------------------------------------------------------ 1. roster
def test_p1_full_cap_reproduces_every_roster_cell():
    m = _api("P1 roster reproduction", "frames", "allocate")
    rows, total = _roster()
    fr = _real_frames(m)
    assert sorted(fr, key=lambda r: int(r[1:])) == sorted(rows, key=lambda r: int(r[1:])), \
        "P1 roster reproduction: frames() keys are not the roster's 8 late rules"
    a = _real_alloc(m)
    assert (a.loss_cap, a.clear_cap) == (600, 600), "P1 roster reproduction: default caps are not 600 / 600"
    diffs = []
    for r, want in rows.items():
        f = fr[r]
        got = {"loss_frame": len(f.loss), "clear_frame": len(f.clear) + len(f.winner), "loss": a.loss_quota[r],
               "clear": a.clear_quota[r], "m": a.reserve[r][0], "M": a.reserve[r][1], "ordinary": a.ordinary_quota[r]}
        got["M_frame"] = len(f.winner)
        want = dict(want, M_frame=want["M"])
        diffs += [f"{r} {c}: roster {want[c]}, got {got[c]}" for c in want if want[c] != got[c]]
    tot = {"loss": sum(a.loss_quota.values()), "clear": sum(a.clear_quota.values()),
           "m": sum(x[0] for x in a.reserve.values()), "ordinary": sum(a.ordinary_quota.values())}
    diffs += [f"Total {c}: roster {total[c]}, got {tot[c]}" for c in total if total[c] != tot[c]]
    assert not diffs, "P1 roster reproduction: " + "; ".join(diffs)


def test_p1_full_cap_allocation_is_valid_down_to_the_strata():
    m = _api("P1 stratum validity", "frames", "allocate")
    bad = _validity(_real_frames(m), _real_alloc(m))
    assert not bad, "P1 stratum validity: " + "; ".join(bad)


def _cell(target: str) -> tuple[int, int]:
    """(ante, Small/Big/Boss index) from "A8-Boss" or sample.tsv's "A8_Boss"."""
    a, c = re.split(r"[-_]", target)
    return int(a[1:]), ("Small", "Big", "Boss").index(c)


def test_p1_frame_units_match_their_sample_rows():
    """Plan 6.5 units, joined back to sample.tsv on (copy, deal): the design weight is the row's; a loss unit's target
    is the archived terminal loss cell of a game that did not win; a clear unit's target lies before the terminal
    cell (a win's terminal cell is the Ante 8 Boss); a winner unit's game won; keys are unique within a frame."""
    m = _api("P1 frame units", "frames")
    _, rows = _inputs()
    lab = {(int(x["copy"]), int(x["deal"])): x for x in rows}
    bad = set()
    for r, f in _real_frames(m).items():
        for frame in ("loss", "clear", "winner"):
            us = getattr(f, frame)
            if len({u.key for u in us}) != len(us):
                bad.add(f"{r} {frame}: duplicate keys")
            for u in us:
                row = lab.get((u.copy, u.deal))
                if row is None:
                    bad.add(f"{r} {frame}: a unit has no sample.tsv row")
                    continue
                won = row["won"] == "1"
                term = (8, 2) if won or not row["end_cell"] else _cell(row["end_cell"])
                if u.design_weight != float(row["design_weight"]):
                    bad.add(f"{r} {frame}: design weight is not the sample.tsv row's")
                if frame == "loss" and (won or _cell(u.target) != term):
                    bad.add(f"{r} loss: a target is not the archived terminal loss cell of a lost game")
                if frame == "clear" and not _cell(u.target) < term:
                    bad.add(f"{r} clear: a target does not lie before the terminal cell")
                if frame == "winner" and not (won and u.target == "A8-Boss"):
                    bad.add(f"{r} winner: a unit's game did not win at the Ante 8 Boss")
    assert not bad, "P1 frame units: " + "; ".join(sorted(bad))


def test_p1_k1_and_k9_have_15_ordinary_clear_strata_and_use_cycling():
    m = _api("P1 K1/K9 15 strata", "frames", "allocate")
    a = _real_alloc(m)
    for r in ("K1", "K9"):
        st = {k[2]: s for k, s in a.strata.items() if k[:2] == (r, "clear")}
        fifteen = len(st) == 15
        assert fifteen, f"P1 K1/K9 15 strata: {r} does not have Sol r2's 15 ordinary clear strata"
        cycling = a.ordinary_quota[r] < sum(min(s.N, 5) for s in st.values())
        assert cycling, f"P1 K1/K9 15 strata: {r}'s ordinary quota should fall short of the minimum step (cycling)"
        within = all(1 <= s.n <= min(s.N, 5) for s in st.values())
        assert within, f"P1 K1/K9 15 strata: {r} cycling must give every stratum 1..min(N, 5) and no residual"


def test_p1_sol_r2_minimum_statement():
    """Sol r2 (advisor/round32_phase1_sol_r2.md:45), not frozen by A4: every loss stratum, and K12's ordinary clear
    strata, meet the minimum of up to five."""
    m = _api("P1 Sol r2 minimum statement", "frames", "allocate")
    a = _real_alloc(m)
    below = sorted({f"{r} {frame}" for (r, frame, _), s in a.strata.items()
                    if (frame == "loss" or (r == "K12" and frame == "clear")) and s.n < min(s.N, 5)})
    assert not below, "P1 Sol r2 minimum statement: a stratum is below min(N, 5) in " + ", ".join(below)


def test_p1_check_roster_is_empty_at_full_caps_and_reports_a_difference():
    m = _api("P1 check_roster", "frames", "allocate", "check_roster")
    fr = _real_frames(m)
    assert m.check_roster(_real_alloc(m)) == [], "P1 check_roster: full-cap allocation should reproduce the roster"
    for caps in ((599, 600), (600, 599)):
        d = m.check_roster(m.allocate(fr, *caps))
        assert isinstance(d, list) and d and all(isinstance(x, str) for x in d), \
            f"P1 check_roster: caps {caps} change a quota but check_roster reports no difference"


# ------------------------------------------------------------------------------------------------ 2. quotas first
def test_p2_quotas_ignore_unit_order_real_data():
    m = _api("P2 quotas ignore unit order", "frames", "allocate", "RuleFrames")
    fr = _real_frames(m)
    rng = random.Random(32)

    def shuffled(us):
        us = list(us)
        rng.shuffle(us)
        return us

    a0, a1, a2 = _real_alloc(m), m.allocate(_remap(m, fr, lambda us: list(reversed(us)))), m.allocate(
        _remap(m, fr, shuffled))
    assert _digest(_shape(a0)) == _digest(_shape(a1)) == _digest(_shape(a2)), \
        "P2 quotas ignore unit order: permuting the frame lists changed a quota, n, N or p"
    assert _digest(_selected(a0)) == _digest(_selected(a1)) == _digest(_selected(a2)), \
        "P2 quotas ignore unit order: permuting the frame lists changed the selected units"
    a3 = m.allocate(_remap(m, fr, lambda us: list(reversed(us))), 600, 600)
    assert _digest(a3.log) == _digest(m.allocate(fr, 600, 600).log), \
        "P2 quotas ignore unit order: permuting the frame lists changed the log"


def test_p2_quotas_ignore_unit_hashes_real_data():
    m = _api("P2 quotas ignore hashes", "frames", "allocate", "RuleFrames", "Unit")
    fr = _real_frames(m)
    a0 = _real_alloc(m)
    a1 = m.allocate(_remap(m, fr, lambda us: _redeal(m, us, 10_000_000)))
    assert _digest(_shape(a0)) == _digest(_shape(a1)), \
        "P2 quotas ignore hashes: changing every unit hash (new deal ids) changed a quota, n, N or p"
    moved = _digest(_selected(a1, 10_000_000)) != _digest(_selected(a0))
    assert moved, \
        "P2 quotas ignore hashes: new hashes left every partial selection unchanged, so selection ignores the hash"


@pytest.mark.parametrize("fixture", ["cap_tie", "cells", "cycle"])
def test_p2_quotas_ignore_order_and_hashes_on_tie_fixtures(fixture):
    m = _api("P2 tie fixtures invariance", "allocate", "RuleFrames", "Unit")
    fr, cap = _fixture(m, fixture)
    a0 = m.allocate(fr, cap, 0)
    a1 = m.allocate(_remap(m, fr, lambda us: list(reversed(us))), cap, 0)
    a2 = m.allocate(_remap(m, fr, lambda us: _redeal(m, us, 7_777)), cap, 0)
    assert _shape(a0) == _shape(a1) == _shape(a2), \
        f"P2 tie fixtures invariance: {fixture}: unit order or hashes changed a quota at a tie"
    assert _selected(a0) == _selected(a1), f"P2 tie fixtures invariance: {fixture}: unit order changed the selection"
    assert _selected(a0) != _selected(a2, 7_777), \
        f"P2 tie fixtures invariance: {fixture}: new hashes left every selection unchanged"


def test_p2_selection_is_the_n_smallest_hashes_real_data():
    m = _api("P2 selection by hash", "frames", "allocate")
    fr, a = _real_frames(m), _real_alloc(m)
    bad = []
    for r, f in fr.items():
        groups = {}
        for frame in ("loss", "clear"):
            for u in getattr(f, frame):
                groups.setdefault((r, frame, u.stratum), []).append(u)
        if f.winner:
            groups[(r, "winner", None)] = list(f.winner)
        for k, us in groups.items():
            s = a.strata[k]
            want = tuple(sorted((_key(u) for u in us), key=_sha)[: s.n])
            if tuple(_key(u) for u in s.selected) != want:
                bad.append(f"{r} {k[1]}")
    assert not bad, "P2 selection by hash: selection is not the n smallest A4 hashes in ascending order in " + \
        ", ".join(sorted(set(bad)))


# ------------------------------------------------------------------------------------------------ 3. weights
def test_p3_inclusion_probability_and_weights_real_data():
    m = _api("P3 inclusion and weights", "frames", "allocate")
    a = _real_alloc(m)
    bad, n_sel = [], 0
    for k, s in a.strata.items():
        if s.p != s.n / s.N:
            bad.append(f"{k[0]} {k[1]}: p != n / N")
        for u in s.selected:
            n_sel += 1
            w = a.weights.get(u.key)
            if w is None or not math.isclose(w, u.design_weight / (s.n / s.N), rel_tol=1e-12):
                bad.append(f"{k[0]} {k[1]}: a selected unit's weight is not design weight / p")
    if len(a.weights) != n_sel:
        bad.append("weights cover units other than the selected ones")
    assert not bad, "P3 inclusion and weights: " + "; ".join(sorted(set(bad)))


def test_p3_saturated_reserves_report_zero_allocation_strata_with_their_weight():
    """K2, K4, K5, K7 and K11 have no ordinary clear slots (roster): each of their ordinary clear strata stays in
    the allocation with n = 0, p = 0 and its full design-weighted size."""
    m = _api("P3 zero-allocation strata", "frames", "allocate")
    fr, a = _real_frames(m), _real_alloc(m)
    for r in ("K2", "K4", "K5", "K7", "K11"):
        groups = {}
        for u in fr[r].clear:
            groups.setdefault(u.stratum, []).append(u.design_weight)
        st = {k[2]: s for k, s in a.strata.items() if k[:2] == (r, "clear")}
        ok = bool(groups) and set(st) == set(groups) and all(
            s.n == 0 and s.p == 0 and not s.selected and math.isclose(s.size, sum(groups[k])) for k, s in st.items())
        assert ok, f"P3 zero-allocation strata: {r}'s ordinary clear strata are not all reported with n 0 and weight"


def _winner_fixture(m):
    win = [m.Unit(rule="K1", copy=1 + i % 2, deal=500 + i, target="A8-Boss", label="clear", design_weight=1.0)
           for i in range(4)]
    clear = _units(m, "K1", 1, "A8-Small", "clear", 6, 1, 100) + _units(m, "K1", 2, "A8-Small", "clear", 6, 2, 200)
    loss = _units(m, "K1", 1, "A8-Big", "loss", 3, 1, 300)
    return {"K1": m.RuleFrames(loss=loss, clear=clear, winner=win)}


def test_p3_winner_reserve_is_its_own_frame():
    m = _api("P3 winner reserve", "allocate", "RuleFrames", "Unit")
    fr = _winner_fixture(m)
    a = m.allocate(fr, 600, 3)
    assert a.clear_quota["K1"] == 3 and a.reserve["K1"] == (3, 4) and a.ordinary_quota["K1"] == 0, \
        "P3 winner reserve: at clear cap 3 the reserve should take 3 of 4 and leave no ordinary slot"
    w = a.strata[("K1", "winner", None)]
    assert (w.N, w.n, w.p) == (4, 3, 0.75), "P3 winner reserve: reserve inclusion probability should be 3 / 4"
    assert all(math.isclose(a.weights[u.key], 1 / 0.75) for u in w.selected), \
        "P3 winner reserve: a reserve unit's weight should be design weight / (m / M)"
    zero = {k[2]: (s.N, s.n, s.p, s.size) for k, s in a.strata.items() if k[:2] == ("K1", "clear")}
    assert zero == {(1, "A8-Small"): (6, 0, 0.0, 6.0), (2, "A8-Small"): (6, 0, 0.0, 12.0)}, \
        "P3 winner reserve: zero-allocation ordinary strata should be reported with N, n 0, p 0 and their size"
    assert not any(u.target == "A8-Boss" for k, s in a.strata.items() if k[1] == "clear" for u in s.selected), \
        "P3 winner reserve: a winner unit was allocated as an ordinary clear unit"
    b = m.allocate(fr, 600, 9)
    assert b.reserve["K1"] == (4, 4) and b.ordinary_quota["K1"] == 5, \
        "P3 winner reserve: at clear cap 9 the reserve should take all 4 and leave 5 ordinary slots"
    assert sum(s.N for k, s in b.strata.items() if k[:2] == ("K1", "clear")) == 12, \
        "P3 winner reserve: the reserve frame must be excluded from the ordinary clear strata"
    assert b.strata[("K1", "winner", None)].p == 1.0, "P3 winner reserve: a full reserve has p 1"


# ------------------------------------------------------------------------------------------------ 4. A4 item 7
def _fixture(m, name):
    """Hand-computed fixtures (one rule, loss frame only). Returns (frames, loss cap)."""
    if name == "cap_tie":
        # S1 c1 A7-Small N 7 dw 2 (capacity 2, weight 4); S2 c1 A7-Big N 15 (10, 10); S3 c2 A7-Small N 15 (10, 10).
        # q 34: minimum 5 + 5 + 5, residual 19. S1's share 19 x 4 / 24 = 3.17 reaches capacity 2: fill, recalculate
        # 17 over S2, S3 = 8.5 each; floors 8, 8; the last place is a tie, copy 1 (S2) before copy 2.
        return _loss_only(m, "K3", [(1, "A7-Small", 7, 2), (1, "A7-Big", 15, 1), (2, "A7-Small", 15, 1)]), 34
    if name == "cells":
        # Copy 1: A6-Boss, A7-Small, A7-Big, N 10 each. q 17: minimum 15, residual 2 in three equal shares: ties
        # go by ante, then Small, Big, Boss: A6-Boss, then A7-Small.
        return _loss_only(m, "K3", [(1, "A7-Big", 10, 1), (1, "A7-Small", 10, 1), (1, "A6-Boss", 10, 1)]), 17
    if name == "cycle":
        # C1 c1 A8-Small N 3 dw 2 (size 6, min 3); C2 c1 A8-Big N 5 (5, 5); C3 c2 A8-Small N 5 (5, 5);
        # C4 c2 A7-Boss N 1 (1, 1). Minimum total 14 > q 6: cycle in size order C1, C2 (copy 1), C3, C4, each up to
        # its minimum. q 6: 2, 2, 1, 1. q 11: 3, 4, 3, 1. q 13: 3, 5, 4, 1.
        return _loss_only(m, "K3", [(2, "A7-Boss", 1, 1), (2, "A8-Small", 5, 1), (1, "A8-Big", 5, 1),
                                    (1, "A8-Small", 3, 2)]), 6
    raise KeyError(name)


def test_p4_capped_largest_remainder_recalculates_and_breaks_ties_by_copy():
    m = _api("P4 capped largest remainder", "allocate", "RuleFrames", "Unit")
    fr, cap = _fixture(m, "cap_tie")
    got = _n(m.allocate(fr, cap, 0), "K3", "loss")
    assert got == {(1, "A7-Small"): 7, (1, "A7-Big"): 14, (2, "A7-Small"): 13}, \
        f"P4 capped largest remainder: expected S1 7 (capacity reached, recalculated), S2 14 (copy wins the tie), " \
        f"S3 13; got {got}"


def test_p4_ties_follow_ante_then_small_big_boss():
    m = _api("P4 cell tie order", "allocate", "RuleFrames", "Unit")
    fr, cap = _fixture(m, "cells")
    got = _n(m.allocate(fr, cap, 0), "K3", "loss")
    assert got == {(1, "A6-Boss"): 6, (1, "A7-Small"): 6, (1, "A7-Big"): 5}, \
        f"P4 cell tie order: ties go by ante, then Small, Big, Boss (not alphabetical); got {got}"
    got16 = _n(m.allocate(fr, 16, 0), "K3", "loss")
    assert got16 == {(1, "A6-Boss"): 6, (1, "A7-Small"): 5, (1, "A7-Big"): 5}, \
        f"P4 cell tie order: the lowest ante wins a three-way tie; got {got16}"


def test_p4_residual_weight_is_remaining_capacity_times_mean_design_weight():
    m = _api("P4 residual weights", "allocate", "RuleFrames", "Unit")
    # Remaining capacity, not original size: R1 c1 N 6 (capacity 1), R2 c2 N 25 (capacity 20); q 13, residual 3:
    # shares 0.14 and 2.86 -> R1 5, R2 8 (original sizes 6 and 25 would give R1 6, R2 7).
    fr = _loss_only(m, "K3", [(1, "A8-Small", 6, 1), (2, "A8-Small", 25, 1)])
    got = _n(m.allocate(fr, 13, 0), "K3", "loss")
    assert got == {(1, "A8-Small"): 5, (2, "A8-Small"): 8}, \
        f"P4 residual weights: residual must follow remaining capacity x mean weight, not original size; got {got}"
    # Mean design weight, not unit count: M1 c1 N 10 dw 2 (weight 10), M2 c2 N 10 dw 1 (weight 5); q 14, residual 4:
    # shares 2.67 and 1.33 -> M1 8, M2 6 (counts alone would give 7 and 7).
    fr = _loss_only(m, "K3", [(1, "A8-Big", 10, 2), (2, "A8-Big", 10, 1)])
    got = _n(m.allocate(fr, 14, 0), "K3", "loss")
    assert got == {(1, "A8-Big"): 8, (2, "A8-Big"): 6}, \
        f"P4 residual weights: residual must weight capacity by the original mean design weight; got {got}"


def test_p4_minimum_step_assigns_min_n_5_first():
    m = _api("P4 minimum step", "allocate", "RuleFrames", "Unit")
    fr, _ = _fixture(m, "cycle")
    got = _n(m.allocate(fr, 14, 0), "K3", "loss")
    assert got == {(1, "A8-Small"): 3, (1, "A8-Big"): 5, (2, "A8-Small"): 5, (2, "A7-Boss"): 1}, \
        f"P4 minimum step: a quota equal to the minimum total gives every stratum min(N, 5); got {got}"


def test_p4_cycling_follows_design_weighted_size_then_copy_and_cell():
    m = _api("P4 cycling", "allocate", "RuleFrames", "Unit")
    fr, cap = _fixture(m, "cycle")
    want = {6: {(1, "A8-Small"): 2, (1, "A8-Big"): 2, (2, "A8-Small"): 1, (2, "A7-Boss"): 1},
            11: {(1, "A8-Small"): 3, (1, "A8-Big"): 4, (2, "A8-Small"): 3, (2, "A7-Boss"): 1},
            13: {(1, "A8-Small"): 3, (1, "A8-Big"): 5, (2, "A8-Small"): 4, (2, "A7-Boss"): 1}}
    for q, w in want.items():
        got = _n(m.allocate(fr, q, 0), "K3", "loss")
        assert got == w, f"P4 cycling: q {q}: one per stratum per cycle by descending design-weighted size " \
                         f"(ties copy, then cell), up to min(N, 5); got {got}"


def test_p4_rule_quotas_equal_shares_numeric_rule_order():
    m = _api("P4 rule quotas", "allocate", "RuleFrames", "Unit")
    fr = {r: m.RuleFrames(loss=_units(m, r, 1, "A8-Small", "loss", 20, 1, 0), clear=[], winner=[])
          for r in ("K10", "K2")}
    a = m.allocate(fr, 7, 0)
    assert a.loss_quota == {"K2": 4, "K10": 3}, \
        f"P4 rule quotas: the remainder goes in numeric rule-id order (K2 before K10); got {a.loss_quota}"
    fr = {"K1": m.RuleFrames(loss=_units(m, "K1", 1, "A8-Small", "loss", 30, 1, 0), clear=[], winner=[]),
          "K12": m.RuleFrames(loss=_units(m, "K12", 1, "A8-Small", "loss", 2, 1, 0), clear=[], winner=[])}
    a = m.allocate(fr, 20, 0)
    assert a.loss_quota == {"K1": 18, "K12": 2}, \
        f"P4 rule quotas: slots a frame cannot use are redistributed; got {a.loss_quota}"
    a = m.allocate(fr, 600, 0)
    assert a.loss_quota == {"K1": 30, "K12": 2}, f"P4 rule quotas: frames used up before the cap; got {a.loss_quota}"


def test_r1_redistribution_restarts_in_rule_order():
    """Reading R1 alone: K1 1, K2/K3/K4 20 each, cap 10. Round 1: 2 each, remainder 2 to K1 (capped at 1) and K2:
    1, 3, 2, 2. Round 2 restarts: 2 unused slots, remainders to K2 and K3: 1, 4, 3, 2."""
    m = _api("R1 redistribution order", "allocate", "RuleFrames", "Unit")
    fr = {r: m.RuleFrames(loss=_units(m, r, 1, "A8-Small", "loss", n, 1, 0), clear=[], winner=[])
          for r, n in (("K1", 1), ("K2", 20), ("K3", 20), ("K4", 20))}
    a = m.allocate(fr, 10, 0)
    assert a.loss_quota == {"K1": 1, "K2": 4, "K3": 3, "K4": 2}, \
        f"R1 redistribution order: each redistribution round restarts in rule-id order; got {a.loss_quota}"


# ------------------------------------------------------------------------------------------------ 5. encoding
def test_p5_unit_key_and_hash_are_the_a4_literal():
    m = _api("P5 A4 encoding", "Unit")
    u = m.Unit(rule="K12", copy=3, deal=980607, target="A8-Boss", label="clear", design_weight=1.0)
    lit = "round32-phase2-v1:K12:3:980607:A8-Boss:clear"
    assert u.key == lit, f"P5 A4 encoding: key {u.key!r} is not {lit!r}"
    assert u.hash == _sha(lit), "P5 A4 encoding: hash is not the SHA-256 hex digest of the ASCII key"
    assert u.stratum == (3, "A8-Boss"), "P5 A4 encoding: stratum is not (copy, target)"


def test_p5_real_frames_use_the_a4_encoding():
    m = _api("P5 real encoding", "frames")
    bad = set()
    for r, f in _real_frames(m).items():
        for frame in ("loss", "clear", "winner"):
            for u in getattr(f, frame):
                if not (isinstance(u.copy, int) and isinstance(u.deal, int)):
                    bad.add(f"{r} {frame}: copy or deal is not an int")
                if u.rule != r or u.key != _key(u) or not KEY_RE.match(u.key) or u.hash != _sha(u.key):
                    bad.add(f"{r} {frame}: a key is not the A4 literal")
                if u.label != ("loss" if frame == "loss" else "clear"):
                    bad.add(f"{r} {frame}: wrong label")
                if (frame == "winner") != (u.target == "A8-Boss" and frame != "loss"):
                    bad.add(f"{r} {frame}: winner units must be exactly the A8-Boss clear units")
                if u.design_weight not in (1.0, 2.0):
                    bad.add(f"{r} {frame}: design weight is not sample.tsv's 1 or 2")
    assert not bad, "P5 real encoding: " + "; ".join(sorted(bad))


# ------------------------------------------------------------------------------------------------ 6. determinism
_RUN = """
import csv, gzip, hashlib, json, sys
sys.path.insert(0, sys.argv[1] + "/scripts")
import round32_p2_alloc as m
res = json.load(gzip.open(sys.argv[2], "rt"))
rows = list(csv.DictReader(open(sys.argv[3], newline=""), delimiter="\\t"))
fr = m.frames(res, rows)
a = m.allocate(fr)
s = m.shrink(fr, 0.5)
print(hashlib.sha256((json.dumps(a.log) + json.dumps(s.log)).encode()).hexdigest())
"""


def test_p6_logs_are_byte_identical_across_processes():
    _api("P6 determinism", "frames", "allocate", "shrink")
    out = []
    for seed in ("1", "2"):
        env = dict(os.environ, PYTHONHASHSEED=seed)
        p = subprocess.run([sys.executable, "-c", _RUN, str(ROOT), str(RESULT), str(SAMPLE)], env=env,
                           capture_output=True, text=True, timeout=600)
        assert p.returncode == 0, f"P6 determinism: the allocation run failed: {p.stderr[-2000:]}"
        out.append(p.stdout.strip())
    assert out[0] == out[1], "P6 determinism: logs (json.dumps, unsorted keys) differ between two processes"


def test_p6_log_holds_every_quota_and_probability():
    m = _api("P6 log content", "frames", "allocate")
    a = _real_alloc(m)
    log = json.loads(json.dumps(a.log))
    bad = []
    if log.get("caps") != {"loss": 600, "clear": 600}:
        bad.append("caps")
    for r in a.loss_quota:
        e = log.get("rules", {}).get(r, {})
        want = {"loss": a.loss_quota[r], "clear": a.clear_quota[r], "reserve_m": a.reserve[r][0],
                "reserve_M": a.reserve[r][1], "ordinary": a.ordinary_quota[r]}
        if any(e.get(k) != v for k, v in want.items()):
            bad.append(f"rules {r}")
    logged = {}
    for e in log.get("strata", []):
        logged[(e["rule"], e["frame"], None if e["copy"] is None else (e["copy"], e["target"]))] = \
            (e["N"], e["n"], e["p"])
    want = {k: (s.N, s.n, s.p) for k, s in a.strata.items()}
    if logged != want or len(log.get("strata", [])) != len(want):
        bad.append("strata (one entry per stratum with N, n, p)")
    assert not bad, "P6 log content: the log does not match the allocation in " + ", ".join(bad)


# ------------------------------------------------------------------------------------------------ 7. shrink
def test_p7_shrink_uses_equal_caps_valid_and_monotone():
    m = _api("P7 shrink", "frames", "allocate", "shrink")
    fr = _real_frames(m)
    prev = None
    for f, c in ((0.25, 150), (0.5, 300), (0.75, 450), (0.9, 540)):
        a = m.shrink(fr, f)
        assert (a.loss_cap, a.clear_cap) == (c, c), f"P7 shrink: fraction {f} should give equal caps {c}"
        bad = _validity(fr, a)
        assert not bad, f"P7 shrink: fraction {f}: " + "; ".join(bad)
        assert _digest(a.log) == _digest(m.allocate(fr, c, c).log), \
            f"P7 shrink: fraction {f} does not equal allocate at the same equal caps"
        cur = {r: (a.loss_quota[r], a.clear_quota[r], a.reserve[r][0]) for r in fr}
        if prev:
            mono = all(x <= y for r in fr for x, y in zip(prev[r], cur[r]))
            assert mono, f"P7 shrink: a rule quota fell when the cap rose to {c}"
        prev = cur


def test_r5_shrink_rounds_the_cap_down():
    m = _api("R5 shrink floor", "frames", "shrink")
    a = m.shrink(_real_frames(m), 0.123)
    assert (a.loss_cap, a.clear_cap) == (73, 73), "R5 shrink floor: 600 x 0.123 = 73.8 should give caps 73"
