"""Stage 1 step 7 finish: the third tape set (tapes3), P1 format, seeds 710061-710090. A copy of
classify/tapes_deep_py.py (itself testdata/tapes_py.py plus the cheapest-joker buy) with the coordinator's variant
policy (campaign tsv, 9 Nov: "run the deeper policy variant"), read literally:
  * never sell jokers: action type 9 (SellJoker) is dropped from the candidate types;
  * never skip blinds: type 3 (SkipBlind) is dropped;
  * discard only when no play scores: type 1 (Discard) is dropped unless the frozen checkout's best_play over every
    combination of the hand returns a score <= 0;
  * buy the cheapest affordable shop joker when a joker slot is free (tapes_deep_py.py's rule, unchanged);
  * otherwise the native_py policy of tapes_py.py, unchanged.
If dropping types leaves no candidate, the unfiltered candidates are used and the step is counted ("fallback" in the
summary row). The generator string is "S7V_<seed>_<cfg>" (a new set). Output format, file names and the walk sidecar
are tapes_py.py's, so tests/test_rs_p1_replay.py replays them unchanged (JRU_TAPES).
Usage: tapes3_py.py OUTDIR SEED_LO SEED_HI [CFG ...]

Docstring of tapes_deep_py.py follows.
Stage 1 step 7 PROTOTYPE: deeper P1-format tapes. A copy of testdata/tapes_py.py (step 1.1) with ONE policy change:
in the shop, when a joker slot is free and BuyCard is allowed for a joker the run can afford, buy the cheapest such
joker (lowest cost, then lowest shop index), without drawing from the policy generator; otherwise the policy is
tapes_py.py's unchanged. The generator string is "S7D_<seed>_<cfg>" (not S1T), so these tapes are a new set.
Output format, file names and the walk sidecar are tapes_py.py's, so tests/test_rs_p1_replay.py's machinery and
classify/scan.py replay them unchanged (point JRU_TAPES at the output directory).

Original docstring of tapes_py.py follows.
Stage 1 step 1.1: P1 (T) tapes on 42404f6 (py-42404f6 + frozen checkout's make_base_env + RunWrapper).

For each seed and config (budget 218/200 x slots 500/640): RunWrapper(make_base_env(full_combos, actions)) with every
other argument at the frozen defaults (max_steps=600, seed_prefix TRAIN, reward_shaping False; RunWrapper defaults),
reset(seed=s), then the Stage 0 (vi) native_py policy: random.Random("S1T_<seed>_<cfg>") picks an action type by
weight, then an entry uniformly, over the entries RunWrapper.action_masks() allows (idle masked, Cerulean Bell filter
applied); a chosen PlayHand takes the frozen checkout's greedy play (baselines.best_play), a chosen Discard the first
five cards outside it, when the mask allows that entry.

Per step (the reset row included) writes: observation (every key, flattened), the RunWrapper mask and the base mask
(hex of the packed bits), the table (fa form), reward, terminated, truncated, run/* info, the chosen index, the full
numpy bit-generator state of the table generator before and after the step, and the info keys.
A walk-format sidecar (Stage 0 format: {t, action: engine action, snap: convert(state before)} plus a final
{action: null} line) lets the 1.2 case builder replay the run with py_step and run its no-drift check.
Outputs are gzip with mtime 0 and no file name, so equal content gives equal bytes.
Usage: tapes_py.py OUTDIR SEED_LO SEED_HI [CFG ...]"""
import dataclasses, gzip, io, json, os, random, sys
HERE = os.path.dirname(os.path.abspath(__file__))
S0 = os.path.join(os.path.dirname(os.path.dirname(HERE)), "stage0")
sys.path[:0] = [S0, os.path.join(S0, "upstream_0ca1802"), os.path.expanduser("~/.t3/worktrees/balatro_rl/pre-rust-port/scripts")]
import numpy as np
import convert, canon
import balatro_wrappers as bw
from baselines import best_play, all_combos           # frozen checkout's greedy rule, a walk policy only
from diagnose_hand_play import prepare_state
from jackdaw.env.action_space import factored_to_engine_action
from jackdaw.engine import card as card_module

CFGS = {"b218_a500": (True, 500), "b218_a640": (True, 640), "b200_a500": (False, 500), "b200_a640": (False, 640)}
W = {0: 3, 1: 2, 2: 5, 3: 1, 4: 5, 5: 1, 6: 2, 7: 1, 8: 4, 9: 1, 10: 1, 11: 2, 12: 2, 13: 3, 14: 4}  # = vi/native_py.py
HARD_CAP = 5000   # the base env truncates at 600 steps first; this only guards a runaway loop


def forbidden(s):
    return 100000 <= s <= 100299 or 200000 <= s <= 200029


def gz_writer(path):
    return io.TextIOWrapper(gzip.GzipFile(filename="", mode="wb", fileobj=open(path, "wb"), mtime=0), encoding="utf-8")


def fa(a):
    return [int(a.action_type), a.entity_target, list(a.card_target) if a.card_target is not None else None]


def hexmask(m):
    return np.packbits(np.asarray(m, dtype=bool)).tobytes().hex()


def rng_state(env):
    s = env.unwrapped._rng.bit_generator.state
    return {"bit_generator": s["bit_generator"], "state": str(s["state"]["state"]), "inc": str(s["state"]["inc"]),
            "has_uint32": int(s["has_uint32"]), "uinteger": int(s["uinteger"])}


def obs_json(obs):
    return {k: np.asarray(v).ravel().tolist() for k, v in sorted(obs.items())}


