"""Round 32 Phase 2 stage 2b, review round 3 (the last): red tests for Sol r3's two named probes
(`notes/decisions/rust_port/round32/p2_stage2b_r3_tests_brief.md`).

Source: `notes/decisions/advisor/round32_p2s2b_code_review_sol_r3.md` (estimator PASS, table PASS, loader FIX) and its
probes (`notes/decisions/rust_port/round32/facts/p2s2b_cr_sol3/probes.py`; outputs `embedded_charge_type.txt` and
`unrepresentable_timing_integer_early.txt`). Code under test: `scripts/round32_p2_load.py` (`check_ledger_prefix`) and
`scripts/round32_p2_estimate.py` (`_pilot`) at `52a6bdbec`.

1. `embedded_charge_type` (L9, calls 45 and 55; the FIX). The loader compares the archived ledger prefix's row at
   `charge.index` with the D log's embedded charge row by Python equality, so `true == 1` and `1.0 == 1` pass. Red
   members change one value in the embedded row to a different JSON type that Python still calls equal, and rebind the
   run binding's copy of the D log (Sol's `sync`); one more member makes the same change on the archived side, with
   the prefix's length and digest restamped. Guards: the genuine archives load, and so does the embedded row with its
   keys in another order (canonical JSON sorts keys).
2. `unrepresentable_timing_integer` (pre-existing estimator edge). A JSON timing integer of `10**400` makes
   `math.isfinite` raise `OverflowError` in `_pilot`. Red members: that value beside a valid 64 s row, alone, and
   negated. Each must be skipped as an unusable timing, as false, NaN and infinity already are. Guard: the integer 64
   still prices the pilot at 64 s.

Data. Synthetic only, never a run folder. The loader members use the r2 suite's genuine dispatcher fixture (`built`,
`_reader`, `_sync`, `_rejects`, `_loads` from `tests/test_round32_p2_stage2b_r2.py`, as `test_round32_p2_stage2b_a9_extra.py`
does): a real timing launch through `round32_p2_dispatch.main` with process doubles, the D log from
`round32_p2_dlog.write_dlog`, and a run launch through `dispatch.main`. Every load runs with launch-host state trapped.
The estimator members use `tests/test_round32_p2_stage2b.py`'s `base_world`.

Run: `TMPDIR=$PWD/jobs/round32_p2_stage2b_r3_tests/tmpdir taskset -c 4,5 ~/.cache/jdvenvs/py-rust023/bin/python -m
pytest tests/test_round32_p2_stage2b_r3.py --basetemp jobs/round32_p2_stage2b_r3_tests/tmp` (Linux, 2 cores).
"""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / "tests", ROOT / "scripts"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import round32_capture as rc  # noqa: E402
import round32_p2_estimate as estimator  # noqa: E402
import test_round32_p2_stage2b as sf  # noqa: E402
import test_round32_p2_stage2b_r2 as r2  # noqa: E402
from test_round32_p2_stage2b_r2 import built  # noqa: E402,F401  (module fixture: the genuine variants)

CHARGED = ("full", "receipt_shortfall")          # the genuine variants whose D log embeds a timing charge row


# ------------------------------------------------------------------------------------------------ L9 embedded_charge_type
def _set(path: tuple, value):
    def edit(row: dict) -> None:
        d = row
        for k in path[:-1]:
            d = d[k]
        d[path[-1]] = value
    return edit


EMBEDDED = {                                      # one JSON type change each; Python equality still holds
    "settings.workers true for 1 (Sol's probe)": _set(("settings", "workers"), True),
    "settings.workers 1.0 for 1": _set(("settings", "workers"), 1.0),
    "settings.D 32.0 for 32 (nested, elsewhere)": _set(("settings", "D"), 32.0),
    "wall_seconds 20 for 20.0": _set(("wall_seconds",), 20),
}


def _typed_pair(r, edit) -> tuple[dict, dict]:
    """(archived row at the charge index, the embedded row after `edit`), with the construction checked: the two are
    equal under Python equality and differ as canonical JSON."""
    archived = r2._prefix_rows(r)[r.dlog["charge"]["index"]]                    # noqa: SLF001
    assert archived == r.dlog["charge"]["row"], "test construction: the genuine embedded row is the archived row"
    row = copy.deepcopy(r.dlog["charge"]["row"])
    edit(row)
    assert row == archived, "test construction: the edit must keep Python equality"
    assert rc.canon(row) != rc.canon(archived), "test construction: the edit must change the canonical JSON"
    return archived, row


@pytest.mark.parametrize("variant", CHARGED)
@pytest.mark.parametrize("member", list(EMBEDDED))
def test_embedded_charge_type(built, tmp_path, variant, member):  # noqa: F811
    """L9. Required: "Compare the indexed archived row and embedded row as canonical JSON, or use equivalently
    type-sensitive structural equality. Keep the existing length, digest, row-index and charge-replay checks."

    Probe `embedded_charge_type`: the embedded charge row's `settings.workers` becomes JSON true where the archived row
    has integer 1; the run binding's D log is rebound; the archived bytes, digest and receipt are untouched. `load`
    must refuse it (ValueError)."""
    g = built(variant)
    assert g.dlog["receipt"] is not None and g.dlog["charge"] is not None, f"test construction: {variant}"
    r = r2._reader(g, tmp_path, "typed")                                        # noqa: SLF001
    _, row = _typed_pair(r, EMBEDDED[member])
    log = copy.deepcopy(r.dlog)
    log["charge"]["row"] = row
    r2._sync(r, log)                                                            # noqa: SLF001
    got = r2._rejects(r)                                                        # noqa: SLF001
    assert got is None, f"{variant}, {member}: {got}; want a ValueError (the embedded charge row's JSON differs " \
                        f"from the archived row at index {log['charge']['index']})"


