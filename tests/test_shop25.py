"""shop25 (shop25_plan.md section 8, tests 1-3, 5, 6): rule RR (replacement_rule, R plus score-checked rerolls), arms
RRAO / LH2RRAOa4 and the production guard. Test 4 (the checker) is tests/test_shop25_check.py. Engine fixtures use
seeds 963026-963029; game tests play the shop13c_s1+ov2 final on 963020-963022 (skipped where the model is absent).
Never 963000-963019, 963030-963059, 963100-963249 or 964000+."""
from __future__ import annotations

import copy
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import replacement_rule as rao  # noqa: E402
import rust_score as rs  # noqa: E402
import rust_scripted_shop as rss  # noqa: E402
import rust_shop_state as rs3  # noqa: E402

AGENT = "shop13c_s1+ov2"
GAME_DEALS = (963020, 963021, 963022)


# ------------------------------------------------------------------------------------------------ engine fixtures
def shop_state(seed: str, jokers=(), dollars=40):
    """A consistent engine shop state: Game.new, jokers added by the engine, the Small Blind won with one card, cashed
    out. Returns the live Game in the `shop` phase."""
    from jackdaw.core import Game
    g = Game.new(seed=seed)
    for j in jokers:
        g.debug_add(j)
    g.step(next(a for a in g.legal_actions() if type(a).__name__ == "SelectBlind"))
    d = g.to_dict()
    d["blind"]["chips"] = 1
    d["game"]["dollars"] = dollars
    g = Game.from_dict(d)
    g.step(["PlayHand", [0]])
    g.step(next(a for a in g.legal_actions() if type(a).__name__ == "CashOut"))
    assert g.to_dict()["phase"] == "shop"
    return g


def with_(d, **game):
    d = copy.deepcopy(d)
    d["game"].update(game)
    return d


@pytest.fixture(scope="module")
def plain():
    return shop_state("963026").to_dict()


@pytest.fixture(scope="module")
def chaos():
    """Chaos the Clown held: the shop opens with a free reroll (current_round.reroll_cost 0)."""
    return shop_state("963027", jokers=("j_chaos",)).to_dict()


def test_engine_price_is_the_debit(plain, chaos):
    """The price RR reads (current_round.reroll_cost) is what the engine charges: $0 free, the base, an escalated
    price after an earlier reroll in the visit."""
    seen = []
    for d0 in (chaos, plain):
        g = rs.game_from_dict(with_(d0, dollars=60))
        for _ in range(3):
            d = g.to_dict()
            price, before = rao.reroll_price(d), int(d["game"]["dollars"])
            g.step(["Reroll"])
            assert before - int(g.to_dict()["game"]["dollars"]) == price
            seen.append(price)
    assert seen[0] == 0 and seen[1] == 5 and seen[2] == 6 and seen[3:] == [5, 6, 7]


def test_reroll_gate_floor_boundary(plain):
    """Test 2: dollars - reroll_cost >= floor; equal passes, one dollar short refuses; floor 25 at the ordinary cap and
    50 under a raised cap; the cap of 5 rerolls; an illegal Reroll entry; a missing interest_cap raises."""
    p = rao.reroll_price(plain)
    assert p == 5 and rao.rr_floor(plain) == 25
    assert rao.reroll_stop(with_(plain, dollars=25 + p), 0, True) == ""
    assert rao.reroll_stop(with_(plain, dollars=24 + p), 0, True) == "floor"
    raised = with_(plain, interest_cap=50)
    assert rao.rr_floor(raised) == 50
    assert rao.reroll_stop(with_(raised, dollars=50 + p), 0, True) == ""
    assert rao.reroll_stop(with_(raised, dollars=49 + p), 0, True) == "floor"
    low = with_(plain, interest_cap=10)                       # the floor never drops below 25
    assert rao.rr_floor(low) == 25 and rao.reroll_stop(with_(low, dollars=24 + p), 0, True) == "floor"
    rich = with_(plain, dollars=200)
    assert rao.reroll_stop(rich, 4, True) == "" and rao.reroll_stop(rich, 5, True) == "cap5"
    assert rao.reroll_stop(rich, 0, False) == "illegal"
    gone = copy.deepcopy(rich)
    del gone["game"]["interest_cap"]
    with pytest.raises(KeyError):
        rao.reroll_stop(gone, 0, True)


