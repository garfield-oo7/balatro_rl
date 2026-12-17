"""shop09 obs v2 on the native (training) route (plan `notes/decisions/shop09_plan.md` sections 4, 5).

- H1 on native v2: every fixture of tests/test_shop09_h1.py gives a bit-identical pair (every key, table, mask) on the
  native route (shop09_support.NatRoute: the setup ops run on a companion Python route, then the snapshot is injected).
- H2 route parity: for every fixture member A and B, the Python route and the native route give identical
  observations (every key), tables and masks, at v2 (and at v1, the control); the obs v2 pieces (public keys, the
  discard seed, the public pool, candidate combos, keep sets, keep priority, gates) agree on every member's state;
  natural lockstep games (deals 909800-909811, a seeded random-legal driver, whole games) agree at every step on every
  key, table, mask, reward, terminated, truncated, info, state hash, table generator state, the memo, the score check
  and `_scored`; the fail-closed raise happens on both routes with the same message.
- H6 on native: the table generator after every v2 reset (seeded, unseeded, vector autoreset) is the deal-independent
  S9 state, identical to the Python route's.
- Propagation: `obs_version` reaches the native env through native_env, native_vec_env (incl. the per-env slots) and
  the trainer's construction and provenance; v1 passes nothing new.
Needs the native module and the scoreapi jackdaw wheel in one venv (Mac: ~/jru/shop09_work/nat/venv).
"""
from __future__ import annotations

import functools
import json
import zlib
from importlib.metadata import version
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("jackdaw._core")
bn = pytest.importorskip("balatro_native")

import shop09_support as S  # noqa: E402
import test_shop09_h1 as H1  # noqa: E402
from shop09_support import CASH, OPEN, PLAY, SELECT, Fixture, area, donor_of, rebase, stone  # noqa: E402

from balatro_native import _native  # noqa: E402

NAMES = H1.NAMES
NATURAL_DEALS = range(909800, 909812)
#: the driver of each natural deal: a seeded random-legal driver, or the shop04c_s1 model greedy (a v1-trained model used
#: only as a driver that reaches shops and later antes; its play is not evaluated)
DRIVER = {d: ("random" if d < 909806 else "model") for d in NATURAL_DEALS}
POLICY = Path.home() / "jru/wt_launch/runs/jackdaw_0.2.3+scoreapi.597d581/shop04c_s1/final.zip"


@functools.lru_cache(maxsize=None)
def _py(version: str) -> S.PyRoute:
    return S.PyRoute(version)


@functools.lru_cache(maxsize=None)
def _nat(version: str) -> S.NatRoute:
    return S.NatRoute(version)


# ------------------------------------------------------------------------------------------------ H1 on native
JACKDAW_130 = tuple(int(x) for x in version("jackdaw").split("+")[0].split(".")[:2]) >= (1, 3)
#: (fixture, key) leaks of jackdaw's base encoder that 1.3.0's player view closed upstream (discard histogram, Stone
#: card rows, times played): on 1.3.0 the v1 pair no longer differs on that key, by design.
FIXED_IN_130 = {("L4_house_discard_exchange", "global"), ("L4_house_discard_after_luchador", "global"),
                ("L5_stone_hand_single", "hand_card"), ("L5_stone_hand_several", "hand_card"),
                ("L5_stone_hand_all", "hand_card"), ("L5_stone_discard", "global"), ("L5_stone_vampire", "hand_card"),
                ("L5_stone_midas_pareidolia_hand", "hand_card"), ("L6_twin_play_counters", "hand_card"),
                ("L5_stone_discarded_face_down_vampire", "global")}


@pytest.mark.parametrize("name", NAMES)
def test_native_v1_pair_differs(name):
    """Red evidence on the native route: at v1 the pair differs on the keys the fixture names."""
    fx = H1.fixtures()[name]
    expect = [k for k in fx.expect_v1 if not (JACKDAW_130 and (name, k) in FIXED_IN_130)]
    if not expect:
        pytest.skip("jackdaw >= 1.3.0: v1 leak fixed upstream (upgrade 17 Dec 2026, "
                    "notes/decisions/upstream/jackdaw_130/repin.md)")
    d = S.diff(*S.pair(_nat("v1"), fx))
    missing = [k for k in expect if k not in d]
    assert not missing, f"{name}: native v1 pair does not differ on {missing}; diff {d}"


