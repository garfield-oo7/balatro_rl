"""shop21 (shop21_plan.md section 7, tests 1-6 as amended in sections 12 and 12b): rule R (replacement_rule), arms RAO /
LH2RAOa4, the production guard and the checker (shop21_check). Game tests play the shop13c_s1+ov2 final on non-panel deals
796020-796029 only (skipped where the model is absent); the checker tests use synthetic jobs."""
from __future__ import annotations

import copy
import math
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import joker_order_rule as jor  # noqa: E402
import public_view as pv  # noqa: E402
import replacement_rule as rao  # noqa: E402
import rust_score as rs  # noqa: E402
import rust_scripted_shop as rss  # noqa: E402
import rust_shop_state as rs3  # noqa: E402
import shop21_check as c21  # noqa: E402

AGENT = "shop13c_s1+ov2"
DEALS = range(796020, 796030)


# ------------------------------------------------------------------------------------------------ fixtures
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
    rec = BlindRecorder(CrashCaptureWrapper(ExposureWrapper(make_env(**flags)), source="test_shop21"))
    return HandEventWrapper(rec), rec


@pytest.fixture(scope="module")
def model_flags():
    return _model()


@pytest.fixture(scope="module")
def states(model_flags):
    """Every R-scope exit of AO games on 796021-796022: the snapshot and the live facts R reads."""
    model, flags = model_flags
    from evaluate import make_env
    caps, real = [], jor.fire

    def spy(env, rw, seed, step, visit, null=False):
        d = rs3.snapshot_of(rw.cache).d
        if rao.in_scope("shop", d):
            table, base = rw.action_table, np.asarray(rw.env.action_masks(), dtype=bool)
            sell = [i for i in range(len(d["areas"]["jokers"]))
                    if (e := rao._entry(table, rao.SELL_JOKER, i)) is not None and base[e]]   # noqa: SLF001
            g = rw.cache.game
            caps.append({"d": copy.deepcopy(d), "sellable": sell, "hidden": pv.gate_j(g),
                         "owns_stone": pv.owns_stone(g, list(g.hand)), "deal": seed, "visit": visit})
        return real(env, rw, seed, step, visit, null)
    jor.fire = spy
    try:
        for deal in (796021, 796022):
            rss.play_seed(make_env(**flags), model, rss.ShopController("AO"), deal)
    finally:
        jor.fire = real
    return caps


def ev(st, d=None, **kw):
    kw = {"sellable": st["sellable"], "hidden": st["hidden"], "owns_stone": st["owns_stone"], "deal": st["deal"],
          "visit": st["visit"], **kw}
    return rao.evaluate(st["d"] if d is None else d, **kw)


@pytest.fixture(scope="module")
def swap_state(states):
    st = next((s for s in states if ev(s).outcome == "swap"), None)
    assert st is not None, "no captured exit where R would swap (796021-796022)"
    return st


# ------------------------------------------------------------------------------------------------ test 1: classes
def test_classes_cover_every_engine_joker_once():
    keys = [k for c in rao.CLASSES.values() for k in c]
    engine = {k for k, v in rs3._centers().items() if v.get("set") == "Joker"}            # noqa: SLF001
    assert len(engine) == 150 and len(keys) == 150 and set(keys) == engine
    assert {c: len(k) for c, k in rao.CLASSES.items()} == {"S": 60, "K": 2, "C": 2, "G": 23, "N": 3, "D": 7, "E": 22,
                                                           "R": 9, "U": 22}
    assert rao.SELL_CLASSES == ("S", "D") and set(rao.BUY_CLASSES) == {"S", "C", "G", "N", "K"}
    assert rao.CLASS_OF["j_blueprint"] == rao.CLASS_OF["j_brainstorm"] == "K"
    assert rao.CLASS_OF["j_abstract"] == "S" and rao.CLASS_OF["j_campfire"] == "G" and rao.CLASS_OF["j_bull"] == "C"


def test_config_digest_and_arms():
    c = rao.config()
    assert (c["margin"], c["z"], c["samples"], c["reserve"]) == (0.15, 2.33, 32, 25) and rao.ACTIVE == rao.CONFIG
    assert c["digest"] == rao.config()["digest"] and len(c["digest"]) == 64
    assert rss.ARMS["RAO"] == {**rss.ARMS["AO"], "rao": True}
    assert rss.ARMS["LH2RAOa4"] == {**rss.ARMS["LH2AOa4"], "rao": True}
    assert rss.lh_config("LH2RAOa4") == rss.lh_config("LH2AOa4")
    assert rss.ARMS["RAO1C"] == {**rss.ARMS["AO1C"], "rao": True}                       # Round 33 Step 1 (b1)
    assert not any(v.get("rao") for k, v in rss.ARMS.items() if k not in ("RAO", "LH2RAOa4", "RAO1C"))


