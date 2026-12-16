"""shop26 Stage C evaluation arms (notes/decisions/rust_port/shop26/stageC_prereg.md sections 2, 5.1, 5.3, 5.4 and 6;
build design W3): AO1C (AO1 at Antes 1-8 plus the Blueprint recorder), AO1SC (the AO1 parent scan) and the Stage C
admission in rust_shop_panel.py. Fixture games use the Stage C fixture block 989000-989099 only.

Recorder games start from deal 989000's first shop (Ante 1), edited the way tests/test_shop26.py edits states (jokers
added with the engine's debug_add, a Blueprint moved onto the shelf) and injected with shop26_stage_b.Rebuilt; a
scripted policy plays the shop moves under test and the real model plays the rest."""
from __future__ import annotations

import copy
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import raw_files as rf  # noqa: E402
import copier_trade_rule as kr  # noqa: E402
import joker_order_rule as jor  # noqa: E402
import replacement_rule as rr  # noqa: E402
import rust_score as rs  # noqa: E402
import rust_scripted_shop as rss  # noqa: E402
import rust_shop_state as rs3  # noqa: E402
import shop26_stage_b as s26  # noqa: E402
import shop26_stage_c as sc  # noqa: E402

AGENT = "shop13c_s1+ov2"
DEAL = 989000
BUY, SELL, REROLL, NEXT, PICK = 8, 9, 5, 6, 14


def _model():
    from rust_shop_panel import agent_row
    path, flags = agent_row(AGENT)
    if not (ROOT / path).exists():
        pytest.skip("model absent")
    from sb3_contrib import MaskablePPO
    return MaskablePPO.load(str(ROOT / path), device="cpu"), flags


@pytest.fixture(scope="module")
def mf():
    return _model()


@pytest.fixture(scope="module")
def shop0(mf):
    """Deal 989000's first shop decision (Ante 1) under the real model: (snapshot, rebuild state)."""
    from balatro_wrappers import run_wrapper_of
    from evaluate import make_env
    model, flags = mf
    env = make_env(**flags)
    rw = run_wrapper_of(env)
    obs, _ = env.reset(seed=DEAL)
    while rw._phase() != "shop":                                                            # noqa: SLF001
        obs, *_ = env.step(int(model.predict(obs, action_masks=env.action_masks(), deterministic=True)[0]))
    return copy.deepcopy(rs3.snapshot_of(rw.cache).d), s26.rebuild_state(rw)


def _state(d, held, offer=None, dollars=20):
    """`d` with jokers `held` (engine debug_add, in order), the shelf emptied of jokers, and an optional single joker
    offer moved onto the shelf."""
    g = rs.game_from_dict(copy.deepcopy(d))
    while rs.game_to_dict(g)["areas"]["jokers"]:
        g.step(["SellCard", "jokers", 0])
    for k in held:
        g.debug_add(k)
    sid = g.debug_add(offer) if offer else None
    x = rs.game_to_dict(g)
    x["areas"]["shop_jokers"] = []
    if sid is not None:
        card = next(c for c in x["areas"]["jokers"] if int(c["sort_id"]) == int(sid))
        x["areas"]["jokers"] = [c for c in x["areas"]["jokers"] if int(c["sort_id"]) != int(sid)]
        x["areas"]["shop_jokers"] = [dict(card, added_to_deck=False)]
    x["game"] = dict(x["game"], dollars=dollars)
    return rs.game_to_dict(rs.game_from_dict(x))


class Scripted:
    """A policy: `plan(rw, table, mask, memo)` picks the shop moves under test; None hands the decision to the model."""

    def __init__(self, model, rw, plan):
        self.model, self.rw, self.plan, self.memo = model, rw, plan, {}

    def predict(self, obs, action_masks=None, deterministic=True):
        a = None if self.plan is None else self.plan(self.rw, self.rw.action_table, action_masks, self.memo)
        if a is None:
            return self.model.predict(obs, action_masks=action_masks, deterministic=deterministic)
        assert action_masks[a], "the scripted move is not legal"
        return np.array(a), None


def _entry(table, t, i=None):
    got = [k for k, fa in enumerate(table) if int(fa.action_type) == t and (i is None or fa.entity_target == i)]
    assert len(got) == 1, (t, i, got)
    return got[0]


def _shop(rw):
    return rw._phase() == "shop"                                                             # noqa: SLF001


def plan_buy_sell(rw, table, m, memo):
    """Buy the Blueprint on the shelf, sell it at the next decision, leave the shop; the model plays the rest."""
    if not _shop(rw) or memo.get("done"):
        return None
    d = rs3.snapshot_of(rw.cache).d
    if not memo.get("bought"):
        memo["bought"] = 1
        return _entry(table, BUY, [c["center"] for c in d["areas"]["shop_jokers"]].index(jor.BLUEPRINT))
    if not memo.get("sold"):
        memo["sold"] = 1
        return _entry(table, SELL, [c["center"] for c in d["areas"]["jokers"]].index(jor.BLUEPRINT))
    memo["done"] = 1
    return _entry(table, NEXT)


