"""Round 32 Phase 2 stage 2a, review round 1: red tests for the two writers not yet built, from Sol r1's "Writer
acceptance properties" (`notes/decisions/advisor/round32_p2s2a_code_review_sol_r1.md`; brief
`notes/decisions/rust_port/round32/p2_stage2a_r1_tests_brief.md`).

Data. A synthetic Phase 1 result (the shape `round32_p2_alloc.frames` reads: {"table": [{"rule", "windows": [{"roster",
"games": [{"copy", "deal", "blocked", "exists", "first", "possible_first", "anchors"}]}]}]}) with synthetic sample rows,
and synthetic accepted capture documents: the writer-shaped documents of `tests/test_round32_p2_stage2a.py`
(`_capture_docs`, built from a Round 24 exit) relabeled to each game's copy and deal. No Phase 1 or Phase 2 run path and
no Phase 1 result file is opened (a firewall raises).

Interfaces (this header binds the builder; fitted to `round32_p2_dispatch.build_units` and `choose_D`):

W1 `scripts/round32_p2_units.py`:
   `write_units(phase1_result, out, *, sample_rows, docs_of, gate, check=round32_p2_alloc.check_roster) -> UNITS`
   - Recomputes the frozen full-cap allocation, `allocate(frames(phase1_result, sample_rows))` at caps 600 and 600,
     and calls `check(allocation)`. A non-empty difference list raises ValueError and writes nothing (Phase 2 stops
     before timing). `check` is injectable so synthetic results can stand in; its default is the roster check.
   - For each work unit (`round32_p2_dispatch.work_units`), the first point is the `first` key of the one game in that
     rule's roster window with the unit's copy and deal (M2 provenance), and the capture documents are
     `docs_of(copy, deal)` (None when missing). It prepares every work unit (`prepare`, through `build_units`'s
     loaders) before returning.
   - UNITS is the dispatcher's UNITS.json list, one row per work unit in the frozen order (smallest selected unit hash,
     then numeric rule id): `build_units`' row {"unit", "rule", "hash", "copy", "deal", "firing", "units", "ok",
     "reason", "public", "descriptor"} plus "first" (the frozen first key used, or None). A missing capture, a first key
     with no decision row or with two, documents of another copy-deal, or a failed join is a refused row
     ("reconstruction gap", "public" and "descriptor" None); a refused row is never dropped. An ok row's descriptor
     cells are the distinct targets of its selected units, and its "units" hold no unit key twice.
   - `out` receives the same list as JSON (the file `round32_p2_dispatch.py --units` reads).

W2 `scripts/round32_p2_dlog.py`:
   `write_dlog(receipt, ledger, allocation, *, frames, units, units_of, cap_seconds, workers, out, units_out) -> DLOG`
   - `receipt`: the timing receipt (dict), or None when timing found no passing unit. `ledger`: the host's
     LEDGER.jsonl path. `allocation`: the frozen full-cap allocation; it must equal `allocate(frames)` (log and
     weights), else ValueError. `units`: the full-cap UNITS (W1); their work units and order must equal
     `work_units(allocation)`, else ValueError. `units_of(allocation) -> UNITS`: prepares an allocation's work units
     (the builder wires it to `build_units` with the loaders); called only on a shrink. `cap_seconds`: the hard cap.
     `workers`: the scoring worker count.
   - The receipt must pass `check_receipt(receipt, workers)`, name this host (`socket.gethostname()`) and
     `round32_p2_dispatch.implementation()`, and its "units" must be exactly the first 20 ok rows of `units` in order
     (all ok rows if fewer); otherwise ValueError. A None receipt while some row is ok is ValueError; with no ok row it
     gives a shortfall DLOG (D None, "shortfall" true) and no `units_out`.
   - remaining = `cap_seconds` - the sum of every ledger row's wall_seconds (timing, run, interrupted and failed
     launches alike). D, caps and forecast come from `choose_D(receipt, remaining, workers, frames)`. At the full caps
     the scoring UNITS are `units`; on a shrink to cap c they are `units_of(allocate(frames, c, c))` (every newly
     selected anchor prepared, refusals kept).
   - Writes the scoring UNITS to `units_out` (JSON list) and DLOG to `out` (JSON), each atomically, before any scoring
     launch, and returns DLOG.

DLOG (written by W2; `_run` scores only under a D log that verifies, and refuses otherwise, spawning nothing):
   {"D", "loss_cap", "clear_cap", "work_units", "forecast_seconds", "shortfall", "workers", "host",
    "remaining_cap_seconds" (choose_D's keys), "cap_seconds",
    "receipt": the receipt verbatim, "receipt_sha256": sha256 of `round32_capture.canon(receipt)`,
    "allocation": {"log": scoring allocation.log, "weights": scoring allocation.weights},
    "allocation_sha256": sha256 of canon of that object,
    "timing_units_sha256": sha256 of canon(full-cap UNITS), "units_sha256": sha256 of canon(scoring UNITS in dispatch
    order), "order": [scoring unit names in dispatch order], "zero_strata": [entries of the scoring allocation log's
    "strata" with n == 0],
    "ledger": {"path": the resolved ledger path, "rows", "bytes", "sha256": of the ledger's bytes when written,
               "charged_seconds"},
    "implementation": `round32_p2_dispatch.implementation()`}
   `work_units` counts every allocated work unit, refusals included, and the forecast uses that count. `_run`
   verifies: host and workers; D in (256, 128, 64, 32) and no shortfall; `check_receipt`, the receipt digest and its
   implementation equal to `implementation()` and to "implementation"; the units digest, order and count against the
   units it was given; the allocation digest and the caps against the embedded allocation; the ledger path and that
   the current ledger starts with the recorded bytes. On resume the binding also holds the D log, so a changed receipt,
   ledger, allocation, caps, worker count or implementation refuses and inherits no finished unit.

Run: `~/.cache/jdvenvs/py-rust023/bin/python -m pytest tests/test_round32_p2_writers.py --basetemp
jobs/round32_p2_stage2a_r1_tests/tmp` (Linux, at most 4 cores).
"""
from __future__ import annotations