def test_identity_adds_only_the_rao_block(monkeypatch):
    import rust_shop_panel as rsp
    monkeypatch.setattr(rsp, "check_trained_version", lambda p: None)
    path, flags = "tests/test_shop21.py", {"actions": 640}
    for ref, new in (("AO", "RAO"), ("LH2AOa4", "LH2RAOa4")):
        a, b = rsp.identity(path, flags, ref), rsp.identity(path, flags, new)
        assert "rao" not in a and b["rao"] == rao.config() and {k: v for k, v in b.items() if k != "rao"} == a
    assert rsp.arm_streams("AO") == rsp.arm_streams("RAO")[:-2] and rsp.arm_streams("RAO")[-2:] == rsp.RAO_STREAMS
    merged = rsp.merge_chunks([{"agent": "x", "arm": "AO", "rows": [], "seconds": 0.0, "identity": {}}])
    assert not any(k in merged[0] for k in rsp.RAO_STREAMS)          # other arms' results unchanged


def test_production_guard(monkeypatch):
    monkeypatch.delenv(rss.SHOP21_PRODUCTION_ENV, raising=False)
    for deal in (933150, 933299, 952000, 952999):
        with pytest.raises(rss.Shop21ReservedDeal):
            rss.check_shop21_deal(deal, "AO")
        with pytest.raises(rss.Shop21ReservedDeal):
            rss.ShopController("A").start(deal)
    for deal in (933149, 933300, 951999, 953000, 796020):
        rss.check_shop21_deal(deal, "RAO")
    monkeypatch.setenv(rss.SHOP21_PRODUCTION_ENV, "A")
    rss.check_shop21_deal(933150, "RAO")
    rss.check_shop21_deal(933299, "AO")
    for deal, arm in ((933150, "LH2RAOa4"), (952000, "LH2RAOa4"), (952000, "AO")):
        with pytest.raises(rss.Shop21ReservedDeal):
            rss.check_shop21_deal(deal, arm)
    monkeypatch.setenv(rss.SHOP21_PRODUCTION_ENV, "B")
    rss.check_shop21_deal(952999, "LH2AOa4")
    with pytest.raises(rss.Shop21ReservedDeal):
        rss.check_shop21_deal(933150, "RAO")


# ------------------------------------------------------------------------------------------------ test 2: no peeking
def _signature(st, d, owns_stone=None):
    f = ev(st, d, owns_stone=st["owns_stone"] if owns_stone is None else owns_stone)
    est = f.estimator
    return {"hands": est.public_hands(est.size(d)), "old": f.old.tolist(), "outcome": f.outcome,
            "pairs": [(p["i"], p["slot"], p["status"], p["new"].tolist() if "new" in p else None) for p in f.pairs],
            "choice": None if f.choice is None else (f.choice["i"], f.choice["slot"])}


def test_estimator_deterministic_and_public(swap_state):
    st = swap_state
    base = _signature(st, st["d"])
    assert base["choice"] is not None and base == _signature(st, copy.deepcopy(st["d"]))
    rng = np.random.default_rng(7)
    shuffled = copy.deepcopy(st["d"])
    deck = shuffled["areas"]["deck"]
    shuffled["areas"]["deck"] = [deck[i] for i in rng.permutation(len(deck))]
    assert base == _signature(st, shuffled)
    private = copy.deepcopy(shuffled)
    for c in private["areas"]["deck"]:
        c["base"]["times_played"] = int(rng.integers(0, 9))
        c["base"]["suit_nominal_original"] = float(rng.random())
    assert base == _signature(st, private)
    # a Stone with a hidden base: changing that base changes nothing R sees
    stoned = copy.deepcopy(st["d"])
    stone = stoned["areas"]["deck"][5]
    stone["center"] = "m_stone"
    s_base = _signature(st, stoned, owns_stone=True)
    hidden = copy.deepcopy(stoned)
    h = hidden["areas"]["deck"][5]
    other = next(c for c in hidden["areas"]["deck"] if c["base"]["id"] != h["base"]["id"]
                 and c["base"]["suit"] != h["base"]["suit"])
    h["base"], h["front"] = copy.deepcopy(other["base"]), other["front"]     # another, engine-consistent hidden base
    hidden["areas"]["deck"] = [hidden["areas"]["deck"][i] for i in rng.permutation(len(hidden["areas"]["deck"]))]
    assert s_base == _signature(st, hidden, owns_stone=True)
    assert any(k[0] == -1 for hand in s_base["hands"] for k in hand)       # the Stone is sampled, rankless