@pytest.mark.parametrize("variant", CHARGED)
def test_embedded_charge_type_archived_side(built, tmp_path, variant):  # noqa: F811
    """L9, the same mismatch on the archived side: the prefix's charge row carries `settings.workers` true, with the
    snapshot's bytes and digest restamped (`_restamp`); the embedded row keeps integer 1. `load` must refuse it."""
    g = built(variant)
    r = r2._reader(g, tmp_path, "archived")                                     # noqa: SLF001
    i = r.dlog["charge"]["index"]
    rows = r2._prefix_rows(r)                                                   # noqa: SLF001
    archived, row = _typed_pair(r, EMBEDDED["settings.workers true for 1 (Sol's probe)"])
    rows[i] = row                                                               # the typed row goes to the archive
    log = copy.deepcopy(r.dlog)
    r2._restamp(r, rows, log)                                                   # noqa: SLF001
    assert log["charge"]["row"] == archived and rc.canon(log["charge"]["row"]) != rc.canon(rows[i])
    r2._sync(r, log)                                                            # noqa: SLF001
    got = r2._rejects(r)                                                        # noqa: SLF001
    assert got is None, f"{variant}, archived true for embedded 1: {got}; want a ValueError"


@pytest.mark.parametrize("variant", ("full", "shrink", "receipt_shortfall"))
def test_guard_genuine_archive_loads(built, tmp_path, variant):  # noqa: F811
    """Guard (the review's positive control): the genuine archive and its embedded charge row load, unedited and
    with the embedded row's keys (top level and `settings`) in reverse order, which canonical JSON does not see."""
    g = built(variant)
    bad: list = []
    r2._loads(r2._reader(g, tmp_path, "genuine"), f"{variant}, genuine", bad)   # noqa: SLF001
    r = r2._reader(g, tmp_path, "reordered")                                    # noqa: SLF001
    log = copy.deepcopy(r.dlog)
    row = log["charge"]["row"]
    row["settings"] = dict(reversed(list(row["settings"].items())))
    log["charge"]["row"] = dict(reversed(list(row.items())))
    assert rc.canon(log["charge"]["row"]) == rc.canon(r.dlog["charge"]["row"])
    assert list(log["charge"]["row"]) != list(r.dlog["charge"]["row"]), "test construction: key order changed"
    r2._sync(r, log)                                                            # noqa: SLF001
    r2._loads(r, f"{variant}, embedded keys reordered", bad)                    # noqa: SLF001
    assert not bad, bad


# ------------------------------------------------------------------------------------------------ unrepresentable timing
def _pilot_cost(values: list) -> dict:
    """K1's `pilot_cost` for the base world with one bound-host run-mode row per value, all for its first finished
    unit. Values round-trip through JSON, as a timing source read from disk would (Sol's probe)."""
    out, allocation, phase1 = sf.base_world().build()
    phase1["qualifying"] = {"K1": 100}
    unit = out["exit"]["finished"][0]
    base = {"unit": unit, "host": "mac", "mode": "run", "status": "ok"}
    out["timing"] = json.loads(json.dumps({"host": "mac", "worker_count": 2,
                                           "workers": [dict(base, active_seconds=v) for v in values]}))
    return estimator.estimate(out, allocation, phase1)["rules"]["K1"]["pilot_cost"]


def test_unrepresentable_timing_integer():
    """Pre-existing estimator edge (Sol r3): "A JSON timing integer of `10**400` raises `OverflowError` in the
    estimator's float finiteness test." Required (brief item 2): such a value is not a usable timing, as false, NaN
    and infinity already are, and the estimate completes.

    Probe: a 64 s row, then a second row for the same unit with `active_seconds` 10**400; `pilot_cost` must equal the
    64 s row's alone. Members: 10**400 alone and -10**400 alone give the `pilot_cost` of a false timing (no subtotal).
    Guard: the integer 64 alone prices the pilot at a 64 s mean."""
    bad, n = [], 0

    def cost(values):
        try:
            return _pilot_cost(values), None
        except Exception as e:  # noqa: BLE001
            return None, f"{type(e).__name__}: {e}"

    n += 1
    guard, err = cost([64])
    if err or guard["subtotal"] is None or guard["inputs"]["mean_active_seconds"] != 64:
        bad.append(f"guard: integer 64 gives no 64 s subtotal: {err or guard}")
    unusable, err = cost([False])
    assert err is None and unusable["subtotal"] is None, f"test construction: a false timing prices: {unusable}"
    for label, values, want in (("probe: 64 then 10**400", [64, 10**400], guard),
                                ("10**400 alone", [10**400], unusable),
                                ("-10**400 alone", [-10**400], unusable)):
        n += 1
        got, err = cost(values)
        if err:
            bad.append(f"{label}: the estimate does not complete ({err})")
        elif got != want:
            bad.append(f"{label}: pilot_cost {got}, want {want}")
    r2._report("unrepresentable_timing_integer", bad, n, "timing integers too large for a float")  # noqa: SLF001
