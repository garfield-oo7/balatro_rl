"""Stage 1 Q2 obsdiff PROTOTYPE, Rust side (py-rust023): base observation on transferred states, element by element.

For every case obs_py.py wrote: Game.from_dict(conv(S)) (walk states from the tape's stored snap, edited states from
the case's snap), the observation as the prototype CompatGymEnv's Python-table path builds it (env_view("vanilla",
True) -> observation_from_buffer -> to_game_observation -> _build_obs), compared with 42404f6's for every key: shape,
dtype and every element (exact float32 equality). Differences are grouped by (key, feature column).
Usage: obs_rs.py CASES.jsonl.gz OUT.json"""
import collections, gzip, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); S0 = os.path.join(os.path.dirname(os.path.dirname(HERE)), "stage0")
sys.path[:0] = [os.path.join(S0, "vi"), S0, os.path.join(S0, "upstream_0ca1802")]
import numpy as np
import canon
import compat_env as ce
from jackdaw.core import Game
from jackdaw.env.balatro_env import _rust_view

env = ce.make_base_env()
walk_cache = {}


def walk_snap(seed, t):
    if seed not in walk_cache:
        walk_cache.clear()
        walk_cache[seed] = {json.loads(l)["t"]: json.loads(l)["snap"] for l in open(f"/tmp/jru/wb/w{seed}.jsonl")}
    return walk_cache[seed][t]


def rs_obs(g):
    obs, _mask, _state, _splits = _rust_view(g._g.env_view("vanilla", True))
    return env._build_obs(obs.to_game_observation())


def group(variant):
    if variant.startswith("held:c_aura") or variant.endswith(":c_aura"): return "aura"
    if variant.startswith("held:"): return "held_consumable"
    if variant.startswith("pack"): return variant.split(":")[0]
    return variant


def compare(py_obs, py_shape, py_dtype, ro):
    """[(key, row or None, col, py, rs)] for every differing element, plus shape/dtype mismatches."""
    out = []; meta = []
    for k, pv in py_obs.items():
        a = np.asarray(pv, dtype=np.float32); b = ro[k]
        if list(b.shape) != py_shape[k]: meta.append([k, "shape", py_shape[k], list(b.shape)]); continue
        if str(b.dtype) != py_dtype[k]: meta.append([k, "dtype", py_dtype[k], str(b.dtype)])
        neq = ~((a == b) | (np.isnan(a) & np.isnan(b)))
        for idx in zip(*np.nonzero(neq)):
            idx = tuple(int(i) for i in idx)
            row, col = (None, idx[0]) if a.ndim == 1 else idx
            out.append([k, row, col, float(a[idx]), float(b[idx])])
    if set(ro) != set(py_obs): meta.append(["keys", sorted(py_obs), sorted(ro)])
    return out, meta


if __name__ == "__main__":
    by_col = collections.defaultdict(lambda: {"states": 0, "by_group": collections.Counter(), "examples": []})
    by_key_states = collections.Counter(); n = 0; n_equal = 0; load_fail = []; metas = []
    group_states = collections.Counter(); group_equal = collections.Counter()
    for line in gzip.open(sys.argv[1], "rt"):
        c = json.loads(line)
        snap = c["snap"] if "snap" in c else walk_snap(c["seed"], c["t"])
        try:
            g = Game.from_dict(canon.from_json_compatible(snap))
        except Exception as e:
            load_fail.append([c["id"], c["variant"], str(e)[:200]]); continue
        ro = rs_obs(g)
        # sanity: the env_view observation is the engine's observation_buffer
        d, meta = compare(c["obs"], c["shape"], c["dtype"], ro)
        n += 1; gr = (c["phase"], group(c["variant"])); group_states[gr] += 1
        if meta: metas.append([c["id"], meta])
        if not d and not meta:
            n_equal += 1; group_equal[gr] += 1; continue
        seen_cols = set(); seen_keys = set()
        for k, row, col, a, b in d:
            seen_keys.add(k)
            if (k, col) in seen_cols:
                continue
            seen_cols.add((k, col))
            e = by_col[f"{k}[{col}]"]; e["states"] += 1; e["by_group"]["|".join(gr)] += 1
            if len(e["examples"]) < 6:
                e["examples"].append({"id": c["id"], "seed": c["seed"], "t": c["t"], "variant": c["variant"],
                                      "phase": c["phase"], "row": row, "py": a, "rs": b,
                                      "blind_on_deck_snap": snap.get("game", {}).get("blind_on_deck")
                                      if isinstance(snap.get("game"), dict) else None})
        for k in seen_keys: by_key_states[k] += 1
    res = {"cases": n, "equal": n_equal, "load_fail": load_fail, "shape_dtype_key_mismatch": metas,
           "states_differing_by_key": dict(by_key_states),
           "group_states": {"|".join(k): v for k, v in sorted(group_states.items())},
           "group_equal": {"|".join(k): v for k, v in sorted(group_equal.items())},
           "by_column": {k: {"states": v["states"], "by_group": dict(v["by_group"]), "examples": v["examples"]}
                         for k, v in sorted(by_col.items(), key=lambda kv: -kv[1]["states"])}}
    json.dump(res, open(sys.argv[2], "w"), indent=1)
    print("cases", n, "equal", n_equal, "load_fail", len(load_fail), "meta", len(metas))
    print("states differing by key", dict(by_key_states))
    for k, v in res["by_column"].items():
        ex = v["examples"][0]
        print(f"  {k:22s} states {v['states']:5d}  ex id={ex['id']} {ex['seed']} t={ex['t']} {ex['variant']} {ex['phase']} row={ex['row']} py={ex['py']:.6g} rs={ex['rs']:.6g}  groups={dict(list(v['by_group'].items())[:4])}")
