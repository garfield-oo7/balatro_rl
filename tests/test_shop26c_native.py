"""shop26 Stage C W1 acceptance tests T1, T2, T3, T4, T5, T6 (record mode and trainer flags), T7, T9 (`stageC_prereg.md`
section 3, each a launch blocker; build design `shop26/stageC/build/design.md` W1). T6's golden records of the native
env (flag off, base module against the W1 module) are `stageC/build/golden_w1.py`, a two-module run outside pytest.

**Routes.** The training route is `joker_order_layer.JokerOrderLayer(NativeVecEnv)` at the shop19 F flags (obs v2,
discard menu, 640 actions, shop rows, 600 steps). The evaluation route is `evaluate.make_env` at the same flags
(`shop09_support.PyRoute("v2")`) with the AO exit of `rust_scripted_shop.py:2128-2142` at AO1's scope: at a sampled
NextRound in a shop with `jor.in_scope(..., ANTES_AO1)`, `jor.fire`, then NextRound re-resolved with
`jor.next_round_index` when it swapped (`Py.step` below; W3 wires `ao_antes` into the route itself).

**Cap semantics (checked before T2/T5).** Both routes cap the base env's own step counter: native `BaseEnv.step_count`
against `BaseEnv.max_steps` (`env.rs` `step`: `truncated = step_count >= max_steps`), Python
`BalatroEnvironment._step_count` against `_max_steps`; neither route sets RunWrapper's `max_agent_steps`
(`evaluate.make_env`, the native vector). A scripted step adds one to both the counter and the cap (`play_moves`:
`inner._max_steps += 1`; native `step_scripted`: `base.max_steps += 1`), so the remaining budget `max_steps -
step_count` means the same on both routes and a scripted step leaves it unchanged.

**States.** Each test plays deal 926004 in lockstep on every route to its first shop (`menu_driver`, pinned: 4 steps),
then installs a saved Stage B shop state (`tests/fixtures/shop26c_boards.json.gz`, 18 snapshots from
`jobs/shop26/run/out/*/side/`, each with its source) by `replace_state` on both routes (`PyRoute.inject`,
`NativeVecEnv.inject_snapshot_of`), with the table generator as it is. Both routes must then be equal (hash, table
generator, table, mask, observation, counters) before the transition under test.
"""
from __future__ import annotations

import copy
import functools
import gzip
import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

pytest.importorskip("jackdaw._core")
bn = pytest.importorskip("balatro_native")
from balatro_native import _native  # noqa: E402

if not hasattr(_native.NativeVecEnv, "step_one_scripted"):
    pytest.skip("the balatro_native module predates shop26 Stage C W1 (no step_one_scripted): rebuild it",
                allow_module_level=True)

import joker_order_layer as jol  # noqa: E402
import joker_order_rule as jor  # noqa: E402
import rust_shop_state as rs3  # noqa: E402
import shop09_support as S  # noqa: E402
from jackdaw.core.game import _from_json, _to_json  # noqa: E402
from native_vec_env import NativeVecEnv  # noqa: E402

FLAGS = dict(honest_menu=True, discard_menu=True, actions=640, shop_actions=True, obs_version="v2")
SHOP_DEAL = 926004                      # menu_driver reaches its first shop in 4 steps (asserted)
NEXT_ROUND, SELECT, SWAP_L, SWAP_R, SORT_RANK, SELL_JOKER, REROLL = 6, 2, 15, 16, 19, 9, 5
BOARDS = json.load(gzip.open(ROOT / "tests/fixtures/shop26c_boards.json.gz"))
MOVING = sorted(k for k, b in BOARDS.items() if b["moves"] > 0)


def board_text(name: str, **game: object) -> str:
    """The saved snapshot as `replace_state` text, with optional `game` field edits (e.g. dollars, hand_size)."""
    d = copy.deepcopy(BOARDS[name]["d"])
    d["game"].update(game)
    return json.dumps(_to_json(d))


def make_vec(n: int, tag: str, max_steps: int = 600) -> NativeVecEnv:
    return NativeVecEnv([f"S26C{tag}x{i}" for i in range(n)], threads=1, rng_seeds=[7 + i for i in range(n)],
                        max_steps=max_steps, **FLAGS)


def row(obs: dict, i: int) -> dict:
    return {k: np.asarray(v[i]) for k, v in obs.items()}


def table_list(vec: NativeVecEnv, i: int) -> list:
    return [[int(t), None if e is None else int(e), None if c is None else [int(x) for x in c]] for t, e, c in vec.table_of(i)]


def index_of(vec: NativeVecEnv, i: int, t: int, e: int | None = None) -> int:
    idx = [k for k, x in enumerate(vec.table_of(i)) if x[0] == t and (e is None or x[1] == e)]
    assert len(idx) == 1, (t, e, idx)
    return idx[0]


def nat_counters(vec: NativeVecEnv, i: int) -> dict:
    ws = json.loads(vec._vec.wrapper_state_json(i))  # noqa: SLF001
    run = ws["wrapper"]["run"]
    return {"step_count": ws["base"]["step_count"], "max_steps": vec.max_steps_of(i), "agent_steps": run["agent_steps"],
            "action_counts": dict(run["action_counts"]), "blinds": run["blinds"], "max_ante": run["max_ante"],
            "prev_phase": run["prev_phase"]}


def board_sids(vec: NativeVecEnv, i: int) -> list[int]:
    return [int(c["sort_id"]) for c in jol.snapshot_of(vec, i)["areas"]["jokers"]]


class Py:
    """The evaluation route at the F flags, with the AO exit at AO1's scope (module docstring)."""

    def __init__(self) -> None:
        self.r = S.PyRoute("v2")

    def counters(self) -> dict:
        inner, rw = self.r.base._inner, self.r.rw  # noqa: SLF001
        return {"step_count": inner._step_count, "max_steps": inner._max_steps, "agent_steps": rw._agent_steps,  # noqa: SLF001
                "action_counts": dict(rw._action_counts), "blinds": rw._blinds, "max_ante": rw._max_ante,  # noqa: SLF001
                "prev_phase": rw._prev_phase}  # noqa: SLF001

    def step(self, a: int):
        rw, env = self.r.rw, self.r.env
        table, fired = rw.action_table, None
        if rw.cache.phase == "shop" and a < len(table) and int(table[a].action_type) == NEXT_ROUND:
            snap = rs3.snapshot_of(rw.cache)
            if jor.in_scope("shop", snap.d, jor.ANTES_AO1):
                fired = jor.fire(env, rw, SHOP_DEAL, 0, 0)
                if fired.swaps:
                    a = jor.next_round_index(rw.action_table, env.action_masks())
        return env.step(a), fired


