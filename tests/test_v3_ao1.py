"""v3.0 S4b: AO1's trimmed `JokerOrderLayer` (build_plan.md 2.8) and check A7, "network + AO1 only" (section 3).

- Lockstep: the base layer (scripts/joker_order_layer.py at BASE, loaded from git) and this layer play the same natural
  games on twin vectors at the shop03 / v2 flags. Every executed action, observation, reward, episode end, readout and
  log line is equal, with `exposure` on (Stage C) and off (v3, copier counters absent), and both skip paths and swaps
  are exercised.
- A7 on the training route: the layer replaces a sampled action only by a NextRound, and only a sampled NextRound.
- A7 on the evaluation route (`rust_scripted_shop.play_seed`, arm V3AO1): every executed agent action is the policy's
  greedy choice; the only other steps are AO1's SwapJokersLeft swaps, each run ended by the chosen NextRound.

Deals 1098000-1098009, prefix S4BV3 and test_shop26c_native's deal 926004: outside the v3 blocks.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import gymnasium as gym
import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

pytest.importorskip("jackdaw._core")
pytest.importorskip("balatro_native")
from balatro_native import _native  # noqa: E402

if not hasattr(_native.NativeVecEnv, "step_one_scripted"):
    pytest.skip("the balatro_native module predates shop26 Stage C W1: rebuild it", allow_module_level=True)

import joker_order_layer as jol  # noqa: E402
import joker_order_rule as jor  # noqa: E402
import rust_scripted_shop as rss  # noqa: E402
import shop09_support as S  # noqa: E402
from native_vec_env import NativeVecEnv  # noqa: E402

BASE = "c9893ee78"                       # the layer before the v3 trim (v3 build plan commit)
FLAGS = dict(honest_menu=True, discard_menu=True, actions=640, shop_actions=True, obs_version="v2")
NEXT_ROUND, BUY, SWAP_L = 6, 8, 15
SHOP_DEAL = 926004                      # test_shop26c_native's deal: its first shop in 4 menu_driver steps
N_ENVS = 2


def base_layer_module():
    try:
        src = subprocess.run(["git", "show", f"{BASE}:scripts/joker_order_layer.py"], cwd=ROOT, capture_output=True,
                             text=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError) as e:
        pytest.skip(f"git cannot show the base layer at {BASE} ({e})")
    path = ROOT / "tests" / ".joker_order_layer_base.py"
    path.write_text(src)
    try:
        spec = importlib.util.spec_from_file_location("joker_order_layer_base", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    finally:
        path.unlink()
    return mod


def make_vec(tag: str) -> NativeVecEnv:
    return NativeVecEnv([f"S4BV3{tag}x{i}" for i in range(N_ENVS)], threads=1, rng_seeds=[11 + i for i in range(N_ENVS)],
                        max_steps=600, **FLAGS)


def spy_executed(vec: NativeVecEnv, out: list) -> None:
    """Record, at every vector step, each env's executed action and its type in the table it is executed in."""
    inner = vec.step_async

    def step_async(actions):
        out.append([(int(a), vec.table_of(i)[int(a)][0] if int(a) < len(vec.table_of(i)) else -1)
                    for i, a in enumerate(actions)])
        inner(actions)
    vec.step_async = step_async


def driver(rng, vec: NativeVecEnv, obs: dict, i: int) -> int:
    """Seeded natural play that reaches shops with jokers: menu_driver in hand play; in the shop, buy with p 0.6, else
    NextRound with p 0.8, else any legal action."""
    m, t = vec.mask_of(i), [list(x) for x in vec.table_of(i)]
    if vec.phase_of(i) != "shop":
        return S.menu_driver(rng, m, t, {k: v[i] for k, v in obs.items()})
    legal = np.flatnonzero(m)
    buys = [k for k in legal if t[k][0] == BUY]
    nr = [k for k in legal if t[k][0] == NEXT_ROUND]
    if buys and rng.random() < 0.6:
        return int(rng.choice(buys))
    if nr and rng.random() < 0.8:
        return int(nr[0])
    return int(rng.choice(legal))


