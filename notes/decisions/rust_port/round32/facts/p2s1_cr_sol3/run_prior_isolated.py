"""Test-only runner for Sol's r1 and r2 probes after the r3 gate fix (coordinator ruling, 25 Nov 2026, logged).

    .venvs/py-rust023/bin/python -B notes/decisions/rust_port/round32/facts/p2s1_cr_sol3/run_prior_isolated.py

Review r3 G6c (K7) makes `run` refuse a capture path that is not an existing directory. Three earlier probe members
call `run` on a capture folder they never create: r1 `run_once`, r2 `retry_while_running` and r2
`duplicate_freeze_log`. The later reviewed property supersedes that unstated assumption. This runner imports both
probe files unchanged and calls every function in their `PROBES` in order, each with the gate's claim registry
(`gate._claims_root`) replaced by a fresh folder made in this folder (as `run_isolated.py` does). For the three named
members only, it also creates the missing empty `capture` folder inside each temporary folder the probe makes
(`tempfile.TemporaryDirectory` returns the folder with `capture/` in it). Nothing else changes. Prints GREEN or RED per
probe, prefixed with its round, and exits nonzero on any RED.
"""
import contextlib
import importlib.util
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

HERE = Path(__file__).resolve().parent
NEEDS_CAPTURE = {("r1", "run_once"), ("r2", "retry_while_running"), ("r2", "duplicate_freeze_log")}


class _WithCapture(tempfile.TemporaryDirectory):
    """A temporary folder that holds an empty `capture/` folder."""

    def __enter__(self):
        name = super().__enter__()
        (Path(name) / "capture").mkdir()
        return name


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def main() -> int:
    r2 = _load(HERE.parent / "p2s1_cr_sol2" / "probe.py", "probe_r2")   # imports the r1 probe as `probe`
    r1 = sys.modules["probe"]
    assert Path(r1.__file__).resolve() == (HERE.parent / "p2s1_cr_sol1" / "probe.py").resolve(), r1.__file__
    failures = []
    for tag, mod in (("r1", r1), ("r2", r2)):
        for fn in mod.PROBES:
            name = fn.__name__
            root = Path(tempfile.mkdtemp(prefix=f"claims-{tag}-{name}-{uuid4().hex}-", dir=HERE))
            setup = patch.object(tempfile, "TemporaryDirectory", _WithCapture) if (tag, name) in NEEDS_CAPTURE \
                else contextlib.nullcontext()
            try:
                with patch.object(mod.gate, "_claims_root", lambda root=root: root), setup:
                    fn()
            except Exception as e:  # noqa: BLE001 (the probes' own reporting)
                failures.append(name)
                print(f"RED {tag} {name}: {type(e).__name__}: {e}", flush=True)
            else:
                print(f"GREEN {tag} {name}", flush=True)
    return int(bool(failures))


if __name__ == "__main__":
    sys.exit(main())