def jsonable(v):
    try:
        json.dumps(v); return v
    except TypeError:
        return repr(v)


def run_info(info):
    return {k: jsonable(v) for k, v in sorted(info.items()) if k.startswith("run/")}


def engine_tape(a):
    vals = [list(v) if isinstance(v, tuple) else (v.value if hasattr(v, "value") else v) for v in
            (getattr(a, f.name) for f in dataclasses.fields(a))]
    return [type(a).__name__, *vals]


def snap_of(gs):
    return canon.to_json_compatible(convert.py_state_to_snapshot(gs))


def cheapest_joker_buy(gs, tab, buy_idx):
    """The step 7 policy change: the allowed BuyCard entry of the cheapest affordable shop joker, when a slot is free."""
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
        if st == "Joker":                       # affordability: the RunWrapper mask already checked it
            cands.append((c.cost, e, i))
    return min(cands)[2] if cands else None


def run_one(seed, name, outdir):
    full, slots = CFGS[name]
    card_module.reset_sort_id_counter()   # absolute sort ids reach the snapshot: same per run in any process
    env = bw.RunWrapper(bw.make_base_env(full_combos=full, actions=slots))
    obs, info = env.reset(seed=seed)
    base = env.unwrapped
    rnd = random.Random(f"S7V_{seed}_{name}")
    fallback = 0
    tape = gz_writer(os.path.join(outdir, f"p1_{seed}_{name}.jsonl.gz"))
    walk = gz_writer(os.path.join(outdir, f"w{seed}_{name}.jsonl.gz"))
    head = {"kind": "header", "seed": seed, "cfg": name, "full_combos": full, "actions": slots,
            "make_base_env": "defaults except full_combos, actions", "policy": f"S7V_{seed}_{name}", "policy_change": "buy the cheapest affordable joker when a slot is free; never sell jokers (no type 9); never skip blinds (no type 3); discard (type 1) only when best_play scores <= 0"}
    tape.write(json.dumps(head) + "\n")
    t, end, reward, term, trunc = 0, "hard_cap", None, False, False
    rinfo = {}
    while t < HARD_CAP:
        gs = base._inner._adapter._gs
        tab = base._action_table
        mask = env.action_masks()
        rec = {"t": t, "obs": obs_json(obs), "table": [fa(a) for a in tab], "mask": hexmask(mask),
               "base_mask": hexmask(base.action_masks()), "n_table": len(tab), "phase": env._phase(),
               "reward": reward, "terminated": term, "truncated": trunc, "run_info": rinfo,
               "info_keys": sorted(info.keys()), "rng_before": rng_state(env)}
        if term or trunc:
            end = "terminated" if term else "truncated"
            rec["action"] = None
            tape.write(json.dumps(rec) + "\n")
            break
        legal = [i for i in range(len(tab)) if mask[i] and int(tab[i].action_type) not in bw.IDLE_ACTION_TYPES]
        if not legal:
            end = "no_action"; rec["action"] = None; tape.write(json.dumps(rec) + "\n"); break
        by_type = {}
        for i in legal:
            by_type.setdefault(int(tab[i].action_type), []).append(i)
        drop = {3, 9}
        if 1 in by_type:
            g = prepare_state(gs); _, best_s = best_play(g, g["hand"], all_combos(len(gs["hand"])))
            if best_s > 0:
                drop.add(1)
        kept = {k: v for k, v in by_type.items() if k not in drop}
        if kept:
            by_type = kept
        else:
            fallback += 1
        buy = cheapest_joker_buy(gs, tab, by_type.get(8, []))
        if buy is not None:
            ty, idx = 8, buy
        else:
            types = sorted(by_type)
            ty = rnd.choices(types, [W.get(x, 1) for x in types])[0]
            idx = rnd.choice(by_type[ty])
        if ty in (0, 1):
            g = prepare_state(gs); best, _ = best_play(g, g["hand"], all_combos(len(gs["hand"])))
            want = tuple(best) if ty == 0 else tuple([i for i in range(len(gs["hand"])) if i not in best][:5])
            hit = [i for i in by_type[ty] if tuple(tab[i].card_target) == want]
            if hit: idx = hit[0]
        rec["action"] = idx
        walk.write(json.dumps({"t": t, "action": engine_tape(factored_to_engine_action(tab[idx], gs)),
                               "snap": snap_of(gs)}) + "\n")
        obs, reward, term, trunc, info = env.step(idx)
        rinfo = run_info(info)
        rec["rng_after"] = rng_state(env)
        tape.write(json.dumps(rec) + "\n")
        t += 1
    walk.write(json.dumps({"t": t, "action": None, "snap": snap_of(base._inner._adapter._gs)}) + "\n")
    gs = base._inner._adapter._gs
    summ = {"kind": "summary", "seed": seed, "cfg": name, "steps": t, "end": end, "phase": env._phase(),
            "ante": gs["round_resets"]["ante"], "run_info": rinfo, "fallback": fallback}
    tape.write(json.dumps(summ) + "\n")
    tape.close(); walk.close()
    return summ


if __name__ == "__main__":
    outdir, lo, hi = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    cfgs = sys.argv[4:] or list(CFGS)
    os.makedirs(outdir, exist_ok=True)
    for seed in range(lo, hi + 1):
        assert not forbidden(seed) and 710061 <= seed <= 710090, f"seed {seed} outside the tapes3 range"
        for name in cfgs:
            print(json.dumps(run_one(seed, name, outdir)), flush=True)
