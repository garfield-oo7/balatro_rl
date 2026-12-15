"""v3.1 `hand_cap=32` on both routes (Track N; `notes/decisions/v3/v31/build_plan.md` section 2 as amended 15 Dec: the
cap moved from 12 to 16 because a fresh Turtle Bean gives 13 cards, then to 32 by the owner's decision; checks H1-H5).

`hand_cap=32` (obs v3 only) keeps 32 `hand_card` rows and adds `hand_refs` (436, 6): row i is `[kind, c1..c5]` for
action i (kind 1 PlayHand, 2 Discard; c one-based hand positions, ascending; a card past row 32 is the sentinel 33,
counted in `hand/ref_overflow`). `hand_cap=8` is v3.0 byte for byte (`notes/decisions/v3/v31/golden_v123.py`).

- Shapes and plumbing: the native twin agrees with `v3_shapes`; spaces on both routes and the vector env; bad values
  (12 and the old 16 included) refused on every constructor.
- H1: for hands of at most 8 cards, `hand_refs` is `slot_head.layout_tables` (kind and cards) on live states: natural
  lockstep games and the N1 states, both routes.
- H2: route parity with `hand_cap=32`: natural lockstep games (`test_v3_parity.lockstep`, every key, info and carried
  state; one deal buys Turtle Bean and holds 13 cards) and injected hands of 9-28 cards (Juggler, Troubadour, Paint
  Brush, Turtle Bean, The Serpent), each `hand_refs` row checked against its table entry's kind and exact cards, again
  under a second table seed, then stepped on in lockstep. At the cap (32 by snapshot) no sentinel; above it (33
  drawn, 34 by snapshot) the sentinel 33 and the counter, equal on both routes.
- H3: for the same state, every `hand_cap=32` key but `hand_card`, `hand_refs` and `entity_counts[0]` equals
  `hand_cap=8`'s; `hand_card[:8]` and `entity_counts` agree whenever the hand has at most 8 cards.
- H4: the N1 determinization with `hand_cap=32` routes, plus hands of 12-28 cards with face-down and Stone cards past
  position 8, the table seed fixed.
- H5: over many native deals every play/discard entry has its `hand_refs` row and `hand/ref_overflow` is 0.

Deals: 1096000-1096999 (this file's block).
"""
from __future__ import annotations

import functools
import json

import numpy as np
import pytest

pytest.importorskip("jackdaw._core")
bn = pytest.importorskip("balatro_native")

import shop09_support as S  # noqa: E402  (puts scripts/ on the path)
import public_view as pv  # noqa: E402
import test_v3_public as P  # noqa: E402
import v3_shapes as V  # noqa: E402
from balatro_native import _native  # noqa: E402
from shop09_support import DISCARD, Fixture, run_prefix  # noqa: E402
from slot_head import layout_tables  # noqa: E402
from test_v3_actions import PLAY, Pair, add, hand_to, to_hand  # noqa: E402
from test_shop09_native import _same_obs, _strict  # noqa: E402
from test_v3_parity import V3_FLAGS, NatV3, PyV3, lockstep  # noqa: E402
from test_v3_slot_gate import SERPENT  # noqa: E402

V31_FLAGS = dict(V3_FLAGS, hand_cap=32)
SENTINEL = V.HAND_REF_SENTINEL
DEALS = range(1096000, 1096032)
ROWS, (N_REFS, REF_W) = V.HAND_ROWS_V31, V.HAND_REFS_V3
G_HANDS, G_DISCARDS = 13, 14


# ------------------------------------------------------------------------------------------------ helpers
def expected_refs(table: list, phase: str) -> tuple[np.ndarray, int]:
    """`hand_refs` from the table by the contract, and the rows with a card past row 32 (the sentinel)."""
    refs = np.zeros((N_REFS, REF_W), dtype=np.float32)
    over = 0
    if phase != "selecting_hand":
        return refs, over
    for i, e in enumerate(table):
        if e[0] > 1:
            continue
        assert i < N_REFS, (i, e)
        cards = sorted(e[2] or [])
        over += any(k >= ROWS for k in cards)
        refs[i, 0] = e[0] + 1
        refs[i, 1:1 + len(cards)] = [k + 1 if k < ROWS else SENTINEL for k in cards]
    return refs, over


