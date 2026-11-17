"""shop08 A5: the production training layer `SwapLayer(NativeVecEnv(shop_swaps=True))` against `RunWrapper` (flag on).

Closes GPT-6.1-Sol code review r1 finding 1 (`notes/decisions/advisor/rust_port/shop08_code_sol_r1.md`): the other A5
parity tests keep their own `SwapCounter` beside a single `NativeEnv` and apply `cap_filter` themselves, so the layer
that trains was never compared with the evaluation route.

**Lockstep.** One `SwapLayer` over a two-slot `NativeVecEnv`; each slot has its own Python twin (`evaluate.make_env`
with `shop_swaps=True`, so `RunWrapper` keeps the evaluation counter). `layer.seed(DEAL)` gives slot i the deal
`DEAL + i`, and its twin does `reset(seed=DEAL + i)`. Each slot has its own seed prefix, the same on both routes, so
the same-step autoreset (unseeded, `f"{prefix}_{n}"`) and the twin's unseeded `reset()` play the same next deal. These
autoreset deals lie outside the 797500-797519 block, which cannot be avoided, but they are never panel seeds.

At every decision state, for each slot: equal game seed and state hash; equal tables; the mask MaskablePPO reads
(`get_action_masks(layer)`, which is `env_method("action_masks")`) equals `layer.action_masks()` and RunWrapper's agent
mask; equal 63-column shop rows; equal counters (k, visit and the whole readout). On a done step: equal rewards, the
step info's `swap/*` readout equals the twin's episode-end info and the test's own tally (Lefts executed, visits at
the cap, undos from the exchanged sort_ids, Lefts at index 32 or more per shop decision), equal terminal shop rows, then
the twin's unseeded reset equals the autoreset row.

**Actions.** shop04c_s1 greedy on the old mask (Lefts cleared, 62 columns) plus forced moves: in the first shop visit
with an eligible Left, swap to 4, open a booster if one is legal (then SkipPack: the pack excursion), swap to the cap
of 10; in later visits, one swap, plus the excursion if it has not happened yet. The two slots play different deals,
so their action sequences differ.

**Coverage, hard-asserted** (a pinned deal must not pass vacuously): a pack excursion entered and left with k > 0 and
the counter unchanged; k reaching 10 in one visit with Lefts still in the table (the raw Rust mask has them, the layer
mask does not); a later visit resetting k from k > 0; at least one episode end per slot, one with agent swaps; and, when
a slot autoresets, the other slot's nonzero counter untouched.

**Fail closed, real layer methods.** Past the cap and an idle type: the trajectory up to the cap is replayed on a
fresh layer, then `step_async` is given a Left (and a Right) for the capped slot. Idle-only / empty Rust masks and
invariant breaches: a proxy for the Rust vector (`venv._vec`) raises or returns synthetic masks for one slot, because
no natural state reaches them (the vector has no state injection).

Needs the native module with `shop_swaps` and shop04c_s1 (Mac). Deals: from the shop08 non-panel block 797500-797519.
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import shop_swap_rule as ssr  # noqa: E402

DEAL = 797510                       # slot 0 plays 797510, slot 1 plays 797511
PREFIXES = ("S08LAYERx0", "S08LAYERx1")
N_ACTIONS = 640
MAX_STEPS = 600
FLAGS = dict(honest_menu=True, discard_menu=True, actions=N_ACTIONS, shop_actions=True, shop_swaps=True,
             max_steps=MAX_STEPS)
OPEN_BOOSTER, SKIP_PACK = 13, 7
SWAP_TO_EXCURSION = 4
AFTER_LAST_END = 3                  # joint steps played after the last slot's first episode end
POLICY = Path.home() / "jru/wt_launch/runs/jackdaw_0.2.3+scoreapi.597d581/shop04c_s1/final.zip"   # the Mac's shop04c_s1


@pytest.fixture(scope="module")
def policy():
    pytest.importorskip("balatro_native", reason="needs the native module (shop08 dev or acceptance venv)")
    if not POLICY.exists():
        pytest.skip(f"needs {POLICY}")
    from sb3_contrib import MaskablePPO
    return MaskablePPO.load(str(POLICY), device="cpu")


def _layer(deal: int):
    from native_vec_env import NativeVecEnv
    vec = NativeVecEnv(list(PREFIXES), threads=2, **FLAGS)
    layer = ssr.SwapLayer(vec)
    layer.seed(deal)
    return layer, vec, layer.reset()


def _masks(layer) -> np.ndarray:
    """What MaskablePPO reads (sb3-contrib `get_action_masks`: `env_method("action_masks")`), checked against the
    layer's own `action_masks()`."""
    from sb3_contrib.common.maskable.utils import get_action_masks
    m = get_action_masks(layer)
    np.testing.assert_array_equal(m, layer.action_masks(), err_msg="env_method masks differ from action_masks()")
    assert m.shape == (layer.num_envs, N_ACTIONS) and m.dtype == bool
    return m