def plan_buy_sell_in_blind(rw, table, m, memo):
    """Buy the Blueprint, leave the shop, sell it at the first hand decision of the next blind."""
    phase = rw._phase()                                                                     # noqa: SLF001
    d = rs3.snapshot_of(rw.cache).d
    if phase == "shop" and not memo.get("left"):
        if not memo.get("bought"):
            memo["bought"] = 1
            return _entry(table, BUY, [c["center"] for c in d["areas"]["shop_jokers"]].index(jor.BLUEPRINT))
        memo["left"] = 1
        return _entry(table, NEXT)
    if phase == "selecting_hand" and memo.get("left") and not memo.get("sold"):
        memo["sold"] = 1
        return _entry(table, SELL, [c["center"] for c in d["areas"]["jokers"]].index(jor.BLUEPRINT))
    return None


def plan_pick(rw, table, m, memo):
    """Pick the Blueprint from the opened pack."""
    if rw._phase() != "pack_opening" or memo.get("done"):                                   # noqa: SLF001
        return None
    memo["done"] = 1
    d = rs3.snapshot_of(rw.cache).d
    return _entry(table, PICK, [c["center"] for c in d["areas"]["pack_cards"]].index(jor.BLUEPRINT))


def plan_exit(rw, table, m, memo):
    """Leave the first shop at once."""
    if not _shop(rw) or memo.get("done"):
        return None
    memo["done"] = 1
    return _entry(table, NEXT)


def plan_reroll(rw, table, m, memo):
    """Reroll the first shop once, then leave it."""
    if not _shop(rw) or memo.get("done"):
        return None
    if not memo.get("rerolled"):
        memo["rerolled"] = 1
        return _entry(table, REROLL)
    memo["done"] = 1
    return _entry(table, NEXT)


def _game(mf, start, arm, plan):
    model, flags = mf
    d, rb = start
    r = s26.Rebuilt(flags, d, rb)
    r.py.reset = lambda seed=None, **kw: (r.obs, {})
    tr = []
    row = rss.play_seed(r.py, Scripted(model, r.rw, plan), rss.ShopController(arm), DEAL, [], trace=tr)
    return row, tr


@pytest.fixture
def ref_arm(monkeypatch):
    """A test-only reference arm: AO1 without any recorder."""
    monkeypatch.setitem(rss.ARMS, "AO1REF", dict(scripted=False, money=False, ao=True, ao_antes=jor.ANTES_AO1))
    return "AO1REF"


# ------------------------------------------------------------------------------------------------ arms and scope
def test_stage_c_arms_reorder_from_ante_1_and_are_not_stage_b():
    for arm in rss.SHOP26C_ARMS:
        f = rss.ARMS[arm]
        assert f["ao"] and tuple(f["ao_antes"]) == jor.ANTES_AO1 == (1, 2, 3, 4, 5, 6, 7, 8)
        assert not f.get("s26") and not f.get("lh") and not f.get("rr78") and not f.get("ao2") and rss.stage_c_arm(arm)
        assert rss.ShopController(arm).ao_antes == jor.ANTES_AO1
    assert {rss.ARMS[a]["s26c"] for a in rss.SHOP26C_ARMS} == set(sc.MODES)
    assert all(rss.ShopController(a).ao_antes == jor.ANTES for a, f in rss.ARMS.items() if f.get("ao") and
               not rss.stage_c_arm(a) and a not in rss.V3_ARMS)      # v3.0's V3AO1 plays AO1 off the Stage C route
    assert all(rss.ShopController(a).ao_antes == jor.ANTES_AO1 and not rss.stage_c_arm(a) for a in rss.V3_ARMS
               if rss.ARMS[a].get("ao"))                     # V3, the no-AO arm (16 Dec 2026), has no AO scope


def test_stage_c_identity_writes_the_ao1_scope(mf):
    from rust_shop_panel import agent_row, identity
    path, flags = agent_row(AGENT)
    for arm in rss.SHOP26C_ARMS:
        ident = identity(path, flags, arm)
        assert ident["ao"] == jor.config(jor.ANTES_AO1) and ident["ao"]["antes"] == list(range(1, 9))
        assert ident["s26c"]["code"] == sc.code_pins() and "s26" not in ident
    assert identity(path, flags, "AO")["ao"] == jor.config()


def test_recorder_and_scan_leave_the_game_unchanged(mf, ref_arm):
    """The eval arm and the scan play exactly the recorder-less AO1 game (every step, action and state hash), and AO1
    reorders at Ante 1-2 on this deal."""
    from evaluate import make_env
    model, flags = mf
    got = {}
    for arm in (ref_arm, "AO1C", "AO1SC"):
        tr = []
        row = rss.play_seed(make_env(**flags), model, rss.ShopController(arm), DEAL, [], trace=tr)
        got[arm] = (tr, row["ao_log"], row["blinds"])
    assert got[ref_arm] == got["AO1C"] == got["AO1SC"]
    assert any(int(f["ante"]) <= 2 and int(f["changed"]) for f in got["AO1C"][1])


