"""shop16 OH variant O (scripts/owner_habits_rule.py `owner_fits`, `deck_count`), the arm OSAO and the check script
(scripts/shop16_check.py); notes/decisions/rust_port/shop16_plan.md sections 2, 4-6 and 8, Sol plan r1 S3/S5/S6.

1. Owner fit: Flower Pot never; Baron by deck size and Kings (Stone King not a King, pending cards counted); Pair / Two
   Pair games (Duo fits, Trio / Family / Tribe do not).
2. Deck count on a fresh Red Deck game at its first shop: 52 cards, 4 Kings, nothing pending.
3. shop15's variants unchanged (config and Tracker columns pinned by hash from the code before shop16); O's config,
   counters, arm and streams.
4. Variant O on the stored Ante 5 shop (engine): Flower Pot rejected and logged without a step, FS buys it.
5. Check script: z 1.96 and k = 1, gate, primary arithmetic, the FSAO control, the Obelisk line reproducing shop15's
   tracking file on the recorded AO and FSAO folders.
Game seeds 797xxx and builder seed strings only (never the panel, never the smoke or calibration deals).
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import owner_habits_rule as ohr  # noqa: E402


# ------------------------------------------------------------------------------------------------ 1. owner fit
def _card(sid: int, rank_id: int, center: str = "c_base") -> dict:
    return {"sort_id": sid, "center": center, "base": {"id": rank_id}}


def snap(n: int = 52, kings: int = 4, stone_kings: int = 0, pending: int = 0) -> dict:
    """A snapshot dict with `n` playing cards spread over the four areas and `pending` of them in
    sim.pending_deck_bottom; `kings` plain Kings and `stone_kings` Stone Kings among them."""
    ids = [13] * kings + [13] * stone_kings + [2] * (n - kings - stone_kings)
    cards = [_card(i + 1, r, "m_stone" if kings <= i < kings + stone_kings else "c_base") for i, r in enumerate(ids)]
    body, pend = cards[:n - pending], cards[n - pending:]
    q = len(body) // 4
    areas = {"deck": body[:q], "hand": body[q:2 * q], "discard": body[2 * q:3 * q], "play": body[3 * q:],
             "jokers": [], "consumables": [], "shop_jokers": [_card(900, 13)], "pack_cards": [_card(901, 13)]}
    return {"areas": areas, "sim": {"pending_deck_bottom": pend}}


def test_deck_count_areas_pending_and_offers_excluded():
    assert ohr.deck_count(snap()) == (52, 4, 0)
    assert ohr.deck_count(snap(pending=3)) == (52, 4, 3)            # pending counted once; shop / pack Kings excluded
    assert ohr.deck_count(snap(kings=4, stone_kings=1)) == (52, 4, 0)
    d = snap()
    d["areas"]["hand"].append(dict(d["areas"]["deck"][0]))
    with pytest.raises(AssertionError):
        ohr.deck_count(d)                                           # a card counted twice raises


def test_flower_pot_never_fits():
    for ht in ohr.CONTAINS:
        assert not ohr.owner_fits({"center": "j_flower_pot"}, ht, snap())
        assert ohr.fits({"center": "j_flower_pot"}, ht)             # shop15's rule passes it


@pytest.mark.parametrize("deck,want", [(dict(), False), (dict(n=51), True), (dict(kings=5), True),
                                       (dict(kings=4, stone_kings=1), False), (dict(n=53), False),
                                       (dict(n=51, pending=1), True), (dict(n=52, pending=2), False)])
def test_baron_deck_test(deck, want):
    assert ohr.owner_fits({"center": "j_baron"}, "Pair", snap(**deck)) is want
    assert ohr.fits({"center": "j_baron"}, "Pair")


def test_pair_games_duo_fits_trio_family_tribe_not():
    for ht in ("Pair", "Two Pair"):
        assert ohr.owner_fits({"center": "j_duo", "ability": {}}, ht, snap())
        for k in ("j_trio", "j_family", "j_tribe"):
            assert not ohr.owner_fits({"center": k, "ability": {}}, ht, snap())
    for k in ohr.XMULT:                                             # every other listed key: as shop15
        if k not in ("j_flower_pot", "j_baron"):
            for ht in ohr.CONTAINS:
                assert ohr.owner_fits({"center": k, "ability": {}}, ht, snap()) is ohr.fits({"center": k, "ability": {}}, ht)


# ------------------------------------------------------------------------------------------------ 2. fresh game
def test_fresh_red_deck_first_shop_has_52_cards_and_4_kings():
    pytest.importorskip("jackdaw.core.builder", reason="needs jackdaw 0.2.3")
    from jackdaw.core.builder import GameBuilder
    from jackdaw.engine.actions import CashOut, PlayHand
    for seed in ("SHOP16DK", "SHOP16D2", "SHOP16D3"):
        g = GameBuilder("b_red", 1, seed).select_blind().chips(10 ** 6).build()
        g.step(PlayHand(card_indices=(0,)))
        g.step(CashOut())
        d = g.to_dict()
        assert d["phase"] == "shop"
        assert ohr.deck_count(d) == (52, 4, 0)
        assert not ohr.owner_fits({"center": "j_baron"}, "High Card", d)
    g.debug_add("H_K", enhancement="m_stone")                      # a Stone King: counted, not a King
    d = g.to_dict()
    assert ohr.deck_count(d) == (53, 4, 0) and not ohr.owner_fits({"center": "j_baron"}, "High Card", d)
    g.debug_add("S_K")                                              # a fifth plain King
    d = g.to_dict()
    assert ohr.deck_count(d) == (54, 5, 0) and ohr.owner_fits({"center": "j_baron"}, "High Card", d)


# ------------------------------------------------------------------------------------------------ 3. configs
def _h(o) -> str:
    return hashlib.sha256(json.dumps(o, sort_keys=True).encode()).hexdigest()


# computed from owner_habits_rule at 2234207b (before any shop16 code change; same code as c86215db), on the Mac
PINNED_CONFIG = {True: "3deb248c8147c54a5ca0f822cbeacd4a6a6e9de57ae03347ccaa1ac8898891ef",
                 "P": "4c1c124d8653ba41985c71f73fb5e65b6bdd2587c92011ca659a82f94f0e555b",
                 "X": "b64fcc1fbdcd4ac736394417476bc7b805bce94e1283222cc41e54a8f0b70173",
                 "F": "e438ee2628d352fd8cf37e392378bc4f37e5ff172c815f4723c769bb6b5edbe1",
                 "FS": "58839cc28180f2af9691d2f81be0782c503cb696c38321f94b3cefde946a7a9b"}
PINNED_COLUMNS = {True: "4e578bd9b237ef1d5305fa9b99f0aba7692b96fe8e913b81d6e3e074c83662c5",
                  **{v: "49238eb707d0abffe19296cc89e544df99ab88b212e7593f6cef58e8d29a120c" for v in ("P", "X", "F", "FS")}}


def test_shop15_configs_and_tracker_columns_unchanged():
    for v, h in PINNED_CONFIG.items():
        assert _h(ohr.config(v)) == h, v
        assert _h(list(ohr.Tracker.columns_of(v))) == PINNED_COLUMNS[v], v
        t = ohr.Tracker(v)
        t.add(ohr.Firing(owner_rejects=1, pending_nonempty=1, fit_rejects=1))
        assert "oh_owner_rejects" not in t.row_fields() and "oh_pending_nonempty" not in t.row_fields()
    assert ohr.VARIANT_COUNTERS == ("fit_rejects", "j_excluded")


def test_o_config_counters():
    c = ohr.config("O")
    assert {k: x for k, x in c.items() if k != "variant"} == ohr.config()
    vb = c["variant"]
    assert vb["name"] == "O" and (vb["xmult"], vb["sale"], vb["planets"], vb["fit"]) == (True, True, False, "owner")
    assert vb["owner_fit"]["never"] == ["j_flower_pot"] and vb["counters"] == [*ohr.VARIANT_COUNTERS, *ohr.O_COUNTERS]
    assert vb["owner_fit"]["playing_cards"] == ["deck", "hand", "discard", "play", "sim.pending_deck_bottom"]
    assert ohr.Tracker.columns_of("O") == (*ohr.Tracker.COLUMNS, *ohr.VARIANT_COUNTERS, "owner_rejects", "pending_nonempty")
    t = ohr.Tracker("O")
    row = {k: 1 for k in ohr.OWNER_LOG_COLUMNS}
    t.add(ohr.Firing(owner_rejects=2, pending_nonempty=1, owner_log=[row]))
    f = t.row_fields()
    assert f["oh_owner_rejects"] == 2 and f["oh_pending_nonempty"] == 1 and t.owner_log == [row] and t.log == []
    assert "j_flower_pot" in ohr.XMULT and "j_baron" in ohr.XMULT       # held ones stay protected from sale


def test_osao_arm_identity_and_streams(tmp_path):
    pytest.importorskip("jackdaw.env.action_space", reason="needs jackdaw 0.2.3")
    import rust_scripted_shop as rss
    import rust_shop_panel as rsp
    assert rss.ARMS["OSAO"] == dict(scripted=False, money=False, oh="O", ao=True)
    model = tmp_path / "m.zip"
    model.write_bytes(b"model")
    ao = rsp.identity(str(model), {}, "AO")
    i = rsp.identity(str(model), {}, "OSAO")
    assert i["oh"] == ohr.config("O") and {k: x for k, x in i.items() if k != "oh"} == ao
    assert rsp.arm_streams("OSAO") == (*rsp.RECORDER_STREAMS, *rsp.AF_STREAMS, "ao_log", "oh_log", "oh_owner_log")
    for arm in ("PAO", "XAO", "FAO", "FSAO", "OH", "OHAO"):
        assert "oh_owner_log" not in rsp.arm_streams(arm)
    from test_shop14 import _row
    base = {"agent": "x", "events": [], "hand_events": [], "blinds": [], "hands": [], "game_end": []}
    s = rsp.summarize({**base, "arm": "OSAO", "rows": [_row(1, 3, oh_owner_rejects=2), _row(2, 4)]})
    assert s["oh_owner_rejects"] == 2
    assert "oh_owner_rejects" not in rsp.summarize({**base, "arm": "FSAO", "rows": [_row(1, 3)]})


# ------------------------------------------------------------------------------------------------ 4. engine
@pytest.fixture(scope="module")
def eng():
    pytest.importorskip("jackdaw.env.action_space", reason="needs jackdaw 0.2.3")
    import test_rs_support as S
    return S


def vfire(S, snap_, variant):
    from test_shop07_ao import installed
    import rust_shop_state as rs3
    env, rw = installed(S, snap_)
    d0 = rs3.snapshot_of(rw.cache).d
    rec = ohr.fire(env, rw, 797001, 0, 1, variant=variant)
    assert not rw.scripted and len(rec.log) == rec.steps == len(rec.trace)
    d = rs3.snapshot_of(rw.cache).d
    return rec, [c["center"] for c in d["areas"]["jokers"]], d0


NO = {}


def test_o_rejects_flower_pot_without_a_step(eng):
    from test_shop14 import state
    s = state(eng, jokers=[("j_joker", NO)], shop=[("j_flower_pot", 5), ("j_duo", 5)])
    rec, keys, _ = vfire(eng, s, "FS")
    assert keys[-1] == "j_flower_pot" and rec.owner_rejects == 0 and rec.owner_log == []
    rec, keys, _ = vfire(eng, s, "O")
    assert [e["kind"] for e in rec.log] == ["buy_xmult"] and keys[-1] == "j_duo"
    assert rec.owner_rejects == 1 and len(rec.owner_log) == 1
    e = rec.owner_log[0]
    assert e["key"] == "j_flower_pot" and e["owner_fit"] == 0 and e["step"] == 0 and e["seed"] == 797001
    assert e["blinds_done"] == -1 and rec.log[0]["step"] == 0


def test_o_baron_test_logged_with_the_deck_count(eng):
    from test_shop14 import state
    s = state(eng, jokers=[("j_joker", NO)], shop=[("j_baron", 5)])
    rec, keys, d0 = vfire(eng, s, "O")
    n, kings, pend = ohr.deck_count(d0)
    assert len(rec.owner_log) == 1 and rec.owner_log[0]["key"] == "j_baron"
    e = rec.owner_log[0]
    assert (e["deck_cards"], e["kings"], e["pending"]) == (n, kings, pend)
    assert e["owner_fit"] == int(ohr.baron_fits(n, kings)) and rec.owner_rejects == 1 - e["owner_fit"]
    assert (keys[-1] == "j_baron") is bool(e["owner_fit"])


# ------------------------------------------------------------------------------------------------ 5. check script
def test_z_k_and_gate():
    import shop16_check as chk
    assert chk.Z95 == 1.96 and chk.K_PRIMARIES == 1 and chk.NEW_ARMS == ("OSAO",)
    assert chk.gate({1: 30, 2: 30, 3: 30}) and not chk.gate({1: 30, 2: 29, 3: 40})


def test_primary_arithmetic():
    import shop16_check as chk
    deals = list(range(300))
    rng = np.random.default_rng(0)
    ao = [rng.integers(0, 20, 300).astype(float) for _ in range(3)]
    noise = (np.arange(300) % 2) * 2 - 1.0
    v = {"AO": ao, "OSAO": [b + 0.13 + noise for b in ao], "FSAO": [b + noise for b in ao], "OHAO": ao}
    R = chk.compute(v, {"OSAO": {1: 30, 2: 30, 3: 30}}, deals)
    P = R["primaries"]["P_OSAO"]
    sd = float(noise.std(ddof=1))
    assert P["h"] == pytest.approx(1.96 * sd / np.sqrt(300)) and P["lower"] > 0 and P["verdict"] == chk.HELPS
    assert R["descriptive"]["OSAO_FSAO"]["D"] == pytest.approx(0.13)
    R = chk.compute(v, {"OSAO": {1: 30, 2: 29, 3: 30}}, deals)
    assert R["primaries"]["P_OSAO"]["verdict"] == chk.INADEQUATE
    assert "k = 1" in R["caveat"] and "fresh deals" in R["caveat"]


def _job(rows, blinds, oh_log, owner_log=()):
    return {"rows": rows, "blinds": blinds, "oh_log": oh_log, "oh_owner_log": list(owner_log)}


def test_fsao_control():
    import shop16_check as chk
    fr = [{"seed": 1, "blinds": 5, "oh_fit_rejects": 0}, {"seed": 2, "blinds": 7, "oh_fit_rejects": 0}]
    orows = [{**r, "oh_owner_rejects": 0, "oh_pending_nonempty": 0} for r in fr]
    bl = [{"seed": s, "blind_no": i, "x": i} for s in (1, 2) for i in (1, 2, 3)]
    log = [{"seed": 2, "step": 40, "kind": "buy_xmult", "key": "j_flower_pot"}]
    fs = _job(fr, bl, log)
    assert chk.fsao_failures("o", _job(orows, bl, log), fs, [1, 2])[0] == []
    bad, _ = chk.fsao_failures("o", _job(orows, bl, []), fs, [1, 2])
    assert len(bad) == 1 and "oh_log" in bad[0]                                    # no rejection: logs must equal
    rej = {"seed": 2, "step": 40, "key": "j_flower_pot", "owner_fit": 0, "blinds_done": 2}
    orows[1]["oh_owner_rejects"] = 1
    bl2 = bl[:5] + [{"seed": 2, "blind_no": 3, "x": 99}]                         # differs after 2 completed blinds
    bad, cnt = chk.fsao_failures("o", _job(orows, bl2, [{**log[0], "key": "j_duo"}], [rej]), fs, [1, 2])
    assert bad == [] and cnt == {"games_no_rejection_equal_checked": 1, "games_prefix_checked": 1}
    rej2 = {**rej, "blinds_done": 3}
    bad, _ = chk.fsao_failures("o", _job(orows, bl2, [], [rej2]), fs, [1, 2])
    assert len(bad) == 1 and "blind row" in bad[0]
    orows[0]["oh_extra"] = 1
    assert any("game row" in b for b in chk.fsao_failures("o", _job(orows, bl, log), fs, [1, 2])[0])


def test_obelisk_line_reproduces_shop15_file(tmp_path):
    import shop16_check as chk
    out = tmp_path / "o.txt"
    rc = chk.main(["obelisk", "--arms", "AO", "FSAO", "--compare", str(chk.OBELISK_FILE), "--out", str(out)])
    assert rc == 0 and out.read_text().rstrip().endswith("Obelisk reproduction: PASS")