def check_obs(obs: dict, table: list, phase: str, hand_len: int) -> int:
    """`hand_refs` as the contract builds it, the hand rows filled up to min(hand, 32) and zero after, the count
    capped. Returns the rows that overflowed."""
    refs, over = expected_refs(table, phase)
    assert np.array_equal(obs["hand_refs"], refs), np.flatnonzero((obs["hand_refs"] != refs).any(axis=1))[:10]
    n = min(hand_len, ROWS)
    assert obs["entity_counts"][0] == n
    assert all(np.abs(obs["hand_card"][r]).sum() > 0 for r in range(n)) and not obs["hand_card"][n:].any()
    return over


def layout_refs(obs: dict) -> np.ndarray:
    """`slot_head.layout_tables` for this hand (count, hands left, discards left) as `hand_refs` rows."""
    g = obs["global"]
    h = int(round(float(obs["entity_counts"][0])))
    lay = h * 4 + int(g[G_HANDS] > 0) * 2 + int(g[G_DISCARDS] > 0)
    sel, kind = (t[lay].numpy() for t in layout_tables())
    out = np.zeros((N_REFS, REF_W), dtype=np.float32)
    out[:, 0] = kind
    for i in np.flatnonzero(kind):
        cards = np.flatnonzero(sel[i]) + 1
        out[i, 1:1 + len(cards)] = cards
    return out


def h1_check(obs: dict, phase: str) -> bool:
    """H1 on one state: in hand play with 1-8 cards, `hand_refs` equals the layout table. Returns whether it applied."""
    h = int(round(float(obs["entity_counts"][0])))
    if phase != "selecting_hand" or not 0 < h <= 8:
        return False
    assert np.array_equal(obs["hand_refs"], layout_refs(obs)), h
    return True


@functools.lru_cache(maxsize=None)
def _py31() -> S.PyRoute:
    import compat_env
    compat_env.set_action_space(V.ACTIONS_V3)
    return PyV3(V31_FLAGS)


@functools.lru_cache(maxsize=None)
def _nat31() -> S.NatRoute:
    n = NatV3(V31_FLAGS)
    n.py = _py31()
    return n


def routes31() -> tuple[S.PyRoute, S.NatRoute]:
    import compat_env
    compat_env.set_action_space(V.ACTIONS_V3)      # process-wide on the Python route (test_v3_public._py)
    return _py31(), _nat31()


def pair31(deal: int) -> Pair:
    return Pair(deal, flags=V31_FLAGS)


def at_state(name: str) -> tuple[S.PyRoute, S.NatRoute]:
    """The `hand_cap=32` routes run to N1 state `name`'s phase (its prefix; `replace_state` needs the same phase)."""
    py, nat = routes31()
    deal, prefix, _, _ = P.states()[name]
    run_prefix(nat, Fixture(name, deal, prefix))
    return py, nat


# ------------------------------------------------------------------------------------------------ shapes, plumbing
def test_v31_constants_agree_across_routes():
    rows, refs = _native.v31_hand_shapes()
    assert (rows, tuple(refs)) == (V.HAND_ROWS_V31, V.HAND_REFS_V3) == (32, (436, 6))
    assert (bn.HAND_ROWS_V31, tuple(bn.HAND_REFS_V3)) == (32, (436, 6)) and V.HAND_REF_SENTINEL == 33
    assert V.HAND_CAPS == (8, 32)
    assert V.max_counts_v3(8) == V.MAX_COUNTS_V3 and V.max_counts_v3(32) == (32,) + V.MAX_COUNTS_V3[1:]


def _shapes(space) -> dict:
    return {k: (s.shape, str(s.dtype)) for k, s in space.spaces.items()}


