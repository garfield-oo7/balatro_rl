"""Counts (load-independent) for the Rust estimates, after the Sol check: in one lookahead + shop C game, how many
hypothetical states (pure_score.Scorer constructions = one frozen hand each) and how many scorings (_score_frozen)
happen inside the lookahead player's decisions and how many outside them (shop C), so the hand-swap count is
measured per workload instead of taken from random hands.
Usage: <py-42404f6>/bin/python -I count_states.py <worktree> [seed]"""
import json
import sys
from pathlib import Path

wt = Path(sys.argv[1])
seed = int(sys.argv[2]) if len(sys.argv) > 2 else 100_000
sys.path.insert(0, str(wt / "scripts"))
import pure_score  # noqa: E402
import scripted_shop as ss  # noqa: E402
from evaluate import make_env  # noqa: E402
from lookahead_shop_panel import ScriptedHandModel, play_game  # noqa: E402

where = ["shop"]
n = {(w, k): 0 for w in ("player", "shop") for k in ("states", "scorings")}
orig_init, orig_score = pure_score.Scorer.__init__, pure_score._score_frozen


def init(self, *a, **k):
    n[(where[0], "states")] += 1
    return orig_init(self, *a, **k)


def score(*a, **k):
    n[(where[0], "scorings")] += 1
    return orig_score(*a, **k)


pure_score.Scorer.__init__ = init
pure_score._score_frozen = score
# shop C builds its own Scorer through the module attribute; the lookahead (baselines) too
model = ScriptedHandModel("lookahead", draws=8, depth=2)
orig_predict = model.predict


def predict(*a, **k):
    where[0] = "player"
    try:
        return orig_predict(*a, **k)
    finally:
        where[0] = "shop"


model.predict = predict
env = make_env()
model.bind(env)
row = play_game(model, env, ss.ShopController("C"), seed)
out = {"seed": seed, "blinds": row["blinds"], "decisions": model.decisions,
       **{f"{w}_{k}": v for (w, k), v in n.items()}}
out["player_scorings_per_decision"] = round(n[("player", "scorings")] / max(model.decisions, 1), 1)
out["player_states_per_decision"] = round(n[("player", "states")] / max(model.decisions, 1), 1)
out["player_scorings_per_state"] = round(n[("player", "scorings")] / max(n[("player", "states")], 1), 2)
out["shop_scorings_per_state"] = round(n[("shop", "scorings")] / max(n[("shop", "states")], 1), 2)
print(json.dumps(out))
