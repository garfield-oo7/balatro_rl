"""shop01 stage 0 (scripts/deck_precheck.py): the deck-option valuation is paired with C's own draws, applies jackdaw's
Tarot effects to copies only, and never changes the game being played."""
from __future__ import annotations

import pytest  # noqa: E402

pytest.importorskip("jackdaw.engine.card", reason="needs the retired Python engine (jackdaw 42404f6/ca0c061); "
                    "rebuild recipe: notes/decisions/disk/python_engine/README.md")

import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import deck_precheck as dp  # noqa: E402
import scripted_shop as ss  # noqa: E402

MODEL = ROOT / dp.MODEL
pytestmark = pytest.mark.skipif(not MODEL.exists(), reason="needs runs/ft01_s1 (synced with scripts/sync_machines.sh)")


def _first_shop(seed: int = 200000):
    """The env, model, controller and raw state at the first shop of a pilot seed, played as play_seed plays."""
    from sb3_contrib import MaskablePPO
    from evaluate import make_env
    model = MaskablePPO.load(str(MODEL), device="cpu")
    env = make_env(honest_menu=True, discard_menu=True, actions=640)
    ctrl = ss.ShopController("C")
    obs, _ = env.reset(seed=seed)
    ctrl.start(seed)
    while True:
        raw, phase = env.raw_state, env._phase()  # noqa: SLF001
        ctrl.observe(raw, phase)
        if phase == "shop":
            return env, raw
        mask, table = env.action_masks(), env.action_table
        a = int(model.predict(obs, action_masks=mask, deterministic=True)[0])
        ctrl.record_action(raw, phase, table[a], "")
        obs, _, term, trunc, _ = env.step(a)
        assert not (term or trunc)


def test_unchanged_pool_reproduces_c_board():
    _, raw = _first_shop()
    base = ss.Valuation(raw, seed=123)
    jokers = list(raw.get("jokers") or [])
    v = dp.PoolValuation(raw, 123, [ss._copy(c) for c in base.cards])  # noqa: SLF001
    assert np.array_equal(v.board(jokers), base.board(jokers))


def test_removal_and_addition_keep_draws_paired():
    _, raw = _first_shop()
    base = ss.Valuation(raw, seed=7)
    pool = [ss._copy(c) for c in base.cards]  # noqa: SLF001
    gone = dp.PoolValuation(raw, 7, pool, removed=[0, 1])
    for d0, d1 in zip(base.draws, gone.draws):
        assert 0 not in d1 and 1 not in d1
        assert list(d1) == [i for i in d0 if i not in (0, 1)][:gone.max_size]
    plus = dp.PoolValuation(raw, 7, pool, added=[pool[0]], insert_seed=3)
    n = len(pool)
    for d0, d1 in zip(base.draws, plus.draws):
        assert [i for i in d1 if i != n] == list(d0)[:len([i for i in d1 if i != n])]


def test_tarot_applies_to_copies_only():
    _, raw = _first_shop()
    base = ss.Valuation(raw, seed=5)
    chariot = _make_tarot(raw, "c_chariot")
    pool = [ss._copy(c) for c in base.cards]  # noqa: SLF001
    live_keys = [c.center_key for c in raw["deck"]]
    out, removed, added = dp.tarot_change(chariot, [0], raw)(pool)
    assert out[0].center_key == "m_steel" and removed == [] and added == []
    assert [c.center_key for c in raw["deck"]] == live_keys
    hanged = _make_tarot(raw, "c_hanged_man")
    out, removed, _ = dp.tarot_change(hanged, [2, 3], raw)([ss._copy(c) for c in base.cards])  # noqa: SLF001
    assert removed == [2, 3]


def _make_tarot(raw, key: str):
    from jackdaw.engine.card import Card
    c = Card()
    c.set_ability(key)
    return c


def test_valuation_never_changes_the_game():
    """The same pilot game with and without the per-shop valuation (under score_guard) ends identically."""
    import pure_score
    pure_score.set_guard(True)
    try:
        with_val = dp.play((200001, True))
    finally:
        pure_score.set_guard(False)
    from sb3_contrib import MaskablePPO
    from evaluate import make_env
    env = make_env(honest_menu=True, discard_menu=True, actions=640)
    plain = ss.play_seed(env, MaskablePPO.load(str(MODEL), device="cpu"), ss.ShopController("C"), 200001)
    assert (with_val["blinds"], with_val["steps"]) == (plain["blinds"], plain["steps"])
    assert with_val["shops"], "no shop valued"