def test_reroll_gate_free_and_escalated(plain, chaos):
    """Test 6: a free reroll ($0) is still floored and counted against the 5; an already escalated price (an agent
    reroll earlier in the visit) is the price checked."""
    assert rao.reroll_price(chaos) == 0
    assert rao.reroll_stop(with_(chaos, dollars=25), 0, True) == ""
    assert rao.reroll_stop(with_(chaos, dollars=24), 0, True) == "floor"
    assert rao.reroll_stop(with_(chaos, dollars=100), 5, True) == "cap5"
    g = rs.game_from_dict(with_(plain, dollars=60))
    g.step(["Reroll"])                                        # the agent's own reroll: the next price is 6
    esc = g.to_dict()
    assert rao.reroll_price(esc) == 6
    assert rao.reroll_stop(with_(esc, dollars=31), 0, True) == ""
    assert rao.reroll_stop(with_(esc, dollars=30), 0, True) == "floor"


def test_cash_joker_boundary():
    """Test 6: Bull or Bootstraps held: no reroll (`cash_joker`, before every other check); neither held: reroll."""
    for jk, want in (((), ""), (("j_bull",), "cash_joker"), (("j_bootstraps",), "cash_joker"),
                     (("j_joker", "j_flash"), "")):
        d = shop_state("963028", jokers=jk, dollars=80).to_dict()
        assert rao.reroll_stop(d, 0, True) == want, jk
        assert rao.reroll_stop(d, 5, False) == (want or "cap5")
    assert rao.CLASS_OF["j_bull"] == rao.CLASS_OF["j_bootstraps"] == "C" and rao.CASH_CLASSES == ("C",)


def test_no_offer_guards(plain):
    d = copy.deepcopy(plain)
    assert not rao.no_offer_guard(d, False, False)
    assert rao.no_offer_guard(d, True, False)
    d["areas"]["jokers"] = [{"center": sorted(rao.pv.STONE_SUPPRESS)[0], "sort_id": 1}]
    assert rao.no_offer_guard(d, False, True) and not rao.no_offer_guard(d, False, False)


# ------------------------------------------------------------------------------------------------ test 5: arms, guard
def test_rr_arms_identity_and_streams(monkeypatch):
    import rust_shop_panel as rsp
    assert rss.ARMS["RRAO"] == {**rss.ARMS["AO"], "rr": True}
    assert rss.ARMS["LH2RRAOa4"] == {**rss.ARMS["LH2AOa4"], "rr": True}
    assert rss.lh_config("LH2RRAOa4") == rss.lh_config("LH2RAOa4")
    assert not any(v.get("rr") for k, v in rss.ARMS.items() if k not in ("RRAO", "LH2RRAOa4"))
    monkeypatch.setattr(rsp, "check_trained_version", lambda p: None)
    path, flags = "tests/test_shop25.py", {"actions": 640}
    for ref, new in (("RAO", "RRAO"), ("LH2RAOa4", "LH2RRAOa4")):
        a, b = rsp.identity(path, flags, ref), rsp.identity(path, flags, new)
        assert b["rr"] == rao.rr_config() and b["rr"]["r"] == a["rao"] == rao.config()
        assert {k: v for k, v in b.items() if k != "rr"} == {k: v for k, v in a.items() if k != "rao"}
    assert rsp.arm_streams("RRAO")[-2:] == rsp.RR_STREAMS and rsp.arm_streams("RRAO")[:-2] == rsp.arm_streams("AO")
    merged = rsp.merge_chunks([{"agent": "x", "arm": "RAO", "rows": [], "seconds": 0.0, "identity": {}}])
    assert not any(k in merged[0] for k in rsp.RR_STREAMS)
    assert rao.config()["digest"].startswith("1a1ade4a")                 # R's digest as recorded by shop21
    rc = rao.rr_config()
    assert (rc["max_rerolls"], rc["floor"], rc["condition"], rc["no_reroll_classes"], rc["seeds"]) == \
        (5, "max(25, interest_cap)", "dollars - reroll_cost >= floor", ["C"], "same as k0")


