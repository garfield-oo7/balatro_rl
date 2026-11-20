"""Round 28 (round28_plan.md section 9, Tests): rule B1 (replacement_rule.fire_b1), arm LH2RR78B1AOa4, the Round 28
permission table, the panel's Round 28 route and round28_check's lists, gates and readout pieces.

Before smoke 1 nothing here plays a B1 game (clarification, 21 Nov): B1 runs on fake snapshots and on engine shop states
built from seeds 963040-963049 (`test_shop25.shop_state`: no agent, no episode) behind a fake wrapper. The B1-playing
tests (rr_log equal to RR78 on smoke trigger games 963000 and 963019) are marked `smoke2`: they are skipped unless
ROUND28_SMOKE2=1 is set (checked before any model loads), and then fail unless smoke 1's PASS receipt at this
checkout's head is given (ROUND28_SMOKE1_RECEIPT, ROUND28_SMOKE1_RECEIPT_SHA256); the Round 28 thread runs them in
smoke 2. CLI tests need the
shop13c_s1+ov2 model and its training manifest (the manifest hashes them; skipped where absent). The archive test reads
~/personal_projects/balatro_rl/archive/round27 (skipped where absent)."""
from __future__ import annotations

import copy
import hashlib
import json
import os
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
import replacement_rule as rao  # noqa: E402
import round28_check as r28  # noqa: E402
import rust_scripted_shop as rss  # noqa: E402

AGENT, AGENT2 = "shop13c_s1+ov2", "shop13c_s2+ov2"
CTRL, TREAT = "LH2RR78AOa4", "LH2RR78B1AOa4"
ENVS = (rss.ROUND27_PRODUCTION_ENV, rss.SHOP25_PRODUCTION_ENV, rss.ROUND28_ADMISSION_ENV)
SMOKE2 = os.environ.get("ROUND28_SMOKE2") == "1"
smoke2 = pytest.mark.skipif(not SMOKE2, reason="plays B1: runs only in smoke 2 (ROUND28_SMOKE2=1), after smoke 1")


def clear_env(monkeypatch):
    import rust_shop_panel as rsp
    for k in ENVS + rsp.SCORER_OVERRIDES:
        monkeypatch.setenv(k, "")
        monkeypatch.delenv(k)


def admit(monkeypatch, route, pairs):
    monkeypatch.setenv(rss.ROUND28_ADMISSION_ENV, json.dumps({"route": route, "pairs": pairs}))


# ------------------------------------------------------------------------------------------------ identity
def test_digests_unchanged_and_b1_block(monkeypatch):
    """R 1a1ade4a, RR c0a5989a, RR78 8c0bc928 and R at reserve 0 1751dbea stay byte-identical; the B1 arm's identity
    is RR78's plus one block `b1`; R / RR's constants, stops and columns unchanged."""
    import rust_shop_panel as rsp
    assert rao.config()["digest"].startswith("1a1ade4a") and rao.rr_config()["digest"].startswith("c0a5989a")
    assert rao.rr78_config()["digest"].startswith("8c0bc928")
    assert rao.config(rao.Config(reserve=0))["digest"].startswith("1751dbea")
    assert rao.CONFIG == rao.Config(0.15, 2.33, 32, 25) and rao.RR_CONFIG == rao.RRConfig(5, 25)
    assert rao.RR_STOPS == ("swap", "cap5", "floor", "cash_joker", "illegal", "failure", "guard", "outcome")
    assert rao.RR_LOG_COLUMNS[:2] == ("kind", "k") and rao.RR_TRACK_COLUMNS == (*rao.TRACK_COLUMNS, "k")
    b = rao.b1_config()
    assert b["rr78"] == rao.rr78_config() and b["rr78_digest"].startswith("8c0bc928")
    assert b["r"] == rao.config(rao.Config(reserve=0)) and b["r_digest"].startswith("1751dbea")
    assert (b["blinds_done"], b["ante"], b["rr_stop"], b["reserve"], b["floor"], b["max_scripted"]) == (23, 8, "floor", 0, 0, 5)
    assert b["gate_order"] == list(rao.B1_STOPS) and b["labels"] == {"swap": "B1", "reroll": "B1R"}
    assert rss.ARMS[TREAT] == {**rss.ARMS[CTRL], "b1": True} and rss.b1_arm(TREAT) and not rss.b1_arm(CTRL)
    assert rss.rr_arm(TREAT) and rss.rr_antes(TREAT) == rao.ANTES_78
    assert not any(v.get("b1") for k, v in rss.ARMS.items() if k != TREAT)
    monkeypatch.setattr(rsp, "check_trained_version", lambda p: None)
    path, flags = "tests/test_round28.py", {"actions": 640}
    x, y = rsp.identity(path, flags, CTRL), rsp.identity(path, flags, TREAT)
    assert {k: v for k, v in y.items() if k != "b1"} == x and y["b1"] == b
    assert rsp.arm_streams(TREAT) == (*rsp.arm_streams(CTRL), *rsp.B1_STREAMS) and "b1_log" not in rsp.arm_streams(CTRL)


def test_merge_keeps_b1_streams_off_other_arms():
    import rust_shop_panel as rsp
    base = {"agent": AGENT, "arm": CTRL, "identity": {}, "rows": [{"seed": 1}], "seconds": 1.0,
            **{k: [] for k in ("events", "hand_events", "offers", "blinds", "hands", "game_end", "af_changes", "af_sales",
                               "ao_log", "lh_log", "rr_log", "rr_track")}}
    (m,) = rsp.merge_chunks([base])
    assert "b1_log" not in m and "b1_track" not in m
    (t,) = rsp.merge_chunks([{**base, "arm": TREAT, "b1_log": [{"seed": 1, "k": 0}], "b1_track": []}])
    assert t["b1_log"] == [{"seed": 1, "k": 0}] and t["b1_track"] == []


# ------------------------------------------------------------------------------------------------ the stop table
def look(**kw):
    base = dict(outcome="no_pass", failed=False, guard=False, cash_joker=False, scripted=0, dollars=30, price=5,
                legal=True)
    return rao.B1Look(**{**base, **kw})


def test_gate_order_is_the_plans():
    """Section 3 steps 2-5: fail closed first (even with a pass), swap, outcome, guard, then cash_joker, cap5, floor0
    on raw dollars, illegal; a free reroll passes floor0; otherwise ''."""
    assert rao.B1_STOPS == ("b1_failure", "b1_swap", "b1_outcome", "b1_guard", "cash_joker", "cap5", "floor0", "illegal")
    cases = [(dict(outcome="swap", failed=True), "b1_failure"), (dict(outcome="current_fail", failed=True), "b1_failure"),
             (dict(outcome="swap"), "b1_swap"), (dict(outcome="free_slot"), "b1_outcome"),
             (dict(outcome="hidden"), "b1_outcome"), (dict(outcome="stone"), "b1_outcome"),
             (dict(outcome="no_offer", guard=True), "b1_guard"), (dict(outcome="no_offer"), ""),
             (dict(cash_joker=True, scripted=5, dollars=0, legal=False), "cash_joker"),
             (dict(scripted=5, dollars=0, legal=False), "cap5"), (dict(scripted=4), ""),
             (dict(dollars=4, price=5, legal=False), "floor0"), (dict(dollars=5, price=5), ""),
             (dict(dollars=0, price=0), ""), (dict(dollars=0, price=0, legal=False), "illegal"),
             (dict(dollars=-5, price=0), "floor0"), (dict(dollars=-20, price=5), "floor0"),
             (dict(legal=False), "illegal")]
    for kw, want in cases:
        assert rao.b1_stop(look(**kw)) == want, kw


def test_reserve0_admits_reserve_pairs_only_on_raw_dollars():
    """R at reserve 0 admits a pair RR's 25 reserve refuses; with Credit Card (bankrupt_at -20) a trade from negative
    cash stays refused (a = dollars + sell - cost < 0 is `reserve` at 0), though `unaffordable` reads spendable dollars."""
    cfg0 = rao.b1_r_config()
    assert cfg0 == rao.Config(reserve=0)
    held = {"center": "j_joker", "sort_id": 1, "costs": {"sell_cost": 1}, "ability": {}}
    offer = {"center": "j_mime", "sort_id": 9, "costs": {"cost": 5}}
    d = {"game": {"dollars": 10, "bankrupt_at": 0}, "areas": {"jokers": [held]}}
    sv, cost = rao.sell_value(held), rao.cost_of(offer)
    a = 10 + sv - cost
    assert 0 <= a < 25
    assert rao.ineligible(d, 0, offer, False, rao.CONFIG) == "reserve"
    assert rao.ineligible(d, 0, offer, False, cfg0) == ""
    cc = {"game": {"dollars": cost - sv - 3, "bankrupt_at": -20}, "areas": {"jokers": [held]}}
    assert rao.ineligible(cc, 0, offer, False, cfg0) == "reserve"
    broke = {"game": {"dollars": cost - sv - 3, "bankrupt_at": 0}, "areas": {"jokers": [held]}}
    assert rao.ineligible(broke, 0, offer, False, cfg0) == "unaffordable"


def rr_firing(stop="floor", blinds=23, ante=8, rerolls=0):
    f = rao.RRFiring(stop=stop)
    f.rows = [{"blinds_done": blinds, "ante": ante}]
    f.rerolls = [{}] * rerolls
    return f


def test_trigger():
    """Only RR78's floor stop at exit 23, Ante 8 triggers B1 (other stops, antes, blinds never)."""
    assert rao.b1_trigger(rr_firing())
    for kw in (dict(stop=s) for s in rao.RR_STOPS if s != "floor"):
        assert not rao.b1_trigger(rr_firing(**kw)), kw
    for kw in (dict(blinds=22), dict(blinds=20, ante=7), dict(ante=7), dict(blinds=24)):
        assert not rao.b1_trigger(rr_firing(**kw)), kw
    assert not rao.b1_trigger(rao.RRFiring(stop="floor"))


# ------------------------------------------------------------------------------------------------ live checks
class Snap:
    def __init__(self, dollars, shop=()):
        self.d = {"game": {"dollars": dollars}, "areas": {"shop_jokers": list(shop)}}


class FA:
    def __init__(self, t, target=None):
        self.action_type, self.entity_target, self.card_target = t, target, None


def test_live_checks():
    """Raw dollars >= 0 before and after every step; sale credit = the evaluated sale value; live buy price after the
    sale = the evaluated cost; any other step type fails; the caller's on_step runs after the checks."""
    seen = []
    ch = rao.B1Checks(1, lambda s, fa: seen.append(int(fa.action_type)))
    ch(Snap(3), FA(rao.REROLL))
    with pytest.raises(rao.B1CheckFail):
        ch(Snap(-1), FA(rao.REROLL))
    with pytest.raises(rao.B1CheckFail):
        ch.after({"game": {"dollars": -2}})
    with pytest.raises(rao.B1CheckFail):
        ch(Snap(3), FA(rao.NEXT_ROUND))
    offer = {"center": "j_mime", "sort_id": 9, "costs": {"cost": 5}}
    choice = {"sell_value": 2, "cost": 5, "buy_sid": 9}
    ch.trade(choice)
    ch(Snap(10), FA(rao.SELL_JOKER, 0))
    ch(Snap(12, [offer]), FA(rao.BUY, 0))
    assert (ch.sale_credit, ch.buy_price) == (2, 5) and seen == [rao.REROLL, rao.SELL_JOKER, rao.BUY]
    for after_sale, shop in ((13, [offer]), (12, [{**offer, "costs": {"cost": 6}}]), (12, [])):
        ch.trade(choice)
        ch(Snap(10), FA(rao.SELL_JOKER, 0))
        with pytest.raises(rao.B1CheckFail):
            ch(Snap(after_sale, shop), FA(rao.BUY, 0))
    ch.trade(choice)
    with pytest.raises(rao.B1CheckFail):                       # a trade starting from negative cash (Credit Card)
        ch(Snap(-3), FA(rao.SELL_JOKER, 0))


# ------------------------------------------------------------------------------------------------ fire_b1 on fixtures
class FakeInner:
    def __init__(self):
        self._max_steps, self._step_count = 600, 0


class FakeCache:
    def __init__(self, game):
        self.game, self.state = game, object()


class FakeEnv:
    """The env and RunWrapper.env roles over a live engine Game in the shop: a flat table of BuyCard, SellJoker,
    Reroll and NextRound; every entry legal."""

    def __init__(self, game):
        self._inner, self._np_rng, self.game = FakeInner(), np.random.default_rng(0), game
        self.cache = FakeCache(game)

    def table(self):
        out = []
        for a in self.game.legal_actions():
            n = type(a).__name__
            if n == "BuyCard":
                out.append(FA(rao.BUY, int(a.shop_index)))
            elif n == "SellCard" and a.area == "jokers":
                out.append(FA(rao.SELL_JOKER, int(a.card_index)))
            elif n == "Reroll":
                out.append(FA(rao.REROLL))
            elif n == "NextRound":
                out.append(FA(rao.NEXT_ROUND))
        return out

    def action_masks(self):
        return np.ones(len(self.table()), dtype=bool)

    def step(self, e):
        fa = self.table()[e]
        t = int(fa.action_type)
        self.game.step(["Reroll"] if t == rao.REROLL else ["SellCard", "jokers", fa.entity_target]
                       if t == rao.SELL_JOKER else ["BuyCard", fa.entity_target])
        self._inner._step_count += 1
        self.cache.state = object()
        return None, 0.0, False, False, {}


