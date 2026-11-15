"""shop19 arm AOV (scripts/voucher_rule.py; notes/decisions/rust_port/shop19/build/voucher_checks.md): the rule on
small tables, the whitelist's partition of the 32 vouchers, the reserved-deal refusal, the arm flags and identity block,
and on the engine (the stored Ante 5 shop of tests/test_shop06_af.py): every whitelisted key is redeemed by the rule
with its effect applied, the accounting identity holds, nothing fires below the threshold or for an excluded key, and
a game where the rule never fires is AO's game step for step."""
from __future__ import annotations

import copy
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import rust_scripted_shop as rss  # noqa: E402
import voucher_rule as vr  # noqa: E402

# jackdaw-env observation.rs VOUCHER_KEYS (the 32 vouchers of jackdaw 0.2.3)
ALL_VOUCHERS = {"v_antimatter", "v_blank", "v_clearance_sale", "v_crystal_ball", "v_directors_cut", "v_glow_up",
                "v_grabber", "v_hieroglyph", "v_hone", "v_illusion", "v_liquidation", "v_magic_trick", "v_money_tree",
                "v_nacho_tong", "v_observatory", "v_omen_globe", "v_overstock_norm", "v_overstock_plus",
                "v_paint_brush", "v_palette", "v_petroglyph", "v_planet_merchant", "v_planet_tycoon",
                "v_recyclomancy", "v_reroll_glut", "v_reroll_surplus", "v_retcon", "v_seed_money", "v_tarot_merchant",
                "v_tarot_tycoon", "v_telescope", "v_wasteful"}


def _fa(t, e=None):
    return SimpleNamespace(action_type=t, entity_target=e, card_target=None)


def _card(key, sid, cost=10):
    return SimpleNamespace(center_key=key, sort_id=sid, cost=cost, ability={"set": "Voucher"})


def _raw(dollars, vouchers):
    return {"dollars": dollars, "round_resets": {"ante": 5}, "shop_vouchers": vouchers}


# --- the rule on small tables -----------------------------------------------------------------------------------------
def test_threshold_edge_and_keys():
    table = [_fa(6), _fa(12, 0)]
    mask = np.ones(2, bool)
    assert vr.choose("shop", _raw(35, [_card("v_grabber", 7)]), mask, table, set()) == (1, "v_grabber", 7, 10)
    assert vr.choose("shop", _raw(34, [_card("v_grabber", 7)]), mask, table, set()) is None      # 24 left
    assert vr.choose("shop", _raw(40, [_card("v_grabber", 7, cost=15)]), mask, table, set()) == (1, "v_grabber", 7, 15)
    assert vr.choose("shop", _raw(99, [_card("v_hieroglyph", 7)]), mask, table, set()) is None   # excluded
    assert vr.choose("shop", _raw(99, [_card("v_blank", 7)]), mask, table, set()) is None
    assert vr.choose("shop", _raw(99, [_card("v_grabber", 7)]), mask, table, {7}) is None         # once per offer
    assert vr.choose("pack_opening", _raw(99, [_card("v_grabber", 7)]), mask, table, set()) is None
    assert vr.choose("shop", _raw(99, [_card("v_grabber", 7)]), np.array([True, False]), table, set()) is None
    assert vr.choose("shop", None, mask, table, set()) is None


def test_two_offers_lowest_index_first():
    table = [_fa(6), _fa(12, 1), _fa(12, 0)]
    raw = _raw(60, [_card("v_hone", 3), _card("v_seed_money", 4)])
    assert vr.choose("shop", raw, np.ones(3, bool), table, set())[:2] == (2, "v_hone")    # the excluded one skipped
    raw = _raw(60, [_card("v_hone", 3), _card("v_telescope", 4)])
    assert vr.choose("shop", raw, np.ones(3, bool), table, set())[:2] == (1, "v_telescope")
    assert vr.choose("shop", raw, np.ones(3, bool), table, {4})[:2] == (2, "v_hone")


def test_tracker_logs_and_checks_the_dollars():
    t = vr.Tracker()
    table = [_fa(6), _fa(12, 0)]
    raw = _raw(47, [_card("v_wasteful", 9)])
    assert t.decide("shop", raw, np.ones(2, bool), table, 1, 5, 2) == 1
    with pytest.raises(AssertionError):
        vr.Tracker().after(_raw(37, []))                                   # no pending redemption
    t2 = copy.deepcopy(t)
    with pytest.raises(AssertionError):
        t2.after(_raw(40, []))                                             # dollars must fall by the cost
    t.after(_raw(37, []))
    f = t.row_fields()
    assert f["aov_redeems"] == 1 and f["aov_keys"] == "v_wasteful" and f["aov_missed"] == 0
    assert f["aov_log"][0] | {} == {"seed": 1, "step": 5, "visit": 2, "ante": 5, "key": "v_wasteful", "sort_id": 9,
                                    "cost": 10, "dollars_before": 47, "dollars_after": 37}
    assert f["aov_seen"][0]["whitelisted"] == 1 and f["aov_seen"][0]["rule_redeemed"] == 1
    assert t.decide("shop", _raw(99, [_card("v_wasteful", 9)]), np.ones(2, bool), table, 1, 6, 2) is None


