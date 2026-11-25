"""Round 32 Phase 2 stage 2b, A9 fix child: the L9 duplicate-row check (`round32/p2_stage2b_a9_fix_brief.md`, item 6).

The r2 fix report (decision 2, "L9 replays only part of the frozen snapshot check") found that `check_ledger_prefix`
compares only the prefix row at `charge.index`. The frozen `verify_dlog` also runs `round32_p2_dispatch.charge_failure`
over the ledger rows, so exactly one row may carry the receipt's launch id. A prefix holding a second row with that
launch id, with the snapshot restamped and its rows, charged seconds and hard cap raised to match, still loads.

Members (the r2 suite's genuine fixtures, `tests/test_round32_p2_stage2b_r2.py`):
- red: the full-cap scoring log and the receipt-backed shortfall, each with an exact copy of the charge row appended,
  and with a copy that carries the launch id but runs in run mode;
- guard: the same restamp with an appended row under another launch id still loads, so a refusal comes from the
  launch id and not from the restamp.

Synthetic data only. Run under `jobs/round32_p2_stage2b_a9_fix/` (`--basetemp`, `TMPDIR`), 4 cores at most.
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / "tests", ROOT / "scripts"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import test_round32_p2_stage2b_r2 as r2  # noqa: E402
from test_round32_p2_stage2b_r2 import built  # noqa: E402,F401  (module fixture: the genuine variants)


def _append(r, extra: dict) -> None:
    """Append `extra` to the archived prefix and keep every other check satisfied: the snapshot's bytes and digest
    are restamped, its rows and charged seconds raised, and the hard cap raised by the same seconds so the remaining
    cap stays the hard cap less the recorded charges."""
    log = copy.deepcopy(r.dlog)
    rows = r2._prefix_rows(r)                                                 # noqa: SLF001
    rows.append(extra)
    r2._restamp(r, rows, log)                                                 # noqa: SLF001
    log["ledger"]["rows"] += 1
    log["ledger"]["charged_seconds"] += float(extra["wall_seconds"])
    log["cap_seconds"] += float(extra["wall_seconds"])
    r2._sync(r, log)                                                          # noqa: SLF001


def _charge_copy(r, **edit) -> dict:
    row = copy.deepcopy(r.dlog["charge"]["row"])
    row.update(edit)
    return row


MEMBERS = {
    "exact copy of the charge row": lambda r: _charge_copy(r),
    "run-mode row with the charge's launch id": lambda r: _charge_copy(r, mode="run", out="/synthetic/RUN"),
}


@pytest.mark.parametrize("variant", ["full", "receipt_shortfall"])
@pytest.mark.parametrize("member", list(MEMBERS))
def test_second_row_with_the_receipts_launch_id_is_refused(built, tmp_path, variant, member):  # noqa: F811
    """L9: a prefix with two rows carrying the receipt's launch id does not prove the snapshot; `load` refuses it."""
    g = built(variant)
    assert g.dlog["receipt"] is not None and g.dlog["charge"] is not None, f"test construction: {variant}"
    r = r2._reader(g, tmp_path, "dup")                                       # noqa: SLF001
    _append(r, MEMBERS[member](r))
    got = r2._rejects(r)                                                      # noqa: SLF001
    assert got is None, f"{variant}, {member}: {got}; want a ValueError (two rows carry the receipt's launch id)"


@pytest.mark.parametrize("variant", ["full", "receipt_shortfall"])
def test_guard_another_launch_row_still_loads(built, tmp_path, variant):  # noqa: F811
    """Guard: the same restamp with a row under another launch id loads, so the red members isolate the launch id."""
    g = built(variant)
    r = r2._reader(g, tmp_path, "other")                                     # noqa: SLF001
    _append(r, _charge_copy(r, launch="another-launch", mode="run", out="/synthetic/RUN"))
    bad: list = []
    r2._loads(r, f"{variant}, another launch id", bad)                        # noqa: SLF001
    assert not bad, bad
