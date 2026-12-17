"""G7 (notes/decisions/upstream/jackdaw_130/plan.md section 3): the jackdaw revision the crate names is the one it is
built from. `JACKDAW_SHA` is typed by hand in py.rs and the public_view digest does not hash native/third_party, so an
engine change that edits none of our files would otherwise pass unnoticed. v3_eval and a native --resume compare it
with the manifest; these tests tie it to the fetch script, the clone and the loaded module."""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CLONE = ROOT / "native" / "third_party" / "jackdaw"


def source_sha() -> str:
    return re.search(r'const JACKDAW_SHA: &str = "([0-9a-f]{40})"',
                     (ROOT / "native/crates/balatro_native/src/py.rs").read_text()).group(1)


def test_py_rs_names_the_commit_the_fetch_script_clones():
    assert re.search(r"^SHA=([0-9a-f]{40})$", (ROOT / "native/fetch_jackdaw.sh").read_text(), re.M).group(1) == source_sha()


def test_the_clone_is_at_jackdaw_sha_and_clean():
    if not (CLONE / ".git").exists():
        pytest.skip(f"no jackdaw clone at {CLONE} (native/fetch_jackdaw.sh makes it)")
    git = lambda *a: subprocess.run(["git", "-C", str(CLONE), *a], capture_output=True, text=True, check=True).stdout  # noqa: E731
    assert git("rev-parse", "HEAD").strip() == source_sha()
    assert git("status", "--porcelain") == ""


def test_the_loaded_module_was_built_from_this_source():
    bn = pytest.importorskip("balatro_native")
    assert bn.JACKDAW_SHA == source_sha()