class Twin:
    """Slot i's Python route (RunWrapper flag on) and the test's own tally of the slot's current episode."""

    def __init__(self, model, i: int):
        from balatro_wrappers import run_wrapper_of
        from evaluate import make_env
        self.model, self.i, self.prefix = model, i, PREFIXES[i]
        self.py = make_env(seed_prefix=self.prefix, **FLAGS)
        self.rw = run_wrapper_of(self.py)
        self.episode = -1
        self.cap_visit: int | None = None     # the visit chosen to swap to the cap
        self.excursion: tuple | None = None   # (visit, k) when the booster was opened
        self.in_pack = False
        self.just_reset = False
        self.log: list[int] = []

    def reset(self, seed: int | None = None):
        self.o, _ = self.py.reset(**({} if seed is None else {"seed": seed}))
        self.episode += 1
        self.tally = {"agent_swaps": 0, "visit_swaps": {}, "undos": 0, "over_cap": 0}
        self.last_pair = None
        self.cap_visit, self.in_pack = None, False
        return self.o

    def deal(self, base: int) -> str:
        return str(base + self.i) if self.episode == 0 else f"{self.prefix}_{self.episode}"

    def readout(self) -> dict:
        t = self.tally
        return {"swap/agent_swaps": t["agent_swaps"], "swap/visits_with_swaps": len(t["visit_swaps"]),
                "swap/visits_at_cap": sum(1 for n in t["visit_swaps"].values() if n == ssr.CAP),
                "swap/undos": t["undos"], "swap/over_cap": t["over_cap"]}

    def greedy(self, mask: np.ndarray, types: list[int]) -> int:
        old = mask.copy()
        old[[a for a, t in enumerate(types) if t == ssr.SWAP_LEFT]] = False
        obs = {k: (v[:, :62] if k == "shop_actions" else v) for k, v in self.o.items()}
        return int(self.model.predict(obs, action_masks=old, deterministic=True)[0])


def _check_slot(layer, vec, tw: Twin, obs, m: np.ndarray, base: int) -> list[int]:
    """Every per-decision equality for slot i; returns the table types."""
    i, rw = tw.i, tw.rw
    assert vec.game_seed_of(i) == tw.deal(base), (i, vec.game_seed_of(i), tw.deal(base))
    assert rw.cache.game.state_hash() == vec._vec.state_hash(i), f"slot {i}: state differs"  # noqa: SLF001
    t_py = [(int(fa.action_type), fa.entity_target, None if fa.card_target is None else tuple(fa.card_target))
            for fa in rw.action_table]
    assert t_py == vec.table_of(i), f"slot {i}: tables differ"
    types = [t for t, _, _ in t_py]
    assert layer._types[i].tolist() == types and layer._phase[i] == vec.phase_of(i) == rw.cache.phase  # noqa: SLF001
    np.testing.assert_array_equal(m[i], np.asarray(tw.py.action_masks(), dtype=bool),
                                  err_msg=f"slot {i}: layer mask differs from RunWrapper's")
    assert obs["shop_actions"][i].shape == (32, 63) == tw.o["shop_actions"].shape
    np.testing.assert_array_equal(obs["shop_actions"][i], tw.o["shop_actions"], err_msg=f"slot {i}: shop rows differ")
    c = layer.counters[i]
    assert (c.k, c.visit) == (rw.swaps.k, rw.swaps.visit), (i, (c.k, c.visit), (rw.swaps.k, rw.swaps.visit))
    assert c.readout() == rw.swaps.readout() == tw.readout(), (i, c.readout(), rw.swaps.readout(), tw.readout())
    return types