def assert_same(py: Py, vec: NativeVecEnv, i: int, obs_py: dict, obs_nat: dict, where: str) -> None:
    """Both routes in the same state: game hash, table generator, table, mask, observation, counters."""
    assert py.r.game._g.state_hash() == vec._vec.state_hash(i), f"{where}: state hash"  # noqa: SLF001
    assert tuple(vec._vec.np_rng_state(i)) == S.rng_state_py(py.r.base._np_rng), f"{where}: table generator"  # noqa: SLF001
    assert py.r.table() == table_list(vec, i), f"{where}: table"
    assert np.array_equal(py.r.mask(), vec.mask_of(i)), f"{where}: mask"
    assert sorted(obs_py) == sorted(obs_nat), where
    for k in obs_py:
        x, y = np.asarray(obs_py[k]), np.asarray(obs_nat[k])
        assert x.dtype == y.dtype and x.shape == y.shape and x.tobytes() == y.tobytes(), f"{where}: obs {k}"
    assert py.counters() == nat_counters(vec, i), f"{where}: counters"


def to_shop(py: Py | None, vecs: list[tuple[NativeVecEnv, int]]) -> dict:
    """Play SHOP_DEAL to its first shop on every route (each vector env already reset to SHOP_DEAL); returns the
    Python observation (or the first vector env's when there is no Python route)."""
    rng = np.random.default_rng(SHOP_DEAL)
    vec0, i0 = vecs[0]
    obs = py.r.reset(SHOP_DEAL)[0] if py is not None else {"menu": np.zeros(640, np.float32)}   # blind select: no play
    n = 0
    while vec0.phase_of(i0) != "shop":
        m, t = vec0.mask_of(i0), table_list(vec0, i0)
        if py is not None:
            assert np.array_equal(py.r.mask(), m) and py.r.table() == t
        a = S.menu_driver(rng, m, t, obs)
        steps = [vec.step_one_arrays(i, a) for vec, i in vecs]
        assert not any(te or tr for _, _, te, tr, _ in steps)
        obs = py.r.env.step(a)[0] if py is not None else steps[0][0]
        n += 1
        assert n <= 4, "deal 926004 no longer reaches its first shop in 4 menu_driver steps"
    return obs


def inject(py: Py | None, vecs: list[tuple[NativeVecEnv, int]], text: str) -> dict:
    out = py.r.inject(text, table_seed=None) if py is not None else None
    for vec, i in vecs:
        o = vec.inject_snapshot_of(i, text)
        if py is not None:
            assert_same(py, vec, i, out, o, "after the injection")
        out = out if py is not None else o
    return out


def install(py: Py | None, vecs: list[tuple[NativeVecEnv, int]], text: str) -> dict:
    """`inject`, one agent step that stays in the shop on every route (SwapJokersLeft 1, else Reroll, else selling
    joker 0), `inject` again. The injection leaves RunWrapper's fields as they were (`NativeEnv::inject_snapshot`,
    `PyRoute.inject`), so a board of a later ante would pay the ante reward at its first step; the agent step takes it
    on every route alike, and the second injection restores the board."""
    inject(py, vecs, text)
    vec, i = vecs[0]
    table = [(x[0], x[1]) for x in vec.table_of(i)]
    a = next(k for want in ((SWAP_L, 1), (REROLL, None), (SELL_JOKER, 0)) for k, x in enumerate(table) if x == want)
    if py is not None:
        py.r.env.step(a)
    for vec, i in vecs:
        vec.step_one_arrays(i, a)
    return inject(py, vecs, text)


def burn_hand(vec: NativeVecEnv, i: int, until: int) -> None:
    """Agent steps on env i alone until its step counter reaches `until`: SelectBlind, then SortHandRank (always in
    the base mask in hand play, no effect on the game's progress)."""
    if vec.phase_of(i) == "blind_select":
        vec.step_one_arrays(i, index_of(vec, i, SELECT))
    while vec._vec.step_count(i) < until:  # noqa: SLF001
        _, _, te, tr, _ = vec.step_one_arrays(i, index_of(vec, i, SORT_RANK))
        assert not (te or tr)


