"""Round 32 Phase 2 stage 1, r2 fix: does a copied or moved OUT resolve to the same gate claim (coordinator ruling
on G6a: key the claim on content, not paths)? Synthetic dispatcher OUTs only (A3 item 1 firewall), each in a fresh
temporary folder, at the committed head; `compute` is stubbed, so no comparison runs.

    .venvs/py-rust023/bin/python notes/decisions/rust_port/round32/facts/phase2/r2_claim_copy.py

Each member: the runs in order and what each gave ("ran" or "refused"), then the expectation.
"""
from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[6]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "tests")]

import round32_replay_gate as gate  # noqa: E402
import test_round32_p2_stage1_r1 as R1  # noqa: E402

T = R1.T


def _out(base: Path) -> Path:
    """A synthetic OUT accepting two games, with its capture folder."""
    out = base / "OUT"
    for deal in (900110, 900112):
        R1._accept(out, 2, deal, {"records": R1._gz(T._synthetic_game(2, deal, [T.GOOD]))})
    return out


def _run(out: Path, verdict: Path, log: Path, crash: bool = False) -> str:
    def boom(*a, **k):
        raise RuntimeError("synthetic crash")

    verdict.parent.mkdir(parents=True, exist_ok=True)
    with patch.object(gate, "compute", side_effect=boom if crash else R1._stub):
        try:
            gate.run(verdict=verdict, capture=out / "capture", replay_list=gate.REPLAY_LIST, campaign_log=log)
        except (gate.GateRefused, FileExistsError, ValueError) as e:
            return f"refused ({str(e)[:70]})"
        except RuntimeError:
            return "raised (attempt ended without a verdict)"
    return "ran"


def members() -> list[tuple[str, list[str], str]]:
    rows = []
    with tempfile.TemporaryDirectory() as t:
        b = Path(t)
        a = _out(b / "a")
        log = R1._freeze_log(b / "a" / "campaign.tsv")
        first = _run(a, b / "a" / "v" / "verdict.json", log)
        shutil.copytree(a, b / "copy" / "OUT")
        copy_ = _run(b / "copy" / "OUT", b / "copy" / "v" / "verdict.json", R1._freeze_log(b / "copy" / "log.tsv"))
        rows.append(("copy made after attempt 1 published", [first, copy_], "ran, refused"))
    with tempfile.TemporaryDirectory() as t:
        b = Path(t)
        a = _out(b / "a")
        log = R1._freeze_log(b / "campaign.tsv")
        first = _run(a, b / "v" / "verdict.json", log)
        moved = b / "moved" / "OUT"
        moved.parent.mkdir()
        a.rename(moved)
        rows.append(("OUT moved after attempt 1 published", [first, _run(moved, b / "v2" / "verdict.json", log)],
                     "ran, refused"))
    with tempfile.TemporaryDirectory() as t:
        b = Path(t)
        a = _out(b / "a")
        shutil.copytree(a, b / "copy" / "OUT")
        log = R1._freeze_log(b / "campaign.tsv")
        first = _run(a, b / "v" / "verdict.json", log)
        rows.append(("copy made before attempt 1", [first, _run(b / "copy" / "OUT", b / "v2" / "verdict.json", log)],
                     "ran, refused"))
    with tempfile.TemporaryDirectory() as t:
        b = Path(t)
        a = _out(b / "a")
        log = R1._freeze_log(b / "campaign.tsv")
        first = _run(a, b / "v" / "verdict.json", log, crash=True)
        shutil.copytree(a, b / "copy" / "OUT")
        R1._retry_row(log)
        at_copy = _run(b / "copy" / "OUT", b / "v" / "verdict.json", log)
        at_orig = _run(a, b / "v" / "verdict.json", log)
        rows.append(("attempt 1 crashed; retry at a copy, then at the original paths", [first, at_copy, at_orig],
                     "raised, refused, ran"))
    with tempfile.TemporaryDirectory() as t:
        b = Path(t)
        a = _out(b / "a")
        log = R1._freeze_log(b / "campaign.tsv")
        first = _run(a, b / "v" / "verdict.json", log, crash=True)
        R1._accept(a, 2, 900111, {"records": R1._gz(T._synthetic_game(2, 900111, [T.GOOD]))})
        changed = _run(a, b / "v2" / "verdict.json", log)
        rows.append(("attempt 1 crashed; a game added, attempt at another verdict path", [first, changed],
                     "raised, refused"))
    return rows


if __name__ == "__main__":
    print(f"head {R1._head()}")
    bad = 0
    for name, got, want in members():
        short = [g.split(" (")[0] for g in got]
        ok = ", ".join(short) == want
        bad += not ok
        print(f"{'OK ' if ok else 'BAD'} {name}: {' | '.join(got)} (want {want})")
    print(f"{bad} unexpected")
    sys.exit(bool(bad))