# ------------------------------------------------------------------------------------------------ test 3: post-trade
def test_ordinary_pair_is_the_engines_post_trade_board(swap_state):
    from jackdaw.core.game import Game
    st = swap_state
    f = ev(st)
    p = f.choice
    g = Game.from_dict(copy.deepcopy(st["d"]))                     # the wheel's own route, not game_from_dict
    g.step(["SellCard", "jokers", p["i"]])
    g.step(["BuyCard", next(k for k, c in enumerate(g.shop_jokers) if int(c.sort_id) == p["buy_sid"])])
    eng = g.to_dict()
    assert rao.board_list(eng) == rao.board_list(p["post"]) and eng["game"]["dollars"] == p["a"]
    jokers, _ = rao.ao_order(p["post"])
    assert {int(j["sort_id"]) for j in jokers} == {s for _, s, _ in rao.board_list(eng)}
    assert p["buy_sid"] in {int(j["sort_id"]) for j in jokers} and p["sell_sid"] not in {int(j["sort_id"]) for j in jokers}


def _with_joker(st, key, edition=None, sell_first=True):
    """The state with `key` added by the engine (after selling joker 0 to make room unless sell_first is False)."""
    g = rs.game_from_dict(copy.deepcopy(st["d"]))
    if sell_first:
        g.step(["SellCard", "jokers", 0])
    g.debug_add(key, **({"edition": edition} if edition else {}))
    d = rs.game_to_dict(g)
    assert d["phase"] == "shop"
    return d


def test_held_campfire_xmult_after_the_sale_is_scored(swap_state):
    st = swap_state
    d = _with_joker(st, "j_campfire")
    ci = next(i for i, j in enumerate(d["areas"]["jokers"]) if j["center"] == "j_campfire")
    sell = [i for i in range(len(d["areas"]["jokers"])) if i != ci]
    f = ev(st, d, sellable=sell, cfg=rao.Config(margin=-1e18, z=-1e18))
    p = next(p for p in f.pairs if p.get("post") is not None and "new" in p)
    x0 = float(d["areas"]["jokers"][ci]["ability"]["x_mult"])
    camp = next(j for j in p["post"]["areas"]["jokers"] if j["center"] == "j_campfire")
    assert float(camp["ability"]["x_mult"]) > x0                     # the sale grew it in the engine's post-trade state
    frozen = copy.deepcopy(p["post"])
    next(j for j in frozen["areas"]["jokers"] if j["center"] == "j_campfire")["ability"]["x_mult"] = x0
    assert np.array_equal(f.estimator.scores(p["post"]), p["new"])
    assert f.estimator.scores(p["post"]).mean() > f.estimator.scores(frozen).mean()


def test_held_negative_is_neg_capacity_not_a_failure(swap_state):
    st = swap_state
    d = _with_joker(st, "j_joker", edition="negative", sell_first=False)
    jk = d["areas"]["jokers"]
    ni = next(i for i, j in enumerate(jk) if (j.get("edition") or {}).get("type") == "negative")
    assert len(jk) >= int(d["game"]["joker_slots"])
    f = ev(st, d, sellable=list(range(len(jk))))
    n_offers = sum(1 for c in d["areas"]["shop_jokers"] if rao.is_joker_offer(c) and not rao.ohr.is_negative(c))
    assert f.row["inel_neg_capacity"] == n_offers > 0
    assert not any(p["i"] == ni for p in f.pairs) and f.row["preflight_fail"] == 0


def test_copier_is_never_offered_for_sale(swap_state):
    st = swap_state
    d = _with_joker(st, "j_blueprint")
    jk = d["areas"]["jokers"]
    f = ev(st, d, sellable=list(range(len(jk))))
    assert not any(p["sell_key"] == "j_blueprint" for p in f.pairs)
    n_offers = sum(1 for c in d["areas"]["shop_jokers"] if rao.is_joker_offer(c) and not rao.ohr.is_negative(c))
    assert f.row["inel_class"] >= n_offers


def test_bull_board_score_rises_with_cash_after(states):
    st = next(s for s in states if any(j["center"] == "j_bull" for j in s["d"]["areas"]["jokers"])
              and ev(s).row["preflight_ok"] > 0)
    f = ev(st)
    p = next(p for p in f.pairs if p.get("post") is not None)
    means = []
    for extra in (0, 50, 200):
        post = copy.deepcopy(p["post"])
        post["game"]["dollars"] = p["a"] + extra
        means.append(f.estimator.scores(post).mean())
    assert means[0] < means[1] < means[2]


# ------------------------------------------------------------------------------------------------ test 4: atomicity
class Counting:
    """The model behind play_seed's predict interface, counting policy calls."""

    def __init__(self, m):
        self.m, self.calls = m, 0

    def predict(self, *a, **kw):
        self.calls += 1
        return self.m.predict(*a, **kw)

    def __getattr__(self, k):
        return getattr(self.m, k)