def test_whitelist_partitions_the_vouchers():
    w, x = set(vr.WHITELIST), set(vr.EXCLUDED)
    assert not w & x and w | x == ALL_VOUCHERS and len(vr.WHITELIST) == len(w)
    for k in ("v_hieroglyph", "v_petroglyph", "v_blank", "v_antimatter", "v_paint_brush", "v_palette", "v_crystal_ball",
              "v_omen_globe", "v_magic_trick", "v_illusion", "v_directors_cut", "v_retcon", "v_seed_money",
              "v_money_tree", "v_clearance_sale", "v_liquidation"):
        assert k in x
    assert vr.CONFIG["whitelist"] == list(vr.WHITELIST) and vr.CONFIG["threshold"] == 25


def test_reserved_deals_refused_without_the_flag(monkeypatch):
    monkeypatch.delenv(vr.PRODUCTION_ENV, raising=False)
    for s in (950000, 950999, 970000, 970999, 971000, 971999):
        with pytest.raises(SystemExit):
            vr.check_deal(s)
        with pytest.raises(SystemExit):
            rss.ShopController("AOV").start(s)
    for s in (949999, 951000, 969999, 972000, 975000, 975029):
        vr.check_deal(s)
    rss.ShopController("AO").start(970000)                                  # other arms: no refusal here
    monkeypatch.setenv(vr.PRODUCTION_ENV, "1")
    vr.check_deal(970000)
    rss.ShopController("AOV").start(970000)


def test_arm_flags_and_identity_block(monkeypatch):
    assert rss.ARMS["AOV"] == dict(scripted=False, money=False, ao=True, aov=True)
    assert all("aov" not in f for a, f in rss.ARMS.items() if a != "AOV")
    assert rss.ShopController("AO").aov is False and rss.ShopController("AOV").aov is True
    import rust_shop_panel as rsp
    monkeypatch.setattr(rsp, "check_trained_version", lambda p: None)
    path = "tests/test_shop19_voucher.py"
    ao, aov = rsp.identity(path, {"actions": 640}, "AO"), rsp.identity(path, {"actions": 640}, "AOV")
    assert "aov" not in ao and {k: v for k, v in aov.items() if k != "aov"} == ao and aov["aov"] == vr.CONFIG


def test_panel_refuses_a_reserved_range(monkeypatch):
    import rust_shop_panel as rsp
    monkeypatch.delenv(vr.PRODUCTION_ENV, raising=False)
    monkeypatch.setattr(sys, "argv", ["x", "--agents", "a", "--arms", "AO", "AOV", "--seed-offset", "969990",
                                      "--seeds", "20"])
    with pytest.raises(SystemExit, match="reserved"):
        rsp.main()


# --- on the engine ----------------------------------------------------------------------------------------------------
EXTRA = {"v_grabber": 1.0, "v_nacho_tong": 1.0, "v_wasteful": 1.0, "v_recyclomancy": 1.0, "v_hone": 2.0,
         "v_glow_up": 4.0, "v_reroll_surplus": 2.0, "v_reroll_glut": 2.0, "v_tarot_merchant": 2.4,
         "v_tarot_tycoon": 8.0, "v_planet_merchant": 2.4, "v_planet_tycoon": 8.0, "v_telescope": 3.0,
         "v_observatory": 1.5, "v_overstock_norm": None, "v_overstock_plus": None, "v_hieroglyph": 1.0}
TIER1 = {"v_nacho_tong": "v_grabber", "v_recyclomancy": "v_wasteful", "v_glow_up": "v_hone",
         "v_reroll_glut": "v_reroll_surplus", "v_tarot_tycoon": "v_tarot_merchant",
         "v_planet_tycoon": "v_planet_merchant", "v_observatory": "v_telescope", "v_overstock_plus": "v_overstock_norm"}


@pytest.fixture(scope="module")
def eng():
    pytest.importorskip("jackdaw.env.action_space", reason="needs jackdaw 0.2.3")
    import test_rs_support as S
    return S


def voucher_snap(key: str, dollars: int = 47) -> dict:
    import test_shop06_af as t6
    snap = t6.base_shop(dollars=dollars)
    v = snap["areas"]["shop_vouchers"][0]
    v["center"] = key
    v["ability"]["extra"] = EXTRA.get(key)
    snap["current_round"]["voucher"] = key
    if key in TIER1:                                       # as in a real game: the tier 1 key is already redeemed
        snap["sets"]["used_vouchers"] = [TIER1[key]]
    return snap