def test_v31_spaces_both_routes():
    from evaluate import make_env
    from native_env import make_native_env
    from native_vec_env import NativeVecEnv
    from test_v3_parity import v3_shapes
    want = dict(v3_shapes(), hand_card=(32, 15), hand_refs=(436, 6))
    ne, pe = make_native_env(seed_prefix="V31S", **V31_FLAGS), make_env(seed_prefix="V31S", **V31_FLAGS)
    ve = NativeVecEnv(["V31S0", "V31S1"], threads=1, **V31_FLAGS)
    for space in (ne.observation_space, pe.observation_space, ve.observation_space):
        assert {k: v[0] for k, v in _shapes(space).items()} == want
        assert space["entity_counts"].high.tolist() == [32, 8, 4, 10, 5]
        assert space["hand_refs"].dtype == np.float32 and space["hand_refs"].high.max() == SENTINEL
    assert _shapes(ne.observation_space) == _shapes(pe.observation_space) == _shapes(ve.observation_space)
    assert ne.native.hand_cap == 32 and ve._vec.hand_cap(1) == 32  # noqa: SLF001
    ve.close()
    # hand_cap=8 (the default) is v3.0's space, no hand_refs
    n8, p8 = make_native_env(seed_prefix="V31S", **dict(V31_FLAGS, hand_cap=8)), make_env(seed_prefix="V31S", **V3_FLAGS)
    assert {k: v[0] for k, v in _shapes(n8.observation_space).items()} == v3_shapes() == \
        {k: v[0] for k, v in _shapes(p8.observation_space).items()}


@pytest.mark.parametrize("hand_cap,version", [(12, "v3"), (10, "v3"), (16, "v3"), (True, "v3"), (32, "v2"),
                                                     (32, "v1"), (0, "v3")])
def test_bad_hand_cap_refused_on_every_constructor(hand_cap, version):
    from evaluate import make_env
    from native_env import make_native_env
    from native_vec_env import NativeVecEnv
    flags = dict(V3_FLAGS, actions=V.ACTIONS_V3 if version == "v3" else 640, obs_version=version, hand_cap=hand_cap)
    with pytest.raises(ValueError, match="hand_cap"):
        make_env(seed_prefix="V31B", **flags)
    with pytest.raises(ValueError, match="hand_cap"):
        make_native_env(seed_prefix="V31B", **flags)
    with pytest.raises(ValueError, match="hand_cap"):
        NativeVecEnv(["V31B"], threads=1, **flags)
    if not isinstance(hand_cap, bool):               # the module's own check (EnvConfig::check)
        kw = {k: v for k, v in flags.items() if k not in ("actions", "obs_version", "hand_cap")}
        with pytest.raises(ValueError, match="hand_cap"):
            bn.NativeEnv("V31B", flags["actions"], 600, obs_version=version, hand_cap=hand_cap, **kw)


def test_vector_env_matches_single_envs():
    """`NativeVecEnv(hand_cap=32)` stacks `hand_refs` and the 32 rows as two single envs of the same deals give them."""
    from native_env import make_native_env
    from native_vec_env import NativeVecEnv
    ve = NativeVecEnv(["V31V0", "V31V1"], threads=1, **V31_FLAGS)
    ve.seed(DEALS[0])
    obs = ve.reset()
    singles = [make_native_env(seed_prefix=f"V31V{i}", **V31_FLAGS) for i in range(2)]
    so = [e.reset(seed=DEALS[0] + i)[0] for i, e in enumerate(singles)]
    rng = np.random.default_rng(DEALS[0])
    hand = 0
    for _ in range(600):
        for i in range(2):
            for k in so[i]:
                assert obs[k][i].tobytes() == so[i][k].tobytes(), k
        hand += int(sum(o["hand_refs"].any() for o in so))
        masks = ve.action_masks()
        acts = [S.menu_driver(rng, masks[i], [list(x) for x in ve.table_of(i)], so[i]) for i in range(2)]
        obs, _, dones, infos = ve.step(np.array(acts))
        if dones.any():
            for i in np.flatnonzero(dones):         # the trainer reads the counter from the finished env's info
                assert infos[i]["hand/ref_overflow"] == singles[i].step(acts[i])[4]["hand/ref_overflow"] == 0
            break
        so = [e.step(a)[0] for e, a in zip(singles, acts)]
    ve.close()
    assert hand > 0 and dones.any()


