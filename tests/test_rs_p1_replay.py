"""Stage 1: the 42404f6 P1 tapes (testdata 1.1: RunWrapper(make_base_env) on 42404f6, seeds 710001-710030, four
configs) replayed on RunWrapper(CompatGymEnv). At every step until the first table divergence: the table entry for
entry, the RunWrapper mask (M1: idle never legal) and the base mask, the numpy table generator (full PCG64 state),
reward, terminated, truncated, the run/* info, types 21/22 absent (M4), and the base observation, every key and element
(decision 2: 0 differing columns with the compatibility encoder) while the game states are the same: the 42404f6
state (the walk sidecar's converted snapshot) and the Rust state equal outside the known timing conventions
(test_rs_support.KNOWN_TIMING). After a tape's first game-state divergence the observation differences are counted and
reported with that divergence, not gated (they belong to T's classification, step 7). A first table divergence is reported with its step;
the classification of divergences is step 7 (T), so here an unexplained one fails only if `JRU_P1_STRICT=1`.
Data: JRU_TAPES (default /tmp/jru/stage1_testdata/tapes); summary to JRU_OUT/p1_replay.json."""
from __future__ import annotations

import collections
import glob
import json
import os
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_rs_support as S  # noqa: E402
import balatro_wrappers as bw  # noqa: E402

OUT = os.environ.get("JRU_OUT", "/tmp/jru/stage1_build")
TAPE_FILES = sorted(glob.glob(os.path.join(S.TAPES, "p1_*.jsonl.gz")))
OBS_KEYS = ["consumable", "entity_counts", "global", "hand_card", "joker", "pack_card", "shop_item"]


def hexmask(m) -> str:
    return np.packbits(np.asarray(m, dtype=bool)).tobytes().hex()


def rng_state(env) -> dict:
    s = env.unwrapped._np_rng.bit_generator.state  # noqa: SLF001
    return {"bit_generator": s["bit_generator"], "state": str(s["state"]["state"]), "inc": str(s["state"]["inc"]),
            "has_uint32": int(s["has_uint32"]), "uinteger": int(s["uinteger"])}


def obs_diff(py: dict, obs: dict) -> list[str]:
    cols = set()
    for k in OBS_KEYS:
        a = np.asarray(py[k], dtype=np.float32)
        b = np.asarray(obs[k], dtype=np.float32).ravel()
        if a.shape != b.shape:
            cols.add(f"{k}:shape")
            continue
        for i in np.flatnonzero(a != b).tolist():
            cols.add(f"global[{i}]" if k == "global" else f"{k}")
    return sorted(cols)


def replay(path: str) -> dict:
    rows = list(S.lines(path))
    head, steps = rows[0], [r for r in rows if "t" in r]
    env = bw.RunWrapper(bw.make_base_env(full_combos=head["full_combos"], actions=head["actions"]))
    obs, info = env.reset(seed=head["seed"])
    walk = {w["t"]: w for w in S.lines(os.path.join(S.TAPES, f"w{head['seed']}_{head['cfg']}.jsonl.gz"))}
    out = {"tape": Path(path).name, "steps": 0, "first_table_diff": None, "first_state_divergence": None,
           "obs_after_divergence": 0, "mismatch": collections.Counter(),
           "obs_cols": collections.Counter(), "obs_steps_differ": 0, "examples": []}
    for r in steps:
        tab = [S.fa(a) for a in env.action_table]
        if tab != r["table"] and not (r["action"] is None and (r["terminated"] or r["truncated"])):
            out["first_table_diff"] = {"t": r["t"], "phase": r["phase"], "len_py": len(r["table"]), "len_rs": len(tab)}
            break
        out["steps"] += 1
        checks = {
            "mask": hexmask(env.action_masks()) == r["mask"] if r["action"] is not None else True,
            "base_mask": hexmask(env.unwrapped.action_masks()) == r["base_mask"] if r["action"] is not None else True,
            "rng_before": rng_state(env) == r["rng_before"],
            "phase": env._phase() == r["phase"],  # noqa: SLF001
            "reward": r["reward"] is None or abs(reward - r["reward"]) < 1e-9,  # noqa: F821 (set after the first step)
            "flags": r["reward"] is None or (term, trunc) == (r["terminated"], r["truncated"]),  # noqa: F821
            "run_info": {k: v for k, v in info.items() if k.startswith("run/")} == r["run_info"],
            "types_21_22": not any(e[0] in (21, 22) for e in tab),
            "idle_masked": not any(env.action_masks()[i] for i, e in enumerate(tab) if e[0] in bw.IDLE_ACTION_TYPES)
            if r["action"] is not None else True,
        }
        for k, ok in checks.items():
            if not ok:
                out["mismatch"][k] += 1
                if len(out["examples"]) < 4:
                    out["examples"].append({"t": r["t"], "check": k, "phase": r["phase"]})
        if out["first_state_divergence"] is None and r["t"] in walk:
            dv = S.divergence(walk[r["t"]]["snap"], env.unwrapped.live_game.to_dict())
            if dv:
                out["first_state_divergence"] = {"t": r["t"], "phase": r["phase"],
                                                 "after_action": walk.get(r["t"] - 1, {}).get("action"),
                                                 "paths": dict(list(dv.items())[:6])}
        d = obs_diff(r["obs"], obs)
        if d and out["first_state_divergence"] is not None:
            out["obs_after_divergence"] += 1           # the game state already differs: reported, classified in T
        elif d:
            out["obs_steps_differ"] += 1
            for c in d:
                out["obs_cols"][c] += 1
        if r["action"] is None:
            break
        obs, reward, term, trunc, info = env.step(r["action"])
        if "rng_after" in r and rng_state(env) != r["rng_after"]:
            out["mismatch"]["rng_after"] += 1
    out["mismatch"] = dict(out["mismatch"])
    out["obs_cols"] = dict(out["obs_cols"])
    out["not_ported"] = env.unwrapped.not_ported_count
    return out


@pytest.mark.skipif(not TAPE_FILES, reason=f"no P1 tapes in {S.TAPES}: {S.GEN_HINT}")
def test_p1_tapes_replay_equal_until_the_first_table_difference():
    res = [replay(p) for p in TAPE_FILES]
    bw.make_base_env()
    agg = {"tapes": len(res), "steps": sum(r["steps"] for r in res),
           "first_table_diffs": [{"tape": r["tape"], **r["first_table_diff"]} for r in res if r["first_table_diff"]],
           "mismatch": dict(sum((collections.Counter(r["mismatch"]) for r in res), collections.Counter())),
           "obs_steps_differ": sum(r["obs_steps_differ"] for r in res),
           "obs_after_divergence": sum(r["obs_after_divergence"] for r in res),
           "first_state_divergences": [{"tape": r["tape"], **r["first_state_divergence"]} for r in res
                                       if r["first_state_divergence"]],
           "obs_cols": dict(sum((collections.Counter(r["obs_cols"]) for r in res), collections.Counter())),
           "not_ported": sum(r["not_ported"] for r in res),
           "examples": [dict(tape=r["tape"], **e) for r in res for e in r["examples"]][:20]}
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "p1_replay.json"), "w") as f:
        json.dump({"agg": agg, "runs": res}, f, indent=1)
    assert agg["not_ported"] == 0
    assert not agg["mismatch"], agg
    assert agg["obs_steps_differ"] == 0, agg["obs_cols"]
    if os.environ.get("JRU_P1_STRICT") == "1":
        assert not agg["first_table_diffs"], agg["first_table_diffs"]
