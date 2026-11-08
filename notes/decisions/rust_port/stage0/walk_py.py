"""Python (42404f6) side of the lockstep converter walk (Stage 0 PROTOTYPE).
Random legal play on a non-panel seed; writes JSONL lines {t, action, snap} where snap is the converted
state BEFORE the action, and a last line {t, action: null, snap} for the final state.
Usage: walk_py.py SEED OUT.jsonl [MAX_STEPS]"""
import json, os, random, sys, dataclasses
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "upstream_0ca1802")]
import convert, canon
sys.path.insert(0, os.path.expanduser('~/.t3/worktrees/balatro_rl/pre-rust-port/scripts'))
from baselines import best_play, all_combos
from diagnose_hand_play import prepare_state
from jackdaw.env import BalatroGymnasiumEnv, DirectAdapter
from jackdaw.engine import actions as A
from jackdaw.engine.game import step as py_step

seed, out = int(sys.argv[1]), sys.argv[2]
assert not (100000 <= seed <= 100299 or 200000 <= seed <= 200029), "panel/pilot seed"
max_steps = int(sys.argv[3]) if len(sys.argv) > 3 else 400
rnd = random.Random(f"walk{seed}")
env = BalatroGymnasiumEnv(adapter_factory=DirectAdapter); env.reset(seed=seed)
gs = env._inner._adapter._gs

WEIGHT = {"PlayHand": 8, "Discard": 1, "SelectBlind": 5, "SkipBlind": 1, "CashOut": 5, "NextRound": 2,
          "BuyCard": 4, "OpenBooster": 3, "PickPackCard": 4, "SkipPack": 1, "Reroll": 1, "SellCard": 1,
          "UseConsumable": 2, "RedeemVoucher": 2, "SortHand": 0.2, "SwapHandLeft": 0.1, "SwapHandRight": 0.1,
          "SwapJokersLeft": 0.2, "SwapJokersRight": 0.2}

def tape(a):
    vals = [list(v) if isinstance(v, tuple) else (v.value if hasattr(v, "value") else v) for v in
            (getattr(a, f.name) for f in dataclasses.fields(a))]
    return [type(a).__name__, *vals]

def fill(a):
    n = len(gs["hand"])
    if isinstance(a, A.PlayHand):  # the project's greedy rule (frozen checkout baselines.best_play), a walk policy only
        g = prepare_state(gs); best, _ = best_play(g, g["hand"], all_combos(n)); return A.PlayHand(card_indices=tuple(best))
    if isinstance(a, A.Discard):
        k = rnd.randint(1, min(5, n)); return type(a)(card_indices=tuple(sorted(rnd.sample(range(n), k))))
    if isinstance(a, (A.UseConsumable, A.PickPackCard)) and not a.target_indices and n and rnd.random() < 0.7:
        k = rnd.randint(1, min(2, n)); return type(a)(card_index=a.card_index, target_indices=tuple(sorted(rnd.sample(range(n), k))))
    return a

with open(out, "w") as f:
    t = 0
    while t < max_steps:
        legal = A.get_legal_actions(gs)
        if not legal: break
        snap = canon.to_json_compatible(convert.py_state_to_snapshot(gs))
        for _ in range(20):
            a = fill(rnd.choices(legal, [WEIGHT.get(type(x).__name__, 1) for x in legal])[0])
            try:
                import copy; trial = copy.deepcopy(gs); py_step(trial, a); break
            except Exception as e:
                a = None
        if a is None: break
        gs = py_step(gs, a)
        f.write(json.dumps({"t": t, "action": tape(a), "snap": snap}) + "\n"); t += 1
    f.write(json.dumps({"t": t, "action": None, "snap": canon.to_json_compatible(convert.py_state_to_snapshot(gs))}) + "\n")
print("steps", t, "phase", gs["phase"], "ante", gs["round_resets"]["ante"])
