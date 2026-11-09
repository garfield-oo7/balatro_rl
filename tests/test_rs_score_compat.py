"""Stage 2 step 4 on jackdaw 0.2.3 (py-rust023): the scoring compatibility layer (plan:315-326), one transferred-state
test per item. `preview_play` is a real play (it lowers hands_left, charges The Tooth, runs The Hook, refuses a
selection without Cerulean Bell's card); 42404f6's score_hand ran none of that, so each caller's view edits the board.
States: the 2.3 fixtures (fixtures_py.py; export54_py.py), 42404f6 answers in the same records. Each edit has a
control that removes it and must break parity."""
from __future__ import annotations

import copy

import pytest

import test_rs_score_support as T
from jackdaw.core import Game
from jackdaw.engine.actions import PlayHand

rs = T.rs
pytestmark = pytest.mark.skipif(not (T.S54 / "fixtures54.jsonl.gz").exists() or not (T.S2 / "fixtures").is_dir(),
                                reason="2.3 fixtures missing (notes_12.md, notes_54.md)")
CORE = ("total", "chips", "mult", "hand_type", "dollars", "debuffed")


@pytest.fixture
def dict_route():
    """Pin Stage 2's dict route (to_dict + replace_state): the controls below edit its board snapshot or its luck edits.
    The score API route has its own controls (test_rs_score_api.py)."""
    prev = rs.set_route("dict")
    yield
    rs.set_route(prev)


def rec_of(fid):
    return next(r for r in T.fixture_records() if r["id"] == fid)


def mismatches(rec, view, edit=None, fields=CORE):
    """(combos, combos with a differing field) for `view` ("legacy": score; "honest": low and high) on `rec`."""
    rs.set_rng_mode("copy")
    d = T.snap_of(rec)
    sc = rs.Scorer(Game.from_dict(d), view=view)
    if edit is not None:
        edit(sc)
    n = bad = 0
    full = not set(fields) <= set(CORE)
    if sc.view.name.startswith("legacy"):
        for cb in rec["legacy"]["combos"]:
            n += 1
            bad += bool(T.diff_fields(cb["score"], sc.score(cb["combo"], full), sc._d, fields))  # noqa: SLF001
    else:
        for cb in rec["honest"]["combos"]:
            lo, hi = sc.bounds(cb["view_combo"], full=full)
            n += 1
            bad += bool(T.diff_fields(cb["low"], lo, sc._d, fields) or T.diff_fields(cb["high"], hi, sc._d, fields))  # noqa: SLF001
    return n, bad


# ------------------------------------------------------------------------------------------------- hands_left
@pytest.mark.parametrize("fid", ["dm_acrobat_dusk_last_hand", "bd_lucky_dusk"])
def test_hands_left_edit(fid):
    """Legacy: hands_left + 1 before the preview (the view read it before the play's decrement); honest: no edit
    (the view lowered it). Control: the legacy view without the + 1 breaks Acrobat / Dusk on the last hand."""
    rec = rec_of(fid)
    for view in ("legacy", "honest"):
        n, bad = mismatches(rec, view)
        assert n > 0 and bad == 0, (fid, view)
    _, bad = mismatches(rec, rs.View("legacy_no_plus_one", 0, True, False))
    assert bad > 0


# ------------------------------------------------------------------------------------------------- The Tooth
TOOTH = ["boss_matador_tooth", "dm_bootstraps_tooth", "bd_bull_bootstraps_tooth_matador"]


@pytest.mark.parametrize("fid", TOOTH)
@pytest.mark.parametrize("view", ["legacy", "discard"])
def test_tooth_precharge_debug_set_route_equals_a_per_combo_board(fid, view):
    """The legacy (and discard-menu) pre-charge, money + len(combo) before the preview, by `debug_set(money=...)` on
    the trial clone, is bit-equal (every field, full) to a per-combo board whose snapshot carries the money."""
    rs.set_rng_mode("copy")
    rec = rec_of(fid)
    g = Game.from_dict(T.snap_of(rec))
    sc = rs.Scorer(g, view=view)
    assert sc.tooth
    for combo in [cb["view_combo"] for cb in rec["honest"]["combos"]] if view == "discard" else \
            [cb["combo"] for cb in rec["legacy"]["combos"]]:
        a = sc.score(combo, full=True)
        d = copy.deepcopy(sc._d)  # noqa: SLF001
        d["game"]["dollars"] += len(combo)
        per = rs.Scorer.__new__(rs.Scorer)
        per.__dict__.update(sc.__dict__)
        per.view = rs.View("no_precharge", sc.view.hands_left_extra, False, sc.view.drop_face_down)
        per._d, per._boards = d, {}  # noqa: SLF001
        b = per.score(combo, full=True)
        assert a.fields() == b.fields(), (fid, view, combo)


