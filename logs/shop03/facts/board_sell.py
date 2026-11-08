"""shop03 facts (owner round 3 Q3): does each hand player sell its jokers during blinds (selecting_hand), and does it
empty the board at boss blinds? Non-panel seeds only (300000+; panel 100000-100299, pilot 200000-200029 and label
seeds 0-6299 are not touched). Read-only: no data/ rows are written.

Configs: ft01_sK@1M with shop C in the loop (the hand player shop02 froze), sampled and greedy; shop02_sK with its own
shop (the start model of shop03; same hand-play weights), sampled. Sampled games seed torch with the game seed.

Usage: .balatro/bin/python logs/shop03/facts/board_sell.py --games 150 --workers 6 --out logs/shop03/facts/board_sell.json
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
OFFSET = 300_000
BOSS_SLOT = 2                  # blinds beaten % 3 == 2 while fighting the boss


def configs():
    for k in (1, 2, 3):
        yield (f"ft01_s{k}@1M", f"runs/ft01_s{k}/ckpt/ppo_1000000_steps.zip", "C", False, dict(discard_menu=True, actions=640))
        yield (f"ft01_s{k}@1M", f"runs/ft01_s{k}/ckpt/ppo_1000000_steps.zip", "C", True, dict(discard_menu=True, actions=640))
        yield (f"shop02_s{k}", f"runs/shop02_s{k}/final.zip", "A", False, dict(discard_menu=True, actions=640, shop_actions=True))
        yield (f"shop02_s{k}", f"runs/shop02_s{k}/final.zip", "A", True, dict(discard_menu=True, actions=640, shop_actions=True))


def job(args):
    agent, path, arm, greedy, flags, seeds = args
    import torch
    torch.set_num_threads(1)
    from jackdaw.env import ActionType
    from sb3_contrib import MaskablePPO

    import scripted_shop as ss
    from evaluate import make_env
    model = MaskablePPO.load(str(ROOT / path), device="cpu")
    env = make_env(honest_menu=True, **flags)
    ctrl = ss.ShopController(arm, ss.ARM_THRESHOLDS[arm] if arm in ss.ARM_THRESHOLDS else ss.THRESHOLDS)
    rows = []
    for seed in seeds:
        torch.manual_seed(seed)
        obs, info = env.reset(seed=seed)
        ctrl.start(seed)
        done, steps = False, 0
        sells = Counter()                # SellJoker by the model, by phase
        blind_sells = []                 # per blind fought: (ante, blind, slot, sells in selecting_hand, jokers before, after)
        cur = None
        while not done:
            raw, phase = env.raw_state, env._phase()  # noqa: SLF001
            ctrl.observe(raw, phase)
            mask = env.action_masks()
            table = env.action_table
            decision = ctrl.act(raw, phase, mask, table)
            if decision is not None:
                a = decision[0]
            else:
                a = int(model.predict(obs, action_masks=mask, deterministic=greedy)[0])
            fa = table[int(a)]
            name = ActionType(fa.action_type).name
            nj = len(raw.get("jokers") or [])
            if phase == "selecting_hand":
                blind = raw.get("blind")
                key = (int(raw["round_resets"]["ante"]), str(getattr(blind, "name", blind)))
                if cur is None or cur["key"] != key:
                    cur = {"key": key, "ante": key[0], "blind": key[1], "sells": 0, "jokers_before": nj}
                    blind_sells.append(cur)
                if name == "SellJoker" and decision is None:
                    cur["sells"] += 1
                cur["jokers_after"] = nj - (name == "SellJoker")
            if name == "SellJoker" and decision is None:
                sells[phase] += 1
            ctrl.record_action(raw, phase, fa, "")
            obs, _, term, trunc, info = env.step(int(a))
            steps += 1
            done = term or trunc
        blinds = int(info.get("run/blinds_beaten", 0))
        per_ante = Counter()
        for b in blind_sells:
            b["slot"] = per_ante[b["ante"]]
            per_ante[b["ante"]] += 1
            del b["key"]
        dumps = [b for b in blind_sells if b["sells"] >= 2 and b.get("jokers_after", 1) == 0]
        rows.append({"seed": seed, "blinds": blinds, "ante": int(info.get("run/ante", 1)), "won": int(bool(info.get("run/won"))),
                     "steps": steps, "n_jokers_at_end": len(env.raw_state.get("jokers") or []),
                     "hand_phase_sells": sells.get("selecting_hand", 0), "sells_by_phase": dict(sells),
                     "dumps": dumps, "blind_sells": [b for b in blind_sells if b["sells"]]})
    return {"agent": agent, "arm": arm, "mode": "greedy" if greedy else "sampled", "rows": rows}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--games", type=int, default=150)
    p.add_argument("--workers", type=int, default=6)
    p.add_argument("--chunks", type=int, default=2)
    p.add_argument("--out", required=True)
    p.add_argument("--only", nargs="*", default=None, help="keep configs whose 'agent:arm:mode' contains one of these strings")
    a = p.parse_args()
    seeds = list(range(OFFSET, OFFSET + a.games))
    step = -(-len(seeds) // a.chunks)
    keep = lambda c: a.only is None or any(o in f"{c[0]}:{c[2]}:{'greedy' if c[3] else 'sampled'}" for o in a.only)  # noqa: E731
    jobs = [(*c, seeds[i:i + step]) for c in configs() if keep(c) for i in range(0, len(seeds), step)]
    t0 = time.perf_counter()
    with ProcessPoolExecutor(a.workers) as pool:
        parts = list(pool.map(job, jobs))
    merged = {}
    for r in parts:
        merged.setdefault((r["agent"], r["arm"], r["mode"]), []).extend(r["rows"])
    out = [{"agent": k[0], "arm": k[1], "mode": k[2], "rows": v} for k, v in merged.items()]
    json.dump({"offset": OFFSET, "games": a.games, "seconds": time.perf_counter() - t0, "results": out}, open(a.out, "w"))
    for r in out:
        rows = r["rows"]
        n = len(rows)
        hs = [x["hand_phase_sells"] for x in rows]
        dump_games = [x for x in rows if x["dumps"]]
        boss_dump = [x for x in rows if any(d["slot"] == BOSS_SLOT for d in x["dumps"])]
        bosses = Counter(d["blind"] for x in rows for d in x["dumps"])
        empty4 = sum(1 for x in rows if x["n_jokers_at_end"] == 0 and x["ante"] >= 4)
        print(f"{r['agent']:13s} arm {r['arm']} {r['mode']:7s} n={n} blinds {sum(x['blinds'] for x in rows)/n:.2f} "
              f"hand-phase sells/game {sum(hs)/n:.2f} games with any {sum(h > 0 for h in hs)} | board dumps in {len(dump_games)} games "
              f"({len(boss_dump)} at a boss) | end empty at ante>=4 {empty4} | dump blinds {dict(bosses.most_common(6))}")
    print(f"seconds {time.perf_counter() - t0:.0f}")


if __name__ == "__main__":
    main()
