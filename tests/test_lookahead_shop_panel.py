"""Step 0 driver (scripts/lookahead_shop_panel.py): a scripted player through play_seed with no shop control
reproduces the recorded greedy baseline seed for seed; the lookahead is deterministic per panel seed; with
arm C the shop acts."""
from __future__ import annotations

import pytest  # noqa: E402

pytest.importorskip("jackdaw.engine.card", reason="needs the retired Python engine (jackdaw 42404f6/ca0c061); "
                    "rebuild recipe: notes/decisions/disk/python_engine/README.md")

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import scripted_shop as ss  # noqa: E402
from evaluate import make_env  # noqa: E402
from lookahead_shop_panel import ScriptedHandModel, harness_check, play_game, run_job  # noqa: E402


def test_greedy_through_the_driver_equals_the_recorded_greedy_baseline():
    from reevaluate import data_dir
    path = data_dir() / "baseline_greedy.json"            # the installed jackdaw's record: compare within one version
    if not path.exists():
        pytest.skip(f"no {path.relative_to(ROOT)} yet: baselines.py --policy greedy --out {path.relative_to(ROOT)}")
    rows = run_job(("greedy", "A", [100_000, 100_001, 100_002, 100_003], None))["rows"]
    rec = {r["seed"]: r for r in json.load(open(path))["per_seed"]}
    assert [(r["blinds"], r["steps"]) for r in rows] == [(rec[s]["blinds"], rec[s]["steps"]) for s in (100_000, 100_001, 100_002, 100_003)]
    assert harness_check(rows) == (4, 0)
    assert all(r["shop_visits"] == 0 or r["dollars_at_shops"] for r in rows)


def test_lookahead_is_deterministic_per_seed_and_shop_c_acts():
    env, model = make_env(), ScriptedHandModel("lookahead", draws=4, depth=2)
    model.bind(env)
    a = play_game(model, env, ss.ShopController("C"), 100_000)
    b = play_game(model, env, ss.ShopController("C"), 100_000)       # same seed after another game: same rows
    keys = ("blinds", "steps", "jokers_at_end", "shop_visits", "player_decisions")
    assert {k: a[k] for k in keys} == {k: b[k] for k in keys}
    assert a["shop_visits"] >= 1 and a["player_decisions"] > 0 and a["masked_taken"] == 0
