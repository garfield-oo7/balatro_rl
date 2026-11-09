"""The score API route of `rust_score.Scorer` (score_api/plan.md sections 2-4) on a jackdaw wheel that has it
(`jackdaw 0.2.3+scoreapi.<commit>`; skipped on the official wheel).

- Route choice: the API route where it applies; the dict route (Stage 2's `to_dict` + `replace_state`) for the
  independent RNG, a face-down card the view drops, another phase, a refused swap.
- Equivalence (4.4): each setter on a clone gives the board `replace_state` of the matching edited snapshot gives:
  the same `state_hash`, the same BalatroBot view (it carries the highlights, which the snapshot does not), and the
  same result and stepped state for every structural combo. On every 2.3 fixture and on 2.1 golden states.
- Bit-equality of the routes: every Scorer call (score, bounds, low; full=False and full=True) equal field for field
  on the 2.3 fixtures, the chance boards included (Lucky at normal 1-16, Glass, Misprint, 8 Ball, The Wheel, the
  Bell, The Hook, Bull and Bootstraps with Lucky money).
- Negative controls (4.3): the low board without the bound, The Hook left on, the Bell's flag kept, the swap with
  the deck order reversed: each breaks what it should.
Data: the 2.3 fixtures and 2.1 golden states (JRU_S2DATA, JRU_S54DATA), as test_rs_score_parity.py."""
from __future__ import annotations

import copy
import functools

import pytest

import test_rs_score_support as T
from jackdaw.core import Game
from jackdaw.engine.actions import PlayHand

rs = T.rs
pytestmark = [
    pytest.mark.skipif(not rs.api_available(), reason="this jackdaw wheel has no score API (official 0.2.3)"),
    pytest.mark.skipif(not (T.S54 / "fixtures54.jsonl.gz").exists() or not (T.S2 / "fixtures").is_dir(),
                       reason="2.3 fixtures missing"),
]
FIELDS = rs.COMPARED_FIELDS


@functools.lru_cache(maxsize=None)
def fixtures():
    return [r for r in T.fixture_records() if T.snap_of(r)["phase"] == "selecting_hand"]


def rec_of(fid):
    return next(r for r in T.fixture_records() if r["id"] == fid)


@pytest.fixture
def route():
    prev_route, prev_mode = rs.score_route(), rs.rng_mode()
    rs.set_rng_mode("copy")
    yield rs.set_route
    rs.set_route(prev_route)
    rs.set_rng_mode(prev_mode)


def scorer(g, route_name, **kw):
    prev = rs.set_route(route_name)
    try:
        return rs.Scorer(g, **kw)
    finally:
        rs.set_route(prev)


def fields(r):
    return {f: getattr(r, f) for f in FIELDS}


def outcome(board: Game, combo):
    """A play on a clone of `board`: (score fields, stepped state_hash), or the refusal."""
    t = board.clone()
    try:
        t.step(PlayHand(card_indices=tuple(combo)))
    except Exception as e:
        return ("refused", type(e).__name__, str(e))
    s = t.last_score
    return ((s.total, s.chips, s.mult, str(s.hand_type), s.dollars, bool(s.debuffed)), t.state_hash())


def combos_of(board: Game):
    from hand_combos import structural_combos
    from rust_view import adapt
    return [tuple(c) for c in structural_combos([adapt(c) for c in board.hand])]


def same_board(a: Game, b: Game, combos):
    assert a.state_hash() == b.state_hash()
    assert a.bot_view() == b.bot_view()
    for c in combos:
        assert outcome(a, c) == outcome(b, c), c


# ------------------------------------------------------------------------------------------------- route choice
def test_route_choice(route):
    rec = rec_of("bd_lucky_normal8")
    g = Game.from_dict(T.snap_of(rec))
    assert scorer(g, "auto", view="honest").route == "api"
    assert scorer(g, "dict", view="honest").route == "dict"
    rs.set_rng_mode("independent", 780001)
    assert scorer(g, "auto", view="honest").route == "dict"           # NOPEEK boards: a fresh RNG
    rs.set_rng_mode("copy")
    d = T.snap_of(rec)
    d["areas"]["hand"][0]["facing"] = "back"
    fd = Game.from_dict(d)
    assert scorer(fd, "auto", view="honest").route == "dict"          # a face-down card the view drops
    assert scorer(fd, "auto", view="legacy").route == "api"           # the legacy view keeps it
    with pytest.raises(KeyError):                                     # the dict route's own error for an unknown id
        scorer(g, "auto", hand=[999_999], view="discard")


