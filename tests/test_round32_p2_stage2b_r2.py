"""Round 32 Phase 2 stage 2b, review round 2: red tests for Sol r2's findings E7, T2 and L7-L12
(`notes/decisions/rust_port/round32/p2_stage2b_r2_tests_brief.md`).

Source: `notes/decisions/advisor/round32_p2s2b_code_review_sol_r2.md` (verdict FIX on the estimator, the table and the
loader) and its probes (`notes/decisions/rust_port/round32/facts/p2s2b_cr_sol2/probes.py`). Code under test:
`scripts/round32_p2_estimate.py`, `round32_p2_table.py` and `round32_p2_load.py` at stage 2b `e76e126d7`, with the
frozen stage 2a at `cbbffa198`. Left out on purpose: `pilot_refusal_flip` (A8 item 3, amendment A9 in council) and
`invalid_inventory` (Sol keeps `inventory.json` outside score admission).

Each test is named after its probe, quotes the review's required behaviour in its docstring and asserts it as a
property over the probe's example and varied members. A member marked "guard" passes at the review head; it stops a fix
that over-refuses or drops a kept behaviour. Every other member is red at the review head. A test collects every member
before it fails, so its message lists all of them.

Data. Synthetic only, never a run folder. The estimator tests use the worlds of `tests/test_round32_p2_stage2b.py`.
Every loader test reads files the frozen producers wrote (Sol's `genuine` fixture, rebuilt here): a real timing launch
through `round32_p2_dispatch.main` with process doubles (`test_round32_p2_stage2a._exact_timing`), the D log and the
scoring units from `round32_p2_dlog.write_dlog`, and a run launch through `round32_p2_dispatch.main` whose launcher
publishes the stage 2a worker output (`test_round32_p2_stage2a_r1._worker_out`, unsupported on draws 4, 13, 22, 31).
After the build the launch folder (host ledger, timing output, campaign pin) is renamed, and each test copies only the
reader-side files (roster, prepared manifest, scoring units, D log, OUT, ledger prefix) to its own `tmp_path`. Every
load runs with `round32_p2_dispatch.implementation`, `runtime`, `socket.gethostname` and `verify_dlog` patched to
raise, so the reader consults no launch-host state. The probes module is not imported (it writes under
`jobs/p2s2b_cr_sol2/` and installs an audit hook).

New loader input (brief item 2, Sol r2 L9 and call 36):

    load(result, sample, out_dir, units_path, dlog_path, *, ..., ledger_prefix=None)

`ledger_prefix` is the archived prefix of the host ledger as the D log recorded it: the first `dlog["ledger"]["bytes"]`
bytes of the ledger file when `write_dlog` ran. It is given as bytes, or as a path (str or Path) to a file holding
exactly those bytes. The loader
- verifies the prefix's length against `dlog["ledger"]["bytes"]` and its SHA-256 against `dlog["ledger"]["sha256"]`;
- rederives from the prefix bytes (JSON lines, blank lines ignored) the row count (`dlog["ledger"]["rows"]`), the
  charge total (the sum of the rows' `wall_seconds`, `dlog["ledger"]["charged_seconds"]`) and the timing charge row
  (the prefix row at `dlog["charge"]["index"]` equals `dlog["charge"]["row"]`);
- requires it whenever the D log embeds a receipt (a scoring run, or a receipt-backed "no fitting allocation"
  shortfall): a load without it is refused;
- keeps the snapshot's `path` (the source host path) as metadata: it never opens or resolves it.
The no-receipt shortfall form ("no prepared unit") is left out: see "reading needed" in the r2 tests report.

Seam. These tests pass `ledger_prefix` only when `round32_p2_load.load` takes a parameter of that name
(`inspect.signature`), so at the review head every other test fails on the defect it names, not on a TypeError.
`test_ledger_snapshot` reports a load without that parameter as one of its failures.

Run: `~/.cache/jdvenvs/py-rust023/bin/python -m pytest tests/test_round32_p2_stage2b_r2.py --basetemp
jobs/round32_p2_stage2b_r2_tests/tmp` (Linux, at most 4 cores; TMPDIR under the same folder).
"""
from __future__ import annotations

import copy
import gzip
import hashlib
import inspect
import json
import re
import shutil
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / "tests", ROOT / "scripts"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import round32_capture as rc  # noqa: E402
import round32_p2_alloc as alloc  # noqa: E402
import round32_p2_dispatch as dispatch  # noqa: E402
import round32_p2_dlog as dlogmod  # noqa: E402
import round32_p2_estimate as estimator  # noqa: E402
import round32_p2_load as L  # noqa: E402
import round32_p2_table as rule_table  # noqa: E402
import round32_phase1 as p1  # noqa: E402
import test_round32_p2_load as lf  # noqa: E402
import test_round32_p2_stage2a as a2  # noqa: E402
import test_round32_p2_stage2a_r1 as a2r1  # noqa: E402
import test_round32_p2_stage2b as sf  # noqa: E402

GAP = "reconstruction gap"
BOSS = "A8-Boss"
WALL = 20.0                                        # the timing launch's exact wall seconds (Sol's `genuine`)
NORMALIZED = (GAP, "unsupported", "private history", "control lacks RR78")   # A6 item 12's prepared refusals
PREFIX_INPUT = "ledger_prefix" in inspect.signature(L.load).parameters


# ------------------------------------------------------------------------------------------------ helpers
def _report(name: str, bad: list, n: int, what: str) -> None:
    assert not bad, f"{name}: {len(bad)} failures over {n} members ({what}):\n  " + "\n  ".join(bad)


def _read(p: Path):
    return json.loads(p.read_text())


def _write(p: Path, doc) -> None:
    p.write_text(json.dumps(doc))