@pytest.mark.parametrize("name", NAMES)
def test_native_v2_pair_identical(name):
    fx = H1.fixtures()[name]
    d = S.diff(*S.pair(_nat("v2"), fx))
    assert d == {}, f"{name}: native v2 pair differs: {d}"


# ------------------------------------------------------------------------------------------------ H2 pieces
def _py_pieces(game, best, need, hl, dl):
    import public_view as pv
    from rust_view import adapt
    hand, deck = list(game.hand), list(game.deck)
    pool = pv.public_pool(deck)
    key = repr(([pv.public_key(c) for c in hand], len(pool), need, hl, dl))
    crc = zlib.crc32(key.encode())
    assert crc == pv.state_seed_v2(hand, len(pool), need, {"hands_left": hl, "discards_left": dl})
    ad = [adapt(c) for c in hand]
    f, j = pv.gate_f(game), pv.gate_j(game)
    return ([repr(pv.public_key(c)) for c in hand], key, crc, [int(c.sort_id) for c in pool],
            [list(t) for t in pv.structural_combos_v2(ad)], [list(t) for t in pv.keep_sets_v2(ad, tuple(best))],
            [int(i) for i in pv.keep_priority(ad)], (bool(f), bool(j), bool(pv.scores_allowed(game, hand, f, j))))


def _nat_pieces(game, best, need, hl, dl):
    out = _native._v2_pieces(game._g.snapshot(), list(best), need, hl, dl)  # noqa: SLF001
    keys, key, crc, pool, combos, keeps, prio, gates = out
    return (list(keys), key, int(crc), [int(x) for x in pool], [list(c) for c in combos], [list(k) for k in keeps],
            [int(i) for i in prio], tuple(bool(x) for x in gates))


def check_pieces(game, where: str) -> int:
    n = len(list(game.hand))
    k = 0
    for best in ((), tuple(range(min(2, n))), tuple(range(n))[-3:]):
        for need, hl, dl in ((300, 2, 3), (1, 0, 0)):
            p, q = _py_pieces(game, best, need, hl, dl), _nat_pieces(game, best, need, hl, dl)
            names = ("keys", "seed_key", "crc", "pool", "combos_v2", "keep_sets_v2", "keep_priority", "gates")
            for nm, a, b in zip(names, p, q):
                assert a == b, f"{where}: {nm} differs (best {best}):\npython {a}\nnative {b}"
            k += 1
    return k


# ------------------------------------------------------------------------------------------------ H2 members
@pytest.mark.parametrize("version", ["v2", "v1"])
@pytest.mark.parametrize("name", NAMES)
def test_member_parity(name, version):
    """Python and native routes, the same fixture member installed with the same table generator: identical."""
    fx = H1.fixtures()[name]
    for which in ("a", "b"):
        p = S.member(_py(version), fx, which)
        if version == "v2":
            check_pieces(_py(version).game, f"{name}:{which}")
        n = S.member(_nat(version), fx, which)
        d = S.diff(p, n)
        assert d == {}, f"{name}:{which} ({version}): python and native differ: {d}"
        sc_py = sorted([list(k), [int(v[0]), int(v[1])]] for k, v in _py(version).hs._scored.items())  # noqa: SLF001
        assert sc_py == _scored_nat(_nat(version).nat), f"{name}:{which}: _scored differs"


def _scored_nat(n) -> list:
    w = json.loads(n.wrapper_state_json())["wrapper"]["scored"]
    items = w.items() if isinstance(w, dict) else w
    out = []
    for k, v in items:
        k = json.loads(k) if isinstance(k, str) else k
        out.append([list(k), [int(v[0]), int(v[1])]])
    return sorted(out)


