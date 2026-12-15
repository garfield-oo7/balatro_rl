"""obs v3 scaffold (S0, `notes/decisions/v3/build_plan.md` sections 2 and 4): shapes, route parity, config plumbing.

- Shapes: the v3 spaces (both routes) are the build plan's 2.1/2.2 table, taken from `scripts/v3_shapes.py` and the
  native twin (`balatro_native._native.v3_shapes()`), which must agree; v1 and v2 spaces are unchanged (literal shapes).
- N2 harness: natural lockstep games (deals 1099000-1099031, a seeded menu driver) on the Python and native routes with
  the v3 flags, every observation key, the table, both masks (`action_masks()` and `info["action_mask"]`), reward,
  terminated, truncated, info and the carried state (engine state hash, table generator, memo, score check, `_scored`,
  RunWrapper's fields including the v3 ones) compared at every step. S1-S3 extend it through `V3_FLAGS`, `lockstep`'s
  `flags` and `driver` arguments.
- The v3 caps: one injected state with 7 jokers and 4 consumables, identical on both routes, rows past v2's caps filled.
- v3 builds on v2: on the native route, a v3 game and a v2 game of the same deal agree on every shared key (joker and
  consumable on v2's rows, v2's shop rows equal to the rows rebuilt from v3's `shop_base`/`shop_refs`, v2's table a
  prefix of v3's (S1 appends RerollBoss / BuyAndUse entries); S2's changes excepted: the discard menu, and
  `global` / `hand_summary` under a gated boss; the `v3` key is filled (S2).
- Plumbing: `reward_mode`, `shop_visit_cap`, `max_steps` reach both routes; bad values and v3 with `shop_swaps` or a
  different action count are refused on both; `set_episode_count` sets the next unseeded deal.
"""
from __future__ import annotations

import functools
import json

import numpy as np
import pytest

pytest.importorskip("jackdaw._core")
bn = pytest.importorskip("balatro_native")

import shop09_support as S  # noqa: E402
import v3_shapes as V  # noqa: E402
from balatro_native import _native  # noqa: E402
from test_shop09_native import _same_obs, _scored_nat, _strict  # noqa: E402

#: a fresh small block (the V3 deal blocks start at 1100000 and are never used in tests)
DEALS = range(1099000, 1099032)
PREFIX = "V3P"
V3_FLAGS = {"honest_menu": True, "discard_menu": True, "actions": V.ACTIONS_V3, "shop_actions": True,
            "obs_version": "v3"}
RUN_FIELDS = ("blinds", "max_ante", "prev_phase", "won", "agent_steps", "credited_slot", "visit_actions", "forced_exits")
PY_RUN_FIELDS = ("_blinds", "_max_ante", "_prev_phase", "_won", "_agent_steps", "_credited_slot", "_visit_actions",
                 "_forced_exits")


def v3_shapes(actions: int = V.ACTIONS_V3) -> dict:
    """The build plan's v3 table (2.1, 2.2) with discard menu and shop rows."""
    mc = V.MAX_COUNTS_V3
    return {"global": (235,), "hand_card": (mc[0], 15), "joker": (mc[1], 15), "consumable": (mc[2], 7),
            "shop_item": (mc[3], 9), "pack_card": (mc[4], 15), "entity_counts": (5,), "hand_summary": (61,),
            "menu": (actions,), "menu_high": (actions,), "menu_hidden": (actions,), "menu_discard": (actions,),
            "menu_discard_ratio": (actions,), "shop_base": V.SHOP_BASE_V3, "shop_cards": V.SHOP_CARDS_V3,
            "shop_refs": (actions, V.SHOP_REF_WIDTH_V3), "v3": (V.D_V3,)}