def _choose(layer, tw: Twin, m: np.ndarray, types: list[int]) -> int:
    i, c, ph = tw.i, layer.counters[tw.i], layer._phase[tw.i]  # noqa: SLF001
    legal = np.flatnonzero(m[i])
    lefts = sorted((a for a in legal if types[a] == ssr.SWAP_LEFT), key=lambda a: layer.venv.table_of(i)[a][1])
    boost = [a for a in legal if types[a] == OPEN_BOOSTER]
    if ph == "shop":
        tw.in_pack = False
        if lefts and tw.cap_visit is None:
            tw.cap_visit = c.visit
        if tw.excursion is None and boost and c.k > 0 and (c.visit != tw.cap_visit or c.k >= SWAP_TO_EXCURSION):
            tw.excursion, tw.in_pack = (c.visit, c.k), True
            return int(boost[0])
        if lefts and (c.k < ssr.CAP if c.visit == tw.cap_visit else c.k == 0):
            return int(lefts[c.k % len(lefts)])
    elif ph == "pack_opening" and tw.in_pack:
        skip = [a for a in legal if types[a] == SKIP_PACK]
        if skip:
            return int(skip[0])
    return tw.greedy(m[i], types)


def _tally_action(layer, tw: Twin, a: int, types: list[int]) -> None:
    """The test's own count of what the readout should say: swaps, undos (from the exchanged sort_ids) and per-visit
    swaps computed here; only the visit number is the layer's, checked equal to RunWrapper's at every decision."""
    i, c, t = tw.i, layer.counters[tw.i], tw.tally
    if types[a] == ssr.SWAP_LEFT:
        sids = [int(x["sort_id"]) for x in layer.venv.snapshot_of(i)["areas"]["jokers"]]
        j = layer.venv.table_of(i)[a][1]
        pair = tuple(sorted((sids[j - 1], sids[j])))
        t["undos"] += int(pair == tw.last_pair)
        t["agent_swaps"] += 1
        t["visit_swaps"][c.visit] = t["visit_swaps"].get(c.visit, 0) + 1
        tw.last_pair = pair
    else:
        tw.last_pair = None


def _tally_state(layer, tw: Twin, types: list[int]) -> None:
    if layer._phase[tw.i] == "shop":  # noqa: SLF001
        tw.tally["over_cap"] += sum(1 for a, x in enumerate(types[:N_ACTIONS]) if x == ssr.SWAP_LEFT and a >= ssr.MAX_INDEX)


