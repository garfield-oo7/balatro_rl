"""Stage 1: P1-format tapes (42404f6 RunWrapper(make_base_env), four configs; the P1 set 710001-710030, the deeper set
710031-710060 and tapes3 710061-710090) replayed on RunWrapper(CompatGymEnv), the T test.

At every step the game state is compared first (step 7 change 6): the 42404f6 state (the walk sidecar's state converted
by the Stage 2 converter with the run history: the s1plain re-export, test_rs_support.walk_file; Stage 2 step 10)
against the live Rust state, cards matched by sort_id with Rust's pending deck bottom read as the deck's bottom
(change 4), outside the known timing conventions (test_rs_support.known_timing, changes 1-2). Each differing path gets
its class (test_rs_support.CLASSES). A step is **gated** when its state agrees or differs only in unread fields or in a
rule fix whose only effect is named observation columns; at a gated step the table entry for entry, the RunWrapper mask
(M1: idle never legal) and the base mask, the numpy table generator (full PCG64 state), phase, reward, flags, the run/*
info, types 21/22 absent (M4) and the base observation (every key and element, decision 2) must equal 42404f6's; the
observation may differ only in the columns the step's classes excuse or an obs allowlist entry names. The gate restarts
at every gated step (change 5), so a tape that reconverges is checked again. A step that is not gated (a rule fix or a
different deal) is counted and reported; the tape stops at its first table difference. An Aura held or in a pack is
expanded by edit (c): where Rust's table is 42404f6's with each untargeted Aura entry replaced by one entry per
editionless hand card (test_rs_tables' `aura_exact`), the masks are compared through that index map and the tape's
index action is mapped to Rust's entry; a 42404f6 action on the untargeted Aura itself has no single Rust entry, so the
tape stops there (`aura_stop`).

Classification (change 3): the tape's first divergence and every later onset (an ungated step after a gated one) is an
event (t, class signature). With JRU_P1_STRICT=1 the events of every tape must equal test_rs_allowlist.ALLOWLIST and the
excused observation differences test_rs_allowlist.OBS_ALLOW, both ways. Reported, not strict (Stage 3 obligation,
stage1/fix_r1/notes.md): `in_stretch_new`, each step inside an ungated stretch whose class signature has a name not
seen since the stretch began (a new class the onset rule cannot see; 21 / 22 / 21 on the P1 / deep / tapes3 sets). Data: JRU_TAPES (default
/tmp/jru/stage1_testdata/tapes); summary to JRU_OUT/p1_replay.json."""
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
import test_rs_allowlist as AL  # noqa: E402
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


def aura_map(py_tab: list, game) -> tuple[list, list]:
    """Edit (c) on 42404f6's table: each untargeted Aura entry becomes one entry per editionless hand card (the
    `aura_exact` class of test_rs_tables). Returns (the expected Rust table, the 42404f6 index of each entry)."""
    out, origin = [], []
    hand = game.hand
    for i, (t, ent, card) in enumerate(py_tab):
        if t in (11, 14) and card is None:
            cards = game.consumables if t == 11 else game.pack_cards
            if ent < len(cards) and cards[ent].key == S.ce.AURA_KEY:
                for j, c in enumerate(hand):
                    if c.edition is None:
                        out.append([t, ent, [j]])
                        origin.append(i)
                continue
        out.append([t, ent, card])
        origin.append(i)
    return out, origin


def unhex(h: str, n: int) -> np.ndarray:
    return np.unpackbits(np.frombuffer(bytes.fromhex(h), dtype=np.uint8))[:n].astype(bool)


def stem(path: str) -> str:
    return Path(path).name.removesuffix(".jsonl.gz")