# ------------------------------------------------------------------------------------------------------ T5 / T1
@functools.lru_cache(maxsize=None)
def exit_scenario(name: str, hand_size: int | None) -> dict:
    """One joint vector step: env 0 takes a sampled NextRound at the saved board `name` (AO1 fires), env 1 ends its
    episode at the step cap in the same step. Routes: the layer vector L, a plain twin vector V (same seeds, same
    actions: NextRound alone for env 0, the normal finish for env 1), the evaluation route for env 0. Then env 0
    continues on L and on the evaluation route until the table generator has drawn."""
    L = jol.JokerOrderLayer(make_vec(2, "L"), "ao1")
    V = make_vec(2, "L")
    py = Py()
    L.seed(SHOP_DEAL)
    V.seed(SHOP_DEAL)
    L.reset()
    V.reset()
    to_shop(py, [(L.venv, 0), (V, 0)])
    text = board_text(name, **({} if hand_size is None else {"hand_size": hand_size}))
    obs_py = install(py, [(L.venv, 0), (V, 0)], text)
    for vec in (L.venv, V):
        burn_hand(vec, 1, 599)
    d0 = jol.snapshot_of(L.venv, 0)
    dec = jor.decide(d0)
    before = board_sids(L.venv, 0)
    nr = index_of(L.venv, 0, NEXT_ROUND)
    sort1 = index_of(L.venv, 1, SORT_RANK)
    pre = {"L": nat_counters(L.venv, 0), "py": py.counters(), "V1": nat_counters(V, 1), "L1": nat_counters(L.venv, 1)}
    acts = np.array([nr, sort1])
    L.step_async(acts)
    obs_L, r_L, d_L, i_L = L.step_wait()
    obs_V, r_V, d_V, i_V = V.step(acts.copy())
    (o_py, r_py, te_py, tr_py, info_py), fired = py.step(nr)
    out = {"dec": dec, "before": before, "after": board_sids(L.venv, 0), "pre": pre, "acts": acts,
           "L": (obs_L, r_L, d_L, i_L), "V": (obs_V, r_V, d_V, i_V), "py": (o_py, r_py, te_py, tr_py, info_py),
           "fired": fired, "L_counters": nat_counters(L.venv, 0), "V_counters": nat_counters(V, 0),
           "py_counters": py.counters(), "counts0": dict(L._counts[0]), "obs_py_before": obs_py}  # noqa: SLF001
    assert_same(py, L.venv, 0, o_py, row(obs_L, 0), "after the exit")
    out["L1_state"] = (L.venv._vec.state_hash(1), tuple(L.venv._vec.np_rng_state(1)))  # noqa: SLF001
    out["V1_state"] = (V._vec.state_hash(1), tuple(V._vec.np_rng_state(1)))  # noqa: SLF001
    out["V1_reset_info"], out["L1_reset_info"] = V.reset_infos[1], L.venv.reset_infos[1]
    # the continuation: SelectBlind when legal, else menu_driver, on env 0 of both routes; env 1 plays its first
    # legal action
    rng = np.random.default_rng(SHOP_DEAL + 1)
    rng0, draws, steps, obs = tuple(L.venv._vec.np_rng_state(0)), 0, 0, o_py  # noqa: SLF001
    while steps < 60 and not (draws and steps >= 8):
        m, t = py.r.mask(), py.r.table()
        sel = [k for k in np.flatnonzero(m) if t[k][0] == SELECT]     # play the next blind (the hand draws)
        a = int(sel[0]) if sel else S.menu_driver(rng, m, t, obs)
        L.step_async(np.array([a, int(np.flatnonzero(L.venv.mask_of(1))[0])]))
        obs_L, _, d_L2, _ = L.step_wait()
        (obs, r1, te1, tr1, _), _ = py.step(a)
        steps += 1
        if te1 or tr1:
            assert d_L2[0]
            break
        assert_same(py, L.venv, 0, obs, row(obs_L, 0), f"continuation step {steps}")
        state = tuple(L.venv._vec.np_rng_state(0))  # noqa: SLF001
        draws += int(state != rng0)
        rng0 = state
    out["draws"], out["steps"] = draws, steps
    L.close()
    V.close()
    return out


T5_BOARDS = [("a1_copier_3moves", 9), ("a38_plain_moves", None), ("a38_copier_multi", 10)]


def test_t1_no_step_penalty():
    """T1: on a nonterminal shop exit, reorder + NextRound returns exactly NextRound alone's reward (the plain twin)
    and the evaluation route's reward."""
    for name, hs in T5_BOARDS:
        x = exit_scenario(name, hs)
        assert x["dec"].moves, f"{name}: AO1 must move this board"
        assert not x["L"][2][0] and not x["V"][2][0] and not (x["py"][2] or x["py"][3])
        assert x["L"][1][0] == x["V"][1][0] == np.float32(x["py"][1]) == np.float32(-0.02), name


#: T4 pins: the native reward unit (`obscompat.rs` reward tables and the reward terms of `after_step_from`) and the
#: evaluation route's `RunWrapper.step` (its reward). Taken at the pre-Stage-C base 9db93b3e6; re-pinned deliberately at
#: v3 S3 (build plan 2.5), which moved the R_* constants into one table per mode (legacy values unchanged) and added the
#: v3 ladder, the visit counter's reset and the AO-free visit count. Legacy rewards are unchanged: golden_v12 (natural
#: games on both routes, v1/v2 legacy, per-step reward bytes) is identical to c9893ee78's output (sha256 36003d0b...).
REWARD_UNIT_SHA256 = "cd97822960a92f6c3be5c3a6f9e0bcfc005b0419654f2caa228525105357297d"
#: Re-pinned 15 Dec 2026 (v3.1 integration): bd5fff26 (owner, 13 Dec: a dead end is a loss under the v3 reward) changed
#: RunWrapper.step's dead-end branch for reward v3 only and left this pin stale; legacy behaviour unchanged.
RUNWRAPPER_STEP_SHA256 = "7682f7125c8ab5b1bc50f313d34c5a23711f66bb08b2f2bd30fb835d79ae6081"


def reward_unit(src: str) -> str:
    """The reward tables (legacy and v3) and the reward terms (blind, ante, win/loss, truncation) of the step's reward."""
    consts = src[src.index("pub const REWARD_LEGACY"):src.index("\n\n", src.index("pub const REWARD_V3"))]
    i = src.index('if self.prev_phase == "selecting_hand"', src.index("fn after_step_from("))
    return consts + "\n" + src[i:src.index("Ok((reward, terminated, truncated))", i)]


def test_t4_reward_code_unchanged():
    """T4, the code half (prereg section 3; Sol code review r1 finding 5): no new reward term. The native reward unit
    is pinned (re-pinned at v3 S3, see the pins), its only two callers start from the mode's step term (an agent step)
    and 0.0 (a scripted step, as the evaluation route's `scripted`), and the evaluation route's RunWrapper.step is
    pinned."""
    import hashlib
    import inspect
    import re

    import balatro_wrappers as bw
    src = (ROOT / "native/crates/balatro_native/src/obscompat.rs").read_text()
    assert hashlib.sha256(reward_unit(src).encode()).hexdigest() == REWARD_UNIT_SHA256
    assert sorted(re.findall(r"self\.after_step_from\(([^,]+),", src)) == ["0.0", "rules.reward.table().step"]
    assert hashlib.sha256(inspect.getsource(bw.RunWrapper.step).encode()).hexdigest() == RUNWRAPPER_STEP_SHA256