# ------------------------------------------------------------------------------------------------ the routes
class Py:
    """The evaluation route (`evaluate.make_env`) with the stack's layers named."""

    def __init__(self, **flags):
        from balatro_wrappers import run_wrapper_of
        from evaluate import make_env
        self.env = make_env(seed_prefix=PREFIX, **flags)
        self.rw = run_wrapper_of(self.env)
        self.base = self.rw.env
        self.hs = self.env.env

    def table(self) -> list:
        return [S.fa_tuple(fa) for fa in self.base._action_table]  # noqa: SLF001

    def state(self) -> dict:
        return {"sh": self.base.live_game._g.state_hash(), "rng": S.rng_state_py(self.base._np_rng),  # noqa: SLF001
                "memo": self.hs.memo.value, "score_check": dict(self.hs.score_check),
                "scored": sorted([list(k), [int(v[0]), int(v[1])]] for k, v in self.hs._scored.items()),  # noqa: SLF001
                "run": [getattr(self.rw, f) for f in PY_RUN_FIELDS]}


def nat_state(n) -> dict:
    w = json.loads(n.wrapper_state_json())["wrapper"]
    return {"sh": n.state_hash(), "rng": tuple(n.np_rng_state), "memo": w["memo"].get("value"),
            "score_check": {k: int(v) for k, v in w["score_check"].items()}, "scored": _scored_nat(n),
            "run": [w["run"][f] for f in RUN_FIELDS]}


def menu_choice(rng, mask, table, obs) -> int:
    return S.menu_driver(rng, mask, table, obs)


@functools.lru_cache(maxsize=None)
def lockstep(deal: int, flags: tuple = tuple(V3_FLAGS.items()), driver=menu_choice) -> dict:
    """One whole game on both routes in lockstep (the driver picks from the Python route's observation, mask and table;
    both routes take the same index), everything compared at every observation. Returns what the game reached."""
    from native_env import make_native_env
    fl = dict(flags)
    py = Py(**fl)
    ne = make_native_env(seed_prefix=PREFIX, **fl)
    o_p, i_p = py.env.reset(seed=deal)
    o_n, i_n = ne.reset(seed=deal)
    rng = np.random.default_rng(deal)
    stats = {"steps": 0, "shop": 0, "max_ante": 1, "max_jokers": 0, "max_hand": 0, "end": None, "capped_pack": 0,
             "forced_exits": 0}
    cap = fl.get("shop_visit_cap")
    for t in range(int(fl.get("max_steps", 600)) + 1):
        where = f"deal {deal} step {t}"
        _same_obs(o_p, o_n, where)
        assert _strict(i_p) == _strict(i_n), f"{where}: info differs:\n{i_p}\n{i_n}"
        sp, sn = py.state(), nat_state(ne.native)
        for k in sp:
            assert _strict(sp[k]) == _strict(sn[k]), f"{where}: {k} differs: python {sp[k]} native {sn[k]}"
        tp = py.table()
        assert tp == [[int(x[0]), x[1], x[2]] for x in ne.table_tuples()], f"{where}: tables differ"
        m = np.asarray(py.env.action_masks(), dtype=bool)
        assert np.array_equal(m, ne.action_masks()), f"{where}: masks differ"
        stats["shop"] += int(ne.native.phase in ("shop", "pack_opening"))
        stats["capped_pack"] += int(cap is not None and ne.native.phase == "pack_opening" and sn["run"][6] >= cap)
        stats["forced_exits"] = sn["run"][7]
        stats["max_ante"] = max(stats["max_ante"], int(py.base.live_game.ante))
        stats["max_jokers"] = max(stats["max_jokers"], int(o_p["entity_counts"][1]))
        stats["max_hand"] = max(stats["max_hand"], len(py.base.live_game.hand))
        if stats["end"] is not None:
            break
        a = driver(rng, m, tp, o_p) if m.any() else len(tp)
        o_p, r_p, te_p, tr_p, i_p = py.env.step(a)
        o_n, r_n, te_n, tr_n, i_n = ne.step(a)
        assert (repr(float(r_p)), te_p, tr_p) == (repr(float(r_n)), te_n, tr_n), f"{where}: reward/term/trunc differ"
        stats["steps"] += 1
        if te_p or tr_p:
            stats["end"] = (te_p, tr_p)
            assert "run/blinds_beaten" in i_p, f"{where}: no episode-end info"
    return stats