def replay(path: str) -> dict:
    rows = list(S.lines(path))
    head, steps = rows[0], [r for r in rows if "t" in r]
    tape = stem(path)
    obs_allow = AL.OBS_ALLOW.get(tape, {})
    env = bw.RunWrapper(bw.make_base_env(full_combos=head["full_combos"], actions=head["actions"]))
    obs, info = env.reset(seed=head["seed"])
    walk = {w["t"]: w for w in S.lines(S.require(S.walk_file(os.path.dirname(path), f"w{head['seed']}_{head['cfg']}.jsonl.gz")))
            if "t" in w}
    out = {"tape": tape, "steps": 0, "gated_steps": 0, "last_t": steps[-1]["t"], "first_table_diff": None,
           "first_state_divergence": None, "events": [], "obs_after_divergence": 0, "mismatch": collections.Counter(),
           "after_divergence": collections.Counter(), "obs_cols": collections.Counter(), "obs_steps_differ": 0,
           "obs_excused": [], "examples": [], "last_ante": None, "blinds_beaten": None,
           "path_counts": collections.Counter(), "aura_steps": 0, "aura_stop": None, "in_stretch_new": []}
    prev_gated, pending_rng = True, None
    stretch: set = set()                               # class names seen since the current ungated stretch began
    for r in steps:
        t = r["t"]
        py = walk[t]["snap"]
        out["last_ante"] = py["round_resets"]["ante"]
        dv = S.matched_diff(py, env.unwrapped.live_game.to_dict())
        cl = S.classify_diff(dv, py["phase"])
        gated = cl["gated"]
        for name in cl["sig"]:
            out["path_counts"][f"{py['phase']}|{name}"] += 1
        ev = None
        if dv and out["first_state_divergence"] is None:
            ev = "first"
        elif not gated and prev_gated:
            ev = "onset"
        if not gated:
            if prev_gated:
                stretch = set(cl["sig"])
            else:
                new = sorted(set(cl["sig"]) - stretch)
                if new:
                    out["in_stretch_new"].append({"t": t, "new": new, "phase": py["phase"], "ante": out["last_ante"],
                                                  "after_action": walk.get(t - 1, {}).get("action")})
                stretch |= set(cl["sig"])
        if ev:
            e = {"t": t, "kind": ev, "sig": cl["sig"], "gated": gated, "phase": py["phase"], "ante": out["last_ante"],
                 "after_action": walk.get(t - 1, {}).get("action"),
                 "paths": {k: v[:3] for k, v in list(dv.items())[:8]}}
            out["events"].append(e)
            if ev == "first":
                out["first_state_divergence"] = e
        if pending_rng:                                # rng_after of the previous row: the table built for this state
            (out["mismatch"] if gated else out["after_divergence"])["rng_after"] += pending_rng
            pending_rng = None
        tab = [S.fa(a) for a in env.action_table]
        origin = None                                 # an Aura step: Rust index -> 42404f6 index (edit (c))
        if tab != r["table"] and S.holds_aura(env.unwrapped.live_game):
            exp, org = aura_map(r["table"], env.unwrapped.live_game)
            if tab == exp:
                origin = org
                out["aura_steps"] += 1
        if origin is None and tab != r["table"] and not (r["action"] is None and (r["terminated"] or r["truncated"])):
            out["first_table_diff"] = {"t": t, "phase": r["phase"], "len_py": len(r["table"]), "len_rs": len(tab),
                                       "gated": gated}
            break
        out["steps"] += 1
        out["gated_steps"] += gated
        both = gated and prev_gated                   # reward, flags and run/* come from the step that led here
        want_mask, want_base = r["mask"], r["base_mask"]
        if origin is not None:                        # the 42404f6 mask carried over to the expanded entries
            n = len(env.action_masks())
            pm, pb = unhex(r["mask"], n), unhex(r["base_mask"], n)
            em, eb = np.zeros(n, dtype=bool), np.zeros(n, dtype=bool)
            em[:len(origin)], eb[:len(origin)] = pm[origin], pb[origin]
            want_mask, want_base = hexmask(em), hexmask(eb)
        checks = {
            "mask": (hexmask(env.action_masks()) == want_mask if r["action"] is not None else True, gated),
            "base_mask": (hexmask(env.unwrapped.action_masks()) == want_base if r["action"] is not None else True,
                          gated),
            "rng_before": (rng_state(env) == r["rng_before"], gated),
            "phase": (env._phase() == r["phase"], gated),  # noqa: SLF001
            "reward": (r["reward"] is None or abs(reward - r["reward"]) < 1e-9, both),  # noqa: F821
            "flags": (r["reward"] is None or (term, trunc) == (r["terminated"], r["truncated"]), both),  # noqa: F821
            "run_info": ({k: v for k, v in info.items() if k.startswith("run/")} == r["run_info"], both),
            "types_21_22": (not any(e[0] in (21, 22) for e in tab), True),
            "idle_masked": (not any(env.action_masks()[i] for i, e in enumerate(tab) if e[0] in bw.IDLE_ACTION_TYPES)
                            if r["action"] is not None else True, True),
        }
        for k, (ok, gate) in checks.items():
            if not ok:
                (out["mismatch"] if gate else out["after_divergence"])[k] += 1
                if gate and len(out["examples"]) < 4:
                    out["examples"].append({"t": t, "check": k, "phase": r["phase"], "sig": cl["sig"]})
        d = obs_diff(r["obs"], obs)
        if d and gated:
            excused = {f"global[{c}]" for c in cl["obs_cols"]} | {f"global[{c}]" for c in obs_allow.get(t, {}).get("cols", [])}
            bad = [c for c in d if c not in excused]
            if bad:
                out["obs_steps_differ"] += 1
                for c in bad:
                    out["obs_cols"][c] += 1
                if len(out["examples"]) < 4:
                    out["examples"].append({"t": t, "check": "obs", "cols": bad, "sig": cl["sig"]})
            ok_cols = [c for c in d if c in excused]
            if ok_cols:
                out["obs_excused"].append({"t": t, "cols": ok_cols, "sig": cl["sig"],
                                           "allow": obs_allow.get(t, {}).get("class")})
        elif d:
            out["obs_after_divergence"] += 1           # the games differ here: reported, classified by the events
        out["blinds_beaten"] = r["run_info"].get("run/blinds_beaten", out["blinds_beaten"])
        prev_gated = gated
        if r["action"] is None:
            break
        action = r["action"]
        if origin is not None:
            if origin.count(action) != 1:              # 42404f6 used the Aura untargeted: no single Rust entry
                out["aura_stop"] = {"t": t, "entry": r["table"][action]}
                break
            action = origin.index(action)
        obs, reward, term, trunc, info = env.step(action)
        out["blinds_beaten"] = info.get("run/blinds_beaten", out["blinds_beaten"])
        if "rng_after" in r:
            pending_rng = int(rng_state(env) != r["rng_after"])
    if pending_rng:
        out["mismatch"]["rng_after"] += pending_rng
    for k in ("mismatch", "after_divergence", "obs_cols", "path_counts"):
        out[k] = dict(out[k])
    out["not_ported"] = env.unwrapped.not_ported_count
    return out