# ------------------------------------------------------------------------------------------------ the recorder
def test_buy_then_same_shop_sale(mf, shop0, ref_arm):
    """Opportunity at the first decision, bought there; acquisition, the sale with its snapshot and targets, the
    removal, the visit row and the within-one-blind class; the game equals the reference arm's."""
    start = (_state(shop0[0], ["j_joker"], "j_blueprint"), shop0[1])
    row, tr = _game(mf, start, "AO1C", plan_buy_sell)
    _, tr_ref = _game(mf, start, ref_arm, plan_buy_sell)
    assert tr == tr_ref
    bp = next(int(c["sort_id"]) for c in start[0]["areas"]["shop_jokers"])
    (opp,) = row["c_opp"]
    assert (opp["sid"], opp["path"], opp["fate"], opp["step"], opp["fate_step"]) == (bp, "direct", "bought", 0, 0)
    (acq,) = row["c_acq"]
    assert (acq["sid"], acq["how"], acq["phase"], acq["key"]) == (bp, "buy", "shop", jor.BLUEPRINT)
    (sale,) = row["c_sales"]
    assert sale["sid"] == bp and sale["step"] == 1 and sale["blinds_done"] == acq["blinds_done"]
    assert [c["center"] for c in json.loads(sale["board"])] == ["j_joker", jor.BLUEPRINT]
    assert (sale["target_sid"], sale["live"]) == ("-", 0)                       # rightmost Blueprint copies nothing
    assert (sale["ao1_target_key"], sale["ao1_live"], sale["ao1_reason"]) == ("j_joker", 1, "")
    (gone,) = row["c_removed"]
    assert (gone["sid"], gone["how"], gone["step"]) == (bp, "sold", 1)
    (v,) = row["c_visits"]
    assert v["eligible_sids"] == str(bp) and v["bought_sids"] == str(bp) and v["decisions"] == 1
    (cls,) = sc.classify_window(row["c_acq"], row["c_removed"], row["c_blinds_end"])
    assert cls["class"] == "sold_within" and cls["observed"] == 1
    assert row["c_bp_acquired"] == 1 and row["c_bp_sold"] == 1 and row["c_opportunity_fate"] == "bought"
    assert row["masked_taken"] == 0


def test_held_blueprint_targets_entry_and_ao1_at_ante_1(mf, shop0):
    """A Blueprint held to the right of Joker copies nothing; the shop row shows AO1's target; AO1 moves it at the
    Ante 1 exit, so the next blind is entered live."""
    start = (_state(shop0[0], ["j_joker", "j_blueprint"]), shop0[1])
    row, _ = _game(mf, start, "AO1C", plan_exit)
    shop = [x for x in row["c_shop"] if x["step"] == 0]
    assert len(shop) == 1 and (shop[0]["live"], shop[0]["ao1_target_key"], shop[0]["ao1_live"]) == (0, "j_joker", 1)
    first = row["ao_log"][0]
    assert int(first["ante"]) == 1 and int(first["changed"]) == 1
    e = row["c_entries"][0]
    assert (e["key"], e["target_key"], e["live"], e["ante"]) == (jor.BLUEPRINT, "j_joker", 1, 1)
    assert row["c_bp_entries"] >= 1 and row["c_bp_live_entries"] >= 1 and row["c_acq"] == []
    assert not [o for o in row["c_opp"] if o["step"] == 0]                       # nothing on the first shelf


ACORN_DEAL = 989005          # fixture block: Amber Acorn moves the Blueprint to the right edge at SelectBlind (asserted)


@pytest.fixture(scope="module")
def acorn0(mf):
    """Deal 989005's first blind select with Amber Acorn forced as the blind on deck and Blueprint, Joker, Cavendish
    added in that order (the setup of tests/test_shop09_transitions.py's Amber Acorn case)."""
    from balatro_wrappers import run_wrapper_of
    from evaluate import make_env
    _, flags = mf
    env = make_env(**flags)
    rw = run_wrapper_of(env)
    env.reset(seed=ACORN_DEAL)
    g = rw.env.live_game._g                                                                 # noqa: SLF001
    g.apply_setup(json.dumps({"op": "force_boss", "key": "bl_final_acorn"}))
    for k in (jor.BLUEPRINT, "j_joker", "j_cavendish"):
        g.debug_add(k, None, None, None)
    rw.cache.invalidate()
    return copy.deepcopy(rs3.snapshot_of(rw.cache).d), s26.rebuild_state(rw)


def plan_select(rw, table, m, memo):
    """Select the blind on deck at the first blind-select decision; the model plays the rest."""
    if memo.get("done") or rw._phase() != "blind_select":                                  # noqa: SLF001
        return None
    memo["done"] = 1
    return next(k for k, fa in enumerate(table) if int(fa.action_type) == 2 and m[k])