# ------------------------------------------------------------------------------------------------ shapes
def test_v3_constants_agree_across_routes():
    mc, d, base, cards, ref_width, actions = _native.v3_shapes()
    assert (tuple(mc), d, tuple(base), tuple(cards), ref_width, actions) == (
        V.MAX_COUNTS_V3, V.D_V3, V.SHOP_BASE_V3, V.SHOP_CARDS_V3, V.SHOP_REF_WIDTH_V3, V.ACTIONS_V3)
    assert int(_native.OBS_V3_VERSION) >= 1


def _space_shapes(space) -> dict:
    return {k: tuple(s.shape) for k, s in space.spaces.items()}


def test_v3_spaces_both_routes():
    from evaluate import make_env
    from native_env import make_native_env
    want = v3_shapes()
    py, ne = make_env(**V3_FLAGS), make_native_env(**V3_FLAGS)
    assert _space_shapes(py.observation_space) == want
    assert _space_shapes(ne.observation_space) == want
    for space in (py.observation_space, ne.observation_space):
        assert space["entity_counts"].high.tolist() == list(V.MAX_COUNTS_V3)
        assert "shop_actions" not in space.spaces and space["shop_refs"].dtype == np.float32
    assert py.action_space.n == ne.action_space.n == V.ACTIONS_V3
    obs, _ = ne.reset(seed=DEALS[0])
    assert {k: v.shape for k, v in obs.items()} == want
    assert all(ne.observation_space[k].dtype == v.dtype for k, v in obs.items())


#: v1/v2 base shapes as they were before v3 (literal, not derived from the code under test)
OLD = {"global": (235,), "hand_card": (8, 15), "joker": (5, 15), "consumable": (2, 7), "shop_item": (10, 9),
       "pack_card": (5, 15), "entity_counts": (5,), "hand_summary": (61,)}


@pytest.mark.parametrize("version", ["v1", "v2"])
@pytest.mark.parametrize("flags", [{"honest_menu": True},
                                   {"honest_menu": True, "discard_menu": True, "actions": 640, "shop_actions": True},
                                   {"honest_menu": True, "discard_menu": True, "actions": 640, "shop_actions": True,
                                    "shop_cap": 48}],
                         ids=["run07", "shop03", "shop03-cap48"])
def test_v1_v2_spaces_unchanged(version, flags):
    from evaluate import make_env
    from native_env import make_native_env
    kw = {} if version == "v1" else {"obs_version": version}
    a = flags.get("actions", 500)
    want = dict(OLD, menu=(a,), menu_high=(a,), menu_hidden=(a,))
    if flags.get("discard_menu"):
        want.update(menu_discard=(a,), menu_discard_ratio=(a,))
    if flags.get("shop_actions"):
        want["shop_actions"] = (flags.get("shop_cap", 32), 62)
    for env in (make_env(**flags, **kw), make_native_env(**flags, **kw)):
        assert _space_shapes(env.observation_space) == want
        assert env.observation_space["entity_counts"].high.tolist() == [8, 5, 2, 10, 5]
        assert all(s.dtype == np.float32 for s in env.observation_space.spaces.values())
    ne = make_native_env(**flags, **kw)
    obs, _ = ne.reset(seed=DEALS[0])
    assert {k: v.shape for k, v in obs.items()} == want


# ------------------------------------------------------------------------------------------------ N2 harness
@pytest.mark.parametrize("deal", DEALS)
def test_v3_natural_lockstep(deal):
    s = lockstep(deal)
    assert s["steps"] > 0 and s["end"] is not None, s


def test_v3_lockstep_totals():
    """The natural games together reach shops and a later ante."""
    tot = {"steps": 0, "shop": 0, "max_ante": 0}
    for deal in DEALS:
        s = lockstep(deal)
        tot["steps"] += s["steps"]
        tot["shop"] += s["shop"]
        tot["max_ante"] = max(tot["max_ante"], s["max_ante"])
    assert tot["steps"] > 300 and tot["shop"] > 50 and tot["max_ante"] >= 2, tot


