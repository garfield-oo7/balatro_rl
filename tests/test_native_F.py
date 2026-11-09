"""Piece F (native vector env): `scripts/native_vec_env.NativeVecEnv` against SB3's `DummyVecEnv` (G4), retained
results (plan amendment 1), the attribute protocol, MaskablePPO load/predict (G2) and a real rollout + update (G7).

* G4-native: `NativeVecEnv(n)` vs `DummyVecEnv([NativeEnv(prefix i) ...])` (independent single envs), n = 1 and 8,
  actions 500 and 640, with and without the discard menu, 1/3/8 threads. Script: `seed(s)` + `reset()`, steps,
  `seed(s')` + `reset()`, steps, unseeded `reset()`, steps; a 60-step cap and dead-end actions on a per-env schedule
  so envs end (terminated, truncated, dead end) at different steps. Every step: obs, rewards, dones, infos (with
  `terminal_observation` and `TimeLimit.truncated`), `reset_infos`, masks, bit for bit, types and key order included.
* G4-python: the same against `DummyVecEnv` of the Python stack (`train_ppo_baseline.make_env(i, True, cap,
  wrapped=True, honest_menu=True, ...)`), n = 4, run07 and run10, each in its own process (the Python stack's
  action-space size is process-wide).
* G2: `MaskablePPO.load(run07_s1 / run10_s1, env=NativeVecEnv(...))` and deterministic predictions equal to those on
  DummyVecEnv of the Python stack.
* G7: `MaskablePPO.load(ckpt, env, n_steps=64, batch_size=64, n_epochs=1)`, `set_random_seed`, `learn(128)` with
  the training stats callback, once on DummyVecEnv of the Python stack and once on NativeVecEnv (2 envs, torch 1
  thread): rollout buffer fields and the parameters after the update compared bit for bit.

Game seeds 785701-785899. Run: `pytest -q tests/test_native_F.py` (G2/G7 need the checkpoints, `NOBS_CKPT_DIR` or
`~/jru/stage2_1113/ckpt`). The subprocess parts run as `python tests/test_native_F.py MODE ENV`.
"""
from __future__ import annotations

import copy
import json
import os
import struct
import subprocess
import sys
from collections import OrderedDict
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
bn = pytest.importorskip("balatro_native") if __name__ != "__main__" else __import__("balatro_native")

CKPT_DIR = Path(os.environ.get("NOBS_CKPT_DIR", str(Path.home() / "jru/stage2_1113/ckpt")))
FLAGS = {"run07": dict(honest_menu=True, discard_menu=False, actions=500),
         "run10": dict(honest_menu=True, discard_menu=True, actions=640)}


# ---------------------------------------------------------------- bit-for-bit comparison
def same(a, b, where: str = "") -> None:
    """Equal values of equal types: arrays by dtype, shape and bytes; floats by bits; dicts with key order."""
    assert type(a) is type(b), f"{where}: type {type(a).__name__} vs {type(b).__name__}"
    if isinstance(a, dict):
        assert list(a) == list(b), f"{where}: keys {list(a)} vs {list(b)}"
        for k in a:
            same(a[k], b[k], f"{where}.{k}")
    elif isinstance(a, np.ndarray):
        assert (a.dtype, a.shape) == (b.dtype, b.shape), f"{where}: {a.dtype}{a.shape} vs {b.dtype}{b.shape}"
        assert a.tobytes() == b.tobytes(), f"{where}: values differ at {np.flatnonzero(a.reshape(-1) != b.reshape(-1))[:10]}"
    elif isinstance(a, (list, tuple)):
        assert len(a) == len(b), f"{where}: len {len(a)} vs {len(b)}"
        for i, (x, y) in enumerate(zip(a, b)):
            same(x, y, f"{where}[{i}]")
    elif isinstance(a, float):
        assert struct.pack("<d", a) == struct.pack("<d", b), f"{where}: {a!r} vs {b!r}"
    elif isinstance(a, np.generic):
        assert a.dtype == b.dtype and a.tobytes() == b.tobytes(), f"{where}: {a!r} vs {b!r}"
    else:
        assert a == b, f"{where}: {a!r} vs {b!r}"


