"""Stage 2 step 11, Rust side (py-rust023, this worktree's scripts): replay the t11_py.py tapes through the ported
wrapper stacks and compare per step, the way Stage 1's T did (tests/test_rs_p1_replay.py).

Per row t of a tape (the state before the tape's action):
  * state: the walk sidecar's converted 42404f6 state against the live Rust state, `test_rs_support.matched_diff`
    (cards matched by sort_id, Rust's pending deck bottom read as the deck's bottom, the known timing conventions) and
    `classify_diff` (Stage 1 path classes). A step is **gated** when nothing differs or only unread / rule_obs classes.
  * deck order, every step: `ORDER:deck` or a `MOVE:` into or out of the deck in matched_diff, and the deck's fronts
    in list order (bottom = index 0, pending bottom first) compared directly.
  * table: entry for entry (an Aura expansion is mapped as Stage 1 did, `aura_map`); the tape stops at a table
    difference.
  * on a gated step: the RunWrapper mask and the base mask, the table generator (full PCG64 state), phase, the
    discards_left memo, every observation key bit for bit (float32 bytes; `global` may differ only in the columns the
    step's Stage 1 classes excuse; on an Aura step the menu keys are compared through the index map); reward, flags,
    run/* and score/* info when the previous step was gated too.
  * a Stage 2 key (hand_summary, menu, menu_high, menu_hidden, menu_discard, menu_discard_ratio) that differs on a
    gated step is classified by the steps 6-8 A gates on the same record (tests/test_rs_feat_support.py:
    `legacy_record`, `honest_record`, and for the discard keys `MenuLog` + `classify_log`): the class names, or
    `unexplained` (also when the transferred state does not reproduce the native difference).
Events (the first state divergence and every onset: an ungated step after a gated one) are written in Stage 1's
p1_replay.json form, so stage1/build/label_events.py labels them unchanged.
Usage: t11_rs.py TAPEDIR OUTJSON [TAPE_GLOB]"""
from __future__ import annotations

import collections
import glob
import json
import os
import re
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
PORT = HERE.parents[5]
sys.path.insert(0, str(PORT / "scripts"))
sys.path.insert(0, str(PORT / "tests"))

import test_rs_support as S  # noqa: E402
import test_rs_feat_support as F  # noqa: E402
import test_rs_p1_replay as P  # noqa: E402
import rust_score as rs  # noqa: E402
from evaluate import make_env  # noqa: E402

STACKS = {"lf": dict(hand_features=True), "lm": dict(scored_menu=True), "ho": dict(honest_menu=True),
          "dm": dict(honest_menu=True, discard_menu=True, actions=640)}
PREFIX = "T2"
S2_KEYS = ("hand_summary", "menu", "menu_high", "menu_hidden", "menu_discard", "menu_discard_ratio")
MENU_KEYS = S2_KEYS[1:]


def lines(path):
    return S.lines(path)


def tape_stack(head) -> str:
    return head["stack"]


def deck_fronts(d: dict) -> list:
    pend = (d.get("sim") or {}).get("pending_deck_bottom") or []
    return [c.get("front") for c in list(pend) + list(d["areas"]["deck"])]


_transfer_envs: dict = {}


def transfer_env(stack):
    """A fresh stack for the A-gate classification (one per stack, reused: transfer resets what reset resets)."""
    if stack not in _transfer_envs:
        mode = {"lf": "legacy", "lm": "legacy", "ho": "honest", "dm": "dm"}[stack]
        if stack == "lf":
            import balatro_wrappers as bw
            from hand_features import HandSummaryWrapper
            env = HandSummaryWrapper(bw.RunWrapper(bw.make_base_env(seed_prefix=PREFIX, actions=500)))
        else:
            env = F.stack(mode, STACKS[stack].get("actions", 500), PREFIX)
        _transfer_envs[stack] = env
    return _transfer_envs[stack]