def _run(world) -> dict:
    out, allocation, phase1 = world.build()
    vouchers = world.voucher_map(out) if world.vouchers is not None else None
    return estimator.estimate(out, allocation, phase1, vouchers)


# ------------------------------------------------------------------------------------------------ the genuine fixture
def _build(root: Path, *, games: int = 1, cap: float = 45.0, no_prepared: bool = False, refuse: str | None = None):
    """Sol's `genuine`: time through `dispatch.main`, write the D log with `write_dlog`, publish through
    `dispatch.main`. `games` K2 late losses at A8-Boss (one work unit each); `refuse` marks the last work unit a
    prepared refusal with that reason; `no_prepared` refuses every row ("reconstruction gap"), so no timing launch
    runs. Returns the reader-side template (folder `root / "reader"`) and the launch-side facts."""
    launch = root / "launch"
    launch.mkdir(parents=True)
    reader = root / "reader"
    reader.mkdir()
    ledger, timing = launch / "ledger.jsonl", launch / "timing"
    gm = lf._games("K2", 500000, games, 23)                                     # noqa: SLF001
    sample = [{"copy": str(g["copy"]), "deal": str(g["deal"]), "won": "0", "end_cell": "A8_Boss",
               "design_weight": "1"} for g in gm]
    conv = lf._conv()                                                           # noqa: SLF001
    samples = L._tsv(sample)                                                    # noqa: SLF001
    result = {"schema": p1.SCHEMA, "inputs": {"conversion_sha256": p1.sha(conv),
                                              "lists": {"sample": hashlib.sha256(samples).hexdigest()}},
              "table": [{"rule": "K2", "coverage_ledger": [],
                         "windows": [{"window": "late", "roster": True, "status": "phase1_pass", "reason": "",
                                      "games": gm, "emax_all": {"lower": 1.0, "upper": 1.0},
                                      "emax_horizon": {"lower": 1.0, "upper": 1.0},
                                      "recurrence": {"certain": 0, "possible_upper_bound": 0},
                                      "winners": {"certain": [], "possible": []}}]}]}
    result["digest"] = p1.sha(result)
    (reader / "roster.md").write_text(f"result digest `{result['digest']}`\n")
    frames = alloc.frames(result, sample)
    full = alloc.allocate(frames)

    def rows_of(allocation):
        rows = a2r1._unit_rows(allocation)                                      # noqa: SLF001
        if no_prepared:
            for row in rows:
                row.update(ok=False, public=None, descriptor=None, reason=GAP)
        if refuse is not None:
            rows[-1].update(ok=False, public=None, descriptor=None, reason=refuse, detail=None)
        return rows

    manifest = rows_of(full)
    prepared, scoring, log, out = (reader / s for s in ("prepared.json", "scoring.json", "dlog.json", "OUT"))
    _write(prepared, manifest)
    receipt = None if no_prepared else a2._exact_timing(manifest, ledger, timing, wall=WALL, cap=cap)  # noqa: SLF001
    dl = dlogmod.write_dlog(receipt, ledger, full, frames=frames, units=manifest, units_of=rows_of, cap_seconds=cap,
                            workers=1, out=log, units_out=scoring)
    data = ledger.read_bytes() if ledger.exists() else b""
    prefix = data[:dl["ledger"]["bytes"]]
    assert hashlib.sha256(prefix).hexdigest() == dl["ledger"]["sha256"], "test construction: ledger prefix"
    if not dl["shortfall"]:
        capped = dl["loss_cap"] != alloc.CAP

        def run_one(mode, todo, D, workers, limit, roots, actual_out, actual_ledger, done, **kw):
            assert mode == "run" and done(todo[0], a2r1._worker_out(a2r1.TOKEN, D))   # noqa: SLF001
            return ("capped" if capped else "complete"), {}

        with patch.object(dispatch, "_launch", run_one):
            dispatch.main(["run", "--units", str(scoring), "--out", str(out), "--ledger", str(ledger), "--workers",
                           "1", "--cap-seconds", str(cap), "--d-log", str(log), *a2._campaign_argv(ledger)])  # noqa: SLF001
    (reader / "ledger_prefix.jsonl").write_bytes(prefix)
    launch.rename(root / "launch-moved")          # the reader side never needs the launch folder
    return SimpleNamespace(root=root, result=result, samples=samples, conv=conv, frames=frames, rows_of=rows_of,
                           dlog=dl, prefix=prefix)


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    """The genuine variants, built once per module: full caps (D 32, cap 600), shrink (cap 10 of 11 games), a
    receipt-backed shortfall (no fitting allocation), a no-prepared-unit shortfall, and a full-cap run with one
    prepared refusal carrying an unrecognized reason."""
    cache: dict = {}

    def get(name: str):
        if name not in cache:
            root = tmp_path_factory.mktemp(f"genuine-{name}")
            kw = {"full": {}, "shrink": {"games": 11, "cap": 44.0}, "receipt_shortfall": {"cap": 40.0},
                  "no_prepared": {"no_prepared": True},
                  "bad_refusal": {"games": 2, "cap": 75.0, "refuse": "unrecognized refusal"}}[name]
            g = _build(root, **kw)
            want = {"full": (False, 600, 32), "shrink": (False, 10, 32), "receipt_shortfall": (True, None, None),
                    "no_prepared": (True, None, None), "bad_refusal": (False, 600, 32)}[name]
            got = (g.dlog["shortfall"], g.dlog["loss_cap"], g.dlog["D"])
            assert got == want, f"test construction: {name} D log {got}, want {want}"
            cache[name] = g
        return cache[name]
    return get