def test_engine_every_whitelisted_key_is_redeemed_with_its_effect(eng):
    import rust_shop_state as rs3
    import test_shop06_af as t6
    from balatro_wrappers import RunWrapper, make_base_env
    assert set(EXTRA) - {"v_hieroglyph"} == set(vr.WHITELIST)
    for key in vr.WHITELIST:
        rw = RunWrapper(make_base_env())
        env = t6.Install(rw, voucher_snap(key), eng)
        env.reset(seed=796971)
        d0 = copy.deepcopy(rs3.snapshot_of(rw.cache).d)
        t = vr.Tracker()
        a = t.decide("shop", rs3.snapshot_of(rw.cache).raw, env.action_masks(), rw.action_table, 796971, 0, 1)
        assert a is not None, key
        env.step(a)
        t.after(rs3.snapshot_of(rw.cache).raw)
        d = rs3.snapshot_of(rw.cache).d
        g0, g = d0["game"], d["game"]
        assert key in d["sets"]["used_vouchers"] and g["dollars"] == 37 and d["phase"] == "shop", key
        assert not d["areas"]["shop_vouchers"], key
        rr0, rr, cr0, cr = d0["round_resets"], d["round_resets"], d0["current_round"], d["current_round"]
        if key in ("v_grabber", "v_nacho_tong"):
            assert rr["hands"] == rr0["hands"] + 1 and cr["hands_left"] == cr0["hands_left"] + 1
        elif key in ("v_wasteful", "v_recyclomancy"):
            assert rr["discards"] == rr0["discards"] + 1 and cr["discards_left"] == cr0["discards_left"] + 1
        elif key in ("v_hone", "v_glow_up"):
            assert g["edition_rate"] == EXTRA[key]
        elif key in ("v_reroll_surplus", "v_reroll_glut"):
            assert rr["reroll_cost"] == rr0["reroll_cost"] - 2 and cr["reroll_cost"] == cr0["reroll_cost"] - 2
        elif key in ("v_tarot_merchant", "v_tarot_tycoon"):
            assert g["tarot_rate"] == pytest.approx(4 * EXTRA[key])
        elif key in ("v_planet_merchant", "v_planet_tycoon"):
            assert g["planet_rate"] == pytest.approx(4 * EXTRA[key])
        elif key in ("v_overstock_norm", "v_overstock_plus"):
            assert g["shop_joker_max"] == g0["shop_joker_max"] + 1
            assert len(d["areas"]["shop_jokers"]) == len(d0["areas"]["shop_jokers"]) + 1
        # telescope / observatory act in packs and scoring (packs.rs:110, joker/mod.rs:277): the voucher set only
        for k in ("interest_cap", "discount_percent", "hand_size", "consumable_slots", "joker_slots", "playing_card_rate"):
            assert g[k] == g0[k], (key, k)
        assert rr["ante"] == rr0["ante"], key


def _common(row):
    return {k: v for k, v in row.items() if not k.startswith("aov_")}


def test_engine_aov_game_redeems_and_keeps_the_accounting(eng):
    import test_shop06_af as t6
    row, ev, first, trace = t6.play(eng, "AOV", voucher_snap("v_grabber"))
    assert row["aov_redeems"] == 1 and row["aov_keys"] == "v_grabber" and row["masked_taken"] == 0
    assert first[0] == ("RedeemVoucher", "v_grabber", "AOV")
    assert row["steps"] == row["engine_steps"] == row["agent_steps"] + row["rule_swaps"] + row["aov_redeems"]
    assert row["aov_log"][0]["dollars_before"] == 47 and row["aov_log"][0]["dollars_after"] == 37
    ao_row, _, ao_first, ao_trace = t6.play(eng, "AO", voucher_snap("v_grabber"))
    assert ao_first[0][2] != "AOV" and "aov_redeems" not in ao_row
    assert trace[0] != ao_trace[0]                       # the redemption is AOV's first step; AO's is the model's


def test_engine_no_firing_is_aos_game(eng):
    """Below the threshold or for an excluded key the rule does not fire in the stored shop, and the game is AO's step
    for step until the rule's first redemption (a later ante's shop may bring an affordable whitelisted voucher; a game
    with none is AO's game in full)."""
    import test_shop06_af as t6
    for snap in (voucher_snap("v_grabber", dollars=34), voucher_snap("v_hieroglyph", dollars=90)):
        row, ev, first, trace = t6.play(eng, "AOV", snap)
        ao_row, ao_ev, _, ao_trace = t6.play(eng, "AO", snap)
        assert all(e[2] != "AOV" for e in first) and row["aov_missed"] == 0
        if row["aov_redeems"] == 0:
            assert _common(row) == ao_row and ev == ao_ev and trace == ao_trace
        else:
            k = row["aov_log"][0]["step"]
            assert all(x["ante"] > int(snap["round_resets"]["ante"]) for x in row["aov_log"])
            assert [x for x in trace if x[0] is not None and x[0] < k] == \
                [x for x in ao_trace if x[0] is not None and x[0] < k]
            j = next(i for i, e in enumerate(ev) if e["rule"] == "AOV")
            assert ev[:j] == ao_ev[:j]
