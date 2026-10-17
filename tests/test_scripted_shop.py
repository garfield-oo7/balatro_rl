"""Scripted shop baseline (scripts/scripted_shop.py, notes/decisions/shop_baseline.tsv): the joker
valuation never writes to the live game, ranks an obviously strong joker above a weak one, reads
hand-size passives from the engine; the controller only takes legal actions; arm B never takes a
masked action; arm A reproduces run07's recorded panel rows. Tests that need run07's models (git-
ignored under runs/) skip when the models are absent."""
from __future__ import annotations

import csv
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import pure_score  # noqa: E402
import scripted_shop as ss  # noqa: E402
from evaluate import make_env  # noqa: E402
from honest_view import score_bounds  # noqa: E402
from jackdaw.engine.card_factory import create_joker  # noqa: E402
from jackdaw.env import ActionType  # noqa: E402

MODEL = ROOT / "runs" / "run07_s1" / "final.zip"
needs_model = pytest.mark.skipif(not MODEL.exists(), reason="run07_s1 model not present (runs/ is git-ignored)")


def _first(env, t):
    return next(i for i, fa in enumerate(env.action_table) if fa.action_type == t and env.action_masks()[i])


def _shop_env(seed: int = 200000):
    """An env in the Ante 1 shop, reached by playing the best lower-bound combo every hand."""
    for s in range(seed, seed + 20):
        env = make_env(honest_menu=True)
        env.reset(seed=s)
        env.step(_first(env, ActionType.SelectBlind))
        while env._phase() == "selecting_hand":  # noqa: SLF001
            _, combos = score_bounds(env.raw_state, env._phase())  # noqa: SLF001
            combo = max(combos, key=lambda t: t[1])[0]
            env.step(next(i for i, fa in enumerate(env.action_table)
                          if fa.action_type == ActionType.PlayHand and tuple(fa.card_target) == combo))
        if env._phase() == "round_eval":  # noqa: SLF001
            env.step(_first(env, ActionType.CashOut))
            assert env._phase() == "shop"  # noqa: SLF001
            return env
    raise AssertionError("no seed cleared the first blind")


def test_valuation_never_writes_to_the_live_game():
    env = _shop_env()
    raw = env.raw_state
    # random (Misprint, Bloodstone), scaling (Green Joker, Ride the Bus), hand size (Juggler, Turtle Bean)
    raw["jokers"] = [create_joker(k) for k in ("j_misprint", "j_green_joker", "j_ride_the_bus", "j_juggler", "j_turtle_bean")]
    offers = [create_joker(k) for k in ("j_bloodstone", "j_cavendish", "j_golden")]
    prev = pure_score.set_guard(True)
    try:
        with pure_score.score_guard(raw):
            val = ss.Valuation(raw, seed=1)
            values = [val.add(c) for c in offers] + [val.remove(i) for i in range(5)] + [val.swap(0, offers[1]), val.planet("Pair")]
    finally:
        pure_score.set_guard(prev)
    assert all(np.isfinite(values))
    assert pure_score.rng_mode() == "copy"             # the agent's observation mode is restored


def test_strong_joker_outvalues_weak_and_economy_joker_is_worth_zero():
    env = _shop_env()
    raw = env.raw_state
    raw["jokers"] = [create_joker("j_joker")]           # +4 mult on the board
    val = ss.Valuation(raw, seed=2)
    strong, weak, money = (val.add(create_joker(k)) for k in ("j_cavendish", "j_greedy_joker", "j_golden"))
    assert strong > weak > 0, (strong, weak)
    assert money == 0.0


def test_hand_size_passive_comes_from_the_engine():
    """Juggler (+1 hand size) changes no score directly; its value is the better 9-card hands."""
    env = _shop_env()
    raw = env.raw_state
    raw["jokers"] = [create_joker("j_joker")]
    val = ss.Valuation(raw, seed=3)
    size, _ = ss._passives(raw, create_joker("j_juggler"), add=True)
    assert size == int(raw["hand_size"]) + 1
    assert val.add(create_joker("j_juggler")) > 0


