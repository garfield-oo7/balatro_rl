"""obs v3 public information (S2, `notes/decisions/v3/build_plan.md` 2.1, 2.3, check N1) on both routes.

- N1 determinization: 20+ states (blind select, ordinary hand play, the four face-down bosses with cards face down, a
  gated boss with none face down, discards under a live gated boss, a disabled boss, Amber Acorn with face-down jokers,
  the conditional jokers, round eval, shops, an Arcana pack), each reached by a prefix of setup ops and steps
  (`shop09_support`, the native env kept in sync through snapshots), decorated with enhancements, editions, seals and
  Stones, then installed on both routes. Each state is compared with three random determinizations of itself: the draw
  pile scrambled, every face-down hand card exchanged with an unseen-pool card (The Mark: a face card), every Stone's
  hidden base changed, face-down jokers permuted, and (when the state is CONCEALED, a face-down card possibly
  discarded) every discard-pile card exchanged with a draw-pile card of another rank and suit. Every observation key, the table and the mask
  must be bit-identical, and the Python route must equal the native route.
- The boss and tag orders: the literal `BOSS_KEYS` / `TAG_KEYS` equal jackdaw's tables (the wheel's data here, the
  crate's in `cargo test`), and every boss and tag lands on its index on both routes.
- H1 on v3: the shop09 fixtures stay identical on v3 on both routes, except the one the real game reveals: after a
  disabled gated boss (Luchador) the discarded face-down card is public (Lua `Blind:disable` clears `wheel_flipped`).
- Lockstep from injected states: from the bosses' face-down states and the conditional jokers, both routes step on
  together (state hash, every key, table, mask, reward and flags equal at each step).
"""
from __future__ import annotations

import copy
import functools
import json

import numpy as np
import pytest

pytest.importorskip("jackdaw._core")
bn = pytest.importorskip("balatro_native")

import shop09_support as S  # noqa: E402  (puts scripts/ on the path)
import public_view as pv  # noqa: E402
import test_shop09_h1 as H1  # noqa: E402
from shop09_support import CASH, DISCARD, OPEN, PLAY, SELECT, SELLJ, SKIP, Fixture, area, rebase, run_prefix  # noqa: E402
from test_shop09_native import _same_obs  # noqa: E402
from test_v3_parity import NatV3, PyV3  # noqa: E402

#: S2's deal block (the V3 evaluation blocks start at 1100000; S0's tests use 1099000-1099031)
DEALS = range(1097000, 1097300)
COND_JOKERS = ["j_mail", "j_castle", "j_ancient", "j_idol", "j_todo_list", "j_obelisk"]
N_DET = 3


@functools.lru_cache(maxsize=None)
def _py_cached() -> S.PyRoute:
    return PyV3()


def _py() -> S.PyRoute:
    """shop09_support's Python route built with the v3 flags (`test_v3_parity.V3_FLAGS`: actions from v3_shapes). The
    action-table size is process-wide on the Python route (`compat_env.set_action_space`) and the v2 fixtures in this
    file set 640, so it is restored to v3's before every use of the cached v3 env."""
    import compat_env
    from test_v3_parity import V3_FLAGS
    compat_env.set_action_space(V3_FLAGS["actions"])
    return _py_cached()


@functools.lru_cache(maxsize=None)
def _nat() -> S.NatRoute:
    n = NatV3()
    n.py = _py()
    return n


# ------------------------------------------------------------------------------------------------ prefix helpers
def _single(e):
    return e[2] is not None and len(e[2]) == 1


def _down(r) -> int:
    return sum(c.face_down for c in r.game.hand)


def _down_between(lo, hi):
    return lambda r, _o: lo <= _down(r) <= hi


def _win_blind(r):
    """Set the round's chips one short of the blind and play: the blind is beaten (round eval)."""
    g = (r.py if isinstance(r, S.NatRoute) else r).game
    g._g.debug_set("chips", float(g.blind.chips) + 1)  # noqa: SLF001
    return r.step_type(PLAY)[0]