class FakeRW:
    def __init__(self, env):
        self.env, self.cache, self.scripted = env, env.cache, False
        self._agent_steps, self._blinds, self._max_ante, self._prev_phase = 0, 0, 8, "shop"

    @property
    def action_table(self):
        return self.env.table()


JOKERS5 = ("j_joker", "j_greedy_joker", "j_jolly", "j_zany", "j_mad")


def fixture_game(seed="963042", dollars=10):
    """Engine shop state (no agent): five S jokers, offers j_mime ($5) and j_ride_the_bus ($6) on 963042."""
    import rust_score as rs
    from test_shop25 import shop_state
    d = shop_state(seed, jokers=JOKERS5, dollars=200).to_dict()
    d["game"]["dollars"] = dollars
    return rs.game_from_dict(d)


def fake_scores(target):
    def scores(self, base):
        return np.full(len(self.draws), 100.0 + 50.0 * sum(rao.key_of(j) == target for j in base["areas"]["jokers"]))
    return scores


def run_b1(game, rr_rerolls=0, **kw):
    env = FakeEnv(game)
    rw = FakeRW(env)
    steps = []
    f = rao.fire_b1(env, rw, 963042, 100, 7, rr_firing(rerolls=rr_rerolls),
                    on_step=lambda s, fa: steps.append(int(fa.action_type)), events_before=40, **kw)
    return f, steps, env


def test_fire_b1_trades_a_reserve_pair(monkeypatch):
    """A pair R's $25 reserve refuses is traded at reserve 0 through R's executor: sale then buy, final dollars a, the
    live checks recorded, the step cap +2, one eval row."""
    monkeypatch.setattr(rao.Estimator, "scores", fake_scores("j_mime"))
    g = fixture_game(dollars=10)
    d0 = g.to_dict()
    assert any(rao.key_of(c) == "j_mime" for c in d0["areas"]["shop_jokers"])
    f, steps, env = run_b1(g)
    assert f.stop == "b1_swap" and f.swap is not None and f.steps == 2 and steps == [rao.SELL_JOKER, rao.BUY]
    assert env._inner._max_steps == 602 and not f.rerolls and f.swap_k == 0
    (row,) = f.rows
    sv, cost = rao.sell_value(d0["areas"]["jokers"][row["sell_index"]]), 5
    assert row["kind"] == "eval" and row["outcome"] == "swap" and row["buy_key"] == "j_mime" and row["a"] == 10 + sv - cost
    assert (row["sale_credit"], row["buy_price_live"], row["dollars_after_trade"]) == (sv, cost, row["a"])
    assert row["firing_stop"] == "b1_swap" and row["events_before"] == 40 and row["rr_rerolls"] == 0
    assert int(g.to_dict()["game"]["dollars"]) == row["a"]
    assert set(rao.B1_LOG_COLUMNS) == set(row)
    assert r28.rao.b1_stop(r28.look_of(row)) == "b1_swap" and r28.count_failures(row) == []


def test_fire_b1_fail_closed_with_a_passing_pair(monkeypatch):
    """One evaluation with a passing pair and a failed alternative: stop b1_failure before any step."""
    monkeypatch.setattr(rao.Estimator, "scores", fake_scores("j_mime"))
    real = rao.preflight

    def pre(d, i, c_sid, a):
        if rao.key_of(next(c for c in d["areas"]["shop_jokers"] if int(c["sort_id"]) == c_sid)) == "j_ride_the_bus":
            raise rao.PreflightFail("forced")
        return real(d, i, c_sid, a)
    monkeypatch.setattr(rao, "preflight", pre)
    g = fixture_game(dollars=10)
    h0 = g.state_hash()
    f, steps, _ = run_b1(g)
    (row,) = f.rows
    assert row["outcome"] == "swap" and row["passing"] > 0 and row["preflight_fail"] > 0
    assert f.stop == "b1_failure" and f.steps == 0 and steps == [] and g.state_hash() == h0 and row["failed"] == 1
    assert r28.count_failures(row) == [] and r28.rao.b1_stop(r28.look_of(row)) == "b1_failure"


def test_fire_b1_rerolls_to_the_scripted_cap(monkeypatch):
    """No pair passes: B1 rerolls at the engine price on raw dollars (floor 0), k continuing from RR78's 3 rerolls,
    and stops at cap5 after 2; each debit is the price, dollars never negative, events labelled by the caller."""
    monkeypatch.setattr(rao.Estimator, "scores", fake_scores("j_none"))
    g = fixture_game(dollars=30)
    f, steps, env = run_b1(g, rr_rerolls=3)
    assert f.stop == "cap5" and len(f.rerolls) == 2 and steps == [rao.REROLL] * 2 and f.steps == 2
    assert [r["k"] for r in f.rows] == [3, 4, 4, 5, 5] and [r["kind"] for r in f.rows] == ["eval", "reroll"] * 2 + ["eval"]
    for r in f.rerolls:
        assert r["floor"] == 0 and r["price"] == r["dollars_before"] - r["dollars_after"] and r["dollars_after"] >= 0
    assert f.spend == sum(r["price"] for r in f.rerolls) and env._inner._max_steps == 602
    assert all(r["firing_stop"] == "cap5" and r["firing_rerolls"] == 2 for r in f.rows)
    assert all(r28.count_failures(r) == [] for r in f.rows if r["kind"] == "eval")


def test_fire_b1_floor0_on_raw_dollars(monkeypatch):
    """With $7 and price 5 B1 rerolls once (to $2), then stops floor0 (2 - 6 < 0); RR's floor would have refused at once."""
    monkeypatch.setattr(rao.Estimator, "scores", fake_scores("j_none"))
    g = fixture_game(dollars=7)
    assert rao.reroll_stop(g.to_dict(), 0, True) == "floor"
    f, _, _ = run_b1(g)
    assert f.stop == "floor0" and len(f.rerolls) == 1 and f.rows[-1]["dollars"] == 2
    with pytest.raises(rao.RerollFail):                       # the default floor path is RR's, unchanged
        env = FakeEnv(fixture_game(dollars=7))
        rao.reroll(env, FakeRW(env), 1, 1, 1)


def test_fire_b1_credit_card_floor0(monkeypatch):
    """Credit Card held (bankrupt_at -20): the engine's mask allows a reroll with $3 at price 5, B1's floor0 on raw
    dollars refuses it; nothing is stepped."""
    import rust_score as rs
    from test_shop25 import shop_state
    monkeypatch.setattr(rao.Estimator, "scores", fake_scores("j_none"))
    d = shop_state("963044", jokers=("j_credit_card", *JOKERS5[:4]), dollars=200).to_dict()
    d["game"]["dollars"] = 3
    g = rs.game_from_dict(d)
    assert d["game"]["bankrupt_at"] == -20 and rao.reroll_price(d) == 5
    assert any(type(a).__name__ == "Reroll" for a in g.legal_actions())
    h0 = g.state_hash()
    f, steps, _ = run_b1(g)
    assert f.stop == "floor0" and f.steps == 0 and steps == [] and g.state_hash() == h0
    assert f.rows[0]["reroll_legal"] == 1 and f.rows[0]["look_price"] == 5 and f.rows[0]["dollars"] == 3


def test_reroll_floor_default_unchanged():
    import inspect
    sig = inspect.signature(rao.reroll)
    assert list(sig.parameters)[-1] == "floor" and sig.parameters["floor"].default is None


# ------------------------------------------------------------------------------------------------ trackers
def test_b1_close_of_an_rr_buy_and_b1_track():
    """B1 selling a joker RR bought closes its rr_track row with removed_by B1; B1's buy gets a b1_track row with k."""
    rr = rao.RRTracker()
    rr_rec = rao.Firing(outcome="swap", choice={"sell_sid": 1, "buy_sid": 50, "sell_key": "j_joker", "buy_key": "j_mime",
                                                 "cost": 5, "sell_value": 1, "a": 30, "r": 0.2, "lb": 1.0},
                        row={"seed": 7, "ante": 6, "visit": 12, "step": 300, "dollars": 34})
    rr.swapped(rr_rec, 15)
    b1 = rao.B1Tracker()
    f = rao.B1Firing(stop="b1_swap", swap_k=4, rr_rerolls=2)
    f.swap = rao.Firing(outcome="swap", choice={"sell_sid": 50, "buy_sid": 60, "sell_key": "j_mime", "buy_key": "j_wee",
                                                 "cost": 6, "sell_value": 2, "a": 3, "r": 0.3, "lb": 2.0},
                        row={"seed": 7, "ante": 8, "visit": 20, "step": 600, "dollars": 7})
    f.rerolls = [{}, {}]                                          # B1 rerolled twice before the trade
    b1.swapped_b1(f, 23, rr)
    assert rr.track[0]["removed_by"] == "B1" and not rr._open   # noqa: SLF001
    assert rr.track[0]["removed_step"] == 602                    # the sale's own step: entry 600 + 2 B1 rerolls
    assert b1.track[0]["k"] == 4 and b1.track[0]["bought_key"] == "j_wee" and b1.track[0]["blinds_done"] == 23
    assert b1.track[0]["step"] == 600                            # b1_track step: B1's firing entry (RR's convention)
    assert set(b1.track[0]) == set(rao.B1_TRACK_COLUMNS)


def test_b1_counters_and_labels():
    t = rao.B1Tracker()
    assert set(t.row_fields().values()) == {0} and all(k.startswith("b1_") for k in t.row_fields())
    f = rao.B1Firing(stop="floor0", rr_rerolls=1, spend=11, steps=2)
    f.evals = [rao.Firing(outcome="no_pass", row={"current_attempt": 1, "current_fail": 0,
                                                  **{k: 0 for k in rao.PAIR_COUNTS}})] * 3
    f.rerolls = [{}, {}]
    t.add(f)
    rf = t.row_fields()
    assert (rf["b1_firings"], rf["b1_evaluations"], rf["b1_rerolls"], rf["b1_spend"], rf["b1_stop_floor0"],
            rf["b1_steps"], rf["b1_swaps"]) == (1, 3, 2, 11, 1, 2, 0)
    assert rao.B1_LABEL == "B1" and rao.B1R_LABEL == "B1R" and rao.RR_LABEL == "RR" and rao.RULE_LABEL == "RAO"


# ------------------------------------------------------------------------------------------------ permissions
STAGE1 = {CTRL: {AGENT: [964000, 966010]}, TREAT: {AGENT: [964000, 966010]}}
WORKER_ROWS = [  # (admission route or None, pairs, deal, arm, copy agent, accepted)
    (None, None, 963000, TREAT, AGENT, False), (None, None, 963000, CTRL, AGENT, True),
    (None, None, 100000, TREAT, AGENT, False), (None, None, 100000, CTRL, AGENT, True),
    (None, None, 966600, TREAT, AGENT, False), (None, None, 964000, TREAT, AGENT, False),
    (None, None, 976200, CTRL, AGENT, False), (None, None, 977000, "LH2AOa4", AGENT, False),
    (None, None, 976500, CTRL, AGENT, False), (None, None, 979999, "AO", AGENT, False),
    ("stage1", STAGE1, 964000, TREAT, AGENT, True), ("stage1", STAGE1, 966010, CTRL, AGENT, True),
    ("stage1", STAGE1, 964000, TREAT, AGENT2, False), ("stage1", STAGE1, 964001, TREAT, AGENT, False),
    ("stage1", STAGE1, 964001, CTRL, AGENT, False), ("stage1", STAGE1, 966600, TREAT, AGENT, False),
    ("stage1", STAGE1, 964000, "LH2RRAOa4", AGENT, False), ("stage1", STAGE1, 963000, TREAT, AGENT, False),
    ("stage2", {CTRL: {AGENT: [977000]}, TREAT: {AGENT: [977000]}}, 977000, TREAT, AGENT, True),
    ("stage2", {CTRL: {AGENT: [976200]}}, 976200, CTRL, AGENT, True),
    ("stage2", {CTRL: {AGENT: [977000]}}, 977001, CTRL, AGENT, False),
    ("stage2", {CTRL: {AGENT: [976500]}}, 976500, CTRL, AGENT, False),
    ("stage2", {"LH2RRAOa4": {AGENT: [977000]}}, 977000, "LH2RRAOa4", AGENT, False),
    ("stage1", {CTRL: {AGENT: [977000]}}, 977000, CTRL, AGENT, False),
    ("smoke", {TREAT: {AGENT: [963000, 963019]}}, 963019, TREAT, AGENT, True),
    ("smoke", {TREAT: {AGENT: [963000]}}, 963001, TREAT, AGENT, False),
    ("smoke", {TREAT: {AGENT: [964000]}}, 964000, TREAT, AGENT, False),
    ("panel", {TREAT: {AGENT: [100000]}}, 100000, TREAT, AGENT, True),
    ("panel", {TREAT: {AGENT: [100300]}}, 100300, TREAT, AGENT, False),
    ("smoke", {TREAT: {AGENT: [100000]}}, 100000, TREAT, AGENT, False),
    # a controller without a named copy gets no Round 28 permission (Sol code review MUST-FIX 3)
    ("stage1", STAGE1, 964000, CTRL, "", False), ("stage1", STAGE1, 966010, TREAT, "", False),
    ("stage2", {CTRL: {AGENT: [977000]}}, 977000, CTRL, "", False),
    ("smoke", {TREAT: {AGENT: [963000]}}, 963000, TREAT, "", False)]