import copy
import functools
import hashlib
import importlib
import inspect
import json
import math
import os
import socket
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / "tests", ROOT / "scripts"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import round32_capture as rc  # noqa: E402
import round32_p2_alloc as alloc  # noqa: E402
import round32_p2_dispatch as dispatch  # noqa: E402
import test_round32_p2_stage2a as cases  # noqa: E402

GAP = "reconstruction gap"
TIMING = 20

# ------------------------------------------------------------------------------------------------ firewall
FORBIDDEN = (os.path.join("runs", "round32_phase1"), os.path.join("runs", "round32_phase2"), "phase1_result_v2.json")
_GUARD = {"on": False}


def _audit(event, args):
    if not _GUARD["on"] or event not in ("open", "os.listdir", "os.scandir") or not args:
        return
    p = args[0]
    if not isinstance(p, (str, bytes, os.PathLike)):
        return
    s = os.fsdecode(p)
    if any(f in s for f in FORBIDDEN):
        raise PermissionError(f"writers firewall: a test opened the Phase 1 or Phase 2 path {s}")


sys.addaudithook(_audit)


@pytest.fixture(autouse=True)
def _firewall():
    _GUARD["on"] = True
    try:
        yield
    finally:
        _GUARD["on"] = False


def _report(name: str, bad: list, n: int, what: str) -> None:
    assert not bad, f"{name}: {what}: {len(bad)} of {n}; first {bad[:4]}"


def _writer(module: str, name: str):
    try:
        m = importlib.import_module(module)
    except Exception as e:  # noqa: BLE001
        pytest.fail(f"scripts/{module}.py cannot be imported ({type(e).__name__}: {e}); the writer {name} is not "
                    "built", pytrace=False)
    if not hasattr(m, name):
        pytest.fail(f"{module} lacks {name}", pytrace=False)
    return getattr(m, name)


# ------------------------------------------------------------------------------------------------ synthetic inputs
@functools.lru_cache(maxsize=None)
def _capture_cached():
    return cases._capture_docs()


def _base():
    """(docs, (copy, deal), firing) of the writer-shaped capture documents."""
    cases._need_dev()
    docs = copy.deepcopy(_capture_cached()[0])
    return docs, (int(docs["records"]["copy"]), int(docs["records"]["deal"])), docs["records"]["rr_firings"][0]


def _key(row: dict) -> list:
    return [row["step"], row["order"], row["kind"]]


def _games(n: int, ncopy: int = 3, first=None) -> list[tuple]:
    docs, _, _ = _base()
    f = first or _key(docs["records"]["decisions"][0])
    return [(1 + i % ncopy, 960000 + i, list(f)) for i in range(n)]


def _phase1(games: list[tuple], rule: str = "K2", anchor: int = 18) -> dict:
    return {"table": [{"rule": rule, "windows": [{"roster": True, "games": [
        {"copy": c, "deal": d, "blocked": False, "exists": True, "first": None if f is None else list(f),
         "possible_first": [] if f is None else [list(f)], "anchors": [anchor]} for c, d, f in games]}]}]}


def _sample(games: list[tuple], weight: str = "2") -> list[dict]:
    return [{"copy": str(c), "deal": str(d), "won": "0", "end_cell": "A7_Boss", "design_weight": weight}
            for c, d, _ in games]


def _docs_for(c: int, d: int, edit=None) -> dict:
    docs, base, _ = _base()
    out = cases._relabel(docs, base, (c, d))
    if edit:
        edit(out)
    return out


def _loader(games: list[tuple], missing=(), edits=None):
    edits = edits or {}
    cache = {}

    def docs_of(c, d):
        if (c, d) in missing:
            return None
        if (c, d) not in cache:
            cache[(c, d)] = _docs_for(c, d, edits.get((c, d)))
        return copy.deepcopy(cache[(c, d)])
    return docs_of


def _frozen_order(games: list[tuple], weight: str = "2") -> list[dict]:
    return dispatch.work_units(alloc.allocate(alloc.frames(_phase1(games), _sample(games, weight))))


def _write_units(tmp: Path, games, docs_of, *, check=None, name="units.json", weight="2"):
    write_units = _writer("round32_p2_units", "write_units")
    out = tmp / name
    rows = write_units(_phase1(games), out, sample_rows=_sample(games, weight), docs_of=docs_of, gate="pass",
                       check=check or (lambda a: []))
    return rows, out


def _sha(v) -> str:
    return hashlib.sha256(rc.canon(v).encode()).hexdigest()


def _receipt(names: list[str], *, wall: float = 20.0, workers: int = 1, **over) -> dict:
    per = {u: wall / max(1, len(names)) for u in names}
    r = {"complete": True, "D": 32, "banks": ["A", "B"], "workers": workers, "host": socket.gethostname(),
         "units": list(names), "active_seconds": per, "sum_active_seconds": sum(per.values()), "wall_seconds": wall,
         "implementation": dispatch.implementation()}
    r.update(over)
    return r


def _ledger(path: Path, rows: list[dict]) -> Path:
    path.write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in rows))
    return path


def _first20(rows: list[dict]) -> list[str]:
    return [r["unit"] for r in rows if r["ok"]][:TIMING]


