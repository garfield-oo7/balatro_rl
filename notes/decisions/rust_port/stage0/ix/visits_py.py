"""Stage 0 (ix) PROTOTYPE, Python side: greedy + shop arm (C or C2) on non-panel seeds through scripted_shop.play_seed
(the evaluation path); per shop visit, every Valuation board: stage, samples, hand size, combos scored, Python seconds,
and per sample whether the (v) refill applies (no full-deck reader, deterministic board, default per-card fields).
Usage: visits_py.py ARM FIRST_SEED N_VISITS OUT.json"""
import json, os, sys, time
sys.path.insert(0, os.path.expanduser("~/.t3/worktrees/balatro_rl/pre-rust-port/scripts"))
import numpy as np
import scripted_shop as ss, pure_score
from lookahead_shop_panel import ScriptedHandModel, play_game
from evaluate import make_env

arm, first, n_visits, out = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
assert not (100000 <= first <= 100299 or 200000 <= first <= 200029)
READERS = {"Blue Joker", "Steel Joker", "Stone Joker", "Erosion", "Driver's License", "Cloud 9", "Joker Stencil", "Abstract Joker"}
RANDOM = {"Misprint", "Bloodstone", "Space Joker", "Business Card", "Reserved Parking", "8 Ball", "Hallucination", "Gros Michel", "Cavendish"}
calls = {"total": 0}
orig_total = pure_score.Scorer.total
def counting_total(self, c): calls["total"] += 1; return orig_total(self, c)
pure_score.Scorer.total = counting_total
boards = []; visit = {"i": 0}
orig_eval = ss.Valuation._eval
def logged_eval(self, jokers, levels=None, hand_size=None, probs=None):
    key = self._key(jokers, levels, hand_size, probs)[0]
    if key in self._boards: return self._boards[key]
    n0, t0 = calls["total"], time.perf_counter()
    r = orig_eval(self, jokers, levels, hand_size, probs)
    names = {str(j.ability.get("name", "")) for j in jokers}
    size = max(1, min(hand_size or int(self.raw.get("hand_size", 8)), self.max_size))
    flat = self.draws if self.stage == 1 else [d for seq in self.draws for d in seq]
    refill = 0
    if not (names & READERS) and not (names & RANDOM):
        for d in flat:
            cards = [self.cards[i] for i in d[:size]]
            refill += all(c.ability.get("perma_bonus", 0) == 0 and c.center_key != "m_lucky" for c in cards)
    boards.append({"visit": visit["base"] + len(visit["ctrl"].visits), "seed": None, "stage": self.stage, "samples": len(self.draws), "hands": len(flat), "size": size,
                   "previews": calls["total"] - n0, "py_s": time.perf_counter() - t0, "refill_hands": refill,
                   "reader": bool(names & READERS), "random": bool(names & RANDOM), "n_jokers": len(jokers)})
    return r
ss.Valuation._eval = logged_eval
env = make_env(); model = ScriptedHandModel("greedy"); model.bind(env); ctrl = ss.ShopController(arm)
seed = first; games = 0; total_visits = 0
while total_visits < n_visits and games < 60:
    visit["base"] = total_visits; visit["ctrl"] = ctrl
    row = play_game(model, env, ctrl, seed); games += 1; seed += 1
    total_visits += len(ctrl.visits)
print("games", games, "visits", total_visits, "boards", len(boards))
json.dump({"arm": arm, "seeds": [first, seed - 1], "visits": total_visits, "boards": boards}, open(out, "w"))
