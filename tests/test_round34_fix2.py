"""Round 34 build fix round 2 (round34/fix_brief_r2.md; Sol r2 findings 1-11): one test per property, red before its
fix. Sol's twelve r2 probes (advisor/round34_r2_tests/test_review.py) are mirrored here unchanged in substance. No game
is played; the git tests use scratch repositories with a scratch remote."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

import reevaluate  # noqa: E402
import round33_run as R  # noqa: E402
import round34_check as C  # noqa: E402
import round34_run as D  # noqa: E402
import rust_scripted_shop as S  # noqa: E402
from test_round34_run import (clean, finished, inputs, receipt_doc, receipts, smoke_doc,  # noqa: E402,F401
                              write_real_chunks)

on_linux = pytest.mark.skipif(sys.platform != "linux" or R.host_id() != R.HOST_PINS["linux"],
                              reason="the pinned Linux host (its wheel, /proc)")
needs_models = pytest.mark.skipif(any(C.model_failures(a) for a in C.MODEL_PINS),
                                  reason="needs the six final.zip and manifest.json files in runs/")


# ------------------------------------------------------------------------------------------------ rule 3
def test_every_stage_plays_one_game_per_chunk():
    """The game boundary is the chunk boundary on every stage, so a chunk's check and its timing are one game's."""
    assert {s: st.chunk_games for s, st in D.STAGES.items()} == {s: 1 for s in D.STAGES}
