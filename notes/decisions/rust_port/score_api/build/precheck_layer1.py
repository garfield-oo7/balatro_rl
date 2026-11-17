"""Score API pre-check (advisor, 9 Nov): is `live.clone()` the same board as `clone().replace_state(live.to_dict())`?

The whole clone-based design (layer 1 and the setters) assumes it. Natively played states, not snapshot-loaded ones:
random legal play through the run07 env (`evaluate.make_env(honest_menu=True)`), actions from default_rng(0), resets
seeded 780001.. (this thread's block, asserted). At every selecting_hand state, for both boards:
  * the board's state_hash;
  * per structural combo (on the live hand) and per extra random combo: the preview's Score fields, the stepped
    trial's state_hash and its full snapshot JSON (every field, the RNG streams included).
Prints one JSON summary line. Usage: precheck_layer1.py PORT_ROOT GAMES [OUT.json]"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np

port = Path(sys.argv[1])
games = int(sys.argv[2])
sys.path.insert(0, str(port / "scripts"))
from evaluate import make_env  # noqa: E402
from hand_combos import structural_combos  # noqa: E402
from jackdaw.engine.actions import PlayHand  # noqa: E402
from rust_view import adapt  # noqa: E402

SEED0 = 780001


def check_seed(s: int) -> int:
    assert 780001 <= s <= 789999 and not (100000 <= s <= 100299 or 200000 <= s <= 200029 or 790001 <= s <= 799999), s
    return s


def score_fields(s) -> tuple:
    return (s.total, s.chips, s.mult, str(s.hand_type), s.dollars, bool(s.debuffed))


def trial(board, combo):
    t = board.clone()
    try:
        t.step(PlayHand(card_indices=tuple(combo)))
    except Exception as e:  # an illegal selection: both boards must refuse it the same way
        return ("refused", type(e).__name__, str(e))
    return (score_fields(t.last_score), t.state_hash(), hashlib.sha256(t._g.snapshot().encode()).hexdigest())  # noqa: SLF001


env = make_env(honest_menu=True, max_steps=600, seed_prefix="SAPI")
rng = np.random.default_rng(0)
out = {"games": 0, "states": 0, "combos": 0, "board_hash_diff": 0, "combo_diff": 0, "refusals": 0,
       "examples": [], "hook": 0, "bell": 0, "facedown": 0}
seed = SEED0
for _ in range(games):
    env.reset(seed=check_seed(seed))
    seed += 1
    out["games"] += 1
    done = False
    while not done:
        g = env.cache.game
        ph = g.phase.value if hasattr(g.phase, "value") else str(g.phase)
        if ph == "selecting_hand":
            out["states"] += 1
            a = g.clone()
            b = g.clone()
            b.replace_state(g.to_dict())
            bk = (g.blind.key if g.blind is not None else None)
            out["hook"] += bk == "bl_hook"
            out["bell"] += bk == "bl_final_bell"
            out["facedown"] += any(str(getattr(c, "facing", "front")).lower().endswith("back") for c in g.hand)
            if a.state_hash() != b.state_hash():
                out["board_hash_diff"] += 1
            hand = [adapt(c) for c in g.hand]
            combos = [tuple(c) for c in structural_combos(hand)]
            n = len(hand)
            for _k in range(3):
                k = int(rng.integers(1, min(5, n) + 1))
                combos.append(tuple(sorted(int(x) for x in rng.choice(n, size=k, replace=False))))
            for c in combos:
                out["combos"] += 1
                ra, rb = trial(a, c), trial(b, c)
                out["refusals"] += ra[0] == "refused"
                if ra != rb:
                    out["combo_diff"] += 1
                    if len(out["examples"]) < 10:
                        out["examples"].append({"seed": seed - 1, "combo": list(c), "clone": str(ra)[:300],
                                                "replace_state": str(rb)[:300]})
        act = int(rng.choice(np.flatnonzero(env.action_masks())))
        _, _, term, trunc, _ = env.step(act)
        done = term or trunc
print(json.dumps(out))
if len(sys.argv) > 3:
    Path(sys.argv[3]).write_text(json.dumps(out, indent=1))
