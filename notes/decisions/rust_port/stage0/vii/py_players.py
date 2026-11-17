"""PROTOTYPE, Stage 0 item (vii), Python side: the project's own greedy and greedy-discard players
(pre-rust-port scripts/baselines.py ScriptedPlayer, env as baselines.play_seeds builds it:
RunWrapper(make_base_env(seed_prefix="BASE")), env.reset(seed=sd)) on non-panel seeds 700001-700030, one process.
Records per step, before the action: phase, ante, blind, hand fronts, chips (round score), dollars, hands/discards
left, and the chosen action (type, cards as fronts). Run:
    OMP_NUM_THREADS=1 ~/.cache/jdvenvs/py-42404f6/bin/python -I notes/decisions/rust_port/stage0/vii/py_players.py
Writes vii/out/py_<kind>.json."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPTS = Path.home() / ".t3/worktrees/balatro_rl/pre-rust-port/scripts"
sys.path.insert(0, str(SCRIPTS))
from balatro_wrappers import RunWrapper, make_base_env  # noqa: E402
import baselines  # noqa: E402
from baselines import ScriptedPlayer  # noqa: E402
from jackdaw.engine.card_factory import RANK_LETTER, SUIT_LETTER  # noqa: E402
from jackdaw.env import ActionType  # noqa: E402

_RANK = {v: k for k, v in RANK_LETTER.items()}
_SUIT = {v: k for k, v in SUIT_LETTER.items()}
SEEDS = list(range(700001, 700031))


LAST: dict = {}
_orig_best_play = baselines.best_play


def _best_play_logged(gs, hand, combos):
    """baselines.best_play unchanged (same Scorer, same order); also keeps every combo's total for the record."""
    scorer = baselines.Scorer(gs, hand)
    LAST["totals"] = [[list(c), scorer.total(c)] for c in combos]
    best, s = _orig_best_play(gs, hand, combos)
    LAST["best"] = s
    return best, s


baselines.best_play = _best_play_logged


def front(c) -> str:
    return f"{_SUIT[c.base.suit]}_{_RANK[c.base.rank]}"


def phase_of(raw) -> str:
    ph = raw.get("phase")
    return ph.value if hasattr(ph, "value") else str(ph)


def record(env, raw, fa) -> dict:
    hand = raw.get("hand") or []
    b = raw.get("blind")
    cr = raw.get("current_round") or {}
    act = ActionType(int(fa.action_type)).name
    cards = [front(hand[i]) for i in (fa.card_target or ())]
    return {"phase": phase_of(raw), "ante": int((raw.get("round_resets") or {}).get("ante", 1)),
            "blind": getattr(b, "key", None) if b is not None and phase_of(raw) == "selecting_hand" else None,
            "hand": [front(c) for c in hand], "chips": float(raw.get("chips", 0) or 0), "dollars": int(raw.get("dollars", 0)),
            "hands_left": int(cr.get("hands_left", 0)), "discards_left": int(cr.get("discards_left", 0)),
            "action": [act, cards]}


def run(kind: str) -> list[dict]:
    player = ScriptedPlayer(kind, seed=SEEDS[0])
    env = RunWrapper(make_base_env(seed_prefix="BASE"))
    player.env = env
    out = []
    for sd in SEEDS:
        env.reset(seed=sd)
        raw = env.raw_state
        game_seed = raw["rng"].seed_str
        steps, done, t0 = [], False, time.perf_counter()
        info = {}
        while not done:
            LAST.clear()
            a = player.act()
            table = env.env._action_table  # noqa: SLF001
            rec = record(env, env.raw_state, table[a])
            rec["best"], rec["totals"] = LAST.get("best"), LAST.get("totals")
            _, _, term, trunc, info = env.step(a)
            steps.append(rec)
            done = term or trunc
        raw = env.raw_state
        out.append({"seed": sd, "game_seed": game_seed, "steps": steps, "end": {
            "phase": phase_of(raw), "ante": int(raw["round_resets"]["ante"]), "chips": float(raw.get("chips", 0) or 0),
            "dollars": int(raw.get("dollars", 0)), "blinds": int(info.get("run/blinds_beaten", 0)), "won": bool(info.get("run/won", False)),
            "terminated": bool(term), "truncated": bool(trunc)}, "seconds": round(time.perf_counter() - t0, 2)})
        print(kind, sd, len(steps), out[-1]["end"]["blinds"], out[-1]["seconds"], flush=True)
    return out


def main() -> None:
    (HERE / "out").mkdir(exist_ok=True)
    kinds = sys.argv[1:] or ["greedy", "greedy-discard"]
    for kind in kinds:
        (HERE / "out" / f"py_{kind}.json").write_text(json.dumps(run(kind)))


if __name__ == "__main__":
    main()
