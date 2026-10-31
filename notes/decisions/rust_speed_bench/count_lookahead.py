"""How many hypothetical scorings the lookahead makes per hand decision on shop C's boards, and what they cost
(JOB 2 lookahead estimate). Plays panel seed 100000 with the lookahead (draws 8, depth 2, as step 0) and shop C,
counting pure_score._score_frozen calls and their time, until DECISIONS player decisions.
Usage: taskset -c 3 <py-ca0c061>/bin/python -I count_lookahead.py <worktree> [decisions]"""
import json
import sys
import time
from pathlib import Path

wt = Path(sys.argv[1])
cap = int(sys.argv[2]) if len(sys.argv) > 2 else 40
sys.path.insert(0, str(wt / "scripts"))
import pure_score  # noqa: E402
import scripted_shop as ss  # noqa: E402
from evaluate import make_env  # noqa: E402
from lookahead_shop_panel import ScriptedHandModel, play_game  # noqa: E402
from reevaluate import jackdaw_commit  # noqa: E402

calls, spent = [0], [0.0]
orig = pure_score._score_frozen


def counted(*a, **k):
    t = time.perf_counter()
    try:
        return orig(*a, **k)
    finally:
        calls[0] += 1
        spent[0] += time.perf_counter() - t


pure_score._score_frozen = counted


class Stop(Exception):
    pass


model = ScriptedHandModel("lookahead", draws=8, depth=2)
orig_predict = model.predict


def predict(*a, **k):
    if model.decisions >= cap:
        raise Stop
    return orig_predict(*a, **k)


model.predict = predict
env = make_env()
model.bind(env)
t0 = time.perf_counter()
try:
    play_game(model, env, ss.ShopController("C"), 100_000)
    finished = True
except Stop:
    finished = False
wall = time.perf_counter() - t0
print(json.dumps({"engine": f"python {jackdaw_commit()}", "decisions": model.decisions, "game_finished": finished,
                  "player_seconds": round(model.seconds, 2), "wall_seconds": round(wall, 2),
                  "score_calls": calls[0], "score_seconds": round(spent[0], 2),
                  "calls_per_decision": round(calls[0] / max(model.decisions, 1), 1),
                  "us_per_call": round(spent[0] / max(calls[0], 1) * 1e6, 1),
                  "score_share_of_player_time": round(spent[0] / max(model.seconds, 1e-9), 3)}))
