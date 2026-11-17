"""shop05 arms AM and AR on the panel route (rust_scripted_shop.play_seed), and the light offer log.

State: tests/data/shop05_ante5_shop.json.gz, an Ante 5 shop with $47 and reroll price $5 (the shop before the Ankh pick
of shop04s_s2, deal 100153; notes/decisions/rust_port/shop05/facts/ankh_100153.txt), installed at every reset. A stub
policy that always leaves when it can (NextRound, else Reroll, else the first legal action) shows the rule's effect
directly: under AM it must take another action while the rule binds; under AR its NextRound is swapped for a Reroll.
"""
from __future__ import annotations

import gzip
import json
import sys
from pathlib import Path

import gymnasium as gym
import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
pytest.importorskip("jackdaw.env.action_space", reason="needs jackdaw 0.2.3")
import test_rs_support as S  # noqa: E402
import rust_scripted_shop as rss  # noqa: E402
import shop_search_rule as sr  # noqa: E402
from balatro_wrappers import RunWrapper, make_base_env  # noqa: E402

STATE = Path(__file__).resolve().parent / "data" / "shop05_ante5_shop.json.gz"


class Install(gym.Wrapper):
    """Resets into the stored shop state (dollars overridden)."""

    def __init__(self, env: RunWrapper, dollars: int, **current_round) -> None:
        super().__init__(env)
        self.snap = json.load(gzip.open(STATE, "rt"))
        self.snap["game"]["dollars"] = dollars
        if current_round.pop("d6", False):            # the D6 Tag's event: temp_reroll_cost 0 (jd tags.rs:377-380)
            self.snap["round_resets"]["temp_reroll_cost"] = 0
            current_round["reroll_cost"] = 0
        self.snap["current_round"].update(current_round)

    def action_masks(self):
        return self.env.action_masks()

    def reset(self, **kw):
        self.env.reset(**kw)
        return S.install_game(self.env, S.game_from_snap(self.snap)), {}


class Leaver:
    """Leaves the shop when it can; otherwise rerolls; otherwise the first legal action."""

    def __init__(self, rw: RunWrapper) -> None:
        self.rw = rw

    def predict(self, obs, action_masks=None, deterministic=True):
        types = [int(fa.action_type) for fa in self.rw.action_table]
        legal = [int(i) for i in np.flatnonzero(action_masks) if i < len(types)]
        for want in (sr.NEXT_ROUND, sr.REROLL):
            hit = next((i for i in legal if types[i] == want), None)
            if hit is not None:
                return np.array(hit), None
        return np.array(legal[0]), None


def play(arm: str, dollars: int, offer_log: list | None = None, trace: list | None = None, **current_round):
    rw = RunWrapper(make_base_env())
    env = Install(rw, dollars, **current_round)
    ev: list = []
    row = rss.play_seed(env, Leaver(rw), rss.ShopController(arm), 796961, ev, offer_log=offer_log, trace=trace)
    first = [(e["action"], e["rule"], int(e["dollars"])) for e in ev if e["ante"] == 5]
    first = first[:next((k + 1 for k, e in enumerate(first) if e[0] == "NextRound"), len(first))]
    return row, ev, first


def test_arm_a_leaves_at_once():
    _, _, first = play("A", 47)
    assert first == [("NextRound", "", 47)]


def test_am_binds_while_rich_then_releases_on_money():
    # $47, prices 5, 6, 7, 8: 47-5=42, 42-6=36, 36-7=29 are >= 25 (bound); 29-8=21 < 25 (released)
    row, _, first = play("AM", 47)
    assert first == [("Reroll", "AM", 47), ("Reroll", "AM", 42), ("Reroll", "AM", 36), ("NextRound", "", 29)]
    assert row["visits"][0]["rule_actions"] == 3 and row["am_bound"] >= 3 and row["am_reroll"] >= 3


def test_am_releases_at_the_cap_of_five():
    _, _, first = play("AM", 100)
    assert [r for _, r, _ in first] == ["AM"] * sr.CAP + [""]
    assert first[-1][0] == "NextRound" and all(a == "Reroll" for a, _, _ in first[:-1])
    assert [d for _, _, d in first] == [100, 95, 89, 82, 74, 65]   # prices 5..9


def test_ar_swaps_nextround_for_reroll_up_to_the_cap():
    row, _, first = play("AR", 100)
    assert first == [("Reroll", "AR", 100), ("Reroll", "AR", 95), ("Reroll", "AR", 89), ("Reroll", "AR", 82),
                     ("Reroll", "AR", 74), ("NextRound", "", 65)]
    assert row["ar_reroll"] >= 5
    _, _, poor = play("AR", 29)                      # 29 - 5 = 24 < 25: no swap
    assert poor == [("NextRound", "", 29)]


@pytest.mark.parametrize("arm", ["A", "AM", "AR"])
def test_offer_log_on_off_gives_the_same_game(arm):
    t_off, t_on, offers = [], [], []
    row_off, ev_off, _ = play(arm, 100, trace=t_off)
    row_on, ev_on, _ = play(arm, 100, offer_log=offers, trace=t_on)
    assert t_on == t_off and ev_on == ev_off and row_on == row_off
    assert offers and set(offers[0]) == set(rss.OFFER_COLUMNS)


def test_offer_log_records_what_each_rule_reroll_showed():
    offers: list = []
    play("AM", 100, offer_log=offers)
    v1 = [o for o in offers if o["visit"] == 1 and o["area"] == "shop_cards"]
    steps = sorted({o["step"] for o in v1})
    assert len(steps) == sr.CAP + 1                     # the entry decision + one after each of the 5 rule rerolls
    afters = [next(o["after"] for o in v1 if o["step"] == s) for s in steps]
    assert afters[1:] == [f"{sr.REROLL}:AM"] * sr.CAP
    ids = [tuple(sorted(o["sort_id"] for o in v1 if o["step"] == s)) for s in steps]
    assert len(set(ids)) == len(ids)                    # a reroll shows new cards (new sort_ids)


def test_engine_free_reroll_binds_at_25_and_not_below():
    """Chaos the Clown's free reroll in the engine state: price 0, so $25 binds; the free reroll costs nothing."""
    _, _, first = play("AM", 25, free_rerolls=1)
    assert first[0] == ("Reroll", "AM", 25)
    _, _, poor = play("AM", 24, free_rerolls=1)
    assert poor[0] == ("NextRound", "", 24)


def test_engine_d6_zero_base_then_rising_prices():
    """D6 Tag in the engine state: this shop's reroll base 0 (reroll_cost 0, temp_reroll_cost 0), then +1 per reroll."""
    _, _, first = play("AM", 27, d6=True)
    # prices 0, 1, 2 (cards.rs:403-420: temp base 0 + increments): 27-0 and 27-1 >= 25 bound; 26-2 = 24 released
    assert first == [("Reroll", "AM", 27), ("Reroll", "AM", 27), ("NextRound", "", 26)]