def _to_pack(kind: str):
    def call(r):
        py = r.py if isinstance(r, S.NatRoute) else r
        _win_blind(r)
        r.step_type(CASH)
        g = py.game
        g._g.debug_add(kind, None, None, None)  # noqa: SLF001
        g._g.debug_set("money", 50.0)  # noqa: SLF001
        py.inject(json.dumps(py.snap()), table_seed=None)
        last = len(list(py.game.shop_boosters)) - 1
        return r.step_type(OPEN, lambda e: e[1] == last)[0]
    return call


def _discard_face_down(r):
    """Discard one face-down hand card (the first)."""
    i = next(i for i, c in enumerate((r.py if isinstance(r, S.NatRoute) else r).game.hand) if c.face_down)
    return r.step_type(DISCARD, lambda e: e[2] == [i])[0]


def _lose_with_one_card(r):
    """One hand left, then a single-card play that does not beat the blind: the loss terminal."""
    (r.py if isinstance(r, S.NatRoute) else r).game._g.debug_set("hands", 1.0)  # noqa: SLF001
    return r.step_type(PLAY, _single)[0]


def _sell_first_joker(r):
    return r.step_type(SELLJ, lambda e: e[1] == 0)[0]


def _find(prefix, pred, start=0) -> int:
    return S.find_deal(_py(), DEALS[start:], prefix, pred)


# ------------------------------------------------------------------------------------------------ snapshot edits
FACES = (11, 12, 13)


def _playing(d: dict) -> list:
    return [c for a in ("deck", "hand", "discard", "play") for c in area(d, a)]


def decorate(d: dict, *, stones: bool = True, mark: bool = False) -> dict:
    """Public variety in the unseen pool: assorted enhancements, editions and seals on draw-pile cards (and, unless
    `mark`, a few Stones in the pile and one face-up Stone in hand), so an exchange with a face-down card changes its
    hidden enhancement, edition or seal."""
    deck = area(d, "deck")
    looks = [("m_glass", "foil", "Red"), ("m_lucky", None, "Gold"), ("m_steel", "holo", None), ("m_bonus", None, "Blue"),
             ("m_mult", "polychrome", None), ("m_wild", None, "Purple"), ("m_gold", "foil", None)]
    for i, (center, edition, seal) in enumerate(looks):
        if i >= len(deck):
            break
        c = deck[(3 * i + 1) % len(deck)]
        if c["center"] != "c_base":
            continue
        c["center"] = center
        c["edition"] = None if edition is None else {edition: True, "type": edition}
        c["seal"] = seal
    if stones and not mark:
        for i in (0, 5, 9):
            if i < len(deck) and deck[i]["center"] == "c_base":
                deck[i]["center"] = "m_stone"
        up = [c for c in area(d, "hand") if c.get("facing") != "back"]
        if up:
            up[-1]["center"] = "m_stone"
    return d


def _looks(c: dict) -> tuple:
    return (c["center"], json.dumps(c.get("edition"), sort_keys=True), c.get("seal"), c["base"]["id"], c["base"]["suit"])


def determinize(d: dict, seed: int, *, mark: bool = False, concealed: bool = False) -> dict:
    """A state the player cannot tell from `d` (module docstring); `concealed`: a face-down card may sit in the discard
    pile (the state's expected mode is CONCEALED), so discard cards are exchanged with draw-pile cards too."""
    rng = np.random.default_rng(seed)
    d = copy.deepcopy(d)
    deck = area(d, "deck")
    deck[:] = [deck[i] for i in rng.permutation(len(deck))]
    pareidolia = any(j["center"] == "j_pareidolia" for j in area(d, "jokers"))
    down = [c for c in area(d, "hand") if c.get("facing") == "back"]
    for h in down:
        pool = [c for c in deck + down if c is not h]
        if mark and not pareidolia:
            pool = [c for c in pool if c["center"] != "m_stone" and c["base"]["id"] in FACES]
        other = [c for c in pool if _looks(c)[:3] != _looks(h)[:3]] or [c for c in pool if _looks(c) != _looks(h)]
        if other:
            S.swap_cards(h, other[int(rng.integers(len(other)))])
    for c in _playing(d):
        if c["center"] == "m_stone":
            donors = [x for x in _playing(d) if x["base"]["id"] != c["base"]["id"]]
            rebase(c, donors[int(rng.integers(len(donors)))])
    jokers = area(d, "jokers")
    fd = [i for i, j in enumerate(jokers) if j.get("facing") == "back"]
    if len(fd) > 1:
        moved = [jokers[i] for i in fd]
        for i, k in zip(fd, rng.permutation(len(fd))):
            jokers[i] = moved[k]
    if concealed:                       # every discard card changes places with an unlike draw-pile card
        for x in area(d, "discard"):
            y = next((c for c in deck if c["base"]["id"] != x["base"]["id"] and c["base"]["suit"] != x["base"]["suit"]),
                     None)
            if y is not None:
                S.swap_cards(x, y)
    return d


