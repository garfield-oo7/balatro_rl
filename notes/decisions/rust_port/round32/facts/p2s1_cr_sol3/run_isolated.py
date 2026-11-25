"""Test-only runner for Sol's r3 probes (gate r3 route ruling Q1, Opus seat text, binding).

    .venvs/py-rust023/bin/python -B notes/decisions/rust_port/round32/facts/p2s1_cr_sol3/run_isolated.py [NAME ...]

Imports `probe.py` unchanged as a module and calls each function in `PROBES` in order. Each call runs with the gate's
claim registry (`gate._claims_root`, the r3 tests' K0 seam) replaced by a fresh folder,
`tempfile.mkdtemp(prefix=f"claims-{name}-{uuid4().hex}-")` in this folder, shared by every run inside that probe (a
copy probe's source and destination OUTs, a retry or repair probe's two attempts). `stale_dependency_cache_moved`
runs in its own subprocess, which this runner does not reach; it keeps its path-keyed empty-OUT claim. Prints GREEN
or RED per probe in `probe.py`'s format and exits nonzero on any RED. Only the standard library is imported before
`probe`, so the gate loads in the same order as in a direct `python -B probe.py` run.
"""
import hashlib
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import probe  # noqa: E402  (unchanged; its import loads the gate)


def main(names) -> int:
    print(f"probe.py sha256 {hashlib.sha256((HERE / 'probe.py').read_bytes()).hexdigest()}", file=sys.stderr)
    failures = []
    for fn in probe.PROBES:
        name = fn.__name__
        if names and name not in names:
            continue
        root = Path(tempfile.mkdtemp(prefix=f"claims-{name}-{uuid4().hex}-", dir=HERE))
        try:
            with patch.object(probe.gate, "_claims_root", lambda root=root: root):
                fn()
        except Exception as e:  # noqa: BLE001 (probe.py's own reporting)
            failures.append(name)
            print(f"RED {name}: {type(e).__name__}: {e}", flush=True)
        else:
            print(f"GREEN {name}", flush=True)
    return int(bool(failures))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