def _reader(g, tmp: Path, label: str = "r") -> SimpleNamespace:
    """A fresh copy of the reader-side files of genuine variant `g` under `tmp / label`."""
    d = tmp / label
    shutil.copytree(g.root / "reader", d)
    return SimpleNamespace(dir=d, result=copy.deepcopy(g.result), samples=g.samples, conv=g.conv, frames=g.frames,
                           rows_of=g.rows_of, roster=d / "roster.md", prepared=d / "prepared.json",
                           scoring=d / "scoring.json", log=d / "dlog.json", out=d / "OUT",
                           prefix_path=d / "ledger_prefix.jsonl", dlog=copy.deepcopy(g.dlog))


_UNSET = object()


def _load(r, *, prefix=_UNSET, **kw):
    """`load` on the reader copy with launch-host state trapped. `prefix`: _UNSET passes the archived prefix file
    (when `load` takes the input), None passes none, other values are passed as given."""
    kw.setdefault("prepared_path", r.prepared)
    kw.setdefault("accepted_implementation", r.dlog["implementation"])
    if prefix is _UNSET:
        prefix = r.prefix_path
    if prefix is not None and PREFIX_INPUT:
        kw["ledger_prefix"] = prefix
    trap = AssertionError("the loader consulted launch-host state")
    with patch.object(dispatch, "implementation", side_effect=trap), \
            patch.object(dispatch, "runtime", side_effect=trap), \
            patch.object(dispatch.socket, "gethostname", side_effect=trap), \
            patch.object(dispatch, "verify_dlog", side_effect=trap):
        return L.load(r.result, r.samples, r.out, r.scoring, r.log, roster_md=r.roster, conversion=r.conv,
                      roster_check=False, **kw)


def _rejects(r, **kw) -> str | None:
    """None when `load` raises ValueError; else what happened (another exception is not a rejection)."""
    try:
        got = _load(r, **kw)
    except ValueError:
        return None
    except Exception as e:  # noqa: BLE001
        return f"{type(e).__name__} instead of ValueError: {e}"
    return "loaded, shortfall verdict" if got.get("shortfall") else "loaded"


def _loads(r, name: str, bad: list, **kw):
    try:
        return _load(r, **kw)
    except Exception as e:  # noqa: BLE001
        bad.append(f"{name}: does not load ({type(e).__name__}: {e})")
        return None


def _sync(r, log: dict) -> None:
    """Write the D log and bind it in the run binding (Sol's `sync`), when OUT exists."""
    _write(r.log, log)
    r.dlog = log
    b = r.out / "binding.json"
    if b.exists():
        binding = _read(b)
        binding.update(d_log=log, cap_seconds=log["cap_seconds"], units=log["units_sha256"],
                       implementation=log["implementation"])
        _write(b, binding)


def _prefix_rows(r) -> list:
    return [json.loads(x) for x in r.prefix_path.read_bytes().decode().splitlines() if x.strip()]


def _restamp(r, rows: list, log: dict) -> None:
    """Rewrite the archived prefix as `rows` (JSON lines) and stamp its length and digest into `log`'s snapshot.
    Inert at the review head (it reads no prefix); keeps an L7, L8 or L10 member independent of L9."""
    data = "".join(json.dumps(x) + "\n" for x in rows).encode()
    r.prefix_path.write_bytes(data)
    log["ledger"].update(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())


def _member(g, tmp: Path, label: str, edit) -> str | None:
    """A fresh reader copy, `edit(r)`, then `_rejects`."""
    r = _reader(g, tmp, label)
    edit(r)
    return _rejects(r)


# ------------------------------------------------------------------------------------------------ E7
def test_pilot_bad_timing():
    """E7. Required: "Use numeric worker timings. ... Reject booleans as timing sources and retain the finite,
    positive numeric guard. The same probe verifies that a valid numeric measurement remains usable."

    Probe `pilot_bad_timing`: the one completed unit's bound-host run-mode row has `active_seconds` true; the pilot
    subtotal is unavailable. Guards: 64.0 and the integer 64 give a subtotal (64 s mean)."""
    bad, n = [], 0
    for s, guard in ((True, False), (64.0, True), (64, True)):
        n += 1
        out, allocation, phase1 = sf.base_world().build()
        phase1["qualifying"] = {"K1": 100}
        name = out["exit"]["finished"][0]
        out["timing"] = {"host": "recorded-mac", "worker_count": 2, "workers": [
            {"unit": name, "host": "recorded-mac", "mode": "run", "status": "ok", "active_seconds": s}]}
        cost = estimator.estimate(out, allocation, phase1)["rules"]["K1"]["pilot_cost"]
        if guard and (cost["subtotal"] is None or cost["inputs"]["mean_active_seconds"] != 64.0):
            bad.append(f"guard: active_seconds {s!r} gives no 64 s subtotal: {cost}")
        if not guard and cost["subtotal"] is not None:
            bad.append(f"probe: active_seconds {s!r} priced as {cost['inputs']['mean_active_seconds']!r} s, "
                       f"subtotal {cost['subtotal']}")
    _report("E7 pilot_bad_timing", bad, n, "boolean worker timings priced as seconds")


# ------------------------------------------------------------------------------------------------ T2
_PAIR = re.compile(r"\[\s*([-+0-9.eE]+)\s*,\s*([-+0-9.eE]+)\s*\]")


def _pairs(text: str) -> list:
    return [(float(a), float(b)) for a, b in _PAIR.findall(text)]


def _shown(iv, pairs: list) -> bool:
    """`iv` appears among the bracketed pairs at the precision shown (6 significant figures or 4 decimals)."""
    return any(all(abs(x - v) <= max(5e-5, 5e-6 * abs(v)) for x, v in zip(p, iv)) for p in pairs)


