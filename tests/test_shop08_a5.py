"""shop08 A5 acceptance on injected states (notes/decisions/shop08_plan.md section 4 A5; rule 3.2, SWAP row 3.3).

Lockstep parity on natural play is `tests/test_shop08_parity.py`; this file adds the states natural play rarely or
never reaches, the cap counter over a scripted trajectory, the fail-closed cases and the two Mac checks of
`shop08_facts.md:138-145, 257-258`.

**How states are injected.** Both routes play the same non-panel deal in lockstep (shop04c_s1 greedy on the old mask)
to the phase wanted; the native snapshot is edited (jackdaw's `debug_add` on a scratch `Game`, then plain JSON edits);
the same text replaces both live games' states: Python `live_game._g.replace_state(text)` plus the refresh the stack
makes after a step (`_inject_py`, a copy of `notes/decisions/rust_port/native_obs/build/inject_steps.py` `py_refresh`),
native `NativeEnv.inject_snapshot(text)` (the same refresh in Rust). The table RNGs are in lockstep, so the two tables
come out identical and are compared exactly, entry for entry (the (type, entity, cards) matching of the bell-guard test
was not needed; every compare below asserts the whole table first). Each injection then feeds both visit counters.

**Native counter.** The native route has no counter of its own: as in training (`SwapLayer`), the test keeps a
`SwapCounter` beside it and applies `cap_filter` to the Rust mask. "Scripted steps never count" is therefore a real
check on `RunWrapper` only; on the native side it is the test's bookkeeping (observe without `took`).

**Independent checks.** The flag-on mask is checked against an expectation written here (`_expected_agent_mask`), not
only with `shop_swap_rule.check_invariant` (the code under test). Shop rows with SWAP = 1 must be exactly the Left
entries at index < 32 (the rows do not see the cap).

Coverage of plan A5:
1. Injected shop states, both routes, flag off (62 columns) and on (63): 5, 6, 7 jokers, a Negative sixth joker,
   duplicate keys, a straddling overflow (Lefts at 30-31 legal, 32-34 masked, counted by `over_index`), a full
   overflow (every Left at >= 32). The pack excursion (shop -> pack_opening -> shop, rows and masks compared at each)
   has its own flag-off test and is part of the flag-on trajectory test (item 2). AO uses Lefts past row 31 through the base mask (`jor.fire`), also after the agent's cap.
2. The cap counter over a scripted trajectory (4 swaps, pack excursion, 6 more to the cap, a scripted swap, a new visit,
   a new episode).
3. Fail closed, flag on: an injected `selecting_hand` state with only idle entries (empty hand, eternal jokers) and an
   injected empty table, counter 0 and 10, both routes (the native raise comes before any counter, so the counter
   value matters only on the Python route). No shop state with only idle entries was found (every shop table seen
   lists NextRound; assumed from the engine's shop rules, not verified exhaustively), so that case is synthetic (Python functions; the Rust unit test `table.rs swap_mask_rules` has
   the same cases and is not run here).
4. Mac check (i): Left steps at several j from equal states give equal state hashes on both routes; a wrapper-masked
   Left (flag off) is executed by `NativeEnv.step` as by the Python route (the vec env's `step_one` is not exercised).
5. Mac check (ii): `joker_order_rule.board_ctx`, `classify`, `noop_reason` and `target` on the native snapshot and on
   the wheel `to_dict()` of the same state, on injected boards (Blueprint, Brainstorm, editions, all 51 VALUES keys)
   played on in lockstep so abilities change, and on natural play; a strict (type-aware) diff names any differing field.

Needs the native module with `shop_swaps` and shop04c_s1 (Mac). Deals: 797506-797508 (the shop08 non-panel block).
"""
from __future__ import annotations

import functools
import json
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import shop_swap_rule as ssr  # noqa: E402

DEAL = 797506                        # first shop after 4 greedy steps
DEALS_NATURAL = (797507, 797508)
FLAGS = dict(honest_menu=True, discard_menu=True, actions=640, shop_actions=True)
N_ACTIONS = 640
POLICY = Path.home() / "jru/wt_launch/runs/jackdaw_0.2.3+scoreapi.597d581/shop04c_s1/final.zip"   # the Mac's shop04c_s1
SWAP_COL, ENTITY_COL, KEY_COL = 62, 59, 58
OPEN_BOOSTER, SKIP_PACK, NEXT_ROUND, SELECT_BLIND = 13, 7, 6, 2

