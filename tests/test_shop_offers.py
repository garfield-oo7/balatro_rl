"""shop04 plan R3: the shop-offers logging (a shadow shop C that never acts) changes nothing: the same actions and
states with logging on and off, the same row, and a shadow that touched a generator is caught. Needs jackdaw 0.2.3 and
runs/shop02_s1/final.zip (the Mac checkout); game seeds 796701+ only."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
pytest.importorskip("jackdaw.env.action_space", reason="needs jackdaw 0.2.3")
MODEL = ROOT / "runs" / "shop02_s1" / "final.zip"
pytestmark = pytest.mark.skipif(not MODEL.exists(), reason="runs/shop02_s1/final.zip not in this checkout")


@pytest.fixture(scope="module")
def setup():
    import rust_scripted_shop as rss
    from evaluate import make_env
    from rust_shop_panel import agent_row
    from sb3_contrib import MaskablePPO
    return rss, make_env(**agent_row("shop02_s1")[1]), MaskablePPO.load(str(MODEL), device="cpu")


@pytest.mark.parametrize("seed", [796701, 796702])
def test_logging_on_and_off_play_the_same_game(setup, seed):
    rss, env, model = setup
    off, on, offers = [], [], []
    r_off = rss.play_seed(env, model, rss.ShopController("A"), seed, trace=off)
    r_on = rss.play_seed(env, model, rss.ShopController("A"), seed, offers=offers, trace=on)
    assert off == on and len(on) > 20
    assert {k: v for k, v in r_off.items()} == {k: v for k, v in r_on.items()}
    shop = [o for o in offers if o["area"] == "shop_cards"]
    assert shop and all(o["seed"] == seed for o in offers)
    jokers = [o for o in shop if o["set"] == "Joker"]
    assert jokers and {o["route"] for o in jokers} <= {"direct", "swap", "none"}
    assert all(o["vpd"] is not None for o in jokers if o["route"] == "direct")


def test_a_shadow_that_moves_a_generator_is_caught(setup, monkeypatch):
    rss, env, model = setup
    real = rss.shadow_offers

    def leaky(shadow, snap, mask, table, seed, step):
        from balatro_wrappers import run_wrapper_of
        run_wrapper_of(env).env._np_rng.random()          # noqa: SLF001 (the negative control)
        return real(shadow, snap, mask, table, seed, step)
    monkeypatch.setattr(rss, "shadow_offers", leaky)
    with pytest.raises(AssertionError, match="shadow valuation changed"):
        rss.play_seed(env, model, rss.ShopController("A"), 796703, offers=[])