def _flip(docs: dict, step: int, kind: str) -> None:
    """Relabel the decision row at `step` (and its artifact keys) as kind `kind`."""
    for r in docs["records"]["decisions"]:
        if r["step"] == step:
            r["kind"] = kind
            r.pop("rr_k", None)
            for part in ("public", "hidden"):
                docs[part]["records"][r["public_ref"]]["key"][4] = kind


# ------------------------------------------------------------------------------------------------ W1: full-cap manifest
def test_units_recompute_the_full_cap_allocation_and_check_the_roster(tmp_path):
    """Writer "Full-cap manifest". Required: "Recompute the frozen full-cap allocation and check the roster
    reproduction, including K1 and K9 strata." `write_units` hands `check` the allocation at caps 600 and 600
    recomputed from the Phase 1 result; a difference raises ValueError and writes nothing; the default check is
    `round32_p2_alloc.check_roster` (which covers K1's and K9's 15 strata); an exposed game with no settled first
    point (the allocator's ValueError) writes nothing."""
    write_units = _writer("round32_p2_units", "write_units")
    games = _games(3)
    seen, bad, n = [], [], 0
    _write_units(tmp_path, games, _loader(games), check=lambda a: seen.append(a) or [])
    want = alloc.allocate(alloc.frames(_phase1(games), _sample(games)))
    n += 1
    if len(seen) != 1 or (seen[0].loss_cap, seen[0].clear_cap) != (600, 600) or \
            rc.canon(seen[0].log) != rc.canon(want.log):
        bad.append(f"check saw {len(seen)} allocations, not the recomputed full-cap one")
    n += 1
    try:
        _write_units(tmp_path, games, _loader(games), check=lambda a: ["K1 loss: roster 5, got 4"], name="diff.json")
        bad.append("a roster difference did not stop the writer")
    except ValueError:
        pass
    if (tmp_path / "diff.json").exists():
        bad.append("a roster difference still wrote the manifest")
    n += 1
    if inspect.signature(write_units).parameters.get("check", None) is None or \
            inspect.signature(write_units).parameters["check"].default is not alloc.check_roster:
        bad.append("the default check is not round32_p2_alloc.check_roster")
    n += 1
    unsettled = games[:2] + [(games[2][0], games[2][1], None)]
    try:
        _write_units(tmp_path, unsettled, _loader(unsettled), name="unsettled.json")
        bad.append("an exposed game with no first point did not stop the writer")
    except ValueError:
        pass
    if (tmp_path / "unsettled.json").exists():
        bad.append("an exposed game with no first point still wrote the manifest")
    _report("W1", bad, n, "full-cap allocation or roster-check problems")


def test_units_one_row_per_work_unit_in_frozen_order_with_refusals_kept(tmp_path):
    """Writer "Full-cap manifest". Required: "For every selected unit key, match exactly one group with the right rule,
    copy, deal and first point. Share the simulation across its distinct selected targets. Sort by the minimum
    selected hash across labels, then numeric rule id. Keep every refusal and zero-allocation stratum in accounting.
    Test missing captures, missing and duplicate first points, mismatched copy-deals ..." Eight games: one with no
    capture documents, one whose first key names no decision row, one whose first key names two rows, one handed
    another game's documents. UNITS has one row per work unit in the frozen order with the unit's identity; those
    four are refused "reconstruction gap" rows with no worker input; the others are ok with their first key and their
    distinct targets as cells; `out` holds the same list."""
    games = _games(8)
    (c0, d0, _), (c1, d1, _), (c2, d2, _), (c3, d3, _) = games[:4]
    games[1] = (c1, d1, [999, 0, "a"])

    def two_rows(docs):
        extra = copy.deepcopy(docs["records"]["decisions"][0])
        extra["row"] = len(docs["records"]["decisions"])
        docs["records"]["decisions"].append(extra)
    other = _docs_for(c3, d3 + 50)
    docs_of = _loader(games, missing={(c0, d0)}, edits={(c2, d2): two_rows})
    loader = lambda c, d: copy.deepcopy(other) if (c, d) == (c3, d3) else docs_of(c, d)     # noqa: E731
    rows, out = _write_units(tmp_path, games, loader)
    order = _frozen_order(games)
    refused = {(c0, d0), (c1, d1), (c2, d2), (c3, d3)}
    first = {(c, d): f for c, d, f in games}
    bad, n = [], 0
    if [(r["rule"], r["copy"], r["deal"], sorted(r["units"])) for r in rows] != \
            [(w["rule"], w["copy"], w["deal"], sorted(w["units"])) for w in order]:
        bad.append("rows are not one per work unit in the frozen order")
    for r in rows:
        n += 1
        k = (r["copy"], r["deal"])
        if k in refused:
            if r["ok"] or r["reason"] != GAP or r["public"] is not None or r["descriptor"] is not None:
                bad.append(f"{k}: ok {r['ok']}, reason {r['reason']!r}; want a refused gap row")
            continue
        cells = sorted({u.split(":")[4] for u in r["units"]}, key=alloc.cell_order)
        if not r["ok"] or r.get("first") != first[k] or r["descriptor"].get("cells") != cells or \
                len(set(r["units"])) != len(r["units"]):
            bad.append(f"{k}: ok {r['ok']} ({r['reason']}), first {r.get('first')}, cells "
                       f"{(r['descriptor'] or {}).get('cells')}")
    n += 1
    if json.loads(out.read_text()) != json.loads(json.dumps(rows)):
        bad.append("the written manifest differs from the returned rows")
    _report("W1", bad, n, "manifest rows")