# ------------------------------------------------------------------------------------------------ H1
@pytest.mark.parametrize("deal", DEALS[:4])
def test_h1_hand_refs_are_the_layout_table_natural(deal):
    p = pair31(deal)
    rng = np.random.default_rng(deal)
    seen, p.done = 0, False
    for _ in range(600):
        seen += h1_check(p.obs, p.phase)
        check_obs(p.obs, p.table(), p.phase, len(p.snap()["areas"]["hand"]))
        if p.done or not p.mask().any():
            break
        p.step(S.menu_driver(rng, p.mask(), p.table(), p.obs))
    assert seen > 0


def test_h1_hand_refs_are_the_layout_table_n1_states():
    seen = 0
    for name in P.STATES:
        d, _ = P._base(name)  # noqa: SLF001
        for route in at_state(name):
            m = P._member(route, d)  # noqa: SLF001
            seen += h1_check(m["obs"], d["phase"])
    assert seen >= 10, seen


# ------------------------------------------------------------------------------------------------ H2
TURTLE_DEAL = 1096997          # the menu driver buys Turtle Bean in ante 1: 13 cards for 4 hand decisions


@pytest.mark.parametrize("deal", list(DEALS) + [TURTLE_DEAL])
def test_h2_natural_lockstep(deal):
    st = lockstep(deal, tuple(V31_FLAGS.items()))
    assert st["end"] is not None
    assert st["max_hand"] == 13 if deal == TURTLE_DEAL else st["max_hand"] <= ROWS


def test_h2_lockstep_totals():
    """The natural games together reach shops and a later ante (as `test_v3_lockstep_totals`)."""
    st = [lockstep(d, tuple(V31_FLAGS.items())) for d in DEALS]
    assert sum(s["steps"] for s in st) > 300 and sum(s["shop"] for s in st) > 50 and max(s["max_ante"] for s in st) >= 2


#: jokers (or a voucher in the snapshot) that raise the hand size at blind select: 9 to 28 cards
HAND_SETUPS = {
    "juggler_9": (["j_juggler"], None),
    "paint_brush_9": ([], "v_paint_brush"),
    "troubadour_10": (["j_troubadour"], None),
    "juggler_troubadour_11": (["j_juggler", "j_troubadour"], None),
    "two_jugglers_troubadour_12": (["j_juggler", "j_juggler", "j_troubadour"], None),
    "turtle_bean_13": (["j_turtle_bean"], None),
    "turtle_bean_juggler_14": (["j_turtle_bean", "j_juggler"], None),
    "turtle_bean_juggler_troubadour_16": (["j_turtle_bean", "j_juggler", "j_troubadour"], None),
    "turtle_bean_two_jugglers_troubadour_17": (["j_turtle_bean", "j_juggler", "j_juggler", "j_troubadour"], None),
    "four_turtle_beans_28": (["j_turtle_bean"] * 4, None),
}
OTHER_TABLE_SEED = 4_242_777


def reseeded(py: S.PyRoute, nat: S.NatRoute, seed: int) -> tuple[dict, list]:
    """The current state injected again on both routes with the table generator at `seed`: observations, tables and masks
    equal on both, every `hand_refs` row its table entry's kind and exact cards. Returns (observation, table)."""
    text = json.dumps(py.snap())
    o_p, o_n = py.inject(text, table_seed=seed), nat.inject(text, table_seed=seed)
    _same_obs(o_p, o_n, f"table seed {seed}")
    assert py.table() == nat.table() and np.array_equal(py.mask(), nat.mask())
    return o_n, nat.table()


def two_seeds(py: S.PyRoute, nat: S.NatRoute, hand: int) -> dict:
    """`reseeded` at the default and a second table seed; above 8 cards the combo subsample (so the table) differs and
    `hand_refs` follows it. Leaves the routes at the default seed's table; returns that observation."""
    obs = {}
    tables = []
    for seed in (OTHER_TABLE_SEED, S.TABLE_SEED):
        obs, table = reseeded(py, nat, seed)
        assert check_obs(obs, table, "selecting_hand", hand) == 0
        tables.append(table)
    assert (tables[0] != tables[1]) == (hand > 8)
    return obs


