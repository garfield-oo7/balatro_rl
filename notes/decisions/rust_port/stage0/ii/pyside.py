"""Prototype helper (Stage 0 item ii): load the upstream b347a14 exporter/importer against jackdaw 42404f6
(run with ~/.cache/jdvenvs/py-42404f6/bin/python). Only read-only use of the copied upstream files."""
from __future__ import annotations
import importlib.util, sys, types
from pathlib import Path

UP = Path(__file__).resolve().parent.parent / "upstream_b347a14"
SCRIPTS = Path.home() / ".t3/worktrees/balatro_rl/pre-rust-port/scripts"


def _load(name: str, file: str):
    spec = importlib.util.spec_from_file_location(name, UP / file)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


for pkg in ("tests", "tests.parity"):
    sys.modules.setdefault(pkg, types.ModuleType(pkg))
py_export = _load("tests.parity.py_export", "py_export.py")
py_import = _load("tests.parity.py_import", "py_import.py")
canon = _load("tests.parity.canon", "canon.py")