def test_units_duplicate_targets_are_never_scored(tmp_path):
    """Writer "Full-cap manifest". Required: "Test ... duplicate targets." A game listed twice in the rule's roster
    window gives every one of its targets twice. The writer raises ValueError, or keeps that work unit as a refused
    row; it never writes an ok row whose units repeat a key. The other games' rows stay ok."""
    games = _games(4)
    dup = games + [games[0]]
    bad, n = [], 1
    try:
        rows, _ = _write_units(tmp_path, dup, _loader(games))
    except ValueError:
        _report("W1", bad, n, "duplicate targets")
        return
    for r in rows:
        n += 1
        repeated = len(set(r["units"])) != len(r["units"])
        if (r["copy"], r["deal"]) == games[0][:2] and r["ok"]:
            bad.append(f"duplicated game scored: units {r['units']}")
        elif repeated and r["ok"]:
            bad.append(f"{r['unit']}: ok with repeated unit keys")
        elif (r["copy"], r["deal"]) != games[0][:2] and not r["ok"]:
            bad.append(f"{r['unit']}: an unrelated game refused ({r['reason']})")
    _report("W1", bad, n, "duplicate targets")


# ------------------------------------------------------------------------------------------------ W1: M2 provenance
def test_units_m2_provenance(tmp_path):
    """Writer "M2 provenance". Required: "Resolve the exact frozen first key from the Phase 1 result and the matching
    accepted capture documents. Cover valid and invalid kind (a) exits as well as kind (b) at nonzero count. Use D1's
    corrupt and ambiguous variants. A kind (c) point sends no RR78 decision. No refused anchor can supply a worker
    payload." The kind (a) exit (k = 0) and the kind (b) points (k = 1, 2) are ok with the archived count and decision
    and their own firing key. Kind (a) exits with D1's duplicate artifact, foreign firing key, stop against the reroll
    helper and wrong blob are refused with no payload. A point relabeled kind (c) carries no RR78 facts if ok."""
    docs, _, firing = _base()
    rows = docs["records"]["decisions"]
    games = [(1, 961000 + k, _key(rows[firing["evals"][k]["decision_row"]])) for k in range(3)]
    kind_c = (2, 962000, [rows[2]["step"], rows[2]["order"], "c"])

    def duplicate(d):
        ref = d["records"]["decisions"][0]["public_ref"]
        for p in ("public", "hidden"):
            d[p]["records"].append(copy.deepcopy(d[p]["records"][ref]))

    def foreign(d):
        f = d["records"]["rr_firings"][0]
        key = f["key"].split(":")
        key[1] = str(int(key[1]) + 1)
        f["key"] = d["records"]["decisions"][0]["rr_firing"] = ":".join(key)

    def wrong_step(d):
        d["records"]["rr_firings"][0]["evals"][0]["next"] = "stop:floor"

    def wrong_blob(d):
        r = d["records"]["decisions"][0]
        h = d["public"]["records"][r["public_ref"]]["parts"]["game/dollars"]
        d["public"]["blobs"][h] += 1
    corrupt = {(3, 963000 + i): fn for i, fn in enumerate((duplicate, foreign, wrong_step, wrong_blob))}
    invalid = [(c, d, _key(rows[0])) for c, d in corrupt]
    edits = dict(corrupt)
    edits[kind_c[:2]] = lambda d: _flip(d, rows[2]["step"], "c")
    allg = games + invalid + [kind_c]
    out_rows, _ = _write_units(tmp_path, allg, _loader(allg, edits=edits))
    by = {(r["copy"], r["deal"]): r for r in out_rows}
    bad, n = [], 0
    for k, (c, d, f) in enumerate(games):
        r = by.get((c, d), {})
        n += 1
        ev = firing["evals"][k]
        want = {"rerolls": k, "next": ev["next"], "sell_sid": None, "buy_sid": None}
        desc = r.get("descriptor") or {}
        if not r.get("ok") or r.get("first") != f or desc.get("rr78") != want or \
                desc.get("kind") != ("a" if k == 0 else "b") or r.get("firing") != f"{c}:{d}:" + ":".join(
                    firing["key"].split(":")[2:]):
            bad.append(f"k={k}: ok {r.get('ok')} ({r.get('reason')}), first {r.get('first')}, rr78 {desc.get('rr78')}, "
                       f"firing {r.get('firing')}")
    for (c, d), fn in corrupt.items():
        r = by.get((c, d), {})
        n += 1
        if r.get("ok") or r.get("reason") != GAP:
            bad.append(f"{fn.__name__} exit: ok {r.get('ok')}, reason {r.get('reason')!r}")
    r = by.get(kind_c[:2], {})
    n += 1
    if r.get("ok") and (r.get("descriptor") or {}).get("rr78") is not None:
        bad.append(f"kind (c) point sent RR78 facts {r['descriptor']['rr78']}")
    for r in out_rows:
        n += 1
        if not r["ok"] and (r["public"] is not None or r["descriptor"] is not None):
            bad.append(f"{r['unit']}: refused but carries a worker payload")
    _report("W1", bad, n, "M2 provenance problems")


# ------------------------------------------------------------------------------------------------ W2: timing selection
def _timing_case(tmp: Path):
    """25 games; the 1st and 2nd and the 23rd and 24th in frozen order have no capture: 21 pass."""
    games = _games(25)
    order = _frozen_order(games)
    gone = {(order[i]["copy"], order[i]["deal"]) for i in (0, 1, 22, 23)}
    docs_of = _loader(games, missing=gone)
    rows, _ = _write_units(tmp, games, docs_of)
    frames = alloc.frames(_phase1(games), _sample(games))
    return games, rows, frames, docs_of


