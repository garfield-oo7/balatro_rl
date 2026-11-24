"""Gate switch for the jackdaw Rust port (Stage 2 council round 1, Opus C1).

With JRU_GATE=1, a skipped test in a `test_rs_*.py` file, or in test_fast_enumeration.py, is reported as a failure. A
skipped comparison is not evidence of equality (Stage 1, Sol), and the port's data-backed tests skip when their tmpfs
data or the 42404f6 venv is absent. Gate runs set JRU_GATE=1; everyday runs may leave it unset and see skips as skips.
"""
from __future__ import annotations

import os
from pathlib import Path

import pytest

_GATED = ("test_rs_", "test_fast_enumeration")


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    rep = outcome.get_result()
    if os.environ.get("JRU_GATE") != "1" or not rep.skipped:
        return
    if not Path(str(item.fspath)).name.startswith(_GATED):
        return
    rep.outcome = "failed"
    reason = rep.longrepr[2] if isinstance(rep.longrepr, tuple) and len(rep.longrepr) == 3 else rep.longrepr
    rep.longrepr = f"JRU_GATE=1: skipped gate test counts as a failure ({reason})"


def pytest_configure(config):
    config.addinivalue_line("markers", "mac_only: needs real macOS (the coordinator runs it on the Mac); skipped "
                                       "elsewhere")


def pytest_runtest_setup(item):
    import sys
    if item.get_closest_marker("mac_only") is not None and sys.platform != "darwin":
        pytest.skip("mac_only: needs real macOS; run it on the Mac")
