"""Stage 2 step 11, 42404f6 side (py-42404f6, the frozen checkout's scripts): fixed action tapes through the four
hand-feature stacks, recorded per step for the Rust replay (tests/test_rs_t2_replay.py, t11/t11_rs.py).

Stacks (the frozen `evaluate.make_env`, seed_prefix "T2", every other argument at its default):
  lf  hand_features=True                 (legacy features, HandSummaryWrapper(scored_menu=False)), 500 actions
  lm  scored_menu=True                   (legacy scored menu), 500 actions
  ho  honest_menu=True                   (run07's env), 500 actions
  dm  honest_menu=True, discard_menu=True, actions=640 (run10's env)
Seeds 760001-760030 (the step 11 block). Tape name t2_<seed>_<stack>_a<actions> (four parts, so
stage1/build/label_events.py's walk_of reads the sidecar).

Policy (fixed, recorded as indices; random.Random("T2P_<seed>_<stack>")):
  1. in hand play, with probability 1/2 play greedily: on the menu stacks (lm, ho, dm) the argmax of obs["menu"]
     (np.argmax, the first maximum) when it is positive and the RunWrapper mask allows it (the test_score_check
     policy's half); otherwise (and on lf) the frozen greedy best_play's PlayHand entry when the mask allows it;
  2. otherwise stage1/classify/tapes_deep_py.py's policy unchanged: buy the cheapest affordable shop joker when a slot
     is free; else an action type by the native_py weights W, an entry uniformly among the legal non-idle entries of
     that type; a chosen PlayHand takes the frozen greedy best_play (baselines.best_play over every combination), a
     chosen Discard the first five cards outside it, when the mask allows that entry. SkipBlind and SellJoker are kept
     (weight 1 each), so a skip with an Orbital Tag can occur (decision 8's native G40 case).
  Every policy computation on the live state runs under exporter.Guard (live state unchanged, sort_id counter put
  back).

Per step t (the state before the action; the reset row is t=0), tape row:
  t, phase, obs (every key, flattened float32 values), obs_shapes, table (fa form), mask and base_mask (hex), action
  (index, null on the last row), reward / terminated / truncated / run_info / score_info (the step that led here),
  rng_before (the table generator), memo_discards_left, last_score_total, answers (hand play only: golden_py's
  legacy_answers for lf/lm, honest_answers for ho/dm, under exporter.Guard) and, on dm in hand play, menu_log
  (discard_py.instrumented; its arrays are asserted equal to the observation's).
Walk sidecar w<seed>_<stack>_a<actions>.jsonl.gz: {t, action (engine action, tape form), snap (Stage 2 converter with
the run history, exporter.Tracker fed by hook_wrapper_step)} and a final {t, action: null, snap}.
gzip with mtime 0 and no file name: equal content gives equal bytes on both machines.
Usage: t11_py.py OUTDIR SEED_LO SEED_HI [STACK ...]"""
from __future__ import annotations

import dataclasses
import hashlib
import json
import os
import random
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
BUILD = HERE.parent
PORT = HERE.parents[5]
sys.path.insert(0, str(PORT / "tests" / "parity"))
import exporter as X  # noqa: E402  (puts the frozen scripts on sys.path)

sys.path.insert(0, str(BUILD))
sys.path.insert(0, str(X.FROZEN / "tests"))
import balatro_wrappers as bw  # noqa: E402
import pure_score  # noqa: E402
from evaluate import make_env  # noqa: E402
from hand_features import PLAYING_PHASE, HandSummaryWrapper  # noqa: E402
from baselines import all_combos, best_play  # noqa: E402
from diagnose_hand_play import prepare_state  # noqa: E402
from jackdaw.env.action_space import factored_to_engine_action  # noqa: E402
from jackdaw.engine import card as card_module  # noqa: E402
import golden_py  # noqa: E402  (legacy_answers, honest_answers)
import discard_py  # noqa: E402  (instrumented)

STACKS = {"lf": dict(hand_features=True), "lm": dict(scored_menu=True), "ho": dict(honest_menu=True),
          "dm": dict(honest_menu=True, discard_menu=True, actions=640)}