def _dlog_call(tmp: Path, receipt, rows, frames, *, ledger_rows=(), cap=1e6, workers=1, units_of=None,
               name="dlog.json", allocation=None):
    write_dlog = _writer("round32_p2_dlog", "write_dlog")
    ledger = _ledger(tmp / f"{name}.ledger.jsonl", list(ledger_rows))
    return write_dlog(receipt, ledger, allocation or alloc.allocate(frames), frames=frames, units=rows,
                      units_of=units_of or (lambda a: pytest.fail("units_of called without a shrink")),
                      cap_seconds=cap, workers=workers, out=tmp / name, units_out=tmp / f"{name}.units.json")


def test_dlog_binds_the_timing_list_to_the_prepared_manifest(tmp_path):
    """Writer "Scorability and timing selection". Required: "Run `prepare` on every full-cap anchor before freezing the
    timing list. Test more than 20 passing units with both early and late refusals. The list is the first 20 passing
    work units in the frozen order, with both banks at D = 32. Verify all slots and positive finite measurements
    against the actual receipt ... No passing anchor gives timing shortfall." With 21 passing of 25 (refusals 1st,
    2nd, 23rd, 24th): every row is prepared, and a receipt of the first 20 passing units is accepted and embedded.
    Refused with ValueError: the first 20 work units (refusals included), 21 passing units, the 20 out of order,
    another host, another implementation, another worker count, a non-finite wall time, an incomplete receipt, D 64,
    and no receipt while units pass. With no passing unit and no receipt, the D log is a shortfall."""
    _, rows, frames, _ = _timing_case(tmp_path)
    bad, n = [], 0
    n += 1
    if any(r["ok"] is None or (r["ok"] and r["descriptor"] is None) for r in rows) or \
            sum(r["ok"] for r in rows) != 21:
        bad.append(f"{sum(bool(r['ok']) for r in rows)} rows prepared ok, want 21")
    good = _first20(rows)
    n += 1
    try:
        dl = _dlog_call(tmp_path, _receipt(good), rows, frames)
        if dl.get("receipt") != _receipt(good) or dl.get("receipt_sha256") != _sha(_receipt(good)):
            bad.append("the accepted receipt is not embedded with its digest")
    except ValueError as e:
        bad.append(f"the first 20 passing units were refused: {e}")
    swapped = [good[1], good[0]] + good[2:]
    for name, receipt in (("first 20 work units", _receipt([r["unit"] for r in rows][:TIMING])),
                          ("21 passing units", _receipt([r["unit"] for r in rows if r["ok"]][:21])),
                          ("out of order", _receipt(swapped)), ("another host", _receipt(good, host="other-host")),
                          ("another implementation", _receipt(good, implementation={"x.py": "0" * 64})),
                          ("another worker count", _receipt(good, workers=2)),
                          ("non-finite wall time", _receipt(good, wall_seconds=math.inf)),
                          ("incomplete", _receipt(good, complete=False)), ("timed at D 64", _receipt(good, D=64)),
                          ("no receipt while units pass", None)):
        n += 1
        try:
            _dlog_call(tmp_path, receipt, rows, frames, name=f"{name.replace(' ', '_')}.json")
            bad.append(f"{name}: accepted")
        except ValueError:
            pass
    none_ok = [dict(r, ok=False, reason=GAP, public=None, descriptor=None) for r in rows]
    n += 1
    try:
        dl = _dlog_call(tmp_path, None, none_ok, frames, name="shortfall.json")
        if not dl.get("shortfall") or dl.get("D") is not None:
            bad.append(f"no passing unit: D {dl.get('D')}, shortfall {dl.get('shortfall')}")
    except ValueError as e:
        bad.append(f"no passing unit: raised {e}")
    _report("W2", bad, n, "timing-list bindings")


# ------------------------------------------------------------------------------------------------ W2: the D log
def test_dlog_logs_caps_forecast_order_quotas_and_zero_strata(tmp_path):
    """Writer "D log and scoring manifest". Required: "Derive remaining cap from the shared host ledger including
    timing and interrupted charges. ... Log the selected caps, forecast, ordered work-unit set, quotas, probabilities
    and every zero-allocation stratum before scoring. ... Set D using all allocated work units including refusals."
    With 21 of 25 passing and a ledger of a complete timing launch, an interrupted timing launch and a failed run
    launch (6 s): the D log's remaining cap is the hard cap less 6 s; D 256 at the full caps; its work units (25,
    refusals included) give the forecast wall x D/32 x 25/20; it embeds the receipt, the full-cap allocation (log
    with quotas and probabilities, weights), the zero-allocation strata, the order and digest of the scoring units,
    the ledger identity and the implementation; `out` and `units_out` hold the D log and the units."""
    _, rows, frames, _ = _timing_case(tmp_path)
    led = [{"mode": "timing", "host": "h", "wall_seconds": 3.0, "status": "complete"},
           {"mode": "timing", "host": "h", "wall_seconds": 2.0, "status": "interrupted"},
           {"mode": "run", "host": "h", "wall_seconds": 1.0, "status": "failed"}]
    receipt = _receipt(_first20(rows))
    dl = _dlog_call(tmp_path, receipt, rows, frames, ledger_rows=led, cap=1000.0)
    a = alloc.allocate(frames)
    adoc = {"log": a.log, "weights": a.weights}
    ledger = tmp_path / "dlog.json.ledger.jsonl"
    want = {"D": 256, "loss_cap": 600, "clear_cap": 600, "work_units": 25, "shortfall": False, "workers": 1,
            "host": socket.gethostname(), "remaining_cap_seconds": 994.0, "cap_seconds": 1000.0,
            "receipt": receipt, "receipt_sha256": _sha(receipt), "allocation_sha256": _sha(adoc),
            "timing_units_sha256": _sha(rows), "units_sha256": _sha(rows), "order": [r["unit"] for r in rows],
            "zero_strata": [s for s in a.log["strata"] if s["n"] == 0],
            "ledger": {"path": str(ledger.resolve()), "rows": 3, "bytes": len(ledger.read_bytes()),
                       "sha256": hashlib.sha256(ledger.read_bytes()).hexdigest(), "charged_seconds": 6.0},
            "implementation": dispatch.implementation()}
    bad = [f"{k}: {dl.get(k)!r}, want {v!r}" for k, v in want.items()
           if json.loads(json.dumps(dl.get(k))) != json.loads(json.dumps(v))]
    if rc.canon(dl.get("allocation")) != rc.canon(adoc):
        bad.append("the embedded allocation is not the full-cap log and weights")
    if dl.get("forecast_seconds") != 20.0 * 256 / 32 * 25 / TIMING:
        bad.append(f"forecast {dl.get('forecast_seconds')!r}, want the cancelled value over 25 work units")
    if json.loads((tmp_path / "dlog.json").read_text()) != json.loads(json.dumps(dl)):
        bad.append("out does not hold the returned D log")
    if json.loads((tmp_path / "dlog.json.units.json").read_text()) != json.loads(json.dumps(rows)):
        bad.append("units_out does not hold the scoring units")
    _report("W2", bad, len(want) + 4, "D log fields")