def test_t4_reward_trace_with_the_layer_on():
    """T4, the behaviour half (Sol code review r1 finding 5). Covers: the training route with the layer on
    (`JokerOrderLayer` mode ao1, the trainer's `--joker-layer ao1`) against the evaluation route (`Py`, the AO exit at
    AO1's scope), lockstep on T5's Ante 1 copier board (`a1_copier_3moves`, hand size 9): the AO1 exit (three scripted
    moves, then NextRound), then continued play (SelectBlind when legal, else `menu_driver`) to the episode end. At
    every step env 0's reward equals the evaluation route's and the whole state is equal (`assert_same`). Reference
    trace (18 steps): step 0 the exit (three moves, R_STEP alone), step 3 the Ante 1 Boss beaten (R_STEP + R_BLIND +
    R_ANTE = 1.98), step 17 the loss (R_STEP + R_LOSS = -1.02), every other step R_STEP. Does not cover: Antes 3-8
    rewards after an exit (T1 and T5 cover those exits), truncation at the cap (T2), the dead-end reward, or a win
    (R_WIN), which this board does not reach."""
    L = jol.JokerOrderLayer(make_vec(2, "T4"), "ao1")
    py = Py()
    L.seed(SHOP_DEAL)
    L.reset()
    to_shop(py, [(L.venv, 0)])
    obs = install(py, [(L.venv, 0)], board_text("a1_copier_3moves", hand_size=9))
    dec = jor.decide(jol.snapshot_of(L.venv, 0))
    assert len(dec.moves) == 3
    rng = np.random.default_rng(SHOP_DEAL + 4)
    trace, a, done = [], index_of(L.venv, 0, NEXT_ROUND), False
    for step in range(600):
        L.step_async(np.array([a, int(np.flatnonzero(L.venv.mask_of(1))[0])]))
        obs_L, r_L, d_L, i_L = L.step_wait()
        (obs, r_py, te, tr, _), fired = py.step(a)
        assert np.float32(r_py) == r_L[0], (step, r_py, r_L[0])
        assert bool(d_L[0]) == (te or tr), step
        trace.append((step, float(r_py), fired is not None and fired.swaps))
        if te or tr:
            done = True
            break
        assert_same(py, L.venv, 0, obs, row(obs_L, 0), f"T4 step {step}")
        m, t = py.r.mask(), py.r.table()
        sel = [k for k in np.flatnonzero(m) if t[k][0] == SELECT]
        a = int(sel[0]) if sel else S.menu_driver(rng, m, t, obs)
    L.close()
    assert trace[0][2] == 3 and trace[0][1] == pytest.approx(-0.02)            # the exit: 3 moves, NextRound's reward
    assert done and te and not tr                                               # the episode ends: a loss
    # the reference trace (both routes): every other step pays R_STEP alone
    assert [(s, round(r, 6)) for s, r, _ in trace if abs(r + 0.02) > 1e-9] == [(3, 1.98), (17, -1.02)]


@pytest.mark.parametrize("name,hand_size", T5_BOARDS)
def test_t5_same_as_evaluation(name, hand_size):
    """T5: the whole transition equals the evaluation route on the same live state (game hash, observation with shop
    rows, table, mask, reward, counters and info), on an Ante 1 copier board AO1 moves (3 swaps) and Ante 3-8 boards; a
    second env ends its episode normally in the same vector step; then the two routes stay equal through the next
    table that draws from the table generator."""
    x = exit_scenario(name, hand_size)
    dec, fired = x["dec"], x["fired"]
    assert BOARDS[name]["ante"] == 1 or 3 <= BOARDS[name]["ante"] <= 8
    # the firing: the same decision and moves on both routes, the settled order equals AO1's target, and it changed
    assert fired is not None and fired.swaps == len(dec.moves) == x["counts0"]["swaps"] > 0
    assert x["after"] == dec.target_sids != x["before"]
    assert x["counts0"]["exits"] == x["counts0"]["firings"] == x["counts0"]["changing"] == 1
    copier = int(any(k in BOARDS[name]["jokers"].split() for k in jor.COPIERS))
    assert x["counts0"]["exits_holding_copier"] == x["counts0"]["game_held_copier"] == copier
    # env 0 equal to the evaluation route (assert_same ran on hash, generator, table, mask, obs, counters); info:
    info_L = {k: v for k, v in x["L"][3][0].items() if k != "TimeLimit.truncated"}
    info_py = x["py"][4]
    assert sorted(info_L) == sorted(info_py)
    for k in info_L:
        assert np.array_equal(np.asarray(info_L[k]), np.asarray(info_py[k])), k
    # counters: agent steps and action counts as NextRound alone; the engine counter and the cap both + swaps
    k = len(dec.moves)
    L, V = x["L_counters"], x["V_counters"]
    assert L["agent_steps"] == V["agent_steps"] == x["pre"]["L"]["agent_steps"] + 1
    assert L["action_counts"] == V["action_counts"]
    assert L["step_count"] == V["step_count"] + k and L["max_steps"] == V["max_steps"] + k == 600 + k
    assert L["max_steps"] - L["step_count"] == V["max_steps"] - V["step_count"]
    # env 1 ended normally (cap truncation) and equals the plain twin: obs row (the autoreset's), reward, done, info
    obs_L, r_L, d_L, i_L = x["L"]
    obs_V, r_V, d_V, i_V = x["V"]
    assert d_L[1] and d_V[1] and i_L[1]["TimeLimit.truncated"] and i_V[1]["TimeLimit.truncated"]
    assert r_L[1] == r_V[1]
    for key in obs_L:
        assert row(obs_L, 1)[key].tobytes() == row(obs_V, 1)[key].tobytes(), key
    jl_keys = [k for k in i_L[1] if k.startswith("jl/")]
    assert sorted(jl_keys) == sorted(jol.READOUT_KEYS) and all(i_L[1][k] == 0 for k in jl_keys)
    rest = {k: v for k, v in i_L[1].items() if not k.startswith("jl/")}
    assert sorted(rest) == sorted(i_V[1])
    for key, v in rest.items():
        if key == "terminal_observation":
            for kk in v:
                assert v[kk].tobytes() == i_V[1][key][kk].tobytes(), kk
        else:
            assert json.dumps(v, default=lambda a: np.asarray(a).tolist()) == \
                json.dumps(i_V[1][key], default=lambda a: np.asarray(a).tolist()), key
    assert x["L1_state"] == x["V1_state"]
    assert json.dumps(x["L1_reset_info"], default=lambda a: np.asarray(a).tolist()) == \
        json.dumps(x["V1_reset_info"], default=lambda a: np.asarray(a).tolist())
    # the next table that draws from the table generator: equal on both routes (assert_same at every step)
    assert x["draws"] >= 1, f"{name}: the continuation never drew from the table generator ({x['steps']} steps)"