def test_swap_and_noop_accounting(model_flags, monkeypatch):
    model, flags = model_flags
    cm = Counting(model)
    env, _ = stack(flags)
    from balatro_wrappers import run_wrapper_of
    rw0 = run_wrapper_of(env)
    inner = rw0.env._inner                                            # noqa: SLF001
    cap = inner._max_steps                                            # noqa: SLF001
    seen, real = [], rao.fire

    def spy(env_, rw, seed, step, visit, cfg=None, on_step=None):
        b = (inner._max_steps, inner._step_count, rw._agent_steps, rw.scripted, cm.calls)   # noqa: SLF001
        rec = real(env_, rw, seed, step, visit, cfg, on_step)
        a = (inner._max_steps, inner._step_count, rw._agent_steps, rw.scripted, cm.calls)   # noqa: SLF001
        seen.append((rec, b, a, rao.board_list(rs3.snapshot_of(rw.cache).d)))
        return rec
    monkeypatch.setattr(rao, "fire", spy)
    row = rss.play_seed(env, cm, rss.ShopController("RAO"), 796022)
    swaps = [x for x in seen if x[0].outcome == "swap"]
    noops = [x for x in seen if x[0].outcome != "swap"]
    assert swaps and noops
    for rec, b, a, live in swaps:
        assert rec.steps == 2 and a == (b[0] + 2, b[1] + 2, b[2], False, b[4])   # cap +2, base +2, agent same, no call
        assert live == rao.board_list(rec.choice["post"])          # the live board is the pre-flight's
    for rec, b, a, _ in noops:
        assert rec.steps == 0 and a == b
    assert inner._max_steps == cap                                    # noqa: SLF001 (play_seed restored it)
    assert row["rao_steps"] == 2 * row["rao_swaps"] == 2 * len(swaps) == 2 * len(row["rao_track"])
    assert row["steps"] == row["engine_steps"] == row["agent_steps"] + row["rule_swaps"] + row["rao_steps"]
    assert row["rao_firings"] == len(row["rao_log"]) == sum(1 for f in row["ao_log"] if f["ante"] in rao.ANTES)
    t = row["rao_track"][0]
    assert t["first"] == 1 and t["blinds_done"] >= 0 and t["next_blind_no"] == t["blinds_done"] + 1
    assert t["end_blinds_done"] >= t["blinds_done"] and t["removed_by"] in ("", *rao.REMOVED)


def test_buy_refused_after_the_sale_raises(model_flags, monkeypatch):
    model, flags = model_flags
    from evaluate import make_env
    real = rao._entry                                                 # noqa: SLF001
    monkeypatch.setattr(rao, "_entry", lambda table, t, target: None if t == rao.BUY else real(table, t, target))
    with pytest.raises(rao.HalfSwap):
        rss.play_seed(make_env(**flags), model, rss.ShopController("RAO"), 796022)


def test_preflight_failure_plays_nothing(model_flags, monkeypatch):
    model, flags = model_flags
    from evaluate import make_env
    tr_ao, tr_r = [], []
    rss.play_seed(make_env(**flags), model, rss.ShopController("AO"), 796022, trace=tr_ao)

    def refuse(*a, **kw):
        raise rao.PreflightFail("forced")
    monkeypatch.setattr(rao, "preflight", refuse)
    row = rss.play_seed(make_env(**flags), model, rss.ShopController("RAO"), 796022, trace=tr_r)
    assert tr_r == tr_ao and row["rao_swaps"] == row["rao_steps"] == 0
    assert row["rao_preflight_fail"] == row["rao_preflight_attempts"] > 0 and row["rao_scorer_fail"] == 0


