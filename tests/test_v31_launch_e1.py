"""Launch check E1 (v3.1 amendment 2): a tiny --policy v31 --hand-cap 32 copy, trained for 2 updates on the native
route, plays 4 deals through scripts/v3_eval.py, and the output passes the panel checks: hand_cap in every identity's
flags, no masked action, dead end or truncation, no sell rule (A7), hand/ref_overflow reported and 0. Skips until
Track N gives both env routes hand_cap.

Unit 6.3 (notes/decisions/upstream/jackdaw_130/adapter_design.md): v3_eval scores on the native route and refuses an
ao1 copy (AO is a script the native route does not run; owner, 16 Dec 2026). So the copy trains without
--joker-layer ao1 and plays arm V3, which ao_check holds to the no-reorder rule (no AO firing, no scripted swap); the
AO1 stream checks of before are gone with the arm. It plays the test block 1098540-1098543 instead of the first 4
V3_DEV deals, so no evaluation-block deal is played in a test.
"""
from __future__ import annotations

import inspect
import json
import sys
from pathlib import Path

import pytest

pytest.importorskip("jackdaw._core")
pytest.importorskip("balatro_native")

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "tests")]
import evaluate  # noqa: E402
from native_vec_env import NativeVecEnv  # noqa: E402

READY = all("hand_cap" in inspect.signature(f).parameters for f in (NativeVecEnv.__init__, evaluate.make_env))


@pytest.mark.skipif(not READY, reason="NativeVecEnv or evaluate.make_env has no hand_cap (v3.1 Track N not merged)")
def test_e1_tiny_v31_copy_plays_on_the_native_route(monkeypatch, tmp_path):
    import ao_check
    import v3_eval as ve
    from test_v3_trainer import S3_ARGS, run_folder, run_main, v31_argv
    argv = [a for a in v31_argv() if a not in ("--joker-layer", "ao1")]                   # the No-AO recipe's layer
    argv = [*argv, *S3_ARGS, "--n-steps", "64", "--timesteps", "256", "--run-name", "e1_s1"]   # rollout 128: 2 updates
    run_main(monkeypatch, tmp_path, argv)
    model = run_folder(tmp_path, "e1_s1") / "final.zip"
    m = json.loads((model.parent / "manifest.json").read_text())
    assert m["args"]["hand_cap"] == 32 and "joker_layer" not in m["args"]
    (spec,) = ve.copy_specs([model])
    assert spec["flags"]["hand_cap"] == 32 and spec["arm"] == "V3" and ve.saved_sell_rule(model) is None   # A7
    monkeypatch.setitem(ve.BLOCKS, "E1_TEST", 1098540)
    data = ve.play([spec], "E1_TEST", 4, tmp_path / "eval", workers=1)
    (res,) = data["results"]
    assert res["identity"]["flags"]["hand_cap"] == 32 and res["identity"]["engine"]["route"] == "native"
    assert [r["seed"] for r in res["rows"]] == list(range(1098540, 1098544))
    s = ve.summarize(data)["pooled"]
    assert (s["games"], s["masked_taken"], s["dead_ends"], s["truncations"]) == (4, 0, 0, 0)
    assert s["hand_ref_overflow"] == 0 and s["max_hand_len"] >= 8
    assert ao_check.failures(data) == [] and s["ao1_firings"] == 0