def test_dlog_shrink_prepares_new_anchors_and_keeps_refusals(tmp_path):
    """Writer "D log and scoring manifest". Required: "On shrink, prepare every newly selected anchor and keep each
    refusal at its allocated weight. Set D using all allocated work units including refusals." and "keep the receipt
    and list fixed through shrink". With 25 games, a 20 s timing batch and 10 s remaining, D = 32 fits only after a
    shrink to the equal cap found by the descending search (computed here with the cancelled forecast): `units_of`
    is called once, with that allocation; the scoring units it returns, refusals included, are `units_out`, the order
    and the work-unit count; the forecast counts them all; the receipt is embedded unchanged; the zero-allocation
    strata are logged."""
    games, rows, frames, docs_of = _timing_case(tmp_path)
    first = {(c, d): f for c, d, f in games}
    receipt = _receipt(_first20(rows))
    expect = None
    for c in range(599, 0, -1):
        a = alloc.allocate(frames, c, c)
        k = len(dispatch.work_units(a))
        if k >= 1 and 20.0 * k / TIMING <= 0.8 * 10.0:
            expect = (c, a, k)
            break
    assert expect, "test construction: no shrink fits"
    c, a, k = expect
    seen = []

    def units_of(allocation):
        seen.append(allocation)
        return dispatch.build_units(allocation, docs_of, lambda r, cc, dd: first[(cc, dd)], "pass")
    dl = _dlog_call(tmp_path, receipt, rows, frames, cap=10.0, units_of=units_of)
    scoring = json.loads((tmp_path / "dlog.json.units.json").read_text()) \
        if (tmp_path / "dlog.json.units.json").exists() else []
    bad = []
    if len(seen) != 1 or rc.canon(seen[0].log) != rc.canon(a.log):
        bad.append(f"units_of saw {len(seen)} allocations, not the cap {c} allocation")
    if (dl.get("D"), dl.get("loss_cap"), dl.get("clear_cap"), dl.get("work_units")) != (32, c, c, k):
        bad.append(f"D {dl.get('D')} caps {dl.get('loss_cap')}/{dl.get('clear_cap')} units {dl.get('work_units')}; "
                   f"want 32, {c}/{c}, {k}")
    if len(scoring) != k or dl.get("order") != [r["unit"] for r in scoring] or \
            dl.get("units_sha256") != _sha(scoring):
        bad.append(f"scoring units {len(scoring)}, order and digest not bound")
    if dl.get("forecast_seconds") != 20.0 * k / TIMING:
        bad.append(f"forecast {dl.get('forecast_seconds')!r} does not count all {k} work units")
    if dl.get("receipt") != receipt or dl.get("timing_units_sha256") != _sha(rows):
        bad.append("the receipt or the timing list changed through the shrink")
    zero = [s for s in a.log["strata"] if s["n"] == 0]
    if json.loads(json.dumps(dl.get("zero_strata"))) != json.loads(json.dumps(zero)) or not zero:
        bad.append(f"zero-allocation strata {dl.get('zero_strata')!r}, want {len(zero)}")
    if not any(not r["ok"] for r in scoring):
        bad.append("no refusal kept among the newly selected anchors (test expects some)")
    _report("W2", bad, 7, "shrink problems")


# ------------------------------------------------------------------------------------------------ W2: binding to the run
def _publish(tok_of):
    def fake(mode, todo, D, *args, **kwargs):
        on_done = kwargs.get("on_done") or next(a for a in args if callable(a))
        calls.append([u["unit"] for u in todo])
        for u in todo:
            on_done(u, tok_of(u, D))
        return "complete", {}
    calls: list = []
    fake.calls = calls
    return fake


def _raw(u: dict, D: int) -> bytes:
    pair = {"token": u["descriptor"]["token"], "status": "ok", "reason": None, "cash_diff": 0,
            "control": {"start_hash": "s", "trace": [], "results": {}, "exit_cash": 1,
                        "flags": {"face_down": False, "refused_rr78": False, "refused_first_action": False,
                                  "refused_recorded": False, "bones_save": False}},
            "treatment": {"start_hash": "s", "trace": [], "results": {}, "exit_cash": 1,
                          "flags": {"face_down": False, "refused_rr78": False, "refused_first_action": False,
                                    "refused_recorded": False, "bones_save": False}}}
    return json.dumps({"token": u["descriptor"]["token"], "pairs": {b: [pair] * D for b in ("A", "B")}}).encode()