@pytest.mark.parametrize("name", list(HAND_SETUPS))
def test_h2_injected_big_hands_lockstep(name):
    """The hand size raised before blind select; the drawn hand (9-28 cards) checked under two table seeds, then the
    next steps (a discard, plays) in lockstep, every key, table, mask, info and state hash equal (`Pair`), each
    observation's `hand_refs` the table's exact cards."""
    jokers, voucher = HAND_SETUPS[name]
    want = int(name.rsplit("_", 1)[1])
    p = pair31(1096100 + list(HAND_SETUPS).index(name))
    s = add(p.snap(), jokers)
    if voucher:
        s["sets"]["used_vouchers"] = sorted(set(s["sets"]["used_vouchers"]) | {voucher})
        s["game"]["hand_size"] = int(s["game"]["hand_size"]) + 1
    p.inject(s)
    to_hand(p)
    assert len(p.snap()["areas"]["hand"]) == want
    assert np.abs(p.obs["hand_card"][8:want]).sum() > 0 and not p.obs["hand_card"][want:].any()
    p.obs = two_seeds(p.py, p.nat, want)
    rng = np.random.default_rng(want)
    p.done = False
    for k in range(6):
        hand = len(p.snap()["areas"]["hand"])
        assert check_obs(p.obs, p.table(), p.phase, hand) == 0
        if p.done or p.phase != "selecting_hand":
            break
        disc = p.index(DISCARD)
        p.step(disc[int(rng.integers(len(disc)))] if k == 0 and disc else
               S.menu_driver(rng, p.mask(), p.table(), p.obs))
    assert p.nat.env.native.hand_ref_overflow() == p.py.hs.hand_ref_overflow == 0


def test_h2_serpent_ten_cards_both_routes():
    """The Serpent: discard one, three drawn, 10 cards with the hand-size setting 8; the same 10 rows on both routes,
    the refs the table's cards under two table seeds."""
    py, nat = routes31()
    seen = []
    for route in (nat, py):
        obs = run_prefix(route, SERPENT)
        assert len(route.game.hand) == 10 and round(float(obs["global"][15]) * 15) == 8
        check_obs(obs, route.table(), "selecting_hand", 10)
        seen.append({k: np.asarray(v).copy() for k, v in obs.items()})
    assert all(seen[0][k].tobytes() == seen[1][k].tobytes() for k in seen[0])
    two_seeds(py, nat, 10)


def sentinel_rows(obs: dict, table: list) -> int:
    """Rows holding the sentinel; each keeps its card count (the entry's) and the sentinels come last (ascending)."""
    n = 0
    for i, e in enumerate(table[:N_REFS]):
        row = obs["hand_refs"][i]
        if e[0] <= 1:
            assert np.count_nonzero(row[1:]) == len(e[2]), (i, e, row)
        if (row[1:] == SENTINEL).any():
            c = row[1:1 + len(e[2])]
            assert list(c) == sorted(c) and (c[c == SENTINEL].size == sum(k >= ROWS for k in e[2])), (i, e, row)
            n += 1
    return n


@pytest.mark.parametrize("how,want", [("snapshot", 32), ("drawn", 33), ("snapshot", 34)])
def test_h2_sentinel_above_32_and_counter_both_routes(how, want):
    """At the cap (32 cards) every card has its row: no sentinel, the counter 0. Above it, rows with a card past row 32
    carry the sentinel 33 in its ascending place, the card count kept; `hand/ref_overflow` counts each such observation
    on both routes and reaches the episode-end info (equal on both)."""
    over = want > ROWS
    p = pair31(1096300)
    if how == "drawn":                              # five Turtle Beans, +5 each: 33 drawn
        p.inject(add(p.snap(), ["j_turtle_bean"] * 5))
        to_hand(p)
    else:
        to_hand(p)
        p.inject(hand_to(p.snap(), want))
    assert len(p.snap()["areas"]["hand"]) == want and p.obs["entity_counts"][0] == min(want, ROWS)
    assert (check_obs(p.obs, p.table(), p.phase, want) > 0) == over and (sentinel_rows(p.obs, p.table()) > 0) == over
    first = p.nat.env.native.hand_ref_overflow()
    assert first == p.py.hs.hand_ref_overflow == int(over)
    s = p.snap()
    s["current_round"]["hands_left"] = 1
    p.inject(s)                                     # counted again when above the cap (its own observation)
    assert (sentinel_rows(p.obs, p.table()) > 0) == over
    p.step(min(p.index(PLAY), key=lambda i: len(p.table()[i][2])))     # the last hand, a short play: the run is lost
    assert p.done and p.info["hand/ref_overflow"] == 2 * first