AO_BOARD = ["j_cavendish", "j_joker", "j_jolly", "j_egg", "j_hologram", "j_zany"]     # not in AO's target order
CASES = {   # name: (jokers [(key, kwargs)], booster padding, money, expected index of the first Left or None)
    "j5": ([("j_joker", {}), ("j_cavendish", {}), ("j_blueprint", {}), ("j_green_joker", {}), ("j_ride_the_bus", {})],
           0, None, None),
    "j6": ([(k, {}) for k in ("j_joker", "j_cavendish", "j_blueprint", "j_green_joker", "j_ride_the_bus", "j_hologram")],
           0, None, None),
    "j7": ([(k, {}) for k in ("j_joker", "j_cavendish", "j_blueprint", "j_green_joker", "j_ride_the_bus", "j_hologram",
                              "j_brainstorm")], 0, None, None),
    "neg6": ([(k, {}) for k in ("j_joker", "j_cavendish", "j_blueprint", "j_green_joker", "j_ride_the_bus")]
             + [("j_hologram", {"edition": "negative"})], 0, None, None),
    "dup": ([(k, {}) for k in ("j_joker", "j_joker", "j_cavendish", "j_joker", "j_cavendish")], 0, None, None),
    "straddle": ([(k, {}) for k in AO_BOARD], 18, 500, 30),     # Lefts j=1,2 at 30,31; j=3,4,5 at 32,33,34
    "overflow": ([(k, {}) for k in AO_BOARD], 20, 500, 32),     # every Left at >= 32
}


# ------------------------------------------------------------------------------------------------ helpers
@pytest.fixture(scope="module")
def policy():
    pytest.importorskip("balatro_native", reason="needs the native module (shop08 dev or acceptance venv)")
    if not POLICY.exists():
        pytest.skip(f"needs {POLICY}")
    from sb3_contrib import MaskablePPO
    return MaskablePPO.load(str(POLICY), device="cpu")


def _scratch(snap: dict, specs) -> dict:
    """jackdaw debug setters on a scratch game made from the snapshot (inject_steps.py `scratch`)."""
    from jackdaw import _core
    g = _core.Game.from_snapshot(json.dumps(snap))
    for key, kw in specs:
        g.debug_add(key, **kw)
    return json.loads(g.snapshot())


def build_shop(snap: dict, case: str) -> str:
    jokers, pad, money, _ = CASES[case]
    d = _scratch(snap, list(jokers) + [("p_arcana_normal_1", {})] * pad)
    if money is not None:
        d["game"]["dollars"] = money
    return json.dumps(d)


def _types(table) -> list[int]:
    return [int(t) for t, _, _ in table]


def _expected_agent_mask(base: np.ndarray, types: list[int], phase: str, k: int) -> np.ndarray:
    """Plan 3.2, written independently of shop_swap_rule: non-idle entries as the base mask (no forced card in these
    states), types 15-20 false except a Left in the base mask in the shop at index < 32 while k < 10."""
    out = np.zeros(len(base), dtype=bool)
    for i, t in enumerate(types[:len(base)]):
        if 15 <= t <= 20:
            out[i] = t == 15 and phase == "shop" and i < 32 and k < 10 and bool(base[i])
        else:
            out[i] = bool(base[i])
    return out


def _strict_diff(a, b, path: str = "$") -> list[str]:
    """Paths where two JSON-like values differ, bool / int / float told apart."""
    if type(a) is not type(b):
        return [f"{path}: {type(a).__name__} {a!r} vs {type(b).__name__} {b!r}"]
    if isinstance(a, dict):
        out = []
        for k in sorted(set(a) | set(b), key=str):
            if k not in a or k not in b:
                out.append(f"{path}.{k}: {'<missing>' if k not in a else repr(a[k])[:80]} vs "
                           f"{'<missing>' if k not in b else repr(b[k])[:80]}")
            else:
                out += _strict_diff(a[k], b[k], f"{path}.{k}")
        return out
    if isinstance(a, list):
        if len(a) != len(b):
            return [f"{path}: length {len(a)} vs {len(b)}"]
        return [x for i, (u, v) in enumerate(zip(a, b)) for x in _strict_diff(u, v, f"{path}[{i}]")]
    return [] if a == b else [f"{path}: {a!r} vs {b!r}"]