def pick(mask: np.ndarray, i: int, t: int) -> int:
    """The fixed script: a legal action by a hash of (env, step); a dead-end action on a per-env schedule."""
    if t % 41 == 7 + 3 * i:
        return len(mask) - 1                       # dead end unless the table fills the space
    legal = np.flatnonzero(mask)
    h = ((i + 1) * 0x9E3779B97F4A7C15 ^ (t + 1) * 0xBF58476D1CE4E5B9) & (2**64 - 1)
    return int(legal[(h >> 11) % len(legal)]) if len(legal) else len(mask) - 1


def lockstep(a, b, seeds: list, steps: int, label: str) -> dict:
    """Drive VecEnvs `a` and `b` with the same script; compare everything after every call."""
    from sb3_contrib.common.maskable.utils import get_action_masks, is_masking_supported
    n = a.num_envs
    stats = {"steps": 0, "dones": 0, "truncated": 0, "terminated_like": 0, "dead_ends": 0}
    assert is_masking_supported(a) and is_masking_supported(b)
    t_global = 0
    for phase, s in enumerate(seeds):
        if s is not None:
            same(a.seed(s), b.seed(s), f"{label} seed()")
        oa, ob = a.reset(), b.reset()
        same(oa, ob, f"{label} reset {phase}")
        same(a.reset_infos, b.reset_infos, f"{label} reset_infos {phase}")
        for t in range(steps):
            ma, mb = get_action_masks(a), get_action_masks(b)
            same(ma, mb, f"{label} masks p{phase} t{t}")
            acts = np.array([pick(ma[i], i, t_global) for i in range(n)])
            ra, rb = a.step(acts), b.step(acts)
            where = f"{label} p{phase} t{t}"
            for k, (x, y) in enumerate(zip(ra, rb)):
                same(x, y, f"{where} out[{k}]")
            same(a.reset_infos, b.reset_infos, f"{where} reset_infos")
            for info, d in zip(ra[3], ra[2]):
                stats["dones"] += int(d)
                stats["truncated"] += int(info["TimeLimit.truncated"])
                stats["dead_ends"] += int("run/dead_end" in info)
                stats["terminated_like"] += int(bool(d) and not info["TimeLimit.truncated"])
            stats["steps"] += n
            t_global += 1
    return stats


def test_same_is_strict():
    """Negative controls for the comparison: one float32 bit, key order, a Python type, a float's last bit."""
    x = {"a": np.zeros(3, np.float32), "b": 1.0}
    y = copy.deepcopy(x)
    y["a"].view(np.uint32)[1] ^= 1
    for bad in (y, {"b": 1.0, "a": x["a"]}, {"a": x["a"], "b": 1}, {"a": x["a"], "b": float(np.nextafter(1.0, 2.0))}):
        with pytest.raises(AssertionError):
            same(x, bad)
    same(x, copy.deepcopy(x))


# ---------------------------------------------------------------- G4-native (in process)
@pytest.mark.parametrize("cap", [6, 60])
@pytest.mark.parametrize("n,threads", [(1, 1), (8, 3), (8, 8)])
@pytest.mark.parametrize("discard_menu,actions", [(False, 500), (True, 640), (False, 640), (True, 500)])
def test_G4_vec_equals_dummy_of_native_envs(n, threads, discard_menu, actions, cap):
    from stable_baselines3.common.vec_env import DummyVecEnv

    from native_env import NativeEnv
    from native_vec_env import NativeVecEnv
    kw = dict(honest_menu=True, discard_menu=discard_menu, actions=actions, max_steps=cap)
    prefixes = [f"FVN{i}" for i in range(n)]
    a = NativeVecEnv(prefixes, threads=threads, **kw)
    b = DummyVecEnv([lambda p=p: NativeEnv(seed_prefix=p, **kw) for p in prefixes])
    st = lockstep(a, b, [785701, 785751, None], 90, f"n{n} A{actions} dm{discard_menu}")
    print(st)
    assert st["dones"] > 0 and st["truncated"] > 0 and st["dead_ends"] > 0 and st["terminated_like"] > 0
    if cap == 6:
        assert st["truncated"] > st["dead_ends"]           # the step cap truncates too
    same(a.get_attr("seed_prefix"), b.get_attr("seed_prefix"), "seed_prefix")
    a.close()
    b.close()