@pytest.mark.parametrize("fid", TOOTH)
def test_tooth_honest_charged_legacy_precharged(fid):
    """Honest: the engine's own charge is 42404f6's patch (money - len(combo)); legacy: the pre-charge cancels it.
    Parity except the dollar_buffer class on the Bull board; controls: honest with a pre-charge, legacy without one,
    differ on the Bootstraps boards."""
    rec = rec_of(fid)
    buffer_board = fid == "bd_bull_bootstraps_tooth_matador"
    for view in ("legacy", "honest"):
        n, bad = mismatches(rec, view)
        assert n > 0 and (bad == 0 or buffer_board), (fid, view, bad)
    if fid == "dm_bootstraps_tooth":
        assert mismatches(rec, rs.View("honest_precharged", 0, True, True))[1] > 0
        assert mismatches(rec, rs.View("legacy_uncharged", 1, False, False))[1] > 0


def test_tooth_state_patch_accepted_only_as_the_honest_charge():
    rec = rec_of("dm_bootstraps_tooth")
    g = Game.from_dict(T.snap_of(rec))
    sc = rs.Scorer(g, view="honest")
    cb = rec["honest"]["combos"][0]
    assert cb["tooth_patch"] is not None
    sc.bounds(cb["view_combo"], cb["tooth_patch"])
    with pytest.raises(rs.BoundsRouteError):
        sc.bounds(cb["view_combo"], {"dollars": 999, "money": 999})
    with pytest.raises(rs.BoundsRouteError):
        rs.Scorer(g, view="legacy").bounds(cb["view_combo"], cb["tooth_patch"])


# ------------------------------------------------------------------------------------------------- The Hook
def test_hook_disabled_and_its_control(dict_route):
    """The Hook disabled on the board (42404f6's score_hand never discarded): parity, Matador unpaid as in 42404f6.
    Control: this fixture holds no held-card reader, so the control makes every hand card a Steel card (a held x1.5):
    with The Hook re-enabled, Rust's preview discards two held cards first and the totals drop."""
    rec = rec_of("boss_matador_hook")
    for view in ("legacy", "honest"):
        n, bad = mismatches(rec, view)
        assert n > 0 and bad == 0
    d = T.snap_of(rec)
    for c in d["areas"]["hand"]:
        c["center"] = "m_steel"
        c["ability"]["h_x_mult"] = 1.5
    g = Game.from_dict(d)
    on, off = rs.Scorer(g, view="legacy"), rs.Scorer(g, view="legacy")
    assert off._d["blind"]["disabled"]  # noqa: SLF001
    on._d["blind"]["disabled"] = False  # noqa: SLF001
    combos = [cb["combo"] for cb in rec["legacy"]["combos"]]
    assert sum(on.total(c) < off.total(c) for c in combos) > 0


# ------------------------------------------------------------------------------------------------- Cerulean Bell
@pytest.mark.parametrize("fid", ["boss_bell_8", "boss_bell_10", "boss_bell_12"])
def test_bell_forced_selection_cleared_and_refused_without(fid, dict_route):
    """Cerulean Bell's `forced_selection` cleared on the board: every structural combo scores as 42404f6 (8, 10 and
    12 cards). Control: with the flag kept, Rust refuses a combo without the forced card."""
    rec = rec_of(fid)
    for view in ("legacy", "honest"):
        n, bad = mismatches(rec, view)
        assert n > 0 and bad == 0, (fid, view)
    d = T.snap_of(rec)
    forced = [i for i, c in enumerate(d["areas"]["hand"]) if c["ability"].get("forced_selection")]
    assert forced

    def keep(sc):
        for i in forced:
            sc._d["areas"]["hand"][i]["ability"]["forced_selection"] = True  # noqa: SLF001
        sc._boards.clear()  # noqa: SLF001
    with pytest.raises(Exception, match="forced card"):
        mismatches(rec, "legacy", keep)


# ------------------------------------------------------------------------------------------------- Psychic, Eye, Mouth
@pytest.mark.parametrize("fid", ["boss_matador_psychic", "boss_matador_eye", "boss_matador_mouth"])
def test_psychic_eye_mouth_unedited(fid):
    """No edit: the board's blind is the live one, and the debuffed 0s agree with 42404f6 (score_hand applied the
    same hand debuff), Matador's pay included."""
    rec = rec_of(fid)
    d = T.snap_of(rec)
    for view in ("legacy", "honest"):
        sc = rs.Scorer(Game.from_dict(d), view=view)
        assert sc._d["blind"] == d["blind"]  # noqa: SLF001
        n, bad = mismatches(rec, view)
        assert n > 0 and bad == 0, (fid, view)