PREFIX = "T2"
W = {0: 3, 1: 2, 2: 5, 3: 1, 4: 5, 5: 1, 6: 2, 7: 1, 8: 4, 9: 1, 10: 1, 11: 2, 12: 2, 13: 3, 14: 4}  # native_py
SEED_LO, SEED_HI = 760001, 760030


def slots(stack):
    return STACKS[stack].get("actions", 500)


def tape_name(seed, stack):
    return f"t2_{seed}_{stack}_a{slots(stack)}"


def hexmask(m):
    return np.packbits(np.asarray(m, dtype=bool)).tobytes().hex()


def rng_state(env):
    s = env.unwrapped._rng.bit_generator.state  # noqa: SLF001
    return {"bit_generator": s["bit_generator"], "state": str(s["state"]["state"]), "inc": str(s["state"]["inc"]),
            "has_uint32": int(s["has_uint32"]), "uinteger": int(s["uinteger"])}


def jsonable(v):
    try:
        json.dumps(v)
        return v
    except TypeError:
        return repr(v)


def info_part(info, prefix):
    return {k: jsonable(list(v) if isinstance(v, tuple) else v) for k, v in sorted(info.items()) if k.startswith(prefix)}


def obs_json(obs):
    return {k: np.asarray(v, dtype=np.float32).ravel().tolist() for k, v in sorted(obs.items())}


def cheapest_joker_buy(gs, tab, buy_idx):
    """tapes_deep_py.py's rule: the allowed BuyCard entry of the cheapest affordable shop joker, when a slot is free."""
    if len(gs.get("jokers", [])) >= gs.get("joker_slots", 5):
        return None
    shop = gs.get("shop_cards", [])
    cands = []
    for i in buy_idx:
        e = tab[i].entity_target
        if e is None or e >= len(shop):
            continue
        c = shop[e]
        st = c.ability.get("set", "") if isinstance(c.ability, dict) else ""
        if st == "Joker":
            cands.append((c.cost, e, i))
    return min(cands)[2] if cands else None


def choose(env, obs, rnd, stack):
    gs = env.raw_state
    tab = env.action_table
    mask = env.action_masks()
    legal = [i for i in range(len(tab)) if mask[i] and int(tab[i].action_type) not in bw.IDLE_ACTION_TYPES]
    if not legal:
        return None, "no_action"
    if env._phase() == PLAYING_PHASE and rnd.random() < 0.5:  # noqa: SLF001
        if stack != "lf":
            menu = np.asarray(obs["menu"])
            i = int(np.argmax(menu))
            if menu.max() > 0 and i < len(tab) and mask[i]:
                return i, "menu_argmax"
        g = prepare_state(gs)
        best, _ = best_play(g, g["hand"], all_combos(len(gs["hand"])))
        hit = [i for i in legal if int(tab[i].action_type) == 0 and tuple(tab[i].card_target) == tuple(best)]
        if hit:
            return hit[0], "best_play"
    by_type: dict = {}
    for i in legal:
        by_type.setdefault(int(tab[i].action_type), []).append(i)
    buy = cheapest_joker_buy(gs, tab, by_type.get(8, []))
    if buy is not None:
        return buy, "cheapest_joker"
    types = sorted(by_type)
    ty = rnd.choices(types, [W.get(x, 1) for x in types])[0]
    idx = rnd.choice(by_type[ty])
    if ty in (0, 1):
        g = prepare_state(gs)
        best, _ = best_play(g, g["hand"], all_combos(len(gs["hand"])))
        want = tuple(best) if ty == 0 else tuple([i for i in range(len(gs["hand"])) if i not in best][:5])
        hit = [i for i in by_type[ty] if tuple(tab[i].card_target) == want]
        if hit:
            idx = hit[0]
    return idx, f"type{ty}"


