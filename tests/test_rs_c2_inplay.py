"""Stage 2 step 12: C in play. The acceptance on the recorded 300-game batches, plus a live smoke and a control.

Data (py-rust023): `notes/decisions/rust_port/stage2/build/c12/c12_run.py` per (env, driver), the Mac batch in
JRU_C2_DATA/c12_mac and the Linux 30-game rerun in JRU_C2_DATA/c12_linux (default JRU_C2_DATA=/tmp/jru/stage2_1113;
commands in stage2/build/notes_11_13.md). Acceptance per config: 300 games on 761001-761300,
score/mismatch_unexplained 0, 0 dead ends, 0 refusals, 0 not_ported; Linux's 30 games equal the Mac's first 30, the
decompressed bytes."""
from __future__ import annotations

import gzip
import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
C12 = ROOT / "notes" / "decisions" / "rust_port" / "stage2" / "build" / "c12"
sys.path.insert(0, str(C12))
import c12_run as C  # noqa: E402

DATA = Path(os.environ.get("JRU_C2_DATA", "/tmp/jru/stage2_1113"))
CFGS = ["lf_B", "lm_B", "ho_B", "dm_B", "ho_D", "dm_D"]
HINT = "run stage2/build/c12/mac_c12.sh (Mac) and c12/linux_c12.sh (Linux), notes_11_13.md Commands"


def recs(path: Path) -> list[dict]:
    with gzip.open(path, "rt") as f:
        return [json.loads(x) for x in f]


def problems(rs: list[dict]) -> list:
    out = []
    for r in rs:
        if r["score_check"].get("mismatch_unexplained", 0):
            out.append((r["seed"], "mismatch_unexplained", r["score_check"]))
        if r["dead_end"]:
            out.append((r["seed"], "dead_end"))
        if str(r["end"]).startswith("refusal") or r["end"] not in ("terminated", "truncated"):
            out.append((r["seed"], "end", r["end"]))
        if r["not_ported"]:
            out.append((r["seed"], "not_ported", r["not_ported"]))
    return out


@pytest.mark.parametrize("cfg", CFGS)
def test_c2_batch_acceptance(cfg):
    p = DATA / "c12_mac" / f"{cfg}.jsonl.gz"
    if not p.exists():
        pytest.skip(f"{p} missing: {HINT}")
    rs = recs(p)
    assert [r["seed"] for r in rs] == list(range(761001, 761301))
    assert problems(rs) == []
    assert sum(r["score_check"]["checks"] for r in rs) >= 1000


@pytest.mark.parametrize("cfg", CFGS)
def test_c2_linux_rerun_equals_mac(cfg):
    m, lin = DATA / "c12_mac" / f"{cfg}.jsonl.gz", DATA / "c12_linux" / f"{cfg}.jsonl.gz"
    if not (m.exists() and lin.exists()):
        pytest.skip(f"{m} or {lin} missing: {HINT}")
    a = gzip.open(lin, "rb").read()
    b = b"".join(gzip.open(m, "rb").read().splitlines(True)[:30])
    assert len(a.splitlines()) == 30 and a == b


def test_c2_control_a_planted_unexplained_mismatch_fails():
    r = {"seed": 761001, "score_check": {"checks": 3, "mismatch_unexplained": 1}, "dead_end": False,
         "end": "terminated", "not_ported": 0}
    assert problems([r])
    assert problems([{**r, "score_check": {"checks": 3}, "end": "refusal:IllegalActionError:x"}])
    assert not problems([{**r, "score_check": {"checks": 3, "mismatch_unexplained": 0}}])


@pytest.mark.parametrize("stack", ["lf", "lm", "ho", "dm"])
def test_c2_live_smoke_driver_b_counts_checks(stack):
    """Three B games per env on Rust: the score check counts plays, none unexplained, no refusal or dead end."""
    env = C.make_env(seed_prefix=C.PREFIX, **C.STACKS[stack])
    rs = [C.play(env, stack, "B", s, None) for s in (761001, 761002, 761003)]
    assert problems(rs) == []
    assert sum(r["score_check"]["checks"] for r in rs) >= 5