def test_live_entry_is_read_on_the_board_the_blind_is_played_with(mf, acorn0):
    """Sol code review r1 finding 1: Amber Acorn shuffles the jokers at SelectBlind. Before the select the Blueprint
    copies Joker; after it the Blueprint sits at the right edge and copies nothing. The entry (and the (games) and
    (kept) counts) read the board after the select; the pre-select order stays as a diagnostic."""
    row, _ = _game(mf, acorn0, "AO1C", plan_select)
    e = row["c_entries"][0]
    assert (e["step"], e["blind"], e["key"]) == (0, "Boss", jor.BLUEPRINT)
    assert e["live"] == 0 and e["target_sid"] == "-" and e["board_sids"].split()[-1] == str(e["sid"])
    assert (e["pre_live"], e["pre_target_key"], e["pre_sids"].split()[0]) == (1, "j_joker", str(e["sid"]))
    assert e["face_down"] == 1
    ent = [x for x in row["c_entries"] if x["key"] == jor.BLUEPRINT]
    assert row["c_bp_entries"] == len(ent) and row["c_bp_live_entries"] == sum(int(x["live"]) for x in ent)


def test_offer_lost_at_exit_and_on_reroll(mf, shop0):
    start = (_state(shop0[0], ["j_joker"], "j_blueprint"), shop0[1])
    row, _ = _game(mf, start, "AO1C", plan_exit)
    assert [(o["fate"], o["fate_step"], o["fate_action_type"]) for o in row["c_opp"]] == [("lost_exit", 0, NEXT)]
    row, _ = _game(mf, start, "AO1C", plan_reroll)
    assert [(o["fate"], o["fate_step"], o["fate_action_type"]) for o in row["c_opp"]] == [("lost_reroll", 0, REROLL)]


def test_unfunded_offer_is_seen_not_eligible(mf, shop0):
    start = (_state(shop0[0], [], "j_blueprint", dollars=0), shop0[1])
    row, _ = _game(mf, start, "AO1C", plan_exit)
    assert row["c_opp"] == [] and row["c_opportunity"] == 0
    v = row["c_visits"][0]
    assert v["seen_sids"] and v["eligible_sids"] == "" and v["visit"] == 1


def test_sale_inside_a_blind(mf, shop0):
    """Prereg 5.1 counts sales in a blind: the copier bought in the shop and sold at the next blind's first hand
    decision is a `c_sales` row in `selecting_hand`, removed as sold, within one blind."""
    start = (_state(shop0[0], ["j_joker"], "j_blueprint"), shop0[1])
    row, _ = _game(mf, start, "AO1C", plan_buy_sell_in_blind)
    (acq,) = [a for a in row["c_acq"] if a["key"] == jor.BLUEPRINT]
    (sale,) = [s for s in row["c_sales"] if s["sid"] == acq["sid"]]
    assert sale["phase"] == "selecting_hand" and sale["blinds_done"] == acq["blinds_done"]
    assert [c["center"] for c in json.loads(sale["board"])].count(jor.BLUEPRINT) == 1
    (gone,) = [r for r in row["c_removed"] if r["sid"] == acq["sid"]]
    assert (gone["how"], gone["phase"]) == ("sold", "selecting_hand")
    (e,) = [e for e in row["c_entries"] if e["sid"] == acq["sid"]]          # entered the blind before the sale
    assert e["step"] < sale["step"] and e["live"] == 1                       # AO1 put it left of Joker at the exit
    assert [c["class"] for c in sc.classify_window(row["c_acq"], row["c_removed"], row["c_blinds_end"])] == \
        ["sold_within"]


@pytest.fixture(scope="module")
def pack0(mf):
    """Deal 989000's first pack-opening decision under the real model, a Blueprint in place of the first pack card."""
    from balatro_wrappers import run_wrapper_of
    from evaluate import make_env
    model, flags = mf
    env = make_env(**flags)
    rw = run_wrapper_of(env)
    obs, _ = env.reset(seed=DEAL)
    done = False
    while rw._phase() != "pack_opening" and not done:                                      # noqa: SLF001
        obs, _, t1, t2, _ = env.step(int(model.predict(obs, action_masks=env.action_masks(), deterministic=True)[0]))
        done = t1 or t2
    if done:
        pytest.skip("no pack opened on the fixture deal")
    d, rb = copy.deepcopy(rs3.snapshot_of(rw.cache).d), s26.rebuild_state(rw)
    g = rs.game_from_dict(copy.deepcopy(d))
    sid = g.debug_add(jor.BLUEPRINT)
    x = rs.game_to_dict(g)
    card = next(c for c in x["areas"]["jokers"] if int(c["sort_id"]) == int(sid))
    x["areas"]["jokers"] = [c for c in x["areas"]["jokers"] if int(c["sort_id"]) != int(sid)]
    x["areas"]["pack_cards"][0] = dict(card, added_to_deck=False)
    return rs.game_to_dict(rs.game_from_dict(x)), rb