@pytest.mark.parametrize("route,pairs,deal,arm,ag,ok", WORKER_ROWS)
def test_worker_permission_table(monkeypatch, route, pairs, deal, arm, ag, ok):
    """Section 9: every row of the permission table at worker entry (ShopController.start, arm, copy and deal)."""
    clear_env(monkeypatch)
    if route:
        admit(monkeypatch, route, pairs)
    ctrl = rss.ShopController(arm, agent=ag)
    if ok:
        ctrl.start(deal)
    else:
        with pytest.raises(SystemExit):
            ctrl.start(deal)


def test_round27_permissions_unchanged_by_a_stage1_admission(monkeypatch):
    """Older admissions keep their flags: without Round 28's admission the Round 27 / shop25 rows are as before, and a
    Round 28 Stage 1 admission opens only its own pairs."""
    clear_env(monkeypatch)
    monkeypatch.setenv(rss.ROUND27_PRODUCTION_ENV, "A")
    rss.ShopController(CTRL, agent=AGENT).start(964001)
    with pytest.raises(SystemExit):
        rss.ShopController(TREAT, agent=AGENT).start(964001)
    clear_env(monkeypatch)
    admit(monkeypatch, "stage1", STAGE1)
    with pytest.raises(SystemExit):
        rss.ShopController(CTRL, agent=AGENT).start(966011)
    rss.ShopController(CTRL, agent=AGENT).start(966010)


def pargs(**kw):
    """rust_shop_panel's parsed arguments for round28_precheck (no model needed)."""
    import argparse
    base = dict(out="o", round28_head="a" * 40, record=None, record_from=None, deal_list=None, expect=None,
                aov_production=False, shop20_production=False, shop21_production=None, shop22_production=None,
                shop25_production=None, round27_production=None, round27_head=None, arms=[CTRL], agents=[AGENT],
                lh_deal_list=None, list_sha256=None, seed_offset=963000, seeds=20, round28_production=None,
                round28_sizing=None, sizing_sha256=None, round28_verdict=None, verdict_sha256=None,
                round28_receipt=None, receipt_sha256=None, round28_amendment=None, amendment_sha256=None)
    return argparse.Namespace(**{**base, **kw})


def receipt(tmp_path, gate, head="a" * 40, name=None, **binds):
    """A receipt file as round28_check writes it on a gate's PASS, and its sha256."""
    doc = {"tool": "round28_check receipt", "gate": gate, "status": "PASS", "build_head": head, "binds": binds}
    p = tmp_path / (name or f"{gate}.receipt.json")
    p.write_text(json.dumps(doc))
    return str(p), hashlib.sha256(p.read_bytes()).hexdigest()


def test_precheck_parses_the_bytes_it_hashed(monkeypatch, tmp_path):
    """The list file is read once: the pairs sent to workers come from the bytes whose sha256 was checked, even if the
    file is read again elsewhere with other content (Sol code review MUST-FIX 3)."""
    import io
    import builtins
    import rust_shop_panel as rsp
    clear_env(monkeypatch)
    p = tmp_path / "l.txt"
    logged = f"{AGENT} 964000\n"                       # the bytes on disk, hashed and logged
    p.write_text(logged)
    other = f"{AGENT} 964001\n"                        # what a second read would see after a replacement
    real_open = builtins.open
    monkeypatch.setattr(rsp, "open", lambda f, *a, **k: io.StringIO(other) if str(f) == str(p) else real_open(f, *a, **k),
                        raising=False)
    sha = hashlib.sha256(logged.encode()).hexdigest()
    rp, rs = receipt(tmp_path, "smoke2")
    got = rsp.round28_precheck(pargs(round28_production="1", lh_deal_list=str(p), list_sha256=sha, round28_receipt=rp,
                                     receipt_sha256=rs))
    assert got == {AGENT: [964000]}
    assert json.loads(os.environ[rss.ROUND28_ADMISSION_ENV])["pairs"][CTRL] == {AGENT: [964000]}


AGENTS3 = [AGENT, AGENT2, "shop13c_s3+ov2"]


def test_precheck_gate_order_and_stage2_shape(monkeypatch, tmp_path):
    """Sol code review MUST-FIX 1 and 2 at the panel precheck (no model): each route waits on its gate's PASS receipt
    at the build head (smoke 1 before B1 smoke deals, smoke 2 before Stage 1a, identity-1a on the same list before
    Stage 1b, the Stage 2 smoke on the same sizing record before a measured chunk); a measured control is one aligned
    50-deal chunk on all three copies, B1 one chunk's committed list; Stage 2 needs the Mac or a logged amendment."""
    import rust_shop_panel as rsp
    t = tmp_path
    l1, s1 = _list(t, "s1.txt", [964000, 966010])
    ex, sex = _list(t, "ex.txt", [977000, 977049])
    ex2, sex2 = _list(t, "ex2.txt", [977049, 977050])
    sm, ssm = _list(t, "sm.txt", list(range(976200, 976220)))
    sz, ssz = _doc(t, "sizing.json", {"tool": "round28_check sizing", "go": True, "N": 2500, "N_run": 2000})
    am, sam = _doc(t, "am.json", {"round28_stage2_linux": True})
    r_s1, r_s2 = receipt(t, "smoke1", platform="linux", control_sha256="c" * 64), receipt(t, "smoke2")
    r_s1_mac = receipt(t, "smoke1", name="s1mac.json", platform="mac", control_sha256="c" * 64)
    r_s1_unbound = receipt(t, "smoke1", name="s1unbound.json")
    r_id, r_id_other = receipt(t, "identity-1a", list_sha256=s1), receipt(t, "identity-1a", name="o.json",
                                                                         list_sha256="0" * 64)
    r_st2 = receipt(t, "stage2-smoke", sizing_sha256=ssz)
    r_st2_other = receipt(t, "stage2-smoke", name="o2.json", sizing_sha256="0" * 64)
    r_old = receipt(t, "smoke1", head="b" * 40, name="old.json")
    r_chunk = receipt(t, "stage2-chunk", machine="mac", sizing_sha256=ssz, chunk_start=977000, control_sha256="c" * 64,
                      list_sha256=sex)
    rc_ = lambda r: dict(round28_receipt=r[0], receipt_sha256=r[1])  # noqa: E731
    p1 = dict(round28_production="1", lh_deal_list=str(l1), list_sha256=s1)
    p2 = dict(round28_production="2", round28_sizing=str(sz), sizing_sha256=ssz)
    exp3 = dict(agents=AGENTS3, seed_offset=977000, seeds=50)

    def run(machine="mac", **kw):
        clear_env(monkeypatch)
        monkeypatch.setattr(rsp, "round28_machine", lambda: machine, raising=False)
        try:
            rsp.round28_precheck(pargs(**kw))
            return "ok"
        except SystemExit as e:
            return str(e)
    ok = [dict(arms=[CTRL]),                                                   # smoke 1: no receipt
          dict(arms=[TREAT], **rc_(r_s1)),                                     # smoke 2 after smoke 1
          dict(arms=[TREAT], agents=[AGENT2], seed_offset=963020, seeds=40, **rc_(r_s1)),   # the supplement
          dict(arms=[CTRL], **p1, **rc_(r_s2)),                                # Stage 1a after smoke 2
          dict(arms=[TREAT], **p1, **rc_(r_id)),                               # Stage 1b after identity-1a
          dict(arms=[CTRL], **p2, seed_offset=976200, seeds=20),               # the Stage 2 smoke: no receipt
          dict(arms=[TREAT], **p2, lh_deal_list=str(sm), list_sha256=ssm),
          dict(arms=[CTRL], **p2, **exp3, **rc_(r_st2)),                       # a measured control chunk
          dict(arms=[CTRL], **p2, agents=AGENTS3, seed_offset=978950, seeds=50, **rc_(r_st2)),
          dict(arms=[TREAT], **p2, lh_deal_list=str(ex), list_sha256=sex, **rc_(r_chunk))]
    smoke_machine = lambda kw: "mac" if kw.get("round28_production") else "linux"  # noqa: E731
    for kw in ok:
        assert run(smoke_machine(kw), **kw) == "ok", kw
    assert run("mac", arms=[CTRL]) != "ok" and run("mac", arms=[TREAT], **rc_(r_s1)) != "ok"   # Sol r2 finding 1
    assert run("linux", arms=[TREAT], **rc_(r_s1_mac)) != "ok" and run("linux", arms=[TREAT], **rc_(r_s1_unbound)) != "ok"
    assert run("linux", arms=[CTRL], **p2, **exp3, **rc_(r_st2), round28_amendment=str(am), amendment_sha256=sam) == "ok"
    refused = [dict(arms=[TREAT]),                                             # B1 smoke before smoke 1
               dict(arms=[TREAT], **rc_(r_s2)), dict(arms=[TREAT], **rc_(r_old)),
               dict(arms=[TREAT], round28_receipt=r_s1[0], receipt_sha256="0" * 64),
               dict(arms=[CTRL], **p1), dict(arms=[CTRL], **p1, **rc_(r_s1)),  # Stage 1a before smoke 2
               dict(arms=[TREAT], **p1, **rc_(r_s2)), dict(arms=[TREAT], **p1, **rc_(r_id_other)),   # 1b
               dict(arms=[CTRL], **p2, **exp3),                                # a measured chunk before its smoke
               dict(arms=[CTRL], **p2, **exp3, **rc_(r_st2_other)),
               dict(arms=[CTRL], **p2, seed_offset=977001, seeds=49, **rc_(r_st2)),            # one copy, misaligned
               dict(arms=[CTRL], **p2, seed_offset=977000, seeds=50, **rc_(r_st2)),            # one copy
               dict(arms=[CTRL], **p2, agents=AGENTS3, seed_offset=977010, seeds=50, **rc_(r_st2)),
               dict(arms=[CTRL], **p2, agents=AGENTS3, seed_offset=977000, seeds=100, **rc_(r_st2)),
               dict(arms=[TREAT], **p2, lh_deal_list=str(ex2), list_sha256=sex2, **rc_(r_st2)),  # two chunks
               dict(arms=[TREAT], **p2, lh_deal_list=str(ex), list_sha256=sex, **rc_(r_st2)),    # Sol r2 finding 2
               dict(arms=[CTRL, TREAT], **p2, **exp3, **rc_(r_st2)),
               dict(arms=[CTRL], agents=["shop13c_s4+ov2"])]
    for kw in refused:
        assert run(smoke_machine(kw), **kw) != "ok", kw
    assert run("linux", arms=[CTRL], **p2, **exp3, **rc_(r_st2)) != "ok"      # Linux without an amendment
    bad_am, sbad = _doc(t, "bad_am.json", {"note": "no"})
    assert run("linux", arms=[CTRL], **p2, **exp3, **rc_(r_st2), round28_amendment=str(bad_am),
               amendment_sha256=sbad) != "ok"
    for doc in ({"N": 600, "N_run": 1}, {"N": 630, "N_run": 630}, {"N": 2500, "N_run": 2500},
                {"N": 650.0, "N_run": 650}, {"N": True, "N_run": 600}, {"N_run": 600}):
        szb, sszb = _doc(t, "szb.json", {"tool": "round28_check sizing", "go": True, **doc})
        assert run(arms=[CTRL], round28_production="2", round28_sizing=str(szb), sizing_sha256=sszb,
                   seed_offset=976200, seeds=20) != "ok", doc


def test_sizing_record_shape():
    """Sol code review MUST-FIX 2: the checker's sizing reader is the panel's (integer N, a multiple of 50, >= 600,
    N_run = min(N, 2000))."""
    rec = {"tool": "round28_check sizing", "go": True}
    with pytest.raises(r28.Refused):
        r28.stage2_deals({**rec, "N_run": 1})
    with pytest.raises(r28.Refused):
        r28.stage2_deals({**rec, "N": 2500, "N_run": 2500})
    assert r28.stage2_deals({**rec, "N": 650, "N_run": 650}) == range(977000, 977650)
    assert r28.stage2_deals({**rec, "N": 2850, "N_run": 2000}) == range(977000, 979000)


def test_stage2_chunk_partition_and_smoke_sets():
    """Sol code review MUST-FIX 1 and 2: Stage 2 counts exactly the aligned 50-deal partition; smoke 2 checks exactly s1
    on 963000-963019 (plus the full paired supplement), the Stage 2 smoke s1 on 976200-976219."""
    deals = range(977000, 977100)
    assert r28.aligned_chunks([(977000, 50), (977050, 50)], deals) == []
    assert r28.aligned_chunks([(977000, 30), (977030, 70)], deals)
    assert r28.aligned_chunks([(977000, 50)], deals)
    assert r28.smoke2_pairs("smoke", False) == {(1, d) for d in range(963000, 963020)}
    sup = r28.smoke2_pairs("smoke", True)
    assert len(sup) == 20 + 80 and (2, 963020) in sup and (3, 963059) in sup and (2, 963000) not in sup
    assert r28.smoke2_pairs("stage2", False) == {(1, d) for d in range(976200, 976220)}


def test_receipt_written_by_the_checker_admits_the_route(tmp_path):
    """A receipt round28_check writes on PASS is accepted by the panel's validator for its gate, head and binding, and
    only once per report."""
    import rust_shop_panel as rsp
    rep = tmp_path / "smoke1.json"
    rep.write_text("{}")
    out = {"path": "out/smoke1", "sha256": "f" * 64}
    rp = r28.write_receipt("smoke1", rep, "a" * 40, {}, [out], {"pins": "e" * 64})
    sha = hashlib.sha256(rp.read_bytes()).hexdigest()
    assert rsp.round28_receipt(str(rp), sha, "smoke1", "a" * 40)["outs"] == ["out/smoke1"]
    for gate, head in (("smoke2", "a" * 40), ("smoke1", "b" * 40)):
        with pytest.raises(SystemExit):
            rsp.round28_receipt(str(rp), sha, gate, head)
    with pytest.raises(r28.Refused):
        r28.no_receipt_yet(rep)