def test_shop25_production_guard(monkeypatch):
    monkeypatch.delenv(rss.SHOP25_PRODUCTION_ENV, raising=False)
    for deal in (963100, 963249, 964000, 964999, 965000, 965249):
        with pytest.raises(rss.Shop25ReservedDeal):
            rss.check_shop25_deal(deal, "RAO")
        with pytest.raises(rss.Shop25ReservedDeal):
            rss.ShopController("AO").start(deal)
    for deal in (963000, 963009, 963010, 963019, 963020, 963059, 963099, 963250, 963999, 965250):
        rss.check_shop25_deal(deal, "RRAO")                              # smoke, identity, tests: no flag needed
        rss.check_shop25_deal(deal, "LH2RRAOa4")
    monkeypatch.setenv(rss.SHOP25_PRODUCTION_ENV, "A")
    rss.check_shop25_deal(963100, "RRAO")
    rss.check_shop25_deal(963249, "RAO")
    for deal, arm in ((963100, "LH2RRAOa4"), (964000, "RRAO"), (963100, "AO"), (963100, "RBAO")):
        with pytest.raises(rss.Shop25ReservedDeal):
            rss.check_shop25_deal(deal, arm)
    monkeypatch.setenv(rss.SHOP25_PRODUCTION_ENV, "B")
    rss.check_shop25_deal(965249, "LH2RRAOa4")
    rss.check_shop25_deal(964000, "LH2RAOa4")
    rss.check_shop25_deal(965000, "LH2RAOa4")                            # amendment A1: 965000-965249 are Stage B
    rss.check_shop25_deal(965249, "LH2RAOa4")
    for deal, arm in ((963100, "RRAO"), (964000, "LH2AOa4"), (964000, "RRAO")):
        with pytest.raises(rss.Shop25ReservedDeal):
            rss.check_shop25_deal(deal, arm)


def test_panel_flag_limits(monkeypatch):
    """The A/B flag refuses arms outside the stage and deals outside its block (before any game)."""
    import rust_shop_panel as rsp
    for argv in (["--shop25-production", "A", "--arms", "RRAO", "LH2RRAOa4", "--seed-offset", "963100", "--seeds", "150"],
                 ["--shop25-production", "A", "--arms", "RAO", "RRAO", "--seed-offset", "963100", "--seeds", "151"],
                 ["--shop25-production", "B", "--arms", "LH2RAOa4", "--seed-offset", "963990", "--seeds", "20"],
                 ["--shop25-production", "B", "--arms", "LH2RAOa4", "--seed-offset", "965240", "--seeds", "11"],
                 ["--shop25-production", "B", "--arms", "LH2RRAOa4", "--seed-offset", "965250", "--seeds", "1"],
                 ["--arms", "LH2RRAOa4", "--seed-offset", "965249", "--seeds", "1"],
                 ["--arms", "RRAO", "--seed-offset", "963240", "--seeds", "20"]):
        monkeypatch.setattr(sys, "argv", ["rust_shop_panel.py", "--agents", AGENT, *argv])
        monkeypatch.delenv(rss.SHOP25_PRODUCTION_ENV, raising=False)
        with pytest.raises(SystemExit):
            rsp.main()


def test_run_job_refuses_a_changed_rr(monkeypatch):
    import rust_shop_panel as rsp
    monkeypatch.setattr(rao, "RR_ACTIVE", rao.RRConfig(max_rerolls=0))
    with pytest.raises(SystemExit, match="not the frozen RR"):
        rsp.run_job((AGENT, "RRAO", 1, 963020, {}))


# ------------------------------------------------------------------------------------------------ games
def _model():
    from rust_shop_panel import agent_row
    path, flags = agent_row(AGENT)
    if not (ROOT / path).exists():
        pytest.skip("model absent")
    from sb3_contrib import MaskablePPO
    return MaskablePPO.load(str(ROOT / path), device="cpu"), flags