def _run(out: Path, dlog_path: Path, units: list, ledger: Path, *, workers: int = 1):
    from types import SimpleNamespace
    args = SimpleNamespace(mode="run", units=None, out=str(out), ledger=str(ledger), workers=workers,
                           cap_seconds=1e6, d_log=str(dlog_path), deny=[], disk_cap_bytes=10 ** 12)
    fake = _publish(_raw)
    (out / "units").mkdir(parents=True, exist_ok=True)
    with patch.object(dispatch, "_launch", fake):
        try:
            dispatch._run(args, dispatch._ordered(copy.deepcopy(units)), out, [], 0, 0)
        except ValueError:
            pass
    return fake.calls


def _restore(out: Path, files: dict) -> None:
    """Put OUT/units back to `files`, so one case's outcome cannot leak into the next."""
    for p in (out / "units").glob("*"):
        if p.name not in files:
            p.unlink()
    for name, raw in files.items():
        (out / "units" / name).write_bytes(raw)


def _status(out: Path):
    p = out / "exit.json"
    return json.loads(p.read_text()).get("status") if p.exists() else None


def _unit_bytes(out: Path) -> dict:
    return {p.name: p.read_bytes() for p in sorted((out / "units").glob("*"))}


def test_dlog_changed_inputs_cannot_authorize_scoring_or_inherit(tmp_path):
    """Writer "D log and scoring manifest". Required: "Verify the receipt's actual host, workers, settings, list, and
    implementation. ... Test that a changed receipt, ledger identity, allocation, caps, worker count, or runtime cannot
    silently authorize scoring or inherit finished files." A run under the written D log publishes its units (positive
    control), and a rerun relaunches nothing. One unit file is then removed, so an accepted rerun would launch it. On
    that OUT, a D log rewritten from a changed receipt or from changed design weights, a D log with edited caps,
    another ledger file, another worker count and another implementation each launch nothing, leave the unit files
    unchanged and do not exit "complete". On a fresh OUT, a D log whose embedded receipt or allocation was edited
    after writing, or whose caps were edited, and another ledger file, launch nothing."""
    games = _games(4)
    rows, _ = _write_units(tmp_path, games, _loader(games))
    frames = alloc.frames(_phase1(games), _sample(games))
    receipt = _receipt(_first20(rows), wall=1.0)
    dl = _dlog_call(tmp_path, receipt, rows, frames, cap=1e6)
    dpath, ledger = tmp_path / "dlog.json", tmp_path / "dlog.json.ledger.jsonl"
    out = tmp_path / "OUT"
    bad, n = [], 2
    first = _run(out, dpath, rows, ledger)
    before = _unit_bytes(out)
    if not first or len(before) != len(rows):
        bad.append(f"positive control: first run launched {first}, published {len(before)} files")
    again = _run(out, dpath, rows, ledger)
    if any(again) or _unit_bytes(out) != before:
        bad.append(f"positive control: a rerun relaunched {again} or changed unit files")
    gone = sorted(before)[0]
    (out / "units" / gone).unlink()                    # an accepted rerun would now launch; a refused one cannot
    before = _unit_bytes(out)
    frames3 = alloc.frames(_phase1(games), _sample(games, weight="3"))

    def rewritten(name, **kw):
        sub = tmp_path / name
        sub.mkdir()
        return _dlog_call(sub, kw.pop("receipt", receipt), rows, kw.pop("frames", frames), cap=1e6, **kw), \
            sub / "dlog.json"
    other_ledger = _ledger(tmp_path / "other.ledger.jsonl", [{"mode": "run", "host": "h", "wall_seconds": 1.0,
                                                              "status": "failed"}])
    edited_caps = tmp_path / "caps.json"
    edited_caps.write_text(json.dumps(dict(dl, loss_cap=599, clear_cap=599)))
    cases_ = [("receipt rewritten", lambda: (rewritten("r", receipt=_receipt(_first20(rows), wall=2.0))[1], ledger, 1)),
              ("design weights rewritten", lambda: (rewritten("w", frames=frames3,
                                                              allocation=alloc.allocate(frames3))[1], ledger, 1)),
              ("caps edited", lambda: (edited_caps, ledger, 1)),
              ("another ledger file", lambda: (dpath, other_ledger, 1)),
              ("another worker count", lambda: (dpath, ledger, 2))]
    for name, make in cases_:
        n += 1
        try:
            dp, led, w = make()
        except ValueError as e:
            bad.append(f"{name}: test construction refused ({e})")
            continue
        calls = _run(out, dp, rows, led, workers=w)
        if any(calls) or _unit_bytes(out) != before or _status(out) == "complete":
            bad.append(f"{name}: launched {calls}, changed unit files or exited complete on the existing OUT")
        _restore(out, before)
    n += 1
    with patch.object(dispatch, "implementation", return_value={"round32_p2_dispatch.py": "0" * 64}):
        calls = _run(out, dpath, rows, ledger)
    if any(calls) or _unit_bytes(out) != before or _status(out) == "complete":
        bad.append(f"another implementation: launched {calls} or exited complete on the existing OUT")
    n += 1
    calls = _run(tmp_path / "FRESH-ledger", dpath, rows, other_ledger)
    if any(calls):
        bad.append(f"another ledger file: a fresh OUT launched {calls}")
    for name, edit in (("embedded receipt edited", lambda d: dict(d, receipt=dict(d["receipt"], wall_seconds=5.0))),
                       ("embedded allocation edited", lambda d: dict(d, allocation=dict(
                           d["allocation"], weights={k: v * 2 for k, v in d["allocation"]["weights"].items()}))),
                       ("caps edited", lambda d: dict(d, loss_cap=599, clear_cap=599))):
        n += 1
        p = tmp_path / f"fresh-{name.replace(' ', '_')}.json"
        p.write_text(json.dumps(edit(dl)))
        calls = _run(tmp_path / f"FRESH-{name.replace(' ', '_')}", p, rows, ledger)
        if any(calls):
            bad.append(f"{name}: a fresh OUT launched {calls}")
    _report("W2", bad, n, "changed inputs that authorized scoring or inherited files")