def test_t5_reset_between_async_and_wait_drops_the_batch():
    """T5: a reset between step_async and step_wait drops the queued actions: step_wait raises, nothing was stepped,
    and the next batch plays normally with fresh counters."""
    L = jol.JokerOrderLayer(make_vec(2, "R"), "ao1")
    L.seed(SHOP_DEAL)
    L.reset()
    to_shop(None, [(L.venv, 0)])
    install(None, [(L.venv, 0)], board_text("a1_copier_3moves"))
    L.step_async(np.array([index_of(L.venv, 0, NEXT_ROUND), index_of(L.venv, 1, SELECT)]))
    L.reset()
    with pytest.raises(RuntimeError, match="without a queued batch"):
        L.step_wait()
    assert [L.venv._vec.step_count(i) for i in range(2)] == [0, 0]  # noqa: SLF001
    assert [L.venv.max_steps_of(i) for i in range(2)] == [600, 600]
    assert all(v == 0 for c in L._counts for v in c.values())  # noqa: SLF001
    L.step_async(np.array([index_of(L.venv, i, SELECT) for i in range(2)]))
    _, _, dones, _ = L.step_wait()
    assert not dones.any() and [L.venv._vec.step_count(i) for i in range(2)] == [1, 1]  # noqa: SLF001
    L.close()


# ------------------------------------------------------------------------------------------------------ T2
@pytest.mark.parametrize("charged", [598, 599])
def test_t2_not_counted_toward_the_cap(charged):
    """T2: at charged step 598 or 599, a 3-swap AO1 exit leaves the remaining budget, the agent-step count and the
    action counts as NextRound alone does (plain twin), and as the evaluation route does; the 600th agent decision
    happens on all three and the cap fires there. Engine step counts differ by the swaps (reported separately)."""
    L = jol.JokerOrderLayer(make_vec(1, "T2"), "ao1")
    P = make_vec(1, "T2")
    py = Py()
    L.seed(SHOP_DEAL)
    P.seed(SHOP_DEAL)
    L.reset()
    P.reset()
    to_shop(py, [(L.venv, 0), (P, 0)])
    text = board_text("a1_copier_3moves")
    install(py, [(L.venv, 0), (P, 0)], text)
    for vec in (L.venv, P):                         # charged agent steps in the shop, then the board again
        while vec._vec.step_count(0) < charged:     # noqa: SLF001
            vec.step_one_arrays(0, index_of(vec, 0, SWAP_L, 1))
        vec.inject_snapshot_of(0, text)
    py.r.base._inner._step_count = py.r.rw._agent_steps = charged  # noqa: SLF001 (Rebuilt's counter restore)
    c0 = {"L": nat_counters(L.venv, 0), "P": nat_counters(P, 0), "py": py.counters()}
    assert c0["L"] == c0["P"] and c0["L"]["step_count"] == c0["L"]["agent_steps"] == charged
    nr = index_of(L.venv, 0, NEXT_ROUND)
    swaps = len(jor.decide(jol.snapshot_of(L.venv, 0)).moves)
    assert swaps == 3
    L.step_async(np.array([nr]))
    _, r_L, d_L, i_L = L.step_wait()
    _, r_P, d_P, i_P = P.step(np.array([nr]))
    (_, r_py, te_py, tr_py, info_py), fired = py.step(nr)
    assert fired.swaps == swaps
    assert r_L[0] == r_P[0] == np.float32(r_py)
    if charged == 599:                              # NextRound is the 600th agent decision: the cap fires on all three
        assert d_L[0] and d_P[0] and tr_py and not te_py
        assert i_L[0]["TimeLimit.truncated"] and i_P[0]["TimeLimit.truncated"]
        assert i_L[0]["run/agent_steps"] == i_P[0]["run/agent_steps"] == info_py["run/agent_steps"] == 600
        assert i_L[0]["run/action_counts"] == i_P[0]["run/action_counts"]
        assert i_L[0]["jl/swaps"] == swaps and i_L[0]["jl/firings"] == 1
        # the autoreset restored the configured cap
        assert L.venv.max_steps_of(0) == P.max_steps_of(0) == 600 and L.venv._vec.step_count(0) == 0  # noqa: SLF001
        L.close()
        P.close()
        return
    cL, cP, cpy = nat_counters(L.venv, 0), nat_counters(P, 0), py.counters()
    assert not d_L[0] and not d_P[0] and not (te_py or tr_py)
    budget = lambda c: c["max_steps"] - c["step_count"]  # noqa: E731
    assert budget(cL) == budget(cP) == budget(cpy) == 1
    assert cL["agent_steps"] == cP["agent_steps"] == cpy["agent_steps"] == 599
    assert cL["action_counts"] == cP["action_counts"]
    assert cpy["action_counts"]["NextRound"] == c0["py"]["action_counts"].get("NextRound", 0) + 1
    assert (cL["step_count"], cP["step_count"], cpy["step_count"]) == (599 + swaps, 599, 599 + swaps)
    # the 600th agent decision happens on all three, and the cap fires there
    sel = index_of(L.venv, 0, SELECT)
    L.step_async(np.array([sel]))
    _, r_L, d_L, i_L = L.step_wait()
    _, r_P, d_P, i_P = P.step(np.array([sel]))
    (_, r_py, te_py, tr_py, info_py), _ = py.step(sel)
    assert d_L[0] and d_P[0] and tr_py and not te_py and r_L[0] == r_P[0] == np.float32(r_py)
    assert i_L[0]["run/agent_steps"] == i_P[0]["run/agent_steps"] == info_py["run/agent_steps"] == 600
    assert L.venv.max_steps_of(0) == 600
    L.close()
    P.close()