# ------------------------------------------------------------------------------------------------ H3
def same_as_hand_cap_8(o8: dict, o32: dict, hand_len: int, where: str) -> None:
    assert "hand_refs" not in o8 and set(o32) == set(o8) | {"hand_refs"}, where
    for k in o8:
        if k == "hand_card":
            assert o8[k].tobytes() == o32[k][:8].tobytes(), f"{where}: hand_card[:8]"
        elif k == "entity_counts":
            assert o8[k][1:].tobytes() == o32[k][1:].tobytes(), where
            if hand_len <= 8:
                assert o8[k].tobytes() == o32[k].tobytes(), where
        else:
            assert o8[k].tobytes() == o32[k].tobytes(), f"{where}: {k}"
    if hand_len <= 8:
        assert not o32["hand_card"][8:].any(), where


@pytest.mark.parametrize("deal", DEALS[:6])
def test_h3_same_state_native(deal):
    from native_env import make_native_env
    e8, e32 = (make_native_env(seed_prefix="V31H", **dict(V31_FLAGS, hand_cap=h)) for h in (8, 32))
    o8, _ = e8.reset(seed=deal)
    o32, _ = e32.reset(seed=deal)
    rng = np.random.default_rng(deal)
    for t in range(600):
        assert e8.native.state_hash() == e32.native.state_hash() and e8.table_tuples() == e32.table_tuples()
        assert np.array_equal(e8.action_masks(), e32.action_masks())
        same_as_hand_cap_8(o8, o32, len(json.loads(e8.native.snapshot())["areas"]["hand"]), f"deal {deal} step {t}")
        m = e8.action_masks()
        a = S.menu_driver(rng, m, e8.table_tuples(), o8) if m.any() else len(e8.table_tuples())
        o8, r8, te8, tr8, i8 = e8.step(a)
        o32, r32, te32, tr32, i32 = e32.step(a)
        assert (r8, te8, tr8) == (r32, te32, tr32)
        assert i32.pop("hand/ref_overflow", 0) == 0 and _strict(i8) == _strict(i32), f"deal {deal} step {t}: info"
        if te8 or tr8:
            same_as_hand_cap_8(o8, o32, 0, f"deal {deal} end")
            break


def test_h3_same_state_injected_both_routes():
    """The N1 states and states with 9, 16 and 32 cards, on the Python and native routes at both hand caps."""
    names = P.STATES[::3] + ["hand_small"] * 3
    for name, n in zip(names, [0] * len(P.STATES[::3]) + [9, 16, 32]):
        d = P._base(name)[0]  # noqa: SLF001
        if n:
            d = hand_to(d, n)
        py32, nat32 = at_state(name)
        for r8, r32 in ((P._py(), py32), (P._nat(), nat32)):  # noqa: SLF001
            m8, m32 = P._member(r8, d), P._member(r32, d)  # noqa: SLF001
            assert m8["table"] == m32["table"] and np.array_equal(m8["mask"], m32["mask"])
            same_as_hand_cap_8(m8["obs"], m32["obs"], len(d["areas"]["hand"]), f"{d['phase']} {type(r8).__name__}")


# ------------------------------------------------------------------------------------------------ H4
def _big(name: str, n: int, down: list[int], stones: list[int]) -> tuple[dict, bool, str]:
    """An N1 state's snapshot with the hand raised to n cards, the given new positions face down or face-up Stones."""
    d, mark = P._base(name)  # noqa: SLF001
    d = hand_to(d, n)
    for k in down:
        d["areas"]["hand"][k]["facing"] = "back"
    for k in stones:
        d["areas"]["hand"][k]["center"] = "m_stone"
    return d, mark, pv.hidden_mode(d)


