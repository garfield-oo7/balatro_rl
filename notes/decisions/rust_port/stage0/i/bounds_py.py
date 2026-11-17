"""Stage 0 (i) PROTOTYPE, Python side: 42404f6 `Scorer.bounds` (low, high) on transferred hand-play states.
States: selecting_hand states replayed from walk tapes (non-panel seeds), with an injected variant (chance jokers,
Lucky cards in hand, an Oops count). Combos: structural + up to 8 random. Writes JSONL {case, variant, oops, snap,
combos, low: [...], high: [...]} with each result as [total, chips, mult, hand_type, dollars_earned].
Usage: bounds_py.py OUT.jsonl MAX_STATES WALK.jsonl..."""
import copy, dataclasses, json, os, random, sys
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [HERE, os.path.join(HERE, "upstream_0ca1802"), os.path.expanduser("~/.t3/worktrees/balatro_rl/pre-rust-port/scripts")]
import convert, canon, pure_score
from diagnose_hand_play import prepare_state
from hand_features import structural_combos
from baselines import all_combos
from jackdaw.env import BalatroGymnasiumEnv, DirectAdapter
from jackdaw.engine.game import step as py_step
from jackdaw.engine import actions as A
from jackdaw.engine.card_factory import create_joker

VARIANTS = [  # (name, joker keys, lucky cards in hand, oops count)
    ("misprint_bloodstone", ["j_misprint", "j_bloodstone"], 0, 0),
    ("bloodstone_oops1_certain", ["j_bloodstone"], 0, 1),
    ("space", ["j_space"], 0, 0),
    ("space_oops2_certain", ["j_space"], 0, 2),
    ("lucky_n1", [], 2, 0),
    ("lucky_n8_mult_certain", [], 2, 3),
    ("lucky_n16_both_certain", [], 2, 4),
    ("mixed_n2", ["j_misprint", "j_bloodstone", "j_space", "j_business"], 1, 1),
    ("mixed_n8", ["j_bloodstone", "j_business", "j_reserved_parking"], 2, 3),
    ("money_business_parking", ["j_business", "j_reserved_parking"], 0, 0),
    ("deterministic", ["j_joker", "j_greedy_joker"], 0, 0),
    ("bull_lucky_n8", ["j_bull"], 2, 3),
    ("bootstraps_lucky_n8", ["j_bootstraps"], 2, 3),
]
out_path, max_states = sys.argv[1], int(sys.argv[2]); walks = sys.argv[3:]
BOSS_MODE = os.environ.get("S0I_BOSS") == "1"
BELL_ONLY = os.environ.get("S0I_BELL") == "1"   # Matador x boss fixtures: set the blind on the replayed state
BOSSES = [("bl_tooth", None), ("bl_hook", None), ("bl_psychic", None), ("bl_eye", "Pair"), ("bl_eye", "High Card"),
          ("bl_mouth", "Pair"), ("bl_mouth", "High Card"), ("bl_club", None), ("bl_flint", None)]
from jackdaw.engine.blind import Blind
out = open(out_path, "w"); n = 0; rnd = random.Random("S0I")
def to_action(t):
    name, *vals = t; cls = getattr(A, name)
    return cls(**{f.name: (tuple(v) if isinstance(v, list) else v) for f, v in zip(dataclasses.fields(cls), vals)})
for w in walks:
    rows = [json.loads(l) for l in open(w)]; seed = int(rows[0]["snap"]["run"]["seed"])
    env = BalatroGymnasiumEnv(adapter_factory=DirectAdapter); env.reset(seed=seed); gs = env._inner._adapter._gs
    for r in rows:
        if n >= max_states: break
        if str(gs["phase"]) == "selecting_hand" and gs["hand"] and gs["current_round"]["hands_left"] > 0:
            vname, keys, n_lucky, oops = VARIANTS[n % len(VARIANTS)]
            raw = copy.deepcopy(gs)
            if BOSS_MODE:
                bkey, arg = ("bl_final_bell", None) if BELL_ONLY else BOSSES[n % len(BOSSES)]
                vname, keys, n_lucky, oops = f"matador_{bkey}_{arg}", ["j_matador", "j_bootstraps"] if bkey == "bl_tooth" else ["j_matador"], 0, 0
                b = Blind.create(bkey, raw["round_resets"]["ante"]); raw["blind"] = b
                if bkey == "bl_eye": b.hands_used = {arg: True}
                if bkey == "bl_mouth": b.only_hand = arg
                if bkey == "bl_final_bell": raw["hand"][len(raw["hand"]) // 2].ability["forced_selection"] = True
                raw["dollars"] = 10
            for k in keys + ["j_oops"] * oops:
                j = create_joker(k); raw["jokers"] = list(raw["jokers"]) + [j]; j.add_to_deck(raw)
            for c in raw["hand"][:n_lucky]: c.set_ability("m_lucky")
            raw["dollars"] = max(raw["dollars"], 0)
            hand = raw["hand"]; m = len(hand)
            combos = sorted(set(structural_combos(hand)) | set(rnd.sample(all_combos(m), min(8, len(all_combos(m))))))
            sc = pure_score.Scorer(prepare_state(raw), hand)
            res = lambda x: [x.total, x.chips, x.mult, str(x.hand_type), x.dollars_earned]
            lows, highs = [], []
            for c in combos:
                lo, hi = sc.bounds(c); lows.append(res(lo)); highs.append(res(hi))
            out.write(json.dumps({"case": n, "seed": seed, "t": r["t"], "variant": vname, "oops": oops,
                                  "normal": raw["probabilities"]["normal"], "boss": getattr(raw["blind"], "key", None),
                                  "snap": canon.to_json_compatible(convert.py_state_to_snapshot(raw)),
                                  "combos": [list(c) for c in combos], "low": lows, "high": highs}) + "\n"); n += 1
        if r["action"] is None: break
        gs = py_step(gs, to_action(r["action"]))
print("cases", n)
