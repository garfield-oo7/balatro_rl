"""The pooled shop valuation (scripts/hand_pool.py) is bit-identical to the serial one: the same
board values with any pool size, the same whole games on pilot seeds, the same games as the
recorded run07_s1+shopC panel rows; a dead helper raises instead of hanging. Shop C's frozen
definition (thresholds, 32 hands) is pinned, so a changed shop needs a new arm name."""
from __future__ import annotations

import pytest  # noqa: E402

pytest.importorskip("jackdaw.engine.card", reason="needs the retired Python engine (jackdaw 42404f6/ca0c061); "
                    "rebuild recipe: notes/decisions/disk/python_engine/README.md")

import csv
import math
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import raw_files as rf  # noqa: E402
sys.path.insert(0, str(ROOT / "tests"))
import pure_score  # noqa: E402
import scripted_shop as ss  # noqa: E402
from evaluate import make_env  # noqa: E402
from hand_pool import HandPool  # noqa: E402
from jackdaw.engine.card_factory import create_joker  # noqa: E402
from test_scripted_shop import MODEL, _shop_env, needs_model  # noqa: E402

TIMING = ("valuation_seconds", "decision_seconds")


def _offers():
    return [create_joker(k) for k in ("j_bloodstone", "j_cavendish", "j_golden", "j_juggler")]


def _board_values(raw, seed, offers=None):
    val = ss.Valuation(raw, seed=seed)
    offers = _offers() if offers is None else offers
    [val.add(c) for c in offers] + [val.remove(i) for i in range(len(raw["jokers"]))] + [val.swap(0, offers[1]), val.planet("Pair")]
    return {k: v[0].copy() for k, v in val._boards.items()}, val.n_boards, offers  # noqa: SLF001


def _with_pool(n, fn):
    pool = HandPool(n)
    ss.Valuation.pool = pool
    try:
        return fn()
    finally:
        ss.Valuation.pool = None
        pool.close()


def test_pool_board_values_equal_serial_for_any_pool_size():
    env = _shop_env()
    raw = env.raw_state
    # random (Misprint), scaling (Green Joker, Ride the Bus), hand size (Juggler, Turtle Bean)
    raw["jokers"] = [create_joker(k) for k in ("j_misprint", "j_green_joker", "j_ride_the_bus", "j_juggler", "j_turtle_bean")]
    serial, n_serial, _ = _board_values(raw, 11)
    for n in (1, 3, 4):
        pooled, n_pooled, _ = _with_pool(n, lambda: _board_values(raw, 11))
        assert n_pooled == n_serial
        assert [np.array_equal(a, b) for a, b in zip(serial.values(), pooled.values())] == [True] * len(serial), n


def test_pool_never_writes_to_the_live_game():
    env = _shop_env()
    raw = env.raw_state
    raw["jokers"] = [create_joker(k) for k in ("j_misprint", "j_green_joker", "j_juggler")]
    offers = _offers()                              # created outside: creating a card moves the id counter
    pool = HandPool(2)
    ss.Valuation.pool = pool
    prev = pure_score.set_guard(True)
    try:
        with pure_score.score_guard(raw):
            _board_values(raw, 5, offers)
    finally:
        pure_score.set_guard(prev)
        ss.Valuation.pool = None
        pool.close()


def _norm(v):
    return "nan" if isinstance(v, float) and math.isnan(v) else v


def _games(model, seeds):
    out = []
    for s in seeds:
        events = []
        row = ss.play_seed(make_env(honest_menu=True), model, ss.ShopController("C"), s, events)
        visits = [{k: _norm(v) for k, v in vis.items() if k not in TIMING} for vis in row.pop("visits")]
        out.append((row, events, visits))
    return out


@needs_model
def test_pooled_games_equal_serial_games_on_pilot_seeds():
    from sb3_contrib import MaskablePPO
    model = MaskablePPO.load(str(MODEL), device="cpu")
    seeds = (200000, 200001, 200002, 200003)
    serial = _games(model, seeds)
    pooled = _with_pool(4, lambda: _games(model, seeds))
    assert pooled == serial                         # rows, every shop event, every visit record (boards counted included)


@needs_model
def test_pooled_games_equal_recorded_panel_rows():
    from sb3_contrib import MaskablePPO
    model = MaskablePPO.load(str(MODEL), device="cpu")
    seeds = (100000, 100001, 100299)
    base = ROOT / "data" / "jackdaw_ca0c061" / "shop_baseline" / "run07_s1+shopC"
    rec_rows = {int(r["seed"]): r for r in csv.DictReader(rf.open_text(base / "runs.csv"))}
    rec_events = [r for r in csv.DictReader(rf.open_text(base / "events.csv")) if int(r["seed"]) in seeds]
    games = _with_pool(4, lambda: _games(model, seeds))
    for row, _, _ in games:
        rec = rec_rows[row["seed"]]
        for k in ("blinds", "steps", "jokers_at_end", "dollars_at_shops", "interest"):
            assert str(row[k]) == rec[k], (row["seed"], k)
    mine = [{k: str(v) for k, v in e.items()} for _, events, _ in games for e in events]
    assert mine == rec_events


def test_a_dead_helper_raises_instead_of_hanging(monkeypatch):
    import hand_pool
    monkeypatch.setattr(hand_pool, "TIMEOUT", 5.0)
    env = _shop_env()
    raw = env.raw_state
    raw["jokers"] = [create_joker("j_joker")]
    pool = HandPool(2)
    try:
        pool.procs[1].kill()
        pool.procs[1].join()
        ss.Valuation.pool = pool
        with pytest.raises((RuntimeError, EOFError, BrokenPipeError, OSError)):
            ss.Valuation(raw, seed=1).add(create_joker("j_cavendish"))
    finally:
        ss.Valuation.pool = None
        pool.close()


def test_shop_c_definition_is_pinned():
    """run08 trains and is judged with this shop; changing it means a new arm name, not an edit."""
    assert ss.ARM_THRESHOLDS["C"] == ss.Thresholds(buy_bar=0.01, swap_margin=0.3, econ_discount=0.5)
    assert ss.N_HANDS == 32
    assert ss.ARMS["C"] == dict(scripted=True, money=False)