# ------------------------------------------------------------------------------------------------ the N1 states
@functools.lru_cache(maxsize=None)
def states() -> dict[str, tuple[int, list, str, bool]]:
    """name -> (deal, prefix, expected hidden mode, The Mark)."""
    sel, play1 = [("step", SELECT)], [("step", SELECT), ("step", PLAY)]
    st: dict[str, tuple[int, list, str, bool]] = {}
    st["blind_select"] = (DEALS[0], [], pv.OPEN, False)
    st["blind_select_after_skip"] = (DEALS[1], [("step", SKIP)], pv.OPEN, False)
    st["hand_small"] = (DEALS[2], sel, pv.OPEN, False)
    st["hand_after_play"] = (DEALS[3], play1, pv.OPEN, False)
    st["hand_after_discard"] = (DEALS[4], sel + [("step", DISCARD, _single)], pv.OPEN, False)
    wheel = [("boss", "bl_wheel"), ("step", SELECT)]
    st["wheel_down"] = (_find(wheel, _down_between(1, 7)), wheel, pv.POOL, False)
    st["wheel_none_down"] = (_find(wheel, _down_between(0, 0)), wheel, pv.OPEN, False)
    wd = st["wheel_down"][0]
    st["wheel_down_played"] = (wd, wheel + [("step", PLAY, _single)], pv.POOL, False)
    st["wheel_discarded"] = (wd, wheel + [("call", _discard_face_down)], pv.CONCEALED, False)
    st["wheel_round_eval"] = (wd, wheel + [("call", _win_blind)], pv.OPEN, False)
    st["wheel_loss_terminal"] = (wd, wheel + [("call", _lose_with_one_card)], pv.POOL, False)
    st["wheel_steel_joker"] = (wd, [("boss", "bl_wheel"), ("add", "j_steel_joker"), ("step", SELECT)], pv.POOL, False)
    mark = [("boss", "bl_mark"), ("step", SELECT)]
    st["mark_down"] = (_find(mark, _down_between(1, 7), start=20), mark, pv.POOL, True)
    st["mark_pareidolia"] = (DEALS[5], [("boss", "bl_mark"), ("add", "j_pareidolia"), ("step", SELECT)], pv.POOL, True)
    house = [("boss", "bl_house"), ("step", SELECT)]
    st["house_all_down"] = (DEALS[6], house, pv.POOL, False)
    st["house_discarded"] = (DEALS[6], house + [("step", DISCARD, _single)], pv.CONCEALED, False)
    st["house_luchador_disabled"] = (DEALS[7], [("boss", "bl_house"), ("add", "j_luchador"), ("step", SELECT),
                                                ("step", DISCARD, _single), ("call", _sell_first_joker)], pv.OPEN, False)
    fish = [("boss", "bl_fish"), ("step", SELECT), ("step", PLAY, _single)]
    st["fish_down_after_play"] = (_find(fish, _down_between(1, 8), start=40), fish, pv.POOL, False)
    acorn = [("boss", "bl_final_acorn")] + [("add", k) for k in COND_JOKERS[:5]] + [("step", SELECT)]
    st["acorn_face_down_jokers"] = (DEALS[8], acorn, pv.OPEN, False)
    cond = [("add", k) for k in COND_JOKERS] + play1
    st["conditional_jokers_hand"] = (DEALS[9], cond, pv.OPEN, False)
    st["round_eval"] = (DEALS[10], [("add", "j_mail"), ("step", SELECT), ("call", _win_blind)], pv.OPEN, False)
    st["shop"] = (DEALS[11], [("add", "j_idol"), ("add", "j_todo_list"), ("step", SELECT), ("call", _win_blind),
                              ("step", CASH)], pv.OPEN, False)
    st["shop_after_wheel"] = (wd, wheel + [("call", _win_blind), ("step", CASH)], pv.OPEN, False)
    st["arcana_pack"] = (DEALS[12], [("add", "j_castle"), ("step", SELECT), ("call", _to_pack("p_arcana_normal_1"))],
                         pv.OPEN, False)
    st["standard_pack"] = (DEALS[13], [("step", SELECT), ("call", _to_pack("p_standard_normal_1"))], pv.OPEN, False)
    return st