class Pair:
    """The Python route (evaluate.make_env) and the native route (make_native_env + a SwapCounter beside it) in lockstep."""

    def __init__(self, model, swaps: bool):
        from balatro_wrappers import run_wrapper_of
        from evaluate import make_env
        from native_env import make_native_env
        self.model, self.swaps = model, swaps
        self.py = make_env(seed_prefix="EVAL", shop_swaps=swaps, **FLAGS)
        self.ne = make_native_env(seed_prefix="EVAL", shop_swaps=swaps, **FLAGS)
        self.rw = run_wrapper_of(self.py)
        self.base = self.rw.env               # CompatGymEnv
        self.hs = self.py.env                 # HandSummaryWrapper
        self.counter = ssr.SwapCounter()
        self.width = 63 if swaps else 62
        self.done = False

    # --- reads
    @property
    def phase(self) -> str:
        return self.ne.native.phase

    def table(self) -> list[tuple]:
        return [(int(t), e, None if c is None else tuple(c)) for t, e, c in self.ne.table_tuples()]

    def nat_snap(self) -> dict:
        return json.loads(self.ne.native.snapshot())

    def wheel_snap(self) -> dict:
        import rust_shop_state as rs3
        return rs3.snapshot_of(self.rw.cache).d

    def sids(self) -> tuple[list[int], list[int]]:
        return ([int(c["sort_id"]) for c in self.wheel_snap()["areas"]["jokers"]],
                [int(c["sort_id"]) for c in self.nat_snap()["areas"]["jokers"]])

    def lefts(self) -> dict[int, int]:
        """j -> table index of Left(j)."""
        return {int(e): i for i, (t, e, _) in enumerate(self.table()) if t == ssr.SWAP_LEFT}

    def hash(self) -> str:
        h = self.rw.cache.game.state_hash()
        assert h == self.ne.native.state_hash(), "state hashes differ"
        return h

    def k(self) -> int:
        if self.swaps:
            assert self.rw.swaps.k == self.counter.k, (self.rw.swaps.k, self.counter.k)
            assert self.rw.swaps.visit == self.counter.visit, (self.rw.swaps.visit, self.counter.visit)
            assert self.rw.swaps.readout() == self.counter.readout(), (self.rw.swaps.readout(), self.counter.readout())
        return self.counter.k

    # --- the native counter (Python's lives in RunWrapper)
    def _observe(self, scripted: bool = False) -> None:
        """Like RunWrapper._observe_swaps: every state moves the visit counter; a state reached by a scripted step
        (AO) is not read for over-cap entries."""
        if self.swaps:
            ph = self.phase
            self.counter.observe(ph, _types(self.table()) if ph == "shop" and not scripted else None, N_ACTIONS)

    def set_k(self, k: int) -> None:
        """Test-only: put both counters at k (the cap-exhausted mask without playing 10 swaps)."""
        self.rw.swaps.k = self.counter.k = k

    # --- moves
    def reset(self, deal: int) -> None:
        self.o, _ = self.py.reset(seed=deal)
        self.on, _ = self.ne.reset(seed=deal)
        self.counter.reset()
        self._observe()
        self.done = False
        self.hash()

    def step(self, a: int, scripted: bool = False) -> None:
        types = _types(self.table())
        undo = None
        if self.swaps and not scripted:
            pair = None
            if types[a] == ssr.SWAP_LEFT:
                pair = ssr.left_pair(self.sids()[1], self.table()[a][1])
            undo = self.counter.took(types[a], pair)
        self.rw.scripted = scripted
        try:
            self.o, r_py, te_py, tr_py, _ = self.py.step(a)
        finally:
            self.rw.scripted = False
        self.on, r_ne, te_ne, tr_ne, _ = self.ne.step(a)
        self.hash()
        if not scripted:              # the native env has no scripted mode: its reward carries the step cost
            assert (r_py, te_py, tr_py) == (r_ne, te_ne, tr_ne)
            if undo is not None:
                assert self.rw.last_swap_undo == undo
        self._observe(scripted)
        self.done = bool(te_py or tr_py)

    def greedy(self) -> int:
        """shop04c_s1 greedy on the old mask (Lefts cleared) and the first 62 columns: no agent swap."""
        m = np.asarray(self.py.action_masks(), dtype=bool).copy()
        types = _types(self.table())
        m[[i for i, t in enumerate(types) if t == ssr.SWAP_LEFT]] = False
        obs = {k: (v[:, :62] if k == "shop_actions" else v) for k, v in self.o.items()}
        return int(self.model.predict(obs, action_masks=m, deterministic=True)[0])

    def drive(self, until, max_steps: int = 300, each=None) -> int:
        n = 0
        while not until(self):
            assert not self.done and n < max_steps, f"drive: episode ended or {max_steps} steps before the target state"
            self.step(self.greedy())
            n += 1
            if each is not None and not self.done:
                each(self)
        return n

    def pick(self, t: int) -> None:
        idx = [i for i, (tt, _, _) in enumerate(self.table()) if tt == t]
        assert idx, f"no type {t} entry in {self.table()}"
        self.step(idx[0])

    def inject(self, text: str) -> None:
        from jackdaw.env.balatro_env import _action_mask_to_game, _rust_view
        self.hash()
        game, inner, base = self.base.live_game, self.base._inner, self.base  # noqa: SLF001
        game._g.replace_state(text)  # noqa: SLF001
        obs_, mask_, state_, splits = _rust_view(game._g.env_view(inner._legality(), inner._free_moves_allowed()))  # noqa: SLF001
        inner._state = state_  # noqa: SLF001
        info = {"game": game, "state": state_, "shop_splits": splits, "observation": obs_, "action_mask": mask_}
        base._hand_memo = None  # noqa: SLF001
        base._action_table = base._enumerate_actions(_action_mask_to_game(mask_), info)  # noqa: SLF001
        obs = base._output(base._build_obs(obs_.to_game_observation()))  # noqa: SLF001
        base.obs_compat.apply(obs["global"], base.live_game)
        self.rw.cache.invalidate()
        self.rw._last_obs = obs  # noqa: SLF001
        self.o = self.py._augment(self.hs._augment(obs))  # noqa: SLF001
        self.on = self.ne.inject_snapshot(text)
        if self.swaps:
            self.rw._observe_swaps()  # noqa: SLF001
        self._observe()
        self.hash()

    # --- the comparison
    def masks(self) -> tuple[np.ndarray, np.ndarray]:
        m_py = np.asarray(self.py.action_masks(), dtype=bool)
        m_ne = self.ne.action_masks()
        if self.swaps:
            m_ne = ssr.cap_filter(m_ne, _types(self.table()), self.counter.k)
        return m_py, m_ne

    def assert_same(self) -> np.ndarray:
        """Equal tables, masks, shop rows and state hashes; the flag-on mask equals the independent expectation; the
        SWAP rows are exactly the Lefts at index < 32. Returns the agent mask."""
        t_py = [(int(fa.action_type), fa.entity_target, None if fa.card_target is None else tuple(fa.card_target))
                for fa in self.rw.action_table]
        t_ne = self.table()
        assert t_py == t_ne, "tables differ"
        types, phase = _types(t_ne), self.phase
        assert self.rw.cache.phase == phase
        k = self.k()
        m_py, m_ne = self.masks()
        np.testing.assert_array_equal(m_py, m_ne, err_msg="agent masks differ")
        assert self.o["shop_actions"].shape == (32, self.width) == self.on["shop_actions"].shape
        np.testing.assert_array_equal(self.o["shop_actions"], self.on["shop_actions"], err_msg="shop rows differ")
        self.hash()
        base = np.asarray(self.rw.env.action_masks(), dtype=bool)
        assert self.rw.forced_card_index() is None
        if self.swaps:
            np.testing.assert_array_equal(m_py, _expected_agent_mask(base, types, phase, k))
            ssr.check_invariant(m_py, types, phase, k)
            rows = self.o["shop_actions"]
            swap_rows = set(np.flatnonzero(rows[:, SWAP_COL] == 1.0).tolist())
            want = {i for i, t in enumerate(types[:32]) if t == ssr.SWAP_LEFT} if phase == "shop" else set()
            assert swap_rows == want, (swap_rows, want)
            for i in want:
                assert rows[i, ENTITY_COL] == pytest.approx((t_ne[i][1] + 1) / 10)
                assert rows[i, KEY_COL] > 0
        else:
            assert not any(m_py[i] for i, t in enumerate(types) if 15 <= t <= 20), "flag off: an idle entry is legal"
        return m_py