def classify_keys(stack: str, rec: dict, keys: list[str]) -> dict:
    """{key: class string} for the Stage 2 keys that differ natively on a gated step, by the steps 6-8 A gates."""
    env = transfer_env(stack)
    out = {}
    if stack in ("lf", "lm"):
        saved = F.LEGACY_KEYS
        F.LEGACY_KEYS = ("hand_summary",) if stack == "lf" else ("hand_summary", "menu")
        try:
            g = F.Gate(F.LEGACY_KEYS)
            F.legacy_record(env, rec, g)
        finally:
            F.LEGACY_KEYS = saved
        dm_classes = {}
    else:
        honest_keys = tuple(k for k in ("hand_summary", "menu", "menu_high", "menu_hidden"))
        g = F.Gate(honest_keys + (F.DM_KEYS if stack == "dm" else ()))
        dm_classes = {}
        if stack == "dm":
            import discard_menu as dm
            import honest_view as hv
            with F.MenuLog() as ml:
                ml.take()
                n_before = collections.Counter(g.classified)
                obs, tab = F.honest_record(env, rec, g, honest_keys)
                if tab is not env.action_table:
                    ml.take()
                    cache = env.cache
                    obs["menu_discard"], obs["menu_discard_ratio"] = dm.compute_discard_menu(
                        cache, cache.phase, hv.score_bounds(cache, cache.phase), tab, env.menu_size, env.discard_draws,
                        memo=env.memo)
                log = ml.take()
                side = ml.last_side
            rec_classes = {c for (k, c), v in g.classified.items() if v > n_before[k, c]}
            d = F.compare_log(rec.get("menu_log") or [], log, g, rec["step"])
            classes, left = F.classify_log(d, side, rec_classes)
            for key in F.DM_KEYS:
                if F.same(rec, obs, key):
                    dm_classes[key] = "equal_on_transfer"
                elif d and not left and classes:
                    dm_classes[key] = "+".join(sorted(classes))
                else:
                    dm_classes[key] = "unexplained"
        else:
            F.honest_record(env, rec, g, honest_keys)
    for key in keys:
        if key in dm_classes:
            out[key] = dm_classes[key]
            continue
        cls = sorted(c for (k, c), v in g.classified.items() if k == key and v)
        if any(u[1] == key for u in g.unexplained):
            out[key] = "unexplained"
        elif cls:
            out[key] = "+".join(cls)
        elif g.equal[key]:
            out[key] = "equal_on_transfer"      # the transferred state does not show it: a native-only difference
        else:
            out[key] = "unexplained"
    if g.unexplained:
        out["_gate_unexplained"] = [str(u)[:300] for u in g.unexplained[:3]]
    return out


# Stage 2 harness additions to Stage 1's diff (test_rs_support is not edited; each is argued in notes_11_13.md):
# * `pack.dealt` holds absolute sort ids, which test_rs_support.norm_ids does not renumber (it renumbers the cards'
#   own sort_id); both sides are put through their own sort_id rank first, as stage2/build/gen_classes.py's norm does.
# * `couponed` on an owned joker or consumable is unread: Rust reads it only in a shop area (v0.2.3 card.rs:871,
#   `ctx.in_shop && self.ability.couponed`), as Lua does (card.lua:383); 42404f6 pops it at a Gift Card or Egg
#   set_cost (py:engine/game.py:2025, 2042). Kind "unread", class name `couponed_owned_unread`.
COUPON_OWNED = re.compile(r"\$\.areas\.(jokers|consumables)\[\*\]\.ability\.couponed")


def _rank_dealt(d: dict) -> dict:
    d = json.loads(json.dumps(S.canon.to_json_compatible(d)))
    pack = d.get("pack")
    if pack and pack.get("dealt"):
        cards = [c for a in d["areas"].values() for c in a] + list((d.get("sim") or {}).get("pending_deck_bottom") or [])
        rank = {sid: i for i, sid in enumerate(sorted({c["sort_id"] for c in cards}))}
        pack["dealt"] = [rank.get(x, -1 - i) for i, x in enumerate(pack["dealt"])]
    return d


def state_diff(py: dict, rsd: dict) -> tuple[dict, dict]:
    dv = S.matched_diff(_rank_dealt(py), _rank_dealt(rsd))
    coupon = [k for k in dv if COUPON_OWNED.fullmatch(k)]
    cl = S.classify_diff({k: v for k, v in dv.items() if k not in coupon}, py["phase"])
    if coupon:
        cl["sig"] = sorted(set(cl["sig"]) | {"couponed_owned_unread"})
    return dv, cl


