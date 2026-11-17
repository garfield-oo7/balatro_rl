"""Stage 0 (iii) PROTOTYPE, Python side: 42404f6 `_passives` on every joker, add and remove, with editions,
a decayed Turtle Bean, debuffed candidates, Oops with Oops held. Base state: the first shop state of a walk tape
(non-panel seed). Writes JSONL cases {id, kind, base (converted snapshot), cand (converted card dict) or held_index,
py: [hand_size, probabilities_normal]}.
Usage: passives_py.py WALK.jsonl OUT.jsonl"""
import copy, json, os, pickle, sys
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [HERE, os.path.join(HERE, "upstream_0ca1802"), os.path.expanduser("~/.t3/worktrees/balatro_rl/pre-rust-port/scripts")]
import convert, canon
from scripted_shop import _passives
from jackdaw.env import BalatroGymnasiumEnv, DirectAdapter
from jackdaw.engine.game import step as py_step
from jackdaw.engine import actions as A
from jackdaw.engine.card_factory import create_joker
from jackdaw.engine.data.prototypes import JOKERS

rows = [json.loads(l) for l in open(sys.argv[1])]
seed = int(rows[0]["snap"]["run"]["seed"])
env = BalatroGymnasiumEnv(adapter_factory=DirectAdapter); env.reset(seed=seed); gs = env._inner._adapter._gs
def act(t):
    name, *vals = t; cls = getattr(A, name)
    import dataclasses
    kw = {f.name: (tuple(v) if isinstance(v, list) else v) for f, v in zip(dataclasses.fields(cls), vals)}
    return cls(**kw)
for r in rows:
    if str(gs["phase"]) == "shop": break
    gs = py_step(gs, act(r["action"]))
assert str(gs["phase"]) == "shop", gs["phase"]
EDITIONS = [None, {"foil": True}, {"holo": True}, {"polychrome": True}, {"negative": True}]
out = open(sys.argv[2], "w"); n = 0
def emit(kind, raw, cand=None, held_index=None, extra=None):
    global n
    snap = canon.to_json_compatible(convert.py_state_to_snapshot(raw))
    if cand is not None:
        hs, pr = _passives(raw, cand, add=True); cd = canon.to_json_compatible(convert.export_card(cand, raw))
    else:
        j = raw["jokers"][held_index]; hs, pr = _passives(raw, j, add=False); cd = None
    out.write(json.dumps({"id": n, "kind": kind, "base": snap, "cand": cd, "held_index": held_index,
                          "py": [hs, pr.get("normal")], **(extra or {})}) + "\n"); n += 1
def holding(raw, card):
    """raw with `card` held, its passive applied the way the engine's buy does (add_to_deck on the real state)."""
    r = copy.copy(raw); r["jokers"] = list(raw["jokers"]) + [card]
    for k in ("probabilities", "round_resets", "current_round"): r[k] = copy.deepcopy(raw[k])
    card.add_to_deck(r); return r
base = gs
for key in sorted(JOKERS):
    for ed in EDITIONS:
        emit("add", base, create_joker(key, ed), extra={"key": key, "edition": ed})
        held = holding(base, create_joker(key, ed))
        emit("remove", held, held_index=len(held["jokers"]) - 1, extra={"key": key, "edition": ed})
    c = create_joker(key); c.debuff = True
    emit("add_debuffed", base, c, extra={"key": key})
tb = create_joker("j_turtle_bean"); tb.ability["extra"]["h_size"] = 2
emit("add", base, tb, extra={"key": "j_turtle_bean", "note": "decayed h_size 2"})
held = holding(base, copy.deepcopy(tb)); emit("remove", held, held_index=len(held["jokers"]) - 1, extra={"key": "j_turtle_bean", "note": "decayed"})
oops_held = holding(base, create_joker("j_oops"))
emit("add", oops_held, create_joker("j_oops"), extra={"key": "j_oops", "note": "second Oops"})
two = holding(oops_held, create_joker("j_oops"))
emit("remove", two, held_index=len(two["jokers"]) - 1, extra={"key": "j_oops", "note": "sell one of two"})
e = create_joker("j_juggler", eternal=True); held = holding(base, e)
emit("remove", held, held_index=len(held["jokers"]) - 1, extra={"key": "j_juggler", "note": "eternal"})
# A crowded board: Juggler (foil), Oops, Stuntman, decayed Turtle Bean, Troubadour held; add every joker, remove each held.
crowd = base
for k in ["j_juggler", "j_oops", "j_stuntman", "j_turtle_bean", "j_troubadour"]:
    c = create_joker(k, {"foil": True} if k == "j_juggler" else None)
    if k == "j_turtle_bean": c.ability["extra"]["h_size"] = 3
    crowd = holding(crowd, c)
for key in sorted(JOKERS):
    emit("add_crowded", crowd, create_joker(key), extra={"key": key})
for i in range(len(crowd["jokers"])):
    emit("remove_crowded", crowd, held_index=i, extra={"key": crowd["jokers"][i].center_key})
# candidate flagged added_to_deck in the dict (Rust guard check)
for key in ["j_juggler", "j_oops", "j_troubadour", "j_stuntman", "j_merry_andy", "j_turtle_bean"]:
    emit("add_flagged", base, create_joker(key), extra={"key": key, "flag_added": True})
print("cases", n, "seed", seed, "base hand_size", base["hand_size"], "jokers", [j.center_key for j in base["jokers"]])