def _boss_rows(est: dict) -> tuple[str, str]:
    md, _ = rule_table.table(est)
    block = md.split("### K1\n", 1)[1].split("### ", 1)[0]
    lines = block.splitlines()
    header = next(x for x in lines if x.startswith("| Cell |"))
    return header, next(x for x in lines if x.startswith(f"| {BOSS} |"))


def test_auc_interval_table():
    """T2. Required: "Publish both cell AUC bootstrap intervals. Plan 6.4 calls for deal-level intervals. The
    estimator computes an interval for each AUC. ... Add the two labeled interval values to the per-cell output. Use
    the unavailable label when an interval is absent."

    Probe `auc_interval_table`: the roster world with two A8-Boss losses saved gives the cell two different
    nondegenerate intervals (rule [0.75, 1], pooled about [0.9656, 1]); each must appear in the Markdown A8-Boss row as
    a bracketed pair (compared numerically at the shown precision; the label wording is not pinned, but the word
    "interval" must label them in the header or the row). Member: the rule interval removed from the estimate; the
    row then shows the pooled interval and one more "unavailable" than with both present. The TSV is left out
    (reading needed)."""
    bad, n = [], 0
    w = sf._roster_world()                                                       # noqa: SLF001
    boss = [u for u in w.units["K1"]["loss"] if u.target == BOSS]
    for unit in boss[:2]:
        w.set(unit, sf.draws(4, 4))
    est = _run(w)
    c = est["rules"]["K1"]["cells"][BOSS]
    ivs = {k: c[k]["interval"] for k in ("auc_rule", "auc_pooled")}
    assert all(iv and iv[0] < iv[1] for iv in ivs.values()) and ivs["auc_rule"] != ivs["auc_pooled"], \
        f"test construction: intervals {ivs}"
    header, row = _boss_rows(est)
    n += 1
    missing = [f"{k} {iv}" for k, iv in ivs.items() if not _shown(iv, _pairs(row))]
    if missing:
        bad.append(f"probe: the A8-Boss row lacks {missing}: {row}")
    n += 1
    if "interval" not in (header + row).lower():
        bad.append(f"no 'interval' label in the cell table header or row: {header}")
    n += 1
    est2 = copy.deepcopy(est)
    est2["rules"]["K1"]["cells"][BOSS]["auc_rule"]["interval"] = None
    _, row2 = _boss_rows(est2)
    if not _shown(ivs["auc_pooled"], _pairs(row2)) or row2.count(rule_table.NA) != row.count(rule_table.NA) + 1:
        bad.append(f"rule interval absent: want the pooled interval and one more {rule_table.NA!r}: {row2}")
    _report("T2 auc_interval_table", bad, n, "cell AUC bootstrap intervals missing from the Markdown")


# ------------------------------------------------------------------------------------------------ L7
def _nonmaximal(r) -> None:
    """Sol's `nonmaximal_shrink`: the valid cap 10 replaced by cap 9 with its allocation, weights, manifest, exit,
    forecast and binding agreeing, and a false search entry claiming every cap 599-10 allocates 11 units (the frozen
    allocator gives cap 10 ten units, which fit). OUT has no unit files, as on a cap before the first publication."""
    log = copy.deepcopy(r.dlog)
    a9 = alloc.allocate(r.frames, 9, 9)
    rows = dispatch._ordered(r.rows_of(a9))                                     # noqa: SLF001
    log.update(D=32, loss_cap=9, clear_cap=9, forecast_seconds=180 / 11, work_units=9,
               shrink_search=[[cap, 11] for cap in range(599, 9, -1)] + [[9, 9]], units_sha256=rc.sha(rows),
               order=[x["unit"] for x in rows], allocation={"log": a9.log, "weights": a9.weights},
               zero_strata=[s for s in a9.log["strata"] if s["n"] == 0])
    log["allocation_sha256"] = rc.sha(log["allocation"])
    _sync(r, log)
    _write(r.scoring, rows)
    clean = r.dir / "capped"
    clean.mkdir()
    for name in ("binding.json", "inventory.json"):
        (clean / name).write_bytes((r.out / name).read_bytes())
    _write(clean / "exit.json", {"mode": "run", "status": "capped", "finished": [], "missing": log["order"],
                                 "refused": {}, "error": None})
    r.out = clean


def _dlog_edit(fn):
    def edit(r):
        log = copy.deepcopy(r.dlog)
        fn(log)
        _sync(r, log)
    return edit