def test_forced_failures_counted_apart(swap_state):
    st = swap_state
    d = st["d"]
    nan = np.full(32, np.nan)

    def only_current(fn):
        return lambda est, base: fn() if base is d else est.scores(base)

    def only_post(fn):
        return lambda est, base: est.scores(base) if base is d else fn()

    def boom():
        raise ValueError("forced")
    for scorer in (only_current(boom), only_current(lambda: nan)):
        f = ev(st, scorer=scorer)
        assert f.outcome == "current_fail" and f.row["current_fail"] == f.row["current_attempt"] == 1
        assert f.row["preflight_attempts"] == f.row["degenerate"] == 0 and f.choice is None
    for scorer in (only_post(boom), only_post(lambda: nan)):
        f = ev(st, scorer=scorer)
        r = f.row
        assert r["scorer_fail"] == r["preflight_ok"] == r["preflight_attempts"] > 0
        assert r["current_fail"] == r["preflight_fail"] == r["degenerate"] == r["passing"] == 0 and f.outcome == "no_pass"
    f = ev(st, pre=lambda *a: (_ for _ in ()).throw(rao.PreflightFail("forced")))
    assert f.row["preflight_fail"] == f.row["preflight_attempts"] > 0 and f.row["scorer_fail"] == 0
    f = ev(st, scorer=lambda est, base: np.zeros(32))               # finite mean(old) <= 0: degenerate, not a failure
    r = f.row
    assert r["degenerate"] == r["preflight_attempts"] > 0 and r["scorer_fail"] == r["current_fail"] == 0
    stones = copy.deepcopy(d)                                        # no non-Stone card for the pad: current_fail
    for c in stones["areas"]["deck"]:
        c["center"] = "m_stone"
    assert ev(st, stones).outcome == "current_fail"
    dirty = copy.deepcopy(d)                                         # a base invariant violated: current_fail
    dirty["sim"]["pending_deck_bottom"] = [copy.deepcopy(d["areas"]["deck"][0])]
    assert ev(st, dirty).outcome == "current_fail"


# ------------------------------------------------------------------------------------------------ test 5: null control
def test_null_control_margin_infinite_is_ao(model_flags, monkeypatch):
    model, flags = model_flags
    monkeypatch.setattr(rao, "ACTIVE", rao.Config(margin=math.inf))
    scored, secs = 0, []
    for deal in DEALS[:5]:
        out = {}
        for arm in ("AO", "RAO"):
            env, rec = stack(flags)
            tr = []
            row = rss.play_seed(env, model, rss.ShopController(arm), deal, trace=tr)
            out[arm] = (tr, row, rec.streams())
        (ta, ra, sa), (tb, rb, sb) = out["AO"], out["RAO"]
        assert ta == tb and sa == sb
        assert {k: v for k, v in rb.items() if not k.startswith("rao_")} == ra
        assert rb["rao_swaps"] == rb["rao_steps"] == 0
        scored += sum(int(e["current_attempt"]) for e in rb["rao_log"])
        secs += [float(e["seconds"]) for e in rb["rao_log"] if int(e["current_attempt"])]
    assert scored >= 1                                               # not vacuous: R scored boards
    print(f"\nshop21 null control: {scored} scored visits on {DEALS[0]}-{DEALS[4]}, mean {np.mean(secs):.3f} s, "
          f"max {max(secs):.3f} s per scored visit")


# ------------------------------------------------------------------------------------------------ test 6: the checker
def _blinds(seed, n_beaten, tail=0, score=100.0):
    rows, hands = [], []
    for i in range(1, n_beaten + 2):
        rows.append({"seed": seed, "blind_no": i, "ante": (i - 1) // 3 + 1, "slot": ("Small", "Big", "Boss")[(i - 1) % 3],
                     "blind_index": i, "outcome": "beaten" if i <= n_beaten else "lost", "chips": 100, "target": 50,
                     "entry_board": "[]", "end_board": "[]", "tail": tail if i > 3 else 0})
        hands.append({"seed": seed, "blind_no": i, "ante": (i - 1) // 3 + 1, "hand_type": "Pair", "null": 0,
                      "chips": score if i > 3 else 100.0, "mult": 1.0})
    return rows, hands


R_ZERO = {f"rao_{k}": 0 for k in rao.Tracker.COLUMNS}


def _game(seed, swap: bool, stage: str):
    """(control job parts, R job parts) of one synthetic deal: 5 blinds; with an R swap after blind 3, 4 blinds."""
    ctrl_b, ctrl_h = _blinds(seed, 5)
    base = {"seed": seed, "won": 0, "masked_taken": 0, "dead_end": 0, "rule_swaps": 1, "ao_swaps": 1, "ao_firings": 1,
            **({"lh_decisions": 0, "lh_replaced": 0, "lh_changed": 0, "lh_face_down": 0} if stage == "B" else {})}
    ctrl = {"row": {**base, "blinds": 5, "steps": 50, "engine_steps": 50, "agent_steps": 49}, "blinds": ctrl_b,
            "hands": ctrl_h}
    aol = [{"seed": seed, "ante": 4, "reason": "", "swaps": 1, "step": 30}]
    lg = {k: 0 for k in rao.LOG_COLUMNS}
    lg.update(seed=seed, ante=4, step=30, outcome="no_pass", dollars=40, r="", lb="", a="")
    if not swap:
        new = {"row": {**ctrl["row"], **R_ZERO, "rao_firings": 1, "rao_out_no_pass": 1}, "blinds": ctrl_b,
               "hands": ctrl_h, "log": [lg], "track": []}
        return ctrl, new
    nb, nh = _blinds(seed, 4, tail=1, score=150.0)
    lg.update(outcome="swap", current_attempt=1, pairs_legal=1, preflight_attempts=1, preflight_ok=1, passing=1, r=0.2,
              lb=10.0, a=30, sell_key="j_half", buy_key="j_clever", sale_hash="h1", buy_hash="h2")
    row = {**base, **R_ZERO, "blinds": 4, "steps": 46, "engine_steps": 46, "agent_steps": 43, "rao_steps": 2,
           "rao_swaps": 1, "rao_firings": 1, "rao_out_swap": 1, "rao_current_attempts": 1, "rao_pairs_legal": 1,
           "rao_preflight_attempts": 1, "rao_preflight_ok": 1, "rao_passing": 1}
    tr = {k: "" for k in rao.TRACK_COLUMNS}
    tr.update(seed=seed, swap_no=1, first=1, blinds_done=3, next_blind_no=4, end_blinds_done=5, r=0.2, bought_back=0,
              picked_back=0)
    return ctrl, {"row": row, "blinds": nb, "hands": nh, "log": [lg], "track": [tr]}