def run_lockstep(tmp_path: Path, exposure: bool, steps: int) -> dict:
    base_mod = base_layer_module()
    A = base_mod.JokerOrderLayer(make_vec("L"), "ao1", tmp_path / f"base_{exposure}.jsonl")
    B = jol.JokerOrderLayer(make_vec("L"), "ao1", tmp_path / f"new_{exposure}.jsonl", exposure=exposure)
    ex_a, ex_b = [], []
    spy_executed(A.venv, ex_a)
    spy_executed(B.venv, ex_b)
    calls = {"lt2": 0, "decode": 0, "ante_checked": 0}
    lt2, decode_exit = B._exit_lt2, B._exit                       # noqa: SLF001

    def count_lt2(i):
        calls["lt2"] += 1
        return lt2(i)

    def count_decode(i, d):
        calls["decode"] += 1
        return decode_exit(i, d)
    B._exit_lt2, B._exit = count_lt2, count_decode               # noqa: SLF001
    A.seed(1098000)
    B.seed(1098000)
    obs_a, obs_b = A.reset(), B.reset()
    rng = np.random.default_rng(1098000)
    sampled_log, ends = [], []
    for _ in range(steps):
        acts = np.array([driver(rng, A.venv, obs_a, i) for i in range(N_ENVS)])
        for i in range(N_ENVS):                                  # the obs ante the skip reads is the snapshot's ante
            if A.venv.phase_of(i) == "shop":
                assert round(float(obs_a["global"][i][jol.G_ANTE]) * 8) == jol.snapshot_of(A.venv, i)["round_resets"]["ante"]
                calls["ante_checked"] += 1
        types = [[t for t, _, _ in B.venv.table_of(i)] for i in range(N_ENVS)]
        sampled_log.append([(int(a), types[i][int(a)]) for i, a in enumerate(acts)])
        A.step_async(acts.copy())
        B.step_async(acts.copy())
        obs_a, r_a, d_a, i_a = A.step_wait()
        obs_b, r_b, d_b, i_b = B.step_wait()
        assert ex_a[-1] == ex_b[-1], f"executed actions differ: {ex_a[-1]} vs {ex_b[-1]}"
        assert sorted(obs_a) == sorted(obs_b) and all(obs_a[k].tobytes() == obs_b[k].tobytes() for k in obs_a)
        assert r_a.tobytes() == r_b.tobytes() and np.array_equal(d_a, d_b)
        for i in np.flatnonzero(d_a):
            ka = {k: v for k, v in i_a[i].items() if k.startswith("jl/")}
            kb = {k: v for k, v in i_b[i].items() if k.startswith("jl/")}
            want = ka if exposure else {k: v for k, v in ka.items() if k[3:] in jol.AO_COUNTERS}
            assert kb == want, (ka, kb)
            ends.append(kb)
    rows_a = [json.loads(x) for x in (tmp_path / f"base_{exposure}.jsonl").read_text().splitlines()]
    rows_b = [json.loads(x) for x in (tmp_path / f"new_{exposure}.jsonl").read_text().splitlines()]
    if not exposure:
        rows_a = [{k: v for k, v in r.items() if k not in jol.COPIER_COUNTERS} for r in rows_a]
    assert rows_a == rows_b
    A.close()
    B.close()
    return {"calls": calls, "ends": ends, "sampled": sampled_log, "executed": ex_b, "B": B}


@pytest.fixture(scope="module")
def v3_run(tmp_path_factory):
    return run_lockstep(tmp_path_factory.mktemp("v3"), exposure=False, steps=4000)


def test_trimmed_layer_plays_as_the_base_layer_v3(v3_run):
    """exposure off: same decisions, both exit paths and AO1 swaps exercised (not a vacuous pass)."""
    c, ends = v3_run["calls"], v3_run["ends"]
    tot = {k: sum(e[f"jl/{k}"] for e in ends) for k in jol.AO_COUNTERS}
    assert c["lt2"] >= 50 and c["decode"] >= 20, c
    assert tot["swaps"] >= 5 and tot["changing"] >= 3, tot
    assert tot["noop_lt2"] >= c["lt2"] and c["ante_checked"] >= 100
    assert not any(k.startswith("jl/") and k[3:] in jol.COPIER_COUNTERS for e in ends for k in e)