def stack(flags):
    """The panel's wrapper stack (rust_shop_panel.run_job): the recorder makes blinds_done real."""
    from blind_recorder import BlindRecorder
    from crash_capture import CrashCaptureWrapper
    from evaluate import make_env
    from obs_exposure import ExposureWrapper
    from rust_shop_panel import HandEventWrapper
    rec = BlindRecorder(CrashCaptureWrapper(ExposureWrapper(make_env(**flags)), source="test_shop25"))
    return HandEventWrapper(rec), rec


@pytest.fixture(scope="module")
def model_flags():
    return _model()


def _play(model, flags, arm, deal):
    env, rec = stack(flags)
    tr, ev = [], []
    row = rss.play_seed(env, model, rss.ShopController(arm), deal, ev, trace=tr)
    return {"trace": tr, "events": ev, "row": row, "streams": rec.streams()}


@pytest.fixture(scope="module")
def rao_games(model_flags):
    model, flags = model_flags
    return {deal: _play(model, flags, "RAO", deal) for deal in GAME_DEALS}


@pytest.fixture(scope="module")
def rr_games(model_flags):
    model, flags = model_flags
    return {deal: _play(model, flags, "RRAO", deal) for deal in GAME_DEALS}


R_COMPARE = tuple(c for c in rao.LOG_COLUMNS if c != "seconds")


def _rule_free(row):
    return {k: v for k, v in row.items() if not (k.startswith("rao_") or k.startswith("rr_"))}


def _evals(row):
    return [e for e in row["rr_log"] if e["kind"] == "eval"]


def test_null_control_zero_rerolls_is_rao(model_flags, rao_games, monkeypatch):
    """Test 1: RR with max_rerolls = 0 plays games identical to RAO on 963020-963022, including the events stream with
    its rule labels; its k = 0 rows equal RAO's rows (every R field but seconds, plus the boundary)."""
    model, flags = model_flags
    monkeypatch.setattr(rao, "RR_ACTIVE", rao.RRConfig(max_rerolls=0))
    scored = swaps = 0
    for deal, a in rao_games.items():
        b = _play(model, flags, "RRAO", deal)
        assert a["trace"] == b["trace"] and a["events"] == b["events"] and a["streams"] == b["streams"], deal
        assert _rule_free(a["row"]) == _rule_free(b["row"]), deal
        rl, bl = a["row"]["rao_log"], b["row"]["rr_log"]
        assert all(e["kind"] == "eval" and e["k"] == 0 for e in bl) and len(rl) == len(bl)
        for x, y in zip(rl, bl):
            assert {c: x[c] for c in R_COMPARE} == {c: y[c] for c in R_COMPARE}, (deal, x["visit"])
        assert b["row"]["rr_rerolls"] == 0 and [{k: v for k, v in t.items() if k != "k"} for t in b["row"]["rr_track"]] \
            == a["row"]["rao_track"]
        scored += sum(int(e["current_attempt"]) for e in bl)
        swaps += b["row"]["rr_swaps"]
    assert scored >= 1 and swaps >= 1, "test 1 is vacuous on 963020-963022"


def test_k0_equals_r_through_the_first_reroll(rao_games, rr_games):
    """Test 3: RR's k = 0 outcome and choice equal R's at every firing up to and including the first firing with a
    reroll (whole game when none); the boundary (step, blinds_done, events_before, hash_before) too."""
    compared = rerolled = 0
    for deal, a in rao_games.items():
        rl = a["row"]["rao_log"]
        k0 = [e for e in _evals(rr_games[deal]["row"]) if e["k"] == 0]
        for x, y in zip(rl, k0):
            assert {c: x[c] for c in R_COMPARE} == {c: y[c] for c in R_COMPARE}, (deal, x["visit"])
            compared += 1
            if int(y["firing_rerolls"]):
                rerolled += 1
                break
        else:
            assert len(rl) == len(k0), deal
    assert compared >= 3 and rerolled >= 1, "test 3 is vacuous on 963020-963022"