def test_attribute_protocol():
    from stable_baselines3.common.vec_env import DummyVecEnv

    from native_env import NativeEnv
    from native_vec_env import NativeEnvSlot, NativeVecEnv, make_native_vec_env
    a = make_native_vec_env(4, seed_prefix="FVA", honest_menu=True, discard_menu=True, actions=640, threads=2)
    b = DummyVecEnv([lambda i=i: NativeEnv(seed_prefix=f"FVA{i}", discard_menu=True, actions=640) for i in range(4)])
    assert isinstance(a.envs[0], NativeEnvSlot) and isinstance(a, NativeVecEnv)
    assert a.observation_space == b.observation_space and a.action_space == b.action_space
    assert (a.render_mode, a.metadata) == (b.render_mode, b.metadata)
    a.seed(785801), b.seed(785801)
    same(a.reset(), b.reset(), "reset")
    for name in ("action_masks", "table_tuples", "seed_prefix", "render_mode", "nonexistent_attr"):
        assert a.has_attr(name) == b.has_attr(name), name
    same(a.get_attr("seed_prefix", [3, 1]), b.get_attr("seed_prefix", [3, 1]), "get_attr indices")
    same(a.env_method("action_masks", indices=[2, 0]), b.env_method("action_masks", indices=[2, 0]), "masks indices")
    same(a.env_method("action_masks", indices=1), b.env_method("action_masks", indices=1), "masks one index")
    same(a.action_masks(), np.stack(b.env_method("action_masks")), "stacked masks")
    same(a.env_method("table_tuples"), b.env_method("table_tuples"), "table_tuples")
    same([e.native.state_hash() for e in a.envs], [e.native.state_hash() for e in b.envs], "state hash")
    same([e.native.np_rng_state for e in a.envs], [e.native.np_rng_state for e in b.envs], "rng state")
    same([e.native.wrapper_state_json() for e in a.envs], [e.native.wrapper_state_json() for e in b.envs], "ws")
    a.set_attr("tag", 7, indices=[0, 2]), b.set_attr("tag", 7, indices=[0, 2])
    same(a.get_attr("tag", [0, 2]), b.get_attr("tag", [0, 2]), "set_attr")
    from stable_baselines3.common.monitor import Monitor
    same(a.env_is_wrapped(Monitor), b.env_is_wrapped(Monitor), "env_is_wrapped")
    # env_method("step") steps env i alone (no autoreset), as DummyVecEnv calls the env itself
    m = a.action_masks()
    act = int(np.flatnonzero(m[1])[0])
    same(a.env_method("step", act, indices=[1]), b.env_method("step", act, indices=[1]), "env_method step")
    same(a.env_method("reset", indices=[3], seed=785805), b.env_method("reset", indices=[3], seed=785805), "env reset")
    acts = np.array([int(np.flatnonzero(r)[0]) for r in a.action_masks()])
    same(a.step(acts), b.step(acts), "step after per-env calls")
    a.set_options({"x": 1}), b.set_options({"x": 1})
    same(a.reset(), b.reset(), "reset with options (ignored by the env)")
    a.close()
    with pytest.raises(RuntimeError):
        a.reset()


def test_retained_results_are_never_overwritten():
    from native_vec_env import make_native_vec_env
    a = make_native_vec_env(3, seed_prefix="FVR", discard_menu=True, actions=640, max_steps=20, threads=3)
    a.seed(785811)
    kept, copies = [], []
    obs = a.reset()
    kept.append(obs), copies.append(copy.deepcopy(obs))
    t = 0
    while t < 120:
        m = a.action_masks()
        kept.append(m), copies.append(m.copy())
        res = a.step(np.array([pick(m[i], i, t) for i in range(3)]))
        kept.append(res), copies.append(copy.deepcopy(res))
        res[1][:] += 1.0                           # MaskablePPO adds the bootstrap in place: must touch nothing else
        copies[-1][1][:] += 1.0
        t += 1
        if t == 60:
            a.seed(785821)
            obs = a.reset()
            kept.append(obs), copies.append(copy.deepcopy(obs))
    assert any("terminal_observation" in i for r in kept if isinstance(r, tuple) for i in r[3])
    a.close()
    for k, (x, y) in enumerate(zip(kept, copies)):
        same(x, y, f"kept[{k}]")


