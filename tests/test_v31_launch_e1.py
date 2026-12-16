"""Launch check E1 (v3.1 amendment 2): a tiny --policy v31 --hand-cap 32 copy, trained for 2 updates on the native
route, plays 4 V3_DEV deals through scripts/v3_eval.py on the evaluation route (the official wheel), and the output
passes the panel checks: hand_cap in every identity's flags, no masked action, dead end or truncation, no sell rule
(A7), the AO1 stream present with firings, hand/ref_overflow reported and 0. Skips until Track N gives both env
routes hand_cap. The full ao_check also wants a firing that changed the joker order; a 2-update policy rarely holds
two jokers at a shop exit (the --policy v3 dry run of this body: 5 firings in 4 games, none changed), so E1 checks the
stream and the firings and leaves the reorder-event rule to the panel's own ao_check.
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
def test_e1_tiny_v31_copy_plays_v3_dev_on_the_evaluation_route(monkeypatch, tmp_path):
    import ao_check
    import v3_eval as ve
    from test_v3_trainer import S3_ARGS, run_folder, run_main, v31_argv
    argv = [*v31_argv(), *S3_ARGS, "--n-steps", "64", "--timesteps", "256", "--run-name", "e1_s1"]   # rollout 128: 2 updates
    run_main(monkeypatch, tmp_path, argv)
    model = run_folder(tmp_path, "e1_s1") / "final.zip"
    assert json.loads((model.parent / "manifest.json").read_text())["args"]["hand_cap"] == 32
    (spec,) = ve.copy_specs([model])
    assert spec["flags"]["hand_cap"] == 32 and ve.saved_sell_rule(model) is None             # A7 before any game
    data = ve.play([spec], "V3_DEV", 4, tmp_path / "eval", workers=1)
    (res,) = data["results"]
    assert res["identity"]["flags"]["hand_cap"] == 32
    assert [r["seed"] for r in res["rows"]] == list(range(ve.BLOCKS["V3_DEV"], ve.BLOCKS["V3_DEV"] + 4))
    s = ve.summarize(data)["pooled"]
    assert (s["games"], s["masked_taken"], s["dead_ends"], s["truncations"]) == (4, 0, 0, 0)
    assert s["hand_ref_overflow"] == 0 and s["max_hand_len"] >= 8
    assert [f for f in ao_check.failures(data) if "none changed the joker order" not in f] == []
    assert ao_check.arm_counts(data)["V3AO1"]["firings"] > 0
