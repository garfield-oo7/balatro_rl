"""Round 32 Phase 2 full-cap manifest writer (Sol r1 "Writer acceptance properties": full-cap manifest, M2 provenance;
the W1 interface of `tests/test_round32_p2_writers.py`).

    write_units(phase1_result, out, *, sample_rows, docs_of, gate, check=round32_p2_alloc.check_roster) -> UNITS

Recomputes the frozen full-cap allocation, `allocate(frames(phase1_result, sample_rows))` at caps 600 and 600, and
stops (ValueError, nothing written) when `check(allocation)` lists a difference: Phase 2 then stops before timing.
Each work unit (`round32_p2_dispatch.work_units`) takes its first point from the one game of its rule's roster window
with the unit's copy and deal (M2 provenance: the frozen `first` key [step, order, kind]); a game listed twice, or
missing, gives no first point. Its capture documents are `docs_of(copy, deal)` (None when missing). Every work unit is
prepared (`round32_p2_dispatch.build_units`) before the list is written; a refusal is kept as a refused row. `out`
receives the list as JSON, atomically (the file `round32_p2_dispatch.py --units` reads).

The caller wires `phase1_result`, `sample_rows` and `docs_of` to the accepted Phase 1 result, `lists/sample.tsv` and
the accepted capture documents. This module opens no file of its own except `out`.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import round32_p2_alloc as alloc
import round32_p2_dispatch as dispatch


def first_keys(phase1_result: dict) -> dict[tuple, list]:
    """{(rule, copy, deal): [first key or None, ...]} over every rule's roster window (one entry per listed game)."""
    out: dict[tuple, list] = {}
    for row in phase1_result["table"]:
        for w in row["windows"]:
            if not w["roster"]:
                continue
            for g in w["games"]:
                out.setdefault((row["rule"], int(g["copy"]), int(g["deal"])), []).append(g.get("first"))
    return out


def _write_json(out: Path, doc) -> None:
    out = Path(out)
    tmp = out.with_name(f".{out.name}.{os.getpid()}.tmp")
    with open(tmp, "w") as f:
        json.dump(doc, f)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, out)


def write_units(phase1_result: dict, out, *, sample_rows: list[dict], docs_of, gate: str,
                check=alloc.check_roster) -> list[dict]:
    """The full-cap UNITS (module docstring)."""
    allocation = alloc.allocate(alloc.frames(phase1_result, sample_rows), alloc.CAP, alloc.CAP)
    if diffs := check(allocation):
        raise ValueError("the full-cap allocation does not reproduce the frozen roster: " + "; ".join(diffs[:8]))
    firsts = first_keys(phase1_result)

    def first_of(rule: str, copy_: int, deal: int):
        hits = firsts.get((rule, int(copy_), int(deal)), [])
        return list(hits[0]) if len(hits) == 1 and isinstance(hits[0], (list, tuple)) else None
    rows = dispatch.build_units(allocation, docs_of, first_of, gate)
    _write_json(out, rows)
    return rows