def _play(model, deal: int, max_joint: int = 1400) -> dict:
    layer, vec, obs = _layer(deal)
    twins = [Twin(model, i) for i in range(2)]
    for tw in twins:
        tw.reset(seed=deal + tw.i)
    cov = {"excursion": [], "cap": None, "new_visit_reset": 0, "ends": [[], []], "isolation": 0, "steps": 0,
           "pack_states": 0}
    joint: list[list[int]] = []
    types = [None, None]
    last_end = None
    for step in range(max_joint):
        m = _masks(layer)
        for tw in twins:
            types[tw.i] = _check_slot(layer, vec, tw, obs, m, deal)
            if step == 0 or tw.just_reset:
                _tally_state(layer, tw, types[tw.i])
        acts = []
        for tw in twins:
            i, ty, c = tw.i, types[tw.i], layer.counters[tw.i]
            ph = layer._phase[i]  # noqa: SLF001
            if ph == "pack_opening":
                assert not any(m[i][a] for a, x in enumerate(ty) if ssr.IDLE_LO <= x <= ssr.IDLE_HI)
                cov["pack_states"] += 1
            if c.k == ssr.CAP and ph == "shop":
                in_rows = [a for a, x in enumerate(ty[:ssr.MAX_INDEX]) if x == ssr.SWAP_LEFT]
                if in_rows:
                    raw = layer.venv.action_masks()[i]
                    assert raw[in_rows].all() and not m[i][in_rows].any(), "the layer's cap filter did not clear the Lefts"
                    if cov["cap"] is None:
                        rights = [a for a, x in enumerate(ty) if x == ssr.SWAP_RIGHT]
                        cov["cap"] = (len(joint), i, in_rows[0], rights[0] if rights else None)
            acts.append(_choose(layer, tw, m, ty))
            assert m[i][acts[-1]], (i, acts[-1])
            _tally_action(layer, tw, acts[-1], ty)
            tw.log.append(acts[-1])
        before = [(layer.counters[i].k, layer.counters[i].visit, layer.counters[i].agent_swaps) for i in range(2)]
        exc_before = [(tw.excursion, layer._phase[tw.i]) for tw in twins]  # noqa: SLF001
        joint.append(acts)
        obs, rewards, dones, infos = layer.step(np.array(acts))
        for tw in twins:
            i, tw.just_reset = tw.i, False
            o_py, r_py, te, tr, info = tw.py.step(acts[i])
            tw.o = o_py
            assert np.float32(r_py) == rewards[i] and bool(te or tr) == bool(dones[i]), (i, r_py, rewards[i], te, tr, dones[i])
            if dones[i]:
                got = {k: infos[i][k] for k in ssr.READOUT_KEYS}
                want_py = {k: info[k] for k in ssr.READOUT_KEYS}
                assert got == want_py == tw.readout(), (i, got, want_py, tw.readout())
                np.testing.assert_array_equal(infos[i]["terminal_observation"]["shop_actions"], o_py["shop_actions"])
                cov["ends"][i].append(got)
                other = 1 - i
                if not dones[other] and before[other][2] > 0:
                    c = layer.counters[other]
                    took = int(types[other][acts[other]] == ssr.SWAP_LEFT)
                    assert c.agent_swaps == before[other][2] + took and c.visit >= before[other][1]
                    cov["isolation"] += 1
                tw.reset()
                tw.just_reset = True
                assert layer.counters[i].agent_swaps == 0 and layer.counters[i].k == 0
                last_end = step
            else:
                c = layer.counters[i]
                if c.visit > before[i][1] and before[i][0] > 0:
                    assert c.k == 0
                    cov["new_visit_reset"] += 1
                ex, ph0 = exc_before[i]
                if ph0 == "pack_opening" and layer._phase[i] == "shop" and ex is not None and tw.in_pack:  # noqa: SLF001
                    assert (c.visit, c.k) == ex, f"slot {i}: the pack excursion changed the counter {ex} -> {(c.visit, c.k)}"
                    cov["excursion"].append(ex)
                    tw.in_pack = False
                _tally_state(layer, tw, [int(t) for t, _, _ in vec.table_of(i)])
        cov["steps"] += 1
        if all(cov["ends"]) and last_end is not None and step - last_end >= AFTER_LAST_END:
            break
    m = _masks(layer)
    for tw in twins:
        _check_slot(layer, vec, tw, obs, m, deal)
    cov["joint"] = joint
    cov["logs"] = [tw.log for tw in twins]
    layer.close()
    return cov


@pytest.fixture(scope="module")
def played(policy):
    return _play(policy, DEAL)


def test_layer_matches_run_wrapper_through_the_cap_lifecycle(played):
    cov = played
    summary = {k: v for k, v in cov.items() if k not in ("joint", "logs")}
    assert all(cov["ends"]), f"each slot needs an episode end: {summary}"
    assert any(r["swap/agent_swaps"] > 0 for e in cov["ends"] for r in e), summary
    assert cov["cap"] is not None, f"no visit reached the cap with Lefts in the table: {summary}"
    assert any(k > 0 for _, k in cov["excursion"]), f"no pack excursion with k > 0: {summary}"
    assert cov["new_visit_reset"] > 0, f"no new visit reset a nonzero counter: {summary}"
    assert cov["isolation"] > 0, f"no autoreset happened while the other slot had swaps: {summary}"
    assert cov["pack_states"] > 0
    assert cov["logs"][0] != cov["logs"][1]


def test_layer_raises_on_a_swap_past_the_cap_and_an_idle_type(played):
    """Replays the lockstep actions to the first capped shop state on a fresh layer, then steps a Left (and a Right)."""
    n, x, left, right = played["cap"]
    layer, _, _ = _layer(DEAL)
    for acts in played["joint"][:n]:
        layer.step(np.array(acts))
    c = layer.counters[x]
    assert c.k == ssr.CAP and layer._phase[x] == "shop" and layer._types[x][left] == ssr.SWAP_LEFT  # noqa: SLF001
    m = _masks(layer)
    assert not m[x][left] and layer.venv.action_masks()[x][left]
    other = 1 - x
    ok = int(next(a for a in np.flatnonzero(m[other]) if layer._types[other][a] != ssr.SWAP_LEFT))  # noqa: SLF001
    acts = [0, 0]
    acts[other], acts[x] = ok, left
    before = copy.deepcopy(c)
    with pytest.raises(ssr.SwapMaskError, match=f"env {x}: an ineligible swap {left} was taken"):
        layer.step_async(np.array(acts))
    assert c == before, "the refused swap changed the counter"
    if right is not None:
        acts[x] = right
        with pytest.raises(ssr.SwapMaskError, match=f"env {x}: idle type {ssr.SWAP_RIGHT} taken"):
            layer.step_async(np.array(acts))
        assert c == before
    layer.close()