def test_nonmaximal_shrink(built, tmp_path):
    """L7. Required: "Rerun `choose_D` with the verified frozen frames, receipt, worker count and remaining cap.
    Compare D, caps, count, forecast, disposition, and the complete search. Check `full_work_units` against the
    reproduced full manifest too. Use the same search comparison for a receipt-backed shortfall, which already reruns
    the disposition." (Stage 2a residual call 1: the loader must establish the largest fitting allocation.)

    Probe `nonmaximal_shrink`: cap 9 with a false search (above). Members: the genuine shrink's search with cap 599's
    count raised from 11 to 12 (the cap taken is unchanged); `full_work_units` one above the reproduced full manifest
    on the full-cap log, eleven above it on the shrink; on the receipt-backed shortfall `full_work_units` one above,
    the search's last entry dropped, and one count changed. Guards: the genuine full-cap, shrink and receipt-backed
    shortfall outputs load."""
    full, shrink, short = built("full"), built("shrink"), built("receipt_shortfall")
    bad, n = [], 0
    for label, g in (("full caps", full), ("shrink", shrink), ("receipt shortfall", short)):
        n += 1
        got = _loads(_reader(g, tmp_path, f"guard-{label.replace(' ', '_')}"), f"guard: genuine {label}", bad)
        if got is not None and label == "shrink" and got["allocation"].loss_cap != 10:
            bad.append(f"guard: genuine shrink loads at cap {got['allocation'].loss_cap}, want 10")

    def bump_search(log):
        log["shrink_search"][0][1] += 1

    def bump_full(k):
        return lambda log: log.update(full_work_units=log["full_work_units"] + k)

    def drop_last(log):
        log["shrink_search"].pop()

    def recount(log):
        log["shrink_search"][3][1] += 1
    members = {"probe: cap 9 with a false search (cap 10 fits)": (shrink, _nonmaximal),
               "shrink search: cap 599 counted 12": (shrink, _dlog_edit(bump_search)),
               "full caps: full_work_units + 1": (full, _dlog_edit(bump_full(1))),
               "shrink: full_work_units + 11": (shrink, _dlog_edit(bump_full(11))),
               "receipt shortfall: full_work_units + 1": (short, _dlog_edit(bump_full(1))),
               "receipt shortfall: search's last entry dropped": (short, _dlog_edit(drop_last)),
               "receipt shortfall: one search count changed": (short, _dlog_edit(recount))}
    for i, (label, (g, edit)) in enumerate(members.items()):
        n += 1
        if (got := _member(g, tmp_path, f"m{i}", edit)) is not None:
            bad.append(f"{label}: {got}")
    _report("L7 nonmaximal_shrink", bad, n, "allocations or searches choose_D does not reproduce")


# ------------------------------------------------------------------------------------------------ L8
def _charge_row_edit(fn):
    """Edit the D log's embedded charge row and the same row in the archived prefix (restamped), so only the
    embedded row's binding to the receipt is wrong."""
    def edit(r):
        log = copy.deepcopy(r.dlog)
        fn(log["charge"]["row"])
        rows = _prefix_rows(r)
        rows[log["charge"]["index"]] = log["charge"]["row"]
        _restamp(r, rows, log)
        _sync(r, log)
    return edit


def test_charge_binding(built, tmp_path):
    """L8. Required: "`charge_binding` finds that altered manifest and settings values and a missing manifest field
    all load. Reuse `binding_failure` on the embedded row." (Stage 2a residual call 2: embedded timing provenance.)

    Probe `charge_binding`: on the genuine full-cap log the embedded charge row's `manifest_sha256` is "e" x 64, its
    `settings` are D 64 with two workers, or its `manifest_sha256` is removed. Members: `settings` removed; settings
    banks ["B", "A"]. Each edit is mirrored into the archived prefix (restamped) so a prefix comparison alone cannot
    refuse it. Guard: the genuine output loads."""
    g = built("full")
    bad, n = [], 1
    _loads(_reader(g, tmp_path, "guard"), "guard: genuine full caps", bad)
    members = {"probe: manifest_sha256 altered": lambda row: row.update(manifest_sha256="e" * 64),
               "probe: settings D 64, two workers": lambda row: row.update(settings={"D": 64, "banks": ["A", "B"],
                                                                                    "workers": 2}),
               "probe: manifest_sha256 removed": lambda row: row.pop("manifest_sha256"),
               "settings removed": lambda row: row.pop("settings"),
               "settings banks reversed": lambda row: row.update(settings=dict(row["settings"], banks=["B", "A"]))}
    for i, (label, fn) in enumerate(members.items()):
        n += 1
        if (got := _member(g, tmp_path, f"m{i}", _charge_row_edit(fn))) is not None:
            bad.append(f"{label}: {got}")
    _report("L8 charge_binding", bad, n, "embedded charge rows that do not bind the receipt's manifest and settings")


def test_ledger_path(built, tmp_path):
    """L8. Required: "`ledger_path` changes the receipt's named ledger and recomputes its digest. Match that recorded
    path to the snapshot's recorded path without resolving it on the reader."

    Probe `ledger_path`: the receipt's `charge.ledger` gets ".other" appended (receipt digest recomputed). Members: the
    snapshot's `path` gets ".other" instead; the receipt-backed shortfall with the receipt's path changed. Guards: the
    genuine full-cap output loads with its launch folder renamed (the recorded path no longer exists on the reader)."""
    full, short = built("full"), built("receipt_shortfall")
    bad, n = [], 1
    _loads(_reader(full, tmp_path, "guard"), "guard: genuine full caps, recorded ledger path absent", bad)

    def receipt_path(log):
        log["receipt"]["charge"]["ledger"] += ".other"
        log["receipt_sha256"] = rc.sha(log["receipt"])

    def snapshot_path(log):
        log["ledger"]["path"] += ".other"
    members = {"probe: receipt's ledger path differs": (full, _dlog_edit(receipt_path)),
               "snapshot's ledger path differs": (full, _dlog_edit(snapshot_path)),
               "receipt shortfall: receipt's ledger path differs": (short, _dlog_edit(receipt_path))}
    for i, (label, (g, edit)) in enumerate(members.items()):
        n += 1
        if (got := _member(g, tmp_path, f"m{i}", edit)) is not None:
            bad.append(f"{label}: {got}")
    _report("L8 ledger_path", bad, n, "receipt and snapshot ledger paths that differ")