def _at_shop(model, swaps: bool, case: str | None = None) -> Pair:
    p = Pair(model, swaps)
    p.reset(DEAL)
    p.drive(lambda s: s.phase == "shop")
    if case is not None:
        p.inject(build_shop(p.nat_snap(), case))
    return p


# ------------------------------------------------------------------------------------------------ 1. injected shop states
@pytest.mark.parametrize("swaps", [False, True], ids=["flag_off", "flag_on"])
@pytest.mark.parametrize("case", list(CASES))
def test_injected_shop_state_routes_agree(policy, case, swaps):
    p = _at_shop(policy, swaps)
    over_before = p.counter.over_cap
    p.inject(build_shop(p.nat_snap(), case))
    jokers = CASES[case][0]
    n = len(jokers)
    snap = p.nat_snap()
    assert [c["center"] for c in snap["areas"]["jokers"]] == [k for k, _ in jokers]
    lefts = p.lefts()
    assert sorted(lefts) == list(range(1, n))
    first = CASES[case][3]
    if first is not None:
        assert min(lefts.values()) == first
    m = p.assert_same()
    types = _types(p.table())
    if case == "neg6":
        assert snap["areas"]["jokers"][5]["edition"]["type"] == "negative"
    if case == "dup":
        rows = p.o["shop_actions"]
        keys = {j: rows[i, KEY_COL] for j, i in lefts.items()} if swaps else {}
        if swaps:   # Left(1) and Left(3) both move a j_joker: same key id, different ENTITY
            assert keys[1] == keys[3] and rows[lefts[1], ENTITY_COL] != rows[lefts[3], ENTITY_COL]
    base = np.asarray(p.rw.env.action_masks(), dtype=bool)
    assert all(base[i] for i in lefts.values()), "every Left is in the base mask (AO's mask)"
    over = ssr.over_index(types, "shop", N_ACTIONS)
    assert over == sum(1 for i in lefts.values() if i >= 32)
    if swaps:
        legal_lefts = {j for j, i in lefts.items() if m[i]}
        assert legal_lefts == {j for j, i in lefts.items() if i < 32}
        if case == "straddle":
            assert legal_lefts == {1, 2} and over == 3
        if case == "overflow":
            assert legal_lefts == set() and over == n - 1
        # the injection's observation counted the past-row-31 Lefts once on each route
        assert p.counter.over_cap - over_before == over and p.rw.swaps.over_cap == p.counter.over_cap
        p.set_k(ssr.CAP)                                   # cap exhausted: no Left legal, everything else unchanged
        m10 = p.assert_same()
        assert not any(m10[i] for i in lefts.values())
        np.testing.assert_array_equal(m10 | np.isin(np.arange(len(m)), list(lefts.values())) & m, m)