STATES = ["blind_select", "blind_select_after_skip", "hand_small", "hand_after_play", "hand_after_discard",
          "wheel_down", "wheel_none_down", "wheel_down_played", "wheel_discarded", "wheel_round_eval",
          "wheel_loss_terminal", "wheel_steel_joker", "mark_down",
          "mark_pareidolia", "house_all_down", "house_discarded", "house_luchador_disabled", "fish_down_after_play",
          "acorn_face_down_jokers", "conditional_jokers_hand", "round_eval", "shop", "shop_after_wheel", "arcana_pack",
          "standard_pack"]


def _base(name: str) -> tuple[dict, bool]:
    """The state's decorated snapshot (prefix run on the native route with its Python companion)."""
    deal, prefix, _, mark = states()[name]
    run_prefix(_nat(), Fixture(name, deal, prefix))
    d = _py().snap()
    if name == "conditional_jokers_hand":
        d["game"]["last_tarot_planet"] = "c_jupiter"
    return decorate(d, mark=mark), mark


def _member(route, d: dict) -> dict:
    obs = route.inject(json.dumps(d))
    return {"obs": {k: np.asarray(v).copy() for k, v in obs.items()}, "table": route.table(), "mask": route.mask().copy()}


@pytest.mark.parametrize("name", STATES)
def test_n1_determinization(name):
    d, mark = _base(name)
    want_mode = states()[name][2]
    assert pv.hidden_mode(d) == want_mode, f"{name}: mode {pv.hidden_mode(d)}, expected {want_mode}"
    ref_p, ref_n = _member(_py(), d), _member(_nat(), d)
    assert S.diff(ref_p, ref_n) == {}, f"{name}: python and native differ: {S.diff(ref_p, ref_n)}"
    v3, hs = ref_p["obs"]["v3"], ref_p["obs"]["hand_summary"]
    if want_mode == pv.POOL:            # the tallies under test are live, not zeros
        assert hs[28:45].any() and v3[119] > 0 and v3[104:112].any(), f"{name}: pool features are zero"
    if want_mode == pv.CONCEALED:
        assert not hs[28:45].any() and not v3[104:120].any()
    for k in range(N_DET):
        dd = determinize(d, 1000 * k + len(name), mark=mark, concealed=want_mode == pv.CONCEALED)
        assert json.dumps(dd, sort_keys=True) != json.dumps(d, sort_keys=True), f"{name}: determinization {k} no-op"
        for route, ref in ((_py(), ref_p), (_nat(), ref_n)):
            got = _member(route, dd)
            diff = S.diff(ref, got)
            assert diff == {}, f"{name}: determinization {k} changes the observation on {type(route).__name__}: {diff}"


def test_n1_states_cover_the_plan():
    """The N1 list holds 20+ states, the four face-down bosses with cards face down, face-down jokers, shops, packs."""
    st = states()
    assert len(STATES) >= 20 and set(STATES) == set(st)
    pool = {n for n in STATES if st[n][2] == pv.POOL}
    assert {"wheel_down", "mark_down", "house_all_down", "fish_down_after_play"} <= pool


