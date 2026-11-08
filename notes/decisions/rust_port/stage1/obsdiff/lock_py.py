"""Stage 1 Q2 obsdiff PROTOTYPE: copy of stage0/vi/native_py.py that also records the base observation the env
returns (reset and every step) for the first 40 steps; one config (b218_a500) by default.
Original: Stage 0 (vi) PROTOTYPE, Python side of the native lockstep (py-42404f6, frozen checkout's make_base_env).

reset(seed=s) on 42404f6's env (game seed str(s), table generator default_rng(s)), then a fixed random policy over
the table's non-idle entries (type first, by weight, then an entry uniformly; random.Random("S0VI_<seed>_<cfg>"));
a chosen PlayHand takes the frozen checkout's greedy play (baselines.best_play), a chosen Discard the (first five)
cards outside it, when the table holds that entry.
Records per step the full table, the chosen index and (first 40 steps) conv(state).
Usage: native_py.py OUT.jsonl.gz [SEED_LO SEED_HI] [MAX_STEPS]"""
import gzip, json, os, random, sys
HERE = os.path.dirname(os.path.abspath(__file__)); S0 = os.path.join(os.path.dirname(os.path.dirname(HERE)), "stage0")
sys.path[:0] = [S0, os.path.join(S0, "upstream_0ca1802"), os.path.expanduser("~/.t3/worktrees/balatro_rl/pre-rust-port/scripts")]
import convert, canon
import balatro_wrappers as bw
from baselines import best_play, all_combos           # frozen checkout's greedy rule, used as a walk policy only
from diagnose_hand_play import prepare_state

CFGS = [("b218_a500", True, 500)]
W = {0: 3, 1: 2, 2: 5, 3: 1, 4: 5, 5: 1, 6: 2, 7: 1, 8: 4, 9: 1, 10: 1, 11: 2, 12: 2, 13: 3, 14: 4}
out = gzip.open(sys.argv[1], "wt")
lo, hi = (int(sys.argv[2]), int(sys.argv[3])) if len(sys.argv) > 3 else (700101, 700143)
max_steps = int(sys.argv[4]) if len(sys.argv) > 4 else 40
SNAP_STEPS = 40

def fa(a):
    return [int(a.action_type), a.entity_target, list(a.card_target) if a.card_target is not None else None]

for seed in range(lo, hi + 1):
    assert not (100000 <= seed <= 100299 or 200000 <= seed <= 200029)
    for name, full, slots in CFGS:
        env = bw.make_base_env(max_steps=10_000, full_combos=full, actions=slots)
        obs, _ = env.reset(seed=seed)
        rnd = random.Random(f"S0VI_{seed}_{name}")
        steps = []; end = "max_steps"
        for t in range(max_steps):
            tab = env._action_table; gs = env._inner._adapter._gs
            rec = {"t": t, "table": [fa(a) for a in tab], "obs": {k: v.tolist() for k, v in obs.items()},
                   "shape": {k: list(v.shape) for k, v in obs.items()}, "dtype": {k: str(v.dtype) for k, v in obs.items()}}
            if t < SNAP_STEPS:
                rec["snap"] = json.loads(json.dumps(canon.to_json_compatible(convert.py_state_to_snapshot(env._inner._adapter._gs))))
            by_type = {}
            for i, a in enumerate(tab):
                if int(a.action_type) not in bw.IDLE_ACTION_TYPES: by_type.setdefault(int(a.action_type), []).append(i)
            if not by_type:
                end = "no_action"; steps.append(rec); break
            types = sorted(by_type)
            ty = rnd.choices(types, [W.get(x, 1) for x in types])[0]
            idx = rnd.choice(by_type[ty])
            if ty in (0, 1):  # greedy play / discard the cards outside it, when the table holds that entry
                g = prepare_state(gs); best, _ = best_play(g, g["hand"], all_combos(len(gs["hand"])))
                want = tuple(best) if ty == 0 else tuple([i for i in range(len(gs["hand"])) if i not in best][:5])
                hit = [i for i in by_type[ty] if tuple(tab[i].card_target) == want]
                if hit: idx = hit[0]
            rec["action"] = idx
            steps.append(rec)
            try:
                obs, _r, term, trunc, _i = env.step(idx)
            except Exception as e:
                end = f"step_error: {type(e).__name__}: {str(e)[:150]}"; break
            if term or trunc:
                end = "terminated" if term else "truncated"
                steps.append({"t": t + 1, "table": [], "terminal": True, "obs": {k: v.tolist() for k, v in obs.items()},
                              "shape": {k: list(v.shape) for k, v in obs.items()}, "dtype": {k: str(v.dtype) for k, v in obs.items()},
                              "snap": json.loads(json.dumps(canon.to_json_compatible(convert.py_state_to_snapshot(env._inner._adapter._gs))))}); break
        out.write(json.dumps({"seed": seed, "cfg": name, "end": end, "steps": steps}) + "\n")
        print(seed, name, len(steps), end, flush=True)
out.close()