S3_FLAGS = dict(V3_FLAGS, reward_mode="v3", shop_visit_cap=30, max_steps=1000)


@pytest.mark.parametrize("deal", DEALS[:8])
def test_v3_lockstep_with_s3_flags(deal):
    """S3's episode rules (v3 reward, visit cap 30, max_steps 1000): rewards, flags, info (run/forced_exits) and the
    RunWrapper fields (credited_slot, visit_actions, forced_exits) equal on both routes at every step."""
    s = lockstep(deal, tuple(S3_FLAGS.items()))
    assert s["end"] is not None


def shop_heavy(rng, mask, table, obs) -> int:
    """menu_driver, except in a shop or pack it stays (any legal non-exit move) while it can: visits reach the cap."""
    legal = np.flatnonzero(mask)
    if any(t in (6, 7) for t, _, _ in table):                    # NextRound (shop) or SkipPack (pack) in the table
        stay = [int(i) for i in legal if table[i][0] not in (6, 7)]
        if stay:
            return int(rng.choice(stay))
    return menu_choice(rng, mask, table, obs)


def test_v3_lockstep_cap_binds():
    """A small cap (3) and a driver that lingers in shops: forced exits happen, a pack is open inside a capped visit
    (only SkipPack legal), and both routes stay in lockstep through them."""
    flags = tuple(dict(S3_FLAGS, shop_visit_cap=3).items())
    tot = {"forced_exits": 0, "capped_pack": 0, "steps": 0}
    for deal in DEALS:
        s = lockstep(deal, flags, shop_heavy)
        assert s["end"] is not None
        for k in tot:
            tot[k] += s[k]
    assert tot["forced_exits"] >= 10 and tot["capped_pack"] >= 3, tot      # 21 and 6 at S3


def test_v3_lockstep_legacy_reward_with_cap():
    """Ablation A's episode rules (legacy reward, visit cap): both routes in lockstep through forced exits."""
    flags = tuple(dict(S3_FLAGS, reward_mode="legacy", shop_visit_cap=3).items())
    forced = sum(lockstep(deal, flags, shop_heavy)["forced_exits"] for deal in DEALS[:16])
    assert forced >= 3, forced


# ------------------------------------------------------------------------------------------------ the v3 caps
class PyV3(S.PyRoute):
    """shop09_support's Python route (inject, table, mask) built with the v3 flags (or `flags`, e.g. `hand_cap=16`)."""

    def __init__(self, flags: dict = V3_FLAGS):
        p = Py(**flags)
        self.version, self.env, self.rw, self.base, self.hs, self.sw = "v3", p.env, p.rw, p.base, p.hs, p.env


class NatV3(S.NatRoute):
    """shop09_support's native route built with the v3 flags (or `flags`; its companion set by the caller)."""

    def __init__(self, flags: dict = V3_FLAGS):
        from native_env import make_native_env
        self.version, self.syncs, self.py = "v3", 0, None
        self.env = make_native_env(seed_prefix=PREFIX, **flags)
        self.nat = self.env.native


JOKERS = ["j_joker", "j_greedy_joker", "j_lusty_joker", "j_wrathful_joker", "j_gluttenous_joker", "j_jolly",
          "j_zany"]
CONSUMABLES = ["c_mercury", "c_venus", "c_fool", "c_magician"]


def test_v3_caps_injected_state_parity():
    """7 jokers and 4 consumables (above v2's 5 and 2): both routes give the same observation, table and mask, and the
    rows past v2's caps are filled (the wheel's own encoder rows on the Python route)."""
    py, nat = PyV3(), NatV3()
    nat.py = py
    py.reset(DEALS[0])
    nat.env.reset(seed=DEALS[0])
    g = py.game._g  # noqa: SLF001
    for k in JOKERS:
        g.debug_add(k, None, None, None)
    for k in CONSUMABLES:
        g.debug_add(k, None, None, None)
    text = g.snapshot()
    assert len(S.area(json.loads(text), "jokers")) == 7 and len(S.area(json.loads(text), "consumables")) == 4
    o_p, o_n = py.inject(text), nat.inject(text)
    _same_obs(o_p, o_n, "injected 7 jokers, 4 consumables")
    assert py.table() == nat.table() and np.array_equal(py.mask(), nat.mask())
    assert o_n["entity_counts"].tolist()[1:3] == [7.0, 4.0]
    assert np.abs(o_n["joker"][5:7]).sum() > 0 and not o_n["joker"][7:].any()
    assert np.abs(o_n["consumable"][2:4]).sum() > 0