def test_n1_conditional_slices_live():
    """The conditional-joker, Fool and Obelisk slices are non-zero in the states built for them, equal on both routes."""
    d, _ = _base("conditional_jokers_hand")
    o = _member(_py(), d)["obs"]["v3"]
    assert np.array_equal(o, _member(_nat(), d)["obs"]["v3"])
    sl = pv.V3_SLICES
    for k in ("mail", "castle", "ancient", "idol_rank", "idol_suit", "todo", "fool", "obelisk"):
        assert o[sl[k]].any(), k
    assert o[sl["fool"]][0] > 0
    d, _ = _base("acorn_face_down_jokers")
    assert any(j.get("facing") == "back" for j in area(d, "jokers"))
    o = _member(_py(), d)["obs"]["v3"]
    assert all(o[sl[k]].any() for k in ("mail", "castle", "ancient", "idol_rank", "todo", "active_boss"))


def test_round_end_under_a_gated_boss():
    """At round eval after beating The Wheel every card is back in the draw pile (OPEN leaks nothing) and jackdaw has
    already reset the live blind (key ''), so the active-boss slice is zero there; at the loss terminal the face-down
    card is still in hand (POOL). In hand play the active-boss slice names The Wheel."""
    d, _ = _base("wheel_down")
    o = _member(_py(), d)["obs"]["v3"]
    assert np.flatnonzero(o[28:56]).tolist() == [pv.BOSS_KEYS.index("bl_wheel")]
    d, _ = _base("wheel_round_eval")
    assert d["phase"] == "round_eval" and not area(d, "hand") and not area(d, "discard") and d["blind"]["key"] == ""
    assert not _member(_py(), d)["obs"]["v3"][28:56].any()
    d, _ = _base("wheel_loss_terminal")
    assert d["phase"] == "game_over" and any(c.get("facing") == "back" for c in area(d, "hand"))


def test_shop_after_a_boss_shows_the_next_ante():
    """After the boss, cash-out rolls the next ante's tags and boss before the shop: both tag slices and the boss slice
    name exactly the snapshot's, on both routes."""
    d, _ = _base("shop_after_wheel")
    rr = d["round_resets"]
    assert d["phase"] == "shop" and rr["blind_states"]["Boss"] == "Upcoming" and int(rr["ante"]) == 2
    p, n = _edit_inject(d)
    assert np.array_equal(p, n)
    assert np.flatnonzero(p[0:28]).tolist() == [pv.BOSS_KEYS.index(rr["blind_choices"]["Boss"])]
    assert np.flatnonzero(p[56:80]).tolist() == [pv.TAG_KEYS.index(rr["blind_tags"]["Small"])]
    assert np.flatnonzero(p[80:104]).tolist() == [pv.TAG_KEYS.index(rr["blind_tags"]["Big"])]


# ------------------------------------------------------------------------------------------------ orders pinned
def test_key_orders_match_the_wheel_tables():
    from jackdaw.engine.data import load
    blinds = sorted(load("blinds").values(), key=lambda b: b["order"])
    assert tuple(b["key"] for b in blinds if b["key"] not in ("bl_small", "bl_big")) == pv.BOSS_KEYS
    assert tuple(sorted(load("tags"))) == pv.TAG_KEYS
    assert len(pv.BOSS_KEYS) == 28 and len(pv.TAG_KEYS) == 24
    widths = [s.stop - s.start for s in pv.V3_SLICES.values()]
    assert sum(widths) == 184 and list(pv.V3_SLICES.values())[-1].stop == 184


def _edit_inject(d: dict) -> tuple[np.ndarray, np.ndarray]:
    return _member(_py(), d)["obs"]["v3"], _member(_nat(), d)["obs"]["v3"]


def test_every_boss_lands_on_its_index_both_routes():
    run_prefix(_nat(), Fixture("bs", DEALS[0], []))
    bs = _py().snap()
    for i, k in enumerate(pv.BOSS_KEYS):
        d = copy.deepcopy(bs)
        d["round_resets"]["blind_choices"]["Boss"] = k
        p, n = _edit_inject(d)
        assert np.array_equal(p, n) and np.flatnonzero(p[0:28]).tolist() == [i], k
    run_prefix(_nat(), Fixture("hp", DEALS[2], [("step", SELECT)]))
    hp = _py().snap()
    for i, k in enumerate(pv.BOSS_KEYS):
        d = copy.deepcopy(hp)
        d["blind"]["key"], d["blind"]["boss"] = k, True
        p, n = _edit_inject(d)
        assert np.array_equal(p, n) and np.flatnonzero(p[28:56]).tolist() == [i], k