# ---------------------------------------------------------------- the Python stack (subprocesses)
def _py_dummy(name: str, n: int, prefix: str, cap: int):
    from stable_baselines3.common.vec_env import DummyVecEnv

    import rust_score as rs
    import train_ppo_baseline as tpb
    rs.set_rng_mode("copy")
    f = FLAGS[name]
    return DummyVecEnv([tpb.make_env(i, True, cap, wrapped=True, honest_menu=True, discard_menu=f["discard_menu"],
                                     actions=f["actions"], seed_prefix=prefix) for i in range(n)])


def _native_vec(name: str, n: int, prefix: str, cap: int, threads: int = 2):
    from native_vec_env import make_native_vec_env
    return make_native_vec_env(n, seed_prefix=prefix, max_steps=cap, threads=threads, **FLAGS[name])


def main_pystack(name: str) -> dict:
    out = {}
    for cap, seeds in ((60, [785831, 785841, None]), (6, [785871, None, 785875])):
        b = _py_dummy(name, 4, "FVP", cap)
        a = _native_vec(name, 4, "FVP", cap, threads=4)
        st = lockstep(a, b, seeds, 60, f"pystack {name} cap {cap}")
        out[f"cap{cap}"] = st
        out["dones"] = out.get("dones", 0) + st["dones"]
        out["dead_ends"] = out.get("dead_ends", 0) + st["dead_ends"]
        out["truncated"] = out.get("truncated", 0) + st["truncated"]
    return out


def main_g2(name: str) -> dict:
    """Load the checkpoint on NativeVecEnv and on DummyVecEnv of the Python stack; deterministic predictions on the
    same states must agree (and the env stepped by them stays equal)."""
    import torch
    from sb3_contrib import MaskablePPO
    from sb3_contrib.common.maskable.utils import get_action_masks
    torch.set_num_threads(1)
    ck = CKPT_DIR / f"{name}_s1_final.zip"
    out = {}
    venvs = {"python": _py_dummy(name, 4, "FVG", 600), "native": _native_vec(name, 4, "FVG", 600)}
    models = {k: MaskablePPO.load(str(ck), env=v, device="cpu") for k, v in venvs.items()}
    for v in venvs.values():
        v.seed(785851)
    obs = {k: v.reset() for k, v in venvs.items()}
    same(obs["native"], obs["python"], "G2 reset")
    acts_log = []
    for t in range(150):
        acts = {}
        for k, v in venvs.items():
            m = get_action_masks(v)
            acts[k], _ = models[k].predict(obs[k], action_masks=m, deterministic=True)
        same(acts["native"], acts["python"], f"G2 t{t} actions")
        acts_log.append(acts["native"].tolist())
        res = {k: venvs[k].step(acts[k]) for k in venvs}
        for j, (x, y) in enumerate(zip(res["native"], res["python"])):
            same(x, y, f"G2 t{t} out[{j}]")
        out["dones"] = out.get("dones", 0) + int(res["native"][2].sum())
        obs = {k: r[0] for k, r in res.items()}
    out["steps"] = 150 * 4
    out["distinct_actions"] = len({a for r in acts_log for a in r})
    return out