def test_pack_pick(mf, pack0):
    """A Blueprint picked from an opened pack: a `c_packs` row picked, and a `c_acq` row `pick`."""
    row, _ = _game(mf, pack0, "AO1C", plan_pick)
    (p,) = row["c_packs"][:1]
    assert p["picked"] == 1 and p["step"] == p["pick_step"] == 0
    (acq,) = [a for a in row["c_acq"] if a["sid"] == p["sid"]]
    assert (acq["how"], acq["phase"], acq["action_type"]) == ("pick", "pack_opening", PICK)
    assert row["c_bp_acquired"] >= 1


def test_classify_window_classes():
    acq = [{"seed": 1, "sid": s, "key": jor.BLUEPRINT, "how": h, "blinds_done": 4} for s, h in
           ((1, "buy"), (2, "pick"), (3, "buy"), (4, "buy"), (5, "buy"), (6, "other"))]
    removed = [{"seed": 1, "sid": 1, "how": "sold", "blinds_done": 5},
               {"seed": 1, "sid": 2, "how": "forced", "blinds_done": 4},
               {"seed": 1, "sid": 3, "how": "sold", "blinds_done": 6},
               {"seed": 2, "sid": 4, "how": "sold", "blinds_done": 4}]               # another game's sort id 4
    got = {x["sid"]: (x["class"], x["observed"]) for x in sc.classify_window(acq, removed, 7)}
    assert got == {1: ("sold_within", 1), 2: ("forced_within", 1), 3: ("kept", 1), 4: ("kept", 1), 5: ("kept", 1)}
    got = {x["sid"]: x["class"] for x in sc.classify_window(acq, [], {1: 5})}
    assert set(got.values()) == {"ended_within"}


# ------------------------------------------------------------------------------------------------ the AO1 scan
def test_scan_records_first_eligible_exit_and_k_ao1(mf, shop0):
    start = (_state(shop0[0], ["j_joker"], "j_blueprint"), shop0[1])
    row, _ = _game(mf, start, "AO1SC", plan_exit)
    assert row["s26_first_eligible_step"] == 0 and row["s26_stratum"] == "blueprint"
    first = next(x for x in row["s26_exits"] if int(x["first_eligible"]) == 1)
    assert first["k_eligible"] == 1 and first["ante"] == 1
    assert (row["k_ao1_outcome"], row["k_ao1_key"], row["k_ao1_path"], row["k_ao1_n_trades"]) == \
        ("trade", jor.BLUEPRINT, "direct", 1)
    assert row["s26_side"]["snapshots"] and row["k_rule_steps"] == 0


def test_k_ao1_ranking_matches_the_rerank_script(shop0):
    """K's AO1 ranking equals ao1_k_rerank.py's method (copier_trade_rule.choose with family_order patched to
    AO1's order) on a full board with several sale-funded trades."""
    d = _state(shop0[0], ["j_abstract", "j_blue_joker", "j_popcorn", "j_ice_cream", "j_joker"], "j_blueprint")
    cost = next(int(c["costs"]["cost"]) for c in d["areas"]["shop_jokers"])
    d = rs.game_to_dict(rs.game_from_dict(dict(d, game=dict(d["game"], dollars=cost - 1))))
    p = kr.paths(d, list(range(len(d["areas"]["jokers"]))), {0: True}, False, False)
    assert len(p.trades) >= 3 and all(t.sale is not None for t in p.trades)
    orig = kr.family_order
    kr.family_order = lambda post, family: rr.ao_order(post)[0] if family == "AO1" else orig(post, family)
    try:
        want, wi = kr.choose(d, p.trades, "AO1")
    finally:
        kr.family_order = orig
    got, gi = sc.choose_ao1(d, p.trades)
    assert (got.sid, got.sale_sid) == (want.sid, want.sale_sid)
    assert gi["scores"] == wi["scores"] and gi["rank_order"] == wi["rank_order"] and gi["mean_best"] == wi["mean_best"]


# ------------------------------------------------------------------------------------------------ admission
def _manifest(tmp_path, arms, deals, stage="fixture", name="m.json"):
    from rust_shop_panel import agent_row
    doc = {"tool": sc.MANIFEST_TOOL, "stage": stage, "cells": [[AGENT, m] for m in arms],
           "deals": {AGENT: list(deals)},
           "models": {AGENT: hashlib.sha256((ROOT / agent_row(AGENT)[0]).read_bytes()).hexdigest()},
           "code": sc.code_pins()}
    f = tmp_path / name
    f.write_text(json.dumps(doc))
    return f, hashlib.sha256(f.read_bytes()).hexdigest(), doc


