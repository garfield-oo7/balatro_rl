"""shop15 OH variants (scripts/owner_habits_rule.py `VARIANTS`, `fits`, `CONTAINS`), their arms and the check script
(scripts/shop15_check.py); notes/decisions/rust_port/shop15_plan.md sections 2, 4 and 6, Sol plan r1 S3/S5/S6.

1. The containment table generated from the engine (a hand-type joker fires on one pinned example hand per hand type,
   default flags, no other joker) equals `CONTAINS`; the triggers equal centers.json `config.type`; fit per key.
2. Variants on the stored Ante 5 shop (test_shop14's `state`; Two Pair is its most-played hand): parts on / off.
3. OH unchanged (config, tracker columns), the new arms' identities and summaries.
4. Check script: Bonferroni z, gate 29 / 30, readout arithmetic.
Game seeds 797xxx and builder seed strings only (never the panel, never the smoke or calibration deals).
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import owner_habits_rule as ohr  # noqa: E402

# One example per hand type (Sol plan r1 S3): rank-distinct Straight / Flush, default flags, no jokers
EXAMPLES = {"High Card": ("H_2", "S_5", "D_9", "C_J", "H_K"), "Pair": ("H_A", "S_A", "D_3", "C_7", "H_9"),
            "Two Pair": ("H_A", "S_A", "D_K", "C_K", "H_9"), "Three of a Kind": ("H_A", "S_A", "D_A", "C_7", "H_9"),
            "Straight": ("H_5", "S_6", "D_7", "C_8", "H_9"), "Flush": ("H_2", "H_5", "H_9", "H_J", "H_K"),
            "Full House": ("H_A", "S_A", "D_A", "C_K", "H_K"), "Four of a Kind": ("H_A", "S_A", "D_A", "C_A", "H_9"),
            "Straight Flush": ("H_5", "H_6", "H_7", "H_8", "H_9"),
            "Five of a Kind": ("H_A", "S_A", "D_A", "C_A", "H_A"),
            "Flush House": ("H_A", "H_A", "H_A", "H_K", "H_K"), "Flush Five": ("H_A",) * 5}


# ------------------------------------------------------------------------------------------------ 1. fit
def engine_containment() -> tuple[dict[str, tuple[str, ...]], list[str]]:
    """({hand type: triggers whose joker fires on its example}, the engine's hand-level names)."""
    pytest.importorskip("jackdaw.core.builder", reason="needs jackdaw 0.2.3")
    from jackdaw.core.builder import GameBuilder
    base = GameBuilder("b_red", 1, "SHOP15CT").select_blind().build()
    out = {}
    for ht, cards in EXAMPLES.items():
        g = base.clone()
        sids = [g.debug_add(c) for c in cards]
        pos = [next(i for i, c in enumerate(g.hand) if c.sort_id == s) for s in sids]
        s0 = g.preview_play(pos)
        assert s0.hand_type == ht and not s0.debuffed, (ht, s0)
        fired = []
        for key, trig in ohr.HAND_TRIGGER.items():
            gj = g.clone()
            gj.debug_add(key)
            if gj.preview_play(pos).mult > s0.mult:
                fired.append(trig)
        out[ht] = tuple(fired)
    return out, sorted(base.hand_levels)


def test_containment_table_is_the_engines():
    table, names = engine_containment()
    assert table == ohr.CONTAINS
    assert sorted(ohr.CONTAINS) == names                                     # every most_played() name has a row
    assert ohr.CONTAINS["High Card"] == ()


def test_triggers_are_centers_config_type():
    from test_shop14 import centers
    c = centers()
    typed = {k: c[k]["config"]["type"] for k in ohr.XMULT
             if isinstance(c[k].get("config"), dict) and c[k]["config"].get("type")}
    assert typed == ohr.HAND_TRIGGER                                          # the other 18 keys carry no type
    for k, t in ohr.HAND_TRIGGER.items():
        assert ohr.trigger_of({"center": k, "ability": {"x_mult": 2}}) == t   # via rust_shop_state.ability_of


def test_missing_trigger_type_raises(monkeypatch):
    import rust_shop_state as rs3
    monkeypatch.setattr(rs3, "ability_of", lambda d: {"x_mult": 2})
    with pytest.raises(ValueError):
        ohr.fits({"center": "j_duo"}, "Pair")


def test_fit_per_key():
    for key in ohr.XMULT:
        for ht, contained in ohr.CONTAINS.items():
            want = ohr.HAND_TRIGGER[key] in contained if key in ohr.HAND_TRIGGER else True
            assert ohr.fits({"center": key, "ability": {}}, ht) is want, (key, ht)
    assert not ohr.fits({"center": "j_trio"}, "Two Pair") and ohr.fits({"center": "j_duo"}, "Two Pair")
    with pytest.raises(KeyError):
        ohr.fits({"center": "j_duo"}, "No Such Hand")


# ------------------------------------------------------------------------------------------------ 2. engine variants
@pytest.fixture(scope="module")
def eng():
    pytest.importorskip("jackdaw.env.action_space", reason="needs jackdaw 0.2.3")
    import test_rs_support as S
    return S


def vfire(S, snap, variant):
    from test_shop07_ao import installed
    import rust_shop_state as rs3
    env, rw = installed(S, snap)
    assert rs3.snapshot_of(rw.cache).raw["hand_levels"].most_played() == "Two Pair"
    rec = ohr.fire(env, rw, 797001, 0, 1, variant=variant)
    assert not rw.scripted and len(rec.log) == rec.steps == len(rec.trace)
    d = rs3.snapshot_of(rw.cache).d
    return rec, [c["center"] for c in d["areas"]["jokers"]]


NO = {}


def test_x_buys_leftmost_and_f_skips_the_unfitting(eng):
    from test_shop14 import state
    snap = state(eng, jokers=[("j_joker", NO)], shop=[("j_trio", 5), ("j_duo", 5)])
    rec, keys = vfire(eng, snap, "X")
    assert [e["kind"] for e in rec.log] == ["buy_xmult"] and keys[-1] == "j_trio" and rec.fit_rejects == 0
    rec, keys = vfire(eng, snap, "F")                                         # Two Pair contains Pair, not Three
    assert [e["kind"] for e in rec.log] == ["buy_xmult"] and keys[-1] == "j_duo" and rec.fit_rejects == 1
    snap = state(eng, jokers=[("j_joker", NO)], shop=[("j_duo", 5), ("c_uranus", 3)])
    rec, keys = vfire(eng, snap, "P")                                         # Planets only
    assert [e["kind"] for e in rec.log] == ["buy_planet", "use_planet"] and rec.xmult_buys == 0
    rec, _ = vfire(eng, snap, True)                                           # OH: both
    assert [e["kind"] for e in rec.log] == ["buy_xmult", "buy_planet", "use_planet"]


def test_sale_only_in_fs_with_guard_j_exclusions(eng):
    from test_shop14 import state
    board = [("j_joker", NO), ("j_blue_joker", NO), ("j_egg", NO), ("j_ice_cream", NO), ("j_banner", NO)]
    snap = state(eng, jokers=board, shop=[("j_duo", 8)], dollars=7)
    for v in ("X", "F"):                                                      # slots full, no sale, nothing counted
        rec, keys = vfire(eng, snap, v)
        assert rec.steps == 0 and sum(rec.skips.values()) == 0 and rec.j_excluded == 0
    rec, keys = vfire(eng, snap, "FS")
    assert [e["kind"] for e in rec.log] == ["sell", "buy_xmult"] and rec.log[0]["key"] == "j_ice_cream"
    assert rec.j_excluded == 1 and "j_duo" in keys and "j_joker" in keys     # j_joker is the only Mult source


# ------------------------------------------------------------------------------------------------ 3. config, arms
def test_oh_config_and_tracker_unchanged():
    assert ohr.config() == ohr.config(True) and "variant" not in ohr.config()
    for v in ("P", "X", "F", "FS"):
        c = ohr.config(v)
        assert {k: x for k, x in c.items() if k != "variant"} == ohr.config()
        assert c["variant"]["name"] == v and {k: c["variant"][k] for k in ("xmult", "sale", "planets", "fit")} == ohr.VARIANTS[v]
        assert c["variant"]["contains"] == {k: list(x) for k, x in ohr.CONTAINS.items()}
    with pytest.raises(ValueError):
        ohr.config("Z")
    assert ohr.Tracker().counts.keys() == set(ohr.Tracker.COLUMNS)
    t = ohr.Tracker("FS")
    t.add(ohr.Firing(fit_rejects=2, j_excluded=1))
    assert t.row_fields()["oh_fit_rejects"] == 2 and t.row_fields()["oh_j_excluded"] == 1


def test_new_arms_identities_and_streams(tmp_path):
    pytest.importorskip("jackdaw.env.action_space", reason="needs jackdaw 0.2.3")
    import rust_scripted_shop as rss
    import rust_shop_panel as rsp
    model = tmp_path / "m.zip"
    model.write_bytes(b"model")
    ao = rsp.identity(str(model), {}, "AO")
    assert rsp.identity(str(model), {}, "OHAO")["oh"] == ohr.config()
    for arm, v in (("PAO", "P"), ("XAO", "X"), ("FAO", "F"), ("FSAO", "FS")):
        assert rss.ARMS[arm] == dict(scripted=False, money=False, oh=v, ao=True)
        i = rsp.identity(str(model), {}, arm)
        assert i["oh"] == ohr.config(v) and {k: x for k, x in i.items() if k != "oh"} == ao
        assert rsp.arm_streams(arm) == (*rsp.RECORDER_STREAMS, *rsp.AF_STREAMS, "ao_log", "oh_log")
    from test_shop14 import _row
    base = {"agent": "x", "events": [], "hand_events": [], "blinds": [], "hands": [], "game_end": []}
    s = rsp.summarize({**base, "arm": "FAO", "rows": [_row(1, 3, oh_fit_rejects=2), _row(2, 4)]})
    assert s["oh_fit_rejects"] == 2 and "oh_j_excluded" in s
    assert "oh_fit_rejects" not in rsp.summarize({**base, "arm": "OHAO", "rows": [_row(1, 3)]})


# ------------------------------------------------------------------------------------------------ 4. check script
def test_bonferroni_z_and_gate():
    import shop15_check as chk
    from statistics import NormalDist
    assert chk.Z_BONF == pytest.approx(NormalDist().inv_cdf(1 - 0.05 / 8)) and round(chk.Z_BONF, 4) == 2.4977
    assert chk.gate({1: 30, 2: 30, 3: 30}) and not chk.gate({1: 30, 2: 29, 3: 40})


def test_readout_arithmetic():
    import shop15_check as chk
    deals = list(range(300))
    rng = np.random.default_rng(0)
    ao = [rng.integers(0, 20, 300).astype(float) for _ in range(3)]
    noise = (np.arange(300) % 2) * 2 - 1.0                                   # +1 / -1: mean 0, sd ~1
    v = {"AO": ao, "PAO": [b + 1 for b in ao], "XAO": [b + noise for b in ao], "FAO": [b - 1 for b in ao],
         "FSAO": [b + 0.13 + noise for b in ao]}
    ch = {a: {1: 30, 2: 30, 3: 30} for a in chk.NEW_ARMS}
    ch["FAO"] = {1: 30, 2: 29, 3: 30}
    R = chk.compute(v, ch, deals)
    P = R["primaries"]
    assert P["P_PAO"]["D"] == pytest.approx(1.0) and P["P_PAO"]["verdict"] == chk.HELPS
    assert P["P_XAO"]["verdict"] == chk.NMR and P["P_FAO"]["verdict"] == chk.INADEQUATE
    sd = float(noise.std(ddof=1))
    assert P["P_XAO"]["h"] == pytest.approx(chk.Z_BONF * sd / np.sqrt(300))
    assert P["P_XAO"]["h95"] == pytest.approx(1.96 * sd / np.sqrt(300))
    assert P["P_FSAO"]["lower95"] > 0 > P["P_FSAO"]["lower"]               # 0.13: above 0 at 95%, not at Bonferroni
    assert P["P_FSAO"]["verdict"] == chk.NMR
    assert R["descriptive"]["FAO_XAO"]["D"] == pytest.approx(-1.0)