def test_trimmed_layer_plays_as_the_base_layer_stage_c(tmp_path):
    """exposure on (the default, Stage C): every counter and log line as the base layer's, copier counters included."""
    out = run_lockstep(tmp_path, exposure=True, steps=1500)
    assert out["calls"]["lt2"] == 0 and out["calls"]["decode"] >= 20


def test_a7_training_route_replaces_only_nextround(v3_run):
    """A7, training route: an executed action differs from the sampled one only when both are NextRound (the index
    re-resolved after AO1's swaps; the swaps leave NextRound's index where it was in these games)."""
    assert len(v3_run["sampled"]) == len(v3_run["executed"])
    for sampled, executed in zip(v3_run["sampled"], v3_run["executed"]):
        for (a, ta), (e, te) in zip(sampled, executed):
            assert a == e or (ta == NEXT_ROUND and te == NEXT_ROUND), (a, ta, e, te)
    assert sum(e["jl/swaps"] for e in v3_run["ends"]) >= 5, "no AO1 swaps: the check exercised nothing"


def test_v3_layer_config_and_width():
    """The width check is gone (the swaps-off check stays); the default config is byte-stable."""
    vec = make_vec("C")
    assert "exposure" not in jol.JokerOrderLayer(vec, "ao1").config()
    assert jol.JokerOrderLayer(vec, "record", exposure=False).config()["exposure"] is False
    vec.close()


# ---------------------------------------------------------------------------------------------- A7, evaluation route
class Recorder:
    """A policy stand-in that records each predict call: the chosen entry (type, entity, cards) in the table it chose
    from. `choose` picks the action (a network's greedy predict, or the driver)."""

    def __init__(self, env, choose) -> None:
        from balatro_wrappers import run_wrapper_of
        self.rw, self.choose, self.calls = run_wrapper_of(env), choose, []

    def predict(self, obs, action_masks=None, deterministic=False):
        assert deterministic, "play_seed asks for the greedy choice"
        a = int(self.choose(obs, action_masks))
        fa = self.rw.action_table[a]
        self.calls.append((int(fa.action_type), fa.entity_target, None if fa.card_target is None else list(fa.card_target)))
        return np.array(a), None


def eval_env():
    from evaluate import make_env
    from rust_shop_panel import HandEventWrapper
    env = HandEventWrapper(make_env(**FLAGS))
    env.exec_log = []
    return env


def check_only_ao1(rec: Recorder, exec_log: list) -> int:
    """Executed steps = the policy's choices in order, plus AO1's swap runs, each followed by a chosen NextRound.
    Returns the number of AO1 swaps."""
    agent = [(r["type"], r["entity"], r["cards"]) for r in exec_log if not r["scripted"]]
    assert agent == rec.calls
    swaps = 0
    for k, r in enumerate(exec_log):
        if r["scripted"]:
            assert r["type"] == SWAP_L and r["phase"] == "shop", r
            nxt = next(x for x in exec_log[k + 1:] if not x["scripted"])
            assert nxt["type"] == NEXT_ROUND, nxt
            swaps += 1
    return swaps


def test_v3ao1_arm_is_network_plus_ao1():
    """The arm's flags: nothing but AO1; not a Stage C arm; listed in V3_ARMS (test_ao_rule scans it)."""
    assert rss.ARMS["V3AO1"] == dict(scripted=False, money=False, ao=True, ao_antes=jor.ANTES_AO1)
    assert rss.V3_ARMS == ("V3AO1",) and not rss.stage_c_arm("V3AO1")
    ctrl = rss.ShopController("V3AO1")
    assert ctrl.lh_player is None and not (ctrl.rao or ctrl.rb or ctrl.rr or ctrl.b1 or ctrl.dc or ctrl.aov or ctrl.af
                                           or ctrl.oh or ctrl.s26 or ctrl.s26c or ctrl.ao2 or ctrl.k or ctrl.pack_rules
                                           or ctrl.search or ctrl.deck or ctrl.r33sh)