# ------------------------------------------------------------------------------------------------ H2 natural lockstep
def _strict(v):
    if isinstance(v, bool):
        return {"__bool__": v}
    if isinstance(v, int):
        return {"__int__": v}
    if isinstance(v, np.ndarray):
        return {"__nd__": [v.dtype.str, list(v.shape), v.tobytes().hex()]}
    if isinstance(v, np.generic):
        return {"__np__": [v.dtype.str, repr(v.item())]}
    if isinstance(v, float):
        return {"__f__": repr(v)}
    if isinstance(v, str) or v is None:
        return v
    if isinstance(v, dict):
        return {"__type__": type(v).__name__, "items": [[_strict(k), _strict(v[k])] for k in sorted(v, key=str)]}
    if isinstance(v, tuple):
        return {"__tuple__": [_strict(x) for x in v]}
    if isinstance(v, list):
        return [_strict(x) for x in v]
    return {"__repr__": type(v).__name__ + ":" + repr(v)}


def _same_obs(a: dict, b: dict, where: str) -> None:
    assert sorted(a) == sorted(b), f"{where}: keys {sorted(a)} vs {sorted(b)}"
    for k in a:
        x, y = np.asarray(a[k]), np.asarray(b[k])
        assert x.dtype == y.dtype and x.shape == y.shape, f"{where}: {k} dtype/shape"
        if x.tobytes() != y.tobytes():
            idx = np.flatnonzero(x.ravel() != y.ravel())[:20].tolist()
            raise AssertionError(f"{where}: {k} differs at {idx}: python {x.ravel()[idx]} native {y.ravel()[idx]}")


def _state(py: S.PyRoute, n) -> dict:
    w = json.loads(n.wrapper_state_json())["wrapper"]
    return {"sh": (py.game._g.state_hash(), n.state_hash()),  # noqa: SLF001
            "rng": (S.rng_state_py(py.base._np_rng), tuple(n.np_rng_state)),  # noqa: SLF001
            "memo": (py.hs.memo.value, w["memo"].get("value")),
            "score_check": (dict(py.hs.score_check), {k: int(v) for k, v in w["score_check"].items()}),
            "scored": (sorted([list(k), [int(v[0]), int(v[1])]] for k, v in py.hs._scored.items()),  # noqa: SLF001
                       _scored_nat(n))}


@functools.lru_cache(maxsize=1)
def _model():
    if not POLICY.exists():
        return None
    from sb3_contrib import MaskablePPO
    return MaskablePPO.load(str(POLICY), device="cpu")


@functools.lru_cache(maxsize=None)
def lockstep(deal: int, version: str) -> dict:
    """One whole game on both routes in lockstep (the same action at every step), everything compared at every
    observation; the driver is DRIVER[deal]. Returns counts of what the game reached."""
    from native_env import make_native_env
    driver = DRIVER.get(deal, "random")
    model = _model() if driver == "model" else None
    if driver == "model" and model is None:
        pytest.skip(f"needs {POLICY}")
    py = _py(version)
    kw = {} if version == "v1" else {"obs_version": version}
    ne = make_native_env(seed_prefix=S.PREFIX, **S.FLAGS, **kw)
    o_p, i_p = py.reset(deal)
    o_n, i_n = ne.reset(seed=deal)
    stats = {"steps": 0, "discard_draws": 0, "shop": 0, "gated": 0, "max_ante": 1, "end": None}
    rng = np.random.default_rng(deal)
    for t in range(601):
        where = f"deal {deal} ({version}, {driver}) step {t}"
        _same_obs(o_p, o_n, where)
        assert _strict(i_p) == _strict(i_n), f"{where}: info differs:\n{i_p}\n{i_n}"
        for k, (a, b) in _state(py, ne.native).items():
            assert a == b, f"{where}: {k} differs: python {a} native {b}"
        tp, tn = py.table(), ne.table_tuples()
        assert tp == [[int(x[0]), x[1], x[2]] for x in tn], f"{where}: tables differ"
        m = py.mask()
        assert np.array_equal(m, ne.action_masks()), f"{where}: masks differ"
        stats["discard_draws"] += int(ne.native.dseed is not None)
        stats["shop"] += int(ne.native.phase in ("shop", "pack_opening"))
        g = py.game.blind
        stats["gated"] += int(g is not None and g.key in ("bl_wheel", "bl_house", "bl_mark", "bl_fish"))
        stats["max_ante"] = max(stats["max_ante"], int(py.game.ante))
        if stats["end"] is not None:
            break
        if not m.any():
            a = len(tp)
        elif model is not None:
            a = int(model.predict(o_p, action_masks=m, deterministic=True)[0])
        else:
            a = int(rng.choice(np.flatnonzero(m)))
        o_p, r_p, te_p, tr_p, i_p = py.env.step(a)
        o_n, r_n, te_n, tr_n, i_n = ne.step(a)
        assert (repr(float(r_p)), te_p, tr_p) == (repr(float(r_n)), te_n, tr_n), f"{where}: reward/term/trunc differ"
        stats["steps"] += 1
        if te_p or tr_p:
            stats["end"] = (te_p, tr_p)
    return stats


