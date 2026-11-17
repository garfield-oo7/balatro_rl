"""shop09 H4 (flag-off identity), training route: per-step hashes of every output of the native env at obs v1.

Run once with the pre-change module (the shop08 acceptance venv: native/ is unchanged since that build) and once with
the shop09 module, both at v1 (the default) and on the same checkout's scripts; the two files must be identical.
    python -I golden_nat.py ROOT MODEL OUT.jsonl
ROOT: a checkout (its scripts/ and tests/ are imported). MODEL: a shop04c final zip (greedy driver).

Segments (the shop03 flags of tests/shop09_support.py: honest + discard menus, 640 actions, shop rows):
1. model: deals 909700-909711 seeded, the model greedy;
2. random: deals 909720-909727 seeded, a seeded random-legal driver;
3. unseeded: one env with a fixed constructor `rng_seed`, reset unseeded twice (game seeds S9U_0, S9U_1), random play;
4. vector: a 3-env NativeVecEnv (fixed rng_seeds, max_steps 40, so autoresets happen), seeded once, random play;
5. fixtures: every H1 fixture member (A and B) of tests/test_shop09_h1.py installed on the native route at v1
   (shop09_support.NatRoute; its companion Python route runs the setup ops).
Per record: each obs key's dtype, shape and sha256, the table, the mask, reward, term, trunc, info (canonical JSON), the
table generator state, the engine's state_hash, wrapper_state_json (sha256) and the over-cap counts."""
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


def rec_env(env, tag, obs, rew=None, term=False, trunc=False, info=None) -> dict:
    n = env.native
    return {"tag": tag, "obs": obs_h(obs), "table": h(json.dumps(env.table_tuples()).encode()),
            "mask": h(np.asarray(env.action_masks(), dtype=bool).tobytes()),
            "r": None if rew is None else repr(float(rew)), "term": bool(term), "trunc": bool(trunc),
            "info": canon(info or {}), "rng": [str(x) for x in n.np_rng_state], "sh": n.state_hash(),
            "ws": h(n.wrapper_state_json().encode()), "over_cap": list(n.over_cap),
            "game_seed": n.game_seed, "episode_count": int(n.episode_count)}


def legal_random(rng, m: np.ndarray, n_table: int) -> int:
    return int(rng.choice(np.flatnonzero(m))) if m.any() else n_table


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
    from sb3_contrib import MaskablePPO

    from native_env import make_native_env
    from native_vec_env import NativeVecEnv
    model = MaskablePPO.load(MODEL, device="cpu")
    counts: dict[str, int] = {}
    with OUT.open("w") as f:
        # 1-2: seeded natural games
        env = make_native_env(seed_prefix="S9G", **S.FLAGS)
        for deal, driver in [(d, "model") for d in range(909700, 909712)] + [(d, "random") for d in range(909720, 909728)]:
            obs, info = env.reset(seed=deal)
            f.write(json.dumps(rec_env(env, f"{deal}:reset", obs, info=info)) + "\n")
            rng = np.random.default_rng(deal)
            if driver == "model":
                choose = lambda o, m: int(model.predict(o, action_masks=m, deterministic=True)[0])  # noqa: E731
            else:
                choose = lambda o, m: legal_random(rng, m, len(env.table_tuples()))  # noqa: E731
            counts[driver] = counts.get(driver, 0) + 1 + play(f, env, str(deal), obs, 600, choose)
        # 3: unseeded resets on a fixed constructor generator
        from native_env import NativeEnv
        env = NativeEnv(seed_prefix="S9U", rng_seed=4_242_777, **S.FLAGS)
        rng = np.random.default_rng(909740)
        for k in range(2):
            obs, info = env.reset()
            f.write(json.dumps(rec_env(env, f"unseeded{k}:reset", obs, info=info)) + "\n")
            counts["unseeded"] = counts.get("unseeded", 0) + 1 + play(
                f, env, f"unseeded{k}", obs, 200, lambda o, m: legal_random(rng, m, len(env.table_tuples())))
        # 4: the vector, autoresets included
        venv = NativeVecEnv(["S9V0", "S9V1", "S9V2"], max_steps=40, threads=1, rng_seeds=[11, 12, 13],
                            **{k: v for k, v in S.FLAGS.items()})
        venv.seed(909750)
        obs = venv.reset()
        rng = np.random.default_rng(909750)

        def vrec(tag, obs, rew=None, dones=None, infos=None):
            return {"tag": tag, "obs": obs_h(obs), "r": None if rew is None else [repr(float(x)) for x in rew],
                    "dones": None if dones is None else [bool(x) for x in dones], "infos": canon(infos or []),
                    "reset_infos": canon(list(venv.reset_infos)),
                    "envs": [{"rng": [str(x) for x in venv._vec.np_rng_state(i)], "sh": venv._vec.state_hash(i),  # noqa: SLF001
                              "ws": h(venv._vec.wrapper_state_json(i).encode()), "seed": venv._vec.game_seed(i),  # noqa: SLF001
                              "table": h(json.dumps(venv._vec.table_tuples_one(i)).encode())}  # noqa: SLF001
                             for i in range(venv.num_envs)],
                    "masks": h(venv.action_masks().tobytes())}

        f.write(json.dumps(vrec("vec:reset", obs)) + "\n")
        resets = 0
        for t in range(200):
            masks = venv.action_masks()
            acts = np.array([legal_random(rng, masks[i], len(venv._vec.table_tuples_one(i)))  # noqa: SLF001
                             for i in range(venv.num_envs)])
            obs, rew, dones, infos = venv.step(acts)
            resets += int(np.sum(dones))
            f.write(json.dumps(vrec(f"vec:{t}:{acts.tolist()}", obs, rew, dones, infos)) + "\n")
        counts["vector"] = 201
        counts["vector_autoresets"] = resets
        venv.close()
        # 5: the H1 fixture members on the native route, v1
        import test_shop09_h1 as H1
        nr = S.NatRoute("v1")
        n_fx = 0
        for name in H1.NAMES:
            fx = H1.fixtures()[name]
            for which in ("a", "b"):
                m = S.member(nr, fx, which)
                r = rec_env(nr.env, f"fixture:{name}:{which}", m["obs"])
                r["table_member"] = h(json.dumps(m["table"]).encode())
                r["mask_member"] = h(m["mask"].tobytes())
                f.write(json.dumps(r) + "\n")
                n_fx += 1
        counts["fixtures"] = n_fx
        counts["fixture_syncs"] = nr.syncs
    n = sum(1 for _ in OUT.open())
    print(OUT, n, json.dumps(counts))


if __name__ == "__main__":
    main()
