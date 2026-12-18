"""LOSSLESS COPY of notes/decisions/v3/v31/golden_v123.py: h() returns base64 of the full bytes, not a hash.
Used for the jackdaw 0.2.3 to 1.3.0 upgrade (notes/decisions/upstream/jackdaw_130/plan.md, G1 and G2).

v3.1 Track N (notes/decisions/v3/v31/build_plan.md, check H3): `hand_cap=8` leaves v1, v2 and v3 unchanged.

S0's `golden_v12.py` (notes/decisions/v3/s0/) extended to obs v3 at the default `hand_cap` (the v3 flags of
`tests/test_v3_parity.py`: discard menu, shop keys, 2,304 actions): per-step hashes of every output on native single-env
games, Python-route games, a 2-env native vector with autoresets and unseeded native resets. Run with the base module and
scripts, then with the changed ones; the two files must be byte-identical (`cmp`).
    python golden_v123.py ROOT OUT.jsonl [v1,v2,v3]"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np

ROOT, OUT = Path(sys.argv[1]), Path(sys.argv[2])
VERSIONS = (sys.argv[3] if len(sys.argv) > 3 else "v1,v2,v3").split(",")
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
import shop09_support as S  # noqa: E402

NEW_RUN_FIELDS = ("credited_slot", "visit_actions", "forced_exits")


def h(b: bytes) -> str:  # lossless: full bytes instead of a hash (G1 dump, jackdaw_130 plan)
    import base64
    return base64.b64encode(b).decode()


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


def ws_h(text: str) -> str:
    d = json.loads(text)
    for k in NEW_RUN_FIELDS:
        d["wrapper"]["run"].pop(k, None)
    return h(json.dumps(d, sort_keys=True).encode())


def space_h(space) -> dict:
    return {k: [str(s.dtype), list(s.shape), h(np.asarray(s.low).tobytes()), h(np.asarray(s.high).tobytes())]
            for k, s in sorted(space.spaces.items())}


def main() -> None:
    from evaluate import make_env
    from native_env import NativeEnv, make_native_env
    from native_vec_env import NativeVecEnv
    counts: dict[str, int] = {}
    with OUT.open("w") as f:
        for version in VERSIONS:
            kw = {} if version == "v1" else {"obs_version": version}
            flags_v = dict(S.FLAGS, actions=2304) if version == "v3" else S.FLAGS     # v3_shapes.ACTIONS_V3
            for flags in (flags_v, {"honest_menu": True, **({"actions": 2304} if version == "v3" else {})}):
                ne = make_native_env(seed_prefix="S0G", **flags, **kw)
                f.write(json.dumps({"space": f"nat {version} {sorted(flags)}", "s": space_h(ne.observation_space)}) + "\n")
                pe = make_env(seed_prefix="S0G", **flags, **kw)
                f.write(json.dumps({"space": f"py {version} {sorted(flags)}", "s": space_h(pe.observation_space)}) + "\n")
            ne = make_native_env(seed_prefix="S0G", **flags_v, **kw)
            for deal in range(1098000, 1098024):
                obs, info = ne.reset(seed=deal)
                rng = np.random.default_rng(deal)
                rec = lambda tag, o, r=None, te=False, tr=False, i=None: {  # noqa: E731
                    "tag": tag, "obs": obs_h(o), "table": h(json.dumps(ne.table_tuples()).encode()),
                    "mask": h(np.asarray(ne.action_masks(), dtype=bool).tobytes()),
                    "r": None if r is None else repr(float(r)), "te": bool(te), "tr": bool(tr), "info": canon(i or {}),
                    "rng": [str(x) for x in ne.native.np_rng_state], "sh": ne.native.state_hash(),
                    "ws": ws_h(ne.native.wrapper_state_json()), "seed": ne.native.game_seed,
                    "ep": int(ne.native.episode_count)}
                f.write(json.dumps(rec(f"nat {version} {deal} reset", obs, i=info)) + "\n")
                for t in range(600):
                    m = np.asarray(ne.action_masks(), dtype=bool)
                    a = S.menu_driver(rng, m, ne.table_tuples(), obs) if m.any() else len(ne.table_tuples())
                    obs, r, te, tr, info = ne.step(a)
                    f.write(json.dumps(rec(f"nat {version} {deal} {t} {a}", obs, r, te, tr, info)) + "\n")
                    counts[f"nat {version}"] = counts.get(f"nat {version}", 0) + 1
                    counts["shop"] = counts.get("shop", 0) + int(ne.native.phase in ("shop", "pack_opening"))
                    if te or tr:
                        break
            pe = make_env(seed_prefix="S0G", **flags_v, **kw)
            from balatro_wrappers import run_wrapper_of
            rw = run_wrapper_of(pe)
            for deal in range(1098000, 1098008):
                obs, info = pe.reset(seed=deal)
                rng = np.random.default_rng(deal)
                def table():
                    return [S.fa_tuple(fa) for fa in rw.env._action_table]  # noqa: SLF001
                f.write(json.dumps({"tag": f"py {version} {deal} reset", "obs": obs_h(obs), "info": canon(info),
                                    "table": h(json.dumps(table()).encode())}) + "\n")
                for t in range(600):
                    m = np.asarray(pe.action_masks(), dtype=bool)
                    a = S.menu_driver(rng, m, table(), obs) if m.any() else len(table())
                    obs, r, te, tr, info = pe.step(a)
                    f.write(json.dumps({"tag": f"py {version} {deal} {t} {a}", "obs": obs_h(obs), "r": repr(float(r)),
                                        "te": bool(te), "tr": bool(tr), "info": canon(info),
                                        "table": h(json.dumps(table()).encode()),
                                        "mask": h(np.asarray(pe.action_masks(), dtype=bool).tobytes()),
                                        "rw": [rw._blinds, rw._max_ante, rw._prev_phase, rw._won, rw._agent_steps]}) + "\n")  # noqa: SLF001
                    counts[f"py {version}"] = counts.get(f"py {version}", 0) + 1
                    if te or tr:
                        break
            venv = NativeVecEnv(["S0V0", "S0V1"], threads=1, rng_seeds=[21, 22], max_steps=40,
                                **flags_v, **kw)
            venv.seed(1098050)
            obs = venv.reset()
            rng = np.random.default_rng(1098050)
            for t in range(150):
                masks = venv.action_masks()
                acts = np.array([S.menu_driver(rng, masks[i], [list(x) for x in venv.table_of(i)],
                                               {k: v[i] for k, v in obs.items()}) for i in range(venv.num_envs)])
                obs, rew, dones, infos = venv.step(acts)
                v = venv._vec  # noqa: SLF001
                f.write(json.dumps({"tag": f"vec {version} {t}", "obs": obs_h(obs), "r": [repr(float(x)) for x in rew],
                                    "d": [bool(x) for x in dones], "infos": canon(infos),
                                    "envs": [[v.state_hash(i), ws_h(v.wrapper_state_json(i)), v.game_seed(i),
                                              v.episode_count(i)] for i in range(2)]}) + "\n")
            venv.close()
            ue = NativeEnv(seed_prefix="S0U", rng_seed=4_242_888, **flags_v, **kw)
            rng = np.random.default_rng(1098060)
            for k in range(2):
                obs, info = ue.reset()
                f.write(json.dumps({"tag": f"unseeded {version} {k}", "obs": obs_h(obs), "seed": ue.native.game_seed}) + "\n")
                for t in range(200):
                    m = np.asarray(ue.action_masks(), dtype=bool)
                    a = S.menu_driver(rng, m, ue.table_tuples(), obs) if m.any() else len(ue.table_tuples())
                    obs, r, te, tr, info = ue.step(a)
                    f.write(json.dumps({"tag": f"unseeded {version} {k} {t}", "obs": obs_h(obs), "r": repr(float(r)),
                                        "info": canon(info)}) + "\n")
                    if te or tr:
                        break
    print(OUT, sum(1 for _ in OUT.open()), json.dumps(counts))


if __name__ == "__main__":
    main()