def main_g7(name: str) -> dict:
    """One rollout (64 steps x 2 envs) and one update from the checkpoint on each route; buffers and parameters."""
    import torch
    from sb3_contrib import MaskablePPO

    import train_ppo_baseline as tpb
    ck = CKPT_DIR / f"{name}_s1_final.zip"
    got = {}
    for route in ("python", "native"):
        torch.set_num_threads(1)
        torch.manual_seed(0)
        env = _py_dummy(name, 2, "FVL", 600) if route == "python" else _native_vec(name, 2, "FVL", 600)
        model = MaskablePPO.load(str(ck), env=env, device="cpu", n_steps=64, batch_size=64, n_epochs=1,
                                 tensorboard_log=None, verbose=0)
        model.set_random_seed(785861)                # torch, numpy, action space and env.seed(785861)
        cb = tpb.stats_callback(dead_end_log=None)
        model.learn(total_timesteps=128, callback=[cb], reset_num_timesteps=True)
        rb = model.rollout_buffer
        d = {f"obs/{k}": v.copy() for k, v in rb.observations.items()}
        for f in ("actions", "action_masks", "rewards", "episode_starts", "values", "log_probs", "returns", "advantages"):
            d[f] = getattr(rb, f).copy()
        for k, v in model.policy.state_dict().items():
            d[f"param/{k}"] = v.detach().cpu().numpy().copy()
        d["cb"] = {"episodes": cb.episodes, "antes": list(cb.antes), "rounds": list(cb.rounds), "wins": list(cb.wins),
                   "dead_ends": cb.dead_ends, "truncations": cb.truncations,
                   "shares": {k: list(v) for k, v in cb.action_shares.items()}}
        d["num_timesteps"] = model.num_timesteps
        got[route] = d
        env.close()
    ref = MaskablePPO.load(str(ck), device="cpu").policy.state_dict()
    changed = sum(int(not np.array_equal(ref[k].numpy(), got["native"][f"param/{k}"])) for k in ref)
    assert changed > 0, "the update changed no parameter"
    a, b = got["native"], got["python"]
    same(list(a), list(b), "G7 fields")
    for k in a:
        same(a[k], b[k], f"G7 {k}")
    p0 = {k: v for k, v in a.items() if k.startswith("param/")}
    return {"fields": len(a), "params": len(p0), "params_changed_by_update": changed, "param_values": int(sum(v.size for v in p0.values())),
            "rollout_steps": int(a["rewards"].size), "episode_starts": int(a["episode_starts"].sum()),
            "cb_episodes": a["cb"]["episodes"], "masks_true": int(a["action_masks"].sum())}


def _sub(mode: str, name: str) -> dict:
    r = subprocess.run([sys.executable, __file__, mode, name], capture_output=True, text=True, cwd=ROOT)
    assert r.returncode == 0, f"{mode} {name}:\n{r.stdout[-3000:]}\n{r.stderr[-6000:]}"
    line = [x for x in r.stdout.splitlines() if x.startswith("RESULT ")][-1]
    print(mode, name, line)
    return json.loads(line[len("RESULT "):])


@pytest.mark.parametrize("name", ["run07", "run10"])
def test_G4_vec_equals_dummy_of_python_stack(name):
    pytest.importorskip("jackdaw._core")
    st = _sub("pystack", name)
    assert st["dones"] > 0 and st["dead_ends"] > 0 and st["cap6"]["truncated"] > st["cap6"]["dead_ends"]


@pytest.mark.parametrize("name", ["run07", "run10"])
def test_G2_load_and_predict(name):
    if not (CKPT_DIR / f"{name}_s1_final.zip").exists():
        pytest.skip(f"no checkpoint in {CKPT_DIR}")
    _sub("g2", name)


@pytest.mark.parametrize("name", ["run07", "run10"])
def test_G7_rollout_and_update(name):
    if not (CKPT_DIR / f"{name}_s1_final.zip").exists():
        pytest.skip(f"no checkpoint in {CKPT_DIR}")
    st = _sub("g7", name)
    assert st["rollout_steps"] == 128


if __name__ == "__main__":
    mode, name = sys.argv[1], sys.argv[2]
    res = {"pystack": main_pystack, "g2": main_g2, "g7": main_g7}[mode](name)
    print("RESULT " + json.dumps(res))


# ---------------------------------------------------------------- G4 for shop03 (integration after pieces F and S)
@pytest.mark.parametrize("cap", [6, 60])
@pytest.mark.parametrize("n,threads", [(1, 1), (8, 3)])
def test_G4_vec_shop03_equals_dummy_of_native_envs(n, threads, cap):
    """The shop02/shop03 env (`shop_actions=True`, run10 menus, 640 actions) through NativeVecEnv equals DummyVecEnv of
    single native envs (piece S proved the single env against the Python reference)."""
    from stable_baselines3.common.vec_env import DummyVecEnv

    from native_env import NativeEnv
    from native_vec_env import NativeVecEnv
    kw = dict(honest_menu=True, discard_menu=True, actions=640, max_steps=cap, shop_actions=True)
    prefixes = [f"FVS{i}" for i in range(n)]
    a = NativeVecEnv(prefixes, threads=threads, **kw)
    b = DummyVecEnv([lambda p=p: NativeEnv(seed_prefix=p, **kw) for p in prefixes])
    assert "shop_actions" in a.observation_space.spaces
    st = lockstep(a, b, [785801, 785851, None], 90, f"shop03 n{n}")
    print(st)
    assert st["dones"] > 0
    a.close()
    b.close()
