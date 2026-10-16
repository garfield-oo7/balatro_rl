"""Golden observation fixtures, one folder per jackdaw commit (tests/fixtures/<7-char commit>/).

A fixture freezes what a recipe trained on for the simulator it was recorded with: a jackdaw
upgrade changes the game, so the old folder stays as the record of that version and new fixtures
are recorded on purpose (`python tests/test_pure_score.py`, `python tests/test_honest_view.py`).
"""
from __future__ import annotations

import json
from importlib.metadata import distribution
from pathlib import Path

import pytest

FIXTURES = Path(__file__).resolve().parent / "fixtures"


def jackdaw_commit() -> str:
    return json.loads(distribution("jackdaw").read_text("direct_url.json"))["vcs_info"]["commit_id"][:7]


def golden_path(name: str) -> Path:
    return FIXTURES / jackdaw_commit() / f"obs_golden_{name}.npz"


def require(path: Path) -> Path:
    if not path.exists():
        pytest.fail(f"no {path.name} for jackdaw {jackdaw_commit()}: record it on purpose after checking the upgrade "
                    f"(tests/golden.py); recorded versions: {sorted(p.name for p in FIXTURES.iterdir() if p.is_dir())}")
    return path