def test_code_files_cover_stage_c_games(mf):
    """Every project module a Stage C game imports (one AO1C and one AO1SC game through run_job, in a fresh process)
    is pinned in `shop26_stage_c.CODE_FILES`, which the launch manifest binds."""
    import os
    import subprocess
    code = (
        "import sys, json; from pathlib import Path; from dataclasses import asdict\n"
        f"sys.path.insert(0, {str(ROOT / 'scripts')!r})\n"
        "import rust_scripted_shop as rss\n"
        "from rust_shop_panel import run_job\n"
        f"for arm in ('AO1C', 'AO1SC'): run_job(({AGENT!r}, arm, 1, ({DEAL},), asdict(rss.THRESHOLDS)))\n"
        f"here = Path({str(ROOT / 'scripts')!r}).resolve()\n"
        "print(json.dumps(sorted({Path(m.__file__).name for m in list(sys.modules.values())\n"
        "      if getattr(m, '__file__', None) and Path(m.__file__).resolve().parent == here})))\n")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True,
                         env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
    ran = set(json.loads(out.stdout.strip().splitlines()[-1]))
    assert "shop26_stage_c.py" in ran
    assert ran - {"machine.py", "raw_files.py"} <= set(sc.CODE_FILES), sorted(ran - set(sc.CODE_FILES))