def test_every_tag_lands_on_its_index_both_routes():
    run_prefix(_nat(), Fixture("bs", DEALS[0], []))
    bs = _py().snap()
    for i, t in enumerate(pv.TAG_KEYS):
        d = copy.deepcopy(bs)
        d["round_resets"]["blind_tags"] = {"Small": t, "Big": pv.TAG_KEYS[-1 - i]}
        p, n = _edit_inject(d)
        assert np.array_equal(p, n)
        assert np.flatnonzero(p[56:80]).tolist() == [i] and np.flatnonzero(p[80:104]).tolist() == [23 - i], t


def test_skip_tags_vanish_once_played_or_skipped():
    """At blind select both tags show; after skipping the Small Blind only the Big one; in hand play on the Big Blind
    none (after a boss: `test_shop_after_a_boss_shows_the_next_ante`)."""
    o = run_prefix(_nat(), Fixture("t", DEALS[1], []))
    assert o["v3"][56:80].sum() == 1 and o["v3"][80:104].sum() == 1
    o = run_prefix(_nat(), Fixture("t", DEALS[1], [("step", SKIP)]))
    assert o["v3"][56:80].sum() == 0 and o["v3"][80:104].sum() == 1
    o = run_prefix(_nat(), Fixture("t", DEALS[1], [("step", SKIP), ("step", SELECT)]))
    assert not o["v3"][56:104].any() and o["v3"][0:28].sum() == 1 and not o["v3"][28:56].any()


# ------------------------------------------------------------------------------------------------ H1 fixtures on v3
#: the fixtures whose pair v3 tells apart on purpose: after Luchador disables The House, the real game's remaining view
#: no longer counts the face-down discard (Lua blind.lua:364-373), so the draw pile (tallies, outs, discard draws) and the
#: discard histogram are public
V3_PUBLIC_AFTER_DISABLE = {"L4_house_discard_after_luchador"}


@pytest.mark.parametrize("name", H1.NAMES)
def test_h1_fixtures_on_v3(name):
    fx = H1.fixtures()[name]
    for route in (_py(), _nat()):
        d = S.diff(*S.pair(route, fx))
        if name in V3_PUBLIC_AFTER_DISABLE:
            assert set(d) <= {"global", "hand_summary", "v3", "menu_discard", "menu_discard_ratio"} and d, f"{name}: {d}"
        else:
            assert d == {}, f"{name}: v3 pair differs on {type(route).__name__}: {d}"


# ------------------------------------------------------------------------------------------------ lockstep from injection
LOCKSTEP_STATES = ["wheel_down", "mark_down", "house_all_down", "fish_down_after_play", "acorn_face_down_jokers",
                   "conditional_jokers_hand", "wheel_discarded"]


@pytest.mark.parametrize("name", LOCKSTEP_STATES)
def test_lockstep_from_injected_state(name):
    """The state injected on both routes, then up to 80 steps in lockstep (seeded menu driver on the Python route's
    observation): state hash, every key, table, mask, reward and flags equal at each step."""
    d, _ = _base(name)
    py, nat = _py(), _nat()
    o_p, o_n = py.inject(json.dumps(d)), nat.inject(json.dumps(d))
    rng = np.random.default_rng(len(name))
    modes = set()
    for t in range(80):
        where = f"{name} step {t}"
        _same_obs(o_p, o_n, where)
        assert py.game._g.state_hash() == nat.nat.state_hash(), where  # noqa: SLF001
        tp = py.table()
        assert tp == nat.table(), f"{where}: tables differ"
        m = py.mask()
        assert np.array_equal(m, nat.mask()), f"{where}: masks differ"
        modes.add(pv.hidden_mode(py.snap()))
        a = S.menu_driver(rng, m, tp, o_p) if m.any() else len(tp)
        o_p, r_p, te_p, tr_p, _ = py.env.step(a)
        o_n, r_n, te_n, tr_n, _ = nat.env.step(a)
        assert (repr(float(r_p)), te_p, tr_p) == (repr(float(r_n)), te_n, tr_n), where
        if te_p or tr_p:
            break
    assert modes, name