# ------------------------------------------------------------------------------------------------ AO past row 31
def _replay_ao_on_native(p: Pair, rec) -> None:
    for a, h in rec.trace:
        p.ne.step(a)
        assert p.ne.native.state_hash() == h, f"AO swap {a}: native state differs"
        p._observe(scripted=True)  # noqa: SLF001  (scripted: observe, never took)
    p.hash()


def test_ao_swaps_past_row_31_through_the_base_mask(policy):
    import joker_order_rule as jor
    p = _at_shop(policy, True, "overflow")
    m = p.assert_same()
    lefts = p.lefts()
    assert not any(m[i] for i in lefts.values())             # the agent has no swap here
    rec = jor.fire(p.py, p.rw, seed=DEAL, step=0, visit=1)
    assert rec.reason == "" and rec.swaps > 0 and rec.changed
    assert all(a >= 32 for a, _ in rec.trace), rec.trace
    _replay_ao_on_native(p, rec)
    assert p.k() == 0 and p.rw.swaps.agent_swaps == 0           # AO never counts
    p.assert_same()


def test_ao_after_the_agent_cap_and_past_row_31(policy):
    import joker_order_rule as jor
    p = _at_shop(policy, True, "straddle")
    for n in range(ssr.CAP):
        lefts = p.lefts()
        a = lefts[1 + n % 2]                                   # Left(1), Left(2): indices 30, 31
        assert p.assert_same()[a]
        p.step(a)
    assert p.k() == ssr.CAP and p.counter.visits[-1].at_cap == 1
    m = p.assert_same()
    assert not any(m[i] for i in p.lefts().values())
    rec = jor.fire(p.py, p.rw, seed=DEAL, step=ssr.CAP, visit=1)
    assert rec.reason == "" and rec.swaps > 0
    assert any(a >= 32 for a, _ in rec.trace), rec.trace
    _replay_ao_on_native(p, rec)
    assert p.k() == ssr.CAP and p.rw.swaps.agent_swaps == ssr.CAP
    p.assert_same()


# ------------------------------------------------------------------------------------------------ 2. cap counter
def test_pack_excursion_flag_off_routes_agree(policy):
    p = _at_shop(policy, False)
    d = _scratch(p.nat_snap(), [("j_joker", {}), ("j_cavendish", {}), ("j_egg", {})])
    d["game"]["dollars"] = 50
    p.inject(json.dumps(d))
    p.assert_same()
    p.pick(OPEN_BOOSTER)
    assert p.phase == "pack_opening"
    p.assert_same()
    p.pick(SKIP_PACK)
    assert p.phase == "shop"
    p.assert_same()


def test_cap_counter_over_a_scripted_trajectory(policy):
    p = Pair(policy, True)
    p.reset(DEAL)
    p.drive(lambda s: s.phase == "shop")
    assert p.k() == 0 and p.counter.visit == 1
    d = _scratch(p.nat_snap(), [("j_joker", {}), ("j_cavendish", {}), ("j_egg", {})])
    d["game"]["dollars"] = 50
    p.inject(json.dumps(d))
    p.assert_same()

    def agent_swaps(n: int) -> None:
        for i in range(n):
            a = p.lefts()[1 + i % 2]
            assert p.assert_same()[a]
            p.step(a)

    agent_swaps(4)
    assert p.k() == 4
    p.pick(OPEN_BOOSTER)                                         # the pack excursion, mid-count
    assert p.phase == "pack_opening"
    m = p.assert_same()
    assert p.k() == 4 and p.counter.visit == 1
    assert not any(t in range(15, 21) and m[i] for i, t in enumerate(_types(p.table())))
    p.pick(SKIP_PACK)
    assert p.phase == "shop" and p.k() == 4 and p.counter.visit == 1  # survived: same visit, same count
    agent_swaps(6)
    assert p.k() == ssr.CAP and p.counter.visits[-1].at_cap == 1
    m = p.assert_same()
    assert not any(m[i] for i in p.lefts().values())
    p.step(p.lefts()[1], scripted=True)                          # an AO-style scripted swap past the cap
    assert p.k() == ssr.CAP and p.rw.swaps.agent_swaps == ssr.CAP  # RunWrapper did not count it
    p.assert_same()
    p.pick(NEXT_ROUND)
    assert p.k() == ssr.CAP                                      # counts stay until the next shop entry
    p.drive(lambda s: s.phase == "shop", max_steps=200, each=lambda s: s.k())
    assert p.k() == 0 and p.counter.visit == 2                   # a new visit
    m = p.assert_same()
    assert p.lefts() and all(m[i] for i in p.lefts().values())   # swaps legal again
    p.step(p.lefts()[1])
    assert p.k() == 1
    p.reset(DEALS_NATURAL[0])                                    # a new episode
    assert p.k() == 0 and p.counter.visit == 0 and p.rw.swaps.agent_swaps == 0
    assert p.rw.swaps.readout() == ssr.SwapCounter().readout()