# ------------------------------------------------------------------------------------------------- equivalence (4.4)
def _swap_ids(d):
    """A swap the discard menu could ask for: the hand's first half reversed, then deck cards from both ends."""
    hand = [c["sort_id"] for c in d["areas"]["hand"]]
    deck = [c["sort_id"] for c in d["areas"]["deck"]]
    k = max(1, len(hand) // 2)
    take = deck[:1] + deck[-2:] if len(deck) >= 3 else deck
    return hand[:k][::-1] + take + hand[k:len(hand) - len(take)]


def _dict_swap(d, ids):
    live_hand = d["areas"]["hand"]
    pool = {c["sort_id"]: c for c in live_hand + d["areas"]["deck"]}
    d["areas"]["deck"] = [c for c in d["areas"]["deck"] + live_hand if c["sort_id"] not in set(ids)]
    d["areas"]["hand"] = [pool[i] for i in ids]


def _states():
    for rec in fixtures():
        yield T.rid(rec), T.snap_of(rec)
    for i, rec in enumerate(T.golden_records("honest")):
        if i % 8 == 0:
            yield T.rid(rec), T.snap_of(rec)


def test_setters_equal_replace_state_of_the_edited_snapshot():
    n = {"hand": 0, "hook": 0, "bell": 0, "states": 0}
    for rid, d in _states():
        if d["phase"] != "selecting_hand":
            continue
        live = Game.from_dict(d)
        n["states"] += 1
        ids = _swap_ids(d)
        a = live.clone()
        a.debug_set_hand(ids)
        e = copy.deepcopy(d)
        _dict_swap(e, ids)
        b = live.clone()
        b.replace_state(e)
        same_board(a, b, combos_of(a))
        n["hand"] += 1
        key = (d.get("blind") or {}).get("key")
        if key == "bl_hook":
            a = live.clone()
            a.debug_set_blind_disabled(True)
            e = copy.deepcopy(d)
            e["blind"]["disabled"] = True
            b = live.clone()
            b.replace_state(e)
            same_board(a, b, combos_of(a))
            n["hook"] += 1
        if key == "bl_final_bell":
            forced = [c["sort_id"] for c in d["areas"]["hand"] if c["ability"].get("forced_selection")]
            assert forced, rid
            a = live.clone()
            a.debug_clear_forced_selection()
            e = copy.deepcopy(d)
            for c in e["areas"]["hand"]:
                c["ability"]["forced_selection"] = None
            b = live.clone()
            b.replace_state(e)
            same_board(a, b, combos_of(a))
            pos = [i for i, c in enumerate(d["areas"]["hand"]) if c["sort_id"] not in forced][:1]
            assert outcome(a, pos)[0] != "refused" and outcome(live, pos)[0] == "refused"   # the refusal is gone
            n["bell"] += 1
    assert n["states"] >= 278 and n["hook"] >= 9 and n["bell"] >= 8, n      # 2.3 fixtures + every 8th 2.1 honest state


def test_set_hand_refuses_and_leaves_the_game():
    g = Game.from_dict(T.snap_of(rec_of("bd_lucky_normal8")))
    h = g.state_hash()
    hand = [c.sort_id for c in g.hand]
    for bad in ([hand[0], hand[0]], [hand[0], 999_999]):
        with pytest.raises(Exception):
            g.debug_set_hand(bad)
        assert g.state_hash() == h


def test_roll_bound_is_runtime_only():
    g = Game.from_dict(T.snap_of(rec_of("bd_lucky_normal1")))
    h = g.state_hash()
    b = g.clone()
    b.roll_bound = "low"
    assert b.roll_bound == "low" and b.clone().roll_bound == "low" and g.roll_bound is None
    assert b.state_hash() == h and b.to_dict() == g.to_dict()
    with pytest.raises(ValueError):
        b.roll_bound = "middle"
    combo = (0,)
    lo, hi = g.preview_play(combo, rolls="low"), g.preview_play(combo, rolls="high")
    assert lo.total <= hi.total and g.state_hash() == h


# ------------------------------------------------------------------------------------------------- the routes agree
def test_api_route_equals_dict_route_on_every_23_fixture():
    """Every compared field, every pass the callers use, full=False and full=True."""
    n = 0
    for rec in fixtures():
        d = T.snap_of(rec)
        g = Game.from_dict(d)
        for view in ("legacy", "honest", "discard"):
            a, b = scorer(g, "api", view=view), scorer(g, "dict", view=view)
            assert a.route == "api" or (view != "legacy" and any(c.get("facing") == "back" for c in d["areas"]["hand"]))
            assert [c.sort_id for c in a.hand] == [c.sort_id for c in b.hand]
            assert (a.deterministic, a.tooth, a.live_dollars) == (b.deterministic, b.tooth, b.live_dollars)
            combos = [tuple(c) for c in combos_of(a._base()[0])][:12]  # noqa: SLF001
            for c in combos:
                for full in (False, True):
                    try:
                        want = ("ok", [fields(x) for x in (b.score(c, full), *b.bounds(c, full=full), b.low(c, full))])
                    except Exception as e:
                        want = ("err", type(e).__name__)
                    try:
                        got = ("ok", [fields(x) for x in (a.score(c, full), *a.bounds(c, full=full), a.low(c, full))])
                    except Exception as e:
                        got = ("err", type(e).__name__)
                    assert got == want, (T.rid(rec), view, c, full)
                    n += 1
    assert n > 2000, n


def test_api_route_swap_boards_equal_the_dict_route():
    """The discard menu's swap boards (a hand chosen from the hand and the deck) on every 2.3 fixture."""
    n = 0
    for rec in fixtures():
        d = T.snap_of(rec)
        if any(c.get("facing") == "back" for c in d["areas"]["hand"]):
            continue
        g = Game.from_dict(d)
        ids = _swap_ids(d)
        a, b = scorer(g, "api", hand=ids, view="discard"), scorer(g, "dict", hand=ids, view="discard")
        assert a.route == "api" and b.route == "dict"
        assert [c.sort_id for c in a.hand] == ids == [c.sort_id for c in b.hand]
        for c in combos_of(a._base()[0])[:12]:  # noqa: SLF001
            assert fields(a.low(c, full=True)) == fields(b.low(c, full=True)), (T.rid(rec), c)
            n += 1
    assert n > 500, n


# ------------------------------------------------------------------------------------------------- negative controls (4.3)
CHANCE = ("bd_lucky_normal1", "bd_lucky_normal4", "bd_lucky_normal8", "bd_8ball_free_slots")


def test_control_low_board_without_the_bound_differs():
    differ = 0
    for fid in CHANCE:
        g = Game.from_dict(T.snap_of(rec_of(fid)))
        sc = scorer(g, "api", view="honest")
        assert not sc.deterministic
        combos = combos_of(sc._base()[0])  # noqa: SLF001
        lows = [fields(sc.low(c)) for c in combos]
        sc._api["low"] = sc._api["base"].clone()      # the bound left off  # noqa: SLF001
        differ += sum(fields(sc.low(c)) != w for c, w in zip(combos, lows))
    assert differ > 0


def test_control_hook_left_enabled_drops_totals():
    rec = rec_of("boss_matador_hook")
    d = T.snap_of(rec)
    for c in d["areas"]["hand"]:
        c["center"] = "m_steel"
        c["ability"]["h_x_mult"] = 1.5
    g = Game.from_dict(d)
    sc = scorer(g, "api", view="legacy")
    combos = [tuple(cb["combo"]) for cb in rec["legacy"]["combos"]]
    off = [sc.total(c) for c in combos]
    sc._api["base"].debug_set_blind_disabled(False)  # noqa: SLF001
    assert sum(sc.total(c) < o for c, o in zip(combos, off)) > 0


@pytest.mark.parametrize("fid", ["boss_bell_8", "boss_bell_10", "boss_bell_12"])
def test_control_bell_flag_kept_refuses(fid):
    d = T.snap_of(rec_of(fid))
    g = Game.from_dict(d)
    pos = [i for i, c in enumerate(d["areas"]["hand"]) if not c["ability"].get("forced_selection")][:1]
    sc = scorer(g, "api", view="legacy")
    sc.score(tuple(pos))                                              # cleared: accepted
    with pytest.raises(Exception, match="forced card"):
        g.preview_play(tuple(pos))                                    # kept: refused


def test_control_swap_deck_order_is_the_written_one():
    """The deck order the swap writes is the one the next draw reads: with the deck reversed, a deck-size reader
    (Blue Joker) still agrees, and the cards drawn after the play differ."""
    rec = rec_of("dm_blue")
    d = T.snap_of(rec)
    g = Game.from_dict(d)
    ids = _swap_ids(d)
    a = g.clone()
    a.debug_set_hand(ids)
    e = copy.deepcopy(d)
    _dict_swap(e, ids)
    e["areas"]["deck"] = e["areas"]["deck"][::-1]
    b = g.clone()
    b.replace_state(e)
    combo = (0,)
    ta, tb = a.clone(), b.clone()
    ta.step(PlayHand(card_indices=combo))
    tb.step(PlayHand(card_indices=combo))
    assert ta.last_score.total == tb.last_score.total                 # Blue Joker reads the deck's size only
    assert [c.sort_id for c in ta.hand] != [c.sort_id for c in tb.hand]