def run_one(seed, stack, outdir):
    assert not X.forbidden(seed) and SEED_LO <= seed <= SEED_HI, seed
    card_module.reset_sort_id_counter()
    env = make_env(seed_prefix=PREFIX, **STACKS[stack])
    assert isinstance(env, HandSummaryWrapper)
    tracker = X.Tracker()
    original = X.hook_wrapper_step(type(env), lambda e: tracker)
    name = tape_name(seed, stack)
    try:
        obs, info = env.reset(seed=seed)
        rnd = random.Random(f"T2P_{seed}_{stack}")
        tape = X.gz_writer(os.path.join(outdir, f"{name}.jsonl.gz"))
        walk = X.gz_writer(os.path.join(outdir, f"w{seed}_{stack}_a{slots(stack)}.jsonl.gz"))
        head = {"kind": "header", "seed": seed, "cfg": f"{stack}_a{slots(stack)}", "stack": stack,
                "make_env": {**STACKS[stack], "seed_prefix": PREFIX}, "actions": slots(stack),
                "policy": f"T2P_{seed}_{stack}: in hand play half the time the menu argmax (lm/ho/dm) or best_play, else tapes_deep_py.py's policy",
                "convert_sha256": hashlib.sha256((PORT / "tests" / "parity" / "convert.py").read_bytes()).hexdigest(),
                "exporter_sha256": hashlib.sha256((PORT / "tests" / "parity" / "exporter.py").read_bytes()).hexdigest()}
        tape.write(json.dumps(head) + "\n")
        t, end, reward, term, trunc, rinfo, sinfo = 0, "cap", None, False, False, {}, {}
        why = {}
        while True:
            raw = env.raw_state
            phase = env._phase()  # noqa: SLF001
            tracker.observe(raw)
            rec = {"t": t, "phase": phase, "obs": obs_json(obs),
                   "obs_shapes": {k: list(np.asarray(v).shape) for k, v in sorted(obs.items())},
                   "table": X.table(env), "mask": hexmask(env.action_masks()),
                   "base_mask": hexmask(env.unwrapped.action_masks()), "reward": reward, "terminated": term,
                   "truncated": trunc, "run_info": rinfo, "score_info": sinfo, "rng_before": rng_state(env),
                   "memo_discards_left": X.memo(raw), "last_score_total": X.last_total(raw), "answers": None}
            with X.Guard(raw):
                snap = X.snap(raw, tracker.hist)
                if phase == PLAYING_PHASE:
                    rec["answers"] = (golden_py.legacy_answers(raw, phase) if stack in ("lf", "lm")
                                      else golden_py.honest_answers(raw, phase))
                    if stack == "dm":
                        p, r, log, _ = discard_py.instrumented(raw, env.action_table, slots(stack))
                        assert p.tobytes() == np.asarray(obs["menu_discard"]).tobytes()
                        assert r.tobytes() == np.asarray(obs["menu_discard_ratio"]).tobytes()
                        rec["menu_log"] = log
            if term or trunc:
                end = "terminated" if term else "truncated"
                rec["action"] = None
                tape.write(json.dumps(rec) + "\n")
                walk.write(json.dumps({"t": t, "action": None, "snap": snap}) + "\n")
                break
            with X.Guard(raw):
                idx, how = choose(env, obs, rnd, stack)
            if idx is None:
                end = how
                rec["action"] = None
                tape.write(json.dumps(rec) + "\n")
                walk.write(json.dumps({"t": t, "action": None, "snap": snap}) + "\n")
                break
            why[how] = why.get(how, 0) + 1
            rec["action"], rec["how"] = idx, how
            walk.write(json.dumps({"t": t, "action": X.tape(factored_to_engine_action(env.action_table[idx], raw)),
                                   "snap": snap}) + "\n")
            tape.write(json.dumps(rec) + "\n")
            obs, reward, term, trunc, info = env.step(idx)
            rinfo, sinfo = info_part(info, "run/"), info_part(info, "score/")
            t += 1
        gs = env.raw_state
        summ = {"kind": "summary", "seed": seed, "stack": stack, "steps": t, "end": end, "phase": env._phase(),  # noqa: SLF001
                "ante": gs["round_resets"]["ante"], "run_info": rinfo, "score_check": dict(env.score_check), "how": why}
        tape.write(json.dumps(summ) + "\n")
        tape.close()
        walk.close()
        return summ
    finally:
        type(env).step = original


if __name__ == "__main__":
    out, lo, hi = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    stacks = sys.argv[4:] or list(STACKS)
    os.makedirs(out, exist_ok=True)
    assert pure_score.rng_mode() == "copy"
    for seed in range(lo, hi + 1):
        for stack in stacks:
            print(json.dumps(run_one(seed, stack, out)), flush=True)
