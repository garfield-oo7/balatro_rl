"""Copied from iv/swap_py.py for readers/: the reader groups gain the other context readers (appended, so the iv
groups keep their positions), and every injected state gets skips 3, Tarot usage 2 and a firing Loyalty Card count.
Stage 0 (iv) PROTOTYPE, Python side: lookahead node hands (baselines.Lookahead's draw rule: play the best combo or
discard a keep-set complement, refill from the local deck, depth 2) on selecting_hand states replayed from walk tapes,
with full-deck readers and hands_left readers injected. For each node: the node hand and local deck (sort ids) and
Scorer(gs_frozen, node_hand).total for every structural combo, gs_frozen = prepare_state(live raw) as the lookahead uses.
Usage: swap_py.py OUT.jsonl MAX_STATES WALK.jsonl..."""
import copy, dataclasses, json, os, sys
import numpy as np
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [HERE, os.path.join(HERE, "upstream_0ca1802"), os.path.expanduser("~/.t3/worktrees/balatro_rl/pre-rust-port/scripts")]
import convert, canon, pure_score
from diagnose_hand_play import prepare_state
from hand_features import structural_combos
from baselines import best_play, keep_sets
from jackdaw.env import BalatroGymnasiumEnv, DirectAdapter
from jackdaw.engine.game import step as py_step
from jackdaw.engine import actions as A
from jackdaw.engine.card_factory import create_joker

READERS = [["j_blue_joker"], ["j_steel_joker", "j_stone"], ["j_erosion"], ["j_drivers_license"], ["j_acrobat", "j_dusk"],
           ["j_banner", "j_mystic_summit"], ["j_blue_joker", "j_steel_joker", "j_stone", "j_erosion", "j_drivers_license", "j_acrobat", "j_bull"],
           ["j_joker"]]
EXTRA = [["j_stencil", "j_stencil", "j_joker"], ["j_swashbuckler", "j_abstract", "j_egg"], ["j_throwback", "j_fortune_teller"],
         ["j_loyalty_card"], ["j_supernova", "j_card_sharp", "j_obelisk"], ["j_idol", "j_ancient"],
         ["j_blueprint", "j_stencil", "j_brainstorm"], ["j_stencil", "j_swashbuckler", "j_throwback", "j_fortune_teller", "j_loyalty_card", "j_bull", "j_abstract"]]
out_path, max_states = sys.argv[1], int(sys.argv[2]); walks = sys.argv[3:]
DISCARD = os.environ.get("S0IV_MODE") == "discard"   # discard menu: honest view, low bound per combo (best_low's inner call)
if DISCARD:
    from honest_view import honest_scoring_view, player_view
    READERS = [k + ["j_bloodstone", "j_misprint"] for k in READERS[:4]] + [["j_bootstraps", "j_matador"], ["j_blue_joker", "j_space", "j_oops"]] + READERS[4:]
READERS = READERS + EXTRA
out = open(out_path, "w"); n = 0; rng = np.random.default_rng(7004)
def to_action(t):
    name, *vals = t; cls = getattr(A, name)
    return cls(**{f.name: (tuple(v) if isinstance(v, list) else v) for f, v in zip(dataclasses.fields(cls), vals)})
def draw(deck, k):
    idx = rng.choice(len(deck), size=min(k, len(deck)), replace=False)
    return [deck[i] for i in idx], [d for j, d in enumerate(deck) if j not in set(idx.tolist())]
for w in walks:
    rows = [json.loads(l) for l in open(w)]; seed = int(rows[0]["snap"]["run"]["seed"])
    env = BalatroGymnasiumEnv(adapter_factory=DirectAdapter); env.reset(seed=seed); gs = env._inner._adapter._gs
    for r in rows:
        if n >= max_states: break
        if str(gs["phase"]) == "selecting_hand" and gs["hand"] and len(gs["deck"]) >= 10:
            raw = copy.deepcopy(gs); keys = READERS[n % len(READERS)]
            raw["skips"] = 3; raw["consumable_usage_total"] = {"tarot": 2, "planet": 0, "all": 2}
            for k in keys:
                j = create_joker(k); j.set_cost(); raw["jokers"] = list(raw["jokers"]) + [j]; j.add_to_deck(raw)
                if k == "j_loyalty_card": j.ability["hands_played_at_create"] = int(raw.get("hands_played", 0)) - 5   # fires
                if k == "j_obelisk": j.ability["x_mult"] = 2.0
            # enhance some deck/hand cards so the tallies read something
            for c in raw["deck"][:5]: c.set_ability("m_steel")
            for c in raw["deck"][5:9]: c.set_ability("m_stone")
            for c in raw["deck"][9:20]: c.set_ability("m_bonus")
            raw["hand"][0].set_ability("m_steel")
            if n % 2 == 0: del raw["deck"][-6:]          # 6 cards destroyed: Erosion reads 52 - 46
            g = prepare_state(raw); hand0, deck0 = g["hand"], list(g["deck"])
            if DISCARD:
                view, visible = player_view(raw)
                if len(visible) != len(raw["hand"]):
                    gs = py_step(gs, to_action(r["action"])) if r["action"] else gs; continue
                g = honest_scoring_view(view); hand0, deck0 = g["hand"], list(g["deck"])
            nodes = []
            best, s = best_play(g, hand0, structural_combos(hand0))
            for kind in ("play", "discard"):
                for _ in range(2):
                    if kind == "play":
                        new, rest = draw(deck0, len(best)); nh = [h for i, h in enumerate(hand0) if i not in best] + new
                    else:
                        ks = keep_sets(hand0, best)
                        if not ks: continue
                        keep = ks[0]; disc = [i for i in range(len(hand0)) if i not in keep]
                        new, rest = draw(deck0, len(disc)); nh = [hand0[i] for i in keep] + new
                    # depth 2: one more play from this node
                    b2, _ = best_play(g, nh, structural_combos(nh))
                    new2, rest2 = draw(rest, len(b2)); nh2 = [h for i, h in enumerate(nh) if i not in b2] + new2
                    for hand in (nh, nh2):
                        combos = structural_combos(hand)
                        if DISCARD:
                            import pickle
                            blob = pickle.dumps((list(hand), g.get("hand_levels"), g["blind"], g.get("jokers", []), None, g.get("consumables", [])), protocol=pickle.HIGHEST_PROTOCOL)
                            totals = [int(pure_score._score_frozen(g, blob, tuple(c), pure_score._BoundRandom("low")).total) for c in combos]
                        else:
                            sc = pure_score.Scorer(g, hand); totals = [sc.total(c) for c in combos]
                        nodes.append({"ids": [c.sort_id for c in hand], "combos": [list(c) for c in combos], "totals": totals})
            out.write(json.dumps({"case": n, "seed": seed, "readers": keys, "mode": "discard" if DISCARD else "lookahead", "snap": canon.to_json_compatible(convert.py_state_to_snapshot(raw)), "nodes": nodes}) + "\n"); n += 1
        if r["action"] is None: break
        gs = py_step(gs, to_action(r["action"]))
print("cases", n)