# ------------------------------------------------------------------------------------------------ 3. fail closed
def _at_hand(model, swaps: bool, jokers: list[str]) -> Pair:
    """selecting_hand with the hand emptied into the discard pile and eternal jokers (no SellJoker), no consumables."""
    p = Pair(model, swaps)
    p.reset(DEAL)
    p.pick(SELECT_BLIND)
    assert p.phase == "selecting_hand"
    d = _scratch(p.nat_snap(), [(k, {"eternal": True}) for k in jokers])
    d["areas"]["discard"].extend(d["areas"]["hand"])
    d["areas"]["hand"] = []
    assert not d["areas"]["consumables"]
    p.inject(json.dumps(d))
    return p


def test_idle_only_hand_state_flag_off_is_todays_fallback(policy):
    p = _at_hand(policy, False, ["j_joker", "j_cavendish", "j_egg"])
    assert _types(p.table()) == [15, 15, 16, 16]
    m_py, m_ne = p.masks()
    np.testing.assert_array_equal(m_py, m_ne)
    assert m_py[:4].all() and not m_py[4:].any()               # today's fallback restores the idle entries


@pytest.mark.parametrize("k", [0, ssr.CAP])
@pytest.mark.parametrize("jokers", [["j_joker", "j_cavendish", "j_egg"], []], ids=["idle_only", "empty_table"])
def test_hand_state_fails_closed_on_both_routes(policy, jokers, k):
    p = _at_hand(policy, True, jokers)
    want = [15, 15, 16, 16] if jokers else []
    assert _types(p.table()) == want
    p.set_k(k)
    with pytest.raises(ssr.SwapMaskError) as e_py:
        p.py.action_masks()
    with pytest.raises(RuntimeError) as e_ne:
        p.ne.action_masks()
    for msg, phase in ((str(e_py.value), "phase selecting_hand"), (str(e_ne.value), "phase SelectingHand")):
        assert "shop08 swap mask fails closed: only idle entries are legal (flag-off fallback)" in msg, msg
        assert phase in msg and f"table types {want}" in msg, msg


def _flag_off(types: list[int], phase: str, keep=None) -> np.ndarray:
    """Today's RunWrapper / table::wrapper_mask without a forced card: prefix mask, idle cleared, fallback restores it.
    `keep` (bool per entry) stands in for a later filter (Cerulean Bell) that clears entries after the fallback."""
    base = np.zeros(N_ACTIONS, dtype=bool)
    base[:len(types)] = True
    m = base.copy()
    m[:len(types)] &= ~np.isin(types, list(range(15, 21)))
    if not m.any():
        m = base.copy()
    if keep is not None:
        m[:len(types)] &= np.asarray(keep, dtype=bool)
    return m


@pytest.mark.parametrize("k", [0, ssr.CAP])
@pytest.mark.parametrize("phase", ["shop", "selecting_hand"])
def test_synthetic_idle_only_and_empty_fail_closed(phase, k):
    """No natural shop with only idle entries (NextRound is listed in every shop seen): synthetic tables, the cases of
    the Rust unit test `table.rs swap_mask_rules` (not run here)."""
    for types in ([15, 16, 19], [15, 15, 16, 16], []):
        with pytest.raises(ssr.SwapMaskError, match="only idle entries are legal") as e:
            ssr.agent_mask(_flag_off(types, phase), types, phase, k)
        assert f"phase {phase}" in str(e.value) and f"table types {types}" in str(e.value)
    types = [0, 1, 15, 17]                                       # every non-idle entry filtered after the fallback
    with pytest.raises(ssr.SwapMaskError, match="no legal action"):
        ssr.agent_mask(_flag_off(types, phase, keep=[False, False, True, True]), types, "selecting_hand", k)