@pytest.mark.parametrize("deal", NATURAL_DEALS)
def test_natural_lockstep_v2(deal):
    s = lockstep(deal, "v2")
    assert s["steps"] > 0 and s["end"] is not None, s


def test_natural_lockstep_totals():
    """The natural games together reach the channels v2 changes: discard draws, shops, later antes."""
    tot = {"steps": 0, "discard_draws": 0, "shop": 0, "gated": 0, "max_ante": 0}
    for deal in NATURAL_DEALS:
        s = lockstep(deal, "v2")
        for k in ("steps", "discard_draws", "shop", "gated"):
            tot[k] += s[k]
        tot["max_ante"] = max(tot["max_ante"], s["max_ante"])
    print("natural lockstep totals", tot)
    assert tot["steps"] > 300 and tot["discard_draws"] > 0 and tot["shop"] > 0 and tot["max_ante"] >= 2, tot


def test_fail_closed_on_both_routes():
    """A face-down hand card under a blind outside gate F: both routes raise, with the same message."""
    import public_view as pv
    nat = _nat("v2")
    py = nat.py                     # the companion Python route, in the same state after each step
    deal = 909820
    nat.reset(deal)
    nat.step_type(S.SELECT)
    assert not pv.gate_f(py.game)
    d = py.snap()
    d["areas"]["hand"][1]["facing"] = "back"
    text = json.dumps(d)
    with pytest.raises(pv.FaceDownOutsideGate) as e_py:
        py.inject(text)
    with pytest.raises(_native.FaceDownOutsideGate) as e_nat:
        nat.inject(text)
    assert issubclass(_native.FaceDownOutsideGate, _native.UnsupportedError)
    assert issubclass(_native.FaceDownOutsideGate, RuntimeError)
    msg = str(e_nat.value)
    assert msg.startswith("FaceDownOutsideGate: ")
    assert msg[len("FaceDownOutsideGate: "):] == str(e_py.value)
    assert "[1]" in msg


# ------------------------------------------------------------------------------------------------ H6
def _s9() -> tuple:
    import public_view as pv
    return S.rng_state_of_seed(pv.S9_SEED)


def test_h6_seeded_resets():
    from native_env import make_native_env
    import public_view as pv
    assert int(_native.S9_SEED) == pv.S9_SEED
    py = _py("v2")
    ne = make_native_env(seed_prefix=S.PREFIX, **S.FLAGS, obs_version="v2")
    states = set()
    for deal in (909830, 909831, 100000):
        py.reset(deal)
        ne.reset(seed=deal)
        st_py, st_nat = S.rng_state_py(py.base._np_rng), tuple(ne.native.np_rng_state)  # noqa: SLF001
        assert st_py == st_nat
        states.add(st_nat)
    assert states == {_s9()}, "the table generator after a reset depends on the deal"
    v1 = make_native_env(seed_prefix=S.PREFIX, **S.FLAGS)
    v1.reset(seed=909830)
    assert tuple(v1.native.np_rng_state) == S.rng_state_of_seed(909830)          # v1 unchanged: the deal seed


def test_h6_unseeded_resets():
    from evaluate import make_env
    from native_env import NativeEnv
    py = make_env(seed_prefix="S9U", obs_version="v2", **S.FLAGS)
    from balatro_wrappers import run_wrapper_of
    base = run_wrapper_of(py).env
    ne = NativeEnv(seed_prefix="S9U", rng_seed=5150, obs_version="v2", **S.FLAGS)
    for k in range(3):
        py.reset()
        ne.reset()
        assert base.live_game._g.state_hash() == ne.native.state_hash()  # noqa: SLF001
        assert ne.native.game_seed == f"S9U_{k}"
        assert S.rng_state_py(base._np_rng) == tuple(ne.native.np_rng_state) == _s9()  # noqa: SLF001


