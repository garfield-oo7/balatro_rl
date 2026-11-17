"""shop01 P4 (advisor/shop01_plan.md section B): the shop label recorder. With beta = 1 the recorded games are the
+ C panel's games (play_seed) exactly, so computing the label, the student's shop choice and C's values never touches
the game; with beta = 0 the student acts in the shop and C only labels; panel and pilot seeds are refused."""
from __future__ import annotations

import pytest  # noqa: E402

pytest.importorskip("jackdaw.engine.card", reason="needs the retired Python engine (jackdaw 42404f6/ca0c061); "
                    "rebuild recipe: notes/decisions/disk/python_engine/README.md")

import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import record_shop_labels as rl  # noqa: E402
import scripted_shop as ss  # noqa: E402
from evaluate import make_env  # noqa: E402
from shop_view import N_ROWS  # noqa: E402

FT01 = ROOT / "runs/ft01_s1/ckpt/ppo_1000000_steps.zip"
needs_ft01 = pytest.mark.skipif(not FT01.exists(), reason="runs/ft01_s1 not present (runs/ is git-ignored)")
SEEDS = (900000, 900001)


@pytest.fixture(scope="module")
def ft01():
    from sb3_contrib import MaskablePPO
    return MaskablePPO.load(str(FT01), device="cpu")


def _label(model, seed, beta):
    env = make_env(seed_prefix="SHOP0", **rl.ENV_FLAGS)
    return rl.play_and_label(env, model, ss.ShopController("C"), seed, beta, N_ROWS)


@needs_ft01
def test_beta_1_reproduces_the_plus_c_game_and_labels_are_legal(ft01):
    for seed in SEEDS:
        res = _label(ft01, seed, 1.0)
        row = ss.play_seed(make_env(honest_menu=True, discard_menu=True, actions=640), ft01, ss.ShopController("C"), seed)
        s, a = res["summary"], res["arrays"]
        assert (s["blinds"], s["steps"], s["jokers_at_end"]) == (row["blinds"], row["steps"], row["jokers_at_end"]), seed
        assert s["illegal_labels"] == 0 and s["student_moves"] == 0 and s["label_over_cap"] == 0
        assert s["decisions"] > 10 and len(a["label"]) == s["decisions"]
        assert (a["label"] == a["acted"]).all() and (a["label"] < N_ROWS).all()
        assert all(a["mask"][i, a["label"][i]] for i in range(len(a["label"])))
        assert set(a["phase"]) <= set(ss.SHOP_PHASES) and all(a["rule"])
        assert a["obs_shop_actions"].shape == (s["decisions"], N_ROWS, a["obs_shop_actions"].shape[2])
        for i in range(len(a["label"])):                      # the label's row describes the label's action type
            row_i = a["obs_shop_actions"][i, a["label"][i]]
            assert row_i[-1] == 1.0 and a["label_type"][i] in range(5, 15)
        joker_rows = ~np.isnan(a["c_value"])
        assert joker_rows.any()
        buy_or_pick = np.isin(a["label_type"], (ss.BUY, ss.PICK))
        assert joker_rows[buy_or_pick, a["label"][buy_or_pick]].any()


@needs_ft01
def test_beta_0_lets_the_student_act_and_c_still_labels(ft01):
    res = _label(ft01, SEEDS[0], 0.0)
    a, s = res["arrays"], res["summary"]
    assert (a["acted"] == a["student"]).all()
    assert s["student_moves"] == int((a["acted"] != a["label"]).sum()) > 0
    assert s["illegal_labels"] == 0


def test_panel_and_pilot_seeds_are_refused(tmp_path):
    for first in (100_000, 100_299, 199_999, 200_029):
        r = subprocess.run([sys.executable, str(ROOT / "scripts/record_shop_labels.py"), "--student", "x.zip", "--beta", "1",
                            "--round", "0", "--games", "2", "--first-seed", str(first), "--out", str(tmp_path / "o")],
                           capture_output=True, text=True, cwd=ROOT)
        assert r.returncode != 0 and "never label data" in r.stderr, first
    rl.check_seeds(range(0, 5000))                          # the label ranges pass
