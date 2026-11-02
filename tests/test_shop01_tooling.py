"""shop01 P5 (advisor/shop01_plan.md section B): panel registration of the shop01 copies. Their envs carry
obs["shop_actions"]; reevaluate.py has a greedy row per seed; scripted_shop.py's arms build the same env; and a shop01
model with shop C in the shop plays the ft01 model's + C game exactly (the hand-play identity, readout 5 / gate G2)."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
FT01 = "runs/ft01_s1/ckpt/ppo_1000000_steps.zip"
FLAGS = {"honest_menu": True, "discard_menu": True, "actions": 640, "shop_actions": True}


def test_shop01_is_registered_with_the_shop_actions_encoding():
    import reevaluate
    import scripted_shop as ss
    for agent in ("shop01_s1", "shop01_s3"):
        assert ss.recipe_flags(agent) == {"discard_menu": True, "actions": 640, "shop_actions": True}
    assert ss.model_set("shop01") == [(f"shop01_s{k}", f"runs/shop01_s{k}/final.zip") for k in (1, 2, 3)]
    rows = {(r[0], r[1], r[2]): r[3] for r in reevaluate.ROWS if r[0].startswith("shop01_")}
    assert rows == {(f"shop01_s{k}", f"runs/shop01_s{k}/final.zip", "greedy"): FLAGS for k in (1, 2, 3)}


@pytest.mark.skipif(not (ROOT / FT01).exists(), reason="runs/ft01_s1 not present (runs/ is git-ignored)")
def test_a_shop01_model_plays_the_panel_and_reproduces_ft01_with_shop_c(tmp_path, monkeypatch):
    import reevaluate
    import scripted_shop as ss
    from shop_head import build_from
    model, _ = build_from(str(ROOT / FT01), seed=1)
    path = tmp_path / "shop01_s1.zip"
    model.save(str(path))
    th = ss.asdict(ss.THRESHOLDS)
    c_ft01 = ss.run_job(("ft01_s1@1M", FT01, "C", 2, 100_000, th))
    c_shop = ss.run_job(("shop01_s1", str(path), "C", 2, 100_000, th))
    key = lambda r: [(x["blinds"], x["steps"], x["jokers_at_end"]) for x in r["rows"]]  # noqa: E731
    assert key(c_shop) == key(c_ft01)                                       # identity with C in the shop
    own = ss.run_job(("shop01_s1", str(path), "A", 2, 100_000, th))       # the untrained head acts in the shop
    agent, mode, res = reevaluate.evaluate_row(("shop01_s1", str(path), "greedy", FLAGS), 2, 100_000)
    assert res["blinds"] == [x["blinds"] for x in own["rows"]]             # arm A equals the plain panel row