def test_runtime_mismatch(built, tmp_path):
    """L8. Required: "`runtime_mismatch` clears the run binding's runtime and still loads. Require the recorded
    runtime and compare the timing and run copies."

    Probe `runtime_mismatch`: the run binding's `runtime` is null. Members: the binding's `runtime` removed; its
    Python version changed; the receipt's (timing) runtime's Python version changed (receipt digest recomputed); the
    receipt's runtime null. Guard: the genuine output, whose two copies agree, loads."""
    g = built("full")
    bad, n = [], 1
    r0 = _reader(g, tmp_path, "guard")
    _loads(r0, "guard: genuine full caps", bad)
    b0 = _read(r0.out / "binding.json")
    assert b0.get("runtime") and b0["runtime"] == r0.dlog["receipt"]["runtime"], \
        "test construction: the genuine run binding's runtime is not the receipt's"

    def binding(fn):
        def edit(r):
            b = _read(r.out / "binding.json")
            fn(b)
            _write(r.out / "binding.json", b)
        return edit

    def receipt(fn):
        def f(log):
            fn(log["receipt"])
            log["receipt_sha256"] = rc.sha(log["receipt"])
        return _dlog_edit(f)
    members = {"probe: binding runtime null": binding(lambda b: b.update(runtime=None)),
               "binding runtime removed": binding(lambda b: b.pop("runtime")),
               "binding runtime python differs": binding(lambda b: b.update(runtime=dict(
                   b["runtime"], python=b["runtime"]["python"] + " (rebuilt)"))),
               "receipt runtime python differs": receipt(lambda x: x.update(runtime=dict(
                   x["runtime"], python=x["runtime"]["python"] + " (rebuilt)"))),
               "receipt runtime null": receipt(lambda x: x.update(runtime=None))}
    for i, (label, edit) in enumerate(members.items()):
        n += 1
        if (got := _member(g, tmp_path, f"m{i}", edit)) is not None:
            bad.append(f"{label}: {got}")
    _report("L8 runtime_mismatch", bad, n, "missing or differing timing and run runtimes")


# ------------------------------------------------------------------------------------------------ L9
def test_ledger_snapshot(built, tmp_path):
    """L9 and call 36. Required: "For the binding ruling's byte-level check, supply the archived ledger prefix as a
    file or bytes, verify its length and digest, and rederive its count, charge total, and timing charge row. Keep
    the source host path as metadata. The accepted D log has no prefix bytes, so this needs a loader input and
    handoff artifact. A structural check alone cannot fulfill the byte-level ruling." Call 36: "CHANGE. ... Add the
    archived byte evidence and replay the snapshot check as in L9." Loader input: `ledger_prefix` (module docstring).

    Probe `ledger_snapshot`: the snapshot claims two rows, zero bytes and digest "0" x 64 while the genuine prefix is
    supplied. Members: no prefix supplied (scoring log and receipt-backed shortfall); one byte of the prefix changed;
    the prefix's last line dropped with the snapshot's bytes and digest restamped; the snapshot's row count raised by
    1 (only the count differs from the prefix); the snapshot's charged seconds
    raised by 1 (hard cap raised by 1 too, so the remaining cap stays the cap less the charges); the prefix's charge
    row given another `out` (restamped). At the review head `load` takes no `ledger_prefix`: that is reported. The
    genuine prefixes are the guards of `test_ledger_snapshot_genuine_prefix`."""
    full, short = built("full"), built("receipt_shortfall")
    bad, n = [], 0
    if not PREFIX_INPUT:
        n += 1
        bad.append("round32_p2_load.load takes no ledger_prefix input")
    for label, g in (("probe: snapshot rows 2, bytes 0, digest 0", full),):
        n += 1
        got = _member(g, tmp_path, "probe", _dlog_edit(lambda log: log["ledger"].update(rows=2, bytes=0,
                                                                                         sha256="0" * 64)))
        if got is not None:
            bad.append(f"{label}: {got}")
    for label, g in (("full caps", full), ("receipt shortfall", short)):
        n += 1
        r = _reader(g, tmp_path, f"none-{label.replace(' ', '_')}")
        if (got := _rejects(r, prefix=None)) is not None:
            bad.append(f"{label}: no prefix supplied: {got}")

    def flip(r):
        data = bytearray(r.prefix_path.read_bytes())
        i = data.index(b'"timing"') + 1
        data[i] = ord("T")
        r.prefix_path.write_bytes(bytes(data))

    def drop_line(r):
        log = copy.deepcopy(r.dlog)
        _restamp(r, _prefix_rows(r)[:-1], log)
        _sync(r, log)

    def charged_more(log):
        log["ledger"]["charged_seconds"] += 1.0
        log["cap_seconds"] += 1.0

    def other_out(r):
        log = copy.deepcopy(r.dlog)
        rows = _prefix_rows(r)
        rows[log["charge"]["index"]]["out"] = str(rows[log["charge"]["index"]].get("out")) + ".other"
        _restamp(r, rows, log)
        _sync(r, log)
    members = {"one prefix byte changed": flip, "prefix's last line dropped, snapshot restamped": drop_line,
               "snapshot rows + 1": _dlog_edit(lambda log: log["ledger"].update(rows=log["ledger"]["rows"] + 1)),
               "snapshot charged seconds + 1": _dlog_edit(charged_more),
               "prefix charge row differs from the embedded row": other_out}
    for i, (label, edit) in enumerate(members.items()):
        n += 1
        if (got := _member(full, tmp_path, f"m{i}", edit)) is not None:
            bad.append(f"{label}: {got}")
    _report("L9 ledger_snapshot", bad, n, "ledger snapshots the archived prefix does not prove")