def test_panel_export_after_helps(monkeypatch, tmp_path):
    """SHOULD-FIX: the descriptive B1 panel is exported through rust_shop_panel's --record-from on the Round 28 route,
    after the logged HELPS verdict and round28_check's PASS `panel` receipt binding the results file's sha256; without
    the receipt, with other results bytes or another verdict it is refused (no game is played)."""
    import rust_shop_panel as rsp
    t = tmp_path
    res = {"seed_offset": 100000, "n": 300, "thresholds": {"x": 1},
           "results": [{"agent": a, "arm": TREAT, "rows": [{"seed": d} for d in range(100000, 100300)]} for a in AGENTS3]}
    rf, rsha = _doc(t, "results.json", res)
    v, sv = _doc(t, "v.json", {"tool": "round28_check stage2", "route": "HELPS", "status": "PASS"})
    vn, svn = _doc(t, "vn.json", {"tool": "round28_check stage2", "route": "NOT SHOWN (inconclusive)"})
    rp = receipt(t, "panel", verdict_sha256=sv, results_sha256=rsha)
    other = receipt(t, "panel", name="other.json", verdict_sha256=sv, results_sha256="0" * 64)
    got = []
    monkeypatch.setattr(rsp, "record_results", lambda args, results, th: got.append((th, len(results))))

    def run(*argv):
        clear_env(monkeypatch)
        monkeypatch.setattr(sys, "argv", ["rust_shop_panel.py", "--agents", *AGENTS3, "--arms", TREAT, "--seed-offset",
                                          "100000", "--seeds", "300", "--record", "--record-from", str(rf),
                                          "--round28-head", "a" * 40, *map(str, argv)])
        try:
            rsp.main()
            return "ok"
        except SystemExit as e:
            return str(e)
    assert run("--round28-verdict", v, "--verdict-sha256", sv, "--round28-receipt", rp[0], "--receipt-sha256",
               rp[1]) == "ok" and got == [({"x": 1}, 3)]
    assert run("--round28-verdict", v, "--verdict-sha256", sv) != "ok"
    assert run("--round28-verdict", v, "--verdict-sha256", sv, "--round28-receipt", other[0], "--receipt-sha256",
               other[1]) != "ok"
    assert run("--round28-verdict", vn, "--verdict-sha256", svn, "--round28-receipt", rp[0], "--receipt-sha256",
               rp[1]) != "ok"
    assert len(got) == 1


def test_panel_check_refuses_without_helps_or_games(tmp_path):
    """round28_check panel: another verdict, or a non-HELPS one, refuses; an out without the 900 B1 games fails its
    gates and writes no receipt."""
    t = tmp_path
    v, sv = _doc(t, "v.json", {"tool": "round28_check stage2", "route": "HELPS", "status": "PASS"})
    vn, svn = _doc(t, "vn.json", {"tool": "round28_check stage2", "route": "HURTS", "status": "PASS"})
    out = t / "panel"
    out.mkdir()
    (out / "results.json").write_text(json.dumps({"results": []}))
    (out / "manifest.json").write_text(json.dumps({"inputs": {"verdict_sha256": sv}, "round28": "panel"}))
    base = ["panel", "--panel", str(out), "--build-head", "a" * 40]
    assert r28.main([*base, "--verdict", str(v), "--verdict-sha256", "0" * 64, "--out", str(t / "p0.json")]) == 2
    assert r28.main([*base, "--verdict", str(vn), "--verdict-sha256", svn, "--out", str(t / "p1.json")]) == 2
    assert r28.main([*base, "--verdict", str(v), "--verdict-sha256", sv, "--out", str(t / "p2.json")]) == 1
    assert not r28.receipt_path(t / "p2.json").exists()


# ------------------------------------------------------------------------------------------------ CLI
class Reached(Exception):
    pass


class NoPool:
    def __init__(self, *a, **kw):
        raise Reached


@pytest.fixture
def cli(monkeypatch, tmp_path):
    import rust_shop_panel as rsp
    if not (ROOT / rsp.agent_row(AGENT)[0]).exists():
        pytest.skip("model absent (the manifest hashes it)")
    monkeypatch.setattr(rsp, "ProcessPoolExecutor", NoPool)
    monkeypatch.setattr(rsp, "git_state", lambda: ("a" * 40, []))
    machine = {"now": "mac"}                                          # Stage 2's machine (plan section 7)
    monkeypatch.setattr(rsp, "round28_machine", lambda: machine["now"])

    def run(*argv, agents=(AGENT,), on="mac"):
        clear_env(monkeypatch)
        machine["now"] = on
        monkeypatch.setattr(sys, "argv", ["rust_shop_panel.py", "--agents", *agents, *map(str, argv)])
        try:
            rsp.main()
        except Reached:
            return "ok"
        except SystemExit as e:
            return str(e)
        return "returned"
    run.tmp = tmp_path
    return run


def _list(tmp_path, name, deals, agent=AGENT):
    p = tmp_path / name
    p.write_text("".join(f"{agent} {d}\n" for d in deals))
    return p, hashlib.sha256(p.read_bytes()).hexdigest()


def _doc(tmp_path, name, doc):
    p = tmp_path / name
    p.write_text(json.dumps(doc))
    return p, hashlib.sha256(p.read_bytes()).hexdigest()


def test_cli_permission_table(cli):
    """Section 9 at the CLI: each Round 28 route accepted with its hashes, refused without them, for other arms or
    deals, and with the Round 27 / shop25 production flags."""
    t, H = cli.tmp, "a" * 40
    head = ("--round28-head", H)
    l1, s1 = _list(t, "s1.txt", [964000, 966010])
    sm, ssm = _list(t, "sm.txt", list(range(976200, 976220)))
    ex, sex = _list(t, "ex.txt", [977000, 977049])
    sz, ssz = _doc(t, "sizing.json", {"tool": "round28_check sizing", "go": True, "N": 2850, "N_run": 2000})
    nogo, snogo = _doc(t, "nogo.json", {"tool": "round28_check sizing", "go": False, "N": 2850, "N_run": 2000})
    v, sv = _doc(t, "v.json", {"tool": "round28_check stage2", "route": "HELPS"})
    vn, svn = _doc(t, "vn.json", {"tool": "round28_check stage2", "route": "NOT SHOWN (inconclusive)"})
    p2 = ("--round28-production", 2, "--round28-sizing", sz, "--sizing-sha256", ssz)
    rc_ = lambda r: ("--round28-receipt", r[0], "--receipt-sha256", r[1])  # noqa: E731
    r_s1, r_s2 = receipt(t, "smoke1", platform="linux", control_sha256="c" * 64), receipt(t, "smoke2")
    r_id = receipt(t, "identity-1a", list_sha256=s1)
    r_st2 = receipt(t, "stage2-smoke", sizing_sha256=ssz)
    r_chunk = receipt(t, "stage2-chunk", machine="mac", sizing_sha256=ssz, chunk_start=977000, control_sha256="c" * 64,
                      list_sha256=sex)
    ok = [("--round28-production", 1, "--lh-deal-list", l1, "--list-sha256", s1, "--arms", TREAT, "--out", t / "o1", *head,
           *rc_(r_id)),
          ("--round28-production", 1, "--lh-deal-list", l1, "--list-sha256", s1, "--arms", CTRL, "--out", t / "o2", *head,
           *rc_(r_s2)),
          ("--arms", CTRL, "--seed-offset", 963000, "--seeds", 20, "--out", t / "o3", *head),                  # smoke 1
          ("--arms", TREAT, "--seed-offset", 963000, "--seeds", 20, "--out", t / "o4", *head, *rc_(r_s1)),     # smoke 2
          (*p2, "--arms", CTRL, "--seed-offset", 976200, "--seeds", 20, "--out", t / "o5", *head),
          (*p2, "--lh-deal-list", sm, "--list-sha256", ssm, "--arms", TREAT, "--out", t / "o6", *head),
          (*p2, "--lh-deal-list", ex, "--list-sha256", sex, "--arms", TREAT, "--out", t / "o8", *head, *rc_(r_chunk)),
          ("--round28-verdict", v, "--verdict-sha256", sv, "--arms", TREAT, "--seed-offset", 100000, "--seeds", 300,
           "--out", t / "o9", *head),
          ("--arms", CTRL, "--seed-offset", 100000, "--seeds", 300)]                          # ordinary panel use
    smoke = lambda argv: "linux" if 963000 in argv else "mac"  # noqa: E731  (the smoke deals: Linux only)
    for argv in ok:
        assert cli(*argv, on=smoke(argv)) == "ok", argv
    assert cli("--arms", CTRL, "--seed-offset", 963000, "--seeds", 20, "--out", t / "o12", *head) != "ok"  # Mac smoke
    assert cli(*p2, "--arms", CTRL, "--seed-offset", 977000, "--seeds", 50, "--out", t / "o10", *head, *rc_(r_st2),
               agents=(AGENT, AGENT2, "shop13c_s3+ov2")) == "ok"
    assert cli(*p2, "--arms", CTRL, "--seed-offset", 977000, "--seeds", 50, "--out", t / "o7", *head,
               *rc_(r_st2)) != "ok"                                                           # one copy (MUST-FIX 2)
    assert cli(*p2, "--lh-deal-list", ex, "--list-sha256", sex, "--arms", TREAT, "--out", t / "o13", *head,
               *rc_(r_st2)) != "ok"                                                           # Sol r2 finding 2
    assert cli("--arms", TREAT, "--seed-offset", 963000, "--seeds", 20, "--out", t / "o11", *head,
               on="linux") != "ok"                                                            # no receipt
    refused = [("--arms", TREAT, "--seed-offset", 963000, "--seeds", 20),                     # B1 without the head
               ("--arms", TREAT, "--seed-offset", 100000, "--seeds", 300, "--out", t / "r", *head),
               ("--arms", TREAT, "--seed-offset", 966600, "--seeds", 5, "--out", t / "r", *head),
               ("--arms", TREAT, "--seed-offset", 964000, "--seeds", 5, "--out", t / "r", *head),
               ("--round28-production", 1, "--arms", TREAT, "--seed-offset", 964000, "--seeds", 5, "--out", t / "r", *head),
               ("--round28-production", 1, "--lh-deal-list", l1, "--arms", TREAT, "--out", t / "r", *head),
               ("--round28-production", 1, "--lh-deal-list", l1, "--list-sha256", "0" * 64, "--arms", TREAT,
                "--out", t / "r", *head),
               ("--round28-production", 1, "--lh-deal-list", l1, "--list-sha256", s1, "--arms", "LH2RRAOa4",
                "--out", t / "r", *head),
               ("--round28-production", 1, "--lh-deal-list", l1, "--list-sha256", s1, "--arms", TREAT, *head),
               ("--round28-production", 1, "--lh-deal-list", l1, "--list-sha256", s1, "--arms", TREAT, "--out", t / "r"),
               ("--round28-production", 1, "--lh-deal-list", l1, "--list-sha256", s1, "--round27-production", "A",
                "--arms", TREAT, "--out", t / "r", *head),
               ("--round28-production", 1, "--lh-deal-list", l1, "--list-sha256", s1, "--shop25-production", "B",
                "--arms", TREAT, "--out", t / "r", *head),
               ("--round28-production", 1, "--lh-deal-list", l1, "--list-sha256", s1, "--arms", TREAT, "--out", t / "r",
                "--record", *head),
               ("--round28-production", 1, "--lh-deal-list", _list(t, "x.txt", [966600])[0], "--list-sha256",
                _list(t, "x.txt", [966600])[1], "--arms", TREAT, "--out", t / "r", *head),
               ("--round28-production", 2, "--arms", CTRL, "--seed-offset", 977000, "--seeds", 50, "--out", t / "r", *head),
               ("--round28-production", 2, "--round28-sizing", sz, "--sizing-sha256", "0" * 64, "--arms", CTRL,
                "--seed-offset", 977000, "--seeds", 50, "--out", t / "r", *head),
               ("--round28-production", 2, "--round28-sizing", nogo, "--sizing-sha256", snogo, "--arms", CTRL,
                "--seed-offset", 977000, "--seeds", 50, "--out", t / "r", *head),
               (*p2, "--arms", CTRL, "--seed-offset", 978990, "--seeds", 20, "--out", t / "r", *head),   # past N_run
               (*p2, "--arms", TREAT, "--seed-offset", 977000, "--seeds", 50, "--out", t / "r", *head),  # B1 needs a list
               (*p2, "--lh-deal-list", _list(t, "y.txt", [976200])[0], "--list-sha256", _list(t, "y.txt", [976200])[1],
                "--arms", TREAT, "--out", t / "r", *head),                                       # not the full smoke list
               (*p2, "--arms", CTRL, "--seed-offset", 976200, "--seeds", 30, "--out", t / "r", *head),
               ("--arms", CTRL, "--seed-offset", 976200, "--seeds", 20),                         # reserved, no flag
               ("--arms", CTRL, "--seed-offset", 977000, "--seeds", 20, "--out", t / "r", *head),
               ("--round28-verdict", vn, "--verdict-sha256", svn, "--arms", TREAT, "--seed-offset", 100000, "--seeds", 300,
                "--out", t / "r", *head),
               ("--round28-verdict", v, "--verdict-sha256", "0" * 64, "--arms", TREAT, "--seed-offset", 100000,
                "--seeds", 300, "--out", t / "r", *head),
               ("--round28-production", 1, "--lh-deal-list", l1, "--list-sha256", s1, "--arms", TREAT, "--out", t / "r",
                "--round27-head", H, *head)]
    for argv in refused:
        assert cli(*argv) != "ok", argv
    assert cli(*p2, "--arms", CTRL, "--seed-offset", 976200, "--seeds", 20, "--out", t / "r2", *head,
               agents=(AGENT2,)) != "ok"                                                     # the smoke is s1 only


