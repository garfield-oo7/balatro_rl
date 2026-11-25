"""Round 32 Phase 2 D log writer (Sol r1 "Writer acceptance properties": scorability and timing selection, D log and
scoring manifest; the W2 interface and the DLOG spec of `tests/test_round32_p2_writers.py`).

    write_dlog(receipt, ledger, allocation, *, frames, units, units_of, cap_seconds, workers, out, units_out) -> DLOG
    assemble(core, *, receipt, allocation, timing_units, units, ledger, cap_seconds) -> DLOG

`write_dlog` checks its inputs and sets D:
- `allocation` must be `allocate(frames)` (log and weights) and `units` the full-cap UNITS of its work units in their
  order (`round32_p2_units.write_units`);
- the receipt must pass `check_receipt`, name this host and this code's `implementation()`, and list exactly the first
  20 ok rows of `units` in order (all ok rows if fewer). Before D is chosen it must also identify (Sol r2 D4) the full
  manifest it timed (`units_sha256`, the digest of exactly these `units`), the runtime it was timed under
  (`runtime`, equal to `round32_p2_dispatch.runtime()`), and its completed launch charge on the one pinned host
  ledger (`charge` = {"ledger": the resolved path, "launch": the id its ledger row carries}): `ledger` must be that
  path (a copy elsewhere is refused, ruling 6), and exactly one of its rows must be that launch's complete timing
  charge of the receipt's wall seconds for its units, wherever it sits among later charges, and that row must bind
  the receipt's manifest digest and timing settings (`round32_p2_dispatch.binding_failure`, Sol r3 D4). No receipt
  while a row is ok is refused; with no ok row it gives a shortfall D log and no scoring units;
- the remaining cap is `cap_seconds` less every ledger charge (timing, run, interrupted and failed launches alike);
  D, the caps and the forecast come from `choose_D`; at the full caps the scoring units are `units`, on a shrink to
  cap c they are `units_of(allocate(frames, c, c))` (every newly selected anchor prepared, refusals kept).
It writes the scoring units to `units_out` and the D log to `out`, each atomically, before any scoring launch.

`assemble` binds `choose_D`'s keys (`core`) to the receipt, the scoring allocation, the timing and scoring units and
the ledger as it is now (path, rows, bytes, sha256, charged seconds), with the receipt's charge row ("charge":
{"index", "row"}), the full-cap work-unit count ("full_work_units") and `choose_D`'s shrink search
("shrink_search", empty unless `core` carries it; Sol r3 D5). `round32_p2_dispatch.verify_dlog` checks the
same fields before it scores.

`verify_receipt(receipt, dlog)` is the portable check of a D log's receipt and arithmetic for a reader on another
machine (stage 2b): `round32_p2_dispatch.dlog_failures`, which reads no file and does not compare against the current
host, source tree or ledger. ValueError lists every failure.
"""
from __future__ import annotations

import hashlib
import json
import os
import socket
from pathlib import Path

import round32_capture as rc
import round32_p2_alloc as alloc
import round32_p2_dispatch as dispatch


def _ledger(path) -> dict:
    p = Path(path)
    data = p.read_bytes() if p.exists() else b""
    rows = [json.loads(x) for x in data.decode().splitlines() if x.strip()]
    return {"path": str(p.resolve()), "rows": len(rows), "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
            "charged_seconds": sum(float(r["wall_seconds"]) for r in rows)}


def verify_receipt(receipt, dlog) -> None:
    """The portable receipt and D-log provenance check (module docstring); ValueError on any failure."""
    if why := dispatch.dlog_failures(receipt, dlog):
        raise ValueError("timing receipt or D log refused: " + "; ".join(why))


def _charge(receipt, ledger) -> dict | None:
    """The receipt's charge row on `ledger` as {"index", "row"}, or None (no receipt, or no single charge row)."""
    if not isinstance(receipt, dict):
        return None
    rows = dispatch._jsonl(Path(ledger))                              # noqa: SLF001
    why, i = dispatch.charge_failure(receipt, rows)
    return None if why or i is None else {"index": i, "row": rows[i]}


def assemble(core: dict, *, receipt, allocation, timing_units: list[dict], units: list[dict] | None, ledger,
             cap_seconds: float) -> dict:
    """The DLOG of `core` (choose_D's keys; "remaining_cap_seconds" defaults to `cap_seconds` less the ledger's
    charges) bound to its inputs; `units` are the scoring units in dispatch order (None for a shortfall)."""
    led = _ledger(ledger)
    adoc = {"log": allocation.log, "weights": allocation.weights}
    out = {k: core[k] for k in ("D", "loss_cap", "clear_cap", "work_units", "forecast_seconds", "shortfall", "workers",
                                "host")}
    out["remaining_cap_seconds"] = core.get("remaining_cap_seconds", cap_seconds - led["charged_seconds"])
    out["shrink_search"] = core.get("shrink_search", [])
    out.update({"cap_seconds": cap_seconds, "receipt": receipt, "receipt_sha256": rc.sha(receipt),
                "allocation": adoc, "allocation_sha256": rc.sha(adoc), "timing_units_sha256": rc.sha(timing_units),
                "units_sha256": None if units is None else rc.sha(units),
                "order": [] if units is None else [u["unit"] for u in units],
                "zero_strata": [s for s in allocation.log["strata"] if s["n"] == 0], "ledger": led,
                "implementation": dispatch.implementation(), "charge": _charge(receipt, ledger),
                "full_work_units": len(timing_units)})
    return out