@pytest.mark.parametrize("version", ["v2", "v1"])
def test_h6_vector_autoreset(version):
    from native_vec_env import NativeVecEnv
    kw = {} if version == "v1" else {"obs_version": version}
    venv = NativeVecEnv(["S9A0", "S9A1"], max_steps=5, threads=1, rng_seeds=[71, 72], **S.FLAGS, **kw)
    venv.seed(909840)
    venv.reset()
    rng = np.random.default_rng(1)
    autoresets = 0
    for _ in range(30):
        masks = venv.action_masks()
        acts = np.array([int(rng.choice(np.flatnonzero(masks[i]))) for i in range(2)])
        _, _, dones, _ = venv.step(acts)
        for i in np.flatnonzero(dones):
            autoresets += 1
            st = tuple(venv._vec.np_rng_state(int(i)))  # noqa: SLF001
            if version == "v2":
                assert st == _s9(), f"env {i}: autoreset left the generator off S9"
            else:
                assert st != _s9()
    venv.close()
    assert autoresets >= 4


# ------------------------------------------------------------------------------------------------ propagation
def test_front_ends_propagate_obs_version():
    from native_env import NativeEnv, make_native_env
    from native_vec_env import NativeVecEnv, make_native_vec_env
    assert NativeEnv(**S.FLAGS).native.obs_version == "v1"
    e = NativeEnv(obs_version="v2", **S.FLAGS)
    assert e.obs_version == "v2" and e.native.obs_version == "v2"
    assert make_native_env(obs_version="v2", **S.FLAGS).native.obs_version == "v2"
    v = NativeVecEnv(["P0", "P1"], threads=1, obs_version="v2", **S.FLAGS)
    assert v.obs_version == "v2"
    assert [v._vec.obs_version(i) for i in range(2)] == ["v2", "v2"]  # noqa: SLF001
    assert [s._env.obs_version for s in v.envs] == ["v2", "v2"]  # noqa: SLF001 (the slot reads env i of the vector)
    assert v.get_attr("obs_version") == ["v2", "v2"]
    v.close()
    w = make_native_vec_env(2, obs_version="v2", honest_menu=True, discard_menu=True, actions=640, shop_actions=True)
    assert [w._vec.obs_version(i) for i in range(2)] == ["v2", "v2"]  # noqa: SLF001
    w.close()
    w = make_native_vec_env(2, honest_menu=True, discard_menu=True, actions=640)
    assert [w._vec.obs_version(i) for i in range(2)] == ["v1", "v1"]  # noqa: SLF001
    w.close()
    # v4: v3 is a version since the v3 build (notes/decisions/v3/build_plan.md)
    for bad in (lambda: NativeEnv(obs_version="v4"), lambda: _native.NativeEnv(obs_version="v4"),
                lambda: _native.NativeVecEnv(["x"], obs_version="v4")):
        with pytest.raises(ValueError, match="obs_version"):
            bad()


def test_trainer_propagates_obs_version():
    import train_ppo_baseline as T
    p = T.build_parser()
    base = ["--native", "--discard-menu", "--actions", "640", "--shop-actions", "--n-envs", "2", "--native-threads", "1"]
    a1 = p.parse_args(base)
    T.check_args(p, a1)
    assert "obs_version" not in vars(a1) and T.obs_version(a1) == "v1"     # v1 manifests unchanged (no new key)
    a1.honest_menu = True
    prov1 = T.native_provenance(a1)
    assert not {"obs_version", "obs_v2_version", "s9_seed", "v2_digest"} & set(prov1)
    env = T.native_vec_env(a1, "TRAINP")
    assert [env._vec.obs_version(i) for i in range(2)] == ["v1", "v1"]  # noqa: SLF001
    env.close()
    a2 = p.parse_args(base + ["--obs-version", "v2"])
    T.check_args(p, a2)
    assert vars(a2)["obs_version"] == "v2"
    env = T.native_vec_env(a2, "TRAINP")
    assert [env._vec.obs_version(i) for i in range(2)] == ["v2", "v2"]  # noqa: SLF001
    env.close()
    prov2 = T.native_provenance(a2)
    assert prov2["obs_version"] == "v2" and prov2["obs_v2_version"] == int(_native.OBS_V2_VERSION) >= 1
    assert prov2["s9_seed"] == 909309
    import public_view as pv
    assert prov2["v2_digest"] == pv.digest()
    with pytest.raises(SystemExit):
        T.check_args(p, p.parse_args(["--honest-menu", "--obs-version", "v2"]))