def test_matador_on_each_boss():
    """Matador x Tooth, Hook, Psychic, Eye, Mouth (plan:321-323): dollars and total equal 42404f6 on every combo, and
    Matador's $8 shows where 42404f6 paid it. (The Ox x Matador is the ox_matador rule-fix candidate, parity tests.)"""
    paid = 0
    for b in ("tooth", "hook", "psychic", "eye", "mouth"):
        rec = rec_of(f"boss_matador_{b}")
        for view in ("legacy", "honest"):
            n, bad = mismatches(rec, view, fields=CORE + ("scoring_cards",))
            assert bad == 0, (b, view)
        paid += sum(cb["score"]["dollars_earned"] >= 8 for cb in rec["legacy"]["combos"])
    assert paid > 0


# ------------------------------------------------------------------------------------------------- times_played
@pytest.mark.parametrize("fid", ["e54_times_played", "bd_random_jokers", "jk_editions_negative_full", "dm_hiker_deck"])
def test_times_played_has_no_scoring_reader(fid):
    """Parity on a state with played counts; and setting every card's `base.times_played` to 50 on the board changes
    no field of any combo (preview_play increments it; nothing on the scoring path reads it)."""
    rec = rec_of(fid)
    assert mismatches(rec, "legacy")[1] == 0 or fid != "e54_times_played"
    d = T.snap_of(rec)
    g = Game.from_dict(d)
    m = copy.deepcopy(d)
    for a in ("hand", "deck", "discard"):
        for c in m["areas"][a]:
            c["base"]["times_played"] = 50
    a, b = rs.Scorer(g, view="honest"), rs.Scorer(Game.from_dict(m), view="honest")
    for cb in rec["honest"]["combos"]:
        assert [x.fields() for x in a.bounds(cb["view_combo"], full=True)] == \
               [x.fields() for x in b.bounds(cb["view_combo"], full=True)]


# ------------------------------------------------------------------------------------------------- post-scoring effects
def test_post_scoring_effects_stay_on_the_clone():
    """Glass breaking, 8 Ball's Tarot, DNA's copy, Sixth Sense, Ice Cream melting, Mr. Bones: scored with every field
    (the stepped clone) under the guard, the live game's state hash and each board's are unchanged."""
    rs.set_rng_mode("copy")
    prev = rs.set_guard(True)
    try:
        for fid in ("g54_glass_normal4", "e54_8ball_normal4_free", "e54_dna_first_hand", "e54_sixth_sense",
                    "e54_ice_cream_melts", "e54_mr_bones_last_hand", "e54_gros_michel_clear"):
            rec = rec_of(fid)
            g = Game.from_dict(T.snap_of(rec))
            h = g.state_hash()
            for view in ("legacy", "honest"):
                sc = rs.Scorer(g, view=view)
                for cb in rec["honest"]["combos"]:
                    sc.bounds(cb["view_combo"], full=True)
                    sc.score(cb["view_combo"], full=True)
                hashes = {k: b.state_hash() for k, (b, _) in sc._boards.items()}  # noqa: SLF001
                for cb in rec["honest"]["combos"]:
                    sc.bounds(cb["view_combo"], full=True)
                assert hashes == {k: b.state_hash() for k, (b, _) in sc._boards.items()}  # noqa: SLF001
            assert g.state_hash() == h, fid
    finally:
        rs.set_guard(prev)


# ------------------------------------------------------------------------------------------------- face-down cards
@pytest.mark.parametrize("fid", ["fd_middle", "fd_all", "fd_hidden_held_effect", "fd_wheel", "fd_house", "fd_mark",
                                 "fd_fish_after_play", "fd_forced_hidden"])
def test_honest_view_drops_face_down_cards_from_the_board(fid):
    """Honest view: face-down hand cards leave the board (not moved to the deck, so the tallies skip them, as
    honest_view.player_view did); the board hand is the visible cards in order; combos index it."""
    rec = rec_of(fid)
    d = T.snap_of(rec)
    sc = rs.Scorer(Game.from_dict(d), view="honest")
    vis = [c["sort_id"] for c in d["areas"]["hand"] if c["facing"] != "back"]
    assert [c.sort_id for c in sc.hand] == vis == [d["areas"]["hand"][i]["sort_id"] for i in rec["honest"]["visible"]]
    assert len(sc._d["areas"]["deck"]) == len(d["areas"]["deck"])  # noqa: SLF001
    if rec["honest"]["combos"]:
        n, bad = mismatches(rec, "honest", fields=rs.COMPARED_FIELDS[:7])
        assert bad == 0