def _write_json(path, doc) -> None:
    p = Path(path)
    tmp = p.with_name(f".{p.name}.{os.getpid()}.tmp")
    with open(tmp, "w") as f:
        json.dump(doc, f)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, p)


def _same_work_units(units: list[dict], allocation) -> bool:
    want = [(w["rule"], w["copy"], w["deal"], w["hash"], sorted(w["units"])) for w in dispatch.work_units(allocation)]
    return [(u["rule"], u["copy"], u["deal"], u["hash"], sorted(u["units"])) for u in units] == want


def write_dlog(receipt, ledger, allocation, *, frames, units: list[dict], units_of, cap_seconds: float, workers: int,
               out, units_out) -> dict:
    """The D log and the scoring units (module docstring)."""
    full = alloc.allocate(frames)
    if rc.canon(full.log) != rc.canon(allocation.log) or rc.canon(full.weights) != rc.canon(allocation.weights):
        raise ValueError("the allocation is not the frozen full-cap allocation of these frames")
    if not _same_work_units(units, allocation):
        raise ValueError("the units are not the full-cap allocation's work units in their frozen order")
    ok = [u["unit"] for u in units if u["ok"]]
    led = _ledger(ledger)
    remaining = cap_seconds - led["charged_seconds"]
    if receipt is None:
        if ok:
            raise ValueError(f"no timing receipt while {len(ok)} work units pass prepare")
        core = {"D": None, "loss_cap": None, "clear_cap": None, "work_units": len(units), "forecast_seconds": None,
                "shortfall": True, "workers": workers, "host": socket.gethostname(),
                "remaining_cap_seconds": remaining}
        dlog = assemble(core, receipt=None, allocation=allocation, timing_units=units, units=None, ledger=ledger,
                        cap_seconds=cap_seconds)
        _write_json(out, dlog)
        return dlog
    dispatch.check_receipt(receipt, workers)
    impl = dispatch.implementation()
    problems = [why for bad, why in (
        (receipt.get("host") != socket.gethostname(), f"receipt host {receipt.get('host')!r}"),
        (receipt.get("implementation") != impl, "receipt implementation differs from this code"),
        (receipt["units"] != ok[:dispatch.TIMING_UNITS], "receipt units are not the first 20 passing work units"),
        (receipt.get("units_sha256") != rc.sha(units), "the receipt did not time this full-cap manifest"),
        (receipt.get("runtime") != dispatch.runtime(), "the receipt was timed under another runtime"),
        ((receipt.get("charge") or {}).get("ledger") != os.path.realpath(str(ledger)),
         "the ledger is not the receipt's pinned host ledger")) if bad]
    if not problems:
        rows = dispatch._jsonl(Path(ledger))                                        # noqa: SLF001
        why, i = dispatch.charge_failure(receipt, rows)
        if why or (why := dispatch.binding_failure(receipt, rows[i])):
            problems.append(why)
    if problems:
        raise ValueError("timing receipt refused: " + "; ".join(problems))
    core = dispatch.choose_D(receipt, remaining, workers, frames)
    if core["shortfall"]:
        dlog = assemble(core, receipt=receipt, allocation=allocation, timing_units=units, units=None, ledger=ledger,
                        cap_seconds=cap_seconds)
        _write_json(out, dlog)
        return dlog
    if (core["loss_cap"], core["clear_cap"]) == (alloc.CAP, alloc.CAP):
        scoring_alloc, scoring = allocation, units
    else:
        scoring_alloc = alloc.allocate(frames, core["loss_cap"], core["clear_cap"])
        scoring = units_of(scoring_alloc)
        if not _same_work_units(scoring, scoring_alloc):
            raise ValueError("units_of did not return the shrunk allocation's work units in their order")
    scoring = dispatch._ordered(list(scoring))                       # noqa: SLF001
    if core["work_units"] != len(scoring):
        raise ValueError(f"choose_D counted {core['work_units']} work units, the scoring units are {len(scoring)}")
    dlog = assemble(core, receipt=receipt, allocation=scoring_alloc, timing_units=units, units=scoring, ledger=ledger,
                    cap_seconds=cap_seconds)
    _write_json(units_out, scoring)
    _write_json(out, dlog)
    return dlog