# ------------------------------------------------------------------------------------------------ descriptor privacy
def _hidden_leaf(docs: dict, ref: int, keeps, tries: int = 40):
    """(part, old digest, changed value) for one leaf of the anchor's hidden record outside the exact list (the Q2
    test's leaf walk), whose change stored under its own digest keeps the verdict (`keeps(docs)`)."""
    tree = docs["hidden"]["records"][ref]["parts"]["tree"]
    exact = set(cases.pm.EXACT_FIELDS)
    full = lambda k, p: "/".join([k, *map(str, p)])                       # noqa: E731
    leaves = [(k, p) for k, h in tree.items() for p in cases._leaf_paths(docs["hidden"]["blobs"][h])
              if not any(full(k, p) == x or full(k, p).startswith(x + "/") for x in exact)]
    for k, p in leaves[::max(1, len(leaves) // tries)]:
        v = copy.deepcopy(docs["hidden"]["blobs"][tree[k]])
        if p:
            parent = v
            for x in p[:-1]:
                parent = parent[x]
            parent[p[-1]] = cases._bump(parent[p[-1]])
        else:
            v = cases._bump(v)
        rekeyed = copy.deepcopy(docs)
        nh = rc.sha(v)
        rekeyed["hidden"]["blobs"][nh] = v
        rekeyed["hidden"]["records"][ref]["parts"]["tree"][k] = nh
        if keeps(rekeyed):
            return k, tree[k], v
    return None


def _stdin_of(unit: dict, tmp: Path) -> bytes | None:
    got = []

    def spawn(u, argv, payload):
        got.append(payload)
        raise ValueError("stop at the worker boundary")
    with patch.object(dispatch, "_Proc", side_effect=spawn):
        try:
            dispatch._launch("timing", [copy.deepcopy(unit)], 32, 1, 10, [], tmp, tmp / "stdin.ledger.jsonl", None)
        except Exception:  # noqa: BLE001
            pass
    return got[0] if got else None


def _strip(payload: bytes):
    job = json.loads(payload)
    job["descriptor"] = {k: v for k, v in job["descriptor"].items() if k != "token"}
    return job


def test_units_descriptor_privacy_at_the_worker_boundary(tmp_path):
    """Writer "Descriptor privacy". Required: "Compare actual serialized stdin, apart from the opaque token, after
    relabeling capture identity and changing hidden leaves that preserve the verdict. Change an exact hidden field
    separately and require refusal before spawn. Test extra nested fields and missing required fields ..." The same
    anchor written under another copy and deal with a verdict-preserving hidden part changed gives the same child
    stdin apart from the token. An exact hidden field changed (joker slots) is a refused row. A UNITS row given an
    extra nested descriptor field, or missing its visit, sends no such stdin (refused before spawn or projected).
    Guard: the written row's stdin carries its public part and descriptor."""
    docs, base, _ = _base()
    row0 = docs["records"]["decisions"][0]
    ref = row0["public_ref"]
    rule = cases._selecting_rule(docs, row0)
    found = _hidden_leaf(docs, ref, lambda d: dispatch.prepare(rule, d, _key(row0), "pass")["ok"])
    leaf = None if found is None else (found[0], found[2])
    assert leaf, "test construction: no verdict-preserving hidden part"

    def hidden_leaf(d):
        k, v = leaf
        nh = rc.sha(v)
        d["hidden"]["blobs"][nh] = v
        d["hidden"]["records"][ref]["parts"]["tree"][k] = nh

    def exact_field(d):
        parts = d["hidden"]["records"][ref]["parts"]["tree"]
        game = copy.deepcopy(d["hidden"]["blobs"][parts["game"]])
        game["joker_slots"] = int(game["joker_slots"]) + 1
        nh = rc.sha(game)
        d["hidden"]["blobs"][nh] = game
        parts["game"] = nh
    f = _key(row0)
    a, b, x = [(1, 964000, f)], [(3, 975000, f)], [(2, 966000, f)]
    rows_a, _ = _write_units(tmp_path, a, _loader(a), name="a.json")
    rows_b, _ = _write_units(tmp_path, b, _loader(b, edits={b[0][:2]: hidden_leaf}), name="b.json")
    rows_x, _ = _write_units(tmp_path, x, _loader(x, edits={x[0][:2]: exact_field}), name="x.json")
    bad, n = [], 4
    sa, sb = _stdin_of(rows_a[0], tmp_path), _stdin_of(rows_b[0], tmp_path)
    if sa is None or json.loads(sa).get("public") != rows_a[0]["public"]:
        bad.append("guard: the written row's public part did not reach stdin")
    if sa is None or sb is None or _strip(sa) != _strip(sb):
        bad.append("relabeled capture identity with a verdict-preserving hidden change changed child stdin")
    if rows_x[0]["ok"] or rows_x[0]["descriptor"] is not None:
        bad.append("an exact hidden field change was not refused before spawn")
    extra = copy.deepcopy(rows_a[0])
    extra["descriptor"]["candidate"]["archive_path"] = "synthetic-source"
    s = _stdin_of(extra, tmp_path)
    if s is not None and b"synthetic-source" in s:
        bad.append("an extra nested descriptor field reached child stdin")
    n += 1
    missing = copy.deepcopy(rows_a[0])
    missing["descriptor"].pop("visit")
    if _stdin_of(missing, tmp_path) is not None:
        bad.append("a descriptor missing its visit was spawned")
    _report("W1", bad, n, "descriptor privacy problems")
