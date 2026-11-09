"""Stage 3 facts: scoring-call counts per shop visit and per lookahead decision on 42404f6 (frozen checkout).

Counts what the Rust port must reproduce call for call: Scorer builds (on Rust, one Board build each: to_dict +
replace_state or from_dict), Scorer.total calls (one preview each), BoardSequence plays/previews, and Python seconds.
Split by caller: the hand player's decisions (lookahead / greedy), C's Valuation, C3's DeckValuation.
Usage (1 core): taskset -c 4 py-42404f6/bin/python -I count_py.py PLAYER ARM FIRST_SEED N_GAMES OUT.json
Game seeds must be outside 100000-100299 and 200000-200029."""
import json, os, sys, time
sys.path.insert(0, os.path.expanduser("~/.t3/worktrees/balatro_rl/pre-rust-port/scripts"))
import numpy as np
import pure_score, scripted_shop as ss
from lookahead_shop_panel import ScriptedHandModel
from evaluate import make_env

player, arm, first, n = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
out = sys.argv[5]
for s in range(first, first + n):
    assert not (100000 <= s <= 100299 or 200000 <= s <= 200029), s
ctx = {"who": "other"}
C = {}
def bump(k, v=1):
    C.setdefault(ctx["who"], {}).setdefault(k, 0)
    C[ctx["who"]][k] += v
oi, ot = pure_score.Scorer.__init__, pure_score.Scorer.total
def init(self, *a, **k): bump("scorer_builds"); return oi(self, *a, **k)
def total(self, c): bump("totals"); return ot(self, c)
pure_score.Scorer.__init__, pure_score.Scorer.total = init, total
op = pure_score.BoardSequence.play
def play(self, hand, combos, hands_left): bump("seq_plays"); bump("seq_previews", len(combos)); return op(self, hand, combos, hands_left)
pure_score.BoardSequence.play = play

# per-decision records
dec = []
model = ScriptedHandModel(player)
opred = model.predict
def predict(obs, action_masks=None, deterministic=True):
    env = model.player.env
    hand_phase = env._phase() == "selecting_hand"
    ctx["who"] = "player"
    b0 = dict(C.get("player", {})); t0 = time.perf_counter()
    r = opred(obs, action_masks, deterministic)
    if hand_phase:
        b1 = C.get("player", {})
        dec.append({"kind": "hand", "builds": b1.get("scorer_builds", 0) - b0.get("scorer_builds", 0),
                    "totals": b1.get("totals", 0) - b0.get("totals", 0), "s": time.perf_counter() - t0,
                    "searched": model.player.last_options is not None})
    ctx["who"] = "other"
    return r
model.predict = predict
oact = ss.ShopController.act
visits = []
def act(self, raw, phase, mask, table):
    if not self.scripted or phase not in ss.SHOP_PHASES:
        return oact(self, raw, phase, mask, table)
    ctx["who"] = "shop"
    b0 = dict(C.get("shop", {})); t0 = time.perf_counter()
    r = oact(self, raw, phase, mask, table)
    b1 = C.get("shop", {})
    dec.append({"kind": "shop", "phase": phase, "visit": len(self.visits), "rule": r[1] if r else "",
                **{k: b1.get(k, 0) - b0.get(k, 0) for k in ("scorer_builds", "totals", "seq_plays", "seq_previews")},
                "s": time.perf_counter() - t0})
    ctx["who"] = "other"
    return r
ss.ShopController.act = act

env = make_env(honest_menu=False)
model.bind(env)
ctrl = ss.ShopController(arm)
rows = []
T0 = time.perf_counter()
for s in range(first, first + n):
    model.start(s)
    t = time.perf_counter()
    row = ss.play_seed(env, model, ctrl, s)
    rows.append({"seed": s, "blinds": row["blinds"], "ante": row["ante"], "visits": row["shop_visits"],
                 "steps": row["steps"], "s": round(time.perf_counter() - t, 2)})
    print(rows[-1], flush=True)
json.dump({"player": player, "arm": arm, "seeds": [first, first + n - 1], "rows": rows, "counts": C, "decisions": dec,
           "wall_s": time.perf_counter() - T0}, open(out, "w"))