def test_cli_manifest_and_admission_env(cli, monkeypatch):
    """The Round 28 manifest carries its own `round28` key (Round 27's is unchanged) and the admission's hash; a
    pre-set admission variable is refused."""
    import rust_shop_panel as rsp
    t, H = cli.tmp, "a" * 40
    l1, s1 = _list(t, "s1.txt", [964000, 966010])
    rp, rs = receipt(t, "identity-1a", list_sha256=s1)
    assert cli("--round28-production", 1, "--lh-deal-list", l1, "--list-sha256", s1, "--arms", CTRL, TREAT,
               "--out", t / "m", "--round28-head", H, "--round28-receipt", rp, "--receipt-sha256", rs) == "ok"
    m = json.loads((t / "m" / "manifest.json").read_text())
    assert m["round28"] == "stage1" and "round27" not in m and m["git"] == H and m["inputs"]["list_sha256"] == s1
    assert m["inputs"]["receipt_sha256"] == rs
    assert m["admission_sha256"] and m["deals"]["file_sha256"] == s1
    clear_env(monkeypatch)
    monkeypatch.setenv(rss.ROUND28_ADMISSION_ENV, "{}")
    monkeypatch.setattr(sys, "argv", ["rust_shop_panel.py", "--agents", AGENT, "--arms", CTRL, "--seed-offset", "963000",
                                      "--seeds", "2"])
    with pytest.raises(SystemExit, match="only the Round 28 precheck"):
        rsp.main()


def test_run_job_refuses_a_changed_b1(monkeypatch):
    import rust_shop_panel as rsp
    if not (ROOT / rsp.agent_row(AGENT)[0]).exists():
        pytest.skip("model absent (identity reads it)")
    monkeypatch.setattr(rao, "B1_ACTIVE", rao.B1Config(floor=25))
    with pytest.raises(SystemExit, match="not the frozen B1"):
        rsp.run_job((AGENT, TREAT, 1, 963020, {}))


# ------------------------------------------------------------------------------------------------ checker pieces
def test_sign_flip_exact_and_monte_carlo(monkeypatch):
    """Exact over 2^m for m <= 20; the Monte Carlo route (default_rng(28)) agrees with exact on a small m; ties count."""
    net = [1, 1, 1, -1, 2, 0, 0, 1]
    ex = r28.sign_flip(net)
    assert ex["exact"] and ex["m"] == 6 and ex["S"] == 5
    xs = [1, 1, 1, -1, 2, 1]
    from itertools import product
    want = sum(abs(sum(s * x for s, x in zip(sg, xs))) >= 5 for sg in product((1, -1), repeat=6)) / 64
    assert ex["p"] == pytest.approx(want)
    monkeypatch.setattr(r28, "FLIP_EXACT_MAX", 0)
    monkeypatch.setattr(r28, "FLIP_DRAWS", 200_000)
    mc = r28.sign_flip(net)
    assert not mc["exact"] and abs(mc["p"] - want) < 0.01
    monkeypatch.setattr(r28, "FLIP_BATCH", 7_000)
    assert r28.sign_flip(net)["p"] == mc["p"]                 # batch-size free
    assert r28.sign_flip([0, 0])["p"] == 1.0


