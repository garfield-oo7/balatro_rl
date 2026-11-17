"""readers/ PROTOTYPE, Python side: debuffed-joker fixture for Joker Stencil and Swashbuckler (Opus r1 objection 2 note).
42404f6 skips debuffed Stencils in Stencil's count (jokers.py:1119-1125) and debuffed jokers in Swashbuckler's sum
(jokers.py:1995); vanilla card.lua:4203-4207 and 4240-4247 (and Rust cards.rs update_cards) count them all.
On selecting_hand states replayed from walk tapes, inject a case's jokers, set the named ones debuffed, and score every
structural combo of the live hand on the lookahead's frozen view (prepare_state) twice: 42404f6 as is ("py") and with the
two handlers patched to the Lua rule ("lua"). Usage: debuff_py.py OUT.jsonl STATES_PER_WALK WALK.jsonl..."""
import copy, dataclasses, json, os, sys
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [HERE, os.path.join(HERE, "upstream_0ca1802"), os.path.expanduser("~/.t3/worktrees/balatro_rl/pre-rust-port/scripts")]
import convert, canon, pure_score
from diagnose_hand_play import prepare_state
from hand_features import structural_combos
from jackdaw.env import BalatroGymnasiumEnv, DirectAdapter
from jackdaw.engine.game import step as py_step
from jackdaw.engine import actions as A
from jackdaw.engine import jokers as JK
from jackdaw.engine.card_factory import create_joker

# (name, [(key, edition, debuffed)])
CASES = [
    ("stencil2_one_debuffed", [("j_stencil", None, False), ("j_stencil", None, True), ("j_joker", None, False)]),
    ("stencil2_control", [("j_stencil", None, False), ("j_stencil", None, False), ("j_joker", None, False)]),
    ("stencil_neighbour_debuffed", [("j_stencil", None, False), ("j_joker", None, True)]),
    ("swash_neighbour_debuffed", [("j_swashbuckler", None, False), ("j_joker", {"polychrome": True}, True), ("j_egg", None, False)]),
    ("swash_control", [("j_swashbuckler", None, False), ("j_joker", {"polychrome": True}, False), ("j_egg", None, False)]),
    ("both", [("j_stencil", None, False), ("j_swashbuckler", None, False), ("j_stencil", None, True), ("j_abstract", None, True)]),
]
PY_STENCIL, PY_SWASH = JK._REGISTRY["j_stencil"], JK._REGISTRY["j_swashbuckler"]

def lua_stencil(card, ctx):            # card.lua:4203-4207: every Stencil counts, debuffed or not
    if ctx.joker_main:
        x = ctx.game.joker_slots - ctx.game.joker_count + sum(1 for j in (ctx.jokers or []) if j.center_key == "j_stencil")
        if x > 1:                       # the shared x_mult > 1 rule (Rust joker/mod.rs) scores it; same test as 42404f6
            return JK.JokerResult(Xmult_mod=x)
    return None

def lua_swash(card, ctx):              # card.lua:4240-4247: every other card in G.jokers
    if ctx.joker_main and ctx.jokers:
        s = sum(j.sell_cost for j in ctx.jokers if j is not card)
        if s > 0:
            return JK.JokerResult(mult_mod=s)
    return None

out_path, per_walk = sys.argv[1], int(sys.argv[2]); walks = sys.argv[3:]
out = open(out_path, "w"); n = 0
def to_action(t):
    name, *vals = t; cls = getattr(A, name)
    return cls(**{f.name: (tuple(v) if isinstance(v, list) else v) for f, v in zip(dataclasses.fields(cls), vals)})
for w in walks:
    rows = [json.loads(l) for l in open(w)]; seed = int(rows[0]["snap"]["run"]["seed"])
    assert not (100000 <= seed <= 100299 or 200000 <= seed <= 200029)
    env = BalatroGymnasiumEnv(adapter_factory=DirectAdapter); env.reset(seed=seed); gs = env._inner._adapter._gs; k = 0
    for r in rows:
        if k >= per_walk: break
        if str(gs["phase"]) == "selecting_hand" and gs["hand"] and not gs["jokers"]:
            for cname, spec in CASES:
                raw = copy.deepcopy(gs)
                for key, ed, deb in spec:
                    j = create_joker(key, ed); j.set_cost(); raw["jokers"] = list(raw["jokers"]) + [j]; j.add_to_deck(raw)
                for (key, ed, deb), j in zip(spec, raw["jokers"]):
                    j.debuff = deb
                g = prepare_state(raw); hand = g["hand"]; combos = structural_combos(hand)
                res = {}
                for mode in ("py", "lua"):
                    JK._REGISTRY["j_stencil"], JK._REGISTRY["j_swashbuckler"] = (PY_STENCIL, PY_SWASH) if mode == "py" else (lua_stencil, lua_swash)
                    try:
                        sc = pure_score.Scorer(g, hand); res[mode] = [sc.total(c) for c in combos]
                    finally:
                        JK._REGISTRY["j_stencil"], JK._REGISTRY["j_swashbuckler"] = PY_STENCIL, PY_SWASH
                snap = convert.py_state_to_snapshot(raw)
                assert [j["debuff"] for j in snap["areas"]["jokers"]] == [d for _, _, d in spec], "converter dropped a joker debuff"
                out.write(json.dumps({"case": cname, "seed": seed, "blind": raw["blind"].key if hasattr(raw["blind"], "key") else None,
                                      "snap": canon.to_json_compatible(snap), "ids": [c.sort_id for c in hand],
                                      "combos": [list(c) for c in combos], "py": res["py"], "lua": res["lua"]}) + "\n"); n += 1
            k += 1
        if r["action"] is None: break
        gs = py_step(gs, to_action(r["action"]))
print("cases", n)