def test_synthetic_rust_unit_cases_in_python():
    t = [6, 15, 15, 16, 16]
    assert ssr.stateless_mask(_flag_off(t, "shop"), t, "shop")[:8].tolist() == [True, True, True] + [False] * 5
    assert ssr.stateless_mask(_flag_off(t, "selecting_hand"), t, "selecting_hand")[:8].tolist() == [True] + [False] * 7
    long = [8] * 32 + [15]
    m = ssr.stateless_mask(_flag_off(long, "shop"), long, "shop")
    assert m[31] and not m[32]
    edge = [8] * 31 + [15]
    assert ssr.stateless_mask(_flag_off(edge, "shop"), edge, "shop")[31]
    capped = ssr.agent_mask(_flag_off(t, "shop"), t, "shop", ssr.CAP)
    assert np.flatnonzero(capped).tolist() == [0]


def test_synthetic_random_tables_never_leak_an_idle_entry():
    rng = np.random.default_rng(797506)
    raised = passed = 0
    for _ in range(3000):
        n = int(rng.integers(0, 45))
        types = [int(x) for x in rng.choice([0, 1, 5, 6, 8, 9, 13, 15, 15, 16, 17, 18, 19, 20], size=n)]
        phase = str(rng.choice(["shop", "selecting_hand", "pack_opening"]))
        k = int(rng.choice([0, 9, 10]))
        keep = rng.random(n) < 0.8
        flag_off = _flag_off(types, phase, keep)
        nonidle = [i for i, x in enumerate(types) if not 15 <= x <= 20]
        try:
            m = ssr.agent_mask(flag_off, types, phase, k)
        except ssr.SwapMaskError:
            raised += 1
            exp = _expected_agent_mask(np.isin(np.arange(N_ACTIONS), np.arange(n)), types, phase, k)
            exp[nonidle] = flag_off[nonidle]
            assert not nonidle or not exp.any(), (types, phase, k)
            continue
        passed += 1
        assert nonidle
        base = np.zeros(N_ACTIONS, dtype=bool)
        base[:n] = True
        exp = _expected_agent_mask(base, types, phase, k)
        exp[nonidle] = flag_off[nonidle]
        np.testing.assert_array_equal(m, exp)
        assert not m[n:].any()
        assert not any(m[i] for i, x in enumerate(types) if 16 <= x <= 20)
    assert raised > 100 and passed > 1000, (raised, passed)


