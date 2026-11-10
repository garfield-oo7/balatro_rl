"""shop05 AM / AR rule (scripts/shop_search_rule.py): the pure functions and the per-visit counter.

Section 4b of notes/decisions/shop05_plan.md (Sol plan r1.3): k resets once per real shop visit, survives shop ->
pack_opening -> shop and money dropping below eligibility; OpenBooster counts once, nothing binds or counts inside a
pack; five zero-cost actions release the rule; NextRound alone never binds; free rerolls (Chaos the Clown) and D6 Tag
prices are tested separately, and eligibility never tests `price > 0`.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import shop_search_rule as sr  # noqa: E402

NR, RR, BUY, SELL, OPEN = sr.NEXT_ROUND, sr.REROLL, sr.BUY, sr.SELL_JOKER, sr.OPEN
TYPES = [NR, RR, BUY, SELL, OPEN]


def snap(dollars: int, ante: int = 5, reroll_cost: int = 5, free: int = 0) -> dict:
    return {"game": {"dollars": dollars, "bankrupt_at": 0}, "round_resets": {"ante": ante},
            "current_round": {"reroll_cost": reroll_cost, "free_rerolls": free}}


ALL = np.ones(len(TYPES), dtype=bool)


@pytest.mark.parametrize("dollars,cost,want", [(30, 5, True), (29, 5, False), (35, 10, True), (34, 10, False)])
def test_rich_is_dollars_minus_price_at_least_25(dollars, cost, want):
    assert sr.rich(snap(dollars, reroll_cost=cost)) is want


def test_credit_card_debt_is_not_cash():
    d = snap(20)
    d["game"]["bankrupt_at"] = -20                     # Credit Card: spendable 40, dollars 20
    assert sr.rich(d) is False


def test_chaos_free_reroll_price_zero_binds_at_25_not_below():
    assert sr.reroll_price(snap(25, free=1)) == 0
    assert sr.rich(snap(25, free=1)) is True
    assert sr.rich(snap(24, free=1)) is False          # below $25 even a free reroll is not forced


def test_d6_tag_zero_base_then_rising():
    # D6 Tag: the base is 0 this shop and each paid reroll adds 1 (jd tags.rs:377-380, cards.rs:403-420)
    for cost, dollars, want in [(0, 25, True), (1, 25, False), (1, 26, True), (2, 27, True)]:
        assert sr.reroll_price(snap(dollars, reroll_cost=cost)) == cost
        assert sr.rich(snap(dollars, reroll_cost=cost)) is want


@pytest.mark.parametrize("ante,want", [(3, False), (4, True), (7, True), (8, False)])
def test_antes_4_to_7(ante, want):
    assert sr.am_binds("shop", snap(60, ante=ante), 0, TYPES, ALL) is want


def test_never_in_pack_opening_and_not_at_cap():
    assert sr.am_binds("pack_opening", snap(60), 0, TYPES, ALL) is False
    assert sr.am_binds("shop", snap(60), sr.CAP, TYPES, ALL) is False
    assert sr.am_binds("shop", snap(60), sr.CAP - 1, TYPES, ALL) is True


def test_nextround_only_never_binds():
    only = np.array([True, False, False, False, False])
    assert sr.am_binds("shop", snap(60), 0, TYPES, only) is False
    nr_masked = np.array([False, True, True, True, True])
    assert sr.am_binds("shop", snap(60), 0, TYPES, nr_masked) is False   # NextRound not offered: nothing to mask


def test_am_mask_clears_only_nextround_and_copies():
    m = sr.am_mask(ALL, TYPES, True)
    assert m.tolist() == [False, True, True, True, True] and ALL.all()
    assert sr.am_mask(ALL, TYPES, False).tolist() == ALL.tolist()


def test_ar_swap_picks_a_legal_reroll():
    assert sr.ar_swap("shop", snap(60), 0, NR, TYPES, ALL) == 1
    assert sr.ar_swap("shop", snap(60), 0, BUY, TYPES, ALL) is None
    assert sr.ar_swap("shop", snap(60), sr.CAP, NR, TYPES, ALL) is None
    assert sr.ar_swap("shop", snap(29), 0, NR, TYPES, ALL) is None
    assert sr.ar_swap("shop", snap(60), 0, NR, TYPES, np.array([True, False, True, True, True])) is None


def drive(counter: sr.VisitCounter, script) -> list[tuple[bool, int]]:
    """script: (phase, dollars, action type taken). Returns (bound, k after) per decision."""
    out = []
    for phase, dollars, t in script:
        counter.observe(phase)
        b = sr.am_binds(phase, snap(dollars), counter.k, TYPES, ALL)
        if b:
            assert t != NR
            counter.took(t)
        out.append((b, counter.k))
    return out


def test_five_zero_cost_actions_release_the_rule():
    c = sr.VisitCounter()
    got = drive(c, [("shop", 60, RR)] * 5 + [("shop", 60, NR)])
    assert [b for b, _ in got] == [True] * 5 + [False] and got[-1][1] == 5


def test_sells_count():
    c = sr.VisitCounter()
    drive(c, [("shop", 60, SELL), ("shop", 60, SELL)])
    assert c.k == 2 and c.kinds["sell_joker"] == 2


def test_pack_counts_once_and_k_survives_the_pack():
    c = sr.VisitCounter()
    got = drive(c, [("shop", 60, OPEN), ("pack_opening", 54, 14), ("pack_opening", 54, 14), ("shop", 54, RR)])
    assert [b for b, _ in got] == [True, False, False, True]
    assert c.k == 2 and c.visit == 1 and c.kinds["open"] == 1


def test_money_dip_and_rise_keeps_k():
    c = sr.VisitCounter()
    got = drive(c, [("shop", 60, RR), ("shop", 28, BUY), ("shop", 60, RR)])   # 28 - 5 < 25: not bound
    assert [b for b, _ in got] == [True, False, True] and c.k == 2


def test_new_visit_resets_k_and_new_episode_resets_everything():
    c = sr.VisitCounter()
    drive(c, [("shop", 60, RR)] * 3 + [("blind_select", 60, 0), ("selecting_hand", 60, 0), ("round_eval", 60, 4)])
    assert c.k == 3
    c.observe("shop")
    assert c.k == 0 and c.visit == 2
    c.reset()
    assert (c.k, c.visit, c.visits_bound, sum(c.kinds.values())) == (0, 0, 0, 0)


def test_readout_keys():
    c = sr.VisitCounter()
    drive(c, [("shop", 60, RR), ("shop", 60, BUY)])
    r = c.readout("am")
    assert r["am/bound"] == 2 and r["am/visits_bound"] == 1 and r["am/reroll"] == 1 and r["am/buy"] == 1