# ------------------------------------------------------------------------------------------------------ T3
def test_t3_not_in_ppos_rollout():
    """T3: the real MaskablePPO rollout buffer entry of an AO1 exit holds the sampled NextRound index, the mask it was
    sampled under, its log-probability (recomputed from the stored observation, action and mask) and the pre-swap
    observation; the reward is NextRound's; the buffer has one entry per policy decision, none for the swaps."""
    import torch
    from sb3_contrib import MaskablePPO
    L = jol.JokerOrderLayer(make_vec(1, "T3"), "ao1")
    model = MaskablePPO("MultiInputPolicy", L, n_steps=1, batch_size=1, seed=3, device="cpu")
    L.seed(SHOP_DEAL)                                   # after the model seeded the vector from its own seed
    _, callback = model._setup_learn(10, None)  # noqa: SLF001 (the env reset learn() does)
    to_shop(None, [(L.venv, 0)])
    text = board_text("a1_copier_3moves", dollars=0)     # $0: NextRound and the sales are the legal shop actions
    sampled = None
    install(None, [(L.venv, 0)], text)
    for _ in range(80):
        o = L.venv.inject_snapshot_of(0, text)
        model._last_obs = {k: v[None].copy() for k, v in o.items()}  # noqa: SLF001
        model._last_episode_starts = np.array([False])  # noqa: SLF001
        mask = L.action_masks()[0].copy()
        legal_types = {L.venv.table_of(0)[a][0] for a in np.flatnonzero(mask)}
        assert legal_types == {NEXT_ROUND, SELL_JOKER}, legal_types
        nr = index_of(L.venv, 0, NEXT_ROUND)
        pre_obs = copy.deepcopy(model._last_obs)  # noqa: SLF001
        before = (L.venv._vec.step_count(0), model.num_timesteps)  # noqa: SLF001
        assert model.collect_rollouts(L, callback, model.rollout_buffer, n_rollout_steps=1)
        buf = model.rollout_buffer
        if int(buf.actions[0, 0, 0]) == nr:
            sampled = True
            break
    assert sampled, "NextRound was never sampled in 80 tries"
    swaps = 3
    assert L.venv._vec.step_count(0) == before[0] + 1 + swaps and model.num_timesteps == before[1] + 1  # noqa: SLF001
    assert buf.buffer_size == 1 and buf.full
    assert np.array_equal(buf.action_masks[0, 0].astype(bool), mask)
    for k, v in pre_obs.items():
        assert buf.observations[k][0, 0].tobytes() == v[0].astype(buf.observations[k].dtype).tobytes(), k
    assert buf.observations["joker"][0, 0].tobytes() != model._last_obs["joker"][0].tobytes()  # noqa: SLF001
    assert buf.rewards[0, 0] == np.float32(-0.02)
    with torch.no_grad():
        obs_t = {k: torch.as_tensor(v[0]) for k, v in buf.observations.items()}
        _, logp, _ = model.policy.evaluate_actions(obs_t, torch.as_tensor(buf.actions[0, :, 0]),
                                                   action_masks=buf.action_masks[0])
    assert np.allclose(logp.numpy(), buf.log_probs[0], atol=1e-6) and buf.log_probs[0, 0] < 0
    L.close()


def test_t3_layer_never_writes_the_callers_actions():
    """T3: the layer substitutes NextRound in its own copy; the caller's array (MaskablePPO stores it in the buffer
    after `env.step`) is never written, and the inner vector gets another object."""
    L = jol.JokerOrderLayer(make_vec(1, "T3c"), "ao1")
    L.seed(SHOP_DEAL)
    L.reset()
    to_shop(None, [(L.venv, 0)])
    install(None, [(L.venv, 0)], board_text("a1_copier_3moves"))
    seen = []
    inner = L.venv.step_async
    L.venv.step_async = lambda a: (seen.append(a), inner(a))[1]
    acts = np.array([index_of(L.venv, 0, NEXT_ROUND)])
    keep = acts.copy()
    L.step_async(acts)
    L.step_wait()
    assert np.array_equal(acts, keep) and seen[0] is not acts and L._counts[0]["swaps"] == 3  # noqa: SLF001
    L.close()


# ------------------------------------------------------------------------------------------------------ T7
def test_t7_ao1_decision_identity():
    """T7: AO1's decision from the native snapshot (the layer's `decode`) equals the evaluation route's (`to_dict`) on
    the 18 saved shop states of Antes 1-2 and 3-8: the same snapshot (also equal to jackdaw's own `_from_json` decode),
    the same `classify` of every joker, 0 unreadable, the same no-op reason, choice and moves; both equal the decision
    on the saved snapshot itself."""
    vec = make_vec(1, "T7")
    py = Py()
    vec.seed(SHOP_DEAL)
    vec.reset()
    to_shop(py, [(vec, 0)])
    antes = set()
    for name in sorted(BOARDS):
        inject(py, [(vec, 0)], board_text(name))
        text = vec._vec.snapshot(0)  # noqa: SLF001
        d_nat = jol.snapshot_of(vec, 0)
        d_py = rs3.snapshot_of(py.r.rw.cache).d
        assert d_nat == d_py == _from_json(json.loads(text)), name
        a, b, c = jor.decide(d_nat), jor.decide(d_py), jor.decide(BOARDS[name]["d"])
        for x in (b, c):
            assert x.board == a.board and x.reason == a.reason and x.choice == a.choice and x.moves == a.moves, name
        assert sum(j.unreadable for j in a.board) == 0, name
        assert len(a.moves) == BOARDS[name]["moves"] and a.reason == BOARDS[name]["reason"], name
        antes.add(BOARDS[name]["ante"])
    assert {1, 2} <= antes and antes & {3, 4, 5, 6, 7, 8}
    raw = '{"a": {"$f": "inf"}, "b": [{"$f": "-inf"}, {"$f": 1, "k": 2}], "c": {"$f": "nan"}}'
    x, y = jol.decode(raw), _from_json(json.loads(raw))
    assert x["a"] == y["a"] == float("inf") and x["b"] == y["b"] and np.isnan(x["c"]) and np.isnan(y["c"])
    vec.close()


# ------------------------------------------------------------------------------------------------------ T9
def test_t9_illegal_and_stale_requests_fail_closed(monkeypatch, tmp_path):
    """T9: an illegal swap (outside the table, not SwapJokersLeft, outside the shop) and a swap by a sort id no longer
    at the entry (stale, or sold) each raise before any step: the game, counters and cap unchanged."""
    monkeypatch.setenv("BALATRO_CRASH_DIR", str(tmp_path))      # each refusal writes a crash capture
    vec = make_vec(1, "T9")
    vec.seed(SHOP_DEAL)
    vec.reset()
    with pytest.raises(RuntimeError, match="is not shop"):
        vec.step_one_scripted(0, 0, 1)
    to_shop(None, [(vec, 0)])
    install(None, [(vec, 0)], board_text("a1_copier_3moves"))
    sids = board_sids(vec, 0)

    def state():
        return vec._vec.state_hash(0), vec._vec.step_count(0), vec.max_steps_of(0), vec._vec.wrapper_state_json(0)  # noqa: SLF001

    s0 = state()
    n = len(vec.table_of(0))
    cases = [(n, sids[1], "outside the base mask"), (index_of(vec, 0, NEXT_ROUND), sids[1], "not SwapJokersLeft"),
             (index_of(vec, 0, SWAP_R, 0), sids[0], "not SwapJokersLeft"),
             (index_of(vec, 0, SWAP_L, 1), sids[2], "has sort_id"), (index_of(vec, 0, SWAP_L, 1), 999_999, "has sort_id")]
    for a, sid, msg in cases:
        with pytest.raises(RuntimeError, match=msg):
            vec.step_one_scripted(0, a, sid)
        assert state() == s0, (a, sid)
    vec.step_one_arrays(0, index_of(vec, 0, SELL_JOKER, 1))          # sell joker 1: its sort id is no longer held
    with pytest.raises(RuntimeError, match="has sort_id"):
        vec.step_one_scripted(0, index_of(vec, 0, SWAP_L, 1), sids[1])
    # a legal scripted step: no reward, no agent step, cap and counter both + 1
    c0 = nat_counters(vec, 0)
    _, r, te, tr, _ = vec.step_one_scripted(0, index_of(vec, 0, SWAP_L, 1), board_sids(vec, 0)[1])
    c1 = nat_counters(vec, 0)
    assert (r, te, tr) == (0.0, False, False)
    assert c1["agent_steps"] == c0["agent_steps"] and c1["action_counts"] == c0["action_counts"]
    assert (c1["step_count"], c1["max_steps"]) == (c0["step_count"] + 1, c0["max_steps"] + 1)
    vec.close()