# ------------------------------------------------------------------------------------------------ 4. Mac check (i)
@pytest.mark.parametrize("case", ["j5", "j6", "j7", "neg6", "dup", "straddle"])
def test_check_i_one_swap_step_same_state_hash(policy, case):
    p = _at_shop(policy, True, case)
    n = len(CASES[case][0])
    js = sorted({1, n // 2, n - 1}) if case != "straddle" else [1, 2]
    for j in js:
        a = p.lefts()[j]
        assert p.assert_same()[a]
        before = p.hash()
        sp, sn = p.sids()
        assert sp == sn
        p.step(a)
        assert p.hash() != before
        want = list(sp)
        want[j - 1], want[j] = want[j], want[j - 1]
        assert p.sids() == (want, want)
        p.assert_same()
    if case == "straddle":                                        # scripted Lefts at indices 32-34 (AO's route)
        for j in (3, 4, 5):
            a = p.lefts()[j]
            assert a >= 32
            before = p.hash()
            p.step(a, scripted=True)
            assert p.hash() != before
        assert p.k() == 2


def test_check_i_flag_off_masked_swap_is_executed_alike(policy):
    """facts unknown 4, first half: `NativeEnv.step` executes a wrapper-masked Left as the Python route does."""
    p = _at_shop(policy, False, "j6")
    for j in (2, 5):
        a = p.lefts()[j]
        assert not p.assert_same()[a]
        before = p.hash()
        sp, _ = p.sids()
        p.step(a)
        assert p.hash() != before
        sp[j - 1], sp[j] = sp[j], sp[j - 1]
        assert p.sids() == (sp, sp)


# ------------------------------------------------------------------------------------------------ 5. Mac check (ii)
AO_BOARDS = {
    "copy": [("j_blueprint", {}), ("j_ride_the_bus", {}), ("j_brainstorm", {}), ("j_green_joker", {}), ("j_trousers", {})],
    "plus": [("j_misprint", {}), ("j_abstract", {}), ("j_supernova", {}), ("j_bootstraps", {}), ("j_erosion", {}),
             ("j_fortune_teller", {"edition": "negative"})],
    "x": [("j_hologram", {}), ("j_steel_joker", {}), ("j_loyalty_card", {}), ("j_card_sharp", {}), ("j_ramen", {}),
          ("j_obelisk", {"edition": "negative"})],
    "editions": [("j_blueprint", {"edition": "polychrome"}), ("j_cavendish", {"edition": "holo"}), ("j_half", {}),
                 ("j_gros_michel", {}), ("j_brainstorm", {"edition": "foil"})],
    "mixed": [("j_jolly", {}), ("j_constellation", {}), ("j_campfire", {}), ("j_flash", {}), ("j_red_card", {}),
              ("j_popcorn", {"edition": "negative"})],
}
_VALUE_KEYS = sorted(__import__("joker_order_rule").VALUES)
for _i in range(0, len(_VALUE_KEYS), 6):        # every VALUES key on some board, six per board
    AO_BOARDS[f"values{_i // 6}"] = [(k, {}) for k in _VALUE_KEYS[_i:_i + 6]]
BOARD_PARAMS = [(b, DEAL) for b in AO_BOARDS] + [(None, d) for d in DEALS_NATURAL]


def _ao_view(d: dict):
    import joker_order_rule as jor
    ctx = jor.board_ctx(d)
    board = [jor.classify(c, ctx) for c in (d.get("areas") or {}).get("jokers") or []]
    reason = jor.noop_reason(board)
    tgt = jor.target(board) if 2 <= len(board) <= jor.MAX_JOKERS else None
    return ctx, board, reason, tgt


AO_FIELDS = ("$.areas.jokers", "$.game.dollars", "$.game.starting_deck_size", "$.hands", "$.consumeable_usage",
             "$.areas.deck", "$.areas.hand", "$.areas.discard", "$.areas.play")


def _compare_ao(p: Pair, log: dict) -> None:
    nat, whl = p.nat_snap(), p.wheel_snap()
    diffs = _strict_diff(nat, whl)
    log["states"] += 1
    log["whole_diffs"].update(x.split(":")[0] for x in diffs)
    a, b = _ao_view(nat), _ao_view(whl)
    relevant = [x for x in diffs if x.startswith(AO_FIELDS)]
    assert a == b, f"AO differs at state {log['states']} (phase {p.phase}); differing AO-read fields: {relevant[:20]}"
    for c in nat["areas"]["jokers"]:
        log["keys"].add(c["center"])
        sid, ab = int(c["sort_id"]), json.dumps(c.get("ability"), sort_keys=True)
        first = log["ability0"].setdefault(sid, ab)
        if first != ab:
            log["changed"].add(c["center"])
    if any(j.kind == "copy" for j in a[1]):
        log["copy_states"] += 1
    if a[3] is not None:
        log["targets"] += 1


@functools.lru_cache(maxsize=None)
def _ao_run(board: str | None, deal: int) -> dict:
    model = _MODEL[0]
    log = {"states": 0, "whole_diffs": set(), "keys": set(), "changed": set(), "ability0": {}, "copy_states": 0,
           "targets": 0}
    p = Pair(model, False)
    p.reset(deal)
    if board is not None:
        p.drive(lambda s: s.phase == "shop")
        p.inject(json.dumps(_scratch(p.nat_snap(), AO_BOARDS[board])))
    _compare_ao(p, log)
    for _ in range(140 if board is not None else 260):
        if p.done:
            break
        p.step(p.greedy())
        if not p.done:
            _compare_ao(p, log)
    return log


_MODEL: list = []


@pytest.mark.parametrize("board,deal", BOARD_PARAMS)
def test_check_ii_ao_reads_native_snapshot_as_the_wheel_to_dict(policy, board, deal):
    _MODEL[:] = [policy]
    log = _ao_run(board, deal)
    assert log["states"] > 10
    if board is not None:
        assert {k for k, _ in AO_BOARDS[board]} <= log["keys"]
        assert log["targets"] > 0
    if board in ("copy", "editions"):
        assert log["copy_states"] > 0
    if board == "copy":
        assert log["changed"], "no joker ability changed during play (the check would be vacuous)"


@pytest.mark.parametrize("board,deal", BOARD_PARAMS)
def test_check_ii_native_snapshot_equals_wheel_to_dict_whole(policy, board, deal):
    """Stronger than AO's fields: the whole native snapshot equals the wheel `to_dict()` (strict types) at every state."""
    _MODEL[:] = [policy]
    log = _ao_run(board, deal)
    assert not log["whole_diffs"], f"fields differing on {board or deal}: {sorted(log['whole_diffs'])[:30]}"


def test_check_ii_covers_every_values_key_and_both_copiers(policy):
    import joker_order_rule as jor
    _MODEL[:] = [policy]
    seen = set().union(*(_ao_run(b, d)["keys"] for b, d in BOARD_PARAMS))
    missing = (set(jor.VALUES) | set(jor.COPIERS)) - seen
    assert not missing, sorted(missing)
