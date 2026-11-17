"""shop01 stage 1: shop C3 v1 (scripted_shop arm C3, scripts/deck_value.py). C3 is C plus Arcana packs valued by the
before/after deck test; with its additions off it is C exactly; it never changes the live game; its conditional
estimate agrees with the plain paired estimate."""
from __future__ import annotations

import pytest  # noqa: E402

pytest.importorskip("jackdaw.engine.card", reason="needs the retired Python engine (jackdaw 42404f6/ca0c061); "
                    "rebuild recipe: notes/decisions/disk/python_engine/README.md")

import math
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import deck_value as dv  # noqa: E402
import pure_score  # noqa: E402
import scripted_shop as ss  # noqa: E402

MODEL = ROOT / "runs/ft01_s1/ckpt/ppo_1000000_steps.zip"
needs_model = pytest.mark.skipif(not MODEL.exists(), reason="needs runs/ft01_s1 (scripts/sync_machines.sh)")


def _model():
    from sb3_contrib import MaskablePPO
    return MaskablePPO.load(str(MODEL), device="cpu")


def _env():
    from evaluate import make_env
    return make_env(honest_menu=True, discard_menu=True, actions=640)


def _first_shop(seed=200000):
    model, env = _model(), _env()
    ctrl = ss.ShopController("C")
    obs, _ = env.reset(seed=seed)
    ctrl.start(seed)
    while True:
        raw, phase = env.raw_state, env._phase()  # noqa: SLF001
        ctrl.observe(raw, phase)
        if phase == "shop":
            return raw
        mask, table = env.action_masks(), env.action_table
        a = int(model.predict(obs, action_masks=mask, deterministic=True)[0])
        ctrl.record_action(raw, phase, table[a], "")
        obs, _, term, trunc, _ = env.step(a)
        assert not (term or trunc)


def test_p_hit_is_the_hypergeometric_complement():
    base = type("B", (), {"cards": [object()] * 52, "max_size": 14, "draws": [], "_size_of": lambda self, j: 8})()
    d = dv.DeckValuation(base, {"jokers": [], "hand_size": 8}, seed=1)
    assert d.p_hit((3,)) == pytest.approx(8 / 52)
    assert d.p_hit((1, 2)) == pytest.approx(1 - math.comb(50, 8) / math.comb(52, 8))


@needs_model
def test_conditional_estimate_matches_plain_paired_estimate():
    """Magician (Lucky) and Chariot (Steel) on two cards: the conditional estimate and a 1,024-hand plain paired estimate
    agree within their noise."""
    raw = _first_shop()
    base = ss.Valuation(raw, seed=11)
    d = dv.DeckValuation(base, raw, seed=11)
    jokers = list(raw.get("jokers") or [])
    for key in ("c_heirophant", "c_chariot"):
        t = dv.make_tarot(key)
        tgt = [0, 1]
        cond = d.value(lambda pool: dv.apply_tarot(t, pool, tgt, raw), tuple(tgt))
        big = ss.Valuation(raw, seed=11, n_hands=1024)
        before = big.board(jokers)
        after_pool, _ = dv.apply_tarot(t, [ss._copy(c) for c in big.cards], tgt, raw)  # noqa: SLF001
        big2 = ss.Valuation(raw, seed=11, n_hands=1024)
        big2.cards = after_pool
        diff = (big2.board(jokers) - before) / max(1.0, big.target)
        plain, se = float(np.mean(diff)), float(np.std(diff) / np.sqrt(len(diff)))
        assert abs(cond - plain) < 4 * se + 1e-4, (key, cond, plain, se)


@needs_model
@pytest.mark.parametrize("seed", [200002, 200003])
def test_c3_with_additions_off_is_c(seed, monkeypatch):
    env, model = _env(), _model()
    c = ss.play_seed(env, model, ss.ShopController("C"), seed)
    ctrl = ss.ShopController("C3")
    monkeypatch.setattr(ctrl, "deck", False)
    ctrl_start = ctrl.start

    def start(s):
        ctrl_start(s)
        ctrl.deck = False
    monkeypatch.setattr(ctrl, "start", start)
    off = ss.play_seed(env, model, ctrl, seed)
    assert (off["blinds"], off["steps"], off["jokers_at_end"]) == (c["blinds"], c["steps"], c["jokers_at_end"])


@needs_model
def test_c3_takes_only_legal_actions_and_never_changes_the_game():
    """Guarded C3 games (pure_score guard and score_guard around each decision, as shop_in_loop does) on pilot seeds:
    every action legal (play_seed asserts it), and at least one Arcana pack opened and one Tarot picked."""
    env, model = _env(), _model()
    pure_score.set_guard(True)
    rules = []
    try:
        for seed in (200000, 200001, 200004):
            ctrl = ss.ShopController("C3")
            act = ctrl.act

            def guarded(raw, phase, mask, table, act=act):
                with pure_score.score_guard(raw):
                    return act(raw, phase, mask, table)
            ctrl.act = guarded
            ev = []
            ss.play_seed(env, model, ctrl, seed, ev)
            rules += [e["rule"] for e in ev]
    finally:
        pure_score.set_guard(False)
    assert "arcana" in rules and "tarot_pick" in rules, sorted(set(rules))