def k2_facedown(stack: str, rec: dict, py_val: np.ndarray, rs_val: np.ndarray) -> bool:
    """notes_678.md open issue 4: outside hand play the port's StateCache has no hand (Stage 1 rule K2), so the honest
    summary's face-down fraction [60] is 0 where 42404f6 read raw["hand"] in every phase. Only [60] differs, Rust's is
    0, and 42404f6's hand holds a face-down card."""
    if stack not in ("ho", "dm") or rec["phase"] == "selecting_hand":
        return False
    idx = np.flatnonzero(py_val != rs_val.ravel()).tolist()
    hand = rec["snap"]["areas"]["hand"]
    return idx == [60] and float(rs_val.ravel()[60]) == 0.0 and any(c.get("facing") == "back" for c in hand)


def remap(py: np.ndarray, origin: list[int], n: int) -> np.ndarray:
    out = np.zeros(n, dtype=np.float32)
    out[:len(origin)] = py[origin]
    return out


def replay(path: str, edit_rows=None, edit_walk=None) -> dict:
    """One tape. `edit_rows(rows)` / `edit_walk(walk)` change the 42404f6 record in memory (the tests' controls)."""
    rows = list(lines(path))
    if edit_rows:
        edit_rows(rows)
    head, steps = rows[0], [r for r in rows if "t" in r]
    stack = tape_stack(head)
    tape = P.stem(path)
    env = make_env(seed_prefix=PREFIX, **STACKS[stack])
    obs, info = env.reset(seed=head["seed"])
    walk = {w["t"]: w for w in lines(os.path.join(os.path.dirname(path), f"w{head['seed']}_{head['cfg']}.jsonl.gz"))}
    if edit_walk:
        edit_walk(walk)
    rw = env.env                                       # RunWrapper
    base = env.unwrapped
    out = {"tape": tape, "stack": stack, "steps": 0, "gated_steps": 0, "keys_compared_steps": 0,
           "hand_play_gated": 0, "last_t": steps[-1]["t"], "first_table_diff": None, "first_state_divergence": None,
           "events": [], "mismatch": collections.Counter(), "after_divergence": collections.Counter(),
           "obs_cols": collections.Counter(), "obs_steps_differ": 0, "examples": [], "key_equal": collections.Counter(),
           "key_classified": collections.Counter(), "key_unexplained": [], "keys_ungated_differ": collections.Counter(),
           "deck": collections.Counter(), "last_ante": None, "blinds_beaten": None, "aura_steps": 0, "aura_stop": None,
           "in_stretch_new": [], "score_checks": collections.Counter(), "k2_cases": []}
    prev_gated, pending_rng, stretch = True, None, set()
    reward = term = trunc = None
    for r in steps:
        t = r["t"]
        py = walk[t]["snap"]
        out["last_ante"] = py["round_resets"]["ante"]
        rsd = base.live_game.to_dict()
        dv, cl = state_diff(py, rsd)
        gated = cl["gated"]
        # deck order, every step
        order_keys = [k for k in dv if k == "ORDER:deck" or (k.startswith("MOVE:") and "deck" in k)]
        fronts_eq = deck_fronts(py) == deck_fronts(S.canon.to_json_compatible(rsd))
        out["deck"]["steps"] += 1
        out["deck"]["fronts_equal"] += fronts_eq
        out["deck"]["order_or_move_key"] += bool(order_keys)
        if gated:
            out["deck"]["gated_fronts_equal"] += fronts_eq
            out["deck"]["gated_steps"] += 1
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
                    out["in_stretch_new"].append({"t": t, "new": new, "phase": py["phase"], "ante": out["last_ante"]})
                stretch |= set(cl["sig"])
        if ev:
            e = {"t": t, "kind": ev, "sig": cl["sig"], "gated": gated, "phase": py["phase"], "ante": out["last_ante"],
                 "after_action": walk.get(t - 1, {}).get("action"), "paths": {k: v[:3] for k, v in list(dv.items())[:8]}}
            out["events"].append(e)
            if ev == "first":
                out["first_state_divergence"] = e
        if pending_rng:
            (out["mismatch"] if gated else out["after_divergence"])["rng_after"] += pending_rng
            pending_rng = None
        tab = [S.fa(a) for a in env.action_table]
        origin = None
        if tab != r["table"] and S.holds_aura(base.live_game):
            exp, org = P.aura_map(r["table"], base.live_game)
            if tab == exp:
                origin = org
                out["aura_steps"] += 1
        if origin is None and tab != r["table"] and not (r["action"] is None and (r["terminated"] or r["truncated"])):
            out["first_table_diff"] = {"t": t, "phase": r["phase"], "len_py": len(r["table"]), "len_rs": len(tab),
                                       "gated": gated}
            break
        out["steps"] += 1
        out["gated_steps"] += gated
        both = gated and prev_gated
        want_mask, want_base = r["mask"], r["base_mask"]
        if origin is not None:
            n = len(env.action_masks())
            pm, pb = P.unhex(r["mask"], n), P.unhex(r["base_mask"], n)
            em, eb = np.zeros(n, dtype=bool), np.zeros(n, dtype=bool)
            em[:len(origin)], eb[:len(origin)] = pm[origin], pb[origin]
            want_mask, want_base = P.hexmask(em), P.hexmask(eb)
        rs_score = {k: json.loads(json.dumps(list(v) if isinstance(v, tuple) else v))
                    for k, v in sorted(info.items()) if k.startswith("score/")}
        checks = {
            "mask": (P.hexmask(env.action_masks()) == want_mask if r["action"] is not None else True, gated),
            "base_mask": (P.hexmask(base.action_masks()) == want_base if r["action"] is not None else True, gated),
            "rng_before": (P.rng_state(env) == r["rng_before"], gated),
            "phase": (env._phase() == r["phase"], gated),  # noqa: SLF001
            "memo": (env.memo.value == r["memo_discards_left"], gated),
            "reward": (r["reward"] is None or abs(reward - r["reward"]) < 1e-9, both),
            "flags": (r["reward"] is None or (term, trunc) == (r["terminated"], r["truncated"]), both),
            "run_info": ({k: v for k, v in info.items() if k.startswith("run/")} == r["run_info"], both),
            "score_info": (rs_score == r["score_info"], both),
            "types_21_22": (not any(e[0] in (21, 22) for e in tab), True),
        }
        for k, (ok, gate) in checks.items():
            if not ok:
                (out["mismatch"] if gate else out["after_divergence"])[k] += 1
                if gate and len(out["examples"]) < 6:
                    out["examples"].append({"t": t, "check": k, "phase": r["phase"], "sig": cl["sig"]})
        if r["score_info"].get("score/checks") is not None and both:
            out["score_checks"]["steps_with_score_info"] += 1
        # observation keys
        diff_s2 = []
        for k, v in r["obs"].items():
            a = np.asarray(v, dtype=np.float32)
            b = np.asarray(obs[k])
            if k in MENU_KEYS and origin is not None:
                a = remap(a, origin, b.size)
            same = b.dtype == np.float32 and list(b.shape) == r["obs_shapes"][k] and a.tobytes() == b.ravel().tobytes()
            if k in S2_KEYS:
                if not gated:
                    if not same:
                        out["keys_ungated_differ"][k] += 1
                    continue
                if same:
                    out["key_equal"][k] += 1
                else:
                    diff_s2.append(k)
                continue
            if not gated or same:
                continue
            if k == "global" and a.shape == b.ravel().shape:
                cols = {f"global[{i}]" for i in np.flatnonzero(a.view(np.uint32) != b.ravel().view(np.uint32)).tolist()}
                bad = sorted(cols - {f"global[{c}]" for c in cl["obs_cols"]})
            else:
                bad = [k]
            if bad:
                out["obs_steps_differ"] += 1
                for c in bad:
                    out["obs_cols"][c] += 1
                if len(out["examples"]) < 6:
                    out["examples"].append({"t": t, "check": "obs", "cols": bad[:10], "sig": cl["sig"]})
        if gated:
            out["keys_compared_steps"] += 1
            out["hand_play_gated"] += r["phase"] == "selecting_hand"
        if diff_s2:
            rec = {**r, "snap": py, "seed": head["seed"], "step": t}
            k2 = [k for k in diff_s2 if k == "hand_summary" and
                  k2_facedown(stack, rec, np.asarray(r["obs"][k], dtype=np.float32), np.asarray(obs[k]))]
            for k in k2:
                out["key_classified"][f"{k}|K2_facedown_outside_hand_play"] += 1
                out["k2_cases"].append({"t": t, "phase": r["phase"]})
            diff_s2 = [k for k in diff_s2 if k not in k2]
        if diff_s2:
            cls = classify_keys(stack, rec, diff_s2)
            for k in diff_s2:
                if cls.get(k, "unexplained") in ("unexplained", "equal_on_transfer"):
                    out["key_unexplained"].append({"t": t, "key": k, "class": cls.get(k), "phase": r["phase"],
                                                   "gate": cls.get("_gate_unexplained")})
                else:
                    out["key_classified"][f"{k}|{cls[k]}"] += 1
        out["blinds_beaten"] = r["run_info"].get("run/blinds_beaten", out["blinds_beaten"])
        prev_gated = gated
        if r["action"] is None:
            break
        action = r["action"]
        if origin is not None:
            if origin.count(action) != 1:
                out["aura_stop"] = {"t": t, "entry": r["table"][action]}
                break
            action = origin.index(action)
        obs, reward, term, trunc, info = env.step(action)
        if "rng_after" in r:
            pending_rng = int(P.rng_state(env) != r["rng_after"])
    for k in ("mismatch", "after_divergence", "obs_cols", "key_equal", "key_classified", "keys_ungated_differ", "deck",
              "score_checks"):
        out[k] = dict(out[k])
    out["not_ported"] = base.not_ported_count
    out["score_check_final"] = dict(env.score_check)
    return out