def test_sizing_and_go_rule():
    sz = r28.sizing(0.0)
    assert sz["N"] == 600 and sz["N_run"] == 600
    s = 0.03
    raw = 7.85 * (1.1 * s) ** 2 / 0.002 ** 2
    sz = r28.sizing(s)
    assert sz["N"] == max(600, -(-int(np.ceil(raw)) // 50) * 50) and sz["N_run"] == min(sz["N"], 2000)
    big = r28.sizing(0.08)
    assert big["N"] > 2000 and big["N_run"] == 2000 and big["power_at_2000"] < 0.5
    W = {"flips": {"net": 10}}
    M = {"trades": 15, "trades_per_copy": {"1": 5, "2": 5, "3": 5}, "scorer_failure": {"attempts": 0, "failures": 0}}
    assert r28.go_rule(True, W, M, {"N_run": 2000})["go"]
    assert not r28.go_rule(True, {"flips": {"net": 9}}, M, {"N_run": 2000})["go"]
    assert not r28.go_rule(True, W, {**M, "trades_per_copy": {"1": 13, "2": 2, "3": 0}}, {"N_run": 2000})["go"]
    assert not r28.go_rule(True, W, M, {"N_run": 600})["go"]          # projected 5 x 600 / 1850 < 5
    assert not r28.go_rule(True, W, {**M, "scorer_failure": {"attempts": 100, "failures": 2}}, {"N_run": 2000})["go"]
    assert not r28.go_rule(False, W, M, {"N_run": 2000})["go"]


def test_stage2_routes():
    fr0 = {"attempts": 0, "failures": 0}
    tr = {"1": 5, "2": 5, "3": 5}
    P = {"lower": 0.001, "upper": 0.01}
    assert r28.route_of(True, fr0, P, {"p": 0.04, "sum": 3}, tr) == r28.HELPS
    assert r28.route_of(True, fr0, P, {"p": 0.06, "sum": 3}, tr) == r28.NS_POS
    assert r28.route_of(True, fr0, P, {"p": 0.04, "sum": 3}, {**tr, "2": 4}) == r28.NS_POS
    assert r28.route_of(True, fr0, {"lower": -0.01, "upper": -0.001}, {"p": 0.04, "sum": -3}, tr) == r28.HURTS
    assert r28.route_of(True, fr0, {"lower": -0.01, "upper": 0.01}, {"p": 0.5, "sum": 1}, tr) == r28.NS_INC
    assert r28.route_of(True, {"attempts": 100, "failures": 2}, P, {"p": 0.01, "sum": 3}, tr) == r28.INVALID
    assert r28.route_of(False, fr0, P, {"p": 0.01, "sum": 3}, tr) == r28.INVALID


def _stage2_world(monkeypatch, tmp_path, scorer_fail=0):
    """cmd_stage2 with its inputs stubbed (a 50-deal Stage 2, one counted chunk, every gate passing) and its official
    directory in tmp_path; B1 eval rows with `scorer_fail` failures in 100 attempts."""
    monkeypatch.setattr(r28, "OFFICIAL_DIR", tmp_path / "out")
    sz = {"tool": "round28_check sizing", "go": True, "N": 600, "N_run": 600}
    monkeypatch.setattr(r28, "sizing_doc", lambda path, sha: (sz, "s" * 64))
    monkeypatch.setattr(r28, "stage2_deals", lambda _sz: range(977000, 977050))
    monkeypatch.setattr(r28, "read_schedule", lambda path: [{"chunk": "1", "start": "977000", "n": "50",
                                                             "machine": "mac"}])
    ev_ = {"kind": "eval", "current_attempt": 50, "preflight_attempts": 50, "current_fail": 0, "preflight_fail": 0,
           "scorer_fail": scorer_fail}
    ctrl = {(k, d): {"row": {"won": 0}, "blinds": []} for k in (1, 2, 3) for d in range(977000, 977050)}
    treat = {(1, 977000): {"row": {"won": 1, "b1_swaps": 1}, "b1_log": [{**ev_, "firing_stop": "b1_swap",
                                                                         "outcome": "swap"}], "blinds": []}}
    monkeypatch.setattr(r28, "check_chunk", lambda r, head, gates, sha: (ctrl, treat))
    return ["stage2", "--schedule", "x", "--sizing", "s", "--sizing-sha256", "s" * 64, "--build-head", "a" * 40]


def test_stage2_readout_once_and_scorer_ceiling(monkeypatch, tmp_path, capsys):
    """SHOULD-FIX: the Stage 2 readout has one fixed destination, created once and only on a valid route; a scorer
    failure rate above 1% is INVALID EVIDENCE with exit 1 and its numerator and denominator kept in a diagnosis file,
    which leaves the official destination free and prints no measure."""
    argv = _stage2_world(monkeypatch, tmp_path, scorer_fail=2)
    assert r28.main(argv) == 1
    out = capsys.readouterr().out
    assert "P2" not in out and "2 / 100" in out
    assert not (tmp_path / "out" / r28.STAGE2_READOUT).exists()
    (diag,) = (tmp_path / "out" / "diagnosis").iterdir()
    d = json.loads(diag.read_text())
    assert d["status"] == r28.INVALID and d["route"] == r28.INVALID and d["scorer_failure"]["failures"] == 2
    assert "measures" not in d
    argv = _stage2_world(monkeypatch, tmp_path, scorer_fail=0)
    assert r28.main(argv) == 0 and json.loads((tmp_path / "out" / r28.STAGE2_READOUT).read_text())["route"]
    assert r28.main(argv) == 2                                  # refused: written once


def test_stage1_official_destinations(monkeypatch, tmp_path):
    """SHOULD-FIX: Stage 1's readout and sizing record have fixed, distinct destinations; an existing one refuses the
    run before any work; a gate failure writes a diagnosis and leaves both free."""
    monkeypatch.setattr(r28, "OFFICIAL_DIR", tmp_path / "out")
    assert r28.official(r28.STAGE1_READOUT) != r28.official(r28.SIZING_RECORD)
    gates = r28.new_gates()
    gates["pins"].append("copy 1 deal 964000: x")
    monkeypatch.setattr(r28, "stage1_inputs", lambda a: ({}, {1: [964000]}, "l" * 64, gates))
    monkeypatch.setattr(r28, "outs_of", lambda paths: [])
    argv = ["stage1", "--pins", "p", "--list", "l", "--rerun", "r", "--b1", "b", "--build-head", "a" * 40]
    monkeypatch.setattr(r28, "sha256_file", lambda p: "0" * 64)
    assert r28.main(argv) == 1
    assert not r28.official(r28.STAGE1_READOUT).exists() and not r28.official(r28.SIZING_RECORD).exists()
    assert len(list((tmp_path / "out" / "diagnosis").iterdir())) == 1
    r28.official(r28.SIZING_RECORD).write_text("{}")
    assert r28.main(argv) == 2


def test_stage1_pass_path_writes_both_once(monkeypatch, tmp_path, capsys):
    """Sol code review MUST-FIX 7 and SHOULD-FIX 1 on the Stage 1 PASS path (inputs stubbed, every gate passing): the
    readout and the sizing record are created at their fixed destinations, the readout prints each copy's sign-flip
    test and holds it, and a second run refuses."""
    monkeypatch.setattr(r28, "OFFICIAL_DIR", tmp_path / "out")
    pairs = [(k, d) for k in (1, 2, 3) for d in (964000, 964001, 966000)]
    lists = {k: [d for kk, d in pairs if kk == k] for k in (1, 2, 3)}
    ev_ = {"kind": "eval", "current_attempt": 1, "preflight_attempts": 1, "current_fail": 0, "preflight_fail": 0,
           "scorer_fail": 0}
    rerun = {x: {"row": {"won": 0}, "blinds": [], "seconds_per_game": 300.0} for x in pairs}
    b1 = {x: {"row": {"won": int(x[0] == 1), "b1_swaps": 0}, "b1_log": [{**ev_, "firing_stop": "floor0"}],
              "blinds": [], "seconds_per_game": 310.0} for x in pairs}
    monkeypatch.setattr(r28, "stage1_inputs", lambda a: ({}, lists, "l" * 64, r28.new_gates()))
    monkeypatch.setattr(r28, "outs_of", lambda paths: [])
    monkeypatch.setattr(r28, "arm_checks", lambda outs, arm, want, *a: rerun if arm == CTRL else b1)
    monkeypatch.setattr(r28, "stage1_lists", lambda mac: (lists, {"pool": set(pairs)}))
    monkeypatch.setattr(r28, "is_trigger", lambda g: True)
    monkeypatch.setattr(r28, "identity_failures", lambda *a: [])
    monkeypatch.setattr(r28, "pair_gates", lambda *a: None)
    monkeypatch.setattr(r28, "sha256_file", lambda p: "0" * 64)
    argv = ["stage1", "--pins", "p", "--list", "l", "--rerun", "r", "--b1", "b", "--build-head", "a" * 40]
    assert r28.main(argv) == 0
    out = capsys.readouterr().out
    assert "per copy 1:" in out and "sign-flip p" in out
    R = json.loads(r28.official(r28.STAGE1_READOUT).read_text())
    sz = json.loads(r28.official(r28.SIZING_RECORD).read_text())
    assert R["measures"]["wins"]["copies"]["1"]["sign_flip"]["m"] == 3 and sz["tool"] == r28.SIZING_TOOL
    assert r28.main(argv) == 2


def rrlog(stop, blinds=23, ante=8, rerolls=0, eb=10, visit=20):
    head = {"kind": "eval", "k": 0, "seed": 1, "ante": ante, "visit": visit, "step": 200, "blinds_done": blinds,
            "events_before": eb, "hash_before": "h", "outcome": "no_pass", "firing_stop": stop,
            "firing_rerolls": rerolls, "firing_swap_k": -1, "firing_evaluations": rerolls + 1, "firing_spend": 0}
    rows = [head]
    for j in range(rerolls):
        rows += [{**head, "kind": "reroll", "k": j + 1}, {**head, "k": j + 1}]
    return rows


def test_pool_skips_and_stage2_list():
    """Pool = exit-23 floor stops; skips = every exit-23 illegal stop plus the first 10 per copy by the r28skip hash;
    Stage 2's list adds the r28skipB % 10 sample."""
    games = {}
    for d in range(966000, 966040):
        stop = "floor" if d % 7 == 0 else "illegal" if d == 966003 else "cash_joker"
        games[(1, d)] = {"row": {"seed": d}, "rr_log": rrlog(stop)}
    games[(1, 966041)] = {"row": {"seed": 966041}, "rr_log": rrlog("floor", blinds=20, ante=7)}
    games[(1, 966042)] = {"row": {"seed": 966042}, "rr_log": []}
    pool, illegal, hashed = r28.pool_and_skips(games)
    assert pool == {(1, d) for d in range(966000, 966040) if d % 7 == 0} and illegal == {(1, 966003)}
    others = [d for d in range(966000, 966040) if d % 7 and d != 966003]
    assert hashed == {(1, d) for d in sorted(others, key=lambda d: r28.h("r28skip", 1, d))[:10]}
    assert r28.h("r28skip", 1, 966000) == hashlib.sha256(b"r28skip:1:966000").hexdigest()
    lst = r28.stage2_list(games, (1,), sorted(d for _, d in games))[1]
    assert lst == sorted({d for d in range(966000, 966040) if d % 7 == 0 or d == 966003} |
                         {d for d in others if int(r28.h("r28skipB", 1, d), 16) % 10 == 0})


def ev(action, rule="", ante=8, phase="shop"):
    return {"seed": 1, "ante": ante, "phase": phase, "action": action, "key": "", "set": "", "cost": 0, "dollars": 9,
            "rule": rule}


def b1row(kind, k, **kw):
    r = {c: "" for c in rao.B1_LOG_COLUMNS}
    r.update(kind=kind, k=k, seed=1, ante=8, visit=20, step=201, blinds_done=23, events_before=11, hash_before="h2",
             rr_rerolls=1, **kw)
    return r


def b1_game(stepped=True):
    """A B1-arm game shape at exit 23: RR78 rerolled once then stopped on its floor; B1 rerolled once then stopped
    floor0 (stepped) or stopped floor0 at its first look."""
    rr = rrlog("floor", rerolls=1)
    events = [ev("BuyCard", ante=7)] * 10 + [ev("Reroll", "RR")]
    look = dict(outcome="no_pass", failed=0, guard=0, held_bull=0, held_bootstraps=0, reroll_legal=1, current_attempt=1,
                current_fail=0, **{c: 0 for c in rao.PAIR_COUNTS})
    if stepped:
        rows = [b1row("eval", 1, dollars=9, look_price=6, **look),
                b1row("reroll", 2, price=6, dollars_before=9, dollars_after=3, floor=0),
                b1row("eval", 2, dollars=3, look_price=7, **look)]
        events += [{**ev("Reroll", "B1R"), "cost": 6}]
    else:
        rows = [b1row("eval", 1, dollars=4, look_price=6, **look)]
    rer = [r for r in rows if r["kind"] == "reroll"]
    summ = {"firing_evaluations": len(rows) - len(rer), "firing_rerolls": len(rer), "firing_spend": 6 * len(rer),
            "firing_stop": "floor0", "firing_swap_k": -1}
    for r in rows:
        r.update(summ)
    events += [ev("NextRound")]
    n = len(rer)
    counts = {c: 0 for c in rao.B1Tracker.COLUMNS}
    counts.update(firings=1, evaluations=len(rows) - n, rerolls=n, spend=6 * n, steps=n, stop_floor0=1,
                  out_no_pass=len(rows) - n, current_attempts=len(rows) - n)
    row = {"seed": 1, "blinds": 23, "won": 0, "steps": 100 + n, "engine_steps": 100 + n, "agent_steps": 90,
           "rule_swaps": 9, "rr_steps": 1, **{f"b1_{c}": v for c, v in counts.items()}}
    return {"row": row, "rr_log": rr, "events": events, "b1_log": rows, "b1_track": [], "arm": TREAT}


def test_b1_log_checks():
    """B1's per-game gate on a fixture: passes as built; each mutation fails (a stop the gate table does not give, a
    debit other than the price, an unlabelled step, a counter, consequence 3 off the trigger)."""
    for st in (True, False):
        g = b1_game(st)
        assert r28.b1_failures("x", g) == ([], []), st
    g = b1_game()
    g["b1_log"][-1]["look_price"] = 1                        # 3 - 1 >= 0: the gate table says reroll, not floor0
    assert r28.b1_failures("x", g)[0]
    g = b1_game()
    g["b1_log"][1]["dollars_after"] = 4
    assert r28.b1_failures("x", g)[1]
    g = b1_game()
    g["events"][-2]["rule"] = "RR"
    assert r28.b1_failures("x", g)[0]
    g = b1_game()
    g["row"]["b1_spend"] = 5
    assert r28.b1_failures("x", g)[1]
    g = b1_game()
    g["rr_log"] = rrlog("cash_joker", rerolls=1)
    assert r28.b1_failures("x", g)[0]                         # B1 rows off the trigger
    g["b1_log"], g["events"] = [], [e for e in g["events"] if e["rule"] != "B1R"]
    g["row"].update({f"b1_{c}": 0 for c in rao.B1Tracker.COLUMNS})
    assert r28.b1_failures("x", g) == ([], [])
    g = b1_game()
    g["b1_log"], g["row"]["b1_firings"] = [], 0
    assert r28.b1_failures("x", g)[0]                         # a trigger without an eval row


def b1_swap_game(rr_sold=True):
    """A B1-arm game whose first look trades (sale of j_mime, sid 50, bought by RR at Ante 6; buy of j_wee, sid 60):
    the b1_log, events, counters, b1_track row and the RR row B1 closes."""
    g = b1_game(stepped=False)
    sale = dict(outcome="swap", sell_key="j_mime", sell_sid=50, buy_key="j_wee", buy_sid=60, cost=6, sell_value=3,
                a=1, r=0.3, lb=2.0, sale_hash="s", buy_hash="b", sale_credit=3, buy_price_live=6,
                dollars_after_trade=1, passing=1, preflight_attempts=1, preflight_ok=1, pairs_legal=1)
    row = g["b1_log"][0]
    row.update(dollars=4, **sale, firing_stop="b1_swap", firing_swap_k=1)
    g["events"] = g["events"][:-1] + [{**ev("SellJoker", "B1"), "key": "j_mime", "dollars": 4},
                                      {**ev("BuyCard", "B1"), "key": "j_wee", "cost": 6, "dollars": 7}, ev("NextRound")]
    g["row"].update(steps=102, engine_steps=102, b1_steps=2, b1_swaps=1, b1_swaps_first_look=1, b1_stop_floor0=0,
                    b1_stop_b1_swap=1, b1_out_no_pass=0, b1_out_swap=1, b1_passing=1, b1_preflight_attempts=1,
                    b1_preflight_ok=1, b1_pairs_legal=1)
    t0 = {c: "" for c in rao.RR_TRACK_COLUMNS}
    g["b1_track"] = [dict(t0, seed=1, swap_no=1, step=201, sold_key="j_mime", sold_sid=50, bought_key="j_wee",
                          bought_sid=60, k=1)]
    g["rr_track"] = [dict(t0, seed=1, swap_no=1, step=150, bought_key="j_mime", bought_sid=50, k=0,
                          **({"removed_by": "B1", "removed_step": 201} if rr_sold else {}))]
    return g


def _m_scorer(g):
    g["b1_log"][0]["scorer_fail"] = 1                        # a failed look (failed=0 logged) followed by a reroll,
    g["row"]["b1_scorer_fail"] = 1                           # with matching counters (Sol's probe)


def _m_counts(g):
    g["b1_log"][0].update(preflight_attempts=1, preflight_ok=0, preflight_fail=0)   # counts that do not add up
    g["row"]["b1_preflight_attempts"] = 1


def _m_step(g):
    for r in g["b1_log"]:
        r["step"] = -1                                       # a self-reported cut off RR78's firing entry + rerolls


def _m_price(g):
    g["events"][-2]["cost"] = 5                              # the B1R event's price is not the reroll row's


def _m_ante(g):
    g["events"][-2]["ante"] = 7


def _m_open(g):
    g["rr_track"][0].update(removed_by="", removed_step="")  # the sold RR buy left open


def _m_label(g):
    g["rr_track"][0]["removed_by"] = "destroyed"             # mislabelled close


def _m_bought(g):
    g["b1_track"][0]["bought_sid"] = 61


def _m_cash(g):
    g["b1_log"][0].update(dollars=-2, sell_value=3, sale_credit=3, cost=1, buy_price_live=1, a=0, dollars_after_trade=0)
    g["events"][-3]["dollars"] = -2
    g["events"][-2].update(cost=1, dollars=1)                # raw cash below 0 before the sale


@pytest.mark.parametrize("mutate,swap", [(_m_scorer, False), (_m_counts, False), (_m_step, False), (_m_price, False),
                                         (_m_ante, False), (_m_open, True), (_m_label, True), (_m_bought, True),
                                         (_m_cash, True)])
def test_b1_validity_from_the_evidence(mutate, swap):
    """Sol code review MUST-FIX 6: B1's validity comes from the counts, the RR78 firing, the events and the retention
    rows, not from the log's own `failed` bit, its stated cut step or a row count: each mutation fails."""
    g = b1_swap_game() if swap else b1_game()
    assert r28.b1_failures("x", g) == ([], [])
    mutate(g)
    ex, acc = r28.b1_failures("x", g)
    assert ex or acc


def test_b1_checks_pass_on_the_fixture_path(monkeypatch):
    """The event, retention and log checks hold on what the real fire_b1 path emits (engine shop states, events built
    by rust_scripted_shop.event in on_step, the trackers): a reroll then a trade."""
    looks = {"n": 0}
    real_eval = rao.evaluate

    def counting(*a, **k):
        looks["n"] += 1
        return real_eval(*a, **k)

    def scores(self, base):                                  # no pair passes at the first look; any new joker after
        new = sum(rao.key_of(j) not in JOKERS5 for j in base["areas"]["jokers"])
        return np.full(len(self.draws), 100.0 + (50.0 * new if looks["n"] >= 2 else 0.0))
    monkeypatch.setattr(rao, "evaluate", counting)
    monkeypatch.setattr(rao.Estimator, "scores", scores)
    import rust_score as rs
    d = fixture_game(dollars=30).to_dict()
    d["round_resets"]["ante"] = 8                             # exit 23 is at Ante 8
    env = FakeEnv(rs.game_from_dict(d))
    rw = FakeRW(env)
    events = []

    def on_step(snap, fa):
        lab = rao.B1R_LABEL if int(fa.action_type) == rao.REROLL else rao.B1_LABEL
        events.append(rss.event(snap, "shop", fa, 963042, lab))
    f = rao.fire_b1(env, rw, 963042, 100, 7, rr_firing(rerolls=1), on_step=on_step, events_before=40)
    assert f.stop == "b1_swap" and f.rerolls and f.steps == len(f.rerolls) + 2 and len(events) == f.steps
    assert {e["ante"] for e in events} == {8}
    evals = [r for r in f.rows if r["kind"] == "eval"]
    assert r28.b1_event_failures(events, f.rerolls, [evals[-1]]) == []
    bad = [dict(e) for e in events]
    bad[0]["cost"] = int(bad[0]["cost"]) + 1
    assert r28.b1_event_failures(bad, f.rerolls, [evals[-1]])
    rr = rao.RRTracker()
    sold = f.swap.choice
    rr.swapped(rao.Firing(outcome="swap", choice={"sell_sid": 1, "buy_sid": sold["sell_sid"], "sell_key": "j_x",
                                                  "buy_key": sold["sell_key"], "cost": 5, "sell_value": 1, "a": 30,
                                                  "r": 0.2, "lb": 1.0},
                          row={"seed": 963042, "ante": 6, "visit": 3, "step": 50, "dollars": 34}), 15)
    b1 = rao.B1Tracker()
    b1.swapped_b1(f, 23, rr)
    assert r28.retention_failures(evals[-1], b1.track, rr.track, 100, 100 + len(f.rerolls)) == []
    assert r28.retention_failures(evals[-1], b1.track, rr.track, 100, 100)          # the sale is not at the entry


def test_termination_and_boundary_from_the_records():
    """Sol code review MUST-FIX 5: a firing's blinds_done must match the beaten blind rows ended by its step; the
    game_end outcome must agree with the run row; an exit-23 game needs its Ante 8 Boss row at blind 24."""
    t = b1_game()
    blinds = [{"seed": 1, "blind_no": n, "ante": 1 + (n - 1) // 3, "slot": ("Small", "Big", "Boss")[(n - 1) % 3],
               "outcome": "beaten", "blind_index": n, "blind_key": f"b{n}", "end_step": 8 * n} for n in range(1, 25)]
    blinds[-1]["outcome"] = "lost"
    t.update(blinds=blinds, game_end=[{"seed": 1, "outcome": "lost"}])
    g = {**t, "row": {**t["row"], "dead_end": 0}}
    assert r28.termination_failures("x", g) == []

    def control_gates(game):
        c = {**game, "arm": CTRL, "row": {k: v for k, v in game["row"].items() if not k.startswith("b1_")}}
        c.pop("b1_log")
        c.pop("b1_track")
        gates = r28.new_gates()
        r28.game_gates(gates, c, "x", 1, 1)
        return gates
    g2 = copy.deepcopy(g)
    for r in g2["rr_log"]:
        r["blinds_done"] = 22                                # relabel the exit-23 firing (it leaves the pool)
    assert not r28.is_trigger(g2)
    clean, relabelled = control_gates(g), control_gates(g2)
    assert set(relabelled["exits"]) - set(clean["exits"])   # the control's own gate refuses it before list derivation
    g3 = copy.deepcopy(g)
    g3["game_end"][0]["outcome"] = "dead_end"
    assert r28.termination_failures("x", g3)
    g4 = copy.deepcopy(g)
    g4["blinds"][-1]["blind_index"] = 23
    assert r28.termination_failures("x", g4)
    g5 = copy.deepcopy(g)
    g5["game_end"][0]["outcome"] = "won"
    assert r28.termination_failures("x", g5)


def test_offers_is_a_declared_stream():
    """Sol code review MUST-FIX 4: `offers` is compared in identity and no-step checks, and its absence fails gate 2."""
    assert "offers" in r28.declared_streams(CTRL) and "offers" in r28.declared_streams(TREAT)
    a = {"row": {"seed": 1}, **{s: [] for s in r28.declared_streams(CTRL)}}
    b = copy.deepcopy(a)
    b["offers"] = [{"seed": 1, "key": "j_x"}]
    assert r28.identity_failures({(1, 1): a}, {(1, 1): b}, {(1, 1)})
    job = {"agent": AGENT, "arm": CTRL, "rows": [], **{s: [] for s in r28.declared_streams(CTRL)}}
    del job["offers"]
    assert r28.stream_failures("x", [("f", job)])


def test_per_copy_sign_flip():
    """Sol code review MUST-FIX 7: each copy's record has its own sign-flip test on its zero-filled differences."""
    ctrl = {(k, d): {"row": {"won": 0}, "blinds": []} for k in (1, 2, 3) for d in range(10)}
    treat = {(k, d): {"row": {"won": int(k == 1 and d < 4)}, "b1_log": []} for k in (1, 2, 3) for d in range(10)}
    W = r28.win_measures(ctrl, treat, (1, 2, 3), {"A": range(10)})
    assert W["copies"]["1"]["sign_flip"] == r28.sign_flip([1, 1, 1, 1] + [0] * 6)
    assert W["copies"]["2"]["sign_flip"]["m"] == 0


def test_rr_view_restores_rr78_accounting():
    g = b1_game()
    v = r28.rr_view(g)
    assert v["row"]["steps"] == 100 and not any(k.startswith("b1_") for k in v["row"])
    assert all(e["rule"] not in ("B1", "B1R") for e in v["events"]) and "b1_log" not in v


def test_track_prefix():
    """rr_track compared strictly before the cut: removals, buy-backs, pick-backs at or after it and end_blinds_done
    ignored; a B1 close at the cut equals the control's open row."""
    t0 = {c: "" for c in rao.RR_TRACK_COLUMNS}
    t0.update(seed=1, swap_no=1, step=100, bought_back=0, picked_back=0, end_blinds_done=23, k=0)
    ctrl = [dict(t0, end_blinds_done=24, bought_back=1, bought_back_step=400)]
    b1 = [dict(t0, removed_by="B1", removed_step=300)]
    assert r28.track_prefix(ctrl, 300) == r28.track_prefix(b1, 300)
    early = [dict(t0, removed_by="agent_shop", removed_step=250)]
    assert r28.track_prefix(early, 300) != r28.track_prefix(ctrl, 300)


def test_pair_prefix_and_no_step():
    """Gate 5: a stepped B1 game equals its control before the first B1 event; a changed earlier event fails; a game
    without a B1 step must equal its control end to end apart from the B1 additions."""
    t = b1_game()
    blinds = [{"seed": 1, "blind_no": n, "ante": 1 + (n - 1) // 3, "slot": ("Small", "Big", "Boss")[(n - 1) % 3],
               "outcome": "beaten", "blind_index": n, "blind_key": f"b{n}"} for n in range(1, 25)]
    blinds[-1]["outcome"] = "lost"
    t.update(blinds=blinds, hands=[], hand_events=[], rr_track=[])
    c = {**copy.deepcopy(t), "events": [e for e in t["events"] if e["rule"] != "B1R"], "arm": CTRL}
    c["row"] = {k: v for k, v in t["row"].items() if not k.startswith("b1_")}
    c.pop("b1_log")
    c.pop("b1_track")
    assert r28.pair_failures("x", c, t) == ([], [], [])
    c2 = copy.deepcopy(c)
    c2["events"][0]["cost"] = 5
    assert r28.pair_failures("x", c2, t)[1]
    c3 = copy.deepcopy(c)
    c3["blinds"][-1]["blind_key"] = "other"
    assert r28.pair_failures("x", c3, t)[2]
    c4 = copy.deepcopy(c)
    c4["rr_log"][0]["dollars"] = 1
    assert r28.pair_failures("x", c4, t)[0]


ARCHIVE = Path("~/personal_projects/balatro_rl/archive/round27").expanduser()


def test_lists_1_on_the_archive(tmp_path):
    """The Stage 1 pool from the pinned raw outs equals the two TSVs: 353 + 35 = 388 pairs (130 / 116 / 142)."""
    if not (ARCHIVE / "sha256.txt").exists():
        pytest.skip("Round 27 archive absent")
    assert r28.main(["lists-1", "--out", str(tmp_path)]) == 0
    lists, _ = r28.parse_list(tmp_path / "stage1_list.txt")
    assert {k: len(v) for k, v in lists.items()} == {1: 130, 2: 116, 3: 142}
    assert len((tmp_path / "archive_pins.sha256").read_text().splitlines()) == 15


def _smoke_archive(tmp_path, mutate=None):
    """A copy of the two Mac smoke references (the RR control mutated by `mutate(doc)`) and its pin list."""
    import gzip
    import shop22_check as c22
    out = tmp_path / "arch"
    lines = []
    for p in (r28.SMOKE_TREATMENT, r28.SMOKE_CONTROL):
        doc, raw = c22.read_results_file(ARCHIVE / p)
        if mutate and p == r28.SMOKE_CONTROL:
            mutate(doc)
            raw = gzip.compress(json.dumps(doc).encode())
        (out / p).parent.mkdir(parents=True, exist_ok=True)
        (out / p).write_bytes(raw)
        lines.append(f"{hashlib.sha256(raw).hexdigest()}  {p}\n")
    (out / "pins").write_text("".join(lines))
    return out


def test_smoke1_references_pinned_and_split(tmp_path):
    """Sol code review MUST-FIX 4: both Mac smoke references pass their own pins and stream presence with the 11 / 9
    split; a changed model pin or a missing stream on the RR control fails."""
    if not (ARCHIVE / "sha256.txt").exists():
        pytest.skip("Round 27 archive absent")
    arch = _smoke_archive(tmp_path)
    gates = r28.new_gates()
    mac78, macrr = r28.smoke1_reference(arch / "pins", arch, gates)
    assert not any(gates.values()) and len(mac78) == 11 and len(macrr) == 20

    def model(doc):
        doc["results"][0]["identity"]["model_sha256"] = "0" * 64
    arch = _smoke_archive(tmp_path / "m", model)
    gates = r28.new_gates()
    r28.smoke1_reference(arch / "pins", arch, gates)
    assert gates["pins"] and not gates["streams"]

    def no_offers(doc):
        del doc["results"][0]["offers"]
    arch = _smoke_archive(tmp_path / "o", no_offers)
    gates = r28.new_gates()
    r28.smoke1_reference(arch / "pins", arch, gates)
    assert gates["streams"]


# ------------------------------------------------------------------------------------------------ smoke 2 (B1 games)
SMOKE1_RECEIPT_ENV = ("ROUND28_SMOKE1_RECEIPT", "ROUND28_SMOKE1_RECEIPT_SHA256")


def smoke1_passed() -> None:
    """The B1-playing tests run after smoke 1 only: its PASS receipt at this checkout's git HEAD (the panel's own
    validator), else the test fails before any game."""
    import subprocess
    import rust_shop_panel as rsp
    path, sha = (os.environ.get(k) for k in SMOKE1_RECEIPT_ENV)
    if not (path and sha):
        pytest.fail(f"a B1 game needs smoke 1's receipt: set {SMOKE1_RECEIPT_ENV}")
    head = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    rsp.round28_receipt(path, sha, "smoke1", head, platform="linux")


def test_smoke1_receipt_guard(monkeypatch, tmp_path):
    """The B1-playing tests' guard: no receipt, a wrong head or a wrong gate fails; a PASS smoke1 receipt at HEAD
    passes (Sol code review MUST-FIX 1); a receipt not bound to Linux fails (Sol r2 finding 1)."""
    import subprocess
    head = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    for k in SMOKE1_RECEIPT_ENV:
        monkeypatch.delenv(k, raising=False)
    with pytest.raises(pytest.fail.Exception):
        smoke1_passed()
    for gate, h, plat in (("smoke1", "b" * 40, "linux"), ("smoke2", head, "linux"), ("smoke1", head, "mac")):
        p, sha = receipt(tmp_path, gate, head=h, name=f"{gate}{h[:3]}{plat}.json", platform=plat)
        monkeypatch.setenv(SMOKE1_RECEIPT_ENV[0], p)
        monkeypatch.setenv(SMOKE1_RECEIPT_ENV[1], sha)
        with pytest.raises(SystemExit):
            smoke1_passed()
    p, sha = receipt(tmp_path, "smoke1", head=head, platform="linux")
    monkeypatch.setenv(SMOKE1_RECEIPT_ENV[0], p)
    monkeypatch.setenv(SMOKE1_RECEIPT_ENV[1], sha)
    smoke1_passed()


def _model():
    import rust_shop_panel as rsp
    path, flags = rsp.agent_row(AGENT)
    if not (ROOT / path).exists():
        pytest.skip("model absent")
    from sb3_contrib import MaskablePPO
    return MaskablePPO.load(str(ROOT / path), device="cpu"), flags


def _play(model, flags, arm, deal):
    from blind_recorder import BlindRecorder
    from crash_capture import CrashCaptureWrapper
    from evaluate import make_env
    from obs_exposure import ExposureWrapper
    from rust_shop_panel import HandEventWrapper
    rec = BlindRecorder(CrashCaptureWrapper(ExposureWrapper(make_env(**flags)), source="test_round28"))
    env = HandEventWrapper(rec)
    ev_ = []
    row = rss.play_seed(env, model, rss.ShopController(arm, agent=AGENT), deal, ev_)
    import rust_shop_panel as rsp
    streams = {k: row.pop(k, []) for k in rsp.arm_streams(arm, flags) if k not in rsp.RECORDER_STREAMS}   # run_job's
    return {"row": row, "events": ev_, "hand_events": env.events, "offers": [], **rec.streams(), **streams,
            "identity": {"flags": flags}, "arm": arm}                 # offers: run_job's list without --offer-log


@smoke2
@pytest.mark.parametrize("deal", [963000, 963019])
def test_smoke2_rr_log_equal_on_trigger_games(monkeypatch, deal):
    """Section 9: on smoke trigger games 963000 and 963019 the B1 game's rr_log equals RR78's (comparison rule), B1
    fires after RR78's floor stop, and the per-game and pair gates pass. Plays B1, so it first requires smoke 1's PASS
    receipt at this checkout's head (ROUND28_SMOKE1_RECEIPT, ROUND28_SMOKE1_RECEIPT_SHA256), as the panel does."""
    smoke1_passed()
    clear_env(monkeypatch)
    model, flags = _model()
    admit(monkeypatch, "smoke", {TREAT: {AGENT: [deal]}})
    c, t = _play(model, flags, CTRL, deal), _play(model, flags, TREAT, deal)
    assert r28.is_trigger(c) and t["b1_log"] and t["b1_log"][0]["kind"] == "eval"
    assert r28.strip_timing(c["rr_log"]) == r28.strip_timing(t["rr_log"])
    assert r28.b1_failures("t", t) == ([], [])
    assert r28.pair_failures("p", c, t) == ([], [], [])


# ------------------------------------------------------------------------------------------------ Fix round 2 (Sol r2)
def _mac_smoke_out():
    """Sol r2 finding 1's probe: smoke 1's 20 games assembled from the two Mac smoke references (11 RR78 games, the 9
    RR games) under an otherwise valid Mac manifest at head a*40."""
    import shop22_check as c22
    t, _ = c22.read_results_file(ARCHIVE / r28.SMOKE_TREATMENT)
    c, _ = c22.read_results_file(ARCHIVE / r28.SMOKE_CONTROL)
    j = copy.deepcopy([x for x in t["results"] if x["arm"] == CTRL][0])
    have = {int(r["seed"]) for r in j["rows"]}
    for s in [k for k, v in j.items() if isinstance(v, list)]:
        j[s] = j[s] + [x for x in c["results"][0].get(s, []) if int(x.get("seed", -1)) not in have]
    m = {"git": "a" * 40, "round28": "smoke", "scorer_overrides": [], "engine": r28.PLATFORM_ENGINES["mac"], "deps": {},
         "agents": [j["agent"]], "arms": [j["arm"]], "deals": {"offset": 963000, "n": 20}}
    o = {"path": "mac_smoke", "doc": {"results": [j], "thresholds": t.get("thresholds")}, "sha256": "f" * 64,
         "manifest": m, "ckpt": None}
    _pin_identity(o)
    return o


def _pin_identity(o):
    j = o["doc"]["results"][0]
    o["manifest"]["identities"] = {f"{j['agent']}|{j['arm']}": hashlib.sha256(json.dumps(j.get("identity"),
                                                                                         sort_keys=True).encode()).hexdigest()}


def test_smoke1_is_the_linux_smoke(monkeypatch, tmp_path):
    """Sol r2 finding 1: Mac games under a Mac manifest pass every smoke-1 gate, so `smoke1 --platform mac` is refused
    and the same out fails pins under the default Linux platform: no receipt either way. A Linux PASS receipt binds the
    platform and the smoke 1 out's sha256."""
    if not (ARCHIVE / "sha256.txt").exists():
        pytest.skip("Round 27 archive absent")
    o = _mac_smoke_out()
    monkeypatch.setattr(r28, "read_out", lambda p: o)
    pins = tmp_path / "pins"
    pins.write_text("".join(f"{r28.sha256_file(ARCHIVE / p)}  {p}\n" for p in (r28.SMOKE_TREATMENT, r28.SMOKE_CONTROL)))
    base = ["smoke1", "--pins", str(pins), "--run", "x", "--build-head", "a" * 40]
    assert r28.main([*base, "--out", str(tmp_path / "m.json"), "--platform", "mac"]) == 2
    assert r28.main([*base, "--out", str(tmp_path / "l.json")]) == 1
    assert not r28.receipt_path(tmp_path / "m.json").exists() and not r28.receipt_path(tmp_path / "l.json").exists()
    o["manifest"]["engine"] = o["doc"]["results"][0]["identity"]["engine"] = r28.PLATFORM_ENGINES["linux"]
    _pin_identity(o)
    assert r28.main([*base, "--out", str(tmp_path / "ok.json")]) == 0
    rec = json.loads(r28.receipt_path(tmp_path / "ok.json").read_text())
    assert rec["binds"] == {"platform": "linux", "control_sha256": "f" * 64}


def _smoke2_world(monkeypatch, shas):
    """cmd_smoke2 with outs and per-game gates stubbed (every gate passing, one B1 trade): the control games of copy 1
    come from the out named by the first --control path; `shas` maps each out path to its results sha256."""
    outs = lambda paths: [{"path": p, "sha256": shas[p], "manifest": {"deps": {}}, "doc": {"results": []}}  # noqa: E731
                          for p in paths]
    monkeypatch.setattr(r28, "outs_of", outs)
    seen = {}

    def arm_checks(o, arm, want, *a):
        if arm == CTRL:
            seen["ctrl"] = o[0]["path"]
            return {x: {"file": o[0]["path"], "row": {}, "seconds_per_game": 1.0} for x in want}
        return {x: {"row": {"b1_swaps": 1, "b1_rerolls": 0}, "b1_log": [{}], "seconds_per_game": 1.0} for x in want}
    monkeypatch.setattr(r28, "arm_checks", arm_checks)
    monkeypatch.setattr(r28, "pair_gates", lambda *a: None)


def test_smoke2_control_is_smoke1s_linux_out(monkeypatch, tmp_path):
    """Sol r2 finding 1: smoke 2 is checked on Linux only, needs smoke 1's Linux PASS receipt, and its 20 original
    control games must come from the out that receipt binds."""
    t = tmp_path
    _smoke2_world(monkeypatch, {"ctl": "c" * 64, "other": "d" * 64, "b1": "e" * 64})
    r_lin = receipt(t, "smoke1", platform="linux", control_sha256="c" * 64)
    r_mac = receipt(t, "smoke1", name="mac.json", platform="mac", control_sha256="c" * 64)
    base = ["smoke2", "--treatment", "b1", "--build-head", "a" * 40]
    rc_ = lambda r: ["--smoke1-receipt", r[0], "--smoke1-receipt-sha256", r[1]]  # noqa: E731
    assert r28.main([*base, "--control", "ctl", "--out", str(t / "a.json")]) == 2                   # no smoke 1 receipt
    assert r28.main([*base, "--control", "ctl", "--out", str(t / "b.json"), *rc_(r_mac)]) == 2      # a Mac smoke 1
    assert r28.main([*base, "--control", "ctl", "--out", str(t / "c.json"), "--platform", "mac", *rc_(r_lin)]) == 2
    assert r28.main([*base, "--control", "other", "--out", str(t / "d.json"), *rc_(r_lin)]) == 1    # another control
    assert not r28.receipt_path(t / "d.json").exists()
    assert r28.main([*base, "--control", "ctl", "--out", str(t / "e.json"), *rc_(r_lin)]) == 0
    assert json.loads(r28.receipt_path(t / "e.json").read_text())["inputs"]["smoke1_receipt"] == r_lin[1]


def _lists2_world(monkeypatch, tmp_path, receipt_sha):
    """cmd_lists_2 with the sizing record and the control stubbed: a 600-deal Stage 2; the control (launched under
    the Stage 2 smoke receipt `receipt_sha`) passes, copy 1 deal 977003 a trigger."""
    monkeypatch.setattr(r28, "OFFICIAL_DIR", tmp_path / "official")
    sz = {"tool": "round28_check sizing", "go": True, "N": 600, "N_run": 600}
    monkeypatch.setattr(r28, "sizing_doc", lambda path, sha: (sz, "s" * 64))
    co = {"path": "ctl", "sha256": "c" * 64, "manifest": {"inputs": {"receipt_sha256": receipt_sha}}}
    monkeypatch.setattr(r28, "read_out", lambda p: co)
    games = {(k, d): {"row": {"seed": d}, "rr_log": rrlog("floor" if (k, d) == (1, 977003) else "cash_joker")}
             for k in (1, 2, 3) for d in range(977000, 977050)}
    monkeypatch.setattr(r28, "control_checks", lambda *a: games)


def test_lists2_measured_chunk_receipt(monkeypatch, tmp_path):
    """Sol r2 finding 2: lists-2 on a measured chunk needs the Stage 2 smoke receipt the control was launched under,
    and on PASS writes a stage2-chunk receipt (head, machine, sizing, chunk start, control and list hashes); the
    panel's measured B1 launch needs exactly that receipt, not the Stage 2 smoke's."""
    import rust_shop_panel as rsp
    t = tmp_path
    r_st2 = receipt(t, "stage2-smoke", sizing_sha256="s" * 64)
    _lists2_world(monkeypatch, t, r_st2[1])
    base = ["lists-2", "--control", "c", "--deals", "977000", "50", "--sizing", "s", "--sizing-sha256", "s" * 64,
            "--build-head", "a" * 40]
    smk = ["--stage2-smoke-receipt", r_st2[0], "--stage2-smoke-receipt-sha256", r_st2[1]]
    assert r28.main([*base, "--out", str(t / "no.txt")]) == 2 and not (t / "no.txt").exists()
    assert r28.main([*base, "--out", str(t / "l.txt"), *smk]) == 0
    sha = hashlib.sha256((t / "l.txt").read_bytes()).hexdigest()
    rp = r28.receipt_path(t / "l.txt")
    rec = json.loads(rp.read_text())
    assert rec["gate"] == "stage2-chunk" and rec["binds"] == {"machine": "mac", "sizing_sha256": "s" * 64,
                                                              "chunk_start": 977000, "control_sha256": "c" * 64,
                                                              "list_sha256": sha}
    _lists2_world(monkeypatch, t, "0" * 64)                     # a control launched under another receipt
    assert r28.main([*base, "--out", str(t / "x.txt"), *smk]) == 1 and not (t / "x.txt").exists()
    sz, ssz = _doc(t, "sizing.json", {"tool": "round28_check sizing", "go": True, "N": 600, "N_run": 600})

    def run(lst, lsha, r, rsha, machine="mac"):
        clear_env(monkeypatch)
        monkeypatch.setattr(rsp, "round28_machine", lambda: machine, raising=False)
        try:
            rsp.round28_precheck(pargs(arms=[TREAT], agents=AGENTS3, round28_production="2", round28_sizing=str(sz),
                                       sizing_sha256=ssz, lh_deal_list=str(lst), list_sha256=lsha, round28_receipt=r,
                                       receipt_sha256=rsha))
            return "ok"
        except SystemExit as e:
            return str(e)
    bound = dict(machine="mac", sizing_sha256=ssz, chunk_start=977000, control_sha256="c" * 64, list_sha256=sha)
    good = receipt(t, "stage2-chunk", name="good.json", **bound)
    assert run(t / "l.txt", sha, *good) == "ok"
    assert run(t / "l.txt", sha, *r_st2) != "ok"                                   # the smoke receipt alone
    for k, v in (("machine", "linux"), ("sizing_sha256", "0" * 64), ("chunk_start", 977050), ("list_sha256", "0" * 64)):
        bad = receipt(t, "stage2-chunk", name=f"bad_{k}.json", **{**bound, k: v})
        assert run(t / "l.txt", sha, *bad) != "ok", k


def _archived_trigger():
    """Copy 1 deal 966020 of the archived Round 27 RR78 out B01_treatment: its exit-23 firing stopped on its floor at
    step 173 (blind 22 ended at step 157, blind 23 at 170)."""
    import shop22_check as c22
    doc, _ = c22.read_results_file(ARCHIVE / "from_mac/B01_treatment/results.json")
    games, _ = r28.games_of([("B01", j) for j in doc["results"] if j["agent"] == AGENT], CTRL)
    return games[(1, 966020)]


def test_rr_firings_anchor_to_ao_and_cash_joker_holds(monkeypatch):
    """Sol r2 finding 3 on an archived game: it passes every per-game gate; moving its exit-23 firing to step 165 with
    22 blinds, or relabelling its floor stop cash_joker with the run counters, removes the pair from the Stage 2 list
    and must fail the exits gate (RR's entry + its steps is AO's entry at the same visit; a cash_joker stop holds Bull
    or Bootstraps on its last look)."""
    if not (ARCHIVE / "sha256.txt").exists():
        pytest.skip("Round 27 archive absent")
    g = _archived_trigger()

    def exits(game):
        gates = r28.new_gates()
        r28.game_gates(gates, game, "x", 1, 966020)
        return gates["exits"] + gates["accounting"] + gates["termination"]
    assert r28.is_trigger(g) and exits(g) == []
    g1 = copy.deepcopy(g)
    for r in r28.exit23(g1)["rows"]:
        r.update(step=165, blinds_done=22)
    assert not r28.is_trigger(g1) and exits(g1)
    g2 = copy.deepcopy(g)
    for r in r28.exit23(g2)["rows"]:
        r["firing_stop"] = "cash_joker"
    g2["row"]["rr_stop_floor"] = int(g2["row"]["rr_stop_floor"]) - 1
    g2["row"]["rr_stop_cash_joker"] = int(g2["row"]["rr_stop_cash_joker"]) + 1
    assert not r28.is_trigger(g2) and exits(g2)
    g3 = copy.deepcopy(g)
    del g3["ao_log"]
    assert exits(g3)                                           # no AO record: a failure, not a crash


def test_b1_preflights_need_a_scored_current_board():
    """Sol r2 finding 4: a current_fail look with 100 successful preflights (counters matching) passes the old counts
    and dilutes the scorer rate to 1 / 101; preflights need a successful current board, and then equal the eligible
    pairs (pairs_legal minus the ineligible counts)."""
    g = b1_game(stepped=False)
    row = g["b1_log"][0]
    row.update(outcome="current_fail", current_fail=1, preflight_attempts=100, preflight_ok=100, failed=1,
               firing_stop="b1_failure")
    g["row"].update(b1_stop_floor0=0, b1_stop_b1_failure=1, b1_out_no_pass=0, b1_out_current_fail=1, b1_current_fails=1,
                    b1_preflight_attempts=100, b1_preflight_ok=100)
    assert r28.failure_rate({(1, 1): g}) == {**r28.failure_rate({(1, 1): g}), "failures": 1, "attempts": 101}
    ex, acc = r28.b1_failures("x", g)
    assert ex
    e = dict(b1_game(stepped=False)["b1_log"][0])
    assert r28.count_failures(e) == []
    e.update(preflight_attempts=3, preflight_ok=3)              # a scored board, 3 preflights, no eligible pair recorded
    assert r28.count_failures(e)
    e.update(pairs_legal=5, inel_class=2)                       # 5 legal, 2 ineligible: the 3 eligible pairs
    assert r28.count_failures(e) == []
    e.update(current_attempt=0, current_fail=0)
    assert r28.count_failures(e)


def test_official_paths_refused_as_caller_outputs(monkeypatch, tmp_path):
    """Sol r2 should-fix: the three official readout paths are refused as any caller-selected report or list output
    (before any work), so only the fixed readout commands create them."""
    t = tmp_path
    _lists2_world(monkeypatch, t, "-")
    off = t / "official"
    smoke = ["lists-2", "--control", "c", "--deals", "976200", "20", "--sizing", "s", "--sizing-sha256", "s" * 64,
             "--build-head", "a" * 40, "--out"]
    for name in (r28.STAGE1_READOUT, r28.SIZING_RECORD, r28.STAGE2_READOUT):
        assert r28.main([*smoke, str(off / name)]) == 2 and not (off / name).exists(), name
        with pytest.raises(r28.Refused):
            r28.no_receipt_yet(off / name)
        with pytest.raises(r28.Refused):
            r28.write_doc(off / ".." / "official" / name, {})
    assert r28.main([*smoke, str(t / "smoke_list.txt")]) == 0