def test_rr_accounting_and_logs(rr_games):
    """Test 2 / 6 on live games: step accounting, the reroll rows (debit, floor, interest cap, next price is the
    engine's), at most 5 per exit, labels, visit stats without rule rerolls, swaps by k."""
    rerolls = rr_swaps = 0
    for deal, g in rr_games.items():
        row, ev = g["row"], g["events"]
        assert row["steps"] == row["engine_steps"] == row["agent_steps"] + row["rule_swaps"] + row["rr_steps"]
        assert row["rr_steps"] == row["rr_rerolls"] + 2 * row["rr_swaps"]
        assert row["rr_swaps"] == len(row["rr_track"]) == row["rr_swaps_k0"] + row["rr_swaps_rr"]
        assert row["rr_firings"] == sum(1 for f in row["ao_log"] if f["ante"] in rao.ANTES)
        log = row["rr_log"]
        rr_events = [e for e in ev if e["rule"] == rao.RR_LABEL]
        assert all(e["action"] == "Reroll" for e in rr_events) and len(rr_events) == row["rr_rerolls"]
        agent_rerolls = sum(1 for e in ev if e["action"] == "Reroll" and e["rule"] != rao.RR_LABEL)
        assert sum(v["rerolls"] for v in row["visits"]) == agent_rerolls
        by_firing: dict = {}
        for e in log:
            by_firing.setdefault((e["visit"], e["hash_before"]), []).append(e)
        for f in by_firing.values():
            kinds = [(e["kind"], e["k"]) for e in f]
            n = f[0]["firing_rerolls"]
            assert kinds == [("eval", 0)] + [x for k in range(1, n + 1) for x in (("reroll", k), ("eval", k))]
            assert n <= 5 and f[0]["firing_evaluations"] == n + 1
            assert f[0]["firing_spend"] == sum(e["price"] for e in f if e["kind"] == "reroll")
            for i, e in enumerate(f):
                if e["kind"] != "reroll":
                    continue
                assert e["dollars_before"] - e["dollars_after"] == e["price"]
                assert e["floor"] == max(25, e["interest_cap"]) and e["dollars_after"] >= e["floor"]
                nxt = f[i + 1]
                assert nxt["dollars"] == e["dollars_after"]
            if f[0]["firing_stop"] == "swap":
                assert sum(1 for e in f if e["kind"] == "eval" and e["outcome"] == "swap") == 1
                assert f[-1]["outcome"] == "swap" and f[-1]["k"] == f[0]["firing_swap_k"]
            if f[0]["firing_stop"] == "cap5":
                assert n == 5
        rerolls += row["rr_rerolls"]
        rr_swaps += row["rr_swaps_rr"]
    assert rerolls >= 5 and rr_swaps >= 1


def test_reroll_escalation_is_the_engines(rr_games):
    """Successive RR rerolls at one exit: each price is the engine's next reroll_cost (5, 6, ... after none of the
    agent's own), never a fixed constant."""
    seen = 0
    for g in rr_games.values():
        f: dict = {}
        for e in g["row"]["rr_log"]:
            if e["kind"] == "reroll":
                f.setdefault((e["visit"], e["hash_before"]), []).append(e["price"])
        for prices in f.values():
            for p, q in zip(prices, prices[1:]):
                assert q in (p, p + 1)                         # +1 each (equal only after a free one... at $0 / D6)
                seen += 1
    assert seen >= 1


def test_refused_or_ending_reroll_raises(model_flags, monkeypatch):
    """Test 2: a reroll the engine does not apply (no debit, same shop) or one that ends the episode raises."""
    model, flags = model_flags
    real = rao.reroll

    class NoStep:
        def __init__(self, env):
            self._env = env

        def step(self, a):
            return None, 0.0, False, False, {}

    class Ends:
        def __init__(self, env):
            self._env = env

        def step(self, a):
            obs, r, term, trunc, info = self._env.step(a)
            return obs, r, True, trunc, info

    for wrap in (NoStep, Ends):
        monkeypatch.setattr(rao, "reroll", lambda env, *a, _w=wrap, **kw: real(_w(env), *a, **kw))
        env, _ = stack(flags)
        with pytest.raises(rao.RerollFail):
            rss.play_seed(env, model, rss.ShopController("RRAO"), 963021)