# ------------------------------------------------------------------------------------------------ v3 builds on v2
def rebuilt_rows(obs: dict, n: int) -> np.ndarray:
    """The first `n` actions' 62-column rows rebuilt from the v3 keys (build plan 2.2): `shop_base[base]` columns 0-61
    with NCARDS = targets / 5; zeros where the ref is absent."""
    out = np.zeros((n, 62), dtype=np.float32)
    for i, ref in enumerate(obs["shop_refs"][:n].astype(int)):
        if ref[0]:
            out[i] = obs["shop_base"][ref[0] - 1, :62]
            out[i, 60] = np.float32(np.count_nonzero(ref[1:]) / 5)
    return out


@pytest.mark.parametrize("deal", DEALS[:3])
def test_v3_is_v2_plus_shapes_native(deal):
    from native_env import make_native_env
    v2 = make_native_env(seed_prefix=PREFIX, **dict(V3_FLAGS, obs_version="v2"))
    v3 = make_native_env(seed_prefix=PREFIX, **V3_FLAGS)
    o2, _ = v2.reset(seed=deal)
    o3, _ = v3.reset(seed=deal)
    rng = np.random.default_rng(deal)
    for t in range(600):
        blind = json.loads(v3.native.snapshot()).get("blind") or {}
        gated = blind.get("key") in ("bl_wheel", "bl_house", "bl_mark", "bl_fish")
        n = len(v2.table_tuples())          # S1: v3's table is v2's plus RerollBoss / BuyAndUse entries at the end
        for k in o2:
            if k in ("menu_discard", "menu_discard_ratio"):
                continue                  # S2: v3 gates the discard menu on the live discards_left, not v2's memo
            if gated and k in ("global", "hand_summary"):
                continue                  # S2: v3 keys the gate on hidden cards actually present (build plan 2.3)
            if k == "joker":
                assert np.array_equal(o2[k], o3[k][:5]) and not o3[k][5:].any(), f"step {t}: {k}"
            elif k == "consumable":
                assert np.array_equal(o2[k], o3[k][:2]) and not o3[k][2:].any(), f"step {t}: {k}"
            elif k == "shop_actions":     # v3 stores the rows as references (S1): v2's rows rebuilt from them
                assert np.array_equal(o2[k][:n], rebuilt_rows(o3, min(n, 32))), f"step {t}: {k}"
            else:
                assert np.array_equal(o2[k], o3[k]), f"step {t}: {k}"
        assert o3["v3"].any()             # S2 fills the `v3` key (the ante's boss is always set)
        assert v3.table_tuples()[:n] == v2.table_tuples() and {e[0] for e in v3.table_tuples()[n:]} <= {21, 22}
        assert np.array_equal(v2.action_masks()[:n], v3.action_masks()[:n])
        m = v2.action_masks()
        a = S.menu_driver(rng, m, v2.table_tuples(), o2) if m.any() else len(v2.table_tuples())
        o2, r2, te2, tr2, _ = v2.step(a)
        o3, r3, te3, tr3, _ = v3.step(a)
        assert (r2, te2, tr2) == (r3, te3, tr3)
        if te2 or tr2:
            break


