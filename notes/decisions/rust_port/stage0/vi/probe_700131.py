"""Stage 0 (vi) PROTOTYPE probe (py-rust023): native run 700131 b218_a640, the one table difference left with the
round-eval sell probe on. Loads 42404f6's state at t=39, plays the tape's action on the transferred state and on the
native Rust state, and prints the outcome and the state difference at t=39."""
import gzip, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), "upstream_0ca1802")]
import canon, compat_env as ce
from jackdaw.core import Game
run = next(json.loads(l) for l in gzip.open(os.path.join(HERE, "out/native.jsonl.gz"), "rt")
           if '"seed": 700131, "cfg": "b218_a640"' in l)
T = int(sys.argv[1]) if len(sys.argv) > 1 else 39
st = run["steps"][T]; act = st["table"][st["action"]]
print("t", T, "phase", st["snap"]["phase"], "action", act, "py next table", run["steps"][T + 1]["table"][:3])
env = ce.make_base_env(max_steps=10_000, full_combos=True, actions=640); env.reset(seed=700131)
for s in run["steps"][:T]: env.step(s["action"])
nat = env.live_game
print("native rs: hands_left", nat.hands_left, "chips", nat.chips, "blind", nat.blind)
print("py snap : hands_left", st["snap"]["current_round"]["hands_left"], "chips", st["snap"]["game"]["chips"], "blind", st["snap"]["blind"]["key"], st["snap"]["blind"]["chips"])
d = canon.diff(json.loads(json.dumps(canon.to_json_compatible(nat.to_dict()))), st["snap"], limit=40)
print("native vs py state diff at t:", [x for x in d if "sort_id" not in x][:25])
x = Game.from_dict(canon.from_json_compatible(st["snap"]))
tab, _ = ce.table_for_game(env, x, __import__("numpy").random.default_rng(0))
from jackdaw.env.rust_env import factored_to_engine_action
a = [t for t in tab if [int(t.action_type), t.entity_target, list(t.card_target) if t.card_target else None] == act][0]
x.step(factored_to_engine_action(a, x)); print("transferred S_t + action ->", x.phase, "chips", x.chips)
nat.step(factored_to_engine_action(a, nat)); print("native + action ->", nat.phase, "chips", nat.chips)
print("py at t+1 phase", run["steps"][T + 1].get("snap", {}).get("phase"), "py next table", run["steps"][T + 1]["table"])
# first step where the native Rust cards (areas, by rank of sort id) differ from 42404f6's
import re, collections
env = ce.make_base_env(max_steps=10_000, full_combos=True, actions=640); env.reset(seed=700131)
def norm(d):
    d = json.loads(json.dumps(canon.to_json_compatible(d)))
    return {a: [(c["front"], c["center"]) for c in v] for a, v in d["areas"].items()}
for s in run["steps"][:T + 1]:
    a, b = norm(s["snap"]), norm(env.live_game.to_dict())
    bad = [k for k in a if a[k] != b.get(k)]
    if bad:
        print("first card-area difference at t", s["t"], s["snap"]["phase"], bad, "prev action", run["steps"][s["t"] - 1]["table"][run["steps"][s["t"] - 1]["action"]])
        print("  py", a[bad[0]][:10]); print("  rs", b[bad[0]][:10]); break
    env.step(s["action"])
