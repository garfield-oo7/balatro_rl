"""The S1 completeness script's BuyAndUse check (`notes/decisions/v3/s1/completeness.py` check_22; fix round 1,
non-blocker 2): the price is checked apart from the item's own money effect, so The Hermit ($20 -> $34 after a $3
charge) and Temperance pass, and a wrong charge still fails. States from `test_v3_actions` on both routes."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

pytest.importorskip("jackdaw._core")
pytest.importorskip("balatro_native")

from test_v3_actions import BUY_USE, Pair, shop_state  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def completeness():
    spec = importlib.util.spec_from_file_location("v3_s1_completeness", ROOT / "notes/decisions/v3/s1/completeness.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.mark.parametrize("key,dollars,jokers,gain", [
    ("c_hermit", 20, (), 17), ("c_hermit", 40, (), 20), ("c_temperance", 20, ("j_joker", "j_greedy_joker"), 3),
    ("c_jupiter", 20, (), 0)])
def test_buy_and_use_check_separates_the_charge(key, dollars, jokers, gain):
    c = completeness()
    p = Pair()
    shop_state(p, [key], dollars=dollars, jokers=jokers)
    (i,) = p.index(BUY_USE)
    before = p.snap()
    price = before["areas"]["shop_jokers"][0]["costs"]["cost"]
    p.step(i)
    after = p.snap()
    assert after["game"]["dollars"] == dollars - price + gain
    assert c.check_22(before, after, 0)
    after["game"]["dollars"] -= 1                                    # one dollar too many charged
    assert not c.check_22(before, after, 0)