def test_a7_evaluation_route_untrained_network():
    """A fresh MaskablePPO (no stored model) plays greedily: every executed agent action is its choice, sell_rule
    None."""
    from sb3_contrib import MaskablePPO
    env = eval_env()
    net = MaskablePPO("MultiInputPolicy", env, n_steps=64, batch_size=64, seed=0, device="cpu")
    assert getattr(net.policy, "sell_rule", None) is None
    rec = Recorder(env, lambda obs, m: net.predict(obs, action_masks=m, deterministic=True)[0])
    for seed in (1098001, 1098002):
        ctrl = rss.ShopController("V3AO1")
        env.exec_log, rec.calls = [], []
        row = rss.play_seed(env, rec, ctrl, seed)
        check_only_ao1(rec, env.exec_log)
        assert row["masked_taken"] == 0 and "ao_log" in row


class InjectAtFirstShop(gym.Wrapper):
    """Under the logging wrapper: the reset plays deal SHOP_DEAL to its first shop (menu_driver, 4 steps, unlogged) and
    installs a saved Stage C board there (`tests/fixtures/shop26c_boards.json.gz`, as test_shop26c_native does)."""

    def __init__(self, env, text: str) -> None:
        super().__init__(env)
        self.text = text

    def action_masks(self):
        return self.env.action_masks()

    def reset(self, **kw):
        from balatro_wrappers import run_wrapper_of
        obs, info = self.env.reset(**kw)
        rw, rng, n = run_wrapper_of(self.env), np.random.default_rng(SHOP_DEAL), 0
        while rw._phase() != "shop":  # noqa: SLF001
            t = [[int(f.action_type), f.entity_target, f.card_target] for f in rw.action_table]
            obs = self.env.step(S.menu_driver(rng, np.asarray(self.env.action_masks(), bool), t, obs))[0]
            n += 1
            assert n <= 4, f"deal {SHOP_DEAL} no longer reaches its first shop in 4 menu_driver steps"
        route = S.PyRoute.__new__(S.PyRoute)            # PyRoute.inject on this stack
        route.env, route.rw, route.base, route.hs, route.sw = self.env, rw, rw.env, self.env.env, self.env
        return route.inject(self.text, table_seed=None), info


def test_a7_evaluation_route_with_ao1_swaps():
    """Saved moving boards at a shop exit the policy chooses: AO1 swaps, every other step is the policy's choice."""
    import gzip

    from jackdaw.core.game import _to_json
    from rust_shop_panel import HandEventWrapper
    from evaluate import make_env
    boards = json.load(gzip.open(ROOT / "tests/fixtures/shop26c_boards.json.gz"))
    moving = sorted(k for k, b in boards.items() if b["moves"] > 0)[:3]
    rng = np.random.default_rng(1098010)
    swaps = changed = 0
    for name in moving:
        env = HandEventWrapper(InjectAtFirstShop(make_env(**FLAGS), json.dumps(_to_json(boards[name]["d"]))))
        env.exec_log = []

        def choose(obs, m):
            rw = rec.rw
            t = [[int(f.action_type), f.entity_target, f.card_target] for f in rw.action_table]
            if rw._phase() == "shop":                   # noqa: SLF001 (leave at once: AO1 fires on the saved board)
                return next(k for k in np.flatnonzero(m) if t[k][0] == NEXT_ROUND)
            return S.menu_driver(rng, np.asarray(m, bool), t, obs)
        rec = Recorder(env, choose)
        row = rss.play_seed(env, rec, rss.ShopController("V3AO1"), SHOP_DEAL)
        swaps += check_only_ao1(rec, env.exec_log)
        changed += sum(int(f["changed"]) for f in row["ao_log"])
    assert swaps >= 3 and changed >= 3, (swaps, changed)
