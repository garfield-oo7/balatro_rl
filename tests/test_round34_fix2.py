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


# ------------------------------------------------------------------------------------------------ finding 4
def test_r2_probe_live_watch_rejects_a_valid_game_in_the_wrong_chunk(tmp_path):                  # Sol r2, mirrored
    doc = smoke_doc()
    path, = write_real_chunks(tmp_path, doc, 1)
    record = path.read_text()
    path.unlink()
    watch = D.LineWatch(tmp_path, doc)
    second_job, tag = D.R.chunks(doc)[1]
    wrong_path = path.with_name(f"{second_job[0]}_{second_job[1]}{tag}.jsonl")
    assert second_job[3][0] != json.loads(record)["row"]["seed"]
    wrong_path.write_text(record)
    assert watch()


POOL = r"""
import json, sys
from pathlib import Path
sys.path[:0] = [SCRIPTS, TESTS]
import round33_run as R, round34_run as D, round34_pool_fake
R.play_chunk = round34_pool_fake.play_chunk_real        # the real chunk wrapper; only run_job is a stand-in
doc, out = json.loads(DOC), Path(OUT)
(out / "ckpt").mkdir(parents=True, exist_ok=True)
err = None
try:
    R.play(out, doc, [], context="spawn", check=D.game_check(doc))
except SystemExit as e:
    err = str(e)
print("RESULT " + json.dumps({"err": err}))
"""


def run_real_chunks(tmp_path, change):
    """Copy 1's four smoke parent replays on a one-worker spawn pool with no pause between games, the first game's
    line changed by `change`; (process, result, OUT)."""
    from test_round34_run import unit1_lines
    agent = C.agent("parent", 1)
    deals = [d for k, d in C.SMOKE_KEYS if k == 1]
    lines = {f"{a} {d}": line for (a, d), line in unit1_lines().items() if a == agent}
    g = json.loads(lines[f"{agent} {deals[0]}"])
    change(g)
    lines[f"{agent} {deals[0]}"] = json.dumps(g) + "\n"
    (tmp_path / "stash.json").write_text(json.dumps(lines))
    doc = {"arm": C.ARM, "chunk_games": 1, "deals": {"lists": {agent: deals}}, "workers": 1, "host_key": "linux"}
    out = tmp_path / "out"
    code = (f"SCRIPTS, TESTS, DOC, OUT = {str(ROOT / 'scripts')!r}, {str(ROOT / 'tests')!r}, {json.dumps(doc)!r}, "
            f"{str(out)!r}\n" + POOL)
    p = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=300,
                       env={**os.environ, "R34_FAKE_STASH": str(tmp_path / "stash.json")})
    got = [json.loads(ln[7:]) for ln in p.stdout.splitlines() if ln.startswith("RESULT ")]
    return p, (got[0] if got else None), out


@on_linux
@needs_models
@pytest.mark.parametrize("change,match", [
    (lambda g: g["game_end"][0].__setitem__("outcome", "truncated"), "truncated"),
    (lambda g: g["row"].__setitem__("masked_taken", 1), "masked actions"),
    (lambda g: g["row"].__setitem__("seed", 980631), "dispatched deal"),          # a valid game, another chunk's deal
    (lambda g: g["row"].__setitem__("seed", str(g["row"]["seed"])), "dispatched deal")])
def test_a_recorded_invalid_game_stops_the_worker_before_its_next_game(tmp_path, change, match):
    p, got, out = run_real_chunks(tmp_path, change)
    assert p.returncode == 0 and got is not None, p.stderr[-2000:]
    assert got["err"] and "fails its checks" in got["err"] and match in got["err"], got
    assert match in json.loads((out / "invalid.json").read_text())["error"]
    assert len(list((out / "ckpt").glob("*.jsonl"))) == 1    # the worker started no other game