def test_ledger_snapshot_genuine_prefix(built, tmp_path):
    """L9, brief item 2: "Write a synthetic test that the frozen dispatcher's real ledger prefix passes." The archived
    prefix is the first `dlog["ledger"]["bytes"]` bytes of the host ledger the frozen producers wrote (timing launch
    through `dispatch.main`, D log through `write_dlog`); the launch folder is renamed before the load, so the recorded
    source path stays metadata. It loads as a file and as bytes for the full-cap run, the shrink and the receipt-backed
    shortfall. Red at the review head only because `load` takes no `ledger_prefix`."""
    if not PREFIX_INPUT:
        pytest.fail("round32_p2_load.load takes no ledger_prefix input")
    bad, n = [], 0
    for label in ("full", "shrink", "receipt_shortfall"):
        g = built(label)
        assert g.prefix and g.dlog["receipt"] is not None, f"test construction: {label} has no timing charge"
        for kind in ("file", "bytes"):
            n += 1
            r = _reader(g, tmp_path, f"{label}-{kind}")
            _loads(r, f"genuine {label}, prefix as {kind}", bad,
                   prefix=r.prefix_path if kind == "file" else r.prefix_path.read_bytes())
    _report("L9 genuine prefix", bad, n, "genuine archived ledger prefixes refused")


# ------------------------------------------------------------------------------------------------ L10
def test_no_receipt_metadata(built, tmp_path):
    """L10. Required: "`no_receipt_metadata` loads a shortfall with zero `full_work_units` despite its nonempty bound
    manifest and a timing charge row despite the null receipt. Require the reproduced full count, a null charge, and
    an empty cap search in the no-prepared form." Call 37: "ACCEPT the full-cap work-unit count and null receipt digest
    in the no-prepared-unit form. Apply L10 to the remaining writer fields."

    Probe `no_receipt_metadata`: on the genuine no-prepared-unit shortfall, `full_work_units` 0 and the charge
    {"index": 0, "row": {"mode": "timing"}} together. Members, one field each: `full_work_units` 0, one above the
    manifest, removed; the charge row above; a nonempty search [[599, 1]]. Guard: the genuine form gives the shortfall
    verdict."""
    g = built("no_prepared")
    bad, n = [], 1
    got = _loads(_reader(g, tmp_path, "guard"), "guard: genuine no-prepared-unit shortfall", bad)
    if got is not None and got.get("shortfall") is not True:
        bad.append(f"guard: genuine no-prepared-unit shortfall: {got}")
    charge = {"index": 0, "row": {"mode": "timing"}}
    members = {"probe: full_work_units 0 and a charge row": lambda d: d.update(full_work_units=0,
                                                                               charge=copy.deepcopy(charge)),
               "full_work_units 0": lambda d: d.update(full_work_units=0),
               "full_work_units + 1": lambda d: d.update(full_work_units=d["full_work_units"] + 1),
               "full_work_units removed": lambda d: d.pop("full_work_units"),
               "a charge row": lambda d: d.update(charge=copy.deepcopy(charge)),
               "a nonempty cap search": lambda d: d.update(shrink_search=[[599, 1]])}
    for i, (label, fn) in enumerate(members.items()):
        n += 1
        if (got := _member(g, tmp_path, f"m{i}", _dlog_edit(fn))) is not None:
            bad.append(f"{label}: {got}")
    _report("L10 no_receipt_metadata", bad, n, "no-prepared-unit shortfalls off the frozen writer's form")


def test_invalid_refusal_reason(built, tmp_path):
    """L10. Required: "`invalid_refusal_reason` still loads after a prepared refusal is given an unrecognized reason
    and the manifest hash is refreshed. Check prepared refusals against the A6 item 12 normalized reasons before
    trusting the exit map or shortfall disposition." A6 item 12's prepared refusals: "reconstruction gap",
    "unsupported", "private history", "control lacks RR78".

    Probe `invalid_refusal_reason`: the genuine no-prepared-unit shortfall's first manifest row gets the reason
    "unrecognized refusal" (`timing_units_sha256` refreshed). Members: every row's reason the empty string; the first
    row's reason null; a full-cap scoring run whose producer wrote one prepared refusal with "unrecognized refusal"
    (its exit map carries it). Guards: the shortfall loads with each normalized reason on the first row."""
    g, scoring = built("no_prepared"), built("bad_refusal")
    bad, n = [], 0

    def reason(fn):
        def edit(r):
            rows = _read(r.prepared)
            fn(rows)
            _write(r.prepared, rows)
            log = copy.deepcopy(r.dlog)
            log["timing_units_sha256"] = rc.sha(dispatch._ordered(copy.deepcopy(rows)))   # noqa: SLF001
            _sync(r, log)
        return edit
    for i, why in enumerate(NORMALIZED):
        n += 1
        r = _reader(g, tmp_path, f"guard{i}")
        reason(lambda rows, why=why: rows[0].update(reason=why))(r)
        got = _loads(r, f"guard: shortfall with {why!r}", bad)
        if got is not None and got.get("shortfall") is not True:
            bad.append(f"guard: shortfall with {why!r}: {got}")

    def everyone(rows):
        for x in rows:
            x["reason"] = ""
    members = {"probe: shortfall row reason 'unrecognized refusal'":
               (g, reason(lambda rows: rows[0].update(reason="unrecognized refusal"))),
               "shortfall: every row's reason ''": (g, reason(everyone)),
               "shortfall: first row's reason null": (g, reason(lambda rows: rows[0].update(reason=None))),
               "scoring run: producer-written refusal 'unrecognized refusal'": (scoring, lambda r: None)}
    for i, (label, (gg, edit)) in enumerate(members.items()):
        n += 1
        if (got := _member(gg, tmp_path, f"m{i}", edit)) is not None:
            bad.append(f"{label}: {got}")
    _report("L10 invalid_refusal_reason", bad, n, "prepared refusals outside A6 item 12's normalized reasons")


# ------------------------------------------------------------------------------------------------ L11
def _unit_edit(fn):
    """Edit the (one) published unit file of the reader copy."""
    def edit(r):
        name = sorted(_read(r.out / "exit.json")["finished"])[0]
        p = dispatch.unit_path(r.out, name)
        doc = json.loads(gzip.decompress(p.read_bytes()))
        fn(doc)
        p.write_bytes(gzip.compress(json.dumps(doc).encode(), mtime=0))
    return edit