# ------------------------------------------------------------------------------------------------ extra parity fixtures
# The H1 fixtures never run the v2 discard draws with Stones in the hand or the pile (Vampire and Midas suppress them;
# after SELECT alone the memo is unset), and none opens a Standard pack. These members do, on both routes.
def _stone_mix_a(d):
    h, deck = area(d, "hand"), area(d, "deck")
    for i in (1, 4):
        stone(h[i])
    for i, c in enumerate(deck):
        if i % 3 == 0:
            stone(c)
    deck[0]["ability"]["perma_bonus"] = 10           # a public bonus in the key (a Stone's), and a seal
    deck[4]["seal"] = "Red"
    return d


def _stone_mix_b(d):
    d = _stone_mix_a(d)
    h, deck = area(d, "hand"), area(d, "deck")
    for i in (1, 4):
        rebase(h[i], donor_of(d, h[i]))
    plain = [c for c in deck if c["center"] != "m_stone"]
    for i, c in enumerate(deck):
        if i % 3 == 0:
            rebase(c, next(p for p in plain if p["base"]["id"] != c["base"]["id"]))
    deck.reverse()
    return d


def _all_stone_hand_a(d):
    for c in area(d, "hand"):
        stone(c)
    return d


def _all_stone_hand_b(d):
    d = _all_stone_hand_a(d)
    for c in area(d, "hand"):
        rebase(c, donor_of(d, c))
    return d


def _to_standard_pack(r):
    """Win the blind, cash out, add a Standard pack to the shop and open it (the routes' tables rebuilt after the debug
    edits: the Python route by its refresh at its own generator; the native route by NatRoute's sync)."""
    py = r.py if isinstance(r, S.NatRoute) else r
    g = py.game
    g._g.debug_set("chips", float(g.blind.chips) + 1)  # noqa: SLF001
    r.step_type(PLAY)
    r.step_type(CASH)
    g = py.game
    g._g.debug_add("p_standard_normal_1", None, None, None)  # noqa: SLF001
    g._g.debug_set("money", 50.0)  # noqa: SLF001
    py.inject(json.dumps(py.snap()), table_seed=None)
    last = len(list(py.game.shop_boosters)) - 1
    return r.step_type(OPEN, lambda e: e[1] == last)[0]


def _pack_stones_a(d):
    for c in area(d, "pack_cards"):
        if c.get("base"):
            stone(c)
            c["base"]["times_played"] = 2
    return d


def _pack_stones_b(d):
    d = _pack_stones_a(d)
    for c in area(d, "pack_cards"):
        if c.get("base"):
            rebase(c, donor_of(d, c))
            c["base"]["times_played"] = 0
    return d


def _pack_mixed_a(d):
    pack = area(d, "pack_cards")
    stone(pack[0])
    return d


def _pack_mixed_b(d):
    d = _pack_mixed_a(d)
    pack = area(d, "pack_cards")
    rebase(pack[0], donor_of(d, pack[0]))
    return d


@functools.lru_cache(maxsize=None)
def extra_fixtures() -> dict:
    play1 = [("step", SELECT), ("step", PLAY)]
    d_l1 = H1.fixtures()["L1_pile_order"].deal
    pack = [("step", SELECT), ("call", _to_standard_pack)]
    fx = [Fixture("X_stone_hand_pile_discard_draws", d_l1, play1, _stone_mix_a, _stone_mix_b),
          Fixture("X_all_stone_hand_discard_draws", d_l1, play1, _all_stone_hand_a, _all_stone_hand_b),
          Fixture("X_standard_pack_all_stones", 909409, pack, _pack_stones_a, _pack_stones_b),
          Fixture("X_standard_pack_one_stone", 909409, pack, _pack_mixed_a, _pack_mixed_b)]
    return {f.name: f for f in fx}


EXTRA = ["X_stone_hand_pile_discard_draws", "X_all_stone_hand_discard_draws", "X_standard_pack_all_stones",
         "X_standard_pack_one_stone"]


