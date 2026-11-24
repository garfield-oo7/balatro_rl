"""shop26 Stage C W1, test T6 (flag off changes nothing), native route: per-step hashes of every output of the native
env at the shop19 F flags (obs v2, discard menu, 640 actions, shop rows, 600 steps; `shop19_mac_lanes.sh:123`).

Run once with the base module (built at the W1 starting commit) and once with the W1 module, on the same checkout's
scripts; the two files must be byte-identical. No scripted step is called (the flag-off route).
    PYTHONPATH=<pyroot> python -I golden_w1.py ROOT MODEL OUT.jsonl
ROOT: a checkout (its scripts/ and tests/ are imported). MODEL: a shop13c final zip (greedy driver; "-" skips it).

Segments (deals 979000-979039: no Stage C block):
1. model: deals 979000-979007 seeded, the model greedy;
2. menu: deals 979010-979029 seeded, `shop09_support.menu_driver` (reaches shops and later antes);
3. unseeded: one env with a fixed constructor `rng_seed`, reset unseeded twice, menu driver;
4. vector: a 3-env NativeVecEnv (fixed rng_seeds, max_steps 40, so autoresets and truncations happen), seeded once,
   menu driver, 300 joint steps.
Per record: each obs key's dtype, shape and sha256, the table, the mask, reward, term, trunc, info (canonical JSON), the
table generator state, the engine's state_hash, wrapper_state_json (sha256), the over-cap counts, game seed and
episode counter (the vector: per env, plus reset_infos)."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np

ROOT, MODEL, OUT = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
import shop09_support as S  # noqa: E402

FLAGS = dict(honest_menu=True, discard_menu=True, actions=640, shop_actions=True, obs_version="v2", max_steps=600)


def h(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()[:24]


def canon(v):
    if isinstance(v, dict):
        return {str(k): canon(x) for k, x in sorted(v.items(), key=lambda kv: str(kv[0]))}
    if isinstance(v, tuple):
        return {"__tuple__": [canon(x) for x in v]}
    if isinstance(v, list):
        return [canon(x) for x in v]
    if isinstance(v, bool):
        return {"__bool__": v}
    if isinstance(v, int):
        return {"__int__": str(v)}
    if isinstance(v, str) or v is None:
        return v
    if isinstance(v, float):
        return {"__f__": repr(v)}
    if isinstance(v, np.generic):
        return {"__np__": [v.dtype.str, repr(v.item())]}
    if isinstance(v, np.ndarray):
        return [v.dtype.str, list(v.shape), h(np.ascontiguousarray(v).tobytes())]
    return f"<{type(v).__name__}>"


def obs_h(obs: dict) -> dict:
    return {k: [str(np.asarray(v).dtype), list(np.asarray(v).shape), h(np.ascontiguousarray(v).tobytes())]
            for k, v in sorted(obs.items())}


def table_of(env) -> list:
    return [[int(t), None if e is None else int(e), None if c is None else [int(i) for i in c]] for t, e, c in env.table_tuples()]


def rec_env(env, tag, obs, rew=None, term=False, trunc=False, info=None) -> dict:
    n = env.native
    return {"tag": tag, "obs": obs_h(obs), "table": h(json.dumps(table_of(env)).encode()),
            "mask": h(np.asarray(env.action_masks(), dtype=bool).tobytes()),
            "r": None if rew is None else repr(float(rew)), "term": bool(term), "trunc": bool(trunc),
            "info": canon(info or {}), "rng": [str(x) for x in n.np_rng_state], "sh": n.state_hash(),
            "ws": h(n.wrapper_state_json().encode()), "over_cap": list(n.over_cap),
            "game_seed": n.game_seed, "episode_count": int(n.episode_count)}


def play(f, env, tag: str, obs, steps: int, choose) -> int:
    k = 0
    for t in range(steps):
        m = np.asarray(env.action_masks(), dtype=bool)
        a = choose(obs, m)
        obs, rew, term, trunc, info = env.step(a)
        f.write(json.dumps(rec_env(env, f"{tag}:{t}:{a}", obs, rew, term, trunc, info)) + "\n")
        k += 1
        if term or trunc:
            break
    return k


def main() -> None:
    from native_env import NativeEnv, make_native_env
    from native_vec_env import NativeVecEnv
    counts: dict[str, int] = {}
    with OUT.open("w") as f:
        env = make_native_env(seed_prefix="S26G", **FLAGS)
        runs = [(d, "menu") for d in range(979010, 979030)]
        if MODEL != "-":
            from sb3_contrib import MaskablePPO
            model = MaskablePPO.load(MODEL, device="cpu")
            runs = [(d, "model") for d in range(979000, 979008)] + runs
        for deal, driver in runs:
            obs, info = env.reset(seed=deal)
            f.write(json.dumps(rec_env(env, f"{deal}:reset", obs, info=info)) + "\n")
            rng = np.random.default_rng(deal)
            if driver == "model":
                choose = lambda o, m: int(model.predict(o, action_masks=m, deterministic=True)[0])  # noqa: E731
            else:
                choose = lambda o, m: S.menu_driver(rng, m, table_of(env), o)  # noqa: E731
            counts[driver] = counts.get(driver, 0) + 1 + play(f, env, str(deal), obs, 600, choose)
        env = NativeEnv(seed_prefix="S26U", rng_seed=4_242_888, **FLAGS)
        rng = np.random.default_rng(979040)
        for k in range(2):
            obs, info = env.reset()
            f.write(json.dumps(rec_env(env, f"unseeded{k}:reset", obs, info=info)) + "\n")
            counts["unseeded"] = counts.get("unseeded", 0) + 1 + play(
                f, env, f"unseeded{k}", obs, 300, lambda o, m: S.menu_driver(rng, m, table_of(env), o))
        vflags = {**FLAGS, "max_steps": 40}
        venv = NativeVecEnv(["S26V0", "S26V1", "S26V2"], threads=1, rng_seeds=[21, 22, 23], **vflags)
        venv.seed(979050)
        obs = venv.reset()
        rng = np.random.default_rng(979050)

        def vrec(tag, obs, rew=None, dones=None, infos=None):
            v = venv._vec  # noqa: SLF001
            return {"tag": tag, "obs": obs_h(obs), "r": None if rew is None else [repr(float(x)) for x in rew],
                    "dones": None if dones is None else [bool(x) for x in dones], "infos": canon(infos or []),
                    "reset_infos": canon(list(venv.reset_infos)),
                    "envs": [{"rng": [str(x) for x in v.np_rng_state(i)], "sh": v.state_hash(i),
                              "ws": h(v.wrapper_state_json(i).encode()), "seed": v.game_seed(i),
                              "table": h(json.dumps(v.table_tuples_one(i)).encode())} for i in range(venv.num_envs)],
                    "masks": h(venv.action_masks().tobytes())}

        f.write(json.dumps(vrec("vec:reset", obs)) + "\n")
        resets = 0
        for t in range(300):
            masks = venv.action_masks()
            acts = np.array([S.menu_driver(rng, masks[i], [list(x) for x in venv.table_of(i)], {k: v[i] for k, v in obs.items()})
                             for i in range(venv.num_envs)])
            obs, rew, dones, infos = venv.step(acts)
            resets += int(np.sum(dones))
            f.write(json.dumps(vrec(f"vec:{t}:{acts.tolist()}", obs, rew, dones, infos)) + "\n")
        counts["vector"] = 301
        counts["vector_autoresets"] = resets
        venv.close()
    n = sum(1 for _ in OUT.open())
    print(OUT, n, json.dumps(counts))


if __name__ == "__main__":
    main()