def test_malformed_finished_records(built, tmp_path):
    """L11. Required: "`malformed_finished_records` loads a JSON boolean as draw index 1 and a pair marked
    unsupported with scored cell records. Require integer draw positions and the frozen all-target unsupported form
    when a pair stops. Keep the genuinely unsupported output from the dispatcher valid and missing at full weight."
    The frozen form (`round32_p2_arms` module docstring, A6 item 7): "the pair is unsupported, with every cell of both
    arms unsupported, when either arm stopped".

    Probe `malformed_finished_records` on the genuine published unit: bank A draw 1's `draw` is true; bank A draw 0 is
    marked unsupported ("private history", cash difference null) with its cleared cell records kept. Members: draw 1's
    `draw` is 1.0; bank B draw 0 unsupported with only the control's cells unsupported. Guard: the genuine unit, with
    the dispatcher's unsupported draws (4, 13, 22, 31 of each bank in the frozen form), loads and scores, and the
    estimate records their stop reason ("private history") as a positive missing mass in K2's coverage causes. The
    guard pins that the draws stay valid and count as missing; it does not pin their exact weight."""
    g = built("full")
    bad, n = [], 1
    r = _reader(g, tmp_path, "guard")
    got = _loads(r, "guard: genuine unit with unsupported draws", bad)
    if got is not None:
        doc = next(iter(got["out"]["results"].values()))
        stops = [i for i, p in enumerate(doc["pairs"]["A"]) if p["status"] == "unsupported"]
        assert stops and all(c["outcome"] == "unsupported" for i in stops for arm in ("control", "treatment")
                             for c in doc["pairs"]["A"][i][arm]["results"].values()), \
            "test construction: the genuine unit has no frozen-form unsupported draw"
        try:
            cov = L.score(got)["rules"]["K2"]["coverage"]
            if not any((v.get("causes") or {}).get("private history", 0) > 0 for v in cov.values()):
                bad.append(f"guard: the unsupported draws are not missing mass in K2's coverage causes: {cov}")
        except Exception as e:  # noqa: BLE001
            bad.append(f"guard: the genuine unit does not score ({type(e).__name__}: {e})")

    def position(v):
        return lambda doc: doc["pairs"]["A"][1].update(draw=v)

    def contradictory(doc):
        doc["pairs"]["A"][0].update(status="unsupported", reason="private history", cash_diff=None)

    def one_arm(doc):
        p = doc["pairs"]["B"][0]
        p.update(status="unsupported", reason="private history", cash_diff=None)
        for c in p["control"]["results"]:
            p["control"]["results"][c] = {"outcome": "unsupported", "reason": "private history", "save": False}
    members = {"probe: bank A draw 1 as true": position(True), "bank A draw 1 as 1.0": position(1.0),
               "probe: unsupported pair with scored cells": contradictory,
               "unsupported pair, treatment cells scored": one_arm}
    for i, (label, fn) in enumerate(members.items()):
        n += 1
        if (got := _member(g, tmp_path, f"m{i}", _unit_edit(fn))) is not None:
            bad.append(f"{label}: {got}")
    _report("L11 malformed_finished_records", bad, n, "finished draw records off the schedule or the stop form")


# ------------------------------------------------------------------------------------------------ L12
def test_implementation_digest(built, tmp_path):
    """L12. Required: "`implementation_digest` supplies the same `not-a-digest` value in the run binding, D log and
    receipt. It loads without an explicit accepted identity. Require the SHA-256 digest form used by
    `dispatch.implementation()`, and keep equality to the accepted identity when supplied. Consult no current source
    files." (`implementation()` maps file names to `hashlib.sha256(...).hexdigest()`: 64 lowercase hex digits.)

    Probe `implementation_digest`: {"round32_p2_dispatch.py": "not-a-digest"} in all three places (receipt digest
    recomputed), no accepted identity. Members: a 63-digit digest; 64 non-hex characters; the genuine identity plus one
    file whose value is "not-a-digest". Guards (every load traps `dispatch.implementation`): the genuine identity loads
    with no accepted identity and with it supplied; a different accepted identity is refused."""
    g = built("full")
    bad, n = [], 2
    real = g.dlog["implementation"]
    _loads(_reader(g, tmp_path, "guard-none"), "guard: genuine identity, none accepted", bad,
           accepted_implementation=None)
    _loads(_reader(g, tmp_path, "guard-acc"), "guard: genuine identity accepted", bad, accepted_implementation=real)
    n += 1
    other = {k: "0" * 64 for k in real}
    if (got := _rejects(_reader(g, tmp_path, "guard-other"), accepted_implementation=other)) is not None:
        bad.append(f"guard: another accepted identity: {got}")

    def identity(impl):
        def f(log):
            log["implementation"] = copy.deepcopy(impl)
            log["receipt"]["implementation"] = copy.deepcopy(impl)
            log["receipt_sha256"] = rc.sha(log["receipt"])
        return _dlog_edit(f)
    first = sorted(real)[0]
    members = {"probe: not-a-digest": {"round32_p2_dispatch.py": "not-a-digest"},
               "63 hex digits": {first: real[first][:63]},
               "64 non-hex characters": {first: "g" * 64},
               "genuine identity plus one non-digest": {**real, "extra.py": "not-a-digest"}}
    for i, (label, impl) in enumerate(members.items()):
        n += 1
        r = _reader(g, tmp_path, f"m{i}")
        identity(impl)(r)
        if (got := _rejects(r, accepted_implementation=None)) is not None:
            bad.append(f"{label}: {got}")
    _report("L12 implementation_digest", bad, n, "launch identities that are not SHA-256 digest maps")