# ------------------------------------------------------------------------------------------------ plumbing
def test_config_fields_reach_both_routes():
    from balatro_wrappers import run_wrapper_of
    from evaluate import make_env
    from native_env import NativeEnv
    from native_vec_env import NativeVecEnv, make_native_vec_env
    flags = dict(V3_FLAGS, reward_mode="v3", shop_visit_cap=30, max_steps=1000)
    ne = NativeEnv(**flags)
    assert (ne.native.obs_version, ne.native.reward_mode, ne.native.shop_visit_cap) == ("v3", "v3", 30)
    rw = run_wrapper_of(make_env(**flags))
    assert (rw.reward_mode, rw.shop_visit_cap, rw.env.obs_version) == ("v3", 30, "v3")
    assert rw.env._inner._max_steps == 1000  # noqa: SLF001
    v = NativeVecEnv(["A", "B"], threads=1, **flags)
    assert [(v._vec.reward_mode(i), v._vec.shop_visit_cap(i), v.max_steps_of(i)) for i in range(2)] == [("v3", 30, 1000)] * 2  # noqa: SLF001
    assert [s._env.obs_version for s in v.envs] == ["v3", "v3"]  # noqa: SLF001
    v.close()
    w = make_native_vec_env(2, **flags)
    assert [w._vec.obs_version(i) for i in range(2)] == ["v3", "v3"]  # noqa: SLF001
    w.close()
    d = NativeEnv(honest_menu=True)
    assert (d.native.obs_version, d.native.reward_mode, d.native.shop_visit_cap) == ("v1", "legacy", None)
    rw = run_wrapper_of(make_env(honest_menu=True))
    assert (rw.reward_mode, rw.shop_visit_cap) == ("legacy", None)
    rw.reset(seed=DEALS[0])
    assert (rw._credited_slot, rw._visit_actions, rw._forced_exits) == (0, 0, 0)  # noqa: SLF001


def test_bad_config_refused_on_both_routes():
    from evaluate import make_env
    from native_env import NativeEnv
    bad = [({"obs_version": "v4"}, "obs_version"), ({"reward_mode": "shaped"}, "reward_mode"),
           ({"shop_visit_cap": 0}, "shop_visit_cap"), ({"obs_version": "v3", "shop_swaps": True}, "shop_swaps"),
           ({"obs_version": "v3", "actions": V.ACTIONS_V3 + 1}, "actions")]
    base = {"honest_menu": True, "discard_menu": True, "actions": V.ACTIONS_V3, "shop_actions": True}
    for kw, what in bad:
        for make in (make_env, NativeEnv):
            with pytest.raises(ValueError, match=what):
                make(**dict(base, **kw))
    for kw, what in bad[:3] + bad[4:]:
        args = dict(base, **kw)
        with pytest.raises(ValueError, match=what):
            _native.NativeEnv("X", args["actions"], 600, True, True, 6, None, True, None, False,
                              args.get("obs_version", "v1"), args.get("reward_mode", "legacy"), args.get("shop_visit_cap"))
    with pytest.raises(ValueError, match="shop_swaps"):
        _native.NativeVecEnv(["x"], V.ACTIONS_V3, 600, True, True, 6, 1, None, True, None, True, "v3")


def test_set_episode_count():
    from native_env import NativeEnv
    from native_vec_env import NativeVecEnv
    e = NativeEnv(seed_prefix="EC", **V3_FLAGS)
    e.native.episode_count = 41
    e.reset()
    assert (e.native.game_seed, e.native.episode_count) == ("EC_41", 42)
    v = NativeVecEnv(["EA", "EB"], threads=1, max_steps=5, **{k: x for k, x in V3_FLAGS.items()})
    v.set_episode_count(1, 7)
    v.reset()
    assert [v.game_seed_of(i) for i in range(2)] == ["EA_0", "EB_7"]
    assert [s.episode_count for s in v.envs] == [1, 8]
    v.envs[0].episode_count = 100                 # the slot's setter (SB3 set_attr path)
    for _ in range(5):                            # max_steps 5: env 0 truncates and autoresets onto EA_100
        m = v.action_masks()
        v.step(np.array([int(np.flatnonzero(m[i])[0]) for i in range(2)]))
    assert v.game_seed_of(0) == "EA_100"
    v.close()