def strict_problems(res: list[dict]) -> list:
    """Every event must be an allowlist entry and every allowlist entry an event (same t, same class signature); the
    same for the excused observation differences that rely on OBS_ALLOW."""
    bad = []
    for r in res:
        seen = [(e["t"], tuple(e["sig"])) for e in r["events"]]
        want = [(a["t"], tuple(a["sig"])) for a in AL.ALLOWLIST.get(r["tape"], [])]
        stop = r["first_table_diff"] or r["aura_stop"]
        if stop is not None:
            want = [w for w in want if w[0] <= stop["t"]]   # the replay stops at a table difference or an Aura use
        if seen != want:
            bad.append({"tape": r["tape"], "events": seen, "allowlist": want})
        used = sorted(e["t"] for e in r["obs_excused"] if e["allow"])
        allow = sorted(t for t in AL.OBS_ALLOW.get(r["tape"], {}))
        if used != allow:
            bad.append({"tape": r["tape"], "obs_allow_used": used, "obs_allow": allow})
    return bad


@pytest.mark.skipif(not TAPE_FILES, reason=f"no P1 tapes in {S.TAPES}: {S.GEN_HINT}")
def test_p1_tapes_replay_gated_and_classified():
    res = [replay(p) for p in TAPE_FILES]
    bw.make_base_env()
    agg = {"tapes": len(res), "steps": sum(r["steps"] for r in res), "gated_steps": sum(r["gated_steps"] for r in res),
           "first_table_diffs": [{"tape": r["tape"], **r["first_table_diff"]} for r in res if r["first_table_diff"]],
           "mismatch": dict(sum((collections.Counter(r["mismatch"]) for r in res), collections.Counter())),
           "after_divergence": dict(sum((collections.Counter(r["after_divergence"]) for r in res),
                                        collections.Counter())),
           "obs_steps_differ": sum(r["obs_steps_differ"] for r in res),
           "obs_after_divergence": sum(r["obs_after_divergence"] for r in res),
           "obs_excused": sum(len(r["obs_excused"]) for r in res),
           "events": sum(len(r["events"]) for r in res),
           "in_stretch_new": sum(len(r["in_stretch_new"]) for r in res),
           "aura_steps": sum(r["aura_steps"] for r in res),
           "aura_stops": [{"tape": r["tape"], **r["aura_stop"]} for r in res if r["aura_stop"]],
           "tapes_with_divergence": sum(1 for r in res if r["first_state_divergence"]),
           "obs_cols": dict(sum((collections.Counter(r["obs_cols"]) for r in res), collections.Counter())),
           "not_ported": sum(r["not_ported"] for r in res),
           "examples": [dict(tape=r["tape"], **e) for r in res for e in r["examples"]][:20]}
    agg["strict_problems"] = strict_problems(res)
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "p1_replay.json"), "w") as f:
        json.dump({"agg": agg, "runs": res}, f, indent=1, default=str)
    assert agg["not_ported"] == 0
    assert not agg["mismatch"], agg
    assert agg["obs_steps_differ"] == 0, agg["obs_cols"]
    assert not [d for d in agg["first_table_diffs"] if d["gated"]], agg["first_table_diffs"]
    if os.environ.get("JRU_P1_STRICT") == "1":
        assert not agg["strict_problems"], agg["strict_problems"][:10]
