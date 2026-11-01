"""shop01 fact-gathering smoke (not tooling): how fast can shop C label the shop decisions a student reaches?

Plays ft01_s1@1M on non-panel deals (prefix SHOPSMOKE) in two modes and times them:
  beta=1: C acts in the shop phases (as the + C panel), the student everywhere else;
  beta=0: the student acts everywhere (its own shop), C only labels.
At every shop-phase decision C's choice is computed (the label) and compared with the student's greedy action
under the same mask. C shadows the student's actions through record_action, so its per-visit state (reroll count,
offers seen) follows the game actually played.

Usage: .balatro/bin/python logs/shop01_label_smoke.py --games 6 --workers 6 --out logs/shop01_label_smoke.json
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

MODEL = "runs/ft01_s1/ckpt/ppo_1000000_steps.zip"


def play(job):
    beta, seed = job
    import numpy as np
    from jackdaw.env import ActionType
    from sb3_contrib import MaskablePPO
    import scripted_shop as ss
    from evaluate import make_env
    model = MaskablePPO.load(str(ROOT / MODEL), device="cpu")
    env = make_env(honest_menu=True, discard_menu=True, actions=640, seed_prefix="SHOPSMOKE")
    ctrl = ss.ShopController("C")
    obs, info = env.reset(seed=seed)
    ctrl.start(seed)
    done, steps, t0 = False, 0, time.perf_counter()
    t_label = t_student = 0.0
    n_shop, agree, by_type, label_types, student_types, antes = 0, 0, Counter(), Counter(), Counter(), Counter()
    while not done:
        raw, phase = env.raw_state, env._phase()  # noqa: SLF001
        ctrl.observe(raw, phase)
        mask, table = env.action_masks(), env.action_table
        if phase in ss.SHOP_PHASES:
            t1 = time.perf_counter()
            lab, rule = ctrl.act(raw, phase, mask, table)
            t_label += time.perf_counter() - t1
            t1 = time.perf_counter()
            stu = int(model.predict(obs, action_masks=mask, deterministic=True)[0])
            t_student += time.perf_counter() - t1
            n_shop += 1
            lt, st = ActionType(table[lab].action_type).name, ActionType(table[stu].action_type).name if stu < len(table) else "?"
            label_types[lt] += 1
            student_types[st] += 1
            agree += int(stu == lab)
            by_type[(lt, int(stu == lab))] += 1
            antes[int(raw["round_resets"]["ante"])] += 1
            a = lab if beta == 1 else stu
            rule_used = rule if a == lab else ""
        else:
            a = int(model.predict(obs, action_masks=mask, deterministic=True)[0])
            rule_used = ""
        if a < len(table):
            ctrl.record_action(raw, phase, table[a], rule_used)
        obs, _, term, trunc, info = env.step(int(a))
        steps += 1
        done = term or trunc
    return {"beta": beta, "seed": seed, "blinds": int(info.get("run/blinds_beaten", 0)), "ante": int(info.get("run/ante", 1)),
            "won": int(bool(info.get("run/won", False))), "steps": steps, "seconds": time.perf_counter() - t0,
            "label_seconds": t_label, "student_shop_seconds": t_student, "shop_decisions": n_shop, "agree": agree,
            "label_types": dict(label_types), "student_types": dict(student_types),
            "agree_by_label_type": {f"{k[0]}:{k[1]}": v for k, v in by_type.items()}, "shop_decisions_by_ante": dict(antes)}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--games", type=int, default=6)
    p.add_argument("--workers", type=int, default=6)
    p.add_argument("--out", required=True)
    a = p.parse_args()
    jobs = [(b, 900_000 + k) for b in (1, 0) for k in range(a.games)]
    t0 = time.perf_counter()
    with ProcessPoolExecutor(a.workers) as ex:
        rows = list(ex.map(play, jobs))
    wall = time.perf_counter() - t0
    for b in (1, 0):
        r = [x for x in rows if x["beta"] == b]
        n = sum(x["shop_decisions"] for x in r)
        lt, st = Counter(), Counter()
        for x in r:
            lt.update(x["label_types"]); st.update(x["student_types"])
        print(f"beta={b}: games {len(r)}, blinds mean {sum(x['blinds'] for x in r)/len(r):.2f}, s/game {sum(x['seconds'] for x in r)/len(r):.1f}, "
              f"label s/game {sum(x['label_seconds'] for x in r)/len(r):.1f}, shop decisions/game {n/len(r):.1f}, "
              f"agreement {sum(x['agree'] for x in r)/max(n,1):.3f}, label s/decision {sum(x['label_seconds'] for x in r)/max(n,1):.2f}")
        print(f"   C's labels by type {dict(lt)}; student's greedy choices by type {dict(st)}")
    print(f"wall {wall:.0f} s for {len(jobs)} games on {a.workers} workers")
    Path(a.out).write_text(json.dumps({"model": MODEL, "wall_seconds": wall, "workers": a.workers, "rows": rows}, indent=1))


if __name__ == "__main__":
    main()