def _jobs(stage, deals, swaps_per_copy):
    ref, new = c21.arms(stage)
    jobs, expected = [], {"cells": {}}
    for k, n_sw in zip(c21.COPIES, swaps_per_copy):
        parts = [_game(s, i < n_sw, stage) for i, s in enumerate(deals)]
        for arm, side in ((ref, 0), (new, 1)):
            ident = {"model_sha256": c21.PINS[k], "arm": arm}
            expected["cells"][c21.cell(k, arm)] = ident
            j = {"agent": c21.agent(k), "arm": arm, "identity": ident, "seconds": 1.0 * len(deals),
                 "rows": [p[side]["row"] for p in parts], "blinds": [b for p in parts for b in p[side]["blinds"]],
                 "hands": [h for p in parts for h in p[side]["hands"]],
                 "game_end": [{"seed": s, "outcome": "lost"} for s in deals],
                 "ao_log": [{"seed": s, "ante": 4, "reason": "", "swaps": 1, "step": 30} for s in deals],
                 "lh_log": []}
            if side:
                j["rao_log"] = [e for p in parts for e in p[1]["log"]]
                j["rao_track"] = [t for p in parts for t in p[1]["track"]]
            jobs.append(j)
    return jobs, expected


def _validity(stage, deals, jobs, expected):
    V, _ = c21.validity_doc(jobs, stage, deals, c21.COPIES, expected, {})
    return V


def _cells(jobs):
    return {c21.sc.cell_name(j["agent"], j["arm"]): j for j in jobs}


def test_checker_stage_a_valid_and_threshold_equality():
    deals = c21.STAGES["A"]["block"]
    jobs, exp = _jobs("A", deals, (8, 18, 19))                      # pooled 45 of 450, copy 1 at 8 of 150
    V = _validity("A", deals, jobs, exp)
    assert V["status"] == c21.PASS, V["gate_failures"]
    R = c21.compute_a(_cells(jobs), deals, c21.COPIES, V["gates"], False)
    r1 = R["stop_rules"]["1_exposure"]
    assert (r1["pooled"], r1["need_pooled"], r1["need_copy"][1], r1["copies"][1]) == (45, 45, 8, 8) and not r1["fired"]
    assert R["status"] == c21.PASS and R["sizing"]["status"] == "SIZED" and R["sizing"]["N"] >= 400
    for sw in ((7, 19, 19), (8, 18, 18)):                            # one below either threshold: rule 1 fires
        jobs2, exp2 = _jobs("A", deals, sw)
        V2 = _validity("A", deals, jobs2, exp2)
        R2 = c21.compute_a(_cells(jobs2), deals, c21.COPIES, V2["gates"], False)
        assert R2["status"] == c21.STOP and "1_exposure" in R2["fired"] and R2["sizing"] is None


def _break(kind, jobs):
    """One failed evidence gate on a valid fixture."""
    new = [j for j in jobs if j["arm"] in ("RAO", "LH2RAOa4")][0]
    if kind == "pins":
        new["identity"] = {**new["identity"], "model_sha256": "0" * 64}
    elif kind == "prefix":
        b = next(b for b in new["blinds"] if b["blind_no"] == 2 and b["seed"] == new["rows"][0]["seed"])
        new["blinds"][new["blinds"].index(b)] = {**b, "chips": 99}
    elif kind == "loophole":
        new["rows"][0] = {**new["rows"][0], "won": 1}
    return kind