def test_fixture_block_is_clear_of_every_reservation():
    lo, hi = sc.FIXTURE
    for arm in (*rss.SHOP26C_ARMS, "AO", "AO26"):
        for deal in (lo, (lo + hi) // 2, hi):
            rss.check_deal(deal, arm, AGENT)
    counted = [b for st, arms in sc.STAGE_BLOCKS.items() if st != "fixture" for bl in arms.values() for b in bl]
    assert not any(a <= hi and lo <= b for a, b in counted + list(s26.STAGE_B_DEALS))
    for st, arms in sc.STAGE_BLOCKS.items():                      # each production block's ends, each of its arms
        for arm, blocks in arms.items():
            for a, b in blocks:
                rss.check_deal(a, arm, AGENT)
                rss.check_deal(b, arm, AGENT)


def test_check_manifest_accepts_and_refuses(tmp_path, mf):
    f, sha, doc = _manifest(tmp_path, ["AO1C"], (989000, 989001))
    models = dict(doc["models"])
    assert sc.check_manifest(doc, [AGENT], ["AO1C"], models) == {AGENT: [989000, 989001]}
    bad = [
        (dict(doc, stage="C1"), "outside stage C1"),
        (dict(doc, stage="C2scan"), "do not play in stage C2scan"),
        (dict(doc, stage="C9"), "is not one of"),
        (dict(doc, cells=[[AGENT, "AO1C"], [AGENT, "AO1C"]]), "are not the manifest's cells"),
        (dict(doc, deals={AGENT: [989000, 989000]}), "a deal twice"),
        (dict(doc, deals={AGENT: [972018]}), "outside stage fixture"),
        (dict(doc, deals={}), "are not --agents"),
        (dict(doc, code={**doc["code"], "rust_shop_panel.py": "0" * 64}), "code sha256"),
        (dict(doc, extra=1), "needs exactly"),
    ]
    for d, why in bad:
        with pytest.raises(SystemExit, match=why):
            sc.check_manifest(d, [AGENT], ["AO1C"], models)
    with pytest.raises(SystemExit, match="model sha256"):
        sc.check_manifest(doc, [AGENT], ["AO1C"], {AGENT: "0" * 64})
    with pytest.raises(SystemExit, match="are not the manifest's cells"):
        sc.check_manifest(doc, [AGENT], ["AO1C", "AO1SC"], models)
    with pytest.raises(SystemExit, match="do not play in stage C1"):         # Stage B arm on a Stage C manifest
        sc.check_manifest(dict(doc, stage="C1", cells=[[AGENT, "AO26"]]), [AGENT], ["AO26"], models)
    # Sol code review r1 finding 2: the counted stages admit their roles only (tests/test_shop26c_admission.py has the
    # C1 lane copies); the parent model scans, and plays no counted AO1C cell
    c1 = dict(doc, stage="C1", deals={AGENT: list(range(971000, 972000))})
    with pytest.raises(SystemExit, match="not a C1 lane copy"):
        sc.check_manifest(c1, [AGENT], ["AO1C"], models)
    probe = dict(doc, stage="probe", cells=[[AGENT, "AO1C"], [AGENT, "AO1SC"]], deals={AGENT: [925500, 926999]})
    with pytest.raises(SystemExit, match="not a C1 lane copy"):
        sc.check_manifest(probe, [AGENT], ["AO1C", "AO1SC"], models)
    scan = dict(doc, stage="probe", cells=[[AGENT, "AO1SC"]], deals={AGENT: [925500, 926999]})
    assert sc.check_manifest(scan, [AGENT], ["AO1SC"], models) == {AGENT: [925500, 926999]}
    c2 = dict(doc, stage="C2", deals={AGENT: [934000, 938999, 939999]})   # prereg 5.4: parent lists + ordinary block
    with pytest.raises(SystemExit, match="receipt"):                         # (tests/test_shop26c_c2.py: the receipts,
        sc.check_manifest(c2, [AGENT], ["AO1C"], models)                     # each stage's blocks and roles)
    with pytest.raises(SystemExit, match="receipt"):
        sc.check_manifest(dict(c2, receipt="0" * 64), [AGENT], ["AO1C"], models)


def _main(monkeypatch, argv):
    import rust_shop_panel as rsp
    monkeypatch.setattr(sys, "argv", ["rust_shop_panel.py", *argv])
    rsp.main()


def test_route_crosses_are_refused(tmp_path, monkeypatch, mf):
    """Stage C arms off the Stage C route, Stage B arms and flags on it, and a wrong manifest hash: each refused
    before any game or file."""
    f, sha, _ = _manifest(tmp_path, ["AO1C"], (989000,))
    lst = tmp_path / "list.txt"
    lst.write_text(f"{AGENT} 989000\n")
    out = tmp_path / "out"
    sc_args = ["--stage-c-manifest", str(f), "--stage-c-manifest-sha256", sha, "--out", str(out)]
    for argv, why in [
        (["--agents", AGENT, "--arms", "AO1C", "--deal-list", str(lst), "--expect", str(f), "--out", str(out)],
         "only on the Stage C route"),                                   # Stage B route
        (["--agents", AGENT, "--arms", "AO1C", "--round27-head", "abc", "--out", str(out)], "only on the Stage C route"),
        (["--agents", AGENT, "--arms", "AO1SC", "--round29-production", "smoke"], "only on the Stage C route"),
        (["--agents", AGENT, "--arms", "AO1C", "--round28-head", "abc"], "only on the Stage C route"),
        (["--agents", AGENT, "--arms", "AO1C", "--round30-production", "smoke"], "only on the Stage C route"),
        (["--agents", AGENT, "--arms", "AO1C", "--seeds", "1", "--seed-offset", "989000"], "only on the Stage C route"),
        (["--agents", AGENT, "--arms", "AO26", *sc_args], "not Stage C arms"),                   # Stage B arm
        (["--agents", AGENT, "--arms", "AO1C", "--deal-list", str(lst), *sc_args], "takes no"),
        (["--agents", AGENT, "--arms", "AO1C", "--round30-production", "smoke", *sc_args], "takes no"),
        (["--agents", AGENT, "--arms", "AO1C", "--stage-c-manifest", str(f), "--stage-c-manifest-sha256", "0" * 64,
          "--out", str(out)], "not the logged sha256"),
        (["--agents", AGENT, "--arms", "AO1SC", *sc_args], "are not the manifest's cells"),
        (["--agents", AGENT, "--arms", "AO1C", *sc_args, "--record"], "recorded from a finished out"),
    ]:
        with pytest.raises(SystemExit, match=why):
            _main(monkeypatch, argv)
    lst.write_text(f"{AGENT} 989000\n")                                   # a fixture deal on the Stage B route
    with pytest.raises(SystemExit, match="outside the Stage B blocks"):
        _main(monkeypatch, ["--agents", AGENT, "--arms", "AO26", "--deal-list", str(lst), "--expect", str(f),
                            "--out", str(out)])
    assert not out.exists()
    for arm in rss.SHOP26C_ARMS:            # Round 31 (round31_dispatch plays ROUND31_ARMS only) and Round 29's block
        with pytest.raises(SystemExit):
            rss.check_deal(980000, arm, AGENT)
        assert arm not in rss.ROUND31_ARMS


def test_c1_record_needs_the_cohort_receipt(tmp_path, monkeypatch, mf):
    """Sol code review r1 finding 2, r2 new finding 2: C1 rows are recorded only from the cohort receipt
    (`shop26_stage_c.py close`), each cell once from the union of its shards (tests/test_shop26c_close.py), never from one
    launch's result; the receipt goes with that route and nowhere else. Admission is stubbed to a C1 manifest (no C1 copy
    exists)."""
    import rust_shop_panel as rsp
    f, sha, doc = _manifest(tmp_path, ["AO1C"], (989000,))
    argv = ["--agents", AGENT, "--arms", "AO1C", "--stage-c-manifest", str(f), "--stage-c-manifest-sha256", sha]
    rec = ["--record", "--record-from", str(tmp_path / "results.json")]
    cohort = ["--stage-c-cohort", str(f), "--stage-c-cohort-sha256", sha]
    monkeypatch.setattr(rsp, "stage_c_admission", lambda args: (dict(doc, stage="C1"), {AGENT: [989000]}))
    for extra in ((), cohort):
        with pytest.raises(SystemExit, match="only from the cohort receipt"):
            _main(monkeypatch, [*argv, *rec, *extra])
    monkeypatch.setattr(rsp, "stage_c_admission", lambda args: (doc, {AGENT: [989000]}))
    with pytest.raises(SystemExit, match="only C1 rows take one"):
        _main(monkeypatch, [*argv, *rec, *cohort])
    with pytest.raises(SystemExit, match="C1 record route only"):
        _main(monkeypatch, [*argv, "--out", str(tmp_path / "out"), *cohort])
    for extra in (["--out", str(tmp_path / "out")], ["--record-from", str(tmp_path / "results.json")], []):
        with pytest.raises(SystemExit, match="--stage-c-cohort-sha256 SHA only"):   # the receipt route: --record only
            _main(monkeypatch, ["--agents", AGENT, "--arms", "AO1C", *cohort, *extra])
    assert not (tmp_path / "out").exists()


def test_stage_c_run_restart_and_record(tmp_path, monkeypatch, mf):
    """Accepted: a fixture run of both Stage C arms; the result binds the manifest; a restart resumes; another
    manifest into the same --out is refused; --record needs ao_check to pass."""
    import reevaluate
    deals = (989000, 989001)
    f, sha, _ = _manifest(tmp_path, ["AO1C", "AO1SC"], deals)
    out = tmp_path / "out"
    argv = ["--agents", AGENT, "--arms", "AO1C", "AO1SC", "--stage-c-manifest", str(f), "--stage-c-manifest-sha256",
            sha, "--workers", "1"]
    _main(monkeypatch, [*argv, "--out", str(out)])
    data = json.loads((out / "results.json").read_text())
    assert data["stage_c"]["manifest_sha256"] == sha and data["stage_c"]["stage"] == "fixture"
    assert data["deal_list_sha256"] == data["stage_c"]["list_sha256"] and data["n"] == 2
    for r in data["results"]:
        assert [x["seed"] for x in r["rows"]] == list(deals) and r["ao_log"]
        assert set(sc.STREAMS[rss.ARMS[r["arm"]]["s26c"]]) <= set(r)
    assert not any(k.startswith("c_") for k in next(r for r in data["results"] if r["arm"] == "AO1SC"))
    import ao_check
    assert ao_check.failures(data) == []
    _main(monkeypatch, [*argv, "--out", str(out)])                        # restart: every game cached
    f2, sha2, _ = _manifest(tmp_path, ["AO1C", "AO1SC"], deals[:1], name="m2.json")
    with pytest.raises(SystemExit, match="differs from the pinned Stage C launch"):
        _main(monkeypatch, ["--agents", AGENT, "--arms", "AO1C", "AO1SC", "--stage-c-manifest", str(f2),
                            "--stage-c-manifest-sha256", sha2, "--workers", "1", "--out", str(out)])
    data_dir = tmp_path / "data"
    monkeypatch.setattr(reevaluate, "data_dir", lambda: data_dir)
    rec = [*argv, "--record", "--record-from", str(out / "results.json"), "--entry", "test"]
    bad = copy.deepcopy(data)                                             # no reorder event: refused, nothing written
    for r in bad["results"]:
        r["ao_log"] = [dict(x, changed=0) for x in r["ao_log"]]
    (tmp_path / "bad.json").write_text(json.dumps(bad))
    with pytest.raises(SystemExit, match="joker reorder rule"):
        _main(monkeypatch, [*argv, "--record", "--record-from", str(tmp_path / "bad.json")])
    # Sol code review r1 finding 3: a cell whose embedded identity (model sha256, flags) or whose thresholds conflict
    # with the launch binding is refused before ao_check and the export, though the envelope binds the manifest
    for name, mutate in [
        ("sha", lambda d: d["results"][0]["identity"].update(model_sha256="0" * 64)),
        ("flags", lambda d: d["results"][1]["identity"]["flags"].update(obs_version="v1")),
        ("model", lambda d: d["results"][0].update(model="runs/elsewhere/final.zip")),
        ("thresholds", lambda d: d["thresholds"].update(reserve=999)),
    ]:
        bad = copy.deepcopy(data)
        mutate(bad)
        assert ao_check.failures(bad) == []                               # the AO evidence alone would pass
        (tmp_path / f"bad_{name}.json").write_text(json.dumps(bad))
        with pytest.raises(SystemExit, match="conflicts with the launch binding"):
            _main(monkeypatch, [*argv, "--record", "--record-from", str(tmp_path / f"bad_{name}.json")])
    import rust_shop_panel as rsp
    with pytest.raises(SystemExit, match="conflicts with the launch binding"):  # the same check runs before a launch
        bad = copy.deepcopy(data)                                             # writes its result
        bad["results"][0]["identity"]["model_sha256"] = "0" * 64
        rsp.stage_c_verify(bad, data["stage_c"], data["thresholds"], "launch")
    rsp.stage_c_verify(json.loads(json.dumps(data)), data["stage_c"], data["thresholds"], "launch")   # round trip
    with pytest.raises(SystemExit, match="does not bind this manifest"):
        _main(monkeypatch, ["--agents", AGENT, "--arms", "AO1C", "AO1SC", "--stage-c-manifest", str(f2),
                            "--stage-c-manifest-sha256", sha2, "--record", "--record-from", str(out / "results.json")])
    assert not data_dir.exists()
    _main(monkeypatch, rec)
    folder = data_dir / "shop26c/fixture/shop_baseline" / f"{AGENT}+shopAO1C"
    assert rf.exists(folder / "c_opp.csv") and rf.exists(folder / "ao_firings.csv")
    assert rf.exists(data_dir / "shop26c/fixture/shop_baseline" / f"{AGENT}+shopAO1SC" / "s26_exits.csv")
    import finalize_panel as fp                                           # close-out: finalize reads the pin
    assert "results.json" in fp.finalize(out)
    _main(monkeypatch, [*argv, "--record", "--record-from", str(out / "results.json.gz"), "--overwrite"])
