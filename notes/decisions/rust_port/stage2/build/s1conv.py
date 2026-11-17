"""Stage 2 step 10 shim (py-42404f6): load the Stage 1 test-data helpers (`stage1/testdata/common.py`) with the Stage 2
converter (`tests/parity/convert.py`) in place of the pinned prototype (`stage0/convert.py`).

`tests/parity/exporter.py` is imported first, so the module name `convert` is the Stage 2 converter when `common` runs
its own `import convert`. The prototype's `py_state_to_snapshot` is unchanged inside the Stage 2 converter
(`check_convert.py::test_all_mappings_off_is_the_pinned_prototype`), so `common`'s other uses are unaffected; its
`snap_of` (the prototype call, no mappings) is replaced by `snap(gs, hist)`: the Stage 2 converter with every mapping
and the run history. Used by s1cases_py.py, s1fixtures_py.py and s0vi_py.py (copies of the Stage 1 / Stage 0 case
writers with only the converter call and the history changed; `copy_diff_10.txt` lists every changed line)."""
from __future__ import annotations

import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
sys.path[:0] = [str(ROOT / "tests" / "parity")]
import exporter as X  # noqa: E402  (first: `convert` = tests/parity/convert.py)
import convert as CV  # noqa: E402

assert Path(CV.__file__).resolve() == (ROOT / "tests" / "parity" / "convert.py").resolve(), CV.__file__
sys.path.insert(0, str(ROOT / "notes" / "decisions" / "rust_port" / "stage1" / "testdata"))
import common  # noqa: E402

assert common.convert is CV, "common imported the prototype converter"


def snap(gs, hist):
    """The Stage 2 converted state, JSON-safe, as the Stage 2 data files hold it (exporter.snap)."""
    return X.snap(gs, hist)


def _no_prototype(gs):
    raise RuntimeError("common.snap_of (the prototype call) is not used in the Stage 2 re-export")


common.snap_of = _no_prototype