def aggregate(res: list[dict]) -> dict:
    def csum(k):
        return dict(sum((collections.Counter(r[k]) for r in res), collections.Counter()))
    agg = {"tapes": len(res), "steps": sum(r["steps"] for r in res), "gated_steps": sum(r["gated_steps"] for r in res),
           "keys_compared_steps": sum(r["keys_compared_steps"] for r in res),
           "hand_play_gated": sum(r["hand_play_gated"] for r in res),
           "tapes_with_divergence": sum(1 for r in res if r["first_state_divergence"]),
           "events": sum(len(r["events"]) for r in res), "in_stretch_new": sum(len(r["in_stretch_new"]) for r in res),
           "first_table_diffs": [{"tape": r["tape"], **r["first_table_diff"]} for r in res if r["first_table_diff"]],
           "aura_steps": sum(r["aura_steps"] for r in res),
           "aura_stops": [{"tape": r["tape"], **r["aura_stop"]} for r in res if r["aura_stop"]],
           "mismatch": csum("mismatch"), "after_divergence": csum("after_divergence"), "obs_cols": csum("obs_cols"),
           "obs_steps_differ": sum(r["obs_steps_differ"] for r in res), "key_equal": csum("key_equal"),
           "key_classified": csum("key_classified"),
           "key_unexplained": [dict(tape=r["tape"], **u) for r in res for u in r["key_unexplained"]],
           "keys_ungated_differ": csum("keys_ungated_differ"), "deck": csum("deck"),
           "not_ported": sum(r["not_ported"] for r in res),
           "k2_cases": [dict(tape=r["tape"], **c) for r in res for c in r["k2_cases"]],
           "examples": [dict(tape=r["tape"], **e) for r in res for e in r["examples"]][:30]}
    return agg


def main():
    tapedir, outjson = sys.argv[1], sys.argv[2]
    pat = sys.argv[3] if len(sys.argv) > 3 else "t2_*.jsonl.gz"
    rs.set_rng_mode("copy")
    files = sorted(glob.glob(os.path.join(tapedir, pat)))
    res = []
    for p in files:
        r = replay(p)
        res.append(r)
        print(json.dumps({"tape": r["tape"], "steps": r["steps"], "gated": r["gated_steps"], "events": len(r["events"]),
                          "mismatch": r["mismatch"], "key_unexplained": len(r["key_unexplained"]),
                          "table_diff": r["first_table_diff"]}, default=str), flush=True)
    agg = aggregate(res)
    os.makedirs(os.path.dirname(os.path.abspath(outjson)), exist_ok=True)
    with open(outjson, "w") as f:
        json.dump({"agg": agg, "runs": res}, f, indent=1, default=str)
    print(json.dumps({k: v for k, v in agg.items() if k not in ("examples",)}, default=str)[:3000])


if __name__ == "__main__":
    main()