def test_t9_nextround_missing_or_masked_after_the_swaps_fails_closed(monkeypatch):
    """T9: NextRound missing from the final table, or masked in the agent's mask, raises before the vector step."""
    for broken in ("table", "mask"):
        L = jol.JokerOrderLayer(make_vec(1, f"T9{broken}"), "ao1")
        L.seed(SHOP_DEAL)
        L.reset()
        to_shop(None, [(L.venv, 0)])
        install(None, [(L.venv, 0)], board_text("a1_copier_3moves"))
        nr = index_of(L.venv, 0, NEXT_ROUND)
        real_table, real_mask = L.venv.table_of, L.venv.mask_of
        if broken == "table":
            calls = []

            def table_of(i, calls=calls):
                calls.append(1)
                t = real_table(i)
                return t if len(calls) <= 3 else [x for x in t if x[0] != NEXT_ROUND]   # after the 3 swaps' reads
            monkeypatch.setattr(L.venv, "table_of", table_of)
        else:
            def mask_of(i):
                m = real_mask(i).copy()
                m[nr] = False
                return m
            monkeypatch.setattr(L.venv, "mask_of", mask_of)
        L.step_async(np.array([nr]))
        with pytest.raises(AssertionError, match="NextRound missing or masked"):
            L.step_wait()
        assert L.venv.phase_of(0) == "shop"                          # the NextRound was never played
        monkeypatch.undo()
        L.close()


def test_t9_settled_order_equals_target_on_every_moving_board():
    """T9: on every saved board AO1 moves (Antes 1-2 and 3-8), the layer's firing settles the board in AO1's target
    order with one scripted swap per move."""
    L = jol.JokerOrderLayer(make_vec(1, "T9s"), "ao1")
    L.seed(SHOP_DEAL)
    L.reset()
    to_shop(None, [(L.venv, 0)])
    for name in MOVING:
        install(None, [(L.venv, 0)], board_text(name))
        dec = jor.decide(jol.snapshot_of(L.venv, 0))
        steps0 = L.venv._vec.step_count(0)  # noqa: SLF001
        dec2 = L._exit(0, jol.snapshot_of(L.venv, 0))  # noqa: SLF001 (the exit alone, without NextRound)
        assert board_sids(L.venv, 0) == dec.target_sids, name
        assert L.venv._vec.step_count(0) == steps0 + len(dec.moves), name  # noqa: SLF001
        assert dec2 == index_of(L.venv, 0, NEXT_ROUND)
    L.close()


# ------------------------------------------------------------------------------------------------------ exposure
def test_copier_exposure_counters(tmp_path):
    """The copier exposure readouts count the agent's own sale (outside the shop too), shop buy and pack pick of a
    copier by the sampled entry's card, and reach the done step's info and the JSONL line, then reset."""
    log = tmp_path / "jl.jsonl"
    # sale at blind select, after an AO1 exit from a copier board; the sale is the 7th step and the cap is 7
    L = jol.JokerOrderLayer(make_vec(1, "EX", max_steps=7), "ao1", log)
    L.seed(SHOP_DEAL)
    L.reset()
    to_shop(None, [(L.venv, 0)])
    install(None, [(L.venv, 0)], board_text("a1_copier_3moves"))
    L.step_async(np.array([index_of(L.venv, 0, NEXT_ROUND)]))
    L.step_wait()
    assert L.venv.phase_of(0) == "blind_select"
    k = [c["center"] for c in jol.snapshot_of(L.venv, 0)["areas"]["jokers"]].index(jor.BRAINSTORM)
    sale = index_of(L.venv, 0, SELL_JOKER, k)
    assert L.action_masks()[0][sale], "SellJoker is legal for the agent at blind select"
    L.step_async(np.array([sale]))
    _, _, dones, infos = L.step_wait()
    assert dones[0] and infos[0]["TimeLimit.truncated"]
    want = {**dict.fromkeys(jol.READOUT_KEYS, 0), "jl/exits": 1, "jl/firings": 1, "jl/changing": 1, "jl/swaps": 3,
            "jl/would_change": 1, "jl/sell_brainstorm": 1, "jl/exits_holding_copier": 1, "jl/game_held_copier": 1}
    assert {k: infos[0][k] for k in jol.READOUT_KEYS} == want
    rows = [json.loads(x) for x in log.read_text().splitlines()]
    assert rows[0] == {"event": "reset", "deals": [str(SHOP_DEAL)]}
    end = rows[1]
    assert end["event"] == "episode_end" and end["deal"] == str(SHOP_DEAL) and end["truncated"]
    assert {f"jl/{k}": end[k] for k in jol.COUNTERS} == want
    assert all(v == 0 for v in L._counts[0].values()) and L._deal[0] == L.venv.game_seed_of(0) != str(SHOP_DEAL)  # noqa: SLF001
    L.close()
    # a shop buy of a Blueprint, and a pick of a Brainstorm from an opened Buffoon pack
    L = jol.JokerOrderLayer(make_vec(1, "EX2"), "ao1")
    L.seed(SHOP_DEAL)
    L.reset()
    to_shop(None, [(L.venv, 0)])
    install(None, [(L.venv, 0)], board_text("buy_blueprint"))
    e = [c["center"] for c in jol.snapshot_of(L.venv, 0)["areas"]["shop_jokers"]].index(jor.BLUEPRINT)
    L.step_async(np.array([index_of(L.venv, 0, 8, e)]))
    L.step_wait()
    assert jor.BLUEPRINT in [c["center"] for c in jol.snapshot_of(L.venv, 0)["areas"]["jokers"]]
    install(None, [(L.venv, 0)], board_text("buffoon_pack"))
    d = jol.snapshot_of(L.venv, 0)
    pack = [c["center"] for c in d["areas"]["shop_booster"]].index("p_buffoon_normal_2")
    brainstorm = copy.deepcopy(d["areas"]["shop_jokers"][[c["center"] for c in d["areas"]["shop_jokers"]].index(jor.BRAINSTORM)])
    L.step_async(np.array([index_of(L.venv, 0, 13, pack)]))     # OpenBooster: an agent step through the layer
    L.step_wait()
    d = jol.snapshot_of(L.venv, 0)
    assert d["phase"] == "pack_opening"
    brainstorm["sort_id"] = d["areas"]["pack_cards"][0]["sort_id"]
    d["areas"]["pack_cards"][0] = brainstorm                     # the pack shows a Brainstorm first
    L.venv.inject_snapshot_of(0, json.dumps(_to_json(d)))
    L.step_async(np.array([index_of(L.venv, 0, 14, 0)]))
    L.step_wait()
    assert jor.BRAINSTORM in [c["center"] for c in jol.snapshot_of(L.venv, 0)["areas"]["jokers"]]
    c = L._counts[0]  # noqa: SLF001
    assert (c["buy_blueprint"], c["pick_brainstorm"], c["game_held_copier"]) == (1, 1, 1)
    assert sum(c[f"{kind}_{n}"] for kind in jol.KIND.values() for n in jol.COPIER_NAMES.values()) == 2
    L.close()


