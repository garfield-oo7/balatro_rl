"""Verdant Leaf keep-or-sell, paired by game (bu_bc_ppo, 19 Dec 2026). Diagnostic only, scratch deals only.

For each teacher game that met Verdant Leaf, replay its recorded actions exactly to the first hand-play decision of that
blind, then finish the game four ways with the teacher's Verdant rule set to "never", "if_needed", "judge" and "always". Also
reads the agent's own score menu before and right after a sale, to see whether obs v3 shows the trade.

Usage: .venvs/py-j130/bin/python notes/decisions/v3/bu_bc_ppo/verdant_branch.py GAMES.jsonl [GAMES.jsonl ...] > out.json
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "scripts"))
import numpy as np  # noqa: E402
import bu_teacher as bt  # noqa: E402
from bu_teacher_run import make_env  # noqa: E402


RULES = ("never", "if_needed", "judge", "always")


def to_branch(env, g):
    """Replay g's actions until the first hand decision on an active Verdant Leaf; return obs there (None if never)."""
    obs, info = env.reset(seed=int(g["deal"]))
    for a in g["actions"]:
        p = bt.public_state(json.loads(env.native.snapshot()))
        if p.phase == "selecting_hand" and p.blind_key == "bl_final_leaf" and not p.blind_disabled:
            return obs
        obs, r, term, trunc, info = env.step(a)
        if term or trunc:
            return None
    return None


def top_menu(env, obs):
    m, tt = env.action_masks(), env.table_tuples()
    return max([float(obs["menu"][i]) for i in np.flatnonzero(m) if tt[i][0] == bt.PLAY] + [0.0])


def finish(env, obs, rule):
    t = bt.Teacher(scorer=bt.Scorer(make_env), verdant=rule)
    first = True
    menu_before = menu_after = None
    while True:
        snap = json.loads(env.native.snapshot())
        p = bt.public_state(snap)
        legal = bt.legal_actions(env.table_tuples(), env.action_masks())
        a, why = t.act(p, legal, obs, snap)
        if first:
            menu_before, first = top_menu(env, obs), False
        obs, r, term, trunc, info = env.step(a)
        if why == "verdant_sell" and not (term or trunc):
            menu_after = top_menu(env, obs)
        if term or trunc:
            return {"won": bool(info.get("run/won", False)), "sold": t.counts.get("verdant_sell", 0),
                    "menu_before": menu_before, "menu_after": menu_after}


def main():
    env = make_env("TEACH")
    rows = []
    for path in sys.argv[1:]:
        for line in open(path):
            g = json.loads(line)
            if g["end"]["blind"] != "bl_final_leaf" and not g["rules"].get("verdant_sell"):
                continue
            row = {"deal": g["deal"]}
            for rule in RULES:
                obs = to_branch(env, g)
                if obs is None:
                    break
                p = bt.public_state(json.loads(env.native.snapshot()))
                row.update(jokers=[j.key for j in p.jokers], target=p.blind_target, hands=p.hands_left)
                row[rule] = finish(env, obs, rule)
            if "always" in row:
                rows.append(row)
    n = len(rows)
    summary = {r: sum(x[r]["won"] for x in rows) for r in RULES}
    print(json.dumps({"games": n, "wins": summary, "rows": rows}, indent=1))


if __name__ == "__main__":
    main()