def test_valuation_is_deterministic_whatever_ran_before():
    env = _shop_env()
    raw = env.raw_state
    raw["jokers"] = [create_joker("j_misprint")]
    a = ss.Valuation(raw, seed=4).add(create_joker("j_bloodstone"))
    ss.Valuation(raw, seed=99).add(create_joker("j_misprint"))       # advance any process-wide counter
    b = ss.Valuation(raw, seed=4).add(create_joker("j_bloodstone"))
    assert a == b


def test_reserve_schedule():
    assert [ss.reserve(1, v) for v in range(4)] + [ss.reserve(2, v) for v in range(3, 8)] == [0, 4, 8, 12, 12, 16, 20, 20, 20]
    assert ss.reserve(3, 6) == ss.reserve(8, 40) == 25


@needs_model
@pytest.mark.parametrize("arm", ["C", "D"])
def test_scripted_shop_takes_only_legal_actions(arm):
    from sb3_contrib import MaskablePPO
    model = MaskablePPO.load(str(MODEL), device="cpu")
    env, ctrl = make_env(honest_menu=True), ss.ShopController(arm)
    rows = [ss.play_seed(env, model, ctrl, 200000 + k) for k in range(3)]   # play_seed asserts every scripted action is legal
    assert sum(r["shop_visits"] for r in rows) > 0
    assert sum(v["decisions"] for r in rows for v in r["visits"]) > 0


@needs_model
def test_arm_b_never_takes_a_masked_action_and_masks_only_money_breaks():
    from jackdaw.engine.economy import spendable_dollars
    from sb3_contrib import MaskablePPO
    model = MaskablePPO.load(str(MODEL), device="cpu")
    env = make_env(honest_menu=True)

    class Checked(ss.ShopController):
        def restrict(self, raw, phase, mask, table):
            out = super().restrict(raw, phase, mask, table)
            if phase == "shop":
                res, spend = self.reserve_now(), spendable_dollars(raw)
                for i, fa in enumerate(table):
                    t = int(fa.action_type)
                    if out[i] and t in ss.COSTED:
                        cost = int(raw[ss.COSTED[t]][fa.entity_target].cost)
                        assert cost <= 0 or spend - cost >= res
                    if out[i] and t == ss.REROLL:
                        assert not self.rerolled()
                    if mask[i] and not out[i]:
                        assert t in ss.COSTED or t == ss.REROLL
                assert out[[i for i, fa in enumerate(table) if int(fa.action_type) == ss.NEXT_ROUND]].all()
            return out

    ctrl = Checked("B")
    rows = [ss.play_seed(env, model, ctrl, 200000 + k) for k in range(5)]
    assert sum(r["masked_taken"] for r in rows) == 0


@needs_model
def test_valuing_every_offer_does_not_change_the_game():
    """Value every offered joker at every shop visit but let the model act: the game must be the
    same, step for step, as without the valuation."""
    from sb3_contrib import MaskablePPO
    model = MaskablePPO.load(str(MODEL), device="cpu")

    class Watcher(ss.ShopController):
        def act(self, raw, phase, mask, table):
            if phase == "shop":
                val = self._valuation(raw)
                for c in raw.get("shop_cards") or []:
                    if ss._set(c) == "Joker":
                        val.add(c)
                for i in range(len(raw.get("jokers") or [])):
                    val.remove(i)
            return None

    for seed in (100000, 100001, 100002):
        runs = []
        for ctrl in (ss.ShopController("A"), Watcher("A")):
            events = []
            row = ss.play_seed(make_env(honest_menu=True), model, ctrl, seed, events)
            runs.append((row["blinds"], row["steps"], row["dollars_at_shops"], events))
        assert runs[0] == runs[1]


@needs_model
def test_arm_a_reproduces_run07_panel_rows():
    recorded = [int(r["blinds"]) for r in csv.DictReader(open(ROOT / "data" / "jackdaw_ca0c061" / "per_seed.csv"))
                if r["agent"] == "run07_s1" and r["mode"] == "greedy"]
    res = ss.run_job(("run07_s1", "runs/run07_s1/final.zip", "A", 300, 100_000, {}))
    assert [r["blinds"] for r in res["rows"]] == recorded