# ------------------------------------------------------------------------------------------------------ T6
def test_t6_record_mode_steps_nothing():
    """T6 (arm P's control validity): mode `record` returns the plain vector's outputs exactly (observations,
    rewards, dones, infos apart from the `jl/*` readouts, game hashes, table generators), through shop exits with
    copier boards, while counting them."""
    R = jol.JokerOrderLayer(make_vec(2, "T6"), "record")
    V = make_vec(2, "T6")
    R.seed(SHOP_DEAL)
    V.seed(SHOP_DEAL)
    R.reset()
    V.reset()
    for vec in (R.venv, V):
        to_shop(None, [(vec, 0)])
        install(None, [(vec, 0)], board_text("a1_copier_3moves"))
    rng = np.random.default_rng(5)
    exits = ends = 0
    for t in range(150):
        m = R.action_masks()
        assert np.array_equal(m, V.action_masks())
        acts = np.array([int(rng.choice(np.flatnonzero(m[i]))) for i in range(2)])
        exits += sum(int(R.venv.phase_of(i) == "shop" and R.venv.table_of(i)[acts[i]][0] == NEXT_ROUND) for i in range(2))
        R.step_async(acts)
        a = R.step_wait()
        b = V.step(acts.copy())
        for k in a[0]:
            assert a[0][k].tobytes() == b[0][k].tobytes(), (t, k)
        assert np.array_equal(a[1], b[1]) and np.array_equal(a[2], b[2])
        for i in range(2):
            ia = {k: v for k, v in a[3][i].items() if not k.startswith("jl/")}
            assert json.dumps(ia, default=lambda x: np.asarray(x).tolist(), sort_keys=True) == \
                json.dumps(b[3][i], default=lambda x: np.asarray(x).tolist(), sort_keys=True), (t, i)
            assert R.venv._vec.state_hash(i) == V._vec.state_hash(i)  # noqa: SLF001
            assert R.venv._vec.np_rng_state(i) == V._vec.np_rng_state(i)  # noqa: SLF001
            if a[2][i]:
                ends += 1
                assert a[3][i]["jl/firings"] == a[3][i]["jl/swaps"] == 0
    assert exits >= 1 and ends >= 1
    R.close()
    V.close()


def test_t6_trainer_flag_absent_changes_nothing():
    """T6: without --joker-layer the trainer's arguments have no new key (manifest args unchanged) and check_args
    accepts the F flags; with it, the flag is checked against the other layers and needs --native."""
    import train_ppo_baseline as tpb
    f_flags = ["--native", "--shop-actions", "--discard-menu", "--actions", "640", "--seed-in-prefix", "--obs-version", "v2"]
    p = tpb.build_parser()
    args = p.parse_args(f_flags)
    assert "joker_layer" not in vars(args)
    tpb.check_args(p, args)
    args = p.parse_args(f_flags + ["--joker-layer", "ao1"])
    assert args.joker_layer == "ao1"
    tpb.check_args(p, args)
    for extra in (["--am-rule"], ["--shop-swaps"], ["--pack-rules"], ["--spectral-nudge", "0.25"], ["--late-starts", "x"]):
        with pytest.raises(SystemExit):
            tpb.check_args(p, p.parse_args(f_flags + ["--joker-layer", "ao1"] + extra))
    with pytest.raises(SystemExit):
        tpb.check_args(p, p.parse_args(["--discard-menu", "--joker-layer", "record"]))
    assert all(k in tpb.SHOP_KEYS for k in jol.READOUT_KEYS)
    old = {"args": vars(p.parse_args(f_flags))}
    tpb.check_resume_joker_layer(p, p.parse_args(f_flags), old)
    with pytest.raises(SystemExit):
        tpb.check_resume_joker_layer(p, p.parse_args(f_flags + ["--joker-layer", "ao1"]), old)


def test_layer_refuses_other_layers_and_shop_swaps():
    import shop_search_rule as sr
    with pytest.raises(TypeError):
        jol.JokerOrderLayer(sr.SearchLayer(make_vec(1, "X")), "ao1")
    with pytest.raises(ValueError, match="shop_swaps"):
        jol.JokerOrderLayer(NativeVecEnv(["S26CX"], threads=1, max_steps=600, shop_swaps=True, **FLAGS), "ao1")
    with pytest.raises(ValueError, match="mode"):
        jol.JokerOrderLayer(make_vec(1, "X"), "ao2")