#: hands past 8 cards with face-down and Stone cards past position 8 (one-based positions 9-28)
H4_BIG = {"hand_small_12_stone": ("hand_small", 12, [], [10]),
          "wheel_down_14": ("wheel_down", 14, [9, 13], [11]),
          "house_all_down_16": ("house_all_down", 16, [8, 9, 10, 11, 13, 14, 15], [12]),
          "wheel_down_28": ("wheel_down", 28, [9, 13, 20, 27], [11, 24])}


@pytest.mark.parametrize("name", P.STATES + list(H4_BIG))
def test_h4_determinization_hand_cap_32(name):
    """N1 (`test_v3_public.test_n1_determinization`) on the `hand_cap=32` routes, the table seed fixed: three
    determinizations of each state (face-down cards exchanged with unseen ones, Stones rebased, the deck scrambled)
    leave every key (hand_refs and the 32 rows included), the table and the mask bit-identical; both routes agree."""
    if name in H4_BIG:
        base, n, down, stones = H4_BIG[name]
        d, mark, mode = _big(base, n, down, stones)
        assert len(d["areas"]["hand"]) == n
        assert mode == (pv.POOL if down else P.states()[base][2]), mode
        assert all(d["areas"]["hand"][k]["center"] == "m_stone" and d["areas"]["hand"][k].get("facing") != "back"
                   for k in stones)
    else:
        d, mark = P._base(name)  # noqa: SLF001
        mode = P.states()[name][2]
    py, nat = at_state(H4_BIG[name][0] if name in H4_BIG else name)
    ref_p, ref_n = P._member(py, d), P._member(nat, d)  # noqa: SLF001
    assert S.diff(ref_p, ref_n) == {}, f"{name}: python and native differ: {S.diff(ref_p, ref_n)}"
    for k in range(P.N_DET):
        dd = P.determinize(d, 1000 * k + len(name), mark=mark, concealed=mode == pv.CONCEALED)
        assert json.dumps(dd, sort_keys=True) != json.dumps(d, sort_keys=True), f"{name}: determinization {k} no-op"
        if name in H4_BIG:                          # the cards past position 8 did change
            assert [c for c in dd["areas"]["hand"][8:]] != [c for c in d["areas"]["hand"][8:]], name
        for route, ref in ((py, ref_p), (nat, ref_n)):
            diff = S.diff(ref, P._member(route, dd))  # noqa: SLF001
            assert diff == {}, f"{name}: determinization {k} changes the observation on {type(route).__name__}: {diff}"


# ------------------------------------------------------------------------------------------------ H5
NATIVE_DEALS = list(range(1096200, 1096260)) + [TURTLE_DEAL]


def test_h5_every_play_has_a_row_and_no_overflow_native():
    """Many natural native deals (the Turtle Bean one, 13 cards, included): every observation's `hand_refs` is the
    contract's, so every play/discard entry has its row with its exact cards, and `hand/ref_overflow` is 0."""
    from native_env import make_native_env
    e = make_native_env(seed_prefix="V31N", **V31_FLAGS)
    hand_obs = big = 0
    for deal in NATIVE_DEALS:
        obs, _ = e.reset(seed=deal)
        rng = np.random.default_rng(deal)
        for _ in range(600):
            hand = len(json.loads(e.native.snapshot())["areas"]["hand"])
            assert check_obs(obs, e.table_tuples(), e.native.phase, hand) == 0
            hand_obs += e.native.phase == "selecting_hand"
            big += e.native.phase == "selecting_hand" and hand > 8
            m = e.action_masks()
            a = S.menu_driver(rng, m, e.table_tuples(), obs) if m.any() else len(e.table_tuples())
            obs, _, te, tr, info = e.step(a)
            if te or tr:
                assert info["hand/ref_overflow"] == 0
                break
    assert hand_obs > 300 and big >= 4, (hand_obs, big)