# ------------------------------------------------------------------------------------------------ fail closed (synthetic)
RUST_MSG = "shop08 swap mask fails closed: only idle entries are legal (flag-off fallback) (phase Shop, table types [15, 16])"


class _RustProxy:
    """Stands in for `NativeVecEnv._vec` (the Rust vector): `bad` fails or gets a synthetic mask row; every other call
    goes to the real vector."""

    def __init__(self, real, bad: int):
        self._real, self.bad = real, bad
        self.raise_bad = False
        self.row: np.ndarray | None = None

    def __getattr__(self, name):
        return getattr(self._real, name)

    def action_masks_all(self, idx):
        if self.raise_bad and self.bad in idx:
            raise RuntimeError(RUST_MSG)
        rows = np.frombuffer(self._real.action_masks_all(idx), dtype=np.uint8).reshape(len(idx), N_ACTIONS).copy()
        if self.row is not None and self.bad in idx:
            rows[list(idx).index(self.bad)] = self.row
        return bytearray(rows.tobytes())

    def action_masks_one(self, i):
        if self.raise_bad and i == self.bad:
            raise RuntimeError(RUST_MSG)
        return self._real.action_masks_one(i)


def test_layer_fails_closed_naming_the_env():
    pytest.importorskip("balatro_native", reason="needs the native module (shop08 dev or acceptance venv)")
    from sb3_contrib.common.maskable.utils import get_action_masks
    layer, vec, _ = _layer(797518)
    real = vec._vec  # noqa: SLF001
    good0 = vec.mask_of(0)
    proxy = _RustProxy(real, bad=1)
    vec._vec = proxy  # noqa: SLF001
    try:
        # the Rust mask fails closed (idle-only or empty): the layer names env 1, its deal and counter, not env 0
        proxy.raise_bad = True
        for call in (lambda: get_action_masks(layer), layer.action_masks,
                     lambda: layer.env_method("action_masks", indices=[1])):
            with pytest.raises(ssr.SwapMaskError) as e:
                call()
            msg = str(e.value)
            assert f"env 1, deal {real.game_seed(1)}" in msg and "counter 0" in msg and RUST_MSG in msg, msg
            assert "env 0" not in msg, msg
        proxy.raise_bad = False

        # synthetic shop table for env 1: the cap filter and the invariant run on the layer's own mask
        layer._phase[1], layer._types[1] = "shop", np.array([6, 15, 15, 16], dtype=np.uint8)  # noqa: SLF001
        row = np.zeros(N_ACTIONS, dtype=np.uint8)
        row[:3] = 1
        proxy.row = row
        layer.counters[1].k = ssr.CAP - 1
        m = get_action_masks(layer)
        assert np.flatnonzero(m[1]).tolist() == [0, 1, 2]
        np.testing.assert_array_equal(m[0], good0)
        layer.counters[1].k = ssr.CAP                       # the exhausted-cap filter
        m = get_action_masks(layer)
        assert np.flatnonzero(m[1]).tolist() == [0]
        np.testing.assert_array_equal(m[0], good0)
        layer.counters[1].k = 0
        for bad_row, why in (([1, 0, 0, 1], "a forbidden idle entry is legal"), ([0, 0, 0, 0], "no legal action"),
                             ([1, 0, 0, 0, 0, 1], "an entry past the table is legal")):
            r = np.zeros(N_ACTIONS, dtype=np.uint8)
            r[:len(bad_row)] = bad_row
            proxy.row = r
            with pytest.raises(ssr.SwapMaskError, match=why) as e:
                get_action_masks(layer)
            assert f"env 1, deal {real.game_seed(1)}" in str(e.value) and "env 0" not in str(e.value)
        layer._phase[1] = "pack_opening"                    # a Left outside the shop  # noqa: SLF001
        proxy.row = row
        with pytest.raises(ssr.SwapMaskError, match="a forbidden idle entry is legal"):
            get_action_masks(layer)
    finally:
        vec._vec = real  # noqa: SLF001
        layer.close()