@pytest.mark.parametrize("kind", ["pins", "prefix", "loophole"])
def test_checker_failed_gates_give_no_route(kind):
    deals = c21.STAGES["A"]["block"]
    jobs, exp = _jobs("A", deals, (15, 15, 15))
    _break(kind, jobs)
    V = _validity("A", deals, jobs, exp)
    assert V["status"] == c21.INVALID and not V["gates"][kind] and isinstance(V["gates"][kind], bool)
    R = c21.compute_a(_cells(jobs), deals, c21.COPIES, V["gates"], False)
    assert R["status"] == c21.INVALID and R["stop_rules"] is None and R["sizing"] is None
    assert R["blinds"]["P"] < 0 and R["blinds"]["upper"] < 0.15
    nb = c21.STAGES["B"]["block"][:450]
    jb, eb = _jobs("B", nb, (45, 45, 45))
    _break(kind, jb)
    VB = _validity("B", nb, jb, eb)
    RB = c21.compute_b(_cells(jb), nb, c21.COPIES, VB["gates"], False)
    assert VB["status"] == c21.INVALID and RB["verdict"] == c21.INVALID and RB["routes"] == []
    assert RB["primary"]["lower"] < 0 and RB["primary"]["upper"] < 0.15


def test_checker_stage_b_exposure_and_routes():
    deals = c21.STAGES["B"]["block"][:450]
    jobs, exp = _jobs("B", deals, (45, 45, 45))                     # every copy at ceil(0.10 x 450) = 45
    V = _validity("B", deals, jobs, exp)
    assert V["status"] == c21.PASS, V["gate_failures"]
    R = c21.compute_b(_cells(jobs), deals, c21.COPIES, V["gates"], False)
    assert R["primary"]["exposure"]["need"] == 45 and R["primary"]["exposure"]["met"]
    assert R["verdict"] == c21.HURTS and R["routes"] == [c21.ROUTE_BOUND]
    jobs2, exp2 = _jobs("B", deals, (45, 44, 45))
    V2 = _validity("B", deals, jobs2, exp2)
    R2 = c21.compute_b(_cells(jobs2), deals, c21.COPIES, V2["gates"], False)
    assert V2["status"] == c21.PASS and R2["verdict"] == c21.NEX and R2["routes"] == []
    assert R2["primary"]["upper"] < 0.15
    assert c21.verdict_b(True, True, 0.01, 0.3) == (c21.HELPS, [c21.ROUTE_HELPS])
    assert c21.verdict_b(True, True, -0.1, 0.1) == (c21.NMR, [c21.ROUTE_BOUND])
    assert c21.verdict_b(True, True, -0.1, 0.2) == (c21.NMR, [c21.ROUTE_OTHER])
    assert c21.verdict_b(True, True, 0.0, 0.2)[0] == c21.NMR                  # lower = 0 is not above 0


def _nb_pair(seed, ctrl_score, new_score, same_index=True, null_new=False, no_hand_new=False):
    cb = [{"seed": seed, "blind_no": 4, "blind_index": 4}]
    nbl = [{"seed": seed, "blind_no": 4, "blind_index": 4 if same_index else 5}]
    ch = [{"seed": seed, "blind_no": 4, "null": 0, "chips": ctrl_score, "mult": 1}]
    nh = [] if no_hand_new else [{"seed": seed, "blind_no": 4, "null": int(null_new), "chips": new_score, "mult": 1}]
    tr = {"seed": seed, "swap_no": 1, "first": 1, "blinds_done": 3, "r": 0.2}
    return {"blinds": cb, "hands": ch}, {"blinds": nbl, "hands": nh, "rao_track": [tr]}


def test_checker_next_blind_populations():
    cases = [_nb_pair(1, 100, 150), _nb_pair(2, 100, 50), _nb_pair(3, 100, 150, same_index=False),
             _nb_pair(4, 100, 100), _nb_pair(5, 100, 150, null_new=True), _nb_pair(6, 100, 0, no_hand_new=True),
             _nb_pair(7, 0, 80)]
    ref = {"blinds": [b for c in cases for b in c[0]["blinds"]], "hands": [h for c in cases for h in c[0]["hands"]]}
    new = {k: [x for c in cases for x in c[1][k]] for k in ("blinds", "hands", "rao_track")}
    o = c21.next_blind([(ref, new)])
    assert (o["first_swaps"], o["matched"], o["unmatched"], o["no_hand"], o["null"], o["ties"]) == (7, 6, 1, 1, 1, 1)
    assert (o["n_sign"], o["r_higher"], o["zero_old"]) == (3, 2, 1)       # the zero control: in the sign, not the ratio
    assert len(o["ratios"]) == 3 and sorted(round(x, 3) for x in o["ratios"]) == [-0.5, 0.0, 0.5]   # the tie is in
    rules = c21.stop_rules({1: 1}, {1: 1}, {"attempts": 0, "failures": 0, "rate": None}, c21.retention([]), o)
    assert not rules["2_failure"]["applicable"] and not rules["2_failure"]["fired"]
    assert not rules["3_undone"]["applicable"] and rules["3_undone"]["share"] is None and not rules["3_undone"]["fired"]
    assert not rules["4_next_blind"]["applicable"] and not rules["4_next_blind"]["fired"]   # 3 < 30 pairs
    many = dict(o, n_sign=30, r_higher=16)
    assert c21.stop_rules({1: 1}, {1: 1}, c21.failure_rate([]), c21.retention([]), many)["4_next_blind"]["fired"]
    assert not c21.stop_rules({1: 1}, {1: 1}, c21.failure_rate([]), c21.retention([]),
                              dict(o, n_sign=40, r_higher=22))["4_next_blind"]["fired"]   # 22/40 = 0.55 is not under