@pytest.mark.parametrize("version", ["v2", "v1"])
@pytest.mark.parametrize("name", EXTRA)
def test_extra_member_parity(name, version):
    fx = extra_fixtures()[name]
    for which in ("a", "b"):
        p = S.member(_py(version), fx, which)
        if version == "v2":
            check_pieces(_py(version).game, f"{name}:{which}")
            if "discard" in name:            # the v2 discard draws ran, with Stones on the trial boards
                assert p["obs"]["menu_discard"].any() and _py(version).hs._scored, name  # noqa: SLF001
            if "pack" in name:
                assert "pack" in str(_py(version).game.phase)
                assert p["obs"]["pack_card"][:, 11].sum() == 0 and p["obs"]["shop_actions"][:, 43 + 11].sum() == 0
                sa = p["obs"]["shop_actions"]
                stone_rows = sa[:, 43 + 3] == np.float32(6 / 8)      # a PICK row's CARD block holds a Stone
                assert stone_rows.any(), f"{name}: no Stone CARD row in shop_actions"
                assert not sa[stone_rows][:, [43, 44, 45, 51]].any()  # its rank, suit, chips, face flag scrubbed
                if "all_stones" in name:                               # all-Stone pack: one High Card marker, row 0
                    col13 = p["obs"]["pack_card"][:, 13]
                    assert col13.sum() == 1 and col13[0] == 1, col13
        n = S.member(_nat(version), fx, which)
        d = S.diff(p, n)
        assert d == {}, f"{name}:{which} ({version}): python and native differ: {d}"


@pytest.mark.parametrize("name", EXTRA)
def test_extra_pairs(name):
    """v2 pairs identical on both routes; v1 pairs differ (the fixture exercises a leak)."""
    fx = extra_fixtures()[name]
    for route in (_py, _nat):
        assert S.diff(*S.pair(route("v2"), fx)) == {}, f"{name}: v2 pair differs on {route.__name__}"
        assert S.diff(*S.pair(route("v1"), fx)) != {}, f"{name}: v1 pair identical on {route.__name__}"


def test_resume_refuses_a_changed_obs_version():
    """A --resume keeps the run's obs version: v1 by absence in the first manifest, v2 when it was recorded."""
    import train_ppo_baseline as T
    p = T.build_parser()
    a1 = p.parse_args(["--native"])
    a2 = p.parse_args(["--native", "--obs-version", "v2"])
    T.check_resume_obs_version(p, a1, {"args": {}})
    T.check_resume_obs_version(p, a2, {"args": {"obs_version": "v2"}})
    for a, old in ((a2, {"args": {}}), (a1, {"args": {"obs_version": "v2"}})):
        with pytest.raises(SystemExit):
            T.check_resume_obs_version(p, a, old)


ALL_DOWN = {"X_house_first": (909484, [("boss", "bl_house"), ("step", SELECT)]),
            "X_mark_pareidolia_first": (909485, [("boss", "bl_mark"), ("add", "j_pareidolia"), ("step", SELECT)])}


@pytest.mark.parametrize("name", sorted(ALL_DOWN))
def test_all_face_down_first_observation(name):
    """Sol code r1.4: with every hand card face down (gate F), no candidate exists; v2 leaves the score fields 0 (v1
    wrote best -1, below the Box's lower bound) and stays inside the observation space; Python = native."""
    deal, prefix = ALL_DOWN[name]
    fx = Fixture(name, deal, prefix)
    p = S.member(_py("v2"), fx, "a")
    g = _py("v2").game
    assert all(c.face_down for c in g.hand) and len(list(g.hand)) > 0
    hs = p["obs"]["hand_summary"]
    assert not hs[0:26].any() and not hs[46:60].any(), hs[:26]
    space = _py("v2").env.observation_space
    for k, v in p["obs"].items():
        assert space[k].contains(np.asarray(v)) or k in ("global", "hand_card", "pack_card", "shop_actions"), k
    assert space["hand_summary"].contains(hs)
    v1 = S.member(_py("v1"), fx, "a")["obs"]["hand_summary"]
    assert v1[0] < 0                                                   # the v1 behaviour v2 corrects (red evidence)
    n = S.member(_nat("v2"), fx, "a")
    assert S.diff(p, n) == {}, S.diff(p, n)