def test_checker_failure_and_retention_rules():
    fr = c21.failure_rate([{"current_attempt": 1, "preflight_attempts": 99, "current_fail": 0, "preflight_fail": 1,
                            "scorer_fail": 0}])
    assert fr == {"attempts": 100, "failures": 1, "rate": 0.01}
    r = c21.stop_rules({1: 10}, {1: 10}, fr, c21.retention([]), c21.next_blind([]))
    assert r["2_failure"]["applicable"] and not r["2_failure"]["fired"]           # 1% is not above 1%
    fr2 = dict(fr, failures=2, rate=0.02)
    assert c21.stop_rules({1: 10}, {1: 10}, fr2, c21.retention([]), c21.next_blind([]))["2_failure"]["fired"]
    t = lambda how, rem, end: {"blinds_done": 3, "end_blinds_done": 3 + end, "removed_by": how,  # noqa: E731
                               "removed_blinds_done": "" if not how else 3 + rem}
    ret = c21.retention([t("agent_shop", 1, 4), t("", None, 4), t("R", 1, 4), t("agent_blind", 0, 0)])
    assert (ret["eligible1"], ret["censored1"], ret["sold1"]) == (3, 1, 1) and ret["by"]["R"] == 1
    assert not c21.stop_rules({1: 10}, {1: 10}, fr, ret, c21.next_blind([]))["3_undone"]["fired"]   # 1 of 3
    ret2 = c21.retention([t("agent_shop", 1, 4), t("", None, 4)])
    assert c21.stop_rules({1: 10}, {1: 10}, fr, ret2, c21.next_blind([]))["3_undone"]["fired"]     # 50% fires


def test_checker_sizing_and_rounding():
    m = math.sqrt(149 / 134.311)
    assert abs(m - 1.0533) < 1e-4
    assert c21.sizing(0.3)["s_plan"] == 1.109 and (c21.sizing(0.3)["n_raw"], c21.sizing(0.3)["N"]) == (430, 450)
    s = c21.sizing(1.5 / m)
    assert (s["n_raw"], s["N"], s["status"]) == (785, 800, "SIZED")
    big = c21.sizing(1.7)
    assert big["N"] is None and big["status"] == "OWNER_DECISION" and big["n_raw"] > 1000
    assert c21.ceil_pct(10, 450) == 45 and c21.ceil_pct(5, 150) == 8 and c21.ceil_pct(10, 451) == 46


def test_checker_reads_real_games(model_flags):
    """run_job's real rows and streams for AO and RAO on 796021 (no swap) and 796022 (a swap) pass every gate."""
    from dataclasses import asdict

    import rust_shop_panel as rsp
    th = asdict(rss.THRESHOLDS)
    deals = range(796021, 796023)                                   # 796021: no swap; 796022: a swap
    jobs = [rsp.run_job((AGENT, arm, len(deals), deals.start, th)) for arm in ("AO", "RAO")]
    import json
    jobs = json.loads(json.dumps(jobs))                             # the checkpoint / results.json round trip
    expected = {"cells": {c21.cell(1, j["arm"]): j["identity"] for j in jobs}}
    V, lines = c21.validity_doc(jobs, "A", deals, (1,), expected, {})
    assert V["status"] == c21.PASS, V["gate_failures"]
    assert V["prefix"]["1"]["with_swap"] >= 1 and V["prefix"]["1"]["no_swap"] >= 1
    R = c21.compute_a(_cells(jobs), deals, (1,), V["gates"], True)
    assert R["status"] in (c21.PASS, c21.STOP) and R["measures"]["copies"]["1"]["swaps"] >= 1
    assert R["measures"]["next_blind"]["first_swaps"] >= 1
    assert c21.text_a(R)
    s = rsp.summarize(jobs[1])                                      # the panel's summary of an R arm
    assert s["rao_swaps"] >= 1 and s["rao_games_swapped"] >= 1 and s["rao_firings"] == len(jobs[1]["rao_log"])
